"""La loupe : retrouver n'importe quoi sur ce PC. L'index reste ici, lisible par toi seul ; rien n'est envoyé."""
import ast, calendar, datetime as D, glob, html, json, math, os, re, sqlite3, subprocess, sys, time, unicodedata, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
H = os.path.expanduser("~"); DOS = H + "/.local/share/djetos"; BASE = DOS + "/loupe.db"; CONF = H + "/.config/djetos-loupe.json"
def plat(t): t = unicodedata.normalize("NFD", t.lower().replace("œ", "oe").replace("æ", "ae").replace("ß", "ss").replace("ł", "l").replace("ı", "i").replace("’", "'")); return "".join(c for c in t if unicodedata.category(c) != "Mn")
def mots_de(t): return re.findall(r"[^\W_]+", plat(t))
def memoire(): return int(re.search(r"MemTotal:\s*(\d+)", open("/proc/meminfo").read())[1]) / 1048576
def conf(**k):
    """dedans : lire l'intérieur des documents ; photos : lire le texte des images ; pages : chercher dans les pages visitées ; exclus : dossiers laissés de côté"""
    try: c = json.load(open(CONF)); c = c if isinstance(c, dict) else {}
    except (OSError, ValueError): c = {}
    c = {"dedans": memoire() > 2.6, "photos": False, "pages": False, "exclus": [], **c}
    if k: c.update(k); os.makedirs(os.path.dirname(CONF), exist_ok=True); json.dump(c, open(CONF + ".n", "w"), ensure_ascii=False); os.replace(CONF + ".n", CONF)
    return c
# --- les genres de fichiers, et les mots qui les désignent dans les dix langues
GENRES = {
 "photo": (".jpg .jpeg .png .heic .heif .webp .gif .tif .tiff .avif .bmp .svg .dng .cr2 .nef .arw", "photo photos image images foto fotos bild bilder imagen imagenes immagine immagini imagem imagens afbeelding afbeeldingen picture pictures zdjecie zdjecia obraz obrazy fotograf fotograflar resim resimler صورة صور"),
 "video": (".mp4 .mov .m4v .mkv .webm .avi .3gp .mts .mpg .wmv", "video videos film films pelicula peliculas filme filmy filmler wideo movie movies فيديو"),
 "musique": (".mp3 .flac .ogg .opus .m4a .wav .aac .wma", "musique musiques music audio chanson chansons song songs musica cancion canciones musik lied lieder canzone canzoni muziek nummer muzyka piosenka muzik sarki موسيقى أغنية"),
 "pdf": (".pdf", "pdf pdfs"),
 "texte": (".odt .docx .doc .rtf .txt .md .tex .pages", "word lettre lettres texte textes letter letters carta cartas brief briefe lettera lettere brieven list listy mektup رسالة"),
 "tableau": (".ods .xlsx .xls .csv .tsv", "excel tableau tableaux tableur spreadsheet spreadsheets hoja tabelle tabellen tabella planilha folha rekenblad arkusz tablo جدول"),
 "presentation": (".odp .pptx .ppt", "powerpoint presentation presentations diaporama diapo slides presentacion prasentation presentazione apresentacao presentatie prezentacja sunum عرض"),
 "livre": (".epub .cbz .cbr .cb7 .mobi .azw3", "livre livres ebook book books libro libros buch bucher livro livros boek boeken ksiazka ksiazki kitap kitaplar كتاب"),
 "archive": (".zip .7z .rar .tar .gz .xz .bz2 .tgz .iso .img", "archive archives zip archivo archiv archivio arquivo archief archiwum arsiv"),
 "dossier": ("", "dossier dossiers folder folders carpeta carpetas ordner cartella cartelle pasta pastas map mappen katalog folder klasor klasorler مجلد")}
