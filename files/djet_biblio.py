"""La bibliothèque, le moteur : livres (EPUB, PDF, BD, texte), articles gardés, encyclopédies hors ligne. Rien ne sort du PC."""
import csv, gzip, hashlib, html, io, json, os, posixpath, re, shutil, subprocess, textwrap, time, unicodedata, urllib.parse, urllib.request, zipfile
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from djet_atlas import telecharge, Erreur
H = os.path.expanduser("~"); DOS = H + "/.local/share/djetos/bibliotheque"; CONF = H + "/.config/djetos-bibliotheque.json"
GENRES = (".epub", ".pdf", ".cbz", ".cbr", ".cb7", ".txt"); IMAGES = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp")
def lire(f, d):
    try: x = json.load(open(f, encoding="utf-8")); return x if type(x) is type(d) else d
    except (OSError, ValueError): return d
def ecrire(f, x): os.makedirs(os.path.dirname(f), exist_ok=True); open(f + "~", "w", encoding="utf-8").write(json.dumps(x, ensure_ascii=False)); os.replace(f + "~", f)
def conf(**k): c = lire(CONF, {}); c.update(k); k and ecrire(CONF, c); return c
def plat(t): t = unicodedata.normalize("NFKD", t.lower().replace("œ", "oe").replace("æ", "ae")); return re.sub(r"[^\w]+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip()
def pareil(t): return "".join(unicodedata.normalize("NFD", c)[0].lower()[:1] for c in t)      # sans accents ni majuscules, mais de la même longueur
def rayon():
    """le dossier des livres : « Livres » dans Documents"""
    try: d = subprocess.run(["xdg-user-dir", "DOCUMENTS"], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError): d = ""
    return (d if d and d != H else H + "/Documents") + "/Livres"
# --- les livres
def _x(t): return t.rsplit("}", 1)[-1]      # balise sans son espace de noms
import html.entities as _he
ENTITES = {k: v for k, v in _he.name2codepoint.items() if k not in ("amp", "lt", "gt", "quot", "apos")}
def texte(b):
    """octets d'une page → texte, quel que soit son codage"""
    if b[:2] in (b"\xff\xfe", b"\xfe\xff"): return b.decode("utf-16", "replace")
    m = re.search(rb"""(?:encoding|charset)\s*=\s*["']?([\w-]+)""", b[:600])
    for c in ("utf-8-sig", m[1].decode() if m else "", "cp1252"):
        try: return b.decode(c)
        except (LookupError, UnicodeDecodeError): pass
    return b.decode("utf-8", "replace")
class Epub:
    genre = "texte"
    def __init__(self, f):
        self.f = f
        try: self.z = zipfile.ZipFile(f); o = next(x.get("full-path") for x in ET.fromstring(self.z.read("META-INF/container.xml")).iter() if _x(x.tag) == "rootfile"); R = ET.fromstring(self.z.read(o))
        except (OSError, zipfile.BadZipFile, KeyError, StopIteration, ET.ParseError, RuntimeError): raise Erreur("abime")
        self.noms = {n.lower(): n for n in self.z.namelist()}
        if "META-INF/encryption.xml" in self.z.namelist() and re.search(rb"Algorithm=[\"'](?!http://www\.idpf\.org/2008/embedding|http://ns\.adobe\.com/pdf/enc#RC)", self.z.read("META-INF/encryption.xml")) and "META-INF/rights.xml" in self.z.namelist() or "META-INF/license.lcpl" in self.z.namelist(): raise Erreur("verrou")
        self.base = posixpath.dirname(o); M = {}; self.titre = self.auteur = self.langue = ""; couv = None; self.pages = []; ncx = nav = None
        for x in R.iter():
            t = _x(x.tag)
            if t == "title" and not self.titre: self.titre = " ".join((x.text or "").split())
            elif t == "creator" and x.text: self.auteur += (", " if self.auteur else "") + " ".join(x.text.split())
            elif t == "language" and not self.langue: self.langue = (x.text or "").strip()[:2].lower()
            elif t == "meta" and x.get("name") == "cover": couv = x.get("content")
            elif t == "item":
                h = self._va(self.base, x.get("href") or ""); M[x.get("id")] = (h, x.get("media-type") or ""); p = (x.get("properties") or "").split()
                if "nav" in p: nav = h
                if "cover-image" in p: couv = x.get("id")
                if x.get("media-type") == "application/x-dtbncx+xml": ncx = h
        self.droite = False
        for x in R.iter():
            if _x(x.tag) == "spine": self.droite = x.get("page-progression-direction") == "rtl"
            if _x(x.tag) == "itemref" and x.get("idref") in M and x.get("linear") != "no": self.pages.append(M[x.get("idref")][0])
        self.pages = [p for p in self.pages if self.a(p)]
        if not self.pages: raise Erreur("abime")
        self.types = {h: t for h, t in M.values()}; self.titre = self.titre or os.path.splitext(os.path.basename(f))[0]; self.couv = M[couv][0] if couv in M else next((h for h, t in M.values() if t.startswith("image/") and "cover" in h.lower()), None); self._sommaire(nav, ncx); self._poids = None
    def _va(self, d, h): return posixpath.normpath(posixpath.join(d, urllib.parse.unquote(h.split("#")[0]))).lstrip("/")
    def a(self, n): return n in self.z.NameToInfo or n.lower() in self.noms
    def octets(self, n):
        n = n if n in self.z.NameToInfo else self.noms.get(n.lower())
        if n is None: raise KeyError("absent")
        if self.z.getinfo(n).file_size > 80e6: raise Erreur("abime")      # une page de 80 Mo n'en est pas une
        try: return self.z.read(n)
        except (zipfile.BadZipFile, RuntimeError, OSError, zipfile.zlib.error): raise Erreur("abime")
    def _sommaire(self, nav, ncx):
        S = []
        try:
            if nav and self.a(nav):
                t = xhtml(texte(self.octets(nav))); d = posixpath.dirname(nav)
                for n in (n for n in ET.fromstring(t.encode()).iter() if _x(n.tag) == "nav" and "toc" in " ".join(n.attrib.values())):
                    def va(ol, p):
                        for li in ol:
                            for c in li:
                                if _x(c.tag) == "a" and c.get("href"): S.append((p, " ".join("".join(c.itertext()).split()), self._va(d, c.get("href")) if c.get("href")[0] != "#" else nav, urllib.parse.unquote(c.get("href").partition("#")[2])))
                                elif _x(c.tag) == "ol": va(c, p + 1)
                    [va(o, 0) for o in n if _x(o.tag) == "ol"]; break
            if not S and ncx and self.a(ncx):
                d = posixpath.dirname(ncx)
                def vb(n, p):
                    for q in n:
                        if _x(q.tag) == "navPoint":
                            l = next((" ".join("".join(x.itertext()).split()) for x in q if _x(x.tag) == "navLabel"), ""); c = next((x.get("src") or "" for x in q if _x(x.tag) == "content"), ""); S.append((p, l, self._va(d, c), urllib.parse.unquote(c.partition("#")[2]))); vb(q, p + 1)
                [vb(m, 0) for m in ET.fromstring(xhtml(texte(self.octets(ncx))).encode()).iter() if _x(m.tag) == "navMap"]
        except (ET.ParseError, KeyError, Erreur, RecursionError): pass
        P = {p: i for i, p in enumerate(self.pages)}; self.sommaire = [(p, t or "…", P[h], a) for p, t, h, a in S if h in P]
    def poids(self):
        """la longueur de chaque chapitre, pour que l'avancement soit juste"""
        if not self._poids: self._poids = [max(1, self.z.getinfo(p if p in self.z.NameToInfo else self.noms[p.lower()]).file_size) for p in self.pages]
        return self._poids
    def couverture(self):
        try: return self.octets(self.couv) if self.couv else None
        except (KeyError, Erreur): return None
    def page(self, n):
        """(octets, type) d'un fichier du livre, prêt pour l'affichage"""
        b = self.octets(n); t = self.types.get(n) or type_de(n)
        if t in ("application/xhtml+xml", "text/html", "text/x-oeb1-document"): x = xhtml(texte(b)); return (x.encode(), "application/xhtml+xml") if bien(x) else (texte(b).encode(), "text/html")
        return b, t
    def paroles(self, i): return paroles(texte(self.octets(self.pages[i])))
class Texte(Epub):
    """un simple fichier texte, présenté comme un livre"""
    def __init__(self, f):
        self.f = f; self.titre = os.path.splitext(os.path.basename(f))[0]; self.auteur = self.langue = ""; self.couv = None; self.droite = False
        if os.path.getsize(f) > 30e6: raise Erreur("abime")
        P = re.split(r"\n\s*\n", texte(open(f, "rb").read()).replace("\r\n", "\n").replace("\f", "\n\n")); self.L = [P[i:i + 150] for i in range(0, len(P), 150)] or [[""]]; self.pages = [f"{i}.html" for i in range(len(self.L))]; self.sommaire = []; self._poids = [sum(map(len, p)) + 1 for p in self.L]
    def octets(self, n): i = int(n[:-5]); return ("<html><head><title></title></head><body>" + "".join("<p>" + html.escape(p.strip()).replace("\n", "<br/>") + "</p>" for p in self.L[i] if p.strip()) + "</body></html>").encode()
    def page(self, n): return self.octets(n), "text/html"
class Article(Epub):
    """un article gardé : une seule page et ses images, dans un dossier"""
    def __init__(self, d): self.f = self.d = d; m = lire(d + "/fiche.json", {}); self.titre = m.get("titre", ""); self.auteur = m.get("site", ""); self.langue = m.get("langue", ""); self.url = m.get("url", ""); self.couv = None; self.droite = False; self.pages = ["article.html"]; self.sommaire = []; self._poids = [1]
    def octets(self, n):
        if n != os.path.basename(n) or n.startswith("."): raise KeyError(n)
        try: return open(f"{self.d}/{n}", "rb").read()
        except OSError: raise KeyError(n)
    def page(self, n): return self.octets(n), "text/html" if n.endswith(".html") else type_de(n)
class Images:
    """une bande dessinée : des images dans une archive"""
    genre = "images"; auteur = langue = ""; sommaire = []
    def __init__(self, f):
        self.f = f; self.titre = os.path.splitext(os.path.basename(f))[0]; self.z = None
        if zipfile.is_zipfile(f): self.z = zipfile.ZipFile(f); N = self.z.namelist()
        else:
            r = subprocess.run(["bsdtar", "-tf", f], capture_output=True, env={**os.environ, "LC_ALL": "C.UTF-8"}); N = r.stdout.decode("utf-8", "surrogateescape").splitlines()
        self.N = sorted((n for n in N if n.lower().endswith(IMAGES) and not os.path.basename(n).startswith(".") and "__MACOSX" not in n), key=lambda n: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", n.lower())])
        if not self.N: raise Erreur("abime")
        self.nombre = len(self.N)
    def image(self, i):
        if self.z:
            if self.z.getinfo(self.N[i]).file_size > 80e6: raise Erreur("abime")
            try: return self.z.read(self.N[i])
            except (zipfile.BadZipFile, RuntimeError, OSError): raise Erreur("abime")
        return subprocess.run(["bsdtar", "-xOf", self.f, "--", re.sub(r"([\\*?\[\]])", r"\\\1", self.N[i])], capture_output=True, env={**os.environ, "LC_ALL": "C.UTF-8"}).stdout
    def couverture(self): return self.image(0)
class Pdf:
    """un PDF, dessiné par poppler"""
    genre = "images"; langue = ""
    def __init__(self, f):
        import gi; gi.require_version("Poppler", "0.18"); from gi.repository import Poppler, GLib
        self.f = f
        try: self.d = Poppler.Document.new_from_file("file://" + urllib.parse.quote(os.path.abspath(f)), None)
        except GLib.Error as e: raise Erreur("verrou" if "ncrypt" in str(e) or "assword" in str(e) else "abime")
        self.nombre = self.d.get_n_pages(); t = (self.d.get_title() or "").strip(); self.titre = t if len(t) > 3 and not re.search(r"\.(docx?|indd|qxd|tex|pdf)$|^(microsoft word|untitled|sans titre)", t.lower()) else os.path.splitext(os.path.basename(f))[0]; self.auteur = (self.d.get_author() or "").strip(); self.sommaire = []; self.P = Poppler
        if not self.nombre: raise Erreur("abime")
        def va(it, p):
            while it:
                a = it.get_action()
                if a and a.type == Poppler.ActionType.GOTO_DEST:
                    d = a.goto_dest.dest; d = self.d.find_dest(d.named_dest) if d.type == Poppler.DestType.NAMED and d.named_dest else d
                    d and self.sommaire.append((p, a.goto_dest.title or "…", max(0, d.page_num - 1), ""))
                e = it.get_child(); e and p < 4 and va(e, p + 1)
                if len(self.sommaire) > 3000 or not it.next(): break
        try: va(Poppler.IndexIter.new(self.d), 0)
        except TypeError: pass
    def dessine(self, i, w, h, k=1):
        """la page i, tenant dans w × h, en image cairo"""
        import cairo; p = self.d.get_page(i); a, b = p.get_size(); e = min(w / a, h / b) * k; s = cairo.ImageSurface(cairo.FORMAT_RGB24, max(1, round(a * e)), max(1, round(b * e))); g = cairo.Context(s); g.set_source_rgb(1, 1, 1); g.paint(); g.scale(e, e); p.render(g); return s
    def paroles(self, i): return [" ".join(x.split()) for x in re.split(r"(?<=[.!?…:])\s*\n", self.d.get_page(i).get_text() or "") if x.strip()]
    def cherche(self, q): return [(i, "") for i in range(self.nombre) if self.d.get_page(i).find_text(q)]
    def couverture(self): b = io.BytesIO(); self.dessine(0, 300, 420).write_to_png(b); return b.getvalue()
def ouvrir_livre(f):
    e = os.path.splitext(f)[1].lower()
    if os.path.isdir(f): return Article(f)
    if e == ".epub": return Epub(f)
    if e == ".pdf": return Pdf(f)
    if e == ".txt": return Texte(f)
    if e in (".cbz", ".cbr", ".cb7"): return Images(f)
    raise Erreur("inconnu")
def type_de(n): return {".css": "text/css", ".svg": "image/svg+xml", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".gif": "image/gif", ".webp": "image/webp", ".otf": "font/otf", ".ttf": "font/ttf", ".woff": "font/woff", ".woff2": "font/woff2", ".xhtml": "application/xhtml+xml", ".html": "text/html", ".htm": "text/html", ".xml": "application/xhtml+xml"}.get(os.path.splitext(n)[1].lower(), "application/octet-stream")
def xhtml(t): return re.sub(r"&(\w+);", lambda m: chr(ENTITES[m[1]]) if m[1] in ENTITES else m[0], re.sub(r"<!DOCTYPE[^>\[]*(\[[^\]]*\])?[^>]*>", "", re.sub(r"^\s*<\?xml[^>]*\?>", "", t.lstrip("\ufeff")), count=1, flags=re.I)).strip()
def bien(t):
    try: ET.fromstring(t.encode("utf-8", "replace")); return True
    except (ET.ParseError, ValueError): return False
BLOCS = {"p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "blockquote", "br", "tr", "section", "article", "figcaption", "dd", "dt", "pre", "td"}
class _Paroles(HTMLParser):
    def __init__(self): super().__init__(convert_charrefs=True); self.r = [""]; self.muet = 0
    def handle_starttag(self, t, a): self.muet += t in ("script", "style", "head", "title", "rt"); t in BLOCS and self.r.append("")
    def handle_endtag(self, t): self.muet = max(0, self.muet - (t in ("script", "style", "head", "title", "rt"))); t in BLOCS and self.r.append("")
    def handle_data(self, d): self.muet or self.r.__setitem__(-1, self.r[-1] + d)
def paroles(t): p = _Paroles(); p.feed(re.sub(r"<(title|script|style)([^>]*)/>", "", t)); return [x for x in (" ".join(y.split()) for y in p.r) if x]
def phrases(P, n=280):
    """découpe les paragraphes en morceaux que la voix lit d'un souffle"""
    r = []
    for i, p in enumerate(P):
        c = ""
        for m in re.findall(r".+?(?:(?<!\b[A-ZÉ])(?<!\bMM)(?<!\bDr)(?<!\bMr)(?<!\bSt)[.!?…؟。]+[ \u00a0]?[»”\")]*(?=\s|$)|$)", p):
            for x in textwrap.wrap(m.strip(), n):
                if c and len(c) + len(x) > n - 90: r.append((i, c)); c = ""      # de petites phrases d'un seul souffle, sans couper « M. Verne »
                c = (c + " " + x).strip()
        c and r.append((i, c))
    return r
def cherche_dans(l, q):
    """[(chapitre, extrait)] où le texte apparaît ; sans tenir compte des accents ni des majuscules"""
    if hasattr(l, "cherche"): return l.cherche(q)
    r = []; k = pareil(" ".join(q.split())); k = k and re.compile((r"\b" if k[0].isalnum() else "") + re.sub("['’]", "['’]", re.escape(k)))
    for i in range(len(l.pages)) if k else ():
        for p in l.paroles(i):
            m = k.search(pareil(p))
            if m: a = p.rfind(' ', 0, max(0, m.start() - 34)) + 1; r.append((i, ("…" if a else "") + p[a:a + 130] + ("…" if len(p) > a + 130 else ""), p[m.start():m.end()]))
            if len(r) > 200: return r
    return r
# --- l'étagère
def cle(f): return hashlib.sha1(os.path.abspath(f).encode("utf-8", "surrogateescape")).hexdigest()[:16]
def fiche(f):
    """titre, auteur et couverture, gardés pour ne pas rouvrir chaque livre à chaque fois"""
    k = cle(f); s = os.stat(f); c = f"{DOS}/fiches/{k}.json"; d = lire(c, {})
    if d.get("quand") == [int(s.st_mtime), s.st_size]: return d
    d = {"quand": [int(s.st_mtime), s.st_size], "titre": os.path.splitext(os.path.basename(f))[0], "auteur": "", "couv": False, "souci": ""}
    try:
        l = ouvrir_livre(f); d.update(titre=l.titre[:200], auteur=l.auteur[:160], langue=l.langue); b = l.couverture()
        if b: d["couv"] = vignette(b, f"{DOS}/fiches/{k}.png")
    except Erreur as e: d["souci"] = str(e)
    except Exception: d["souci"] = "abime"
    ecrire(c, d); return d
def vignette(b, f, w=150, h=215):
    try:
        import gi; gi.require_version("GdkPixbuf", "2.0"); from gi.repository import GdkPixbuf
        l = GdkPixbuf.PixbufLoader(); l.connect("size-prepared", lambda l, a, o: l.set_size(*(max(1, round(x * min(w / a, h / o))) for x in (a, o)))); l.write(b); l.close(); os.makedirs(os.path.dirname(f), exist_ok=True); l.get_pixbuf().savev(f, "png", [], []); return True
    except Exception: return False
def livres(d=None):
    """tous les livres du dossier Livres, le dernier lu d'abord"""
    P = lire(DOS + "/lecture.json", {}); r = []
    for a, D, F in os.walk(d or rayon()): D[:] = [x for x in D if x[0] != "."]; r += [os.path.join(a, x) for x in F if x.lower().endswith(GENRES) and x[0] != "."]
    return sorted(r, key=lambda f: (-P.get(cle(f), {}).get("quand", 0), plat(os.path.basename(f))))
def ailleurs():
    """des livres dans Téléchargements, à ranger ; un PDF n'est pas forcément un livre, on ne les propose donc pas"""
    try: d = subprocess.run(["xdg-user-dir", "DOWNLOAD"], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError): return []
    return [f"{d}/{x}" for x in sorted(os.listdir(d)) if x.lower().endswith((".epub", ".cbz", ".cbr", ".cb7"))] if d and d != H and os.path.isdir(d) else []
def ajoute(f, bouge=False):
    d = rayon(); os.makedirs(d, exist_ok=True); n, e = os.path.splitext(os.path.basename(f)); i = 1; b = f"{d}/{n}{e}"
    if os.path.abspath(f).startswith(os.path.abspath(d) + "/"): return f
    while os.path.exists(b):
        if os.path.getsize(b) == os.path.getsize(f) and open(b, "rb").read() == open(f, "rb").read(): bouge and os.remove(f); return b      # déjà là
        i += 1; b = f"{d}/{n} ({i}){e}"
    (shutil.move if bouge else shutil.copy2)(f, b); return b
def ou(f): return lire(DOS + "/lecture.json", {}).get(cle(f), {})
def marque(f, **k): P = lire(DOS + "/lecture.json", {}); x = P.setdefault(cle(f), {}); x.update(k, quand=int(time.time())); ecrire(DOS + "/lecture.json", P)
def liseuses():
    """les liseuses branchées en USB : [(nom, dossier des livres)]"""
    r = []
    for b in (f"/media/{os.environ.get('USER', '')}", f"/run/media/{os.environ.get('USER', '')}"):
        for n in sorted(os.listdir(b)) if os.path.isdir(b) else ():
            d = f"{b}/{n}"
            if os.path.isdir(d + "/.kobo"): r.append(("Kobo", d))
            elif os.path.isdir(d + "/system/config") and os.path.isdir(d + "/Books"): r.append(("PocketBook", d + "/Books"))
            elif os.path.isdir(d + "/Digital Editions") or n.lower() in ("vivlio", "bookeen", "cybook", "tolino"): r.append((n, d + "/Digital Editions" if os.path.isdir(d + "/Digital Editions") else d))
            elif os.path.isdir(d + "/documents") and os.path.isdir(d + "/system"): r.append(("Kindle", d + "/documents"))
    return r
# --- les livres libres de droits (Projet Gutenberg)
LISTE = DOS + "/gutenberg.csv.gz"; GUTENBERG = "https://www.gutenberg.org/"
def liste_vieille(): return not os.path.exists(LISTE) or time.time() - os.path.getmtime(LISTE) > 60 * 86400
def prend_liste(avance=lambda f: 0, stop=lambda: False): telecharge(GUTENBERG + "cache/epub/feeds/pg_catalog.csv.gz", LISTE + "~", avance, stop); gzip.open(LISTE + "~").read(200); os.replace(LISTE + "~", LISTE)
def libre(auteurs, an=None):
    """en France et dans la plupart des pays : tous les auteurs et traducteurs morts depuis plus de 70 ans"""
    an = an or time.localtime().tm_year; A = [a for a in auteurs.split(";") if a.strip()]
    if not A: return False
    for a in A:
        if re.match(r"\s*(anonymous|homer|virgil|aesop)\b", a, re.I) or re.search(r"\bBCE?\b", a): continue
        m = re.search(r"(?:\d{3,4}\??\s*)?-\s*(\d{3,4})\??", a)
        if not m or int(m[1]) >= an - 70: return False
    return True
_L = {}
def gratuits(q, langue="fr", n=60):
    """[(numéro, titre, auteur)] ; tout se cherche sur le PC, dans la liste téléchargée une fois"""
    if _L.get("quand") != os.path.getmtime(LISTE):
        _L.clear()
        with gzip.open(LISTE, "rt", encoding="utf-8", errors="replace") as f:
            for x in csv.DictReader(f):
                if x["Type"] == "Text" and libre(x["Authors"]): [_L.setdefault(l.strip(), []).append((int(x["Text#"]), " ".join(x["Title"].split()), noms(x["Authors"]), plat(x["Title"] + " " + x["Authors"]))) for l in x["Language"].split(";")]
        _L["quand"] = os.path.getmtime(LISTE)
    M = plat(q).split(); r = [x for x in _L.get(langue, []) if all(m in x[3] for m in M)]; k = plat(q); r.sort(key=lambda x: (not plat(x[1]).startswith(k), k not in plat(x[1]), len(x[1]))); return [x[:3] for x in r[:n]]
def noms(a):
    """« Verne, Jules, 1828-1905; X [Translator] » → « Jules Verne »"""
    r = []
    for x in a.split(";"):
        if re.search(r"\[(?!Author)", x): continue
        p = [y.strip() for y in re.sub(r"\[.*?\]|\(.*?\)", "", x).split(",") if y.strip() and not re.search(r"\d{3}", y)]; p and r.append(" ".join(reversed(p[:2])) + (" " + " ".join(p[2:]) if p[2:] else ""))
    return ", ".join(r[:3])
def prend_livre(num, titre, avance=lambda f: 0, stop=lambda: False):
    n = re.sub(r'[\\/:*?"<>|\n\r\t]+', " ", titre).strip(" .")[:90] or str(num); b = f"{rayon()}/{n}.epub"
    if not os.path.exists(b): telecharge([f"{GUTENBERG}ebooks/{num}.epub3.images", f"{GUTENBERG}ebooks/{num}.epub.noimages"], b, avance, stop)
    try: Epub(b)
    except Erreur: os.remove(b); raise
    return b
# --- les encyclopédies (fichiers ZIM de Kiwix)
KIWIX = "https://library.kiwix.org/catalog/v2/entries"; CODES = {"fr": "fra", "en": "eng", "es": "spa", "ar": "ara", "de": "deu", "it": "ita", "pt": "por", "nl": "nld", "pl": "pol", "tr": "tur"}
ORDRE = ("wikipedia_{l}_top", "vikidia_{l}_all", "wikipedia_{l}_all", "wiktionary_{l}_all", "wikipedia_{l}_medicine", "wikivoyage_{l}_all", "wikipedia_{l}_history", "wikipedia_{l}_geography", "cuisinelibre", "wikibooks_{l}_all", "wikiquote_{l}_all", "ifixit_{l}_all", "wikipedia_{l}_mathematics", "wikipedia_{l}_physics", "wikipedia_{l}_chemistry", "wikipedia_{l}_computer", "wikipedia_{l}_football", "wikipedia_{l}_movies", "wikisource_{l}_all")
def catalogue_zim(l="fr"):
    """[(nom, formule, titre, Mo, adresse, articles)] de ce que le PC sait lire : pas les vidéos ni les pages qui demandent un vrai navigateur"""
    f = f"{DOS}/kiwix-{l}.xml"
    if not os.path.exists(f) or time.time() - os.path.getmtime(f) > 20 * 86400:
        try: os.makedirs(DOS, exist_ok=True); b = urllib.request.urlopen(urllib.request.Request(f"{KIWIX}?lang={CODES.get(l, 'eng')}&count=-1", headers={"User-Agent": "DjetOS"}), timeout=60).read(); ET.fromstring(b); open(f, "wb").write(b)
        except (OSError, ET.ParseError):
            if not os.path.exists(f): raise Erreur("reseau")
    r = []
    for e in ET.parse(f).getroot():
        if _x(e.tag) != "entry": continue
        d = {_x(x.tag): x.text or "" for x in e}; t = d.get("tags", ""); a = next((x for x in e if _x(x.tag) == "link" and "acquisition" in (x.get("rel") or "")), None); n = d.get("name", "")
        if a is None or "_videos:yes" in t or "_sw:yes" in t or d.get("category") in ("ted", "phet") or re.search(r"_mul_|maitre|youscribe|prunelle|cest-pas|ubongo", n) or not re.search(r"wiki|vikidia|cuisinelibre|ifixit|ekopedia|pokepedia|stackexchange|dicoado|psiram|gutenberg|ubuntu", n): continue
        u = a.get("href").removesuffix(".meta4")
        if u.startswith("https://") and u.endswith(".zim"): r.append((n, d.get("flavour", ""), d.get("title", n), int(a.get("length") or 0) / 1e6, u, int(d.get("articleCount") or 0)))
    O = [x.format(l=l) for x in ORDRE]; F = {"mini": 0, "nopic": 1, "maxi": 2}; r.sort(key=lambda x: (next((i for i, o in enumerate(O) if x[0].startswith(o)), 99), F.get(x[1], 3), plat(x[2]))); return r
def zims(): d = DOS + "/zim"; return sorted(f"{d}/{x}" for x in os.listdir(d) if x.endswith(".zim")) if os.path.isdir(d) else []
def prend_zim(u, avance=lambda f: 0, stop=lambda: False):
    b = f"{DOS}/zim/{os.path.basename(u)}"; telecharge(u, b, avance, stop)
    try: Encyclopedie(b)
    except Exception: os.remove(b); raise Erreur("abime")
    n = re.sub(r"_\d{4}-\d\d\.zim$", "", b)      # l'ancienne édition de la même encyclopédie laisse la place
    for x in zims(): x != b and re.sub(r"_\d{4}-\d\d\.zim$", "", x) == n and os.remove(x)
    return b
class Encyclopedie:
    def __init__(self, f):
        from libzim.reader import Archive; import pathlib
        self.f = f; self.a = Archive(pathlib.Path(f)); m = lambda k: self.a.get_metadata(k).decode("utf-8", "replace") if k in self.a.metadata_keys else ""; self.titre = m("Title") or os.path.basename(f); self.langue = CODES_INV.get(m("Language").split(",")[0], "fr"); self.date = m("Date")
    def page(self, n):
        """(octets, type, nom) ; suit les renvois"""
        for c in (n, urllib.parse.unquote(n), "A/" + n, "C/" + n):
            if self.a.has_entry_by_path(c): e = self.a.get_entry_by_path(c); break
        else: raise KeyError(n)
        for _ in range(9):
            if not e.is_redirect: break
            e = e.get_redirect_entry()
        i = e.get_item(); return bytes(i.content), i.mimetype.split(";")[0], e.path
    def accueil(self):
        if not self.a.has_main_entry: return ""
        e = self.a.main_entry
        while e.is_redirect: e = e.get_redirect_entry()
        return e.path
    def cherche(self, q, n=30):
        """[(titre, chemin, titre trouvé)] : les titres d'abord, puis les articles qui en parlent"""
        r = []; vus = set()
        def prend(C):
            for c in C:
                try: e = self.a.get_entry_by_path(c); t = e.title; e = e.get_redirect_entry() if e.is_redirect else e
                except Exception: continue
                if e.path not in vus: vus.add(e.path); r.append((e.title, e.path, t))
        from libzim.suggestion import SuggestionSearcher
        try: s = SuggestionSearcher(self.a).suggest(q); prend(s.getResults(0, min(n, s.getEstimatedMatches())))
        except RuntimeError: pass
        if self.a.has_fulltext_index and len(r) < n:
            from libzim.search import Query, Searcher
            try: s = Searcher(self.a).search(Query().set_query(q)); prend(s.getResults(0, min(n, s.getEstimatedMatches())))
            except RuntimeError: pass
        k = plat(q); r.sort(key=lambda x: 0 if k in (plat(x[0]), plat(x[2])) else 1 if plat(x[0]).startswith(k) else 2); return r[:n]
    def hasard(self):
        import random
        for _ in range(60):
            try: e = self.a._get_entry_by_id(random.randrange(self.a.all_entry_count)); e = e.get_redirect_entry() if e.is_redirect else e
            except Exception: continue
            if e.get_item().mimetype.startswith("text/html"): return e.path
        return self.accueil()
CODES_INV = {v: k for k, v in CODES.items()}
# --- les articles gardés
def articles(): d = DOS + "/articles"; return sorted((f"{d}/{x}" for x in os.listdir(d) if os.path.exists(f"{d}/{x}/fiche.json")), key=lambda x: -lire(x + "/fiche.json", {}).get("quand", 0)) if os.path.isdir(d) else []
PERMIS = {"p": (), "h1": (), "h2": (), "h3": (), "h4": (), "h5": (), "h6": (), "ul": (), "ol": ("start",), "li": (), "blockquote": (), "em": (), "strong": (), "b": (), "i": (), "u": (), "s": (), "sub": (), "sup": (), "br": (), "hr": (), "pre": (), "code": (), "figure": (), "figcaption": (), "table": (), "thead": (), "tbody": (), "tr": (), "td": ("colspan", "rowspan"), "th": ("colspan", "rowspan"), "caption": (), "dl": (), "dt": (), "dd": (), "a": ("href",), "img": ("src", "alt"), "span": (), "div": (), "section": (), "q": (), "cite": (), "time": (), "small": (), "mark": (), "abbr": ("title",), "bdi": (), "bdo": ("dir",)}
class _Propre(HTMLParser):
    """ne garde que le texte, les images et la mise en forme : ni script, ni style, ni mouchard"""
    def __init__(self, base): super().__init__(convert_charrefs=True); self.base = base; self.r = []; self.muet = 0; self.img = {}
    def handle_starttag(self, t, A):
        if t in ("script", "style", "noscript", "iframe", "object", "template", "svg", "form", "button"): self.muet += t not in ("iframe",); return
        if self.muet or t not in PERMIS: return
        A = dict(A); a = ""
        if t == "img":
            s = urllib.parse.urljoin(self.base, A.get("src") or "")
            if not s.startswith(("http://", "https://")) or len(self.img) >= 60 or any((A.get(k) or "99").isdigit() and int(A.get(k) or 99) < 32 for k in ("width", "height")): return      # ni pictogramme ni mouchard
            n = self.img.setdefault(s, f"i{len(self.img)}"); a = f' src="{n}" alt="{html.escape(A.get("alt") or "")}"'
        elif t == "a":
            h = urllib.parse.urljoin(self.base, A.get("href") or "")
            if h.startswith(("http://", "https://")): a = f' href="{html.escape(h)}"'
        else: a = "".join(f' {k}="{html.escape(A[k])}"' for k in PERMIS[t] if A.get(k))
        self.r.append(f"<{t}{a}>")
    def handle_startendtag(self, t, A): self.handle_starttag(t, A); self.muet and t in ("script", "style", "noscript", "object", "template", "svg", "form", "button") and self.handle_endtag(t)
    def handle_endtag(self, t):
        if t in ("script", "style", "noscript", "object", "template", "svg", "form", "button"): self.muet = max(0, self.muet - 1)
        elif not self.muet and t in PERMIS and t not in ("br", "hr", "img"): self.r.append(f"</{t}>")
    def handle_data(self, d): self.muet or self.r.append(html.escape(d, False))
def garde(j, url, cherche=None):
    """enregistre un article extrait par Readability : {title, content, siteName, byline, lang}"""
    p = _Propre(url); p.feed(j.get("content") or ""); c = "".join(p.r)
    if len(" ".join(paroles(c))) < 200: raise Erreur("vide")
    d = f"{DOS}/articles/{hashlib.sha1(url.encode()).hexdigest()[:16]}"; t = d + "~"; shutil.rmtree(t, True); os.makedirs(t); total = 0
    def web(u):
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) DjetOS", "Referer": url}), timeout=15) as r: return r.read(8 << 20), (r.headers.get("Content-Type") or "").split(";")[0]
    for u, n in p.img.items():
        try: b, m = (cherche or web)(u)
        except Exception: b, m = b"", ""
        e = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif"}.get(m)
        if b and e and total < 60e6: open(f"{t}/{n}{e}", "wb").write(b); total += len(b); c = c.replace(f'src="{n}"', f'src="{n}{e}"')
        else: c = re.sub(rf'<img src="{n}"[^>]*>', "", c)
    ti = " ".join((j.get("title") or url).split())[:250]; s = " ".join((j.get("siteName") or urllib.parse.urlsplit(url).hostname or "").split())[:80]; by = " ".join((j.get("byline") or "").split())[:120]
    open(t + "/article.html", "w", encoding="utf-8").write(f'<!DOCTYPE html><html lang="{html.escape((j.get("lang") or "")[:5])}"><head><meta charset="utf-8"><title>{html.escape(ti)}</title></head><body><h1>{html.escape(ti)}</h1><p><small>{html.escape(" · ".join(x for x in (s, by) if x))}</small></p>{c}</body></html>')
    ecrire(t + "/fiche.json", {"titre": ti, "site": s, "url": url, "langue": (j.get("lang") or "")[:2].lower(), "quand": int(time.time()), "minutes": max(1, round(len(" ".join(paroles(c)).split()) / 220))}); shutil.rmtree(d, True); os.replace(t, d); return d
def adresse(t):
    """une adresse de page dans ce texte, sinon rien"""
    t = (t or "").strip(); m = re.fullmatch(r"https?://[^\s<>\"]{4,2000}", t); return t if m else "https://" + t if re.fullmatch(r"(?:[\w-]+\.)+[a-z]{2,12}/[^\s<>\"]*", t) else None
