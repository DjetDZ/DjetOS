"""L'atlas, le moteur : cartes par région, recherche de lieux et de rues, itinéraires. Tout se fait sur ce PC une fois les données téléchargées."""
import datetime as D, glob, json, math, os, re, shutil, socket, sqlite3, struct, subprocess, time, unicodedata, urllib.request
import djet_carte as K
H = os.path.expanduser("~"); P = "/usr/share/djetos"; DOS = f"{H}/.local/share/djetos/atlas"; CONF = f"{H}/.config/djetos-atlas.json"
CARTES = ("https://ftp-stud.hs-esslingen.de/pub/Mirrors/download.mapsforge.org/maps/v5/", "https://download.mapsforge.org/maps/v5/"); ROUTAGE = "https://brouter.de/brouter/"
MODES = {"auto": "car-fast", "velo": "trekking", "pied": "hiking-mountain"}
class Erreur(Exception): pass
def plat(t): return re.sub(r"[^\w]+", " ", "".join(c for c in unicodedata.normalize("NFD", str(t).lower().replace("œ", "oe").replace("ł", "l").replace("ı", "i").replace("ß", "ss")) if unicodedata.category(c) != "Mn")).strip()
def conf(**k):
    try: c = json.load(open(CONF))
    except (OSError, ValueError): c = {}
    if not isinstance(c, dict): c = {}
    if k: c.update(k); os.makedirs(os.path.dirname(CONF), exist_ok=True); json.dump(c, open(CONF + "~", "w"), ensure_ascii=False); os.replace(CONF + "~", CONF)
    return c
def km(a, b, c, d): p = math.pi / 180; x = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2; return 12742 * math.asin(math.sqrt(min(1, x)))
# --- les cartes
def catalogue():
    """[(chemin, Mo, lat min, lon min, lat max, lon max)]"""
    return [tuple(x) for x in json.load(open(P + "/cartes.json"))]
def installees(): return sorted(f for f in glob.glob(DOS + "/cartes/**/*.map", recursive=True))
def chemin(c): return f"{DOS}/cartes/{c}.map"
def cle(f): return os.path.relpath(f, DOS + "/cartes")[:-4]
def ouvre_cartes(F):
    r = []
    for f in F:
        try: r.append(K.Carte(f))
        except (OSError, ValueError, struct.error, IndexError): pass
    return r
def proches(la, lo):
    """les cartes qui couvrent un point : la plus petite d'abord, sauf si le point est tout au bord de son rectangle (Belfort est dans celui de l'Alsace)"""
    import djet_lieux as X
    C = catalogue(); D = {c[0]: c[6] for c in C}; v = X.ville(la, lo); v = v and v[1]
    def pays(c): return next((D[q] for q in ("/".join(c[0].split("/")[:i]) for i in range(len(c[0].split("/")), 1, -1)) if D.get(q)), "")
    def note(c): u = max(abs(2 * la - c[2] - c[4]) / (c[4] - c[2]), abs(2 * lo - c[3] - c[5]) / (c[5] - c[3])); return (bool(v and pays(c) and pays(c) != v), c[1] * (1 + 2 * u ** 4))
    return sorted((c for c in C if c[2] <= la <= c[4] and c[3] <= lo <= c[5]), key=note)
def telecharge(urls, but, avance=lambda f: 0, stop=lambda: False, reprise=True):
    """télécharge vers « but », reprend là où ça s'était arrêté ; le fichier n'apparaît qu'une fois complet"""
    os.makedirs(os.path.dirname(but), exist_ok=True); t = but + ".partiel"; der = None
    for u in [urls] if isinstance(urls, str) else urls:
        try:
            a = os.path.getsize(t) if reprise and os.path.exists(t) else 0; q = urllib.request.Request(u, headers={"User-Agent": "DjetOS", **({"Range": f"bytes={a}-"} if a else {})})
            with urllib.request.urlopen(q, timeout=40) as r:
                if a and r.status != 206: a = 0
                total = a + int(r.headers.get("Content-Length") or 0)
                if shutil.disk_usage(os.path.dirname(but)).free < total - a + 300e6: raise Erreur("place")
                with open(t, "ab" if a else "wb") as s:
                    while True:
                        if stop(): raise Erreur("arret")
                        b = r.read(1 << 18)
                        if not b: break
                        s.write(b); a += len(b); total and avance(a / total)
            if total and a < total: raise OSError("coupure")
            os.replace(t, but); return but
        except urllib.error.HTTPError as e:
            if e.code == 416 and os.path.exists(t): os.remove(t)
            der = e
        except OSError as e: der = e
    raise Erreur("reseau") from der
