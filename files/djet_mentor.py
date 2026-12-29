"""Le mentor : cartes de révision, leçons de Python, aide aux devoirs. Tout reste sur ce PC."""
import datetime as D, json, os, re, sqlite3, subprocess, sys, tempfile, unicodedata
F = "/usr/share/djetos/mentor.json"; BASE = os.path.expanduser("~/.local/share/djetos/mentor.db")
def donnees(): return json.load(open(F, encoding="utf-8"))
def db():
    os.makedirs(os.path.dirname(BASE), mode=0o700, exist_ok=True); b = sqlite3.connect(BASE); b.row_factory = sqlite3.Row; b.execute("pragma foreign_keys=on")
    b.executescript("""create table if not exists paquets(id integer primary key, nom text unique, cree text); create table if not exists cartes(id integer primary key, paquet int references paquets(id) on delete cascade, q text, r text, boite int default 0, du text, vues int default 0, justes int default 0, unique(paquet,q));
      create table if not exists jours(jour text primary key, n int); create table if not exists lecons(id text primary key, fait text, code text);"""); return b
JOURS = (0, 1, 3, 7, 16, 35, 90)   # une carte sue revient de plus en plus tard ; ratée, elle recommence demain
def paquets(jour=None):
    j = (jour or D.date.today()).isoformat(); return [dict(x) for x in db().execute("select p.id, p.nom, count(c.id) n, coalesce(sum(c.du<=?),0) du, coalesce(sum(c.boite>=4),0) sues from paquets p left join cartes c on c.paquet=p.id group by p.id order by p.nom", (j,))]
def ajouter(nom, cartes, jour=None):
    """cartes = [(question, réponse)] ; une question déjà là garde ses progrès"""
    b = db(); b.execute("insert or ignore into paquets(nom,cree) values(?,?)", (nom, D.date.today().isoformat())); p = b.execute("select id from paquets where nom=?", (nom,)).fetchone()[0]; n = 0
    for q, r in cartes:
        q, r = q.strip(), r.strip()
        if q and r: n += b.execute("insert into cartes(paquet,q,r,du) values(?,?,?,?) on conflict(paquet,q) do update set r=excluded.r", (p, q, r, (jour or D.date.today()).isoformat())).rowcount
    b.commit(); return p, n
def retirer(p): b = db(); b.execute("delete from paquets where id=?", (p,)); b.commit()
def a_revoir(p, limite=20, jour=None): return [dict(x) for x in db().execute("select * from cartes where paquet=? and du<=? order by boite>0 desc, du, id limit ?", (p, (jour or D.date.today()).isoformat(), limite))]
def note(c, su, jour=None):
    j = jour or D.date.today(); b = db(); x = b.execute("select * from cartes where id=?", (c,)).fetchone(); n = min(x["boite"] + 1, len(JOURS) - 1) if su else 0
    b.execute("update cartes set boite=?, du=?, vues=vues+1, justes=justes+? where id=?", (n, (j + D.timedelta(max(1, JOURS[n]))).isoformat(), int(su), c)); b.execute("insert into jours values(?,1) on conflict(jour) do update set n=n+1", (j.isoformat(),)); b.commit()
def serie(jour=None):
    """jours d'affilée avec au moins une carte ; aujourd'hui compte dès qu'il est commencé"""
    J = {x[0] for x in db().execute("select jour from jours")}; d = jour or D.date.today(); n = 0
    if d.isoformat() not in J: d -= D.timedelta(1)
    while d.isoformat() in J: n += 1; d -= D.timedelta(1)
    return n
def plat(t): t = unicodedata.normalize("NFD", t.lower().replace("’", "'")); return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", "".join(c for c in t if unicodedata.category(c) != "Mn"))).strip()
def juste(dit, r):
    """une réponse tapée est bonne sans tenir compte des accents, des majuscules ni de l'article ; « a / b » accepte les deux"""
    sans = lambda t: re.sub(r"^(?:le|la|les|l|un|une|des|the|a|an|to|el|los|las) ", "", plat(t)); return bool(plat(dit)) and sans(dit) in {sans(r)} | {sans(x) for x in re.split(r"\s*/\s*|\s+ou\s+|\s+or\s+", r)}
