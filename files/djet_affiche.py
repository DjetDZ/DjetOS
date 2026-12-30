"""Le pinceau, côté affiches : une page, des objets posés dessus, et le même dessin pour l'écran, l'imprimante, le PDF et l'image.
Une unité vaut un dixième de millimètre sur les formats papier, un point d'écran sur les autres."""
import io, json, math, os, random, re, uuid, zipfile
import gi
gi.require_version("Pango", "1.0"); gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo
import cairo
FORMATS = {"a4": (2100, 2970, "mm"), "a4p": (2970, 2100, "mm"), "a3": (2970, 4200, "mm"), "a5": (1480, 2100, "mm"), "carte": (1480, 1050, "mm"), "carre": (1080, 1080, "px"), "story": (1080, 1920, "px"), "paysage": (1920, 1080, "px")}
POLICES = ("Inter", "Anton", "Bebas Neue", "Alfa Slab One", "Abril Fatface", "Righteous", "Lobster", "Pacifico", "Caveat", "Lalezar", "Atkinson Hyperlegible", "Liberation Serif")
FORMES = ("rect", "arrondi", "rond", "ligne", "triangle", "etoile", "coeur", "bulle", "eclat", "fleche"); DECORS = ("confettis", "rayons", "vagues", "fanions", "pois", "guirlande", "bandes")
TEXTE = dict(t="texte", texte="", police="Inter", taille=120, couleur="#111111", gras=False, ital=False, align="c", inter=1.0, ombre=False, contour="", maj=False); IMAGE = dict(t="image", src="", forme="rect", ombre=False, bord=0, bordc="#ffffff", dx=0.5, dy=0.5); FORME = dict(t="forme", forme="rect", c="#22d3ee", trait="", ep=0); DECOR = dict(t="decor", forme="confettis", couleurs=["#ff4fa8", "#ffd21f", "#22d3ee"], n=60, graine=1); LANG = dict(t="languettes", texte="", police="Inter", couleur="#111111", c="#ffffff", n=8)
BASES = {"texte": TEXTE, "image": IMAGE, "forme": FORME, "decor": DECOR, "languettes": LANG}
def couleur(h, d=(0, 0, 0)):
    m = re.fullmatch(r"#([0-9a-fA-F]{6})", str(h)); return tuple(int(m[1][i:i + 2], 16) / 255 for i in (0, 2, 4)) if m else d
def nb(v, d, a, b): return max(a, min(b, float(v))) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else d
# --- un document sûr, quoi que contienne le fichier
def objet(o, W=2100, H=2970):
    if not isinstance(o, dict) or o.get("t") not in BASES: return None
    B = BASES[o["t"]]; L = max(W, H); r = {"id": str(o.get("id") or uuid.uuid4().hex[:8])[:16], "x": nb(o.get("x"), 0, -3 * L, 4 * L), "y": nb(o.get("y"), 0, -3 * L, 4 * L), "w": nb(o.get("w"), W / 3, 4, 6 * L), "h": nb(o.get("h"), W / 3, 4, 6 * L), "rot": nb(o.get("rot"), 0, -360, 360), "opac": nb(o.get("opac"), 1, .02, 1)}
    for k, d in B.items():
        v = o.get(k, d)
        if k in ("couleur", "c", "bordc"): v = v if re.fullmatch(r"#[0-9a-fA-F]{6}", str(v)) else d
        elif k in ("contour", "trait"): v = v if re.fullmatch(r"#[0-9a-fA-F]{6}", str(v)) else ""
        elif k == "forme": v = v if v in (DECORS if o["t"] == "decor" else ("rect", "arrondi", "rond") if o["t"] == "image" else FORMES) else d
        elif k == "couleurs": v = [c for c in v if re.fullmatch(r"#[0-9a-fA-F]{6}", str(c))][:8] if isinstance(v, list) else d; v = v or d
        elif k == "align": v = v if v in ("g", "c", "d", "j") else d
        elif isinstance(d, bool): v = bool(v)
        elif isinstance(d, (int, float)): v = nb(v, d, *{"taille": (6, 3000), "inter": (.6, 3), "n": (1, 400), "ep": (0, 200), "bord": (0, 300), "dx": (0, 1), "dy": (0, 1), "graine": (0, 1e6)}[k]); v = int(v) if isinstance(d, int) else v
        else: v = str(v)[:4000]
        r[k] = v
    return r
