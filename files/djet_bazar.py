"""Le bazar : les créations des autres. Un fichier .djet ne contient jamais de programme : une fiche, des textes, des images.
Chaque création est revérifiée par l'outil auquel elle appartient avant d'entrer, d'où qu'elle vienne."""
import base64, datetime as D, hashlib, io, json, os, re, subprocess, unicodedata, urllib.error, urllib.request
H = os.path.expanduser("~"); DEPOT = os.environ.get("DJET_BAZAR", "https://raw.githubusercontent.com/DjetDZ/DjetOS/depot/bazar"); CLE = os.environ.get("DJET_CLE", "/usr/share/keyrings/djetos-archive-keyring.gpg"); CACHE = H + "/.cache/djetos/bazar"; DOS = H + "/.local/share/djetos/bazar"; PAYS = H + "/.local/share/djetos/paysages"
GENRES = ("rouage", "appli", "cartes", "affiche", "activite", "paysage"); LANGUES = ("fr", "en", "es", "ar", "de", "it", "pt", "nl", "pl", "tr"); MOMENTS = ("aube", "jour", "soir", "nuit"); GROS = 12_000_000
class Refus(Exception):
    """la création n'est pas acceptée : le mot dit pourquoi"""
def texte(t, n):
    """une ligne ou un petit texte, sans caractère invisible ni astuce qui renverse l'écriture"""
    t = "".join(c for c in str(t if t is not None else "") if c == "\n" or unicodedata.category(c) not in ("Cc", "Cf", "Co", "Cs") or c in "\u200d\u200c"); return re.sub(r"[ \t]+", " ", re.sub(r"\n{3,}", "\n\n", t)).strip()[:n]
def ligne(t, n): return texte(str(t or "").replace("\n", " "), n)
def somme(b): return hashlib.sha256(b).hexdigest()
# --- ce que chaque genre a le droit de contenir
def _image(b, cote):
    """une image refaite point par point : rien de caché dedans, ni lieu ni date"""
    from PIL import Image, ImageOps
    if len(b) > GROS: raise Refus("gros")
    try:
        i = Image.open(io.BytesIO(b)); f = i.format
        if f not in ("JPEG", "PNG", "WEBP") or i.width * i.height > 60_000_000: raise Refus("image")
        i = ImageOps.exif_transpose(i); i.load()
    except Refus: raise
    except Exception as e: raise Refus("image") from e
    i = i.convert("RGBA" if f != "JPEG" and "A" in i.getbands() else "RGB"); i.thumbnail((cote, cote)) if max(i.size) > cote else None; return i
def _jpeg(b, cote=2560, q=86):
    o = io.BytesIO(); _image(b, cote).convert("RGB").save(o, "JPEG", quality=q, optimize=True, progressive=True); return o.getvalue()
def _64(x):
    try: return base64.b64decode(x, validate=True)
    except (ValueError, TypeError) as e: raise Refus("abime") from e
def _rouage(c):
    import djet_rouages as R
    r = R.propre({**c, "id": "x", "actif": True})
    if not r: raise Refus("vide")
    for x in [r["quand"], *r["si"], *r["alors"]]:
        for k, v in list(x.items()):
            if k == "dossier" and not re.fullmatch(r"@[A-Z]+", v): x[k] = "@DOCUMENTS"          # le dossier de quelqu'un d'autre n'existe pas ici
            elif k == "app" and "/" in v: x[k] = ""
            elif k == "adresse" and not re.fullmatch(r"https://[^\s\"'<>]{3,300}|https?://", v): x[k] = "https://"
            elif x["t"] == "foyer" and k == "cible": x[k] = "tout"
            elif x["t"] in ("wifi", "bluetooth", "usb") and k == "nom": x[k] = ""
            elif k == "texte": x[k] = texte(v, 300)
    r["nom"] = ligne(r["nom"], 80); return {k: r[k] for k in ("nom", "quand", "si", "alors")}
def _appli(c):
    import djet_etincelle as E
    try: return E.verifie(json.loads(texte(json.dumps(c, ensure_ascii=False), 60000)))
    except (E.Erreur, ValueError, TypeError, KeyError, AttributeError) as e: raise Refus("vide") from e
