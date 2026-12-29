"""Le nom d'un lieu à partir de ses coordonnées, et l'inverse, sans Internet. Villes : GeoNames, CC BY 4.0."""
import gzip, json, math, unicodedata
F = "/usr/share/djetos/villes.gz"; V = None
def plat(t): return "".join(c for c in unicodedata.normalize("NFD", t.lower().replace("-", " ").replace("'", " ").replace("’", " ")) if unicodedata.category(c) != "Mn").strip()
def _lit():
    global V, P, Z, N, G
    if V is not None: return
    with gzip.open(F, "rt", encoding="utf-8") as f: t = f.read()
    a, t = t.split("\n", 1); P, Z, N, G = json.loads(a); V = {}
    for l in t.split("\n"):
        x, y, n, c, p, z = l.split("|"); x, y = float(x), float(y); V.setdefault((math.floor(x * 2), math.floor(y * 2)), []).append((x, y, n, c, int(p), int(z)))
def km(a, b, c, d): u, v = math.radians(a), math.radians(c); h = math.sin((v - u) / 2) ** 2 + math.cos(u) * math.cos(v) * math.sin(math.radians(d - b) / 2) ** 2; return 12742 * math.asin(math.sqrt(min(1, h)))
def pays(c, l="fr"): _lit(); return P.get(l, P["en"]).get(c, c)
def nom(n, l="fr", c=None):
    """« Algiers » s'affiche « Alger » ; seulement pour la grande ville de ce nom, dans son pays"""
    _lit(); return N.get(l, {}).get(n, n) if c is None or G.get(n) == c else n
def ville(la, lo):
    """(ville, code du pays) la plus vraisemblable ; None au milieu de l'océan"""
    _lit(); m = None; i, j = math.floor(la * 2), math.floor(lo * 2); k = min(4, max(1, round(1 / max(.2, math.cos(math.radians(la))))))
    for r in (1, 3):   # la case d'à côté suffit presque toujours
        for a in range(i - r, i + r + 1):
            for b in range(j - r * k, j + r * k + 1):
                for x, y, n, c, p, _ in V.get((a, (b + 360) % 720 - 360), ()):
                    d = km(la, lo, x, y); s = d / max(.5, math.sqrt(p) / 150)   # une grande ville s'étend plus loin
                    if d < 90 and (m is None or s < m[0]): m = (s, n, c)
        if m: return m[1:]
def cherche(q):
    """(nom, pays, latitude, longitude, fuseau) de la ville la plus peuplée qui porte ce nom ; « Paris, US » précise le pays"""
    _lit(); q, _, c = q.partition(","); q = plat(q); c = plat(c); m = None
    if not q: return None
    q = {plat(v): plat(k) for l in N for k, v in N[l].items()}.get(q, q)
    for L in V.values():
        for x, y, n, p, h, z in L:
            if n[:1].lower() and (plat(n) == q) and (not c or c in (p.lower(), *(plat(P[l].get(p, "")) for l in P))) and (m is None or h > m[0]): m = (h, n, p, x, y, Z[z])
    return m and m[1:]
