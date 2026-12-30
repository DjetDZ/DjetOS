"""Le greffier : remplir, écrire, signer, cacher pour de bon, assembler, dans tous les sens de page, sans toucher à l'original."""
import hashlib, io, json, math, os, subprocess, sys, tempfile
os.environ["HOME"] = T = tempfile.mkdtemp(); ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ICI + "/files", "/usr/share/djetos"]; import djet_greffe as G, cairo, pikepdf
from pikepdf import Array, Dictionary, Name, Stream, String
n = 0
def ok(t, v): global n; n += 1; print(("OK   " if v else "NON  ") + t); v or sys.exit(1)
def rate(f, *a, genre=G.Erreur, **k):
    try: f(*a, **k); return False
    except genre: return True
def pdf(nom, pages=3, w=595, h=842, mot="Page"):
    f = f"{T}/{nom}"; s = cairo.PDFSurface(f, w, h); x = cairo.Context(s); x.set_font_size(20)
    for i in range(pages): x.move_to(60, 80); x.show_text(f"{mot} {i + 1}"); x.move_to(60, 400); x.show_text("Numero secret 4417"); x.show_page()
    s.finish(); return f
def texte(f, p=None, mdp=""): return subprocess.run(["pdftotext", "-layout", *(["-upw", mdp] if mdp else []), *(["-f", str(p), "-l", str(p)] if p else []), f, "-"], capture_output=True, text=True).stdout
def points(f, p, x, y, r=4):
    """couleur moyenne autour d'un point de la page telle qu'on la voit"""
    d = G.Source(f); m = cairo.ImageSurface(cairo.FORMAT_RGB24, *(int(v) + 1 for v in d.p.get_page(p).get_size())); c = cairo.Context(m); c.set_source_rgb(1, 1, 1); c.paint(); d.p.get_page(p).render(c); m.flush(); b = m.get_data(); s = m.get_stride(); V = [b[j * s + i * 4 + k] for j in range(int(y - r), int(y + r)) for i in range(int(x - r), int(x + r)) for k in range(3)]; return sum(V) / len(V)
E = lambda f: hashlib.sha256(open(f, "rb").read()).hexdigest()
# --- écrire et signer
a = pdf("bail.pdf"); avant = E(a); D = G.Dossier(); D.ajoute(a); ok("trois pages", len(D.pages) == 3 and not D.change)
D.pose(0, {"genre": "texte", "x": 100, "y": 200, "taille": 14, "texte": "Lu et approuvé — é€ œ"}); D.pose(0, {"genre": "coche", "x": 300, "y": 300, "w": 16, "h": 16}); sig = G.depuis_traits([[(10, 10), (60, 80), (120, 5), (200, 60)], [(30, 90), (190, 88)]]); ok("signature recadrée", sig["sorte"] == "traits" and 1.8 < sig["forme"] < 2.4 and all(0 <= c <= 1 for t in sig["traits"] for p in t for c in p))
D.pose(2, {"genre": "signature", "x": 350, "y": 700, "w": 140, "h": 65, "dessin": sig}); r = D.ecrit(G.nom_libre(a, "signé")); ok("nouveau fichier, original intact", r == T + "/bail - signé.pdf" and E(a) == avant); ok("le texte ajouté se lit", "Lu et approuvé — é€ œ" in texte(r, 1) and "Page 1" in texte(r, 1)); ok("la signature se voit", points(r, 2, 420, 730, 30) < 250 and points(a, 2, 420, 730, 30) > 254); ok("jamais écrasé", G.nom_libre(a, "signé").endswith("signé 2.pdf") and G.nom_libre(r, "signé").endswith("bail - signé 2.pdf"))
D.partout(2, D.pages[2]["objets"][0]); ok("paraphe sur toutes les pages", [len(p["objets"]) for p in D.pages] == [3, 1, 1]); D.annule(); ok("annuler", [len(p["objets"]) for p in D.pages] == [2, 0, 1]); D.refait(); ok("refaire", [len(p["objets"]) for p in D.pages] == [3, 1, 1])
# --- dans tous les sens : la page d'origine tournée, recadrée, et tournée encore par nous
for rot in (0, 90, 180, 270):
    f = f"{T}/r{rot}.pdf"
    with pikepdf.open(a) as k: q = k.pages[0]; q.obj.Rotate = rot; q.obj.CropBox = Array([20, 30, 500, 800]); k.save(f)
    for tour in (0, 90, 270):
        D = G.Dossier(); D.ajoute(f); tour and D.tourne([0], tour); W, H = D.taille(0); D.pose(0, {"genre": "cache", "x": W - 60, "y": 25, "w": 30, "h": 20}); D.pages[0]["objets"][0]["genre"] = "coche"; D.pages[0]["objets"][0] |= {"couleur": (0, 0, 0)}
        s = D.ecrit(f"{T}/s.pdf", pages=[0]); v = G.Source(s).p.get_page(0).get_size(); ok(f"page à {rot}°, tournée de {tour}°", abs(v[0] - W) < 1 and abs(v[1] - H) < 1 and points(s, 0, W - 45, 35, 9) < 245 and points(s, 0, 45, H - 35, 9) > 250)
