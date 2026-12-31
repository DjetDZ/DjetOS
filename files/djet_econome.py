"""L'économe : mesure ce que le PC consomme, prévoit combien de temps la batterie tient, et fait des économies quand il le faut. Aucune fenêtre ici."""
import datetime as D, glob, json, os, re, shutil, subprocess, time
from djet_vol import VOL
SYS = os.environ.get("DJET_ENERGIE", "/sys"); PROC = os.environ.get("DJET_PROC", "/proc"); H = os.path.expanduser("~"); CONF = H + "/.config/djetos-econome.json"; DOS = H + "/.local/share/djetos/econome"; VIF = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "djetos-econome.json"); PID = VIF[:-5] + ".pid"; COMPTEUR = os.environ.get("DJET_COMPTEUR", "/run/djetos-energie/watts")
MODES = ("auto", "economie", "equilibre", "force"); MAX = 4; PAUSES = ("djet-loupe.timer", "djet-phenix.timer", "djet-sauvegarde.timer")
def _lit(f, d=""):
    try: return open(f, encoding="utf-8", errors="replace").read().strip()
    except OSError: return d
def _nb(f):
    try: return float(_lit(f))
    except ValueError: return None
def borne(x, a, b): return max(a, min(b, x))
# --- les réglages
def propre(d):
    d = d if isinstance(d, dict) else {}; n = lambda k, v, a, b: borne(d[k], a, b) if isinstance(d.get(k), (int, float)) and not isinstance(d.get(k), bool) and d[k] == d[k] else v; o = lambda k, v: d[k] if isinstance(d.get(k), bool) else v
    s2 = int(n("tres_bas", 20, 5, 60)); return {"mode": d.get("mode") if d.get("mode") in MODES else "auto", "bas": max(s2, int(n("bas", 50, 5, 100))), "tres_bas": s2, "luminosite": o("luminosite", True), "effets": o("effets", True), "frequence": o("frequence", True), "bluetooth": o("bluetooth", True), "gourmands": o("gourmands", True), "prix": n("prix", None, 0, 1000), "prise": d["prise"] if isinstance(d.get("prise"), str) else "", "suivre": o("suivre", False), "tenir": n("tenir", 0, 0, 1e11), "base": n("base", None, 0, 500), "typique": n("typique", None, .3, 400), "avant": d["avant"] if isinstance(d.get("avant"), dict) else {}}
def lire():
    try: return propre(json.load(open(CONF, encoding="utf-8")))
    except (OSError, ValueError): return propre({})
def ecrire(c): os.makedirs(os.path.dirname(CONF), exist_ok=True); json.dump(c, open(CONF + "~", "w", encoding="utf-8"), ensure_ascii=False); os.replace(CONF + "~", CONF)
def change(**k): c = lire(); c.update(k); c = propre(c); ecrire(c); return c
# --- la batterie
def _alims(): return sorted(glob.glob(SYS + "/class/power_supply/*"))
def _piles(): return [d for d in _alims() if _lit(d + "/type") == "Battery" and _lit(d + "/scope") != "Device" and _lit(d + "/present", "1") != "0"]
def branche():
    L = [_lit(d + "/online") for d in _alims() if _lit(d + "/type") in ("Mains", "USB", "Wireless") and _lit(d + "/scope") != "Device"]
    if any(x not in ("", "0") for x in L): return True
    E = [_lit(d + "/status") for d in _piles()]; return "Discharging" not in E if E else True
