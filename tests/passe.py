"""Le passe-mondes : la carte du clavier, la lecture des .apk, le menu (sans Android ni Internet)"""
import os, re, struct, sys, tempfile, zipfile
T = tempfile.mkdtemp(); os.environ.update(HOME=T, XDG_RUNTIME_DIR=T, DJET_PASSE=T + "/p"); D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "files"); sys.path.insert(0, D); import djet_passe as P
n = 0
def ok(x, quoi):
    global n; n += 1
    if not x: sys.exit(f"RATÉ : {quoi}")
def souci(f, *a):
    try: f(*a); return ""
    except P.Souci as x: return str(x)
# --- le clavier
B = open(D + "/clavier-android.kcm").read()
fr = {2: "&1", 3: "é2~\u0303", 11: "à0@", 12: ")°]", 16: "aA", 17: "zZ", 26: "\u0302\u0308", 30: "qQ", 39: "mM", 44: "wW", 50: ",?", 51: ";.", 52: ":/", 53: "!§", 86: "<>", 40: "ù%", 43: "*µ", 18: "eE€"}
c = P.carte(fr, B); K = re.findall(r"^key (\w+) \{", c, re.M); M = dict(re.findall(r"^map key (\d+) (\w+)", c, re.M)); bloc = lambda k: re.search(rf"^key {k} \{{(.*?)^\}}", c, re.M | re.S)[1]
ok(len(K) == len(set(K)), "une touche n'est décrite qu'une fois"); ok(len(M) == len(fr) == len(set(M.values())), "chaque touche a son nom")
ok(M["16"] == "A" and M["30"] == "Q" and M["39"] == "M" and M["2"] == "1" and M["11"] == "0", "AZERTY : A à la place du Q, chiffres avec Maj"); ok(M["50"] == "COMMA" and M["51"] == "SEMICOLON", "ponctuation à sa place")
ok("base: 'a'" in bloc("A") and "shift, capslock: 'A'" in bloc("A"), "lettres et majuscules"); ok("ralt: '\\u20ac'" in bloc("E"), "AltGr + E"); ok("base: '\\u00e0'" in bloc("0") and "ralt: '@'" in bloc("0"), "à et @"); ok("base: '\\u0302'" in c, "accent circonflexe mort")
ok("NUMPAD_7" in K and "ENTER" in K and "type FULL" in c, "le reste du clavier est gardé"); ok(len(K) == len(re.findall(r"^\}$", c, re.M)), "blocs bien fermés")
ar = P.carte({16: "ض\u064e", 17: "صً"}, B); ok("map key 16 Q" in ar and "base: '\\u0636'" in ar, "clavier arabe"); ok(P.signe("'") == "'\\''" and P.signe("\\") == "'\\\\'", "caractères à protéger")
tr_ = P.carte({23: "ıI", 40: "iİ"}, B); ok("map key 40 I" in tr_ and "map key 23 " in tr_, "clavier turc"); ok(P.carte({}, B).startswith(B[:200]), "clavier inconnu : celui d'Android")
# --- les .apk
def axml(paquet, mini, utf8=False):
    S = ["package", "minSdkVersion", "manifest", "uses-sdk", paquet]; d = b""; o = []
    for s in S: o.append(len(d)); d += bytes([len(s), len(s)]) + s.encode() + b"\0" if utf8 else struct.pack("<H", len(s)) + s.encode("utf-16-le") + b"\0\0"
    d += b"\0" * (-len(d) % 4); p = struct.pack("<HHIIIIII", 1, 28, 28 + 4 * len(S) + len(d), len(S), 0, 256 if utf8 else 0, 28 + 4 * len(S), 0) + struct.pack(f"<{len(S)}I", *o) + d
    def el(nom, a, brut, ty, v): return struct.pack("<HHIIIII", 0x102, 16, 56, 1, 0xffffffff, 0xffffffff, nom) + struct.pack("<HHHHHH", 20, 20, 1, 0, 0, 0) + struct.pack("<IIIHBBI", 0xffffffff, a, brut, 8, 0, ty, v)
    c = p + el(2, 0, 4, 3, 4) + el(3, 1, 0xffffffff, 16, mini); return struct.pack("<HHI", 3, 8, 8 + len(c)) + c
def apk(nom, *libs, m=None, autres=()):
    f = f"{T}/{nom}.apk"
    with zipfile.ZipFile(f, "w") as z:
        m is not None and z.writestr("AndroidManifest.xml", m); [z.writestr(f"lib/{l}/libx.so", b"x") for l in libs]; [z.writestr(a, b"x") for a in autres]
    return f
for u in (0, 1): ok(P.lire_apk(apk("a", m=axml("org.exemple.appli", 21, u))) == ("org.exemple.appli", True, False), "appli simple")
ok(P.lire_apk(apk("b", "arm64-v8a", "armeabi-v7a", m=axml("org.b.c", 21)))[1] is False, "appli pour téléphone seulement"); ok(P.lire_apk(apk("c", "arm64-v8a", "x86_64", m=axml("org.b.c", 21)))[1], "appli pour PC aussi"); ok(P.lire_apk(apk("d", m=axml("org.b.c", 35)))[2], "Android trop ancien pour elle")
ok(souci(P.lire_apk, apk("e", m=axml("rm -rf", 21))) == "apk", "nom de paquet douteux"); ok(souci(P.lire_apk, apk("f")) == "apk", "sans manifeste"); ok(souci(P.lire_apk, apk("g", autres=("base.apk", "split.apk"))) == "morceaux", "appli en morceaux"); open(T + "/h.apk", "w").write("non"); ok(souci(P.lire_apk, T + "/h.apk") == "apk", "pas une archive"); ok(souci(P.lire_apk, apk("i", m=axml("org.b.c", 21)[:60])) == "apk", "manifeste coupé")
# --- le menu, les tailles, l'état
os.makedirs(P.MENU); open(P.MENU + "/waydroid.org.fdroid.fdroid.desktop", "w").write("[Desktop Entry]\nName=F-Droid\nExec=waydroid app launch org.fdroid.fdroid\nIcon=/rien.png\n"); open(P.MENU + "/waydroid.com.android.settings.desktop", "w").write("[Desktop Entry]\nName=Paramètres\nNoDisplay=true\nIcon=x\n"); open(P.MENU + "/waydroid.x.desktop", "w").write("abîmé")
ok([a[:2] for a in P.applis()] == [("org.fdroid.fdroid", "F-Droid"), ("com.android.settings", "Paramètres")], "applis du menu, les siennes d'abord"); ok(P.etat() == "" and not P.pret(), "éteint, pas installé"); ok(souci(P.ouvre, "x; reboot") == "apk", "nom douteux refusé")
ok(P.taille((1366, 740)) == (480, 684), "petit écran"); P.garde({"taille": "tablette"}); ok(P.taille((1920, 1050)) == (1080, 720), "tablette"); P.garde({"taille": "grand"}); ok(P.taille((1920, 1050)) == (1896, 992), "tout l'écran"); open(P.DOS + "/reglages.json", "w").write("[]"); ok(P.taille((1920, 1050))[0] == 480, "réglages abîmés")
print(f"Le passe-mondes : {n} vérifications, tout va bien.")
