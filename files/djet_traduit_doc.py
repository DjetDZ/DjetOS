"""Traduire un document en gardant sa mise en page. Chaque format est ouvert, ses phrases traduites, puis refermé dans un nouveau fichier : l'original ne bouge pas."""
import copy, html as H, html.parser, io, os, re, subprocess, tempfile, zipfile
from djet_traduit import Erreur, droite, lettres, recolle
FORMATS = ("docx", "odt", "pptx", "odp", "xlsx", "ods", "epub", "html", "htm", "xhtml", "txt", "md", "srt", "vtt", "pdf")
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"; A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"; S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"; X = "{http://www.w3.org/XML/1998/namespace}"
T = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"; XH = "{http://www.w3.org/1999/xhtml}"
def _lit(b):
    from lxml import etree
    try: return etree.fromstring(b, etree.XMLParser(resolve_entities=False, huge_tree=True, no_network=True))
    except etree.XMLSyntaxError as e: raise Erreur("Ce document est abîmé.") from e
def _ecrit(r): from lxml import etree; return etree.tostring(r.getroottree(), xml_declaration=True, encoding="UTF-8", standalone=True)
class _Arbre(html.parser.HTMLParser):
    """le texte traduit revient avec des balises numérotées, parfois déplacées ou dédoublées"""
    def __init__(s, t): super().__init__(convert_charrefs=True); s.r = [None, []]; s.p = [s.r]; s.feed(t); s.close()
    def handle_starttag(s, t, a):
        n = dict(a).get("id")
        if t == "img": s.p[-1][1].append((int(n), None))
        elif t == "span": x = [int(n), []]; s.p[-1][1].append(x); s.p.append(x)
    def handle_startendtag(s, t, a): s.handle_starttag(t, a); t == "span" and s.p.pop()
    def handle_endtag(s, t):
        if t == "span" and len(s.p) > 1: s.p.pop()
    def handle_data(s, d): s.p[-1][1].append(d)
esc = lambda t: H.escape(t, False)
# --- le texte mélangé à des balises : LibreOffice, pages web, livres
class Melange:
    """un paragraphe dont le texte et les balises se suivent"""
    def __init__(s, el, opaque, blanc=None):
        s.el = el; s.O = []; s.opaque = opaque; s.blanc = blanc; s.source = s._va(el)
        s.simple = not s.O
    def _va(s, e):
        r = [esc(e.text or "")]
        for c in e:
            v = s.blanc and s.blanc(c)
            if v: r.append(v)
            elif not isinstance(c.tag, str) or s.opaque(c) or not lettres("".join(c.itertext())): s.O.append(c); r.append(f'<img id="{len(s.O) - 1}">')
            else: s.O.append(c); n = len(s.O) - 1; r.append(f'<span id="{n}">{s._va(c)}</span>')
            r.append(esc(c.tail or ""))
        return "".join(r)
    def demande(s): return (H.unescape(s.source), False) if s.simple else (s.source, True)
    def pose(s, t):
        e = s.el; at = dict(e.attrib)
        if s.simple: [e.remove(c) for c in list(e)]; e.text = t; return
        a = _Arbre(t); [e.remove(c) for c in list(e)]; e.text = None; vus = set(); s._remplit(e, a.r[1], vus)
        for n, c in enumerate(s.O):
            if n not in vus and (s.opaque(c) or not lettres("".join(c.itertext()))): c = copy.deepcopy(c); c.tail = None; e.append(c)          # une image ou une note ne se perd jamais
    def _remplit(s, e, L, vus):
        der = None
        for x in L:
            if isinstance(x, str):
                if der is None: e.text = (e.text or "") + x
                else: der.tail = (der.tail or "") + x
                continue
            n, f = x[0], x[1]; o = s.O[n]
            if f is None:
                if n in vus: continue
                c = copy.deepcopy(o)
            else:
                c = o.makeelement(o.tag, dict(o.attrib), o.nsmap)
                if n in vus: [c.attrib.pop(k) for k in ("id", X + "id") if k in c.attrib]
                s._remplit(c, f, vus)
            vus.add(n); c.tail = None; e.append(c); der = c
# --- Word et PowerPoint : le texte est rangé dans des morceaux qui portent chacun leur habit
class Morceaux:
    def __init__(s, p, ns):
        s.p = p; s.ns = ns; s.L = []                # (habit, contenant, texte) ou (None, contenant, objet)
        for c in p: s._prend(c, None)
        J = []
        for h, k, t in s.L:                          # Word coupe les mots sans raison : les voisins de même habit sont réunis
            if h is not None and J and J[-1][0] is not None and J[-1][3] == s._cle(h) and J[-1][1] is k: J[-1][2] += t
            else: J.append([h, k, t, s._cle(h) if h is not None else None])
        s.L = J; s.textes = [i for i, x in enumerate(J) if x[0] is not None]; bords = [i for i in s.textes if lettres(J[i][2])]
        s.simple = len(s.textes) == 1 or len(bords) == 1 and len(s.textes) <= 1
    def _cle(s, h):
        from lxml import etree; r = h.find(s.ns + "rPr")
        if r is None: return b""
        r = copy.deepcopy(r); [r.remove(c) for c in list(r) if c.tag in (s.ns + "lang", s.ns + "noProof")]; [r.attrib.pop(k, 0) for k in ("lang", "altLang", "dirty", "err", "noProof", "smtClean")]; return etree.tostring(r) if len(r) or r.attrib else b""
    def _prend(s, c, k):
        n = s.ns
        if c.tag == n + "r":
            enf = [x for x in c if x.tag != n + "rPr"]
            if n == W and any(x.tag in (W + "fldChar", W + "instrText") for x in enf): s.L.append((None, k, c)); return
            for x in enf:
                if x.tag == n + "t": x.text and s.L.append((c, k, x.text))
                elif x.tag == W + "noBreakHyphen": s.L.append((c, k, "-"))
                elif x.tag in (W + "lastRenderedPageBreak", W + "softHyphen"): pass
                else: o = c.makeelement(c.tag, dict(c.attrib), c.nsmap); r = c.find(n + "rPr"); r is not None and o.append(copy.deepcopy(r)); o.append(copy.deepcopy(x)); s.L.append((None, k, o))
        elif c.tag in (W + "hyperlink", W + "ins", W + "smartTag") and k is None: [s._prend(x, c) for x in c]
        elif c.tag in (n + "pPr", n + "endParaRPr", W + "proofErr", W + "bookmarkStart", W + "bookmarkEnd"): pass
        else: s.L.append((None, k, c))
    def demande(s):
        if not s.textes: return "", False
        if s.simple: return s.L[s.textes[0]][2], False
        return "".join(f'<img id="{i}">' if h is None else f'<span id="{i}">{esc(t)}</span>' for i, (h, k, t, _) in enumerate(s.L)), True
    def _run(s, h, t):
        r = h.makeelement(h.tag, dict(h.attrib), h.nsmap); q = h.find(s.ns + "rPr"); q is not None and r.append(copy.deepcopy(q)); x = h.makeelement(s.ns + "t"); x.text = t
        if s.ns == W: x.set(X + "space", "preserve")
        r.append(x); return r
    def pose(s, t):
        if s.simple: F = [(i, t if i == s.textes[0] else None) for i in range(len(s.L))]
        else:
            F = []
            def va(L, dans):
                for x in L:
                    if isinstance(x, str): x and F.append([dans, x])
                    elif x[1] is None: F.append([x[0], None])
                    else: va(x[1], x[0])
            va(_Arbre(t).r[1], None); d = None
            for f in F:                              # un blanc tombé entre deux morceaux va avec le précédent
                if f[0] is None: f[0] = d if d is not None else s.textes[0]
                elif f[1] is not None: d = f[0]
            vus = {i for i, x in F if x is None}; F += [[i, None] for i, x in enumerate(s.L) if x[0] is None and i not in vus]
        garde = [c for c in s.p if c.tag in (s.ns + "pPr",)]; fin = [c for c in s.p if c.tag == s.ns + "endParaRPr"]; marques = [c for c in s.p if c.tag in (W + "bookmarkStart", W + "bookmarkEnd")]
        [s.p.remove(c) for c in list(s.p)]; [s.p.append(c) for c in garde + marques]; der = dk = None; faits = set()
        for i, x in F:
            h, k, o, _ = s.L[i]
            if h is None:
                if i in faits: continue
                e = o
            else: e = s._run(h, x)
            faits.add(i)
            if k is None: s.p.append(e); der = None
            else:
                if der is None or dk is not k: der = k.makeelement(k.tag, dict(k.attrib), k.nsmap); s.p.append(der); dk = k
                der.append(e)
        [s.p.append(c) for c in fin]
def _lot(L, X_, de, a, avance, stop):
    """traduit une liste de paragraphes d'un coup, puis remet chacun à sa place"""
    D = [m.demande() for m in L]; R = [None] * len(L); n = [sum(len(t) for t, h in D if h == g) for g in (False, True)]; tot = sum(n) or 1; fait = 0
    for g in (False, True):
        I = [i for i, (t, h) in enumerate(D) if h == g and lettres(t)]
        if I:
            for i, r in zip(I, X_.traduis([D[i][0] for i in I], de, a, html=g, avance=lambda f, b=fait, k=n[g]: avance((b + f * k) / tot), stop=stop)): R[i] = r
        fait += n[g]
    for m, r in zip(L, R): r is not None and m.pose(r)
    return len(L)
def _parties(z, motif): return [n for n in z.namelist() if re.fullmatch(motif, n)]
def _zip(f, sortie, neuf):
    with zipfile.ZipFile(f) as z, zipfile.ZipFile(sortie, "w", zipfile.ZIP_DEFLATED) as s:
        for i in z.infolist(): s.writestr(i, neuf[i.filename] if i.filename in neuf else z.read(i), zipfile.ZIP_STORED if i.filename == "mimetype" else zipfile.ZIP_DEFLATED)
def _ouvre(f):
    try: z = zipfile.ZipFile(f)
    except (zipfile.BadZipFile, OSError) as e: raise Erreur("Ce document est abîmé, ou protégé par un mot de passe.") from e
    if sum(i.file_size for i in z.infolist()) > 800e6: raise Erreur("Ce document est trop gros.")
    return z
def office(f, sortie, X_, de, a, avance, stop):
    e = f.rsplit(".", 1)[1].lower(); N = {}; L = []; P = {}
    with _ouvre(f) as z:
        if e == "docx": M = _parties(z, r"word/(document|header\d*|footer\d*|footnotes|endnotes|comments)\.xml"); ns = W
        elif e == "pptx": M = _parties(z, r"ppt/(slides|notesSlides|diagrams)/[^/]+\.xml"); ns = A
        else: M = _parties(z, r"xl/(sharedStrings|worksheets/[^/]+|drawings/[^/]+)\.xml"); ns = A
        for n in M:
            r = _lit(z.read(n)); N[n] = r
            if e == "xlsx":
                for si in r.iter(S + "si", S + "is"):
                    q = si.findall(S + "r")
                    if not q: L += [Melange(t, lambda c: True) for t in si.findall(S + "t")]
                    else: L.append(_Cellule(si, q))
            for p in r.iter(ns + "p"):
                if any(t.text for t in p.iter(ns + "t")): P.setdefault(sum(1 for _ in p.iterancestors(ns + "p")), []).append(p)
            if droite(a) != droite(de) and ns == W: _sens(r, droite(a))
    tot = len(L) + sum(map(len, P.values())) or 1; fait = 0
    for k in sorted(P, reverse=True): fait += _lot([Morceaux(p, ns) for p in P[k]], X_, de, a, lambda v, b=fait, n=len(P[k]): avance((b + v * n) / tot), stop)         # les zones de texte d'abord : elles sont recopiées avec leur paragraphe
    _lot(L, X_, de, a, lambda v: avance((fait + v * len(L)) / tot), stop); _zip(f, sortie, {n: _ecrit(r) for n, r in N.items()})
def _sens(r, d):
    for p in r.iter(W + "p"):
        q = p.find(W + "pPr")
        if q is None: q = p.makeelement(W + "pPr"); p.insert(0, q)
        [q.remove(b) for b in q.findall(W + "bidi")]
        if d:
            b = q.makeelement(W + "bidi"); av = [c for c in q if c.tag in {W + k for k in ("adjustRightInd", "snapToGrid", "spacing", "ind", "contextualSpacing", "mirrorIndents", "suppressOverlap", "jc", "textDirection", "textAlignment", "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr", "sectPr", "pPrChange")}]
            av[0].addprevious(b) if av else q.append(b)
        for x in p.iter(W + "r"):
            h = x.find(W + "rPr")
            if h is None and d: h = x.makeelement(W + "rPr"); x.insert(0, h)
            if h is not None:
                [h.remove(b) for b in h.findall(W + "rtl")]
                if d: h.append(h.makeelement(W + "rtl"))
class _Cellule:
    """une case de tableur où plusieurs habits se suivent"""
    def __init__(s, si, Q): s.si = si; s.Q = Q
    def demande(s): return "".join(f'<span id="{i}">{esc(q.findtext(S + "t") or "")}</span>' for i, q in enumerate(s.Q)), True
    def pose(s, t):
        F = []; va = lambda L, d: [F.append((d, x)) if isinstance(x, str) else x[1] is not None and va(x[1], x[0]) for x in L]; va(_Arbre(t).r[1], None); d = 0; N = []
        for i, x in F: d = d if i is None else i; q = copy.deepcopy(s.Q[d]); q.find(S + "t").text = x; q.find(S + "t").set(X + "space", "preserve"); N.append(q)
        for q in s.Q: s.si.remove(q)
        for i, q in enumerate(N): s.si.insert(i, q)
def opendoc(f, sortie, X_, de, a, avance, stop):
    N = {}; L = []; D = "{urn:oasis:names:tc:opendocument:xmlns:drawing:1.0}"; O = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
    def blanc(c):
        if c.tag == T + "s": return "\u00a0" * min(200, int(c.get(T + "c", 1)))
        if c.tag == T + "soft-page-break": return "\u200b"
    voir = lambda c: c.tag not in (T + "span", T + "a", T + "meta-field")
    with _ouvre(f) as z:
        if "META-INF/manifest.xml" in z.namelist() and b"encryption-data" in z.read("META-INF/manifest.xml"): raise Erreur("Ce document est abîmé, ou protégé par un mot de passe.")
        for n in ("content.xml", "styles.xml"):
            if n not in z.namelist(): continue
            r = _lit(z.read(n)); N[n] = r
            for p in r.iter(T + "p", T + "h"):
                if any(q.tag in (T + "tracked-changes",) for q in p.iterancestors()): continue
                if lettres(_propre(p)): L.append(Melange(p, voir, blanc))
            if droite(a) != droite(de): _sens_odf(r, droite(a))
    L.sort(key=lambda m: -sum(1 for _ in m.el.iterancestors()))         # les notes et les zones de texte d'abord : elles sont recopiées avec leur paragraphe
    P = {}; [P.setdefault(sum(1 for q in m.el.iterancestors(T + "p", T + "h")), []).append(m) for m in L]; tot = len(L) or 1; fait = 0
    for prof in sorted(P, reverse=True):
        M = [Melange(m.el, voir, blanc) for m in P[prof]]; _lot(M, X_, de, a, lambda v, b=fait, k=len(M): avance((b + v * k) / tot), stop); fait += len(M)
    _zip(f, sortie, {n: _ecrit(r) for n, r in N.items()})
def _propre(p):
    r = [p.text or ""]
    for c in p: r += [_propre(c) if c.tag in (T + "span", T + "a", T + "meta-field") else "", c.tail or ""]
    return "".join(r)
def _sens_odf(r, d):
    ST = "{urn:oasis:names:tc:opendocument:xmlns:style:1.0}"; FO = "{urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0}"
    for s in r.iter(ST + "style", ST + "default-style"):
        if s.get(ST + "family") != "paragraph": continue
        p = s.find(ST + "paragraph-properties")
        if p is None: p = s.makeelement(ST + "paragraph-properties"); s.insert(0, p)
        if p.get(FO + "text-align") in (None, "start", "left" if d else "right"): p.set(FO + "text-align", "end" if d and p.get(FO + "text-align") in ("left", "start", None) else "start")
        p.set(ST + "writing-mode", "rl-tb" if d else "lr-tb")
BLOCS = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "td", "th", "dt", "dd", "caption", "figcaption", "title", "div", "blockquote", "section", "article", "body", "label", "button", "option", "summary", "legend", "a", "span", "pre", "header", "footer", "main", "nav", "aside", "center", "figure", "address"}
EN_LIGNE = {"a", "abbr", "b", "bdi", "bdo", "big", "cite", "dfn", "em", "font", "i", "ins", "del", "label", "mark", "q", "s", "small", "span", "strike", "strong", "sub", "sup", "time", "tt", "u"}
def _nu(e): return e.tag.rsplit("}", 1)[-1].lower() if isinstance(e.tag, str) else ""
def _blocs(r):
    """les éléments qui portent du texte directement, une seule fois chacun"""
    P = []
    def va(e):
        n = _nu(e)
        if n in ("script", "style", "code", "kbd", "samp", "svg", "math", "textarea", "head") or not n:
            if n == "head": P.extend(Melange(t, lambda c: True) for t in e.iter() if _nu(t) == "title" and lettres(t.text or ""))
            return
        direct = lettres(e.text or "") or any(_nu(c) in EN_LIGNE and lettres("".join(c.itertext())) or lettres(c.tail or "") for c in e)
        blocs = any(_nu(d) in BLOCS and _nu(d) not in EN_LIGNE for d in e.iterdescendants())
        if direct and not blocs and n != "pre": P.append(Melange(e, lambda c: _nu(c) not in EN_LIGNE)); return
        if direct:                                   # du texte nu à côté de blocs : il est traduit morceau par morceau
            if lettres(e.text or ""): P.append(_Nu(e, "text"))
            P.extend(_Nu(c, "tail") for c in e if lettres(c.tail or ""))
        [va(c) for c in e]
    va(r); return P
class _Nu:
    def __init__(s, e, ou): s.e, s.ou = e, ou
    def demande(s): return getattr(s.e, s.ou), False
    def pose(s, t): setattr(s.e, s.ou, t)
def web(f, sortie, X_, de, a, avance, stop):
    import lxml.html
    b = open(f, "rb").read(); m = re.search(rb"charset=[\"']?([\w-]+)", b[:4000]); r = lxml.html.document_fromstring(b, parser=lxml.html.HTMLParser(encoding=(m[1].decode() if m else "utf-8" if _utf8(b) else "cp1252")))
    _lot(_blocs(r), X_, de, a, avance, stop); r.set("lang", a.split("_")[0]); droite(a) != droite(de) and r.set("dir", "rtl" if droite(a) else "ltr")
    for x in r.iter("meta"):
        if "charset" in x.attrib: x.set("charset", "utf-8")
        elif "charset" in (x.get("content") or ""): x.set("content", "text/html; charset=utf-8")
    open(sortie, "wb").write(lxml.html.tostring(r, encoding="utf-8", doctype=r.getroottree().docinfo.doctype or "<!DOCTYPE html>"))
def _utf8(b):
    try: b.decode("utf8"); return True
    except UnicodeDecodeError: return False
def livre(f, sortie, X_, de, a, avance, stop):
    N = {}; L = []
    with _ouvre(f) as z:
        if any("encryption.xml" in n for n in z.namelist()) and b"adept" in b"".join(z.read(n) for n in z.namelist() if "encryption.xml" in n or "rights.xml" in n): raise Erreur("Ce livre est verrouillé par son vendeur : il ne peut pas être traduit.")
        for n in _parties(z, r"(?i).*\.(xhtml|html|htm)"):
            try: r = _lit(re.sub(rb"&(?!(?:amp|lt|gt|quot|apos|#\w+);)(\w+);", lambda m: H.unescape(m[0].decode()).encode(), z.read(n)))
            except Erreur: continue
            N[n] = r; L += _blocs(r); r.set("lang", a.split("_")[0]); X + "lang" in r.attrib and r.set(X + "lang", a.split("_")[0]); droite(a) and r.set("dir", "rtl")
        for n in _parties(z, r"(?i).*\.(ncx|opf)"):
            r = _lit(z.read(n)); N[n] = r
            for t in r.iter():
                if _nu(t) == "text" and lettres(t.text or ""): L.append(_Nu(t, "text"))
                if _nu(t) == "language": t.text = a.split("_")[0]
                if _nu(t) == "spine" and droite(a): t.set("page-progression-direction", "rtl")
    _lot(L, X_, de, a, avance, stop); _zip(f, sortie, {n: _ecrit(r) for n, r in N.items()})
def _texte(f):
    b = open(f, "rb").read(); from_ = "utf-8-sig" if _utf8(b) else "utf-16" if b[:2] in (b"\xff\xfe", b"\xfe\xff") else "cp1252"; return b.decode(from_, "replace").replace("\r\n", "\n")
def _md(t, X_, de, a, avance, stop):
    """Markdown : les étoiles et les liens deviennent des balises le temps de la traduction"""
    L = [re.fullmatch(r"(\s*(?:#{1,6} |[-*+] |\d+[.)] |> ?|\|)*)(.*?)(\s*)", x, re.S).groups() for x in recolle(t).split("\n")]; Q = []; B = [("strong", "**"), ("em", "*"), ("del", "~~")]
    for _, m, _ in L:
        q = esc(m); q = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", lambda k: f'<img id="{H.escape(k[0])}">', q); q = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda k: f'<a href="{H.escape(k[2])}">{k[1]}</a>', q)
        for b, s in B: q = re.sub(r"(?<![\w*])" + re.escape(s) + r"(?=\S)(.+?)(?<=\S)" + re.escape(s) + r"(?![\w*])", rf"<{b}>\1</{b}>", q)
        Q.append(q)
    R = X_.traduis(Q, de, a, html=True, avance=avance, stop=stop); S_ = []
    for (x, _, z), r in zip(L, R):
        r = re.sub(r'<img id="([^"]*)">', lambda k: H.unescape(k[1]), r); r = re.sub(r'<a href="([^"]*)">(.*?)</a>', lambda k: f"[{k[2]}]({H.unescape(k[1])})", r)
        for b, s in B: r = re.sub(rf"</?{b}>", lambda _k, s=s: s, r)
        S_.append(x + H.unescape(r) + z)
    return "\n".join(S_)
def brut(f, sortie, X_, de, a, avance, stop):
    t = _texte(f)
    if f.lower().endswith(".md"):
        P = re.split(r"(^```.*?^```\s*?$)", t, flags=re.S | re.M); n = sum(map(len, P[::2])) or 1; fait = 0; R = []
        for i, p in enumerate(P):
            R.append(p if i % 2 else _md(p, X_, de, a, lambda v, b=fait, k=len(p): avance((b + v * k) / n), stop)); fait += 0 if i % 2 else len(p)
        t = "".join(R)
    else: t = X_.texte(t, de, a, avance=avance, stop=stop)
    open(sortie, "w", encoding="utf8").write(t)
def _coupe(t, n):
    """un sous-titre tient en deux lignes de longueur voisine"""
    if len(t) <= 42 or n < 2 and len(t) <= 48: return t
    m = [i for i, c in enumerate(t) if c == " "]; i = min(m, key=lambda i: abs(i - len(t) / 2)) if m else 0; return t[:i] + "\n" + t[i + 1:] if i else t
def soustitres(f, sortie, X_, de, a, avance, stop):
    B = re.split(r"(\n{2,})", _texte(f)); I = []; Q = []
    for i in range(0, len(B), 2):
        L = B[i].rstrip("\n").split("\n"); k = next((j for j, l in enumerate(L) if "-->" in l), None)
        if k is not None and lettres("".join(L[k + 1:])): dia = all(re.match(r"\s*[-–—]", l) for l in L[k + 1:]) and len(L) - k > 2; I.append((i, k, dia, len(L) - k - 1)); Q += L[k + 1:] if dia else [" ".join(x.strip() for x in L[k + 1:])]
    R = iter(X_.traduis(Q, de, a, html=True, avance=avance, stop=stop) if any("<" in q for q in Q) else X_.traduis(Q, de, a, avance=avance, stop=stop))
    for i, k, dia, n in I: L = B[i].rstrip("\n").split("\n"); B[i] = "\n".join(L[:k + 1] + ([next(R) for _ in range(n)] if dia else [_coupe(next(R), n)]))
    open(sortie, "w", encoding="utf8").write("".join(B))
def pdf(*a): import djet_traduit_pdf as P; P.pdf(*a)
QUI = {"docx": office, "pptx": office, "xlsx": office, "odt": opendoc, "odp": opendoc, "ods": opendoc, "epub": livre, "html": web, "htm": web, "xhtml": web, "txt": brut, "md": brut, "srt": soustitres, "vtt": soustitres, "pdf": pdf}
def echantillon(f):
    """quelques phrases du document, pour deviner sa langue"""
    e = f.rsplit(".", 1)[-1].lower()
    if e in ("txt", "md", "srt", "vtt"): return _texte(f)[:4000]
    if e == "pdf": return subprocess.run(["pdftotext", "-l", "5", f, "-"], capture_output=True, text=True, errors="replace").stdout[:4000]
    if e in ("html", "htm", "xhtml"): import lxml.html; r = lxml.html.fromstring(open(f, "rb").read()); [x.drop_tree() for x in r.xpath("//script|//style")]; return r.text_content()[:4000]
    with _ouvre(f) as z:
        M = _parties(z, r"word/document\.xml|ppt/slides/[^/]+\.xml|xl/sharedStrings\.xml|content\.xml|(?i:.*\.x?html?)"); r = ""
        for n in M:
            r += " ".join(t.strip() for t in _lit(z.read(n)).itertext() if t.strip()) + " " if e != "epub" else re.sub(r"<[^>]*>", " ", z.read(n).decode("utf8", "replace").split("<body")[-1])
            if len(r) > 6000: break
        return r[:6000][-4000:]
def nouveau(f, langue):
    """« bail.docx » devient « bail - anglais.docx », sans jamais écraser"""
    a, e = os.path.splitext(f); n = f"{a} - {langue}{e}"; i = 2
    while os.path.exists(n): n = f"{a} - {langue} {i}{e}"; i += 1
    return n
def document(f, X_, de, a, langue, avance=lambda v: None, stop=lambda: False):
    e = f.rsplit(".", 1)[-1].lower()
    if e not in QUI: raise Erreur("Je ne sais pas traduire ce genre de fichier.")
    n = nouveau(f, langue)
    try: fd, t = tempfile.mkstemp(prefix=".interprete-", suffix="." + e, dir=os.path.dirname(os.path.abspath(f)) or "."); os.close(fd)
    except OSError as x: raise Erreur("Impossible d'enregistrer ici : le disque est plein ou protégé.") from x
    try: QUI[e](f, t, X_, de, a, avance, stop); os.chmod(t, 0o644 & ~_masque()); os.replace(t, n); return n
    except Erreur: raise
    except OSError as x: raise Erreur("Impossible d'enregistrer ici : le disque est plein ou protégé.") from x
    except Exception as x: raise Erreur("Ce document est abîmé.") from x
    finally: os.path.exists(t) and os.unlink(t)
def _masque(): m = os.umask(0); os.umask(m); return m