EXT = {e: g for g, (x, _) in GENRES.items() for e in x.split()}; MOT_GENRE = {plat(m): g for g, (_, x) in GENRES.items() for m in x.split()}
def genre(n): return EXT.get(os.path.splitext(n)[1].lower(), "fichier")
VIDES = set("de du des le la les l d un une mon ma mes a au aux en et dans sur pour par qui que the of my in on at to and from el los las del mi mis y di il lo gli i un der die das den dem ein eine mein meine von vom im am und o os do da dos das meu minha e het een mijn van met w z na i moj moja bir ve من في على".split())
CHERCHER = set("cherche chercher trouve trouver ou est retrouve ouvre find search open where busca buscar encuentra donde suche finde wo cerca trova dove procura encontra onde zoek vind waar szukaj znajdz gdzie bul ara nerede ابحث".split())
# --- les dates dites avec des mots
_M = """janvier janv january jan enero januar gennaio janeiro januari styczen stycznia ocak يناير|fevrier fev february feb febrero februar febbraio fevereiro februari luty lutego subat فبراير|mars march mar marzo marz maart marca marzec mart مارس|avril avr april apr abril aprile kwiecien kwietnia nisan أبريل|mai may mayo maggio maio mei maj maja mayis مايو|juin june jun junio juni giugno junho czerwiec czerwca haziran يونيو|juillet juil july jul julio juli luglio julho lipiec lipca temmuz يوليو|aout august aug agosto augustus sierpien sierpnia agustos أغسطس|septembre sept september sep septiembre settembre setembro wrzesien wrzesnia eylul سبتمبر|octobre oct october octubre oktober ottobre outubro pazdziernik pazdziernika ekim أكتوبر|novembre nov november noviembre novembro listopad listopada kasim نوفمبر|decembre dec december diciembre dezember dicembre dezembro grudzien grudnia aralik ديسمبر"""
MOIS = {plat(m): i + 1 for i, g in enumerate(_M.split("|")) for m in g.split()}
QUAND = [(r"aujourd'?hui|today|hoy|heute|oggi|hoje|vandaag|dzisiaj|dzis|bugun|اليوم", "jour", 0), (r"avant[- ]hier|anteayer|vorgestern|anteontem|eergisteren|przedwczoraj", "jour", -2), (r"hier|yesterday|ayer|gestern|ieri|ontem|gisteren|wczoraj|dun|أمس", "jour", -1),
 (r"(?:cette|la) semaine(?! derniere| passee)|this week|esta semana|diese woche|questa settimana|deze week|w tym tygodniu|bu hafta|هذا الاسبوع", "semaine", 0), (r"(?:la )?semaine (?:derniere|passee)|last week|(?:la )?semana pasada|letzte woche|(?:la )?settimana scorsa|(?:na )?semana passada|vorige week|w zeszlym tygodniu|gecen hafta|الاسبوع الماضي", "semaine", -1),
 (r"ce mois(?:-ci)?|this month|este mes|diesen monat|questo mese|deze maand|w tym miesiacu|bu ay|هذا الشهر", "mois", 0), (r"(?:le )?mois (?:dernier|passe)|last month|(?:el )?mes pasado|letzten monat|(?:il )?mese scorso|(?:no )?mes passado|vorige maand|w zeszlym miesiacu|gecen ay|الشهر الماضي", "mois", -1),
 (r"cette annee|this year|este ano|dieses jahr|quest'?anno|dit jaar|w tym roku|bu yil|هذه السنة", "an", 0), (r"(?:l'|l )?an(?:nee)? (?:derniere?|passee?)|last year|(?:el )?ano pasado|letztes jahr|(?:l'?)?anno scorso|(?:no )?ano passado|vorig jaar|w zeszlym roku|gecen yil|السنة الماضية", "an", -1)]
