"""Le greffier, partie lettres et CV : des mots d'un côté, une belle page de l'autre. Tout est dessiné par le même code à l'écran et dans le PDF."""
import datetime as D, json, os, re, zipfile
from xml.sax.saxutils import escape
import djet_greffe as G, cairo
from djet_greffe import A4, Erreur, Pango, PangoCairo
from djet_langue import CODE, date_dite, tr
DOS = G.DOS; W, HH = A4; RTL = CODE == "ar"; GRIS = (.36, .39, .47); NOIR = (.10, .11, .16)
def lit(n, d):
    try: r = json.load(open(f"{DOS}/{n}.json")); return r if isinstance(r, type(d)) else d
    except (OSError, ValueError): return d
def garde(n, d):
    os.makedirs(DOS, mode=0o700, exist_ok=True); f = f"{DOS}/{n}.json"; x = os.open(f + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600); os.write(x, json.dumps(d, ensure_ascii=False).encode()); os.close(x); os.replace(f + ".tmp", f)
MOI = {"nom": "", "adresse": "", "ville": "", "tel": "", "mail": ""}
def moi(**k):
    m = MOI | lit("moi", {})
    if k: m |= k; garde("moi", m)
    return m
def modeles():
    f = "/usr/share/djetos/greffier.json"; ici = os.path.join(os.path.dirname(os.path.abspath(__file__)), "greffier.json"); T = json.load(open(ici if os.path.exists(ici) else f)); return T.get(CODE) or T["en"]
def trous(t): return re.findall(r"\[[^\]\n]{2,60}\]", t)
class Plume:
    """écrit des blocs de texte l'un sous l'autre, et tourne la page quand elle est pleine"""
    def __init__(s, x, haut=56, bas=56, page=None, echelle=1.0, neuve=None): s.x, s.haut, s.bas, s.k, s.y, s.n, s.page, s.neuve = x, haut, bas, echelle, haut, 0, page, neuve
    def _met(s, t, taille, w, gras, police, couleur, cote, inter, balise):
        l = PangoCairo.create_layout(s.x); l.set_font_description(Pango.FontDescription.from_string(f"{police}{' Bold' if gras else ''} {taille * s.k * .75}")); l.set_width(int(w * Pango.SCALE)); l.set_wrap(Pango.WrapMode.WORD_CHAR); l.set_auto_dir(True); l.set_spacing(int(taille * s.k * inter * Pango.SCALE))
        l.set_markup(t, -1) if balise else l.set_text(t, -1); 
        a_droite = (cote == 0) == RTL; arabe = Pango.find_base_dir(re.sub(r"<[^>]*>", "", t) if balise else t, -1) == Pango.Direction.RTL        # pour un texte arabe, « LEFT » veut dire à droite
        l.set_alignment(Pango.Alignment.LEFT if a_droite == arabe else Pango.Alignment.RIGHT); return l
    def visible(s): return s.page is None or s.n == s.page
    def hauteur(s, t, taille=11, w=400, **k): return s._met(t, taille, w, k.get("gras"), k.get("police", G.FAMILLE), None, 0, k.get("inter", .32), k.get("balise")).get_pixel_size()[1]
    def saute(s): s.n += 1; s.y = s.haut; s.neuve and s.neuve(s)
    def place(s, h):
        if s.y + h > HH - s.bas and s.y > s.haut: s.saute()
    def ecrit(s, t, x, w, taille=11, gras=False, police=G.FAMILLE, couleur=NOIR, cote=0, inter=.32, apres=6, balise=False, avance=True, ensemble=0):
        """cote : 0 au début de la ligne, 1 à la fin ; ensemble : hauteur de ce qui doit rester collé dessous"""
        if not t: return 0
        if RTL and "\n" in t:             # une adresse mail au milieu d'un texte arabe doit rester à droite elle aussi
            for v in t.split("\n"): s.ecrit(v or " ", x, w, taille, gras, police, couleur, cote, inter, taille * inter, balise, avance)
            s.y += apres * s.k; return s.y
        l = s._met(t, taille, w, gras, police, couleur, cote, inter, balise); y0 = s.y; ensemble and s.place(l.get_pixel_size()[1] + ensemble)
        n = l.get_line_count(); base = None
        for i in range(n):
            g = l.get_line_readonly(i); it = l.get_iter()
            for _ in range(i): it.next_line()
            r = it.get_line_extents()[1]; h = r.height / Pango.SCALE; px = r.x / Pango.SCALE; bl = it.get_baseline() / Pango.SCALE - r.y / Pango.SCALE
            if avance: s.place(h)
            if s.visible(): s.x.save(); s.x.set_source_rgb(*couleur); s.x.move_to(x + px, s.y + bl); PangoCairo.show_layout_line(s.x, g); s.x.restore()
            s.y += h + (l.get_spacing() / Pango.SCALE if i < n - 1 else 0)
        if not avance: s.y = y0
        else: s.y += apres * s.k
        return s.y
