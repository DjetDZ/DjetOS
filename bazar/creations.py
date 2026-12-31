"""Les premières créations du bazar, faites par DjetOS. Chacune donne (identifiant, genre, nom, mot, contenu)."""
import base64, io, os, sys
ICI = os.path.dirname(os.path.abspath(__file__)); LANGUES = ("fr", "en", "es", "ar", "de", "it", "pt", "nl", "pl", "tr")
TEXTES = {c[0]: dict(zip(LANGUES[1:], c[1:])) for c in (l.rstrip("\n").split("|") for l in open(ICI + "/textes.txt", encoding="utf-8")) if len(c) == 10}
LIEUX = (("cimes", "Cimes", "Des sommets dans la brume, derrière une rangée de sapins."), ("dunes", "Dunes", "Le désert, du premier rayon à la nuit étoilée."), ("lac", "Lac de montagne", "L'eau calme renvoie les montagnes."), ("foret", "Forêt de sapins", "Des arbres à perte de vue, plan après plan."), ("ville", "La ville au bord de l'eau", "Le soir, les fenêtres s'allument une à une."), ("ocean", "Le phare", "Une île, un phare, et la mer jusqu'au bout."), ("aurore", "Aurore boréale", "La nuit, des rideaux de lumière sur le fjord."), ("orbite", "Sous les anneaux", "Une géante gazeuse, vue depuis sa lune."))
def paysages(taille=(2560, 1440)):
    sys.path.insert(0, ICI); import paysages as P
    for i, n, m in LIEUX:
        I = {}
        for q in P.CIELS: o = io.BytesIO(); P.image(i, q, *taille).save(o, "JPEG", quality=92, subsampling=0); I[q] = base64.b64encode(o.getvalue()).decode()
        yield "paysage-" + i, "paysage", n, m, {"images": I}
J5 = [0, 1, 2, 3, 4]
def R(i, n, m, quand, alors, si=()): return "rouage-" + i, "rouage", n, m, {"nom": n, "quand": quand, "si": list(si), "alors": alors}
def rouages(): return [
 R("yeux", "Reposer mes yeux", "Toutes les vingt minutes en journée, un rappel pour regarder au loin.", {"t": "souvent", "n": 20}, [{"t": "message", "texte": "Regarde au loin pendant vingt secondes."}], [{"t": "entre", "de": "08:30", "a": "18:30"}]),
 R("eau", "Boire de l'eau", "Toutes les heures et demie, un petit rappel.", {"t": "souvent", "n": 90}, [{"t": "message", "texte": "Un verre d'eau ?"}], [{"t": "entre", "de": "08:00", "a": "21:00"}]),
 R("couvre-feu", "Couvre-feu", "À 22 h 30, l'écran baisse, passe en sombre et les notifications se taisent.", {"t": "heure", "heure": "22:30"}, [{"t": "theme", "etat": "sombre"}, {"t": "luminosite", "n": 35}, {"t": "calme", "etat": "allume"}]),
 R("matinee", "Matinée tranquille", "En semaine à 9 h, 50 minutes de concentration sans notification.", {"t": "heure", "heure": "09:00", "jours": J5}, [{"t": "concentre", "n": 50}]),
 R("photos", "Alléger les photos reçues", "Une photo téléchargée est réduite à 1920 points, prête à envoyer.", {"t": "fichier", "dossier": "@DOWNLOAD", "genre": "images"}, [{"t": "reduit", "n": 1920}]),
 R("batterie", "Dernière chance", "À 10 % de batterie, le PC économise, baisse l'écran et te le dit.", {"t": "batterie", "n": 10}, [{"t": "energie", "etat": "economie"}, {"t": "luminosite", "n": 20}, {"t": "message", "texte": "Il ne reste presque plus de batterie. Branche le PC."}]),
 R("cafe", "Café et silence", "Quand je verrouille le PC, la musique s'arrête.", {"t": "verrou", "etat": "verrouille"}, [{"t": "pause"}]),
 R("ecran", "Deuxième écran, fenêtres rangées", "Dès que je branche un écran, les fenêtres se rangent.", {"t": "ecran", "etat": "branche"}, [{"t": "attend", "n": 3}, {"t": "fenetres"}]),
 R("vendredi", "Bilan du vendredi", "Le vendredi à 17 h, une sauvegarde et un mot pour souffler.", {"t": "heure", "heure": "17:00", "jours": [4]}, [{"t": "sauvegarde"}, {"t": "message", "texte": "La semaine est finie. Bon week-end !"}])]