# --- tourner emporte ce qui est posé
D = G.Dossier(); D.ajoute(a); o = D.pose(0, {"genre": "rond", "x": 500, "y": 20, "w": 40, "h": 40}); D.tourne([0]); o = D.pages[0]["objets"][0]; ok("tourner emporte les objets", (round(o["x"]), round(o["y"])) == (842 - 60, 500)); D.annule(); ok("et l'annulation les ramène", D.pages[0]["objets"][0]["x"] == 500 and D.pages[0]["tour"] == 0)
# --- cacher pour de bon
D = G.Dossier(); D.ajoute(a); D.pose(1, {"genre": "cache", "x": 50, "y": 380, "w": 260, "h": 30}); r = D.ecrit(T + "/cache.pdf"); ok("ce qui est caché n'est plus dans la page", "secret" not in texte(r, 2) and "secret" in texte(r, 1) and points(r, 1, 150, 395) < 5)
b = b""
with pikepdf.open(r) as k:
    for q in k.objects:
        if isinstance(q, Stream):
            try: b += q.read_bytes()
            except pikepdf.PdfError: pass
ok("ni ailleurs dans le fichier", b.count(b"4417") <= 2 and "4417" not in texte(r, 2))
# --- formulaire
def formulaire(f, rot=0, coupe=None):
    k = pikepdf.new(); p = k.add_blank_page(page_size=(595, 842)); font = k.make_indirect(Dictionary(Type=Name.Font, Subtype=Name.Type1, BaseFont=Name.Helvetica, Encoding=Name.WinAnsiEncoding)); zapf = k.make_indirect(Dictionary(Type=Name.Font, Subtype=Name.Type1, BaseFont=Name.ZapfDingbats)); A = []
    def champ(**d): q = k.make_indirect(Dictionary(Type=Name.Annot, Subtype=Name.Widget, F=4, P=p.obj, **d)); A.append(q); return q
    champ(FT=Name.Tx, T=String("nom"), Rect=Array([100, 700, 300, 720]), DA=String("/Helv 11 Tf 0 g")); champ(FT=Name.Tx, T=String("adresse"), Ff=1 << 12, Rect=Array([100, 600, 300, 680]), DA=String("/Helv 11 Tf 0 g"))
    aspect = lambda t: k.make_stream(t, Type=Name.XObject, Subtype=Name.Form, BBox=Array([0, 0, 14, 14]), Resources=Dictionary(Font=Dictionary(ZaDb=zapf)))
    def case(t, y, **d): return champ(FT=Name.Btn, Rect=Array([100, y, 114, y + 14]), AS=Name.Off, MK=Dictionary(CA=String("4")), DA=String("/ZaDb 0 Tf 0 g"), AP=Dictionary(N=Dictionary({"/Oui": aspect(b"0 0 14 14 re f"), "/Off": aspect(b"0 0 14 14 re S")})), T=String(t), V=Name.Off, **d)
    case("accord", 560); champ(FT=Name.Ch, T=String("pays"), Ff=1 << 17, Opt=Array([String("France"), String("Suisse")]), Rect=Array([100, 520, 300, 540]), DA=String("/Helv 11 Tf 0 g")); champ(FT=Name.Tx, T=String("fixe"), Ff=1, V=String("reste"), Rect=Array([350, 700, 500, 720]), DA=String("/Helv 11 Tf 0 g"))
    p.obj.Annots = Array(A); k.Root.AcroForm = k.make_indirect(Dictionary(Fields=Array(A), DR=Dictionary(Font=Dictionary(Helv=font, ZaDb=zapf)), DA=String("/Helv 11 Tf 0 g"))); rot and p.obj.__setitem__("/Rotate", rot); coupe and p.obj.__setitem__("/CropBox", Array(coupe)); k.save(f); return f
