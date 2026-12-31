"""L'envol : la configuration, le filtre de la bouée, les garde-fous. Avec --session, une vraie session Wayland sans écran (à lancer par tests/envol_session.sh)"""
import json, os, re, struct, subprocess, sys, tempfile, time, xml.dom.minidom as X
ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [p for p in (ICI + "/files", "/usr/share/djetos") if os.path.exists(p + "/djet_vol.py")][:1]
SESSION = "--session" in sys.argv
if not SESSION: os.environ["HOME"] = tempfile.mkdtemp(); [os.environ.pop(k, 0) for k in ("WAYLAND_DISPLAY", "XDG_SESSION_TYPE")]
nb = 0
def ok(t, v, plus=""): global nb; nb += 1; print(("OK   " if v else "NON  ") + t + ("" if v else f"  {plus}"), flush=True); v or (SESSION and fin(), os._exit(1))
def attend(f, s=10):
    t = time.time()
    while time.time() - t < s:
        r = f()
        if r: return r
        time.sleep(.15)
    return f()
import djet_vol_reglages as R, djet_envol as E, djet_bouee as B, djet_orchestre as O
if not SESSION:
    ok("les raccourcis de Xfce se traduisent", [R.combinaison(k) for k in ("<Primary><Alt>t", "<Super>KP_Left", "<Super><Shift>r", "Super_L", "Print", "<Hyper>x", "<Shift><Alt>Page_Up", "HomePage")] == ["C-A-t", "W-KP_Left", "W-S-r", "Super_L", "Print", None, "S-A-Prior", "XF86HomePage"])
    T = R.touches(); ok(f"{len(T)} gestes, chacun sa touche de braille", len(set(T.values())) == len(T) < 255 and all(re.fullmatch(r"braille_dots_1?2?3?4?5?6?7?8?", t) for t in T.values()))
    G = R.regions(); ok("toute disposition de L'orchestre a ses places", all(R.nom_region(c) in G for f in O.FORMES for n in range(1, 7) for c in O.cellules(f, n, .5)) and all(0 <= c[0] and c[0] + c[2] < 1.001 and c[1] + c[3] < 1.001 for c in G.values()))
    F = {"xfce4-keyboard-shortcuts": {"/commands/default/<Primary><Alt>t": "terminal", "/commands/default/<Super>e": "thunar", "/commands/custom/<Super>e": 'sh -c "a & b" <x>', "/commands/custom/<Super>f": "djet-loupe", "/commands/custom/<Super>f/startup-notify": "true", "/commands/custom/<Super>r": "", "/commands/default/<Super>r": "", "/xfwm4/default/<Alt>F4": "close_window_key", "/xfwm4/custom/<Super>Left": "tile_left_key", "/xfwm4/default/Escape": "cancel_key", "/xfwm4/custom/<Super>x": "inconnu_key"}, "xfwm4": {"/general/theme": "DjetOS & Co", "/general/title_font": "Inter Semi-Bold 13"}, "keyboard-layout": {"/Default/XkbDisable": "false", "/Default/XkbLayout": "de,fr", "/Default/XkbVariant": "nodeadkeys,"}, "pointers": {"/Pave_tactile/ReverseScrolling": "true", "/Pave_tactile/Properties/libinput_Tapping_Enabled": "0", "/Souris/RightHanded": "false"}, "xsettings": {}}
    R.xf = lambda c, p=None: F.get(c, {}).get(p, "") if p else F.get(c, {}); D = X.parseString(R.rc()); K = {k.getAttribute("key"): k for k in D.getElementsByTagName("keybind")}; com = lambda k: K[k].getElementsByTagName("action")[0].getAttribute("command")
    ok("la configuration est du XML juste, même avec des signes piégés", com("W-e") == 'sh -c "a & b" <x>' and com("C-A-t") == "terminal" and com("W-f") == "djet-loupe" and "W-r" not in K and "Escape" not in K and "W-x" not in K and K["W-Left"].getElementsByTagName("action")[0].getAttribute("direction") == "left" and K["A-F4"].getElementsByTagName("action")[0].getAttribute("name") == "Close")
    ok("les touches de son et de lumière sont reprises", com("XF86AudioRaiseVolume") == "djet-envol --son +" and K["XF86AudioMute"].getAttribute("allowWhenLocked") == "yes")
    ok("le clavier et le pavé tactile suivent Xfce", R.clavier()["XKB_DEFAULT_LAYOUT"] == "de,fr" and "<naturalScroll>yes" in R.pointeurs() and "<tap>no" in R.pointeurs() and "<leftHanded>yes" in R.pointeurs() and "<size>13</size>" in R.rc()); X.parseString(R.menu(lambda t: t + ' "&<')); ok("le menu aussi", True)
    # --- ce PC peut-il ?
    d = tempfile.mkdtemp(); os.makedirs(d + "/dri"); e = os.environ; e.update(DJET_OSR=d + "/os", DJET_DRI=d + "/dri", DJET_NVIDIA=d + "/nv"); w = lambda f, t: open(d + "/" + f, "w").write(t); E.manque = lambda: []; w("os", "VERSION_CODENAME=noble\n"); a = E.pret(); w("os", "VERSION_CODENAME=resolute\n"); b = E.pret(); w("dri/card0", ""); c = E.pret(); w("nv", "NVRM version: NVIDIA UNIX x86_64 Kernel Module  470.256.02  Thu"); f = E.pret(); w("nv", "NVRM version: NVIDIA UNIX Open Kernel Module for x86_64  595.58.03  Release"); g = E.pret()
    ok("il dit quand c'est impossible, risqué, ou bon", (a, b, c, f, g) == ([("base", True)], [("carte", True)], [], [("nvidia-vieux", True)], [("nvidia", False)]), (a, b, c, f, g))
    E.subprocess = type("S", (), {"run": staticmethod(lambda *a, **k: None)}); E.active(); a = E.choisi(), open(E.H + "/.dmrc").read(); E.revient("noir"); ok("on choisit, on revient, et on sait pourquoi", a == (True, "[Desktop]\nSession=djetos-envol\n") and not E.choisi() and E.lire()["echec"] == "noir" and "Session=xfce" in open(E.H + "/.dmrc").read())
    # --- la bouée : rien du presse-papiers ne passe, quoi que le serveur envoie
    ini = b"RFB 003.008\n" + b"\1\1" + b"\0\0\0\0" + struct.pack(">HH", 40, 30) + bytes([32, 24, 0, 1, 0, 255, 0, 255, 0, 255, 16, 8, 0, 0, 0, 0]) + struct.pack(">I", 3) + b"abc"; im = b"\0\0" + struct.pack(">H", 3) + struct.pack(">HHHHi", 0, 0, 40, 30, 16) + struct.pack(">I", 7) + b"zrlezrl" + struct.pack(">HHHHi", 0, 0, 2, 2, 0) + bytes(16) + struct.pack(">HHHHi", 0, 0, 50, 60, -223); colle = b"\3\0\0\0" + struct.pack(">I", 11) + b"mot de pass"; T = ini + im + colle + b"\2" + im + colle + colle
    f = B.Retour(); a = f.passe(T); f = B.Retour(); b = b"".join(f.passe(T[i:i + 1]) for i in range(len(T))); ok("le presse-papiers est retiré de ce qui revient, même octet par octet", a == b == ini + im + b"\2" + im)
    f = B.Filtre(True); f.passe(b"RFB 003.008\n\1\1"); m = f.passe(struct.pack(">BBHiiiii", 2, 0, 5, 7, 16, -239, 0, -223) + b"\0\0\0\0" + bytes([16]) + bytes(15)); ok("seules les images que l'on sait lire sont demandées", m[:16] == struct.pack(">BBHiii", 2, 0, 3, 16, 0, -223))
    try: g = B.Retour(); g.passe(ini + b"\xfa\0\0\0"); ok("un message inconnu coupe tout", False)
    except B.Triche: ok("un message inconnu coupe tout", True)
    print(f"{nb} vérifications réussies", flush=True); os._exit(0)
