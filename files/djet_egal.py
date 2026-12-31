"""L'égal : réglages d'accessibilité et outils à l'écran (loupe, clic sans appuyer, grille, sous-titres, alertes visibles)."""
import ctypes, json, os, shutil, subprocess, time
import djet_vol
PAS_ENCORE = ("lecteur", "sejour", "collantes", "lentes", "rebond", "souris", "clavier") if djet_vol.VOL else ()          # ce que le nouvel affichage ne sait pas encore faire
CONF = os.path.expanduser("~/.config/djetos-egal.json")
DEFAUT = {"texte": 100, "curseur": 24, "police": "", "contraste": False, "lecteur": False, "zoom": True, "visuel": False, "mono": False, "soustitres": False, "sejour": False, "delai": 1.2, "collantes": False, "lentes": False, "rebond": False, "souris": False, "clavier": False}
POLICES = {"": ("Sans 10", "Sans Bold 9"), "lisible": ("Atkinson Hyperlegible 11", "Atkinson Hyperlegible Bold 11"), "dyslexie": ("OpenDyslexic 10", "OpenDyslexic Bold 10")}
def lire():
    try: return {**DEFAUT, **{k: v for k, v in json.load(open(CONF)).items() if k in DEFAUT}}
    except (OSError, ValueError): return dict(DEFAUT)
def ecrire(**k):
    c = {**lire(), **k}; os.makedirs(os.path.dirname(CONF), exist_ok=True)
    with open(CONF + ".n", "w") as f: json.dump(c, f, indent=1)
    os.replace(CONF + ".n", CONF); return c
