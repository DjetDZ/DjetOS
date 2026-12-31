"""L'orchestre : les dispositions, les réglages, la reconnaissance des noms.
Avec --ecran, dans un écran vide (DISPLAY) : un vrai gestionnaire de fenêtres, de vraies fenêtres, et on mesure où elles sont."""
import json, os, random, subprocess, sys, tempfile, time
VRAI = "--ecran" in sys.argv; T = tempfile.mkdtemp(); os.environ.update(HOME=T, XDG_CONFIG_HOME=T + "/.config", XDG_RUNTIME_DIR=T); os.chmod(T, 0o700); ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ICI + "/files", "/usr/share/djetos"]
import djet_orchestre as O
nb = 0
def ok(t, v): global nb; nb += 1; print(("OK   " if v else "NON  ") + t, flush=True); v or "C" in globals() and print("où en sont les fenêtres :", [(w.get_name(), C.boite(w), C.x.etat(w.get_xid()), C.x.minimum(w.get_xid()), C.x.bords(w.get_xid()), str(w.get_actions())) for w in C.fenetres(reduites=True)], "écrans :", C.zones(), "erreurs :", open(T + "/garde.log").read()[-2000:] if os.path.exists(T + "/garde.log") else "", flush=True); v or fin(1)
def fin(c): [p.terminate() for p in PROC]; os._exit(c)
PROC = []
def croise(a, b): return min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]) > 0 and min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]) > 0
# --- les dispositions
m = True
for z in ((0, 0, 1280, 756), (1920, 40, 1080, 1880), (0, 0, 3440, 1400), (0, 0, 1024, 560)):
    for f in ("auto",) + O.FORMES:
        for n in range(1, 10):
            for r in (.2, .5, .63, .8):
                for g in (0, 8, 16): D = O.boites(f, n, z, r, g); m = m and len(D) == n and all(z[0] <= x and z[1] <= y and x + l <= z[0] + z[2] and y + h <= z[1] + z[3] for x, y, l, h in D) and (n > 6 or z[3] < 700 or not any(croise(a, b) for i, a in enumerate(D) for b in D[:i])) and (g or abs(sum(l * h for _, _, l, h in D) / z[2] / z[3] - 1) < .02)
ok("toutes les dispositions, de une à neuf fenêtres : rien ne dépasse, rien ne se recouvre, rien n'est perdu", m)
z = (0, 0, 1280, 756); D = O.boites("principal", 3, z, O.convient("principal", 3, z, .5, 8, [(748, 400), (200, 90), (200, 90)]), 8); ok("une fenêtre qui réclame de la largeur en obtient", D[0][2] >= 748 and D[1][2] >= 200); ok("un partage qui convient ne bouge pas", O.convient("moitie", 2, z, .37, 8, [(100, 100), (100, 100)]) == .37)
ok("collée à gauche : il reste la droite", O.reste((0, 0, 640, 756), z) == [(640, 0, 640, 756)]); ok("collée dans un coin : il reste trois places", len(O.reste((640, 0, 640, 378), z)) == 3); ok("au milieu, ou en grand : rien à proposer", O.reste((200, 100, 600, 400), z) == [] and O.reste((0, 0, 1280, 756), z) == []); ok("en haut : il reste le bas", O.reste((0, 0, 1280, 378), z) == [(0, 378, 1280, 378)])
# --- les réglages, même abîmés
os.makedirs(T + "/.config", exist_ok=True)
for t in ("", "[]", "{", '{"activites": 3}', '{"activites": [1, null, {"nom": ["x"], "places": {"a": [1, 2], "b": [0, 0, 9e99, 1]}, "ouvre": "rm", "couleur": "red;", "part": 7, "forme": "x"}], "marge": -4}'): open(O.CONF, "w").write(t); c = O.lire(); O.ecrire(c)
ok("des réglages abîmés ne bloquent rien", len(c["activites"]) == 3 and c["marge"] == 8 and c["activites"][2]["places"] == {} and c["activites"][2]["ouvre"] == [] and c["activites"][2]["part"] == .5); A = [O.activite({"nom": n}, i) for i, n in enumerate(("Bureau", "Études", "Jeux vidéo"))]
ok("on retrouve une activité par son nom, son numéro, ou à peu près", [O.trouve(x, A) for x in ("etudes", "3", "jeu video", "ÉTUDE", "cuisine", "9", "")] == [1, 2, 2, 1, None, None, None]); ok("tout se relit comme écrit", (O.ecrire({"activites": A, "propose": False, "marge": 16}), O.lire())[1] == {"activites": A, "propose": False, "marge": 16, "neuf": False})
if not VRAI: print(f"{nb} vérifications réussies"); fin(0)
# --- pour de vrai
os.remove(O.CONF); BUS = f"unix:path={T}/bus"; os.environ["DBUS_SESSION_BUS_ADDRESS"] = BUS; os.environ["GDK_BACKEND"] = "x11"
def lance(*c): p = subprocess.Popen(c, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True); PROC.append(p); return p
lance("dbus-daemon", "--session", "--address=" + BUS, "--nofork"); time.sleep(1); xf = lambda *a: subprocess.run(["xfconf-query", *a], capture_output=True, text=True).stdout.strip(); xf("-c", "xfwm4", "-p", "/general/wrap_windows", "-n", "-t", "bool", "-s", "false"); xf("-c", "xfwm4", "-p", "/general/workspace_count", "-n", "-t", "int", "-s", "1"); lance("xfwm4", "--compositor=off"); time.sleep(2)
CMD = next(x for x in (ICI + "/files/djet-orchestre", "/usr/local/bin/djet-orchestre") if os.path.exists(x)); dit = lambda *a: subprocess.run([sys.executable, CMD, *a], capture_output=True, text=True).returncode
from djet_orchestre_fen import Chef, Gtk, GLib
def attend(f, s=12):
    n = time.monotonic() + s
    while time.monotonic() < n:
        while Gtk.events_pending(): Gtk.main_iteration()
        try: v = f()
        except Exception: v = None
        if v: return v
        time.sleep(.1)
    return False
