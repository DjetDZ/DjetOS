# phrases dites comme dans la vraie vie, et ce que DjetOS doit en faire
import re, sys
s = open("files/djet-ecoute").read(); exec(re.sub(r"from djet_langue.*", "tr = str; CODE = 'fr'", s[:s.index("def modele():")]))
L = {"navigateur web": "web", "vlc media player": "vlc", "vlc": "vlc", "libreoffice writer": "writer", "libreoffice calc": "calc", "gimp": "gimp", "steam": "steam", "firefox": "ff", "gnu image manipulation program": "gimp"}
CAS = {"monte le son": "volume+", "baisse un peu le volume": "volume-", "mets le son à cinquante pour cent": "volume", "coupe le son": "muet", "remets le son": "son", "je n'ai plus de son": "aide", "le son ne marche pas": "aide",
 "ouvre internet": "ouvrir:internet", "ouvre-moi mes documents": "ouvrir:documents", "lance vlc": "ouvrir:vlc", "peux-tu ouvrir gimp": "ouvrir:gimp", "ouvre le tableur": "ouvrir:tableur", "ouvre mes photos": "ouvrir:photos", "lance steam": "ouvrir:steam",
 "éteins l'ordinateur": "eteindre", "redémarre le pc": "redemarrer", "mets l'ordinateur en veille": "veille", "verrouille la session": "verrouiller", "quelle heure est-il": "heure", "quel jour on est": "date", "l'heure est fausse": "aide",
 "fais une capture d'écran": "capture", "active le mode jeu": "jeu-on", "coupe le mode jeu": "jeu-off", "mets le thème clair": "theme-clair", "cherche une recette de crêpes": "chercher:une recette de crepes", "recherche sur internet le temps à belfort": "chercher:le temps a belfort",
 "baisse la luminosité": "luminosite-", "je n'arrive pas à imprimer": "aide", "ouvre le machin truc": "inconnu:machin truc", "mets à jour": "maj", "annule": "annuler", "elle s'appelle ainsi à cause de son eau très salée due à un fort courant": "aide", "ouvre la boutique": "ouvrir:boutique", "écris ce que je dis": "dictee", "lance la dictée": "dictee", "lis le texte de cette image": "copiste", "le bluetooth ne trouve pas mon casque": "aide", "je ne trouve plus ma clé usb": "aide", "lance fox": "ouvrir:fox", "": "rien", "comment va la batterie de l'ordinateur": "aide", "quel est l'état du disque": "sante"}
ko = [(k, v, comprendre(k, L)[0]) for k, v in CAS.items() if comprendre(k, L)[0] != v]
assert not ko, ko
assert choisir("jeu verrouille écran une quatre", "verrouille écran quatre", .98) == "jeu verrouille écran une quatre"; assert choisir("montluçon", "monte son", .99) == "monte le son"; assert choisir("mon écran est tout noir", "verrouille l' écran", .9) == "mon écran est tout noir"
for t, n in {"quatre vingt dix sept": 97, "soixante et onze": 71, "trente cinq": 35, "cent": 100, "a 40 pour cent": 40}.items(): assert nombre(t) == n, (t, nombre(t))
print("murmure :", len(CAS), "phrases comprises")
