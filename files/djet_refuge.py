"""Le refuge, le moteur : concentration, pauses, soirées calmes, temps passé. Rien ne sort du PC."""
import ctypes as C, datetime as D, json, math, os, re, subprocess, time, unicodedata
import djet_vol
H = os.path.expanduser("~"); CONF = f"{H}/.config/djetos-refuge.json"; DATA = f"{H}/.local/share/djetos/refuge.json"; VIF = os.environ.get("XDG_RUNTIME_DIR", "/tmp") + "/djet-refuge.json"
DEFAUT = {"distractions": ["YouTube", "TikTok", "Instagram", "Facebook", "Netflix", "Twitch", "Reddit", "Discord", "Steam"], "couper": True, "duree": 25, "pauses": False, "travail": 50, "repos": 5, "yeux": False, "soir": False, "soleil": True, "debut": "20:00", "fin": "07:00", "chaleur": 3600, "silence": False, "coucher": "", "temps": False}
def lire(f, d):
    try: v = json.load(open(f)); return v if isinstance(v, type(d)) else d
    except (OSError, ValueError): return d
def ecrire(f, v): os.makedirs(os.path.dirname(f), exist_ok=True); json.dump(v, open(f + "~", "w"), ensure_ascii=False); os.replace(f + "~", f)
def conf(**k):
    c = DEFAUT | {a: b for a, b in lire(CONF, {}).items() if a in DEFAUT}
    if k: c |= k; ecrire(CONF, c)
    return c
def utile(c=None): c = c or conf(); return any(c[k] for k in ("pauses", "yeux", "soir", "silence", "temps")) or bool(c["coucher"])
def plat(t): return "".join(x for x in unicodedata.normalize("NFD", str(t).lower()) if unicodedata.category(x) != "Mn")
def minutes(t):
    m = re.fullmatch(r"\s*(\d{1,2})\s*(?:[:hH.]\s*(\d{2})?)?\s*", t or ""); return int(m[1]) * 60 + int(m[2] or 0) if m and int(m[1]) < 24 and int(m[2] or 0) < 60 else None
def entre(m, a, b): return a <= m < b if a <= b else m >= a or m < b
def distrait(titre, classe, mots):
    """le premier mot de la liste que contient la fenêtre, en mot entier : « X » ne doit pas toucher « Xfce »"""
    t = plat(f"{titre} {classe}"); return next((m for m in mots if m.strip() and re.search(rf"(?<!\w){re.escape(plat(m.strip()))}(?!\w)", t)), None)
# --- le soleil et la couleur
def soleil(la, lo, jour, decalage):
    """(lever, coucher) en minutes de l'heure du PC ; None si le soleil ne se lève ou ne se couche pas ce jour-là (formule NOAA, à deux minutes près)"""
    g = 2 * math.pi / 365 * (jour.timetuple().tm_yday - 1); e = 229.18 * (.000075 + .001868 * math.cos(g) - .032077 * math.sin(g) - .014615 * math.cos(2 * g) - .040849 * math.sin(2 * g))
    d = .006918 - .399912 * math.cos(g) + .070257 * math.sin(g) - .006758 * math.cos(2 * g) + .000907 * math.sin(2 * g) - .002697 * math.cos(3 * g) + .00148 * math.sin(3 * g); p = math.radians(la)
    c = math.cos(math.radians(90.833)) / (math.cos(p) * math.cos(d)) - math.tan(p) * math.tan(d)
    if abs(c) > 1: return None
    h = math.degrees(math.acos(c)); return tuple(round(720 - 4 * (lo + s * h) - e + decalage) % 1440 for s in (1, -1))
def bornes(c, jour=None, lieu=None):
    """(début, fin) de la soirée, en minutes"""
    a, b = minutes(c["debut"]), minutes(c["fin"]); a, b = 1200 if a is None else a, 420 if b is None else b
    if c["soleil"] and lieu:
        j = jour or D.date.today(); z = D.datetime.combine(j, D.time(12)).astimezone().utcoffset().total_seconds() / 60; s = soleil(lieu[0], lieu[1], j, z)
        if s: b, a = s
    return a, b
def kelvin(m, a, b, chaud, fondu=40):
    """6500 le jour, « chaud » la nuit, avec un fondu de 40 minutes à chaque bout"""
    if entre(m, a, b): k = min(1, ((m - a) % 1440) / fondu)
    else: k = max(0, 1 - ((m - b) % 1440) / fondu)
    return round(6500 + (chaud - 6500) * k)
