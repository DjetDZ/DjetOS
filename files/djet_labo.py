"""Le labo, le moteur : d'autres systèmes dans une fenêtre, chacun dans son disque à lui. Il s'appuie sur QEMU, lancé avec les droits de la personne et rien de plus."""
import fcntl, glob, hashlib, json, os, re, secrets, shutil, socket, subprocess, tarfile, threading, time, urllib.error, urllib.request
H = os.path.expanduser("~"); DOS = os.environ.get("DJET_LABO") or H + "/.local/share/djetos/labo"; IMG = DOS + "/images"; Go = 1 << 30; OVMF = "/usr/share/OVMF"; QEMU = "qemu-system-x86_64"
# clé, nom, ce que c'est, famille, mémoire conseillée (Go), disque (Go), micrologiciel, où trouver la dernière version
CATALOGUE = (
 ("mint", "Linux Mint", "Simple et proche de l'ancien Windows", "linux", 4, 30, "uefi", ("dernier", "https://mirrors.edge.kernel.org/linuxmint/stable/", r'href="(\d+(?:\.\d+)?)/"', "{v}/sha256sum.txt", r"linuxmint-.*-cinnamon-64bit\.iso")),
 ("ubuntu", "Ubuntu", "Le Linux le plus connu, bureau GNOME", "linux", 4, 30, "uefi", ("sommes", "https://releases.ubuntu.com/26.04/SHA256SUMS", r"ubuntu-26\.04.*-desktop-amd64\.iso")),
 ("fedora", "Fedora", "Les nouveautés de Linux avant les autres", "linux", 4, 30, "uefi", ("fedora", "https://fedoraproject.org/releases.json", "Workstation")),
 ("debian", "Debian", "Solide et sobre, la base de beaucoup d'autres", "linux", 3, 25, "uefi", ("sommes", "https://cdimage.debian.org/debian-cd/current-live/amd64/iso-hybrid/SHA256SUMS", r"debian-live-[\d.]+-amd64-xfce\.iso")),
 ("kubuntu", "Kubuntu", "Le bureau KDE, réglable dans tous les sens", "linux", 4, 30, "uefi", ("sommes", "https://cdimage.ubuntu.com/kubuntu/releases/26.04/release/SHA256SUMS", r"kubuntu-26\.04.*-desktop-amd64\.iso")),
 ("opensuse", "openSUSE Tumbleweed", "Toujours à jour, avec le bureau KDE", "linux", 4, 30, "uefi", ("somme", "https://download.opensuse.org/tumbleweed/iso/openSUSE-Tumbleweed-KDE-Live-x86_64-Current.iso.sha256")),
 ("alpine", "Alpine", "Minuscule, en lignes de commande", "linux", 1, 8, "bios", ("alpine", "https://dl-cdn.alpinelinux.org/alpine/latest-stable/releases/x86_64/latest-releases.yaml", "alpine-standard")),
 ("haiku", "Haiku", "Ni Windows ni Linux : la suite de BeOS", "autre", 2, 16, "bios", ("haiku", "https://www.haiku-os.org/get-haiku/")),
 ("djetos", "DjetOS", "Une seconde copie de DjetOS, pour essayer sans risque", "linux", 4, 30, "uefi", ("github", "https://api.github.com/repos/DjetDZ/DjetOS/releases/latest", r"DjetOS-[\d.]+\.iso")))
WINDOWS = "https://www.microsoft.com/software-download/windows11"
class Souci(Exception): pass
def lire(f, d):
    try: x = json.load(open(f, encoding="utf-8")); return x if type(x) is type(d) else d
    except (OSError, ValueError): return d
