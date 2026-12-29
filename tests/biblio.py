"""La bibliothèque : lecture des livres, recherche, articles nettoyés, livres libres, catalogue (sans réseau)"""
import gzip, json, os, sys, tempfile, time, zipfile; os.environ["HOME"] = T = tempfile.mkdtemp(); sys.path.insert(0, "files")
import djet_biblio as B; B.rayon = lambda: T + "/Livres"; os.makedirs(T + "/Livres"); PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010802000000907753de0000000c49444154789c63f8cfc0000003010100c9fe92ef0000000049454e44ae426082")
def epub(f, F, plus={}):
    with zipfile.ZipFile(f, "w") as z:
        z.writestr("mimetype", "application/epub+zip"); z.writestr("META-INF/container.xml", '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OPS/l.opf"/></rootfiles></container>')
        for n, c in {**F, **plus}.items(): z.writestr(n, c)
OPF = '<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" xmlns:dc="http://purl.org/dc/elements/1.1/"><metadata><dc:title>Le  Chat &amp; la Lune</dc:title><dc:creator>Ana Œuf</dc:creator><dc:language>fr-FR</dc:language><meta name="cover" content="c"/></metadata><manifest><item id="a" href="un%20deux.xhtml" media-type="application/xhtml+xml"/><item id="b" href="b.html" media-type="application/xhtml+xml"/><item id="z" href="absent.xhtml" media-type="application/xhtml+xml"/><item id="c" href="img/c.png" media-type="image/png"/><item id="n" href="t.ncx" media-type="application/x-dtbncx+xml"/></manifest><spine toc="n"><itemref idref="a"/><itemref idref="b"/><itemref idref="z"/></spine></package>'
F = {"OPS/l.opf": OPF, "OPS/un deux.xhtml": '<?xml version="1.0" encoding="utf-8"?><!DOCTYPE html PUBLIC "x" "y"><html xmlns="http://www.w3.org/1999/xhtml"><head><title/></head><body><h1 id="d">Début</h1><p>L’été&nbsp;dernier, le chat dormait. Il rêvait&hellip;</p><script>mal()</script></body></html>', "OPS/b.html": "<html><body><p>Page <b>mal fermée<p>Un œuf à la mer".encode("cp1252"), "OPS/img/c.png": PNG, "OPS/t.ncx": '<!DOCTYPE ncx PUBLIC "a" "b"><ncx xmlns="http://www.daisy.org/z3986/2005/ncx/"><navMap><navPoint><navLabel><text>Un</text></navLabel><content src="un%20deux.xhtml#d"/><navPoint><navLabel><text>Un bis</text></navLabel><content src="b.html"/></navPoint></navPoint></navMap></ncx>'}
f = T + "/chat.epub"; epub(f, F); l = B.ouvrir_livre(f); assert (l.titre, l.auteur, l.langue, len(l.pages)) == ("Le Chat & la Lune", "Ana Œuf", "fr", 2) and l.couverture() == PNG and l.sommaire == [(0, "Un", 0, "d"), (1, "Un bis", 1, "")]
b, t = l.page(l.pages[0]); assert t == "application/xhtml+xml" and "\xa0" in b.decode() and "…" in b.decode(); b, t = l.page(l.pages[1]); assert t == "text/html" and "mal fermée" in b.decode() and "œuf" in b.decode()
assert l.paroles(0) == ["Début", "L’été dernier, le chat dormait. Il rêvait…"] and [x[0] for x in B.cherche_dans(l, "l'ete")] == [0] and B.cherche_dans(l, "A LA MER")[0][0] == 1 and not B.cherche_dans(l, "zèbre") and not B.cherche_dans(l, "(")
epub(T + "/v.epub", F, {"META-INF/license.lcpl": "{}"}); open(T + "/x.epub", "w").write("rien"); open(T + "/x.mobi", "w").write("rien")
for x, e in (("v.epub", "verrou"), ("x.epub", "abime"), ("x.mobi", "inconnu")):
    try: B.ouvrir_livre(T + "/" + x); assert 0
    except B.Erreur as r: assert str(r) == e, (x, r)
