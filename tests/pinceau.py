"""Le pinceau : les réglages, le recadrage, la zone cachée, le fond remplacé, les affiches et les fichiers piégés.
Avec --reseau : télécharge les vrais petits réseaux et détoure une vraie photo."""
import io, json, os, subprocess, sys, tempfile, zipfile
T = tempfile.mkdtemp(); os.environ["HOME"] = T; os.environ.pop("DISPLAY", None); ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ICI + "/files", "/usr/share/djetos"]
import numpy as np
from PIL import Image, ImageDraw
import djet_pinceau as P
nb = 0
def ok(t, v): global nb; nb += 1; print(("OK   " if v else "NON  ") + t, flush=True); v or os._exit(1)
def rate(f, *a):
    try: f(*a); return False
    except (P.Souci, ValueError, KeyError, zipfile.BadZipFile): return True
def moy(i, b=None): return np.asarray((i.crop(b) if b else i).convert("RGB"), np.float32).mean((0, 1))
Y, X = np.mgrid[0:600, 0:900]; base = Image.fromarray(np.stack([40 + X * .12, 60 + Y * .15, 90 - X * .04], -1).clip(0, 255).astype(np.uint8)); d = ImageDraw.Draw(base); d.ellipse((350, 200, 550, 400), fill=(220, 60, 40)); d.text((100, 100), "12 rue du Lac", fill="white"); f = T + "/photo.jpg"
x = Image.Exif(); x[0x0112] = 6; x[0x010F] = "Appareil"; g = x.get_ifd(0x8825); g[1] = "N"; g[2] = (47.0, 37.0, 0.0); base.rotate(90, expand=True).save(f, quality=95, exif=x); avant = open(f, "rb").read()
p = P.Photo(f); ok("la photo couchée par l'appareil s'ouvre droite", p.base.size == (900, 600) and moy(p.base, (420, 270, 480, 330))[0] > 190)
# --- réglages
for k, s in (("lumiere", 1), ("contraste", 0), ("ombres", 1), ("chaleur", 0), ("couleurs", 0)): a, b = (P.couleurs(p.base, {**P.NEUTRE, k: v}) for v in (-60, 60)); ok(f"réglage {k} : les deux bouts diffèrent", np.abs(moy(a) - moy(b)).max() > 1 or np.abs(np.asarray(a, np.float32) - np.asarray(b, np.float32)).mean() > 2)
ok("plus de lumière éclaircit", moy(P.couleurs(p.base, {**P.NEUTRE, "lumiere": 50})).mean() > moy(p.base).mean() + 5); c = moy(P.couleurs(p.base, {**P.NEUTRE, "chaleur": 60})) - moy(p.base); ok("plus de chaleur : du rouge en plus, du bleu en moins", c[0] > c[2]); g = np.asarray(P.couleurs(p.base, {**P.NEUTRE, "filtre": "noirblanc"}).convert("RGB"), int); ok("noir et blanc : plus aucune couleur", np.abs(g[..., 0] - g[..., 2]).max() <= 2)
ok("tout à zéro ne change rien", np.array_equal(np.asarray(P.couleurs(p.base, dict(P.NEUTRE))), np.asarray(p.base)))
s = p.base.point(lambda v: int(v * .4)); r = P.ameliore(s); ok("une photo trop sombre est éclaircie toute seule", moy(P.couleurs(s, {**P.NEUTRE, **r})).mean() > moy(s).mean() + 8)
# --- cadre
p.note(); p.r.update(cadre=P.cadre_pour(900, 600, 1)); ok("un carré est un carré", p.rend().size == (600, 600)); p.note(); p.r.update(cadre=None, quart=1); ok("un quart de tour", p.rend().size == (600, 900)); p.annule(); ok("annuler rend le carré", p.rend().size == (600, 600)); p.refait(); ok("refaire rend le quart de tour", p.rend().size == (600, 900)); p.r.update(quart=0, penche=7); ok("redresser ne laisse aucun coin vide", (np.asarray(p.rend().convert("RGB"), int).sum(-1) > 20).all())
for r in ({"quart": 1}, {"quart": 3, "miroir": True}, {"penche": 9}, {"penche": -12, "quart": 2}, {"miroir": True}):
    q = P.Photo(image=base.copy()); d = ImageDraw.Draw(q.base); d.rectangle((195, 145, 205, 155), fill=(0, 255, 0)); q.r.update(r); v = q.rend(800); a = np.asarray(v.convert("RGB"), int); m = (a[..., 1] > 170) & (a[..., 0] < 110) & (a[..., 2] < 120); yy, xx = np.nonzero(m); u = q.vers_base(xx.mean(), yy.mean(), *v.size); ok(f"un clic retrouve le bon point de la photo {r}", abs(u[0] - 200) < 4 and abs(u[1] - 150) < 4)