def lire_cartes(t):
    """« question ; réponse », « question : réponse », tabulation ou « question = réponse », une par ligne"""
    r = []
    for l in t.split("\n"):
        l = l.strip(" -•*\t\r")
        for s in ("\t", ";", " = ", " : ", " → ", " - ", "=", ":"):
            if s in l:
                q, a = l.split(s, 1)
                if q.strip() and a.strip(): r.append((q.strip(), a.strip()))
                break
    return r
def tables(): return [(f"{a} × {b}", str(a * b)) for a in range(2, 13) for b in range(2, 11)]
def verbes(): return [(f"{a} ({f})", f"{b}, {c}") for a, b, c, f in donnees()["verbes"]]
def capitales(l="fr"):
    import djet_lieux as X
    return [(X.pays(p, l), X.nom(v, l)) for p, v in donnees()["capitales"]]
# --- leçons de Python
BANC = r'''
import sys, json, io, resource
resource.setrlimit(resource.RLIMIT_CPU, (4, 5)); resource.setrlimit(resource.RLIMIT_AS, (400 << 20, 400 << 20)); resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
d = json.load(sys.stdin); vrai = sys.stdout; code = d["code"]; r = {"sortie": "", "erreur": None, "ligne": None, "ok": []}
def joue(v):
    s = io.StringIO(); sys.stdout = s; ns = {"__name__": "__main__"}
    c = code
    if v:   # remplace la première valeur donnée à chaque variable
        import ast; t = ast.parse(code)
        for n in t.body:
            if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id in v: n.value = ast.parse(repr(v.pop(n.targets[0].id)), mode="eval").body
        c = ast.fix_missing_locations(t)
    try: exec(compile(c, "<toi>", "exec"), ns)
    finally: sys.stdout = vrai
    return s.getvalue(), ns
try:
    r["sortie"], ns = joue({})
    for v in d["verifs"]:
        k = v[0]
        if k == "sortie": ok = r["sortie"].strip() == v[1].strip()
        elif k == "vrai": ok = bool(eval(v[1], ns))
        elif k == "avec": ok = bool(eval(v[2], joue(dict(v[1]))[1]))
        elif k == "contient": ok = any(x.replace(" ", "") in code.replace(" ", "") for x in v[1:])
        elif k == "sans": ok = v[1] not in code
        r["ok"].append(ok)
except BaseException as e:
    sys.stdout = vrai; t = e.__traceback__; l = getattr(e, "lineno", None) if isinstance(e, SyntaxError) else None
    while t:
        if t.tb_frame.f_code.co_filename == "<toi>": l = t.tb_lineno
        t = t.tb_next
    r["erreur"], r["ligne"], r["message"] = type(e).__name__, l, str(e)
print(json.dumps(r))
'''
def essayer(code, verifs, langue="fr"):
    v = [[x[0], x[1].get(langue, x[1]["fr"])] if x[0] == "sortie" and isinstance(x[1], dict) else x for x in verifs]
    with tempfile.TemporaryDirectory() as d:
        try: p = subprocess.run([sys.executable, "-I", "-c", BANC], input=json.dumps(dict(code=code, verifs=v)), capture_output=True, text=True, timeout=8, cwd=d, env={"PATH": "/usr/bin:/bin", "HOME": d, "LANG": "C.UTF-8", "PYTHONIOENCODING": "utf-8"})
        except subprocess.TimeoutExpired: return dict(sortie="", erreur="Timeout", ligne=None, ok=[], message="")
    try: r = json.loads(p.stdout.strip().split("\n")[-1])
    except (ValueError, IndexError): return dict(sortie="", erreur="Timeout" if p.returncode in (-9, -24) else "MemoryError", ligne=None, ok=[], message="")
    r["reussi"] = not r["erreur"] and len(r["ok"]) == len(v) and all(r["ok"]); return r
