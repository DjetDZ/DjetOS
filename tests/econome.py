"""L'économe : des batteries de toutes sortes, des centaines de portables inventés qui doivent tenir jusqu'à l'heure dite, et un PC rendu comme avant.
Avec --reel : le vrai gardien, dans la session, avec de faux capteurs."""
import json, os, random, shutil, signal, subprocess, sys, tempfile, time
T = tempfile.mkdtemp(); os.environ.update(HOME=T, XDG_RUNTIME_DIR=T, DJET_ENERGIE=T + "/sys", DJET_COMPTEUR=T + "/watts", LC_ALL="fr_FR.UTF-8"); ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ICI + "/files", "/usr/share/djetos"]
import djet_econome as E, djet_econome_garde as G, djet_energie as C
nb = 0
def ok(t, v): global nb; nb += 1; print(("OK   " if v else "NON  ") + t, flush=True); v or os._exit(1)
def pose(d, **k):
    os.makedirs(d, exist_ok=True)
    for a, b in k.items(): open(f"{d}/{a}", "w").write(str(b))
    return d
PS = T + "/sys/class/power_supply"
def pc(*L):
    shutil.rmtree(T + "/sys", ignore_errors=True); os.makedirs(PS)
    for n, k in L: pose(f"{PS}/{n}", **k)
