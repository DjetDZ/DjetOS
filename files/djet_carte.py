"""Lit les cartes « mapsforge » (données OpenStreetMap) et les dessine aux couleurs de DjetOS, sans Internet."""
import math, mmap, struct
class Lecteur:
    __slots__ = ("b", "p")
    def __init__(self, b, p=0): self.b, self.p = b, p
    def u(self):
        b, p = self.b, self.p; c = b[p]; p += 1
        if c < 128: self.p = p; return c
        v = c & 127; s = 7
        while True:
            c = b[p]; p += 1; v |= (c & 127) << s; s += 7
            if c < 128: self.p = p; return v
    def s(self):
        b, p = self.b, self.p; c = b[p]; p += 1; v = 0; s = 0
        while c > 127: v |= (c & 127) << s; s += 7; c = b[p]; p += 1
        self.p = p; return -(v | (c & 63) << s) if c & 64 else v | (c & 63) << s
    def o(self): self.p += 1; return self.b[self.p - 1]
    def n(self, f): t = struct.calcsize(f); v = struct.unpack_from(f, self.b, self.p)[0]; self.p += t; return v
    def t(self): l = self.u(); v = bytes(self.b[self.p:self.p + l]).decode("utf-8", "replace"); self.p += l; return v
def tuile(la, lo, z):
    """position en tuiles (Mercator) ; la partie entière est le numéro de la tuile"""
    n = 1 << z; s = math.sin(math.radians(max(-85.05, min(85.05, la)))); return (lo + 180) / 360 * n, (.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * n
def coin(x, y, z): n = 1 << z; return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n)))), x / n * 360 - 180
class Carte:
    def __init__(self, f):
        self.f = open(f, "rb"); self.m = mmap.mmap(self.f.fileno(), 0, access=mmap.ACCESS_READ); L = Lecteur(self.m, 24)
        if self.m[:20] != b"mapsforge binary OSM": raise ValueError("ce n'est pas une carte")
        self.version = L.n(">i"); taille = L.n(">q"); self.date = L.n(">q") // 1000; self.boite = tuple(L.n(">i") / 1e6 for _ in range(4)); L.n(">h"); proj = L.t(); d = L.o()
        if taille != len(self.m): raise ValueError("carte incomplète")
        if self.version not in (3, 4, 5) or proj != "Mercator": raise ValueError("format de carte inconnu")
        self.debug = bool(d & 128); self.depart = (L.n(">i") / 1e6, L.n(">i") / 1e6) if d & 64 else ((self.boite[0] + self.boite[2]) / 2, (self.boite[1] + self.boite[3]) / 2)
        if d & 32: L.o()
        for k in (16, 8, 4): d & k and L.t()
        self.tp = [self._tag(L.t()) for _ in range(L.n(">h"))]; self.tw = [self._tag(L.t()) for _ in range(L.n(">h"))]; self.Z = []
        for _ in range(L.o()):
            b, a, c = L.o(), L.o(), L.o(); o, t = L.n(">q"), L.n(">q"); x0, y1 = tuile(self.boite[0], self.boite[1], b); x1, y0 = tuile(self.boite[2], self.boite[3], b); x0, y0, x1, y1 = (min(int(v), (1 << b) - 1) for v in (x0, y0, x1, y1)); self.Z.append(dict(base=b, min=a, max=c, o=o, t=t, x0=x0, y0=y0, x1=x1, y1=y1))
    @staticmethod
    def _tag(t): k, _, v = t.partition("="); return k, v
    def _tags(self, L, T, n):
        r = [T[L.u()] for _ in range(n)]
        if self.version > 3:
            for i, (k, v) in enumerate(r):
                if v[:1] == "%" and len(v) == 2: q = v[1]; r[i] = (k, L.t() if q == "s" else str(L.o()) if q == "b" else str(L.n(">i")) if q == "i" else f"{L.n('>f'):g}" if q == "f" else str(L.n(">h")) if q == "h" else v)
        return dict(r)
    def zone(self, z): return next((s for s in self.Z if s["min"] <= z <= s["max"]), self.Z[-1])
    def bloc(self, s, x, y, zmax):
        """(points, chemins, mer) d'une tuile de base ; coordonnées en millionièmes de degré, chemins en listes [lat, lon, lat, lon…]"""
        if not (s["x0"] <= x <= s["x1"] and s["y0"] <= y <= s["y1"]): return [], [], None
        large = s["x1"] - s["x0"] + 1; total = large * (s["y1"] - s["y0"] + 1); i = (y - s["y0"]) * large + x - s["x0"]; q = s["o"] + (16 if self.debug else 0) + 5 * i; e = int.from_bytes(self.m[q:q + 5], "big"); mer = bool(e >> 39); a = e & (1 << 39) - 1; b = int.from_bytes(self.m[q + 5:q + 10], "big") & (1 << 39) - 1 if i + 1 < total else s["t"]
        if a == b: return [], [], mer
        L = Lecteur(self.m[s["o"] + a:s["o"] + b]); self.debug and setattr(L, "p", 32); la0, lo0 = coin(x, y, s["base"]); la0, lo0 = round(la0 * 1e6), round(lo0 * 1e6); np = nw = 0
        for z in range(s["min"], s["max"] + 1):
            c, d = L.u(), L.u()
            if z <= zmax: np += c; nw += d
        w0 = L.u(); w0 += L.p; P, W = [], []
        for _ in range(np):
            if self.debug: L.p += 32
            la, lo = la0 + L.s(), lo0 + L.s(); c = L.o(); T = self._tags(L, self.tp, c & 15); g = L.o()
            if g & 128: T["name"] = L.t()
            if g & 64: T["addr"] = L.t()
            if g & 32: T["ele"] = str(L.s())
            P.append((la, lo, (c >> 4) - 5, T))
        L.p = w0
        for _ in range(nw):
            if self.debug: L.p += 32
            L.u(); L.p += 2; c = L.o(); T = self._tags(L, self.tw, c & 15); g = L.o()
            if g & 128: T["name"] = L.t()
            if g & 64: T["addr"] = L.t()
            if g & 32: T["ref"] = L.t()
            centre = (L.s(), L.s()) if g & 16 else None; nb = L.u() if g & 8 else 1; double = g & 4
            for _ in range(nb):
                R = []
                for _ in range(L.u()):
                    n = L.u(); la, lo = la0 + L.s(), lo0 + L.s(); r = [la, lo]; u = L.s
                    if double:
                        dy = dx = 0
                        for _ in range(n - 1): dy += u(); dx += u(); la += dy; lo += dx; r.append(la); r.append(lo)
                    else:
                        for _ in range(n - 1): la += u(); lo += u(); r.append(la); r.append(lo)
                    R.append(r)
                if R: W.append(((c >> 4) - 5, T, R, (R[0][0] + centre[0], R[0][1] + centre[1]) if centre else None))
        return P, W, mer
