"""L'interprète, sans fenêtre : reconnaître une langue, aller chercher les langues qui manquent, traduire. Tout se passe sur le PC."""
import base64, functools, gettext, gzip, hashlib, html as H, json, math, os, re, shutil, subprocess, sys, threading, time, unicodedata, urllib.error, urllib.request
ICI = os.path.dirname(os.path.abspath(__file__)) + "/interprete/"; DOS = os.path.expanduser("~/.local/share/djetos/interprete"); PARTAGE = "/usr/share/djetos-traduction"
URL = "https://storage.googleapis.com/moz-fx-translations-data--303e-prod-translations-data/"; NOUS = "fr en es ar de it pt nl pl tr".split(); NOMS = ("modele", "liste", "mots", "mots2")
class Erreur(Exception): pass
@functools.cache
def catalogue(): return json.load(gzip.open(ICI + "catalogue.json.gz"))
# --- les langues
def source(l): return "hbs" if l in ("hr", "bs", "sr") else l       # un seul modèle lit le croate, le bosnien et le serbe
def depuis(): return {k[:-3] for k in catalogue() if k.endswith("-en")} - {"hbs"} | {"hr", "bs", "sr", "en"}
def vers(): return {k[3:] for k in catalogue() if k.startswith("en-")} | {"en"}
SPECIAUX = {"zh": "Chinois simplifié", "zh_hant": "Chinois traditionnel", "nb": "Norvégien"}; ISO = {"el": "Greek, Modern (1453-)", "ms": "Malay (macrolanguage)", "sw": "Swahili (macrolanguage)", "he": "Hebrew"}
def nom(l, langue=None, tr=lambda t: t):
    """le nom d'une langue, dans la langue de l'interface"""
    if l in SPECIAUX: return tr(SPECIAUX[l])
    a = _iso().get(l, l); t = _traduction((langue or "en")[:2]); n = t.gettext(ISO.get(l, a)) if t else ISO.get(l, a); n = re.split(r"[;(]", n)[0].split(",")[0].strip(); return n[:1].upper() + n[1:]
@functools.cache
def _iso():
    try: return {x["alpha_2"]: x["name"] for x in json.load(open("/usr/share/iso-codes/json/iso_639-3.json"))["639-3"] if "alpha_2" in x}
    except (OSError, ValueError, KeyError): return {}
@functools.cache
def _traduction(l):
    try: return gettext.translation("iso_639-3", languages=[l])
    except OSError: return None
def _plat(t): return re.sub("[أإآ]", "ا", "".join(c for c in unicodedata.normalize("NFD", t.lower()) if not unicodedata.combining(c))).replace("ة", "ه")
def langue_dite(m, c="fr"):
    """« anglais » → en ; rend None si ce n'est pas une langue"""
    m = _plat(m); return next((l for l in sorted(vers(), key=lambda l: l not in NOUS) if m and m in (_plat(nom(l, c)), _plat(nom(l, c)).removeprefix("ال"))), None) or {"chinois": "zh", "chinese": "zh", "chino": "zh", "grec": "el", "greek": "el", "griego": "el", "mandarin": "zh", "castillan": "es", "castellano": "es"}.get(m)
def mot_pour_mot(t, q):
    """la phrase telle qu'elle a été dite, avec ses accents : les ordres sont compris sans eux, mais « où » n'est pas « ou »"""
    M = re.findall(r"\w+", t); Q = re.findall(r"\w+", _plat(q)); n = len(Q)
    for i in range(len(M) - n + 1):
        if [_plat(m) for m in M[i:i + n]] == Q: d = [m for m in re.finditer(r"\w+", t)]; return t[d[i].start():d[i + n - 1].end()] if n else q
    return q
def droite(l): return l in ("ar", "fa", "he", "ur", "ug")
# --- reconnaître une langue
@functools.cache
def _profils(): d = json.load(gzip.open(ICI + "profils.json.gz")); d["latin"] = [l for l, g in d["grammes"].items() if sum(v for k, v in g.items() if len(k) == 1 and (k.isascii() or "à" <= k <= "ſ")) > .5]; return d
def _famille(t):
    c = {}
    for x in t:
        if not x.isalpha(): continue
        n = unicodedata.name(x, "").split(" ")[0]; c[n] = c.get(n, 0) + (2 if n in ("HIRAGANA", "KATAKANA", "HANGUL", "CJK") else 1)
    return c