AC = lambda v: ("AC", {"type": "Mains", "online": v}); BAT = lambda **k: {"type": "Battery", "status": "Discharging", "capacity": 50, "energy_now": 25000000, "energy_full": 50000000, "energy_full_design": 60000000, "power_now": 10000000, "cycle_count": 214, **k}
# --- les capteurs
pc(AC(0), ("BAT0", BAT())); b = E.batterie(); ok("une batterie ordinaire", (round(b["now"]), round(b["plein"]), b["watts"], b["etat"], b["sante"], b["cycles"]) == (25, 50, 10, "decharge", 83, 214) and not E.branche() and round(E.reste(b, 10) / 3600, 2) == 2.3)
pc(AC(0), ("BAT1", {"type": "Battery", "status": "Discharging", "capacity": 40, "charge_now": 2000000, "charge_full": 5000000, "charge_full_design": 5000000, "current_now": 1000000, "voltage_now": 11000000, "voltage_min_design": 10000000})); b = E.batterie(); ok("une batterie comptée en ampères", (round(b["now"], 1), round(b["plein"]), round(b["watts"])) == (20, 50, 11))
pc(AC(0), ("BAT0", BAT(energy_now=5000000, energy_full=20000000, power_now=0, status="Not charging", capacity=25)), ("BAT1", BAT(energy_now=35000000, energy_full=60000000, capacity=58, power_now=8000000))); b = E.batterie(); ok("deux batteries n'en font qu'une", (b["now"], b["plein"], b["pct"], b["watts"], b["etat"]) == (40, 80, 50, 8, "decharge"))
pc(("hidpp_battery_0", {"type": "Battery", "scope": "Device", "status": "Discharging", "capacity": 20})); ok("la pile de la souris n'est pas une batterie", E.batterie() is None and E.branche() and not E.utile()); pc(("BAT0", BAT(status="Charging", power_now=30000000))); ok("sans capteur de prise, la batterie dit si on est branché", E.branche() and 0.9 * 3600 < E.pleine(E.batterie()) < 1.5 * 3600); pc(("BAT0", {"type": "Battery", "status": "Unknown"})); b = E.batterie(); ok("une batterie muette ne casse rien", b["pct"] is None and E.reste(b, 5) is None)
pc(AC(1), ("USBC", {"type": "USB", "online": 0}), ("BAT0", BAT(status="Not charging"))); ok("branché, charge arrêtée exprès", E.branche() and E.batterie()["etat"] == "garde")
# --- la charge limitée
pc(AC(1), ("BAT0", BAT(charge_control_end_threshold=100, charge_control_start_threshold=96))); r = T + "/r"; ok("limite à 80 % posée", E.pose_limite(80, r) and E._lit(PS + "/BAT0/charge_control_end_threshold") == "80" and E._lit(PS + "/BAT0/charge_control_start_threshold") == "75" and open(r).read() == "80" and E.limite()["valeur"] == 80); ok("et enlevée sans rien laisser", E.pose_limite(100, r) and not os.path.exists(r) and E.limite()["valeur"] == 100); pc(AC(1), ("BAT0", BAT(charge_types="Fast [Standard] Long_Life"))); ok("les PC qui n'ont que « longue vie »", E.limite() == {"genre": "type", "valeur": 100} and E.ecrits_limite(80) == [(PS + "/BAT0/charge_types", "Long_Life")]); pc(AC(1), ("BAT0", BAT())); pose(T + "/sys/bus/platform/drivers/ideapad_acpi/VPC2004:00", conservation_mode=0); ok("les anciens Lenovo", E.pose_limite(80, r) and E.limite() == {"genre": "ideapad", "valeur": 80}); pc(AC(1), ("BAT0", BAT())); ok("un PC qui ne sait pas faire le dit", E.limite() is None and not E.pose_limite(80, r))
# --- le compteur du processeur
Z = T + "/rapl"; os.environ["DJET_RAPL"] = C.Z = Z; pose(Z + "/intel-rapl:0", name="package-0", energy_uj=1000, max_energy_range_uj=262143328850); pose(Z + "/intel-rapl:0:0", name="core", energy_uj=5); pose(Z + "/intel-rapl:0:2", name="dram", energy_uj=0); a = C.releve(); pose(Z + "/intel-rapl:0", energy_uj=1000 + 600 * 10**6); pose(Z + "/intel-rapl:0:2", energy_uj=60 * 10**6); ok("le compteur donne des watts", C.moyenne(a, C.releve(), 60) == {"cpu": 10.0, "ram": 1.0}); pose(Z + "/intel-rapl:0", energy_uj=262143328850 - 300 * 10**6); a = C.releve(); pose(Z + "/intel-rapl:0", energy_uj=300 * 10**6); ok("et survit à son retour à zéro", C.moyenne(a, C.releve(), 60)["cpu"] == 10); C.OU = E.COMPTEUR; C.tourne(.05, 1); ok("son relevé est lu par L'économe", E._compteur() is not None); json.dump({"t": time.time(), "cpu": 12, "ram": 2}, open(E.COMPTEUR, "w")); pc(); ok("un PC fixe est estimé avec le reste de la machine", E.puissance(E.propre({}), None, True) == (44, "processeur")); json.dump({"t": time.time() - 999, "cpu": 12}, open(E.COMPTEUR, "w")); ok("un vieux relevé ne compte plus", E.puissance(E.propre({}), None, True) == (None, None))
# --- tenir jusqu'à l'heure dite : des portables inventés
al = random.Random(3); tenus = faisables = agites = trop = simples = 0
for k in range(400):
    plein = al.uniform(25, 90); fixe = al.uniform(2, 7); ecran = al.uniform(1.5, 6); cpu = al.uniform(1, 9); now = plein * al.uniform(.35, 1); lum = al.uniform(.5, 1); w_ = lambda n, c: fixe * (.94 if n >= 4 else 1) + ecran * min(lum, {2: .5, 3: .35, 4: .2}.get(n, 1)) + c * (.62 if n >= 1 else 1)
    W0, W4 = w_(0, cpu), w_(4, cpu); util = now - .04 * plein; duree = al.uniform(.6, 1.5) * util / W0 * 3600; t0 = 1.8e9; c = E.propre({"tenir": t0 + duree, "bas": 5, "tres_bas": 5}); d = E.Decideur(); t = 0; n = 0; w = None; chg = 0; niv = []
    while t < duree and now > .04 * plein: 
        c_ = cpu * al.choice((.5, .8, 1, 1.2, 1.5)); x = w_(n, c_); w = E.lisse(w, x, 60); now -= x / 60; t += 60; m = d.pas(c, {"pct": 100 * now / plein, "now": now, "plein": plein, "watts": x}, False, w, t, t0 + t); chg += m != n; n = m; niv.append(n)
    faisable = util / W4 * 3600 > duree * 1.08; tient = t >= duree; faisables += faisable; tenus += faisable and tient; agites += chg > 3 + duree / 1200
    if util / W0 * 3600 > duree * 1.25: simples += 1; trop += sum(niv) / len(niv) > 1
ok(f"tenir jusqu'à l'heure dite : {tenus} réussis sur {faisables} possibles", tenus >= faisables * .98); ok(f"sans changer sans arrêt ({agites})", agites < 8); ok(f"et sans se priver pour rien ({trop} sur {simples})", trop <= simples * .03)
d = E.Decideur(); c = E.propre({}); B = lambda p: {"pct": p, "now": p / 2, "plein": 50, "watts": 8}; ok("tout seul : rien, puis un peu, puis plus quand la batterie baisse", [d.pas(c, B(p), False, 8, i * 1000) for i, p in enumerate((90, 60, 45, 21, 19, 5))] == [0, 0, 1, 1, 2, 2] and d.pas(c, B(5), True, 8, 9000) == 0)
# --- le PC est rendu comme avant
class Faux:
    calme = 60.0
    def __init__(s): s.e = {"profil": "balanced", "lum": 90, "hz": 144.0, "effets": True, "bt": True}; s.t = ["djet-loupe.timer"]; s.j = False
    def profil(s, v=None): return s.e["profil"] if v is None else s.e.update(profil=v)
    def lumiere(s, v=None): v is not None and s.e.update(lum=v); return s.e["lum"]
    def frequence(s, v=None): v and s.e.update(hz=v[2]); return ["eDP-1", "1920x1080", s.e["hz"]]
    def effets(s, v=None): return s.e["effets"] if v is None else s.e.update(effets=v)
    def bluetooth(s, v=None): return s.e["bt"] if v is None else s.e.update(bt=v)
    def fond(s, v=None): L = s.t; s.t = [] if v is None else v; return L
    def jeu(s): return s.j
