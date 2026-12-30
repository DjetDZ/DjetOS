"""La ruche : entrer avec un code, se reconnaître, ordres en liste fermée, permissions, fichiers, PC éteints (deux côtés sur ce PC)"""
import io, os, socket, ssl, sys, tempfile, threading, time
T = tempfile.mkdtemp(); os.environ.update(HOME=T, DJET_RUCHE=T + "/reine", DJET_RUCHE_MEMBRE=T + "/m1", DJET_RUCHE_PORT="47930", DJET_SESSION="lea/1000/:9"); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "files")); import djet_ruche as R
n = 0
def ok(x, quoi):
    global n; n += 1
    if not x: print("RATÉ :", quoi, flush=True); os._exit(1)
def attend(f, quoi, s=12):
    fin = time.time() + s
    while time.time() < fin:
        if f(): return ok(True, quoi)
        time.sleep(.05)
    ok(False, quoi)
CAT = {"apt:vlc", "apt:gimp", "flatpak:org.mozilla.firefox"}; R.catalogue = lambda: CAT
# --- les ordres : une liste fermée
O = lambda **k: R.ordre({"id": "a" * 12, **k}, CAT)
for k in ({"quoi": "commande", "texte": "rm -rf /"}, {"quoi": "message"}, {"quoi": "site", "adresse": "file:///etc/passwd"}, {"quoi": "site", "adresse": "https://x.fr' ; reboot"}, {"quoi": "installe", "cible": "apt:nmap"}, {"quoi": "installe", "cible": "apt:vlc; reboot"}, {"quoi": "fichier", "nom": "x", "taille": -1, "sha": "0" * 64}, {"quoi": "fichier", "nom": "x", "taille": 10, "sha": "z"}, {"quoi": ["message"]} if 0 else {"quoi": None}): ok(O(**k) is None, f"refusé : {k}")
ok(R.ordre({"id": "../x", "quoi": "libere"}, CAT) is None and R.ordre([], CAT) is None, "numéro bizarre"); ok(O(quoi="fichier", nom="../../etc/passwd", taille=1, sha="0" * 64)["nom"] == "_.._etc_passwd", "nom de fichier sûr"); ok(O(quoi="message", texte="a\u202eb\x1b[1m")["texte"] == "ab[1m", "texte sans caractères cachés"); ok(set(O(quoi="libere", autre=1)) == {"id", "quoi"}, "le reste est jeté"); ok(O(quoi="compte", nom="a:b,c=d", filtre=1)["nom"] == "a b c d", "nom de compte")
# --- entrer
os.makedirs(T + "/reine"); R.ecrire(T + "/reine/ruche.json", {"nom": "École Pagnol"}); q = R.Reine(); q.sert(); tous = list(R.DROITS); m1 = T + "/m1"
def refus(f):
    try: f(); return ""
    except R.Refus as x: return str(x)
ok(refus(lambda: R.rejoint("127.0.0.1", "00000000", "PC", tous)) == "ferme", "accueil fermé"); code = q.ouvre(); faux = f"{(int(code) + 1) % 10 ** 8:08}"; ok(refus(lambda: R.rejoint("127.0.0.1", faux, "PC", tous)) == "code" and not q.M and not os.path.exists(m1 + "/membre.json"), "mauvais code"); time.sleep(.2); ok(q.code["rates"] == 1, "essai compté")
ok(R.rejoint("127.0.0.1", code[:4] + " " + code[4:], "Salle 1", tous) == "École Pagnol", "bon code"); i1 = R.empreinte(R.identite(m1)); ok(q.M[i1]["nom"] == "Salle 1" and q.code["rates"] == 1, "inscrit"); ok(R.rejoint("127.0.0.1", code, "Salle 1", ["parler", "inconnu"], T + "/m2") and [m["nom"] for m in q.M.values()] == ["Salle 1", "Salle 1 2"], "deux PC du même nom"); i2 = R.empreinte(R.identite(T + "/m2")); ok(q.M[i2]["droits"] == ["parler"], "permissions choisies")
for f in ("cle.pem", "membre.json"): ok(os.stat(f"{m1}/{f}").st_mode & 0o77 == 0, "secret bien rangé")
q.code["rates"] = 40; refus(lambda: R.rejoint("127.0.0.1", code, "x", tous, T + "/m9")); ok(q.code["code"] != code and len(q.M) == 2, "trop d'essais : le code change"); q.ferme(); ok(refus(lambda: R.rejoint("127.0.0.1", code, "x", tous, T + "/m9")) == "ferme", "refermé")
# un intrus au milieu, qui ne connaît pas le code, ne peut pas se faire passer pour le poste principal
def intrus(s):
    c, _ = s.accept(); f = R.Fil(c); S = R._spake("reine", "11111111"); m = S.start(); k = S.finish(bytes.fromhex(f.ecoute()["m"])); p = R.identite(T + "/intrus"); f.dis(m=m.hex(), cert=p, nom="École Pagnol", preuve=R._preuve(k, "reine", p, "École Pagnol")); ok("non" in f.ecoute(), "le membre s'arrête")