def nom(T, l="fr"):
    """le nom dans la langue demandée : « Bruxelles\\rfr\\bBruxelles\\rnl\\bBrussel »"""
    n = T.get("name", ""); p = n.split("\r")
    if len(p) > 1: return dict(x.split("\b", 1) for x in p[1:] if "\b" in x).get(l) or p[0]
    return n
# --- le dessin
JOUR = dict(fond="#f4f1ea", mer="#a9d3e8", eau="#a9d3e8", bois="#c9dfb8", vert="#dcebcb", champ="#efeeda", ville="#e9e5df", usine="#e6dfe6", sable="#f3e8c4", bati="#d8cfc4", batib="#c4b8aa", parking="#ecebf2", ecole="#f3ecd2", hopital="#f8dede", cimetiere="#cfdcc6", glace="#eef7fb",
 auto="#ef8a62", autob="#c9603a", nat="#f7bd6c", natb="#cf9340", prim="#fbd98a", primb="#d3ad58", sec="#fdf0b8", secb="#cfc07c", rue="#ffffff", rueb="#cbc5bb", piste="#b79b78", pied="#d08a7a", velo="#5b86d6", rail="#8c8c99", front="#a477b8", texte="#2b2b38", halo="#ffffff", rivt="#2f6f95", route="#e11d74")