def run(*c): return subprocess.run(c, capture_output=True, text=True)
def regle(canal, p, t, v): run("xfconf-query", "-c", canal, "-p", p, "-n", "-t", t, "-s", str(v).lower() if isinstance(v, bool) else str(v))
def lance(*c): return subprocess.Popen(c, start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
def tourne(motif): return subprocess.run(["pgrep", "-u", str(os.getuid()), "-f", motif], capture_output=True).returncode == 0
def service(nom, on):
    """les outils permanents tournent chacun dans leur coin : djet-egal --NOM"""
    m = f"bin/djet-egal --{nom}$"
    if on and not tourne(m): lance("/usr/local/bin/djet-egal", "--" + nom)
    if not on: run("pkill", "-u", str(os.getuid()), "-f", m)
def appliquer(cle, v):
    """met un réglage en place tout de suite"""
    if cle == "texte": regle("xsettings", "/Xft/DPI", "int", -1 if v == 100 else round(96 * v / 100))
    elif cle == "curseur": regle("xsettings", "/Gtk/CursorThemeSize", "int", v)
    elif cle == "police":
        a, b = POLICES.get(v, POLICES[""]); regle("xsettings", "/Gtk/FontName", "string", a); regle("xfwm4", "/general/title_font", "string", b)   # écrits en clair : une valeur effacée ne se met pas à jour à l'écran
    elif cle == "contraste":
        if v: regle("xsettings", "/Net/ThemeName", "string", "HighContrast"); regle("xsettings", "/Net/IconThemeName", "string", "HighContrast")
        else: run("djet-style", "theme", "sombre")
    elif cle == "lecteur":
        run("gsettings", "set", "org.gnome.desktop.interface", "toolkit-accessibility", "true" if v else "false"); run("gsettings", "set", "org.gnome.desktop.a11y.applications", "screen-reader-enabled", "true" if v else "false")
        if v and not tourne("bin/orca"): lance("orca", "--replace")
        if not v: run("pkill", "-u", str(os.getuid()), "-f", "bin/orca")
    elif cle == "zoom" and djet_vol.VOL: v or djet_vol.geste(*["loupe-"] * 20)
    elif cle == "zoom": regle("xfwm4", "/general/zoom_desktop", "bool", v); v and regle("xfwm4", "/general/use_compositing", "bool", True)
    elif cle == "visuel": service("visuel", v)
    elif cle == "sejour": service("sejour", v)
    elif cle == "soustitres": service("sous-titres", v)
    elif cle == "mono": mono(v)
    elif cle in ("collantes", "lentes", "rebond", "souris"):
        n = {"collantes": "StickyKeys", "lentes": "SlowKeys", "rebond": "BounceKeys", "souris": "MouseKeys"}[cle]; regle("accessibility", "/" + n, "bool", v)
        if cle == "collantes": touche_menu(v)
        if cle == "lentes" and v: regle("accessibility", "/SlowKeys/Delay", "int", 250)
        if cle == "rebond" and v: regle("accessibility", "/BounceKeys/Delay", "int", 300)
    elif cle == "clavier":
        run("gsettings", "set", "org.gnome.desktop.a11y.applications", "screen-keyboard-enabled", "true" if v else "false")
        if v and shutil.which("onboard") and not tourne("bin/onboard"): lance("onboard")
        if not v: run("pkill", "-u", str(os.getuid()), "-f", "bin/onboard")
def changer(cle, v): ecrire(**{cle: v}); appliquer(cle, v)
def touche_menu(collantes):
    """la touche Windows seule ouvre le menu : relâchée sans rien d'autre, elle vaut Ctrl + Échap. Pas avec « une touche à la fois », où elle attend la suivante"""
    if djet_vol.VOL or not shutil.which("xcape"): return
    run("pkill", "-u", str(os.getuid()), "-x", "xcape"); collantes or run("xcape", "-t", "450", "-e", "Super_L=Control_L|Escape;Super_R=Control_L|Escape")
def session():
    """à l'ouverture de session : remet ce qui ne survit pas à un redémarrage"""
    c = lire(); touche_menu(c["collantes"])
    for k in ("lecteur", "visuel", "sejour", "soustitres", "mono", "clavier"):
        if c[k] and k not in PAS_ENCORE: appliquer(k, True)
def mono(on):
    """une seule oreille : les deux côtés sont mélangés"""
    for l in run("pactl", "list", "short", "modules").stdout.splitlines():
        if "djetos_mono" in l: run("pactl", "unload-module", l.split()[0])
    if on:
        m = run("pactl", "get-default-sink").stdout.strip()
        if m and m != "djetos_mono": run("pactl", "load-module", "module-remap-sink", "sink_name=djetos_mono", f"master={m}", "channels=2", "channel_map=mono,mono", "master_channel_map=front-left,front-right", "sink_properties=device.description=Mono"); run("pactl", "set-default-sink", "djetos_mono")
def Souris(): return djet_vol.Souris() if djet_vol.VOL else SourisX()
class SourisX:
    """le pointeur, lu et déplacé sans programme extérieur"""
    def __init__(s):
        s.x = ctypes.CDLL("libX11.so.6"); s.t = ctypes.CDLL("libXtst.so.6"); P, I, U = ctypes.c_void_p, ctypes.c_int, ctypes.c_uint
        s.x.XOpenDisplay.restype = P; s.x.XOpenDisplay.argtypes = [ctypes.c_char_p]; s.x.XDefaultRootWindow.restype = ctypes.c_ulong; s.x.XDefaultRootWindow.argtypes = [P]; s.x.XFlush.argtypes = [P]
        s.x.XQueryPointer.argtypes = [P, ctypes.c_ulong] + [P] * 7; s.t.XTestFakeButtonEvent.argtypes = [P, U, I, ctypes.c_ulong]; s.t.XTestFakeMotionEvent.argtypes = [P, I, I, I, ctypes.c_ulong]
        s.d = s.x.XOpenDisplay(None)
        if not s.d: raise OSError("pas d'écran")
        s.r = s.x.XDefaultRootWindow(s.d)
    def ou(s):
        w = (ctypes.c_ulong * 2)(); i = (ctypes.c_int * 4)(); m = ctypes.c_uint(); A = lambda o, k, t: ctypes.addressof(o) + k * ctypes.sizeof(t)
        s.x.XQueryPointer(s.d, s.r, A(w, 0, ctypes.c_ulong), A(w, 1, ctypes.c_ulong), *(A(i, k, ctypes.c_int) for k in range(4)), ctypes.addressof(m)); return i[0], i[1], m.value
    def bouton(s, b, bas): s.t.XTestFakeButtonEvent(s.d, b, bas, 0); s.x.XFlush(s.d)
    def va(s, x, y): s.t.XTestFakeMotionEvent(s.d, -1, int(x), int(y), 0); s.x.XFlush(s.d)
    def clic(s, b=1, fois=1):
        for _ in range(fois): s.bouton(b, 1); time.sleep(.03); s.bouton(b, 0); time.sleep(.06)
def case(r, n):
    """la case n (1 à 9, rangées comme sur un téléphone) d'un rectangle"""
    x, y, l, h = r; n -= 1; return x + l * (n % 3) / 3, y + h * (n // 3) / 3, l / 3, h / 3
class Sejour:
    """décide quand cliquer : le pointeur bouge, puis reste immobile assez longtemps"""
    def __init__(s, delai, marge=9): s.delai = delai; s.marge = marge; s.p = None; s.t = 0; s.arme = False
    def pas(s, x, y, t):
        """rend l'avancement de 0 à 1, ou 2 quand il faut cliquer"""
        if s.p is None: s.p = (x, y); return 0
        if abs(x - s.p[0]) > s.marge or abs(y - s.p[1]) > s.marge: s.p = (x, y); s.t = t; s.arme = True; return 0
        if not s.arme: return 0
        a = (t - s.t) / s.delai
        if a >= 1: s.arme = False; return 2
        return a
