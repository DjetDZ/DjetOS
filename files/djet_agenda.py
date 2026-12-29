"""Agenda et contacts partagés par La plume, Le majordome et le murmure. Les données sont celles d'Evolution."""
import datetime as D, os, re, uuid
import gi
gi.require_version("EDataServer", "1.2"); gi.require_version("ECal", "2.0"); gi.require_version("ICalGLib", "3.0"); gi.require_version("EBook", "1.2"); gi.require_version("EBookContacts", "1.2")
from gi.repository import EBook, EBookContacts, ECal, EDataServer, GLib, ICalGLib
MARQUE = os.path.expanduser("~/.config/djetos-agenda")   # l'agenda sert : la session surveille ses alertes
class Erreur(Exception): pass
_r = None; NON = 0xFFFFFFFF   # ne pas attendre un serveur : les données locales suffisent
def registre():
    global _r
    try: _r = _r or EDataServer.SourceRegistry.new_sync(None); return _r
    except GLib.Error as e: raise Erreur(e.message)
def _client(s): return ECal.Client.connect_sync(s, ECal.ClientSourceType.EVENTS, NON, None)
def agendas(): return [s for s in registre().list_enabled(EDataServer.SOURCE_EXTENSION_CALENDAR)]
def _date(t):
    """une heure iCalendar devient une date (journée) ou une heure locale"""
    if t.is_date(): return D.date(t.get_year(), t.get_month(), t.get_day())
    z = t.get_timezone(); return D.datetime.fromtimestamp(t.as_timet_with_zone(z) if z else D.datetime(t.get_year(), t.get_month(), t.get_day(), t.get_hour(), t.get_minute()).timestamp())
def evenements(debut, jours):
    """tous les événements de la période, répétitions comprises, dans l'ordre"""
    a = D.datetime.combine(debut, D.time()); b = a + D.timedelta(jours); r = []
    for s in agendas():
        try: c = _client(s)
        except GLib.Error: continue   # agenda en ligne injoignable : les autres restent lisibles
        try: c.set_default_timezone(ICalGLib.Timezone.get_builtin_timezone(fuseau()) or ICalGLib.Timezone.get_utc_timezone())
        except (GLib.Error, TypeError): pass
        def un(x, d, f, *_):
            d, f = _date(d), _date(f); j = not isinstance(d, D.datetime); h = x.get_location() or ""
            if "STATUS:CANCELLED" not in x.as_ical_string(): r.append(dict(titre=x.get_summary() or "", debut=d, fin=f - D.timedelta(1) if j and f > d else f, journee=j, lieu=h, uid=x.get_uid(), agenda=s.get_display_name(), source=s.get_uid(), couleur=s.get_extension(EDataServer.SOURCE_EXTENSION_CALENDAR).get_color() or "#22d3ee"))
            return True
        try: c.generate_instances_sync(int(a.timestamp()), int(b.timestamp()), None, un, None)
        except GLib.Error: continue
    deb = lambda e: D.datetime.combine(e["debut"], D.time()) if e["journee"] else e["debut"]
    return sorted((e for e in r if deb(e) < b), key=lambda e: (deb(e), not e["journee"], e["titre"]))
def fuseau():
    try: return os.path.realpath("/etc/localtime").split("zoneinfo/")[1]
    except IndexError: return "UTC"
