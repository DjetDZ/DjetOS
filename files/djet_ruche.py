"""La ruche, le moteur : un poste principal, des PC membres. Chaque membre appelle le poste principal, jamais l'inverse ; les deux se reconnaissent
par leurs certificats, échangés une seule fois grâce à un code. Les ordres viennent d'une liste fermée : aucune commande libre ne passe."""
import hashlib, hmac, json, os, re, secrets, shutil, socket, ssl, struct, subprocess, sys, threading, time
H = os.path.expanduser("~"); DOS = os.environ.get("DJET_RUCHE") or H + "/.local/share/djetos/ruche"; MEM = os.environ.get("DJET_RUCHE_MEMBRE") or "/var/lib/djetos/ruche"
PORT = int(os.environ.get("DJET_RUCHE_PORT") or 47800); FICHIER_MAX = 500 << 20; LIGNE = 1 << 20; RESTE = 30 * 86400
def prise(role): return f"{MEM}/prise" if role == "membre" else DOS + "/prise"
# ce que le poste principal peut demander, rangé par permission ; chaque membre choisit ce qu'il accepte en entrant
DROITS = {"parler": {"message", "site", "fichier"}, "attention": {"attention", "libere", "verrouille"}, "courant": {"allume", "eteint", "redemarre"}, "logiciels": {"maj", "installe", "enleve"}, "compte": {"compte", "sanscompte"}}
PATIENTE = {"maj", "installe", "enleve", "fichier", "compte", "sanscompte"}      # attendent un PC éteint ; les autres n'ont de sens que tout de suite
FINIS = {"fait", "lu", "rate", "annule", "absent", "refuse"}
def lire(f, d):
    try: x = json.load(open(f, encoding="utf-8")); return x if type(x) is type(d) else d
    except (OSError, ValueError): return d
def ecrire(f, x): os.makedirs(os.path.dirname(f), 0o700, True); n = f"{f}.{threading.get_ident()}"; h = os.open(n, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600); os.write(h, json.dumps(x, ensure_ascii=False).encode()); os.close(h); os.replace(n, f)
def texte(x, n=200): return re.sub(r"[\x00-\x08\x0b-\x1f\x7f\u202a-\u202e\u2066-\u2069]", "", x)[:n].strip() if isinstance(x, str) else ""
def nom_sur(x): x = re.sub(r"[/\\:*?\"<>|\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]", "_", x if isinstance(x, str) else "").strip(". ")[-150:]; return x or "fichier"
def catalogue():
    try: return {a[3] for _, l in json.load(open("/usr/share/djetos/boutique.json")) for a in l if a[3].startswith(("apt:", "flatpak:"))}
    except (OSError, ValueError): return set()
def ordre(o, cat=None):
    """un ordre sûr, ou None : le membre ne se fie pas à ce qu'il reçoit"""
    if not isinstance(o, dict) or not isinstance(o.get("id"), str) or not re.fullmatch(r"[0-9a-f]{12}", o["id"]): return None
    q = o.get("quoi"); r = {"id": o["id"], "quoi": q}
    if q not in set().union(*DROITS.values()): return None
    if q in ("message", "attention"):
        r["texte"] = texte(o.get("texte"), 600)
        if q == "message" and not r["texte"]: return None
    elif q == "site":
        r["adresse"] = o.get("adresse")
        if not isinstance(r["adresse"], str) or len(r["adresse"]) > 2000 or not re.fullmatch(r"https?://[^\s\"'<>\\]+", r["adresse"]): return None
    elif q == "fichier":
        r.update(nom=nom_sur(o.get("nom")), taille=o.get("taille"), sha=o.get("sha"))
        if not isinstance(r["taille"], int) or not 0 <= r["taille"] <= FICHIER_MAX or not isinstance(r["sha"], str) or not re.fullmatch(r"[0-9a-f]{64}", r["sha"]): return None
    elif q in ("installe", "enleve"):
        r["cible"] = o.get("cible")
        if r["cible"] not in (catalogue() if cat is None else cat): return None
    elif q == "compte": r.update(nom=re.sub(r"[:,=]", " ", texte(o.get("nom"), 40)) or "Élève", filtre=bool(o.get("filtre")))
    return r
def droit(q): return next(d for d, S in DROITS.items() if q in S)
# --- l'identité de chaque PC
def identite(d):
    """la clé et le certificat de ce PC, faits au premier besoin ; valables même si l'horloge du PC est fausse"""
    c, k = d + "/cert.pem", d + "/cle.pem"
    if not (os.path.exists(c) and os.path.exists(k)):
        from cryptography import x509; from cryptography.hazmat.primitives import hashes, serialization as S; from cryptography.hazmat.primitives.asymmetric import ec; import datetime as D
        os.makedirs(d, 0o700, True); K = ec.generate_private_key(ec.SECP256R1()); n = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "ruche-" + secrets.token_hex(8))])
        C = x509.CertificateBuilder().subject_name(n).issuer_name(n).public_key(K.public_key()).serial_number(x509.random_serial_number()).not_valid_before(D.datetime(2000, 1, 1)).not_valid_after(D.datetime(2099, 1, 1)).add_extension(x509.BasicConstraints(True, 0), True).sign(K, hashes.SHA256())
        for f, x in ((k, K.private_bytes(S.Encoding.PEM, S.PrivateFormat.PKCS8, S.NoEncryption())), (c, C.public_bytes(S.Encoding.PEM))): h = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600); os.write(h, x); os.close(h)
    return open(c).read()
def empreinte(pem): return hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest()[:32]
def bon_cert(p):
    try: return isinstance(p, str) and len(p) < 4000 and p.count("BEGIN CERTIFICATE") == 1 and bool(empreinte(p))
    except ValueError: return False
