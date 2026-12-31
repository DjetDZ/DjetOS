"""L'envol, sans fenêtre : ce PC peut-il s'en servir, choisir l'affichage de la prochaine session, revenir en arrière."""
import glob, json, os, re, shutil, subprocess, time
from djet_vol import VOL
H = os.path.expanduser("~"); DOS = f"{H}/.config/djetos-envol"; CONF = f"{H}/.config/djetos-envol.json"; NOUVEAU, ANCIEN = "djetos-envol", "xfce"
PAQUETS = ("labwc", "Xwayland", "grim", "slurp", "wl-copy", "wtype", "wlr-randr", "gtklock", "swayidle", "wf-recorder", "wayvnc")
def lire():
    try: d = json.load(open(CONF)); return d if isinstance(d, dict) else {}
    except (OSError, ValueError): return {}
def ecrire(**k): d = {**lire(), **k}; os.makedirs(os.path.dirname(CONF), exist_ok=True); json.dump(d, open(CONF + "~", "w")); os.replace(CONF + "~", CONF)
def _lit(f):
    try: return open(f, errors="replace").read()
    except OSError: return ""
def base(): m = re.search(r"^VERSION_CODENAME=(\w+)", _lit(os.environ.get("DJET_OSR", "/etc/os-release")), re.M); n = re.search(r"^UBUNTU_CODENAME=(\w+)", _lit(os.environ.get("DJET_OSR", "/etc/os-release")), re.M); return (n or m or [0, ""])[1]
def manque(): return [p for p in PAQUETS if not shutil.which(p, path=os.environ.get("PATH", "") + ":/usr/bin")] + ([] if glob.glob("/usr/lib/python3/dist-packages/pywayland") and glob.glob("/usr/lib/*/girepository-1.0/GtkLayerShell-0.1.typelib") else ["pywayland"])
def nvidia(): m = re.search(r"Kernel Module(?: for \S+)?\s+(\d+)\.", _lit(os.environ.get("DJET_NVIDIA", "/proc/driver/nvidia/version"))); return int(m[1]) if m else None
def cartes(): return glob.glob(os.environ.get("DJET_DRI", "/dev/dri") + "/card*")
def aides():
    """les réglages d'accessibilité en service que le nouvel affichage ne sait pas encore rendre"""
    try: import djet_egal as E; c = E.lire()
    except Exception: return []
    return [k for k in ("lecteur", "sejour", "collantes", "lentes", "rebond", "souris", "clavier") if c.get(k)]
def pret():
    """[(cle, bloque ?)] : ce qui empêche ou gêne. Vide : tout va bien"""
    r = []; v = nvidia(); b = base()
    if b in ("noble", "jammy"): return [("base", True)]
    if not VOL and not cartes(): r.append(("carte", True))
    if manque(): r.append(("paquets", False))
    if v is not None: r.append(("nvidia-vieux", True) if v < 555 else ("nvidia", False))
    if aides(): r.append(("aides", False))
    if os.path.exists(f"{H}/.config/djetos-tablette"): r.append(("tablette", False))
    return r
# --- quelle session à la prochaine ouverture
def choisi(): return lire().get("session") == NOUVEAU
def choisit(s):
    """l'écran de connexion lit AccountsService, et ~/.dmrc quand il n'est pas là"""
    ecrire(session=s); u = f"/org/freedesktop/Accounts/User{os.getuid()}"
    for m in ("SetXSession", "SetSession"): subprocess.run(["busctl", "--system", "call", "org.freedesktop.Accounts", u, "org.freedesktop.Accounts.User", m, "s", s], capture_output=True, timeout=20)
    try: open(f"{H}/.dmrc", "w").write(f"[Desktop]\nSession={s}\n")
    except OSError: pass
