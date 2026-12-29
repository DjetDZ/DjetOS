"""L'atlas : carte du monde, dessin, recherche, trajets, GPX, catalogue (sans réseau)"""
import json, os, sqlite3, sys, tempfile; os.environ["HOME"] = T = tempfile.mkdtemp(); sys.path.insert(0, "files")
import djet_atlas as A, djet_carte as K, djet_lieux as X; A.P = "files"; X.F = "files/villes.gz"
for la, lo in ((47.64, 6.86), (-33.9, 151.2), (0, 0), (64.1, -21.9)): x, y = K.tuile(la, lo, 15); a, o = K.coin(x, y, 15); assert abs(a - la) < 1e-6 and abs(o - lo) < 1e-6
C = A.catalogue(); N = {c[0]: c for c in C}; assert len(C) > 380 and all(c[2] < c[4] and c[3] < c[5] and c[1] > 0 for c in C) and N["europe/france/franche-comte"][1] < 200 and N["europe/germany"][6] == "DE"
P = [c[0] for c in A.proches(47.64, 6.86)]; assert P[0] == "europe/france/franche-comte" and "europe/france" in P and "asia/japan" not in P, P
try: import cairo
except ImportError: cairo = None
if cairo:      # la terre est de la terre, la mer est de la mer, partout dans le monde et la nuit aussi
    k = [K.Carte("files/monde.map")]
    def couleur(la, lo, nuit=False, z=6): x, y = K.tuile(la, lo, z - 1); b, _ = K.dessine(k, int(x), int(y), z, nuit); i = (int(y % 1 * 512) * 512 + int(x % 1 * 512)) * 4; return "%02x%02x%02x" % (b[i + 2], b[i + 1], b[i])
    for n, F in ((False, K.JOUR), (True, K.NUIT)):
        mer, terre = couleur(45, -30, n), couleur(47, 3, n); assert mer != terre
        for la, lo in ((40, -40), (-20, 80), (43.0, 5.0 - 0.5), (40.0, 135.0), (0, -150), (56, 3)): assert couleur(la, lo, n) == mer, (la, lo)
        for la, lo in ((48.8, 2.3), (36.2, 138.2), (-25, 135), (52, -106), (28, 3), (64.8, -18.5), (-15, -55)): assert couleur(la, lo, n) == terre, (la, lo)
# la recherche, sur un petit index
os.makedirs(T + "/c"); f = T + "/c/x.map"; open(f, "wb").close(); b = sqlite3.connect(f[:-4] + ".index"); b.execute("create table lieux(nom text, plat text, genre text, la real, lo real, ville text)")
for n, g, la, lo, v in (("Belfort", "city", 47.638, 6.863, ""), ("Foussemagne", "village", 47.62, 6.99, ""), ("Gare de Belfort", "🚉", 47.632, 6.854, "Belfort"), ("Citadelle de Besançon", "🏰", 47.23, 6.03, "Besançon"), ("Best Western Citadelle", "🏨", 47.231, 6.026, "Besançon"), ("Pharmacie Arbault", "💊", 47.60, 7.0, "Montreux-Château"), ("Pharmacie du Lion", "💊", 47.64, 6.86, "Belfort"), ("Rue de la République", "rue", 47.637, 6.861, "Belfort"), ("Apotheke am Markt", "💊", 47.9, 7.2, "Testheim")): b.execute("insert into lieux values(?,?,?,?,?,?)", (n, A.plat(f"{n} {v} {A.MOTS.get(g, '')}"), g, la, lo, v))
b.commit(); b.close(); q = lambda t, la=47.63, lo=6.9: [x[0] for x in A.cherche(t, la, lo, F=[f])]
assert q("belfort")[0] == "Belfort" and q("citadelle besancon", 47.231, 6.026)[0] == "Citadelle de Besançon" and q("gare belfort")[0] == "Gare de Belfort" and q("BESANÇON citad")[0].startswith("C")
assert q("pharmacie foussemagne")[0] == "Pharmacie Arbault" and "Apotheke am Markt" in q("pharmacie") and q("rue de la republique belfort")[0] == "Rue de la République" and q("zzzz") == [] and q("zzzz belfort") == []
assert A.cherche("geo:47.64,6.86", F=[f])[0][2:4] == (47.64, 6.86) and A.cherche("91.5, 3.2", F=[f]) == []
# les trajets
assert (A.carre(47.6, 6.8), A.carre(36.7, 3.05), A.carre(-33.9, -60.1), A.carre(51.5, -0.1)) == ("E5_N45", "E0_N35", "W65_S35", "W5_N50") and {"E0_N45", "E5_N45"} <= set(A.carres([(47.6, 6.8), (48.85, 2.35)]))
G = [[6.86 + i * .001, 47.64, 360 + i] for i in range(40)]; t = A.Trajet(G, 2930, 300, 39, [[5, 2, 0, 0, 0], [20, 13, 2, 0, 0], [30, 1, 0, 0, 0]], "auto"); E = t.etapes(lambda la, lo: "Rue A" if lo < 6.879 else "Rue B")
assert E[0][1] == "départ" and E[-1][1] == "arrivée" and E[1][1] == "gauche" and E[2][1:3] == ("rond-point", 2) and len(E) == 4 and all(a[0] <= b[0] for a, b in zip(E, E[1:]))
open(T + "/a.gpx", "w").write(t.gpx("A & <B>")); assert [(round(a, 5), round(o, 5)) for a, o in A.lire_gpx(T + "/a.gpx")] == [(round(a, 5), round(o, 5)) for a, o in t.pts]
for x in ("<html/>", "", '<!DOCTYPE g [<!ENTITY a "b">]><gpx><trkpt lat="1" lon="2"/></gpx>'):
    open(T + "/b.gpx", "w").write(x)
    try: A.lire_gpx(T + "/b.gpx"); assert "ENTITY" not in x and False, x
    except A.Erreur: pass
open(T + "/m.map", "wb").write(open("files/monde.map", "rb").read()[:90000])
try: K.Carte(T + "/m.map"); assert 0
except ValueError: pass
print("atlas : cartes, recherche et trajets justes" + ("" if cairo else " (dessin non essayé : cairo absent)"))