def _une(d):
    v = _nb(d + "/voltage_min_design") or _nb(d + "/voltage_now") or 0; r = {}
    for k in ("now", "full", "full_design"):
        x = _nb(f"{d}/energy_{k}"); c = _nb(f"{d}/charge_{k}"); r[k] = x / 1e6 if x is not None else c * v / 1e12 if c is not None and v else None
    w = _nb(d + "/power_now"); i = _nb(d + "/current_now"); u = _nb(d + "/voltage_now") or v; w = abs(w) / 1e6 if w else abs(i) * u / 1e12 if i and u else None; w = w if w and w > .2 else None; p = _nb(d + "/capacity")
    if r["full"] and r["full"] < 1: r = dict.fromkeys(r)          # une batterie qui dit n'importe quoi
    if r["now"] is None and p is not None and r["full"]: r["now"] = r["full"] * p / 100
    return {"pct": p, "now": r["now"], "plein": r["full"], "neuf": r["full_design"], "watts": w, "etat": _lit(d + "/status"), "cycles": int(_nb(d + "/cycle_count") or 0)}
def batterie():
    """toutes les batteries du PC réunies, ou None. Énergies en Wh, puissance en W"""
    L = [_une(d) for d in _piles()]
    if not L: return None
    S = lambda k: sum(x[k] for x in L) if all(x[k] is not None for x in L) else None; now, plein, neuf = S("now"), S("plein"), S("neuf"); E = {x["etat"] for x in L}; P = [x["pct"] for x in L if x["pct"] is not None]
    pct = borne(100 * now / plein, 0, 100) if now is not None and plein and len(L) > 1 else sum(P) / len(P) if P else 100 * now / plein if now is not None and plein else None
    etat = "decharge" if "Discharging" in E else "charge" if "Charging" in E else "plein" if "Full" in E else "garde"          # « garde » : branché, la charge s'arrête exprès
    W = [x["watts"] for x in L if x["watts"] and x["etat"] in ("Discharging", "Charging")]; return {"pct": pct, "now": now, "plein": plein, "neuf": neuf, "watts": sum(W) if W else None, "etat": etat, "cycles": max(x["cycles"] for x in L), "sante": round(borne(100 * plein / neuf, 0, 100)) if plein and neuf else None}
# --- la charge arrêtée avant 100 %, pour que la batterie vieillisse moins vite
def limite():
    """{"genre", "valeur"} : ce que ce PC sait faire, ou None"""
    for d in _piles():
        v = _nb(d + "/charge_control_end_threshold")
        if v is not None: return {"genre": "seuil", "valeur": int(v) or 100}
        t = _lit(d + "/charge_types")
        if "Long_Life" in t or "Long Life" in t: return {"genre": "type", "valeur": 80 if re.search(r"\[Long.Life\]", t) else 100}
    for f in glob.glob(SYS + "/bus/platform/drivers/ideapad_acpi/VPC*/conservation_mode"): return {"genre": "ideapad", "valeur": 80 if _lit(f) == "1" else 100}
    return None
def ecrits_limite(n):
    """(root) les fichiers à écrire, dans l'ordre"""
    n = int(borne(n, 50, 100)); l = limite(); F = []
    if not l: return []
    if l["genre"] == "ideapad": return [(f, "1" if n < 100 else "0") for f in glob.glob(SYS + "/bus/platform/drivers/ideapad_acpi/VPC*/conservation_mode")]
    for d in _piles():
        if l["genre"] == "type":
            t = _lit(d + "/charge_types").replace("[", "").replace("]", "").split(); F.append((d + "/charge_types", next((x for x in t if x in (("Long_Life",) if n < 100 else ("Standard", "Fast", "Adaptive"))), "Long Life" if n < 100 else "Standard")))
        elif os.path.exists(d + "/charge_control_end_threshold"):
            bas = d + "/charge_control_start_threshold"
            if os.path.exists(bas): F += [(bas, "0")]          # le début doit rester sous la fin, quel que soit l'ordre
            F.append((d + "/charge_control_end_threshold", str(n)))
            if os.path.exists(bas) and n < 100: F.append((bas, str(n - 5)))
    return F
def pose_limite(n, garde="/etc/djetos/charge"):
    """(root) la pose et la retient : le service djet-charge la refait à chaque démarrage"""
    for f, v in ecrits_limite(n):
        try: open(f, "w").write(v)
        except OSError: pass
    l = limite(); bon = bool(l) and (l["valeur"] < 100) == (n < 100)
    if n >= 100: os.path.exists(garde) and os.remove(garde)
    elif bon: os.makedirs(os.path.dirname(garde) or ".", exist_ok=True); open(garde, "w").write(str(n))
    return bon