SEULES = {"GREEK": "el", "HEBREW": "he", "HANGUL": "ko", "THAI": "th", "TAMIL": "ta", "TELUGU": "te", "KANNADA": "kn", "MALAYALAM": "ml", "GUJARATI": "gu", "BENGALI": "bn"}
def reconnait(t, souvent=()):
    """le code de la langue et la confiance de 0 à 1 ; « souvent » : les langues de la personne, à peine favorisées"""
    t = re.sub(r"https?://\S+|\S+@\S+", " ", t[:4000]); c = _famille(t)
    if not c: return None, 0
    if c.get("HIRAGANA", 0) + c.get("KATAKANA", 0) > .1 * sum(c.values()): return "ja", 1
    f = max(c, key=c.get)
    if f in SEULES: return SEULES[f], 1
    d = _profils(); G = d["grammes"]
    if f == "CJK": L = ["zh", "zh_hant"]
    elif f == "CYRILLIC": L = [l for l in ("ru", "uk", "bg") if l in G]
    elif f == "ARABIC": L = [l for l in ("ar", "fa", "ur") if l in G]
    elif f == "DEVANAGARI": L = [l for l in ("hi", "mr") if l in G]
    elif f == "LATIN": L = d["latin"]
    else: return None, 0
    if f == "CYRILLIC" and re.search("[ўЎ]", t): return "be", .9
    if f == "CYRILLIC" and re.search("[ђћџљњј]", t.lower()): return "sr", .9
    s = {l: math.log(1 if l in souvent else .6 if l in NOUS else .2) for l in L}; mots = re.findall(r"[^\W\d_]+", t)[:400]
    for m in mots:
        w = f" {m} "
        for n in (1, 2, 3):
            for i in range(len(w) - n + 1):
                g = w[i:i + n]
                if g != " ":
                    for l in L: s[l] += .5 * math.log(G[l].get(g, 0) + 3e-5)
        e = d["mots"].get(m.lower())
        if e and f == "LATIN":
            for l, v in zip(d["nous"], e):
                if l in s: s[l] += v
    o = sorted(s.values(), reverse=True); return max(s, key=s.get), 1 - math.exp(max(-50, o[1] - o[0])) if len(o) > 1 else 1
# --- les modèles
def chemin(de, a):
    """les traductions à enchaîner : directe, ou en passant par l'anglais"""
    de = source(de)
    if de == a or not a: return []
    if f"{de}-{a}" in catalogue(): return [f"{de}-{a}"]
    p = [f"{de}-en", f"en-{a}"]
    if any(x not in catalogue() for x in p): raise Erreur("Cette langue ne se traduit pas encore dans ce sens.")
    return p
def fichiers(p):
    for d in (DOS, PARTAGE):
        F = [f"{d}/{p}/{n}" for n in NOMS[:len(catalogue()[p])]]
        if all(map(os.path.exists, F)): return F