def _texte(t): return re.sub(r"([\\;,])", r"\\\1", t).replace("\n", "\\n")
def ajouter(e, alerte=15):
    """e : résultat de djet_dates.lire ; rend l'identifiant"""
    f = fuseau(); u = str(uuid.uuid4()); L = ["BEGIN:VEVENT", "UID:" + u, "DTSTAMP:" + D.datetime.now(D.timezone.utc).strftime("%Y%m%dT%H%M%SZ"), "SUMMARY:" + _texte(e["titre"] or "?")]
    if e["journee"]: L += [f"DTSTART;VALUE=DATE:{e['debut']:%Y%m%d}", f"DTEND;VALUE=DATE:{e['fin'] + D.timedelta(1):%Y%m%d}", "TRANSP:TRANSPARENT"]
    else: L += [f"DTSTART;TZID=/freeassociation.sourceforge.net/{f}:{e['debut']:%Y%m%dT%H%M%S}", f"DTEND;TZID=/freeassociation.sourceforge.net/{f}:{e['fin']:%Y%m%dT%H%M%S}"]
    if e.get("repete"): L.append("RRULE:" + e["repete"])
    if not e["journee"] and alerte: L += ["BEGIN:VALARM", "ACTION:DISPLAY", f"TRIGGER:-PT{alerte}M", "DESCRIPTION:" + _texte(e["titre"]), "END:VALARM"]
    x = ICalGLib.Component.new_from_string("\r\n".join(L + ["END:VEVENT", ""]))
    if not x: raise Erreur("iCalendar")
    try: s = registre().ref_default_calendar(); ok, i = _client(s).create_object_sync(x, ECal.OperationFlags.NONE, None)
    except GLib.Error as e2: raise Erreur(e2.message)
    os.makedirs(os.path.dirname(MARQUE), exist_ok=True); open(MARQUE, "w").close(); return i
def effacer(source, uid):
    try: _client(registre().ref_source(source)).remove_object_sync(uid, None, ECal.ObjModType.ALL, ECal.OperationFlags.NONE, None)
    except GLib.Error as e: raise Erreur(e.message)
def contacts(q=""):
    r = []
    for s in registre().list_enabled(EDataServer.SOURCE_EXTENSION_ADDRESS_BOOK):
        try: c = EBook.BookClient.connect_sync(s, NON, None); ok, L = c.get_contacts_sync(EBookContacts.BookQuery.any_field_contains(q).to_string(), None)
        except GLib.Error: continue
        F = EBookContacts.ContactField
        for x in L:
            g = lambda *f: [v for v in (x.get_property(y) for y in f) if v]
            r.append(dict(nom=x.get_property("full-name") or x.get_property("file-as") or "?", mail=g("email-1", "email-2", "email-3"), tel=g("mobile-phone", "home-phone", "business-phone"), naissance=anniversaire(x), uid=x.get_property("id"), source=s.get_uid()))
    return sorted(r, key=lambda x: x["nom"].lower())
def anniversaire(x):
    m = re.search(r"(?im)^BDAY[^:]*:(\d{4})-?(\d\d)-?(\d\d)", x.to_string(getattr(EBookContacts.VCardFormat, "30"))); return D.date(*map(int, m.groups())) if m else None
def ajouter_contact(nom, mail="", tel="", naissance=None):
    p = nom.strip().split(" ", 1); L = ["BEGIN:VCARD", "VERSION:3.0", "FN:" + _texte(nom), f"N:{_texte(p[1]) if len(p) > 1 else ''};{_texte(p[0])};;;"] + (["EMAIL;TYPE=HOME:" + _texte(mail)] if mail else []) + (["TEL;TYPE=CELL:" + _texte(tel)] if tel else []) + ([f"BDAY:{naissance:%Y-%m-%d}"] if naissance else [])
    try: s = registre().ref_default_address_book(); ok, u = EBook.BookClient.connect_sync(s, NON, None).add_contact_sync(EBookContacts.Contact.new_from_vcard("\r\n".join(L + ["END:VCARD"])), EBookContacts.BookOperationFlags.NONE, None); return u
    except GLib.Error as e: raise Erreur(e.message)
def effacer_contact(source, uid):
    try: EBook.BookClient.connect_sync(registre().ref_source(source), NON, None).remove_contact_by_uid_sync(uid, EBookContacts.BookOperationFlags.NONE, None)
    except GLib.Error as e: raise Erreur(e.message)
def comptes():
    """adresses de courrier déjà reliées"""
    return [s.get_extension(EDataServer.SOURCE_EXTENSION_MAIL_IDENTITY).get_address() for s in registre().list_enabled(EDataServer.SOURCE_EXTENSION_MAIL_IDENTITY) if s.get_extension(EDataServer.SOURCE_EXTENSION_MAIL_IDENTITY).get_address()]
