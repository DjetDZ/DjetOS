"""Le passe-mondes, le moteur : Android à côté du reste. Waydroid fait tourner Android, Sway lui donne une fenêtre sur le bureau."""
import configparser, fcntl, glob, json, os, pwd, re, shutil, signal, struct, subprocess, sys, time, zipfile
H = os.path.expanduser("~"); RUN = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
DOS = os.environ.get("DJET_PASSE") or H + "/.local/share/djetos/passe"
VAR = "/var/lib/waydroid"; DATA = H + "/.local/share/waydroid/data"; MENU = H + "/.local/share/applications"; PARTAGE = H + "/Android"
VRAI = "/usr/bin/waydroid"; ICI = os.path.dirname(os.path.abspath(__file__)); Go = 1 << 30
FDROID = "https://f-droid.org/F-Droid.apk"; API = 33      # Android 13
class Souci(Exception): pass
# --- ce PC peut-il ?
def empeche():
    """ce qui empêche Android ici, ou rien"""
    if os.uname().machine != "x86_64": return "arm"
    c = lis("/proc/cpuinfo")
    if not re.search(r"\bsse4_2\b", c) or not re.search(r"\bssse3\b", c): return "vieux"
    if f'user="{pwd.getpwuid(os.getuid()).pw_name}"' in lis("/etc/dbus-1/system.d/djetos-enfants.conf"): return "enfant"
    if "boot=casper" in lis("/proc/cmdline"): return "cle"
    return ""
def lis(f, d=""):
    try: return open(f, errors="replace").read()
    except OSError: return d
def memoire(): m = re.search(r"MemTotal:\s*(\d+)", lis("/proc/meminfo")); return int(m[1]) / 1048576 if m else 0
def pret(): return all(os.path.exists(p) for p in (VRAI, "/usr/bin/sway", VAR + "/waydroid.cfg", VAR + "/images/system.img", VAR + "/images/vendor.img", VAR + "/lxc/waydroid/config"))
def google(): return "/GAPPS.json" in lis(VAR + "/waydroid.cfg")
def secours(): return "ro.hardware.egl = swiftshader" in lis(VAR + "/waydroid.cfg").replace("egl=", "egl = ")
def lent():
    """aucune carte graphique qu'Android sache utiliser : tout sera dessiné par le processeur"""
    for n in glob.glob("/sys/class/drm/renderD*/device/uevent"):
        m = re.search(r"^DRIVER=(\S+)", lis(n), re.M)
        if m and m[1] not in ("nvidia", "virtio_gpu", "virtio-pci", "vmwgfx", "bochs-drm", "qxl", "vboxvideo"): return False
    return True
# --- réglages
TAILLES = {"telephone": (480, 860), "tablette": (1080, 720), "grand": (4000, 4000)}
def reglages():
    try: r = json.load(open(DOS + "/reglages.json")); return r if isinstance(r, dict) else {}
    except (OSError, ValueError): return {}
def garde(r):
    os.makedirs(DOS, exist_ok=True); t = DOS + "/reglages.tmp"
    with open(t, "w") as f: json.dump(r, f)
    os.replace(t, DOS + "/reglages.json")
def taille(place):
    """la fenêtre d'Android, dans la place libre à l'écran ; multiples de 4, sinon des images se déforment"""
    w, h = TAILLES.get(reglages().get("taille"), TAILLES["telephone"]); W, H_ = place[0] - 24, place[1] - 56; return max(320, min(w, W)) // 4 * 4, max(400, min(h, H_)) // 4 * 4