def _bornes(quoi, n, j):
    if quoi == "jour": a = j + D.timedelta(n); return a, a + D.timedelta(1)
    if quoi == "semaine": a = j - D.timedelta(j.weekday()) + D.timedelta(7 * n); return a, a + D.timedelta(7)
    if quoi == "mois": k = j.year * 12 + j.month - 1 + n; f = lambda k: D.date(k // 12, k % 12 + 1, 1); return f(k), f(k + 1)
    return D.date(j.year + n, 1, 1), D.date(j.year + n + 1, 1, 1)
def comprendre(q, j=None):
    """« photos de rome en août 2025 » → les mots, le genre et la période"""
    j = j or D.date.today(); p = plat(q).strip(); r = dict(genre=None, debut=None, fin=None, tous=mots_de(q))
    if m := re.fullmatch(r'"(.+)"', q.strip()): r["mots"] = mots_de(m[1]); r["exact"] = plat(m[1]); return r
    for e, quoi, n in QUAND:
        if m := re.search(rf"(?<!\w)(?:{plat(e)})(?!\w)", p): r["debut"], r["fin"] = _bornes(quoi, n, j); p = p[:m.start()] + " " + p[m.end():]; break
    w = re.findall(r"\.?[^\W_]+", p); reste = []; mo = an = None
    for i, x in enumerate(w):
        if not r["debut"] and re.fullmatch(r"(?:19|20)\d\d", x) and an is None and int(x) <= j.year + 1: an = int(x)
        elif not r["debut"] and x in MOIS and mo is None and (len(x) > 3 or i + 1 < len(w) and re.fullmatch(r"(?:19|20)\d\d", w[i + 1])): mo = MOIS[x]
        elif x.lstrip(".") in MOT_GENRE and r["genre"] is None: r["genre"] = MOT_GENRE[x.lstrip(".")]
        elif x[0] == "." and x in EXT and r["genre"] is None: r["genre"] = x
        elif x in VIDES or i == 0 and x in CHERCHER and len(w) > 1: continue
        else: reste.append(x.lstrip("."))
    if an or mo:
        if mo: a = an or (j.year if mo <= j.month else j.year - 1); r["debut"], r["fin"] = D.date(a, mo, 1), D.date(a + mo // 12, mo % 12 + 1, 1)
        else: r["debut"], r["fin"] = D.date(an, 1, 1), D.date(an + 1, 1, 1); r["an"] = str(an)      # l'année peut aussi être dans le nom
        if mo and an: r["an"] = str(an)
    r["mots"] = reste; return r
# --- l'index
def db():
    os.makedirs(DOS, mode=0o700, exist_ok=True); neuf = not os.path.exists(BASE); b = sqlite3.connect(BASE, timeout=20); b.row_factory = sqlite3.Row
    if neuf: os.chmod(BASE, 0o600)
    b.execute("pragma journal_mode=wal"); b.executescript("""create table if not exists fichiers(id integer primary key, chemin text unique, plat text, genre text, date real, taille integer, lu integer default 0);
      create index if not exists parDate on fichiers(date); create table if not exists choix(cle text, quoi text, n integer, quand real, primary key(cle, quoi)); create table if not exists etat(cle text primary key, valeur text);""")
    try: b.execute("select rowid from texte limit 0")
    except sqlite3.OperationalError: b.execute("create virtual table texte using fts5(t, content='', contentless_delete=1, tokenize='unicode61 remove_diacritics 2', prefix='2 3')")
    return b
def note(b, k, v): b.execute("insert or replace into etat values(?,?)", (k, str(v)))
def lu(b, k, d=None): x = b.execute("select valeur from etat where cle=?", (k,)).fetchone(); return x[0] if x else d
JAMAIS = {"node_modules", "__pycache__", "site-packages", "venv", "lost+found", "Cache", "cache", "target", "steamapps", "snap"}
def parcourt(racine, exclus=()):
    """(chemin, date, taille, est un dossier) ; ni fichiers cachés, ni liens, ni autre disque : le coffre ouvert et Android restent dehors"""
    try: dev = os.stat(racine).st_dev
    except OSError: return
    P = [racine]; exclus = {os.path.abspath(os.path.expanduser(x)) for x in exclus}
    while P:
        try: L = list(os.scandir(P.pop()))
        except OSError: continue
        noms = {e.name for e in L}
        if ".nomedia" in noms and ".loupe-non" in noms or ".loupe-non" in noms: continue
        for e in L:
            if e.name[0] == "." or e.name[-1] == "~" or e.path in exclus: continue
            try:
                if e.is_symlink(): continue
                s = e.stat(follow_symlinks=False); d = e.is_dir(follow_symlinks=False)
            except OSError: continue
            if d:
                if e.name in JAMAIS or s.st_dev != dev: continue
                P.append(e.path)
            elif not e.is_file(follow_symlinks=False): continue
            yield e.path, s.st_mtime, s.st_size, d
def noms(b=None, c=None):
    """met à jour la liste des fichiers ; rend (nouveaux ou changés, disparus)"""
    b = b or db(); c = c or conf(); A = {x["chemin"]: (x["id"], x["date"], x["taille"]) for x in b.execute("select id,chemin,date,taille from fichiers")}; n = 0; neuf, vieux = [], []
    for f, d, t, dos in parcourt(H, c["exclus"]):
        try: f.encode()
        except UnicodeEncodeError: continue      # un nom illisible ne peut pas être rangé
        a = A.pop(f, None)
        if a is None: neuf.append((f, plat(os.path.relpath(f, H)), "dossier" if dos else genre(f), d, 0 if dos else t))
        elif a[1] != d or not dos and a[2] != t: vieux.append((d, 0 if dos else t, a[0])); n += not dos
    b.executemany("insert into fichiers(chemin,plat,genre,date,taille) values(?,?,?,?,?)", neuf); b.executemany("update fichiers set date=?, taille=?, lu=0 where id=?", vieux)
    b.executemany("delete from texte where rowid=?", [(x[0],) for x in A.values()]); b.executemany("delete from fichiers where id=?", [(x[0],) for x in A.values()]); note(b, "noms", time.time()); b.commit(); return len(neuf) + n, len(A)
# --- l'intérieur des documents
MAX = 400_000; LISIBLES = {".txt", ".md", ".csv", ".tsv", ".tex", ".srt", ".html", ".htm", ".xml", ".rtf", ".eml", ".ics", ".vcf", ".odt", ".ods", ".odp", ".docx", ".xlsx", ".pptx", ".pdf", ".epub"}; IMAGES = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".bmp"}
SECRET = re.compile(r"(?i)(mot|mots)[ _-]*de[ _-]*passe|password|passwort|contrase|\bcodes?[ _-]*(secret|pin)|recovery|cle[ _-]*de[ _-]*secours|\.(key|pem|kdbx|gpg|asc)$")      # on trouve ces fichiers par leur nom, jamais par leur contenu
def _xml(b): return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<(?:/?(?:w:p|text:p|text:h|a:p|w:tab|w:br|table:table-cell|row|si|p|div|br|h\d|li|td)\b)[^>]*>", " ", re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", b.decode("utf-8", "replace"))) )).split())
def _zip(f, motif, n=60):
    r, reste = [], 12_000_000
    with zipfile.ZipFile(f) as z:
        for i in sorted((i for i in z.infolist() if re.search(motif, i.filename)), key=lambda i: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", i.filename)])[:n]:
            with z.open(i) as h: d = h.read(max(0, reste))      # une archive piégée ne remplit pas la mémoire
            reste -= len(d); r.append(_xml(d))
            if reste <= 0 or sum(map(len, r)) > MAX: break
    return " ".join(r)
def texte_de(f, photos=False):
    """le texte d'un document, ou "" ; lève une erreur si le fichier est abîmé"""
    e = os.path.splitext(f)[1].lower()
    if SECRET.search(os.path.basename(f)): return ""
    if e == ".pdf": return " ".join(subprocess.run(["pdftotext", "-q", "-l", "80", "--", f, "-"], capture_output=True, timeout=30).stdout[:MAX * 2].decode("utf-8", "replace").split())[:MAX]
    if e in (".odt", ".ods", ".odp"): return _zip(f, r"^content\.xml$")[:MAX]
    if e == ".docx": return _zip(f, r"^word/(document|header\d*|footer\d*|footnotes)\.xml$")[:MAX]
    if e == ".xlsx": return _zip(f, r"^xl/(sharedStrings|worksheets/sheet\d+)\.xml$")[:MAX]
    if e == ".pptx": return _zip(f, r"^ppt/slides/slide\d+\.xml$")[:MAX]
    if e == ".epub": return _zip(f, r"\.x?html?$", 400)[:MAX]
    if e in IMAGES:
        if not photos: return ""
        r = subprocess.run(["tesseract", f, "-", "-l", langues_ocr(), "--psm", "11"], capture_output=True, timeout=60, env={**os.environ, "OMP_THREAD_LIMIT": "1"}); t = " ".join(r.stdout.decode("utf-8", "replace").split()); return t[:MAX] if len(re.findall(r"[^\W\d_]{4,}", t)) >= 3 else ""      # du bruit dans une photo de vacances n'est pas du texte
    if e not in LISIBLES: return ""
    b = open(f, "rb").read(3_000_000)
    if b"\0" in b[:4000] and b[:2] not in (b"\xff\xfe", b"\xfe\xff"): return ""
    t = next((x for x in (_essaie(b, c) for c in (("utf-16",) if b[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "cp1252", "latin-1"))) if x is not None), "")
    if e == ".eml":
        import email, email.policy; m = email.message_from_bytes(b, policy=email.policy.default); p = m.get_body(("plain", "html")); t = f"{m['subject'] or ''} {m['from'] or ''} " + (_xml(p.get_content().encode()) if p else "")
    elif e in (".html", ".htm", ".xml"): t = _xml(t.encode())
    elif e == ".rtf": t = re.sub(r"\\'([0-9a-f]{2})", lambda m: bytes.fromhex(m[1]).decode("cp1252", "replace"), t); t = re.sub(r"\{\\\*[^{}]*\}|\\[a-z]+-?\d* ?|[{}]", " ", t)
    return " ".join(t.split())[:MAX]
def _essaie(b, c):
    try: return b.decode(c)
    except UnicodeDecodeError: return None
_LO = None
def langues_ocr():
    global _LO
    if _LO is None: L = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True).stdout.split(); from djet_langue import CODE; v = {"fr": "fra", "en": "eng", "es": "spa", "ar": "ara", "de": "deu", "it": "ita", "pt": "por", "nl": "nld", "pl": "pol", "tr": "tur"}.get(CODE, "eng"); _LO = "+".join(x for x in dict.fromkeys((v, "eng")) if x in L) or "eng"
    return _LO
