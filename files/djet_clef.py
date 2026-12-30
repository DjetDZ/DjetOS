"""La clef : les mots de passe et les codes à usage unique, dans un seul fichier chiffré (KeePass, KDBX 4) que d'autres logiciels savent relire."""
import base64, binascii, csv, datetime as D, hashlib, hmac, io, json, os, re, secrets, struct, tempfile, time, unicodedata, urllib.parse as U, uuid as UU
H = os.path.expanduser("~"); DEFAUT = H + "/.local/share/djetos/clef.kdbx"; CONF = H + "/.config/djetos/clef.json"
class Erreur(Exception): pass
class Mauvais(Erreur): pass          # le mot de passe n'ouvre pas ce fichier
def reglages(**k):
    r = {"chemin": DEFAUT, "minutes": 10, "secondes": 20}
    try: r.update({a: b for a, b in json.load(open(CONF)).items() if a in r and type(b) is type(r[a])})
    except (OSError, ValueError, AttributeError): pass
    if k: r.update(k); os.makedirs(os.path.dirname(CONF), exist_ok=True); open(CONF + ".tmp", "w").write(json.dumps(r)); os.replace(CONF + ".tmp", CONF)
    return r
def plat(t): return "".join(c for c in unicodedata.normalize("NFD", (t or "").lower()) if not unicodedata.combining(c))
# --- adresses
DEUX = set("co com org net gov gouv ac edu ne or go gob nom asso sch ltd plc me".split())
PARTAGES = set("github.io gitlab.io blogspot.com web.app firebaseapp.com herokuapp.com netlify.app vercel.app pages.dev workers.dev wixsite.com weebly.com wordpress.com myshopify.com free.fr duckdns.org azurewebsites.net cloudfront.net amazonaws.com".split())
def hote(u):
    u = (u or "").strip()
    if not u or " " in u: return ""
    try: h = (U.urlsplit(u if "://" in u else "https://" + u).hostname or "").rstrip(".").lower(); return h.encode("idna").decode() if h else ""
    except (ValueError, UnicodeError): return ""
_PSL = []
def _psl():
    """la liste publique des suffixes, celle des navigateurs, si la bibliothèque est là"""
    if not _PSL:
        import ctypes
        try: l = ctypes.CDLL("libpsl.so.5"); l.psl_builtin.restype = ctypes.c_void_p; l.psl_registrable_domain.restype = ctypes.c_char_p; l.psl_registrable_domain.argtypes = [ctypes.c_void_p, ctypes.c_char_p]; _PSL.extend((l, l.psl_builtin()))
        except (OSError, AttributeError): _PSL.extend((None, None))
    return bool(_PSL[1])
def domaine(h):
    """le nom que quelqu'un a acheté : « fr-fr.facebook.com » → « facebook.com »"""
    p = h.split(".")
    if len(p) > 1 and not h.replace(".", "").isdigit() and _psl():
        r = _PSL[0].psl_registrable_domain(_PSL[1], h.encode()); return r.decode() if r else h
    if len(p) < 3 or h.replace(".", "").isdigit() or ":" in h: return h
    n = 3 if (p[-2] in DEUX and len(p[-1]) == 2) or ".".join(p[-2:]) in PARTAGES else 2
    return ".".join(p[-n:])
def meme_site(a, b): a, b = hote(a), hote(b); return bool(a and b) and domaine(a) == domaine(b)
def nom_site(u): d = domaine(hote(u)); return d.split(".")[0] if d else ""
def titre_colle(fiche, titre):
    """la fenêtre ressemble-t-elle à cette fiche ? 0 : non"""
    T = set(re.findall(r"\w+", plat(titre))); colle = "".join(re.findall(r"\w+", plat(titre))); n = 0
    for x in (fiche["titre"], nom_site(fiche["url"])):
        M = [m for m in re.findall(r"\w+", plat(x)) if len(m) > 1]
        if M and all(m in T for m in M): n = max(n, 2 + len(M))
        elif len("".join(M)) > 4 and "".join(M) in colle: n = max(n, 2)
    return n
