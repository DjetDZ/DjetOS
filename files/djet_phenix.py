"""Le phénix : tout le PC de l'utilisateur dans une capsule chiffrée, pour le retrouver sur un autre. Moteur : restic."""
import glob, json, os, re, secrets, shutil, sqlite3, subprocess, tempfile, time
H = os.path.expanduser("~"); NOM = "Phenix DjetOS"; CONF = f"{H}/.config/djetos/phenix.json"; CLE = f"{H}/.config/djetos/phenix.cle"; FICHE = f"{H}/.local/share/djetos/phenix/fiche.json"; TMP = f"{H}/.phenix-retour"
BASE = "/usr/share/djetos/paquets-base.txt"
class Erreur(Exception): pass
# ce qui se retélécharge ou n'a de sens que sur ce PC
EXCLUS = [".cache", ".phenix-retour", ".phenix-avant", ".local/share/Trash", ".local/share/flatpak", ".local/share/gvfs-metadata", ".local/share/djetos-ia", ".local/share/djetos-voix", ".local/share/baloo", ".var/app/*/cache", ".config/pulse", ".config/djetos/phenix.cle", ".Xauthority", ".ICEauthority", ".xsession-errors*", ".dbus", ".steam", ".local/share/Steam", ".var/app/com.valvesoftware.Steam/.local/share/Steam/steamapps", ".local/share/djetos/nuee", ".local/state/syncthing", ".config/syncthing", ".config/kdeconnect", ".npm", ".cargo/registry", ".wine/drive_c/windows", "**/node_modules", "**/__pycache__", ".mozilla/firefox/*/cache2", ".config/*/Cache", ".config/*/Code Cache", ".config/*/GPUCache"]
def conf(**k):
    try: c = json.load(open(CONF))
    except (OSError, ValueError): c = {}
    if k: c.update(k); os.makedirs(os.path.dirname(CONF), exist_ok=True); json.dump(c, open(CONF + ".n", "w")); os.replace(CONF + ".n", CONF)
    return c
def phrase(): A = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"; return "-".join("".join(secrets.choice(A) for _ in range(5)) for _ in range(5))   # 125 bits, sans 0 O 1 I
def nettoie(p): q = re.sub(r"[\s-]", "", p).upper().replace("0", "O").replace("1", "I"); return "-".join(q[i:i + 5] for i in range(0, 25, 5)) if re.fullmatch(r"[A-Z0-9]{25}", re.sub(r"[\s-]", "", p).upper()) else p.strip()
def garde_cle(p):
    os.makedirs(os.path.dirname(CLE), exist_ok=True); f = os.open(CLE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600); os.write(f, p.encode()); os.close(f)
def capsule(d): return d if os.path.basename(d.rstrip("/")) == NOM else os.path.join(d, NOM)
def est_capsule(d): return os.path.isfile(os.path.join(d, "config")) and os.path.isdir(os.path.join(d, "snapshots"))
def fermee(d): c, x = os.path.join(d, "config"), os.path.join(d, "data"); return os.path.isdir(d) and not (os.access(d, os.R_OK | os.X_OK | os.W_OK) and (not os.path.exists(c) or os.access(c, os.R_OK)) and (not os.path.exists(x) or os.access(x, os.W_OK | os.X_OK)))   # faite sous un autre compte
def trouve():
    """les capsules visibles : disques branchés et dossiers partagés"""
    u = os.environ.get("USER") or os.path.basename(H); r = []
    for m in (f"/run/media/{u}/*", f"/media/{u}/*", "/mnt/*", f"{H}/Nu*", f"/run/user/{os.getuid()}/gvfs/*"):
        for d in glob.glob(m):
            for c in (os.path.join(d, NOM), *glob.glob(os.path.join(glob.escape(d), "*", NOM))):
                if (est_capsule(c) or fermee(c)) and c not in r: r.append(c)
    return r
