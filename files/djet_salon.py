"""Le salon, sans fenêtre ni caméra : se retrouver à plusieurs avec un code ou un proche enregistré, sans compte.
Les messages qui préparent l'appel passent par des relais publics (protocole Nostr), chiffrés : un relais ne voit ni les noms, ni le code, ni le contenu.
L'image et le son, eux, vont directement d'un PC à l'autre (WebRTC)."""
import base64, difflib, hashlib, hmac, json, os, re, secrets, time, unicodedata
CONF = "/etc/djetos/salon.json"; DOS = os.path.expanduser("~/.local/share/djetos/salon"); GENRE = 24817; MAX = 6; OUVERT = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "djet-salon-ouvert")
RELAIS = ["wss://nos.lol", "wss://relay.primal.net", "wss://nostr.mom", "wss://offchain.pub", "wss://relay.damus.io"]; STUN = ["stun://stun.nextcloud.com:3478", "stun://stun.cloudflare.com:3478"]; PAGE = "https://djetdz.github.io/DjetOS/salon/"
def conf():
    """une association peut avoir ses propres relais : {"relais": [...], "stun": "stun://…", "turn": "turn://nom:mot@…", "page": "https://…"}"""
    c = {"relais": RELAIS, "stun": STUN[0], "turn": None, "page": PAGE}
    try: c.update({k: v for k, v in json.load(open(CONF)).items() if k in c})
    except (OSError, ValueError, AttributeError): pass
    r = os.environ.get("DJET_SALON_RELAIS"); return c | ({"relais": r.split(",")} if r else {})
# --- le code d'un appel
CHIFFRES = {ord(a): str(i) for s in ("٠١٢٣٤٥٦٧٨٩", "۰۱۲۳۴۵۶۷۸۹") for i, a in enumerate(s)}
def nouveau_code(): return f"{secrets.randbelow(9) + 1}{secrets.randbelow(10 ** 11):011}"
def joli(c): return " ".join(re.findall("..", c))
def lire_code(t):
    """un code dicté, ou le lien d'une invitation"""
    m = re.search(r"#([\w-]{22})\b", t)
    if m: return m[1]
    c = re.sub(r"\D", "", t.translate(CHIFFRES)); return c if len(c) == 12 and c[0] != "0" else None
def b64(b): return base64.urlsafe_b64encode(b).decode().rstrip("=")
def secret_du_code(c):
    """le code a douze chiffres : il est étiré, pour que l'essayer au hasard coûte cher"""
    return hashlib.pbkdf2_hmac("sha256", c.encode(), b"djetos-salon-1", 600000, 32) if c.isdigit() else hashlib.sha256(b"djetos-salon-lien-1" + c.encode()).digest()
def derive(s, usage): return hmac.new(s, usage.encode(), hashlib.sha256).digest()
def propre(t, n): return "".join(x for x in str(t) if x.isprintable()).strip()[:n]
# --- signatures BIP 340, demandées par les relais ; la clé ne sert que le temps d'un appel
P = 2 ** 256 - 2 ** 32 - 977; N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141; G = (0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798, 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8)
def _plus(a, b):
    if a is None: return b
    if b is None: return a
    if a[0] == b[0] and a[1] != b[1]: return None
    l = (3 * a[0] * a[0] * pow(2 * a[1], -1, P) if a == b else (b[1] - a[1]) * pow(b[0] - a[0], -1, P)) % P; x = (l * l - a[0] - b[0]) % P; return x, (l * (a[0] - x) - a[1]) % P
def _fois(k, p=G):
    r = None
    while k:
        if k & 1: r = _plus(r, p)
        p = _plus(p, p); k >>= 1
    return r