NUIT = dict(fond="#121838", mer="#0a2748", eau="#0e3358", bois="#133331", vert="#17382f", champ="#151d3b", ville="#1a2146", usine="#1f2145", sable="#2c2b3e", bati="#29315f", batib="#38427a", parking="#1c2450", ecole="#2a2a50", hopital="#33244c", cimetiere="#1b3a38", glace="#2b4567",
 auto="#f472b6", autob="#8e2f68", nat="#c084fc", natb="#5b3a8c", prim="#8b9cf0", primb="#3b4a8f", sec="#6d7fc4", secb="#2f3c78", rue="#46548f", rueb="#1f2850", piste="#5a5478", pied="#77608f", velo="#22a7c0", rail="#6a7198", front="#b58ad6", texte="#dfe6ff", halo="#0b1030", rivt="#7cc4ea", route="#22d3ee")
AIRES = {}   # étiquette : (couleur, zoom minimal, ordre)
for _c, _z, _o, _l in (("champ", 10, 0, "landuse=farmland landuse=farmyard landuse=orchard landuse=vineyard landuse=plant_nursery"), ("ville", 10, 1, "landuse=residential landuse=commercial landuse=retail"), ("usine", 10, 1, "landuse=industrial landuse=railway landuse=quarry landuse=landfill landuse=construction landuse=military"), ("bois", 0, 2, "landuse=forest natural=wood"),
 ("vert", 10, 3, "landuse=meadow landuse=grass natural=grassland natural=scrub natural=heath leisure=park leisure=garden leisure=golf_course leisure=pitch leisure=playground leisure=stadium leisure=common leisure=nature_reserve landuse=recreation_ground landuse=village_green landuse=allotments natural=wetland natural=marsh leisure=dog_park"),
 ("sable", 10, 3, "natural=beach natural=sand natural=scree natural=bare_rock natural=shingle"), ("glace", 5, 3, "natural=glacier"), ("cimetiere", 12, 4, "landuse=cemetery amenity=grave_yard"), ("ecole", 13, 4, "amenity=school amenity=university amenity=college amenity=kindergarten tourism=zoo"), ("hopital", 13, 4, "amenity=hospital"), ("parking", 15, 5, "amenity=parking aeroway=aerodrome aeroway=apron"),
 ("eau", 0, 6, "natural=water waterway=riverbank landuse=reservoir landuse=basin waterway=dock water=lake leisure=swimming_pool leisure=marina natural=bay")):
    for _t in _l.split(): AIRES[tuple(_t.split("="))] = (_c, _z, _o)
ROUTES = {}  # classe : (couleur, bord, zoom minimal, largeur au zoom 15, ordre)
for _l, _v in (("motorway", ("auto", "autob", 5, 9, 9)), ("trunk", ("nat", "natb", 6, 8, 8)), ("primary", ("prim", "primb", 7, 7.5, 7)), ("secondary", ("sec", "secb", 9, 6.5, 6)), ("tertiary", ("rue", "rueb", 10, 5.6, 5)), ("motorway_link trunk_link", ("nat", "natb", 11, 4.6, 7)), ("primary_link secondary_link tertiary_link", ("sec", "secb", 12, 4.2, 5)), ("unclassified residential living_street road", ("rue", "rueb", 12, 4.2, 4)), ("pedestrian", ("rue", "rueb", 13, 3.6, 3)), ("service", ("rue", "rueb", 14, 2.4, 2)), ("raceway bus_guideway construction", ("rue", "rueb", 13, 2.4, 2))):
    for _t in _l.split(): ROUTES[_t] = _v