# --- le clavier : Android se croit toujours en QWERTY. On lui écrit la carte du clavier de DjetOS
US = {**dict(zip(range(2, 12), "1234567890")), 12: "MINUS", 13: "EQUALS", **dict(zip(range(16, 26), "QWERTYUIOP")), 26: "LEFT_BRACKET", 27: "RIGHT_BRACKET", **dict(zip(range(30, 39), "ASDFGHJKL")), 39: "SEMICOLON", 40: "APOSTROPHE", 41: "GRAVE", 43: "BACKSLASH", **dict(zip(range(44, 51), "ZXCVBNM")), 51: "COMMA", 52: "PERIOD", 53: "SLASH", 86: "PLUS"}
SIGNES = {"-": "MINUS", "=": "EQUALS", "[": "LEFT_BRACKET", "]": "RIGHT_BRACKET", "\\": "BACKSLASH", ";": "SEMICOLON", "'": "APOSTROPHE", ",": "COMMA", ".": "PERIOD", "/": "SLASH", "`": "GRAVE", "+": "PLUS", "*": "STAR", "#": "POUND", "@": "AT"}
MORTES = {"grave": 0x300, "acute": 0x301, "circumflex": 0x302, "tilde": 0x303, "macron": 0x304, "breve": 0x306, "abovedot": 0x307, "diaeresis": 0x308, "abovering": 0x30a, "doubleacute": 0x30b, "caron": 0x30c, "cedilla": 0x327, "ogonek": 0x328, "belowdot": 0x323, "stroke": 0x335}
def signe(c): return "'" + ("\\" + c if c in "\\'" else c if " " <= c <= "~" else f"\\u{ord(c):04x}") + "'"
def carte(touches, base):
    """touches : {code de la touche: [seule, Maj, AltGr, Maj + AltGr]} ; rend le fichier .kcm d'Android"""
    N = {}; T = {k: [c if c and len(c) == 1 and ord(c) < 65536 and (ord(c) >= 32) else "" for c in (list(v) + [""] * 4)[:4]] for k, v in touches.items() if k in US}; T = {k: v for k, v in T.items() if v[0]}
    def pose(k, n):
        if n and k not in N and n not in N.values(): N[k] = n
    for k, v in T.items(): pose(k, v[0].upper() if re.fullmatch("[a-z]", v[0]) else next((c for c in v[:2] if c in "0123456789" and c), ""))
    for k, v in T.items(): pose(k, SIGNES.get(v[0]))
    for k in T: pose(k, US[k])
    libres = [n for n in [*SIGNES.values(), *US.values()] if n not in N.values()]
    for k in T: k in N or N.__setitem__(k, libres.pop(0))
    pris = set(N.values()); reste = re.sub(r"^key (\w+) \{\n.*?^\}\n\n?", lambda m: "" if m[1] in pris else m[0], base, flags=re.M | re.S); out = [reste.rstrip(), "", "### Le clavier de DjetOS ###", ""]
    out += [f"map key {k} {N[k]}" for k in sorted(T)] + [""]
    for k in sorted(T):
        b, s, g, sg = T[k]; lettre = b.upper() != b and len(b.upper()) == 1 and b.upper() == s
        out += [f"key {N[k]} {{", f"    label: {signe(s if lettre else b)}", f"    base: {signe(b)}"]
        if s: out += [f"    shift{', capslock' if lettre else ''}: {signe(s)}"] + ([f"    shift+capslock: {signe(b)}"] if lettre else [])
        if g and g != b: out.append(f"    ralt: {signe(g)}")
        if sg and sg not in (s, b): out.append(f"    shift+ralt: {signe(sg)}")
        out += ["}", ""]
    return "\n".join(out)
def touches():
    """le clavier du bureau, tel qu'il est réglé maintenant"""
    import gi; gi.require_version("Gdk", "3.0"); from gi.repository import Gdk
    M = Gdk.Keymap.get_for_display(Gdk.Display.get_default()); T = {}
    def car(v):
        n = Gdk.keyval_name(v) or ""
        if n.startswith("dead_"): return chr(MORTES[n[5:]]) if n[5:] in MORTES else ""
        u = Gdk.keyval_to_unicode(v); return chr(u) if u >= 32 else ""
    for k in US:
        o, K, V = M.get_entries_for_keycode(k + 8)
        if o: T[k] = [next((car(v) for e, v in zip(K, V) if e.group == 0 and e.level == n), "") for n in range(4)]
    return T
def ecrit_clavier():
    f = VAR + "/overlay/vendor/usr/keychars/wayland_keyboard.kcm"
    if not os.access(f, os.W_OK): return False
    try: t = carte(touches(), open(ICI + "/clavier-android.kcm").read())
    except Exception: return False
    if t != lis(f): open(f, "w").write(t)
    return True