def installe(c, avance=lambda q, f: 0, stop=lambda: False):
    f = telecharge([b + c + ".map" for b in CARTES], chemin(c), lambda x: avance("carte", x), stop)
    try: K.Carte(f)
    except (ValueError, struct.error, IndexError): os.remove(f); raise Erreur("carte")
    indexe(f, lambda x: avance("index", x), stop); return f
def retire(c):
    for x in (chemin(c), chemin(c)[:-4] + ".index"): os.path.exists(x) and os.remove(x)
# --- la recherche
POIDS = {"city": 0, "town": 1, "village": 2, "suburb": 3, "hamlet": 4, "rue": 5, "lieu": 4, "locality": 7, "neighbourhood": 5, "island": 3}
MOTS = {"🚉": "gare station bahnhof stazione estacion estacao dworzec istasyon garı محطة", "💊": "pharmacie pharmacy apotheke farmacia apotheek apteka eczane صيدلية", "🍴": "restaurant restaurante ristorante restauracja restoran مطعم", "🍔": "restaurant fast food", "☕": "cafe kaffee caffe kawiarnia kafe مقهى", "🏨": "hotel hotel albergo فندق", "🛒": "supermarche supermarket supermarkt supermercato supermercado market بقالة", "🥖": "boulangerie bakery backerei panificio panaderia padaria bakkerij piekarnia firin مخبز", "⛽": "essence station service fuel petrol tankstelle benzina gasolinera gasolina stacja benzynowa benzin وقود", "🔌": "borne recharge charging laden ricarica recarga laadpaal ladowania sarj شحن", "🏥": "hopital hospital krankenhaus ospedale ziekenhuis szpital hastane مستشفى", "🅿": "parking parcheggio parkplatz aparcamiento estacionamento otopark موقف", "🏛": "mairie town hall rathaus municipio ayuntamiento camara gemeentehuis ratusz belediye بلدية", "📮": "poste post office postamt correos correios poczta postane بريد", "🏦": "banque bank banca banco banka بنك", "🏧": "distributeur atm geldautomat bancomat cajero", "🎬": "cinema kino cine bioscoop sinema سينما", "🖼": "musee museum museo museu muzeum muze متحف", "🏰": "chateau castle schloss castello castillo castelo kasteel zamek kale قلعة", "📚": "bibliotheque library bibliothek biblioteca bibliotheek biblioteka kutuphane مكتبة", "🏫": "ecole school schule scuola escuela escola szkola okul مدرسة", "⛺": "camping campeggio", "👮": "police polizei polizia policia politie policja polis شرطة"}
def _fouille(a):
    """un paquet de tuiles, dans un autre processus : [(nom, genre, lat, lon)]"""
    f, T = a; k = K.Carte(f); s = k.zone(16); r = []
    for x, y in T:
        try: PO, W, _ = k.bloc(s, x, y, 21)
        except (IndexError, struct.error): continue
        for la, lo, _, t in PO:
            n = K.nom(t); g = t.get("place") if t.get("place") in POIDS else next((K.POINTS[q] for q in t.items() if q in K.POINTS), None)
            if n and g: r.append((n, g, la / 1e6, lo / 1e6))
        for _, t, N, m in W:
            n = K.nom(t)
            if not n: continue
            if "highway" in t: q = N[0]; i = len(q) // 4 * 2; r.append((n, "rue", q[i] / 1e6, q[i + 1] / 1e6))
            else:
                g = next((K.POINTS[q] for q in t.items() if q in K.POINTS), "🌳" if t.get("leisure") in ("park", "garden", "nature_reserve") else "💧" if t.get("natural") == "water" else "🏢" if "building" in t else None)
                if g: q = m or (N[0][0], N[0][1]); r.append((n, g, q[0] / 1e6, q[1] / 1e6))
    return r