def _cartes(c):
    L = [[texte(q, 400), texte(r, 400)] for q, r in (x for x in c.get("cartes") or [] if isinstance(x, (list, tuple)) and len(x) == 2)][:3000]; L = [x for x in L if x[0] and x[1]]
    if not L: raise Refus("vide")
    return {"nom": ligne(c.get("nom"), 60), "cartes": L}
def _activite(c):
    import djet_orchestre as O
    sur = lambda L: [x for x in L if re.fullmatch(r"[\w.+-]{2,120}\.desktop", x)][:8] if isinstance(L, list) else []; a = O.activite({**{k: v for k, v in c.items() if k != "id"}}); r = {k: v for k, v in a.items() if k in ("nom", "icone", "couleur", "seules", "forme", "calme", "part")}; r["nom"] = ligne(r["nom"], 40)
    for k in ("ouvre", "toujours"): r[k] = sur([x for x in c.get(k) or [] if isinstance(x, str)])
    return r
def _affiche(c):
    import djet_affiche as A
    I = c.get("images") if isinstance(c.get("images"), dict) else {}; d = A.propre(c.get("doc")); V = {o.get("src") for o in d["objets"] if o.get("src")}
    if not d["objets"]: raise Refus("vide")
    for o in d["objets"]:
        for k in ("texte",): k in o and o.update({k: texte(o[k], 2000)})
    r = {}
    for k, b in I.items():
        if k in V and re.fullmatch(r"\w{1,40}", k) and len(r) < 12:
            i = _image(_64(b), 2000); s = io.BytesIO(); i.save(s, "PNG" if i.mode == "RGBA" else "JPEG", **({} if i.mode == "RGBA" else {"quality": 88})); r[k] = base64.b64encode(s.getvalue()).decode()
    return {"doc": d, "images": r}
def _paysage(c):
    I = c.get("images") if isinstance(c.get("images"), dict) else {}; r = {m: base64.b64encode(_jpeg(_64(I[m]))).decode() for m in MOMENTS if m in I}
    if not r: raise Refus("vide")
    return {"images": r}
FAIRE = {"rouage": _rouage, "appli": _appli, "cartes": _cartes, "activite": _activite, "affiche": _affiche, "paysage": _paysage}
def propre(d):
    """une création sûre, quoi que contienne le fichier ; sinon Refus"""
    if not isinstance(d, dict) or not isinstance(d.get("djet"), int): raise Refus("abime")
    if d["djet"] > 1: raise Refus("recent")
    if d.get("genre") not in GENRES or not isinstance(d.get("contenu"), dict): raise Refus("abime")
    try: c = FAIRE[d["genre"]](d["contenu"])
    except Refus: raise
    except Exception as e: raise Refus("abime") from e
    T = {}
    for k, v in (d.get("textes") if isinstance(d.get("textes"), dict) else {}).items():
        if len(T) < 400 and isinstance(v, dict): T[texte(k, 2000).replace("\u00a0", " ")] = {l: texte(x, 2000) for l, x in v.items() if l in LANGUES and isinstance(x, str) and x.strip()}
    n = ligne(d.get("nom"), 60)
    if not n: raise Refus("nom")
    return {"djet": 1, "genre": d["genre"], "nom": n, "mot": texte(d.get("mot"), 300), "auteur": ligne(d.get("auteur"), 40), "langue": d.get("langue") if d.get("langue") in LANGUES else "", "textes": T, "contenu": c}
def traduit(d, l):
    """la création dans une autre langue, si son auteur l'a prévue ; l'anglais sert à défaut"""
    T = {k: v.get(l) or v.get("en") for k, v in d["textes"].items()} if l != (d["langue"] or "fr") else {}
    if not any(T.values()): return d
    def va(x): return T.get(x.replace("\u00a0", " ")) or x if isinstance(x, str) else [va(y) for y in x] if isinstance(x, list) else {k: va(v) if k not in ("images", "id", "t", "genre", "type", "formule", "champ", "operation") else v for k, v in x.items()} if isinstance(x, dict) else x
    c = va(d["contenu"])
    if d["genre"] == "affiche":          # les mots n'ont pas la même longueur partout : chaque texte est remis à la taille de sa place
        import djet_affiche as A; O = []
        for a, b in zip(d["contenu"]["doc"]["objets"], c["doc"]["objets"]):
            if b.get("texte") != a.get("texte"): q = A.ajuste(b, a["h"]); q["taille"] = min(q["taille"], a["taille"] * 1.15); q["h"] = A.hauteur(q); q["y"] = a["y"] + (a["h"] - q["h"]) / 2; b = q
            O.append(b)
        c = {**c, "doc": {**c["doc"], "objets": O}}
    return {**d, "nom": va(d["nom"]), "mot": va(d["mot"]), "contenu": c}
