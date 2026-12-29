"""Les rouages : règles, conditions, horloge, actions sur les fichiers, annulation"""
import os, sys, tempfile, time, zipfile, datetime
T = tempfile.mkdtemp(); os.environ.update(HOME=T, DJET_SYS=T + "/sys", XDG_RUNTIME_DIR=T); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "files")); import djet_rouages as R
n = 0
def ok(x, quoi):
    global n; n += 1
    if not x: sys.exit(f"RATÉ : {quoi}")
def ecris(f, t="x"): os.makedirs(os.path.dirname(f), exist_ok=True); open(f, "w").write(t); return f
R.chemin = lambda d: T + "/" + d[1:].capitalize() if d.startswith("@") else d
# --- un fichier de règles abîmé ou méchant ne donne que des règles sûres
ok(R.propre({"quand": {"t": "commande"}, "alors": [{"t": "message"}]}) is None, "déclencheur inconnu")
ok(R.propre({"quand": {"t": "session"}, "alors": [{"t": "commande", "texte": "rm -rf /"}]}) is None, "action inconnue")
ok(R.propre("x") is None and R.propre({"quand": 3}) is None, "n'importe quoi")
r = R.propre({"quand": {"t": "heure", "heure": "99:99", "jours": [9, "a"], "autre": 1}, "alors": [{"t": "volume", "n": 900}, {"t": "attend", "n": 1e9}, {"t": "theme", "etat": "rouge"}]})
ok(r["quand"] == {"t": "heure", "heure": "18:00", "jours": list(range(7)), "rattrape": False}, "heure impossible"); ok([a.get("n") for a in r["alors"]] == [100, 600, None] and r["alors"][2]["etat"] == "sombre", "valeurs bornées")
ecris(R.CONF, '{"rouages": [3, {"quand": {"t": "session"}, "alors": [{"t": "veille"}]}]}'); ok(len(R.tout()["rouages"]) == 1, "lecture"); ecris(R.CONF, "{abîmé"); ok(R.tout() == {"pause": False, "rouages": []}, "fichier abîmé")
for nom, i in R.IDEES: x = R.propre({**i, "nom": nom}); [os.makedirs(R.chemin(d), exist_ok=True) for d in ("@DOWNLOAD", "@PICTURES", "@DOCUMENTS")]; ok(x and not R.souci(x) and len(x["alors"]) == len(i["alors"]), "idée " + nom)
# --- ce qui manque
P = lambda q, *A, si=(): R.propre({"quand": q, "si": list(si), "alors": list(A)})
ok(R.souci(P({"t": "session"}, {"t": "range"})) == "fichier", "déplacer sans fichier"); ok(R.souci(P({"t": "session"}, {"t": "recupere"})) == "usb", "récupérer sans clé"); ok(R.souci(P({"t": "session"}, {"t": "ouvrir"})) == "app", "sans logiciel"); ok(R.souci(P({"t": "session"}, {"t": "message", "texte": " "})) == "texte", "sans texte")
ok(R.souci(P({"t": "session"}, {"t": "site", "adresse": "file:///etc/passwd"})) == "adresse", "adresse"); ok(R.souci(P({"t": "fichier"}, {"t": "range", "dossier": "@DOWNLOAD"})) == "boucle", "même dossier"); ok(R.souci(P({"t": "fichier", "dossier": "/absent"}, {"t": "reduit"})) == "dossier", "dossier parti")
# --- l'horloge
def a(h, m, j=5, s=0): return time.mktime((2026, 1, j, h, m, s, 0, 0, -1))      # le 5 janvier 2026 est un lundi
q = P({"t": "heure", "heure": "18:00", "jours": [0]}, {"t": "veille"})["quand"]
ok(R.heure_due(q, a(18, 0, s=5), a(17, 59, s=55)), "à l'heure"); ok(not R.heure_due(q, a(18, 0, s=15), a(18, 0, s=5)), "une seule fois"); ok(not R.heure_due(q, a(17, 59), a(17, 58)), "trop tôt"); ok(not R.heure_due(q, a(18, 0, 6, 5), a(17, 59, 6)), "mardi non")
ok(not R.heure_due(q, a(20, 0), a(12, 0)), "PC éteint à 18 h : on n'éteint pas à 20 h"); ok(R.heure_due({**q, "rattrape": True}, a(20, 0), a(12, 0)), "rattrapé si demandé"); ok(not R.heure_due({**q, "rattrape": True}, a(8, 0, 6), a(12, 0)), "pas le lendemain")
q = {"t": "souvent", "n": 30}; ok(R.heure_due(q, 1800, 0) and not R.heure_due(q, 1790, 0), "toutes les 30 min")
R.lieu = lambda: (48.85, 2.35); l, c = R.soleil("lever", datetime.date(2026, 6, 21)), R.soleil("coucher", datetime.date(2026, 6, 21)); ok(l != c and (c - l) % 1440 > 950, "soleil de juin")
# --- les conditions
t = time.localtime(a(23, 30)); E = lambda d, f: [{"t": "entre", "de": d, "a": f}]
ok(R.verifie(E("22:00", "06:00"), t) and not R.verifie(E("06:00", "22:00"), t), "la nuit passe minuit"); ok(R.verifie([{"t": "jours", "jours": [0]}], t) and not R.verifie([{"t": "jours", "jours": [1]}], t), "jour")
B = lambda c, b: (ecris(T + "/sys/BAT0/type", "Battery"), ecris(T + "/sys/BAT0/capacity", str(c)), ecris(T + "/sys/BAT0/status", "Charging" if b else "Discharging"), ecris(T + "/sys/AC/type", "Mains"), ecris(T + "/sys/AC/online", str(int(b))))
ok(R.batterie() == (None, None) and R.verifie([{"t": "secteur", "etat": "branche"}]), "PC de bureau : toujours branché")
B(42, False); ok(R.batterie() == (42, False) and not R.verifie([{"t": "secteur", "etat": "branche"}]), "sur batterie"); B(43, True); ok(R.batterie() == (43, True) and not R.verifie([{"t": "secteur", "etat": "debranche"}]), "branché")
ecris(T + "/sys/SOURIS/type", "Battery"); ecris(T + "/sys/SOURIS/scope", "Device"); ecris(T + "/sys/SOURIS/capacity", "3"); ok(R.batterie()[0] == 43, "la pile de la souris ne compte pas")
# --- les noms de fichiers
D = T + "/Download"
for f, x in (("a.jpg", 1), ("a.JPG", 1), (".a.jpg", 0), ("a.jpg.part", 0), ("a.crdownload", 0), ("a.txt", 0)): ok(R.convient(ecris(f"{D}/{f}"), "images") == bool(x), f)
os.symlink("/etc/passwd", D + "/lien.jpg"); ok(not R.convient(D + "/lien.jpg", "images"), "raccourci refusé"); ok(not R.fini(D + "/a.jpg"), "un morceau à côté"); os.remove(D + "/a.jpg.part"); ok(R.fini(D + "/a.jpg"), "fini"); f = open(D + "/a.jpg", "a"); ok(R.occupe(D + "/a.jpg"), "en cours d'écriture"); f.close(); ok(not R.occupe(D + "/a.jpg"), "libre")
ecris(D + "/x.tar.gz"); ok(R.libre(D, "x.tar.gz") == D + "/x (2).tar.gz" and R.libre(D, "neuf") == D + "/neuf", "nom libre")
# --- agir, puis annuler
r = P({"t": "fichier"}, {"t": "range", "dossier": "@PICTURES", "date": True}); x = {"f": ecris(D + "/p.png", "1")}; os.utime(D + "/p.png", (a(9, 0),) * 2); b = T + "/Pictures/2026/01/p.png"
e = R.joue(r, x); ok(os.path.exists(b) and not os.path.exists(D + "/p.png") and b in x["faits"] and not e["souci"], "rangé par mois"); e2 = R.joue(r, {"f": ecris(D + "/p.png", "2")}); m = time.strftime(f"{T}/Pictures/%Y/%m/p.png"); ok(open(b).read() == "1" and open(m).read() == "2", "jamais écrasé")
ecris(D + "/p.png", "3"); ok(R.defait(e) == 0 and open(D + "/p (2).png").read() == "1" and open(D + "/p.png").read() == "3", "annulé sans écraser"); ok(os.path.realpath(D + "/p (2).png") in R.lire(R.DOS + "/ignore.json", {}), "le gardien laissera ce fichier"); J = R.lire(R.DOS + "/journal.json", []); ok(J[0].get("defait") and not J[0]["defaire"] and not J[1].get("defait"), "journal")
os.remove(m); ok(R.defait(e2) == 1, "déjà parti : on le dit")
e = R.joue(P({"t": "fichier"}, {"t": "copie"}, {"t": "range", "dossier": "@PICTURES"}, {"t": "copie", "dossier": T + "/bis"}), {"f": ecris(D + "/q.txt")}); ok(os.path.exists(T + "/Documents/q.txt") and os.path.exists(T + "/Pictures/q.txt") and os.path.exists(T + "/bis/q.txt") and not os.path.exists(D + "/q.txt"), "la suite travaille sur le fichier déplacé")
e = R.joue(P({"t": "fichier"}, {"t": "copie"}), {"f": D + "/absent"}); ok(e["souci"] == "fichier", "fichier parti")
if not os.system("command -v bsdtar >/dev/null"):
    r = P({"t": "fichier"}, {"t": "decompresse"})
    with zipfile.ZipFile(D + "/m.zip", "w") as z: z.writestr("../dehors.txt", "non")
    e = R.joue(r, {"f": D + "/m.zip"}); ok(e["souci"] == "archive" and not os.path.exists(T + "/dehors.txt") and not os.path.exists(D + "/dehors.txt") and not os.path.exists(D + "/m"), "archive méchante")
    with zipfile.ZipFile(D + "/b.zip", "w", zipfile.ZIP_DEFLATED) as z: z.writestr("a/b.txt", "oui")
    e = R.joue(r, {"f": D + "/b.zip"}); ok(open(D + "/b/a/b.txt").read() == "oui" and e["defaire"] == [["efface", D + "/b"]], "archive")
