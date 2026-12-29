"""Comprend une date écrite comme on la dit : « dentiste demain à 14h30 », « judo tous les mardis à 18h »."""
import datetime as D, re, unicodedata
def plat(t): t = unicodedata.normalize("NFD", t.lower().replace("’", "'").replace("œ", "oe")); return "".join(c for c in t if unicodedata.category(c) != "Mn")
W = lambda s: {m: i for i, g in enumerate(s.split("|")) for m in g.split()}
JOURS = {**W("lundi monday lunes|mardi tuesday martes|mercredi wednesday miercoles|jeudi thursday jueves|vendredi friday viernes|samedi saturday sabado|dimanche sunday domingo")}
MOIS = {m: i + 1 for m, i in W("janvier janv january jan enero|fevrier fev february feb febrero|mars march marzo|avril avr april apr abril|mai may mayo|juin june junio|juillet juil july julio|aout august aug agosto|septembre sept september sep septiembre|octobre oct october octubre|novembre nov november noviembre|decembre dec december diciembre").items()}
UN = dict(zip("zero un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize".split(), range(17))) | {"une": 1, "premier": 1, "vingt": 20, "trente": 30, "quarante": 40, "cinquante": 50}
def chiffres(t):
    """« quatorze heures trente » devient « 14 heures 30 » (commande vocale)"""
    r, m = [], t.split(" "); i = 0
    while i < len(m):
        x = m[i].strip(",.;"); suite = m[i + 1] if i + 1 < len(m) else ""; dizaine = x in ("vingt", "trente", "quarante", "cinquante", "dix")
        if x in UN and (dizaine or len(x) > 3 or re.match(r"heure|h$|minute|jour|semaine|mois|" + "|".join(MOIS), suite)):
            v = UN[x]
            if dizaine:
                k = i + 1 + (suite == "et" and i + 2 < len(m)); y = m[k].strip(",.;") if k < len(m) else ""
                if y in UN and 0 < UN[y] < 10: v += UN[y]; i = k
            r.append(str(v))
        else: r.append(m[i])
        i += 1
    return " ".join(r)