def indexe(f, avance=lambda x: 0, stop=lambda: False, coeurs=None):
    """prépare la recherche d'une carte : quelques minutes pour une région, une seule fois"""
    from concurrent.futures import ProcessPoolExecutor
    from multiprocessing import get_context
    k = K.Carte(f); s = k.zone(16); T = [(x, y) for y in range(s["y0"], s["y1"] + 1) for x in range(s["x0"], s["x1"] + 1)]; L = [(f, T[i:i + 60]) for i in range(0, len(T), 60)]; o = f[:-4] + ".index"; t = o + "~"; os.path.exists(t) and os.remove(t); vus = set(); TOUT = []
    b = sqlite3.connect(t); b.execute("pragma journal_mode=off"); b.execute("pragma synchronous=off"); b.execute("create table lieux(nom text, plat text, genre text, la real, lo real, ville text)")
    with ProcessPoolExecutor(coeurs or max(1, min(4, (os.cpu_count() or 2) - 1)), mp_context=get_context("spawn")) as E:
        for i, r in enumerate(E.map(_fouille, L)):
            if stop(): E.shutdown(cancel_futures=True); b.close(); os.remove(t); raise Erreur("arret")
            for n, g, la, lo in r:
                q = (n, g, round(la * 60), round(lo * 45)) if g == "rue" else (n, g, round(la * 300), round(lo * 200))     # une rue coupée en dix morceaux ne compte qu'une fois
                if q not in vus: vus.add(q); TOUT.append((n, g, la, lo))
            avance((i + 1) / len(L) * .95)
    V = {}      # la commune d'une rue : le village ou la ville d'à côté, une grande ville s'étendant plus loin
    for n, g, la, lo in TOUT:
        if g in ("city", "town", "village"): V.setdefault((int(la * 10), int(lo * 7)), []).append((n, {"city": 3.2, "town": 1.9, "village": 1}[g], la, lo))
    def commune(la, lo):
        m = None; x, y = int(la * 10), int(lo * 7)
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                for n, p, a, o in V.get((x + i, y + j), ()):
                    d = km(la, lo, a, o) / p
                    if d < 6 and (m is None or d < m[0]): m = (d, n)
        return m[1] if m else ""
    A = []
    for n, g, la, lo in TOUT: v = commune(la, lo) if g not in ("city", "town", "village") else ""; A.append((n, plat(f"{n} {v} {MOTS.get(g, '')}"), g, la, lo, v if v != n else ""))
    b.executemany("insert into lieux values(?,?,?,?,?,?)", A)
    b.commit(); b.close(); os.replace(t, o)