def a_lire(b, c): E = (LISIBLES if c["dedans"] else set()) | (IMAGES if c["photos"] else set()); return [x for x in b.execute("select id,chemin,taille from fichiers where lu=0 and genre!='dossier' order by date desc") if os.path.splitext(x["chemin"])[1].lower() in E and x["taille"] < 80_000_000]
def dedans(b=None, c=None, duree=600, dit=lambda n, t: None, arret=lambda: False):
    """lit les documents pas encore lus, du plus récent au plus ancien ; s'arrête au bout de duree secondes et reprendra"""
    b = b or db(); c = c or conf(); L = a_lire(b, c); fin = time.time() + duree
    for i, x in enumerate(L):
        if time.time() > fin or arret(): break
        b.execute("update fichiers set lu=2 where id=?", (x["id"],)); b.commit()      # si ce fichier fait tout tomber, il ne sera pas relu en boucle
        try: t = texte_de(x["chemin"], c["photos"])
        except Exception: t = ""
        b.execute("delete from texte where rowid=?", (x["id"],)); t and b.execute("insert into texte(rowid,t) values(?,?)", (x["id"], t)); b.execute("update fichiers set lu=1 where id=?", (x["id"],))
        if i % 20 == 19: b.commit(); dit(i + 1, len(L))
    b.commit(); dit(len(L), len(L)); return len(L)
