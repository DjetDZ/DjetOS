"""L'interprète : reconnaître une langue, protéger ce qui ne se traduit pas, garder la mise en page, et traduire pour de vrai (--reseau)."""
import io, os, sys, tempfile, zipfile
os.environ["HOME"] = T_ = tempfile.mkdtemp(); ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ICI + "/files", "/usr/share/djetos"]; import djet_traduit as T, djet_traduit_doc as D
n = 0
def ok(t, v): global n; n += 1; print(("OK   " if v else "NON  ") + t); v or sys.exit(1)
def rate(f, *a):
    try: f(*a); return False
    except T.Erreur: return True
# --- les langues
for t, l in (("Bonjour tout le monde", "fr"), ("good morning everyone", "en"), ("¿Dónde está la estación?", "es"), ("Ich möchte gern zahlen", "de"), ("dove si trova la stazione", "it"), ("onde fica a estação de comboios", "pt"), ("waar is het station", "nl"), ("gdzie jest dworzec kolejowy", "pl"), ("tren istasyonu nerede", "tr"), ("أين المحطة", "ar"), ("где находится вокзал", "ru"), ("де знаходиться вокзал, будь ласка", "uk"), ("駅はどこですか", "ja"), ("火车站在哪里", "zh"), ("기차역이 어디예요", "ko"), ("πού είναι ο σταθμός", "el")): ok(f"reconnaître : {l}", T.reconnait(t)[0] == l)
ok("rien à reconnaître dans des chiffres", T.reconnait("12 345 https://exemple.fr")[0] is None); ok("cinquante langues", len(T.vers()) >= 50 and set(T.NOUS) <= T.vers() & T.depuis())
ok("passer par l'anglais", T.chemin("fr", "tr") == ["fr-en", "en-tr"] and T.chemin("fr", "en") == ["fr-en"] and T.chemin("hr", "fr") == ["hbs-en", "en-fr"] and T.chemin("fr", "fr") == []); T._sait = lambda *D: not {"avx"} & set(D); ok("un processeur sans AVX passe par Node", T.ancien() and T.possible()); T._sait = lambda *D: False; ok("un processeur trop vieux est reconnu", not T.possible()); import importlib; importlib.reload(T); D.Erreur = T.Erreur; ok("un sens impossible est refusé", rate(T.chemin, "az", "fr")); ok("chaque langue a ses fichiers", all(len(v) in (3, 4) and all(len(f) == 3 for f in v) for v in T.catalogue().values()))
ok("une langue dite à voix haute", (T.langue_dite("anglais"), T.langue_dite("arabe"), T.langue_dite("chinois"), T.langue_dite("german", "en"), T.langue_dite("aleman", "es"), T.langue_dite("retard")) == ("en", "ar", "zh", "de", "de", None))
# --- ce qui ne se traduit pas
for t in ("Écris à samy@exemple.fr vite", "IBAN FR76 3000 4000 0312 3456 7890 143", "va sur https://exemple.fr/a?b=1.", "ouvre contrat.pdf"): q, h, _ = T._prepare(t, "fr", False); ok("protégé : " + t[:24], h and "<code>" in q and T._remet(t, q, q.replace("<code>", " <code>").replace("</code>", "</code> "), h, False, False, "en").replace("  ", " ").strip() == t)
ok("un numéro abîmé : l'original revient", T._remet("Compte FR76 3000 4000 0312 3456 7890 143", *(lambda q: (q, q.replace("3000", "9000")))(T._prepare("Compte FR76 3000 4000 0312 3456 7890 143", "fr", False)[0]), True, False, False, "en").count("9000") == 0)
ok("les lignes coupées d'un PDF sont recollées", T.recolle("Ce document décrit la manière dont le locataire doit\nrendre le logement à la fin du bail, avec les états\ndes lieux et la remise des clés.\n\nArticle 2") == "Ce document décrit la manière dont le locataire doit rendre le logement à la fin du bail, avec les états des lieux et la remise des clés.\n\nArticle 2"); ok("une liste reste une liste", T.recolle("Pain\nLait\nBeurre") == "Pain\nLait\nBeurre")
# --- la mise en page, avec un faux traducteur qui met en majuscules et retourne l'ordre des balises
class Faux(T.Traducteur):
    def traduis(s, L, de, a, html=False, avance=lambda v: 0, stop=lambda: 0):
        import re; avance(1); return ["".join(x if x[:1] == "<" else x if re.match(r"&\w+;", x) else x.upper() for x in re.split(r"(<[^>]*>|&\w+;)", t)) for t in L]
F = Faux(); W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
def zipe(nom, **f):
    p = f"{T_}/{nom}"
    with zipfile.ZipFile(p, "w") as z: [z.writestr(k.replace("__", "/") + ".xml", v) for k, v in f.items()]
    return p
