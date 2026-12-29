"""La scène : file d'attente, albums, étiquettes, listes, paroles, flux de podcasts, abonnements (sans réseau)"""
import os, random, sys, tempfile, time, wave; os.environ["HOME"] = T = tempfile.mkdtemp(); sys.path.insert(0, "files"); import djet_scene as S
# la file
f = S.File(); L = [{"f": str(i)} for i in range(6)]; n = lambda x: x and x["f"]; assert n(f.met(L, 2)) == "2" and n(f.apres()) == "3" and n(f.suivant()) == "3" and n(f.precedent()) == "2"; f.ajoute([{"f": "a"}], True); assert n(f.suivant()) == "a" and n(f.suivant()) == "3"
f.i = len(f.ordre) - 1; assert f.suivant() is None and f.apres() is None; f.repete = "tout"; assert n(f.apres()) == "0" and n(f.suivant()) == "0"; f.repete = "un"; assert n(f.suivant()) == "0" == n(f.apres()) and n(f.suivant(True)) == "1"
random.seed(3); f = S.File(); f.melange = True; f.met(L, 4); assert n(f.ici()) == "4" and sorted(n(f.ici() if i == 0 else f.suivant()) for i in range(6)) == list("012345") and f.suivant() is None; f.bascule(False); c = n(f.ici()); assert f.ordre == list(range(6)) and f.ordre[f.i] == int(c)
f = S.File(); f.met(L, 2); f.retire(3); f.retire(0); assert n(f.ici()) == "2" and n(f.suivant()) == "4"; f = S.File(); assert f.ici() is None and f.suivant() is None and f.precedent() is None and f.met([]) is None
# les albums
m = lambda f, al, ar, p=0, de="", d=0, an=0: {"f": f, "album": al, "artiste": ar, "de": de, "piste": p, "disque": d, "an": an, "titre": f, "duree": 1}
A = S.albums([m("/m/x/2.mp3", "Été", "A", 2), m("/m/x/1.mp3", "été", "A", 1), m("/m/c/1.mp3", "Compil", "A", 1), m("/m/c/2.mp3", "Compil", "B", 2), m("/m/d/CD 2/1.mp3", "Double", "Z", 1, d=2), m("/m/d/CD1/1.mp3", "Double", "Z", 1, d=1), m("/m/g/1.mp3", "Greatest Hits", "A", 1), m("/m/h/1.mp3", "Greatest Hits", "B", 1), m("/m/seul.mp3", "", "", 0)]); R = {(a, b): [x["f"] for x in l] for a, b, l in A}
assert R[("été", "A")] == ["/m/x/1.mp3", "/m/x/2.mp3"] and R[("Compil", "*")] == ["/m/c/1.mp3", "/m/c/2.mp3"] and R[("Double", "Z")] == ["/m/d/CD1/1.mp3", "/m/d/CD 2/1.mp3"] and ("Greatest Hits", "A") in R and ("Greatest Hits", "B") in R and A[-1][0] == "", R
assert [x["f"] for x in S.cherche([m("a", "Été", "Beyoncé"), m("b", "x", "y")], "beyonce ete")] == ["a"]
# sans étiquettes, le nom du fichier sert ; un fichier abîmé ne bloque rien
try: import mutagen
except ImportError: mutagen = None
os.makedirs(T + "/M/Dossier"); M = T + "/M"
for x in ("03 - Zazie - Je suis.wav", "Dossier/12_Le_chat.wav", ".caché.wav"): w = wave.open(f"{M}/{x}", "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000); w.writeframes(b"\0\0" * 16000); w.close()
open(M + "/casse.mp3", "w").write("rien"); open(M + "/texte.txt", "w").write("x")
if mutagen:
    r = {os.path.basename(x["f"]): x for x in S.indexe(M)}; assert set(r) == {"03 - Zazie - Je suis.wav", "12_Le_chat.wav", "casse.mp3"}; z = r["03 - Zazie - Je suis.wav"]; assert (z["titre"], z["artiste"], z["piste"], z["duree"]) == ("Je suis", "Zazie", 3, 2.0) and r["12_Le_chat.wav"]["titre"] == "Le chat" and r["casse.mp3"]["titre"] == "casse"
    vu = z["vu"]; S.etiquettes = None; assert len(S.indexe(M)) == 3; os.remove(M + "/casse.mp3"); assert len(S.indexe(M)) == 2      # rien n'est rouvert si rien n'a changé
# listes et paroles
open(M + "/l.m3u", "w").write("\ufeff#EXTM3U\n#EXTINF:1,x\nDossier/12_Le_chat.wav\nDossier\\12_Le_chat.wav\nabsent.mp3\nhttps://r.fr/a\n"); assert S.lit_m3u(M + "/l.m3u") == [M + "/Dossier/12_Le_chat.wav"] * 2 + ["https://r.fr/a"]
open(M + "/l.pls", "w").write("[playlist]\nFile1=https://r.fr/b\nTitle1=x\nNumberOfEntries=1\n"); assert S.lit_m3u(M + "/l.pls") == ["https://r.fr/b"]; S.ecrit_m3u(M + "/e.m3u8", [m(M + "/Dossier/12_Le_chat.wav", "", "É")]); assert S.lit_m3u(M + "/e.m3u8") == [M + "/Dossier/12_Le_chat.wav"]
open(M + "/03 - Zazie - Je suis.lrc", "w").write("[ar:Z]\n[00:01.50]un\n[00:00.20][01:02.00]deux\n"); assert S.paroles(M + "/03 - Zazie - Je suis.wav") == [(.2, "deux"), (1.5, "un"), (62.0, "deux")]
# podcasts
X = '<?xml version="1.0"?><rss xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd"><channel><title> Mon  podcast </title><description>&lt;p&gt;Du &lt;b&gt;texte&lt;/b&gt;&lt;/p&gt;&lt;script&gt;x&lt;/script&gt;</description><itunes:image href="https://i/p.jpg"/><item><title>Vieux</title><pubDate>Mon, 02 Mar 2020 08:00:00 +0100</pubDate><enclosure url="https://a/1.mp3" type="audio/mpeg"/><itunes:duration>01:02:03</itunes:duration></item><item><title>Neuf</title><guid>g</guid><pubDate>Tue, 03 Mar 2026 08:00:00 GMT</pubDate><enclosure url="https://a/2.m4a?x=1" type="audio/x-m4a"/><itunes:duration>90</itunes:duration></item><item><title>Sans son</title></item><item><title>Piège</title><enclosure url="file:///etc/passwd" type="audio/mpeg"/></item></channel></rss>'
p = S.lit_flux(X.encode(), "https://f"); assert p["titre"] == "Mon podcast" and p["texte"] == "Du texte" and [e["titre"] for e in p["episodes"]] == ["Neuf", "Vieux"] and [e["duree"] for e in p["episodes"]] == [90, 3723] and S.fichier(p["episodes"][0]).endswith(".m4a")
for x in (b"", b"<html/>", b"<rss/>", b"pas du xml"):
    try: S.lit_flux(x); assert 0
    except S.Erreur as e: assert str(e) == "flux"
S.abonne(p); S.abonne({**p, "titre": "Neuf titre"}); assert [a["titre"] for a in S.abonnements()] == ["Neuf titre"]; S.abonne({"titre": 'A & "B"', "url": "https://g?a=1&b=2"}); S.ecrit_opml(T + "/o.opml"); assert {(a["titre"], a["url"]) for a in S.lit_opml(T + "/o.opml")} == {("Neuf titre", "https://f"), ('A & "B"', "https://g?a=1&b=2")}; S.desabonne("https://f"); assert len(S.abonnements()) == 1
S.note("a", 12.6); S.note("a", fini=True); assert S.ecoutes()["a"]["ou"] == 13 and S.ecoutes()["a"]["fini"]; assert [S.duree(x) for x in ("5:03", "", None, "x", "1:2:3:4")] == [303, 0, 0, 0, 0]
def hors(*a, **k): raise OSError
S.web = hors; S.ecrire(f"{S.DOS}/flux/{S.cle('https://f')}.json", p); os.utime(f"{S.DOS}/flux/{S.cle('https://f')}.json", (1, 1)); assert S.podcast("https://f")["titre"] == "Mon podcast"      # sans Internet, la copie gardée
print("scène : file, albums, listes et podcasts justes" + ("" if mutagen else " (étiquettes non essayées : mutagen absent)"))
