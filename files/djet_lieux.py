"""Le nom d'un lieu à partir de ses coordonnées, et l'inverse, sans Internet. Villes : GeoNames, CC BY 4.0."""
import gzip, json, math, re, unicodedata
F = "/usr/share/djetos/villes.gz"; V = P = None
def plat(t): return "".join(c for c in unicodedata.normalize("NFD", t.lower().replace("-", " ").replace("'", " ").replace("’", " ")) if unicodedata.category(c) != "Mn").strip()
def _tete():
    """les pays, les fuseaux et les noms traduits : la première ligne du fichier, sans lire les villes"""
    global P, Z, N, G
    if P is None:
        with gzip.open(F, "rt", encoding="utf-8") as f: a = json.loads(f.readline())
        Z, N, G = a[1:]; P = a[0]
def _texte():
    _tete()
    with gzip.open(F, "rt", encoding="utf-8") as f: return f.read().split("\n", 1)[1]
def _lit():
    global V
    if V is not None: return
    t = _texte(); V = {}
    for l in t.split("\n"):
        x, y, n, c, p, z = l.split("|"); x, y = float(x), float(y); V.setdefault((math.floor(x * 2), math.floor(y * 2)), []).append((x, y, n, c, int(p), int(z)))
def km(a, b, c, d): u, v = math.radians(a), math.radians(c); h = math.sin((v - u) / 2) ** 2 + math.cos(u) * math.cos(v) * math.sin(math.radians(d - b) / 2) ** 2; return 12742 * math.asin(math.sqrt(min(1, h)))
def pays(c, l="fr"): _tete(); return P.get(l, P["en"]).get(c, c)
def nom(n, l="fr", c=None):
    """« Algiers » s'affiche « Alger » ; seulement pour la grande ville de ce nom, dans son pays"""
    _tete(); return N.get(l, {}).get(n, n) if c is None or G.get(n) == c else n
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
    _tete(); q, _, c = q.partition(","); q = plat(q); c = plat(c); m = None
    if not q: return None
    q = {plat(v): plat(k) for l in N for k, v in N[l].items()}.get(q, q); a = re.escape(q[0]); b = re.escape(q[0].upper()); k = len(q)
    # à peu près la même longueur et la même première lettre : ce premier tri évite de comparer 235 000 noms un à un
    for l in re.finditer(rf"^[^|\n]*\|[^|\n]*\|(?:{a}|{b}|[^\x00-\x7f])[^|\n]{{{max(0, k - 2)},{k}}}\|.*$", _texte(), re.M):
        x, y, n, p, h, z = l[0].split("|"); h = int(h)
        if plat(n) == q and (not c or c in (p.lower(), *(plat(P[l].get(p, "")) for l in P))) and (m is None or h > m[0]): m = (h, n, p, float(x), float(y), Z[int(z)])
    return m and m[1:]