def rgb(k):
    t = k / 100; r = 1 if t <= 66 else 1.292936 * (t - 60) ** -.1332047592; v = .390081579 * math.log(t) - .631841444 if t <= 66 else 1.129890861 * (t - 60) ** -.0755148492; b = 1 if t >= 66 else 0 if t <= 19 else .543206789 * math.log(t - 10) - 1.19625408914; n = [min(1, max(0, x)) for x in (r, v, b)]; return tuple(n) if k < 6500 else (1, 1, 1)
# --- le rythme des pauses
class Rythme:
    """compte le temps passé devant l'écran ; une absence assez longue vaut une pause"""
    def __init__(self, travail, repos): self.travail, self.repos, self.fait, self.attente = travail, repos, 0, 0
    def bat(self, dt, inactif, occupe=False):
        """True quand c'est l'heure de la pause ; jamais pendant un film, un jeu ou un appel"""
        if inactif >= self.repos: self.fait = 0; self.attente = 0; return False
        if inactif < 60: self.fait += dt
        self.attente = max(0, self.attente - dt)
        return self.fait >= self.travail and not occupe and not self.attente
    def plus_tard(self, s=300): self.attente = s
    def pris(self): self.fait = 0; self.attente = 0
    def reprend(self): self.fait = self.travail; self.plus_tard()
# --- l'écran sous Wayland : le gardien de L'envol répond
class Vol:
    def active(self): w = djet_vol.active(); return (w["id"], w["titre"], w["app"], w["plein"]) if w else (0, "", "", False)
    def inactif(self): return djet_vol.demande("inactif") or 0
    def teinte(self, k): self.teint = k; return djet_vol.demande("teinte", round(k)) or 0
    teint = None
def Ecran(): return Vol() if djet_vol.VOL else X11()
# --- l'écran (X11, sans programme en plus)
class X11:
    def __init__(self):
        x = self.x = C.CDLL("libX11.so.6"); P, U, I = C.c_void_p, C.c_ulong, C.c_int; x.XOpenDisplay.restype = P; x.XOpenDisplay.argtypes = [C.c_char_p]; x.XDefaultRootWindow.restype = U; x.XDefaultRootWindow.argtypes = [P]; x.XInternAtom.restype = U; x.XInternAtom.argtypes = [P, C.c_char_p, I]; x.XFree.argtypes = [P]; x.XSync.argtypes = [P, I]
        x.XGetWindowProperty.argtypes = [P, U, U, C.c_long, C.c_long, I, U, C.POINTER(U), C.POINTER(I), C.POINTER(U), C.POINTER(U), C.POINTER(P)]
        self.muet = C.CFUNCTYPE(I, P, P)(lambda *_: 0); x.XSetErrorHandler.argtypes = [P]; x.XSetErrorHandler(C.cast(self.muet, P)); self.d = x.XOpenDisplay(None)   # une fenêtre qui se ferme pendant la lecture n'est pas une erreur
        if not self.d: raise RuntimeError("pas d'écran")
        self.r = x.XDefaultRootWindow(self.d); self.a = {n: x.XInternAtom(self.d, n.encode(), 0) for n in ("_NET_ACTIVE_WINDOW", "_NET_WM_NAME", "WM_CLASS", "_NET_WM_STATE", "_NET_WM_STATE_FULLSCREEN")}; self.s = self.rr = None; self.teint = None
    def prop(self, w, n):
        t, f, k, reste, p = C.c_ulong(), C.c_int(), C.c_ulong(), C.c_ulong(), C.c_void_p()
        if self.x.XGetWindowProperty(self.d, w, self.a[n], 0, 1024, 0, 0, C.byref(t), C.byref(f), C.byref(k), C.byref(reste), C.byref(p)) or not p.value: return None
        v = C.string_at(p.value, k.value) if f.value == 8 else [C.cast(p, C.POINTER(C.c_ulong))[i] for i in range(k.value)] if f.value == 32 else None; self.x.XFree(p); return v
    def active(self):
        """(identifiant, titre, classe, plein écran) de la fenêtre utilisée"""
        w = (self.prop(self.r, "_NET_ACTIVE_WINDOW") or [0])[0]
        if not w: return 0, "", "", False
        c = (self.prop(w, "WM_CLASS") or b"").split(b"\0"); return w, (self.prop(w, "_NET_WM_NAME") or b"").decode("utf-8", "replace"), (c[1] if len(c) > 1 else c[0]).decode("utf-8", "replace"), self.a["_NET_WM_STATE_FULLSCREEN"] in (self.prop(w, "_NET_WM_STATE") or [])
    def inactif(self):
        """secondes depuis la dernière touche ou le dernier geste"""
        if not self.s:
            s = self.s = C.CDLL("libXss.so.1")
            class I(C.Structure): _fields_ = [("w", C.c_ulong), ("state", C.c_int), ("kind", C.c_int), ("til", C.c_ulong), ("idle", C.c_ulong), ("mask", C.c_ulong)]
            s.XScreenSaverAllocInfo.restype = C.POINTER(I); s.XScreenSaverQueryInfo.argtypes = [C.c_void_p, C.c_ulong, C.POINTER(I)]; self.i = s.XScreenSaverAllocInfo()
        self.s.XScreenSaverQueryInfo(self.d, self.r, self.i); return self.i.contents.idle / 1000
    def teinte(self, k):
        """réchauffe l'écran ; 6500 : couleurs normales"""
        if not self.rr:
            r = self.rr = C.CDLL("libXrandr.so.2"); P, U = C.c_void_p, C.c_ulong
            class Res(C.Structure): _fields_ = [("t", U), ("ct", U), ("ncrtc", C.c_int), ("crtcs", C.POINTER(U))]
            class Gam(C.Structure): _fields_ = [("size", C.c_int), ("r", C.POINTER(C.c_ushort)), ("g", C.POINTER(C.c_ushort)), ("b", C.POINTER(C.c_ushort))]
            r.XRRGetScreenResourcesCurrent.restype = C.POINTER(Res); r.XRRGetScreenResourcesCurrent.argtypes = [P, U]; r.XRRFreeScreenResources.argtypes = [C.POINTER(Res)]; r.XRRGetCrtcGammaSize.argtypes = [P, U]; r.XRRAllocGamma.restype = C.POINTER(Gam); r.XRRAllocGamma.argtypes = [C.c_int]; r.XRRSetCrtcGamma.argtypes = [P, U, C.POINTER(Gam)]; r.XRRFreeGamma.argtypes = [C.POINTER(Gam)]
        r = self.rr; R = r.XRRGetScreenResourcesCurrent(self.d, self.r); m = rgb(k); n = 0
        if not R: return 0
        for i in range(R.contents.ncrtc):
            c = R.contents.crtcs[i]; t = r.XRRGetCrtcGammaSize(self.d, c)
            if t < 2: continue
            g = r.XRRAllocGamma(t)
            for q, f in zip((g.contents.r, g.contents.g, g.contents.b), m):
                for j in range(t): q[j] = round(65535 * j / (t - 1) * f)
            r.XRRSetCrtcGamma(self.d, c, g); r.XRRFreeGamma(g); n += 1
        r.XRRFreeScreenResources(R); self.x.XSync(self.d, 0); self.teint = k; return n