SENTIERS = {"track": ("piste", 13, 1.2, (6, 3)), "path": ("pied", 13, .9, (4, 3)), "footway": ("pied", 14, .9, (3, 2.5)), "steps": ("pied", 15, 1.6, (1.4, 1.4)), "bridleway": ("piste", 14, .9, (4, 3)), "cycleway": ("velo", 13, 1.1, (5, 2.5))}
LIEUX = {"city": (0, 17, 6), "town": (1, 14.5, 9), "village": (3, 12.5, 11), "suburb": (4, 12.5, 12), "hamlet": (6, 11, 13), "island": (4, 12, 10), "locality": (8, 10, 15), "neighbourhood": (7, 11, 14), "country": (0, 18, 2), "state": (1, 15, 5)}
POINTS = {("amenity", "restaurant"): "🍴", ("amenity", "fast_food"): "🍔", ("amenity", "cafe"): "☕", ("amenity", "bar"): "🍺", ("amenity", "pub"): "🍺", ("amenity", "pharmacy"): "💊", ("amenity", "hospital"): "🏥", ("amenity", "fuel"): "⛽", ("amenity", "charging_station"): "🔌", ("amenity", "parking"): "🅿", ("amenity", "bank"): "🏦", ("amenity", "atm"): "🏧", ("amenity", "school"): "🏫", ("amenity", "university"): "🎓", ("amenity", "library"): "📚", ("amenity", "cinema"): "🎬", ("amenity", "theatre"): "🎭", ("amenity", "post_office"): "📮", ("amenity", "police"): "👮", ("amenity", "fire_station"): "🚒", ("amenity", "townhall"): "🏛", ("amenity", "place_of_worship"): "⛪", ("amenity", "toilets"): "🚻", ("amenity", "bus_station"): "🚌", ("shop", "supermarket"): "🛒", ("shop", "bakery"): "🥖", ("shop", "mall"): "🛍", ("shop", "hairdresser"): "💇", ("shop", "bicycle"): "🚲", ("tourism", "hotel"): "🏨", ("tourism", "hostel"): "🏨", ("tourism", "museum"): "🖼", ("tourism", "attraction"): "⭐", ("tourism", "viewpoint"): "🔭", ("tourism", "camp_site"): "⛺", ("tourism", "caravan_site"): "🚐", ("tourism", "picnic_site"): "🧺", ("tourism", "alpine_hut"): "🛖", ("historic", "castle"): "🏰", ("historic", "ruins"): "🏚", ("tourism", "zoo"): "🦁", ("historic", "monument"): "🗿", ("railway", "station"): "🚉", ("railway", "halt"): "🚉", ("railway", "tram_stop"): "🚊", ("aeroway", "aerodrome"): "✈", ("natural", "peak"): "⛰", ("natural", "spring"): "💧", ("natural", "cave_entrance"): "🕳", ("leisure", "playground"): "🛝", ("amenity", "drinking_water"): "🚰"}
PRIORITE = {"🚉": 4, "✈": 4, "🏥": 5, "⛰": 5, "🏰": 5, "🖼": 6, "⭐": 6, "🏛": 6, "🚌": 6, "🛒": 7, "🏨": 7, "💊": 7, "⛽": 7}
def teinte(h): return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
def dessine(cartes, X, Y, Z, nuit=False, langue="fr", cote=512):
    """(octets ARGB32, étiquettes) du carré X, Y au zoom Z ; un carré de 512 points couvre une tuile du zoom Z-1. Étiquettes : (priorité, genre, texte, x, y, taille, angle, longueur)"""
    import cairo
    c = {k: teinte(v) for k, v in (NUIT if nuit else JOUR).items()}; z = Z - 1; s = cairo.ImageSurface(cairo.FORMAT_RGB24, cote, cote); g = cairo.Context(s); g.set_source_rgb(*c["fond"]); g.paint(); marge = .12; n = 1 << z; kx = n / 360e6 * cote; E = []; A, R, B, L, RAIL, F = [], [], [], [], [], []
    pi4, sin, log, deg = 4 * math.pi, math.sin, math.log, math.pi / 180e6; ox = X * cote; oy = Y * cote; nc = n * cote
    def pts(r):
        q = [0] * len(r)
        for i in range(0, len(r), 2): v = sin(r[i] * deg); q[i] = (r[i + 1] + 180e6) * kx - ox; q[i + 1] = (.5 - log((1 + v) / (1 - v)) / pi4) * nc - oy
        return q
    for k in cartes:
        q = k.zone(Z); b = q["base"]; f = 2.0 ** (b - z); x0, x1 = int((X - marge) * f), int((X + 1 + marge) * f); y0, y1 = int((Y - marge) * f), int((Y + 1 + marge) * f)
        for x in range(max(x0, q["x0"]), min(x1, q["x1"]) + 1):
            for y in range(max(y0, q["y0"]), min(y1, q["y1"]) + 1):
                P, W, mer = k.bloc(q, x, y, Z)
                if len(W) > 40 and any(w[1].get("natural") == "sea" for w in W) and not any(w[1].get("natural") == "nosea" for w in W): W = [w for w in W if w[1].get("natural") != "sea"]      # quelques cartes (Monaco) oublient la terre d'une tuile habitée : mieux vaut une ville sur la terre que sur l'eau
                if mer: u = cote / f; g.set_source_rgb(*c["mer"]); g.rectangle(x * u - ox - .5, y * u - oy - .5, u + 1, u + 1); g.fill()
                for lay, T, N, m in W:
                    h = T.get("highway"); nt = T.get("natural")
                    if nt in ("sea", "nosea"): A.append((-9 if nt == "sea" else -8, "mer" if nt == "sea" else "fond", N, T, m)); continue
                    if h:
                        if T.get("area") == "yes" and h in ("pedestrian", "footway", "service"): Z >= 14 and A.append((5, "parking", N, T, None))
                        elif h in ROUTES: ROUTES[h][2] <= Z and R.append((lay, ROUTES[h], N, T))
                        elif h in SENTIERS and SENTIERS[h][1] <= Z: L.append((SENTIERS[h], N, T))
                        continue
                    if "building" in T:
                        if Z >= 15: B.append((N, T, m))
                        continue
                    if T.get("railway") in ("rail", "light_rail", "subway", "tram", "narrow_gauge", "funicular") and Z >= 10: RAIL.append((N, T)); continue
                    ww = T.get("waterway")
                    if ww in ("river", "canal", "stream", "drain", "ditch"):
                        if Z >= {"river": 6, "canal": 10}.get(ww, 13): F.append((ww, N, T))
                        continue
                    if T.get("boundary") == "administrative" or "admin_level" in T: (T.get("admin_level") in ("2", "3", "4") or "admin_level" not in T and b < 8) and E.append(("front", T.get("admin_level"), N)); continue
                    for t in T.items():
                        a = AIRES.get(t)
                        if a:
                            if a[1] <= Z: A.append((a[2], a[0], N, T, m))
                            break
                for la, lo, lay, T in P:
                    x_, y_ = pts([la, lo]); y_, x_ = y_, x_; t = nom(T, langue)
                    if not (-60 < x_ < cote + 60 and -60 < y_ < cote + 60): continue
                    if T.get("place") in LIEUX and t:
                        p, taille, zm = LIEUX[T["place"]]
                        if Z >= zm and not (Z >= 17 and p < 3): L_ = min(1.35, max(.8, 1 + (Z - 12) * .05)); E.append((p, "lieu", t, x_, y_, taille * L_, 0, 0))
                        continue
                    ic = next((POINTS[q_] for q_ in T.items() if q_ in POINTS), None)
                    if ic and Z >= {4: 13, 5: 14, 6: 15}.get(PRIORITE.get(ic), 16): E.append((PRIORITE.get(ic, 9) + 6, "point", ic + "\0" + (t + (f" ({T['ele']} m)" if ic == "⛰" and "ele" in T else "") if Z >= 16 or PRIORITE.get(ic, 9) < 6 else ""), x_, y_, 10.5, 0, 0))
                    elif "addr" in T and Z >= 18 and not t: E.append((30, "num", T["addr"], x_, y_, 9, 0, 0))
    def trace(N, ferme=False):
        for r in N:
            q = pts(r); g.move_to(q[0], q[1])
            for i in range(2, len(q), 2): g.line_to(q[i], q[i + 1])
            if ferme: g.close_path()
    A.sort(key=lambda a: a[0]); g.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    for o, co, N, T, m in A:
        g.set_source_rgb(*c[co]); trace(N, True); g.fill_preserve(); g.set_line_width(.6); g.stroke()
        if o >= 2 and Z >= 13 and "name" in T:
            q = pts(list(m)) if m else None
            if not q: q_ = pts(N[0]); q = (sum(q_[::2]) / (len(q_) / 2), sum(q_[1::2]) / (len(q_) / 2)); e = max(q_[::2]) - min(q_[::2])
            else: q_ = pts(N[0]); e = max(q_[::2]) - min(q_[::2])
            t = nom(T, langue)
            if e > 5 * len(t) and 0 <= q[0] < cote and 0 <= q[1] < cote: E.append((8 if co == "eau" else 12, "eau" if co == "eau" else "aire", t, q[0], q[1], 11, 0, 0))
    ech = 2.0 ** ((Z - 15) * (.62 if Z < 15 else .8)); g.set_line_cap(cairo.LINE_CAP_ROUND); g.set_line_join(cairo.LINE_JOIN_ROUND)
    def rue(N, t, genre, taille, prio, dmin):
        """une étiquette le long du plus long morceau assez droit"""
        for r in N:
            q = pts(r); lon = 0; mx = (0,)
            for i in range(2, len(q), 2):
                d = math.hypot(q[i] - q[i - 2], q[i + 1] - q[i - 1])
                if d > mx[0]: mx = (d, (q[i] + q[i - 2]) / 2, (q[i + 1] + q[i - 1]) / 2, math.atan2(q[i + 1] - q[i - 1], q[i] - q[i - 2]))
                lon += d
            if lon > dmin and len(mx) > 1 and 0 <= mx[1] < cote and 0 <= mx[2] < cote: a = mx[3]; a = a - math.pi if a > math.pi / 2 else a + math.pi if a < -math.pi / 2 else a; E.append((prio, genre, t, mx[1], mx[2], taille, a, lon))
    for ww, N, T in F:
        g.set_source_rgb(*c["eau"]); g.set_line_width({"river": 3.4, "canal": 3}.get(ww, 1.3) * max(.35, ech) if Z < 17 else {"river": 9, "canal": 7}.get(ww, 2.6)); trace(N); g.stroke(); t = nom(T, langue); t and Z >= 13 and ww in ("river", "canal", "stream") and rue(N, t, "riviere", 11, 9, 7 * len(t))
    if B:
        for N, T, m in B: trace(N, True)
        g.set_source_rgb(*c["bati"]); g.fill_preserve(); g.set_source_rgb(*c["batib"]); g.set_line_width(.7); g.stroke()
        if Z >= 18:
            for N, T, m in B:
                if "addr" in T or "name" in T: q = pts(list(m)) if m else None; q_ = pts(N[0]); q = q or (sum(q_[::2]) / (len(q_) / 2), sum(q_[1::2]) / (len(q_) / 2)); E.append((13, "aire", nom(T, langue), q[0], q[1], 10, 0, 0) if "name" in T else (30, "num", T["addr"], q[0], q[1], 9, 0, 0))
    for (co, zm, la, tirets), N, T in L: g.set_source_rgb(*c[co]); g.set_line_width(max(.8, la * ech)); g.set_line_cap(cairo.LINE_CAP_BUTT); g.set_dash([t * max(.8, min(1.6, ech)) for t in tirets]); trace(N); g.stroke(); t = nom(T, langue); t and Z >= 16 and rue(N, t, "rue", 9.5, 22, 6 * len(t))
    g.set_dash([]); g.set_line_cap(cairo.LINE_CAP_ROUND)
    for N, T in RAIL:
        w = 1.1 if T.get("railway") == "tram" else 2.2; g.set_source_rgb(*c["rail"]); g.set_line_width(max(.8, w * max(.45, min(1.6, ech)))); T.get("tunnel") == "yes" and g.set_dash([4, 4]); trace(N); g.stroke(); g.set_dash([])
        if Z >= 13 and w > 2 and T.get("tunnel") != "yes": g.set_source_rgb(*c["fond"]); g.set_line_width(1.1 * min(1.6, ech)); g.set_dash([7, 7]); g.set_line_cap(cairo.LINE_CAP_BUTT); trace(N); g.stroke(); g.set_dash([]); g.set_line_cap(cairo.LINE_CAP_ROUND)
    for lay in sorted({r[0] for r in R}):       # un pont passe au-dessus : couche par couche, d'abord tous les bords, puis les chaussées
        K = sorted((r for r in R if r[0] == lay), key=lambda r: r[1][4])
        for passe in ((0, 1) if Z >= 11 else (1,)):
            for _, (co, bo, zm, la, o), N, T in K:
                w = max(.7 if Z < 11 else 1, la * ech); tu = T.get("tunnel") == "yes"
                if not passe: g.set_source_rgb(*c[bo]); g.set_line_width(w + (1.8 if Z >= 14 else 1.2)); tu and g.set_dash([4, 4])
                else: g.set_source_rgba(*c[co], .5 if tu else 1); g.set_line_width(w)
                trace(N); g.stroke(); g.set_dash([])
    for _, (co, bo, zm, la, o), N, T in R:
        t = nom(T, langue); r = T.get("ref")
        if r and o >= 6 and 9 <= Z: rue(N, r.split(";")[0], "ref", 9.5, 10 - o * .3, 60)
        if t and Z >= (14 if o >= 6 else 15) and (o > 2 or Z >= 17): rue(N, t, "rue", 9.5 + min(2.5, max(0, Z - 15)), 20 - o, 6.2 * len(t))
    for e in [e for e in E if e[0] == "front"]:
        E.remove(e); g.set_source_rgba(*c["front"], .8); g.set_line_width(2.2 if e[1] in ("2", None) else 1.2); g.set_dash([9, 4, 2, 4]); trace(e[2]); g.stroke(); g.set_dash([])
    s.flush(); return bytes(s.get_data()), E
_K = {}
def carre(a):
    """dessine un carré dans un processus à part ; les cartes restent ouvertes entre deux carrés"""
    F, X, Y, Z, nuit, langue = a; n = 1 << (Z - 1)
    if not 0 <= Y < n: return None
    X %= n; C = []; la1, lo0 = coin(X, Y, Z - 1); la0, lo1 = coin(X + 1, Y + 1, Z - 1)
    for f in F:
        try:
            if f not in _K: _K[f] = Carte(f)
            k = _K[f]
        except (OSError, ValueError, IndexError, struct.error): continue
        if k.boite[0] <= la1 and k.boite[2] >= la0 and k.boite[1] <= lo1 and k.boite[3] >= lo0: C.append(k)
    if len(C) > 1 and Z > 8: C = C[1:]    # la carte du monde ne sert que là où il n'y a pas mieux
    return dessine(C, X, Y, Z, nuit, langue)
