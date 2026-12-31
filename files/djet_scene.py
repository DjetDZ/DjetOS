"""La scène, le moteur : la musique du PC, les radios et les podcasts. Aucun compte, aucune écoute enregistrée ailleurs que sur ce PC."""
import email.utils, hashlib, html, json, os, random, re, socket, subprocess, time, unicodedata, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from djet_atlas import telecharge, Erreur
H = os.path.expanduser("~"); DOS = H + "/.local/share/djetos/scene"; CONF = H + "/.config/djetos-scene.json"
SONS = (".mp3", ".flac", ".ogg", ".oga", ".opus", ".m4a", ".aac", ".wav", ".wma", ".aif", ".aiff", ".mka", ".ape", ".wv")
UA = {"User-Agent": "DjetOS (github.com/DjetDZ/DjetOS)"}
def lire(f, d):
    try: x = json.load(open(f, encoding="utf-8")); return x if type(x) is type(d) else d
    except (OSError, ValueError): return d
def ecrire(f, x): os.makedirs(os.path.dirname(f), exist_ok=True); open(f + "~", "w", encoding="utf-8").write(json.dumps(x, ensure_ascii=False)); os.replace(f + "~", f)
def conf(**k): c = lire(CONF, {}); c.update(k); k and ecrire(CONF, c); return c
def plat(t): t = unicodedata.normalize("NFKD", t.lower().replace("œ", "oe").replace("æ", "ae")); return re.sub(r"[^\w]+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip()
def cle(t): return hashlib.sha1(t.encode("utf-8", "surrogateescape")).hexdigest()[:16]
def dossier(q="MUSIC"):
    try: d = subprocess.run(["xdg-user-dir", q], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError): d = ""
    return d if d and d.rstrip("/") != H else H + "/Music"
def web(u, max=20 << 20, delai=20):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=delai) as r:
        b = []; n = 0; fin = time.monotonic() + delai * 6          # un site qui répond au goutte-à-goutte ne nous retient pas
        while n < max and (x := r.read1(min(1 << 16, max - n))):
            b.append(x); n += len(x)
            if time.monotonic() > fin: raise TimeoutError(u)
        return b"".join(b)
# --- la musique du PC
def _un(v):
    """la première valeur d'une étiquette, quel que soit son emballage"""
    while isinstance(v, (list, tuple)): v = v[0] if v else ""
    return " ".join(str(v).split()) if v is not None else ""
def _nombre(v): m = re.match(r"\d+", _un(v)); return int(m[0]) if m else 0
def etiquettes(f):
    """{titre, artiste, album, de, piste, disque, an, genre, duree} ; sans étiquettes, on se sert du nom du fichier et de ses dossiers"""
    import mutagen
    d = {"titre": "", "artiste": "", "album": "", "de": "", "piste": 0, "disque": 0, "an": 0, "genre": "", "duree": 0}
    try: m = mutagen.File(f, easy=True)
    except Exception: m = None
    if m is not None:
        d["duree"] = round(getattr(m.info, "length", 0) or 0, 1); t = m.tags or {}
        def g(*K):
            for k in K:
                try: v = _un(t[k] if k in t else "")
                except (KeyError, ValueError, TypeError): v = ""
                if v: return v
            return ""
        d.update(titre=g("title", "Title"), artiste=g("artist", "Author", "Artist"), album=g("album", "WM/AlbumTitle", "Album"), de=g("albumartist", "album artist", "WM/AlbumArtist"), piste=_nombre(g("tracknumber", "WM/TrackNumber", "Track")), disque=_nombre(g("discnumber", "WM/PartOfSet", "Disc")), an=_nombre(g("date", "originaldate", "year", "WM/Year", "Year")), genre=g("genre", "WM/Genre", "Genre"))
        if hasattr(t, "getall") and not d["titre"]: d.update({k: _un(getattr(x, "text", "")) for k, i in (("titre", "TIT2"), ("artiste", "TPE1"), ("album", "TALB"), ("de", "TPE2")) for x in t.getall(i)[:1]})      # WAV et AIFF
    n = os.path.splitext(os.path.basename(f))[0]
    if not d["titre"]:
        a = re.match(r"(?:(\d{1,3})[\s._-]+)?(.*)", n); d["piste"] = d["piste"] or int(a[1] or 0); r = (a[2] or n).replace("_", " "); p = r.split(" - ", 1)
        if len(p) == 2 and not d["artiste"]: d["artiste"], r = p[0].strip(), p[1]
        d["titre"] = r.strip() or n
    return d