def propre(d):
    d = d if isinstance(d, dict) else {}; f = d.get("format") if d.get("format") in FORMATS else None; W, H, u = FORMATS[f] if f else (nb(d.get("w"), 2100, 50, 12000), nb(d.get("h"), 2970, 50, 12000), "mm" if d.get("u") == "mm" else "px"); fo = d.get("fond") if isinstance(d.get("fond"), dict) else {}
    return {"format": f or "", "w": W, "h": H, "u": u, "fond": {"c": fo["c"] if re.fullmatch(r"#[0-9a-fA-F]{6}", str(fo.get("c"))) else "#ffffff", "c2": fo["c2"] if re.fullmatch(r"#[0-9a-fA-F]{6}", str(fo.get("c2"))) else "", "sens": nb(fo.get("sens"), 90, 0, 360)}, "objets": [x for x in (objet(o, W, H) for o in (d.get("objets") if isinstance(d.get("objets"), list) else [])[:300]) if x]}
class Doc:
    def __init__(s, d=None, images=None): s.d = propre(d or {}); s.images = images or {}; s.surf = {}; s.f = None; s.montre_vides = False
    def copie(s): return json.dumps(s.d)
    def remet(s, j): s.d = json.loads(j)
    def surface(s, k):
        if k not in s.surf:
            try:
                from PIL import Image; import numpy as np; i = Image.open(io.BytesIO(s.images[k])); i.load(); i = i.convert("RGBA"); a = np.asarray(i, np.uint16); al = a[..., 3:]; b = np.empty(a.shape, np.uint8); b[..., :3] = (a[..., 2::-1] * al + 127) // 255; b[..., 3] = al[..., 0]; b = np.ascontiguousarray(b); s.surf[k] = cairo.ImageSurface.create_for_data(b, cairo.FORMAT_ARGB32, i.width, i.height, i.width * 4)
                if s.images[k][:3] == b"\xff\xd8\xff": s.surf[k].set_mime_data(cairo.MIME_TYPE_JPEG, s.images[k])          # le PDF garde la photo telle quelle, sans la gonfler
            except Exception: s.surf[k] = None
        return s.surf[k]
    def ajoute_image(s, i):
        """une image PIL entre dans la page ; elle est gardée dedans, à 3000 points au plus"""
        from djet_pinceau import reduit; i = reduit(i, 3000); b = io.BytesIO(); i.convert("RGBA").save(b, "PNG") if i.mode == "RGBA" else i.convert("RGB").save(b, "JPEG", quality=92); k = uuid.uuid4().hex[:10]; s.images[k] = b.getvalue(); return k, i.size
    def garde(s, f):
        with zipfile.ZipFile(f + ".neuf", "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("affiche.json", json.dumps(s.d, ensure_ascii=False)); V = {o.get("src") for o in s.d["objets"]}
            for k, b in s.images.items(): k in V and z.writestr("images/" + k, b, zipfile.ZIP_STORED)
        os.replace(f + ".neuf", f); s.f = f
def lit(f):
    with zipfile.ZipFile(f) as z:
        if sum(x.file_size for x in z.infolist()) > 600e6: raise ValueError("trop gros")
        d = Doc(json.loads(z.read("affiche.json")), {n[7:]: z.read(n) for n in z.namelist() if re.fullmatch(r"images/\w+", n)}); d.f = f; return d
# --- dessiner
def chemin(cr, f, w, h):
    """trace une forme dans un cadre w × h"""
    P = lambda L: (cr.move_to(*L[0]), [cr.line_to(*p) for p in L[1:]], cr.close_path())
    if f == "rond": cr.save(); cr.translate(w / 2, h / 2); cr.scale(max(w, .1) / 2, max(h, .1) / 2); cr.arc(0, 0, 1, 0, 2 * math.pi); cr.restore()
    elif f == "arrondi": r = min(w, h) * .14; cr.new_sub_path(); [cr.arc(x, y, r, a, a + math.pi / 2) for x, y, a in ((w - r, r, -math.pi / 2), (w - r, h - r, 0), (r, h - r, math.pi / 2), (r, r, math.pi))]; cr.close_path()
    elif f == "triangle": P([(w / 2, 0), (w, h), (0, h)])
    elif f in ("etoile", "eclat"): n, k = (5, .42) if f == "etoile" else (16, .8); P([(w / 2 + w / 2 * (1 if i % 2 == 0 else k) * math.sin(math.pi * i / n), h / 2 - h / 2 * (1 if i % 2 == 0 else k) * math.cos(math.pi * i / n)) for i in range(2 * n)])
    elif f == "coeur": cr.move_to(w / 2, h * .28); cr.curve_to(w * .42, 0, 0, 0, 0, h * .34); cr.curve_to(0, h * .62, w * .32, h * .78, w / 2, h); cr.curve_to(w * .68, h * .78, w, h * .62, w, h * .34); cr.curve_to(w, 0, w * .58, 0, w / 2, h * .28); cr.close_path()
    elif f == "bulle": chemin(cr, "arrondi", w, h * .8); P([(w * .22, h * .79), (w * .42, h * .79), (w * .2, h)])
    elif f == "fleche": P([(0, h * .32), (w * .62, h * .32), (w * .62, 0), (w, h / 2), (w * .62, h), (w * .62, h * .68), (0, h * .68)])
    elif f == "ligne": cr.move_to(0, h / 2); cr.line_to(w, h / 2)
    else: cr.rectangle(0, 0, w, h)
def mise_en_page(cr, o):
    """le texte d'un objet, prêt à dessiner ; sa hauteur en découle. Toujours mesuré à la même échelle : les lignes se coupent pareil à l'écran, en vignette et sur le papier"""
    l = PangoCairo.create_layout(MESURE); x = l.get_context(); z = cairo.FontOptions(); z.set_hint_metrics(cairo.HINT_METRICS_OFF); z.set_hint_style(cairo.HINT_STYLE_NONE); PangoCairo.context_set_font_options(x, z); PangoCairo.context_set_resolution(x, 96); x.set_round_glyph_positions(False); f = Pango.FontDescription(); f.set_family(o["police"] + ", Lalezar, Noto Sans" if o["police"] in ("Anton", "Bebas Neue", "Alfa Slab One", "Abril Fatface", "Righteous", "Lobster", "Pacifico", "Caveat") else o["police"]); f.set_weight(Pango.Weight.BOLD if o.get("gras") else Pango.Weight.NORMAL); o.get("ital") and f.set_style(Pango.Style.ITALIC); f.set_absolute_size(o["taille"] * Pango.SCALE); l.set_font_description(f); l.set_width(int(o["w"] * Pango.SCALE)); l.set_wrap(Pango.WrapMode.WORD_CHAR); l.set_alignment({"g": Pango.Alignment.LEFT, "c": Pango.Alignment.CENTER, "d": Pango.Alignment.RIGHT, "j": Pango.Alignment.LEFT}[o.get("align", "c")]); o.get("align") == "j" and l.set_justify(True); l.set_spacing(int((o.get("inter", 1.0) - 1) * o["taille"] * 1.2 * Pango.SCALE)); l.set_text(o["texte"].upper() if o.get("maj") else o["texte"], -1); return l
MESURE = cairo.Context(cairo.ImageSurface(cairo.FORMAT_A8, 1, 1))
def hauteur(o): return max(10, mise_en_page(MESURE, o).get_size()[1] / Pango.SCALE)
def ajuste(o, h):
    """la plus grande taille qui tient dans la largeur, sans couper un mot, et dans cette hauteur"""
    a, b = 6, 3000
    for _ in range(16):
        m = (a + b) / 2; o["taille"] = m; l = mise_en_page(MESURE, o); c = l.get_line_count(); l.set_wrap(Pango.WrapMode.WORD); w, k = l.get_size(); bon = k / Pango.SCALE <= h and w / Pango.SCALE <= o["w"] and c == l.get_line_count(); a, b = (m, b) if bon else (a, m)
    o["taille"] = round(a * .99, 1); return o
def _texte(cr, o):
    l = mise_en_page(cr, o); e = o["taille"]
    if o["ombre"]: cr.save(); cr.translate(e * .035, e * .045); cr.move_to(0, 0); cr.set_source_rgba(0, 0, 0, .38); PangoCairo.show_layout(cr, l); cr.restore()
    if o["contour"]: cr.save(); cr.move_to(0, 0); PangoCairo.layout_path(cr, l); cr.set_source_rgb(*couleur(o["contour"])); cr.set_line_width(e * .13); cr.set_line_join(cairo.LINE_JOIN_ROUND); cr.stroke(); cr.restore()
    cr.move_to(0, 0); cr.set_source_rgb(*couleur(o["couleur"])); PangoCairo.show_layout(cr, l)
def _image(cr, o, doc):
    if not o["src"]:          # une place à remplir : visible à l'écran, jamais imprimée
        if doc.montre_vides: chemin(cr, o["forme"], o["w"], o["h"]); cr.set_source_rgba(.45, .5, .68, .28); cr.fill_preserve(); cr.set_source_rgba(.35, .4, .6, .8); m = min(o["w"], o["h"]); cr.set_line_width(m * .012); cr.set_dash([m * .04, m * .03]); cr.stroke(); cr.set_dash([]); u = m * .26; cr.translate(o["w"] / 2 - u / 2, o["h"] / 2 - u * .4); cr.set_line_width(u * .07); cr.set_line_join(cairo.LINE_JOIN_ROUND); cr.rectangle(0, 0, u, u * .8); cr.stroke(); cr.arc(u * .28, u * .25, u * .08, 0, 6.3); cr.stroke(); cr.move_to(u * .06, u * .7); cr.line_to(u * .38, u * .42); cr.line_to(u * .56, u * .6); cr.line_to(u * .74, u * .38); cr.line_to(u * .94, u * .62); cr.stroke()
        return
    s = doc.surface(o["src"]); w, h = o["w"], o["h"]
    if o["ombre"] and o["forme"] == "rect" and s and s.get_content() == cairo.CONTENT_COLOR_ALPHA and doc.images[o["src"]][:4] == b"\x89PNG": pass          # une découpe n'a pas d'ombre carrée
    elif o["ombre"]: [(cr.save(), cr.translate(0, min(w, h) * .012 * k), chemin(cr, o["forme"], w, h), cr.set_source_rgba(0, 0, 0, .1), cr.set_line_width(min(w, h) * .02 * k), cr.set_line_join(cairo.LINE_JOIN_ROUND), cr.stroke_preserve(), cr.fill(), cr.restore()) for k in (1, 2, 3)]
    cr.save(); chemin(cr, o["forme"], w, h)
    if not s: cr.set_source_rgba(.5, .55, .7, .35); cr.fill(); cr.restore(); return
    cr.clip(); k = max(w / s.get_width(), h / s.get_height()); cr.translate((w - s.get_width() * k) * o["dx"], (h - s.get_height() * k) * o["dy"]); cr.scale(k, k); cr.set_source_surface(s, 0, 0); cr.get_source().set_filter(cairo.FILTER_GOOD); cr.paint(); cr.restore()
    if o["bord"]: chemin(cr, o["forme"], w, h); cr.set_source_rgb(*couleur(o["bordc"])); cr.set_line_width(o["bord"]); cr.set_line_join(cairo.LINE_JOIN_MITER); cr.stroke()
def _decor(cr, o):
    w, h, f, C, n = o["w"], o["h"], o["forme"], [couleur(c) for c in o["couleurs"]], o["n"]; R = random.Random(o["graine"]); m = min(w, h); cr.save(); cr.rectangle(0, 0, w, h); f != "fanions" and f != "guirlande" and cr.clip(); cr.new_path()
    if f == "confettis":
        for i in range(n):
            cr.save(); cr.translate(R.uniform(0, w), R.uniform(0, h)); cr.rotate(R.uniform(0, 6.3)); k = R.uniform(.35, 1) * math.sqrt(w * h) * .022; cr.set_source_rgb(*C[i % len(C)]); g = R.randrange(3); (chemin(cr, "rond", k, k), cr.fill()) if g == 0 else (cr.rectangle(0, 0, k * 1.7, k * .6), cr.fill()) if g == 1 else (cr.set_line_width(k * .28), cr.set_line_cap(cairo.LINE_CAP_ROUND), cr.move_to(0, 0), cr.curve_to(k, -k, k, k, k * 2, 0), cr.stroke()); cr.restore()
    elif f == "rayons":
        n = max(4, n); cx, cy, r = w / 2, h / 2, math.hypot(w, h)
        for i in range(2 * n): cr.move_to(cx, cy); cr.line_to(cx + r * math.cos(math.pi * i / n), cy + r * math.sin(math.pi * i / n)); cr.line_to(cx + r * math.cos(math.pi * (i + 1) / n), cy + r * math.sin(math.pi * (i + 1) / n)); cr.close_path(); cr.set_source_rgb(*C[i % len(C)]); cr.fill()
    elif f == "vagues":
        for i, c in enumerate(C):
            y = h * i / len(C); a = h / len(C) * .45; cr.move_to(0, h); cr.line_to(0, y + a); k = 3; p = w / k
            for j in range(k): cr.curve_to(p * (j + .35), y + a * (0 if (i + j) % 2 else 2), p * (j + .65), y + a * (0 if (i + j) % 2 else 2), p * (j + 1), y + a)
            cr.line_to(w, h); cr.close_path(); cr.set_source_rgb(*c); cr.fill()
    elif f in ("fanions", "guirlande"):
        y = lambda x: h * .78 * (1 - (2 * x / w - 1) ** 2) if h else 0; cr.set_source_rgba(.25, .25, .3, .8); cr.set_line_width(m * .03); cr.move_to(0, 0); [cr.line_to(w * i / 40, y(w * i / 40) * .7) for i in range(41)]; cr.stroke(); n = max(3, min(n, 40)); p = w / n
        for i in range(n):
            x = p * (i + .5); b = y(x) * .7; cr.set_source_rgb(*C[i % len(C)])
            if f == "fanions": cr.move_to(x - p * .4, y(x - p * .4) * .7); cr.line_to(x + p * .4, y(x + p * .4) * .7); cr.line_to(x, b + p * 1.05); cr.close_path(); cr.fill()
            else: cr.arc(x, b + p * .24, p * .2, 0, 6.3); cr.fill(); cr.set_source_rgba(1, 1, 1, .35); cr.arc(x, b + p * .24, p * .36, 0, 6.3); cr.fill()
    elif f == "pois":
        p = math.sqrt(w * h / max(1, n)); cr.set_source_rgb(*C[0]); j = 0
        while j * p * .87 < h + p: [(cr.arc((i + (j % 2) / 2) * p, j * p * .87, p * .16, 0, 6.3), cr.set_source_rgb(*C[(i + j) % len(C)]), cr.fill()) for i in range(int(w / p) + 2)]; j += 1
    else:
        n = max(2, n); p = (w + h) / n
        for i in range(n): cr.move_to(i * p, 0); cr.line_to((i + 1) * p, 0); cr.line_to((i + 1) * p - h, h); cr.line_to(i * p - h, h); cr.close_path(); cr.set_source_rgb(*C[i % len(C)]); cr.fill()
    cr.restore()
def _languettes(cr, o):
    """les petits morceaux à détacher, avec un numéro de téléphone"""
    n = max(2, min(20, o["n"])); p = o["w"] / n; h = o["h"]; cr.set_source_rgb(*couleur(o["c"])); cr.rectangle(0, 0, o["w"], h); cr.fill(); t = ajuste({**TEXTE, "texte": o["texte"].replace(" ", "\u00a0"), "police": o["police"], "couleur": o["couleur"], "w": h * .9, "ombre": False}, p * .8); q = hauteur(t)
    for i in range(n): cr.save(); cr.translate(p * i + (p + q) / 2, h * .05); cr.rotate(math.pi / 2); _texte(cr, t); cr.restore()
    cr.set_source_rgba(.35, .35, .4, .8); cr.set_line_width(max(1, p * .012)); cr.set_dash([p * .07, p * .05]); [(cr.move_to(p * i, 0), cr.line_to(p * i, h), cr.stroke()) for i in range(n + 1)]; cr.move_to(0, 0); cr.line_to(o["w"], 0); cr.stroke(); cr.set_dash([])
def dessine_objet(cr, o, doc):
    cr.save(); w, h = o["w"], o["h"]; cr.translate(o["x"] + w / 2, o["y"] + h / 2); cr.rotate(math.radians(o["rot"])); cr.translate(-w / 2, -h / 2); a = o["opac"] < 1; a and cr.push_group(); t = o["t"]
    if t == "texte": _texte(cr, o)
    elif t == "image": _image(cr, o, doc)
    elif t == "decor": _decor(cr, o)
    elif t == "languettes": _languettes(cr, o)
    else:
        chemin(cr, o["forme"], w, h); ligne = o["forme"] == "ligne"
        if not ligne: cr.set_source_rgb(*couleur(o["c"])); cr.fill_preserve() if o["ep"] and o["trait"] else cr.fill()
        if ligne or o["ep"] and o["trait"]: cr.set_source_rgb(*couleur(o["c"] if ligne else o["trait"])); cr.set_line_width(max(1, h if ligne else o["ep"])); cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.set_line_join(cairo.LINE_JOIN_ROUND); cr.stroke()
    if a: cr.pop_group_to_source(); cr.paint_with_alpha(o["opac"])
    cr.restore()
def dessine(cr, doc, sauf=None):
    d = doc.d; f = d["fond"]; W, H = d["w"], d["h"]
    if f["c2"]: a = math.radians(f["sens"]); x, y = math.cos(a) * W / 2, math.sin(a) * H / 2; g = cairo.LinearGradient(W / 2 - x, H / 2 - y, W / 2 + x, H / 2 + y); g.add_color_stop_rgb(0, *couleur(f["c"])); g.add_color_stop_rgb(1, *couleur(f["c2"])); cr.set_source(g)
    else: cr.set_source_rgb(*couleur(f["c"], (1, 1, 1)))
    cr.rectangle(0, 0, W, H); cr.fill(); cr.save(); cr.rectangle(0, 0, W, H); cr.clip(); [dessine_objet(cr, o, doc) for o in d["objets"]]; cr.restore()
# --- sortir
def image(doc, cote=None):
    """une image PIL ; papier : 250 points par pouce ; cote : le plus grand côté voulu"""
    from PIL import Image; d = doc.d; k = cote / max(d["w"], d["h"]) if cote else 250 / 254 if d["u"] == "mm" else 1; w, h = max(1, round(d["w"] * k)), max(1, round(d["h"] * k)); s = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h); cr = cairo.Context(s); cr.scale(w / d["w"], h / d["h"]); dessine(cr, doc); s.flush(); return Image.frombuffer("RGB", (w, h), bytes(s.get_data()), "raw", "BGRX", s.get_stride(), 1)