# --- lettres
def lettre_vide(m=None):
    e = moi(); m = m or {"objet": "", "corps": ""}; return {"moi": {k: e[k] for k in MOI}, "dest": "", "lieu": re.sub(r"^\s*[\d-]{4,}\s*", "", e["ville"]).strip(), "date": D.date.today().isoformat(), "objet": m.get("objet", ""), "corps": m.get("corps", ""), "signature": None}
def ligne_date(l):
    d = date_dite(D.date.fromisoformat(l["date"]), jour=False, annee=True); v = l["lieu"]
    return d if not v else {"fr": f"À {v}, le {d}", "es": f"En {v}, a {d}", "ar": f"{v}، {d}", "it": f"{v}, {d}", "pt": f"{v}, {d}", "tr": f"{v}, {d}"}.get(CODE, f"{v}, {d}")
def peint_lettre(x, l, page=None):
    """renvoie le nombre de pages"""
    p = Plume(x, 58, 60, page); m = l["moi"]; g, w = 62, W - 124; inverse = CODE in ("en", "de", "nl"); moitie = 235; droite = W - 62 - moitie; ici, la = (droite, g) if inverse != RTL else (g, droite)
    a = "\n".join(v for v in (m["adresse"], m["ville"], m["tel"], m["mail"]) if v); p.ecrit(m["nom"], ici, moitie, 11.5, True, apres=1); p.ecrit(a, ici, moitie, 10.5, couleur=GRIS, apres=0); bas = p.y
    p.y = max(bas + 14, 150) if not inverse else 150; p.ecrit(l["dest"], la, moitie, 11, apres=0); bas = max(bas, p.y); p.y = bas + 26; p.ecrit(ligne_date(l), droite if not RTL else g, moitie, 10.5, cote=1, apres=20)
    if l["objet"]: o = escape(tr("Objet :")); p.ecrit(f"<b>{o}</b> {escape(l['objet'])}", g, w, 11, balise=True, apres=18)
    for t in l["corps"].strip().split("\n"): p.ecrit(t, g, w, 11, inter=.42, apres=9) if t.strip() else setattr(p, "y", p.y + 5)
    s = l.get("signature"); h = 58 if s else 40; p.place(h + 30); p.y += 14; sx = droite if not RTL else g; f = G.forme(s) if s else 1; q = min(170, h * f)
    p.ecrit(m["nom"], sx, moitie, 11, apres=4)
    if s and p.visible(): x.save(); x.set_source_rgb(*G.ENCRE); x.translate(sx, p.y); G.signe(x, s, q, q / f); x.restore()
    return p.n + 1
# --- CV
COULEURS = {"nuit": (.13, .19, .42), "mer": (.02, .42, .55), "foret": (.07, .40, .30), "brique": (.62, .23, .17), "prune": (.40, .17, .44), "encre": (.16, .17, .20)}
def cv_vide(): e = moi(); return {"nom": e["nom"], "titre": "", "mail": e["mail"], "tel": e["tel"], "ville": e["ville"], "plus": "", "photo": "", "profil": "", "experiences": [], "formations": [], "competences": "", "langues": "", "interets": "", "style": "sobre", "couleur": "nuit"}
def _rond(x, f, cx, cy, r):
    try: s = G.image(f)
    except (OSError, Erreur): return
    a, b = s.get_width(), s.get_height(); k = 2 * r / min(a, b); x.save(); x.new_path(); x.arc(cx, cy, r, 0, 6.2832); x.clip(); x.translate(cx - a * k / 2, cy - min(b * k / 2, r * 1.12 if b > a else r)); x.scale(k, k); x.set_source_surface(s, 0, 0); x.paint(); x.restore()
