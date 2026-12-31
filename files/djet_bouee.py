"""La bouée, le moteur : relie deux PC par un code à usage unique, chiffré de bout en bout.
djet_bouee.py aide|aidant NOM CODE [FD]   ordres et nouvelles en JSON, une ligne chacun (entrée et sortie standard)

Le code sert à la fois d'adresse de rencontre et de mot de passe (magic-wormhole, SPAKE2) : le relais ne voit ni l'écran ni le clavier,
et une seule tentative est possible par code. L'écran passe par x11vnc sans ouvrir de port. Le Filtre, sur le PC aidé, jette souris et clavier tant que l'accord n'est pas donné."""
import json, os, re, secrets, socket, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from djet_vol import VOL
APPLI = "djetos.github.io/bouee-1"
CONF = "/etc/djetos/bouee.json"   # pour une association ou une école qui a son propre relais
def relais():
    c = {"rencontre": "ws://relay.magic-wormhole.io:4000/v1", "passage": "tcp:magic-wormhole-transit.debian.net:4001"}
    try: c.update({k: v for k, v in json.load(open(CONF)).items() if k in c})
    except (OSError, ValueError): pass
    return os.environ.get("DJET_BOUEE_RENCONTRE", c["rencontre"]), os.environ.get("DJET_BOUEE_PASSAGE", c["passage"])
def nouveau(): return f"{secrets.randbelow(9000) + 1000}{secrets.randbelow(10 ** 6):06}"
def joli(c): return " ".join(re.findall("..", c))          # 48 29 13 07 75, comme un numéro de téléphone
def lire_code(t): c = re.sub(r"\D", "", t.translate({ord(a): str(i) for s in ("٠١٢٣٤٥٦٧٨٩", "۰۱۲۳۴۵۶۷۸۹") for i, a in enumerate(s)})); return c if len(c) == 10 and c[0] != "0" else None
def propre(t, n): return "".join(x for x in str(t) if x.isprintable()).strip()[:n]
MARQUE = {"json": b"\0", "ecran": b"\1"}
def commande(display):
    return ["x11vnc", "-inetd", "-display", display, "-noremote", "-noxrecord", "-noclipboard", "-nosetclipboard", "-noprimary", "-nosetprimary", "-nobell", "-nodpms", "-q", "-norc", "-cursor", "arrow", "-defer", "30", "-wait", "30", "-o", "/dev/null"]
class Triche(Exception): pass
# --- sous Wayland : wayvnc, par un fichier de liaison que personne d'autre ne peut ouvrir
CONNUS = {16: "zrle", 0: "brut", -223: "taille"}          # les seules façons d'envoyer l'image que Retour sait lire
def encodages(m):
    """ne demande au serveur que celles-là, pour pouvoir retirer le presse-papiers de ce qu'il renvoie"""
    n = struct.unpack(">H", m[2:4])[0]; L = [e for e in struct.unpack(f">{n}i", m[4:4 + 4 * n]) if e in CONNUS]; L = L or [0]; return b"\2\0" + struct.pack(f">H{len(L)}i", len(L), *L)
class Retour:
    """lit ce que le serveur envoie et en retire le presse-papiers. Un message inconnu coupe tout"""
    def __init__(self): self.b, self.etape, self.octets, self.rects = b"", 0, 4, 0
    def passe(self, d):
        self.b += d; r = b""
        while True:
            n, garde = self.suivant()
            if n is None or len(self.b) < n: return r
            m, self.b = self.b[:n], self.b[n:]
            if garde: r += m
            self.lu(m)
    def suivant(self):
        b = self.b; u = lambda i: struct.unpack(">I", b[i:i + 4])[0]
        if not b: return None, True
        if self.etape == 0: return 12, True
        if self.etape == 1: return 1 + b[0], True
        if self.etape == 2: return 4, True
        if self.etape == 3: return (24 + u(20) if len(b) >= 24 else None), True
        if self.rects:
            if len(b) < 12: return None, True
            l, h, e = struct.unpack(">HHi", b[4:12])
            if e == 16: return (16 + u(12) if len(b) >= 16 else None), True
            if e == 0: return 12 + l * h * self.octets, True
            if e == -223: return 12, True
            raise Triche
        if b[0] == 0: return 4, True
        if b[0] == 2: return 1, True
        if b[0] == 3: return (8 + u(4) if len(b) >= 8 else None), False
        raise Triche
    def lu(self, m):
        if self.etape < 4:
            if self.etape == 3: self.octets = m[4] // 8
            self.etape += 1
        elif self.rects: self.rects -= 1
        elif m[0] == 0: self.rects = struct.unpack(">H", m[2:4])[0]