# --- une vraie session, sans écran
import djet_vol as V
RUN = os.environ["XDG_RUNTIME_DIR"]; os.environ.update(WLR_BACKENDS="headless", WLR_RENDERER="pixman", WLR_LIBINPUT_NO_DEVICES="1"); LOG = open(RUN + "/session.log", "w"); P = []
def fin():
    [p.kill() for p in P if p.poll() is None]; subprocess.run(["pkill", "-u", str(os.getuid()), "-x", "labwc"]); time.sleep(1)
def lance(*c, **k): p = subprocess.Popen(c, stdin=subprocess.DEVNULL, stdout=LOG, stderr=LOG, start_new_session=True, **k); P.append(p); return p
s = subprocess.Popen(["djet-envol-session"], stdin=subprocess.DEVNULL, stdout=LOG, stderr=LOG, start_new_session=True)
def monde():
    """l'environnement que voient les logiciels de cette session"""
    for l in subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", "xfce4-panel"], capture_output=True, text=True).stdout.split():
        try: d = dict(x.split("=", 1) for x in open(f"/proc/{l}/environ").read().split("\0") if "=" in x)
        except OSError: continue
        if "WAYLAND_DISPLAY" in d: return d
d = attend(monde, 60); ok("la session s'ouvre jusqu'à la barre", d); os.environ.update({k: v for k, v in d.items() if k in ("WAYLAND_DISPLAY", "DISPLAY", "DBUS_SESSION_BUS_ADDRESS", "PATH", "XDG_SESSION_TYPE", "GDK_BACKEND", "QT_QPA_PLATFORM", "LABWC_PID")}); V.VOL = V.vol()
ok("nos remplaçants passent devant les vieux outils", d["PATH"].startswith("/usr/share/djetos/envol:")); ok("le gardien répond", attend(lambda: V.demande("bureaux"), 40)); ok("la session se déclare arrivée", attend(lambda: os.path.exists(E.DOS + "/arrive"), 40)); D = os.environ["DISPLAY"]; sh = lambda *c, **k: subprocess.run(c, capture_output=True, text=True, timeout=30, **k)
ok("rien ne tourne pour rien (téléphone, Bluetooth, imprimante, agenda)", not sh("pgrep", "-u", str(os.getuid()), "-f", "kdeconnectd|blueman-applet|evolution-alarm|system-config-printer").stdout.strip())
subprocess.run(["pkill", "-u", str(os.getuid()), "-f", "djet-accueil"]); lance("mousepad", "--disable-server"); w = attend(lambda: next((f for f in V.fenetres() if "mousepad" in f["app"]), None), 25); ok("une fenêtre s'ouvre, le gardien la voit", w); V.demande("devant", w["id"]); time.sleep(1.5)
# --- écrire, copier, et ne pas se laisser espionner
t = "Été à Noël : 12 € « ça » ñ ü ß"; esp = subprocess.Popen(["xinput", "test-xi2", "--root"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env={**os.environ, "PATH": "/usr/bin:/bin"}) if os.path.exists("/usr/bin/xinput") else None; time.sleep(1); sh("xdotool", "type", "--clearmodifiers", "--file", "-", input=t); time.sleep(1); sh("xdotool", "key", "ctrl+a"); sh("xdotool", "key", "ctrl+c"); ok("le texte s'écrit, accents compris", attend(lambda: V.colle() == t, 5), (repr(V.colle()), V.fenetres(), V.photo(None, RUN + "/verrou.png")))
if esp:
    time.sleep(.5); esp.kill(); L = esp.stdout.read().decode(errors="replace"); ok("un espion X11 ne voit aucune touche", "RawKey" not in L and "KeyPress" not in L)
    # le même espion, dans une fenêtre X11 : il doit voir, sinon l'essai ne prouve rien
    x = lance("mousepad", "--disable-server", env={**os.environ, "GDK_BACKEND": "x11"}); attend(lambda: len(V.fenetres()) == 2, 20); time.sleep(1); esp = subprocess.Popen(["xinput", "test-xi2", "--root"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env={**os.environ, "PATH": "/usr/bin:/bin"}); time.sleep(1); sh("xdotool", "type", "abc"); time.sleep(.7); esp.kill(); L = esp.stdout.read().decode(errors="replace"); ok("il voit bien celles d'une fenêtre X11", "RawKey" in L); x.kill(); attend(lambda: len(V.fenetres()) == 1, 8)
ok("l'âge d'un texte surligné est connu", (V.demande("choix") or 99) < 30); sh("xclip", "-selection", "clipboard", input="bonjour"); ok("le presse-papiers passe", V.colle() == "bonjour" and sh("xclip", "-o", "-selection", "clipboard").stdout.strip() == "bonjour")
# --- les fenêtres
lance("thunar", os.environ["HOME"]); attend(lambda: len(V.fenetres()) == 2, 25); a, b = [f["id"] for f in V.fenetres()][:2]; lit = lambda i: next((f for f in V.fenetres() if f["id"] == i), {})
from PIL import Image; import io
im = lambda: Image.open(io.BytesIO(V.photo())).convert("RGB"); W, Ht = V.etendue(); ok("l'écran se photographie", im().size == (W, Ht)); attend(lambda: O.appelle("rien"), 30); ok("L'orchestre range côte à côte", O.appelle("range", "moitie") and attend(lambda: sorted(f["place"] for f in V.fenetres()) == ["r0-0-500-1000", "r500-0-500-1000"], 6), V.fenetres())
V.demande("reduit", b); ok("une fenêtre se réduit", attend(lambda: lit(b).get("reduite"), 4)); V.demande("devant", b); ok("et revient devant", attend(lambda: lit(b).get("active") and not lit(b)["reduite"], 4)); O.appelle("relire")
c = O.lire(); c["activites"] = [O.activite({"nom": "Un"}, 0), O.activite({"nom": "Deux & demi"}, 1)]; O.ecrire(c); V.demande("relire"); ok("les activités deviennent des bureaux", attend(lambda: V.demande("bureaux")["noms"] == ["Un", "Deux & demi"], 6), V.demande("bureaux")); O.appelle("relire")
V.demande("envoie", b, 1); ok("une fenêtre change de bureau sans nous emmener", lit(b)["bureau"] == 1 and V.demande("bureaux")["ici"] == 0); O.appelle("va", "deux et demi"); O.appelle("va", "2"); ok("« va à » change d'activité", attend(lambda: V.demande("bureaux")["ici"] == 1, 4)); V.demande("va", 0)
sh("xfconf-query", "-c", "xfce4-keyboard-shortcuts", "-p", "/commands/custom/<Super>F9", "-n", "-t", "string", "-s", f"touch {RUN}/essai-raccourci"); ok("un raccourci ajouté dans Xfce marche aussitôt", attend(lambda: 'key="W-F9"' in open(E.DOS + "/rc.xml").read(), 6) and (time.sleep(.5), V.appuie("-M", "logo", "-k", "F9", "-m", "logo"), attend(lambda: os.path.exists(RUN + "/essai-raccourci"), 5))[2])
sh("xfconf-query", "-c", "xfce4-keyboard-shortcuts", "-p", "/commands/custom/<Primary>Escape", "-n", "-t", "string", "-s", f"touch {RUN}/essai-menu"); attend(lambda: open(E.DOS + "/rc.xml").read().count("essai-menu") == 3, 6); time.sleep(.5); V.appuie("-M", "logo", "-k", "F9", "-m", "logo"); time.sleep(1); u = os.path.exists(RUN + "/essai-menu"); sh("wtype", "-k", "Super_L"); ok("la touche Windows seule ouvre le menu, pas ses combinaisons", attend(lambda: os.path.exists(RUN + "/essai-menu"), 5) and not u, u)
V.Souris().va(200, 200); ok("l'inactivité se mesure", attend(lambda: V.demande("inactif") > 1.5, 6)); r = V.demande("bureau-vide"); u = attend(lambda: lit(a)["reduite"], 4); m = V.fenetres(); r2 = V.demande("bureau-vide"); ok("montrer le bureau, puis tout remettre", u and attend(lambda: not lit(a)["reduite"], 4), (a, b, r, u, m, r2, V.fenetres()))
# --- filmer et montrer son écran
if sh("which", "ffmpeg").stdout:
    import djet_studio as S; S.VOL = True; f = RUN + "/film.mkv"; z = S.dans(S.ecran(), S.ecran()); F = S.Film(z, f, micro=False, son=False); time.sleep(3); f = F.finir(); i = json.loads(sh("ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", f).stdout or "{}"); ok("l'écran se filme", i and i["streams"][0]["width"] == z[2] and float(i["format"]["duration"]) > 1.5, i)
if sh("which", "wayvnc").stdout:
    p, x = B.partage_wayland(); x.settimeout(10); f, g = B.Filtre(True), B.Retour(); g.octets = 4; f.format = lambda n: setattr(g, "octets", n); r = b""
    def recois(n):
        global r
        while len(r) < n: q = x.recv(65536); assert q, "fermé"; r += g.passe(q)
        q, r = r[:n], r[n:]; return q
    ok("wayvnc parle le protocole attendu", recois(12) == b"RFB 003.008\n"); x.sendall(f.passe(b"RFB 003.008\n")); n = recois(1)[0]; y = recois(n); x.sendall(f.passe(b"\1")); recois(4); x.sendall(f.passe(b"\1")); h = recois(24); recois(struct.unpack(">I", h[20:24])[0]); ok("sans mot de passe dans le tunnel, à la bonne taille", 1 in y and struct.unpack(">HH", h[:4]) == (W, Ht), (y, h))
    x.sendall(f.passe(struct.pack(">BBHiii", 2, 0, 3, 7, 16, 0) + struct.pack(">BBHHHH", 3, 0, 0, 0, W, Ht))); q = recois(4); ok("la première image arrive", q[0] == 0 and struct.unpack(">H", q[2:])[0] >= 1); V.copie("secret du presse-papiers"); time.sleep(.5); x.sendall(f.passe(struct.pack(">BBHHHH", 3, 0, 0, 0, W, Ht))); time.sleep(1.5)
    try:
        while 1: x.settimeout(1); r += g.passe(x.recv(65536))
    except OSError: pass
    ok("le presse-papiers ne part pas", b"secret du" not in r); p.kill()
# --- verrouiller
lance("djet-envol", "--verrou"); ok("l'écran se verrouille", attend(lambda: sh("pgrep", "-u", str(os.getuid()), "-x", "gtklock").stdout, 10)); time.sleep(2); V.photo(None, RUN + "/verrou.png"); sh("pkill", "-u", str(os.getuid()), "-x", "gtklock")
fin(); ok("la session se ferme proprement et reste choisie", attend(lambda: s.poll() is not None, 25) and not os.path.exists(E.DOS + "/en-cours") and not E.lire().get("echec")); print(f"{nb} vérifications réussies", flush=True); os._exit(0)