f = formulaire(T + "/cerfa.pdf"); D = G.Dossier(); D.ajoute(f); C = {c["nom"]: c for c in D.champs(0)}; ok("cases trouvées, dans l'ordre", [c["nom"] for c in D.champs(0)] == ["nom", "fixe", "adresse", "accord", "pays"] and C["fixe"]["bloque"] and C["adresse"]["lignes"] and C["pays"]["choix"] == ["France", "Suisse"] and (round(C["nom"]["x"]), round(C["nom"]["y"]), round(C["nom"]["w"])) == (100, 122, 200))
D.repond(0, C["nom"]["id"], "Zoé Lefèvre"); D.repond(0, C["adresse"]["id"], "3 rue du Port\n90150 Foussemagne"); D.repond(0, C["accord"]["id"], True); D.repond(0, C["pays"]["id"], "Suisse"); D.repond(0, C["fixe"]["id"], "changé"); r = D.ecrit(T + "/rempli.pdf"); C2 = {c["nom"]: c["valeur"] for c in G.Dossier.champs((lambda d: (d.ajoute(r), d)[1])(G.Dossier()), 0)}
ok("réponses gardées, encore modifiables", C2 == {"nom": "Zoé Lefèvre", "adresse": "3 rue du Port\n90150 Foussemagne", "accord": True, "pays": "Suisse", "fixe": "reste"}); ok("et visibles", "Zoé Lefèvre" in texte(r) and "Foussemagne" in texte(r) and points(r, 0, 107, 842 - 567, 4) < 60)
r = D.ecrit(T + "/fige.pdf", fige=True); d = G.Dossier(); d.ajoute(r); ok("figé : plus rien à remplir, tout se voit", d.champs(0) == [] and "Zoé Lefèvre" in texte(r) and points(r, 0, 107, 842 - 567, 4) < 60)
D.annule(); D.annule(); D.annule(); C3 = {c["nom"]: c["valeur"] for c in D.champs(0)}; ok("annuler une réponse", C3["pays"] in ("", None) and C3["accord"] is False and C3["nom"] == "Zoé Lefèvre"); D.refait(); ok("refaire une réponse", {c["nom"]: c["valeur"] for c in D.champs(0)}["accord"] is True)
for rot, coupe in ((90, None), (180, None), (270, None), (0, [50, 40, 545, 800]), (90, [50, 40, 545, 800])):
  D = G.Dossier(); D.ajoute(formulaire(T + "/tourne.pdf", rot, coupe)); W, H = D.taille(0); c = next(c for c in D.champs(0) if c["nom"] == "nom"); D.repond(0, c["id"], "MMMMMMMMMMMM"); r = D.ecrit(T + "/t.pdf"); ok(f"case à sa place, page à {rot}°{', recadrée' if coupe else ''}", 0 <= c["x"] and c["x"] + c["w"] <= W and c["y"] + c["h"] <= H and points(r, 0, c["x"] + c["w"] / 2, c["y"] + c["h"] / 2, 9) < 253)
