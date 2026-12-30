"""Le labo : dernières versions, empreintes, ligne de commande sans danger (sans réseau ni QEMU)"""
import json, os, sys, tempfile, threading, urllib.request
T = tempfile.mkdtemp(); os.environ.update(HOME=T, DJET_LABO=T + "/labo"); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "files")); import djet_labo as L
n = 0; h = lambda c: c * 64
def ok(x, quoi):
    global n; n += 1
    if not x: sys.exit(f"RATÉ : {quoi}")
def souci(f):
    try: f(); return ""
    except L.Souci as x: return str(x)
# --- la dernière version, dans chaque sorte de page
S = f"{h('a')} *ubuntu-26.04-desktop-amd64.iso\n{h('b')} *ubuntu-26.04.1-desktop-amd64.iso\n{h('c')} *ubuntu-26.04.1-live-server-amd64.iso\n{h('d')}  ./ubuntu-26.04.10-desktop-amd64.iso\n"
u = next(c for c in L.CATALOGUE if c[0] == "ubuntu")[7]; ok(L.derniere(u, lambda _: S) == ("https://releases.ubuntu.com/26.04/ubuntu-26.04.10-desktop-amd64.iso", h("d"), "ubuntu-26.04.10-desktop-amd64.iso"), "26.04.10 après 26.04.1")
P = {"https://mirrors.edge.kernel.org/linuxmint/stable/": '<a href="9/">9/</a><a href="22.3/">22.3/</a><a href="27/">27/</a><a href="../">', "https://mirrors.edge.kernel.org/linuxmint/stable/27/sha256sum.txt": f"{h('1')} *linuxmint-27-cinnamon-64bit.iso\n{h('2')} *linuxmint-27-xfce-64bit.iso\n"}
ok(L.derniere(L.CATALOGUE[0][7], P.__getitem__)[0].endswith("/27/linuxmint-27-cinnamon-64bit.iso"), "Mint 27 après 22.3 et 9")
F = [{"version": v, "arch": a, "variant": w, "link": f"https://x/{v}-{a}.iso", "sha256": h("e")} for v, a, w in (("44", "x86_64", "Workstation"), ("45", "x86_64", "Workstation"), ("46 Beta", "x86_64", "Workstation"), ("45", "aarch64", "Workstation"), ("45", "x86_64", "Server"))]
ok(L.derniere(("fedora", "https://f/r.json", "Workstation"), lambda _: json.dumps(F))[2] == "45-x86_64.iso", "Fedora sans la bêta")
A = f'---\n-\n  title: "Standard"\n  flavor: alpine-standard\n  file: alpine-standard-3.25.1-x86_64.iso\n  sha256: {h("3")}\n-\n  flavor: alpine-virt\n  file: v.iso\n  sha256: {h("4")}\n'; ok(L.derniere(("alpine", "https://a/b/l.yaml", "alpine-standard"), lambda _: A) == ("https://a/b/alpine-standard-3.25.1-x86_64.iso", h("3"), "alpine-standard-3.25.1-x86_64.iso"), "Alpine")
ok(L.derniere(("haiku", "https://h/"), lambda _: f"<code>{h('5')}</code> <b>haiku-r1beta6-x86_64-anyboot.iso</b> <a href=https://m.org/haiku/r1beta6/haiku-r1beta6-x86_64-anyboot.iso.minisig> <a href=https://m.org/haiku/r1beta6/haiku-r1beta6-x86_64-anyboot.iso>")[0] == "https://m.org/haiku/r1beta6/haiku-r1beta6-x86_64-anyboot.iso", "Haiku")
ok(L.derniere(("github", "https://g", r"DjetOS-[\d.]+\.iso"), lambda _: json.dumps({"assets": [{"name": "DjetOS-legere-15.2.iso", "digest": "sha256:0", "browser_download_url": "n"}, {"name": "DjetOS-15.2.iso", "digest": "sha256:" + h("6"), "browser_download_url": "https://g/d"}]}))[:2] == ("https://g/d", h("6")), "DjetOS")
ok(souci(lambda: L.derniere(u, lambda _: "<html>rien</html>")) == "introuvable", "page changée : on le dit"); ok(souci(lambda: L.page("http://x")) == "adresse" and souci(lambda: L.telecharge("http://x/a.iso", h("0"), "a.iso")) == "adresse", "jamais sans chiffrement")
ok(all(c[7][1].startswith("https://") for c in L.CATALOGUE) and len({c[0] for c in L.CATALOGUE}) == len(L.CATALOGUE), "catalogue")
# --- le téléchargement : reprise et empreinte
import hashlib; D = os.urandom(900000)
class R:
    def __init__(s, q): a = int((q.headers.get("Range") or "bytes=0-")[6:-1]); s.d = D[a:]; s.i = 0; s.status = 206 if a else 200; s.headers = {"Content-Length": len(s.d)}; s.casse = not a
    def read(s, k):
        if s.casse and s.i > 300000: raise OSError("coupé")
        b = s.d[s.i:s.i + k]; s.i += len(b); return b
    def __enter__(s): return s
    def __exit__(s, *_): pass
