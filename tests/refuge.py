"""Le refuge : soleil, couleurs, rythme des pauses, distractions, temps passé"""
import datetime as D, os, sys, tempfile; os.environ["HOME"] = T = tempfile.mkdtemp(); os.environ["XDG_RUNTIME_DIR"] = T; sys.path.insert(0, "files")
import djet_refuge as R
def pres(a, h, m, e=6): return abs(a - (h * 60 + m)) <= e
l, c = R.soleil(47.64, 6.86, D.date(2026, 6, 21), 120); assert pres(l, 5, 34) and pres(c, 21, 34); l, c = R.soleil(47.64, 6.86, D.date(2026, 12, 21), 60); assert pres(l, 8, 18) and pres(c, 16, 43)
assert R.soleil(69.6, 18.9, D.date(2026, 6, 21), 120) is None                    # soleil de minuit
assert [R.kelvin(m, 1200, 420, 3600) for m in (720, 1200, 1220, 1240, 0, 420, 440, 460)] == [6500, 6500, 5050, 3600, 3600, 3600, 5050, 6500]
assert R.rgb(6500) == (1, 1, 1) and R.rgb(3600)[0] == 1 > R.rgb(3600)[1] > R.rgb(3600)[2] > 0
assert R.minutes("23h30") == 1410 and R.minutes("7:05") == 425 and R.minutes("7") == 420 and R.minutes("25:00") is None and R.minutes("") is None
assert R.entre(60, 1200, 420) and not R.entre(720, 1200, 420) and R.entre(600, 540, 660)
M = R.DEFAUT["distractions"] + ["X", "Le Bon Coin"]; q = lambda t, c="": R.distrait(t, c, M)
assert q("Chats - YouTube - Firefox") == "YouTube" and q("Accueil / X") == "X" and q("Fenêtre", "Xfce4-terminal") is None and q("", "steam") == "Steam" and q("le bon coin : vélo") == "Le Bon Coin" and q("Rapport.odt", "libreoffice-writer") is None
r = R.Rythme(3000, 300); n = 0
while not r.bat(5, 0): n += 5
assert n == 2995; assert not r.bat(5, 0, True); assert r.bat(5, 0); r.reprend(); assert not r.bat(5, 0); assert not any(r.bat(5, 0) for _ in range(57)) and any(r.bat(5, 0) for _ in range(4))   # film : non ; plus tard : cinq minutes
r.pris(); [r.bat(5, 0) for _ in range(400)]; assert r.fait == 2000; r.bat(5, 200); assert r.fait == 2000; r.bat(5, 300); assert r.fait == 0      # une vraie absence vaut une pause
assert not R.utile() and R.utile(R.conf(soir=True)) and R.conf()["soir"]
R.note("calme", "", 600); R.note("calme", "", 300); R.note("applis", "gimp", 60); assert R.semaine("calme")[-1][1] == 900 and R.semaine("applis")[-1][1] == {"gimp": 60}
for k in range(60): R.note("calme", "", 1, (D.date(2025, 1, 1) + D.timedelta(k)).isoformat())
assert len(R.lire(R.DATA, {})) <= 36; open(R.CONF, "w").write("[1]"); assert R.conf()["duree"] == 25; print("refuge : soleil, couleurs, pauses et distractions justes")
