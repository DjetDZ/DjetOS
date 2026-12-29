"""Le trésor : comprend les factures et les relevés de banque. Tout reste sur ce PC."""
import csv, datetime as D, hashlib, io, os, re, shutil, sqlite3, subprocess, unicodedata
H = os.path.expanduser("~"); BASE = f"{H}/.local/share/djetos/tresor.db"
def plat(t): t = unicodedata.normalize("NFD", t.lower().replace("œ", "oe").replace("’", "'")); return "".join(c for c in t if unicodedata.category(c) != "Mn")
MOIS = {m: i + 1 for i, g in enumerate("janvier janv january enero|fevrier fev february febrero|mars march marzo|avril avr april abril|mai may mayo|juin june junio|juillet juil july julio|aout august agosto|septembre sept september septiembre|octobre oct october octubre|novembre nov november noviembre|decembre dec december diciembre".split("|")) for m in g.split()}
# le premier motif trouvé décide ; utile pour le classement des papiers comme pour les dépenses
CATEGORIES = [("Salaire", r"bulletin de (?:paie|salaire)|fiche de paie|\bsalaire\b|\bpaie\b|net a payer avant impot|virement.*(?:interim|manpower|adecco|randstad|employeur)|nomina"),
 ("Impôts", r"impots?\b|dgfip|taxe (?:fonciere|d'habitation)|tresor public|finances publiques|\bcaf\b.*indu|urssaf"),
 ("Santé", r"\bcpam\b|assurance maladie|ameli|mutuelle|pharmacie|medecin|dentiste|docteur|\bdr\b|hopital|clinique|opticien|laboratoire|farmacia"),
 ("Énergie", r"\bedf\b|engie|total ?energies|electricite|gaz de|\beau\b|veolia|suez|eni\b|ekwateur|octopus energy|chauffage|fioul"),
 ("Téléphone et Internet", r"\borange\b|\bsfr\b|bouygues tel|free mobile|\bfree\b|sosh|\bred by|telecom|\bfibre\b|forfait mobile|movistar|vodafone"),
 ("Logement", r"\bloyer\b|quittance|syndic|copropriete|foncia|nexity|agence immobiliere|pret immobilier|alquiler"),
 ("Assurances", r"assurance|\bmaif\b|\bmacif\b|\baxa\b|groupama|matmut|\bmma\b|allianz|\bgmf\b|direct assurance|seguro"),
 ("Voiture et transports", r"carburant|station|total access|\bshell\b|\besso\b|\bavia\b|peage|autoroute|\baprr\b|\bsncf\b|garage|norauto|feu vert|speedy|controle technique|carte grise|parking|\buber\b(?! eats)|blablacar|optymo|gasolina"),
 ("Courses", r"carrefour|leclerc|e\.leclerc|auchan|intermarche|\blidl\b|\baldi\b|super u|hyper u|\bu express|casino|monoprix|franprix|cora\b|colruyt|picard|boulangerie|boucherie|biocoop|mercadona"),
 ("Restaurants", r"restaurant|mcdonald|mc do|burger|kebab|pizza|uber eats|deliveroo|just eat|\bkfc\b|quick\b|brasserie|\bcafe\b|starbucks|subway"),
 ("Abonnements", r"netflix|spotify|deezer|disney|canal ?\+|prime video|amazon prime|youtube premium|apple\.com|icloud|google one|microsoft 365|playstation plus|xbox game|crunchyroll|basic.?fit|fitness|salle de sport"),
 ("Achats", r"amazon|cdiscount|fnac|darty|boulanger\b|ikea|leroy merlin|castorama|brico|decathlon|zara|h ?& ?m|kiabi|vinted|aliexpress|temu|shein|action\b|garantie|bon de commande|facture"),
 ("Retraits", r"retrait|\bdab\b|cash withdrawal|cajero"), ("Virements", r"virement|\bvir\b|transfert|transferencia|lydia|paypal")]