urllib.request.urlopen = lambda q, timeout=0: R(q); L.time.sleep = lambda _: None; L.shutil.disk_usage = lambda _: type("U", (), {"free": 1 << 50}); V = []
f = L.telecharge("https://x/a.iso", hashlib.sha256(D).hexdigest(), "../../a.iso", lambda a, t: V.append(a)); ok(open(f, "rb").read() == D and os.path.dirname(f) == L.IMG and V[-1] == len(D) and V == sorted(V), "repris après une coupure, dans le bon dossier")
ok(souci(lambda: L.telecharge("https://x/b.iso", h("0"), "b.iso")) == "empreinte" and not [x for x in os.listdir(L.IMG) if x.startswith("b.iso.p") and not x.endswith("verrou")], "mauvaise empreinte : effacée"); s = threading.Event(); s.set(); ok(souci(lambda: L.telecharge("https://x/c.iso", h("0"), "c.iso", stop=s)) == "arret", "arrêt")
# --- la ligne de commande
l = {"id": "l-00000000", "nom": "a,b=c", "famille": "linux", "iso": f, "ram": 2048, "coeurs": 2, "firmware": "uefi", "oublie": False, "reseau": True, "presse": False, "pose": False}; c = L.commande(l, True); t = " ".join(c); ok("-sandbox on,obsolete=deny,elevateprivileges=deny,spawn=deny,resourcecontrol=deny" in t and "a b=c" in c and "-nodefaults" in c, "bac à sable"); ok("hda-output" in t and "hda-duplex" not in t and "hda-micro" not in t, "pas de micro"); ok("virtfs" not in t and "virtiofs" not in t and "hostfwd" not in t and "usb-host" not in t, "aucun dossier ni port ouvert"); ok("ide-cd" not in t, "lecteur USB : en SATA la mise de côté se fige")
i = c.index("-blockdev"); ok(json.loads(c[i + 1])["file"]["filename"].endswith("disque.qcow2"), "disque à part"); ok("oubli.qcow2" in " ".join(L.commande({**l, "oublie": True}, True)), "mode oubli"); w = " ".join(L.commande({**l, "famille": "windows", "firmware": "uefi-sur"}, False)); ok("tpm-crb" in w and "OVMF_CODE_4M.ms.fd" in w and "smm=on" in w and "base=localtime" in w and "accel=tcg" not in w and "tcg,tb-size" in w, "Windows : puce et démarrage sûrs"); ok("-S" in L.commande(l, True, "pose") and "-S" not in c, "reprise en pause"); b = L.commande({**l, "firmware": "bios"}, True); ok("pflash" not in " ".join(b), "ancien démarrage")
ok(L.commande({**l, "depuis_image": True}, True) != c, "démarrer sur l'image")
# --- la mémoire donnée ne vide pas le PC
for tot, veut, maxi in ((4, 4, 2), (8, 4, 5), (32, 4, 4), (2, 4, 1)): L.memoire = lambda tot=tot: (tot, tot); ok(512 <= L.ressources(veut)[0] <= maxi * 1024, f"{tot} Go")
ok(L.nom_fat('a/b:c?.txt') == "a_b_c_.txt" and L.nom_fat("...") == "fichier", "noms pour la clé")
print(f"Le labo : {n} vérifications, tout va bien.")