def lit(f):
    """un fichier .djet"""
    if os.path.getsize(f) > GROS * 2: raise Refus("gros")
    return lit_octets(open(f, "rb").read())
def lit_octets(b):
    try: d = json.loads(b)
    except (ValueError, RecursionError) as e: raise Refus("abime") from e
    return propre(d)
def octets(d): return json.dumps(d, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()
# --- le catalogue, signé avec la clé du dépôt
def ouvre(u, maxi, t=20):
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "DjetOS"}), timeout=t) as r:
        b = r.read(maxi + 1)
    if len(b) > maxi: raise Refus("gros")
    return b
def signe(b):
    """le contenu d'un catalogue dont la signature est bonne"""
    import tempfile
    with tempfile.NamedTemporaryFile() as f:
        f.write(b); f.flush(); p = subprocess.run(["gpgv", "--keyring", CLE, "--output", "-", f.name], capture_output=True)
    if p.returncode or not p.stdout: raise Refus("signature")
    d = json.loads(p.stdout)
    if d.get("djet") != 1: raise Refus("recent")
    d["creations"] = [e for e in d["creations"] if e.get("genre") in GENRES and re.fullmatch(r"[a-z0-9-]{2,60}", str(e.get("id"))) and re.fullmatch(r"[0-9a-f]{64}", str(e.get("sha256")))]; return d
def catalogue(reseau=True):
    """(catalogue, à jour ?). Un catalogue plus vieux que celui qu'on a déjà est refusé"""
    f = CACHE + "/catalogue.asc"; vieux = None
    try: vieux = signe(open(f, "rb").read())
    except (OSError, ValueError, KeyError, TypeError, Refus): pass
    if reseau:
        try:
            b = ouvre(DEPOT + "/catalogue.asc", 8_000_000); n = signe(b)
            if not vieux or n["date"] >= vieux["date"]: os.makedirs(CACHE, exist_ok=True); open(f + "~", "wb").write(b); os.replace(f + "~", f); return n, True
            return vieux, True
        except (OSError, ValueError, KeyError, TypeError, Refus) as e:
            if not vieux: raise e if isinstance(e, Refus) else Refus("reseau")
    if not vieux: raise Refus("reseau")
    return vieux, False
def _garde(nom, u, sha, maxi):
    f = f"{CACHE}/{nom}"
    try:
        b = open(f, "rb").read()
        if somme(b) == sha: return b
    except OSError: pass
    try: b = ouvre(u, maxi, 60)
    except OSError as e: raise Refus("reseau") from e
    if somme(b) != sha: raise Refus("signature")
    os.makedirs(os.path.dirname(f), exist_ok=True); open(f + "~", "wb").write(b); os.replace(f + "~", f); return b
def vignette(e): return _garde(f"v/{e['id']}.webp", f"{DEPOT}/v/{e['id']}.webp", e["vignette"], 400_000) if re.fullmatch(r"[0-9a-f]{64}", str(e.get("vignette"))) else None
def telecharge(e): return lit_octets(_garde(f"c/{e['id']}.djet", f"{DEPOT}/c/{e['id']}.djet", e["sha256"], GROS * 2))
def dans(x, l):
    """un texte du catalogue : {langue: texte}"""
    return (x.get(l) or x.get("en") or x.get("fr") or next(iter(x.values()), "")) if isinstance(x, dict) else str(x or "")
# --- ce qui a été ajouté ici
def pris():
    try: d = json.load(open(DOS + "/pris.json", encoding="utf-8")); return {k: v for k, v in d.items() if isinstance(v, dict) and v.get("genre") in GENRES} if isinstance(d, dict) else {}
    except (OSError, ValueError): return {}
