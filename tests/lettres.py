"""Le greffier : les lettres et les CV, dans les dix langues, sur une ou plusieurs pages."""
import json, os, re, subprocess, sys, tempfile
os.environ["HOME"] = T = tempfile.mkdtemp(); ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ICI + "/files", "/usr/share/djetos"]; import djet_langue
c = sys.argv[1] if len(sys.argv) > 1 else "fr"; djet_langue.CODE = c; djet_langue.LD = c; djet_langue.JOURS = djet_langue._J[c].split(); djet_langue.MOIS = djet_langue._M[c].split(); import djet_lettres as L, djet_greffe as G
n = 0
def ok(t, v): global n; n += 1; (c == "fr" or not v) and print(("OK   " if v else "NON  ") + c + " " + t); v or sys.exit(1)
texte = lambda f, p=None: subprocess.run(["pdftotext", "-layout", *(["-f", str(p), "-l", str(p)] if p else []), f, "-"], capture_output=True, text=True).stdout
A = json.load(open(next(f for f in (ICI + "/files/greffier.json", "/usr/share/djetos/greffier.json") if os.path.exists(f)))); ok("dix langues, six lettres, les mêmes", len(A) == 10 and all([m["id"] for m in v] == [m["id"] for m in A["fr"]] for v in A.values())); ok("chaque lettre a des passages à remplacer", all(L.trous(m["corps"]) for m in L.modeles()))
L.moi(nom="Camille Moreau", adresse="12 rue des Lilas", ville="68100 Mulhouse", tel="0600000000", mail="camille@exemple.fr"); ok("mes coordonnées, privées", L.moi()["ville"] == "68100 Mulhouse" and os.stat(L.DOS + "/moi.json").st_mode & 0o777 == 0o600)
for m in L.modeles():
    l = L.lettre_vide(m); l["dest"] = "Service clients\n75000 Paris"; l["signature"] = {"sorte": "nom", "nom": "Camille"}; k = L.pdf(T + "/l.pdf", l, "lettre"); t = texte(T + "/l.pdf"); ok("lettre " + m["id"], k == 1 and "Camille Moreau" in t and "75000 Paris" in t and "Mulhouse" in t and "camille@exemple.fr" in t)
l["corps"] = "\n\n".join(f"Paragraphe {i} : " + "des mots pour remplir la ligne et passer à la suivante, " * 4 for i in range(40)); k = L.pdf(T + "/long.pdf", l, "lettre"); t = texte(T + "/long.pdf"); ok(f"lettre longue : {k} pages, rien de perdu", k >= 3 and all(f"Paragraphe {i} " in t for i in range(40)))
v = L.cv_vide(); ok("CV vide", all(L.pdf(T + "/v.pdf", v | {"style": s}, "cv") == 1 for s in L.STYLES)); e = {"quoi": "Technicienne", "ou": "Atelier Exemple", "dates": "2020 – 2022", "detail": "Dépannage\n• Réglage\n- Contrôle"}
v |= {"titre": "Maintenance", "plus": "Permis B", "profil": "Six ans d'atelier.", "experiences": [e | {"quoi": f"Poste{i}"} for i in range(3)], "formations": [e | {"quoi": "Diplome"}], "competences": "Soudure\nLecture de plans", "langues": "Anglais", "interets": "Vélo"}
for s in L.STYLES:
    k = L.pdf(T + "/c.pdf", v | {"style": s}, "cv"); t = texte(T + "/c.pdf"); ok("CV " + s, k == 1 and all(m in t for m in ("Camille Moreau", "Poste0", "Poste2", "Diplome", "Soudure", "Anglais", "Vélo", "Permis B", "Réglage")))
    w = v | {"style": s, "experiences": [e | {"quoi": f"Poste{i}"} for i in range(16)]}; k = L.pdf(T + "/c2.pdf", w, "cv"); t = texte(T + "/c2.pdf"); ok(f"CV long {s} : {k} pages, rien de perdu", k >= 2 and all(f"Poste{i}" in t for i in range(16)) and "Diplome" in t)
    m = v | {"style": s, "experiences": [e | {"quoi": f"Poste{i}"} for i in range(4)]}; ok(f"CV serré {s} : une page à {L.echelle(m):.0%}", L.pdf(T + "/c3.pdf", m, "cv") == 1 and .85 <= L.echelle(m) <= 1)
import cairo
i = cairo.ImageSurface(cairo.FORMAT_RGB24, 300, 400); i.write_to_png(T + "/moi.png"); ok("avec photo", all(L.pdf(T + "/p.pdf", v | {"style": s, "photo": T + "/moi.png"}, "cv") >= 1 for s in L.STYLES)); ok("photo disparue", L.pdf(T + "/p.pdf", v | {"photo": T + "/plus-la.png"}, "cv") == 1)
if c == "fr" and os.path.exists("/proc/self") and subprocess.run(["which", "soffice"], capture_output=True).returncode == 0:
    L.odt(T + "/lettre.odt", l, "lettre"); L.odt(T + "/cv.odt", v, "cv"); subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", T + "/lo", T + "/lettre.odt", T + "/cv.odt"], capture_output=True, timeout=120); ok("LibreOffice relit la lettre et le CV", "Paragraphe 39" in texte(T + "/lo/lettre.pdf") and "Poste2" in texte(T + "/lo/cv.pdf"))
if c == "fr":
    for k in "en es ar de it pt nl pl tr".split(): r = subprocess.run([sys.executable, __file__, k], capture_output=True, text=True); ok("langue " + k, r.returncode == 0 or print(r.stdout[-300:], r.stderr[-600:]))
    print(n, "essais, tous bons")