# --- codes à usage unique
def base32(s): s = re.sub(r"[\s=-]", "", s or "").upper(); return base64.b32decode(s + "=" * (-len(s) % 8))
def lit_otp(t):
    """une adresse otpauth://, ou la clé écrite à la main → de quoi calculer le code"""
    t = (t or "").strip()
    if t.lower().startswith("otpauth://"):
        u = U.urlsplit(t); q = {k.lower(): v[0] for k, v in U.parse_qs(u.query).items()}
        if u.netloc.lower() != "totp": raise Erreur("Ce genre de code (à compteur) n'est pas pris en charge.")
        nom = U.unquote(u.path.lstrip("/")); emet, _, qui = nom.rpartition(":"); r = {"cle": q.get("secret", ""), "algo": q.get("algorithm", "SHA1").upper().replace("-", ""), "chiffres": q.get("digits", "6"), "duree": q.get("period", "30"), "steam": q.get("encoder", "").lower() == "steam", "emetteur": q.get("issuer") or emet.strip(), "compte": qui.strip()}
    else: r = {"cle": t, "algo": "SHA1", "chiffres": "6", "duree": "30", "steam": False, "emetteur": "", "compte": ""}
    try: r["chiffres"], r["duree"] = int(r["chiffres"]), int(r["duree"]); bon = len(base32(r["cle"])) >= 5 and 4 <= r["chiffres"] <= 10 and 5 <= r["duree"] <= 3600 and r["algo"] in ("SHA1", "SHA256", "SHA512")
    except (binascii.Error, ValueError): bon = False
    if not bon: raise Erreur("Cette clé de code n'est pas lisible.")
    r["cle"] = re.sub(r"[\s=-]", "", r["cle"]).upper(); return r
def ecrit_otp(r):
    q = {"secret": r["cle"], "issuer": r["emetteur"], "period": r["duree"], "digits": r["chiffres"]}
    if r["algo"] != "SHA1": q["algorithm"] = r["algo"]
    if r["steam"]: q["encoder"] = "steam"
    n = U.quote(r["emetteur"]) + (":" if r["emetteur"] else "") + U.quote(r["compte"]); return f"otpauth://totp/{n or 'code'}?" + U.urlencode({k: v for k, v in q.items() if v != ""}, quote_via=U.quote)