def lu(p, n): return zipfile.ZipFile(p).read(n).decode()
f = zipe("a.docx", word__document=f'<w:document {W}><w:body><w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:r><w:t>Le </w:t></w:r><w:r><w:rPr><w:b/></w:rPr><w:t xml:space="preserve">loyer </w:t></w:r><w:r><w:t>est dû.</w:t></w:r><w:r><w:tab/></w:r></w:p><w:p><w:r><w:t>Cou</w:t></w:r><w:r><w:t>pé</w:t></w:r></w:p></w:body></w:document>'); avant = open(f, "rb").read(); r = D.document(f, F, "fr", "en", "anglais"); x = lu(r, "word/document.xml")
ok("Word : le gras et la tabulation restent", r.endswith("a - anglais.docx") and "<w:rPr><w:b/></w:rPr><w:t xml:space=\"preserve\">LOYER </w:t>" in x and "<w:tab/>" in x and "EST DÛ." in x and 'w:val="center"' in x and "COUPÉ" in x); ok("l'original ne bouge pas", open(f, "rb").read() == avant); ok("un second essai ne remplace rien", D.document(f, F, "fr", "en", "anglais").endswith("a - anglais 2.docx"))
ok("Word vers l'arabe : de droite à gauche", "<w:bidi/>" in lu(D.document(f, F, "fr", "ar", "arabe"), "word/document.xml"))
TX = 'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"'; f = zipe("b.odt", content=f'<office:document-content {TX}><text:p>Le <text:span text:style-name="G">chat</text:span> dort<text:line-break/>bien<text:s text:c="2"/>ici</text:p></office:document-content>'); x = lu(D.document(f, F, "fr", "en", "en"), "content.xml"); ok("LibreOffice : styles et retours gardés", '<text:span text:style-name="G">CHAT</text:span> DORT<text:line-break/>BIEN' in x)
def ecrit(n, t): p = f"{T_}/{n}"; open(p, "w", encoding="utf8").write(t); return p
r = open(D.document(ecrit("c.srt", "1\n00:00:01,000 --> 00:00:02,000\nun deux\ntrois\n\n2\n00:00:03,000 --> 00:00:04,000\n- Oui ?\n- Non.\n"), F, "fr", "en", "en")).read(); ok("sous-titres : les temps et les dialogues restent", "00:00:01,000 --> 00:00:02,000\nUN DEUX TROIS\n\n2\n" in r and "- OUI ?\n- NON." in r)
r = open(D.document(ecrit("d.md", "# Titre\n\nUn **mot** et [un lien](https://a.fr)\n\n```\nls -l\n```\n"), F, "fr", "en", "en")).read(); ok("Markdown : le code et les liens restent", r == "# TITRE\n\nUN **MOT** ET [UN LIEN](https://a.fr)\n\n```\nls -l\n```\n")
r = open(D.document(ecrit("e.html", '<html><head><title>Bon</title><script>var a="mot"</script></head><body><p>Un <b class="x">mot</b> doux</p><ul><li>lait</li></ul></body></html>'), F, "fr", "ar", "ar")).read(); ok("page web : le code reste, le sens change", 'var a="mot"' in r and '<b class="x">MOT</b>' in r and "<li>LAIT</li>" in r and 'dir="rtl"' in r and "<title>BON</title>" in r)
ok("fichier abîmé, genre inconnu", rate(D.document, ecrit("f.docx", "rien"), F, "fr", "en", "en") and rate(D.document, ecrit("g.xyz", "rien"), F, "fr", "en", "en")); ok("rien ne traîne", not [x for x in os.listdir(T_) if x.startswith(".interprete")])
import cairo
def pdf(nom):
    p = f"{T_}/{nom}"; s = cairo.PDFSurface(p, 595, 842); c = cairo.Context(s); c.select_font_face("Liberation Sans"); c.set_font_size(14); c.move_to(60, 100); c.show_text("Le loyer est de 650 euros"); c.move_to(60, 117); c.show_text("par mois, charges comprises."); c.move_to(300, 400); c.show_text("Tout seul"); c.set_line_width(2); c.move_to(60, 500); c.line_to(500, 500); c.stroke(); s.finish(); return p
import subprocess; texte = lambda p: " ".join(subprocess.run(["pdftotext", "-layout", p, "-"], capture_output=True, text=True).stdout.split())
r = texte(D.document(pdf("h.pdf"), F, "fr", "en", "en")); ok("PDF : les mots d'origine ont disparu, les nouveaux sont là", "LE LOYER EST DE 650 EUROS" in r and "TOUT SEUL" in r and "loyer" not in r)
# --- pour de vrai
if "--reseau" in sys.argv:
    P = T.manque("fr", "tr"); V = []; T.telecharge(P, V.append); ok("deux langues téléchargées et vérifiées", T.presentes() == ["en-tr", "fr-en"] and abs(V[-1] - 1) < .01 and T.manque("fr", "tr") == [])
    X = T.Traducteur(); r = X.texte("Bonjour, le chauffage est en panne.\n\n  - Écris à samy@exemple.fr.\n", "fr", "en"); print("     ", repr(r)); ok("français vers anglais", "heating" in r.lower() and "samy@exemple.fr" in r and "\n\n  - " in r and r.endswith("\n")); r = X.texte("Merci beaucoup !", "fr", "tr"); print("     ", r); ok("français vers turc, en passant par l'anglais", "eşekkür" in r); r = X.traduis(["Le <b>chat</b> dort."], "fr", "en", html=True)[0]; ok("les balises entourent le bon mot", "<b>cat</b>" in r)
    X.p.kill(); X.p.wait(); ok("le moteur repart s'il s'arrête", "dog" in X.texte("Le chien dort.", "fr", "en").lower()); X.ferme()
    if __import__("shutil").which("node"): T.ancien = lambda: True; ok("le même moteur sans AVX", "cat" in X.texte("Le chat mange.", "fr", "en").lower()); X.ferme()
print(n, "essais, tous bons")
