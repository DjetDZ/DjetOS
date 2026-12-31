"""L'envol, côté outils : les fenêtres, l'écran, le clavier et la souris quand la session est sous Wayland.
Sous Wayland, un logiciel ne voit ni les fenêtres ni les touches des autres. Un seul gardien (djet-envol --garde) tient ces droits ; les outils lui parlent par D-Bus."""
import json, os, re, subprocess, time
NOM = "org.djetos.Envol"
def vol(): return os.environ.get("XDG_SESSION_TYPE") == "wayland" and bool(os.environ.get("WAYLAND_DISPLAY"))
VOL = vol()
def demande(*a, attente=4000):
    """un ordre au gardien ; None s'il ne répond pas"""
    from gi.repository import Gio, GLib
    try: r = Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(NOM, "/", NOM, "Fais", GLib.Variant("(as)", ([str(x) for x in a],)), None, Gio.DBusCallFlags.NO_AUTO_START, attente, None).unpack()[0]; return json.loads(r)
    except (GLib.Error, ValueError): return None
def suit(f):
    """appelle f à chaque fenêtre qui s'ouvre, se ferme, change de nom ou prend la main"""
    from gi.repository import Gio; return Gio.bus_get_sync(Gio.BusType.SESSION).signal_subscribe(None, NOM, "Change", "/", None, 0, lambda *a: f(*a[5].unpack()))
def fenetres(): return demande("fenetres") or []          # la plus récemment utilisée d'abord : {id, app, titre, active, reduite, agrandie, plein, bureau, ecran}
def active(): return next((f for f in fenetres() if f["active"]), None)
def geste(*g): return demande("geste", *g)
# --- l'écran
def sorties():
    """[{nom, l, h, hz, x, y, echelle, sens, modes: [(l, h, hz)], actif}]"""
    try: L = json.loads(subprocess.run(["wlr-randr", "--json"], capture_output=True, text=True, timeout=8).stdout)
    except (OSError, ValueError, subprocess.SubprocessError): return []
    R = []
    for o in L:
        M = o.get("modes") or []; m = next((x for x in M if x.get("current")), M[0] if M else {"width": 1280, "height": 720, "refresh": 60}); p = o.get("position") or {}
        R.append({"nom": o["name"], "l": m["width"], "h": m["height"], "hz": m.get("refresh") or 60, "x": p.get("x", 0), "y": p.get("y", 0), "echelle": o.get("scale") or 1, "sens": o.get("transform") or "normal", "modes": [(x["width"], x["height"], x.get("refresh") or 60) for x in M], "actif": bool(o.get("enabled"))})
    return R
def etendue():
    """largeur et hauteur de tous les écrans réunis, en points de la mise en page"""
    L = [o for o in sorties() if o["actif"]] or [{"x": 0, "y": 0, "l": 1280, "h": 720, "echelle": 1, "sens": "normal"}]; T = lambda o: (o["h"], o["l"]) if o["sens"] in ("90", "270", "flipped-90", "flipped-270") else (o["l"], o["h"])
    return max(o["x"] + round(T(o)[0] / o["echelle"]) for o in L), max(o["y"] + round(T(o)[1] / o["echelle"]) for o in L)
def photo(zone=None, fichier=None):
    """l'écran en PNG ; zone : (x, y, largeur, hauteur). Rend les octets, ou écrit le fichier"""
    c = ["grim", *(["-g", "{},{} {}x{}".format(*(round(v) for v in zone))] if zone else []), fichier or "-"]
    try: r = subprocess.run(c, capture_output=True, timeout=20)
    except (OSError, subprocess.SubprocessError): return None
    return None if r.returncode else fichier or r.stdout
def choisis():
    """la personne trace un rectangle : (x, y, largeur, hauteur), ou None si elle renonce"""
    r = subprocess.run(["slurp", "-d", "-b", "080a2066", "-c", "2196d8ff", "-w", "2", "-F", "Inter"], capture_output=True, text=True).stdout; m = re.match(r"(-?\d+),(-?\d+) (\d+)x(\d+)", r); return tuple(int(v) for v in m.groups()) if m and int(m[3]) > 3 and int(m[4]) > 3 else None
def film(zone, ips, tuyau):
    """l'écran, image par image, sans compression, dans un tuyau ; lire en bgr0. Rend le programme lancé"""
    x, y, l, h = zone; os.path.exists(tuyau) or os.mkfifo(tuyau, 0o600)
    return subprocess.Popen(["wf-recorder", "-y", "-D", "-r", str(ips), "-g", f"{x},{y} {l}x{h}", "-c", "rawvideo", "-x", "bgr0", "-m", "rawvideo", "-f", tuyau], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
# --- le presse-papiers
def colle(primaire=False):
    try: return subprocess.run(["wl-paste", "-n", "-t", "text", *(["-p"] if primaire else [])], capture_output=True, timeout=4).stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError): return ""