def categorie(t, defaut="Autres"):
    p = plat(t); return next((n for n, m in CATEGORIES if re.search(m, p)), defaut)
def montant(s):
    """« 1 234,56 », « 1.234,56 » ou « 1,234.56 » en nombre"""
    s = re.sub(r"[^\d,.\-+]", "", s.replace("\u2212", "-"))
    if not re.search(r"\d", s): return None
    d = max(s.rfind(","), s.rfind("."))
    if d >= 0 and len(s) - d - 1 in (1, 2): s = re.sub(r"[,.]", "", s[:d]) + "." + s[d + 1:]
    else: s = re.sub(r"[,.]", "", s)
    try: return float(s)
    except ValueError: return None
N = r"(?:\d{1,3}(?:[ .,\u00a0\u202f]\d{3})+[,.]\d{2}|\d+[,.]\d{2})(?!\d)"
def dates(p):
    """(position, date) de toutes les dates du texte"""
    r = []
    for m in re.finditer(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d{2})\b", p): r.append((m.start(), m[1], m[2], m[3]))
    for m in re.finditer(r"\b(\d{4})-(\d\d)-(\d\d)\b", p): r.append((m.start(), m[3], m[2], m[1]))
    for m in re.finditer(r"\b(\d{1,2})(?:er)? (?:de )?(" + "|".join(sorted(MOIS, key=len, reverse=True)) + r")\.? (?:de )?(\d{4})\b", p): r.append((m.start(), m[1], MOIS[m[2]], m[3]))
    o = []
    for i, j, m, a in r:
        try: o.append((i, D.date(int(a) + (2000 if int(a) < 100 else 0), int(m), int(j))))
        except ValueError: pass
    return sorted(o)
def lire_papier(texte, nom="", aujourdhui=None):
    """émetteur, date, montant, échéance et catégorie d'une facture ou d'un courrier ; ce qui manque vaut None"""
    n = aujourdhui or D.date.today(); p = plat(texte); L = [l.strip() for l in texte.split("\n") if l.strip()]
    v = []   # montants, notés selon les mots qui les précèdent
    for m in re.finditer(rf"(?<![\d,.])({N})(?![\d])\s*(€|eur\b|euros?\b)?|(?:€|\$|£) ?({N})", p):
        x = montant(m[1] or m[3]); a = p[max(0, m.start() - 70):m.start()]; a = a[a.rfind("\n") + 1:] if a.count("\n") and len(a[a.rfind("\n") + 1:].strip()) > 3 else a; s = 1 if m[2] or m[3] else 0
        if re.search(r"(?:total|montant|somme|net) (?:ttc|a payer|a regler|du|preleve|total)|total ttc|net a payer|a payer|sera preleve|amount due|total due|importe total|total a pagar", a): s += 5
        elif re.search(r"\btotal\b|\bmontant\b", a): s += 2
        if re.search(r"\bht\b|hors taxe|\btva\b|sous.?total|remise|acompte|capital|solde precedent|deja (?:regle|paye)|avant impot", a): s -= 4
        if x: v.append((s, x, m.start()))
    m = max(v, key=lambda x: (x[0], x[1])) if v else None; total = m[1] if m and m[0] > 0 else None
    T = dates(p); ech = dat = None
    for i, d in T:
        a = p[max(0, i - 60):i]
        if not ech and re.search(r"echeance|avant le|au plus tard|a regler|date limite|preleve(?:ment)?\b.{0,25}|due (?:date|by)|payable|vencimiento", a) and abs((d - n).days) < 800: ech = d
        elif not dat and re.search(r"\bdate\b|\ble\s*$|facture du|emise? le|du\s*$|fecha", a): dat = d
    dat = dat or next((d for _, d in T if d != ech and d <= n + D.timedelta(3) and (n - d).days < 3650), None) or None
    # émetteur : une marque connue, sinon la première ligne qui ressemble à un nom
    q = next((x for x in ("EDF", "Engie", "TotalEnergies", "Veolia", "Orange", "SFR", "Bouygues Telecom", "Free", "Sosh", "MAIF", "MACIF", "AXA", "Groupama", "Matmut", "Allianz", "Amazon", "Cdiscount", "Fnac", "Darty", "Ikea", "Decathlon", "Leroy Merlin", "Castorama", "Netflix", "Spotify", "SNCF", "CPAM", "URSSAF", "Direction générale des Finances publiques", "Octopus Energy", "Carrefour", "Boulanger") if re.search(rf"\b{re.escape(plat(x))}\b", p[:1500] if x != "Free" else p[:300])), None)
    if not q:
        for l in L[:8]:
            if 2 < len(l) < 45 and re.search(r"[A-Za-zÀ-ÿ]{3}", l) and not re.search(r"facture|invoice|\bdate\b|page|client|monsieur|madame|\d{5}|tel|@|www|n°|reference|bulletin|quittance|avis d", plat(l)): q = l.strip(" -:•"); break
    c = categorie(p[:3000], "Autres"); q = "Impôts" if q and q.startswith("Direction g") else q
    return dict(emetteur=q or os.path.splitext(nom)[0][:40] or "?", date=dat, montant=total, echeance=ech if ech and (not dat or ech >= dat) else None, categorie=c, garantie=bool(re.search(r"garantie|warranty|garantia", p)))