def partage_wayland():
    """(le programme, une prise reliée à lui)"""
    import tempfile, time; d = tempfile.mkdtemp(prefix="djet-bouee-", dir=os.environ.get("XDG_RUNTIME_DIR")); f = d + "/ecran"; open(d + "/vide", "w").close()
    p = subprocess.Popen(["wayvnc", "-C", d + "/vide", "-u", "-r", "-R", "-f", "20", "-S", d + "/ordres", f], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(100):
        s = socket.socket(socket.AF_UNIX)
        try: s.connect(f); break
        except OSError: s.close(); time.sleep(.05)
    else: p.kill(); raise OSError("wayvnc ne répond pas")
    import shutil; shutil.rmtree(d, True); return p, s
class Filtre:
    """lit ce que l'aidant envoie (protocole RFB 3.8) et ne laisse passer la souris et le clavier que si « main » est vrai"""
    def __init__(self, vol=False): self.vol = vol; self.b, self.etape, self.main, self.bas, self.ou = b"", 0, False, set(), (0, 0)
    def passe(self, d):
        self.b += d; r = b""
        while self.b:
            if self.etape < 3: n = (12, 1, 1)[self.etape]      # version, sécurité « aucune » (le tunnel est déjà chiffré), partage
            else:
                t = self.b[0]
                if t == 2: n = 4 + 4 * struct.unpack(">H", self.b[2:4])[0] if len(self.b) >= 4 else 4
                elif t == 6:
                    if len(self.b) < 8: return r
                    n = 8 + struct.unpack(">I", self.b[4:8])[0]
                    if n > 1 << 20: raise Triche
                else:
                    n = {0: 20, 3: 10, 4: 8, 5: 6}.get(t)
                    if not n: raise Triche     # message inconnu : on coupe plutôt que de deviner
            if len(self.b) < n: return r
            m, self.b = self.b[:n], self.b[n:]
            if self.etape < 3:
                if self.etape == 0 and m != b"RFB 003.008\n" or self.etape == 1 and m != b"\1": raise Triche
                self.etape += 1; r += m
            elif t == 2 and self.vol: r += encodages(m)
            elif t in (0, 2, 3): t == 0 and self.vol and self.format and self.format(m[8] // 8); r += m
            elif t == 4 and self.main: k = m[4:]; (self.bas.add if m[1] else self.bas.discard)(k); r += m
            elif t == 5 and self.main: self.ou = m[2:]; r += m
            # t == 6 : le presse-papiers ne traverse jamais
        return r
    format = None
    def donne(self, oui):
        """rend ce qu'il faut envoyer pour relâcher les touches et les boutons restés enfoncés"""
        self.main, avant = oui, self.main
        if oui or not avant or self.etape < 3: return b""
        r = b"".join(b"\4\0\0\0" + k for k in self.bas) + (b"\5\0" + self.ou if len(self.ou) == 4 else b""); self.bas = set(); return r
def moteur(role, nom, code, fd):
    from twisted.internet import reactor, protocol, defer, stdio, task
    from twisted.protocols import basic
    from wormhole import wormhole, transit, errors
    R, T = relais(); ici = {"fini": False, "canal": None, "vnc": None, "local": None, "vu": reactor.seconds(), "enfant": None, "accord": defer.Deferred(), "filtre": Filtre(VOL), "retour": Retour() if VOL and role == "aide" else None}
    if ici["retour"]: ici["filtre"].format = lambda n: setattr(ici["retour"], "octets", n)
    def dit(**k): sys.stdout.write(json.dumps(k, ensure_ascii=False) + "\n"); sys.stdout.flush()
    w = wormhole.create(APPLI, R, reactor)
    def fin(raison, **k):
        if ici["fini"]: return
        ici["fini"] = True; dit(fin=raison, **k)
        if ici["canal"]:
            try: envoie(fin=raison)
            except Exception: pass
        if ici["enfant"]:
            try: ici["enfant"].terminate()
            except OSError: pass
        w.close().addErrback(lambda _: None)
        reactor.callLater(.4, lambda: reactor.running and reactor.stop())
    def envoie(**k): ici["canal"].send_record(MARQUE["json"] + json.dumps(k).encode())
    class Ordres(basic.LineReceiver):
        delimiter = b"\n"
        def lineReceived(self, l):
            try: o = json.loads(l)
            except ValueError: return
            if "accepte" in o and not ici["accord"].called: ici["accord"].callback(bool(o["accepte"]))
            elif "fin" in o: fin("ici")
            elif not ici["canal"]: return
            elif "message" in o: envoie(message=propre(o["message"], 500))
            elif "controle" in o and role == "aide":   # seul celui qui est aidé donne ou reprend la souris
                z = ici["filtre"].donne(bool(o["controle"])); z and ici["local"] and ici["local"].transport.write(z)
                envoie(controle=bool(o["controle"])); dit(controle=bool(o["controle"]))
            elif "demande" in o and role == "aidant": envoie(demande=True)
        def connectionLost(self, r=None): fin("ici")     # la fenêtre a disparu : tout s'arrête
    stdio.StandardIO(Ordres())
    class Pont(protocol.Protocol):
        def connectionMade(self): ici["local"] = self; ici["canal"].registerProducer(self.transport, True)
        def dataReceived(self, d):
            if ici["retour"]:
                try: d = ici["retour"].passe(d)
                except Triche: return fin("perdue", detail="message inattendu du serveur")
            for i in range(0, len(d), 60000): ici["canal"].send_record(MARQUE["ecran"] + d[i:i + 60000])
        def connectionLost(self, r=None): ici["local"] = None; reactor.callLater(.4, fin, "ici" if role == "aidant" else "perdue")   # si c'est l'autre côté qui est parti, la boucle le dit avant
    def recu(b):
        ici["vu"] = reactor.seconds()
        if b[:1] == MARQUE["ecran"]:
            try: d = ici["filtre"].passe(b[1:]) if role == "aide" else b[1:]
            except Triche: return fin("perdue", detail="message inattendu")
            d and ici["local"] and ici["local"].transport.write(d)
        elif b[:1] == MARQUE["json"]:
            try: o = json.loads(b[1:])
            except ValueError: return
            if not isinstance(o, dict): return
            if "message" in o: dit(message=propre(o["message"], 500))
            if "controle" in o and role == "aidant": dit(controle=bool(o["controle"]))
            if "demande" in o and role == "aide": dit(demande_controle=True)
            if "fin" in o: fin("autre")
    @defer.inlineCallbacks
    def boucle():
        try:
            while not ici["fini"]: recu((yield ici["canal"].receive_record()))
        except Exception: fin("perdue")
    def pouls():
        if not ici["canal"] or ici["fini"]: return
        if reactor.seconds() - ici["vu"] > 40: return fin("perdue")
        try: envoie(pouls=1)
        except Exception: fin("perdue")
    @defer.inlineCallbacks
    def relie():
        try:
            w.set_code(code[:4] + "-" + code[4:]); yield w.get_welcome(); dit(etat="attente")
            attente = reactor.callLater(900, lambda: fin("expire")); yield w.get_verifier(); attente.cancel()
            t = (transit.TransitSender if role == "aide" else transit.TransitReceiver)(T, reactor=reactor); H = yield t.get_connection_hints()
            moi = {"nom": propre(nom, 40), "role": role}; w.send_message(json.dumps(moi if role == "aide" else moi | {"H": H}).encode()); a = json.loads((yield w.get_message()))
            if a.get("role") == role: return fin("role")
            t.add_connection_hints(a.get("H", [])); t.set_transit_key(w.derive_key(APPLI + "/passage", t.TRANSIT_KEY_LENGTH)); qui = propre(a.get("nom") or "?", 40)
            if role == "aide":
                dit(demande=qui); reactor.callLater(300, lambda: ici["accord"].called or ici["accord"].callback(False)); ok = yield ici["accord"]; w.send_message(json.dumps({"ok": ok, "H": H if ok else []}).encode())
                if not ok: return fin("refus")
            else:
                dit(etat="accord", nom=qui)
                b = json.loads((yield w.get_message()))
                if not b.get("ok"): return fin("refus")
                t.add_connection_hints(b.get("H", []))
            c = ici["canal"] = yield t.connect(); ici["vu"] = reactor.seconds()
            if role == "aide":
                if VOL: ici["enfant"], x = partage_wayland()
                else: x, y = socket.socketpair(); ici["enfant"] = subprocess.Popen(commande(os.environ["DISPLAY"]), stdin=y, stdout=y, stderr=subprocess.DEVNULL); y.close()
            else: x = socket.socket(fileno=fd)
            x.setblocking(False); F = protocol.Factory(); F.protocol = Pont; F.noisy = False; reactor.adoptStreamConnection(x.fileno(), socket.AF_UNIX, F); x.close()
            dit(connecte=qui, direct="relay" not in c.describe()); task.LoopingCall(pouls).start(10); boucle()
        except errors.WrongPasswordError: fin("code")
        except errors.ServerConnectionError: fin("reseau")
        except (errors.WormholeError, transit.TransitError) as e: ici["fini"] or fin("code" if "Crowded" in type(e).__name__ else "reseau", detail=repr(e)[:200])
        except Exception as e: ici["fini"] or fin("reseau", detail=repr(e)[:200])
    reactor.callWhenRunning(relie); reactor.run()
if __name__ == "__main__":
    a = sys.argv[1:]; moteur(a[0], a[1], a[2], int(a[3]) if len(a) > 3 else None)