def indexer(duree=600, **k):
    import fcntl; os.makedirs(DOS, exist_ok=True); v = open(DOS + "/loupe.verrou", "w")
    try: fcntl.flock(v, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: return False      # un autre s'en occupe déjà
    b = db(); c = conf(); noms(b, c); dedans(b, c, duree, **k); note(b, "fini", time.time()); b.commit(); b.execute("pragma wal_checkpoint(truncate)"); return True
def compte(b=None): b = b or db(); return b.execute("select count(*) from fichiers").fetchone()[0], b.execute("select count(*) from fichiers where lu=1").fetchone()[0]
def oublier():
    for x in ("", "-wal", "-shm"):
        try: os.remove(BASE + x)
        except OSError: pass
def relire(quoi):      # un réglage coupé efface aussi ce qui avait été lu
    b = db(); E = IMAGES if quoi == "photos" else LISIBLES; I = [(x["id"],) for x in b.execute("select id,chemin from fichiers where lu>0") if os.path.splitext(x["chemin"])[1].lower() in E]; b.executemany("delete from texte where rowid=?", I); b.executemany("update fichiers set lu=0 where id=?", I); b.commit()
# --- chercher
def _fts(m): return '"' + m.replace('"', "") + '"*'
def fichiers(q, limite=40, b=None, j=None):
    """les fichiers trouvés, les plus probables d'abord : [dict(chemin, genre, date, taille, points, dans)]"""
    b = b or db(); r = q if isinstance(q, dict) else comprendre(q, j); V = {}; ch = {x["quoi"]: x for x in b.execute("select quoi, sum(n) n, max(quand) quand from choix group by quoi")}; mt = time.time()
    def lance(M, g, deb, fin, malus):
        if not M and not g and not deb: return
        w, a = [], []
        for m in M: w.append("(plat like ? escape '\\' or id in (select rowid from texte where texte match ?))"); a += ["%" + re.sub(r"([%_\\])", r"\\\1", m) + "%", _fts(m)]
        if g and g[0] == ".": w.append("plat like ?"); a.append("%" + g)
        elif g: w.append("genre=?"); a.append(g)
        if deb: w.append("date>=? and date<?"); a += [D.datetime.combine(x, D.time()).timestamp() for x in (deb, fin)]
        S = "select id,chemin,plat,genre,date,taille from fichiers where " + " and ".join(w); L = b.execute(S + " order by date desc limit 300", a).fetchall()
        if M: L += b.execute(S + "".join(" and plat like ? escape '\\'" for _ in M) + " order by date desc limit 300", a + ["%" + re.sub(r"([%_\\])", r"\\\1", m) + "%" for m in M]).fetchall()
        for x in L:
            n = x["plat"].rsplit("/", 1)[-1]; dos = x["plat"][:-len(n)]; base = os.path.splitext(n)[0]; T = re.findall(r"[^\W_]+", n); p = 0; dans = False
            for m in M:
                if m in T: p += 10
                elif any(t.startswith(m) for t in T): p += 8
                elif m in n: p += 5
                elif m in dos: p += 3
                else: p += 2.5; dans = True
            if M and base.replace("_", " ").replace("-", " ") == " ".join(M): p += 8
            if r.get("exact") and r["exact"] in x["plat"]: p += 10
            jours = max(0, (mt - x["date"]) / 86400); p += 4 / (1 + jours / 14) + (1.5 if x["genre"] in ("dossier", "pdf", "texte", "tableau", "presentation") else 0) - .35 * x["plat"].count("/") - malus
            if x["chemin"] in ch: c = ch[x["chemin"]]; p += min(6, 2 * math.log2(1 + c["n"])) / (1 + (mt - c["quand"]) / 86400 / 60)
            if x["id"] not in V or V[x["id"]]["points"] < p: V[x["id"]] = dict(id=x["id"], chemin=x["chemin"], genre=x["genre"], date=x["date"], taille=x["taille"], points=p, dans=dans)
    lance(r["mots"], r["genre"], r["debut"], r["fin"], 0)
    if r.get("an"): lance(r["mots"] + [r["an"]], r["genre"], None, None, 1)      # « impôts 2024 » : dans le nom, même si le fichier a été copié plus tard
    if set(r["tous"]) - {"de", "la", "le"} != set(r["mots"]): lance([m for m in r["tous"] if m not in VIDES], None, None, None, 3)
    return sorted(V.values(), key=lambda x: (-x["points"], x["chemin"]))[:limite]
def extrait(t, M, large=170):
    """le passage qui contient le plus de mots cherchés : (texte, [(début, fin)])"""
    p = "".join(unicodedata.normalize("NFD", c)[0].lower()[:1] for c in t); P = sorted(m.start() for x in M for m in re.finditer(r"(?<![^\W_])" + re.escape(x), p)) or sorted(m.start() for x in M for m in re.finditer(re.escape(x), p))
    if not P: return t[:large], []
    i = max(P, key=lambda i: (len({x for x in M if x in p[max(0, i - 20):i + large]}), -i)); a = max(0, i - 40); a = a and t.rfind(" ", 0, a) + 1; e = t[a:a + large]; q = p[a:a + large]
    s = sorted((m.start(), m.end()) for x in M for m in re.finditer(r"(?<![^\W_])" + re.escape(x), q)); d = "… " if a else ""; return d + e + ("…" if a + large < len(t) else ""), [(x + len(d), y + len(d)) for x, y in s]
def retenir(quoi, q):
    b = db(); b.execute("insert into choix values(?,?,1,?) on conflict(cle,quoi) do update set n=n+1, quand=excluded.quand", (plat(q).strip()[:60], quoi, time.time())); b.execute("delete from choix where quand<?", (time.time() - 400 * 86400,)); b.commit()
def habitudes(q):
    """ce qui a été choisi avec les mêmes premières lettres"""
    b = db(); p = plat(q).strip(); return {x["quoi"]: x["n"] for x in b.execute("select quoi, sum(n) n from choix where substr(cle,1,?)=? or substr(?,1,length(cle))=cle group by quoi", (len(p), p, p))} if p else {}
# --- calculer et convertir
_OP = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b, ast.Div: lambda a, b: a / b, ast.Pow: lambda a, b: a ** b if abs(b) <= 200 and abs(a) < 1e9 else 1 / 0, ast.Mod: lambda a, b: a % b}
def _calc(n):
    if isinstance(n, ast.Expression): return _calc(n.body)
    if isinstance(n, ast.Constant) and type(n.value) in (int, float): return n.value
    if isinstance(n, ast.BinOp) and type(n.op) in _OP: return _OP[type(n.op)](_calc(n.left), _calc(n.right))
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)): return -_calc(n.operand) if isinstance(n.op, ast.USub) else _calc(n.operand)
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "sqrt" and len(n.args) == 1: return math.sqrt(_calc(n.args[0]))
    raise ValueError
