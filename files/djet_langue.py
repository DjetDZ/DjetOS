"""Traductions des outils DjetOS : le français est la langue d'origine."""
import json, os
def _code():
    for v in ("LC_ALL", "LC_MESSAGES", "LANG"):
        if os.environ.get(v): return os.environ[v][:2].lower()
    return "fr"
CODE = _code()
T = {}
if CODE != "fr":
    for c in (CODE, "en"):          # langue inconnue : anglais
        try: T = json.load(open(f"/usr/share/djetos/langues/{c}.json")); break
        except OSError: pass
def tr(s): return T.get(s, s).replace("Super +", "Windows +")      # la touche porte ce nom sur presque tous les claviers
_J = {"fr": "lundi mardi mercredi jeudi vendredi samedi dimanche", "en": "Monday Tuesday Wednesday Thursday Friday Saturday Sunday", "es": "lunes martes miércoles jueves viernes sábado domingo", "ar": "الاثنين الثلاثاء الأربعاء الخميس الجمعة السبت الأحد",
 "de": "Montag Dienstag Mittwoch Donnerstag Freitag Samstag Sonntag", "it": "lunedì martedì mercoledì giovedì venerdì sabato domenica", "pt": "segunda-feira terça-feira quarta-feira quinta-feira sexta-feira sábado domingo", "nl": "maandag dinsdag woensdag donderdag vrijdag zaterdag zondag", "pl": "poniedziałek wtorek środa czwartek piątek sobota niedziela", "tr": "Pazartesi Salı Çarşamba Perşembe Cuma Cumartesi Pazar"}
_M = {"fr": "janvier février mars avril mai juin juillet août septembre octobre novembre décembre", "en": "January February March April May June July August September October November December", "es": "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre", "ar": "يناير فبراير مارس أبريل مايو يونيو يوليو أغسطس سبتمبر أكتوبر نوفمبر ديسمبر",
 "de": "Januar Februar März April Mai Juni Juli August September Oktober November Dezember", "it": "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre", "pt": "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro", "nl": "januari februari maart april mei juni juli augustus september oktober november december", "pl": "stycznia lutego marca kwietnia maja czerwca lipca sierpnia września października listopada grudnia", "tr": "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık"}
LD = CODE if CODE in _M else "en"; JOURS = _J[LD].split(); MOIS = _M[LD].split()
MOIS_SEULS = "styczeń luty marzec kwiecień maj czerwiec lipiec sierpień wrzesień październik listopad grudzień".split() if LD == "pl" else MOIS   # « 3 maja » mais « maj 2026 »
def date_dite(d, jour=True, annee=False):
    """la date comme on l'écrit dans la langue : « mardi 3 mars », « Dienstag, 3. März », « 3 Mart Salı »"""
    m, a = MOIS[d.month - 1], f" {d.year}" if annee else ""; j = JOURS[d.weekday()] if jour else ""
    if LD == "en": return (f"{j}, " if j else "") + f"{m} {d.day}{a}"
    if LD == "de": return (f"{j}, " if j else "") + f"{d.day}. {m}{a}"
    if LD == "tr": return f"{d.day} {m}{a}" + (f" {j}" if j else "")
    if LD == "pt": return (f"{j}, " if j else "") + f"{d.day} de {m}" + (f" de {d.year}" if annee else "")
    x = (f"{j}, " if LD == "pl" else f"{j} ") if j else ""; return x + f"{d.day} {'de ' if LD == 'es' and jour else ''}{m}{a}"
def grand(t): return ("İ" + t[1:] if LD == "tr" and t[:1] == "i" else t[:1].upper() + t[1:])   # capitalize() mettrait « März » en minuscules
# langue demandée au cerveau, dite en français dans la consigne
NOMS = {"fr": "français", "en": "anglais", "es": "espagnol", "ar": "arabe", "de": "allemand", "it": "italien", "pt": "portugais du Portugal", "nl": "néerlandais", "pl": "polonais", "tr": "turc"}
def sens(Gtk):                      # arabe : interface de droite à gauche
    if CODE == "ar": Gtk.Widget.set_default_direction(Gtk.TextDirection.RTL)
    from gi.repository import GObject
    GObject.add_emission_hook(Gtk.Widget, "map", lambda w: nommer(w, Gtk))
def _texte(w, Gtk):
    if isinstance(w, Gtk.Label): return w.get_text().strip()
    if isinstance(w, Gtk.Container) and not isinstance(w, (Gtk.Entry, Gtk.TextView, Gtk.Switch, Gtk.Button)): return next((t for t in (_texte(c, Gtk) for c in w.get_children()) if t), "")
    return ""
def nommer(w, Gtk):
    """pour le lecteur d'écran : une commande sans nom prend celui de l'étiquette d'à côté"""
    try:
        if isinstance(w, (Gtk.Entry, Gtk.TextView, Gtk.Switch, Gtk.Range, Gtk.ComboBox, Gtk.Button)) and not isinstance(w, Gtk.Scrollbar):
            a = w.get_accessible(); p = w.get_property("placeholder-text") if isinstance(w, Gtk.Entry) else ""
            if not (a.get_name() or "").strip() and not w.list_mnemonic_labels():
                n = (p or w.get_tooltip_text() or "").strip(); x = w
                for _ in range(4):
                    if n or not x.get_parent() or isinstance(x, Gtk.Window): break
                    q = x.get_parent(); C = q.get_children()
                    if isinstance(q, Gtk.Grid): r = q.child_get_property(x, "top-attach"); L = [c for c in C if q.child_get_property(c, "top-attach") == r] or C
                    elif x in C: i = C.index(x); L = C[i + 1:] + C[:i][::-1] if isinstance(w, Gtk.Switch) else C[:i][::-1]
                    else: L = []
                    n = next((t for t in (_texte(c, Gtk) for c in L if c is not x) if t), ""); x = q
                n = n or (w.get_toplevel().get_title() or "" if isinstance(w.get_toplevel(), Gtk.Window) else "")
                n and a.set_name(n)
    except Exception: pass   # un nom manquant ne doit jamais gêner l'outil
    return True