def db():
    os.makedirs(os.path.dirname(BASE), mode=0o700, exist_ok=True); b = sqlite3.connect(BASE); b.row_factory = sqlite3.Row
    b.executescript("""create table if not exists papiers(id integer primary key, fichier text, emetteur text, date text, montant real, echeance text, categorie text, paye integer default 0, texte text, empreinte text unique, ajoute text);
      create table if not exists operations(id integer primary key, date text, libelle text, montant real, categorie text, cle text unique);
      create table if not exists regles(motif text primary key, categorie text);"""); os.chmod(BASE, 0o600); return b
def dossier():
    try: d = subprocess.run(["xdg-user-dir", "DOCUMENTS"], capture_output=True, text=True).stdout.strip()
    except OSError: d = ""
    return os.path.join(d if d and os.path.realpath(d) != os.path.realpath(H) else f"{H}/Documents", "Papiers")
def ranger(f, i, texte=""):
    """copie le papier dans Documents/Papiers/Année/Catégorie, sous un nom clair ; l'original ne bouge pas. Rend l'identifiant, ou None s'il est déjà là"""
    h = hashlib.sha256(open(f, "rb").read()).hexdigest(); b = db()
    if b.execute("select 1 from papiers where empreinte=?", (h,)).fetchone(): return None
    d = i["date"] or D.date.today(); net = lambda s: re.sub(r"[/\\:*?\"<>|\0\n]", " ", s).strip(" .")[:60] or "Papier"
    r = os.path.join(dossier(), str(d.year), net(i["categorie"])); os.makedirs(r, exist_ok=True); n = f"{d:%Y-%m-%d} {net(i['emetteur'])}" + (f" {i['montant']:.2f} €".replace(".", ",") if i["montant"] else ""); e = os.path.splitext(f)[1].lower(); c = os.path.join(r, n + e); k = 2
    while os.path.exists(c): c = os.path.join(r, f"{n} ({k}){e}"); k += 1
    shutil.copy2(f, c); x = b.execute("insert into papiers(fichier,emetteur,date,montant,echeance,categorie,texte,empreinte,ajoute) values(?,?,?,?,?,?,?,?,?)", (c, i["emetteur"], d.isoformat(), i["montant"], i["echeance"].isoformat() if i["echeance"] else None, i["categorie"], texte[:20000], h, D.date.today().isoformat())).lastrowid; b.commit(); return x
def cherche_papiers(q=""):
    m = plat(q).split(); return [dict(x) for x in db().execute("select * from papiers order by date desc, id desc") if all(w in plat(f"{x['emetteur']} {x['categorie']} {x['date']} {x['montant'] or ''} {x['texte']}") for w in m)]