def tls(role, d, certs):
    x = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER if role == "reine" else ssl.PROTOCOL_TLS_CLIENT); x.minimum_version = ssl.TLSVersion.TLSv1_3; x.check_hostname = False; x.verify_mode = ssl.CERT_REQUIRED; x.load_cert_chain(d + "/cert.pem", d + "/cle.pem"); certs and x.load_verify_locations(cadata="\n".join(certs)); return x
# --- parler : une ligne JSON par message
class Fil:
    def __init__(self, s): self.s = s; self.r = s.makefile("rb"); self.v = threading.Lock()
    def dis(self, **k):
        with self.v: self.s.sendall(json.dumps(k, ensure_ascii=False).encode() + b"\n")
    def ecoute(self):
        l = self.r.readline(LIGNE)
        if not l.endswith(b"\n"): raise ConnectionError
        try: x = json.loads(l)
        except ValueError: raise ConnectionError
        if not isinstance(x, dict): raise ConnectionError
        return x
    def octets(self, n, sortie):
        """recopie n octets ; rend leur empreinte"""
        h = hashlib.sha256()
        while n:
            b = self.r.read(min(n, 1 << 16))
            if not b: raise ConnectionError
            h.update(b); sortie.write(b); n -= len(b)
        return h.hexdigest()
    def ferme(self):
        try: self.s.shutdown(socket.SHUT_RDWR)
        except OSError: pass
        self.s.close()
def somme(f):
    h = hashlib.sha256()
    with open(f, "rb") as x:
        for b in iter(lambda: x.read(1 << 20), b""): h.update(b)
    return h.hexdigest()
# --- entrer dans la ruche : le code sert à SPAKE2, il ne circule jamais ; chaque essai n'en teste qu'un
def nouveau_code(): return f"{secrets.randbelow(10 ** 8):08}"
def _spake(cote, code): from spake2 import SPAKE2_A, SPAKE2_B; return (SPAKE2_A if cote == "membre" else SPAKE2_B)(re.sub(r"\D", "", code).encode(), idA=b"djet-ruche membre", idB=b"djet-ruche reine")
def _preuve(k, qui, *x): return hmac.new(k, "\0".join((qui, *x)).encode(), "sha256").hexdigest()
class Refus(Exception): pass
def rejoint(adresse, code, nom, droits, d=None):
    """côté membre (administrateur) : rend le nom de la ruche et retient son certificat"""
    d = d or MEM; moi = identite(d); D_ = ",".join(sorted(x for x in droits if x in DROITS)); S = _spake("membre", code)
    try: s = socket.create_connection((adresse, PORT + 1), 8)
    except OSError: raise Refus("injoignable")
    try:
        s.settimeout(15); f = Fil(s); f.dis(m=S.start().hex()); r = f.ecoute()
        if "refus" in r: raise Refus("ferme")
        from spake2 import SPAKEError
        try: k = S.finish(bytes.fromhex(r["m"]))
        except (SPAKEError, ValueError, KeyError, TypeError): raise Refus("code")
        c, n = r.get("cert"), texte(r.get("nom"), 60)
        if not bon_cert(c) or not hmac.compare_digest(str(r.get("preuve")), _preuve(k, "reine", c, n)): f.dis(non=1); raise Refus("code")
        f.dis(cert=moi, nom=nom, droits=D_, preuve=_preuve(k, "membre", moi, nom, D_, c)); r = f.ecoute()
        if not r.get("bienvenue"): raise Refus("code")
    except (OSError, ConnectionError): raise Refus("coupe")
    finally: s.close()
    ecrire(d + "/membre.json", {"ruche": n, "cert": c, "adresse": adresse, "nom": nom, "droits": D_.split(",") if D_ else [], "depuis": int(time.time())}); ecrire(d + "/faits.json", {}); return n
# --- se trouver : l'annonce passe par le service qui trouve déjà les imprimantes
AV = ("org.freedesktop.Avahi", "org.freedesktop.Avahi.")
def _bus(): from gi.repository import Gio; return Gio.bus_get_sync(Gio.BusType.SYSTEM)
def annonce(nom, id_, port=PORT):
    """publie la ruche sur le réseau ; à garder en mémoire tant que l'annonce doit durer"""
    from gi.repository import GLib; b = _bus(); g = b.call_sync(AV[0], "/", AV[1] + "Server", "EntryGroupNew", None, None, 0, 5000, None).unpack()[0]; t = [b"id=" + id_.encode()]
    b.call_sync(AV[0], g, AV[1] + "EntryGroup", "AddService", GLib.Variant("(iiussssqaay)", (-1, 0, 0, f"{nom[:40]} {id_[:4]}", "_djet-ruche._tcp", "", "", port, t)), None, 0, 5000, None); b.call_sync(AV[0], g, AV[1] + "EntryGroup", "Commit", None, None, 0, 5000, None); return b, g
