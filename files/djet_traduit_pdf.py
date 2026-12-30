"""Traduire un PDF : les mots sont retirés de la page, et la traduction écrite à la même place. Sur un document scanné, l'image est lue puis recouverte."""
import io, os, re, subprocess, tempfile, unicodedata
from djet_traduit import Erreur, droite, lettres
DESSINS = re.compile(r"barcode|code ?-?(?:39|128|93)|dingbat|wingding|webding|\bsymbol", re.I)        # des images rangées dans une police : on n'y touche pas
def _sans_texte(k, o, vus):
    """enlève les mots d'une page, de ses morceaux réutilisés. Les annotations et les cases à remplir restent telles quelles"""
    import pikepdf
    page = isinstance(o, pikepdf.Page); r = o.obj.get("/Resources") if page else o.get("/Resources")
    if page and r is None:
        q = o.obj.get("/Parent")
        for _ in range(40):
            if q is None or r is not None: break
            r = q.get("/Resources"); q = q.get("/Parent")
    get = lambda n: (r.get(n) if r is not None and hasattr(r, "get") else None)
    garde = set()
    try:
        for n in (get("/Font") or {}).keys():
            if DESSINS.search(str(r.Font[n].get("/BaseFont", ""))): garde.add(n)
    except (AttributeError, ValueError, TypeError): pass
    try: I = pikepdf.parse_content_stream(o)
    except pikepdf.PdfError: return
    R = []; f = None
    for x in I:
        op = "" if isinstance(x, pikepdf.ContentStreamInlineImage) else str(x.operator)
        if op == "Tf" and len(x.operands): f = str(x.operands[0])
        if op not in ("Tj", "TJ", "'", '"') or f in garde: R.append(x)
    b = pikepdf.unparse_content_stream(R)
    if page: o.obj.Contents = k.make_stream(b)
    else: o.write(b)
    X = []
    try: X = [r.XObject[n] for n in get("/XObject").keys()] if get("/XObject") is not None else []
    except (AttributeError, TypeError, ValueError): pass
    for x in X:
        if isinstance(x, pikepdf.Stream) and (x.get("/Subtype") == "/Form" or x.get("/BBox") is not None) and x.objgen not in vus: vus.add(x.objgen); _sans_texte(k, x, vus)
def _charabia(t):
    """certains PDF portent des mots illisibles pour un ordinateur : la page se lit alors sur son image"""
    L = [c for c in t if not c.isspace()]; return len(L) > 20 and sum(unicodedata.category(c) in ("Co", "Cc", "Cn", "So") or c == "\ufffd" for c in L) > .25 * len(L)
