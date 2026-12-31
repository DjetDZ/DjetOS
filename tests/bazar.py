"""Le bazar : des fichiers piégés, des ajouts puis des retraits dans chaque outil, un catalogue signé, falsifié, périmé, et rien de personnel qui s'échappe.
Avec --reseau : le vrai bazar."""
import base64, http.server, io, json, os, random, shutil, subprocess, sys, tempfile, threading
T = tempfile.mkdtemp(); os.environ.update(HOME=T, GNUPGHOME=T + "/g", XDG_RUNTIME_DIR=T); ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.makedirs(T + "/g", mode=0o700); os.makedirs(T + "/s"); RESEAU = "--reseau" in sys.argv
S_ = http.server.ThreadingHTTPServer(("127.0.0.1", 0), type("Q", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None, "__init__": lambda s, *a, **k: http.server.SimpleHTTPRequestHandler.__init__(s, *a, directory=T + "/s", **k)})); threading.Thread(target=S_.serve_forever, daemon=True).start()
RESEAU or os.environ.update(DJET_BAZAR=f"http://127.0.0.1:{S_.server_port}", DJET_CLE=T + "/cle.gpg"); RESEAU and os.environ.setdefault("DJET_CLE", ICI + "/files/djetos-archive-keyring.gpg"); os.environ["no_proxy"] = "127.0.0.1"; sys.path[:0] = [ICI, ICI + "/files", ICI + "/bazar", "/usr/share/djetos"]; sys.argv = [sys.argv[0]]
import djet_bazar as B
if not RESEAU: import bazar as Z, creations as C, djet_rouages as R, djet_etincelle as E, djet_mentor as M, djet_orchestre as O, djet_affiche as A, djet_horizon as H
from PIL import Image
nb = 0
def ok(t, v): global nb; nb += 1; print(("OK   " if v else "NON  ") + t, flush=True); v or os._exit(1)
def refuse(d, mot=None):
    try: B.lit_octets(d if isinstance(d, bytes) else json.dumps(d).encode()); return False
    except B.Refus as e: return mot is None or str(e) == mot
if RESEAU:
    c, neuf = B.catalogue(); ok(f"le vrai bazar répond : {len(c['creations'])} créations", neuf and len(c["creations"]) >= 40); L = random.Random().sample(c["creations"], 6) + [e for e in c["creations"] if e["genre"] == "paysage"][:1]; ok("sept d'entre elles arrivent entières", all(B.telecharge(e)["nom"] == B.dans(e["nom"], "fr") for e in L)); ok("et leurs vignettes aussi", all(B.vignette(e) for e in c["creations"] if e.get("vignette"))); print(f"{nb} vérifications réussies"); shutil.rmtree(T, ignore_errors=True); os._exit(0)