def ecrire(f, x): os.makedirs(os.path.dirname(f), exist_ok=True); open(f + "~", "w", encoding="utf-8").write(json.dumps(x, ensure_ascii=False)); os.replace(f + "~", f)
def run(*c, t=600): return subprocess.run(c, capture_output=True, text=True, timeout=t)
def pret(): return bool(shutil.which(QEMU) and shutil.which("qemu-img") and os.path.exists(OVMF) and shutil.which("mformat") and glob.glob("/usr/lib/*/girepository-1.0/SpiceClientGtk-3.0.typelib"))
def acceleration():
    """« ok », « bios » : à activer dans les réglages de la carte mère, « droits », ou « non »"""
    if os.access("/dev/kvm", os.R_OK | os.W_OK): return "ok"
    if os.path.exists("/dev/kvm"): return "droits"
    try: return "bios" if re.search(r"^flags.*\b(vmx|svm)\b", open("/proc/cpuinfo").read(), re.M) else "non"
    except OSError: return "non"
def memoire():
    """(total, libre) en Go"""
    m = dict(re.findall(r"^(\w+):\s+(\d+)", open("/proc/meminfo").read(), re.M)); return int(m["MemTotal"]) / 2 ** 20, int(m.get("MemAvailable", 0)) / 2 ** 20
def ressources(conseil):
    """mémoire (Mo) et cœurs : ce que le système aime, sans étouffer DjetOS"""
    t = memoire()[0]; return max(512, int(min(conseil, max(t / 2, t - 3)) * 1024) // 256 * 256), min(4, max(2, (os.cpu_count() or 2) // 2), os.cpu_count() or 1)
# --- trouver la dernière version, et l'empreinte annoncée par le site officiel
def page(u, n=8 << 20):
    if not u.startswith("https://"): raise Souci("adresse")
    for attente in (4, 0):          # un site encombré répond souvent au second essai
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "DjetOS"}), timeout=30) as r: return r.read(n).decode("utf-8", "replace")
        except urllib.error.HTTPError as x:
            if x.code in (403, 404, 410): raise Souci("introuvable")
        except (OSError, ValueError): pass
        time.sleep(attente)
    raise Souci("reseau")
def _num(s): m = re.search(r"\d+(?:\.\d+)*", s); return [int(x) for x in m[0].split(".")] if m else []      # « 26.04 », puis « 26.04.1 », puis « 26.04.10 »
def sommes(t, motif):
    """(empreinte, nom) dans un fichier de sommes, la version la plus haute si plusieurs conviennent"""
    L = [(h, n) for h, n in re.findall(r"^([0-9a-fA-F]{64})\s+\*?(?:\./)?(\S+)\s*$", t, re.M) if re.fullmatch(motif, n)]
    if not L: raise Souci("introuvable")
    return max(L, key=lambda x: _num(x[1]))
def derniere(s, lis=page):
    """(adresse, empreinte, nom du fichier) pour une source du catalogue"""
    k, u = s[0], s[1]; b = u.rsplit("/", 1)[0] + "/"
    if k == "sommes": h, n = sommes(lis(u), s[2]); return b + n, h.lower(), n
    if k == "somme": h, n = sommes(lis(u), r"[\w.-]+\.iso"); return b + n, h.lower(), n
    if k == "dernier":
        V = re.findall(s[2], lis(u))
        if not V: raise Souci("introuvable")
        c = u + s[3].replace("{v}", max(V, key=_num)); h, n = sommes(lis(c), s[4]); return c.rsplit("/", 1)[0] + "/" + n, h.lower(), n
    if k == "fedora":
        L = [x for x in json.loads(lis(u)) if x.get("arch") == "x86_64" and x.get("variant") == s[2] and str(x.get("link", "")).endswith(".iso") and str(x.get("version", "")).isdigit() and re.fullmatch(r"[0-9a-f]{64}", str(x.get("sha256")))]
        if not L: raise Souci("introuvable")
        x = max(L, key=lambda x: int(x["version"])); return x["link"], x["sha256"], x["link"].rsplit("/", 1)[1]
    if k == "alpine":
        for m in re.split(r"^-\s*$|^- ", lis(u), flags=re.M):
            d = dict(re.findall(r"^\s*(\w+):\s*\"?([^\s\"]+)", m, re.M))
            if d.get("flavor") == s[2] and d.get("file", "").endswith(".iso") and re.fullmatch(r"[0-9a-f]{64}", d.get("sha256", "")): return b + d["file"], d["sha256"], d["file"]
    if k == "haiku":
        t = lis(u); L = re.findall(r"\b([0-9a-f]{64})\b[^0-9a-zA-Z]+(haiku-r\d+(?:beta\d+)?-x86_64-anyboot\.iso)\b", re.sub(r"<[^>]+>", " ", t))
        m = L and re.search(r"https://[\w./-]+/" + re.escape(L[0][1]) + r"(?![\w.])", t)      # le premier miroir de la page ; la somme vient du site officiel
        if m: return m[0], *L[0]
    if k == "github":
        try: t = lis(u)
        except Souci as x: raise Souci("pasencore") if str(x) == "introuvable" else x
        for a in json.loads(t).get("assets", []):
            if re.fullmatch(s[2], a["name"]) and str(a.get("digest", "")).startswith("sha256:"): return a["browser_download_url"], a["digest"][7:], a["name"]
    raise Souci("introuvable")
