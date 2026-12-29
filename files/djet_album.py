"""L'album : date, lieu et doublons des photos. Rien n'est envoyé, rien n'est effacé sans passer par la corbeille."""
import datetime as D, hashlib, json, os, re, shutil, sqlite3, subprocess
import djet_lieux as LX
from djet_langue import CODE as LX_CODE
H = os.path.expanduser("~"); BASE = f"{H}/.local/share/djetos/album.db"; MINI = f"{H}/.cache/djetos/album"
PHOTO = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp", ".gif", ".tif", ".tiff", ".avif", ".dng", ".cr2", ".nef", ".arw"}; VIDEO = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".3gp", ".mts"}
def dossier():
    try: d = subprocess.run(["xdg-user-dir", "PICTURES"], capture_output=True, text=True).stdout.strip()
    except OSError: d = ""
    return d if d and os.path.realpath(d) != os.path.realpath(H) else f"{H}/Images"
def db():
    os.makedirs(os.path.dirname(BASE), mode=0o700, exist_ok=True); b = sqlite3.connect(BASE, timeout=20); b.row_factory = sqlite3.Row
    b.executescript("""create table if not exists photos(id integer primary key, fichier text unique, taille int, modif real, date text, sur int, la real, lo real, ville text, pays text, l int, h int, video int, empreinte text, vue text);
      create index if not exists parDate on photos(date); create table if not exists rangements(id integer primary key, quand text, detail text);"""); os.chmod(BASE, 0o600); return b
def date_du_nom(n):
    """IMG_20260812_143000, IMG-20260812-WA0001, PXL_…, Screenshot_2026-08-12-14-30-00, « 2026-08-12 14.30.00 »"""
    m = re.search(r"(?<!\d)(20[0-4]\d|19[89]\d)[-_.]?(0[1-9]|1[0-2])[-_.]?(0[1-9]|[12]\d|3[01])(?:[-_ T.]+(?:à |at )?([01]\d|2[0-3])[-_.:hH]?([0-5]\d)(?:[-_.:mM]?([0-5]\d))?)?(?!\d{5})", n)
    if not m: return None
    try: return D.datetime(int(m[1]), int(m[2]), int(m[3]), int(m[4] or 12), int(m[5] or 0), int(m[6] or 0))
    except ValueError: return None
def meta(F):
    """{fichier: (date, sûre, latitude, longitude, largeur, hauteur)} lus par exiftool, par paquets"""
    r = {}
    for i in range(0, len(F), 150):
        try: o = json.loads(subprocess.run(["exiftool", "-json", "-fast", "-q", "-m", "-n", "-DateTimeOriginal", "-CreateDate", "-MediaCreateDate", "-GPSLatitude", "-GPSLongitude", "-ImageWidth", "-ImageHeight", "-Orientation", "-@", "-"], input="\n".join(F[i:i + 150]), capture_output=True, text=True, errors="replace").stdout or "[]")
        except (OSError, ValueError): o = []
        for x in o:
            f = x["SourceFile"]; d = None
            for k in ("DateTimeOriginal", "CreateDate", "MediaCreateDate"):
                try: d = D.datetime.strptime(str(x.get(k, ""))[:19], "%Y:%m:%d %H:%M:%S")
                except ValueError: continue
                if 1985 < d.year <= D.date.today().year + 1:
                    if k != "DateTimeOriginal" and os.path.splitext(f)[1].lower() in VIDEO: d = d.replace(tzinfo=D.timezone.utc).astimezone().replace(tzinfo=None)   # les vidéos notent l'heure universelle
                    break
                d = None
            num = lambda v: float(v) if isinstance(v, (int, float)) else None
            la, lo = num(x.get("GPSLatitude")), num(x.get("GPSLongitude"))
            if la is None or lo is None or (la == 0 and lo == 0) or abs(la) > 90 or abs(lo) > 180: la = lo = None
            w, h = x.get("ImageWidth") or 0, x.get("ImageHeight") or 0
            if x.get("Orientation") in (5, 6, 7, 8): w, h = h, w
            r[f] = (d, la, lo, int(w), int(h))
    return r
def fichiers(racine):
    for r, S, F in os.walk(racine):
        S[:] = sorted(s for s in S if not s.startswith(".") and s not in ("Thumbnails", "@eaDir", "node_modules"))
        for f in sorted(F):
            if not f.startswith(".") and os.path.splitext(f)[1].lower() in PHOTO | VIDEO: yield os.path.join(r, f)