def ch(i, n, t="nombre", u="", d=None): return {"id": i, "nom": n, "unite": u, **({"type": t} if d is None else {"depart": d})}
def f(n, x, u=""): return {"nom": n, "formule": x, "unite": u}
def b(n, o, c=""): return {"nom": n, "operation": o, "champ": c}
def E(i, n, m, genre, **k): return "appli-" + i, "appli", n, m, {"genre": genre, "titre": n, **k}
def applis(): return [
 E("lectures", "Mes lectures", "Les livres lus, leur note et le nombre de pages.", "suivi", champs=[ch("fini", "Fini le", "date"), ch("titre", "Titre", "texte"), ch("auteur", "Auteur", "texte"), ch("pages", "Pages"), ch("note", "Note sur 10")], calculs=[], bilans=[b("Livres", "nombre"), b("Pages lues", "somme", "pages"), b("Note moyenne", "moyenne", "note")]),
 E("sorties", "Mes sorties à pied", "Distance et durée, avec l'allure calculée toute seule.", "suivi", champs=[ch("jour", "Date", "date"), ch("distance", "Distance", u="km"), ch("duree", "Durée", u="min")], calculs=[f("Allure", "duree / distance", "min/km")], bilans=[b("Distance totale", "somme", "distance"), b("Sorties", "nombre")]),
 E("voiture", "La voiture", "Ce que coûte un trajet en essence, à partager à plusieurs.", "calcul", champs=[ch("distance", "Distance", u="km", d=120), ch("conso", "Litres aux 100 km", u="L", d=6.5), ch("prix", "Prix du litre", u="€", d=1.8), ch("passagers", "Passagers", d=3)], resultats=[f("Coût du trajet", "distance * conso / 100 * prix", "€"), f("Chacun paie", "distance * conso / 100 * prix / passagers", "€")]),
 E("kilo", "Le moins cher au kilo", "Compare deux paquets de taille différente.", "calcul", champs=[ch("prix_a", "Prix du paquet A", u="€", d=2.4), ch("poids_a", "Grammes du paquet A", u="g", d=500), ch("prix_b", "Prix du paquet B", u="€", d=4.2), ch("poids_b", "Grammes du paquet B", u="g", d=1000)], resultats=[f("Kilo du paquet A", "prix_a / poids_a * 1000", "€"), f("Kilo du paquet B", "prix_b / poids_b * 1000", "€")]),
 E("peinture", "Peindre une pièce", "Combien de litres acheter, selon les murs et les couches.", "calcul", champs=[ch("longueur", "Longueur", u="m", d=4), ch("largeur", "Largeur", u="m", d=3), ch("hauteur", "Hauteur", u="m", d=2.5), ch("couches", "Couches", d=2), ch("rendement", "Mètres carrés par litre", u="m²", d=10)], resultats=[f("Surface des murs", "(longueur + largeur) * 2 * hauteur", "m²"), f("Peinture à prévoir", "(longueur + largeur) * 2 * hauteur * couches / rendement", "L")]),
 E("recette", "Recette pour plus de monde", "Une quantité prévue pour quatre, recalculée pour huit.", "calcul", champs=[ch("quantite", "Quantité de la recette", d=250), ch("prevue", "Prévue pour", d=4), ch("serons", "Nous serons", d=8)], resultats=[f("Il en faut", "quantite / prevue * serons")]),
 E("oeufs", "Œufs à la minute", "À la coque, mollet ou dur : lance-le quand l'eau bout.", "minuteur", etapes=[{"nom": "À la coque", "secondes": 180}, {"nom": "Mollet", "secondes": 180}, {"nom": "Dur", "secondes": 240}], tours=1),
 E("fractionne", "Fractionné 30-30", "Trente secondes vite, trente secondes doucement, dix fois.", "minuteur", etapes=[{"nom": "Vite", "secondes": 30}, {"nom": "Doucement", "secondes": 30}], tours=10),
 E("menage", "Ménage de la semaine", "La liste se vide toute seule chaque lundi.", "cases", cases=["Poussière", "Aspirateur", "Salle de bain", "Cuisine", "Draps", "Poubelles", "Plantes"], remise="chaque_semaine"),
 E("vaisselle", "Qui s'y colle ?", "Tire au sort qui fait la vaisselle. Mets vos prénoms.", "tirage", elements=["Moi", "Toi", "L'autre"], mode="un_seul", equipes=2),
 E("valise", "Valise de week-end", "L'essentiel, à cocher avant de fermer la porte.", "cases", cases=["Papiers", "Chargeur", "Brosse à dents", "Médicaments", "Vêtements", "Clés"], remise="jamais")]