# --- la puissance
def _gpu():
    w = 0; vu = False
    for h in glob.glob(SYS + "/class/drm/card*/device/hwmon/hwmon*"):
        if _lit(h + "/../../power/runtime_status", "active") != "active": continue          # une carte endormie le reste
        x = _nb(h + "/power1_average"); x = _nb(h + "/power1_input") if x is None else x
        if x: w += x / 1e6; vu = True
    if not _piles() and shutil.which("nvidia-smi"):
        try: w += sum(float(x) for x in subprocess.run(["nvidia-smi", "--query-gpu=power.draw", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5).stdout.split() if re.fullmatch(r"[\d.]+", x)); vu = True
        except (OSError, subprocess.SubprocessError): pass
    return w if vu else None
def _compteur():
    """le relevé du service djet-energie : {"psys", "cpu", "ram"} en watts, moyenne de la dernière minute"""
    try: d = json.load(open(COMPTEUR)); return d if time.time() - d["t"] < 200 else None
    except (OSError, ValueError, KeyError, TypeError): return None
def watts_prise(ref):
    import djet_foyer as F
    i, _, n = ref.partition("|")
    for c in F.lire()["liens"]:
        if c["id"] == i: return next((e.get("watts") for e in F.MARQUES[c["marque"]].lit(c) if str(e.get("n", "")) == n), None)
def puissance(c, b, br):
    """(watts, source) : « batterie » et « prise » sont mesurés, « compteur » et « processeur » en partie estimés, None si on ne sait pas"""
    if b and not br and b["watts"]: return b["watts"], "batterie"
    if c["prise"] and br:
        try: w = watts_prise(c["prise"])
        except Exception: w = None
        if w is not None: return max(0, w - (b["watts"] or 0 if b and b["etat"] == "charge" else 0)), "prise"
    m = _compteur()
    if m and m.get("psys"): return m["psys"], "compteur"
    if m and m.get("cpu"): return m["cpu"] + (m.get("ram") or 0) + (_gpu() or 0) + (c["base"] if c["base"] is not None else 6 if b else 30), "processeur"
    return None, None
# --- qui fait travailler le PC
SOCLE = {"systemd", "xfce4-session", "xfce4-panel", "xfdesktop", "lightdm", "init", "xfwm4", "dbus-daemon", "dbus-broker", "sh", "bash", "djet-session", "login", "xinit", "sshd", "Thunar", "thunar"}
def _nom(p):
    c = _lit(f"{PROC}/{p}/cmdline").replace("\0", "\n").split("\n"); n = os.path.basename(c[0]) if c and c[0] else _lit(f"{PROC}/{p}/comm")
    if re.match(r"python|perl|gjs|node$|java$|sh$|bash$|timeout$|env$|nice$|ionice$|setsid$", n): n = next((os.path.basename(x) for x in c[1:] if x and not re.match(r"-|\d+[smhd]?$|\w+=", x)), n)
    return re.sub(r"[^\w.+-].*", "", n)[:40] or "?"
class Travail:
    """le temps de processeur de chaque logiciel, d'une minute à l'autre ; les processus d'un logiciel comptent ensemble"""
    def __init__(s): s.avant = {}; s.noms = {}
    def releve(s):
        P = {}; h = os.sysconf("SC_CLK_TCK"); moi = os.getuid()
        for p in os.listdir(PROC):
            if p.isdigit():
                t = _lit(f"{PROC}/{p}/stat"); i = t.rfind(")")
                if i > 0: f = t[i + 2:].split(); P[p] = (f[1], (int(f[11]) + int(f[12])) / h, f[19], t[t.find("(") + 1:i])
        R = {}
        for p, (_pp, t, ne, _n) in P.items():
            v = s.avant.get(p); d = t - (v[1] if v and v[2] == ne else 0 if s.avant else t)
            if d > 0: n = s.a_qui(p, P, moi); R[n] = R.get(n, 0) + d
        s.avant = P; s.noms = {k: v for k, v in s.noms.items() if k[0] in P and P[k[0]][2] == k[1]}; return R
    def a_qui(s, p, P, moi):
        k = (p, P[p][2])
        if k in s.noms: return s.noms[k]
        try: autre = os.stat(f"{PROC}/{p}").st_uid != moi
        except OSError: autre = True
        if autre: n = "systeme"
        else:
            q = p; vus = 0
            while vus < 40 and P[q][0] in P and P[P[q][0]][3] not in SOCLE and P[P[q][0]][3] not in ("(sd-pam)",) and P[q][0] not in ("0", "1", "2"): q = P[q][0]; vus += 1
            n = _nom(q)
            if P[q][3] in SOCLE and q == p: n = "bureau"
        s.noms[k] = n; return n
# --- la prévision
def lisse(w, x, dt, demi=600): return x if w is None else w + (x - w) * (1 - .5 ** (dt / demi))
def reste(b, w):
    """secondes avant l'arrêt, en gardant les 4 derniers pour cent"""
    return None if not b or not w or b["now"] is None or not b["plein"] else max(0, b["now"] - .04 * b["plein"]) / w * 3600
def pleine(b, seuil=100):
    if not b or b["etat"] != "charge" or not b["watts"] or b["now"] is None or not b["plein"]: return None
    but = b["plein"] * seuil / 100; m = b["plein"] * .8; vite = max(0, min(but, m) - b["now"]); lent = max(0, but - max(m, b["now"])); return (vite + lent * 1.9) / b["watts"] * 3600          # la fin de charge ralentit
class Decideur:
    """à quel point économiser, de 0 (rien) à 4 (tout). Ne change jamais deux fois en moins de quatre minutes, sauf au débranchement"""
    def __init__(s): s.n = 0; s.t = -1e9; s.sec = True
    def pas(s, c, b, br, w, t, horloge=None):
        horloge = horloge or time.time()
        if br or not b: s.sec = True; s.n = 2 if c["mode"] == "economie" else 0; return s.n
        neuf = s.sec; s.sec = False; p = b["pct"] if b["pct"] is not None else 100; n = 2 if c["mode"] == "economie" else 0 if c["mode"] != "auto" else 2 if p <= c["tres_bas"] else 1 if p <= c["bas"] else 0
        if c["tenir"] > horloge and w:
            if not neuf and t - s.t < 240: return s.n
            d = reste(b, w); il_faut = c["tenir"] - horloge; v = s.n
            if d < il_faut * 1.03: v = min(MAX, s.n + (2 if d < il_faut * .7 else 1))
            elif s.n and d > il_faut * 1.45 and t - s.t >= 720 and il_faut > 900: v = s.n - 1
            n = max(v, 0 if c["mode"] == "auto" else n)
        elif not neuf and n < s.n and t - s.t < 240: return s.n
        if n != s.n: s.n = n; s.t = t
        return n
# --- agir
def _cmd(*a, t=8):
    try: r = subprocess.run(a, capture_output=True, text=True, timeout=t); return r.stdout if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError): return None