def telecharge(u, h, n, dit=lambda fait, total: None, stop=threading.Event()):
    """reprend là où ça s'était arrêté, puis vérifie ; rend le chemin de l'image"""
    os.makedirs(IMG, exist_ok=True); n = os.path.basename(n); f = f"{IMG}/{n}"; p = f + ".partiel"
    if os.path.exists(f): return f
    if not u.startswith("https://"): raise Souci("adresse")
    v = open(p + ".verrou", "w")
    try: fcntl.flock(v, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: raise Souci("encours")
    for essai in range(6):
        a = os.path.getsize(p) if os.path.exists(p) else 0
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "DjetOS", **({"Range": f"bytes={a}-"} if a else {})}), timeout=60) as r:
                if a and r.status != 206: a = 0
                t = a + int(r.headers.get("Content-Length") or 0)
                if shutil.disk_usage(IMG).free < t - a + 2 * Go: raise Souci("place")
                with open(p, "r+b" if a else "wb") as s:
                    s.seek(a)
                    while True:
                        if stop.is_set(): raise Souci("arret")
                        b = r.read(1 << 18)
                        if not b: break
                        s.write(b); a += len(b); dit(a, t)
                if a >= t: break
        except urllib.error.HTTPError as x:
            if x.code == 416: break
            if x.code in (403, 404): raise Souci("introuvable")
            time.sleep(2 + essai)
        except (OSError, ValueError): time.sleep(2 + essai)
    else: raise Souci("reseau")
    x = hashlib.sha256()
    with open(p, "rb") as s:
        for b in iter(lambda: s.read(1 << 20), b""):
            x.update(b)
            if stop.is_set(): raise Souci("arret")
    if x.hexdigest() != h: os.remove(p); raise Souci("empreinte")
    os.replace(p, f); os.remove(p + ".verrou"); return f
def images(): return sorted((f for f in glob.glob(glob.escape(IMG) + "/*.iso")), key=os.path.getmtime, reverse=True)
def servent(f): return [l["nom"] for l in tous() if l.get("iso") == f]
# --- les labos
def tous(): return sorted((l for l in (lire(f, {}) for f in glob.glob(glob.escape(DOS) + "/l-*/labo.json")) if re.fullmatch(r"l-[0-9a-f]{8}", str(l.get("id")))), key=lambda l: -l.get("vu", 0))
def ici(l): return f"{DOS}/{l['id']}"
def garde(l): ecrire(ici(l) + "/labo.json", l)
def img(*c, t=3600):
    r = run("qemu-img", *c, t=t)
    if r.returncode: raise Souci("image")
    return r.stdout
def cree(nom, famille="linux", iso="", ram=4096, coeurs=2, disque=30, firmware="uefi", oublie=False, source=""):
    l = {"id": "l-" + secrets.token_hex(4), "nom": nom.strip()[:60] or "Labo", "famille": famille, "iso": iso, "ram": ram, "coeurs": coeurs, "disque": disque, "firmware": firmware, "oublie": oublie, "reseau": True, "presse": False, "pose": False, "vu": int(time.time())}; d = ici(l); os.makedirs(d, 0o700)
    try: importe(source, d + "/disque.qcow2") if source else img("create", "-q", "-f", "qcow2", d + "/disque.qcow2", f"{disque}G"); vars_(l); garde(l); iso and vive(l); return l
    except BaseException: shutil.rmtree(d, True); raise