def _etiq(t, m): h = hashlib.sha256(t.encode()).digest(); return hashlib.sha256(h + h + m).digest()
def o32(x): return x.to_bytes(32, "big")
class Cle:
    def __init__(s, d=None): d = d or secrets.randbelow(N - 1) + 1; q = _fois(d); s.d = d if q[1] % 2 == 0 else N - d; s.pub = o32(q[0])
    def signe(s, m, alea=None):
        t = o32(s.d ^ int.from_bytes(_etiq("BIP0340/aux", alea if alea is not None else secrets.token_bytes(32)), "big")); k = int.from_bytes(_etiq("BIP0340/nonce", t + s.pub + m), "big") % N; r = _fois(k); k = k if r[1] % 2 == 0 else N - k; e = int.from_bytes(_etiq("BIP0340/challenge", o32(r[0]) + s.pub + m), "big") % N; return o32(r[0]) + o32((k + e * s.d) % N)
def evenement(cle, lieu, contenu, quand=None):
    t = int(quand or time.time()); g = [["x", lieu]]; i = hashlib.sha256(json.dumps([0, cle.pub.hex(), t, GENRE, g, contenu], separators=(",", ":"), ensure_ascii=False).encode()).digest(); return {"id": i.hex(), "pubkey": cle.pub.hex(), "created_at": t, "kind": GENRE, "tags": g, "content": contenu, "sig": cle.signe(i).hex()}
# --- les relais publics, partagés par tous les lieux où l'on écoute
class Relais:
    def __init__(s, etat=lambda n: None):
        import gi; gi.require_version("Soup", "3.0"); from gi.repository import GLib, Soup
        s.GLib = GLib; s.Soup = Soup; s.S = Soup.Session(timeout=20, idle_timeout=0); s.W = {}; s.L = {}; s.vus = {}; s.file = []; s.ouvert = True; s.essais = {}; s.etats = [etat]; s.sig = Cle(); [s._relie(u) for u in conf()["relais"]]
    def _relie(s, u):
        if not s.ouvert: return False
        def pret(S, r):
            try: w = S.websocket_connect_finish(r)
            except s.GLib.Error: s._plus_tard(u); return
            if not s.ouvert: w.close(1000, None); return
            w.set_max_incoming_payload_size(1 << 18); w.set_keepalive_interval(25); s.W[u] = w; s.essais[u] = 0; w.connect("message", lambda _w, _t, b: s._recoit(b.get_data())); w.connect("closed", lambda *_: s._perdu(u, w)); w.connect("error", lambda *_: None)
            [w.send_text(s._demande(l)) for l in s.L.values()]; [w.send_text(t) for q, t in s.file if time.time() - q < 8]; s._etat()
        s.S.websocket_connect_async(s.Soup.Message.new("GET", u), None, [], 0, None, pret); return False
    def _demande(s, l): return json.dumps(["REQ", l.nom[:24], {"kinds": [GENRE], "#x": [l.nom], "since": int(time.time()) - 5}])
    def _etat(s): [f(len(s.W)) for f in s.etats]
    def _perdu(s, u, w): s.W.get(u) is w and s.W.pop(u); s.ouvert and (s._etat(), s._plus_tard(u))
    def _plus_tard(s, u): n = s.essais[u] = s.essais.get(u, 0) + 1; s.ouvert and s.GLib.timeout_add_seconds(min(60, 2 ** min(n, 6)), s._relie, u)
    def _envoie(s, t):
        for w in list(s.W.values()):
            try: w.send_text(t)
            except Exception: pass
    def ajoute(s, l): s.L[l.nom] = l; s._envoie(s._demande(l))
    def enleve(s, l): s.L.get(l.nom) is l and (s.L.pop(l.nom), s._envoie(json.dumps(["CLOSE", l.nom[:24]])))
    def _recoit(s, b):
        try:
            m = json.loads(b)
            if m[0] != "EVENT" or m[2]["id"] in s.vus: return
            e = m[2]; s.vus[e["id"]] = time.time(); l = s.L.get(next(t[1] for t in e["tags"] if t[0] == "x"))
            if len(s.vus) > 4000: v = time.time() - 300; s.vus = {k: t for k, t in s.vus.items() if t > v}
            if abs(time.time() - e["created_at"]) > 900 or not l: return
        except Exception: return
        l.recoit(e["content"])
    def publie(s, lieu, contenu): e = evenement(s.sig, lieu, contenu); s.vus[e["id"]] = time.time(); x = json.dumps(["EVENT", e], ensure_ascii=False); s.file = [f for f in s.file if time.time() - f[0] < 8] + [(time.time(), x)]; s._envoie(x)
    def ferme(s):
        s.ouvert = False
        for w in list(s.W.values()):
            try: w.close(1000, None)
            except Exception: pass
        s.W = {}; s.L = {}
