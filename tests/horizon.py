"""L'horizon : le soleil, le lieu, le moment du jour, et le respect de la photo personnelle."""
import datetime as D, json, os, sys, tempfile
os.environ["HOME"] = T = tempfile.mkdtemp(); sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "files")); import djet_horizon as Z
from zoneinfo import ZoneInfo
n = 0
def ok(t, v): global n; n += 1; print(("OK   " if v else "NON  ") + t); v or sys.exit(1)
P, A = ZoneInfo("Europe/Paris"), ZoneInfo("Africa/Algiers"); pr = lambda d, h, m: abs((d.hour * 60 + d.minute) - (h * 60 + m)) <= 3
a, b = Z.lever_coucher(D.datetime(2026, 6, 21, 12, tzinfo=P), 48.87, 2.33); ok(f"Paris, 21 juin : {a:%H:%M} et {b:%H:%M}", pr(a, 5, 47) and pr(b, 21, 58))
a, b = Z.lever_coucher(D.datetime(2026, 12, 21, 12, tzinfo=P), 48.87, 2.33); ok(f"Paris, 21 décembre : {a:%H:%M} et {b:%H:%M}", pr(a, 8, 41) and pr(b, 16, 56))
a, b = Z.lever_coucher(D.datetime(2026, 3, 20, 12, tzinfo=ZoneInfo("Australia/Sydney")), -33.87, 151.21); ok(f"Sydney, 20 mars : {a:%H:%M} et {b:%H:%M}", pr(a, 6, 58) and pr(b, 19, 6))
ok("nuit polaire et soleil de minuit", Z.lever_coucher(D.datetime(2026, 12, 21, 12, tzinfo=P), 78.2, 15.6) == (None, None) == Z.lever_coucher(D.datetime(2026, 6, 21, 12, tzinfo=P), 78.2, 15.6))
m = lambda *h, z=P, l=(48.87, 2.33): Z.moment(D.datetime(2026, *h, tzinfo=z), *l)
ok("les quatre moments", [m(10, 1, h, mi) for h, mi in ((3, 0), (7, 50), (13, 0), (19, 20), (23, 0))] == ["nuit", "aube", "jour", "soir", "nuit"]); ok("ailleurs", m(1, 5, 13, 0, z=A, l=(36.75, 3.06)) == "jour" and m(6, 21, 0, 0, l=(78.2, 15.6)) == "jour" and m(12, 21, 12, 0, l=(78.2, 15.6)) == "nuit")
ok("coordonnées", [round(x, 2) for x in Z.degres("+4852+00220")] == [48.87, 2.33] and [round(x, 2) for x in Z.degres("-335128+1511230")] == [-33.86, 151.21]); ok("lieu du fuseau", Z.lieu("Europe/Paris")[0] == "Paris" and Z.lieu("America/New_York")[0] == "New York" and Z.lieu("Rien/Ici")[0] == "Ici")
os.makedirs(T + "/.config"); json.dump({"ville": ["Belfort", "FR", 47.64, 6.86, "Europe/Paris"]}, open(T + "/.config/djetos-majordome.json", "w")); ok("la ville de la météo d'abord", Z.lieu() == ("Belfort", 47.64, 6.86))
ok("réglages par défaut", Z.conf() == {"suit": True, "accorde": False, "fixe": "nuit", "paysage": ""}); open(Z.CONF, "w").write("{abîmé"); ok("réglages abîmés", Z.conf()["suit"] is True); Z.conf(suit=False, fixe="soir"); ok("réglages gardés", Z.voulu() == "soir")
X = {"/backdrop/screen0/monitorA/workspace0/last-image": "/usr/share/djetos/wallpaper.png", "/backdrop/screen0/monitorB/workspace0/last-image": "/home/moi/photo.jpg"}; TH = ["DjetOS-Sombre"]; L = []
class R:
    def __init__(s, t=""): s.stdout = t
def faux(*c):
    if c[0] == "djet-style": L.append(c); TH[0] = "DjetOS-" + c[2].capitalize(); return R()
    if "xsettings" in c: return R(TH[0])
    if "-l" in c: return R("\n".join(X))
    p = c[c.index("-p") + 1]
    if "-s" in c: X[p] = c[-1]; return R()
    return R(X[p] + "\n")
Z.run = faux; Z.pas(); v = list(X.values()); ok("le paysage change, la photo personnelle reste", v == [Z.image("soir"), "/home/moi/photo.jpg"])
Z.conf(suit=True, accorde=True); midi, nuit = D.datetime(2026, 6, 1, 13, tzinfo=P), D.datetime(2026, 6, 1, 23, 55, tzinfo=P); ok("midi : jour et clair", Z.pas(midi) == "jour" and TH == ["DjetOS-Clair"]); Z.pas(midi); ok("un seul changement", len(L) == 1); ok("minuit : nuit et sombre", Z.pas(nuit) == "nuit" and TH == ["DjetOS-Sombre"])
TH[0] = "HighContrast"; Z.pas(midi); ok("le grand contraste n'est jamais remplacé", TH == ["HighContrast"]); Z.remettre(); ok("retour au paysage", "/home/moi/photo.jpg" not in X.values()); print(n, "OK")