def indexer(dit=lambda n, t: None, arret=lambda: False):
    """met la liste à jour : ne relit que ce qui est nouveau ou modifié"""
    b = db(); ici = {x["fichier"]: (x["taille"], x["modif"]) for x in b.execute("select fichier, taille, modif from photos")}; vus = set(); neuf = []
    for f in fichiers(dossier()):
        try: s = os.stat(f)
        except OSError: continue
        if s.st_size < 200: continue
        vus.add(f)
        if ici.get(f) != (s.st_size, s.st_mtime): neuf.append((f, s))
    b.executemany("delete from photos where fichier=?", [(f,) for f in ici if f not in vus]); b.commit()
    for i in range(0, len(neuf), 150):
        if arret(): break
        P = neuf[i:i + 150]; M = meta([f for f, _ in P])
        for f, s in P:
            d, la, lo, w, h = M.get(f, (None, None, None, 0, 0)); sur = 1
            if not d: d = date_du_nom(os.path.basename(f))
            if not d: d = D.datetime.fromtimestamp(s.st_mtime); sur = 0
            v = LX.ville(la, lo) if la is not None else None
            b.execute("insert or replace into photos(fichier,taille,modif,date,sur,la,lo,ville,pays,l,h,video) values(?,?,?,?,?,?,?,?,?,?,?,?)", (f, s.st_size, s.st_mtime, d.isoformat(" ", "seconds"), sur, la, lo, v and v[0], v and v[1], w, h, int(os.path.splitext(f)[1].lower() in VIDEO)))
        b.commit(); dit(min(i + 150, len(neuf)), len(neuf))
    return len(neuf)
MOIS = {}
for _g, _n in enumerate("janvier january enero يناير|fevrier february febrero فبراير|mars march marzo مارس|avril april abril أبريل|mai may mayo مايو|juin june junio يونيو|juillet july julio يوليو|aout august agosto أغسطس|septembre september septiembre سبتمبر|octobre october octubre أكتوبر|novembre november noviembre نوفمبر|decembre december diciembre ديسمبر".split("|")):
    for _m in _n.split(): MOIS[LX.plat(_m)] = f"{_g + 1:02}"
for _n in ("januar februar märz april mai juni juli august september oktober november dezember", "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre", "janeiro fevereiro - abril maio junho julho agosto setembro outubro novembro dezembro", "januari februari maart april mei juni juli augustus september oktober november december",
           "styczeń luty marzec kwiecień maj czerwiec lipiec sierpień wrzesień październik listopad grudzień", "stycznia lutego marca kwietnia maja czerwca lipca sierpnia września października listopada grudnia", "ocak şubat mart nisan mayıs haziran temmuz ağustos eylül ekim kasım aralık"):
    for _g, _m in enumerate(_n.split()): _m != "-" and MOIS.setdefault(LX.plat(_m), f"{_g + 1:02}")
if LX_CODE == "pt": MOIS["marco"] = "03"   # ailleurs, Marco est un prénom
def cherche(q="", limite=None, apres=0, langue="fr"):
    """« Rome », « août 2025 », « vidéos Belfort 2024 », « Italie »"""
    w, a = [], []
    for m in re.findall(r"\"[^\"]+\"|\S+", q):
        p = LX.plat(m.strip('"'))
        if re.fullmatch(r"(?:19|20)\d\d", p): w.append("substr(date,1,4)=?"); a.append(p)
        elif p in MOIS: w.append("substr(date,6,2)=?"); a.append(MOIS[p])
        elif p in ("video", "videos", "film", "films", "filme", "filmy", "filmler", "filmati", "wideo", "فيديو"): w.append("video=1")
        elif p in ("photo", "photos", "foto", "fotos", "foto's", "fotografie", "zdjecia", "zdjecie", "bilder", "fotograflar", "صور"): w.append("video=0")
        elif p in ("a", "au", "en", "de", "du", "le", "la", "les", "in", "at", "the", "my", "mes", "im", "aus", "von", "i", "di", "del", "em", "do", "da", "op", "van", "w", "z", "we"): continue
        else: w.append("trouve(ville,pays,fichier,?)"); a.append(p)
    b = db(); b.create_function("trouve", 4, lambda v, c, f, p: int(p in LX.plat(f"{v or ''} {LX.nom(v, langue, c) if v else ''} {LX.pays(c, langue) if c else ''} {os.path.relpath(f, dossier())}")))
    return [dict(x) for x in b.execute("select * from photos" + (" where " + " and ".join(w) if w else "") + " order by date desc, fichier" + (f" limit {int(limite)} offset {int(apres)}" if limite else ""), a)]