class Lieu:
    """un lieu de rencontre : tout le monde y entend tout le monde, chiffré. ecoute(message) reçoit des dictionnaires ; dit(t, a, …) en envoie"""
    def __init__(s, relais, secret, ecoute, moi=None): from cryptography.hazmat.primitives.ciphers.aead import AESGCM; s.cle = AESGCM(derive(secret, "chiffre")); s.nom = derive(secret, "lieu").hex(); s.ecoute = ecoute; s.moi = moi or secrets.token_hex(8); s.r = relais; relais.ajoute(s)
    def recoit(s, contenu):
        try:
            c = base64.b64decode(contenu); d = json.loads(s.cle.decrypt(c[:12], c[12:], s.nom.encode()))       # ce qui n'a pas la clé de l'appel ne passe pas ici
            if not isinstance(d, dict) or not re.fullmatch(r"[0-9a-f]{16}", str(d.get("de"))) or d["de"] == s.moi or d.get("a") not in (None, s.moi): return
        except Exception: return
        s.ecoute(d)
    def dit(s, t, a=None, **k):
        n = secrets.token_bytes(12); c = json.dumps({"de": s.moi, "a": a, "t": t} | k, ensure_ascii=False).encode(); c += b" " * (-len(c) % 256)          # la longueur n'en dit pas trop
        s.r.publie(s.nom, base64.b64encode(n + s.cle.encrypt(n, c, s.nom.encode())).decode())
    def ferme(s): s.r.enleve(s)
# --- la salle : qui est là, qui entre, qui se relie à qui
class Personne:
    def __init__(s, i, nom, genre): s.id = i; s.nom = nom; s.genre = genre; s.vu = time.time(); s.dedans = False; s.lien = None; s.num = 0; s.pannes = 0