def cherche(duree=4, id_=None):
    """[(nom, adresse, id)] des ruches du réseau ; s'arrête tout de suite si on trouve celle qu'on veut"""
    from gi.repository import GLib; import gi; r = []; x = GLib.MainContext.new(); x.push_thread_default()
    try:
        from gi.repository import Gio; b = Gio.DBusConnection.new_for_address_sync(Gio.dbus_address_get_for_bus_sync(Gio.BusType.SYSTEM), Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None); V = []
        b.signal_subscribe(None, AV[1] + "ServiceBrowser", "ItemNew", None, None, 0, lambda c, s, o, i, m, p: V.append(p.unpack()))
        b.call_sync(AV[0], "/", AV[1] + "Server", "ServiceBrowserNew", GLib.Variant("(iissu)", (-1, 0, "_djet-ruche._tcp", "", 0)), None, 0, 5000, None); fin = time.time() + duree
        while time.time() < fin:
            x.iteration(False); 
            while V:
                i, p, n, t, dom, _ = V.pop()
                try: R = b.call_sync(AV[0], "/", AV[1] + "Server", "ResolveService", GLib.Variant("(iisssiu)", (i, p, n, t, dom, 0, 0)), None, 0, 4000, None).unpack()
                except GLib.Error: continue
                k = next((bytes(z).decode("ascii", "replace")[3:] for z in R[9] if bytes(z).startswith(b"id=")), ""); a = (texte(re.sub(r" [0-9a-f]{4}$", "", n), 60), R[7], k); a in r or r.append(a)
                if id_ and k == id_: b.close_sync(None); return [a]
            time.sleep(.05)
        b.close_sync(None)
    except (GLib.Error, gi.repository.GLib.Error): pass
    finally: x.pop_thread_default()
    return r
def adresses():
    """les adresses de ce PC sur le réseau, pour les taper à la main si l'annonce ne passe pas"""
    try: J = json.loads(subprocess.run(["ip", "-j", "-4", "addr", "show", "scope", "global", "up"], capture_output=True, text=True).stdout or "[]")
    except (OSError, ValueError): return []
    return [a["local"] for i in J if not re.match(r"(docker|virbr|veth|br-|tun|wg|lxc)", i["ifname"]) for a in i.get("addr_info", [])]
def reveille(macs):
    """le « paquet magique » qui allume un PC éteint, si sa carte réseau l'accepte"""
    try: J = json.loads(subprocess.run(["ip", "-j", "-4", "addr"], capture_output=True, text=True).stdout or "[]"); B = {a["broadcast"] for i in J for a in i.get("addr_info", []) if a.get("broadcast")}
    except (OSError, ValueError): B = set()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for m in macs:
            for b in B | {"255.255.255.255"}:
                for _ in range(2):
                    try: s.sendto(b"\xff" * 6 + bytes.fromhex(m.replace(":", "")) * 16, (b, 9))
                    except OSError: pass
