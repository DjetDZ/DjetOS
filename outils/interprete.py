"""Fabrique les données de L'interprète : la liste des langues à télécharger, et les profils qui reconnaissent une langue.
interprete.py catalogue | interprete.py profils DOSSIER_PROFILS_LANGDETECT"""
import collections, concurrent.futures as F, gzip, json, math, os, re, sys, urllib.request as U
SORTIE = "files/interprete/"; URL = "https://storage.googleapis.com/moz-fx-translations-data--303e-prod-translations-data/"; CODES = {"zh-cn": "zh", "zh-tw": "zh_hant"}
def ecrit(n, d): open(SORTIE + n, "wb").write(gzip.compress(json.dumps(d, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode(), 9, mtime=0)); print(n, os.path.getsize(SORTIE + n))
def catalogue():
    D = json.load(U.urlopen(URL + "db/models.json"))["models"]; C = {}
    def tete(p):
        r = U.urlopen(U.Request(URL + p, method="HEAD")); h = [x.split("=", 1)[1] for v in r.headers.get_all("x-goog-hash") for x in v.split(", ") if x.startswith("md5=")]; return [p, int(r.headers["Content-Length"]), h[0]]
    for k, L in D.items():
        L = sorted((m for m in L if str(m["releaseStatus"]).startswith("Release") and "no" not in k.split("-")), key=lambda m: ("Release", "Release Android", "Release Desktop").index(m["releaseStatus"]))
        if L: f = L[0]["files"]; C[k] = [f[n]["path"] for n in ("model", "lexicalShortlist") + (("vocab",) if "vocab" in f else ("srcVocab", "trgVocab"))]
    with F.ThreadPoolExecutor(12) as x: T = {p: r for p, r in zip([p for v in C.values() for p in v], x.map(tete, [p for v in C.values() for p in v]))}
    ecrit("catalogue.json.gz", {k: [T[p] for p in v] for k, v in C.items()}); print(len(C), "sens,", round(sum(T[p][1] for v in C.values() for p in v) / 1e6), "Mo en tout")
def profils(d):
    con = {x.split("-")[0] for x in json.load(gzip.open(SORTIE + "catalogue.json.gz"))} | {"en"}; G = {}
    for n in os.listdir(d):
        l = CODES.get(n, n)
        if l not in con and l != "no": continue
        j = json.load(open(f"{d}/{n}")); G["nb" if l == "no" and "nb" in con else l] = {g: round(v / j["n_words"][len(g) - 1], 6) for g, v in j["freq"].items() if v / j["n_words"][len(g) - 1] >= 2e-5}
    N = "fr en es ar de it pt nl pl tr".split(); C = {l: collections.Counter() for l in N}
    for x in open("babel/phrases.txt"):
        c = x.rstrip("\n").split("|")
        if len(c) == 10: [C[l].update(re.findall(r"[^\W\d_]+", t.lower())) for l, t in zip(N, c)]
    T = {l: sum(c.values()) for l, c in C.items()}; M = {}
    for w in sorted(set().union(*({w for w, n in c.items() if n >= 3} for c in C.values()))): v = [math.log((C[l][w] + .3) / (T[l] + .3)) for l in N]; m = min(v); M[w] = [round(x - m, 1) for x in v]
    ecrit("profils.json.gz", {"grammes": G, "nous": N, "mots": M}); print(sorted(G), "sans profil :", sorted(con - set(G)))
{"catalogue": catalogue, "profils": lambda: profils(sys.argv[2])}[sys.argv[1]]()