def vars_(l): f = ici(l) + "/vars.fd"; l["firmware"] == "bios" or os.path.exists(f) or shutil.copyfile(f"{OVMF}/OVMF_VARS_4M{'.ms' if l['firmware'] == 'uefi-sur' else ''}.fd", f)      # en brut : avec un autre format, QEMU se fige si on l'arrête pendant l'allumage
FORMATS = {".qcow2": "qcow2", ".vdi": "vdi", ".vmdk": "vmdk", ".vhd": "vpc", ".vhdx": "vhdx", ".img": "raw", ".raw": "raw", ".ova": "ova"}
def importe(f, sortie):
    """copie le disque d'une autre machine virtuelle ; un disque qui en désigne un autre est refusé, il pourrait faire lire n'importe quel fichier"""
    e = FORMATS.get(os.path.splitext(f)[1].lower()); tmp = None
    if not e: raise Souci("format")
    try:
        if e == "ova":
            with tarfile.open(f) as t:
                m = next((m for m in t if m.isfile() and m.name.lower().endswith(".vmdk")), None)
                if not m: raise Souci("format")
                if shutil.disk_usage(os.path.dirname(sortie)).free < m.size * 2 + 2 * Go: raise Souci("place")
                tmp = os.path.dirname(sortie) + "/import.vmdk"
                with open(tmp, "wb") as s: shutil.copyfileobj(t.extractfile(m), s)
            f, e = tmp, "vmdk"
        i = json.loads(img("info", "-f", e, "--output=json", f)); x = i.get("format-specific", {}).get("data", {})
        if i.get("backing-filename") or x.get("data-file") or any(os.path.realpath(y.get("filename", f)) != os.path.realpath(f) for y in x.get("extents", [])): raise Souci("format")
        if shutil.disk_usage(os.path.dirname(sortie)).free < i.get("actual-size", 0) + 2 * Go: raise Souci("place")
        img("convert", "-f", e, "-O", "qcow2", f, sortie, t=4 * 3600)
    except (tarfile.TarError, OSError, KeyError, ValueError): raise Souci("format")
    finally: tmp and os.path.exists(tmp) and os.remove(tmp)
def taille(l): return sum(os.stat(f).st_blocks * 512 for f in glob.glob(glob.escape(ici(l)) + "/**", recursive=True) if os.path.isfile(f))
def efface(l):
    if en_marche(l): raise Souci("marche")
    shutil.rmtree(ici(l))
def copie(l, nom):
    if en_marche(l): raise Souci("marche")
    if shutil.disk_usage(DOS).free < taille(l) + 2 * Go: raise Souci("place")
    n = {**l, "id": "l-" + secrets.token_hex(4), "nom": nom.strip()[:60] or l["nom"], "vu": int(time.time())}; r = run("cp", "-a", "--reflink=auto", "--sparse=always", ici(l), ici(n), t=4 * 3600)
    if r.returncode: shutil.rmtree(ici(n), True); raise Souci("place")
    garde(n); return n
# --- parler à la machine
def prise(l, q="qmp"): return f"{ici(l)}/{q}"
class Qmp:
    def __init__(self, l):
        self.vive = os.path.exists(ici(l) + "/vive.qcow2"); self.s = socket.socket(socket.AF_UNIX); self.s.settimeout(300)
        try: self.s.connect(prise(l)); self.f = self.s.makefile("rw"); self.f.readline(); self("qmp_capabilities")
        except OSError: self.s.close(); raise Souci("eteint")
    def __enter__(self): return self
    def __exit__(self, *_): self.f.close(); self.s.close()      # sans fermer « f », la prise reste prise et la connexion suivante attend
    def __call__(self, c, **a):
        try:
            self.f.write(json.dumps({"execute": c, **({"arguments": {k.replace("_", "-"): v for k, v in a.items()}} if a else {})}) + "\n"); self.f.flush()
            while True:
                x = self.f.readline()
                if not x: raise Souci("eteint")
                r = json.loads(x)
                if "error" in r: raise Souci("machine : " + str(r["error"].get("desc"))[:200])
                if "return" in r: return r["return"]
        except (OSError, ValueError): raise Souci("eteint")
    def photo(self, quoi, nom):
        """quoi : save, load ou delete ; la mémoire et le disque du labo, sous ce nom"""
        j = "photo" + secrets.token_hex(3); self("snapshot-" + quoi, **{"job-id": j, "tag": nom, "devices": ["disque", *(["image"] if self.vive else [])], **({} if quoi == "delete" else {"vmstate": "disque"})})
        while True:
            x = next(x for x in self("query-jobs") if x["id"] == j)
            if x["status"] == "concluded": break
            time.sleep(.1)
        self("job-dismiss", id=j)
        if x.get("error"): raise Souci("machine : " + x["error"][:200])