# --- le poste principal
class Reine:
    """tourne dans la session de la personne qui gère, sans droit particulier sur son propre PC"""
    def __init__(self, d=None):
        self.d = d or DOS; self.c = lire(self.d + "/ruche.json", {}); self.M = lire(self.d + "/membres.json", {}); self.O = lire(self.d + "/ordres.json", []); self.cert = identite(self.d); self.id = empreinte(self.cert); self.v = threading.RLock(); self.la = {}; self.code = None; self.stop = False; self.nouveaux = []; self.refait(); self.dirt = False
        for o in self.O:      # rien n'est resté en cours pendant notre absence
            for t in o["cibles"].values(): t["etat"] == "envoye" and t.update(etat="attente")
    def note(self):
        with self.v: ecrire(self.d + "/ruche.json", self.c); ecrire(self.d + "/membres.json", self.M); self.O = self.O[-300:]; ecrire(self.d + "/ordres.json", self.O)
    def refait(self): self.x = tls("reine", self.d, [m["cert"] for m in self.M.values()])
    # l'accueil des nouveaux
    def ouvre(self, minutes=30): self.code = {"code": nouveau_code(), "fin": time.time() + minutes * 60, "rates": 0}; self.nouveaux = []; return self.code["code"]
    def ferme(self): self.code = None
    def accueille(self, s):
        s.settimeout(15); f = Fil(s); c = self.code
        if not c or time.time() > c["fin"]: self.code = None; f.dis(refus="ferme"); return
        with self.v:
            if c["rates"] >= 40: self.code = {"code": nouveau_code(), "fin": c["fin"], "rates": 0}; c = self.code      # trop d'essais ratés : le code change
            c["rates"] += 1      # compté avant de répondre : couper la ligne ne donne pas d'essai gratuit
        r = f.ecoute(); S = _spake("reine", c["code"]); m = S.start(); k = S.finish(bytes.fromhex(r["m"])); n = self.c["nom"]; f.dis(m=m.hex(), cert=self.cert, nom=n, preuve=_preuve(k, "reine", self.cert, n)); r = f.ecoute()
        x, nom, D_ = r.get("cert"), str(r.get("nom")), str(r.get("droits"))
        if not bon_cert(x) or not hmac.compare_digest(str(r.get("preuve")), _preuve(k, "membre", x, nom, D_, self.cert)): return f.dis(non=1)
        with self.v:
            c["rates"] -= 1; i = empreinte(x); nom = texte(nom, 40) or "PC"; a = self.M.get(i, {}); noms = {m["nom"] for j, m in self.M.items() if j != i}; b = nom; z = 1
            while b in noms: z += 1; b = f"{nom} {z}"
            self.M[i] = {"nom": a.get("nom") or b, "groupe": a.get("groupe", ""), "cert": x, "droits": [d for d in D_.split(",") if d in DROITS], "vu": 0, "etat": a.get("etat", {}), "depuis": int(time.time())}; self.refait(); self.nouveaux.append(self.M[i]["nom"])
            for v in self.c.get("prochains", []): self.demande([i], **v)      # ce qui a été choisi pour tous vaut aussi pour lui
            self.note()
        f.dis(bienvenue=1)
    # un membre est là
    def recoit(self, s):
        try:
            s.settimeout(12); s = self.x.wrap_socket(s, server_side=True); i = hashlib.sha256(s.getpeercert(True)).hexdigest()[:32]; s.settimeout(150); f = Fil(s)
        except (OSError, ssl.SSLError, ValueError): return s.close()
        if i not in self.M: return f.ferme()
        try:
            r = f.ecoute()
            if "prendre" in r: return self.donne(i, f, r["prendre"])
            if "rendre" in r: return self.ramasse(i, f, r)
            v = self.la.get(i); self.la[i] = f; v and v.ferme(); self.suites(i, r.get("connus")); self.etat(i, r.get("etat")); f.dis(ruche=self.c["nom"], nom=self.M[i]["nom"]); self.pousse(i)
            while True:
                r = f.ecoute(); "etat" in r and self.etat(i, r["etat"]); "suite" in r and self.suites(i, {r["suite"].get("id"): r["suite"]} if isinstance(r["suite"], dict) else None)
                f.dis(ok=1) if "etat" in r else None
                if r.get("adieu"): self.oublie(i); return
        except (OSError, ConnectionError, ValueError, KeyError, TypeError, AttributeError): pass
        finally:
            f.ferme()
            if self.la.get(i) is f:
                with self.v: del self.la[i]; i in self.M and self.M[i].update(vu=int(time.time())); self.note()
    CLES = {"systeme": str, "allume": int, "personne": str, "disque": int, "libre": int, "maj": int, "batterie": int, "branche": bool, "occupe": str, "logiciels": list, "mac": list, "redemarrer": bool, "adresse": str}
    def etat(self, i, e):
        if not isinstance(e, dict): return
        r = {k: v for k, v in e.items() if k in self.CLES and type(v) is self.CLES[k]}; r = {k: texte(v, 80) if isinstance(v, str) else [texte(z, 90) for z in v[:400]] if isinstance(v, list) else v for k, v in r.items()}; r["mac"] = [m for m in r.get("mac", []) if re.fullmatch(r"([0-9a-f]{2}:){5}[0-9a-f]{2}", m)][:6]
        with self.v: self.M[i].update(etat=r, vu=int(time.time())); self.dirt = True
    def suites(self, i, S):
        if not isinstance(S, dict): return
        with self.v:
            for o in self.O:
                s = S.get(o["id"]); t = o["cibles"].get(i)
                if t and isinstance(s, dict) and s.get("etat") in FINIS | {"encours", "patiente"} and t["etat"] != s["etat"]: t.update(etat=s["etat"], detail=texte(s.get("detail"), 200), quand=int(time.time())); self.dirt = True
    def pousse(self, i):
        f = self.la.get(i)
        if not f: return
        with self.v: L = [(o, o["cibles"][i]) for o in self.O if i in o["cibles"] and o["cibles"][i]["etat"] == "attente"]; [t.update(etat="envoye", quand=int(time.time())) for _, t in L]
        for o, t in L:
            try: f.dis(ordre={k: v for k, v in o.items() if k != "cibles"})
            except OSError: t.update(etat="attente"); return f.ferme()
    def demande(self, ids, quoi, **p):
        """un ordre pour plusieurs PC ; rend son numéro"""
        o = {"id": secrets.token_hex(6), "quoi": quoi, **p}
        if quoi == "fichier":
            s = p.pop("source"); d = f"{self.d}/envois/{o['id']}"; os.makedirs(d, 0o700, True); shutil.copyfile(s, d + "/f"); o.pop("source"); o.update(nom=nom_sur(os.path.basename(s)), taille=os.path.getsize(d + "/f"), sha=somme(d + "/f"))
        if quoi != "allume" and ordre(o) is None: raise ValueError(quoi)
        n = int(time.time()); T = {}
        for i in ids:
            m = self.M.get(i)
            if not m: continue
            e = "refuse" if droit(quoi) not in m["droits"] else "attente" if i in self.la or quoi in PATIENTE else "absent"; T[i] = {"etat": e, "detail": "", "quand": n}
        if quoi == "allume": reveille([a for i in ids if i in self.M for a in self.M[i]["etat"].get("mac", [])]); [t.update(etat="envoye" if t["etat"] == "absent" else "fait" if t["etat"] != "refuse" else "refuse") for t in T.values()]
        o.update(quand=n, cibles=T)
        with self.v: self.O.append(o); self.note()
        quoi == "allume" or [threading.Thread(target=self.pousse, args=(i,), daemon=True).start() for i in T]; return o["id"]
    def donne(self, i, f, id_):
        """le contenu d'un fichier envoyé, seulement à ceux à qui il est destiné"""
        o = next((o for o in self.O if o["id"] == id_ and o["quoi"] == "fichier" and i in o["cibles"]), None); p = f"{self.d}/envois/{id_}/f"
        if not o or not os.path.exists(p): return f.dis(non=1)
        f.dis(taille=o["taille"]); f.s.settimeout(60)
        with open(p, "rb") as x:
            for b in iter(lambda: x.read(1 << 16), b""): f.s.sendall(b)
        f.ecoute()
    def ramasse(self, i, f, r):
        """un fichier rendu par un membre : rangé dans un dossier au nom du PC, jamais ouvert"""
        t = r.get("taille"); m = self.M[i]
        if not isinstance(t, int) or not 0 <= t <= FICHIER_MAX or shutil.disk_usage(self.d).free < t + (200 << 20): return f.dis(non=1)
        x = subprocess.run(["xdg-user-dir", "DOCUMENTS"], capture_output=True, text=True).stdout.strip() if not os.environ.get("DJET_RUCHE") else ""; d = os.path.join(x if x and x != H else self.d, "Ruche", nom_sur(m["nom"])); os.makedirs(d, exist_ok=True); n = nom_sur(r.get("rendre")); a, e = os.path.splitext(n); p = f"{d}/{n}"; z = 1
        while os.path.lexists(p): z += 1; p = f"{d}/{a} ({z}){e}"
        f.dis(va=1); g = f"{self.d}/.{secrets.token_hex(6)}"
        try:
            with open(g, "wb") as s: h = f.octets(t, s)
            if h != r.get("sha"): return f.dis(non=1)
            shutil.move(g, p); f.dis(bien=1)
        finally: os.path.exists(g) and os.remove(g)
        with self.v: self.c.setdefault("rendus", []).append({"quand": int(time.time()), "pc": m["nom"], "qui": texte(r.get("qui"), 40), "fichier": p}); self.c["rendus"] = self.c["rendus"][-300:]; self.note()
    def oublie(self, i):
        with self.v: self.M.pop(i, None); [o["cibles"].pop(i, None) for o in self.O]; self.refait(); self.note()
        f = self.la.get(i); f and f.ferme()
    def vieillit(self):
        """toutes les quelques secondes : ce qui a trop attendu, et les fichiers que plus personne n'attend"""
        n = time.time()
        with self.v:
            for o in self.O:
                for i, t in o["cibles"].items():
                    if t["etat"] == "attente" and n - o["quand"] > (RESTE if o["quoi"] in PATIENTE else 20): t.update(etat="absent"); self.dirt = True
                    if o["quoi"] == "allume" and t["etat"] == "envoye" and (i in self.la or n - o["quand"] > 240): t.update(etat="fait" if i in self.la else "absent"); self.dirt = True
                    if t["etat"] == "envoye" and o["quoi"] != "allume" and i not in self.la: t.update(etat="attente" if o["quoi"] in PATIENTE else "absent"); self.dirt = True
                    if t["etat"] == "encours" and i not in self.la and o["quoi"] in ("eteint", "redemarre"): t.update(etat="fait"); self.dirt = True
            V = {o["id"] for o in self.O if o["quoi"] == "fichier" and any(t["etat"] not in FINIS for t in o["cibles"].values())} | {p["id"] for p in self.c.get("prochains", []) if "id" in p}
            for x in os.listdir(self.d + "/envois") if os.path.isdir(self.d + "/envois") else []: x in V or shutil.rmtree(f"{self.d}/envois/{x}", True)
            if self.dirt: self.dirt = False; self.note()
    def ecoute(self, port, f):
        s = socket.create_server(("0.0.0.0", port), backlog=64)
        def tour():
            while not self.stop:
                try: c, _ = s.accept()
                except OSError: return
                c.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1); threading.Thread(target=self._un, args=(f, c), daemon=True).start()
        threading.Thread(target=tour, daemon=True).start(); return s
    def _un(self, f, c):
        try: f(c)
        except Exception as x: os.environ.get("DJET_BAVARD") and print("ruche :", type(x).__name__, x, file=sys.stderr)      # une mauvaise visite ne fait pas tomber la ruche
        finally:
            if f == self.accueille: c.close()
    def sert(self): self.S = [self.ecoute(PORT, self.recoit), self.ecoute(PORT + 1, self.accueille)]
    # la fenêtre parle au gardien par une prise locale, réservée à la même personne
    def commande(self, r):
        q = r.get("q")
        with self.v:
            if q == "vue": return {"nom": self.c["nom"], "membres": {i: {**{k: v for k, v in m.items() if k != "cert"}, "la": i in self.la} for i, m in self.M.items()}, "ordres": self.O[-80:], "code": self.code["code"] if self.code and time.time() < self.code["fin"] else None, "nouveaux": self.nouveaux, "prochains": self.c.get("prochains", []), "rendus": self.c.get("rendus", [])[-60:], "adresses": adresses()}
            if q == "code": return {"code": self.ouvre()}
            if q == "ferme": self.ferme(); return {}
            if q == "renomme" and r["id"] in self.M:
                m = self.M[r["id"]]; m.update(nom=texte(r.get("nom"), 40) or m["nom"], groupe=texte(r.get("groupe"), 30)); self.note(); return {}
            if q == "oublie": self.oublie(r["id"]); return {}
            if q == "prochains":
                L = self.c.setdefault("prochains", []); v = r["v"]; k = (v.get("quoi"), v.get("cible")); L[:] = [x for x in L if (x.get("quoi"), x.get("cible")) != k]; r.get("oui") and L.append(v); self.note(); return {}
        if q == "ordre": return {"id": self.demande(r["ids"], **r["o"])}
        return {"souci": "?"}
