"""L'étincelle : une phrase devient une petite application. Aucun code n'est écrit ni exécuté : le cerveau remplit une fiche,
DjetOS vérifie la fiche puis assemble des pièces sûres. Une application fabriquée ne peut lire ni tes fichiers ni Internet."""
import ast, csv, datetime as D, json, math, operator, os, re, unicodedata
D_ = os.path.expanduser("~/.local/share/djetos/etincelles"); BUREAU = os.path.expanduser("~/.local/share/applications")
class Erreur(Exception): pass
GENRES = {"suivi": "un carnet où l'on ajoute des lignes avec des colonnes (dépenses, entraînements, lectures, stock, contacts, notes d'école…), avec totaux et moyennes",
 "calcul": "une calculatrice spécialisée : on remplit quelques cases, le résultat s'affiche (partage d'addition, consommation d'essence, prix de revient, conversion…)",
 "compteur": "des compteurs avec des boutons plus et moins (scores d'une partie, verres d'eau, répétitions…)", "minuteur": "une suite d'étapes chronométrées (sport par intervalles, cuisson, méthode de travail…)",
 "tirage": "tirer au sort dans une liste ou former des équipes (qui commence, idée de repas, groupes…)", "cases": "une liste de choses à cocher, qui peut se vider chaque jour ou chaque semaine (routine, valise, courses, ménage…)"}
_t = {"type": "string"}; _o = lambda p, q=None: {"type": "object", "properties": p, "required": list(q or p), "additionalProperties": False}; _l = lambda i, a=1, b=10: {"type": "array", "minItems": a, "maxItems": b, "items": i}; _id = {"type": "string", "pattern": "^[a-z][a-z_]{0,18}$"}
CHOIX = _o({"genre": {"type": "string", "enum": list(GENRES)}, "titre": _t})
SCHEMAS = {
 "suivi": _o({"champs": _l(_o({"id": _id, "nom": _t, "type": {"type": "string", "enum": ["texte", "nombre", "date", "choix", "oui_non"]}, "options": {"type": "array", "maxItems": 10, "items": _t}, "unite": _t}), 1, 7), "calculs": _l(_o({"nom": _t, "formule": _t, "unite": _t}), 0, 2), "bilans": _l(_o({"nom": _t, "operation": {"type": "string", "enum": ["somme", "moyenne", "nombre", "maximum", "minimum"]}, "champ": _t}), 0, 4)}),
 "calcul": _o({"champs": _l(_o({"id": _id, "nom": _t, "unite": _t, "depart": {"type": "number"}}), 1, 7), "resultats": _l(_o({"nom": _t, "formule": _t, "unite": _t}), 1, 5)}),
 "compteur": _o({"compteurs": _l(_o({"nom": _t, "pas": {"type": "number"}, "objectif": {"type": "number"}}), 1, 8)}),
 "minuteur": _o({"etapes": _l(_o({"nom": _t, "secondes": {"type": "integer"}}), 1, 12), "tours": {"type": "integer"}}),
 "tirage": _o({"elements": _l(_t, 2, 30), "mode": {"type": "string", "enum": ["un_seul", "equipes"]}, "equipes": {"type": "integer"}}),
 "cases": _o({"cases": _l(_t, 1, 25), "remise": {"type": "string", "enum": ["jamais", "chaque_jour", "chaque_semaine"]}})}
AIDES = {"suivi": "champs : les colonnes à remplir (id en minuscules sans accent, options seulement pour le type choix, unite vide si inutile). Mets une date en premier si ça s'y prête. calculs : colonnes calculées à partir des id des champs nombre (ex : prix * quantite), vide si inutile. bilans : chiffres affichés en haut, champ = id d'un champ nombre ou nom d'un calcul.",
 "calcul": "champs : les cases de nombres à remplir, avec une valeur de départ réaliste. resultats : formules avec les id des champs, + - * / ** ( ) et round, min, max, sqrt. Un pourcentage se divise par 100.", "compteur": "un compteur par chose ou par personne ; pas = de combien on avance à chaque appui ; objectif = 0 s'il n'y en a pas.",
 "minuteur": "etapes dans l'ordre, durée en secondes (1 minute = 60) ; tours = combien de fois on répète la suite.", "tirage": "elements : ce qu'on tire ; si l'utilisateur ne donne pas la liste, propose des exemples ; pour des équipes sans noms donnés, mets Joueur 1, Joueur 2, etc. equipes = nombre d'équipes, 2 par défaut.", "cases": "cases : les choses à cocher, courtes ; remise = quand la liste se vide."}
