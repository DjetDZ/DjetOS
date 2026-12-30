"""Le labo en vrai : chaque site officiel répond, puis un petit système tourne, est mis de côté, repris, photographié, et échange des fichiers.  python3 tests/labo_reel.py"""
import os, sys, tempfile, time, urllib.request
T = tempfile.mkdtemp(prefix="lab"); os.environ.update(DJET_LABO=T + "/l"); sys.path.insert(0, "files"); import djet_labo as L
rates = []
for c in L.CATALOGUE:
    try: u, h, n = L.derniere(c[7]); r = urllib.request.urlopen(urllib.request.Request(u, method="HEAD", headers={"User-Agent": "DjetOS"}), timeout=60); g = int(r.headers.get("Content-Length") or 0) / 1e9; print("OK", c[1], n, f"{g:.1f} Go"); assert g > .05
    except L.Souci as x: print("--", c[1], x); str(x) != "pasencore" and rates.append(c[1])
    except Exception as x: print("--", c[1], type(x).__name__, x); rates.append(c[1])
print("accélération :", L.acceleration()); a = next(c for c in L.CATALOGUE if c[0] == "alpine"); f = L.telecharge(*L.derniere(a[7]))
def chrono(quoi, g): t = time.time(); r = g(); print(f"{quoi} : {time.time() - t:.1f} s", flush=True); return r
for fw, fam in (("bios", "linux"), ("uefi", "linux"), ("uefi-sur", "windows")):
    l = L.cree("Essai " + fw, fam, f, 1024, 2, 8, fw); chrono(fw + ", allumé", lambda: L.demarre(l)); assert L.en_marche(l); time.sleep(4); chrono("de côté", lambda: L.met_de_cote(l)); assert l["pose"] and not L.en_marche(l); chrono("repris", lambda: L.demarre(l)); time.sleep(20)
    p = chrono("photo", lambda: L.photographie(l)); open(T + "/été.txt", "w").write("x"); L.branche(l, [T + "/été.txt"]); time.sleep(3); assert L.reprend(l, T + "/recu")[1] == []; L.reseau(l, False); L.reseau(l, True); L.coupe(l); assert not L.en_marche(l); L.revient(l, p); assert L.en_marche(l); L.coupe(l); assert [x[0] for x in L.photos(l)] == [p]; L.oublie_photo(l, p); assert not L.photos(l); L.efface(l)
print("Le labo : un système allumé, mis de côté, repris, photographié"); sys.exit("sites à revoir : " + ", ".join(rates) if rates else 0)