def en_marche(l):
    try:
        with Qmp(l) as q: q("query-status"); return True
    except Souci: return False
def vive(l):
    """Haiku ne voit pas les lecteurs de CD en USB, et son image veut être une clé où il peut écrire : ce qu'il y écrit va à part, dans le labo"""
    if "haiku" not in os.path.basename(l["iso"]).lower(): return ""
    v = ici(l) + "/vive.qcow2"; os.path.exists(v) or img("create", "-q", "-f", "qcow2", "-F", "raw", "-b", l["iso"], v); return v
def disques(l): return [d for d in (ici(l) + "/disque.qcow2", ici(l) + "/vive.qcow2") if os.path.exists(d)]
def vierge(d):
    """rien n'est encore installé sur ce disque : son premier secteur est vide"""
    s = d + ".debut"
    try: img("dd", "-f", "qcow2", "-O", "raw", "bs=512", "count=1", "if=" + d, "of=" + s); return not any(open(s, "rb").read(512))
    except (Souci, OSError): return False
    finally: os.path.exists(s) and os.remove(s)
def commande(l, kvm=None, reprise=""):
    """la ligne de commande de QEMU : bac à sable, pas de micro, pas d'accès aux fichiers de DjetOS"""
    d = ici(l); kvm = acceleration() == "ok" if kvm is None else kvm; w, x = l["famille"] == "windows", l["famille"] == "linux"; sur = l["firmware"] == "uefi-sur"; disque = d + ("/oubli.qcow2" if l["oublie"] else "/disque.qcow2")
    c = [QEMU, "-name", l["nom"].replace(",", " "), "-machine", f"q35,accel={'kvm' if kvm else 'tcg'},vmport=off" + (",smm=on" if sur else ""), "-cpu", ("host" + (",hv_relaxed,hv_vapic,hv_spinlocks=0x1fff,hv_time" if w else "")) if kvm else "max", "-smp", str(l["coeurs"]), "-m", str(l["ram"]), "-nodefaults", "-no-user-config", "-sandbox", "on,obsolete=deny,elevateprivileges=deny,spawn=deny,resourcecontrol=deny", "-display", "none", "-rtc", "base=localtime" if w else "base=utc", "-global", "ICH9-LPC.disable_s3=1", "-qmp", f"unix:{prise(l)},server=on,wait=off", "-pidfile", d + "/pid"]
    if not kvm: c += ["-accel", "tcg,tb-size=256"]; i = c.index("-machine") + 1; c[i] = c[i].replace(",accel=tcg", "")
    if l["firmware"] != "bios": c += ["-global", "driver=cfi.pflash01,property=secure,value=on"] * sur + ["-drive", f"if=pflash,unit=0,format=raw,readonly=on,file={OVMF}/OVMF_CODE_4M{'.ms' if sur else ''}.fd", "-drive", f"if=pflash,unit=1,format=raw,file={d}/vars.fd"]
    c += ["-device", "ich9-ahci,id=sata", "-device", "qemu-xhci,id=usb", "-device", "usb-tablet,bus=usb.0", "-device", "virtio-rng-pci", "-blockdev", json.dumps({"driver": "qcow2", "node-name": "disque", "discard": "unmap", "file": {"driver": "file", "filename": disque}}), "-device", ("virtio-blk-pci,drive=disque" if x else "ide-hd,bus=sata.0,drive=disque") + ",bootindex=2"]
    # le lecteur est en USB : en SATA, QEMU se fige si on met de côté pendant que le système démarre dessus
    if l["iso"] and os.path.exists(l["iso"]):
        v = vive(l); c += ["-blockdev", json.dumps({"driver": "qcow2", "node-name": "image", "file": {"driver": "file", "filename": v}} if v else {"driver": "raw", "node-name": "image", "read-only": True, "file": {"driver": "file", "filename": l["iso"]}})]
        c += ["-device", "usb-storage,bus=usb.0,drive=image"] if v else ["-device", "usb-bot,id=lecteur,bus=usb.0", "-device", "scsi-cd,bus=lecteur.0,drive=image"]; c[-1] += ",bootindex=" + ("1" if l.get("depuis_image") or v and vierge(disque) else "3")      # un vieux PC n'essaie qu'un disque : tant que celui du labo est vierge, la clé passe devant
    c += ["-device", "virtio-vga" if x else "qxl-vga" if w else "VGA", "-spice", f"unix=on,addr={prise(l, 'spice')},disable-ticketing=on,agent-mouse=off,image-compression=off,seamless-migration=off,disable-agent-file-xfer=on", "-device", "virtio-serial-pci", "-chardev", "spicevmc,id=agent,name=vdagent", "-device", "virtserialport,chardev=agent,name=com.redhat.spice.0", "-audiodev", "spice,id=son", "-device", "ich9-intel-hda", "-device", "hda-output,audiodev=son"]
    c += ["-netdev", "user,id=net", "-device", ("virtio-net-pci" if x else "e1000e") + ",netdev=net,id=carte" + (",romfile=" if l["firmware"] != "bios" else "")]
    if sur: c += ["-chardev", f"socket,id=puce,path={prise(l, 'tpm')}", "-tpmdev", "emulator,id=tpm,chardev=puce", "-device", "tpm-crb,tpmdev=tpm"]
    return c + ["-S"] * bool(reprise)
