"""L'orchestre, sans fenêtre : les dispositions, les activités, reconnaître un logiciel, poser une fenêtre au bon endroit."""
import ctypes as C, json, math, os, re, subprocess, unicodedata, uuid
H = os.path.expanduser("~"); CONF = f"{H}/.config/djetos-orchestre.json"
COULEURS = ("#22d3ee", "#60a5fa", "#a78bfa", "#fb7185", "#f97316", "#fbbf24", "#4ade80", "#94a3b8")
SYMBOLES = {"bureau": "user-desktop-symbolic", "travail": "x-office-document-symbolic", "etudes": "accessories-dictionary-symbolic", "creation": "applications-graphics-symbolic", "jeux": "applications-games-symbolic", "detente": "emblem-music-symbolic", "famille": "avatar-default-symbolic", "web": "web-browser-symbolic", "code": "utilities-terminal-symbolic", "message": "mail-unread-symbolic", "maison": "user-home-symbolic", "coeur": "emblem-favorite-symbolic"}
IDEES = (("Travail", "travail", 1, ("libreoffice-writer", "libreoffice-calc", "org.gnome.Evolution")), ("Études", "etudes", 2, ("org.gnome.Epiphany", "libreoffice-writer", "djet-mentor")), ("Création", "creation", 3, ("djet-pinceau", "gimp", "djet-studio")), ("Jeux", "jeux", 4, ("djet-arcade",)), ("Détente", "detente", 6, ("djet-scene", "djet-bibliotheque")))
MAX = 12; NOM = "org.djetos.Orchestre"
def plat(t): return " ".join("".join(x if x.isalnum() else " " for x in unicodedata.normalize("NFD", str(t).lower()) if unicodedata.category(x) != "Mn").split())
# --- les dispositions, en fractions de l'écran : x, y, largeur, hauteur
FORMES = ("moitie", "deuxtiers", "trois", "principal", "quatre", "bandes"); PLACES = {"moitie": 2, "deuxtiers": 2, "trois": 3, "principal": 3, "quatre": 4, "bandes": 2}
def colonne(x, l, n): return [(x, i / n, l, 1 / n) for i in range(n)]
def cellules(forme, n, r=.5, haut=False):
    """n places pour n fenêtres ; r : la part de la première. haut : un écran plus haut que large, tout se tourne"""
    if n < 1: return []
    if haut: return [(y, x, h, l) for x, y, l, h in cellules({"bandes": "moitie"}.get(forme, forme), n, r)] if forme != "bandes" else cellules("moitie", n, r)
    if n == 1: return [(0, 0, 1, 1)]
    r = max(.2, min(.8, r))
    if forme == "auto": forme = "moitie" if n == 2 else "principal" if n == 3 else "quatre"
    if forme == "bandes" and n > 2: return [(0, 0, 1, r)] + [(i / (n - 1), r, 1 / (n - 1), 1 - r) for i in range(n - 1)]
    if forme == "bandes": return [(0, 0, 1, r)] + [(0, r + (1 - r) * i / (n - 1), 1, (1 - r) / (n - 1)) for i in range(n - 1)]
    if forme == "deuxtiers": forme = "moitie"; r = r if abs(r - .5) > .01 else 2 / 3
    if forme == "moitie" and n == 2: return [(0, 0, r, 1), (r, 0, 1 - r, 1)]
    if forme in ("moitie", "trois") and n <= 3 or forme == "trois" and n == 2:
        a = r if abs(r - .5) > .01 else 1 / n; return [(0, 0, a, 1)] + [(a + (1 - a) * i / (n - 1), 0, (1 - a) / (n - 1), 1) for i in range(n - 1)]
    if forme == "principal" and n <= 5: return [(0, 0, r, 1)] + colonne(r, 1 - r, n - 1)
    # la grille : des colonnes, celles de droite portent les fenêtres en plus
    k = math.ceil(math.sqrt(n)); b, plus = divmod(n, k); L = [b + (1 if i >= k - plus else 0) for i in range(k)]; a = r if abs(r - .5) > .01 else 1 / k; X = [(0, a)] + [(a + (1 - a) * i / (k - 1), (1 - a) / (k - 1)) for i in range(k - 1)]
    return [c for (x, l), q in zip(X, L) for c in colonne(x, l, q)]