def compte(): return db().execute("select count(*) from photos").fetchone()[0]
def lieux(): return [dict(x) for x in db().execute("select ville, pays, count(*) n, max(date) dernier, min(date) premier, (select fichier from photos q where q.ville=p.ville and q.pays=p.pays and video=0 order by date desc limit 1) f, max(id) id from photos p where ville is not null group by ville, pays order by n desc, ville")]
def souvenirs(jour=None):
    """les photos prises ce jour-là les années passées"""
    j = jour or D.date.today(); return [dict(x) for x in db().execute("select * from photos where substr(date,6,5)=? and substr(date,1,4)<? and sur=1 order by date desc", (f"{j:%m-%d}", str(j.year)))]
# --- miniatures et ressemblance
def mini(p, cote=320):
    """le chemin de la miniature, fabriquée au besoin ; None si l'image est illisible. Calcule aussi l'empreinte visuelle"""
    f = p["fichier"]; o = os.path.join(MINI, hashlib.md5(f"{f}{p['modif']}".encode()).hexdigest() + ".jpg")
    if os.path.exists(o): return o
    os.makedirs(MINI, mode=0o700, exist_ok=True); import gi; gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf, GLib
    t = o + ".tmp.jpg"
    try:
        if p["video"]:
            subprocess.run(["ffmpegthumbnailer", "-i", f, "-o", t, "-s", str(cote), "-c", "jpeg"], capture_output=True, timeout=30)
            if not os.path.exists(t): return None
        else:
            x = GdkPixbuf.Pixbuf.new_from_file_at_scale(f, cote, cote, True).apply_embedded_orientation()
            if x.get_has_alpha(): x = x.composite_color_simple(x.get_width(), x.get_height(), GdkPixbuf.InterpType.NEAREST, 255, 8, 0xffffff, 0xffffff)
            x.savev(t, "jpeg", ["quality"], ["82"])
        os.replace(t, o); return o
    except (GLib.Error, OSError, subprocess.SubprocessError): return None