MORSE = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ1234567890", ".- -... -.-. -.. . ..-. --. .... .. .--- -.- .-.. -- -. --- .--. --.- .-. ... - ..- ...- .-- -..- -.-- --.. .---- ..--- ...-- ....- ..... -.... --... ---.. ----. -----".split()))
RADIO = "Alfa Bravo Charlie Delta Echo Foxtrot Golf Hotel India Juliett Kilo Lima Mike November Oscar Papa Quebec Romeo Sierra Tango Uniform Victor Whiskey X-ray Yankee Zulu".split()
ROMAJI = "a i u e o ka ki ku ke ko sa shi su se so ta chi tsu te to na ni nu ne no ha hi fu he ho ma mi mu me mo ya yu yo ra ri ru re ro wa wo n".split(); HIRA = "あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわをん"
CYR = "А a,Б b,В v,Г g,Д d,Е e / ye,Ё yo,Ж zh,З z,И i,Й y,К k,Л l,М m,Н n,О o,П p,Р r,С s,Т t,У u,Ф f,Х kh,Ц ts,Ч ch,Ш sh,Щ shch,Ъ —,Ы y,Ь ',Э e,Ю yu,Я ya"
BRAILLE = dict(zip("abcdefghijklmnopqrstuvwxyz", "⠁⠃⠉⠙⠑⠋⠛⠓⠊⠚⠅⠇⠍⠝⠕⠏⠟⠗⠎⠞⠥⠧⠺⠭⠽⠵"))
def romain(n):
    r = ""
    for v, s in ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")): k, n = divmod(n, v); r += s * k
    return r
def K(i, n, m, L): return "cartes-" + i, "cartes", n, m, {"nom": n, "cartes": [[str(a), str(x)] for a, x in L]}
def cartes(): return [
 K("morse", "Code Morse", "Les lettres et les chiffres, en points et en traits.", [(k, v.replace(".", "·").replace("-", "–")) for k, v in MORSE.items()]), K("radio", "Alphabet radio", "Alfa, Bravo, Charlie : pour épeler au téléphone.", [(w[0], w) for w in RADIO]),
 K("romains", "Chiffres romains", "De I à MMXXVI.", [(romain(n), n) for n in (*range(1, 21), 24, 29, 30, 40, 44, 49, 50, 60, 90, 99, 100, 400, 444, 500, 900, 1000, 1492, 1789, 1914, 1969, 2000, 2026)]), K("hiragana", "Hiragana", "Les 46 signes de base du japonais.", zip(HIRA, ROMAJI)), K("katakana", "Katakana", "Les 46 signes des mots venus d'ailleurs.", [(chr(ord(h) + 96), r) for h, r in zip(HIRA, ROMAJI)]),
 K("cyrillique", "Alphabet cyrillique", "Les lettres du russe et comment les écrire chez nous.", [(x.split(" ", 1)[0] + " " + x.split(" ", 1)[0].lower(), x.split(" ", 1)[1]) for x in CYR.split(",")]), K("braille", "Braille", "Les 26 lettres en points.", [(v, k) for k, v in BRAILLE.items()]), K("carres", "Carrés et cubes", "Les carrés jusqu'à 25, les cubes jusqu'à 12.", [(f"{n}²", n * n) for n in range(2, 26)] + [(f"{n}³", n ** 3) for n in range(2, 13)])]