def boites(forme, n, zone, r=.5, marge=8):
    """les mêmes, en points, avec un peu d'air entre les fenêtres ; zone : x, y, largeur, hauteur"""
    X, Y, W, Ht = zone; m = marge; D = []
    for x, y, l, h in cellules(forme, n, r, Ht > W * 1.05):
        g, t, d, b = X + m / 2 + x * (W - m), Y + m / 2 + y * (Ht - m), X + m / 2 + (x + l) * (W - m), Y + m / 2 + (y + h) * (Ht - m); g, t, d, b = (round(v) for v in (g + m / 2, t + m / 2, d - m / 2, b - m / 2)); D.append((g, t, max(60, d - g), max(60, b - t)))
    return D
def convient(forme, n, zone, r, marge, M):
    """le partage le plus proche de r où chaque fenêtre a la taille qu'elle réclame ; M : (largeur, hauteur) minimales, dans l'ordre"""
    def manque(q): return sum(max(0, m[0] - b[2]) + max(0, m[1] - b[3]) for m, b in zip(M, boites(forme, n, zone, q, marge)))
    if n < 2 or not manque(r): return r
    return min([r] + [i / 50 for i in range(10, 41)], key=lambda q: (round(manque(q) / 8), abs(q - r)))
def capacite(zone): return max(1, min(9, int(zone[2] // 380) * max(1, int(zone[3] // 280))))
def attribue(F, D):
    """qui va où : chaque fenêtre prend la place la plus proche d'elle ; la première de la liste choisit d'abord. F, D : boîtes"""
    if len(F) <= 1: return list(range(len(F)))
    c = lambda b: (b[0] + b[2] / 2, b[1] + b[3] / 2); libres = list(range(len(D))); r = []
    for i, f in enumerate(F): k = min(libres, key=lambda j: math.dist(c(f), c(D[j]))) if i else (0 if len(D) < 3 and len(F) < 2 else min(libres, key=lambda j: math.dist(c(f), c(D[j])))); libres.remove(k); r.append(k)
    return r
def dans(x, y, D): return next((i for i, (a, b, l, h) in enumerate(D) if a <= x < a + l and b <= y < b + h), None)
def reste(b, zone, tol=40):
    """la fenêtre b est collée à une moitié ou à un coin : les places encore vides à côté, sinon []"""
    X, Y, W, Ht = zone; x, y, l, h = b; pr = lambda a, c: abs(a - c) <= tol; g, d, t, bas = pr(x, X), pr(x + l, X + W), pr(y, Y), pr(y + h, Y + Ht)
    if t and bas and g != d and W * .2 < l < W * .8: return [(X, Y, x - X, Ht)] if d else [(x + l, Y, X + W - x - l, Ht)]
    if g and d and t != bas and Ht * .2 < h < Ht * .8: return [(X, Y, W, y - Y)] if bas else [(X, y + h, W, Y + Ht - y - h)]
    if g != d and t != bas and abs(l - W / 2) < W * .1 and abs(h - Ht / 2) < Ht * .12: lx, ly = W // 2, Ht // 2; C4 = [(X, Y, lx, ly), (X + W - lx, Y, lx, ly), (X, Y + Ht - ly, lx, ly), (X + W - lx, Y + Ht - ly, lx, ly)]; moi = min(C4, key=lambda q: abs(q[0] - x) + abs(q[1] - y)); return [q for q in C4 if q != moi]
    return []
# --- les activités
def activite(d=None, i=0):
    d = d if isinstance(d, dict) else {}; T = lambda k, n=60: [str(x)[:500] for x in d.get(k) or [] if isinstance(x, str) and x][:n] if isinstance(d.get(k), list) else []; P = d.get("places") if isinstance(d.get("places"), dict) else {}
    return {"id": str(d.get("id") or uuid.uuid4().hex[:8])[:12], "nom": " ".join(str(d.get("nom") or "").split())[:40] or f"{i + 1}", "icone": d.get("icone") if d.get("icone") in SYMBOLES else "bureau", "couleur": d.get("couleur") if re.fullmatch(r"#[0-9a-f]{6}", str(d.get("couleur"))) else COULEURS[i % len(COULEURS)], "ouvre": T("ouvre", 20), "toujours": T("toujours"), "places": {str(k)[:200]: [float(v) for v in b] for k, b in P.items() if isinstance(b, list) and len(b) == 4 and all(isinstance(v, (int, float)) and -.5 <= v <= 1.5 for v in b)}, "lance": bool(d.get("lance")), "seules": bool(d.get("seules")), "calme": bool(d.get("calme")), "forme": d.get("forme") if d.get("forme") in FORMES else "auto", "part": float(d["part"]) if isinstance(d.get("part"), (int, float)) and .2 <= d["part"] <= .8 else .5}
def lire():
    try: d = json.load(open(CONF))
    except (OSError, ValueError): d = {}
    d = d if isinstance(d, dict) else {}; A = d.get("activites"); A = [activite(a, i) for i, a in enumerate(A[:MAX])] if isinstance(A, list) else []
    return {"activites": A, "propose": bool(d.get("propose", True)), "marge": d.get("marge") if d.get("marge") in (0, 8, 16) else 8, "neuf": not A}
def ecrire(c): os.makedirs(os.path.dirname(CONF), exist_ok=True); t = CONF + "~"; json.dump({k: v for k, v in c.items() if k != "neuf"}, open(t, "w"), ensure_ascii=False, indent=1); os.replace(t, CONF)
def trouve(nom, A):
    """l'activité dont on dit le nom, même à peu près"""
    import difflib; p = plat(nom); N = [plat(a["nom"]) for a in A]
    if not p: return None
    if p in N: return N.index(p)
    if p.isdigit() and 1 <= int(p) <= len(A): return int(p) - 1
    m = difflib.get_close_matches(p, N, 1, .75); return N.index(m[0]) if m else None
def leger():
    try: m = int(next(l for l in open("/proc/meminfo") if l.startswith("MemTotal")).split()[1]) / 1e6
    except (OSError, StopIteration): m = 8
    try: return open(f"{H}/.config/djetos-leger").read().strip() == "on"
    except OSError: return m < 2.6
def utile(c=None): c = c or lire(); return os.environ.get("XDG_SESSION_TYPE") == "wayland" or c["propose"] and not leger() or any(a["seules"] or a["calme"] or a["toujours"] or a["lance"] or a["places"] for a in c["activites"]) or len(c["activites"]) > 1
def noms_bureaux(A):
    """dit au gestionnaire de fenêtres combien de bureaux il y a, et comment ils s'appellent"""
    q = ["xfconf-query", "-c", "xfwm4", "-p"]; subprocess.run([*q, "/general/workspace_count", "-n", "-t", "int", "-s", str(max(1, len(A)))], capture_output=True)
    subprocess.run([*q, "/general/workspace_names", "-n", "-a", *(x for a in A for x in ("-t", "string", "-s", a["nom"]))], capture_output=True) if A else None
def silence(oui): subprocess.run(["xfconf-query", "-c", "xfce4-notifyd", "-p", "/do-not-disturb", "-n", "-t", "bool", "-s", "true" if oui else "false"], capture_output=True)
def silencieux(): return subprocess.run(["xfconf-query", "-c", "xfce4-notifyd", "-p", "/do-not-disturb"], capture_output=True, text=True).stdout.strip() == "true"
# --- les logiciels : de la fenêtre à l'entrée du menu, et retour
class Logiciels:
    def __init__(s):
        from gi.repository import Gio; s.G = Gio; s.par = {}; s.infos = {}
        for a in Gio.AppInfo.get_all():
            i = a.get_id() or ""
            if not i.endswith(".desktop") or i in s.infos: continue
            s.infos[i] = a; e = os.path.basename((a.get_commandline() or "").replace("env ", "").split(" ")[0].strip('"')) if a.get_commandline() else ""; w = a.get_string("StartupWMClass") if hasattr(a, "get_string") else None; vu = a.should_show()
            for n, poids in ((w, 0), (i[:-8], 1), (i[:-8].split(".")[-1], 2), (e, 3)):
                if n and n not in ("flatpak", "sh", "bash", "python3", "pkexec"): k = n.lower(); p = poids + (0 if vu else 4); (k not in s.par or s.par[k][0] > p) and s.par.__setitem__(k, (p, i))
    def de(s, *classes):
        """l'entrée du menu d'une fenêtre, d'après sa classe"""
        L = [s.par[k] for c in classes if c for k in (c.lower(), c.lower().replace(" ", "-"), c.lower().split(" ")[0]) if k in s.par]; return min(L)[1] if L else ""
    def info(s, i): return s.infos.get(i) or s.infos.get(i + ".desktop")
    def nom(s, i): a = s.info(i); return a.get_display_name() if a else os.path.basename(i.rstrip("/")) or i
    def liste(s): return sorted((i for i, a in s.infos.items() if a.should_show()), key=lambda i: plat(s.nom(i)))
    def ouvre(s, i, ctx=None):
        """un logiciel, un fichier, un dossier ou une adresse"""
        try:
            a = s.info(i)
            if a: return a.launch([], ctx)
            if re.match(r"https?://", i): return s.G.AppInfo.launch_default_for_uri(i, ctx)
            if os.path.exists(i): return s.G.AppInfo.launch_default_for_uri(s.G.File.new_for_path(i).get_uri(), ctx)
        except Exception: pass
        return False
# --- l'écran X : ce que Wnck ne dit pas
class X:
    def __init__(s):
        x = s.x = C.CDLL("libX11.so.6"); P, U, I = C.c_void_p, C.c_ulong, C.c_int; x.XOpenDisplay.restype = P; x.XOpenDisplay.argtypes = [C.c_char_p]; x.XDefaultRootWindow.restype = U; x.XDefaultRootWindow.argtypes = [P]; x.XInternAtom.restype = U; x.XInternAtom.argtypes = [P, C.c_char_p, I]; x.XFree.argtypes = [P]; x.XSync.argtypes = [P, I]; x.XFlush.argtypes = [P]
        x.XGetWindowProperty.argtypes = [P, U, U, C.c_long, C.c_long, I, U, C.POINTER(U), C.POINTER(I), C.POINTER(U), C.POINTER(U), C.POINTER(P)]; x.XSendEvent.argtypes = [P, U, I, C.c_long, P]; x.XQueryPointer.argtypes = [P, U, C.POINTER(U), C.POINTER(U), C.POINTER(I), C.POINTER(I), C.POINTER(I), C.POINTER(I), C.POINTER(C.c_uint)]
        s.muet = C.CFUNCTYPE(I, P, P)(lambda *_: 0); x.XSetErrorHandler.argtypes = [P]; x.XSetErrorHandler(C.cast(s.muet, P)); s.d = x.XOpenDisplay(None)
        if not s.d: raise RuntimeError("pas d'écran")
        s.r = x.XDefaultRootWindow(s.d); s.A = {}
    def a(s, n): return s.A.get(n) or s.A.setdefault(n, s.x.XInternAtom(s.d, n.encode(), 0))
    def prop(s, w, n):
        t, f, k, reste, p = C.c_ulong(), C.c_int(), C.c_ulong(), C.c_ulong(), C.c_void_p()
        if s.x.XGetWindowProperty(s.d, w, s.a(n), 0, 1024, 0, 0, C.byref(t), C.byref(f), C.byref(k), C.byref(reste), C.byref(p)) or not p.value: return None
        v = C.string_at(p.value, k.value) if f.value == 8 else [C.cast(p, C.POINTER(C.c_ulong))[i] for i in range(k.value)] if f.value == 32 else None; s.x.XFree(p); return v
    def message(s, w, n, *v):
        class E(C.Structure): _fields_ = [("type", C.c_int), ("serial", C.c_ulong), ("envoi", C.c_int), ("d", C.c_void_p), ("w", C.c_ulong), ("m", C.c_ulong), ("format", C.c_int), ("l", C.c_long * 5), ("reste", C.c_long * 12)]
        e = E(33, 0, 1, s.d, w, s.a(n), 32, (C.c_long * 5)(*(list(v) + [0] * 5)[:5])); s.x.XSendEvent(s.d, s.r, 0, (1 << 19) | (1 << 20), C.byref(e)); s.x.XFlush(s.d)
    def noms(s, L):
        b = b"".join(n.encode() + b"\0" for n in L)
        if b != s.prop(s.r, "_NET_DESKTOP_NAMES"): s.x.XChangeProperty.argtypes = [C.c_void_p, C.c_ulong, C.c_ulong, C.c_ulong, C.c_int, C.c_int, C.c_char_p, C.c_int]; s.x.XChangeProperty(s.d, s.r, s.a("_NET_DESKTOP_NAMES"), s.a("UTF8_STRING"), 8, 0, b, len(b)); s.x.XFlush(s.d)
    def bords(s, w):
        """(gauche, droite, haut, bas) du cadre dessiné par le gestionnaire, puis de l'ombre dessinée par le logiciel lui-même"""
        return tuple(s.prop(w, "_NET_FRAME_EXTENTS") or (0, 0, 0, 0))[:4], tuple(s.prop(w, "_GTK_FRAME_EXTENTS") or (0, 0, 0, 0))[:4]
    def minimum(s, w):
        """la plus petite taille acceptée, cadre compris ; et si la fenêtre a une taille fixe"""
        h = s.prop(w, "WM_NORMAL_HINTS") or []; f = h[0] if h else 0; e = lambda v: v if v < 1 << 31 else 0; m = (e(h[5]), e(h[6])) if f & 16 and len(h) > 8 else (0, 0); M = (e(h[7]), e(h[8])) if f & 32 and len(h) > 8 else (0, 0); (g, d, t, b), (og, od, ot, ob) = s.bords(w)
        return (m[0] + g + d - og - od, m[1] + t + b - ot - ob), bool(f & 16 and f & 32 and m == M and m[0])
    def pose(s, w, b):
        """pose la partie visible de la fenêtre dans la boîte b"""
        (g, d, t, bas), (og, od, ot, ob) = s.bords(w); x, y, l, h = b
        # x et y : le coin du cadre (gravité nord-ouest) ; largeur et hauteur : l'intérieur
        s.message(w, "_NET_MOVERESIZE_WINDOW", 1 | 15 << 8 | 2 << 12, x - og, y - ot, max(40, l - g - d + og + od), max(40, h - t - bas + ot + ob))
    def rapetisse(s, w): s.message(w, "_NET_WM_STATE", 0, s.a("_NET_WM_STATE_MAXIMIZED_VERT"), s.a("_NET_WM_STATE_MAXIMIZED_HORZ"), 2)          # par la même connexion que la pose, donc avant elle
    def etat(s, w): return {n for n in ("MAXIMIZED_VERT", "MAXIMIZED_HORZ", "FULLSCREEN", "HIDDEN", "SKIP_TASKBAR", "ABOVE") if s.a("_NET_WM_STATE_" + n) in (s.prop(w, "_NET_WM_STATE") or [])}
    def souris(s):
        r, c, x, y, a, b, m = C.c_ulong(), C.c_ulong(), C.c_int(), C.c_int(), C.c_int(), C.c_int(), C.c_uint(); s.x.XQueryPointer(s.d, s.r, *(C.byref(v) for v in (r, c, x, y, a, b, m))); return x.value, y.value, bool(m.value & 0x700)
def appelle(*a):
    """parle au gardien s'il tourne ; rend None sinon"""
    from gi.repository import Gio, GLib
    try: b = Gio.bus_get_sync(Gio.BusType.SESSION); return b.call_sync(NOM, "/", NOM, "Fais", GLib.Variant("(as)", (list(a),)), None, Gio.DBusCallFlags.NO_AUTO_START, 4000, None).unpack()[0]
    except GLib.Error: return None