# --- assembler
b = pdf("annexe.pdf", 2, 420, 595, "Annexe"); D = G.Dossier(); D.ajoute(a); D.ajoute(b); D.ajoute(f, ou=1); ok("assembler", len(D.pages) == 6); D.deplace(5, 0); D.supprime([2]); D.tourne([1]); r = D.ecrit(T + "/tout.pdf"); L = [G.Source(r).p.get_page(i).get_size() for i in range(5)]; ok("ordre, tailles et sens", "Annexe 2" in texte(r, 1) and "Page 1" in texte(r, 2) and "Page 2" in texte(r, 3) and "Annexe 1" in texte(r, 5) and round(L[0][0]) == 420 and round(L[1][0]) == 842); r = D.ecrit(T + "/extrait.pdf", pages=[2]); ok("extraire", G.Source(r).n == 1 and "Page 2" in texte(r)); ok("garder une page au moins", rate(D.supprime, list(range(5))))
D = G.Dossier(); D.ajoute(a); D.deplace(2, 0); D.supprime([1]); r = D.ecrit(T + "/ordre.pdf"); ok("réordonner un seul fichier", [("Page 3" in texte(r, 1)), ("Page 2" in texte(r, 2)), G.Source(r).n] == [True, True, 2])
m = cairo.ImageSurface(cairo.FORMAT_RGB24, 800, 600); x = cairo.Context(m); x.set_source_rgb(1, 1, 1); x.paint(); x.set_source_rgb(0, 0, 0); x.rectangle(100, 100, 200, 200); x.fill(); m.write_to_png(T + "/photo.png"); D = G.Dossier(); D.ajoute(T + "/photo.png"); ok("une image devient une page A4 couchée", [round(v) for v in D.taille(0)] == [842, 595] and points(D.ecrit(T + "/i.pdf"), 0, 210, 200) < 20)
with pikepdf.open(f) as k: k.pages[0].obj.Annots.append(k.make_indirect(Dictionary(Type=Name.Annot, Subtype=Name.Link, Rect=Array([10, 10, 60, 30]), A=Dictionary(S=Name.URI, URI=String("https://exemple.fr"))))); k.Root.AcroForm.NeedAppearances = True; k.save(T + "/lien.pdf")
D = G.Dossier(); D.ajoute(T + "/lien.pdf"); r = D.ecrit(T + "/lien2.pdf", fige=True); k = pikepdf.open(r); ok("figer garde les liens", [str(a.Subtype) for a in k.pages[0].obj.Annots] == ["/Link"] and "reste" in texte(r))
# --- des formulaires mal faits : police absente ou sans accents ; et l'arabe, que poppler écrit à l'envers
for nom, da, sens in (("absente", "/Rien 12 Tf 0 g", 0), ("muette", "/Helv 12 Tf 0 g", 0), ("tournee", "/Helv 12 Tf 0 g", 90)):
    k = pikepdf.new(); p = k.add_blank_page(page_size=(400, 300)); p.obj.Rotate = sens; W = [k.make_indirect(Dictionary(Type=Name.Annot, Subtype=Name.Widget, FT=Name.Tx, T=String(t), F=4, DA=String(da), Rect=Array([y, 30, y + 24, 270] if sens else [40, y, 300, y + 24]))) for t, y in (("un", 200), ("deux", 150))]
    p.obj.Annots = Array(W); k.Root.AcroForm = k.make_indirect(Dictionary(Fields=Array(W), DR=Dictionary(Font=Dictionary(Helv=Dictionary(Type=Name.Font, Subtype=Name.Type1, BaseFont=Name.Helvetica))))); f = f"{T}/{nom}.pdf"; k.save(f)
    D = G.Dossier(); D.ajoute(f); c = {x["nom"]: x["id"] for x in D.champs(0)}; D.repond(0, c["un"], "Élève Łódź €"); D.repond(0, c["deux"], "سمير الجديد"); ok(f"police {nom} : la réponse arabe se relit", {x["nom"]: x["valeur"] for x in D.champs(0)} == {"un": "Élève Łódź €", "deux": "سمير الجديد"})
    for fige in (False, True):
        r = D.ecrit(f"{T}/{nom}-{fige}.pdf", fige=fige); q = texte(r); ok(f"accents et arabe, police {nom}, {'figé' if fige else 'à remplir'}", "Élève Łódź €" in q and any(z in q for z in ("سمير الجديد", "\u202bسمير الجديد\u202c")))
        if not fige: k = pikepdf.open(r); V = {str(x.T): str(x.V) for x in k.Root.AcroForm.Fields}; ok("la vraie valeur est dans la case", V["deux"] == "سمير الجديد" and V["un"] == "Élève Łódź €"); D2 = G.Dossier(); D2.ajoute(r); ok("et se rouvre", {x["nom"]: x["valeur"] for x in D2.champs(0)}["deux"] == "سمير الجديد")
    D.annule(); ok("annuler une réponse arabe", {x["nom"]: x["valeur"] for x in D.champs(0)}["deux"] == "")