class Bureau:
    """ce qu'on change sur le PC. Tout ce qui est changé est noté avant, dans les réglages, et rendu à la fin même après une coupure"""
    PP = ("net.hadess.PowerProfiles", "/net/hadess/PowerProfiles", "net.hadess.PowerProfiles")
    def profil(s, v=None):
        if v is None: m = re.search(r'"([\w-]+)"', _cmd("busctl", "--system", "get-property", *s.PP, "ActiveProfile") or ""); return m and m[1]
        return _cmd("busctl", "--system", "set-property", *s.PP, "ActiveProfile", "s", v) is not None
    def _ecran(s): L = sorted(glob.glob(SYS + "/class/backlight/*"), key=lambda d: {"firmware": 0, "platform": 1}.get(_lit(d + "/type"), 2)); return L[0] if L else None
    def lumiere(s, v=None):
        """en pour cent ; None s'il n'y a pas de rétroéclairage"""
        d = s._ecran(); m = _nb(d + "/max_brightness") if d else None
        if not m: return None
        if v is None: return round(100 * (_nb(d + "/brightness") or 0) / m)
        _cmd("busctl", "--system", "call", "org.freedesktop.login1", "/org/freedesktop/login1/session/auto", "org.freedesktop.login1.Session", "SetBrightness", "ssu", "backlight", os.path.basename(d), str(max(1, round(m * v / 100)))); return s.lumiere()
    def frequence(s, v=None):
        """(sortie, mode, hz) de l'écran du portable ; avec une valeur, la pose"""
        if v: _cmd("xrandr", "--output", v[0], "--mode", v[1], "--rate", str(v[2])); return v
        t = _cmd("xrandr", "--current") or ""; m = re.search(r"^((?:eDP|LVDS|DSI)\S*) connected.*\n((?:[ \t]+\S.*\n?)*)", t, re.M)
        for l in (m[2].split("\n") if m else []):
            if "*" in l: H = [float(x) for x in re.findall(r"\d+\.\d+", l)]; a = re.search(r"(\d+\.\d+)\*", l); s.calme = min((h for h in H if 47 <= h <= 61), key=lambda h: abs(h - 60), default=None); return [m[1], l.split()[0], float(a[1])] if a else None
    calme = None
    def effets(s, v=None):
        if VOL: return False          # sous Wayland, il n'y a pas d'effets à couper
        if v is None: return (_cmd("xfconf-query", "-c", "xfwm4", "-p", "/general/use_compositing") or "").strip() == "true"
        _cmd("xfconf-query", "-c", "xfwm4", "-p", "/general/use_compositing", "-n", "-t", "bool", "-s", "true" if v else "false")
    def bluetooth(s, v=None):
        """vrai s'il est allumé sans que rien n'y soit relié"""
        if v is None: return "yes" == ((re.search(r"Powered: (\w+)", _cmd("bluetoothctl", "show") or "") or [0, ""])[1]) and not (_cmd("bluetoothctl", "devices", "Connected") or "").strip()
        _cmd("bluetoothctl", "power", "on" if v else "off")
    def fond(s, v=None):
        """les rangements en arrière-plan de DjetOS : ceux qui tournent, ou les remet"""
        if v is None: L = [x for x in PAUSES if _cmd("systemctl", "--user", "is-active", x)]; L and _cmd("systemctl", "--user", "stop", *L); return L
        v and _cmd("systemctl", "--user", "start", *v)
    def jeu(s): return os.path.exists(H + "/.config/djetos-mode-jeu")