class Fond:
    """la page sans ses mots : les traits d'un tableau disent où une case finit"""
    def __init__(s, p, k=2):
        import cairo, numpy as np
        w, h = p.get_size(); m = cairo.ImageSurface(cairo.FORMAT_RGB24, int(w * k) + 1, int(h * k) + 1); x = cairo.Context(m); x.set_source_rgb(1, 1, 1); x.paint(); x.scale(k, k); p.render(x); m.flush(); s.rvb = np.ndarray((m.get_height(), m.get_stride() // 4, 4), np.uint8, bytes(m.get_data()))[:, :, :3]; s.a = s.rvb.astype(int).sum(2); s.k = k
    def couleur(s, b):
        k = s.k; import numpy as np; z = s.rvb[int(b["y"] * k):int(b["y2"] * k), int(b["x"] * k):int(b["x2"] * k)].reshape(-1, 3); return [float(v) / 255 for v in np.median(z, 0)[::-1]] if len(z) else [1, 1, 1]
    def _trait(s, z): return z.size > 0 and min(z.shape) > 0 and bool(((z.max(0) - z.min(0) < 60) & (abs(z.mean(0) - z[:, 0].mean()) > 60)).any())
    def debout(s, x1, x2, y1, y2): k = s.k; return s._trait(s.a[int(y1 * k):int(y2 * k), max(0, int(x1 * k) - 1):int(x2 * k) + 2])
    def bord(s, x1, x2, y1, y2):
        """le premier trait vertical à droite d'un texte, ou None"""
        k = s.k; z = s.a[int(y1 * k):int(y2 * k), int(x1 * k):int(x2 * k)]
        if not z.size: return None
        c = ((z.max(0) - z.min(0) < 60) & (abs(z.mean(0) - z[:, 0].mean()) > 60)).nonzero()[0]; return x1 + c[0] / k if len(c) else None
    def souligne(s, x1, x2, y1, y2):
        """les traits sous des mots, qui ne vont pas plus loin que la ligne : ils ne tomberaient plus au bon endroit"""
        import numpy as np
        k = s.k; X0 = max(0, int(x1 * k) - 6); z = s.a[int(y1 * k):int(y2 * k) + 1, X0:int(x2 * k) + 6]; R = []
        if not z.size: return R
        f = np.median(z); d = abs(z - f) > 90
        for i, l in enumerate(d):
            if l.sum() < 6 or l[:3].any() or l[-3:].any(): continue
            c = np.flatnonzero(np.diff(np.concatenate(([0], l.view(np.int8), [0])))); R += [((X0 + a) / k - .5, y1 + i / k - .5, (b - a) / k + 1, 1 / k + 1) for a, b in zip(c[::2], c[1::2]) if b - a > 5]
        return R
    def couche(s, x1, x2, y1, y2): k = s.k; return s._trait(s.a[max(0, int(y1 * k)):int(y2 * k) + 1, int(x1 * k):int(x2 * k)].T)
def blocs_pdf(p, fond=None):
    """les paragraphes d'une page : cadre, texte, taille, couleur, gras, italique, lignes"""
    ok, R = p.get_text_layout(); t = p.get_text() or ""; At = p.get_text_attributes(); police = {}
    if not ok or not t: return []
    Q = []; at = {}
    for a in At:
        try: police[id(a)] = (a.font_name or "").lower()
        except UnicodeDecodeError: police[id(a)] = ""
        for i in range(a.start_index, a.end_index + 1): at[i] = a
    L = []; cur = None
    for i, (c, r) in enumerate(zip(t, R)):
        if c == "\n": cur = None; continue
        a = at.get(i); n = police[id(a)] if a else ""
        if cur is not None and c == " " and r.x2 - r.x1 > 1.4 * max(4, cur["t"]): cur = None; continue
        if cur is None and c == " ": continue
        if cur is None or r.x1 - cur["x2"] > 1.4 * max(4, cur["t"]) or r.x1 < cur["x"] - 2 or fond and cur["texte"][-1:] == " " and c != " " and fond.debout(cur["x2"], r.x1, r.y1 + 1, r.y2 - 1): cur = {"x": r.x1, "y": r.y1, "x2": r.x2, "y2": r.y2, "texte": "", "t": a.font_size if a else 10, "c": (a.color.red / 65535, a.color.green / 65535, a.color.blue / 65535) if a else (0, 0, 0), "gras": 0, "ital": 0, "serif": 0, "n": 0}; L.append(cur)
        cur["texte"] += c
        if c != " ": cur["x"] = min(cur["x"], r.x1); cur["y"] = min(cur["y"], r.y1); cur["x2"] = max(cur["x2"], r.x2); cur["y2"] = max(cur["y2"], r.y2); cur["n"] += 1; cur["gras"] += any(k in n for k in ("bold", "black", "heavy", "semi", "-medi", "cmb")); cur["ital"] += "ital" in n or "obli" in n; cur["serif"] += any(k in n for k in ("times", "serif", "roman", "nimbusrom", "garamond", "georgia", "cambria", "cmr", "cmb", "cmti", "palat", "bookman", "minion", "libertin", "stix", "century", "baskerv", "didot", "tinos")) and "sans" not in n
    L = [l for l in L if l["texte"].strip()]
    for l in L:
        h = l["y2"] - l["y"]; b = Q[-1] if Q else None; l["lignes"] = 1; l["h"] = h; l["sous"] = fond.souligne(l["x"], l["x2"], l["y2"] - .32 * h, l["y2"] + 1) if fond else []; l["g"] = l["gras"] > l["n"] / 2
        suite = b and not re.search(r"\.{4,}|(?: \.){4,}", b["texte"] + l["texte"]) and sum(abs(u - v) for u, v in zip(b["c"], l["c"])) < .3 and not (fond and fond.couche(max(b["x"], l["x"]), min(b["x2"], l["x2"]), b["der"] - 1, l["y"] + 1)) and abs(b["t"] - l["t"]) < .12 * b["t"] and b["g"] == l["g"] and 0 <= l["y"] - b["der"] + .45 * h and l["y"] - b["der"] < .75 * h and l["x"] < b["x2"] and l["x2"] > b["x"] and abs(l["x"] - b["xl"]) < 2.5 * b["t"] and not (l["x"] - b["xl"] > .7 * b["t"] and re.search(r"[.!?:]\s*$", b["texte"])) and not re.match(r"\s*(?:[-–•▪◦*·]|\d{1,2}[.)])\s", l["texte"]) and (b["dl"] > .6 * (b["x2"] - b["x"]) or l["x2"] - l["x"] > 0 and re.match(r"\s*[a-zà-ÿ]", l["texte"])) and not (re.search(r"[.:!?]\s*$", b["texte"]) and b["dl"] < .8 * (b["x2"] - b["x"]))
        if suite: b["texte"] = b["texte"].rstrip()[:-1] + l["texte"].strip() if re.search(r"[^\W\d_][-\u00ad]\s*$", b["texte"]) and l["texte"].strip()[:1].islower() else b["texte"].rstrip() + " " + l["texte"].strip(); b["pas"] = l["y"] - b["dy"]; b["x"] = min(b["x"], l["x"]); b["x2"] = max(b["x2"], l["x2"]); b["y2"] = max(b["y2"], l["y2"]); b["lignes"] += 1; b["sous"] += l["sous"]
        else: b = l | {"pas": h * 1.15}; Q.append(b)
        b["der"] = l["y2"]; b["dy"] = l["y"]; b["xl"] = l["x"]; b["dl"] = l["x2"] - l["x"]
    return Q
def _mesure(x, b, W_, bas, a):
    """la mise en place d'un bloc : largeur, hauteur permise, taille qui tient"""
    from gi.repository import Pango, PangoCairo
    l = b["l"] = PangoCairo.create_layout(x); PangoCairo.context_set_resolution(l.get_context(), 72); l.set_text(b["trad"], -1); b["d"] = droite(a); larg = b["x2"] - b["x"]; b["centre"] = c = abs((b["x"] + b["x2"]) / 2 - W_ / 2) < 6 and larg < .8 * W_ and b["x"] > 60 and b["lignes"] < 4 and b["libre"] > b["x2"] + 30
    larg = min(W_ - 40, larg * 1.6 + 60) if c else max(larg, min(b["libre"] - b["x"], larg * 1.6 + 30)) if b["lignes"] == 1 else larg + 3
    b["larg"] = larg; b["haut"] = max(b["y2"] - b["y"], min(bas - b["y"], (b["y2"] - b["y"]) * (1.35 if b["lignes"] > 1 else 1) + 2)); l.set_width(int(larg * Pango.SCALE)); l.set_wrap(Pango.WrapMode.WORD_CHAR); l.set_alignment(Pango.Alignment.CENTER if c else Pango.Alignment.LEFT); t = b["t"]
    T = Pango.AttrList(); T.insert(Pango.attr_insert_hyphens_new(False)); l.set_attributes(T)
    while _habille(b, t) > b["haut"] + 1.5 and t > max(4, b["t"] * .55): t *= .96
    b["va"] = t
def _habille(b, t):
    from gi.repository import Pango
    b["l"].set_font_description(Pango.FontDescription.from_string(f"{'Liberation Serif' if b['serif'] > b['n'] / 2 else 'Liberation Sans'}, Noto Sans, Noto Sans CJK SC {'Bold ' if b['g'] else ''}{'Italic ' if b['ital'] > b['n'] / 2 else ''}{t:.2f}")); return b["l"].get_pixel_size()[1]
def _ecrit(x, B):
    """les paragraphes de même taille à l'origine gardent une même taille : une page aux lettres inégales se lit mal"""
    from gi.repository import PangoCairo
    cle = lambda b: (round(b["t"] * 2), b["g"]); G = {}; [G.setdefault(cle(b), []).append(b["va"] / b["t"]) for b in B if b["lignes"] > 1]
    for b in B:
        g = sorted(G.get(cle(b), [])); _habille(b, t := min(b["va"], b["t"] * g[len(g) // 4]) if g and b["lignes"] > 1 else b["va"]); x.set_source_rgb(*b["c"])
        x.move_to((b["x"] + b["x2"]) / 2 - b["larg"] / 2 if b["centre"] else b["x2"] - b["larg"] if b["d"] and b["lignes"] > 1 else b["x"], b["y"] - t * .06); PangoCairo.show_layout(x, b["l"])
# --- les documents scannés
LUES = {"fr": "fra", "en": "eng", "es": "spa", "ar": "ara", "de": "deu", "it": "ita", "pt": "por", "nl": "nld", "pl": "pol", "tr": "tur"}
def liseurs(de=None):
    L = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True).stdout.split("\n")[1:]; return [LUES[de]] if LUES.get(de) in L else [x for x in LUES.values() if x in L and x != "ara"] or ["eng"]
def lignes_image(png, L, ppp=200):
    """les paragraphes lus sur une image : cadre, texte, taille ; en pixels"""
    t = subprocess.run(["tesseract", png, "-", "-l", "+".join(L), "--dpi", str(round(ppp)), "--psm", "3", "tsv"], capture_output=True, text=True, errors="replace", timeout=300, env=os.environ | {"OMP_THREAD_LIMIT": "2"}).stdout; G = {}
    for l in t.split("\n")[1:]:
        c = l.split("\t")
        if len(c) == 12 and c[0] == "5" and c[11].strip() and float(c[10]) > 25: G.setdefault(tuple(map(int, c[2:5])), []).append((int(c[6]), int(c[7]), int(c[8]), int(c[9]), c[11]))
    P = {}
    for k, M in G.items():
        hs = sorted(m[3] for m in M); h = hs[len(hs) * 3 // 4]; R = [[M[0]]]        # dans l'ordre de lecture : l'arabe commence à droite
        for m in M[1:]:
            d = R[-1][-1]
            if max(m[0] - d[0] - d[2], d[0] - m[0] - m[2]) > 2 * h: R.append([m])
            else: R[-1].append(m)
        for r in R:                                  # une case à cocher ou un trait lus comme un signe
            while len(r) > 1 and re.fullmatch(r"[^\w•«»\"“”'’(¿¡#&@*-]+", r[0][4]): r.pop(0)
        for n, r in enumerate(R): P.setdefault(k[:2] + ((n + 1, k[2]) if len(R) > 1 else (0, 0)), []).append((min(m[0] for m in r), min(m[1] for m in r), max(m[0] + m[2] for m in r), max(m[1] + m[3] for m in r), " ".join(m[4] for m in r), h))
    B = []
    for L_ in P.values():
        cur = None
        for x, y, x2, y2, t, h in L_:
            if not re.search(r"\w", t): continue
            if cur and y - cur["y2"] < 1.1 * h and abs(h - cur["h"]) < .45 * cur["h"] and not re.match(r"[-•*«]\s", t) and x < cur["x2"]: cur["texte"] = cur["texte"][:-1] + t if re.search(r"[^\W\d_]-$", cur["texte"]) and t[:1].islower() else cur["texte"] + " " + t; cur["x"] = min(cur["x"], x); cur["x2"] = max(cur["x2"], x2); cur["y2"] = max(cur["y2"], y2); cur["lignes"] += 1; cur["cadres"].append((x, y, x2, y2))
            else: cur = {"x": x, "y": y, "x2": x2, "y2": y2, "texte": t, "h": h, "lignes": 1, "cadres": [(x, y, x2, y2)]}; B.append(cur)
    return B
def teintes(a, b):
    """la couleur de l'encre et celle du papier, dans le cadre d'un paragraphe"""
    import numpy as np
    q = a[b["y"]:b["y2"], b["x"]:b["x2"]].reshape(-1, 3); n = np.argsort(q.astype(int).sum(1)); m = len(n); clair = np.median(q[n[m // 2:]], 0) / 255; sombre = q[n[:max(1, m // 25)]].mean(0) / 255
    if np.median(q.astype(int).sum(1)) < 330: clair, sombre = np.median(q[n[:m // 2 + 1]], 0) / 255, q[n[-max(1, m // 25):]].mean(0) / 255        # du clair sur du sombre
    return tuple(map(float, sombre)), tuple(map(float, clair))
def _lue(D, i, L):
    """une page scannée : ses paragraphes, et la couleur du papier autour"""
    import cairo, numpy as np
    p = D.p.get_page(i); w, h = p.get_size(); z = min(200 / 72, 3500 / max(w, h)); m = cairo.ImageSurface(cairo.FORMAT_RGB24, int(w * z), int(h * z)); x = cairo.Context(m); x.set_source_rgb(1, 1, 1); x.paint(); x.scale(z, z); p.render(x); m.flush(); a = np.ndarray((m.get_height(), m.get_stride() // 4, 4), np.uint8, bytes(m.get_data()))[:, :, 2::-1]; R = []
    with tempfile.TemporaryDirectory(prefix="interprete-") as d: m.write_to_png(d + "/p.png"); B = lignes_image(d + "/p.png", L, z * 72)
    for b in B:
        encre, papier = teintes(a, b); R.append({k: b[k] / z for k in ("x", "y", "x2", "y2", "h")} | {"texte": b["texte"], "t": b["h"] / z * (1 if any(c in "gjpqy" for c in b["texte"]) else 1.2), "c": encre, "papier": papier, "gras": 0, "ital": 0, "serif": 0, "n": 1, "g": False, "lignes": b["lignes"], "sous": [(u / z - 1.5, v / z - 1.5, (u2 - u) / z + 3, (v2 - v) / z + 3) for u, v, u2, v2 in b["cadres"]], "bord": None, "cache": False, "mots": lettres(b["texte"])})
    return R
def _lues(D, seules, stop):
    """les pages d'un vrai PDF : ses paragraphes, et les traits qui les entourent"""
    import pikepdf; from gi.repository import GLib, Poppler
    R = {}
    with pikepdf.open(D.chemin, password=D.mdp or "") as k, tempfile.NamedTemporaryFile(suffix=".pdf") as nu:
        vus = set(); fantomes = {i: _fantome(k.pages[i]) for i in seules}; [_sans_texte(k, k.pages[i], vus) for i in seules]; k.save(nu.name, encryption=False); N = Poppler.Document.new_from_file(GLib.filename_to_uri(nu.name), None)
        for i in seules:
            if stop(): raise Erreur("arrêt")
            p = D.p.get_page(i); q = N.get_page(i); F = Fond(q); reste = [(b["x"], b["y"]) for b in blocs_pdf(q)]; B = R[i] = [b for b in blocs_pdf(p, F) if not any(abs(b["x"] - x) < 2 and abs(b["y"] - y) < 2 for x, y in reste)]; w = p.get_size()[0]
            for b in B: b["cache"] = fantomes[i]; b["bord"] = F.bord(b["x2"] + 1, w, b["y"] + 1, b["y2"] - 1); b["papier"] = F.couleur(b); b["mots"] = lettres(b["texte"])
    return R
def _fantome(g):
    """un scan déjà lu porte des mots invisibles sous son image"""
    import pikepdf
    try: return any(int(x.operands[0]) == 3 for x in pikepdf.parse_content_stream(g, "Tr"))
    except (pikepdf.PdfError, TypeError, ValueError, IndexError): return False
def pdf(f, sortie, X_, de, a, avance, stop):
    import cairo, djet_greffe as G, pikepdf
    try: D = G.Source(f)
    except G.Secret: raise Erreur("Ce document est abîmé, ou protégé par un mot de passe.")
    except G.Erreur as e: raise Erreur(str(e))
    if not D.libre: raise Erreur("L'auteur de ce PDF interdit de le modifier.")
    av = avance; T = [D.p.get_page(i).get_text() or "" for i in range(D.n)]; image = [_charabia(t) or sum(map(lettres, t)) < 3 and (D.n < 4 or sum(map(lettres, "".join(T))) < 20 * D.n) for t in T]; S = [i for i in range(D.n) if image[i]]; pages = _lues(D, [i for i in range(D.n) if not image[i]], stop)
    if S:
        L = liseurs(de); part = .5 * len(S) / D.n; avance = lambda v: av(part + v * (1 - part))
        for n, i in enumerate(S):
            if stop(): raise Erreur("arrêt")
            pages[i] = _lue(D, i, L); av(part * (n + 1) / len(S))
    pages = [pages[i] for i in range(D.n)]
    Q = [b["texte"].strip() for B in pages for b in B if b["mots"]]
    if not Q: raise Erreur("Je ne trouve pas de texte dans ce document.")
    R = iter(X_.traduis(Q, de, a, avance=lambda v: avance(v * .9), stop=stop))
    with pikepdf.open(D.chemin, password=D.mdp or "") as k:
        vus = set(); [_sans_texte(k, k.pages[i], vus) for i, B in enumerate(pages) if B and not image[i]]          # toutes d'abord : des pages partagent leurs morceaux
        for i, B in enumerate(pages):
            if not B: continue
            for b in B: b["trad"] = next(R) if b["mots"] else b["texte"].strip()
            g = k.pages[i]; W_, H_ = D.p.get_page(i).get_size(); m = io.BytesIO(); s = cairo.PDFSurface(m, W_, H_); x = cairo.Context(s)
            for b in B:
                x.set_source_rgb(*b["papier"]); b["cache"] and (x.rectangle(b["x"] - 2, b["y"] - 1, b["x2"] - b["x"] + 4, b["y2"] - b["y"] + 2), x.fill()); [(x.rectangle(*r), x.fill()) for r in b["sous"] if b["mots"] or image[i]]
                bas = min([c["y"] for c in B if c is not b and c["y"] >= b["y2"] - 1 and c["x"] < b["x2"] and c["x2"] > b["x"]] + [H_ - 12]); b["libre"] = min([c["x"] - 4 for c in B if c is not b and c["x"] >= b["x2"] - 1 and c["y"] < b["y2"] and c["y2"] > b["y"]] + [W_ - 24] + ([b["bord"] - 2] if b["bord"] else [])); _mesure(x, b, W_, bas, a if b["mots"] else de)
            _ecrit(x, B); s.finish(); m.seek(0); _pose(k, g, m, D.sens[i], pikepdf, G); avance(.9 + .1 * (i + 1) / D.n)
        k.save(sortie, encryption=False)
def _pose(k, g, m, a, pikepdf, G):
    with pikepdf.open(m) as q: f = k.copy_foreign(q.pages[0].as_form_xobject())
    B = [float(v) for v in (G._herite(g.obj, "/CropBox", None) or g.mediabox)]; M = [float(v) for v in g.mediabox]; B = [max(min(B[0], B[2]), min(M[0], M[2])), max(min(B[1], B[3]), min(M[1], M[3])), min(max(B[0], B[2]), max(M[0], M[2])), min(max(B[1], B[3]), max(M[1], M[3]))]
    e = {0: (1, 0, 0, 1, B[0], B[1]), 90: (0, 1, -1, 0, B[2], B[1]), 180: (-1, 0, 0, -1, B[2], B[3]), 270: (0, -1, 1, 0, B[0], B[3])}[a % 360]; n = g.add_resource(f, pikepdf.Name.XObject); g.contents_add(b"q\n", prepend=True); g.contents_add(("\nQ q %s cm %s Do Q\n" % (" ".join(f"{v:.4f}" for v in e), n)).encode())
