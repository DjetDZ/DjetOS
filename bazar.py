#!/usr/bin/python3
"""Le bazar, côté dépôt : vérifie les créations, dessine leurs vignettes, écrit le catalogue et le signe.
bazar.py fabriquer DOSSIER [--sans-signer]   tout le bazar dans DOSSIER ; à faire dans un DjetOS, pour les polices des affiches
bazar.py signer DOSSIER         signe le catalogue fabriqué ailleurs
bazar.py voir FICHIER…          ce que contient une création proposée, avant de l'accepter
bazar.py accepter FICHIER       la range dans bazar/recus/
bazar.py verifier               contrôle les créations reçues et les nôtres (sans les paysages)
bazar.py retirer IDENTIFIANT"""
import base64, datetime as D, io, json, os, re, subprocess, sys
ICI = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [ICI + "/files", ICI + "/bazar"]; RECUS = ICI + "/bazar/recus"; CLE = "743A558C162592DA303645AD5432399ED0632FB0"
import djet_bazar as B, creations as C
def signaler(d):
    """ce qui mérite un regard humain"""
    t = "\n".join([d["nom"], d["mot"], d["auteur"], *B.ecrits(d)]); r = []
    if re.search(r"https?://|www\.|\b[\w-]+\.(?:com|net|org|fr|ru|io|xyz|info)\b", t): r.append("contient une adresse internet")
    if re.search(r"[\w.+-]+@[\w-]+\.\w+", t): r.append("contient une adresse mail")
    if re.search(r"(?<!\d)(?:\+?\d[ .-]?){9,}(?!\d)", t): r.append("contient peut-être un numéro de téléphone")
    if d["genre"] == "rouage" and {a["t"] for a in d["contenu"]["alors"]} & {"eteint", "veille", "verrouille", "fermer", "site", "range"}: r.append("agit sur le PC ou les fichiers : lis bien ses actions")
    if d["contenu"].get("images"): r.append("contient des images : regarde-les, et demande d'où elles viennent")
    return r
def pour(i, genre, nom, mot, contenu, auteur="DjetOS"):
    import creations as C; d = {"djet": 1, "genre": genre, "nom": nom, "mot": mot, "auteur": auteur, "langue": "fr", "contenu": contenu}; T = {}
    for t in [nom, mot, *B.ecrits(B.propre(d))]:
        t = t.replace("\u00a0", " ")
        if t in C.TEXTES: T[t] = C.TEXTES[t]
    d["textes"] = T; return i, B.propre(d)
def recus():
    for f in sorted(os.listdir(RECUS)):
        if f.endswith(".djet"): yield f[:-5], B.lit(f"{RECUS}/{f}")
def vignette(d):
    from PIL import Image; o = io.BytesIO()
    if d["genre"] == "paysage":
        I = d["contenu"]["images"]; L = [m for m in B.MOMENTS if m in I]; im = Image.new("RGB", (480, 270)); n = len(L)
        for k, m in enumerate(L): q = Image.open(io.BytesIO(base64.b64decode(I[m]))).convert("RGB").resize((480, 270), Image.LANCZOS); a, b = 480 * k // n, 480 * (k + 1) // n; im.paste(q.crop((a, 0, b, 270)), (a, 0))
    elif d["genre"] == "affiche":
        import djet_affiche as A; q = A.image(A.Doc(d["contenu"]["doc"], {k: base64.b64decode(v) for k, v in d["contenu"]["images"].items()}), 540); q = (q if isinstance(q, Image.Image) else Image.open(q)).convert("RGB"); q.thumbnail((460, 460)); im = q
    else: return None
    im.save(o, "WEBP", quality=82); return o.getvalue()