with zipfile.ZipFile(T + "/bd.cbz", "w") as z: [z.writestr(n, PNG) for n in ("p10.png", "p2.png", "p1.PNG", "__MACOSX/p0.png", ".cache.png", "lisez.txt")]
i = B.ouvrir_livre(T + "/bd.cbz"); assert i.N == ["p1.PNG", "p2.png", "p10.png"] and i.image(1) == PNG
open(T + "/n.txt", "wb").write("Été.\r\n\r\nDeux <b> & trois".encode("cp1252")); n = B.ouvrir_livre(T + "/n.txt"); assert n.paroles(0) == ["Été.", "Deux <b> & trois"]
P = B.phrases(["Bonjour. " + "a" * 700 + " fin.", "", "Oui ! Non ?"]); assert "".join(x for i, x in P if i == 0).replace(" ", "") == "Bonjour." + "a" * 700 + "fin." and max(len(x) for _, x in P) <= 283 and [x for i, x in P if i == 2] == ["Oui ! Non ?"] and [x for _, x in B.phrases(["M. Verne écrit. " * 40])][0].endswith("écrit.")
# l'étagère
a = B.ajoute(f); assert a == T + "/Livres/chat.epub" and B.ajoute(f) == a and B.ajoute(a) == a; epub(T + "/2/chat.epub" if os.makedirs(T + "/2") is None else "", {**F, "OPS/x": "autre"}); assert B.ajoute(T + "/2/chat.epub", True).endswith("chat (2).epub") and not os.path.exists(T + "/2/chat.epub"); assert len(B.livres()) == 2
B.marque(a, ch=1, dans=.5, part=.7); B.marque(a, marques=[[0, 1, 2, "x"]]); assert B.ou(a)["part"] == .7 and B.livres()[0] == a and B.fiche(a)["titre"] == "Le Chat & la Lune"; open(B.DOS + "/lecture.json", "w").write("[]"); assert B.ou(a) == {}
# les articles : ni script, ni mouchard, ni lien piégé
H = '<div><h2 onclick="x()">Titre</h2><p style="a">' + "Bonjour le monde. " * 20 + '</p><script>vole()</script><style>p{}</style><img src="/i.jpg" onerror="x()"><img src="https://m.x/p.gif" width="1" height="1"><a href="javascript:x()">a</a><a href="/b?c=1&d=2">b</a><iframe src="z"></iframe><p>Après</p><svg><p>non</p></svg><p>1 < 2 & 3</p></div>'
d = B.garde({"title": " Un <b> titre ", "content": H, "siteName": "Site", "lang": "fr-FR"}, "https://s.fr/a", lambda u: (b"JPG", "image/jpeg") if u == "https://s.fr/i.jpg" else 1 / 0); h = open(d + "/article.html").read()
assert not any(x in h for x in ("script", "onclick", "onerror", "style", "p.gif", "iframe", "non", "vole")) and 'src="i0.jpg"' in h and 'href="https://s.fr/b?c=1&amp;d=2"' in h and "Après" in h and "1 &lt; 2 &amp; 3" in h and "<h1>Un &lt;b&gt; titre</h1>" in h
r = B.ouvrir_livre(d); assert r.titre == "Un <b> titre" and r.langue == "fr" and r.page("i0.jpg") == (b"JPG", "image/jpeg") and B.articles() == [d]
for x in ("../fiche.json", "/etc/passwd", ".x"):
    try: r.page(x); assert 0
    except KeyError: pass
try: B.garde({"title": "x", "content": "<p>court</p>"}, "https://s.fr/b"); assert 0
except B.Erreur as e: assert str(e) == "vide"
assert B.adresse(" https://a.fr/b ") and B.adresse("lemonde.fr/x") == "https://lemonde.fr/x" and not any(map(B.adresse, ("bonjour", "file:///etc/passwd", "javascript:x", "https://a b", "", None)))
# livres libres
for a_, v in (("Verne, Jules, 1828-1905", 1), ("Camus, Albert, 1913-1960", 0), ("Homer, 751? BCE-651? BCE", 1), ("Anonymous", 1), ("Machin, X", 0), ("Poe, Edgar Allan, 1809-1849; Traducteur, Y, 1900-1980 [Translator]", 0), ("Poe, Edgar Allan, 1809-1849; Baudelaire, Charles, 1821-1867 [Translator]", 1), ("Vivant, Z, 1950-", 0), ("", 0)): assert B.libre(a_, 2026) == bool(v), a_
assert B.noms("Verne, Jules, 1828-1905; Baudelaire, Charles, 1821-1867 [Translator]") == "Jules Verne" and B.noms("Homer, 751? BCE-651? BCE") == "Homer"
os.makedirs(B.DOS, exist_ok=True); gzip.open(B.LISTE, "wt").write('Text#,Type,Issued,Title,Language,Authors,Subjects,LoCC,Bookshelves\n1,Text,2000,"L\'île\nmystérieuse",fr,"Verne, Jules, 1828-1905",,,\n2,Text,2000,Autre île,fr,"Vivant, Z, 1950-",,,\n3,Sound,2000,île,fr,"Verne, Jules, 1828-1905",,,\n4,Text,2000,The island,en; fr,"Verne, Jules, 1828-1905",,,\n'); assert B.gratuits("ile") == [(1, "L'île mystérieuse", "Jules Verne")] and len(B.gratuits("verne")) == 2 and B.gratuits("verne", "en")[0][0] == 4 and B.gratuits("x", "tr") == []
E = lambda n, fl, t, u, k="": f'<entry><title>{t}</title><name>{n}</name><flavour>{fl}</flavour><category>{k}</category><tags>a;_videos:no</tags><articleCount>5</articleCount><link rel="http://opds-spec.org/acquisition/open-access" href="{u}" length="2000000"/></entry>'
open(B.DOS + "/kiwix-fr.xml", "w").write('<feed xmlns="http://www.w3.org/2005/Atom">' + E("wikipedia_fr_all", "maxi", "W", "https://k/w_maxi.zim") + E("wikipedia_fr_all", "mini", "W", "https://k/w_mini.zim") + E("vikidia_fr_all", "maxi", "V", "https://k/v.zim") + E("ted_mul_x", "", "T", "https://k/t.zim", "ted") + E("wikinews_fr", "", "P", "http://k/p.zim") + "</feed>"); assert [(x[0], x[1], x[3]) for x in B.catalogue_zim("fr")] == [("vikidia_fr_all", "maxi", 2), ("wikipedia_fr_all", "mini", 2), ("wikipedia_fr_all", "maxi", 2)]
print("bibliothèque : livres, articles et catalogue justes")