def _note(d): os.makedirs(DOS, exist_ok=True); json.dump(d, open(DOS + "/pris.json~", "w", encoding="utf-8"), ensure_ascii=False); os.replace(DOS + "/pris.json~", DOS + "/pris.json")
def _slug(t): return re.sub(r"[^a-z0-9]+", "-", "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")).strip("-")[:40] or "creation"
def _place(dossier, nom, ext):
    os.makedirs(dossier, exist_ok=True); b = re.sub(r"[/\\\0:*?\"<>|]", " ", nom).strip(" .") or "Création"; f = f"{dossier}/{b}{ext}"; k = 2
    while os.path.exists(f): f = f"{dossier}/{b} ({k}){ext}"; k += 1
    return f
def documents(d="DOCUMENTS"):
    try: x = subprocess.run(["xdg-user-dir", d], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError): x = ""
    return x if x and os.path.isdir(x) else H
def ajoute(d, i=None, sha="", langue="fr"):
    """fait entrer une création dans l'outil qui la fait vivre ; rend (clé, ce qui reste à compléter)"""
    d = traduit(d, langue); g, c = d["genre"], d["contenu"]; i = i or "f-" + somme(octets(d))[:12]; P = pris(); reste = ""
    if i in P: enleve(i)
    if g == "rouage": import djet_rouages as R; r = R.propre({**c, "nom": c["nom"] or d["nom"]}); reste = R.souci(r); r["actif"] = not reste; ref = R.pose(r)["id"]; R.veille()
    elif g == "appli": import djet_etincelle as E; ref = E.creer(c, d["nom"])
    elif g == "cartes":
        import djet_mentor as M; n = c["nom"] or d["nom"]; N = {p["nom"] for p in M.paquets()}; b = n; k = 2
        while n in N: n = f"{b} ({k})"; k += 1
        ref = M.ajouter(n, c["cartes"])[0]
    elif g == "activite":
        import djet_orchestre as O; q = O.lire()
        if len(q["activites"]) >= O.MAX: raise Refus("plein")
        a = O.activite(c, len(q["activites"])); q["activites"].append(a); O.ecrire(q); ref = a["id"]
        try: O.appelle("relire")
        except Exception: pass
    elif g == "affiche":
        import djet_affiche as A; ref = _place(documents() + "/Affiches", d["nom"], ".affiche"); A.Doc(c["doc"], {k: _64(b) for k, b in c["images"].items()}).garde(ref); sha_f = somme(open(ref, "rb").read())
    else:
        import djet_horizon as Z; ref = _slug(i); q = f"{PAYS}/{ref}"; os.makedirs(q, exist_ok=True)
        for m, b in c["images"].items(): open(f"{q}/{m}.jpg", "wb").write(_64(b))
        Z.conf(paysage=ref); Z.remettre()
    P = pris(); P[i] = {"genre": g, "nom": d["nom"], "auteur": d["auteur"], "ref": ref, "sha256": sha, "date": D.date.today().isoformat(), **({"fichier": sha_f} if g == "affiche" else {})}; _note(P); return i, reste
def la(p):
    """la création ajoutée est-elle encore là ?"""
    g, r = p["genre"], p["ref"]
    try:
        if g == "rouage": import djet_rouages as R; return any(x["id"] == r for x in R.tout()["rouages"])
        if g == "appli": import djet_etincelle as E; return bool(E.lire(r))
        if g == "cartes": import djet_mentor as M; return any(x["id"] == r for x in M.paquets())
        if g == "activite": import djet_orchestre as O; return any(a["id"] == r for a in O.lire()["activites"])
        return os.path.isfile(r) if g == "affiche" else os.path.isdir(f"{PAYS}/{_slug(r)}")
    except Exception: return False
def enleve(i):
    """retire ce qui avait été ajouté. Une affiche que la personne a modifiée reste à elle"""
    P = pris(); p = P.pop(i, None)
    if not p: return
    g, r = p["genre"], p["ref"]
    if g == "rouage": import djet_rouages as R; R.enleve(r); R.veille()
    elif g == "appli": import djet_etincelle as E; E.effacer(r)
    elif g == "cartes": import djet_mentor as M; M.retirer(r)
    elif g == "activite":
        import djet_orchestre as O; q = O.lire(); q["activites"] = [a for a in q["activites"] if a["id"] != r]; O.ecrire(q)
        try: O.appelle("relire")
        except Exception: pass
    elif g == "affiche":
        if os.path.isfile(r) and somme(open(r, "rb").read()) == p.get("fichier"): os.remove(r)
    else:
        import shutil, djet_horizon as Z; r = _slug(r); Z.conf()["paysage"] == r and (Z.conf(paysage=""), Z.remettre()); shutil.rmtree(f"{PAYS}/{r}", ignore_errors=True)
    _note(P)