# --- formules : seulement des nombres et quelques opérations
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos, ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge, ast.Eq: operator.eq, ast.NotEq: operator.ne}
FN = {"round": round, "min": min, "max": max, "abs": abs, "sqrt": math.sqrt, "ceil": math.ceil, "floor": math.floor}
def calcule(f, noms):
    def v(n):
        if isinstance(n, ast.Expression): return v(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool): return n.value
        if isinstance(n, ast.Name) and n.id in noms: return noms[n.id]
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            a, b = v(n.left), v(n.right)
            if isinstance(n.op, ast.Pow) and (abs(b) > 100 or abs(a) > 1e6): raise Erreur("trop grand")
            return OPS[type(n.op)](a, b)
        if isinstance(n, ast.UnaryOp) and type(n.op) in OPS: return OPS[type(n.op)](v(n.operand))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FN and not n.keywords and 1 <= len(n.args) <= 8: return FN[n.func.id](*(v(x) for x in n.args))
        if isinstance(n, ast.IfExp): return v(n.body) if v(n.test) else v(n.orelse)
        if isinstance(n, ast.Compare) and len(n.ops) == 1 and type(n.ops[0]) in OPS: return OPS[type(n.ops[0])](v(n.left), v(n.comparators[0]))
        raise Erreur("formule")
    if len(f) > 300: raise Erreur("formule")
    try: r = v(ast.parse(f.strip().replace("×", "*").replace("÷", "/").replace("^", "**").replace(",", ".") if "(" not in f else f.strip().replace("×", "*").replace("÷", "/").replace("^", "**"), mode="eval"))
    except (SyntaxError, ValueError, OverflowError, TypeError, RecursionError, MemoryError) as e: raise Erreur("formule") from e
    except ZeroDivisionError: return None
    return r if isinstance(r, (int, float)) and math.isfinite(r) else None
def ident(t): t = "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn"); t = re.sub(r"[^a-z]+", "_", t).strip("_")[:18]; return t or "x"
def court(t, n=60): return re.sub(r"\s+", " ", str(t)).strip()[:n]
def verifie(s):
    """répare ce qui peut l'être dans une fiche et refuse le reste"""
    g = s.get("genre")
    if g not in GENRES: raise Erreur("genre")
    r = dict(genre=g, titre=court(s.get("titre") or "Mon application", 40))
    if g in ("suivi", "calcul"):
        C, vus, alias = [], set(), {}
        for c in s.get("champs", [])[:7]:
            i = ident(c.get("id") or c.get("nom", "")); b = i; k = 2
            while i in vus or i in FN: i = b[:16] + "abcdefghij"[k % 10]; k += 1
            vus.add(i); n = court(c.get("nom") or i, 30); alias[ident(n)] = i; alias[ident(c.get("id", ""))] = i; x = dict(id=i, nom=n[:1].upper() + n[1:], unite=court(c.get("unite", ""), 8))
            if g == "calcul": x["depart"] = float(c.get("depart") or 0)
            else:
                x["type"] = c.get("type") if c.get("type") in ("texte", "nombre", "date", "choix", "oui_non") else "texte"; o = list(dict.fromkeys(court(y, 30) for y in c.get("options", []) if court(y)))
                if x["type"] == "choix" and len(o) < 2: x["type"] = "texte"
                if x["type"] == "choix": x["options"] = o
            C.append(x)
        if not C: raise Erreur("champs")
        r["champs"] = C; N = {c["id"]: 2.0 for c in C if g == "calcul" or c["type"] == "nombre"}; F = []
        for f in s.get("resultats" if g == "calcul" else "calculs", []):
            t = re.sub(r"[A-Za-zÀ-ÿ_]+", lambda m: m[0] if m[0] in N or m[0] in FN or m[0] in ("if", "else") else alias.get(ident(m[0]), m[0]), f.get("formule", "")); t = re.sub(r"^\s*\w+\s*=(?!=)", "", t); t = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"(\1/100)", t)
            try: calcule(t, N)
            except Erreur: continue
            if not any(re.search(rf"\b{i}\b", t) for i in N): continue   # un résultat qui ne dépend de rien n'en est pas un
            P = {i: 3.7 + 2.3 * k for k, i in enumerate(N)}
            if g == "suivi" and calcule(t, P) in P.values(): continue   # une colonne qui recopie l'autre
            F.append(dict(nom=court(f.get("nom") or "Résultat", 30), formule=t, unite=court(f.get("unite", ""), 8)))
            if g == "calcul": N.setdefault(ident(f.get("nom", "")), 2.0); F[-1]["id"] = ident(f.get("nom", ""))
        if g == "calcul":
            if not F: raise Erreur("formule")
            r["resultats"] = F
        else:
            r["calculs"] = F; ok = {c["id"] for c in C if c["type"] == "nombre"} | {f["nom"] for f in F}; r["bilans"] = []
            for b in s.get("bilans", []):
                q = b.get("champ", ""); q = q if q in ok else alias.get(ident(q), next((f["nom"] for f in F if ident(f["nom"]) == ident(q)), q))
                if b.get("operation") == "nombre" or q in ok: r["bilans"].append(dict(nom=court(b.get("nom") or q, 30), operation=b["operation"], champ=q))
    elif g == "compteur": r["compteurs"] = [dict(nom=court(c.get("nom") or "Compteur", 30), pas=c.get("pas") or 1, objectif=max(0, c.get("objectif") or 0)) for c in s.get("compteurs", [])[:8]]
    elif g == "minuteur": r["etapes"] = [dict(nom=court(e.get("nom") or "Étape", 30), secondes=max(1, min(14400, int(e.get("secondes") or 60)))) for e in s.get("etapes", [])[:12]]; r["tours"] = max(1, min(99, int(s.get("tours") or 1)))
    elif g == "tirage": r["elements"] = list(dict.fromkeys(court(x, 60) for x in s.get("elements", []) if court(x))); r["mode"] = "equipes" if s.get("mode") == "equipes" else "un_seul"; r["equipes"] = max(2, min(12, int(s.get("equipes") or 2)))
    elif g == "cases": r["cases"] = list(dict.fromkeys(court(x) for x in s.get("cases", []) if court(x))); r["remise"] = s.get("remise") if s.get("remise") in ("chaque_jour", "chaque_semaine") else "jamais"
    if not next(v for k, v in r.items() if k in ("champs", "compteurs", "etapes", "elements", "cases")): raise Erreur("vide")
    return r