def pdf(doc, f):
    d = doc.d; k = 72 / 254 if d["u"] == "mm" else .75; s = cairo.PDFSurface(f + ".neuf", d["w"] * k, d["h"] * k); s.set_metadata(cairo.PDF_METADATA_CREATOR, "DjetOS, Le pinceau"); cr = cairo.Context(s); cr.scale(k, k); dessine(cr, doc); s.finish(); os.replace(f + ".neuf", f)
def exporte(doc, f):
    e = f.rsplit(".", 1)[-1].lower()
    if e == "pdf": pdf(doc, f); return
    i = image(doc); g = {"png": "PNG", "jpg": "JPEG", "jpeg": "JPEG", "webp": "WEBP"}[e]; i.save(f + ".neuf", g, **({"quality": 93} if g != "PNG" else {}), **({"dpi": (250, 250)} if doc.d["u"] == "mm" and g != "WEBP" else {})); os.replace(f + ".neuf", f)
# --- toucher
def coins(o):
    a = math.radians(o["rot"]); cx, cy = o["x"] + o["w"] / 2, o["y"] + o["h"] / 2; return [(cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a)) for x, y in ((-o["w"] / 2, -o["h"] / 2), (o["w"] / 2, -o["h"] / 2), (o["w"] / 2, o["h"] / 2), (-o["w"] / 2, o["h"] / 2))]
def dedans(o, x, y, marge=0): a = math.radians(-o["rot"]); X, Y = x - o["x"] - o["w"] / 2, y - o["y"] - o["h"] / 2; X, Y = X * math.cos(a) - Y * math.sin(a), X * math.sin(a) + Y * math.cos(a); return abs(X) <= o["w"] / 2 + marge and abs(Y) <= max(o["h"] / 2, 0) + marge
def sous(doc, x, y, marge=0):
    """l'objet du dessus à cet endroit ; un décor de toute la page ne se prend que s'il n'y a rien d'autre"""
    L = [o for o in reversed(doc.d["objets"]) if dedans(o, x, y, marge)]; g = doc.d["w"] * doc.d["h"] * .8; return next((o for o in L if o["w"] * o["h"] < g), L[0] if L and L[0]["t"] == "image" else None)