def signer(S): f = S + "/catalogue.json"; subprocess.run(["gpg", "--batch", "--yes", "--quiet", "--pinentry-mode", "loopback", "--local-user", os.environ.get("DJET_SIGNE", CLE), "--digest-algo", "SHA512", "--clearsign", "-o", S + "/catalogue.asc", f], check=True); os.remove(f)
def fabriquer(S, taille=(2560, 1440), signe=True):
    os.makedirs(S + "/c", exist_ok=True); os.makedirs(S + "/v", exist_ok=True); L = []; avant = {}; garde = set()
    try: avant = {e["id"]: e for e in json.loads(re.search(r"\n\n(.*)\n-----BEGIN PGP SIG", open(S + "/catalogue.asc", encoding="utf-8").read(), re.S)[1])["creations"]}
    except (OSError, TypeError, ValueError): pass
    for i, d in [*recus(), *(pour(*x) for x in C.toutes(taille))]:
        assert re.fullmatch(r"[a-z0-9-]{2,60}", i) and i not in garde, i; garde.add(i); b = B.octets(d); assert B.octets(B.traduit(d, "fr")); v = vignette(d); open(f"{S}/c/{i}.djet", "wb").write(b); v and open(f"{S}/v/{i}.webp", "wb").write(v); s = B.somme(b); N = lambda t: {d["langue"] or "fr": t, **d["textes"].get(t, {})}
        e = {"id": i, "genre": d["genre"], "nom": N(d["nom"]), "mot": N(d["mot"]), "auteur": d["auteur"], "langue": "" if d["textes"] or d["genre"] == "paysage" else d["langue"], "taille": len(b), "sha256": s, "date": avant[i]["date"] if avant.get(i, {}).get("sha256") == s else D.date.today().isoformat()}
        if v: e["vignette"] = B.somme(v)
        L.append(e); print(f"{i:28} {len(b) / 1000:8.0f} ko")
    for x, ext in (("c", ".djet"), ("v", ".webp")): [os.remove(f"{S}/{x}/{f}") for f in os.listdir(f"{S}/{x}") if f.removesuffix(ext) not in garde]
    # une création par ligne : gpg coupe celles de plus de 20 000 signes
    j = json.dumps({"djet": 1, "date": D.datetime.now(D.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "creations": []}, ensure_ascii=False)[:-2] + "\n" + ",\n".join(json.dumps(e, ensure_ascii=False, separators=(",", ":")) for e in L) + "\n]}"; json.loads(j); f = S + "/catalogue.json"; open(f, "w", encoding="utf-8").write(j + "\n")
    signe and signer(S)
    print(len(L), "créations"); return L
if __name__ == "__main__":
    a = sys.argv[1:] or ["-h"]
    if a[0] == "fabriquer" and len(a) in (2, 3): fabriquer(a[1], signe="--sans-signer" not in a)
    elif a[0] == "signer" and len(a) == 2: signer(a[1])
    elif a[0] in ("voir", "accepter") and a[1:]:
        for f in a[1:]:
            try: d = B.lit(f)
            except B.Refus as e: print(f"{f} : refusé ({e})"); continue
            print(f"\n{d['nom']}  ({d['genre']}, par {d['auteur'] or 'quelqu’un'})\n{d['mot']}\n" + "\n".join("   · " + x.replace("\n", " / ")[:200] for x in B.ecrits(d)[:60])); [print("   ⚠ " + x) for x in signaler(d)]
            if d["genre"] == "rouage": print("   " + json.dumps(d["contenu"], ensure_ascii=False))
            if a[0] == "accepter": i = f"{d['genre']}-{B._slug(d['nom'])}"; k = 2; b = i; X = {x[:-5] for x in os.listdir(RECUS)} | {x[0] for x in (*C.rouages(), *C.applis(), *C.cartes(), *C.activites())}
            if a[0] == "accepter":
                while i in X: i = f"{b}-{k}"; k += 1
                open(f"{RECUS}/{i}.djet", "wb").write(B.octets(d)); print("rangée :", i)
    elif a[0] == "retirer" and len(a) == 2: os.remove(f"{RECUS}/{B._slug(a[1])}.djet")
    elif a[0] == "verifier":
        n = 0
        for i, d in [*recus(), *(pour(*x) for g in (C.rouages, C.applis, C.cartes, C.activites) for x in g())]:
            n += 1; M = [t for t in [d["nom"], d["mot"], *B.ecrits(d)] if t not in d["textes"] and not t.endswith(".desktop") and re.search(r"[A-Za-zÀ-ÿ]{3}", t)] if d["auteur"] == "DjetOS" and d["genre"] != "cartes" else []; assert not M, (i, "sans traduction", M)
        print("bazar :", n, "créations en ordre")
    else: sys.exit(__doc__)