def indexe(d=None, avance=lambda f: 0, stop=lambda: False):
    """la liste des morceaux ; un fichier qui n'a pas changé n'est pas rouvert"""
    d = d or dossier(); f = DOS + "/musique.json"; V = {x["f"]: x for x in lire(f, []) if isinstance(x, dict) and "f" in x}; F = []; r = []
    for a, D, N in os.walk(d, followlinks=False): D[:] = sorted(x for x in D if x[0] != "."); F += [os.path.join(a, x) for x in sorted(N) if x.lower().endswith(SONS) and x[0] != "."]
    for i, x in enumerate(F):
        if stop(): return r
        try: s = os.stat(x); q = [int(s.st_mtime), s.st_size]
        except OSError: continue
        v = V.get(x); r.append(v if v and v.get("q") == q else {"f": x, "q": q, "vu": (v or {}).get("vu", int(time.time())), **etiquettes(x)}); i % 25 == 0 and avance(i / len(F))
    if r != list(V.values()): ecrire(f, r)
    return r
def albums(M):
    """[(titre, artiste, morceaux dans l'ordre)] ; un album à plusieurs artistes reste entier s'il est dans un seul dossier"""
    G = {}
    for m in M:
        d = os.path.dirname(m["f"]); d = os.path.dirname(d) if re.fullmatch(r"(cd|disc|disque|disk)[\s._-]*\d+", os.path.basename(d).lower()) else d
        k = (plat(m["album"]), plat(m["de"]) or d) if m["album"] else ("", plat(m["artiste"]), d); G.setdefault(k, []).append(m)
    r = []
    for L in G.values():
        L.sort(key=lambda m: (m["disque"], m["piste"] or 999, plat(os.path.basename(m["f"])))); A = {m["de"] or m["artiste"] for m in L if m["de"] or m["artiste"]}; r.append((L[0]["album"], next(iter(A)) if len(A) == 1 else "" if not A else "*", L))      # « * » : plusieurs artistes
    return sorted(r, key=lambda a: (not a[0], plat(a[1]) if a[1] != "*" else "~", a[2][0]["an"], plat(a[0])))
def pochette(m):
    """l'image d'un album : dans le fichier, sinon dans son dossier ; gardée en petit"""
    d = os.path.dirname(m["f"]); k = f"{DOS}/pochettes/{cle(plat(m['album']) + '|' + d if m['album'] else m['f'])}.png"
    if os.path.exists(k): return k if os.path.getsize(k) else None
    b = None
    try:
        import mutagen; t = mutagen.File(m["f"])
        if t is not None:
            if getattr(t, "pictures", None): b = t.pictures[0].data
            elif t.tags and hasattr(t.tags, "getall"): b = next((x.data for x in t.tags.getall("APIC")), None)
            elif t.tags and "covr" in t.tags: b = bytes(t.tags["covr"][0])
            elif t.tags and "metadata_block_picture" in t.tags: import base64; from mutagen.flac import Picture; b = Picture(base64.b64decode(t.tags["metadata_block_picture"][0])).data
    except Exception: pass
    if not b:
        try: n = sorted((x for x in os.listdir(d) if re.fullmatch(r"(cover|folder|front|album|pochette|albumart.*)\.(jpe?g|png|webp)", x.lower())), key=len); b = n and open(f"{d}/{n[0]}", "rb").read()
        except OSError: b = None
    from djet_biblio import vignette
    if b and vignette(b, k, 320, 320): return k
    os.makedirs(os.path.dirname(k), exist_ok=True); open(k, "wb").close(); return None
def paroles(f):
    """les paroles déjà présentes avec le morceau (fichier .lrc à côté, ou dans le fichier) : [(secondes ou None, ligne)]"""
    t = ""; l = os.path.splitext(f)[0] + ".lrc"
    try: t = open(l, encoding="utf-8", errors="replace").read() if os.path.exists(l) else ""
    except OSError: pass
    if not t:
        try:
            import mutagen; m = mutagen.File(f); g = m.tags if m is not None else None
            if g is not None: t = next((x.text for x in g.getall("USLT")), "") if hasattr(g, "getall") else _brut(g.get("lyrics") or g.get("LYRICS") or g.get("\xa9lyr") or "")
        except Exception: t = ""
    r = []
    for x in t.splitlines():
        T = re.findall(r"\[(\d+):(\d+(?:[.:]\d+)?)\]", x); c = re.sub(r"\[[^\]]*\]|<\d+:\d+[^>]*>", "", x).strip()
        if T: r += [(int(a) * 60 + float(b.replace(":", ".")), c) for a, b in T]
        elif not re.match(r"\s*\[\w+:", x): r.append((None, c))
    return sorted(r, key=lambda x: x[0]) if r and all(x[0] is not None for x in r) else [(None, x[1]) for x in r if x[1] or r]