def _lignes(t): return [v.strip(" •-\t") for v in t.split("\n") if v.strip(" •-\t")]
def _blocs(p, c, x, w, couleur, titre):
    """les deux grandes parties, communes à tous les styles"""
    for t, L in ((tr("Expérience"), c["experiences"]), (tr("Formation"), c["formations"])):
        L = [e for e in L if e.get("quoi") or e.get("ou")]
        for i, e in enumerate(L):
            ld = 118 * p.k; d = e.get("dates", ""); tete = p.hauteur(e.get("quoi") or e["ou"], 11.5, w - ld, gras=True) + 30 * p.k
            i or titre(t, tete); p.place(tete); xt, xd = (x, x + w - ld) if not RTL else (x + ld, x); y = p.y; d and p.ecrit(d, xd, ld, 9.5, couleur=GRIS, cote=1, avance=False); p.y = y
            p.ecrit(e.get("quoi") or e["ou"], xt, w - ld, 11.5, True, apres=1); e.get("quoi") and p.ecrit(e.get("ou", ""), x, w, 10.5, couleur=couleur, apres=3)
            for v in _lignes(e.get("detail", "")): _puce(p, v, x, w, couleur)
            p.y += 7 * p.k
def _puce(p, t, x, w, couleur, taille=10.5, clair=None):
    h = p.hauteur(t, taille, w - 12); p.place(min(h, 30)); y = p.y; n = p.n
    if p.visible(): p.x.save(); p.x.set_source_rgb(*(clair or couleur)); p.x.new_path(); p.x.arc((x + 3) if not RTL else x + w - 3, y + taille * .68 * p.k, 1.6, 0, 6.2832); p.x.fill(); p.x.restore()
    p.ecrit(t, x + (12 if not RTL else 0), w - 12, taille, couleur=clair or NOIR, apres=2.5)
def _contact(c): return [v for v in (c["ville"], c["tel"], c["mail"], *_lignes(c["plus"])) if v]
def _sobre(x, c, k, page):
    C = COULEURS.get(c["couleur"], NOIR); p = Plume(x, 50, 46, page, k); g, w = 56, W - 112; r = 38 if c["photo"] else 0
    if r and p.visible(): _rond(x, c["photo"], W - g - r if not RTL else g + r, 50 + r, r)
    xg, wt = (g, w - (2 * r + 16 if r else 0)) if not RTL else (g + (2 * r + 16 if r else 0), w - (2 * r + 16 if r else 0)); p.ecrit(c["nom"] or " ", xg, wt, 25, True, couleur=C, apres=2); p.ecrit(c["titre"], xg, wt, 13.5, couleur=GRIS, apres=5); p.ecrit("   ·   ".join(_contact(c)), xg, wt, 10, apres=4); p.y = max(p.y, 50 + 2 * r + 4)
    def titre(t, suite=30):
        p.y += 7 * p.k; p.place(26 * p.k + suite); p.ecrit(t, g, w, 12.5, True, couleur=C, apres=3)
        if p.visible(): x.set_source_rgba(*C, .45); x.set_line_width(.8); x.move_to(g, p.y); x.line_to(g + w, p.y); x.stroke()
        p.y += 7 * p.k
    if c["profil"]: titre(tr("Profil")); p.ecrit(c["profil"], g, w, 10.5, apres=4)
    _blocs(p, c, g, w, C, titre)
    for t, v in ((tr("Compétences"), c["competences"]), (tr("Langues"), c["langues"]), (tr("Centres d'intérêt"), c["interets"])):
        L = _lignes(v)
        if L: titre(t); p.ecrit("   ·   ".join(L), g, w, 10.5, apres=4)
    return p.n + 1
