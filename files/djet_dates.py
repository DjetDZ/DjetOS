"""Comprend une date écrite comme on la dit : « dentiste demain à 14h30 », « judo tous les mardis à 18h »."""
import datetime as D, re, unicodedata
def plat(t): t = unicodedata.normalize("NFD", t.lower().replace("’", "'").replace("œ", "oe").replace("ł", "l").replace("ı", "i")); return "".join(c for c in t if unicodedata.category(c) != "Mn")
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
# mots ajoutés seulement quand le PC est dans cette langue : « mart » ou « marco » n'embrouillent personne ailleurs
# sept jours | douze mois ; puis, pour chaque rôle, les mots à reconnaître (sans accents)
PLUS = {
 "de": dict(j="montag|dienstag|mittwoch|donnerstag|freitag|samstag sonnabend|sonntag", m="januar|februar|marz maerz|april|mai|juni|juli|august|september|oktober okt|november|dezember dez",
  chaque="jeden", cj="jeden tag|taglich", cm="jeden monat", ca="jedes jahr", du="vom|von", au="bis", le="am|den", de="", ap="ubermorgen", dem="(?<!am )(?<!jeden )(?<!heute )morgen", auj="heute", dans="in", un="ein|eine|einem|einer", u_j="tage?n?", u_s="wochen?", u_m="monate?n?",
  avant="(?:am |nachsten |kommenden |diesen )+", h="uhr", a="um", pend="fur", heures="stunden?", minutes="minuten?", hde="von", ha="bis", midi="mittags?|am mittag", minuit="mitternacht", matin="am morgen|morgens|vormittags?|am vormittag|fruh|(?<=heute )morgen", apm="nachmittags?|am nachmittag", soir="abends?|am abend", fin="um|am|den|mit|bei|in|von"),
 "it": dict(j="lunedi|martedi|mercoledi|giovedi|venerdi|sabato|domenica", m="gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre",
  chaque="ogni|tutti i", cj="ogni giorno|tutti i giorni", cm="ogni mese|tutti i mesi", ca="ogni anno|tutti gli anni", du="dal", au="al", le="il|l'", de="di", ap="dopodomani", dem="domani", auj="oggi", dans="tra|fra", un="un|una|un'", u_j="giorn[oi]", u_s="settiman[ae]", u_m="mes[ei]",
  avant="(?:il |questo |prossimo )+", h="", a="alle ore|alle|ore|all'", pend="per", heures="or[ae]", minutes="minut[oi]", hde="dalle", ha="alle", midi="a mezzogiorno|mezzogiorno", minuit="mezzanotte", matin="di mattina|mattina|questa mattina|stamattina", apm="nel pomeriggio|pomeriggio", soir="di sera|stasera|sera", fin="alle|il|di|del|a|con|per"),
 "pt": dict(j="segunda|terca|quarta|quinta|sexta|sabado|domingo", m="janeiro|fevereiro|marco|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro",
  chaque="todas as|todos os|cada", cj="todos os dias|cada dia", cm="todos os meses|cada mes", ca="todos os anos|cada ano", du="de|do", au="a|ao", le="no dia|dia|em|no|na", de="de", ap="depois de amanha", dem="amanha", auj="hoje", dans="daqui a|dentro de|em", un="um|uma", u_j="dias?", u_s="semanas?", u_m="mes(?:es)?",
  avant="(?:na |no |esta |este |proxima |proximo )+", h="", a="as|a", pend="durante|por", heures="horas?", minutes="minutos?", hde="das|de", ha="as|a", midi="ao meio[- ]dia|meio[- ]dia", minuit="meia[- ]noite", matin="de manha|da manha|manha", apm="a tarde|de tarde|da tarde|tarde", soir="a noite|da noite|noite", fin="as|no|na|em|de|do|da|com"),
 "nl": dict(j="maandag|dinsdag|woensdag|donderdag|vrijdag|zaterdag|zondag", m="januari|februari|maart|april|mei|juni|juli|augustus|september|oktober okt|november|december",
  chaque="elke|iedere", cj="elke dag|iedere dag|dagelijks", cm="elke maand|iedere maand", ca="elk jaar|ieder jaar", du="van", au="tot", le="op", de="", ap="overmorgen", dem="morgen", auj="vandaag", dans="over", un="een", u_j="dag(?:en)?", u_s="weken|week", u_m="maand(?:en)?",
  avant="(?:op |volgende |aanstaande |deze )+", h="uur", a="om", pend="gedurende", heures="uur", minutes="minuten|minuut", hde="van", ha="tot", midi="twaalf uur", minuit="middernacht", matin="'s ochtends|ochtend|vanochtend|'s morgens", apm="'s middags|middag|vanmiddag", soir="'s avonds|avond|vanavond", fin="om|op|met|bij|van"),
 "pl": dict(j="poniedzialek|wtorek|sroda srode|czwartek|piatek|sobota sobote|niedziela niedziele", m="stycznia styczen|lutego luty|marca marzec|kwietnia kwiecien|maja maj|czerwca czerwiec|lipca lipiec|sierpnia sierpien|wrzesnia wrzesien|pazdziernika pazdziernik|listopada listopad|grudnia grudzien",
  chaque="w kazdy|w kazda|kazdy|kazda|co", cj="codziennie|kazdego dnia", cm="co miesiac", ca="co roku", du="od", au="do", le="dnia", de="", ap="pojutrze", dem="jutro", auj="dzisiaj|dzis", dans="za", un="jeden", u_j="dni|dzien", u_s="tydzien|tygodnie|tygodni", u_m="miesiac|miesiace|miesiecy",
  avant="(?:we |w |przyszly |przyszla |nastepny |nastepna )+", h="", a="o godzinie|o godz\\.|o", pend="przez", heures="godzin[eya]?", minutes="minut[eya]?", hde="od", ha="do", midi="w poludnie|poludnie", minuit="o polnocy|polnoc", matin="rano", apm="po poludniu|popoludniu", soir="wieczorem|wieczor", fin="o|w|we|na|z|do|od"),
 "tr": dict(j="pazartesi|sali salı|carsamba|persembe|cuma|cumartesi|pazar", m="ocak|subat|mart|nisan|mayis mayıs|haziran|temmuz|agustos|eylul|ekim|kasim kasım|aralik aralık",
  chaque="her", cj="her gun", cm="her ay", ca="her yil|her yıl", du="", au="", le="", de="", ap="obur gun", dem="yarin|yarın", auj="bugun", dans="", un="bir", u_j="gun", u_s="hafta", u_m="ay",
  avant="(?:bu |gelecek |onumuzdeki )+", h="", a="saat", pend="", heures="saat", minutes="dakika", hde="saat", ha="", midi="oglen|ogle vakti", minuit="gece yarısı|gece yarisi", matin="sabah|sabahleyin", apm="ogleden sonra", soir="aksam|bu aksam", fin="saat|ve|ile"),
}
class Incompris(Exception): pass
def lire(texte, maintenant=None, langue=None):
    """rend titre, debut, fin, journee (sans heure), repete ("" ou règle RRULE)"""
    if langue is None:
        from djet_langue import CODE as langue
    P = PLUS.get(langue, {}); o = lambda cle, avant="|": avant + P[cle] if P.get(cle) else ""   # les mots de plus pour ce rôle
    jours, mois = dict(JOURS), dict(MOIS)
    if P: jours |= W(P["j"]); mois |= {m: i + 1 for m, i in W(P["m"]).items()}
    n = maintenant or D.datetime.now(); brut = re.sub(r"\s+", " ", texte.replace("’", "'").replace("œ", "oe").replace("Œ", "Oe")).strip(); t = plat(chiffres(plat(brut))); pris = []
    if P: t = re.sub(rf"(\b(?:{P['a']}) \d{{1,2}})\.(?=\d{{2}}\b(?!\.))", r"\1:", t); t = re.sub(r"(\b\d{1,2})\.(?=\d{2} (?:uhr|uur)\b)", r"\1:", t)   # « 14.30 Uhr » est une heure, pas une date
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
    J = "|".join(sorted(jours, key=len, reverse=True)); M = "|".join(sorted(mois, key=len, reverse=True)); JF = "(?:-feira)?(?: gunu)?"
    # répétitions
    m = cherche(rf"\b(?:tous les|toutes les|chaque|every|todos los|cada{o('chaque')}) ({J})s?{JF}\b")
    if m: k = jours[m[1]]; repete = "FREQ=WEEKLY;BYDAY=" + "MO TU WE TH FR SA SU".split()[k]; jour = aujourdhui + D.timedelta((k - aujourdhui.weekday()) % 7)
    elif (m := cherche(rf"\b(?:tous les jours|chaque jour|every day|todos los dias|cada dia{o('cj')})\b")): repete = "FREQ=DAILY"; jour = aujourdhui
    elif (m := cherche(rf"\b(?:tous les mois|chaque mois|every month|cada mes|todos los meses{o('cm')})\b")): repete = "FREQ=MONTHLY"
    elif (m := cherche(rf"\b(?:tous les ans|chaque annee|every year|cada ano|todos los anos{o('ca')})\b")): repete = "FREQ=YEARLY"
    # du 3 au 10 août
    m = cherche(rf"\b(?:du|from|del{o('du')}) (\d{{1,2}})(?:er|\.)?(?: ({M}))? (?:au|to|al{o('au')}) (\d{{1,2}})(?:er|\.)? (?:de |of )?({M})\b") or P and cherche(rf"\b()(\d{{1,2}})\.?(?: ({M}))? ?[-–] ?(\d{{1,2}})\.? (?:de )?({M})\b")
    if m and len(m.groups()) == 5: m = (m[0], *m.groups()[1:])
    if m: jour = futur(n, int(m[1]), mois[m[2] or m[4]]); jour_fin = futur(n, int(m[3]), mois[m[4]], jour)
    # dates précises
    if not jour and (m := cherche(rf"(?:\b(?:le|el|on|the{o('le')}) )?(?:\b(?:{J}){JF},? )?(?:\b(?:le|den|dia) )?\b(\d{{1,2}})(?:er|st|nd|rd|th|\.)? (?:de |of )?({M})\b\.?(?: (?:de )?(\d{{4}}))?(?:'?(?:da|de|ta|te)\b)?(?: (?:{J})\b)?")): jour = D.date(int(m[3]), mois[m[2]], int(m[1])) if m[3] else futur(n, int(m[1]), mois[m[2]])
    if not jour and (m := cherche(rf"\b(?:on )?({M}) (\d{{1,2}})(?:st|nd|rd|th)?\b(?!:|h)")): jour = futur(n, int(m[2]), mois[m[1]])
    if not jour and (m := cherche(r"\b(?:le |el |on )?(\d{1,2})[/.](0?[1-9]|1[0-2])(?:[/.](\d{4}|\d{2}))?\b(?!h)")): jour = D.date(int(m[3]) + (2000 if len(m[3]) == 2 else 0), int(m[2]), int(m[1])) if m[3] else futur(n, int(m[1]), int(m[2]))
    # jours relatifs
    if not jour:
        for motif, k in ((rf"\b(?:apres[- ]demain|day after tomorrow|pasado manana{o('ap')})\b", 2), (rf"\b(?:demain|tomorrow{o('dem')})\b", 1), (r"\bmanana\b(?! por)", 1), (rf"\b(?:aujourd'hui|ce jour|today|hoy{o('auj')})\b", 0)):
            if cherche(motif): jour = aujourdhui + D.timedelta(k); break
    if not jour and (m := cherche(rf"\b(?:dans|in|en|dentro de{o('dans')}) (\d+|un|une|a|una{o('un')}) (jour|day|dia|semaine|week|semana|mois|month|mes)(?:s|es)?\b") or P and cherche(rf"\b(?:in{o('dans')}) (\d+|{P['un']}) ({P['u_j']}|{P['u_s']}|{P['u_m']})\b") or langue == "tr" and cherche(r"\b(\d+|bir) (gun|hafta|ay) sonra\b") or langue == "pl" and cherche(r"\bza() (tydzien|miesiac)\b")):
        k = int(m[1]) if m[1].isdigit() else 1; u = m[2]; u = next((v for c, v in (("u_j", "jour"), ("u_s", "semaine"), ("u_m", "mois")) if P and re.fullmatch(P[c], u)), u)
        jour = aujourdhui + D.timedelta(k * (7 if u[:3] in ("sem", "wee") else 1)) if u[:3] not in ("moi", "mon", "mes") else plus_mois(aujourdhui, k)
    if not jour and (m := cherche(rf"\b(?:le |ce |el |on |this |next |este {o('avant')})?({J}){JF}(?: (prochain|en (?:huit|8)|suivant|que viene|prossimo|prossima|proxima|proximo))?\b")):
        k = (jours[m[1]] - aujourdhui.weekday()) % 7 or 7; jour = aujourdhui + D.timedelta(k + (7 if (m[2] or "")[:3] == "en " else 0))
    if not jour and (m := cherche(r"\b(?:le|el) (\d{1,2})\b(?! ?(?:h|:|heure|€|euro))")): k = int(m[1]); jour = next((x for x in (jour_du_mois(aujourdhui, i, k) for i in range(13)) if x and x >= aujourdhui), None)
    # durée, puis heures
    m = cherche(rf"\b(?:pendant|durant|for|durante{o('pend')}) (?:(\d+) ?(?:h|heures?|hours?|horas?{o('heures')})(?: ?(\d+))?|(\d+) ?(?:min(?:ute|uto)?s?{o('minutes')}))\b")
    if m: duree = D.timedelta(hours=int(m[1] or 0), minutes=int(m[2] or m[3] or 0))
    heure = None
    if P and (m := cherche(rf"\b(?:in{o('dans')}) (\d+|{P['un']}) ({P['heures']}|{P['minutes']})(?= |$)") or langue == "tr" and cherche(r"\b(\d+|bir) (saat|dakika) sonra\b") or langue == "pl" and cherche(r"\bza() (godzine)\b")): k = int(m[1]) if m[1].isdigit() else 1; q = n + (D.timedelta(hours=k) if re.fullmatch(P["heures"], m[2]) else D.timedelta(minutes=k)); jour, heure = q.date(), q.time().replace(second=0, microsecond=0)
    U = rf"(?: ?(?:{P['h']})\b)?" if P.get("h") else ""; S = r"(?:'?(?:da|de|ta|te|a|e|ya|ye)\b)?" if langue == "tr" else ""
    H = r"(\d{1,2}) ?(?:h|:|heures?" + (rf"|{P['h']}\b" if P.get("h") else "") + r")(?: ?(\d{2}))?(?: ?(am|pm))?" + U + S; N = r"(\d{1,2})(?:[:.h](\d{2})|h)?()" + U + S   # N : l'heure sans « h », après « um », « alle », « o »
    if heure: m = None
    else: m = P and P.get("ha") and cherche(rf"\b(?:{P['hde']}) {N} (?:{P['ha']}) {N}(?=\W|$)") or langue == "tr" and cherche(rf"\b(?:saat )?(\d{{1,2}})[:.](\d{{2}})() ?[-–] ?(\d{{1,2}})[:.](\d{{2}})()") or cherche(rf"\b(?:de|from|entre|between) {H} (?:a|to|et|and|y|hasta) (?:las )?{H}\b") or cherche(rf"\b(?:a |at )?{H} ?[-–] ?{H}\b")
    if heure: pass
    elif m: heure, fin_h = hm(m[1], m[2], m[3]), hm(m[4], m[5], m[6])
    elif P and (m := cherche(rf"\b(?:{P['a']}) {N}(?=\W|$)".replace("' ", "' ?"))): heure = hm(m[1], m[2], None)
    elif (m := cherche(rf"\b(?:a |vers |at |a las |a la )?{H}(?=\W|$)")): heure = hm(m[1], m[2], m[3])
    elif (m := cherche(r"\b(?:a |at )?(\d{1,2}) ?(am|pm)\b")): heure = hm(m[1], None, m[2])
    elif (m := cherche(r"\b(?:at|a las|a la) (\d{1,2})\b")): heure = hm(m[1], None, None)
    elif cherche(rf"\b(?:a )?(?:midi|noon|mediodia{o('midi')})\b"): heure = D.time(12)
    elif cherche(rf"\b(?:a )?(?:minuit|midnight|medianoche{o('minuit')})\b"): heure = D.time(0)
    elif (m := cherche(r"\b(?:dans|in|en|dentro de) (\d+|une?|a|an|una) ?(h\b|heures?|hours?|horas?|min(?:ute|uto)?s?)")): k = int(m[1]) if m[1].isdigit() else 1; q = n + (D.timedelta(hours=k) if m[2][0] == "h" else D.timedelta(minutes=k)); jour, heure = q.date(), q.time().replace(second=0, microsecond=0)
    moment = None
    for motif, k in (((rf"(?<!\w)(?:{P['apm']})\b", 14), (rf"(?<!\w)(?:{P['matin']})\b", 9), (rf"(?<!\w)(?:{P['soir']})\b", 20)) if P else ()) + ((r"\b(?:du |au |ce |le |in the |this |por la )?(?:matin|morning)\b|\bpor la manana\b", 9), (r"\b(?:de l'|l'|cet |in the |this |por la )?(?:apres[- ]midi|afternoon|tarde)\b", 14), (r"\b(?:du |ce |le |in the |this |por la )?(?:soir|evening|tonight|noche)\b", 20)):
        if (m := cherche(motif)): moment = k; break
    if heure and moment and moment > 12 and heure.hour < 8: heure = heure.replace(hour=heure.hour + 12)   # « 6 h du soir »
    if not heure and moment: heure = D.time(moment)
    if moment and not jour and not repete: jour = aujourdhui
    if not jour and not heure: raise Incompris("date")
    if not jour: jour = aujourdhui + D.timedelta(1 if heure <= n.time() else 0)
    elif repete.startswith("FREQ=W") and heure and jour == aujourdhui and heure <= n.time(): jour += D.timedelta(7)
    c = "".join(" " if any(a <= i < b for a, b in pris) else x for i, x in enumerate(garde)); c = re.sub(r"\s+", " ", c).strip(" ,.;:-")
    c = re.sub(r"(?i)^(?:s'il te pla[iî]t |peux-tu |tu peux )?(?:ajoute|ajouter|note|noter|mets|cr[ée]e|planifie|add|create|schedule|a[ñn]ade|crea|pon)\b(?: (?:moi|me))?(?: que)?(?: (?:un |une |mon |ma |le |la |an? |my |una? |mi ))?", "", c + " ").strip(); c = re.sub(r"(?i)^(?:un |une |a |an |una )?(?:rendez-vous|rendez vous|rdv|appointment|cita)(?: (?:chez|avec|pour|with|con) (?:le |la |l'|the |el )?)(?=\w)", "", c)
    c = re.sub(r"(?i)\s+(?:[aà]|le|de|du|dans|at|on|el|en|pour" + (o("fin") if P else "") + ")$", "", c).strip(" ,.;:-"); c = c[:1].upper() + c[1:]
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
