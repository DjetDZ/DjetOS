import datetime as D, os, random, shutil, subprocess, sys, tempfile; H = os.environ["HOME"] = tempfile.mkdtemp(); sys.path.insert(0, "files"); import djet_lieux as L; L.F = "files/villes.gz"; import djet_album as A
from PIL import Image, ImageDraw
for n, v in {"IMG_20260812_143005.jpg": (2026, 8, 12, 14, 30, 5), "IMG-20250101-WA0007.jpg": (2025, 1, 1, 12, 0, 0), "PXL_20240229_081500123.jpg": (2024, 2, 29, 8, 15, 0), "Screenshot_2026-03-04-22-10-11-55_app.png": (2026, 3, 4, 22, 10, 11), "2023-07-14 21.05.09.jpg": (2023, 7, 14, 21, 5, 9), "IMG_4417.jpg": None, "20261345.jpg": None, "signal-2026-05-06-101112.jpg": (2026, 5, 6, 10, 11, 12), "123456789012345.jpg": None}.items():
    d = A.date_du_nom(n); assert (d and d.timetuple()[:6]) == v, (n, d)
def image(g, w=1200, h=900):
    r = random.Random(g); i = Image.new("RGB", (w, h), tuple(r.randrange(256) for _ in "rgb")); d = ImageDraw.Draw(i)
    for _ in range(14): x, y = r.randrange(w), r.randrange(h); d.ellipse((x - 200, y - 150, x + 200, y + 150), fill=tuple(r.randrange(256) for _ in "rgb"))
    return i
P = A.dossier(); os.makedirs(P + "/DCIM/Camera"); os.makedirs(P + "/Mariage de Paul")
def photo(f, g, date=None, gps=None, q=92, t=None):
    i = image(g); i = i.resize(t) if t else i; i.save(f, quality=q); o = [f"-DateTimeOriginal={date}"] if date else []
    if gps: o += [f"-GPSLatitude={abs(gps[0])}", f"-GPSLatitudeRef={'N' if gps[0] >= 0 else 'S'}", f"-GPSLongitude={abs(gps[1])}", f"-GPSLongitudeRef={'E' if gps[1] >= 0 else 'W'}"]
    if o: subprocess.run(["exiftool", "-q", "-overwrite_original", *o, f], check=True)
photo(P + "/a.jpg", 1, "2025:08:12 10:00:00", (41.8902, 12.4922)); photo(P + "/DCIM/Camera/b.jpg", 2, "2025:08:13 11:00:00", (43.77, 11.25)); photo(P + "/Mariage de Paul/c.jpg", 3, "2024:06:01 15:00:00", (47.6365, 7.004)); photo(P + "/IMG-20250812-WA0001.jpg", 1, q=60, t=(800, 600)); shutil.copy(P + "/a.jpg", P + "/a (1).jpg"); photo(P + "/d.jpg", 4)
for g in range(10, 50): photo(P + f"/IMG_202601{g % 28 + 1:02}_1000{g}.jpg", g)
assert A.indexer() == 46 and A.indexer() == 0; assert A.compte() == 46
f = lambda q: sorted(os.path.basename(x["fichier"]) for x in A.cherche(q)); assert f("Italie 2025") == ["a (1).jpg", "a.jpg", "b.jpg"], f("Italie 2025"); assert f("foussemagne") == ["c.jpg"] and f("mariage") == ["c.jpg"] and f("août 2025 rome") == ["a (1).jpg", "a.jpg"] and len(f("janvier 2026")) == 40 and f("vidéos") == []
assert {x["ville"]: x["n"] for x in A.lieux()} == {"Rome": 2, "Florence": 1, "Foussemagne": 1}, A.lieux(); assert len(A.souvenirs(D.date(2026, 8, 12))) == 3
d = A.doublons(); assert [(i, [os.path.basename(p["fichier"]) for p in x]) for i, x in d] == [(True, ["a.jpg", "a (1).jpg"]), (False, ["a.jpg", "IMG-20250812-WA0001.jpg"])], [(i, [os.path.basename(p["fichier"]) for p in x]) for i, x in d]
M = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split(); p = A.plan(M); assert len(p) == 44, len(p); assert A.ranger(p) == 44; assert os.path.exists(P + "/2025/08 Août/a.jpg") and os.path.exists(P + "/2025/08 Août/b.jpg") and os.path.exists(P + "/Mariage de Paul/c.jpg") and os.path.exists(P + "/d.jpg"); assert A.indexer() == 0 and not A.plan(M); assert A.annuler() == 44 and os.path.exists(P + "/a.jpg") and os.path.exists(P + "/DCIM/Camera/b.jpg") and not os.path.exists(P + "/2025"); assert A.indexer() == 0
S = H + "/carte/DCIM/100CANON"; os.makedirs(S); shutil.copy(P + "/a.jpg", S + "/IMG_1.jpg"); photo(S + "/IMG_2.jpg", 77, "2026:02:03 10:00:00"); assert A.importer(H + "/carte", M) == (1, 1) and os.path.exists(P + "/2026/02 Février/IMG_2.jpg"); A.indexer(); assert A.importer(H + "/carte", M) == (0, 2)
print("album :", A.compte(), "photos, dates, lieux et doublons justes"); shutil.rmtree(H)
