import datetime as D, sys; sys.path.insert(0, "files"); from djet_dates import lire, Incompris
N = D.datetime(2026, 12, 29, 15, 0)   # un mardi
def d(j, m, a=2027, h=None, mi=0): return D.datetime(a, m, j, h, mi) if h is not None else D.date(a, m, j)
CAS = {"dentiste demain à 14h30": ("Dentiste", d(30, 12, 2026, 14, 30)), "Réunion lundi 9h": ("Réunion", d(4, 1, h=9)), "réunion d'équipe jeudi de 14h à 16h": ("Réunion d'équipe", d(31, 12, 2026, 14), d(31, 12, 2026, 16)), "anniversaire de Lina le 12 mars": ("Anniversaire de Lina", d(12, 3)),
 "vacances du 3 au 10 août": ("Vacances", d(3, 8), d(10, 8)), "judo tous les mardis à 18h": ("Judo", d(29, 12, 2026, 18), None, "FREQ=WEEKLY;BYDAY=TU"), "ajoute un rendez-vous chez le dentiste demain à quatorze heures trente": ("Dentiste", d(30, 12, 2026, 14, 30)),
 "appeler maman ce soir": ("Appeler maman", d(29, 12, 2026, 20)), "sortir les poubelles demain matin": ("Sortir les poubelles", d(30, 12, 2026, 9)), "contrôle technique 15/01/2027 10h": ("Contrôle technique", d(15, 1, h=10)), "loyer le 5": ("Loyer", d(5, 1)), "déjeuner avec Paul après-demain midi": ("Déjeuner avec Paul", d(31, 12, 2026, 12)),
 "train 7h45 vendredi": ("Train", d(1, 1, h=7, mi=45)), "rendre les livres dans 2 semaines": ("Rendre les livres", d(12, 1)), "entretien le 6 janvier à 10h pendant 2h": ("Entretien", d(6, 1, h=10), d(6, 1, h=12)), "médecin mardi prochain à 8h": ("Médecin", d(5, 1, h=8)), "piscine samedi en huit 15h": ("Piscine", d(9, 1, h=15)),
 "dinner with Ana tomorrow at 7pm": ("Dinner with Ana", d(30, 12, 2026, 19)), "Meeting on March 3 at 9:30": ("Meeting", d(3, 3, h=9, mi=30)), "gym every monday 6pm": ("Gym", d(4, 1, h=18), None, "FREQ=WEEKLY;BYDAY=MO"), "médico mañana a las 10": ("Médico", d(30, 12, 2026, 10)), "cena el viernes por la noche": ("Cena", d(1, 1, h=20)), "cumpleaños de Luis el 5 de mayo": ("Cumpleaños de Luis", d(5, 5)),
 "réveil 6h": ("Réveil", d(30, 12, 2026, 6)), "appel dans 30 minutes": ("Appel", d(29, 12, 2026, 15, 30)), "29 février bissextile": ("Bissextile", d(29, 2, 2028)), "note que je dois rappeler Karim vendredi à midi": ("Je dois rappeler Karim", d(1, 1, h=12)), "spectacle 20h30-22h30 samedi": ("Spectacle", d(2, 1, h=20, mi=30), d(2, 1, h=22, mi=30)), "nuit chez mamie vendredi de 20h à 8h": ("Nuit chez mamie", d(1, 1, h=20), d(2, 1, h=8))}
ko = []
for t, v in CAS.items():
    try: r = lire(t, N)
    except Exception as e: ko.append((t, repr(e))); continue
    x = (r["titre"], r["debut"], r["fin"], r["repete"])
    if x[0] != v[0] or x[1] != v[1] or len(v) > 2 and v[2] and x[2] != v[2] or len(v) > 3 and x[3] != v[3]: ko.append((t, x))
assert not ko, "\n" + "\n".join(map(str, ko))
for t in ("acheter du pain", "le chat"): 
    try: lire(t, N); assert 0, t
    except Incompris: pass
print("dates :", len(CAS), "phrases comprises")

