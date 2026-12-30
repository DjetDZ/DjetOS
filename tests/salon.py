"""Le salon : se retrouver par un code, frapper, entrer, se relier à plusieurs, sonner chez un proche. Image et son fabriqués, relais local, ou vrais relais avec --reseau."""
import json, os, sys, tempfile, time
os.environ["HOME"] = T = tempfile.mkdtemp(); os.environ["DJET_SALON_ESSAI"] = "1"; ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ICI + "/files", "/usr/share/djetos"]
import gi; gi.require_version("Soup", "3.0"); from gi.repository import GLib, Soup
nb = 0
def ok(t, v): global nb; nb += 1; print(("OK   " if v else "NON  ") + t, flush=True); v or os._exit(1)
class Faux:
    """un relais Nostr minuscule"""
    def __init__(s, port):
        s.S = Soup.Server(); s.C = {}; s.n = 0; s.lus = []; s.S.add_websocket_handler("/", None, None, s.vient); s.S.listen_local(port, Soup.ServerListenOptions.IPV4_ONLY)
    def vient(s, _S, _m, _p, c): s.C[c] = {}; c.connect("message", s.lit); c.connect("closed", lambda c: s.C.pop(c, None))
    def lit(s, c, _t, b):
        m = json.loads(b.get_data())
        if m[0] == "REQ": s.C[c][m[1]] = m[2]
        elif m[0] == "CLOSE": s.C[c].pop(m[1], None)
        elif m[0] == "EVENT":
            s.n += 1; e = m[1]; s.lus.append(e)
            for d, F in list(s.C.items()): [d.send_text(json.dumps(["EVENT", k, e])) for k, f in F.items() if e["kind"] in f["kinds"] and any(t[1] in f["#x"] for t in e["tags"])]
RESEAU = "--reseau" in sys.argv
if not RESEAU: R = [Faux(18471), Faux(18472)]; os.environ["DJET_SALON_RELAIS"] = "ws://127.0.0.1:18471/,ws://127.0.0.1:18472/"
import djet_salon as S, djet_salon_media as M
def tourne(f, t=15):
    """fait vivre la boucle jusqu'à ce que f soit vrai"""
    c = GLib.MainContext.default(); fin = time.time() + t * (2 if RESEAU else 1); reveil = GLib.timeout_add(50, lambda: True)
    while time.time() < fin and not f(): c.iteration(True)
    GLib.source_remove(reveil); return bool(f())
# --- les codes
ok("un code a douze chiffres", all(len(c) == 12 and c[0] != "0" and S.lire_code(S.joli(c)) == c for c in (S.nouveau_code() for _ in range(200)))); ok("chiffres arabes, lien, code faux", S.lire_code("٤٨ ٢٩ ١٣ ٠٧ ٧٥ ٢١") == "482913077521" and S.lire_code("https://x/salon/#AbCdEfGhIjKlMnOpQrStUv") == "AbCdEfGhIjKlMnOpQrStUv" and S.lire_code("12 34") is None)
ok("signature BIP 340, vecteur officiel", S.Cle(3).signe(bytes(32), bytes(32)).hex().upper().startswith("E907831F80848D1069A5371B402410364BDF1C5F8307B0084C55F1CE2DCA8215")); ok("les images de vérification ne dépendent pas du sens", S.verification("AA", "bb") == S.verification("BB", "aa") != S.verification("AA", "bc"))
# --- trois personnes et un code
class Qui:
    def __init__(s, nom, secret, **o): s.j = []; s.st = M.Studio(M.Son()); s.st.filme("camera"); s.r = S.Relais(); s.s = S.Salle(s.r, secret, nom, lambda offre, envoie, dit: M.Lien(s.st, offre, envoie, dit, S.conf()["stun"] if RESEAU else None), s.dit, **o)
    def dit(s, q, p):
        if q != "niveau": s.j.append((q, p[0].nom if isinstance(p, tuple) else p and p.nom)); isinstance(p, tuple) and q == "message" and s.j.append(("mot", p[1].get("x")))
    def vu(s, q, n=None): return any(x[0] == q and (n is None or x[1] == n) for x in s.j)
    def p(s, nom): return next(p for p in s.s.P.values() if p.nom == nom)
    def reliee(s, *N): return all(any(p.nom == n and p.lien and p.lien.etat == "connected" and p.lien.recu["video"] > 3 and p.lien.recu["audio"] > 3 for p in s.s.P.values()) for n in N)
    def ferme(s): s.s.ferme(); s.st.ferme()