def joli(x, virgule=True):
    if isinstance(x, float) and x == int(x) and abs(x) < 1e15: x = int(x)
    s = f"{x:,}" if isinstance(x, int) else f"{x:,.6g}" if abs(x) < 1e15 and abs(x) >= 1e-4 and abs(x) < 1e5 else f"{x:,.2f}" if abs(x) < 1e15 and abs(x) >= 1e5 else f"{x:.6g}"
    return s.replace(",", "\u202f").replace(".", ",") if virgule else s
_V = {"longueur": {"mm": .001, "cm": .01, "dm": .1, "m": 1, "metre metres meter metro metros metri": 1, "km": 1000, "kilometre kilometres kilometer kilometro kilometros": 1000, "pouce pouces inch inches in pulgada pulgadas zoll": .0254, "pied pieds ft foot feet pie pies": .3048, "yard yards yd": .9144, "mile miles mi milla millas meile meilen": 1609.344},
 "masse": {"mg": 1e-6, "g gramme grammes gram grams gramm": .001, "kg kilo kilos": 1, "t tonne tonnes": 1000, "livre livres lb lbs pound pounds libra libras": .45359237, "once onces oz ounce ounces": .028349523}, "volume": {"ml": .001, "cl": .01, "dl": .1, "l litre litres liter liters litro litros": 1, "m3": 1000, "gallon gallons gal": 3.785411784, "tasse tasses cup cups": .2365882365},
 "vitesse": {"km/h kmh": 1 / 3.6, "m/s": 1, "mph": .44704, "noeud noeuds knot knots kn": .514444}, "surface": {"m2": 1, "cm2": 1e-4, "km2": 1e6, "ha hectare hectares": 1e4, "acre acres": 4046.8564}, "duree": {"s seconde secondes second seconds": 1, "min minute minutes": 60, "h heure heures hour hours": 3600, "j jour jours day days": 86400, "semaine semaines week weeks": 604800},
 "donnees": {"ko kb": 1e3, "mo mb": 1e6, "go gb": 1e9, "to tb": 1e12, "octet octets byte bytes": 1}}