def demarre(l, photo=""):
    """allume le labo ; revient quand il répond"""
    if en_marche(l): return
    d = ici(l); [os.path.lexists(p) and os.remove(p) for p in (prise(l), prise(l, "spice"), prise(l, "tpm"))]; pose = "pose" if l["pose"] else photo
    if memoire()[1] * 1024 < l["ram"] + 300: raise Souci("memoire")
    if shutil.disk_usage(d).free < 3 * Go: raise Souci("place")
    if l["oublie"] and not l["pose"]: img("create", "-q", "-f", "qcow2", "-F", "qcow2", "-b", d + "/disque.qcow2", d + "/oubli.qcow2")
    vars_(l); log = open(d + "/journal", "w")
    if l["firmware"] == "uefi-sur":
        os.makedirs(d + "/puce", 0o700, True); subprocess.Popen(["swtpm", "socket", "--tpm2", "--terminate", "--tpmstate", f"dir={d}/puce", "--ctrl", f"type=unixio,path={prise(l, 'tpm')}"], start_new_session=True, stdin=subprocess.DEVNULL, stdout=log, stderr=log)
        for _ in range(50): 
            if os.path.exists(prise(l, "tpm")): break
            time.sleep(.1)
    os.umask(0o077); p = subprocess.Popen(commande(l, reprise=pose), start_new_session=True, stdin=subprocess.DEVNULL, stdout=log, stderr=log, cwd=d)
    for _ in range(600):
        if p.poll() is not None: raise Souci("machine : " + open(d + "/journal", errors="replace").read().strip()[-300:])
        if en_marche(l): break
        time.sleep(.1)
    threading.Thread(target=p.wait, daemon=True).start()
    with Qmp(l) as q:
        if pose:
            try: q.photo("load", pose)
            except Souci: q("quit"); raise
        l["reseau"] or q("set_link", name="carte", up=False)
        pose and q("cont")
        if l["pose"]: q.photo("delete", "pose")
    l.update(pose=False, vu=int(time.time())); garde(l)