def prise_ouverte(chemin, repond, mode=0o600):
    """une prise locale : une question JSON, une réponse JSON ; « repond » reçoit aussi le fil et qui demande"""
    os.makedirs(os.path.dirname(chemin), 0o700, True); os.path.exists(chemin) and os.remove(chemin); s = socket.socket(socket.AF_UNIX); s.bind(chemin); os.chmod(chemin, mode); s.listen(16)
    def un(c):
        try: f = Fil(c); c.settimeout(600); uid = struct.unpack("3i", c.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[1]; r = repond(f.ecoute(), f, uid); r is None or f.dis(**r)
        except (OSError, ConnectionError): pass
        except Exception as x:
            try: f.dis(souci=str(x)[:200])
            except OSError: pass
        finally: c.close()
    def tour():
        while True:
            c, _ = s.accept(); threading.Thread(target=un, args=(c,), daemon=True).start()
    threading.Thread(target=tour, daemon=True).start(); return s
def demande(role, fichier=None, **k):
    """pose une question au gardien ; {} s'il ne répond pas"""
    try:
        s = socket.socket(socket.AF_UNIX); s.settimeout(600 if fichier else 8); s.connect(prise(role)); f = Fil(s); f.dis(**k)
        if fichier: w = s.makefile("wb"); shutil.copyfileobj(fichier, w); w.flush()
        r = f.ecoute(); s.close(); return r
    except (OSError, ConnectionError): return {}
# --- un PC membre
PARTAGE = "partage"      # le compte remis à neuf à chaque fermeture
def sh(*c, t=60, **k):
    try: return subprocess.run(c, capture_output=True, text=True, timeout=t, **k)
    except (OSError, subprocess.SubprocessError) as x: return subprocess.CompletedProcess(c, 127, "", str(x))
def wayland(u):
    """l'environnement de la session Wayland de cette personne, lu chez son bureau"""
    p = sh("pgrep", "-n", "-u", str(u), "-x", "xfce4-session").stdout.strip()
    try: E = dict(x.split("=", 1) for x in open(f"/proc/{p}/environ", errors="replace").read().split("\0") if "=" in x)
    except OSError: return {}
    return {k: E[k] for k in ("DISPLAY", "WAYLAND_DISPLAY", "XDG_SESSION_TYPE", "GDK_BACKEND", "QT_QPA_PLATFORM") if k in E} if "WAYLAND_DISPLAY" in E else {}
def session():
    """(personne, numéro, écran) de la session ouverte devant ce PC, ou None"""
    if os.environ.get("DJET_SESSION"): n, u, d = os.environ["DJET_SESSION"].split("/"); return n, int(u), d
    for l in sh("loginctl", "list-sessions", "--no-legend").stdout.splitlines():
        p = dict(x.split("=", 1) for x in sh("loginctl", "show-session", l.split()[0], "-p", "Active", "-p", "Class", "-p", "Name", "-p", "User", "-p", "Display", "-p", "Remote").stdout.splitlines() if "=" in x)
        if p.get("Active") == "yes" and p.get("Class") == "user" and p.get("Remote") != "yes":
            if p.get("Display"): return p["Name"], int(p["User"]), p["Display"]
            if wayland(p["User"]): return p["Name"], int(p["User"]), "wayland"
    return None
class Membre:
    """tourne en administrateur, seulement sur un PC entré dans une ruche"""
    def __init__(self, d=None):
        self.d = d or MEM; self.c = lire(self.d + "/membre.json", {}); self.F = lire(self.d + "/faits.json", {}); self.f = None; self.v = threading.RLock(); self.lents = []; self.reveil = threading.Event(); self.attention = None; self.occupe = ""; self.stop = False; self.inv = {}
        for t in self.F.values(): t["etat"] == "encours" and t.update(etat="coupe")      # le PC s'est éteint au milieu : le poste principal le redemandera
    def note(self): n = time.time(); self.F = dict(sorted(self.F.items(), key=lambda x: x[1]["quand"])[-300:]); ecrire(self.d + "/faits.json", self.F); return n
    def dans_session(self, *c, entree=None, attend=False, s=None):
        """lance un programme dans la session ouverte, avec les droits de la personne et rien de plus"""
        s = s or session()
        if not s: return None
        n, u, d = s; import pwd; h = pwd.getpwnam(n).pw_dir; L = next((l[5:].strip().strip('"') for l in open("/etc/default/locale") if l.startswith("LANG=")), "C.UTF-8") if os.path.exists("/etc/default/locale") else "C.UTF-8"
        E = ["env", "-i", f"HOME={h}", f"USER={n}", f"LOGNAME={n}", f"LANG={os.environ.get('LANG') or L}", "PATH=/usr/local/bin:/usr/bin:/bin:/usr/games", f"DISPLAY={d}", f"XAUTHORITY={h}/.Xauthority", f"XDG_RUNTIME_DIR=/run/user/{u}", f"DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/{u}/bus", "XDG_CURRENT_DESKTOP=XFCE"]
        if d == "wayland": E = [x for x in E if not x.startswith(("DISPLAY=", "XAUTHORITY="))]; E[E.index("PATH=/usr/local/bin:/usr/bin:/bin:/usr/games")] = "PATH=/usr/share/djetos/envol:/usr/local/bin:/usr/bin:/bin:/usr/games"; E += [f"{k}={v}" for k, v in wayland(u).items()]
        p = subprocess.Popen(["runuser", "-u", n, "--", *E, *c], stdin=subprocess.PIPE if entree else subprocess.DEVNULL, stdout=subprocess.PIPE if attend else subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, cwd="/")
        if entree:
            try: shutil.copyfileobj(entree, p.stdin); p.stdin.close(); p.stdin = None
            except BrokenPipeError: pass
        if attend: p.sortie = p.communicate()[0].decode("utf-8", "replace").strip()
        else: threading.Thread(target=p.wait, daemon=True).start()
        return p
    # l'état envoyé au poste principal : rien sur ce que fait la personne
    def etat(self):
        s = session(); d = shutil.disk_usage("/"); r = {"systeme": (lambda x: x[0] if x else "?")(open("/usr/share/djetos/version").read().split()) if os.path.exists("/usr/share/djetos/version") else "?", "allume": int(time.time() - float(open("/proc/uptime").read().split()[0])), "personne": s[0] if s else "", "disque": round(d.total / 1e9), "libre": round(d.free / 1e9), "occupe": self.occupe, "redemarrer": os.path.exists("/run/reboot-required"), "mac": self.macs()}
        if time.time() - self.inv.get("quand", 0) > 1800: self.inventaire()
        r.update(maj=self.inv.get("maj", 0), logiciels=self.inv.get("logiciels", [])); from djet_rouages import batterie; p, b = batterie()
        if p is not None: r.update(batterie=p, branche=bool(b))
        return r
    def macs(self):
        r = []
        for i in sorted(os.listdir("/sys/class/net")) if os.path.isdir("/sys/class/net") else []:
            try: a = open(f"/sys/class/net/{i}/address").read().strip(); os.path.exists(f"/sys/class/net/{i}/device") and not os.path.exists(f"/sys/class/net/{i}/wireless") and r.append(a)
            except OSError: continue
        return r
    def inventaire(self):
        C = catalogue(); D = {"apt:" + l.split(" ")[0].split(":")[0] for l in sh("dpkg-query", "-W", "-f", "${Package} ${db:Status-Status}\n").stdout.splitlines() if l.endswith(" installed")} | {"flatpak:" + l.strip() for l in sh("flatpak", "list", "--system", "--app", "--columns=application").stdout.splitlines()}
        n = sum(l.startswith("Inst ") for l in sh("apt-get", "-s", "-o", "Debug::NoLocking=1", "dist-upgrade", t=120).stdout.splitlines()); self.inv = {"quand": time.time(), "logiciels": sorted(C & D), "maj": n}
    # la conversation
    def suite(self, id_, etat, detail="", quoi=None):
        with self.v:
            t = self.F.setdefault(id_, {"quoi": quoi}); t.update(etat=etat, detail=detail, quand=int(time.time())); self.note(); f = self.f
        try: f and f.dis(suite={"id": id_, "etat": etat, "detail": detail})
        except OSError: pass
    def lie(self):
        """appelle le poste principal : à sa dernière adresse, sinon là où il s'annonce"""
        i = empreinte(self.c["cert"]); x = tls("membre", self.d, [self.c["cert"]]); A = [self.c["adresse"]]
        for tour in (0, 1):
            for a in A:
                try:
                    s = socket.create_connection((a, PORT), 6); s.settimeout(12); s = x.wrap_socket(s)
                    if hashlib.sha256(s.getpeercert(True)).hexdigest()[:32] != i: s.close(); continue
                    if a != self.c["adresse"]: self.c["adresse"] = a; ecrire(self.d + "/membre.json", self.c)
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1); return s
                except (OSError, ssl.SSLError): continue
            if tour == 0: A = [a[1] for a in cherche(4, i) if a[2] == i and a[1] != self.c["adresse"]]
        return None
    def vis(self):
        threading.Thread(target=self.lentement, daemon=True).start(); att = 3
        while not self.stop:
            s = self.lie()
            if not s:
                if self.attention and time.time() - self.attention["vu"] > 90: self.libere()      # le poste principal a disparu : on rend le PC
                self.reveil.wait(att); self.reveil.clear(); att = min(att * 1.6, 45); continue
            att = 3; f = Fil(s); s.settimeout(120)
            try:
                f.dis(etat=self.etat(), connus={k: {"etat": t["etat"], "detail": t.get("detail", "")} for k, t in self.F.items()}); self.f = f; threading.Thread(target=self.bat, args=(f,), daemon=True).start()
                while True:
                    r = f.ecoute()
                    if self.attention: self.attention["vu"] = time.time()
                    if "nom" in r and "ruche" in r: self.c.update(ruche=texte(r["ruche"], 60), nom=texte(r["nom"], 40)); ecrire(self.d + "/membre.json", self.c)
                    if "ordre" in r: self.recoit(r["ordre"])
            except (OSError, ConnectionError, ValueError) as x: os.environ.get("DJET_BAVARD") and print("membre :", type(x).__name__, x, file=sys.stderr)
            finally: self.f = None; f.ferme()
            self.stop or time.sleep(2)
    def bat(self, f):
        v = None
        while self.f is f and not self.stop:
            time.sleep(5); e = self.etat(); n = time.time(); k = (e["personne"], e["occupe"], e["redemarrer"], tuple(e["logiciels"]), e["maj"])
            if v is None or n - v[0] > 45 or k != v[1]:
                try: f.dis(etat=e)
                except OSError: return
                v = (n, k)
    def recoit(self, o):
        b = ordre(o)
        if not b:
            if isinstance(o, dict) and isinstance(o.get("id"), str): self.suite(o["id"][:12], "refuse", "", None)
            return
        q = b["quoi"]; t = self.F.get(b["id"])
        if t and t["etat"] != "coupe": return self.suite(b["id"], t["etat"], t.get("detail", ""), q)      # déjà fait : on ne recommence pas
        if droit(q) not in self.c["droits"]: return self.suite(b["id"], "refuse", "", q)
        self.F[b["id"]] = {"quoi": q, "etat": "encours", "quand": int(time.time()), "dit": b.get("texte") or b.get("adresse") or b.get("nom") or b.get("cible") or ""}
        if q in ("maj", "installe", "enleve", "compte", "sanscompte"): self.suite(b["id"], "patiente", "", q); self.lents.append(b)
        else: threading.Thread(target=self.fais, args=(b,), daemon=True).start()
    def lentement(self):
        """les travaux longs, un par un"""
        while not self.stop:
            if self.lents: self.fais(self.lents.pop(0)); self.inv = {}
            time.sleep(1)
    def fais(self, b):
        i, q = b["id"], b["quoi"]
        try: e, d = getattr(self, "f_" + q)(b)
        except Exception as x: e, d = "rate", type(x).__name__
        finally: self.occupe = ""
        self.suite(i, e, d, q)
    def f_message(self, b):
        p = self.dans_session("djet-ruche", "--dit", self.c["ruche"], b["texte"])
        if not p: return "absent", "personne"
        def lu(): p.wait() == 0 and self.suite(b["id"], "lu", "", "message")
        threading.Thread(target=lambda: (time.sleep(1), lu()), daemon=True).start(); return "fait", ""
    def f_site(self, b): return ("fait", "") if self.dans_session("xdg-open", b["adresse"]) else ("absent", "personne")
    def f_attention(self, b):
        self.libere(); p = self.dans_session("djet-ruche", "--regarde", self.c["ruche"], b["texte"])
        if not p: return "absent", "personne"
        self.attention = {"p": p, "vu": time.time()}; return "fait", ""
    def f_libere(self, b): self.libere(); return "fait", ""
    def libere(self):
        a, self.attention = self.attention, None
        if a and a["p"].poll() is None: s = session(); s and sh("pkill", "-u", s[0], "-f", "^/usr/bin/python3 .*djet-ruche --regarde")
    def f_verrouille(self, b): return ("fait", "") if self.dans_session("xflock4") else ("absent", "personne")
    def f_eteint(self, b, quoi="poweroff"):
        p = self.dans_session("djet-ruche", "--compte", quoi, self.c["ruche"], attend=True)
        if p and p.returncode == 1: return "annule", "personne"
        self.suite(b["id"], "fait", "", b["quoi"]); time.sleep(1); r = sh("systemctl", quoi) if not os.environ.get("DJET_SESSION") else open(self.d + "/" + quoi, "w").close(); return ("fait", "") if not r or not r.returncode else ("rate", "")
    def f_redemarre(self, b): return self.f_eteint(b, "reboot")
    def f_fichier(self, b):
        """va le chercher auprès du poste principal, vérifie, puis le dépose avec les droits de la personne"""
        if shutil.disk_usage(self.d).free < b["taille"] + (300 << 20): return "rate", "place"
        g = f"{self.d}/.{b['id']}"
        try:
            s = self.lie()
            if not s: self.F.pop(b["id"], None); return "rate", "reseau"
            f = Fil(s); s.settimeout(60); f.dis(prendre=b["id"]); r = f.ecoute()
            if r.get("taille") != b["taille"]: return "rate", "reseau"
            with open(g, "wb") as x: h = f.octets(b["taille"], x)
            f.dis(ok=1); f.ferme()
            if h != b["sha"]: return "rate", "reseau"
            while not (s := session()):      # personne devant le PC : le fichier attend
                if self.F.get(b["id"], {}).get("etat") != "patiente": self.suite(b["id"], "patiente", "personne", "fichier")
                time.sleep(5)
                if self.stop: return "coupe", ""
            with open(g, "rb") as x: p = self.dans_session("djet-ruche", "--depose", b["nom"], self.c["ruche"], entree=x, attend=True, s=s)
            return ("fait", s[0]) if p and p.returncode == 0 else ("rate", "depot")
        finally: os.path.exists(g) and os.remove(g)
    def _long(self, quoi, *c):
        self.occupe = quoi; r = sh(*c, t=3 * 3600, env={"PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C.UTF-8", "DEBIAN_FRONTEND": "noninteractive", "HOME": "/root"}); return ("fait", "") if r.returncode == 0 else ("rate", (r.stderr or r.stdout).strip().splitlines()[-1][:180] if (r.stderr or r.stdout).strip() else "")
    def f_maj(self, b): self.suite(b["id"], "encours", "", "maj"); return self._long("maj", "/usr/local/bin/djet-admin", "maj")
    def f_installe(self, b, sens="installer"):
        self.suite(b["id"], "encours", "", b["quoi"]); k, v = b["cible"].split(":", 1)
        if k == "apt": return self._long(b["cible"], "/usr/local/bin/djet-boutique", "--cible", b["cible"], sens)
        if sens == "installer": self._long(b["cible"], "flatpak", "remote-add", "--system", "--if-not-exists", "flathub", "https://dl.flathub.org/repo/flathub.flatpakrepo"); return self._long(b["cible"], "flatpak", "install", "--system", "-y", "--noninteractive", "--or-update", "flathub", v)
        return self._long(b["cible"], "flatpak", "uninstall", "--system", "-y", "--noninteractive", v)
    def f_enleve(self, b): return self.f_installe(b, "enlever")
    def f_compte(self, b): return self._long("compte", "/usr/local/bin/djet-ruche", "--partage", "oui", b["nom"], "oui" if b["filtre"] else "non")
    def f_sanscompte(self, b): return self._long("compte", "/usr/local/bin/djet-ruche", "--partage", "non")
    # ce que la fenêtre de ce PC peut demander : voir, et rendre un fichier. Rien d'autre
    def commande(self, r, f, uid):
        q = r.get("q")
        if q == "vue": return {"ruche": self.c["ruche"], "nom": self.c["nom"], "droits": self.c["droits"], "depuis": self.c["depuis"], "la": self.f is not None, "faits": [{**t, "id": k} for k, t in sorted(self.F.items(), key=lambda x: -x[1]["quand"])[:60]]}
        if q == "rendre":
            t = r.get("taille"); import pwd; qui = pwd.getpwuid(uid).pw_name
            if not isinstance(t, int) or not 0 <= t <= FICHIER_MAX: return {"souci": "gros"}
            if shutil.disk_usage(self.d).free < t + (300 << 20): return {"souci": "place"}
            g = f"{self.d}/.r{secrets.token_hex(6)}"
            try:
                with open(g, "wb") as x: h = f.octets(t, x)
                s = self.lie()
                if not s: return {"souci": "reseau"}
                y = Fil(s); s.settimeout(60); y.dis(rendre=nom_sur(r.get("nom")), taille=t, sha=h, qui=qui)
                if not y.ecoute().get("va"): return {"souci": "place"}
                with open(g, "rb") as x: shutil.copyfileobj(x, (w := s.makefile("wb"))); w.flush()
                b = y.ecoute().get("bien"); y.ferme(); return {"bien": 1} if b else {"souci": "reseau"}
            finally: os.path.exists(g) and os.remove(g)
        return {"souci": "?"}