# --- la clé : rien en double la deuxième fois
K = T + "/cle"; [ecris(f"{K}/DCIM/{i}/IMG_1.JPG", "x" * (i + 1)) for i in range(3)]; ecris(K + "/DCIM/lisezmoi.txt"); r = P({"t": "usb"}, {"t": "recupere", "dossier": T + "/Reprises"}); x = {"mont": K}; R.joue(r, x); ok(x["compte"] == 3 and sum(len(N) for _, _, N in os.walk(T + "/Reprises")) == 3, "trois photos du même nom"); x = {"mont": K}; R.joue(r, x); ok(x["compte"] == 0, "déjà là")
try:
    import gi; gi.require_version("GdkPixbuf", "2.0"); from gi.repository import GdkPixbuf as G
    e = R.joue(P({"t": "fichier"}, {"t": "reduit"}, {"t": "copie"}), {"f": ecris(D + "/faux.jpg", "pas une image")}); ok(e["souci"] == "image" and not e["fait"], "s'arrête à la première action ratée")
    G.Pixbuf.new(G.Colorspace.RGB, False, 8, 4000, 3000).savev(D + "/g.jpg", "jpeg", [], []); e = R.joue(P({"t": "fichier"}, {"t": "reduit", "n": 1000}), {"f": D + "/g.jpg"}); ok(G.Pixbuf.get_file_info(D + "/g.jpg")[1:] == (1000, 750), "réduite"); R.defait(e); ok(G.Pixbuf.get_file_info(D + "/g.jpg")[1:] == (4000, 3000), "l'original revient")
except (ImportError, ValueError): print("(images : pas d'essai ici)")
ok(not R.utile({"pause": True, "rouages": [r]}) and R.utile({"pause": False, "rouages": [r]}) and not R.utile({"pause": False, "rouages": [{**r, "actif": False}]}), "gardien seulement si utile")
print(f"Les rouages : {n} vérifications, tout va bien.")