# --- lire un fichier .apk
def _chaines(b, p):
    n, _, fl, dep, _ = struct.unpack_from("<IIIII", b, p + 8); L = []
    for i in range(n):
        o = p + dep + struct.unpack_from("<I", b, p + 28 + 4 * i)[0]
        if fl & 256:
            for _ in (0, 1):
                m = b[o]; o += 1
                if m & 128: m = (m & 127) << 8 | b[o]; o += 1
            L.append(b[o:o + m].decode("utf-8", "replace"))
        else:
            m = struct.unpack_from("<H", b, o)[0]; o += 2
            if m & 0x8000: m = (m & 0x7fff) << 16 | struct.unpack_from("<H", b, o)[0]; o += 2
            L.append(b[o:o + 2 * m].decode("utf-16-le", "replace"))
    return L
def manifeste(b):
    """{balise: {attribut: valeur}} pour <manifest> et <uses-sdk>, d'après le XML compressé d'Android"""
    r, S, p = {}, [], 8
    while p + 8 <= len(b):
        t, _, n = struct.unpack_from("<HHI", b, p)
        if n < 8: break
        if t == 1: S = _chaines(b, p)
        elif t == 0x102:
            nom = S[struct.unpack_from("<I", b, p + 20)[0]]; dep, tl, na = struct.unpack_from("<HHH", b, p + 24)
            if nom in ("manifest", "uses-sdk") and nom not in r:
                r[nom] = {}
                for i in range(na): _, a, brut, _, _, ty, v = struct.unpack_from("<IIIHBBI", b, p + 16 + dep + i * tl); r[nom][S[a]] = S[v] if ty == 3 else v
        p += n
    return r
def lire_apk(f):
    """(paquet, tourne ici ?, demande un Android plus récent ?)"""
    try:
        with zipfile.ZipFile(f) as z:
            N = z.namelist()
            if "AndroidManifest.xml" not in N: raise Souci("morceaux" if any(n.endswith(".apk") for n in N) else "apk")
            m = manifeste(z.read("AndroidManifest.xml")); q = {n.split("/")[1] for n in N if re.fullmatch(r"lib/[^/]+/.+\.so", n)}
    except (OSError, zipfile.BadZipFile, struct.error, IndexError, UnicodeError, NotImplementedError, RuntimeError): raise Souci("apk")
    p = m.get("manifest", {}).get("package", "")
    if not isinstance(p, str) or not re.fullmatch(r"[A-Za-z]\w*(\.\w+)+", p): raise Souci("apk")
    a = m.get("uses-sdk", {}).get("minSdkVersion", 1); return p, not q or bool(q & {"x86_64", "x86"}), isinstance(a, int) and a > API