# les six langues de la 13.2 (N est un mardi 29 décembre, 15 h)
MA, SO = d(30, 12, 2026, 14, 30), None
AUTRES = {
 "de": {"Zahnarzt morgen um 14:30 Uhr": ("Zahnarzt", MA), "Meeting Montag um 9 Uhr": ("Meeting", d(4, 1, h=9)), "Judo jeden Dienstag um 18 Uhr": ("Judo", d(29, 12, 2026, 18), None, "FREQ=WEEKLY;BYDAY=TU"), "Urlaub vom 3. bis 10. August": ("Urlaub", d(3, 8), d(10, 8)), "Geburtstag von Lina am 12. März": ("Geburtstag von Lina", d(12, 3)), "Mama anrufen heute Abend": ("Mama anrufen", d(29, 12, 2026, 20)), "Müll rausbringen morgen früh": ("Müll rausbringen", d(30, 12, 2026, 9)), "Besprechung übermorgen von 14 bis 16 Uhr": ("Besprechung", d(31, 12, 2026, 14), d(31, 12, 2026, 16)), "Bücher zurückgeben in 2 Wochen": ("Bücher zurückgeben", d(12, 1)), "Anruf in 30 Minuten": ("Anruf", d(29, 12, 2026, 15, 30)), "Arzt am 15.01.2027 um 10 Uhr": ("Arzt", d(15, 1, h=10))},
 "it": {"dentista domani alle 14:30": ("Dentista", MA), "riunione lunedì alle 9": ("Riunione", d(4, 1, h=9)), "judo ogni martedì alle 18": ("Judo", d(29, 12, 2026, 18), None, "FREQ=WEEKLY;BYDAY=TU"), "vacanze dal 3 al 10 agosto": ("Vacanze", d(3, 8), d(10, 8)), "compleanno di Lina il 12 marzo": ("Compleanno di Lina", d(12, 3)), "chiamare mamma stasera": ("Chiamare mamma", d(29, 12, 2026, 20)), "riunione dopodomani dalle 14 alle 16": ("Riunione", d(31, 12, 2026, 14), d(31, 12, 2026, 16)), "restituire i libri tra 2 settimane": ("Restituire i libri", d(12, 1)), "chiamata tra 30 minuti": ("Chiamata", d(29, 12, 2026, 15, 30)), "medico domani mattina": ("Medico", d(30, 12, 2026, 9))},
 "pt": {"dentista amanhã às 14h30": ("Dentista", MA), "reunião segunda-feira às 9h": ("Reunião", d(4, 1, h=9)), "judo todas as terças às 18h": ("Judo", d(29, 12, 2026, 18), None, "FREQ=WEEKLY;BYDAY=TU"), "férias de 3 a 10 de agosto": ("Férias", d(3, 8), d(10, 8)), "aniversário da Lina no dia 12 de março": ("Aniversário da Lina", d(12, 3)), "ligar à mãe hoje à noite": ("Ligar à mãe", d(29, 12, 2026, 20)), "reunião depois de amanhã das 14h às 16h": ("Reunião", d(31, 12, 2026, 14), d(31, 12, 2026, 16)), "devolver os livros daqui a 2 semanas": ("Devolver os livros", d(12, 1)), "chamada daqui a 30 minutos": ("Chamada", d(29, 12, 2026, 15, 30))},
 "nl": {"tandarts morgen om 14.30 uur": ("Tandarts", MA), "vergadering maandag om 9 uur": ("Vergadering", d(4, 1, h=9)), "judo elke dinsdag om 18:00": ("Judo", d(29, 12, 2026, 18), None, "FREQ=WEEKLY;BYDAY=TU"), "vakantie van 3 tot 10 augustus": ("Vakantie", d(3, 8), d(10, 8)), "verjaardag van Lina op 12 maart": ("Verjaardag van Lina", d(12, 3)), "mama bellen vanavond": ("Mama bellen", d(29, 12, 2026, 20)), "vergadering overmorgen van 14 tot 16 uur": ("Vergadering", d(31, 12, 2026, 14), d(31, 12, 2026, 16)), "boeken terugbrengen over 2 weken": ("Boeken terugbrengen", d(12, 1)), "bellen over 30 minuten": ("Bellen", d(29, 12, 2026, 15, 30)), "bellen over 2 uur": ("Bellen", d(29, 12, 2026, 17))},
 "pl": {"dentysta jutro o 14:30": ("Dentysta", MA), "spotkanie w poniedziałek o 9": ("Spotkanie", d(4, 1, h=9)), "judo w każdy wtorek o 18": ("Judo", d(29, 12, 2026, 18), None, "FREQ=WEEKLY;BYDAY=TU"), "wakacje od 3 do 10 sierpnia": ("Wakacje", d(3, 8), d(10, 8)), "urodziny Liny 12 marca": ("Urodziny Liny", d(12, 3)), "zadzwonić do mamy dziś wieczorem": ("Zadzwonić do mamy", d(29, 12, 2026, 20)), "spotkanie pojutrze od 14 do 16": ("Spotkanie", d(31, 12, 2026, 14), d(31, 12, 2026, 16)), "oddać książki za 2 tygodnie": ("Oddać książki", d(12, 1)), "telefon za 30 minut": ("Telefon", d(29, 12, 2026, 15, 30)), "dentysta jutro o 14.10": ("Dentysta", d(30, 12, 2026, 14, 10)), "lekarz w środę po południu": ("Lekarz", d(30, 12, 2026, 14))},
 "tr": {"dişçi yarın saat 14:30": ("Dişçi", MA), "toplantı pazartesi saat 9'da": ("Toplantı", d(4, 1, h=9)), "judo her salı saat 18:00": ("Judo", d(29, 12, 2026, 18), None, "FREQ=WEEKLY;BYDAY=TU"), "tatil 3-10 Ağustos": ("Tatil", d(3, 8), d(10, 8)), "Lina'nın doğum günü 12 Mart": ("Lina'nın doğum günü", d(12, 3)), "annemi ara bu akşam": ("Annemi ara", d(29, 12, 2026, 20)), "kitapları geri ver 2 hafta sonra": ("Kitapları geri ver", d(12, 1)), "telefon 30 dakika sonra": ("Telefon", d(29, 12, 2026, 15, 30)), "yarın 14:30'da dişçi": ("Dişçi", MA), "doktor cuma günü saat 10:00": ("Doktor", d(1, 1, h=10))}}
for g, cas in AUTRES.items():
    for t, v in cas.items():
        try: r = lire(t, N, g)
        except Exception as e: ko.append((g, t, repr(e))); continue
        x = (r["titre"], r["debut"], r["fin"], r["repete"])
        if x[0] != v[0] or x[1] != v[1] or len(v) > 2 and v[2] and x[2] != v[2] or len(v) > 3 and x[3] != v[3]: ko.append((g, t, x))
assert not ko, "\n" + "\n".join(map(str, ko))
print("dates :", sum(map(len, AUTRES.values())), "phrases de plus en", len(AUTRES), "langues")