def copie(t, genre=None):
    """le texte reste disponible après la fermeture de l'outil"""
    subprocess.run(["wl-copy", *(["-t", genre] if genre else [])], input=t if isinstance(t, bytes) else t.encode(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=6)
# --- écrire et cliquer
BOUT = ("-p", "F35")          # GTK oublie la dernière touche d'un clavier : on lui en donne une de trop, jamais enfoncée
def tape(t): subprocess.run(["wtype", "-d", "4", "-", *BOUT], input=t.encode(), capture_output=True, timeout=120)
def appuie(*k): subprocess.run(["wtype", *k, *BOUT], capture_output=True, timeout=10)
class Souris:
    """le pointeur, déplacé par le protocole prévu pour ça. Personne ne peut lire où il est : c'est voulu"""
    B = {1: 0x110, 2: 0x112, 3: 0x111}
    def __init__(s):
        import atexit, sys; ici = os.path.dirname(os.path.abspath(__file__)); ici in sys.path or sys.path.insert(0, ici)
        from pywayland.client import Display; from protocoles.wlr_virtual_pointer_unstable_v1 import ZwlrVirtualPointerManagerV1 as M
        s.d = Display(); s.d.connect(); atexit.register(s.d.disconnect); r = s.d.get_registry(); T = {}; r.dispatcher["global"] = lambda r, i, n, v: T.__setitem__(n, i); s.d.roundtrip()
        if M.name not in T: raise OSError("pas de souris")
        s.p = r.bind(T[M.name], M, 1).create_virtual_pointer(None); s.L, s.H = etendue(); s.x = s.y = 0
    def ou(s): return s.x, s.y, 0
    def _t(s): return int(time.monotonic() * 1000) & 0xffffffff
    def va(s, x, y): s.x, s.y = int(x), int(y); s.p.motion_absolute(s._t(), max(0, s.x), max(0, s.y), s.L, s.H); s.p.frame(); s.d.roundtrip()
    def bouton(s, b, bas): s.p.button(s._t(), s.B.get(b, 0x110), 1 if bas else 0); s.p.frame(); s.d.roundtrip()
    def clic(s, b=1, fois=1):
        for _ in range(fois): s.bouton(b, 1); time.sleep(.03); s.bouton(b, 0); time.sleep(.06)
# --- nos fenêtres passagères : au-dessus de tout, à l'endroit voulu
def flotte(w, clavier=True, traverse=False, x=None, y=None, plein=False, nom="djetos", devant=True):
    """à appeler avant de montrer la fenêtre. Sans x ni y, elle est au milieu. Ensuite, w.move() marche de nouveau"""
    if not VOL: return False
    import gi
    try: gi.require_version("GtkLayerShell", "0.1"); from gi.repository import GtkLayerShell as S, Gdk
    except (ValueError, ImportError): return False
    if not S.is_supported(): return False
    S.init_for_window(w); S.set_namespace(w, nom); S.set_layer(w, S.Layer.OVERLAY if devant else S.Layer.TOP); S.set_keyboard_mode(w, S.KeyboardMode.EXCLUSIVE if clavier == "seul" else S.KeyboardMode.ON_DEMAND if clavier else S.KeyboardMode.NONE); S.set_exclusive_zone(w, -1 if plein else 0)
    def va(x, y):
        d = Gdk.Display.get_default(); m = d.get_monitor_at_point(int(x), int(y)); g = m.get_geometry(); S.set_monitor(w, m); S.set_exclusive_zone(w, -1)
        for e in (S.Edge.LEFT, S.Edge.TOP): S.set_anchor(w, e, True)
        S.set_margin(w, S.Edge.LEFT, int(x) - g.x); S.set_margin(w, S.Edge.TOP, int(y) - g.y)
    if plein: [S.set_anchor(w, e, True) for e in (S.Edge.LEFT, S.Edge.RIGHT, S.Edge.TOP, S.Edge.BOTTOM)]; w.move = lambda x, y: S.set_monitor(w, Gdk.Display.get_default().get_monitor_at_point(int(x), int(y)))
    else: w.move = va
    if x is not None: w.move(x, y)
    if traverse: import cairo; w.connect("realize", lambda *_: w.input_shape_combine_region(cairo.Region()))
    return True
class Icone:
    """une icône près de l'heure : un clic ouvre son menu. Sous X11, Gtk.StatusIcon s'en charge"""
    def __init__(s, cle, image, titre, menu):
        import gi; s.i = None; s.menu = menu; menu.show_all()
        try: gi.require_version("AyatanaAppIndicator3", "0.1"); from gi.repository import AyatanaAppIndicator3 as A
        except (ValueError, ImportError): return
        s.A = A; s.i = A.Indicator.new(cle, image, A.IndicatorCategory.APPLICATION_STATUS); s.i.set_title(titre); s.i.set_menu(menu); s.i.set_status(A.IndicatorStatus.ACTIVE)
    def set_visible(s, v): s.i and s.i.set_status(s.A.IndicatorStatus.ACTIVE if v else s.A.IndicatorStatus.PASSIVE)
    def set_tooltip_text(s, t): s.i and s.i.set_title(t)
    def image(s, f, t=""): s.i and s.i.set_icon_full(f, t)
    def change(s, menu): s.menu = menu; menu.show_all(); s.i and s.i.set_menu(menu)