def restic(c, *a, cle=None, suivi=None, ok=(0,)):
    """lance restic ; le mot de passe passe par un fichier, jamais par la ligne de commande"""
    f = None
    if cle is not None: f = tempfile.NamedTemporaryFile("w", dir=os.environ.get("XDG_RUNTIME_DIR") or None, delete=False); f.write(cle); f.close()
    try:
        p = subprocess.Popen(["nice", "-n", "15", "ionice", "-c", "3", "restic", "-r", c, "--password-file", f.name if f else CLE, "--cache-dir", f"{H}/.cache/restic", "--json", *a], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace", env={**os.environ, "RESTIC_PROGRESS_FPS": "2"}); L = []
        import threading; e = []; t = threading.Thread(target=lambda: e.append(p.stderr.read())); t.start()
        for l in p.stdout:
            if suivi and '"message_type":"status"' in l:
                try: suivi(json.loads(l).get("percent_done", 0))
                except ValueError: pass
            else: L.append(l)
        p.wait(); t.join(); e = e[0]
    finally: f and os.remove(f.name)
    if p.returncode not in ok:
        if "wrong password" in e: raise Erreur("cle")
        if "no space left" in e.lower(): raise Erreur("place")
        raise Erreur((e.strip().splitlines() or ["restic"])[-1][:300])
    return "".join(L)
# --- la fiche : logiciels et Wi-Fi
def _sort(*c):
    try: return subprocess.run(c, capture_output=True, text=True, timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired): return ""
def fiche():
    try: base = set(open(BASE).read().split())
    except OSError: base = set()
    d = dict(version=1, date=time.time(), pc=os.uname().nodename, maison=H, paquets=sorted(p for p in _sort("apt-mark", "showmanual").split() if p not in base and base and not re.match(r"linux-(?:image|headers|modules|generic)|djetos$|nvidia|grub|shim", p)), flatpak=sorted(set(_sort("flatpak", "list", "--app", "--columns=application").split())), wifi=[])
    for l in _sort("nmcli", "-t", "-f", "UUID,TYPE", "con", "show").splitlines():
        u, _, t = l.partition(":")
        if t != "802-11-wireless": continue
        g = lambda k: _sort("nmcli", "-s", "-g", k, "con", "show", u).strip().replace("\\:", ":"); s, k, m = g("802-11-wireless.ssid"), g("802-11-wireless-security.psk"), g("802-11-wireless-security.key-mgmt")
        if s and (k or not m): d["wifi"].append(dict(ssid=s, cle=k, genre=m))
    os.makedirs(os.path.dirname(FICHE), mode=0o700, exist_ok=True); f = os.open(FICHE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600); os.write(f, json.dumps(d, ensure_ascii=False).encode()); os.close(f); return d
# --- mettre à l'abri
def creer(d, cle):
    c = capsule(d)
    if est_capsule(c): restic(c, "cat", "config", cle=cle)   # la capsule existe : la clé doit l'ouvrir
    else:
        if os.path.isdir(c) and os.listdir(c): raise Erreur("dossier")
        os.makedirs(c, exist_ok=True); restic(c, "init", cle=cle)
    garde_cle(cle); conf(capsule=c); return c
def sauver(suivi=lambda f: None):
    """une copie de plus : seul ce qui a changé prend de la place"""
    c = conf().get("capsule")
    if not c or not os.path.exists(CLE): raise Erreur("absent")
    if not est_capsule(c): raise Erreur("debranche")
    fiche(); restic(c, "unlock"); x = [z for e in EXCLUS for z in ("--exclude", f"{H}/{e}" if not e.startswith("**") else e)]
    if os.path.realpath(c).startswith(os.path.realpath(H) + "/"): x += ["--exclude", c]
    o = restic(c, "backup", H, "--one-file-system", "--exclude-caches", "--host", os.uname().nodename, "--tag", "phenix", *x, suivi=suivi, ok=(0, 3)); r = next((json.loads(l) for l in reversed(o.splitlines()) if '"summary"' in l), {})   # 3 : des fichiers illisibles, le reste est sauvé
    restic(c, "forget", "--tag", "phenix", "--group-by", "host", "--keep-last", "3", "--keep-daily", "7", "--keep-weekly", "5", "--keep-monthly", "12", "--keep-yearly", "5")
    k = conf(); n = k.get("passes", 0) + 1
    if n % 7 == 0: restic(c, "prune"); restic(c, "check", "--read-data-subset", "3%"); conf(verifie=time.time())
    os.sync(); conf(date=time.time(), passes=n, fichiers=r.get("total_files_processed", 0), octets=r.get("total_bytes_processed", 0), ajoute=r.get("data_added", 0)); return r
def copies(c, cle=None):
    """[{id, date, pc, maison}] de la plus récente à la plus ancienne"""
    r = [dict(id=s["id"], date=s["time"][:16].replace("T", " "), pc=s["hostname"], maison=s["paths"][0], t=s["time"]) for s in json.loads(restic(c, "snapshots", "--tag", "phenix", cle=cle) or "[]") or []]; return sorted(r, key=lambda s: s["t"], reverse=True)
def lire_fiche(c, s, cle=None):
    try: return json.loads(subprocess_sans_json(c, s["id"], s["maison"] + "/.local/share/djetos/phenix/fiche.json", cle))
    except (ValueError, Erreur): return dict(paquets=[], flatpak=[], wifi=[], pc=s["pc"], maison=s["maison"])
def subprocess_sans_json(c, i, f, cle): return restic(c, "dump", i, f, cle=cle)
def cherche(c, mots, cle=None):
    """retrouve un fichier perdu dans toutes les copies : [(copie, chemin, taille, date)], la plus récente version d'abord"""
    motif = "*" + re.sub(r"[\[\]\\*?]", "?", mots.strip()) + "*"; o = json.loads(restic(c, "find", "--ignore-case", motif, cle=cle) or "[]") or []; S = {s["id"]: s for s in copies(c, cle)}; r = {}
    for b in o:
        s = S.get(b["snapshot"]) or next((v for k, v in S.items() if k.startswith(b["snapshot"])), None)
        for m in b.get("matches", []):
            if s and m.get("type") == "file": k = (m["path"], m.get("mtime", "")[:19]); r[k] = max(r.get(k, (s["t"], s["id"], 0)), (s["t"], s["id"], m.get("size", 0)))
    return [dict(copie=i, chemin=p, date=t.replace("T", " ")[:16], taille=z) for (p, t), (_, i, z) in sorted(r.items(), key=lambda x: x[0][1], reverse=True)][:200]
def libre(p, mot="retrouvé"):
    if not os.path.lexists(p): return p
    a, e = os.path.splitext(p); n = f"{a} ({mot}){e}"; k = 2
    while os.path.lexists(n): n = f"{a} ({mot} {k}){e}"; k += 1
    return n
def reprendre(c, copie, chemin, vers, cle=None):
    with tempfile.TemporaryDirectory(dir=vers, prefix=".phenix-") as t:
        restic(c, "restore", copie, "--target", t, "--include", re.sub(r"([\[\]\\*?])", r"\\\1", chemin), cle=cle); f = t + chemin
        if not os.path.isfile(f): raise Erreur("absent")
        o = libre(os.path.join(vers, os.path.basename(chemin))); shutil.move(f, o); return o
# --- renaître
PERSO = re.compile(r"^\.(?:local/share/djetos(?:/|$)|local/share/evolution(?:/|$))")
def pareil(a, b):
    try:
        if os.path.getsize(a) != os.path.getsize(b): return False
        with open(a, "rb") as x, open(b, "rb") as y:
            while True:
                u = x.read(1 << 20)
                if u != y.read(1 << 20): return False
                if not u: return True
    except OSError: return False
def pose(src, dst, r):
    """déplace sans jamais écraser : un fichier différent arrive à côté, sous le nom « (retrouvé) »"""
    if os.path.isdir(src) and not os.path.islink(src):
        if os.path.isdir(dst) and not os.path.islink(dst):
            for n in os.listdir(src): pose(os.path.join(src, n), os.path.join(dst, n), r)
            return
        if not os.path.lexists(dst): r["fichiers"] += sum(len(f) for _, _, f in os.walk(src)); os.rename(src, dst); return
    if os.path.lexists(dst):
        if os.path.isfile(src) and pareil(src, dst): r["pareils"] += 1; return
        dst = libre(dst); r["cote"] += 1
    os.rename(src, dst); r["fichiers"] += 1
def nouveaux_chemins(racines, av, ap):
    """l'ancien dossier personnel portait un autre nom : corrige les réglages qui le citent"""
    if av == ap: return 0
    n = 0; m = re.compile(re.escape(av.encode()) + rb"(?=[/\"'<\s:;,)&\]]|$)")
    for d in racines:
        for r, _, F in os.walk(d):
            for f in F:
                p = os.path.join(r, f)
                try:
                    if os.path.islink(p) or os.path.getsize(p) > 3 << 20: continue
                    b = open(p, "rb").read()
                    if b"\0" in b or not m.search(b): continue
                    s = os.stat(p); open(p, "wb").write(m.sub(lambda _: ap.encode(), b)); os.utime(p, ns=(s.st_atime_ns, s.st_mtime_ns)); n += 1
                except OSError: pass
    for b, t in (("album.db", "photos"), ("tresor.db", "papiers")):
        p = f"{ap}/.local/share/djetos/{b}"
        if os.path.exists(p):
            with sqlite3.connect(p) as x:
                try: n += x.execute(f"update or ignore {t} set fichier=?||substr(fichier,?) where substr(fichier,1,?)=?", (ap + "/", len(av) + 2, len(av) + 1, av + "/")).rowcount
                except sqlite3.Error: pass
    return n
def renaitre(c, s, cle=None, fichiers=True, reglages=True, suivi=lambda f: None, dit=lambda t: None):
    """remet les fichiers et les réglages d'une copie. Ce qui était là avant est gardé dans .phenix-avant"""
    t = json.loads(restic(c, "stats", s["id"], "--mode", "restore-size", cle=cle) or "{}").get("total_size", 0)
    if t * 1.02 + 5e8 > shutil.disk_usage(H).free: raise Erreur("place")
    shutil.rmtree(TMP, ignore_errors=True); os.makedirs(TMP, mode=0o700); r = dict(fichiers=0, pareils=0, cote=0, reglages=0); av = s["maison"]
    try:
        q = [] if fichiers and reglages else ["--include", av + "/.*"] if reglages else ["--exclude", av + "/.*"]
        restic(c, "restore", s["id"], "--target", TMP, *q, cle=cle, suivi=suivi); src = TMP + av; dit("pose")
        if not os.path.isdir(src): raise Erreur("absent")
        if fichiers:
            for n in os.listdir(src):
                if not n.startswith("."): pose(os.path.join(src, n), os.path.join(H, n), r)
        if reglages:
            avant = f"{H}/.phenix-avant/{time.strftime('%Y-%m-%d %Hh%M')}"; k = 2
            while os.path.exists(avant): avant = re.sub(r"(?: \d+)?$", f" {k}", avant, count=1); k += 1
            subprocess.run(["pkill", "-x", "-u", str(os.getuid()), "xfconfd"], capture_output=True); racines = []
            def remplace(rel):
                a, b = os.path.join(src, rel), os.path.join(H, rel)
                if os.path.lexists(b): os.makedirs(os.path.dirname(os.path.join(avant, rel)), exist_ok=True); os.rename(b, os.path.join(avant, rel))
                os.makedirs(os.path.dirname(b), exist_ok=True); os.rename(a, b); racines.append(b); r["reglages"] += 1
            for n in sorted(os.listdir(src)):
                if not n.startswith("."): continue
                # .config et .local se fusionnent dossier par dossier : ce que le nouveau PC a de plus reste en place
                if n in (".config", ".local", ".var"):
                    for d in ([n] if n == ".config" else [".local/share", ".local/bin"] if n == ".local" else [".var/app"]):
                        for m in sorted(os.listdir(os.path.join(src, d))) if os.path.isdir(os.path.join(src, d)) else []:
                            if f"{d}/{m}" == ".config/djetos": continue
                            remplace(f"{d}/{m}")
                else: remplace(n)
            nouveaux_chemins([x for x in racines if os.path.isdir(x)], av, H)
            for x in racines:
                if os.path.isfile(x): nouveaux_chemins_un(x, av)
            subprocess.run(["pkill", "-x", "-u", str(os.getuid()), "xfconfd"], capture_output=True)
        return r
    finally: shutil.rmtree(TMP, ignore_errors=True)
def nouveaux_chemins_un(p, av):
    try:
        b = open(p, "rb").read(3 << 20)
        if b"\0" not in b and av.encode() + b"/" in b and av != H: open(p, "wb").write(b.replace(av.encode() + b"/", H.encode() + b"/"))
    except OSError: pass
def propres(L): return [p for p in L if re.fullmatch(r"[a-z0-9][a-z0-9+.-]{1,80}", p)]
def propres_flatpak(L): return [p for p in L if re.fullmatch(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+){2,8}", p)]
def remettre_wifi(W):
    n = 0; ici = set(_sort("nmcli", "-t", "-f", "NAME", "con", "show").splitlines())
    for w in W:
        if w["ssid"] in ici: continue
        a = ["nmcli", "con", "add", "type", "wifi", "con-name", w["ssid"], "ssid", w["ssid"]] + (["wifi-sec.key-mgmt", w["genre"], "wifi-sec.psk", w["cle"]] if w["cle"] and w["genre"] in ("wpa-psk", "sae") else [])
        n += subprocess.run(a, capture_output=True).returncode == 0
    return n