def empreinte(m):
    """256 bits qui décrivent l'image : deux copies d'une même photo donnent presque les mêmes, même recompressées ou rétrécies"""
    from PIL import Image
    g = Image.open(m).convert("L"); a = list(g.resize((9, 8), Image.BOX).getdata()); b = list(g.resize((8, 9), Image.BOX).getdata()); c = list(g.resize((12, 11), Image.BOX).getdata()); n = 0
    for y in range(8):
        for x in range(8): n = n << 1 | (a[y * 9 + x] > a[y * 9 + x + 1])
    for y in range(8):
        for x in range(8): n = n << 1 | (b[y * 8 + x] > b[y * 8 + x + 8])
    s = sorted(c); k = s[len(s) // 2]
    for v in c[:128]: n = n << 1 | (v > k)
    return f"{n:064x}" + ("" if s[-1] - s[0] > 24 else "-")   # le tiret : image presque unie, rien à comparer
def doublons(dit=lambda n, t: None, arret=lambda: False):
    """[(identiques, [photos])] ; la meilleure version vient en premier"""
    b = db(); P = [dict(x) for x in b.execute("select * from photos order by date, fichier")]; g = {}; r = []; pris = set()
    for p in P: g.setdefault(p["taille"], []).append(p)
    def note(p): return (-(p["l"] * p["h"]), -(p["la"] is not None), -p["sur"], -p["taille"], bool(re.search(r"\(\d+\)|copie|copy|whatsapp|-wa\d", p["fichier"].lower())), len(p["fichier"]), p["fichier"])
    for L in g.values():   # mêmes octets
        if len(L) < 2: continue
        e = {}
        for p in L:
            try:
                with open(p["fichier"], "rb") as f: e.setdefault(hashlib.file_digest(f, "sha256").digest(), []).append(p)
            except OSError: pass
        for x in e.values():
            if len(x) > 1: x.sort(key=note); r.append((True, x)); pris.update(p["id"] for p in x[1:])
    S = [p for p in P if not p["video"]]; av = 0
    for p in S:
        av += 1
        if arret(): return r
        if p["empreinte"] is None:
            m = mini(p)
            try: p["empreinte"] = empreinte(m) if m else "-"
            except OSError: p["empreinte"] = "-"
            b.execute("update photos set empreinte=? where id=?", (p["empreinte"], p["id"]))
            if av % 40 == 0: b.commit(); dit(av, len(S))
    b.commit(); S = [p for p in S if p["id"] not in pris and not p["empreinte"].endswith("-")]
    try: import numpy as np
    except ImportError: return r
    if len(S) > 1:
        A = np.array([[int(p["empreinte"][i:i + 16], 16) for i in range(0, 64, 16)] for p in S], "u8"); q = np.array([(p["l"] or 1) / (p["h"] or 1) for p in S]); T = np.array([p["l"] * p["h"] for p in S], "f8"); bits = np.array([bin(i).count("1") for i in range(65536)], "u1"); pere = list(range(len(S)))
        def chef(i):
            while pere[i] != i: pere[i] = pere[pere[i]]; i = pere[i]
            return i
        for i in range(len(S) - 1):
            j = np.nonzero(np.abs(q[i + 1:] / q[i] - 1) < .04)[0] + i + 1
            if not len(j): continue
            d = bits[(A[j] ^ A[i]).view("u2").reshape(len(j), 16)].sum(1)
            for k in j[(d <= 14)]:
                if S[i]["fichier"].lower().find("screen") < 0 and "capture" not in S[i]["fichier"].lower() or (A[k] == A[i]).all() and T[k] == T[i]: pere[chef(int(k))] = chef(i)
        e = {}
        for i, p in enumerate(S): e.setdefault(chef(i), []).append(p)
        r += [(False, sorted(x, key=note)) for x in e.values() if len(x) > 1]
    return r
def corbeille(F):
    n = 0
    for f in F:
        if subprocess.run(["gio", "trash", "--", f], capture_output=True).returncode == 0: n += 1; b = db(); b.execute("delete from photos where fichier=?", (f,)); b.commit()
    return n
# --- ranger et importer
VRAC = re.compile(r"^(?:dcim|camera|cam[ée]ra|\d{3}[a-z_\d]{3,5}|whatsapp (?:images|video)|import.*|t[ée]l[ée]phone|phone|sent|private|download.*|t[ée]l[ée]chargements)$", re.I)
def libre(d, n):
    a, e = os.path.splitext(n); o = os.path.join(d, n); k = 2
    while os.path.exists(o): o = os.path.join(d, f"{a} ({k}){e}"); k += 1
    return o
def plan(noms):
    """[(de, vers)] : les photos en vrac vont dans Année/08 Août. Les dossiers que tu as nommés toi-même ne sont jamais touchés"""
    r, o = dossier(), []
    for p in db().execute("select * from photos where sur=1 order by date"):
        c = os.path.relpath(os.path.dirname(p["fichier"]), r).split(os.sep)
        if c != ["."] and not all(VRAC.match(x) for x in c): continue
        o.append((p["fichier"], os.path.join(r, p["date"][:4], f"{p['date'][5:7]} {noms[int(p['date'][5:7]) - 1].capitalize()}")))
    return o
def ranger(P):
    f = []; b = db()
    for a, d in P:
        try: os.makedirs(d, exist_ok=True); n = libre(d, os.path.basename(a)); shutil.move(a, n)
        except OSError: continue
        f.append((a, n)); b.execute("update or replace photos set fichier=? where fichier=?", (n, a))
    if f: b.execute("insert into rangements(quand, detail) values(?,?)", (D.datetime.now().isoformat(" ", "seconds"), json.dumps(f)))
    b.commit(); return len(f)
def annulable(): x = db().execute("select * from rangements order by id desc limit 1").fetchone(); return x and dict(x)
def annuler():
    x = annulable(); n = 0
    if not x: return 0
    b = db()
    for a, c in reversed(json.loads(x["detail"])):
        if os.path.exists(c) and not os.path.exists(a):
            try: os.makedirs(os.path.dirname(a), exist_ok=True); shutil.move(c, a); n += 1; b.execute("update or replace photos set fichier=? where fichier=?", (a, c)); os.removedirs(os.path.dirname(c))
            except OSError: pass
    b.execute("delete from rangements where id=?", (x["id"],)); b.commit(); return n
def importer(src, noms, dit=lambda n, t: None, arret=lambda: False):
    """copie les photos d'une carte, d'une clé ou d'un téléphone, sauf celles qui sont déjà là"""
    F = list(fichiers(src)); T = {}; n = deja = 0; r = dossier()
    for x in db().execute("select fichier, taille from photos"): T.setdefault(x["taille"], []).append(x["fichier"])
    def h(f):
        with open(f, "rb") as x: return hashlib.file_digest(x, "sha256").digest()
    M = meta(F)
    for i, f in enumerate(F):
        if arret(): break
        dit(i, len(F))
        try:
            s = os.stat(f)
            if s.st_size in T and any(os.path.exists(g) and h(g) == h(f) for g in T[s.st_size]): deja += 1; continue
            d = M.get(f, (None,))[0] or date_du_nom(os.path.basename(f)) or D.datetime.fromtimestamp(s.st_mtime); o = os.path.join(r, f"{d:%Y}", f"{d:%m} {noms[d.month - 1].capitalize()}"); os.makedirs(o, exist_ok=True); o = libre(o, os.path.basename(f)); shutil.copy2(f, o + ".part"); os.replace(o + ".part", o); T.setdefault(s.st_size, []).append(o); n += 1
        except OSError: continue
    return n, deja