def attend_arret(l, s=30):
    f = time.time() + s
    while time.time() < f:
        if not en_marche(l) and not os.path.exists(ici(l) + "/pid"): return True      # QEMU efface « pid » en tout dernier
        time.sleep(.3)
    return False
def range_apres(l):
    """après l'extinction : ce qui devait être oublié l'est"""
    if not en_marche(l) and not l["pose"] and os.path.exists(ici(l) + "/oubli.qcow2"): [os.path.exists(x) and os.remove(x) for x in (ici(l) + "/oubli.qcow2", ici(l) + "/vive.qcow2")]
def bouton(l):
    with Qmp(l) as q: q("system_powerdown")
def coupe(l):
    try:
        with Qmp(l) as q: q("quit")
    except Souci: pass
    attend_arret(l); range_apres(l)
def redemarre(l):
    with Qmp(l) as q: q("system_reset")
def met_de_cote(l):
    """garde tout en l'état, fenêtres ouvertes comprises, et rend la mémoire"""
    if os.path.exists(ici(l) + "/cle.img"): raise Souci("cle")
    if shutil.disk_usage(DOS).free < l["ram"] * (1 << 20) + 2 * Go: raise Souci("place")
    with Qmp(l) as q:
        q("stop")
        try: q.photo("save", "pose")
        except Souci: q("cont"); raise
        l["pose"] = True; garde(l)
        try: q("quit")
        except Souci: pass
    attend_arret(l)
def reseau(l, oui):
    if en_marche(l):
        with Qmp(l) as q: q("set_link", name="carte", up=bool(oui))
    l["reseau"] = bool(oui); garde(l)
# --- les photos : revenir en arrière
def photos(l):
    """[(nom, date, avec la mémoire)], la plus récente d'abord"""
    i = json.loads(img("info", "-U", "--output=json", ici(l) + "/disque.qcow2")); return sorted(((s["name"], s["date-sec"], s["vm-state-size"] > 0) for s in i.get("snapshots", []) if s["name"] != "pose"), key=lambda s: -s[1])
def nom_photo(l): n = time.strftime("photo-%Y%m%d-%H%M%S"); return n
PUISSANCE = ("ram", "coeurs", "iso", "depuis_image", "firmware")      # une photo prise en marche ne se rouvre que sur la même machine
def photographie(l):
    if l["oublie"]: raise Souci("oublie")
    if l["pose"]: raise Souci("pose")
    n = nom_photo(l)
    if en_marche(l):
        if os.path.exists(ici(l) + "/cle.img"): raise Souci("cle")
        with Qmp(l) as q: q.photo("save", n)
        l.setdefault("photos", {})[n] = {k: l.get(k) for k in PUISSANCE}; garde(l)
    else:
        [img("snapshot", "-c", n, d) for d in disques(l)]; v = ici(l) + "/vars.fd"; os.path.exists(v) and shutil.copyfile(v, f"{ici(l)}/{n}.fd")
    return n
def revient(l, n):
    if en_marche(l): raise Souci("marche")
    p = next((p for p in photos(l) if p[0] == n), None)
    if not p: raise Souci("image")
    l["pose"] and [run("qemu-img", "snapshot", "-d", "pose", d) for d in disques(l)]; l["pose"] = False; garde(l)
    if p[2]: l.update(l.get("photos", {}).get(n, {})); return demarre(l, n)      # une photo prise en marche rend aussi les fenêtres ouvertes
    [img("snapshot", "-a", n, d) for d in disques(l)]; v = f"{ici(l)}/{n}.fd"; os.path.exists(v) and shutil.copyfile(v, ici(l) + "/vars.fd")
def oublie_photo(l, n):
    l.get("photos", {}).pop(n, None) and garde(l)
    if en_marche(l):
        with Qmp(l) as q: q.photo("delete", n)
    else: [run("qemu-img", "snapshot", "-d", n, d) for d in disques(l)]
    os.path.exists(f"{ici(l)}/{n}.fd") and os.remove(f"{ici(l)}/{n}.fd")
