"""l'installeur de logiciels téléchargés : fiches, refus, AppImage rangée puis enlevée. Dans une image (dpkg, apt)"""
import os, subprocess, sys, tempfile
T = tempfile.mkdtemp(); os.environ["HOME"] = T; sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "../files"), "/usr/share/djetos"]; import djet_paquet as P
n = 0
def ok(t, v, d=""): global n; n += 1; print("OK  " if v else "NON ", t, "" if v else d); v or os._exit(1)
def deb(nom, version="1.0", arch="all", plus="", f=None):
    d = f"{T}/{nom}-{version}"; os.makedirs(d + "/DEBIAN"); os.makedirs(d + "/usr/share/essai"); open(d + f"/usr/share/essai/{nom}", "w").write("x")
    open(d + "/DEBIAN/control", "w").write(f"Package: {nom}\nVersion: {version}\nArchitecture: {arch}\nMaintainer: Atelier d'été <a@b.fr>\nInstalled-Size: 2048\n{plus}Description: Un essai\n Deux lignes\n .\n ici.\n"); f = f or f"{T}/{nom}_{version}.deb"; subprocess.run(["dpkg-deb", "--root-owner-group", "-b", d, f], check=True, capture_output=True); return f
def souci(g):
    try: g(); return None
    except P.Souci as e: return str(e)
a = deb("djet-essai-un", f=T + "/l'été & moi.deb"); d = P.fiche(a); ok("la fiche se lit, sans l'adresse de l'auteur", (d["paquet"], d["version"], d["auteur"], d["taille"], d["titre"], d["texte"], d["etat"]) == ("djet-essai-un", "1.0", "Atelier d'été", 2048 * 1024, "Un essai", "Deux lignes\n\nici.", "neuf"), d)
ok("un .deb est reconnu à son contenu", P.genre(a) == "deb" and P.genre(__file__) is None and souci(lambda: P.genre(T + "/rien")) == "illisible")
open(T + "/coupe.deb", "wb").write(open(a, "rb").read()[:200]); ok("un fichier coupé est refusé", souci(lambda: P.fiche(T + "/coupe.deb")) == "abime")
b = deb("djet-essai-deux", arch="s390x"); ok("un autre processeur est refusé", P.convient(d) and not P.convient(P.fiche(b)))
v = subprocess.run(["dpkg-query", "-W", "-f", "${Version}", "bash"], capture_output=True, text=True).stdout; ok("version plus vieille, plus neuve ou pareille", [P.fiche(deb("bash", x))["etat"] for x in ("0.1", "99", v)] == ["vieux", "nouveau", "pareil"])
if "--apt" in sys.argv:
    P.glob.glob = (lambda g: lambda m, **k: ["x"] if "apt/lists" in m else g(m, **k))(P.glob.glob)
    ok("ce qui serait ajouté est annoncé", P.simule(a) == (["djet-essai-un"], []), P.simule(a)); ok("un élément introuvable est nommé", souci(lambda: P.simule(deb("djet-essai-trois", plus="Depends: libintrouvable99\n"))) == "manque libintrouvable99")
    x, y = P.simule(deb("djet-essai-quatre", plus="Conflicts: xcape\n")); ok("ce qui serait enlevé aussi", "xcape" in y, y)
ok("le nom d'une AppImage se devine", [P.joli(x) for x in ("Krita-5.2-x86_64.AppImage", "/a/mon_outil.appimage", "x86_64.AppImage")] == ["Krita-5.2", "mon outil", "x86 64"], [P.joli(x) for x in ("Krita-5.2-x86_64.AppImage", "/a/mon_outil.appimage", "x86_64.AppImage")])
# une AppImage inventée, dont la fiche essaie de glisser une commande
i = T + "/Mon Outil-x86_64.AppImage"; open(i, "wb").write(b"\x7fELF\x02\x01\x01\x00AI\x02" + bytes(7) + b"\x3e\x00" + bytes(200)); ok("une AppImage est reconnue", P.genre(i) == "appimage" and (P.machine() != "amd64" or P.convient_elf(i)))
def faux(f, d):
    p = d + "/i"; open(p, "wb").write(bytes([137]) + b"PNG" + bytes(9)); return {"Name": "Outil d'été\nExec=rm", "Exec": "rm -rf /", "Comment[fr]": "Pour voir", "Categories": "Graphics;", "Actions": "mal;", "Icon": "x"}, p
P._regarde = faux; nom, k = P.ajoute(i); t = open(f"{P.MENU}/appimage-{k}.desktop").read()
ok("elle est rangée dans le menu, sans ce que sa fiche voulait lancer", not os.path.exists(i) and os.access(f"{P.APPLIS}/{k}.AppImage", os.X_OK) and "rm -rf" not in t and t.count("\nExec=") == 2 and "Actions=retirer;" in t and "mal" not in t and "Comment[fr]=Pour voir" in t and f"Icon={P.ICONES}/{k}.png" in t, t)
ok("et s'enlève en entier", P.nom(k) == nom and (P.retire(k), P.nom(k), os.listdir(P.APPLIS), os.listdir(P.ICONES))[1:] == (None, [], [])); P.retire("../../x"); print(n, "vérifications réussies")