VIDES = set("de du des d la le les l a au aux et the of di del della do da dos von der die das el los las van het w na".split())
def cherche(q, la=None, lo=None, limite=40, F=None):
    """[(nom, genre, lat, lon, ville)] ; « 12 rue de la République Belfort », « gare Besançon », « 47.64, 6.86 »"""
    m = re.fullmatch(r"\s*(?:geo:)?(-?\d{1,2}[.,]\d+)\s*[,; ]\s*(-?\d{1,3}[.,]\d+).*", q)
    if m: a, b = (float(x.replace(",", ".")) for x in m.groups()); return [(f"{a:.5f}, {b:.5f}", "📍", a, b, "")] if abs(a) <= 90 and abs(b) <= 180 else []
    t = plat(q); n = re.match(r"(\d{1,4}(?: ?(?:bis|ter|[a-d]))?)\b,? (?=\D)", t); num = n and n[1].replace(" ", ""); t = t[n.end():] if n else t; M = t.split(); M = [x for x in M if x not in VIDES] or M; r = []
    if not M: return []
    for f in installees() if F is None else F:
        i = f[:-4] + ".index"
        if not os.path.exists(i): continue
        b = sqlite3.connect(f"file:{i}?mode=ro", uri=True)
        try: r += [(*x, f) for x in b.execute("select nom, genre, la, lo, ville, plat from lieux where " + " and ".join("plat like ?" for _ in M) + " limit 3000", [f"%{x}%" for x in M])]
        except sqlite3.Error: pass
        b.close()
    def note(x):
        p = plat(x[0]); d = km(la, lo, x[2], x[3]) if la is not None else 0; mots = p.split(); return (0 if p == t else 1 if p.startswith(t) else 2 if all(any(w.startswith(y) for w in x[5].split()) for y in M) else 4) * 3 + POIDS.get(x[1], 4) + min(6, math.log2(1 + d / 8)) + max(0, len([w for w in mots if w not in VIDES]) - len(M)) * .4 - (1.5 * sum(any(w.startswith(y) for w in mots + plat(MOTS.get(x[1], '')).split()) for y in M) if len(M) > 1 else 0) - (3 if num and x[1] == "rue" else 0)
    r.sort(key=note); s = []; vus = set()
    for x in r:
        c = (x[0], x[1] == "rue", x[4])
        if c in vus: continue
        vus.add(c); e = x[:5]
        if num and x[1] == "rue" and len(s) < 6 and t.startswith(plat(x[0])):
            z = numero(x[6], x[0], num, x[2], x[3]); e = (f"{n[1]} {x[0]}", "📍", *z, x[4]) if z else e
        s.append(e)
        if len(s) >= limite: break
    if not s and len(M) > 1:      # « pharmacie Foussemagne » alors qu'il n'y en a pas dans le village : les plus proches de ce village
        for i in range(1, len(M)):
            v = next((x for x in cherche(" ".join(M[i:]), la, lo, 5, F) if x[1] in ("city", "town", "village", "hamlet", "suburb") and plat(x[0]).split()[0] == M[i]), None)
            if v: return [x for x in cherche(" ".join(M[:i]), v[2], v[3], limite, F) if km(v[2], v[3], x[2], x[3]) < 40]
    return s
_ouvertes = {}
def _carte(f): k = (f, os.path.getmtime(f)); _ouvertes.setdefault(k, None) or _ouvertes.update({k: K.Carte(f)}); return _ouvertes[k]
def numero(f, rue, num, la, lo):
    """la carte ne dit pas à quelle rue appartient un numéro : on prend la maison de ce numéro la plus proche de la rue"""
    k = _carte(f); s = k.zone(17); x, y = map(int, K.tuile(la, lo, s["base"])); L, A = [], []; c = math.cos(math.radians(la))
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            PO, W, _ = k.bloc(s, x + i, y + j, 21); A += [(p[0], p[1]) for p in PO if plat(p[3].get("addr", "")).replace(" ", "") == num]
            for _, T, N, m in W:
                if "highway" in T and K.nom(T) == rue: L += N
                elif plat(T.get("addr", "")).replace(" ", "") == num: A.append(m or (N[0][0], N[0][1]))
    m = None
    for a, b in A:
        for q in L:
            for i in range(0, len(q) - 2, 2):
                d = _segment(a, b * c, q[i], q[i + 1] * c, q[i + 2], q[i + 3] * c)
                if m is None or d < m[0]: m = (d, a / 1e6, b / 1e6)
    return m[1:] if m and m[0] < 900 else None     # à moins de cent mètres de la rue