s = socket.create_server(("127.0.0.1", 47951)); threading.Thread(target=intrus, args=(s,), daemon=True).start(); R.PORT = 47950; ok(refus(lambda: R.rejoint("127.0.0.1", code, "x", tous, T + "/m9")) == "code", "intrus démasqué"); R.PORT = 47930
# --- vivre dans la ruche
class M(R.Membre):
    def __init__(self, d): super().__init__(d); self.vus = []; self.code = 0; self.inv = {"quand": time.time(), "logiciels": ["apt:vlc"], "maj": 3}
    def inventaire(self): self.inv = {"quand": time.time(), "logiciels": ["apt:vlc"], "maj": 3}
    def dans_session(self, *c, entree=None, attend=False, s=None):
        self.vus.append((c, entree.read() if entree else None)); x = self
        class P: returncode = x.code; poll = lambda s: 0; wait = lambda s: 0
        return P()
    def _long(self, quoi, *c): self.vus.append((c, None)); time.sleep(.2); return "fait", ""
a = M(m1); threading.Thread(target=a.vis, daemon=True).start(); attend(lambda: i1 in q.la, "relié"); attend(lambda: q.M[i1]["etat"].get("personne") == "lea", "état reçu"); e = q.M[i1]["etat"]; ok(e["logiciels"] == ["apt:vlc"] and e["maj"] == 3 and e["disque"] > 0, "détail de l'état")
def etat(o, i): return next(x for x in q.O if x["id"] == o)["cibles"][i]["etat"]
o = q.demande([i1, i2], "message", texte="Bonjour à tous"); attend(lambda: etat(o, i1) == "lu", "message lu"); ok(etat(o, i2) == "absent" and a.vus[0][0] == ("djet-ruche", "--dit", "École Pagnol", "Bonjour à tous"), "message affiché, l'absent noté")
o = q.demande([i1], "site", adresse="https://fr.vikidia.org/"); attend(lambda: etat(o, i1) == "fait", "site"); ok(a.vus[-1][0] == ("xdg-open", "https://fr.vikidia.org/"), "site ouvert")
try: q.demande([i1], "site", adresse="javascript:x"); ok(False, "adresse")
except ValueError: ok(True, "adresse refusée dès l'envoi")
o = q.demande([i1, i2], "installe", cible="apt:gimp"); attend(lambda: etat(o, i1) == "fait", "installé"); ok(etat(o, i2) == "refuse", "permission non donnée"); ok(a.vus[-1][0][1:] == ("--cible", "apt:gimp", "installer"), "par la boutique")
# le membre vérifie lui-même : un poste principal trafiqué n'obtient rien de plus
a.c["droits"] = ["parler"]; o = q.demande([i1], "eteint"); attend(lambda: etat(o, i1) == "refuse", "le membre refuse lui-même"); a.c["droits"] = tous; q.la[i1].dis(ordre={"id": "b" * 12, "quoi": "commande", "texte": "reboot"}); attend(lambda: a.F.get("b" * 12, {}).get("etat") == "refuse", "ordre inconnu refusé")
a.code = 1; o = q.demande([i1], "eteint"); attend(lambda: etat(o, i1) == "annule", "la personne a dit non"); ok(not os.path.exists(m1 + "/poweroff"), "pas éteint"); a.code = 0; o = q.demande([i1], "redemarre"); attend(lambda: os.path.exists(m1 + "/reboot"), "redémarre")
# --- les fichiers
g = T + "/leçon n°1.pdf"; open(g, "wb").write(os.urandom(700000)); o = q.demande([i1, i2], "fichier", source=g); attend(lambda: etat(o, i1) == "fait", "fichier reçu"); ok(a.vus[-1][1] == open(g, "rb").read() and a.vus[-1][0][:3] == ("djet-ruche", "--depose", "leçon n°1.pdf"), "contenu exact"); ok(etat(o, i2) == "attente", "l'absent l'aura plus tard"); ok(not [x for x in os.listdir(m1) if x.startswith(".")], "rien ne traîne")
o3 = q.demande([i1], "fichier", source=g); attend(lambda: etat(o3, i1) == "fait", "second"); b = M(T + "/m2"); s = b.lie(); f = R.Fil(s); f.dis(prendre=o3); ok("non" in f.ecoute(), "pas pour lui"); s.close()
threading.Thread(target=b.vis, daemon=True).start(); attend(lambda: etat(o, i2) == "fait", "rattrapé en revenant"); q.vieillit(); ok(not os.path.exists(f"{T}/reine/envois/{o}"), "copie effacée quand tout le monde l'a")
P = R.prise_ouverte(R.prise("membre"), a.commande, 0o666); r = R.demande("membre", io.BytesIO(b"mon devoir"), q="rendre", nom="../devoir.odt", taille=10); ok(r.get("bien") == 1, "devoir rendu"); d = f"{T}/reine/Ruche/Salle 1/"; ok(os.listdir(d) == ["_devoir.odt"] and open(d + "_devoir.odt").read() == "mon devoir" and q.c["rendus"][0]["pc"] == "Salle 1", "rangé au nom du PC"); R.demande("membre", io.BytesIO(b"mon devoir"), q="rendre", nom="../devoir.odt", taille=10); ok(len(os.listdir(d)) == 2, "jamais écrasé"); v = R.demande("membre", q="vue"); ok(v["ruche"] == "École Pagnol" and v["la"] and v["faits"] and "cert" not in v, "le membre voit qui gère et ce qui a été fait")
# --- coupures : rien n'est refait deux fois
k = len(a.vus); a.f.ferme(); attend(lambda: a.f is not None and i1 in q.la, "revenu"); x = next(z for z in q.O if z["quoi"] == "installe"); x["cibles"][i1]["etat"] = "attente"; q.pousse(i1); attend(lambda: x["cibles"][i1]["etat"] == "fait", "déjà fait, dit sans refaire"); ok(len(a.vus) == k, "une seule fois")
# --- les intrus à la porte principale
def dehors(d):
    try: s = R.tls("membre", d, [q.cert]).wrap_socket(socket.create_connection(("127.0.0.1", R.PORT))); s.settimeout(3); f = R.Fil(s); f.dis(etat={"systeme": "x"}); f.ecoute(); return False
    except (OSError, ConnectionError): return True