c = S.secret_du_code(S.nouveau_code()); a = Qui("Élise", c, dedans=True); tourne(lambda: a.r.W, 10); b = Qui("Bilal", c); ok("quelqu'un frappe", tourne(lambda: a.vu("frappe", "Bilal"))); ok("rien ne passe avant l'accord", not b.s.dedans and not a.p("Bilal").lien)
a.s.accueille(a.p("Bilal")); t = time.time(); ok("image et son dans les deux sens", tourne(lambda: a.reliee("Bilal") and b.reliee("Élise"), 25)); print(f"      reliés en {time.time() - t:.1f} s")
ok("mêmes images de vérification", S.verification(*a.p("Bilal").lien.empreintes()) == S.verification(*b.p("Élise").lien.empreintes())); a.p("Bilal").lien.parle(t="mot", x="été ☀"); ok("un mot écrit arrive", tourne(lambda: b.vu("mot", "été ☀"), 5))
d = Qui("Chloé", c); tourne(lambda: b.vu("frappe", "Chloé")); b.s.accueille(b.p("Chloé")); ok("à trois, chacun voit les deux autres", tourne(lambda: a.reliee("Bilal", "Chloé") and b.reliee("Élise", "Chloé") and d.reliee("Élise", "Bilal"), 30))
x = Qui("Zoé", S.secret_du_code(S.nouveau_code()), dedans=True); tourne(lambda: False, 2); ok("un autre code, une autre salle", not x.s.P and not a.vu("frappe", "Zoé")); x.ferme()
e = Qui("Intrus", c); tourne(lambda: a.vu("frappe", "Intrus")); a.s.refuse(a.p("Intrus")); ok("un refus se voit", tourne(lambda: e.vu("refuse"), 8) and not e.s.dedans); e.ferme()
# --- une liaison qui tombe se refait
n = a.p("Bilal").num; b.p("Élise").lien.ferme(); (a if a.s._offre(a.p("Bilal")) else b).s._casse((a if a.s._offre(a.p("Bilal")) else b).p("Bilal" if a.s._offre(a.p("Bilal")) else "Élise")); ok("la liaison se refait seule", tourne(lambda: a.reliee("Bilal") and b.reliee("Élise") and a.p("Bilal").num != n, 30))
d.ferme(); ok("quelqu'un raccroche", tourne(lambda: a.vu("part", "Chloé") and b.vu("part", "Chloé"), 8)); L = b.p("Élise").lien
for g in ("ecran", "camera") * 2: a.st.filme(g, zone=(0, 0, 1280, 720)); tourne(lambda: False, .5); v = L.recu["video"]; ok("l'image suit quand on montre : " + g, tourne(lambda: L.recu["video"] > v + 8, 40))
b.st.arrete(); tourne(lambda: False, .5); v = a.p("Bilal").lien.recu["video"]; tourne(lambda: False, 1.5); ok("caméra coupée : plus d'image, le son reste", a.p("Bilal").lien.recu["video"] - v < 4 and a.reliee("Bilal"))
a.st.palier = 1; a.st.adapte(.2, 0); ok("mauvaise liaison : l'image s'allège", a.st.palier == 2); [a.st.adapte(0, .05) for _ in range(20)]; ok("puis elle revient", a.st.palier == 0); a.ferme(); b.ferme()
# --- une proposition qui arrive avant les présentations n'est pas perdue
class FauxLien:
    etat = "?"; ne = time.time(); distant = False; vus = []
    def recoit(s, d): s.vus.append(d["t"])
    def ferme(s): pass
r0 = S.Relais(); z = S.Salle(r0, b"z" * 32, "Zed", lambda *_: FauxLien(), lambda *_: None, ouverte=True); [z._ecoute({"de": "0" * 16, "a": z.l.moi, "n": 1} | d) for d in ({"t": "offre", "sdp": "v=0"}, {"t": "piste", "pistes": []})]; ok("rien avant les présentations", not FauxLien.vus); z._ecoute({"de": "0" * 16, "t": "bonjour", "nom": "Tôt", "genre": "pc", "dedans": True}); ok("ce qui est arrivé trop tôt est repris", FauxLien.vus == ["offre", "piste"]); z.ferme()
T = []
for k in range(1 if RESEAU else 6): q = bytes([k + 1]) * 32; a = Qui("Un", q, ouverte=True); tourne(lambda: a.r.W, 10); b = Qui("Deux", q, ouverte=True); t = time.time(); T.append(tourne(lambda: a.reliee("Deux") and b.reliee("Un"), 9) and time.time() - t); a.ferme(); b.ferme()
ok("entre proches, la liaison se fait du premier coup, à chaque fois : " + " ".join(f"{t:.1f}" for t in T) + " s", all(T))
# --- sonner chez un proche
s1 = "11" * 32; S.ajoute("Mamie", s1); S.ajoute("Jean-Éric", "33" * 32); ok("retrouver un proche à la voix", [(S.trouve(q) or {}).get("nom") for q in ("mamie", "ma mamie", "jean eric", "mami", "le plombier", "")] == ["Mamie", "Mamie", "Jean-Éric", "Mamie", None, None]); S.garde(S.proches()[:1]); ok("les proches sont gardés à l'abri", os.stat(S.DOS + "/proches.json").st_mode & 0o77 == 0); J = []; r1, r2 = S.Relais(), S.Relais(); tourne(lambda: r1.W and r2.W, 10); A = S.Sonnette(r1, lambda q, p, d: J.append(("A", q, p["nom"], d.get("nom")))); B = S.Sonnette(r2, lambda q, p, d: (J.append(("B", q, p["nom"], d.get("nom"))), q == "sonne" and B.envoie(p, "pris"))); tourne(lambda: False, .5); A.envoie(S.proches()[0], "sonne", nom="Samy", salle="22" * 32); ok("ça sonne, et la réponse revient", tourne(lambda: ("B", "sonne", "Mamie", "Samy") in J and any(j[:2] == ("A", "pris") for j in J), 8)); ok("le lieu change chaque jour", S.du_jour(S.proches()[0], "2026-12-30") != S.du_jour(S.proches()[0], "2026-12-31")); A.ferme(); B.ferme()
if not RESEAU: t = json.dumps([e for r in R for e in r.lus]); ok("le relais ne lit rien", len(R[0].lus) > 20 and not any(m in t for m in ("Bilal", "candidate", "bonjour", "fingerprint"))); ok("messages de tailles semblables", all(len(e["content"]) % 4 == 0 for e in R[0].lus))
print(nb, "essais, tous bons", flush=True); os._exit(0)