def _segment(x, y, a, b, c, d): u, v = c - a, d - b; n = u * u + v * v; t = max(0, min(1, ((x - a) * u + (y - b) * v) / n)) if n else 0; return math.hypot(x - a - t * u, y - b - t * v)
def pres(la, lo, r=90, F=None, rues=False):
    """ce qu'il y a à cet endroit : (nom, genre), le plus proche à moins de r mètres"""
    m = None; c = math.cos(math.radians(la)); X, Y = la * 1e6, lo * 1e6 * c
    for f in installees() if F is None else F:
        try: k = _carte(f)
        except (OSError, ValueError): continue
        if not (k.boite[0] <= la <= k.boite[2] and k.boite[1] <= lo <= k.boite[3]): continue
        s = k.zone(17); PO, W, _ = k.bloc(s, *map(int, K.tuile(la, lo, s["base"])), 21)
        for a, b, _, T in PO if not rues else ():
            n = K.nom(T)
            if n and "place" not in T: d = math.hypot(a - X, b * c - Y) * .1113; m = (d, n, next((K.POINTS[q] for q in T.items() if q in K.POINTS), "📍")) if d < r and (m is None or d < m[0]) else m
        for _, T, N, _ in W:
            n = K.nom(T) or (T.get("ref") if rues else "")
            if n and "highway" in T:
                for q in N:
                    for i in range(0, len(q) - 2, 2):
                        d = _segment(X, Y, q[i], q[i + 1] * c, q[i + 2], q[i + 3] * c) * .1113 + (0 if rues else 15)
                        if d < r and (m is None or d < m[0]): m = (d, n, "rue")
    return m and m[1:]
def acces(la, lo, mode, n=8, F=None):
    """les routes praticables autour d'un point, la plus proche d'abord"""
    bonnes = {"primary", "secondary", "tertiary", "unclassified", "residential", "living_street"} | (set() if mode == "auto" else {"path", "footway", "track", "cycleway", "pedestrian", "service"}); c = math.cos(math.radians(la)); X, Y = la * 1e6, lo * 1e6 * c; R = []
    for f in installees() if F is None else F:
        k = _carte(f); s = k.zone(17); x, y = map(int, K.tuile(la, lo, s["base"]))
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                for _, T, N, _ in k.bloc(s, x + i, y + j, 21)[1]:
                    if T.get("highway") in bonnes and T.get("access") not in ("private", "no") and T.get("tunnel") != "yes":
                        q = min(((q[i_], q[i_ + 1]) for q in N for i_ in range(0, len(q), 2)), key=lambda p: math.hypot(p[0] - X, p[1] * c - Y)); R.append((math.hypot(q[0] - X, q[1] * c - Y), q[0] / 1e6, q[1] / 1e6))
    R.sort(); r = []
    for d, a, o in R:
        if all(km(a, o, *p) > .05 for p in r): r.append((a, o))
        if len(r) >= n: break
    return r