def a_payer(jours=60):
    l = (D.date.today() + D.timedelta(jours)).isoformat(); return [dict(x) for x in db().execute("select * from papiers where paye=0 and echeance is not null and echeance<=? and montant is not null order by echeance", (l,))]
def payer(i, oui=True): b = db(); b.execute("update papiers set paye=? where id=?", (int(oui), i)); b.commit()
def oublier(i): b = db(); b.execute("delete from papiers where id=?", (i,)); b.commit()
# --- relevés de banque
class Illisible(Exception): pass
def decode(o):
    for e in ("utf-8-sig", "cp1252"):
        try: return o.decode(e)
        except UnicodeDecodeError: pass
    return o.decode("latin-1")
def une_date(s):
    s = s.strip().strip('"')
    for f in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y", "%Y%m%d", "%d-%m-%y", "%Y/%m/%d"):
        try: return D.datetime.strptime(s[:10], f).date()
        except ValueError: pass
def lire_releve(octets):
    """[(date, libellé, montant)] d'un fichier CSV, OFX ou QIF exporté par la banque"""
    t = decode(octets)
    if "<STMTTRN>" in t.upper():
        r = []
        for b in re.split(r"(?i)<STMTTRN>", t)[1:]:
            g = lambda k: (re.search(rf"(?i)<{k}>([^<\r\n]*)", b) or [0, ""])[1].strip()
            d, m = une_date(g("DTPOSTED")[:8]), montant(g("TRNAMT"))
            if d and m is not None: r.append((d, " ".join(dict.fromkeys(x for x in (g("NAME"), g("MEMO")) if x)) or "?", m))
        if r: return r
    if re.match(r"\s*!Type:", t):
        r = []
        for b in t.split("^"):
            c = {l[0]: l[1:].strip() for l in b.strip().split("\n") if l and l[0] in "DTPM"}; d = une_date(c.get("D", "")); m = montant(c.get("T", ""))
            if d and m is not None: r.append((d, c.get("P") or c.get("M") or "?", m))
        if r: return r
    sep = max(";\t,|", key=lambda s: sum(min(l.count(s), 12) for l in t.split("\n")[:30])); L = [x for x in csv.reader(io.StringIO(t), delimiter=sep) if any(c.strip() for c in x)]; tete = None
    for i, l in enumerate(L[:25]):
        p = [plat(c).strip() for c in l]
        if any(re.search(r"\bdate|fecha", c) for c in p) and any(re.search(r"montant|debit|credit|amount|importe|valeur", c) for c in p): tete = i; break
    if tete is None: raise Illisible
    p = [plat(c).strip() for c in L[tete]]; col = lambda m, sauf=r"$^": next((i for i, c in enumerate(p) if re.search(m, c) and not re.search(sauf, c)), None)
    d = col(r"date (?:de l'|d')?(?:operation|compta)|^date$|^dateop"); d = d if d is not None else col(r"date|fecha"); deb, cre = col(r"debit"), col(r"credit"); mt = col(r"montant|amount|importe|valeur", r"date|devise|solde") if deb is None or cre is None or deb == cre else None
    lib = [i for i, c in enumerate(p) if re.search(r"libelle|description|detail|label|intitule|concepto|tiers|beneficiaire|nom", c) and not re.search(r"categorie|compte", c)] or [i for i in range(len(p)) if i not in (d, deb, cre, mt)][:1]; r = []
    for l in L[tete + 1:]:
        if len(l) <= max(x for x in (d, deb, cre, mt) if x is not None): continue
        j = une_date(l[d])
        if not j: continue
        if mt is not None: m = montant(l[mt])
        else: x, y = montant(l[deb]), montant(l[cre]); m = -abs(x) if x else y
        if m is None: continue
        q = max((re.sub(r"\s+", " ", l[i]).strip() for i in lib if i < len(l)), key=len, default=""); r.append((j, q or "?", m))
    if not r: raise Illisible
    return r