for k in range(300):
    B = Faux(); B.e.update(lum=al.choice((15, 40, 70, 100)), hz=al.choice((60.0, 144.0)), effets=al.random() < .7, bt=al.random() < .5); av = (dict(B.e), list(B.t)); c = E.propre({"mode": al.choice(E.MODES), "effets": al.random() < .8})
    for _ in range(al.randint(1, 9)): c["avant"] = json.loads(json.dumps(E.applique(al.randint(0, 4), c, B)))
    bas = B.e["lum"] <= av[0]["lum"]; c["mode"] = "auto"; c["avant"] = E.applique(0, c, B)
    if (B.e, B.t) != av or c["avant"] or not bas: ok(f"300 parcours au hasard : {B.e} au lieu de {av}", False)
ok("300 parcours au hasard : le PC est rendu comme avant, jamais plus lumineux", True); B = Faux(); c = E.propre({}); c["avant"] = E.applique(2, c, B); x = B.e["lum"]; B.e["lum"] = 75; c["avant"] = E.applique(3, c, B); y = B.e["lum"]; c["avant"] = E.applique(0, c, B); ok("la luminosité changée à la main est respectée", (x, y, B.e["lum"]) == (50, 75, 75)); B = Faux(); B.j = True; B.e["profil"] = "performance"; E.applique(2, E.propre({}), B); ok("le mode jeu garde sa puissance", B.e["profil"] == "performance")
t = time.mktime((2026, 12, 31, 16, 20, 0, 0, 0, -1)); ok("l'heure visée se dit de plusieurs façons", [E.vise(x, t) and round((E.vise(x, t) - t) / 60) for x in ("18:00", "18h", "18h05", "9:00", "+2", "+1h30", "2h30+", "non", "25:00", "demain")] == [100, 100, 105, 1000, 120, 90, 150, 0, None, None])
ok("l'heure se comprend aussi dans une phrase, en quatre langues", [(lambda v: v and round((v - t) / 60))(E.vise_dit(x, t)) for x in ("tiens jusqu'à dix-huit heures trente", "fais durer la batterie jusqu'à 18 h", "tiens jusqu'à sept heures et demie", "tiens encore deux heures", "tiens jusqu'à minuit", "tiens jusqu'à huit heures du matin", "make it last until six pm", "make the battery last until half past seven", "last another two hours", "que aguante hasta las seis y media de la tarde", "اصمد حتى الساعة السادسة مساء", "tiens bon")] == [130, 100, 190, 120, 460, 940, 100, 190, 120, 130, 100, None])
pc(AC(0), ("BAT0", BAT(capacity=15))); B = Faux(); g = G.Garde(B, lambda *a: 0); g.pas(); a = dict(B.e); B.t = ["djet-loupe.timer"]; B.e["hz"] = 144.0; g = G.Garde(B, lambda *a: 0); g.pas(); ok("un arrêt brutal en pleine économie : les économies reprennent, les vrais réglages sont gardés", B.e == a and B.t == [] and g.c["avant"]["profil"] == "balanced" and g.c["avant"]["lum"][0] == 90); os.remove(E.CONF)
# --- lire l'écran
E._cmd = lambda *a, **k: "Screen 0: minimum\nHDMI-1 connected 1920x1080+0+0\n   1920x1080     60.00*+\neDP-1 connected primary 2560x1600+0+0 (normal) 345mm\n   2560x1600    165.02*+  60.01    48.00  \n   1920x1200    165.02\nDP-1 disconnected\n"; B = E.Bureau(); ok("l'écran du portable passe de 165 à 60 images, l'autre ne bouge pas", B.frequence() == ["eDP-1", "2560x1600", 165.02] and B.calme == 60.01); E._cmd = lambda *a, **k: None; ok("sans écran de portable, rien", E.Bureau().frequence() is None and E.Bureau().profil() is None)
# --- une journée du gardien, l'horloge accélérée
for f in ("", "[]", '{"mode": 7, "bas": "x", "tenir": -4, "avant": 3, "prix": NaN}'): os.makedirs(os.path.dirname(E.CONF), exist_ok=True); open(E.CONF, "w").write(f); E.ecrire(E.lire())
ok("des réglages abîmés ne bloquent rien", E.lire()["mode"] == "auto" and E.lire()["prix"] is None); D_ = []; pc(AC(0), ("BAT0", BAT())); B = Faux(); g = G.Garde(B, lambda *a: D_.append(a)); g.tr.releve = lambda: {"firefox": 50, "bureau": 3}; t0 = 1.79e9; m = z = 0; e = 45.0
def minute(n, w, ac=0, **k):
    global m, e
    for _ in range(n): m += 60; e = max(0, min(50, e + (w if ac else -w) / 60)); pose(PS + "/BAT0", energy_now=int(e * 1e6), power_now=int(w * 1e6), capacity=int(e * 2), status="Charging" if ac else "Discharging", **k); pose(PS + "/AC", online=ac); g.pas(t0 + z + m, m, z)