C = Chef(); F = lambda i=0, tout=False: C.fenetres(i, tout); B = lambda i=0: [C.boite(w) for w in F(i)]; pres = lambda a, b, t=6: all(abs(x - y) <= t for x, y in zip(a, b))
def range_bien(n, i=0): b = B(i); return len(b) == n and not any(croise((x[0] + 12, x[1] + 12, x[2] - 24, x[3] - 24), (y[0] + 12, y[1] + 12, y[2] - 24, y[3] - 24)) for k, x in enumerate(b) for y in b[:k]) and sum(l * h for _, _, l, h in b) > .9 * C.zones()[0][2] * C.zones()[0][3]
os.environ["DJET"] = "1"; [(lance("mousepad", "--disable-server"), attend(lambda n=n: len(F()) == n, 25)) for n in (1, 2)]; ok("deux fenêtres ouvertes", len(F()) == 2); avant = sorted(B())
ok("sans gardien, « côte à côte » marche déjà", dit("--range", "moitie") == 0 and attend(lambda: range_bien(2))); PROC.append(subprocess.Popen([sys.executable, CMD, "--garde"], stdout=open(T + "/garde.log", "w"), stderr=subprocess.STDOUT, start_new_session=True)); ok("le gardien répond", attend(lambda: O.appelle("rien"), 20)); O.appelle("range", "bandes"); ok("l'une au-dessus de l'autre", attend(lambda: range_bien(2) and all(b[2] > 1000 * C.zones()[0][2] / 1280 for b in B()))); O.appelle("defait"); ok("« remettre comme avant » les remet côte à côte", attend(lambda: range_bien(2) and all(b[2] < .6 * C.zones()[0][2] for b in B())))
[w.maximize() for w in F()]; attend(lambda: all(w.is_maximized() for w in F())); O.appelle("range", "deuxtiers"); ok("deux fenêtres agrandies se rangent aussi", attend(lambda: range_bien(2) and not any(w.is_maximized() for w in F()))); O.appelle("range", "moitie"); attend(lambda: 0, 1.5)
O.appelle("seules", "on"); lance("mousepad", "--disable-server"); ok("une troisième arrive et prend sa place toute seule", attend(lambda: range_bien(3), 25)); F()[0].close(C.heure()); ok("elle s'en va, les autres reprennent la place", attend(lambda: range_bien(2))); F()[0].minimize(); ok("réduite, elle laisse tout l'écran à l'autre", attend(lambda: range_bien(1))); [w.unminimize(C.heure()) for w in F(0, True)]; ok("elle revient, tout se partage", attend(lambda: range_bien(2))); O.appelle("seules", "off")
c = O.lire(); app = next(i for i in C.logiciels.infos if "mousepad" in i.lower() and "settings" not in i.lower()); th = next(i for i in C.logiciels.infos if i in ("thunar.desktop",)); c["activites"].append(O.activite({"nom": "Travail", "ouvre": [app], "lance": True, "calme": True, "places": {app: [.25, .125, .5, .5]}, "toujours": [th]}, 1)); O.ecrire(c); O.noms_bureaux(c["activites"]); O.appelle("relire"); ok("la nouvelle activité a son bureau", attend(lambda: len(C.bureaux()) == 2 and C.bureaux()[1].get_name() == "Travail"))
ok("on y va par son nom", dit("--va", "travail") == 0 and attend(lambda: C.ici() == 1)); W, H = C.zones()[0][2:]; ok("elle ouvre son logiciel, à la place gardée", attend(lambda: len(F(1)) == 1 and pres(B(1)[0], (W * .25, B(1)[0][1], W * .5, B(1)[0][3]), 12), 30)); ok("les notifications se taisent", attend(lambda: xf("-c", "xfce4-notifyd", "-p", "/do-not-disturb") == "true")); dit("--va", "1"); ok("et reviennent quand on la quitte", attend(lambda: C.ici() == 0) and attend(lambda: xf("-c", "xfce4-notifyd", "-p", "/do-not-disturb") == "false"))
lance("thunar", T); ok("un logiciel « toujours ici » s'ouvre dans son activité, et on l'y suit", attend(lambda: any("thunar" in (w.get_class_group_name() or "").lower() for w in F(1)) and C.ici() == 1, 30)); dit("--va", "1"); attend(lambda: C.ici() == 0); dit("--va", "2"); time.sleep(2); ok("revenir dans l'activité ne rouvre rien", attend(lambda: len(F(1)) == 2)); ok("une activité inconnue est refusée", dit("--va", "cuisine") == 1)
C.c = O.lire(); n = len(F(0)) + len(F(1)); ok("on retient ce qui est ouvert", C.garde(1) == 2 and len(O.lire()["activites"][1]["places"]) == 2); C.supprime(1); O.appelle("relire"); ok("une activité effacée rend ses fenêtres, rien n'est fermé", attend(lambda: len(C.bureaux()) == 1 and len(F(0)) == n)); print(f"{nb} vérifications réussies"); fin(0)