def voulu(n, c, b=None):
    """ce que demande un niveau"""
    return {"profil": "power-saver" if n >= 1 else "performance" if c["mode"] == "force" else None, "fond": n >= 1, "lumiere": {2: 50, 3: 35, 4: 20}.get(n) if c["luminosite"] else None, "frequence": n >= 2 and c["frequence"], "effets": n >= 3 and c["effets"], "bluetooth": n >= 4 and c["bluetooth"]}
def applique(n, c, B, br=False):
    """passe au niveau n ; rend les réglages d'avant, à garder. Si la personne a changé la luminosité elle-même, on n'y touche plus"""
    A = dict(c["avant"]); V = voulu(n, c)
    if not B.jeu():
        if V["profil"]:
            if "profil" not in A: A["profil"] = B.profil() or ""
            B.profil() not in (None, V["profil"]) and B.profil(V["profil"])
        elif "profil" in A: p = A.pop("profil"); p and B.profil() not in (None, p) and B.profil(p)
    if V["fond"] and "fond" not in A: A["fond"] = B.fond()
    elif not V["fond"] and "fond" in A: B.fond(A.pop("fond"))
    l = B.lumiere()
    if l is not None:
        if A.get("lum") and abs(l - A["lum"][1]) > 3: A["lum"] = None          # changée à la main
        if V["lumiere"] is not None:
            if "lum" not in A:
                if l > V["lumiere"]: x = B.lumiere(V["lumiere"]); x is not None and x < l and A.update(lum=[l, x])
            elif A["lum"] and A["lum"][1] != V["lumiere"]: v = min(A["lum"][0], V["lumiere"]); abs(v - A["lum"][1]) > 1 and A.update(lum=[A["lum"][0], B.lumiere(v)])
        elif "lum" in A:
            x = A.pop("lum"); x and B.lumiere(x[0])
    if V["frequence"] and "hz" not in A:
        f = B.frequence(); f and B.calme and f[2] > B.calme + 5 and (A.update(hz=f), B.frequence([f[0], f[1], B.calme]))
    elif not V["frequence"] and "hz" in A: B.frequence(A.pop("hz"))
    if V["effets"] and "effets" not in A: A["effets"] = B.effets(); A["effets"] and B.effets(False)
    elif not V["effets"] and "effets" in A: A.pop("effets") and B.effets(True)
    if V["bluetooth"] and "bt" not in A: A["bt"] = B.bluetooth(); A["bt"] and B.bluetooth(False)
    elif not V["bluetooth"] and "bt" in A: A.pop("bt") and B.bluetooth(True)
    return A