class Salle:
    """relie(offre, envoie) crée la liaison avec quelqu'un (voir djet_salon_media.Lien). dit(quoi, personne) prévient la fenêtre :
    frappe (veut entrer), arrive, part, lien (une liaison neuve, à montrer), relie, coupe, dedans, refuse, plein"""
    GENRE = "pc"
    def __init__(s, relais, secret, nom, relie, dit, dedans=False, ouverte=False):
        s.nom = propre(nom, 40) or "?"; s.relie = relie; s.dit = dit; s.dedans = dedans or ouverte; s.ouverte = ouverte; s.P = {}; s.attendus = set(); s.partis = set(); s.tot = {}; s.ouvert = True; s.GLib = relais.GLib; s.debut = time.time(); s.l = Lieu(relais, secret, s._ecoute); s.t = s.GLib.timeout_add(1500, s._bat); s.dernier = 0; s._bonjour()
    def _bonjour(s): s.dernier = time.time(); s.l.dit("bonjour", nom=s.nom, genre=s.GENRE, dedans=s.dedans)
    def _bat(s):
        """se signaler souvent tant qu'il manque quelqu'un, puis rarement"""
        if not s.ouvert: return False
        t = time.time(); seul = not s.dedans or not s.P or any(p.dedans and not (p.lien and p.lien.etat == "connected") for p in s.P.values())
        if t - s.dernier > (3 if seul and t - s.debut < 180 else 12): s._bonjour()
        for p in list(s.P.values()):
            if t - p.vu > 45 and not (p.lien and p.lien.etat == "connected"): s._oublie(p)
            elif p.lien and p.lien.etat != "connected" and t - p.lien.ne > (20 if p.lien.distant else 10): s._casse(p)
        return True
    def _offre(s, p): return s.GENRE == "pc" and (p.genre != "pc" or s.l.moi < p.id) or s.GENRE == p.genre and s.l.moi < p.id       # une seule des deux propose, et toujours la même
    def _admet(s, p):
        if not p.dedans: p.dedans = True; s.dit("arrive", p)
        s._lie(p); [s._ecoute(d) for d in s.tot.pop(p.id, [])]
    def _ecoute(s, d):
        if not s.ouvert or d["de"] in s.partis: return
        t, i = d["t"], d["de"]; p = s.P.get(i)
        if p: p.vu = time.time()
        if t == "bonjour":
            if not p:
                if len(s.P) >= MAX - 1: s.dedans and s.l.dit("plein", a=i); return
                p = s.P[i] = Personne(i, propre(d.get("nom"), 40) or "?", "web" if d.get("genre") == "web" else "pc"); s.GLib.timeout_add(0 if time.time() - s.dernier > .5 else 500, lambda: (s.ouvert and s._bonjour(), False)[1])
                if s.dedans and not d.get("dedans") and not s.ouverte and i not in s.attendus: s.dit("frappe", p)
            if s.dedans and (s.ouverte or p.dedans or i in s.attendus): s._admet(p)
        elif t == "entre" and not s.dedans and d.get("a"): s.dedans = True; s.attendus = {i, *map(str, d.get("membres", [])[:MAX])}; s.dit("dedans", None); s._bonjour(); [s._admet(q) for q in list(s.P.values()) if q.id in s.attendus]
        elif t == "admis" and s.dedans and p and p.dedans: q = str(d.get("qui")); s.attendus.add(q); q in s.P and s._admet(s.P[q])
        elif t in ("refus", "plein") and not s.dedans and d.get("a"): s.dit("refuse" if t == "refus" else t, p)
        elif t == "adieu": s.partis.add(i); p and s._oublie(p)
        elif t in ("offre", "reponse", "piste") and d.get("a"):
            if not p or not s.dedans or not (p.dedans or i in s.attendus):
                L = s.tot.setdefault(i, []); len(L) < 40 and len(s.tot) < 12 and L.append(d); return          # arrivée avant les présentations : on la garde pour après
            n = d.get("n")
            if t == "offre" and not s._offre(p) and not (p.lien and n == p.num): p.dedans or (setattr(p, "dedans", True), s.dit("arrive", p)); p.lien and p.lien.ferme(); p.num = n; s._cree(p, False)
            if p.lien and n == p.num: p.lien.recoit(d)
    def _lie(s, p):
        if s.ouvert and not p.lien and s._offre(p): p.num += 1; s._cree(p, True)
    def _cree(s, p, offre): n = p.num; p.lien = s.relie(offre, lambda t, **k: s.ouvert and s.l.dit(t, a=p.id, n=n, **k), lambda q, v: s._lien(p, n, q, v)); s.dit("lien", p)
    def _lien(s, p, n, q, v):
        if not s.ouvert or n != p.num or s.P.get(p.id) is not p: return
        if q == "etat":
            if v == "connected": p.pannes = 0; s.dit("relie", p)
            elif v == "disconnected": s.dit("coupe", p); l = p.lien; s.GLib.timeout_add(6000, lambda: (p.lien is l and l and l.etat == "disconnected" and s._casse(p), False)[1])
            elif v == "failed": s._casse(p)
        else: s.dit(q, (p, v))
    def _casse(s, p):
        """la liaison est tombée : on recommence, trois fois, puis on le dit"""
        p.lien and p.lien.ferme(); p.lien = None; p.pannes += 1; s.dit("coupe" if p.pannes < 4 else "impossible", p)
        if p.pannes < 4: s.GLib.timeout_add(1200, lambda: (s.P.get(p.id) is p and p.dedans and s._lie(p), False)[1])
    def _oublie(s, p): p.lien and p.lien.ferme(); p.lien = None; s.P.pop(p.id, None) and s.dit("part", p)
    def accueille(s, p):
        if s.P.get(p.id) is not p or p.dedans: return
        s.l.dit("entre", a=p.id, membres=[q.id for q in s.P.values() if q.dedans]); s.l.dit("admis", qui=p.id); p.dedans = True; s.dit("arrive", p); s._lie(p)
    def refuse(s, p): s.l.dit("refus", a=p.id); s.P.pop(p.id, None)
    def ferme(s):
        if not s.ouvert: return
        s.l.dit("adieu"); s.ouvert = False; s.GLib.source_remove(s.t); [p.lien.ferme() for p in s.P.values() if p.lien]; s.P = {}; s.GLib.timeout_add(400, lambda: (s.l.ferme(), False)[1])