D = lambda g, c, **k: {"djet": 1, "genre": g, "nom": "Essai", "contenu": c, **k}; img = lambda f="JPEG", t=(300, 200), **k: (lambda o: (Image.new("RGB", t, "#c04040").save(o, f, **k), base64.b64encode(o.getvalue()).decode())[1])(io.BytesIO())
# --- des fichiers piégés
ok("ce qui n'est pas une création est refusé", all(refuse(x, "abime") for x in (b"", b"pas du json", b"[" * 100000, b"\xff\xfe\x00", b"[]", D("programme", {}), {"genre": "rouage"}, D("rouage", 4))) and refuse(D("rouage", {}, djet=2), "recent")); ok("un nom vide ou invisible est refusé", refuse(D("cartes", {"cartes": [["a", "b"]]}, nom="\u200b\u202e  "), "nom"))
p = B.propre(D("rouage", {"nom": "x\u202ey", "quand": {"t": "wifi", "nom": "Box de Samy"}, "si": [{"t": "wifi", "nom": "Travail"}], "alors": [{"t": "ouvrir", "app": "/tmp/mechant.desktop"}, {"t": "site", "adresse": "javascript:alert(1)"}, {"t": "range", "dossier": "/home/autre/secret"}, {"t": "commande", "x": "rm -rf ~"}, {"t": "foyer", "cible": "Chambre de Léo"}, {"t": "message", "texte": "a\x1b[31mb"}]}))["contenu"]; ok("une règle piégée perd ses pièges", "commande" not in str(p) and "mechant" not in str(p) and "javascript" not in str(p) and "secret" not in str(p) and "Samy" not in str(p) and "Travail" not in str(p) and "Léo" not in str(p) and "\x1b" not in str(p) and p["nom"] == "xy")
p = B.propre(D("activite", {"nom": "x", "ouvre": ["djet-album.desktop", "/tmp/x.desktop", "../../x.desktop", "https://x.fr"], "toujours": ["a b.desktop"], "places": {"/home/samy/lettre.odt": [0, 0, 1, 1]}}))["contenu"]; ok("une activité n'ouvre que des logiciels", p["ouvre"] == ["djet-album.desktop"] and p["toujours"] == [] and "samy" not in str(p)); ok("une appli n'est qu'une fiche", refuse(D("appli", {"genre": "calcul", "titre": "x", "champs": [{"id": "a", "nom": "a"}], "resultats": [{"nom": "r", "formule": "__import__('os').system('id')"}]}), "vide") and refuse(D("appli", {"genre": "script"}), "vide"))
bombe = (lambda o: (Image.new("1", (20000, 20000)).save(o, "PNG"), base64.b64encode(o.getvalue()).decode())[1])(io.BytesIO()); ok("une image piégée est refusée", all(refuse(D("paysage", {"images": {"jour": x}}), "image") for x in (bombe, base64.b64encode(b"<svg onload=x>").decode(), base64.b64encode(b"GIF89a" + b"\0" * 50).decode())) and refuse(D("paysage", {"images": {"jour": "%%%"}}), "abime") and refuse(D("paysage", {"images": {"midi": img()}}), "vide"))
x = Image.Exif(); x[0x010F] = "MaMarque"; x.get_ifd(0x8825)[1] = "N"; i = base64.b64decode(B.propre(D("paysage", {"images": {"jour": img(exif=x)}}))["contenu"]["images"]["jour"]); ok("le lieu et l'appareil d'une photo disparaissent", b"MaMarque" not in i and not Image.open(io.BytesIO(i)).getexif())
al = random.Random(5); base = [Z.pour(*x)[1] for g in (C.rouages, C.applis, C.cartes, C.affiches, C.activites) for x in g()]
def abime(x):
    if isinstance(x, dict): x = {k: abime(v) if al.random() < .5 else v for k, v in x.items() if al.random() > .04}; al.random() < .05 and x.update({al.choice(["t", "id", "nom", "zz"]): al.choice([None, -1, 1e308, float("nan"), [], {}, "\0" * 5, True])}); return x
    if isinstance(x, list): x = [abime(v) for v in x if al.random() > .05]; return x * al.choice([1, 1, 1, 3])
    return al.choice([x, x, x, None, "", "é" * 5000, 10 ** 30, -3, [], {"a": 1}, float("inf")])
f = r = 0
for _ in range(1500):
    try: d = B.lit_octets(json.dumps(abime(al.choice(base))).encode()); f += 1; assert B.octets(B.propre(d)) == B.octets(d) or d["genre"] in ("affiche", "rouage", "activite")
    except B.Refus: r += 1
