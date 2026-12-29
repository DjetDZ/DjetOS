import os, subprocess, sys, tempfile; sys.path.insert(0, "files"); import djet_studio as S
d = tempfile.mkdtemp(); f = lambda n: f"{d}/{n}"; ff = lambda *a: subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True)
ff("-f", "lavfi", "-i", "testsrc=s=1280x720:r=30:d=10", "-f", "lavfi", "-i", "sine=f=440:d=10", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", f("a.mp4")); ff("-f", "lavfi", "-i", "color=red:s=720x1280:r=25:d=4", "-c:v", "libx264", f("b c'é.mp4")); ff("-f", "lavfi", "-i", "sine=f=1200:d=2", f("v.wav"))
a = S.sonde(f("a.mp4")); assert (a["l"], a["h"], a["son"]) == (1280, 720, True) and abs(a["duree"] - 10) < .1; assert not S.sonde(f("b c'é.mp4"))["son"]
M = [(f("a.mp4"), 0, 10), (f("b c'é.mp4"), 0, 4)]; C = S.decoupe(M, 3, 5); assert [x[1:] for x in C] == [(0, 3), (5, 10), (0, 4)] and S.duree(C) == 12; assert [x[1:] for x in S.decoupe(M, 9, 11)] == [(0, 9), (1, 4)]; assert S.decoupe(M, 0, 14) == [] and len(S.decoupe(M, 0, 2)) == 2
assert S.ou(C, 4) == (f("a.mp4"), 6) and S.ou(C, 9) == (f("b c'é.mp4"), 1); assert S.dans((-10, 5, 101, 61), (0, 0, 800, 600)) == (0, 5, 90, 60) and S.dans((900, 0, 50, 50), (0, 0, 800, 600)) is None
p = []; o = S.rendre(C, f("o.mp4"), voix=[(f("v.wav"), 1.5)], titre="L'été : 100 % \"vrai\"\nchez nous", suivi=p.append); r = S.sonde(o); assert abs(r["duree"] - 12) < .15 and (r["l"], r["h"], r["son"]) == (1280, 720, True) and p[-1] > .9, (r, p[-1:])
def niveau(o, t, q): x = subprocess.run(["ffmpeg", "-ss", str(t), "-t", "0.6", "-i", o, "-af", f"bandpass=f={q}:width_type=h:w=60,volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr; return float(x.split("max_volume: ")[1].split(" dB")[0])
assert niveau(o, 2.2, 1200) > -30 and niveau(o, 5, 1200) < -40, "la voix est au bon endroit"; assert niveau(o, 2.4, 440) < niveau(o, 6, 440) - 5, "le son d'origine baisse sous la voix"
from hashlib import md5
assert S.image(o, 1.5)[:4] == b"\x89PNG"; i = lambda t: S.image(o, t, 64); assert md5(i(1.5)).digest() != md5(i(5)).digest()
ff("-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=30:d=20", "-vf", "noise=alls=30:allf=t", "-c:v", "libx264", "-preset", "ultrafast", f("gros.mp4")); o = S.rendre([(f("gros.mp4"), 0, 20)], f("p.mp4"), mo=3); assert os.path.getsize(f("gros.mp4")) > 2e7 and 1e6 < os.path.getsize(o) <= 3e6, (os.path.getsize(f("gros.mp4")), os.path.getsize(o))
for mauvais in ([], [(f("v.txt"), 0, 1)]):
    try: S.rendre(mauvais, f("z.mp4")); assert 0
    except S.Erreur: pass
assert not [x for x in os.listdir(d) if ".part" in x]; print("studio : coupes, voix, titre et taille maximale justes")