UNITES = {m: (g, v) for g, d in _V.items() for k, v in d.items() for m in k.split()}; TEMP = {"c": "c", "°c": "c", "celsius": "c", "f": "f", "°f": "f", "fahrenheit": "f", "k": "k", "kelvin": "k"}
def calcule(q, virgule=True):
    """« 12*7,5 », « 20 % de 80 », « 10 km en miles » → (question, réponse) ou None"""
    p = plat(q).strip().rstrip("=").replace("²", "2").replace("³", "3").strip()
    if m := re.fullmatch(r"(-?[\d ., ]*\d)\s*([a-z°/]+[23]?)\s+(?:en|in|to|a|nach|zu|naar|na|em|vers|ile|=)\s+([a-z°/]+[23]?)", p):
        try: x = float(re.sub(r"[ \u202f]", "", m[1]).replace(",", "."))
        except ValueError: return None
        a, b = m[2], m[3]
        if a in TEMP and b in TEMP: k = {"c": x + 273.15, "f": (x - 32) / 1.8 + 273.15, "k": x}[TEMP[a]]; y = {"c": k - 273.15, "f": (k - 273.15) * 1.8 + 32, "k": k}[TEMP[b]]; return f"{joli(x, virgule)} °{TEMP[a].upper()}", f"{joli(round(y, 2), virgule)} °{TEMP[b].upper()}"
        if a in UNITES and b in UNITES and UNITES[a][0] == UNITES[b][0]: y = x * UNITES[a][1] / UNITES[b][1]; return f"{joli(x, virgule)} {a}", f"{joli(round(y, 4) if abs(y) >= 1 else y, virgule)} {b}"
        return None
    e = re.sub(r"(\d[\d.,]*)\s*%\s*(?:de|of|von|di|van|z)\s+", r"\1/100*", p); e = re.sub(r"([\d.,]+)\s*([+-])\s*([\d.,]+)\s*%$", r"\1*(1\2\3/100)", e); e = re.sub(r"(\d)\s*%", r"\1/100", e); e = re.sub(r"(?<=\d)[ \u202f](?=\d{3}(?!\d))", "", e)
    e = e.replace("×", "*").replace("÷", "/").replace("^", "**").replace(",", "."); e = re.sub(r"(?<=[\d)])\s*x\s*(?=[\d(])", "*", e); e = re.sub(r"\b(?:racine(?: carree)?(?: de)?|sqrt|raiz(?: de)?)\s*\(?\s*([\d.]+)\s*\)?", r"sqrt(\1)", e)
    if len(e) > 120 or not re.search(r"\d", e) or not re.search(r"[-+*/%]|sqrt", e) or not re.fullmatch(r"[\d\s.+\-*/()]*(?:sqrt\([\d.]+\)[\d\s.+\-*/()]*)*", e) or re.fullmatch(r"\s*[\d./\s-]+\s*", e) and re.fullmatch(r"\s*\d{1,4}([-/.])\d{1,2}\1\d{1,4}\s*", p): return None
    try: v = _calc(ast.parse(re.sub(r"\b0+(?=\d)", "", e.strip()), mode="eval"))
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError, RecursionError, MemoryError, TypeError): return None
    return None if isinstance(v, complex) or isinstance(v, float) and (math.isinf(v) or math.isnan(v)) or abs(v) > 1e60 else (q.strip().rstrip("= "), joli(v, virgule))
# --- les pannes de La voix
_F = None
def pannes(q, source="/usr/local/bin/djet-aide"):
    """les fiches de La voix qui répondent à la question : [(titre, points)]"""
    global _F
    if _F is None:
        try: t = ast.parse(open(source, encoding="utf-8").read()); L = next(n.value for n in t.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "FICHES"); _F = [(x.elts[0].value, x.elts[1].value) for x in L.elts]
        except (OSError, SyntaxError, StopIteration, AttributeError): _F = []
    from djet_langue import tr, T; M = [m for m in mots_de(q) if m not in VIDES and len(m) > 2]; R = []
    for titre, cles in _F:
        K = set(mots_de(cles + " " + T.get("mots:" + titre, ""))); N = set(mots_de(titre + " " + tr(titre))) - VIDES; n = sum(3 if m in K else 2 if m in N else 1.5 if len(m) > 3 and any(k.startswith(m) for k in K | N) else 0 for m in M)
        if M and n >= 1.5 * len(M): R.append((titre, n / len(M) + .2 * n))
    return sorted(R, key=lambda x: -x[1])[:2]