# --- parler à Android
def env(): return {**os.environ, "WAYLAND_DISPLAY": lis(RUN + "/djet-passe.nom") or "wayland-absent", "XDG_RUNTIME_DIR": RUN, "SWAYSOCK": RUN + "/djet-passe.sway", "LC_ALL": os.environ.get("LC_ALL", "")}
def w(*a, t=60):
    try: return subprocess.run([VRAI, *a], env=env(), capture_output=True, text=True, timeout=t, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired: raise Souci("muet")
    except OSError: raise Souci("absent")
def etat():
    """"", "demarre" ou "pret" """
    try:
        with open(RUN + "/djet-passe.verrou") as v:
            try: fcntl.flock(v, fcntl.LOCK_EX | fcntl.LOCK_NB); return ""
            except BlockingIOError: return "pret" if lis(RUN + "/djet-passe.etat") == "pret" else "demarre"
    except OSError: return ""
def attend(s=300):
    f = time.time() + s
    while time.time() < f:
        e = etat()
        if e == "pret": return
        if not e and time.time() > f - s + 5: raise Souci("arret")
        time.sleep(.5)
    raise Souci("muet")
def allume(quoi=""):
    """met Android en route s'il ne l'est pas ; rend la main tout de suite"""
    if etat(): return False
    os.makedirs(DOS, exist_ok=True); j = open(DOS + "/journal", "w"); subprocess.Popen([sys.executable, ICI + "/djet_passe.py", "--porte", quoi], start_new_session=True, stdin=subprocess.DEVNULL, stdout=j, stderr=j, env={**os.environ, "PYTHONPATH": ICI}); return True
def visible(s=12):
    """une fenêtre d'Android s'affiche-t-elle ? Quand il est trop occupé, il oublie parfois l'appli demandée"""
    f = time.time() + s
    while time.time() < f:
        t = subprocess.run(["swaymsg", "-t", "get_tree", "-r"], env=env(), capture_output=True, text=True).stdout
        if re.search(r'"app_id":\s*"(?!djet)[^"]*[Ww]ay[Dd]roid', t): return True
        time.sleep(.5)
    return False
def montre(quoi):
    for _ in (1, 2):
        if quoi == "tout": break
        w("app", "launch", quoi)
        if visible(): return
    accueil()
def ouvre(quoi):
    """quoi : le nom d'un paquet, ou « tout » pour l'écran d'accueil d'Android"""
    if quoi != "tout" and not re.fullmatch(r"[A-Za-z]\w*(\.\w+)+", quoi): raise Souci("apk")
    if allume(quoi): return
    attend(); montre(quoi); devant()
def eteins():
    try: os.kill(int(lis(RUN + "/djet-passe.pid") or 0) or 2 ** 30, signal.SIGTERM)
    except (OSError, ValueError, OverflowError): pass
    for _ in range(60):
        if not etat(): return True
        time.sleep(.5)
    return False
def applis():
    """[(paquet, nom, image, fournie avec Android ?)] d'après le menu, donc même quand Android est éteint"""
    L = []
    for f in glob.glob(glob.escape(MENU) + "/waydroid.*.desktop"):
        c = configparser.ConfigParser(interpolation=None, strict=False)
        try: c.read(f, encoding="utf-8"); d = c["Desktop Entry"]
        except (configparser.Error, KeyError, UnicodeError, OSError): continue
        p = os.path.basename(f)[9:-8]; i = d.get("Icon", ""); L.append((p, d.get("Name", p), i if os.path.isfile(i) else "", d.get("NoDisplay", "false").lower() == "true"))
    return sorted(L, key=lambda x: (x[3], x[1].lower()))
def installees(): return set(re.findall(r"^packageName: (\S+)", w("app", "list").stdout, re.M))
def installe(f):
    p, ici, recent = lire_apk(f)
    if not ici: raise Souci("telephone")
    if recent: raise Souci("recent")
    attend(); r = w("app", "install", os.path.abspath(f), t=600)
    for _ in range(90):
        if p in installees(): return p
        time.sleep(1)
    raise Souci("refus")
def enleve(p):
    """c'est Android qui demande la confirmation, dans sa fenêtre : l'ordre direct de Waydroid ne marche pas avec Android 13"""
    attend(); w("app", "intent", "android.intent.action.DELETE", "package:" + p); devant()
    for _ in range(90):
        if p not in installees(): return True
        time.sleep(1)
    return False
REPLIE = """import sys, types; sys.path.insert(0, "/usr/lib/waydroid")
from tools import config; from tools.interfaces import IStatusBarService as I
a = types.SimpleNamespace(cache={}, work=config.defaults["work"], config=config.defaults["work"] + "/waydroid.cfg"); I.get_service(a).collapse()"""
def accueil():
    """l'écran d'accueil d'Android ; Waydroid ouvre puis referme le volet des notifications, trop vite pour un PC lent : on le referme encore"""
    w("show-full-ui"); time.sleep(1.5)
    try: r = subprocess.run(["/usr/bin/python3", "-c", REPLIE], capture_output=True, text=True, timeout=15, env=env()); r.returncode and print("volet :", r.stderr[-400:])
    except subprocess.TimeoutExpired: print("volet : pas de réponse")
def fdroid(dit=lambda *_: None):
    """télécharge le magasin F-Droid et vérifie sa signature avec la clé fournie dans DjetOS"""
    d = DOS + "/fdroid"; os.makedirs(d, exist_ok=True); f = d + "/F-Droid.apk"
    try:
        for u, s in ((FDROID, f), (FDROID + ".asc", f + ".asc")):
            if subprocess.run(["curl", "-fsSL", "--proto", "=https", "--max-time", "900", "--max-filesize", "80000000", "-o", s, u]).returncode: raise Souci("reseau")
        if subprocess.run(["gpgv", "--keyring", ICI + "/fdroid.gpg", f + ".asc", f], capture_output=True).returncode: raise Souci("empreinte")
        return installe(f)
    finally: shutil.rmtree(d, True)
# --- la fenêtre d'Android
def fenetre(): n = lis(RUN + "/djet-passe.fen"); return n if n.isdigit() else ""
def devant(): f = fenetre(); f and subprocess.run(["xdotool", "windowactivate", f], capture_output=True)
def x11():
    import ctypes as C; X = C.CDLL("libX11.so.6"); X.XOpenDisplay.restype = C.c_void_p; X.XInternAtom.restype = C.c_ulong; return C, X, C.c_void_p(X.XOpenDisplay(None))
def habille(f, titre, w_, h_):
    """le nom et l'image de DjetOS, et une taille fixe : Android supporte mal qu'on étire sa fenêtre"""
    open(RUN + "/djet-passe.fen", "w").write(f); subprocess.run(["xdotool", "set_window", "--name", titre, "--icon-name", titre, "--class", "djet-android", "--classname", "djet-android", f], capture_output=True)
    try:      # l'image et les limites : aucune commande ne sait les poser, on parle au serveur graphique
        from gi.repository import GdkPixbuf
        p = GdkPixbuf.Pixbuf.new_from_file_at_size(ICI + "/logo.png", 48, 48).add_alpha(False, 0, 0, 0); b, l, W, H_ = p.get_pixels(), p.get_rowstride(), p.get_width(), p.get_height()
        n = [W, H_] + [b[o + 3] << 24 | b[o] << 16 | b[o + 1] << 8 | b[o + 2] for y in range(H_) for x in range(W) for o in (y * l + x * 4,)]; C, X, d = x11(); t = [16 | 32, 0, 0, w_, h_, w_, h_, w_, h_] + [0] * 9
        pose = lambda nom, ty, v: X.XChangeProperty(d, C.c_ulong(int(f)), C.c_ulong(X.XInternAtom(d, nom, 0)), C.c_ulong(ty), 32, 0, (C.c_ulong * len(v))(*v), len(v)); pose(b"_NET_WM_ICON", 6, n); pose(b"WM_NORMAL_HINTS", 41, t); X.XCloseDisplay(d)
    except Exception as e: print("image :", e)
def cherche(pid):
    """la fenêtre que Sway vient d'ouvrir"""
    for l in subprocess.run(["xwininfo", "-root", "-tree"], capture_output=True, text=True).stdout.split("\n"):
        m = re.match(r'\s+0x([0-9a-f]+) "wlroots - X11-1"', l)
        if m: return str(int(m[1], 16))
    return ""
def vivante(f): return subprocess.run(["xwininfo", "-id", f], capture_output=True).returncode == 0
def ecran(w_, h_):
    """Sway sans rien autour : une seule fenêtre, en plein, et aucun raccourci"""
    c = DOS + "/sway.conf"; open(c, "w").write(f"xwayland disable\noutput * mode --custom {w_}x{h_}\noutput * bg #0b1030 solid_color\ndefault_border none\nfocus_follows_mouse no\nseat * hide_cursor 0\nfor_window [app_id=\".*\"] fullscreen enable\n")
    return ["sway", "--unsupported-gpu", "-c", c]
def suit():
    """si nous tombons, la fenêtre et la session tombent avec nous"""
    import ctypes; ctypes.CDLL(None).prctl(1, signal.SIGTERM)
def porte(quoi):
    """reste là tant qu'Android tourne : ouvre sa fenêtre, le démarre, l'arrête quand la fenêtre se ferme"""
    v = open(RUN + "/djet-passe.verrou", "w")
    try: fcntl.flock(v, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError: return
    def ecris(n, t): open(RUN + "/djet-passe." + n, "w").write(t)
    ecris("etat", "demarre"); ecris("pid", str(os.getpid())); fini = []
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP): signal.signal(s, lambda *_: fini.append(1))
    import gi; gi.require_version("Gdk", "3.0"); from gi.repository import Gdk
    e = Gdk.Display.get_default(); m = e.get_primary_monitor() or e.get_monitor(0); z = m.get_workarea(); W_, H_ = taille((z.width, z.height)); print("clavier :", ecrit_clavier(), "taille :", W_, H_, flush=True)
    j = DOS + "/session"; open(j, "w").close(); ses = att = col = ecr = None; fe = ""; muet = subprocess.DEVNULL
    try:
        for doux in ((True,) if secours() else (False, True)):      # si la carte graphique refuse, le processeur dessine
            os.path.lexists(RUN + "/djet-passe.sway") and os.remove(RUN + "/djet-passe.sway"); avant = set(glob.glob(f"{RUN}/wayland-*")); ecr = subprocess.Popen(ecran(W_, H_), env={**{k: v for k, v in env().items() if k != "WAYLAND_DISPLAY"}, "WLR_BACKENDS": "x11", "WLR_X11_OUTPUTS": "1", "WLR_NO_HARDWARE_CURSORS": "1", **({"WLR_RENDERER": "pixman"} if doux else {})}, stdin=muet, stdout=open(DOS + "/ecran", "w"), stderr=subprocess.STDOUT, preexec_fn=suit)
            for _ in range(100):
                neuf = [os.path.basename(p) for p in set(glob.glob(f"{RUN}/wayland-*")) - avant if not p.endswith(".lock")]; fe = cherche(ecr.pid)
                if neuf and fe or ecr.poll() is not None or fini: break
                time.sleep(.1)
            if ecr.poll() is None and neuf and fe: break
        else: raise Souci("ecran")
        ecris("nom", neuf[0]); time.sleep(.5); habille(fe, "Android", W_, H_)
        att = subprocess.Popen([sys.executable, ICI + "/djet_passe_fen.py", "--patiente"], env={**env(), "GDK_BACKEND": "wayland", "PYTHONPATH": ICI}, stdin=muet, preexec_fn=suit); col = subprocess.Popen([sys.executable, ICI + "/djet_passe_colle.py"], env={**env(), "GDK_BACKEND": "x11", "PYTHONPATH": ICI}, stdin=muet, preexec_fn=suit)
        ses = subprocess.Popen([VRAI, "session", "start"], env={**env(), "PYTHONUNBUFFERED": "1"}, stdin=muet, stdout=open(j, "w"), stderr=subprocess.STDOUT, preexec_fn=suit); pret_ = False
        while not fini and ecr.poll() is None and vivante(fe) and ses.poll() is None:
            if not pret_ and " is ready" in lis(j):
                pret_ = True; time.sleep(2)
                if quoi:
                    try: montre(quoi)
                    except Souci as x: print("ouverture :", x)
                ecris("etat", "pret"); time.sleep(3); att.poll() is None and att.terminate()
            time.sleep(.4)
        print("fin :", "demandée" if fini else "session finie" if ses.poll() is not None else "fenêtre fermée", flush=True)
    except Souci as x: print("fin :", x, flush=True)
    finally:
        ecris("etat", "arret")
        if ses:
            try: w("session", "stop", t=40)
            except Souci: pass
            try: ses.wait(20)
            except subprocess.TimeoutExpired: ses.kill()
        for p in (att, col, ecr):
            if p and p.poll() is None:
                p.terminate()
                try: p.wait(5)
                except subprocess.TimeoutExpired: p.kill()
        for n in ("etat", "pid", "fen", "nom", "sway"): os.path.exists(f"{RUN}/djet-passe.{n}") and os.remove(f"{RUN}/djet-passe.{n}")
if __name__ == "__main__" and sys.argv[1:2] == ["--porte"]: porte(sys.argv[2] if len(sys.argv) > 2 else "")