minute(60, 10); j = list(g.J.values())[0]; ok("une heure à 10 W : l'énergie est comptée", abs(sum(x["kwh"] for x in g.J.values()) - .01) < .0003 and g.vif["batterie"]["etat"] == "decharge" and 2.9 < g.vif["reste"] / 3600 < 3.6); ok("le logiciel qui vide la batterie est dit une seule fois", len([1 for x in D_ if "firefox" in x[1]]) == 1); minute(152, 10); ok("à 20 %, l'écran baisse et c'est annoncé", g.n == 2 and B.e["lum"] == 50 and any("Il reste 20 %" in x[0] or "Il reste 19 %" in x[0] for x in D_)); z += 8 * 3600; e -= 3; minute(1, 10); ok("la nuit en veille est comptée à part", g.V and g.V[-1]["duree"] == 28800 and 5 < g.V[-1]["perdu"] < 7.5); minute(1, 30, 1); ok("on branche : tout revient", g.n == 0 and B.e == Faux().e and B.t and E.lire()["avant"] == {}); minute(30, 30, 1); ok("ce qui vient de la prise est compté", sum(x["secteur"] for x in g.J.values()) == 0 and g.vif["pleine"] > 0)
minute(1, 12); g.c = E.change(tenir=t0 + z + m + 9 * 3600); g.relire = True; D_.clear(); minute(60, 12); ok("un but impossible est dit, une seule fois", len([1 for x in D_ if "s'arrêtera vers" in x[1]]) == 1 and g.n == 4); minute(1, 20, 1); ok("branché, le but attend", g.n == 0 and E.lire()["tenir"] > 0); g.garde(); g2 = G.Garde(B, lambda *a: 0); ok("l'histoire survit au redémarrage", len(g2.V) == 1 and g2.J == json.loads(json.dumps(g.J)) and len(json.load(open(E.DOS + "/mesures.json"))["mesures"]) >= 40); pc(AC(0), ("BAT0", BAT(power_now=0))); g = G.Garde(Faux(), lambda *a: 0); m += 60; e = 40
for _ in range(12): m += 60; e -= 9 / 60; pose(PS + "/BAT0", energy_now=int(e * 1e6)); g.pas(t0 + m, m, 0)
ok("une batterie sans wattmètre : la puissance est déduite", 8 < g.vif["watts"] < 10)
# --- qui travaille, pour de vrai
W = E.Travail(); W.releve(); p = subprocess.Popen(["sh", "-c", "exec -a gourmand sh -c 'while :; do :; done'"] if False else [sys.executable, "-c", "while 1: pass"]); time.sleep(1.2); R = W.releve(); p.kill(); ok("un logiciel qui tourne à fond est repéré", max(R.values()) > .5)
if "--reel" in sys.argv:
    pc(AC(0), ("BAT0", BAT())); e = {**os.environ, "PYTHONPATH": sys.path[0]}; p = subprocess.Popen([sys.executable, next(f for f in (ICI + "/files/djet-econome", "/usr/local/bin/djet-econome") if os.path.exists(f)), "--garde"], env=e); att = lambda f: next((1 for _ in range(150) if f() or time.sleep(.3)), 0); att(E.etat); v = E.etat(); ok("le vrai gardien tourne", v and v["watts"] == 10); k = E._lit(f"/proc/{p.pid}/smaps_rollup"); import re; ok(f"et reste léger : {int(re.search(r'Pss: +(\d+)', k)[1]) // 1024} Mo", int(re.search(r"Pss: +(\d+)", k)[1]) < 26000); E.change(mode="economie"); G.previens(); att(lambda: (E.etat() or {}).get("niveau") == 2); ok("il obéit tout de suite", E.etat()["niveau"] == 2); a = time.process_time(); p.send_signal(signal.SIGTERM); ok("et s'arrête proprement", p.wait(40) == 0 and os.path.exists(E.DOS + "/jours.json"))
print(f"{nb} vérifications réussies"); shutil.rmtree(T, ignore_errors=True)
