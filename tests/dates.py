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