class Incompris(Exception): pass
def lire(texte, maintenant=None):
    """rend titre, debut, fin, journee (sans heure), repete ("" ou règle RRULE)"""
    n = maintenant or D.datetime.now(); brut = re.sub(r"\s+", " ", texte.replace("’", "'").replace("œ", "oe").replace("Œ", "Oe")).strip(); t = plat(chiffres(plat(brut))); pris = []
    # le titre garde ses accents : on travaille sur le texte sans accent, puis on reporte les coupes quand les longueurs correspondent
    garde = list(chiffres(brut) if len(chiffres(brut)) == len(t) else t); aujourdhui = n.date(); jour = None; repete = ""; duree = None; fin_h = None; jour_fin = None
    def cherche(motif):
        m = re.search(motif, t2())
        if m: pris.append(m.span())
        return m
    def t2():
        s = list(t)
        for a, b in pris: s[a:b] = " " * (b - a)
        return "".join(s)
    J = "|".join(sorted(JOURS, key=len, reverse=True)); M = "|".join(sorted(MOIS, key=len, reverse=True))
    # répétitions
    m = cherche(rf"\b(?:tous les|toutes les|chaque|every|todos los|cada) ({J})s?\b")
    if m: k = JOURS[m[1]]; repete = "FREQ=WEEKLY;BYDAY=" + "MO TU WE TH FR SA SU".split()[k]; jour = aujourdhui + D.timedelta((k - aujourdhui.weekday()) % 7)
    elif (m := cherche(r"\b(?:tous les jours|chaque jour|every day|todos los dias|cada dia)\b")): repete = "FREQ=DAILY"; jour = aujourdhui
    elif (m := cherche(r"\b(?:tous les mois|chaque mois|every month|cada mes|todos los meses)\b")): repete = "FREQ=MONTHLY"
    elif (m := cherche(r"\b(?:tous les ans|chaque annee|every year|cada ano|todos los anos)\b")): repete = "FREQ=YEARLY"
    # du 3 au 10 août
    m = cherche(rf"\b(?:du|from|del) (\d{{1,2}})(?:er)?(?: ({M}))? (?:au|to|al) (\d{{1,2}})(?:er)? (?:de |of )?({M})\b")
    if m: jour = futur(n, int(m[1]), MOIS[m[2] or m[4]]); jour_fin = futur(n, int(m[3]), MOIS[m[4]], jour)
    # dates précises
    if not jour and (m := cherche(rf"\b(?:le |el |on |the )?(?:(?:{J}) )?(\d{{1,2}})(?:er|st|nd|rd|th)? (?:de |of )?({M})\b\.?(?: (?:de )?(\d{{4}}))?")): jour = D.date(int(m[3]), MOIS[m[2]], int(m[1])) if m[3] else futur(n, int(m[1]), MOIS[m[2]])
    if not jour and (m := cherche(rf"\b(?:on )?({M}) (\d{{1,2}})(?:st|nd|rd|th)?\b(?!:|h)")): jour = futur(n, int(m[2]), MOIS[m[1]])
    if not jour and (m := cherche(r"\b(?:le |el |on )?(\d{1,2})[/.](\d{1,2})(?:[/.](\d{4}|\d{2}))?\b(?!h)")) and int(m[2]) <= 12: jour = D.date(int(m[3]) + (2000 if len(m[3]) == 2 else 0), int(m[2]), int(m[1])) if m[3] else futur(n, int(m[1]), int(m[2]))
    # jours relatifs
    if not jour:
        for motif, k in ((r"\b(?:apres[- ]demain|day after tomorrow|pasado manana)\b", 2), (r"\b(?:demain|tomorrow)\b", 1), (r"\bmanana\b(?! por)", 1), (r"\b(?:aujourd'hui|ce jour|today|hoy)\b", 0)):
            if cherche(motif): jour = aujourdhui + D.timedelta(k); break
    if not jour and (m := cherche(r"\b(?:dans|in|en|dentro de) (\d+|un|une|a|una) (jour|day|dia|semaine|week|semana|mois|month|mes)(?:s|es)?\b")):
        k = int(m[1]) if m[1].isdigit() else 1; u = m[2]
        jour = aujourdhui + D.timedelta(k * (7 if u[:3] in ("sem", "wee") else 1)) if u[:3] not in ("moi", "mon", "mes") else plus_mois(aujourdhui, k)
    if not jour and (m := cherche(rf"\b(?:le |ce |el |on |this |next |este )?({J})(?: (prochain|en (?:huit|8)|suivant|que viene))?\b")):
        k = (JOURS[m[1]] - aujourdhui.weekday()) % 7 or 7; jour = aujourdhui + D.timedelta(k + (7 if (m[2] or "")[:3] == "en " else 0))
    if not jour and (m := cherche(r"\b(?:le|el) (\d{1,2})\b(?! ?(?:h|:|heure|€|euro))")): k = int(m[1]); jour = next((x for x in (jour_du_mois(aujourdhui, i, k) for i in range(13)) if x and x >= aujourdhui), None)
    # durée, puis heures
    m = cherche(r"\b(?:pendant|durant|for|durante) (?:(\d+) ?(?:h|heures?|hours?|horas?)(?: ?(\d+))?|(\d+) ?(?:min(?:ute|uto)?s?))\b")
    if m: duree = D.timedelta(hours=int(m[1] or 0), minutes=int(m[2] or m[3] or 0))
    H = r"(\d{1,2}) ?(?:h|:|heures?)(?: ?(\d{2}))?(?: ?(am|pm))?"; heure = None
    m = cherche(rf"\b(?:de|from|entre|between) {H} (?:a|to|et|and|y|hasta) (?:las )?{H}\b") or cherche(rf"\b(?:a |at )?{H} ?[-–] ?{H}\b")
    if m: heure, fin_h = hm(m[1], m[2], m[3]), hm(m[4], m[5], m[6])
    elif (m := cherche(rf"\b(?:a |vers |at |a las |a la )?{H}(?=\W|$)")): heure = hm(m[1], m[2], m[3])
    elif (m := cherche(r"\b(?:a |at )?(\d{1,2}) ?(am|pm)\b")): heure = hm(m[1], None, m[2])
    elif (m := cherche(r"\b(?:at|a las|a la) (\d{1,2})\b")): heure = hm(m[1], None, None)
    elif cherche(r"\b(?:a )?(?:midi|noon|mediodia)\b"): heure = D.time(12)
    elif cherche(r"\b(?:a )?(?:minuit|midnight|medianoche)\b"): heure = D.time(0)
    elif (m := cherche(r"\b(?:dans|in|en|dentro de) (\d+|une?|a|an|una) ?(h\b|heures?|hours?|horas?|min(?:ute|uto)?s?)")): k = int(m[1]) if m[1].isdigit() else 1; q = n + (D.timedelta(hours=k) if m[2][0] == "h" else D.timedelta(minutes=k)); jour, heure = q.date(), q.time().replace(second=0, microsecond=0)
    moment = None
    for motif, k in ((r"\b(?:du |au |ce |le |in the |this |por la )?(?:matin|morning)\b|\bpor la manana\b", 9), (r"\b(?:de l'|l'|cet |in the |this |por la )?(?:apres[- ]midi|afternoon|tarde)\b", 14), (r"\b(?:du |ce |le |in the |this |por la )?(?:soir|evening|tonight|noche)\b", 20)):
        if (m := cherche(motif)): moment = k; break
    if heure and moment and moment > 12 and heure.hour < 8: heure = heure.replace(hour=heure.hour + 12)   # « 6 h du soir »
    if not heure and moment: heure = D.time(moment)
    if moment and not jour and not repete: jour = aujourdhui
    if not jour and not heure: raise Incompris("date")
    if not jour: jour = aujourdhui + D.timedelta(1 if heure <= n.time() else 0)
    elif repete.startswith("FREQ=W") and heure and jour == aujourdhui and heure <= n.time(): jour += D.timedelta(7)
    c = "".join(" " if any(a <= i < b for a, b in pris) else x for i, x in enumerate(garde)); c = re.sub(r"\s+", " ", c).strip(" ,.;:-")
    c = re.sub(r"(?i)^(?:s'il te pla[iî]t |peux-tu |tu peux )?(?:ajoute|ajouter|note|noter|mets|cr[ée]e|planifie|add|create|schedule|a[ñn]ade|crea|pon)\b(?: (?:moi|me))?(?: que)?(?: (?:un |une |mon |ma |le |la |an? |my |una? |mi ))?", "", c + " ").strip(); c = re.sub(r"(?i)^(?:un |une |a |an |una )?(?:rendez-vous|rendez vous|rdv|appointment|cita)(?: (?:chez|avec|pour|with|con) (?:le |la |l'|the |el )?)(?=\w)", "", c)
    c = re.sub(r"(?i)\s+(?:[aà]|le|de|du|dans|at|on|el|en|pour)$", "", c).strip(" ,.;:-"); c = c[:1].upper() + c[1:]
    if not heure: return dict(titre=c, debut=jour, fin=jour_fin or jour, journee=True, repete=repete)
    d = D.datetime.combine(jour, heure); f = D.datetime.combine(jour, fin_h) if fin_h else d + (duree or D.timedelta(hours=1))
    if f <= d: f += D.timedelta(1)
    return dict(titre=c, debut=d, fin=f, journee=False, repete=repete)
def hm(h, m, ap):
    h, m = int(h), int(m or 0)
    if ap == "pm" and h < 12: h += 12
    if ap == "am" and h == 12: h = 0
    if h == 24: h = 0
    if h > 23 or m > 59: raise Incompris("heure")
    return D.time(h, m)
def jour_du_mois(a, i, k):
    m = a.month - 1 + i
    try: return D.date(a.year + m // 12, m % 12 + 1, k)
    except ValueError: return None
def plus_mois(a, k):
    for j in range(a.day, 27, -1):
        x = jour_du_mois(a, k, j)
        if x: return x
    return jour_du_mois(a, k, a.day)
def futur(n, j, m, apres=None):
    """le prochain jour de ce nom : le 12 mars dit en décembre est celui de l'an prochain"""
    b = apres or n.date()
    for a in (b.year, b.year + 1, b.year + 2, b.year + 3, b.year + 4):
        try: x = D.date(a, m, j)
        except ValueError: continue
        if x >= b: return x
    raise Incompris("date")