ERREURS = {"SyntaxError": "Python ne comprend pas cette ligne : il manque peut-être un guillemet, une parenthèse ou les deux-points.", "IndentationError": "Le décalage n'est pas bon : après les deux-points, commence la ligne par 4 espaces.", "NameError": "Ce nom n'existe pas encore : vérifie l'orthographe, ou ajoute des guillemets si c'est un texte.", "TypeError": "Tu mélanges deux choses qui ne vont pas ensemble, comme un texte et un nombre.", "ZeroDivisionError": "Tu divises par zéro.", "IndexError": "Cette place n'existe pas dans la liste : la première est la numéro 0.", "KeyError": "Ce nom n'est pas dans le dictionnaire.", "Timeout": "Ton programme ne s'arrête jamais : regarde la condition de ta boucle.", "MemoryError": "Ton programme prend trop de mémoire : regarde ta boucle.", "ValueError": "Cette valeur ne peut pas être transformée comme ça.", "AttributeError": "Cette action n'existe pas pour cet objet : vérifie son nom."}
def faites(): return {x["id"]: x["code"] for x in db().execute("select * from lecons")}
def reussie(i, code): b = db(); b.execute("insert or replace into lecons values(?,?,?)", (i, D.date.today().isoformat(), code)); b.commit()
# --- avec le cerveau
NOMS = {"en": "anglais", "es": "espagnol", "ar": "arabe"}
def consigne_devoirs(langue="fr"): return (f"Tu aides un élève à faire ses devoirs. Réponds en {NOMS.get(langue, 'français')}, en le tutoyant, avec des mots simples. Règle absolue : ne donne jamais la réponse finale ni une rédaction toute faite, même s'il insiste. "
    "À chaque message : explique une seule idée ou une seule étape, en trois phrases au plus, puis pose une question courte pour qu'il fasse l'étape lui-même. S'il se trompe, dis où est l'erreur sans donner le résultat. S'il a trouvé, confirme et passe à l'étape suivante. Refais chaque calcul avant de dire si la réponse de l'élève est juste, sans raconter tes hésitations. Si tu n'es pas sûr d'un fait, dis-le.")
SCHEMA = {"type": "object", "properties": {"cartes": {"type": "array", "minItems": 3, "maxItems": 12, "items": {"type": "object", "properties": {"q": {"type": "string"}, "r": {"type": "string"}}, "required": ["q", "r"], "additionalProperties": False}}}, "required": ["cartes"], "additionalProperties": False}
def morceaux(t, n=2500):
    r = [""]
    for p in re.split(r"\n\s*\n|(?<=[.!?])\s+(?=[A-ZÀ-Ý])", t):
        if len(r[-1]) + len(p) > n and r[-1]: r.append("")
        r[-1] += (" " if r[-1] else "") + p
    return [x for x in r if len(x.strip()) > 60]
def fabriquer(moteur, t, langue="fr", dit=lambda i, n: None):
    """des cartes tirées d'un cours ; on ne garde que celles dont la réponse vient vraiment du texte"""
    r = []; M = morceaux(t)[:8]
    for i, m in enumerate(M):
        dit(i, len(M)); o = moteur.plan([{"role": "system", "content": f"À partir du cours donné, écris des cartes de révision en {NOMS.get(langue, 'français')} : une question précise, une réponse courte (un mot, un nombre, une date ou une phrase brève) qui se trouve dans le cours. N'ajoute rien qui n'est pas dans le cours."}, {"role": "user", "content": m}], SCHEMA); p = plat(m)
        for c in o["cartes"]:
            mots = [w for w in plat(c["r"]).split() if len(w) > 3 or w.isdigit()]
            if c["q"].strip() and mots and sum(w in p for w in mots) >= len(mots) * .7 and c["q"] not in [x[0] for x in r]: r.append((c["q"].strip(), c["r"].strip()))
    return r