def code(r, t=None):
    """(code du moment, secondes restantes) — RFC 6238"""
    t = time.time() if t is None else t; h = hmac.new(base32(r["cle"]), struct.pack(">Q", int(t // r["duree"])), r["algo"].lower()).digest(); o = h[-1] & 15; n = struct.unpack(">I", h[o:o + 4])[0] & 0x7fffffff
    if r["steam"]:
        A = "23456789BCDFGHJKMNPQRTVWXY"; c = ""
        for _ in range(5): c += A[n % 26]; n //= 26
    else: c = str(n % 10 ** r["chiffres"]).zfill(r["chiffres"])
    return c, int(r["duree"] - t % r["duree"])
def _champs(b):
    i = 0; R = []
    def entier():
        nonlocal i; v = s = 0
        while True:
            o = b[i]; i += 1; v |= (o & 127) << s; s += 7
            if o < 128: return v
    while i < len(b):
        k = entier(); g = k & 7
        if g == 0: v = entier()
        elif g == 2: n = entier(); v = b[i:i + n]; i += n
        else: raise ValueError
        R.append((k >> 3, v))
    return R
def migration(t):
    """le QR code « Transférer des comptes » de Google Authenticator : plusieurs codes d'un coup"""
    try:
        d = U.parse_qs(U.urlsplit(t).query)["data"][0].replace(" ", "+"); R = []; saute = 0
        for n, v in _champs(base64.b64decode(d)):
            if n != 1: continue
            c = dict(_champs(v))
            if c.get(6, 2) == 1: saute += 1; continue
            nom = c.get(2, b"").decode(); emet = c.get(3, b"").decode() or nom.partition(":")[0] * (":" in nom)
            R.append(lit_otp(ecrit_otp({"cle": base64.b32encode(c[1]).decode().rstrip("="), "algo": {2: "SHA256", 3: "SHA512"}.get(c.get(4), "SHA1"), "chiffres": 8 if c.get(5) == 2 else 6, "duree": 30, "steam": False, "emetteur": emet, "compte": nom.rpartition(":")[2].strip()})))
        return R, saute
    except (KeyError, IndexError, ValueError, UnicodeError): raise Erreur("Ce QR code est abîmé ou incomplet.")
def lit_qr(pixels, l, h):
    """image en niveaux de gris → textes des QR codes"""
    from pyzbar import pyzbar
    return [x.data.decode("utf8", "replace") for x in pyzbar.decode((pixels, l, h), symbols=[pyzbar.ZBarSymbol.QRCODE])]
def codes_du_qr(textes):
    R = []
    for t in textes:
        if t.lower().startswith("otpauth-migration://"): R += migration(t)[0]
        elif t.lower().startswith("otpauth://"): R.append(lit_otp(t))
    return R
# --- inventer un mot de passe
CONS, VOY = "bdfgklnprstv", "eiou"      # ces lettres sont au même endroit sur les claviers français, anglais et allemands
LAIDS = re.compile("put|bit|kon|kul|kuk|pede|pip|nig|neg|nik|fut|fot|tet|sip|suk|dik|fuk|kok|sed|vio|tue|fes|pis")
def phrase(mots=4):
    M = []
    while len(M) < mots:
        m = "".join(secrets.choice(CONS) + secrets.choice(VOY) for _ in range(3))
        if not LAIDS.search(m): M.append(m)
    i = secrets.randbelow(mots); M[i] = M[i].capitalize(); return "-".join(M) + f"-{secrets.randbelow(90) + 10}"
SIGNES = "!#$%&*+-=?@_"
def hasard(n=20, signes=True):
    A = ["abcdefghijkmnpqrstuvwxyz", "ABCDEFGHJKLMNPQRSTUVWXYZ", "23456789"] + ([SIGNES] if signes else [])
    while True:
        m = "".join(secrets.choice("".join(A)) for _ in range(n))
        if all(any(c in a for c in m) for a in A): return m
def force(mdp, infos=()):
    """de 0 (deviné tout de suite) à 4 (très solide)"""
    if not mdp: return 0
    from zxcvbn import zxcvbn
    g = float(zxcvbn(mdp[:72], user_inputs=[x for x in infos if x])["guesses"]); return 0 if g < 1e6 else 1 if g < 1e9 else 2 if g < 1e13 else 3 if g < 1e17 else 4
def maitre_ok(m): return len(m) >= 10 and force(m) >= 2
# --- le fichier
def _graines(kp):
    """pykeepass garde toujours les mêmes graines de chiffrement, celles de son modèle : on les tire au sort avant chaque écriture, comme le veut le format"""
    d = kp.kdbx.header.value.dynamic_header; d.master_seed.data = os.urandom(32); d.encryption_iv.data = os.urandom(len(d.encryption_iv.data)); d.kdf_parameters.data.dict["S"].value = os.urandom(32)
    kp.kdbx.body.payload.inner_header.protected_stream_key.data = os.urandom(64); kp.kdbx.header.pop("data", None)
def _ouvre(f, mdp, cle=None):
    from pykeepass import PyKeePass, exceptions as X
    try: return PyKeePass(f, password=mdp, keyfile=cle)
    except (X.CredentialsError, X.PayloadChecksumError): raise Mauvais("Ce mot de passe n'ouvre pas la clef.")
    except X.HeaderChecksumError: raise Mauvais("Ce mot de passe n'ouvre pas la clef.")
    except OSError: raise Erreur("Le fichier de La clef est introuvable.")
    except Exception as e: raise Erreur("Ce fichier est abîmé, ou ce n'est pas un fichier KeePass.") from e
def empreinte(f):
    try: return hashlib.sha256(open(f, "rb").read()).hexdigest()
    except OSError: return ""
def _date(d): return d.timestamp() if d else 0
class Clef:
    def __init__(s, chemin=None): s.f = chemin or reglages()["chemin"]; s.kp = None; s.vu = ""; s.memo = {}
    existe = property(lambda s: os.path.exists(s.f)); ouverte = property(lambda s: s.kp is not None)
    def creer(s, mdp):
        if s.existe: raise Erreur("Il y a déjà une clef à cet endroit.")
        if not maitre_ok(mdp): raise Erreur("Ce mot de passe serait deviné trop vite. Allonge-le : quatre mots au hasard suffisent.")
        from pykeepass import create_database
        os.makedirs(os.path.dirname(s.f), mode=0o700, exist_ok=True); d, t = tempfile.mkstemp(dir=os.path.dirname(s.f), prefix=".clef-"); os.close(d)
        try: s.kp = create_database(t, password=mdp)
        finally: os.path.exists(t) and os.unlink(t)
        s.mdp = mdp; s.kp.filename = s.f; s.enregistrer()
    def ouvrir(s, mdp):
        k = _ouvre(s.f, mdp)
        if k.version[0] < 4: raise Erreur("Ce fichier KeePass est d'un ancien format. Crée ta clef, puis fais entrer ce fichier dedans.")
        s.kp, s.mdp, s.vu = k, mdp, empreinte(s.f)
    def fermer(s): s.kp = s.mdp = None; s.memo = {}
    def enregistrer(s):
        """jamais de fichier à moitié écrit ; la version d'avant reste à côté, chiffrée elle aussi ; si un autre PC a changé le fichier, on garde les deux"""
        if s.vu and s.existe and empreinte(s.f) != s.vu: s.fusion(_ouvre(s.f, s.mdp))
        dos = os.path.dirname(s.f); d, t = tempfile.mkstemp(dir=dos, prefix=".clef-"); os.close(d)
        try:
            _graines(s.kp); m = io.BytesIO(); s.kp.save(m); m.seek(0); _ouvre(m, s.mdp)       # relu avant de remplacer l'ancien
            with open(t, "wb") as g: g.write(m.getvalue()); g.flush(); os.fsync(g.fileno())
            if s.existe:
                b = s.f + ".avant"; c = open(s.f, "rb").read(); g = os.open(b + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600); os.write(g, c); os.close(g); os.replace(b + ".tmp", b)
            os.replace(t, s.f)
        except OSError as e: raise Erreur("Impossible d'enregistrer : le disque est plein ou protégé.") from e
        finally: os.path.exists(t) and os.unlink(t)
        s.kp.filename = s.f; s.vu = empreinte(s.f)
    def changer(s, ancien, nouveau):
        if not hmac.compare_digest(ancien.encode(), s.mdp.encode()): raise Mauvais("L'ancien mot de passe n'est pas le bon.")
        if not maitre_ok(nouveau): raise Erreur("Ce mot de passe serait deviné trop vite. Allonge-le : quatre mots au hasard suffisent.")
        if empreinte(s.f) != s.vu: s.fusion(_ouvre(s.f, s.mdp)); s.vu = empreinte(s.f)
        s.kp.password = nouveau; avant, s.mdp = s.mdp, nouveau
        try: s.enregistrer()
        except Erreur: s.kp.password = s.mdp = avant; raise
        os.path.exists(s.f + ".avant") and os.unlink(s.f + ".avant")      # elle s'ouvrait encore avec l'ancien
    def deplacer(s, dossier):
        n = os.path.join(dossier, os.path.basename(s.f))
        if os.path.abspath(n) == os.path.abspath(s.f): return
        if os.path.exists(n): raise Erreur("Il y a déjà une clef à cet endroit.")
        a, s.f, v, s.vu = s.f, n, s.vu, ""
        try: s.enregistrer()
        except Erreur: s.f, s.vu = a, v; raise
        reglages(chemin=n)
        for x in (a, a + ".avant"): os.path.exists(x) and os.unlink(x)
    # --- les fiches
    def _jetee(s, e):
        g = e.parentgroup; b = s.kp.recyclebin_group
        while b is not None and g is not None:
            if g.uuid == b.uuid: return True
            g = g.parentgroup
        return False
    def _entrees(s, jetees=False): return [e for e in s.kp.entries if s._jetee(e) == jetees]
    def _une(s, i):
        e = s.kp.find_entries(uuid=UU.UUID(i), first=True)
        if e is None: raise Erreur("Cette fiche n'existe plus.")
        return e
    @staticmethod
    def _otp(e):
        if e.otp: return e.otp
        p = e.custom_properties or {}
        if p.get("TimeOtp-Secret-Base32"): return ecrit_otp({"cle": p["TimeOtp-Secret-Base32"], "algo": (p.get("TimeOtp-Algorithm") or "SHA1").replace("HMAC-", "").replace("-", ""), "chiffres": p.get("TimeOtp-Length") or 6, "duree": p.get("TimeOtp-Period") or 30, "steam": False, "emetteur": e.title or "", "compte": e.username or ""})
        if p.get("TOTP Seed"):
            d, _, c = (p.get("TOTP Settings") or "30;6").partition(";"); return ecrit_otp({"cle": p["TOTP Seed"], "algo": "SHA1", "chiffres": c if c.isdigit() else 5, "duree": d, "steam": c == "S", "emetteur": e.title or "", "compte": e.username or ""})
        return ""
    def _fiche(s, e): return {"id": str(e.uuid), "titre": e.title or nom_site(e.url).capitalize() or e.username or "?", "nom": e.username or "", "mdp": e.password or "", "url": e.url or "", "notes": e.notes or "", "otp": s._otp(e), "modif": _date(e.mtime)}
    def fiches(s, q="", jetees=False):
        M = plat(q).split()
        if s.memo.get("de") is not s.kp: s.memo = {"de": s.kp}
        if jetees not in s.memo: s.memo[jetees] = [s._fiche(e) for e in s._entrees(jetees)]
        R = s.memo[jetees]
        return sorted((f for f in R if all(m in plat(" ".join((f["titre"], f["nom"], f["url"], f["notes"]))) for m in M)), key=lambda f: (not all(plat(f["titre"]).startswith(m) for m in M[:1]), plat(f["titre"]), plat(f["nom"])))
    def fiche(s, i): return s._fiche(s._une(i))
    def pose(s, f, i=None, garde=True):
        """ajoute ou modifie ; l'ancien mot de passe reste dans l'histoire de la fiche"""
        f = {k: re.sub(r"[\x00-\x08\x0b-\x1f\x7f\ud800-\udfff\ufffe\uffff]", "", v or "").strip("\n") for k, v in f.items() if k in ("titre", "nom", "mdp", "url", "notes", "otp")}
        if f.get("otp"): f["otp"] = ecrit_otp(lit_otp(f["otp"]))
        s.memo = {}
        if i is None: e = s.kp.add_entry(s.kp.root_group, f.get("titre") or nom_site(f.get("url")).capitalize() or "?", f.get("nom", ""), f.get("mdp", ""), url=f.get("url", ""), notes=f.get("notes", ""), otp=f.get("otp") or None, force_creation=True)
        else:
            e = s._une(i); avant = s._fiche(e)
            if all(avant[k] == v for k, v in f.items()): return i
            garde and e.save_history()
            for k, a in (("titre", "title"), ("nom", "username"), ("mdp", "password"), ("url", "url"), ("notes", "notes")):
                if k in f and f[k] != avant[k]: setattr(e, a, f[k])
            if "otp" in f and f["otp"] != avant["otp"]:
                for p in list(e.custom_properties or {}):
                    if p.startswith("TimeOtp-") or p.startswith("TOTP Se"): e.delete_custom_property(p)
                e.otp = f["otp"]
            e.touch(modify=True)
        return str(e.uuid)
    def anciens(s, i):
        """mots de passe d'avant, le plus récent d'abord"""
        e = s._une(i); R = []; vu = {e.password}
        for h in sorted(e.history, key=lambda h: _date(h.mtime), reverse=True):
            if h.password and h.password not in vu: vu.add(h.password); R.append((h.password, _date(h.mtime)))
        return R
    def jeter(s, i): s.memo = {}; s.kp.trash_entry(s._une(i))
    def reprendre(s, i): s.memo = {}; s.kp.move_entry(s._une(i), s.kp.root_group)
    def vider(s): s.memo = {}; L = s._entrees(True); s.effaces = getattr(s, "effaces", set()) | {str(e.uuid) for e in L}; [s.kp.delete_entry(e) for e in L]; return len(L)
    def fusion(s, autre):
        """ce que l'autre fichier a de plus récent ou de nouveau entre ici ; rien n'est perdu, une fiche changée des deux côtés garde les deux mots de passe"""
        A = Clef(s.f); A.kp = autre; ici = {str(e.uuid): e for e in s.kp.entries}; effaces = getattr(s, "effaces", set()); n = 0
        for e in autre.entries:
            f = A._fiche(e); i = f["id"]; jetee = A._jetee(e)
            if i in ici:
                m = ici[i]; a = s._fiche(m); champs = ("titre", "nom", "mdp", "url", "notes", "otp")
                if f["modif"] > a["modif"] and any(f[k] != a[k] for k in champs): s.pose({k: f[k] for k in champs}, i); n += 1
                elif f["mdp"] != a["mdp"] and f["mdp"] and f["mdp"] not in [x for x, _ in s.anciens(i)] and f["modif"] > 0:
                    p = m.password; m.password = f["mdp"]; m.save_history(); m.password = p
                s.memo = {}
                if jetee and not s._jetee(m) and f["modif"] >= a["modif"]: s.kp.trash_entry(m)
            elif i not in effaces:
                j = s.pose(f); x = s._une(j); x.uuid = UU.UUID(i); n += 1; jetee and s.kp.trash_entry(x)
        s.memo = {}
        return n
    # --- ce qui correspond à une page
    def pour(s, adresse="", titre=""):
        """(fiches sûres, les autres) : sûres si l'adresse est la bonne ; sans adresse, d'après le titre de la fenêtre"""
        F = s.fiches()
        if adresse: S = [f for f in F if meme_site(f["url"], adresse)]; S.sort(key=lambda f: hote(f["url"]) != hote(adresse))
        else: S = sorted((f for f in F if titre_colle(f, titre)), key=lambda f: -titre_colle(f, titre))
        k = {f["id"] for f in S}; return S, [f for f in F if f["id"] not in k]
    def controle(s):
        """{identifiant: [défauts]} : faible, pareil (le même sert ailleurs)"""
        F = [f for f in s.fiches() if f["mdp"]]; M = {}; R = {}
        for f in F: M.setdefault(f["mdp"], []).append(f)
        for f in F:
            d = []; m = M[f["mdp"]]
            if force(f["mdp"], (f["titre"], f["nom"], nom_site(f["url"]))) < 2: d.append("faible")
            if len({domaine(hote(x["url"])) or x["titre"] for x in m}) > 1: d.append("pareil")
            if d: R[f["id"]] = d
        return R
# --- faire entrer les mots de passe d'ailleurs
COL = {"titre": "name title titre nom intitule account".split(), "url": "url login_uri website web_site urls hostname adresse location site uri website_address".split(), "nom": "username login_username user login utilisateur identifiant email".split(), "mdp": "password login_password mot_de_passe passwort contrasena".split(), "notes": "notes note extra comments comment remarque".split(), "otp": "totp login_totp otpauth otp otpsecret otpurl one-time_password one_time_password otpauth_url".split()}
def _code_propre(t, titre="", nom=""):
    if not (t or "").strip(): return ""
    try: r = lit_otp(t); r["emetteur"] = r["emetteur"] or titre; r["compte"] = r["compte"] or nom; return ecrit_otp(r)
    except Erreur: return ""
def lit_csv(t):
    """Firefox, Chrome, Edge, Brave, Safari, Bitwarden, LastPass, 1Password, Dashlane : chacun ses colonnes"""
    t = t.lstrip("\ufeff"); tete = t.split("\n", 1)[0]; sep = max(",;\t", key=tete.count); L = list(csv.reader(io.StringIO(t), delimiter=sep))
    if not L: raise Erreur("Ce fichier est vide.")
    T = [plat(x).strip().strip('"').replace(" ", "_") for x in L[0]]; C = {k: next((T.index(n) for n in N if n in T), None) for k, N in COL.items()}
    if C["mdp"] is None or (C["url"] is None and C["titre"] is None): raise Erreur("Je ne reconnais pas ce fichier. Il doit venir de l'export d'un navigateur ou d'un gestionnaire de mots de passe.")
    R = []
    for l in L[1:]:
        g = lambda k: l[C[k]].strip() if C[k] is not None and C[k] < len(l) else ""
        u = g("url"); u = "" if u in ("http://sn", "http://") else u.split(",")[0]; m = l[C["mdp"]] if C["mdp"] < len(l) else ""
        if u.startswith("chrome://"): continue                                            # le compte Firefox lui-même
        if m or g("notes") or g("otp"): R.append({"titre": (g("titre") if "://" not in g("titre") else "") or nom_site(u).capitalize() or g("nom") or "?", "url": u, "nom": g("nom"), "mdp": m, "notes": g("notes"), "otp": _code_propre(g("otp"), g("titre") or nom_site(u).capitalize(), g("nom"))})
    return R
def lit_json(t):
    try: d = json.loads(t)
    except ValueError: raise Erreur("Ce fichier est abîmé.")
    if not isinstance(d, dict) or not isinstance(d.get("items"), list): raise Erreur("Ce fichier de Bitwarden est chiffré. Refais l'export au format « .json » simple." if isinstance(d, dict) and d.get("encrypted") else "Je ne reconnais pas ce fichier. Il doit venir de l'export d'un navigateur ou d'un gestionnaire de mots de passe.")
    R = []
    for i in d["items"]:
        l = i.get("login") or {}; u = next((x.get("uri") or "" for x in l.get("uris") or []), ""); plus = "\n".join(f"{c.get('name')} : {c.get('value')}" for c in i.get("fields") or [] if c.get("value"))
        if l or i.get("notes"): R.append({"titre": i.get("name") or "?", "url": u, "nom": l.get("username") or "", "mdp": l.get("password") or "", "notes": "\n".join(x for x in (i.get("notes") or "", plus) if x), "otp": _code_propre(l.get("totp"), i.get("name"), l.get("username") or "")})
    return R
def lit_kdbx(f, mdp, cle=None): c = Clef(f); c.kp = _ouvre(f, mdp, cle); return [{k: x[k] for k in ("titre", "url", "nom", "mdp", "notes", "otp")} for x in c.fiches()]
def lit_fichier(f):
    if os.path.getsize(f) > 50 << 20: raise Erreur("Ce fichier est trop gros pour être une liste de mots de passe.")
    b = open(f, "rb").read()
    try: t = b.decode("utf-16" if b[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
    except UnicodeDecodeError: t = b.decode("latin-1")
    return lit_json(t) if t.lstrip()[:1] == "{" else lit_csv(t)
def lit_web():
    """les mots de passe retenus par Web, le navigateur de DjetOS, dans le trousseau du bureau"""
    import gi; gi.require_version("Secret", "1"); from gi.repository import Secret
    S = Secret.Schema.new("org.epiphany.FormPassword", Secret.SchemaFlags.NONE, {k: Secret.SchemaAttributeType.STRING for k in ("id", "uri", "target_origin", "form_username", "form_password", "username")}); R = []
    for x in Secret.password_search_sync(S, {}, Secret.SearchFlags.ALL | Secret.SearchFlags.LOAD_SECRETS | Secret.SearchFlags.UNLOCK, None):
        a = x.get_attributes(); v = x.retrieve_secret_sync(None); u = a.get("uri") or a.get("target_origin") or ""
        if v and v.get_text(): R.append({"titre": nom_site(u).capitalize() or "?", "url": u, "nom": a.get("username", ""), "mdp": v.get_text(), "notes": "", "otp": ""})
    return R
def entrer(c, L):
    """(ajoutés, déjà là)"""
    vus = {(domaine(hote(f["url"])) or plat(f["titre"]), f["nom"], f["mdp"]) for f in c.fiches()}; n = d = 0
    for f in L:
        k = (domaine(hote(f["url"])) or plat(f["titre"]), f["nom"], f["mdp"])
        if f["otp"] and not f["mdp"]:                     # un code seul rejoint la fiche du même site
            t = "".join(re.findall(r"\w", plat(f["titre"]))); S = [x for x in c.fiches() if t and t in ("".join(re.findall(r"\w", plat(x["titre"]))), re.sub(r"\W", "", nom_site(x["url"])))]
            if any(x["otp"] and lit_otp(x["otp"])["cle"] == lit_otp(f["otp"])["cle"] for x in S): d += 1; continue
            S = [x for x in S if not x["otp"] and x["mdp"]]; S = [x for x in S if plat(x["nom"]) == plat(f["nom"])] or (S if len(S) == 1 else [])
            if S: c.pose({"otp": f["otp"]}, S[0]["id"]); n += 1; continue
        if k in vus: d += 1; continue
        vus.add(k); c.pose(f); n += 1
    return n, d
def effacer_fichier(f):
    """le fichier d'export est en clair : on l'écrase avant de l'enlever (sans promesse sur un SSD, qui écrit où il veut)"""
    n = os.path.getsize(f)
    with open(f, "r+b") as g: g.write(os.urandom(n)); g.flush(); os.fsync(g.fileno())
    os.unlink(f)