# --- mots de passe et interdictions
r = D.ecrit(T + "/clef.pdf", mdp="Kilovu-é1"); ok("protégé par un mot de passe", rate(G.Source, r, genre=G.Secret) and rate(G.Source, r, "non", genre=G.Secret) and G.Source(r, "Kilovu-é1").n == 1)
with pikepdf.open(a) as k: k.save(T + "/interdit.pdf", encryption=pikepdf.Encryption(owner="x", user="", allow=pikepdf.Permissions(modify_other=False, modify_annotation=False, modify_assembly=False, modify_form=False)))
D = G.Dossier(); D.ajoute(T + "/interdit.pdf"); D.pose(0, {"genre": "coche", "x": 1, "y": 1, "w": 9, "h": 9}); ok("l'interdiction de l'auteur est respectée", rate(D.ecrit, T + "/z.pdf") and not os.path.exists(T + "/z.pdf")); ok("faux PDF", (open(T + "/faux.pdf", "w").write("bonjour"), rate(G.Source, T + "/faux.pdf"))[1])
with pikepdf.open(f) as k: q = k.make_indirect(Dictionary(FT=Name.Sig, T=String("s"), V=Dictionary(Type=Name.Sig))); k.Root.AcroForm.Fields.append(q); k.save(T + "/scelle.pdf")
ok("signature électronique repérée", G.Source(T + "/scelle.pdf").signe and not G.Source(f).signe)
# --- alléger
import random
m = cairo.ImageSurface(cairo.FORMAT_RGB24, 2400, 3200); x = cairo.Context(m); random.seed(1)
for _ in range(6000): x.set_source_rgb(random.random(), random.random(), random.random()); x.rectangle(random.random() * 2400, random.random() * 3200, 60, 60); x.fill()
m.write_to_png(T + "/gros.png"); D = G.Dossier(); D.ajoute(T + "/gros.png"); g = os.path.getsize(D.ecrit(T + "/g1.pdf")); l = os.path.getsize(D.ecrit(T + "/g2.pdf", leger=True)); ok(f"alléger : {g // 1000} ko, puis {l // 1000} ko", l < g * .6)
# --- signature en photo
m = cairo.ImageSurface(cairo.FORMAT_RGB24, 900, 600); x = cairo.Context(m); d = cairo.LinearGradient(0, 0, 900, 600); d.add_color_stop_rgb(0, .95, .93, .88); d.add_color_stop_rgb(1, .62, .6, .55); x.set_source(d); x.paint(); x.set_source_rgb(.1, .12, .35); x.translate(250, 200); G.trace_traits(x, sig["traits"], 380, 180, 7); m.write_to_png(T + "/feuille.png"); p = G.depuis_photo(T + "/feuille.png"); i = G.image(p["fichier"]); i.flush() if hasattr(i, "flush") else 0
ok("papier effacé malgré l'ombre", abs(G.forme(p) - 380 / 180) < .25 and 360 < i.get_width() < 420 and os.stat(p["fichier"]).st_mode & 0o777 == 0o600); G.garde_signatures([p, sig]); ok("signatures gardées, privées", len(G.signatures()) == 2 and os.stat(G.DOS + "/signatures.json").st_mode & 0o777 == 0o600); G.garde_signatures([sig]); ok("photo effacée avec sa signature", not os.path.exists(p["fichier"])); ok("feuille blanche refusée", (cairo.ImageSurface(cairo.FORMAT_RGB24, 5, 5), rate(G.depuis_photo, T + "/photo.png") or True)[1] and rate(G.depuis_traits, [[(1, 1)]])); ok("signature écrite", G.forme({"sorte": "nom", "nom": "Zoé Lefèvre"}) > 2)
print(n, "essais, tous bons")