# --- l'histoire
def jours():
    try: d = json.load(open(DOS + "/jours.json", encoding="utf-8")); return {k: v for k, v in d.items() if re.fullmatch(r"\d{4}-\d\d-\d\d", k) and isinstance(v, dict)} if isinstance(d, dict) else {}
    except (OSError, ValueError): return {}
def etat():
    """ce que le gardien sait à cet instant, ou None s'il ne tourne pas"""
    try: d = json.load(open(VIF, encoding="utf-8")); return d if time.time() - d["t"] < 200 and os.path.exists(f"/proc/{int(_lit(PID))}") else None
    except (OSError, ValueError, KeyError, TypeError): return None
def vise(x, t=None):
    """« 18:00 », « 18h30 », « 2h30 de plus », « non » : l'instant visé, 0 pour rien, None si on n'a pas compris"""
    t = t or time.time(); x = x.strip().lower()
    if x in ("non", "0", "off"): return 0
    m = re.fullmatch(r"\+?(\d{1,2})\s*h\s*(\d{1,2})?\+|\+(\d{1,2})(?:[h:](\d{1,2})?)?", x)
    if m: return t + int(m[1] or m[3]) * 3600 + int(m[2] or m[4] or 0) * 60
    m = re.fullmatch(r"(\d{1,2})(?:\s*[h:]\s*(\d{2})?)?", x)
    if not m or int(m[1]) > 23 or int(m[2] or 0) > 59: return None
    d = D.datetime.fromtimestamp(t); v = d.replace(hour=int(m[1]), minute=int(m[2] or 0), second=0, microsecond=0); return (v if v > d else v + D.timedelta(days=1)).timestamp()
