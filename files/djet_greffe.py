"""Le greffier, partie PDF : lire, remplir, écrire, signer, cacher et assembler. L'original n'est jamais changé."""
import copy, io, json, math, os, re, subprocess, tempfile, time
import gi; gi.require_version("Poppler", "0.18"); gi.require_version("Pango", "1.0"); gi.require_version("PangoCairo", "1.0"); gi.require_version("GdkPixbuf", "2.0")
import cairo; from gi.repository import GdkPixbuf, GLib, Pango, PangoCairo, Poppler
H = os.path.expanduser("~"); DOS = H + "/.local/share/djetos/greffier"; A4 = (595.276, 841.89); IMAGES = (".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp", ".heic")
class Erreur(Exception): pass
class Secret(Erreur): pass          # il faut le mot de passe du document
# --- ce qu'on pose sur une page : un objet = un petit dictionnaire, en points, depuis le coin en haut à gauche de la page telle qu'on la voit
ENCRE = (.06, .10, .36); FAMILLE = "Inter, Noto Sans, Noto Naskh Arabic"
def _mise(x, o):
    l = PangoCairo.create_layout(x); l.set_font_description(Pango.FontDescription.from_string(f"{o.get('police', FAMILLE)} {o['taille'] * .75}")); l.set_text(o["texte"], -1); o.get("w") and (l.set_width(int(o["w"] * Pango.SCALE)), l.set_wrap(Pango.WrapMode.WORD_CHAR)); return l
def mesure(o):
    """(largeur, hauteur) de l'objet"""
    if o["genre"] != "texte": return o["w"], o["h"]
    x = cairo.Context(cairo.PDFSurface(None, 10, 10)); PangoCairo.context_set_resolution(PangoCairo.create_context(x), 96); w, h = _mise(x, o).get_pixel_size(); return max(w, 6), max(h, o["taille"])
_IMG = {}
def photo(f, maxi=None):
    """une image dans le bon sens, quel que soit son format"""
    from PIL import Image, ImageOps
    try: i = Image.open(f); i.load(); i = ImageOps.exif_transpose(i)
    except Exception:
        try: q = GdkPixbuf.Pixbuf.new_from_file(f); q = q.apply_embedded_orientation() or q; i = Image.frombytes("RGBA" if q.get_has_alpha() else "RGB", (q.get_width(), q.get_height()), q.get_pixels(), "raw", "RGBA" if q.get_has_alpha() else "RGB", q.get_rowstride())      # HEIC des iPhone, par exemple
        except (GLib.Error, OSError, ValueError): raise Erreur("Je n'arrive pas à lire cette image.")
    maxi and max(i.size) > maxi and i.thumbnail((maxi, maxi)); return i
def surface(i): i = i.convert("RGBA").convert("RGBa"); return cairo.ImageSurface.create_for_data(bytearray(i.tobytes("raw", "BGRa")), cairo.FORMAT_ARGB32, i.width, i.height)
def jpeg(s, i, q=86): b = io.BytesIO(); i.convert("RGB").save(b, "JPEG", quality=q); s.set_mime_data("image/jpeg", b.getvalue()); return s
def image(f):
    """un fichier image devient une surface, gardée en mémoire tant qu'il ne change pas"""
    k = (f, os.path.getmtime(f))
    if k not in _IMG: len(_IMG) > 30 and _IMG.clear(); _IMG[k] = surface(photo(f))
    return _IMG[k]
def trace_traits(x, T, w, h, epais=2.2):
    """des traits de stylet, dans un cadre de 0 à 1, adoucis par des courbes"""
    x.set_line_cap(cairo.LINE_CAP_ROUND); x.set_line_join(cairo.LINE_JOIN_ROUND); x.set_line_width(epais)
    for t in T:
        P = [(a * w, b * h) for a, b in t]
        if len(P) == 1: x.move_to(*P[0]); x.line_to(P[0][0] + .1, P[0][1]); x.stroke(); continue
        x.move_to(*P[0])
        for i in range(1, len(P) - 1): (a, b), (c, d) = P[i], P[i + 1]; m = ((a + c) / 2, (b + d) / 2); x0, y0 = x.get_current_point(); x.curve_to(x0 + (a - x0) * 2 / 3, y0 + (b - y0) * 2 / 3, m[0] + (a - m[0]) * 2 / 3, m[1] + (b - m[1]) * 2 / 3, *m)
        x.line_to(*P[-1]); x.stroke()