def _brut(v):
    while isinstance(v, (list, tuple)): v = v[0] if v else ""
    return str(v)
def cherche(M, q): K = plat(q).split(); return [m for m in M if all(k in plat(f"{m['titre']} {m['artiste']} {m['album']} {m['de']}") for k in K)]
# --- les listes
def listes(): return lire(DOS + "/listes.json", {})
def garde_listes(L): ecrire(DOS + "/listes.json", L)
def lit_m3u(f):
    """les fichiers d'une liste .m3u, .m3u8 ou .pls ; les adresses aussi"""
    b = open(f, "rb").read(2 << 20)
    try: t = b.decode("utf-8-sig")
    except UnicodeDecodeError: t = b.decode("cp1252", "replace")
    d = os.path.dirname(os.path.abspath(f)); r = []
    for l in t.splitlines():
        l = l.strip(); l = re.sub(r"^File\d+=", "", l) if f.lower().endswith(".pls") else l
        if not l or l[0] in "#[" or f.lower().endswith(".pls") and re.match(r"(Title|Length|Version|Number)", l, re.I): continue
        if l.startswith(("http://", "https://")): r.append(l); continue
        x = urllib.parse.unquote(l[7:]) if l.startswith("file://") else l.replace("\\", "/"); x = os.path.normpath(os.path.join(d, x)); os.path.exists(x) and r.append(x)
    return r
def ecrit_m3u(f, L): open(f, "w", encoding="utf-8").write("#EXTM3U\n" + "".join(f"#EXTINF:{round(m['duree'])},{m['artiste']} - {m['titre']}\n{os.path.relpath(m['f'], os.path.dirname(os.path.abspath(f)))}\n" for m in L))
class File:
    """ce qui va être joué, dans l'ordre ou mélangé"""
    def __init__(self): self.L = []; self.i = -1; self.ordre = []; self.melange = False; self.repete = "non"
    def met(self, L, i=0): self.L = list(L); self._ordonne(i); return self.ici()
    def _ordonne(self, i):
        self.ordre = list(range(len(self.L)))
        if self.melange and self.L: self.ordre.remove(i); random.shuffle(self.ordre); self.ordre.insert(0, i); self.i = 0
        else: self.i = i if self.L else -1
    def bascule(self, oui): c = self.ordre[self.i] if 0 <= self.i < len(self.ordre) else 0; self.melange = oui; self._ordonne(c)
    def ici(self): return self.L[self.ordre[self.i]] if 0 <= self.i < len(self.ordre) else None
    def ajoute(self, L, apres=False):
        n = len(self.L); self.L += L; N = list(range(n, len(self.L)))
        if apres: self.ordre[self.i + 1:self.i + 1] = N
        else: self.ordre += N
    def retire(self, p):
        """retire le p-ième à venir"""
        if 0 <= p < len(self.ordre) and p != self.i: del self.ordre[p]; self.i -= p < self.i
    def suivant(self, voulu=False):
        """le prochain morceau ; None à la fin. « voulu » : la personne a appuyé, on sort de la répétition d'un seul"""
        if not self.ordre: return None
        if self.repete == "un" and not voulu: return self.ici()
        if self.i + 1 < len(self.ordre): self.i += 1; return self.ici()
        if self.repete != "non": self.i = 0; return self.ici()
        return None
    def apres(self): return self.L[self.ordre[self.i]] if self.repete == "un" and self.ici() else self.L[self.ordre[self.i + 1]] if self.i + 1 < len(self.ordre) else self.L[self.ordre[0]] if self.repete == "tout" and self.ordre else None
    def precedent(self):
        if self.i > 0: self.i -= 1
        return self.ici()
# --- les radios (annuaire libre radio-browser.info)
def serveurs():
    """les serveurs de l'annuaire, dans le désordre pour ne pas toujours fatiguer le même"""
    S = set()
    try:
        for x in {i[4][0] for i in socket.getaddrinfo("all.api.radio-browser.info", 443, type=socket.SOCK_STREAM)}:
            n = socket.gethostbyaddr(x)[0]; n.endswith(".api.radio-browser.info") and S.add(n)
    except OSError: pass
    L = list(S or {"de1.api.radio-browser.info", "fi1.api.radio-browser.info"}); random.shuffle(L); return L + [x for x in ("de1.api.radio-browser.info", "fi1.api.radio-browser.info", "all.api.radio-browser.info") if x not in L]