def manque(de, a): return [p for p in chemin(de, a) if not fichiers(p)]
def poids(P): return sum(f[1] for p in P for f in catalogue()[p])
def presentes(): return sorted(p for p in catalogue() if os.path.isdir(f"{DOS}/{p}") and fichiers(p))
def taille(p): return sum(os.path.getsize(f) for f in fichiers(p) or ())
def enleve(p): shutil.rmtree(f"{DOS}/{p}", ignore_errors=True)
def telecharge(P, avance=lambda f: None, stop=lambda: False, base=URL):
    """chaque fichier est vérifié avant de servir ; une langue n'apparaît que complète"""
    total = max(1, poids(P)); fait = 0; os.makedirs(DOS, exist_ok=True)
    if shutil.disk_usage(DOS).free < total * 2 + 200e6: raise Erreur("Il ne reste pas assez de place sur le disque.")
    for p in P:
        if fichiers(p): fait += poids([p]); continue
        d = f"{DOS}/.{p}.{os.getpid()}"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
        try:
            for n, (c, t, md5) in zip(NOMS, catalogue()[p]):
                for essai in range(4):
                    b = bytearray()
                    try:
                        with urllib.request.urlopen(urllib.request.Request(base + c, headers={"User-Agent": "DjetOS", "Accept-Encoding": "identity"}), timeout=40) as r:
                            while x := r.read(1 << 17):
                                b += x; avance(min(1, (fait + len(b)) / total))
                                if stop(): raise Erreur("arrêt")
                                if len(b) > t: break
                    except (OSError, ValueError) as e:
                        if isinstance(e, urllib.error.HTTPError) and e.code in (403, 404): raise Erreur("Cette langue a changé d'adresse. Mets DjetOS à jour, puis réessaie.")
                        time.sleep(essai); continue
                    if len(b) == t and base64.b64encode(hashlib.md5(b).digest()).decode() == md5: break
                else: raise Erreur("Le téléchargement n'a pas abouti. Vérifie ta connexion, puis réessaie.")
                fait += t; open(f"{d}/{n}", "wb").write(gzip.decompress(b))
            shutil.rmtree(f"{DOS}/{p}", ignore_errors=True); os.rename(d, f"{DOS}/{p}")
        finally: shutil.rmtree(d, ignore_errors=True)
# --- le moteur
def _sait(*D):
    if os.uname().machine != "x86_64": return True
    try: F = re.search(r"^flags\s*:(.*)$", open("/proc/cpuinfo").read(), re.M)[1].split(); return all(d in F for d in D)
    except (OSError, TypeError): return True
def ancien():
    """JavaScriptCore a besoin d'un processeur avec AVX (2011 et après, sauf des Celeron et des Pentium)"""
    return not _sait("avx")
def possible():
    """Node se contente de SSE 4.1 ; plus vieux que ça (avant 2008 chez Intel, 2011 chez AMD), aucun moteur ne tourne"""
    return _sait("ssse3", "sse4_1")
def pret(): return not ancien() or bool(shutil.which("node"))
PROTEGE = re.compile(r"""(?:https?://|www\.)[^\s<>«»"]+[^\s<>«».,;:!?)\]"'’]|[\w.+-]+@[\w-]+(?:\.[\w-]+)+|\b[A-Z]{2}\d{2}(?:[ \u00a0]?[A-Z0-9]{4}){3,7}(?:[ \u00a0]?[A-Z0-9]{1,3})?\b|\{\w*\}|%[sd]\b|(?<![\w/])(?:~|/[\w.-]+)?/[\w./-]+/[\w.-]+|`[^`\n]+`|\b\w+\.(?:pdf|docx?|odt|xlsx?|jpe?g|png|zip|exe|txt|com|fr|org|net|io)\b""")
def lettres(t): return any(c.isalpha() for c in t)
def crie(t): L = [c for c in t if c.isalpha()]; return len(L) > 6 and t.upper() == t and t.lower() != t and " " in t.strip()
def _bras():
    """des moteurs en plus pour un long document, selon les cœurs et la mémoire libre (0,8 Go chacun)"""
    try: libre = int(re.search(r"MemAvailable:\s*(\d+)", open("/proc/meminfo").read())[1]) / 1e6
    except (OSError, TypeError): libre = 0
    return max(0, min(3, (os.cpu_count() or 1) - 1, int((libre - 1.2) / .8)))