from djet_langue import NOMS
def imaginer(m, texte, langue="fr", avant=None, genre=None):
    """demande au cerveau de remplir la fiche, en deux petites questions plutôt qu'une grande"""
    l = NOMS.get(langue, "français")
    if avant: g, titre = avant["genre"], avant["titre"]
    else:
        o = m.plan([{"role": "system", "content": "Choisis le genre d'application qui répond le mieux à la demande, et un titre court en " + l + ".\n" + "\n".join(f"- {k} : {v}" for k, v in GENRES.items()) + "\nS'il veut noter, garder ou suivre quelque chose dans le temps, c'est suivi. calcul donne un résultat tout de suite et ne garde rien."}, {"role": "user", "content": texte}], CHOIX); g, titre = genre or o["genre"], o["titre"]
    q = f"Tu remplis la fiche d'une petite application : {GENRES[g]}. Écris les noms en {l}. {AIDES[g]} Mets seulement ce qui est utile à la demande, n'invente pas de fonction en plus."
    if avant: q += " Voici la fiche actuelle, garde tout ce que la demande ne change pas, avec les mêmes id : " + json.dumps({k: v for k, v in avant.items() if k in SCHEMAS[g]["properties"]}, ensure_ascii=False)
    e = None
    for k in range(2):
        s = m.plan([{"role": "system", "content": q + (" Attention, la formule précédente était fausse : n'utilise que les id des champs." if e else "")}, {"role": "user", "content": texte}], SCHEMAS[g])
        try: return verifie({**s, "genre": g, "titre": titre})
        except Erreur as x: e = x
    raise e
# --- les applications fabriquées
def chemin(i): return os.path.join(D_, re.sub(r"[^a-z0-9_-]", "", i) + ".json")
def lire(i):
    try: return json.load(open(chemin(i), encoding="utf-8"))
    except (OSError, ValueError): return None
def ecrire(i, x): os.makedirs(D_, mode=0o700, exist_ok=True); json.dump(x, open(chemin(i) + ".n", "w", encoding="utf-8"), ensure_ascii=False); os.replace(chemin(i) + ".n", chemin(i))
def toutes(): return sorted(({"i": f[:-5], **lire(f[:-5])} for f in (os.listdir(D_) if os.path.isdir(D_) else []) if f.endswith(".json") and lire(f[:-5])), key=lambda x: x["fiche"]["titre"].lower())
ICONES = {"suivi": "x-office-spreadsheet", "calcul": "accessories-calculator", "compteur": "list-add", "minuteur": "alarm-clock", "tirage": "games-config-options", "cases": "emblem-default"}
def creer(s, demande=""):
    b = ident(s["titre"]); i = b; k = 2
    while os.path.exists(chemin(i)): i = f"{b}-{k}"; k += 1
    ecrire(i, dict(fiche=s, demande=demande, donnees={}, cree=D.date.today().isoformat())); os.makedirs(BUREAU, exist_ok=True); t = re.sub(r"[\r\n\\]", " ", s["titre"])
    open(f"{BUREAU}/djet-etincelle-{i}.desktop", "w", encoding="utf-8").write(f"[Desktop Entry]\nType=Application\nName={t}\nComment=Fabriquée avec L’étincelle\nExec=/usr/local/bin/djet-etincelle --ouvrir {i}\nIcon={ICONES[s['genre']]}\nCategories=Utility;\n"); return i