# --- cacher pour de vrai
for k in ("carres", "flou", "noir"): q = P.cache(base, (90, 90, 200, 125), k); a, b = (np.asarray(i.crop((95, 95, 195, 120)).convert("L"), np.float32) for i in (base, q)); ok(f"cacher ({k}) : l'adresse n'est plus lisible, le reste ne bouge pas", b.std() < a.std() * .55 and np.array_equal(np.asarray(q.crop((300, 0, 900, 600))), np.asarray(base.crop((300, 0, 900, 600)))))
# --- le fond
m = Image.new("L", base.size, 0); ImageDraw.Draw(m).ellipse((350, 200, 550, 400), fill=255); q = P.Photo(image=base.copy()); q.masque = m; q.r["fond"] = {"t": "vide"}; i = q.rend(); ok("sans fond : le coin est transparent, le sujet non", i.mode == "RGBA" and i.getpixel((5, 5))[3] == 0 and i.getpixel((450, 300))[3] == 255); q.r["fond"] = {"t": "couleur", "c": "#2a5cff"}; ok("fond de couleur", np.abs(moy(q.rend(), (0, 0, 50, 50)) - (42, 92, 255)).max() < 3); Image.new("RGB", (300, 900), (10, 200, 30)).save(T + "/autre.png"); q.r["fond"] = {"t": "image", "f": T + "/autre.png"}; i = q.rend(); ok("une autre photo derrière, sans changer la taille", i.size == base.size and abs(moy(i, (0, 0, 50, 50))[1] - 200) < 4 and moy(i, (440, 290, 460, 310))[0] > 200)
q.r["fond"] = {"t": "vide"}; q.enregistre(T + "/a.png"); ok("le PNG garde la transparence", Image.open(T + "/a.png").getpixel((5, 5))[3] == 0); q.enregistre(T + "/a.jpg"); ok("le JPEG pose le sujet sur du blanc", min(Image.open(T + "/a.jpg").getpixel((5, 5))) > 245)
# --- enregistrer
c = P.copie(f, "retouchée"); p = P.Photo(f); p.r["lumiere"] = 20; p.enregistre(c); e = Image.open(c).getexif(); ok("la copie est à côté, l'original intact", os.path.dirname(c) == T and c != f and open(f, "rb").read() == avant); ok("la copie est droite pour tout le monde", Image.open(c).size == (900, 600) and e.get(0x0112, 1) == 1); ok("deux copies ne s'écrasent pas", P.copie(f, "retouchée") != c)
p = P.Photo(f); p.note(); p.base = P.cache(p.base, (90, 90, 200, 125)); p.enregistre(T + "/cachee.jpg"); e = Image.open(T + "/cachee.jpg").getexif(); ok("après avoir caché une adresse, ni lieu ni vignette ne restent dans la copie", not e.get_ifd(0x8825) and open(T + "/cachee.jpg", "rb").read().count(b"\xff\xd8\xff") == 1)
# --- fichiers piégés
open(T + "/x.jpg", "wb").write(b"\xff\xd8\xffrien du tout"); ok("un faux JPEG est refusé proprement", rate(P.ouvre, T + "/x.jpg")); open(T + "/y.png", "wb").write(open(T + "/a.png", "rb").read()[:900]); ok("un PNG coupé est refusé proprement", rate(P.ouvre, T + "/y.png"))
import struct, zlib
def bloc(t, b): return struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b))
open(T + "/bombe.png", "wb").write(b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", 60000, 60000, 8, 2, 0, 0, 0)) + bloc(b"IDAT", zlib.compress(b"\0" * 1000)) + bloc(b"IEND", b"")); ok("une image piégée de 3,6 milliards de points est refusée", rate(P.ouvre, T + "/bombe.png"))
os.makedirs(T + "/mod"); os.environ["DJET_PINCEAU_MODELES"] = T + "/mod"; ok("sans réseau téléchargé, on le dit", not P.pret("fond") and rate(P.detoure, base))
# --- les affiches
import djet_affiche as A, djet_affiche_modeles as M
from djet_langue import tr
ok("quinze modèles", len(M.MODELES) == 15)
for n, g in M.MODELES:
    d = M.fabrique(g, tr); W, H = d.d["w"], d.d["h"]; t = [o for o in d.d["objets"] if o["t"] == "texte" and o["texte"] != "“"]; ok(f"« {n} » : aucun mot coupé, et les mêmes lignes en vignette", all(A.mise_en_page(None, o).get_line_count() == (lambda l: (l.set_wrap(A.Pango.WrapMode.WORD), l.get_line_count())[1])(A.mise_en_page(None, o)) for o in t)); ok(f"modèle « {n} » : chaque texte tient dans la page", all(o["y"] >= -5 and o["y"] + A.hauteur(o) <= H + 5 and o["x"] >= -5 and o["x"] + o["w"] <= W + 5 for o in t))
d = M.fabrique(M.MODELES[1][1], tr); k, _ = d.ajoute_image(base); next(o for o in d.d["objets"] if o["t"] == "image")["src"] = k; d.garde(T + "/a.affiche"); e = A.lit(T + "/a.affiche"); ok("une affiche rouverte est la même", e.d == d.d and e.images[k] == d.images[k])
for x in ("pdf", "png", "jpg"): A.exporte(e, f"{T}/a4.{x}")
t = subprocess.run(["pdfinfo", T + "/a4.pdf"], capture_output=True, text=True).stdout; ok("le PDF fait une page A4", "Pages:           1" in t and "595" in t and "A4" in t); i = Image.open(T + "/a4.png"); ok("l'image est à la bonne proportion", abs(i.width / i.height - 210 / 297) < .003 and i.width > 1600); ok("la même en JPEG", np.abs(moy(i) - moy(Image.open(T + "/a4.jpg"))).max() < 2)
o = A.objet({"t": "forme", "x": 100, "y": 100, "w": 200, "h": 100, "rot": 90}); ok("un objet tourné se clique là où on le voit", A.dedans(o, 200, 60) and not A.dedans(o, 110, 150))
M2 = {"format": "a4", "objets": [{"t": "texte", "texte": "<b>&\0" * 3000, "taille": 1e99, "x": float("inf") if False else 1e300}, {"t": "image", "src": "../../etc/passwd", "w": -5}, {"t": "rien"}, 12, {"t": "decor", "forme": "rayons", "n": 10 ** 12}, {"t": "forme", "forme": "x", "c": "javascript:"}], "fond": 3}
with zipfile.ZipFile(T + "/m.affiche", "w") as z: z.writestr("affiche.json", json.dumps(M2)); z.writestr("images/../../dehors", b"x"); z.writestr("images/ab", b"pas une image")
e = A.lit(T + "/m.affiche"); A.exporte(e, T + "/m.png"); ok("une affiche piégée s'ouvre sans dégât", len(e.d["objets"]) == 4 and list(e.images) == ["ab"] and not os.path.exists(T + "/dehors")); open(T + "/n.affiche", "wb").write(b"PK rien"); ok("un faux fichier d'affiche est refusé", rate(A.lit, T + "/n.affiche"))
if "--reseau" in sys.argv:
    v = sys.argv[sys.argv.index("--reseau") + 1]; os.environ.pop("DJET_PINCEAU_MODELES"); L = {"fond": "pinceau-fond", "leger": "pinceau-leger", "gomme": "pinceau-gomme"}
    for k in L.values(): ok(f"{k} se télécharge et son empreinte est la bonne", subprocess.run([sys.executable, next(x for x in (ICI + "/files/djet-modele", "/usr/local/bin/djet-modele") if os.path.exists(x)), k], stdout=subprocess.DEVNULL).returncode == 0)
    i = P.ouvre(v)[0]
    for mem in (16, 3): P.memoire = lambda mem=mem: mem; a = np.asarray(P.detoure(i).resize((512, 512)), np.float32) / 255; ok(f"le sujet est détouré ({P.lequel('fond')}) : visage gardé, coin du mur enlevé", a[100:160, 200:250].mean() > .95 and a[:60, -60:].mean() < .05)
    m = Image.new("L", i.size, 0); s = i.width / 512; ImageDraw.Draw(m).rectangle([int(z * s) for z in (120, 390, 200, 470)], fill=255); g = P.gomme(i, m); a, b = (np.asarray(z.convert("RGB").resize((512, 512)), np.float32) for z in (i, g)); ok("la gomme change la zone et rien d'autre", np.abs(a - b)[395:465, 125:195].mean() > 8 and np.abs(a - b)[:350].max() < 4)
print(f"{nb} vérifications réussies")