def _bandeau(x, c, k, page):
    C = COULEURS.get(c["couleur"], NOIR); g, w = 52, W - 104; r = 42 if c["photo"] else 0; e = Plume(cairo.Context(cairo.PDFSurface(None, W, HH)), 0, 0, None, k); wt = w - (2 * r + 18 if r else 0); h = 30 + e.hauteur(c["nom"] or " ", 27, wt, gras=True) + (e.hauteur(c["titre"], 13.5, wt) + 6 if c["titre"] else 0) + e.hauteur("   ·   ".join(_contact(c)) or " ", 10, wt) + 34; h = max(h, 2 * r + 36); p = Plume(x, 44, 44, page, k)
    if p.visible(): x.set_source_rgb(*C); x.rectangle(0, 0, W, h); x.fill(); r and _rond(x, c["photo"], W - g - r if not RTL else g + r, h / 2, r)
    xg = g if not RTL else g + (2 * r + 18 if r else 0); p.y = 28; B = (1, 1, 1); p.ecrit(c["nom"] or " ", xg, wt, 27, True, couleur=B, apres=1); p.ecrit(c["titre"], xg, wt, 13.5, couleur=(.88, .91, .98), apres=7); p.ecrit("   ·   ".join(_contact(c)), xg, wt, 10, couleur=(.88, .91, .98), apres=0); p.y = h + 16
    def titre(t, suite=30): p.y += 6 * p.k; p.place(24 * p.k + suite); p.ecrit(t, g, w, 13, True, couleur=C, apres=6)
    if c["profil"]: p.ecrit(c["profil"], g, w, 11, apres=8)
    _blocs(p, c, g, w, C, titre)
    for t, v in ((tr("Compétences"), c["competences"]), (tr("Langues"), c["langues"]), (tr("Centres d'intérêt"), c["interets"])):
        L = _lignes(v)
        if L:
            titre(t); px = g if not RTL else g + w
            for m in L:                    # des étiquettes, qui passent à la ligne
                l = p._met(m, 10, 400, False, G.FAMILLE, None, 0, .3, False); l.set_width(-1); lw, lh = l.get_pixel_size(); bw, bh = lw + 16, lh + 7
                if (px + bw > g + w and not RTL and px > g) or (RTL and px - bw < g and px < g + w): px = g if not RTL else g + w; p.y += bh + 5
                p.place(bh)
                if p.visible(): bx = px if not RTL else px - bw; x.set_source_rgba(*C, .11); _boite(x, bx, p.y, bw, bh, bh / 2); x.fill(); x.set_source_rgb(*NOIR); x.move_to(bx + 8, p.y + 3.5); PangoCairo.show_layout(x, l)
                px += (bw + 6) * (-1 if RTL else 1)
            p.y += 30 * p.k
    return p.n + 1
def _boite(x, a, b, w, h, r): x.new_sub_path(); x.arc(a + w - r, b + r, r, -1.5708, 0); x.arc(a + w - r, b + h - r, r, 0, 1.5708); x.arc(a + r, b + h - r, r, 1.5708, 3.1416); x.arc(a + r, b + r, r, 3.1416, 4.7124); x.close_path()
def _colonne(x, c, k, page):
    C = COULEURS.get(c["couleur"], NOIR); cw = 186; cx = 0 if not RTL else W - cw; B, CL = (1, 1, 1), (.87, .90, .97)
    def fond(q):
        if q.visible(): x.set_source_rgb(*C); x.rectangle(cx, 0, cw, HH); x.fill()
    q = Plume(x, 40, 34, page, k, fond); fond(q); g, w = cx + 22, cw - 44
    if c["photo"]:
        if q.visible(): _rond(x, c["photo"], cx + cw / 2, 40 + 48, 48)
        q.y += 116
    p = Plume(x, 44, 42, page, k, lambda z: z.n > q.n and fond(z)); mg = (cw if not RTL else 0) + 30; mw = W - cw - 62; p.ecrit(c["nom"] or " ", mg, mw, 26, True, couleur=C, apres=1); p.ecrit(c["titre"], mg, mw, 13.5, couleur=GRIS, apres=10)
    def cote(t): q.y += 6 * q.k; q.place(50); q.ecrit(t, g, w, 11.5, True, couleur=B, apres=5)
    if _contact(c): cote(tr("Contact")); [q.ecrit(v, g, w, 9.5, couleur=CL, apres=4) for v in _contact(c)]; q.y += 8 * q.k
    for t, v in ((tr("Compétences"), c["competences"]), (tr("Langues"), c["langues"]), (tr("Centres d'intérêt"), c["interets"])):
        L = _lignes(v)
        if L: cote(t); [_puce(q, m, g, w, C, 9.5, CL) for m in L]; q.y += 8 * q.k
    def titre(t, suite=30): p.y += 6 * p.k; p.place(24 * p.k + suite); p.ecrit(t, mg, mw, 13, True, couleur=C, apres=6)
    if c["profil"]: titre(tr("Profil")); p.ecrit(c["profil"], mg, mw, 10.5, apres=5)
    _blocs(p, c, mg, mw, C, titre); return max(p.n, q.n) + 1
STYLES = {"sobre": _sobre, "bandeau": _bandeau, "colonne": _colonne}
def echelle(c):
    """un CV tient sur une page si on peut le resserrer un peu sans le rendre illisible ; sinon il garde sa taille et prend deux pages"""
    x = cairo.Context(cairo.PDFSurface(None, W, HH)); f = STYLES.get(c["style"], _sobre)
    for k in (1, .96, .92, .88, .85):
        if f(x, c, k, -1) == 1: return k
    return 1
