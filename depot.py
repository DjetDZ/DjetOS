#!/usr/bin/python3
"""Le dépôt DjetOS : range les paquets, écrit les index et les signe.
depot.py DOSSIER ajouter SUITE paquet.deb…    SUITE : stable ou essai
depot.py DOSSIER verifier                     contrôle signatures et empreintes
La clé vient du trousseau GnuPG (GNUPGHOME). GARDER versions restent disponibles dans chaque suite."""
import datetime, email.utils, glob, gzip, hashlib, json, os, re, shutil, subprocess, sys
CLE = os.environ.get("CLE", "743A558C162592DA303645AD5432399ED0632FB0"); GARDER = 3; SUITES = ("stable", "essai"); ARCHS = ("amd64", "arm64", "i386"); ICI = os.path.dirname(os.path.abspath(__file__))
def sortie(*c, **k): return subprocess.run(c, check=True, capture_output=True, **k).stdout
def champ(f, n): return sortie("dpkg-deb", "-f", f, n).decode().strip()
def plus_recent(a, b): return subprocess.run(["dpkg", "--compare-versions", a, "gt", b]).returncode == 0
def somme(b, h="sha256"): return hashlib.new(h, b).hexdigest()
def lire_index(d, s):
    """{(paquet, version): fiche} d'une suite"""
    f = f"{d}/dists/{s}/main/binary-amd64/Packages"
    if not os.path.exists(f): return {}
    return {(re.search(r"^Package: (.*)", p, re.M)[1], re.search(r"^Version: (.*)", p, re.M)[1]): p for p in open(f, encoding="utf-8").read().strip().split("\n\n") if p.strip()}
def trie(I):
    import functools
    c = functools.cmp_to_key(lambda a, b: a[0] < b[0] and -1 or a[0] > b[0] and 1 or (0 if a[1] == b[1] else -1 if plus_recent(a[1], b[1]) else 1)); return sorted(I, key=c)
def ecrire(d, s, I):
    N, vu = {}, {}
    for k in trie(I):
        vu[k[0]] = vu.get(k[0], 0) + 1
        if vu[k[0]] <= GARDER: N[k] = I[k]
    t = ("\n\n".join(N.values()) + "\n").encode() if N else b""; b = f"{d}/dists/{s}"; shutil.rmtree(b, ignore_errors=True); L = []
    for a in ARCHS:
        o = f"{b}/main/binary-{a}"; os.makedirs(o)
        for n, c in (("Packages", t), ("Packages.gz", gzip.compress(t, 9, mtime=0))): open(f"{o}/{n}", "wb").write(c); L.append((f"main/binary-{a}/{n}", c))
    r = f"Origin: DjetOS\nLabel: DjetOS\nSuite: {s}\nCodename: {s}\nDate: {email.utils.format_datetime(datetime.datetime.now(datetime.timezone.utc)).replace('+0000', 'UTC')}\nArchitectures: {' '.join(ARCHS)}\nComponents: main\nDescription: Mises à jour de DjetOS\nSHA256:\n" + "".join(f" {somme(c)} {len(c)} {n}\n" for n, c in L)
    open(b + "/Release", "w").write(r); g = ["gpg", "--batch", "--yes", "--quiet", "--pinentry-mode", "loopback", "--local-user", CLE, "--digest-algo", "SHA512"]
    sortie(*g, "--clearsign", "-o", b + "/InRelease", b + "/Release"); sortie(*g, "--armor", "--detach-sign", "-o", b + "/Release.gpg", b + "/Release"); return N
def ajouter(d, s, F):
    if s not in SUITES: sys.exit("suite inconnue : " + s)
    J = json.load(open(ICI + "/nouveautes.json")); I = lire_index(d, s)
    for f in F:
        p, v = champ(f, "Package"), champ(f, "Version"); n = f"pool/{p}_{v.replace('~', '.')}_{champ(f, 'Architecture')}.deb"; b = open(f, "rb").read()
        if p == "djetos" and not any(x["version"] == v for x in J): sys.exit(f"nouveautes.json ne parle pas de la version {v}")
        a = re.search(r"^SHA256: (.*)", I.get((p, v), ""), re.M)
        if a and a[1] != somme(b): sys.exit(f"{p} {v} est déjà publié avec un autre contenu : change de version")   # une version publiée ne change jamais
        os.makedirs(f"{d}/pool", exist_ok=True); shutil.copyfile(f, f"{d}/{n}"); I[p, v] = sortie("dpkg-deb", "-f", f).decode().strip() + f"\nFilename: {n}\nSize: {len(b)}\nSHA256: {somme(b)}"
    ecrire(d, s, I)
    for x in SUITES:
        if x != s: ecrire(d, x, lire_index(d, x))
    vivants = {re.search(r"^Filename: (.*)", p, re.M)[1] for x in SUITES for p in lire_index(d, x).values()}; [os.remove(f) for f in glob.glob(d + "/pool/*") if os.path.relpath(f, d) not in vivants]
    S = {x: {v for p, v in lire_index(d, x) if p == "djetos"} for x in SUITES}
    # la fenêtre des nouveautés lit ce résumé ; l'installation, elle, ne croit que les index signés
    anciens = {x["version"]: x for x in (json.load(open(d + "/nouveautes.json")) if os.path.exists(d + "/nouveautes.json") else [])}; R = []
    for x in J:
        c = next((c for c in SUITES if x["version"] in S[c]), None)
        if c: R.append({**x, "canal": c, "date": anciens.get(x["version"], {}).get("date") or datetime.date.today().isoformat()})
    json.dump(R, open(d + "/nouveautes.json", "w"), ensure_ascii=False, indent=1); open(d + "/README.md", "w").write("# Dépôt de mises à jour DjetOS\n\nLes fichiers de cette branche sont fabriqués par `depot.py`. DjetOS s'y met à jour tout seul, avec des index signés.\n")
def verifier(d):
    n = 0
    for s in SUITES:
        b = f"{d}/dists/{s}"
        if not os.path.exists(b + "/InRelease"): sys.exit(f"{s} : pas d'index")
        t = sortie("gpgv", "--keyring", ICI + "/files/djetos-archive-keyring.gpg", "--output", "-", b + "/InRelease").decode()
        for h, l, f in re.findall(r"^ ([0-9a-f]{64}) (\d+) (\S+)$", t, re.M):
            c = open(f"{b}/{f}", "rb").read()
            if somme(c) != h or len(c) != int(l): sys.exit(f"{s}/{f} : empreinte fausse")
        for (p, v), x in lire_index(d, s).items():
            c = open(d + "/" + re.search(r"^Filename: (.*)", x, re.M)[1], "rb").read(); n += 1
            if somme(c) != re.search(r"^SHA256: (.*)", x, re.M)[1]: sys.exit(f"{p} {v} : empreinte fausse")
    print(f"dépôt correct, {n} paquet(s)")
a = sys.argv[1:]
if len(a) > 3 and a[1] == "ajouter": ajouter(a[0], a[2], a[3:]); verifier(a[0])
elif len(a) == 2 and a[1] == "verifier": verifier(a[0])
else: sys.exit(__doc__)