def active(): choisit(NOUVEAU); ecrire(confirme=False, echec="")
def revient(raison=""): choisit(ANCIEN); ecrire(echec=raison, quand=time.time())
def sort(): subprocess.Popen(["xfce4-session-logout", "--logout"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
def doux(v=None):
    """dessiner avec le processeur, pour une carte graphique capricieuse"""
    f = DOS + "/doux"
    if v is None: return os.path.exists(f)
    os.makedirs(DOS, exist_ok=True); open(f, "w").close() if v else os.path.exists(f) and os.unlink(f)
# --- la veille et le verrou
def xf(c, p, d=""): r = subprocess.run(["xfconf-query", "-c", c, "-p", p], capture_output=True, text=True); return r.stdout.strip() if not r.returncode else d
def veille():
    """la commande qui verrouille après un moment sans rien faire, et avant la mise en veille ; réglages de l'économiseur d'écran de Xfce"""
    S = "xfce4-screensaver"; mn = xf(S, "/saver/idle-activation/delay", "5"); mn = int(mn) if mn.isdigit() else 5; ok = xf(S, "/saver/enabled", "true") == "true" and xf(S, "/saver/idle-activation/enabled", "true") == "true"; v = xf(S, "/lock/enabled", "true") == "true" and os.environ.get("USER") != "partage"
    return ["swayidle", "-w", *(["timeout", str(mn * 60), "djet-envol --verrou"] if ok and v and mn else []), *(["before-sleep", "djet-envol --verrou", "lock", "djet-envol --verrou"] if v else [])]
STYLE = """window { background-size: cover; background-position: center; background-color: #0d1233; } #window-box { background: rgba(13,18,51,.82); border: 1px solid rgba(160,180,255,.22); border-radius: 18px; padding: 28px 36px; } #clock-label { font-size: 58px; font-weight: 700; color: #e6ebff; } #date-label { color: #aab4dc; font-size: 17px; margin-bottom: 14px; } label { color: #e6ebff; } #error-label { color: #fb7185; } #warning-label { color: #fbbf24; } entry { border-radius: 9px; min-height: 34px; min-width: 260px; background: rgba(255,255,255,.08); color: #fff; border: 1px solid rgba(160,180,255,.3); } button { border-radius: 9px; background: #2196d8; color: #fff; border: none; box-shadow: none; text-shadow: none; }"""
def verrou():
    if not VOL: os.execvp("xflock4", ["xflock4"])
    if subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", "gtklock"], capture_output=True).stdout: return
    os.makedirs(DOS, exist_ok=True); f = DOS + "/verrou.css"; fond = "/usr/share/djetos/wallpaper.png"
    try: import djet_horizon as Z; fond = Z.image(Z.voulu()) or fond
    except Exception: pass
    open(f, "w").write(STYLE); os.execvp("gtklock", ["gtklock", "-d", "-S", "-D", "%A %B %-d" if (os.environ.get("LC_TIME") or os.environ.get("LANG", "")).startswith("en_US") else "%A %-d %B", "-s", f, *(["-b", fond] if os.path.exists(fond) else [])])
# --- les touches du haut du clavier, que la barre n'attrape plus
def bulle(icone, t, v=None): subprocess.run(["notify-send", "-a", "DjetOS", "-t", "1200", "-i", icone, "-h", "string:x-canonical-private-synchronous:touche", *(["-h", f"int:value:{v}"] if v is not None else []), t])
def son(o):
    from djet_langue import tr
    p = lambda *c: subprocess.run(["pactl", *c], capture_output=True, text=True).stdout
    if o == "micro": p("set-source-mute", "@DEFAULT_SOURCE@", "toggle"); m = "yes" in p("get-source-mute", "@DEFAULT_SOURCE@") ; return bulle("microphone-sensitivity-muted" if m else "microphone-sensitivity-high", tr("Micro coupé") if m else tr("Micro ouvert"))
    if o == "muet": p("set-sink-mute", "@DEFAULT_SINK@", "toggle")
    v = int((re.search(r"(\d+)%", p("get-sink-volume", "@DEFAULT_SINK@")) or [0, 0])[1])
    if o in "+-": p("set-sink-mute", "@DEFAULT_SINK@", "0"); v = max(0, min(100, (v + 5 if o == "+" else v - 5) // 5 * 5)); p("set-sink-volume", "@DEFAULT_SINK@", f"{v}%")
    m = "yes" in p("get-sink-mute", "@DEFAULT_SINK@"); bulle("audio-volume-muted" if m or not v else "audio-volume-low" if v < 34 else "audio-volume-medium" if v < 67 else "audio-volume-high", tr("Son coupé") if m else tr("Volume"), 0 if m else v)
def lumiere(o):
    from djet_langue import tr; import djet_econome as E; B = E.Bureau(); v = B.lumiere()
    if v is None: return
    v = max(1, min(100, v + (5 if v < 20 or v == 20 and o == "-" else 10) * (1 if o == "+" else -1))); B.lumiere(v); bulle("display-brightness", tr("Luminosité"), v)
def lecture(o):
    """pause, suivant, précédent : au lecteur qui joue, sinon au premier"""
    from gi.repository import Gio, GLib
    if o not in ("PlayPause", "Next", "Previous", "Stop"): return
    c = Gio.bus_get_sync(Gio.BusType.SESSION); A = lambda n, i, m, v: c.call_sync(n, "/org/mpris/MediaPlayer2" if n.startswith("org.mpris") else "/", i, m, v, None, 0, 1500, None).unpack(); L = [n for n in A("org.freedesktop.DBus", "org.freedesktop.DBus", "ListNames", None)[0] if n.startswith("org.mpris.MediaPlayer2.")]
    def joue(n):
        try: return A(n, "org.freedesktop.DBus.Properties", "Get", GLib.Variant("(ss)", ("org.mpris.MediaPlayer2.Player", "PlaybackStatus")))[0] == "Playing"
        except GLib.Error: return False
    L.sort(key=lambda n: not joue(n)); L and A(L[0], "org.mpris.MediaPlayer2.Player", o, None)
