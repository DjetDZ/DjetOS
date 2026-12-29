"""L'atlas avec de vraies données : télécharge Monaco, prépare la recherche, dessine, calcule trois trajets"""
import os, sys, tempfile, time
if __name__ == "__main__":
    os.environ["HOME"] = tempfile.mkdtemp(); sys.path.insert(0, "files"); import djet_atlas as A, djet_carte as K; A.P = "files"
    t = time.time(); f = A.installe("europe/monaco"); print("carte et recherche :", round(time.time() - t), "s"); a = A.cherche("casino monte carlo", 43.73, 7.42); b = A.cherche("musée océanographique", 43.73, 7.42); print(a[:2], b[:2]); assert a and b
    x, y = K.tuile(43.7386, 7.4246, 15); s, E = K.dessine([K.Carte(f)], int(x), int(y), 16); assert len(set(s[i:i + 4] for i in range(0, len(s), 4004))) > 6 and len(E) > 10
    P = [a[0][2:4], b[0][2:4]]; M = A.manque(P); assert M == ["E5_N40"]; T = A.poids(M[0]); assert 20 < T < 900; A.prepare_segment(M[0]); R = A.Routeur()
    for m in A.MODES: r = R.trajet(P, m); e = r.etapes(lambda la, lo: (A.pres(la, lo, 30, rues=True) or (None,))[0]); print(m, round(r.metres), "m", round(r.sec / 60), "min", len(e), "étapes", [x[3] for x in e if x[3]][:3]); assert 700 < r.metres < 9000 and len(e) > 3 and any(x[3] for x in e)
    R.ferme(); print("atlas : vraies données justes")