# --- faire sonner chez un proche
class Sonnette:
    """écoute tous les proches à la fois ; dit(quoi, proche, message) : sonne, pris, refus, ici, raccroche"""
    def __init__(s, relais, dit): s.r = relais; s.dit = dit; s.L = {}; s.jour = None; s.relit(); s.t = relais.GLib.timeout_add_seconds(60, lambda: (s.relit(), True)[1])
    def relit(s):
        j = {time.strftime("%Y-%m-%d", time.gmtime(time.time() + d)) for d in (-900, 0, 900)}; V = {(p["secret"], x): p for p in proches() for x in j}
        for k in [k for k in s.L if k not in V]: s.L.pop(k).ferme()
        for k, p in V.items():
            if k not in s.L: s.L[k] = Lieu(s.r, du_jour(p, k[1]), lambda d, p=p: d["t"] in ("sonne", "pris", "refus", "ici", "raccroche") and s.dit(d["t"], p, d))
    def envoie(s, p, t, **k): l = s.L.get((p["secret"], time.strftime("%Y-%m-%d", time.gmtime()))); l and l.dit(t, **k)
    def ferme(s): s.r.GLib.source_remove(s.t); [l.ferme() for l in s.L.values()]; s.L = {}
def verification(a, b):
    """quatre images que les deux côtés voient pareil, si personne ne s'est glissé au milieu ; a et b : empreintes des deux connexions"""
    I = "🐶🐱🦁🐴🦄🐷🐘🐰🐼🐔🐧🐢🐟🐙🦋🌻🌲🌵🍄🌍🌙☁🔥🍌🍎🍓🌽🍕🎂❤😀🤖🎩👓🔧🎅👍☂⌛⏰🎁💡📕✏📎✂🔒🔑🔨☎🏁🚂🚲✈🚀🏆⚽🎸🎺🔔⚓🎧📁📌"; h = hashlib.sha256("|".join(sorted((a.upper(), b.upper()))).encode()).digest(); n = int.from_bytes(h[:3], "big"); return [I[n >> 18 & 63], I[n >> 12 & 63], I[n >> 6 & 63], I[n & 63]]
# --- les proches : un secret partagé une fois pour toutes, pendant un appel
def proches():
    try: L = json.load(open(DOS + "/proches.json")); return [p for p in L if re.fullmatch(r"[0-9a-f]{64}", str(p.get("secret"))) and p.get("nom")]
    except (OSError, ValueError, AttributeError, TypeError): return []
def plat(t): return " ".join(re.sub(r"[^\w ]", " ", "".join(c for c in unicodedata.normalize("NFKD", str(t).lower()) if unicodedata.category(c) != "Mn")).split())
def trouve(q):
    """le proche dont on a dit le nom, même un peu de travers"""
    q = plat(q); L = [(plat(p["nom"]), p) for p in proches()]
    if not q: return None
    m = next((p for n, p in L if n == q), None) or next((p for n, p in L if set(q.split()) & set(n.split())), None)
    if not m: d = difflib.get_close_matches(q, [n for n, _ in L], 1, .7); m = d and next(p for n, p in L if n == d[0]) or None
    return m
def garde(L):
    os.makedirs(DOS, mode=0o700, exist_ok=True); f = DOS + "/proches.json"; d = os.open(f + ".neuf", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600); os.write(d, json.dumps(L, ensure_ascii=False).encode()); os.close(d); os.replace(f + ".neuf", f)
def ajoute(nom, secret): L = [p for p in proches() if p["secret"] != secret]; L.append({"nom": propre(nom, 40) or "?", "secret": secret}); garde(L)
def du_jour(p, jour=None):
    """le lieu où joindre un proche change chaque jour : un relais ne peut pas suivre deux personnes dans le temps"""
    return derive(bytes.fromhex(p["secret"]), "jour " + (jour or time.strftime("%Y-%m-%d", time.gmtime())))