# --- le courrier d'Evolution : objets et expéditeurs déjà sur ce PC
def boites(): return sorted(set(glob.glob(H + "/.cache/evolution/mail/*/folders.db") + glob.glob(H + "/.local/share/evolution/mail/*/folders.db")))
def mails(q, limite=8, j=None):
    r = comprendre(q, j); M = r["mots"]; R = []
    if not M: return []
    for f in boites():
        try:
            b = sqlite3.connect(f"file:{f}?mode=ro", uri=True, timeout=2); b.create_function("plat", 1, lambda t: plat(t or ""))
            for (d,) in b.execute("select folder_name from folders").fetchall():
                if re.search(r"(?i)junk|spam|trash|corbeille|ind[ée]sirable", d): continue
                w = " and ".join("(plat(subject) like ? or plat(mail_from) like ? or plat(mail_to) like ?)" for _ in M); a = [f"%{m}%" for m in M for _ in range(3)]
                if r["debut"]: w += " and dsent>=? and dsent<?"; a += [D.datetime.combine(x, D.time()).timestamp() for x in (r["debut"], r["fin"])]
                try: L = b.execute(f'select uid,subject,mail_from,dsent from "{d.replace(chr(34), chr(34) * 2)}" where deleted=0 and {w} order by dsent desc limit ?', (*a, limite)).fetchall()
                except sqlite3.Error: continue
                R += [dict(uid=u, objet=s or "", de=re.sub(r"\s*<[^>]*>|\"", "", e or "").strip() or e or "", date=float(t or 0), dossier=d, boite=os.path.dirname(f)) for u, s, e, t in L]
            b.close()
        except sqlite3.Error: continue
    return sorted(R, key=lambda x: -x["date"])[:limite]
def lien_mail(m):
    """l'adresse qui ouvre ce message ; le dossier de la boîte s'il n'est pas encore téléchargé"""
    import email.parser
    for f in glob.glob(glob.escape(m["boite"]) + "/**/" + glob.escape(m["uid"]) + "*", recursive=True):
        try: i = email.parser.BytesParser().parse(open(f, "rb"), headersonly=True)["Message-ID"]
        except OSError: continue
        if i: return "mid:" + i.strip().strip("<>")
    import urllib.parse; return f"folder://{os.path.basename(m['boite'])}/{urllib.parse.quote(m['dossier'], safe='')}"
# --- les pages déjà visitées, seulement si on l'a demandé
def pages(q, limite=6):
    import shutil, tempfile; M = [m for m in comprendre(q)["mots"]]; R = {}
    if not M: return []
    for f, s in [(H + "/.local/share/epiphany/ephy-history.db", "select url,title,last_visit_time/1000000 from urls where hidden_from_overview=0 and {w} order by visit_count desc limit 30")] + [(x, "select url,title,last_visit_date/1000000 from moz_places where {w} order by frecency desc limit 30") for x in glob.glob(H + "/.mozilla/firefox/*/places.sqlite") + glob.glob(H + "/.var/app/org.mozilla.firefox/.mozilla/firefox/*/places.sqlite")] + [(x, "select url,title,last_visit_time/1000000-11644473600 from urls where {w} order by visit_count desc limit 30") for x in glob.glob(H + "/.config/google-chrome/*/History") + glob.glob(H + "/.config/chromium/*/History")]:
        if not os.path.exists(f): continue
        with tempfile.TemporaryDirectory(prefix="loupe-") as d:      # le navigateur garde sa base fermée à clé : on lit une copie
            try:
                for x in ("", "-wal"): os.path.exists(f + x) and shutil.copy(f + x, d + "/h" + x)
                b = sqlite3.connect(d + "/h"); b.create_function("plat", 1, lambda t: plat(t or ""))
                for u, t, q_ in b.execute(s.format(w=" and ".join("plat(coalesce(title,'')||' '||url) like ?" for _ in M)), [f"%{m}%" for m in M]): R.setdefault(u, dict(url=u, titre=t or u, date=q_ or 0))
                b.close()
            except (sqlite3.Error, OSError): continue
    return sorted(R.values(), key=lambda x: -x["date"])[:limite]