_S = []
def radios(q="", pays="", genre="", n=60):
    """[{nom, url, logo, pays, genres, id}] les plus écoutées d'abord"""
    p = {"limit": n, "order": "clickcount", "reverse": "true", "hidebroken": "true"}; q and p.update(name=q); pays and p.update(countrycode=pays); genre and p.update(tag=genre)
    if not _S: _S[:] = serveurs()
    for s in list(_S):
        try: L = json.loads(web(f"https://{s}/json/stations/search?{urllib.parse.urlencode(p)}", 8 << 20, 12)); break
        except (OSError, ValueError): _S.remove(s); _S.append(s)
    else: raise Erreur("reseau")
    r = []; vus = set()
    for x in L:
        u = x.get("url_resolved") or x.get("url") or ""; nom = " ".join((x.get("name") or "").split())[:80]
        if not u.startswith(("http://", "https://")) or not nom: continue
        if plat(nom) in vus:      # la même radio deux fois : on garde l'adresse la plus simple à lire
            d = next(y for y in r if plat(y["nom"]) == plat(nom))
            if ".m3u8" in d["url"] and ".m3u8" not in u: d["url"] = u
            continue
        vus.add(plat(nom)); l = x.get("favicon") or ""; r.append({"nom": nom, "url": u, "logo": l if l.startswith(("http://", "https://")) else "", "pays": x.get("countrycode") or "", "genres": ", ".join(t for t in (x.get("tags") or "").split(",")[:3] if t), "id": x.get("stationuuid") or u})
    return r
def flux(u):
    """une radio donne parfois une liste au lieu du son : on y prend la première adresse"""
    if re.search(r"\.(m3u|pls)(\?|$)", u.lower()):
        try: t = web(u, 1 << 16, 10).decode("utf-8", "replace"); return next(iter(re.findall(r"^(?:File\d+=)?(https?://\S+)", t, re.M)), u)
        except OSError: pass
    return u
# --- les podcasts
def cherche_podcasts(q, pays="FR"):
    """[{titre, de, url, image}] ; plusieurs annuaires, car aucun n'est complet"""
    r = []; vus = set(); ok = 0; e = urllib.parse.quote(q)
    def itunes(): return [(x.get("collectionName"), x.get("artistName"), x.get("feedUrl"), x.get("artworkUrl100")) for x in json.loads(web(f"https://itunes.apple.com/search?media=podcast&limit=30&country={pays}&term={e}", delai=10))["results"]]
    def gpodder(): return [(x.get("title"), x.get("author"), x.get("url"), x.get("logo_url")) for x in json.loads(web(f"https://gpodder.net/search.json?q={e}", delai=12))]
    def fyyd(): return [(x.get("title"), x.get("author"), x.get("xmlURL"), x.get("thumbImageURL")) for x in json.loads(web(f"https://api.fyyd.de/0.2/search/podcast?count=20&title={e}", delai=12))["data"]]
    for f in (itunes, gpodder, fyyd):
        if len(r) >= 20: break
        try: L = f(); ok = 1
        except (OSError, ValueError, KeyError, TypeError): continue
        for t, d, u, i in L:
            if t and u and u.startswith(("http://", "https://")) and plat(t) not in vus: vus.add(plat(t)); r.append({"titre": " ".join(t.split()), "de": " ".join(re.sub(r"\s*\(\S+@\S+\)", "", d or "").split()), "url": u, "image": i if (i or "").startswith("http") else ""})
    if not ok: raise Erreur("reseau")
    return r
IT = "{http://www.itunes.com/dtds/podcast-1.0.dtd}"
def duree(t):
    try: p = [float(x) for x in t.strip().split(":")]
    except (ValueError, AttributeError): return 0
    return int(sum(x * 60 ** i for i, x in enumerate(reversed(p)))) if len(p) < 4 else 0