# --- les itinéraires (BRouter, sur ce PC)
def carre(la, lo): a, b = int(lo // 5 * 5), int(la // 5 * 5); return f"{'W' if a < 0 else 'E'}{abs(a)}_{'S' if b < 0 else 'N'}{abs(b)}"
def carres(pts):
    """les carrés de 5 degrés que le trajet peut traverser"""
    A = [p[0] for p in pts]; O = [p[1] for p in pts]; m = .15; return sorted({carre(a, o) for a in _pas(min(A) - m, max(A) + m) for o in _pas(min(O) - m, max(O) + m)})
def _pas(a, b): return [a + (b - a) * i / max(1, math.ceil((b - a) / 4.9)) for i in range(max(1, math.ceil((b - a) / 4.9)) + 1)]
def segment(c): return f"{DOS}/itineraires/{c}.rd5"
def java(): return shutil.which("java")
def manque(pts): return [c for c in carres(pts) if not os.path.exists(segment(c)) and not os.path.exists(segment(c) + ".vide")]
def poids(c):
    """taille en Mo d'un carré ; 0 s'il n'existe pas (en pleine mer)"""
    try: return int(urllib.request.urlopen(urllib.request.Request(f"{ROUTAGE}segments4/{c}.rd5", method="HEAD", headers={"User-Agent": "DjetOS"}), timeout=20).headers["Content-Length"]) / 1e6
    except urllib.error.HTTPError as e:
        if e.code == 404: os.makedirs(DOS + "/itineraires", exist_ok=True); open(segment(c) + ".vide", "w").close(); return 0
        raise Erreur("reseau")
    except OSError: raise Erreur("reseau")
def prepare_segment(c, avance=lambda f: 0, stop=lambda: False): telecharge(f"{ROUTAGE}segments4/{c}.rd5", segment(c), avance, stop); profils(True)
def profils(neuf=False):
    """les profils doivent suivre les données : on prend ceux du même jour, sinon ceux fournis avec DjetOS"""
    d = DOS + "/profils"; os.makedirs(d, exist_ok=True)
    for n in ("lookups.dat", *(m + ".brf" for m in MODES.values())):
        if not os.path.exists(f"{d}/{n}"): shutil.copy(f"{P}/itineraires/{n}", f"{d}/{n}")
    if neuf:
        try: T = {n: urllib.request.urlopen(urllib.request.Request(ROUTAGE + "profiles2/" + n, headers={"User-Agent": "DjetOS"}), timeout=20).read() for n in ("lookups.dat", *(m + ".brf" for m in MODES.values()))}
        except OSError: return d
        if T["lookups.dat"].startswith(b"---lookupversion"): [open(f"{d}/{n}", "wb").write(v) for n, v in T.items()]
    return d
class Routeur:
    """BRouter, lancé au premier itinéraire et fermé avec la fenêtre"""
    def __init__(self): self.p = None; self.port = None
    def lance(self):
        if self.p and self.p.poll() is None: return
        j = java()
        if not j: raise Erreur("java")
        s = socket.socket(); s.bind(("127.0.0.1", 0)); self.port = s.getsockname()[1]; s.close(); d = profils(); os.makedirs(DOS + "/itineraires", exist_ok=True); os.makedirs(DOS + "/perso", exist_ok=True)
        self.p = subprocess.Popen([j, "-Xmx512M", "-DmaxRunningTime=120", "-cp", P + "/itineraires/brouter.jar", "btools.server.RouteServer", DOS + "/itineraires", d, DOS + "/perso", str(self.port), "1", "127.0.0.1"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try: socket.create_connection(("127.0.0.1", self.port), .3).close(); return
            except OSError: time.sleep(.1)
        raise Erreur("moteur")
    def ferme(self):
        if self.p: self.p.terminate(); self.p = None
    def trajet(self, pts, mode="auto", autre=0):
        """si le point tombe dans une zone sans accès (une citadelle à pied, en voiture), on part de la route praticable la plus proche"""
        pts = list(pts); essais = {}
        while True:
            try: return self._trajet(pts, mode, autre)
            except Erreur as e:
                if str(e) == "enclave":      # un bout du trajet est dans un coin fermé à la circulation, on ne sait pas lequel
                    a, b = ([pts[i], *acces(*pts[i], mode, 3)] for i in (0, -1))
                    for i, j in ((1, 0), (0, 1), (1, 1), (2, 1), (1, 2), (2, 2), (3, 3)):
                        if i < len(a) and j < len(b):
                            try: return self._trajet([a[i], *pts[1:-1], b[j]], mode, autre)
                            except Erreur as x:
                                if str(x) != "enclave" and not str(x).startswith("ile"): raise
                    raise Erreur("chemin")
                if not str(e).startswith("ile"): raise
                i = -1 if "arrivee" in str(e) else 0
                if i not in essais: essais[i] = acces(*pts[i], mode)
                if not essais[i]: raise Erreur("chemin")
                pts[i] = essais[i].pop(0)
    def _trajet(self, pts, mode, autre):
        self.lance(); u = f"http://127.0.0.1:{self.port}/brouter?lonlats=" + "%7C".join(f"{o:.6f},{a:.6f}" for a, o in pts) + f"&profile={MODES[mode]}&alternativeidx={autre}&format=geojson&timode=2"
        try: t = urllib.request.build_opener(urllib.request.ProxyHandler({})).open(u, timeout=150).read().decode()
        except urllib.error.HTTPError as e: t = e.read().decode("utf-8", "replace")
        except OSError: self.ferme(); raise Erreur("moteur")
        if t[:1] != "{": raise Erreur("ile " + ("arrivee" if "target" in t else "depart") if "island" in t or "position not mapped" in t else "donnees" if "version" in t or "datafile" in t else "trop" if "timeout" in t or "limit" in t else "enclave" if "no track" in t else "chemin")
        f = json.loads(t)["features"][0]; p = f["properties"]; G = f["geometry"]["coordinates"]; return Trajet(G, float(p["track-length"]), float(p["total-time"]), float(p.get("filtered ascend", 0)), p.get("voicehints", []), mode)
SENS = {1: "tout droit", 2: "gauche", 3: "légère gauche", 4: "serré gauche", 5: "droite", 6: "légère droite", 7: "serré droite", 8: "rester gauche", 9: "rester droite", 10: "demi-tour", 11: "demi-tour", 12: "sortie", 13: "rond-point", 14: "rond-point"}
class Trajet:
    def __init__(self, G, metres, sec, montee, hints, mode):
        self.pts = [(p[1], p[0]) for p in G]; self.alt = [p[2] if len(p) > 2 else None for p in G]; self.metres, self.montee, self.mode = metres, montee, mode; self.sec = sec if mode == "auto" else metres / (4.4 if mode == "velo" else 1.25) + (montee * (3 if mode == "velo" else 6)); c = self.cumul = [0]
        for a, b in zip(self.pts, self.pts[1:]): c.append(c[-1] + km(*a, *b) * 1000)
        self.hints = [(h[0], SENS.get(h[1], "tout droit"), h[2]) for h in hints if h[0] < len(self.pts)]
    def etapes(self, nom_rue=lambda la, lo: None):
        """[(mètres depuis le départ, sens, sortie du rond-point, rue, index)] ; les « tout droit » sans changement de rue disparaissent"""
        r = [(0, "départ", 0, nom_rue(*self._apres(0)), 0)]
        for i, s, x in self.hints:
            n = nom_rue(*self._apres(i))
            if s == "tout droit" and (not n or n == r[-1][3]): continue
            r.append((self.cumul[i], s, abs(x), n, i))
        return r + [(self.cumul[-1], "arrivée", 0, None, len(self.pts) - 1)]
    def _apres(self, i, m=25):
        """un point un peu après le virage, au milieu de la nouvelle rue"""
        j = i
        while j < len(self.pts) - 1 and self.cumul[j] - self.cumul[i] < m: j += 1
        a, b = self.pts[max(i, j - 1)], self.pts[j]; d = self.cumul[j] - self.cumul[max(i, j - 1)]; t = min(1, max(0, (m - (self.cumul[max(i, j - 1)] - self.cumul[i])) / d)) if d else 0; return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
    def gpx(self, nom="DjetOS"):
        from xml.sax.saxutils import escape
        return f'<?xml version="1.0" encoding="UTF-8"?>\n<gpx version="1.1" creator="DjetOS" xmlns="http://www.topografix.com/GPX/1/1"><metadata><name>{escape(nom)}</name><time>{D.datetime.now(D.timezone.utc):%Y-%m-%dT%H:%M:%SZ}</time></metadata><trk><name>{escape(nom)}</name><trkseg>\n' + "\n".join(f'<trkpt lat="{a:.6f}" lon="{o:.6f}">' + (f"<ele>{e}</ele>" if e is not None else "") + "</trkpt>" for (a, o), e in zip(self.pts, self.alt)) + "\n</trkseg></trk></gpx>\n"
def lire_gpx(f):
    """[(lat, lon)] d'un fichier GPX ; sans entités ni liens externes"""
    if os.path.getsize(f) > 60e6: raise Erreur("gpx")
    t = open(f, encoding="utf-8", errors="replace").read(); r = []
    for b in re.findall(r"<(?:\w+:)?(?:trkpt|rtept)\b([^>]*)>", t):
        a, o = re.search(r'\blat="(-?[\d.]+)"', b), re.search(r'\blon="(-?[\d.]+)"', b)
        if a and o and abs(float(a[1])) <= 90 and abs(float(o[1])) <= 180: r.append((float(a[1]), float(o[1])))
    if len(r) < 2: raise Erreur("gpx")
    return r
