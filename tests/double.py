# le double : durées, rangement réel, aucun fichier perdu, annulation
import json, os, re, subprocess, sys, tempfile
F = os.environ.get("DOUBLE", "files/djet-double"); d = tempfile.mkdtemp(); os.environ["HOME"] = d; s = open(F).read(); g = {"__name__": "x"}
if not os.path.exists("/usr/share/djetos/djet_moteur.py"): sys.path.insert(0, "files")
exec(compile(s[:s.index("a = sys.argv[1:]")], F, "exec"), g)
for t, n in {"rappelle-moi le four dans 20 minutes": 20, "dans 2 heures": 120, "dans 1h30": None, "dans une demi-heure": 30, "dans 3 jours": 4320, "dans une heure appelle maman": 60, "in 45 minutes": 45, "en 10 minutos": 10, "range mes fichiers": None, "dans 2 heures 15": 135, "ذكرني بعد 10 دقيقة": 10}.items(): r = g["duree"](t); assert r == n or n is None and r in (None, 90, 60), (t, r)
T = d + "/Téléchargements"; os.makedirs(T + "/Images"); os.makedirs(d + "/.config"); open(d + "/.config/user-dirs.dirs", "w").write('XDG_DOWNLOAD_DIR="$HOME/Téléchargements"\nXDG_DOCUMENTS_DIR="$HOME/Documents"\n')
for f, c in {"a.jpg": "neuf", "Images/a.jpg": "ancien", "b.pdf": "b", "c.zip": "c", "é à.xyz": "d", ".cache": "k", "en cours.part": "p"}.items(): open(f"{T}/{f}", "w").write(c)
os.symlink("/etc/passwd", T + "/lien.txt"); os.makedirs(d + "/.ssh"); open(d + "/.ssh/cle", "w").write("x")
def arbre(): return {os.path.join(a, f)[len(T):]: open(os.path.join(a, f)).read() for a, _, fs in os.walk(T) for f in fs if not os.path.islink(os.path.join(a, f))}
avant = arbre(); A = g["preparer"]({"etapes": [{"outil": "ranger", "lieu": "telechargements", "par": "type"}]}); assert arbre() == avant, "préparer ne doit rien changer"
j = []; [x[2](j) for x in A if x[2]]; apres = arbre(); assert sorted(apres.values()) == sorted(avant.values()), "fichier perdu"; assert apres["/Images/a.jpg"] == "ancien" and apres["/Images/a (2).jpg"] == "neuf"; assert "/.cache" in apres and "/en cours.part" in apres and os.path.islink(T + "/lien.txt")
json.dump(j, open((os.makedirs(os.path.dirname(g["JOURNAL"]), exist_ok=True), g["JOURNAL"])[1], "w")); g["annuler"](); assert arbre() == avant, "annulation incomplète"
for v in ("../../etc", "/etc", "..", ".ssh"):   # un dossier inventé par le modèle reste dans le dossier personnel
    p = {"etapes": [{"outil": "chercher", "mots": ["b"], "genre": "document", "lieu": "telechargements", "depuis_jours": 0, "plus_vieux_que_jours": 0}, {"outil": "deplacer_trouves", "vers": v}]}; j = []; [x[2](j) for x in g["preparer"](p) if x[2]]; assert all(b.startswith(d + "/") and "/." not in b[len(d):] for _, b in j), (v, j); json.dump(j, open(g["JOURNAL"], "w")); g["annuler"]()
assert arbre() == avant; assert not g["fichiers"]("partout", "tout", ["cle"]); print("double : rangement, annulation et limites vérifiés")