def peint_cv(x, c, page=None, k=None): return STYLES.get(c["style"], _sobre)(x, c, k or echelle(c), page)
def pdf(sortie, d, sorte):
    """sorte : lettre ou cv"""
    s = cairo.PDFSurface(sortie + ".tmp", W, HH); s.set_metadata(cairo.PDF_METADATA_TITLE, (d["objet"] if sorte == "lettre" else f"CV {d['nom']}") or "DjetOS"); s.set_metadata(cairo.PDF_METADATA_AUTHOR, (d["moi"] if sorte == "lettre" else d)["nom"]); x = cairo.Context(s); k = None if sorte == "lettre" else echelle(d); f = (lambda x, p: peint_lettre(x, d, p)) if sorte == "lettre" else (lambda x, p: peint_cv(x, d, p, k)); n = f(cairo.Context(cairo.PDFSurface(None, W, HH)), -1)
    for i in range(n): f(x, i); x.show_page()
    s.finish(); os.replace(sortie + ".tmp", sortie); return n
# --- pour LibreOffice et Word : du texte simple, à retoucher
def odt(sortie, d, sorte):
    P = []; a = lambda t, s="Standard": P.extend(f'<text:p text:style-name="{s}">{escape(v)}</text:p>' for v in (t or "").split("\n"))
    if sorte == "lettre":
        m = d["moi"]; a(m["nom"], "Gras"); [a(m[k]) for k in ("adresse", "ville", "tel", "mail") if m[k]]; a(""); a(d["dest"], "Droite"); a(""); a(ligne_date(d), "Droite"); a(""); d["objet"] and a(tr("Objet :") + " " + d["objet"], "Gras"); a(""); a(d["corps"].strip()); a(""); a(m["nom"], "Droite")
    else:
        a(d["nom"], "Titre"); d["titre"] and a(d["titre"]); a(" · ".join(_contact(d)))
        if d["profil"]: a(tr("Profil"), "Partie"); a(d["profil"])
        for t, L in ((tr("Expérience"), d["experiences"]), (tr("Formation"), d["formations"])):
            if L: a(t, "Partie")
            for e in L: a(" — ".join(v for v in (e.get("quoi"), e.get("ou"), e.get("dates")) if v), "Gras"); [a("•  " + v) for v in _lignes(e.get("detail", ""))]
        for t, v in ((tr("Compétences"), d["competences"]), (tr("Langues"), d["langues"]), (tr("Centres d'intérêt"), d["interets"])):
            if _lignes(v): a(t, "Partie"); a(" · ".join(_lignes(v)))
    ns = 'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0"'; mode = ' style:writing-mode="rl-tb"' if RTL else ""
    st = lambda n, par="", txt="": f'<style:style style:name="{n}" style:family="paragraph"><style:paragraph-properties fo:margin-bottom="0.15cm"{mode} {par}/><style:text-properties fo:font-family="Inter" fo:font-size="11pt" {txt}/></style:style>'
    S = st("Standard") + st("Gras", "", 'fo:font-weight="bold"') + st("Droite", 'fo:margin-left="9cm"' if not RTL else 'fo:margin-right="9cm"') + st("Titre", "", 'fo:font-weight="bold" style:font-size-asian="22pt"').replace("11pt", "22pt") + st("Partie", 'fo:margin-top="0.4cm"', 'fo:font-weight="bold"').replace("11pt", "13pt")
    with zipfile.ZipFile(sortie + ".tmp", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(zipfile.ZipInfo("mimetype"), "application/vnd.oasis.opendocument.text"); z.writestr("content.xml", f'<?xml version="1.0" encoding="UTF-8"?><office:document-content {ns} office:version="1.2"><office:body><office:text>{"".join(P)}</office:text></office:body></office:document-content>')
        z.writestr("styles.xml", f'<?xml version="1.0" encoding="UTF-8"?><office:document-styles {ns} office:version="1.2"><office:styles>{S}</office:styles><office:automatic-styles><style:page-layout style:name="A4"><style:page-layout-properties fo:page-width="21cm" fo:page-height="29.7cm" fo:margin="2.2cm"/></style:page-layout></office:automatic-styles><office:master-styles><style:master-page style:name="Standard" style:page-layout-name="A4"/></office:master-styles></office:document-styles>')
        z.writestr("META-INF/manifest.xml", f'<?xml version="1.0" encoding="UTF-8"?><manifest:manifest {ns} manifest:version="1.2"><manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.text"/><manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/><manifest:file-entry manifest:full-path="styles.xml" manifest:media-type="text/xml"/></manifest:manifest>')
    os.replace(sortie + ".tmp", sortie); return sortie