# --- la clé d'échange : une fausse clé USB, que tous les systèmes savent lire
def nom_fat(n): return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", n).strip(". ")[-120:] or "fichier"
def mt(*c):
    r = subprocess.run(c, capture_output=True, text=True, errors="replace", timeout=3600, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8", "MTOOLS_SKIP_CHECK": "1", "HOME": "/nonexistent"})
    if r.returncode: raise Souci("cle")
    return r.stdout
def branche(l, fichiers=()):
    """prépare la clé avec ces fichiers et la branche dans le labo"""
    f = ici(l) + "/cle.img"; F = [x for x in fichiers if os.path.isfile(x)]; T = sum(os.path.getsize(x) for x in F)
    if os.path.exists(f): raise Souci("cle")
    if any(os.path.getsize(x) >= 4 * Go - 1 for x in F): raise Souci("gros")
    if shutil.disk_usage(ici(l)).free < T + 3 * Go: raise Souci("place")
    n = max(Go, int(T * 1.1) + Go // 2) // 512
    try:
        with open(f, "wb") as s: s.truncate(n * 512)
        mt("mformat", "-F", "-i", f, "-T", str(n), "-h", "64", "-s", "32", "-v", "ECHANGE", "::"); P = set(); A = {}
        for x in F:
            y = nom_fat(os.path.basename(x)); b, e = os.path.splitext(y); i = 1
            while y.lower() in P: i += 1; y = f"{b} ({i}){e}"
            P.add(y.lower()); A[y] = [os.path.getsize(x), int(os.path.getmtime(x))]; mt("mcopy", "-m", "-i", f, x, "::" + y)
        ecrire(ici(l) + "/cle.json", A)
        with Qmp(l) as q: q("blockdev-add", **{"driver": "raw", "node-name": "cle", "file": {"driver": "file", "filename": f}}); q("device_add", driver="usb-storage", bus="usb.0", drive="cle", id="cleusb", removable=True)
    except BaseException: os.path.exists(f) and os.remove(f); raise
def reprend(l, vers=None):
    """débranche la clé et range ce qui est nouveau dans Documents / Labo ; rend (dossier, noms)"""
    f = ici(l) + "/cle.img"
    if not os.path.exists(f): return None, []
    try:
        with Qmp(l) as q:
            q("device_del", id="cleusb")
            for _ in range(60):
                time.sleep(.25)
                try: q("blockdev-del", node_name="cle"); break
                except Souci as x:
                    if str(x) == "eteint": raise
    except Souci: pass      # la machine est éteinte : la clé est déjà libre
    if not vers: d = run("xdg-user-dir", "DOCUMENTS").stdout.strip(); vers = os.path.join(d if d and d != H else H + "/Documents", "Labo", nom_fat(l["nom"]))
    t = f"{ici(l)}/sas"; shutil.rmtree(t, True); os.makedirs(t); avant = lire(ici(l) + "/cle.json", {}); N = []; noms = {k.lower(): k for k in avant}      # mcopy rend « été.txt » en « ÉtÉ.txt » : on reprend le nom de départ
    try: mt("mcopy", "-s", "-m", "-n", "-Q", "-i", f, "::", t)
    except Souci: pass      # ce qui a pu être lu est gardé
    for d, S, L in os.walk(t):
        S[:] = [s for s in S if s not in ("System Volume Information", ".Trashes", ".fseventsd", ".Spotlight-V100") and not s.startswith(".Trash-")]
        for x in L:
            p = os.path.join(d, x); r = os.path.relpath(p, t); r = noms.get(r.lower(), r); st = os.lstat(p)
            if os.path.islink(p) or x.startswith("._") or r in avant and avant[r][0] == st.st_size and abs(avant[r][1] - st.st_mtime) < 3: continue
            c = os.path.join(vers, r); os.makedirs(os.path.dirname(c), exist_ok=True); b, e = os.path.splitext(c); i = 1
            while os.path.lexists(c): i += 1; c = f"{b} ({i}){e}"
            shutil.move(p, c); os.chmod(c, 0o644); N.append(os.path.relpath(c, vers))
    shutil.rmtree(t, True); os.remove(f); os.path.exists(ici(l) + "/cle.json") and os.remove(ici(l) + "/cle.json"); return vers, sorted(N)