def dessine(x, o):
    x.save(); x.translate(o["x"], o["y"]); g = o["genre"]; x.set_source_rgb(*o.get("couleur", ENCRE))
    if g == "texte": PangoCairo.show_layout(x, _mise(x, o))
    elif g in ("coche", "croix", "rond"):
        w, h = o["w"], o["h"]; x.set_line_width(max(1, w * .13)); x.set_line_cap(cairo.LINE_CAP_ROUND); x.set_line_join(cairo.LINE_JOIN_ROUND)
        if g == "coche": x.move_to(w * .14, h * .55); x.line_to(w * .40, h * .82); x.line_to(w * .88, h * .18)
        elif g == "croix": x.move_to(w * .16, h * .16); x.line_to(w * .84, h * .84); x.move_to(w * .84, h * .16); x.line_to(w * .16, h * .84)
        else: x.set_line_width(max(1, min(w, h) * .05)); x.save(); x.translate(w / 2, h / 2); x.scale(w * .47, h * .47); x.arc(0, 0, 1, 0, 6.2832); x.restore()
        x.stroke()
    elif g == "cache": x.set_source_rgb(0, 0, 0); x.rectangle(0, 0, o["w"], o["h"]); x.fill()
    elif g == "signature": signe(x, o["dessin"], o["w"], o["h"])
    x.restore()
def _lettre(x, q, w, h): l = PangoCairo.create_layout(x); l.set_font_description(Pango.FontDescription.from_string("Sans %.2f" % (min(12, h * .62, w * 1.1) * .75))); l.set_text(q, -1); a, b = l.get_pixel_size(); x.set_source_rgb(0, 0, 0); x.move_to((w - a) / 2, (h - b) / 2); PangoCairo.show_layout(x, l)
def _reponse(x, v, w, h, cases=0):
    """une réponse dans sa case, à la plus grande taille lisible qui y tient"""
    if cases:                                      # une lettre par petite case, dans le sens de la langue
        c = w / cases; droite = Pango.find_base_dir(v, -1) == Pango.Direction.RTL
        for i, q in enumerate(v[:cases]): x.save(); x.translate((cases - 1 - i if droite else i) * c, 0); _lettre(x, q, c, h); x.restore()
        return
    l = PangoCairo.create_layout(x); l.set_text(v, -1); l.set_width(int((w - 4) * Pango.SCALE)); l.set_wrap(Pango.WrapMode.WORD_CHAR); T = Pango.AttrList(); T.insert(Pango.attr_insert_hyphens_new(False)); l.set_attributes(T); haut = h > 30 or "\n" in v; t = min(11, h * .62) if not haut else 11
    while True:
        l.set_font_description(Pango.FontDescription.from_string(f"Sans {t * .75:.2f}")); PangoCairo.context_set_resolution(l.get_context(), 96); l.context_changed(); a, b = l.get_pixel_size()
        if t < 4 or b <= h and (haut or l.get_line_count() == 1): break
        t *= .93
    x.set_source_rgb(0, 0, 0); x.move_to(2, 2 if haut else (h - b) / 2); PangoCairo.show_layout(x, l)
def signe(x, d, w, h):
    if d["sorte"] == "traits": trace_traits(x, d["traits"], w, h, max(.9, h * .035))
    elif d["sorte"] == "nom":
        l = PangoCairo.create_layout(x); l.set_font_description(Pango.FontDescription.from_string("Z003, URW Chancery L, Noto Nastaliq Urdu, Italic 40")); l.set_text(d["nom"], -1); a, b = l.get_pixel_size(); k = min(w / a, h / b); x.translate((w - a * k) / 2, (h - b * k) / 2); x.scale(k, k); PangoCairo.show_layout(x, l)
    else: s = image(d["fichier"]); a, b = s.get_width(), s.get_height(); k = min(w / a, h / b); x.translate((w - a * k) / 2, (h - b * k) / 2); x.scale(k, k); x.set_source_surface(s, 0, 0); x.paint()
def forme(d):
    """largeur divisée par hauteur"""
    if d["sorte"] == "traits": return d["forme"]
    if d["sorte"] == "nom":
        x = cairo.Context(cairo.ImageSurface(cairo.FORMAT_A8, 1, 1)); l = PangoCairo.create_layout(x); l.set_font_description(Pango.FontDescription.from_string("Z003, URW Chancery L, Noto Nastaliq Urdu, Italic 40")); l.set_text(d["nom"], -1); a, b = l.get_pixel_size(); return a / max(1, b)
    s = image(d["fichier"]); return s.get_width() / s.get_height()
# --- signatures gardées
def signatures():
    try: return json.load(open(DOS + "/signatures.json"))
    except (OSError, ValueError): return []
def garde_signatures(L):
    os.makedirs(DOS, mode=0o700, exist_ok=True); f = DOS + "/signatures.json"; d = os.open(f + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600); os.write(d, json.dumps(L).encode()); os.close(d); os.replace(f + ".tmp", f)
    vus = {x.get("fichier") for x in L}
    for n in os.listdir(DOS):
        if n.startswith("signature-") and os.path.join(DOS, n) not in vus: os.unlink(os.path.join(DOS, n))