def effacer(i):
    for f in (chemin(i), f"{BUREAU}/djet-etincelle-{re.sub(r'[^a-z0-9_-]', '', i)}.desktop"):
        try: os.remove(f)
        except OSError: pass
def modifier(i, s):
    """nouvelle fiche, mêmes données : une colonne gardée garde son contenu"""
    x = lire(i); av = x["fiche"]
    for k in ("cases", "elements"):   # la nouvelle liste, plus ce que l'utilisateur avait ajouté lui-même
        if k in x["donnees"]: x["donnees"][k] = s.get(k, []) + [y for y in x["donnees"][k] if y not in av.get(k, []) and y not in s.get(k, [])]
    x["fiche"] = s; ecrire(i, x)
# --- calculs des carnets
def nombre(t):
    t = re.sub(r"[^\d,.\-]", "", str(t)).replace(",", ".")
    try: return float(t)
    except ValueError: return None
def ligne(s, l): N = {c["id"]: nombre(l.get(c["id"], "")) or 0 for c in s["champs"] if c["type"] == "nombre"}; return {f["nom"]: calcule(f["formule"], N) for f in s["calculs"]}
def bilans(s, L):
    r = []
    for b in s["bilans"]:
        V = [v for v in ((ligne(s, l).get(b["champ"]) if any(f["nom"] == b["champ"] for f in s["calculs"]) else nombre(l.get(b["champ"], ""))) for l in L) if v is not None]; o = b["operation"]
        u = next((c["unite"] for c in s["champs"] + [dict(id=f["nom"], unite=f["unite"]) for f in s["calculs"]] if c["id"] == b["champ"]), "") if o != "nombre" else ""
        r.append((b["nom"], len(L) if o == "nombre" else sum(V) if o == "somme" else None if not V else sum(V) / len(V) if o == "moyenne" else max(V) if o == "maximum" else min(V), u))
    return r
def resultats(s, N):
    r = []; N = dict(N)
    for f in s["resultats"]:
        try: v = calcule(f["formule"], N)
        except Erreur: v = None
        r.append((f["nom"], v, f["unite"])); N.setdefault(f["id"], v or 0)
    return r
def propre(v): return "—" if v is None else f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",") if abs(v) < 1e12 else f"{v:.3g}"
def exporter(s, L, f):
    with open(f, "w", encoding="utf-8-sig", newline="") as o:
        w = csv.writer(o, delimiter=";"); w.writerow([c["nom"] for c in s["champs"]] + [c["nom"] for c in s["calculs"]])
        for l in L: k = ligne(s, l); w.writerow([l.get(c["id"], "") for c in s["champs"]] + [propre(k[c["nom"]]) for c in s["calculs"]])
def a_vider(remise, jour, auj=None):
    a = auj or D.date.today()
    if remise == "jamais" or not jour: return False
    j = D.date.fromisoformat(jour); return j != a if remise == "chaque_jour" else j.isocalendar()[:2] != a.isocalendar()[:2]
def dans_la_langue(m, tr):
    """un modèle avec ses noms traduits ; les identifiants et les formules ne bougent pas"""
    f = lambda x: {k: tr(v) if k in ("nom", "titre") else [tr(e) if isinstance(e, str) else f(e) for e in v] if isinstance(v, list) else v for k, v in x.items()}
    return f(m)
MODELES = [dict(genre="suivi", titre="Mes dépenses", champs=[dict(id="jour", nom="Date", type="date"), dict(id="quoi", nom="Quoi", type="texte"), dict(id="montant", nom="Montant", type="nombre", unite="€")], bilans=[dict(nom="Total", operation="somme", champ="montant")]),
 dict(genre="calcul", titre="Partage de l'addition", champs=[dict(id="total", nom="Total", unite="€", depart=60), dict(id="personnes", nom="Personnes", unite="", depart=4)], resultats=[dict(nom="Chacun paie", formule="total / personnes", unite="€")]),
 dict(genre="minuteur", titre="Travail et pauses", etapes=[dict(nom="Travail", secondes=1500), dict(nom="Pause", secondes=300)], tours=4), dict(genre="compteur", titre="Scores", compteurs=[dict(nom="Équipe A", pas=1), dict(nom="Équipe B", pas=1)]),
 dict(genre="tirage", titre="Tirage au sort", elements=["Pile", "Face"], mode="un_seul"), dict(genre="cases", titre="Ma valise", cases=["Brosse à dents", "Chargeur", "Papiers", "Pull"], remise="jamais")]
