import json, os, shutil, sqlite3, subprocess, sys, tempfile; T = tempfile.mkdtemp(); sys.path.insert(0, "files")
def pc(n):
    global P
    H = f"{T}/home/{n}"; os.makedirs(H, exist_ok=True); os.environ["HOME"] = H; sys.modules.pop("djet_phenix", None); import djet_phenix as P; P.fiche_ = P.fiche; return H
def f(H, p, t): p = f"{H}/{p}"; os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").write(t); return p
k = None; H = pc("samy"); D = T + "/disque"; os.makedirs(D); f(H, "Documents/cv.txt", "mon cv"); f(H, "Documents/[a] b*.txt", "drôle de nom"); f(H, "Images/a.jpg", "x" * 5000); f(H, ".cache/gros", "z" * 9999); f(H, ".config/xfce4/panneau.xml", f'<v value="{H}/Images/a.jpg"/><v value="{H}2/autre"/>'); f(H, ".config/outil", "neuf"); f(H, ".local/share/djetos/jeux.json", json.dumps({"roms": H + "/Roms"})); f(H, ".ssh/id", "cle"); f(H, ".local/share/Steam/x", "steam")
with sqlite3.connect(f"{H}/.local/share/djetos/album.db") as b: b.execute("create table photos(fichier text unique)"); b.execute("insert into photos values(?)", (H + "/Images/a.jpg",))
cle = P.phrase(); assert len(cle) == 29 and P.nettoie(cle.lower().replace("-", " ")) == cle and P.nettoie("ma phrase à moi") == "ma phrase à moi"
c = P.creer(D, cle); assert oct(os.stat(P.CLE).st_mode)[-3:] == "600"; r = P.sauver(); assert P.conf()["fichiers"] >= 8; open(f"{H}/Documents/cv.txt", "w").write("mon cv v2"); P.sauver(); os.remove(f"{H}/Documents/cv.txt"); P.sauver(); S = P.copies(c); assert len(S) == 3 and S[0]["maison"] == H
R = P.cherche(c, "CV.t"); assert len(R) == 2, R; o = P.reprendre(c, R[0]["copie"], R[0]["chemin"], H + "/Documents"); assert open(o).read() == "mon cv v2"; assert open(P.reprendre(c, *[(x["copie"], x["chemin"]) for x in P.cherche(c, "[a] b")][0], H + "/Documents")).read() == "drôle de nom"
assert cle.encode() not in b"".join(open(os.path.join(a, x), "rb").read() for a, _, F in os.walk(D) for x in F) and b"mon cv" not in b"".join(open(os.path.join(a, x), "rb").read() for a, _, F in os.walk(D) for x in F)
P.sauver(); H2 = pc("lina"); f(H2, "Documents/cv.txt", "autre cv"); f(H2, "Images/a.jpg", "x" * 5000); f(H2, ".config/outil", "vieux"); f(H2, ".config/seul", "ici")
try: P.copies(c, "mauvaise"); assert 0
except P.Erreur as e: assert str(e) == "cle", e
s = P.copies(c, cle)[0]; r = P.renaitre(c, s, cle); L = lambda p: open(f"{H2}/{p}").read()
assert L("Documents/cv.txt") == "autre cv" and L("Documents/cv (retrouvé).txt") == "mon cv v2" and r["pareils"] == 1 and r["cote"] == 1, r; assert L(".config/xfce4/panneau.xml") == f'<v value="{H2}/Images/a.jpg"/><v value="{H}2/autre"/>', L(".config/xfce4/panneau.xml"); assert L(".config/outil") == "neuf" and L(".config/seul") == "ici" and L(".ssh/id") == "cle" and json.loads(L(".local/share/djetos/jeux.json"))["roms"] == H2 + "/Roms"
assert not os.path.exists(H2 + "/.local/share/Steam") and not os.path.exists(H2 + "/.cache/gros") and not os.path.exists(P.TMP); assert sqlite3.connect(H2 + "/.local/share/djetos/album.db").execute("select fichier from photos").fetchone()[0] == H2 + "/Images/a.jpg"; a = [os.path.join(x, y) for x, _, F in os.walk(H2 + "/.phenix-avant") for y in F]; assert len(a) == 1 and open(a[0]).read() == "vieux", a
H3 = pc("zoe"); r = P.renaitre(c, s, cle, reglages=False); assert os.path.exists(H3 + "/Images/a.jpg") and not os.path.exists(H3 + "/.ssh"); assert P.propres(["vlc", "a;rm -rf", "--x", "g++"]) == ["vlc", "g++"] and P.propres_flatpak(["org.videolan.VLC", "--user", "a.b"]) == ["org.videolan.VLC"]
H = pc("samy"); shutil.move(c, c + "x")
try: P.sauver(); assert 0
except P.Erreur as e: assert str(e) == "debranche"
print("phénix : copies, fichiers perdus et renaissance sur un autre compte justes"); shutil.rmtree(T)