def depuis_traits(T):
    """recadre le dessin au plus près"""
    P = [p for t in T for p in t]
    if len(P) < 3: raise Erreur("Dessine d'abord ta signature.")
    x0, x1, y0, y1 = min(a for a, _ in P), max(a for a, _ in P), min(b for _, b in P), max(b for _, b in P); w, h = max(x1 - x0, 1), max(y1 - y0, 1); m = .04 * max(w, h); w += 2 * m; h += 2 * m
    return {"sorte": "traits", "forme": w / h, "traits": [[((a - x0 + m) / w, (b - y0 + m) / h) for a, b in t] for t in T]}
def depuis_photo(f):
    """une signature photographiée sur du papier : le papier devient transparent, il ne reste que l'encre"""
    from PIL import Image
    i = photo(f, 1400)
    if i.mode in ("RGBA", "LA", "P"): z = Image.new("RGBA", i.size, "white"); i = Image.alpha_composite(z, i.convert("RGBA"))
    g = i.convert("L"); w, h = g.size; A = Image.new("L", g.size, 0); c = 32       # la lumière n'est jamais la même partout : le papier est mesuré par carreaux
    for y in range(0, h, c):
        for x in range(0, w, c):
            k = g.crop((x, y, min(w, x + c), min(h, y + c))); H_ = k.histogram(); n = k.width * k.height * .06; v = 255
            while v > 60 and n > H_[v]: n -= H_[v]; v -= 1
            A.paste(k.point([max(0, min(255, int((1 - q / v - .22) / .28 * 255))) for q in range(256)]), (x, y))
    m = A.point(lambda v: 255 if v > 128 else 0).resize((max(1, w // 2), max(1, h // 2)), Image.BOX).point(lambda v: 255 if v > 120 else 0).getbbox()      # les poussières isolées ne comptent pas
    if not m or m[2] - m[0] < 12 or m[3] - m[1] < 5: raise Erreur("Je ne vois pas de signature sur cette image. Signe au stylo foncé sur une feuille blanche.")
    r = Image.new("RGBA", g.size, tuple(int(v * 255) for v in ENCRE) + (0,)); r.putalpha(A); r = r.crop((max(0, m[0] * 2 - 8), max(0, m[1] * 2 - 8), min(w, m[2] * 2 + 8), min(h, m[3] * 2 + 8)))
    os.makedirs(DOS, mode=0o700, exist_ok=True); f = f"{DOS}/signature-{time.time_ns()}.png"; r.save(f); os.chmod(f, 0o600); return {"sorte": "photo", "fichier": f}
# --- les documents ouverts
def image_en_pdf(f, sortie):
    """une photo ou un scan devient une page A4, tournée dans le bon sens"""
    i = photo(f, 2600); w, h = i.size; W, HH = A4 if h >= w else A4[::-1]; k = min(W / w, HH / h); p = cairo.PDFSurface(sortie, W, HH); x = cairo.Context(p); x.translate((W - w * k) / 2, (HH - h * k) / 2); x.scale(k, k); s = surface(i)
    x.set_source_surface(s if f.lower().endswith(".png") else jpeg(s, i), 0, 0); x.paint(); p.finish(); return sortie
def _entier(v):
    try: return int(v)
    except (TypeError, ValueError): return 0
def _nom(a):
    """le nom complet d'une case, et l'objet qui porte sa réponse"""
    N = []; champ = None
    for _ in range(40):                            # des fichiers tournent en rond
        if a is None: break
        if a.get("/T") is not None: N.insert(0, str(a.T)); champ = champ or a
        a = a.get("/Parent")
    return ".".join(N), champ
def _prepare(k):
    """des formulaires demandent au lecteur de tout redessiner, ou écrivent dans une police qui ignore les accents : on travaille alors sur une copie arrangée"""
    import pikepdf; A = k.Root.get("/AcroForm"); change = False
    if A is None: return False
    if A.get("/NeedAppearances", False):             # sans cette consigne ni les vieux dessins, poppler refera les siens
        del A.NeedAppearances; change = True
        for p in k.pages:
            for a in _notes(p.obj):
                if a.get("/Subtype") == "/Widget" and _herite(a, "/FT", None) in ("/Tx", "/Ch") and a.get("/AP") is not None: del a.AP
    try: F = A.DR.Font; F.keys()
    except Exception:
        if A.get("/DR") is None: A.DR = pikepdf.Dictionary()
        A.DR.Font = F = pikepdf.Dictionary()
    for p in k.pages:
        for a in _notes(p.obj):                     # une case écrite dans une police que le fichier ne donne pas
            if a.get("/Subtype") != "/Widget" or _herite(a, "/FT", None) not in ("/Tx", "/Ch"): continue
            m = re.search(r"(/[^\s/]+)\s+[-\d.]+\s+Tf", str(_herite(a, "/DA", None) or A.get("/DA") or ""))
            if m and m[1] not in F: F[m[1]] = pikepdf.Dictionary(Type=pikepdf.Name.Font, Subtype=pikepdf.Name.Type1, BaseFont=pikepdf.Name.Helvetica, Encoding=pikepdf.Name.WinAnsiEncoding); change = True
    P = [F[n] for n in F.keys()]
    for f in P:
        try:
            if f.get("/Encoding") is None and f.get("/FontDescriptor") is None and f.get("/Subtype") in ("/Type1", "/TrueType") and not re.search("Symbol|Dingbats", str(f.get("/BaseFont"))): f.Encoding = pikepdf.Name.WinAnsiEncoding; change = True
        except Exception: continue
    return change
class Source:
    """un fichier ouvert, et les réponses données à ses cases"""
    def __init__(s, f, mdp=None):
        s.f = f; s.mdp = mdp; s.tmp = None; s.chemin = f; s.arabes = {}; s.peignes = {}; s.noms = set()
        if f.lower().endswith(IMAGES): s.tmp = tempfile.NamedTemporaryFile(suffix=".pdf"); s.chemin = image_en_pdf(f, s.tmp.name)
        import pikepdf
        try: s.p = Poppler.Document.new_from_file(GLib.filename_to_uri(os.path.abspath(s.chemin), None), mdp)
        except GLib.Error as e:
            if e.matches(Poppler.error_quark(), Poppler.Error.ENCRYPTED): raise Secret("Ce document demande un mot de passe." if not mdp else "Ce n'est pas le bon mot de passe.")
            raise Erreur("Ce fichier n'est pas un PDF lisible.")
        try:
            with pikepdf.open(s.chemin, password=mdp or "") as k:
                s.libre = not k.is_encrypted or k.owner_password_matched or (k.allow.modify_other and k.allow.modify_annotation and k.allow.modify_assembly); s.remplissable = s.libre or k.allow.modify_form; s.signe = _signe(k); s.adobe = bool(k.Root.get("/NeedsRendering", False)); s.sens = [int(_herite(p.obj, "/Rotate", 0)) % 360 for p in k.pages]
                s.peignes = {_nom(a)[0]: _entier(_herite(a, "/MaxLen", 0)) for p in k.pages for a in _notes(p.obj) if a.get("/Subtype") == "/Widget" and _entier(_herite(a, "/Ff", 0)) >> 24 & 1}        # une lettre par petite case
                s.noms = {_nom(a)[0] for p in k.pages for a in _notes(p.obj) if a.get("/Subtype") == "/Widget"}
                if _prepare(k): s.tmp = s.tmp or tempfile.NamedTemporaryFile(suffix=".pdf"); s.chemin = s.tmp.name; k.save(s.chemin, encryption=k.is_encrypted); s.p = Poppler.Document.new_from_file(GLib.filename_to_uri(s.chemin, None), mdp)
        except pikepdf.PasswordError: raise Secret("Ce document demande un mot de passe.")
        except pikepdf.PdfError: raise Erreur("Ce fichier est abîmé.")
        if any(s.p.get_page(i) is None for i in range(s.p.get_n_pages())) or not s.p.get_n_pages(): raise Erreur("Ce fichier est abîmé.")
        s.n = s.p.get_n_pages()
    def champs(s, i):
        """les cases à remplir de la page i, dans l'ordre de lecture : genre, cadre vu, valeur"""
        p = s.p.get_page(i); W, HH = p.get_size(); a = s.sens[i]; R = []
        if a % 180: W, HH = HH, W                    # poppler donne les cadres dans la page non tournée
        for m in p.get_form_field_mapping():
            c, z = m.field, m.area; q = _tourne((z.x1, HH - z.y2, z.x2 - z.x1, z.y2 - z.y1), W, HH, a); t = c.get_field_type(); d = {"id": c.get_id(), "x": q[0], "y": q[1], "w": q[2], "h": q[3], "bloque": c.is_read_only(), "nom": c.get_alternate_ui_name() or c.get_partial_name() or ""}
            if t == Poppler.FormFieldType.TEXT: d |= {"genre": "texte", "cle": c.get_name(), "valeur": s.arabes.get(c.get_name()) or c.text_get_text() or "", "lignes": c.text_get_text_type() == Poppler.FormTextType.MULTILINE, "max": c.text_get_max_len(), "secret": c.text_is_password()}
            elif t == Poppler.FormFieldType.BUTTON:
                if c.button_get_button_type() == Poppler.FormButtonType.PUSH: continue
                d |= {"genre": "case", "valeur": c.button_get_state(), "choix": c.button_get_button_type() == Poppler.FormButtonType.RADIO}
            elif t == Poppler.FormFieldType.CHOICE: L = [c.choice_get_item(k) for k in range(c.choice_get_n_items())]; d |= {"genre": "liste", "valeur": next((L[k] for k in range(len(L)) if c.choice_is_item_selected(k)), c.choice_get_text() if c.choice_is_editable() else "") or "", "choix": L, "libre": c.choice_is_editable()}
            elif t == Poppler.FormFieldType.SIGNATURE: d |= {"genre": "signature", "valeur": ""}
            else: continue
            R.append(d)
        return sorted(R, key=lambda d: (round(d["y"] / 8), d["x"]))
    def repond(s, i, v):
        c = s.p.get_form_field(i)
        if c is None or c.is_read_only(): return
        t = c.get_field_type()
        if t == Poppler.FormFieldType.TEXT: s._texte(c, v)
        elif t == Poppler.FormFieldType.BUTTON: c.button_set_state(bool(v))
        elif t == Poppler.FormFieldType.CHOICE:
            L = [c.choice_get_item(k) for k in range(c.choice_get_n_items())]
            if not v: c.choice_unselect_all()
            elif v in L: c.choice_unselect_all(); c.choice_select_item(L.index(v))
            elif c.choice_is_editable(): c.choice_set_text(v)
    def _texte(s, c, v):
        """poppler écrit l'arabe et l'hébreu à l'envers, et perd des lettres hors du français dans certaines polices : ces réponses-là, on les dessine nous-mêmes"""
        n = c.get_name()
        if n in s.noms and (re.search("[\u0590-\u08ff\ufb1d-\ufefc]", v) or v.encode("cp1252", "replace").decode("cp1252") != v): s.arabes[n] = v; c.text_set_text("")
        else: s.arabes.pop(n, None); c.text_set_text(v)
    def peint(s, x, i):
        s.p.get_page(i).render(x)
        for d in s.champs(i) if s.arabes else ():
            if d["genre"] == "texte" and d["cle"] in s.arabes: x.save(); x.translate(d["x"], d["y"]); _reponse(x, d["valeur"], d["w"], d["h"], s.peignes.get(d["cle"], 0)); x.restore()
    def arabise(s, k):
        """dans le fichier enregistré : la vraie valeur de la case, et son dessin"""
        import pikepdf
        for p, sens in zip(k.pages, s.sens) if s.arabes else ():
            for a in _notes(p.obj):
                if a.get("/Subtype") != "/Widget" or _herite(a, "/FT", None) != "/Tx": continue
                n, champ = _nom(a); v = s.arabes.get(n)
                if v is None: continue
                r = [float(q) for q in a.Rect]; w, h = abs(r[2] - r[0]), abs(r[3] - r[1]); b = io.BytesIO(); c = cairo.PDFSurface(b, w, h); x = cairo.Context(c); W, HH = (h, w) if sens % 180 else (w, h)
                if sens: x.translate(w / 2, h / 2); x.rotate(-math.radians(sens)); x.translate(-W / 2, -HH / 2)
                _reponse(x, v, W, HH, s.peignes.get(n, 0)); c.finish(); b.seek(0)
                with pikepdf.open(b) as q: a.AP = pikepdf.Dictionary(N=k.copy_foreign(q.pages[0].as_form_xobject()))
                champ.V = pikepdf.String(v)
    redessine = False
    def montre_tout(s):
        """certains formulaires laissent au lecteur le soin de dessiner les réponses : avant de figer, on les dessine"""
        import pikepdf
        with pikepdf.open(s.chemin, password=s.mdp or "") as k: manque = any(a.get("/Subtype") == "/Widget" and a.get("/AP") is None for p in k.pages for a in _notes(p.obj))
        if not manque: return
        for i in range(s.n):
            for m in s.p.get_page(i).get_form_field_mapping():
                c = m.field; t = c.get_field_type()
                if t == Poppler.FormFieldType.TEXT and c.text_get_text(): s._texte(c, c.text_get_text()); s.redessine = True
                elif t == Poppler.FormFieldType.CHOICE:
                    J = [j for j in range(c.choice_get_n_items()) if c.choice_is_item_selected(j)]; J and c.choice_unselect_all()
                    for j in J: c.choice_select_item(j); s.redessine = True
    def etat(s): return {d["id"]: d["valeur"] for i in range(s.n) for d in s.champs(i) if d["genre"] != "signature"}
class Dossier:
    """la pile de pages qu'on prépare. Chaque geste garde l'état d'avant, pour pouvoir revenir"""
    def __init__(s): s.sources = []; s.pages = []; s.avant = []; s.apres = []; s.reponses = {}
    def ajoute(s, f, mdp=None, ou=None):
        src = Source(f, mdp)
        if s.sources and not src.libre: raise Erreur("L'auteur de ce PDF interdit de le modifier.")
        s.pages and s.note(); k = len(s.sources); s.sources.append(src); s.reponses[k] = {}; L = [{"src": k, "i": i, "tour": 0, "objets": []} for i in range(src.n)]; ou = len(s.pages) if ou is None else ou; s.pages[ou:ou] = L; return ou
    # --- revenir en arrière
    def _photo(s): return copy.deepcopy((s.pages, s.reponses))
    def note(s): s.avant.append(s._photo()); s.apres = []; del s.avant[:-200]
    def _remet(s, e):
        s.pages, r = e
        for k in s.reponses:
            for c in set(s.reponses[k]) | set(r.get(k, {})):
                v = r.get(k, {}).get(c, s.origine(k).get(c)); v is not None and s.sources[k].repond(c, v)
        s.reponses = {k: r.get(k, {}) for k in s.reponses}
    def annule(s):
        if s.avant: s.apres.append(s._photo()); s._remet(s.avant.pop()); return True
    def refait(s):
        if s.apres: s.avant.append(s._photo()); s._remet(s.apres.pop()); return True
    def origine(s, k):
        if not hasattr(s.sources[k], "debut"): s.sources[k].debut = s.sources[k].etat()
        return s.sources[k].debut
    # --- gestes
    def taille(s, n): p = s.pages[n]; w, h = s.sources[p["src"]].p.get_page(p["i"]).get_size(); return (h, w) if p["tour"] % 180 else (w, h)
    def repond(s, n, c, v): k = s.pages[n]["src"]; s.origine(k); s.note(); s.sources[k].repond(c, v); s.reponses[k][c] = v
    def champs(s, n):
        p = s.pages[n]; w, h = s.sources[p["src"]].p.get_page(p["i"]).get_size()
        return [c | dict(zip("xywh", _tourne((c["x"], c["y"], c["w"], c["h"]), w, h, p["tour"]))) for c in s.sources[p["src"]].champs(p["i"])]
    def pose(s, n, o): s.note(); s.pages[n]["objets"].append(o); return o
    def enleve(s, n, o): s.note(); s.pages[n]["objets"] = [x for x in s.pages[n]["objets"] if x != o]
    def partout(s, n, o):
        """le paraphe d'un bail : le même objet au même endroit sur toutes les autres pages"""
        s.note(); W, HH = s.taille(n)
        for i, p in enumerate(s.pages):
            if i != n: w, h = s.taille(i); p["objets"].append(copy.deepcopy(o) | {"x": max(0, min(o["x"] * w / W, w - o.get("w", 20))), "y": max(0, min(o["y"] * h / HH, h - o.get("h", 12)))})
    def tourne(s, N, a=90):
        s.note()
        for n in N:
            w, h = s.taille(n); p = s.pages[n]; p["tour"] = (p["tour"] + a) % 360
            for o in p["objets"]: a0, b0 = mesure(o); q = _tourne((o["x"], o["y"], a0, b0), w, h, a % 360); cx, cy = q[0] + q[2] / 2, q[1] + q[3] / 2; o["x"], o["y"] = cx - a0 / 2, cy - b0 / 2
    def supprime(s, N):
        if len(N) >= len(s.pages): raise Erreur("Il faut garder au moins une page.")
        s.note(); s.pages = [p for i, p in enumerate(s.pages) if i not in set(N)]
    def deplace(s, n, ou): s.note(); p = s.pages.pop(n); s.pages.insert(ou, p)
    change = property(lambda s: bool(s.avant))
    # --- montrer
    def peint(s, x, n, objets=True):
        """dessine la page n dans un contexte à l'échelle 1 point = 1 unité"""
        p = s.pages[n]; g = s.sources[p["src"]]; w, h = g.p.get_page(p["i"]).get_size(); x.save(); W, HH = s.taille(n); x.set_source_rgb(1, 1, 1); x.rectangle(0, 0, W, HH); x.fill_preserve(); x.clip(); x.translate(W / 2, HH / 2); x.rotate(math.radians(p["tour"])); x.translate(-w / 2, -h / 2); g.peint(x, p["i"]); x.restore()
        for o in p["objets"] if objets else (): dessine(x, o)
    # --- enregistrer
    def ecrit(s, sortie, pages=None, fige=False, mdp="", leger=False, titre=None):
        """un nouveau PDF. Une page où quelque chose est caché devient une image : rien ne reste dessous"""
        import pikepdf
        from pikepdf import Array, Dictionary, Name, Pdf, Stream
        P = [s.pages[n] for n in (range(len(s.pages)) if pages is None else pages)]; cache = any(o["genre"] == "cache" for p in P for o in p["objets"]); interdit = [s.sources[k] for k in {p["src"] for p in P} if not s.sources[k].libre]
        if interdit and not (interdit[0].remplissable and len(P) == interdit[0].n and [p["i"] for p in P] == list(range(len(P))) and not any(p["objets"] or p["tour"] for p in P)): raise Erreur("L'auteur de ce PDF interdit de le modifier.")
        with tempfile.TemporaryDirectory(prefix="greffier-") as d:
            O = {}; neuf0 = cache or len({p["src"] for p in P}) > 1 or len({p["i"] for p in P}) < len(P)
            for k in dict.fromkeys(p["src"] for p in P):
                src = s.sources[k]; f = src.chemin
                if fige or neuf0: src.montre_tout()
                if s.reponses[k] or src.redessine: f = f"{d}/rempli{k}.pdf"; src.p.save(GLib.filename_to_uri(f, None))
                O[k] = pikepdf.open(f, password=src.mdp or ""); src.arabise(O[k])
            base = O[P[0]["src"]]; seul = len(O) == 1; neuf = cache or not seul or len({p["i"] for p in P}) < len(P)
            if interdit and not neuf and src.arabes: base.save(sortie + ".tmp", encryption=True); base.close(); os.replace(sortie + ".tmp", sortie); return sortie
            if interdit and not neuf: base.close(); open(sortie + ".tmp", "wb").write(open(f, "rb").read()); os.replace(sortie + ".tmp", sortie); return sortie
            if fige or neuf:
                for q in list(O.values()):
                    if "/AcroForm" in q.Root:
                        if "/NeedAppearances" in q.Root.AcroForm: del q.Root.AcroForm.NeedAppearances
                    A = [[a for a in _notes(g.obj) if a.get("/Subtype") != Name.Widget] for g in q.pages]        # les liens et les remarques restent ce qu'ils sont
                    for g in q.pages:
                        if g.obj.get("/Annots") is not None: g.obj.Annots = Array([a for a in _notes(g.obj) if a.get("/Subtype") == Name.Widget])
                    q.flatten_annotations("all")
                    for g, a in zip(q.pages, A):
                        if a: g.obj.Annots = Array(a)
                        elif g.obj.get("/Annots") is not None: del g.obj.Annots
            for q in O.values():
                if "/AcroForm" in q.Root and "/XFA" in q.Root.AcroForm: del q.Root.AcroForm.XFA        # une seconde copie du formulaire, qu'Adobe préférerait à nos réponses
            if neuf: r = Pdf.new(); r.docinfo["/Producer"] = "DjetOS"
            else: r = base; vieux = [base.pages[p["i"]] for p in P]
            for j, p in enumerate(P):
                g = O[p["src"]].pages[p["i"]] if neuf else vieux[j]
                if any(o["genre"] == "cache" for o in p["objets"]): q = O[f"image{j}"] = s._page_image(s.pages.index(p) if pages is None else pages[j], d); r.pages.append(q.pages[0]); continue
                if neuf: r.pages.append(g); g = r.pages[-1]; (g.obj.get("/Annots") is not None) and _annots(g.obj, Name)
                p["objets"] and s._surcharge(r, g, p, d)
                if p["tour"]: g.obj.Rotate = (int(g.obj.get("/Rotate", _herite(g.obj, "/Rotate", 0))) + p["tour"]) % 360
            if not neuf:
                G = {q.objgen for q in vieux}
                if fige and "/AcroForm" in r.Root: del r.Root.AcroForm
                if [q.objgen for q in r.pages] != [q.objgen for q in vieux]:
                    for i in reversed(range(len(r.pages))):
                        if r.pages[i].objgen not in G: del r.pages[i]
                    if [q.objgen for q in r.pages] != [q.objgen for q in vieux]:
                        for i in range(len(vieux)): r.pages.insert(i, vieux[i])
                        del r.pages[len(vieux):]
            titre and r.docinfo.__setitem__(Name.Title, titre); tmp = sortie + ".tmp"
            try:
                r.save(f"{d}/f.pdf", object_stream_mode=pikepdf.ObjectStreamMode.generate); f = f"{d}/f.pdf"
                if leger:
                    q = f"{d}/g.pdf"; c = subprocess.run(["gs", "-q", "-dNOPAUSE", "-dBATCH", "-dSAFER", "-sDEVICE=pdfwrite", "-dCompatibilityLevel=1.6", "-dPDFSETTINGS=/ebook", "-dColorImageResolution=130", "-dGrayImageResolution=130", "-dMonoImageResolution=300", f"-sOutputFile={q}", f], capture_output=True)
                    if c.returncode == 0 and os.path.getsize(q) < os.path.getsize(f): f = q
                with pikepdf.open(f) as z: z.save(tmp, encryption=pikepdf.Encryption(owner=mdp, user=mdp, R=6) if mdp else False)
                os.replace(tmp, sortie)
            except pikepdf.PdfError as e: raise Erreur("Ce fichier est abîmé.") from e
            except OSError as e: raise Erreur("Impossible d'enregistrer ici : le disque est plein ou protégé.") from e
            finally:
                os.path.exists(tmp) and os.unlink(tmp); [q.close() for q in O.values()]
        return sortie
    def _surcharge(s, r, g, p, d):
        """les objets sont dessinés dans un PDF à la taille de la page vue, puis posés dessus, quel que soit le sens de la page d'origine"""
        import pikepdf
        k = s.pages.index(p); W, HH = s.taille(k); b = io.BytesIO(); c = cairo.PDFSurface(b, W, HH); x = cairo.Context(c); [dessine(x, o) for o in p["objets"]]; c.finish(); b.seek(0)
        with pikepdf.open(b) as q: f = r.copy_foreign(q.pages[0].as_form_xobject())
        B = [float(v) for v in (g.cropbox if g.obj.get("/CropBox") is not None or _herite(g.obj, "/CropBox", None) is not None else g.mediabox)]; M = [float(v) for v in g.mediabox]; B = [max(min(B[0], B[2]), min(M[0], M[2])), max(min(B[1], B[3]), min(M[1], M[3])), min(max(B[0], B[2]), max(M[0], M[2])), min(max(B[1], B[3]), max(M[1], M[3]))]
        a = (int(_herite(g.obj, "/Rotate", 0)) + p["tour"]) % 360; w, h = B[2] - B[0], B[3] - B[1]; e = {0: (1, 0, 0, 1, B[0], B[1]), 90: (0, 1, -1, 0, B[2], B[1]), 180: (-1, 0, 0, -1, B[2], B[3]), 270: (0, -1, 1, 0, B[0], B[3])}[a]
        n = g.add_resource(f, pikepdf.Name.XObject); g.contents_add(b"q\n", prepend=True); g.contents_add(("\nQ q %s cm %s Do Q\n" % (" ".join(f"{v:.4f}" for v in e), n)).encode())
    def _page_image(s, n, d, ppp=200):
        import pikepdf; from PIL import Image
        W, HH = s.taille(n); k = ppp / 72; m = cairo.ImageSurface(cairo.FORMAT_RGB24, math.ceil(W * k), math.ceil(HH * k)); x = cairo.Context(m); x.scale(k, k); s.peint(x, n); m.flush(); jpeg(m, Image.frombuffer("RGB", (m.get_width(), m.get_height()), bytes(m.get_data()), "raw", "BGRX", m.get_stride(), 1), 88); b = io.BytesIO(); c = cairo.PDFSurface(b, W, HH); y = cairo.Context(c); y.scale(1 / k, 1 / k); y.set_source_surface(m, 0, 0); y.paint(); c.finish(); b.seek(0); return pikepdf.open(b)
def _signe(k):
    """une vraie signature électronique est-elle déjà dedans ? la moindre modification l'annulerait"""
    F = list(k.Root.get("/AcroForm", {}).get("/Fields", [])); n = 0
    while F and n < 5000:
        c = F.pop(); n += 1
        if c.get("/FT") == "/Sig" and c.get("/V") is not None: return True
        F.extend(x for x in c.get("/Kids", []) if x.get("/T") is not None)
    return False
def _notes(o):
    """les annotations d'une page ; certains fichiers en listent qui n'existent pas"""
    try: return [a for a in o.get("/Annots", None) or [] if a is not None and hasattr(a, "get") and a.get("/Subtype") is not None]
    except (TypeError, ValueError, AttributeError): return []
def _herite(o, k, d):
    for _ in range(40):
        if o is None: break
        if o.get(k) is not None: return o.get(k)
        o = o.get("/Parent")
    return d
def _annots(o, Name):
    """dans une nouvelle pile, on ne garde que les liens vers le web"""
    import pikepdf
    L = [a for a in _notes(o) if a.get("/Subtype") == Name.Link and a.get("/A") is not None and a.A.get("/S") == Name.URI]
    if L: o.Annots = pikepdf.Array(L)
    else: del o.Annots
def _tourne(r, w, h, a):
    """le même cadre, dans la page tournée de a degrés vers la droite"""
    x, y, l, t = r; return {0: (x, y, l, t), 90: (h - y - t, x, t, l), 180: (w - x - l, h - y - t, l, t), 270: (y, w - x - l, t, l)}[a % 360]
def nom_libre(f, suite):
    """« bail.pdf » → « bail - signé.pdf », sans jamais écraser"""
    a = os.path.splitext(f)[0]; a = a[:-len(suite) - 3] if a.endswith(" - " + suite) else a; n = f"{a} - {suite}.pdf"; i = 2
    while os.path.exists(n): n = f"{a} - {suite} {i}.pdf"; i += 1
    return n