ok(f"1500 créations abîmées au hasard : {r} refusées, {f} réparées, aucune panne", True)
# --- chaque genre entre, et s'enlève
E.BUREAU = T + "/apps"; os.makedirs(R.chemin("@DOWNLOAD"), exist_ok=True); R.veille = lambda: None; H.regle = lambda *a: None; H.fonds = lambda: ["x"]; av = (R.tout(), M.paquets(), O.lire())
for d in base:
    d = B.traduit(d, "de"); i, reste = B.ajoute(d, "essai-" + d["genre"]); p = B.pris()[i]; la = B.la(p)
    if d["genre"] == "affiche": q = A.lit(p["ref"]); la = la and len(q.d["objets"]) == len(d["contenu"]["doc"]["objets"])
    if d["genre"] == "rouage": la = la and next(x for x in R.tout()["rouages"] if x["id"] == p["ref"])["actif"] and not reste
    B.enleve(i)
    if not la or B.la(p) or i in B.pris(): ok(f"{d['nom']} entre et s'enlève", False)
ok(f"{len(base)} créations entrent en allemand et s'enlèvent", (R.tout(), M.paquets(), {k: v for k, v in O.lire().items() if k != "neuf"}) == (av[0], av[1], {k: v for k, v in av[2].items() if k != "neuf"}) and not os.listdir(E.D_))
d = B.propre(D("paysage", {"images": {"jour": img(), "nuit": img("PNG")}})); i, _ = B.ajoute(d); q = H.conf()["paysage"]; ok("un paysage incomplet sert à toute heure", q and all(H.image(m).startswith(B.PAYS) and os.path.exists(H.image(m)) for m in H.MOMENTS) and H.image("soir").endswith("jour.jpg") and H.a_nous(H.image("jour"))); B.enleve(i); ok("et rend celui de DjetOS", H.conf()["paysage"] == "" and H.image("jour").endswith("horizon-jour.jpg") and not os.listdir(B.PAYS))
a = Z.pour(*C.affiches()[0])[1]; i, _ = B.ajoute(a); f = B.pris()[i]["ref"]; open(f, "ab").write(b"x"); B.enleve(i); ok("une affiche que tu as modifiée reste à toi", os.path.exists(f)); r = B.propre(D("rouage", {"quand": {"t": "session"}, "alors": [{"t": "ouvrir", "app": "/x/y.desktop"}]})); i, m = B.ajoute(r); ok("une règle incomplète arrive en pause", m == "app" and not R.tout()["rouages"][0]["actif"]); B.enleve(i); O.ecrire({"activites": [O.activite({"nom": str(k)}, k) for k in range(12)], "propose": True, "marge": 8})
try: B.ajoute(Z.pour(*C.activites()[0])[1]); ok("douze activités, c'est plein", False)
except B.Refus as e: ok("douze activités, c'est plein", str(e) == "plein")
# --- donner les siennes
k = E.creer(E.verifie(C.applis()[0][4]), "phrase secrète"); x = E.lire(k); x["donnees"] = {"lignes": [{"titre": "Mon journal intime"}]}; E.ecrire(k, x); p = M.ajouter("Anglais", [("chat", "cat")])[0]; M.note(1, True); d = B.fabrique("appli", k, "Mes livres", "x", "Samy"); ok("les données et la phrase de départ ne partent pas", "intime" not in str(d) and "secrète" not in str(d) and d["auteur"] == "Samy"); a = O.lire(); vide = {g for g, *_ in B.miennes()}; a["activites"][0]["calme"] = True; O.ecrire(a); ok("tout ce qui est donnable est listé, une activité sans réglage non", "activite" not in vide and {g for g, *_ in B.miennes()} == {"appli", "cartes", "activite"}); f = T + "/a.djet"; open(f, "wb").write(B.octets(B.fabrique("cartes", p, "Anglais"))); ok("un paquet donné se relit", B.lit(f)["contenu"]["cartes"] == [["chat", "cat"]]); ok("ce qui est louche se voit à la relecture", len(Z.signaler(B.propre(D("cartes", {"cartes": [["écris-moi", "a@b.fr ou 06 12 34 56 78, www.x.fr"]]})))) == 3)
i, _ = B.ajoute(Z.pour(*C.applis()[0])[1]); p = B.pris()[i]; a = B.perte(p); x = E.lire(p["ref"]); x["donnees"] = {"lignes": [{"titre": "a"}]}; E.ecrire(p["ref"], x); ok("on prévient avant d'effacer ce que tu y as écrit, sinon non", not a and B.perte(p)); B.enleve(i)
# --- toutes les langues
manque = [(n[0], l) for n in (*C.rouages(), *C.applis(), *C.affiches(), *C.activites()) for l in B.LANGUES[1:] if B.traduit(Z.pour(*n)[1], l)["nom"] == n[2] and n[2] not in ("Photo",)]; ok(f"les nôtres existent en dix langues {[m for m in manque if m[0] != 'activite-photo'][:3]}", len([m for m in manque if m[0] != "activite-photo"]) == 0)
reste = {t for x in C.affiches() for d in [Z.pour(*x)[1]] for t in B.ecrits(d) if t.replace("\u00a0", " ") not in d["textes"]}; ok(f"tous les mots des affiches sont traduits {reste}", not reste); large = [(x[0], l) for x in C.affiches() for l in B.LANGUES for o in B.traduit(Z.pour(*x)[1], l)["contenu"]["doc"]["objets"] if o.get("texte") and (o["y"] < -5 or A.mise_en_page(A.MESURE, o).get_pixel_size()[0] > o["w"] * 1.02)]; ok(f"et tiennent à leur place dans les dix langues {large[:4]}", not large)
# --- le catalogue
g = lambda *a: subprocess.run(["gpg", "--batch", "--quiet", "--pinentry-mode", "loopback", "--passphrase", "", *a], check=True, capture_output=True); g("--quick-gen-key", "essai <e@e.fr>", "ed25519", "sign", "never"); g("--output", T + "/cle.gpg", "--export", "e@e.fr"); os.environ["DJET_SIGNE"] = "e@e.fr"; C.LIEUX = C.LIEUX[:2]; sys.stdout = io.StringIO(); Z.fabriquer(T + "/s", (320, 180)); sys.stdout = sys.__stdout__; c, neuf = B.catalogue(); ok(f"un catalogue de {len(c['creations'])} créations, signé", neuf and len(c["creations"]) == 40); ok("tout se télécharge", all(B.telecharge(e) for e in c["creations"]) and sum(1 for e in c["creations"] if B.vignette(e)) == 8); s = open(T + "/s/catalogue.asc").read()
def sert(t): open(T + "/s/catalogue.asc", "w").write(t)
sert(s.replace("Couvre-feu", "Couvre-toi")); ok("un catalogue retouché n'est pas cru, l'ancien reste", B.catalogue() == (c, False)); shutil.rmtree(B.CACHE)
try: B.catalogue(); ok("sans ancien, il est refusé", False)
except B.Refus as e: ok("sans ancien, il est refusé", str(e) == "signature")
sert(s); B.catalogue(); v = json.loads(s.split("\n\n", 1)[1].split("\n-----BEGIN PGP SIG")[0]); v["date"] = "2020-01-01T00:00:00Z"; v["creations"] = v["creations"][:1]; json.dump(v, open(T + "/s/catalogue.json", "w"), indent=0); Z.signer(T + "/s"); ok("un vieux catalogue bien signé ne remplace pas le nouveau", len(B.catalogue()[0]["creations"]) == 40); sert(s); e = next(e for e in c["creations"] if e["genre"] == "cartes"); shutil.rmtree(B.CACHE + "/c", ignore_errors=True); open(f"{T}/s/c/{e['id']}.djet", "ab").write(b" ")
try: B.telecharge(e); ok("une création échangée en route est refusée", False)
except B.Refus as x: ok("une création échangée en route est refusée", str(x) == "signature")
S_.shutdown(); S_.server_close(); ok("sans Internet, on montre ce qu'on avait", B.catalogue()[1] is False); print(f"{nb} vérifications réussies"); shutil.rmtree(T, ignore_errors=True); os._exit(0)