ok(dehors(T + "/intrus"), "inconnu dehors"); s = socket.create_connection(("127.0.0.1", R.PORT)); s.send(b"GET / HTTP/1.0\r\n\r\n"); s.close(); s = socket.create_connection(("127.0.0.1", R.PORT + 1)); s.send(b"\0" * 5000); s.close(); time.sleep(.2); ok(i1 in q.la, "les mauvaises visites ne dérangent pas")
q.la[i1]; q.etat(i1, {"systeme": 3, "personne": "x" * 500, "mac": ["; reboot", "aa:bb:cc:dd:ee:ff"], "autre": 1}); e = q.M[i1]["etat"]; ok("systeme" not in e and len(e["personne"]) == 80 and e["mac"] == ["aa:bb:cc:dd:ee:ff"] and "autre" not in e, "un membre trafiqué ne salit pas le tableau")
q.oublie(i2); attend(lambda: i2 not in q.la, "retiré"); ok(dehors(T + "/m2"), "un PC retiré ne rentre plus")
# --- ce qui est choisi pour tous vaut pour les prochains
q.commande({"q": "prochains", "oui": True, "v": {"quoi": "installe", "cible": "flatpak:org.mozilla.firefox"}}); c = q.ouvre(); R.rejoint("127.0.0.1", c, "Neuf", tous, T + "/m3"); i3 = R.empreinte(R.identite(T + "/m3")); ok([o["quoi"] for o in q.O if i3 in o["cibles"]] == ["installe"], "le nouveau recevra Firefox"); ok(q.nouveaux == ["Neuf"], "annoncé")
q.note(); z = R.Reine(); ok(set(z.M) == set(q.M) and z.c == q.c and z.id == q.id, "tout est retrouvé après un redémarrage")
print(f"La ruche : {n} vérifications, tout va bien.", flush=True); os._exit(0)