def affiches():
    from djet_affiche_modeles import T, F, D, page
    N = lambda i, n, m, d: ("affiche-" + i, "affiche", n, m, {"doc": d}); return [
     N("wifi", "Le Wi-Fi des invités", "À imprimer et à poser dans l'entrée.", page("a5", "#0b3d5c", [D("vagues", 0, 1350, 1480, 750, ["#0f5c80", "#1593a8", "#5fd4c4"], 3), T("Bienvenue !", 120, 130, 1240, 360, "Pacifico", "#ffffff"), T("Voici notre Wi-Fi", 200, 520, 1080, 150, "Inter", "#a8e6e0", gras=True), F("arrondi", 130, 760, 1220, 560, "#ffffff"), T("Réseau : MaisonNet", 190, 810, 1100, 210, "Inter", "#0b3d5c", gras=True), T("Mot de passe : à remplir", 190, 1050, 1100, 210, "Inter", "#0b3d5c", gras=True)])),
     N("voisins", "Fête des voisins", "Une grande table, une date, et chacun apporte un plat.", page("a4", "#fff1d6", [F("rond", 1180, -420, 1300, 1300, "#ffc83d"), D("fanions", -40, 0, 2180, 360, ["#e4572e", "#17bebb", "#2e282a", "#ffc83d"], 14), T("Fête des voisins", 150, 560, 1800, 900, "Lobster", "#e4572e"), F("arrondi", 250, 1590, 1600, 330, "#17bebb"), T("Vendredi 29 mai, dès 19 h", 310, 1620, 1480, 270, "Inter", "#ffffff", gras=True), T("Dans la cour", 350, 2000, 1400, 230, "Inter", "#2e282a", gras=True), T("Chacun apporte un plat à partager", 250, 2260, 1600, 260, "Caveat", "#2e282a", gras=True), F("rect", 0, 2720, 2100, 250, "#e4572e")])),
     N("peinture", "Peinture fraîche", "Une grande étiquette qu'on voit de loin.", page("a4p", "#ffd400", [D("bandes", 0, 0, 2970, 260, ["#111111", "#ffd400"], 22), D("bandes", 0, 1840, 2970, 260, ["#111111", "#ffd400"], 22), T("Peinture fraîche", 180, 420, 2610, 860, "Anton", "#111111", maj=True), T("Ne pas toucher", 500, 1330, 1970, 380, "Inter", "#111111", gras=True)])),
     N("annee", "Bonne année", "Une carte de vœux à envoyer ou à imprimer.", page("carte", "#0b1040", [D("confettis", 0, 0, 1480, 1050, ["#ffd447", "#ff5fa8", "#3ddbe0", "#ffffff"], 90, graine=8), F("eclat", 90, 90, 260, 260, "#ffd447"), F("etoile", 1230, 90, 170, 170, "#ff5fa8"), T("Bonne année", 160, 250, 1160, 380, "Pacifico", "#ffffff", ombre=True), T("Santé, rires et belles surprises !", 230, 690, 1020, 130, "Inter", "#ffd447", gras=True)], "#3a1470", 60)),
     N("merci", "Merci", "Un mot simple, sur un beau dégradé.", page("carre", "#ff6b6b", [F("coeur", 390, 130, 300, 270, "#ffffff", opac=.92), T("Merci", 90, 410, 900, 400, "Lobster", "#ffffff", ombre=True), T("du fond du cœur", 190, 830, 700, 110, "Inter", "#fff3e0", gras=True)], "#5f27cd", 50)),
     N("chut", "Ne pas déranger", "Pour la porte de la chambre ou du bureau.", page("a5", "#1d2b53", [F("rond", 340, 230, 800, 800, "#ffe08a"), F("rond", 560, 130, 760, 760, "#1d2b53"), F("etoile", 1020, 300, 120, 120, "#ffffff"), F("etoile", 1190, 560, 70, 70, "#ffffff"), F("etoile", 880, 620, 60, 60, "#ffffff"), T("Ne pas déranger", 120, 1130, 1240, 460, "Righteous", "#ffffff"), T("En pleine concentration", 200, 1660, 1080, 170, "Inter", "#ffe08a", gras=True)]))]
def A(i, n, m, icone, couleur, ouvre, **k): return "activite-" + i, "activite", n, m, {"nom": n, "icone": icone, "couleur": couleur, "ouvre": [x + ".desktop" for x in ouvre], "forme": "moitie", **k}
def activites(): return [
 A("ecrire", "Écrire", "Un texte et un navigateur côte à côte, sans notification.", "travail", "#60a5fa", ("libreoffice-writer", "org.gnome.Epiphany"), calme=True, seules=True, part=.6), A("photo", "Photo", "L'album et Le pinceau, chacun à sa place.", "creation", "#fb7185", ("djet-album", "djet-pinceau"), seules=True),
 A("detente", "Musique et détente", "La scène et La bibliothèque, pour ne rien faire d'autre.", "detente", "#a78bfa", ("djet-scene", "djet-bibliotheque"), calme=True), A("revisions", "Révisions", "Les cartes du mentor à gauche, le cours à droite.", "etudes", "#4ade80", ("djet-mentor", "org.gnome.Epiphany"), calme=True, seules=True)]
def toutes(taille=(2560, 1440)):
    for f_ in (lambda: paysages(taille), rouages, applis, cartes, affiches, activites): yield from f_()