def propre(t): return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", re.sub(r"</(p|div|li)>|<br\s*/?>", "\n", t or "")))).split())
def lit_flux(b, u=""):
    """un flux RSS → {titre, de, texte, image, url, episodes: [{id, titre, url, quand, duree, texte, image}]}"""
    try: c = ET.fromstring(b).find("channel")
    except ET.ParseError: c = None
    if c is None: raise Erreur("flux")
    im = c.find(IT + "image"); im = (im.get("href") if im is not None else None) or c.findtext("image/url") or ""; E = []
    for x in c.findall("item"):
        n = next((y for y in x.findall("enclosure") if (y.get("type") or "audio").startswith(("audio", "application", "video")) and (y.get("url") or "").startswith(("http://", "https://"))), None)
        if n is None: continue
        try: q = int(email.utils.parsedate_to_datetime(x.findtext("pubDate") or "").timestamp())
        except (ValueError, TypeError, OverflowError): q = 0
        i = x.find(IT + "image"); E.append({"id": cle((x.findtext("guid") or n.get("url")).strip()), "titre": " ".join((x.findtext("title") or "").split()) or "…", "url": n.get("url"), "quand": q, "duree": duree(x.findtext(IT + "duration") or ""), "texte": propre(x.findtext("description") or x.findtext(IT + "summary") or "")[:1500], "image": (i.get("href") or "") if i is not None else ""})
    E.sort(key=lambda e: -e["quand"]); return {"titre": " ".join((c.findtext("title") or u).split()), "de": (c.findtext(IT + "author") or "").strip(), "texte": propre(c.findtext("description"))[:1500], "image": im if im.startswith("http") else "", "url": u, "episodes": E[:1500]}
def abonnements(): return lire(DOS + "/podcasts.json", [])
def abonne(p):
    L = [x for x in abonnements() if x["url"] != p["url"]] + [{k: p.get(k, "") for k in ("titre", "de", "url", "image")}]; ecrire(DOS + "/podcasts.json", sorted(L, key=lambda x: plat(x["titre"])))
def desabonne(u): ecrire(DOS + "/podcasts.json", [x for x in abonnements() if x["url"] != u])
def podcast(u, neuf=False, age=3600):
    """le podcast, relu sur Internet s'il date ; sinon, ou sans réseau, la copie gardée"""
    f = f"{DOS}/flux/{cle(u)}.json"
    if not neuf and os.path.exists(f) and time.time() - os.path.getmtime(f) < age: return lire(f, {})
    try: p = lit_flux(web(u, 60 << 20, 30), u); ecrire(f, p); return p
    except OSError:
        if os.path.exists(f): return lire(f, {})
        raise Erreur("reseau")
def ecoutes(): return lire(DOS + "/ecoutes.json", {})
def note(i, ou=None, fini=None):
    """où l'on en est dans un épisode"""
    E = ecoutes(); x = E.setdefault(i, {}); ou is not None and x.update(ou=round(ou)); fini is not None and x.update(fini=fini); x["quand"] = int(time.time())
    if len(E) > 5000: E = dict(sorted(E.items(), key=lambda y: -y[1].get("quand", 0))[:4000])
    ecrire(DOS + "/ecoutes.json", E)
def nouveautes(jours=30):
    """[(podcast, épisode)] récents et pas encore écoutés, tous abonnements réunis"""
    E = ecoutes(); r = []
    for a in abonnements():
        try: p = podcast(a["url"])
        except Erreur: continue
        r += [(p, e) for e in p.get("episodes", ()) if e["quand"] > time.time() - jours * 86400 and not E.get(e["id"], {}).get("fini")]
    return sorted(r, key=lambda x: -x[1]["quand"])[:150]
def fichier(e): x = os.path.splitext(urllib.parse.urlsplit(e["url"]).path)[1].lower(); return f"{DOS}/episodes/{e['id']}{x if x in SONS + ('.mp4',) else '.mp3'}"
def garde(e, avance=lambda f: 0, stop=lambda: False): telecharge(e["url"], fichier(e), avance, stop); return fichier(e)
def lit_opml(f):
    """les abonnements d'une autre application"""
    try: R = ET.parse(f).getroot()
    except ET.ParseError: raise Erreur("flux")
    return [{"titre": x.get("text") or x.get("title") or x.get("xmlUrl"), "de": "", "url": x.get("xmlUrl"), "image": ""} for x in R.iter("outline") if (x.get("xmlUrl") or "").startswith("http")]
def ecrit_opml(f):
    from xml.sax.saxutils import quoteattr
    open(f, "w", encoding="utf-8").write('<?xml version="1.0" encoding="UTF-8"?>\n<opml version="2.0"><head><title>DjetOS</title></head><body>\n' + "".join(f'<outline type="rss" text={quoteattr(a["titre"])} xmlUrl={quoteattr(a["url"])}/>\n' for a in abonnements()) + "</body></opml>\n")
def image(u, w=320):
    """une image d'Internet, gardée en petit"""
    if not u: return None
    f = f"{DOS}/images/{cle(u)}.png"
    if os.path.exists(f): return f if os.path.getsize(f) else None
    from djet_biblio import vignette
    try: b = web(u, 6 << 20, 12)
    except (OSError, ValueError): return None
    if vignette(b, f, w, w): return f
    os.makedirs(os.path.dirname(f), exist_ok=True); open(f, "wb").close(); return None