class Traducteur:
    """garde le moteur ouvert entre deux demandes, et le ferme après trois minutes de silence pour rendre la mémoire"""
    REPOS = 180
    def __init__(s): s.p = None; s.charges = []; s.verrou = threading.RLock(); s.memo = {}; s.minuteur = None
    def ferme(s):
        with s.verrou:
            if s.p:
                try: s.p.stdin.close(); s.p.wait(2)
                except Exception: s.p.kill(); s.p.wait()
                s.p.stdout.close()
            s.p = None; s.charges = []
    def _demande(s, q):
        if not s.p or s.p.poll() is not None:
            s.p and s.p.stdout.close(); s.charges = []; c = ["node", ICI + "noeud.js"] if ancien() else [sys.executable or "python3", os.path.dirname(ICI[:-1]) + "/djet_traduit_moteur.py"]
            s.p = subprocess.Popen(c, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf8")
        s.p.stdin.write(json.dumps(q) + "\n"); s.p.stdin.flush(); r = s.p.stdout.readline()
        if not r: raise OSError("moteur arrêté")
        r = json.loads(r)
        if "erreur" in r: raise OSError(r["erreur"])
        return r["r"]
    def _passe(s, cle, T, html):
        for essai in (0, 1):
            try:
                if s.p and s.p.poll() is not None: s.charges = []
                if cle not in s.charges:
                    while len(s.charges) > 1: s._demande({"oublie": s.charges[0]}); s.charges.pop(0)      # deux langues à la fois : au-delà, la mémoire du moteur déborde
                    s._demande({"charge": cle, "fichiers": fichiers(cle)}); s.charges.append(cle)
                elif s.charges[-1] != cle: s.charges.remove(cle); s.charges.append(cle)
                return s._demande({"cle": cle, "textes": T, "html": html})
            except (OSError, ValueError) as e:
                s.ferme()
                if essai: raise Erreur("Le moteur de traduction s'est arrêté.") from e
    def _lot(s, P, T, html):
        for c in P: T = s._passe(c, T, html)
        return T
    def traduis(s, T, de, a, html=False, avance=lambda f: None, stop=lambda: False):
        """une liste de textes ; avec html, les balises sont gardées autour des bons mots"""
        P = chemin(de, a); R = list(T)
        if not P: return R
        if manque(de, a): raise Erreur("Cette langue n'est pas encore sur ton PC.")
        with s.verrou:
            s.minuteur and s.minuteur.cancel(); B = {}; k = lambda t, h: (de, a, h, t)
            for t in dict.fromkeys(T):
                if lettres(re.sub(r"<[^>]*>|&\w+;", "", t) if html else t) and k(t, html) not in s.memo: q, h, cri = _prepare(t, de, html); B.setdefault(h, []).append((t, q, cri))
            tout = sum(len(q) for L in B.values() for _, q, _ in L) or 1; fait = 0
            try:
                lots = []
                for h, L in B.items():
                    while L:
                        n = c = 0
                        while n < len(L) and n < 64 and (not n or c + len(L[n][1]) < 3000): c += len(L[n][1]); n += 1
                        lots.append((h, L[:n], c)); L = L[n:]
                aide = [Traducteur() for _ in range(min(_bras(), len(lots) // 3))]; mauvais = []; un = threading.Lock(); lots.reverse()
                def travaille(m):
                    nonlocal fait
                    while not mauvais:
                        with un:
                            if not lots: return
                            h, lot, c = lots.pop()
                        try:
                            if stop(): raise Erreur("arrêt")
                            for (t, q, cri), r in zip(lot, m._lot(P, [q for _, q, _ in lot], h)): s.memo[k(t, html)] = _remet(t, q, r, h, html, cri, a)
                        except Exception as e: mauvais.append(e); return
                        with un: fait += c; m is s and avance(fait / tout)
                F = [threading.Thread(target=travaille, args=(m,), daemon=True) for m in aide]; [f.start() for f in F]; travaille(s)
                while any(f.is_alive() for f in F): time.sleep(.1); avance(fait / tout)
                [m.ferme() for m in aide]
                if mauvais: raise mauvais[0]
            finally: s.minuteur = threading.Timer(s.REPOS, s.ferme); s.minuteur.daemon = True; s.minuteur.start()
            R = [s.memo.get(k(t, html), t) for t in T]; len(s.memo) > 20000 and s.memo.clear(); return R
    def texte(s, t, de, a, **o):
        """un texte entier : les lignes, les blancs et les puces restent en place"""
        L = re.split(r"(\n)", recolle(t)); M = [re.fullmatch(r"(\s*(?:[-–—•*·▪◦‣☐☑✓→>#]+\s+|\d{1,3}[.)]\s+|\(?[a-z]\)\s+)?)(.*?)(\s*)", x, re.S).groups() for x in L]
        return "".join(x + y + z for (x, _, z), y in zip(M, s.traduis([m[1] for m in M], de, a, **o)))
def recolle(t):
    """un texte copié d'un PDF ou d'un courrier est coupé à chaque bout de ligne : les phrases sont remises d'un bloc"""
    L = t.split("\n"); P = [i for i in range(len(L) - 1) if 45 < len(L[i]) < 130 and re.match(r"\s*[^\W\d_]", L[i + 1]) and not re.search(r"[.!?:;»\"]\s*$", L[i])]
    if len(P) < 2 and not any(L[i + 1].lstrip()[:1].islower() for i in P): return t
    m = max((len(x) for x in L), default=0); r = L[:1]
    for i in range(1, len(L)):
        coupe = i - 1 in P and (L[i].lstrip()[:1].islower() or len(L[i - 1]) > .72 * m) or 45 < len(L[i - 1]) and len(L[i - 1]) > .8 * m and P and re.match(r"[^\W\d_]", L[i])
        if coupe: r[-1] = r[-1].rstrip()[:-1] + L[i].lstrip() if re.search(r"[^\W\d_]-\s*$", r[-1]) and L[i].lstrip()[:1].islower() else r[-1].rstrip() + " " + L[i].lstrip()
        else: r.append(L[i])
    return "\n".join(r)
def _prepare(t, de, html):
    """protège ce qui ne se traduit pas (adresses, comptes, noms de fichiers) et remet les MAJUSCULES en phrase"""
    cri = not html and crie(t); q = t
    if cri: q = t.lower(); i = next((i for i, c in enumerate(q) if c.isalpha()), 0); q = q[:i] + q[i].upper() + q[i + 1:]
    if not html and de == "fr": q = re.sub(r"[ \u00a0\u202f]+([:;?!])", r"\1", q)
    if not html:
        if not cri and PROTEGE.search(q):
            r = []; i = 0
            for m in PROTEGE.finditer(q): r += [H.escape(q[i:m.start()], False), "<code>", H.escape(m[0], False), "</code>"]; i = m.end()
            return "".join(r) + H.escape(q[i:], False), True, False
        return q, False, cri
    if "<" in q or "&" in q or PROTEGE.search(q):
        q = "".join(x if x.startswith("<") else PROTEGE.sub(lambda m: f"<code>{m[0]}</code>", x) for x in re.split(r"(<[^>]*>)", q))
    return q, True, False
def _remet(t, q, r, h, html, cri, a):
    if h and "<code>" in q:
        V = re.findall(r"(\s?)<code>(.*?)</code>(\s?)", q, re.S)
        if sorted(x[1] for x in V) != sorted(re.findall(r"<code>(.*?)</code>", r, re.S)): return t          # rien ne doit se perdre : plutôt l'original qu'un numéro faux
        av, ap = {x[1]: x[0] for x in V}, {x[1]: x[2] for x in V}
        def colle(m): x = m[2]; return (" " if (m[1] or av[x]) and m.start() else "") + x + (" " if (m[3] or ap[x]) and m.end() < len(r) and not re.match(r"[.,;:!?)\]»]", r[m.end():m.end() + 1]) else "")
        r = re.sub(r"(\s*)<code>(.*?)</code>(\s*)", colle, r, flags=re.S)
    if h and html:                                  # le moteur double ou oublie parfois une espace au bord d'une balise
        if "  " not in q: r = re.sub(r" {2,}", " ", re.sub(r" ((?:</?[^>]+>)+) ", lambda m: (m[1] + " ") if m[1].startswith("</") else (" " + m[1]), r))
        if re.search(r"</\w+>\s", q) and not re.search(r"</\w+>\w", q): r = re.sub(r"(</\w+>)(?=\w|&(?!nbsp))", r"\1 ", r)
    if h and not html: r = H.unescape(re.sub(r"<[^>]*>", "", r))
    if a == "fr": r = "".join(x if x.startswith("<") and html else re.sub(r"(?<=[^\W\d_»])(?=[?!;:](?:\s|$))", "\u00a0", x) for x in (re.split(r"(<[^>]*>)", r) if html else [r]))
    if cri: r = r.upper() if a != "tr" else r.replace("i", "İ").upper()
    return r