def importer(ops):
    """ajoute les opérations nouvelles ; un relevé importé deux fois ne compte qu'une fois"""
    b = db(); n = 0; vu = {}; regles = [(x["motif"], x["categorie"]) for x in b.execute("select * from regles")]
    for d, l, m in ops:
        k = (d.isoformat(), plat(l), round(m, 2)); vu[k] = vu.get(k, 0) + 1; cle = hashlib.sha256(repr((*k, vu[k])).encode()).hexdigest(); c = next((c for r, c in regles if r == marchand(l)), None) or categorie(l)
        if c == "Autres" and m > 0: c = "Revenus"
        n += b.execute("insert or ignore into operations(date,libelle,montant,categorie,cle) values(?,?,?,?,?)", (d.isoformat(), l, m, c, cle)).rowcount
    b.commit(); return n
def marchand(l):
    """le nom utile d'un libellé de banque : sans date, numéro de carte ni référence"""
    p = re.sub(r"\.(?:com|fr|net|eu)\b", "", plat(l)); p = re.sub(r"\b(?:paiement|achat|cb|carte|psc|prlv|prelevement|sepa|virement|vir|recu|inst|de|du|le|par|mandat|ref|web|fr|facture|europeen|core|recurrent)\b|\*+|\b\d[\d/.:x-]*\b|\b[a-z]*\d\w*\b", " ", p); return " ".join(p.split()[:3]) or plat(l)[:30]
def classer(i, c):
    """change la catégorie d'une opération, et de toutes celles du même marchand"""
    b = db(); m = marchand(b.execute("select libelle from operations where id=?", (i,)).fetchone()[0]); b.execute("insert or replace into regles values(?,?)", (m, c)); n = 0
    for x in b.execute("select id, libelle from operations").fetchall():
        if marchand(x["libelle"]) == m: b.execute("update operations set categorie=? where id=?", (c, x["id"])); n += 1
    b.commit(); return n
def mois_connus(): return [x[0] for x in db().execute("select distinct substr(date,1,7) m from operations order by m desc")]
def bilan(m):
    """revenus, dépenses et détail par catégorie d'un mois « 2026-12 » ; les virements entre ses comptes restent visibles à part"""
    o = [dict(x) for x in db().execute("select * from operations where substr(date,1,7)=? order by date desc, id desc", (m,))]; c = {}
    for x in o:
        if x["montant"] < 0: c[x["categorie"]] = c.get(x["categorie"], 0) - x["montant"]
    return dict(entrees=sum(x["montant"] for x in o if x["montant"] > 0), sorties=-sum(x["montant"] for x in o if x["montant"] < 0), categories=sorted(c.items(), key=lambda x: -x[1]), operations=o)
def abonnements():
    """dépenses qui reviennent chaque mois : nom, dernier montant, ancien montant s'il a augmenté, prochaine date"""
    g = {}
    for x in db().execute("select * from operations where montant<0 order by date"): g.setdefault(marchand(x["libelle"]), []).append((D.date.fromisoformat(x["date"]), -x["montant"], x["libelle"], x["categorie"]))
    r = []; fin = max((l[-1][0] for l in g.values()), default=None)
    for k, l in g.items():
        if len(l) < 3: continue
        e = [(b[0] - a[0]).days for a, b in zip(l, l[1:])]; q = [x for x in e[-6:] if 25 <= x <= 36]
        if len(q) < max(2, len(e[-6:]) - 1) or (fin - l[-1][0]).days > 45: continue
        m = [x[1] for x in l]; ref = sorted(m)[len(m) // 2]
        if any(abs(x - ref) > ref * .35 + 1 for x in m[-4:]) or l[-1][3] in ("Courses", "Restaurants", "Retraits", "Voiture et transports"): continue
        r.append(dict(nom=k.title(), montant=m[-1], avant=m[-2] if m[-1] > m[-2] * 1.02 + .01 else None, prochain=l[-1][0] + D.timedelta(30), categorie=l[-1][3]))
    return sorted(r, key=lambda x: -x["montant"])