def perte(p):
    """la question à poser avant d'enlever, si la personne y a mis du sien"""
    try:
        if p["genre"] == "appli": import djet_etincelle as E; return "Enlever « {0} » ? Ce que tu y as écrit sera effacé." if any((E.lire(p["ref"]) or {}).get("donnees", {}).values()) else ""
        if p["genre"] == "cartes": import djet_mentor as M; return "Enlever « {0} » ? Tes progrès seront oubliés." if any(x["id"] == p["ref"] and x["sues"] for x in M.paquets()) else ""
    except Exception: pass
    return ""
# --- partager les siennes
def miennes():
    """[(genre, référence, nom)] : ce que la personne a fabriqué et peut donner"""
    R_ = []; P = {(p["genre"], str(p["ref"])) for p in pris().values()}
    def de(g, f):
        try: R_.extend((g, r, n) for r, n in f() if (g, str(r)) not in P)
        except Exception: pass
    def rouages(): import djet_rouages as R; return [(r["id"], r["nom"]) for r in R.tout()["rouages"]]
    def applis(): import djet_etincelle as E; return [(x["i"], x["fiche"]["titre"]) for x in E.toutes()]
    def cartes(): import djet_mentor as M; return [(p["id"], p["nom"]) for p in M.paquets() if p["n"]]
    def activites(): import djet_orchestre as O; return [(a["id"], a["nom"]) for a in O.lire()["activites"] if any(a.get(k) for k in ("lance", "places", "seules", "calme", "toujours"))]
    [de(g, f) for g, f in (("rouage", rouages), ("appli", applis), ("cartes", cartes), ("activite", activites))]; return R_
def fabrique(genre, ref, nom, mot="", auteur="", langue="fr"):
    """le .djet d'une de ses créations. ref : une clé, un fichier .affiche, ou {moment: photo}. Les données, elles, ne partent jamais"""
    if genre == "rouage": import djet_rouages as R; c = next(r for r in R.tout()["rouages"] if r["id"] == ref)
    elif genre == "appli": import djet_etincelle as E; c = E.lire(ref)["fiche"]
    elif genre == "cartes": import djet_mentor as M; b = M.db(); c = {"nom": nom, "cartes": [(x["q"], x["r"]) for x in b.execute("select q, r from cartes where paquet=? order by id", (ref,))]}
    elif genre == "activite": import djet_orchestre as O; c = next(a for a in O.lire()["activites"] if a["id"] == ref)
    elif genre == "affiche": import djet_affiche as A; d = A.lit(ref); c = {"doc": d.d, "images": {k: base64.b64encode(b).decode() for k, b in d.images.items()}}
    else: c = {"images": {m: base64.b64encode(_jpeg(open(f, "rb").read())).decode() for m, f in ref.items()}}
    return propre({"djet": 1, "genre": genre, "nom": nom, "mot": mot, "auteur": auteur, "langue": "" if genre == "paysage" else langue, "contenu": c})
def ecrits(d):
    """tous les mots que contient une création, pour les relire avant de la donner"""
    R_ = []
    def va(x, k=""):
        if isinstance(x, str): k not in ("t", "id", "genre", "type", "couleur", "c", "c2", "police", "forme", "align", "contour", "trait", "bordc", "icone", "src", "format", "u", "etat", "moment", "remise", "mode", "operation", "champ", "formule", "dossier", "heure", "de", "a", "unite") and x.strip() and x not in R_ and not re.fullmatch(r"#[0-9a-fA-F]{6}|https?://", x) and R_.append(x)
        elif isinstance(x, list): [va(y, k) for y in x]
        elif isinstance(x, dict): [va(v, q) for q, v in x.items() if q != "images"]
    va(d["contenu"]); return R_