NOMBRES = {k: i for i, l in enumerate(("zero صفر", "un une one una uno واحده الواحده", "deux two dos اثنان الثانيه ساعتين", "trois three tres ثلاث الثالثه", "quatre four cuatro اربع الرابعه", "cinq five cinco خمس الخامسه", "six seis ست السادسه", "sept seven siete سبع السابعه", "huit eight ocho ثماني الثامنه", "neuf nine nueve تسع التاسعه", "dix ten diez عشر العاشره", "onze eleven once", "douze twelve doce", "treize thirteen trece", "quatorze fourteen catorce", "quinze fifteen quince", "seize sixteen dieciseis", "seventeen diecisiete", "eighteen dieciocho", "nineteen diecinueve", "vingt twenty veinte")) for k in l.split()} | {"trente": 30, "thirty": 30, "treinta": 30, "quarante": 40, "forty": 40, "cuarenta": 40, "cinquante": 50, "fifty": 50, "cincuenta": 50, "veintiuna": 21, "veintidos": 22, "veintitres": 23}
def vise_dit(x, t=None):
    """« tiens jusqu'à dix-huit heures trente », « make it last another two hours » : l'instant visé, ou None"""
    import unicodedata
    t = t or time.time(); p = "".join(c for c in unicodedata.normalize("NFD", x.lower()) if unicodedata.category(c) != "Mn" or "\u0600" <= c <= "\u06ff").replace("ة", "ه").replace("أ", "ا"); p = re.sub(r"[-'’,.]", " ", p); L = []
    for m in p.split():
        v = NOMBRES.get(m, int(m) if m.isdigit() else None)
        if v is not None and L and isinstance(L[-1], int) and L[-1] in (10, 20, 30, 40, 50) and v < 10: L[-1] += v          # « dix huit », « vingt deux »
        elif v is None and m in ("et", "y") and L and isinstance(L[-1], int): L.append("et")
        else: L.append(v if v is not None else m)
    p = " ".join(map(str, L)); p = re.sub(r"\b20 et 1\b", "21", p); p = re.sub(r"\bet (?:demie?|media)\b|\b(?:and a )?half\b(?! past)|ونصف|\bmedia\b", "30", p); p = re.sub(r"\bet (?:quart|cuarto)\b", "15", p); p = re.sub(r"\bhalf past (\d+)", r"\1 30", p); p = re.sub(r"\b(?:midi|noon|mediodia|الظهر)\b", "12 h", p); p = re.sub(r"\b(?:minuit|midnight|medianoche)\b", "0 h", p); p = re.sub(r"(?<=\d) (?:et|y) (?=\d)", " ", p)
    m = re.search(r"\b(?:pendant|encore|pour|dans|for|another|in|durante|otras?|لمده)\b\D{0,12}(\d+) ?(h|heures?|hours?|horas?|ساع\w+|min\w*|دقيق\w+)(?: (\d+))?", p)
    if m and not re.search(r"\bjusqu|\buntil\b|\bhasta\b|حتي|حتى", p): n = int(m[1]); return t + (n * 60 if m[2][:3] == "min" or m[2][0] == "د" else n * 3600 + int(m[3] or 0) * 60)
    m = re.search(r"(?:jusqu a|until|till|hasta(?: las?)?|حت[يى](?: الساعه)?)\s+(\d{1,2})(?: ?(?:heures?|horas?|h|:|o clock))?(?: ?(\d{1,2}))?", p) or re.search(r"\b(\d{1,2}) ?(?:heures?|h|:)(?: ?(\d{1,2}))?", p)
    if not m or int(m[1]) > 23 or int(m[2] or 0) > 59: return None
    h, mn = int(m[1]), int(m[2] or 0); soir = re.search(r"\bpm\b|\bp m\b|soir|apres midi|tarde|noche|evening|afternoon|tonight|مساء|عصر", p); h += 12 if soir and h < 12 else 0; d = D.datetime.fromtimestamp(t); K = [h] + ([h + 12] if 0 < h < 12 and not re.search(r"matin|\bam\b|\ba m\b|morning|manana|صباح", p) else [])
    return min((v if v > d else v + D.timedelta(days=1)) for v in (d.replace(hour=k, minute=mn, second=0, microsecond=0) for k in K)).timestamp()
def monnaie():
    import locale
    try: locale.setlocale(locale.LC_MONETARY, ""); s = locale.localeconv()["currency_symbol"]
    except (locale.Error, KeyError): s = ""
    return s or "€"
def prix(c): return c["prix"] if c["prix"] is not None else .20 if monnaie() == "€" else None
def utile(c=None): return bool(_piles()) or (c or lire())["suivre"]