def en_appel():
    """un logiciel écoute le micro (appel, visio, enregistrement), autre que l'écoute de DjetOS"""
    try: t = subprocess.run(["pactl", "-f", "json", "list", "source-outputs"], capture_output=True, text=True, timeout=5).stdout; return any("djet" not in json.dumps(x.get("properties", {})).lower() and "parec" not in json.dumps(x.get("properties", {})).lower() for x in json.loads(t or "[]"))
    except (OSError, ValueError, subprocess.SubprocessError, AttributeError): return False
MARQUE = f"{H}/.config/djetos-refuge-silence"   # si le PC s'éteint en plein calme, les notifications reviennent à la session suivante
def silence(oui):
    if oui: os.makedirs(os.path.dirname(MARQUE), exist_ok=True); open(MARQUE, "w").close()
    elif os.path.exists(MARQUE): os.remove(MARQUE)
    subprocess.run(["xfconf-query", "-c", "xfce4-notifyd", "-p", "/do-not-disturb", "-n", "-t", "bool", "-s", "true" if oui else "false"], capture_output=True)
def silencieux(): return subprocess.run(["xfconf-query", "-c", "xfce4-notifyd", "-p", "/do-not-disturb"], capture_output=True, text=True).stdout.strip() == "true"
# --- la concentration et le temps passé
def note(cle, quoi, sec, jour=None):
    d = lire(DATA, {}); j = d.setdefault(jour or D.date.today().isoformat(), {}); x = j.setdefault(cle, {} if quoi else 0)
    if quoi: x[quoi] = x.get(quoi, 0) + sec
    else: j[cle] = x + sec
    for v in sorted(d)[:-35]: del d[v]      # cinq semaines, pas plus
    ecrire(DATA, d)
def semaine(cle, fin=None): f = fin or D.date.today(); d = lire(DATA, {}); return [((f - D.timedelta(k)), d.get((f - D.timedelta(k)).isoformat(), {}).get(cle, 0)) for k in range(6, -1, -1)]
def en_cours(n=None): v = lire(VIF, {}); return v if v.get("fin", 0) > (n or time.time()) else None
