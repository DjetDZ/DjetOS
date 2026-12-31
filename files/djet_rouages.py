"""Les rouages, le moteur : « quand ceci arrive, si cela est vrai, alors fais ça ». Des actions en liste fermée, jamais de commande libre."""
import datetime as D, glob, json, os, re, shutil, signal, subprocess, threading, time, uuid
H = os.path.expanduser("~"); CONF = H + "/.config/djetos-rouages.json"; DOS = H + "/.local/share/djetos/rouages"; VOL = "@DEFAULT_AUDIO_SINK@"; SYS = os.environ.get("DJET_SYS", "/sys/class/power_supply")
GENRES = {"tout": (), "images": ("jpg", "jpeg", "png", "gif", "webp", "heic", "bmp", "tif", "tiff", "svg", "raw", "cr2", "nef"), "documents": ("pdf", "doc", "docx", "odt", "rtf", "txt", "xls", "xlsx", "ods", "ppt", "pptx", "odp", "csv", "md"), "pdf": ("pdf",), "musique": ("mp3", "flac", "ogg", "opus", "m4a", "wav", "aac"), "videos": ("mp4", "mkv", "avi", "mov", "webm", "mpg", "m4v"), "archives": ("zip", "7z", "rar", "tar", "gz", "tgz", "xz", "bz2"), "livres": ("epub", "cbz", "cbr", "cb7")}
# type : [(champ, genre du champ, valeur de départ)]
QUAND = {"heure": [("heure", "heure", "18:00"), ("jours", "jours", [0, 1, 2, 3, 4, 5, 6]), ("rattrape", "oui", False)], "souvent": [("n", "minutes", 60)], "soleil": [("moment", "soleil", "coucher")], "fichier": [("dossier", "dossier", "@DOWNLOAD"), ("genre", "genre", "tout")], "usb": [("nom", "texte", "")], "session": [], "verrou": [("etat", "verrou", "deverrouille")], "reveil": [], "logiciel": [("app", "app", ""), ("etat", "ouvre", "ouvre")], "secteur": [("etat", "branche", "debranche")], "batterie": [("n", "pourcent", 20)], "wifi": [("nom", "wifi", ""), ("etat", "relie", "relie")], "bluetooth": [("nom", "texte", "")], "ecran": [("etat", "branche", "branche")]}
SI = {"entre": [("de", "heure", "08:00"), ("a", "heure", "20:00")], "jours": [("jours", "jours", [0, 1, 2, 3, 4])], "secteur": [("etat", "branche", "branche")], "wifi": [("nom", "wifi", "")], "logiciel": [("app", "app", ""), ("etat", "ouvert", "ouvert")]}
ALORS = {"message": [("texte", "texte", "")], "dire": [("texte", "texte", "")], "ouvrir": [("app", "app", "")], "site": [("adresse", "adresse", "https://")], "fermer": [("app", "app", "")], "range": [("dossier", "dossier", "@DOCUMENTS"), ("date", "oui", False)], "copie": [("dossier", "dossier", "@DOCUMENTS"), ("date", "oui", False)], "recupere": [("genre", "genre", "images"), ("dossier", "dossier", "@PICTURES")], "decompresse": [], "reduit": [("n", "pixels", 1920)], "telephone": [], "foyer": [("cible", "foyer", "tout"), ("etat", "maison", "eteindre")], "activite": [("cible", "activite", "")], "fenetres": [], "radio": [("texte", "texte", "France Info")], "pause": [], "volume": [("n", "pourcent", 40)], "son": [("etat", "allume", "coupe")], "calme": [("etat", "allume", "allume")], "concentre": [("n", "minutes", 25)], "theme": [("etat", "theme", "sombre")], "luminosite": [("n", "pourcent", 60)], "energie": [("etat", "energie", "economie")], "sauvegarde": [], "capture": [], "attend": [("n", "secondes", 10)], "verrouille": [], "veille": [], "eteint": []}
AVEC_FICHIER = {"range", "copie", "decompresse", "reduit", "telephone"}; CHOIX = {"maison": ("allumer", "eteindre"), "soleil": ("lever", "coucher"), "verrou": ("verrouille", "deverrouille"), "ouvre": ("ouvre", "ferme"), "ouvert": ("ouvert", "ferme"), "branche": ("branche", "debranche"), "relie": ("relie", "quitte"), "allume": ("allume", "coupe"), "theme": ("clair", "sombre"), "energie": ("economie", "equilibre", "puissance")}
SOUCIS = {"activite": "cette activité n'existe plus", "foyer": "un appareil de la maison ne répond pas", "son": "le son ne répond pas", "fichier": "le fichier n'est plus là", "place": "il n'y a pas assez de place sur le disque", "absent": "un programme manque", "archive": "l'archive est abîmée ou trop grosse", "image": "ce n'est pas une photo JPEG ou PNG", "usb": "le support n'est plus branché", "ecran": "cet écran ne se règle pas", "energie": "ce PC n'a pas ce réglage", "sauvegarde": "la sauvegarde n'a pas pu se faire", "erreur": "quelque chose n'a pas marché"}
def lire(f, d):
    try: x = json.load(open(f, encoding="utf-8")); return x if type(x) is type(d) else d
    except (OSError, ValueError): return d
def ecrire(f, x): os.makedirs(os.path.dirname(f), exist_ok=True); open(f + "~", "w", encoding="utf-8").write(json.dumps(x, ensure_ascii=False)); os.replace(f + "~", f)
# --- les règles
def _champs(t, C, x):
    """ne garde que les champs connus, avec des valeurs du bon genre"""
    r = {"t": t}
    for k, g, d in C:
        v = x.get(k, d)
        if g == "heure": v = v if isinstance(v, str) and re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", v) else d
        elif g == "jours": v = sorted({j for j in v if isinstance(j, int) and 0 <= j <= 6}) if isinstance(v, list) else d; v = v or d
        elif g == "oui": v = bool(v)
        elif g == "pourcent": v = max(1 if t == "batterie" else 0, min(100, int(v))) if isinstance(v, (int, float)) else d
        elif g == "minutes": v = max(5 if t == "souvent" else 1, min(1440, int(v))) if isinstance(v, (int, float)) else d
        elif g == "secondes": v = max(1, min(600, int(v))) if isinstance(v, (int, float)) else d
        elif g == "pixels": v = max(100, min(8000, int(v))) if isinstance(v, (int, float)) else d
        elif g == "genre": v = v if v in GENRES else d
        elif g in CHOIX: v = v if v in CHOIX[g] else d
        else: v = v[:500] if isinstance(v, str) else d
        r[k] = v
    return r
def propre(r):
    """une règle sûre, quoi que contienne le fichier ; None si elle n'a pas de sens"""
    if not isinstance(r, dict): return None
    q = r.get("quand") or {}
    if not isinstance(q, dict) or q.get("t") not in QUAND: return None
    A = [_champs(a["t"], ALORS[a["t"]], a) for a in r.get("alors") or [] if isinstance(a, dict) and a.get("t") in ALORS][:12]
    if not A: return None
    return {"id": str(r.get("id") or uuid.uuid4().hex[:10])[:32], "nom": str(r.get("nom") or "")[:80], "actif": bool(r.get("actif", True)), "quand": _champs(q["t"], QUAND[q["t"]], q), "si": [_champs(s["t"], SI[s["t"]], s) for s in r.get("si") or [] if isinstance(s, dict) and s.get("t") in SI][:5], "alors": A}
def tout(): c = lire(CONF, {}); return {"pause": bool(c.get("pause")), "rouages": [x for x in map(propre, c.get("rouages") or []) if x]}
def garde(c): ecrire(CONF, c)
def pose(r): c = tout(); r = propre(r); L = [r if x["id"] == r["id"] else x for x in c["rouages"]]; c["rouages"] = L if r in L else L + [r]; garde(c); return r
def enleve(i): c = tout(); c["rouages"] = [x for x in c["rouages"] if x["id"] != i]; garde(c)
def souci(r):
    """ce qui manque à une règle pour marcher : un mot-clé, ou rien"""
    q = r["quand"]; T = [a["t"] for a in r["alors"]]
    if q["t"] != "fichier" and AVEC_FICHIER & set(T): return "fichier"
    if q["t"] != "usb" and "recupere" in T: return "usb"
    if q["t"] == "fichier" and not os.path.isdir(chemin(q["dossier"])): return "dossier"
    for x in [q, *r["si"], *r["alors"]]:
        if x.get("app") == "": return "app"
        if x["t"] in ("message", "dire", "radio") and not x["texte"].strip(): return "texte"
        if x["t"] == "site" and not re.fullmatch(r"https?://[^\s]{3,}", x["adresse"]): return "adresse"
        if x["t"] == "wifi" and x in r["si"] and not x["nom"].strip(): return "texte"
    if q["t"] == "fichier" and any(a["t"] in ("range", "copie") and not a["date"] and os.path.realpath(chemin(a["dossier"])) == os.path.realpath(chemin(q["dossier"])) for a in r["alors"]): return "boucle"
    return ""
# --- les dossiers et les fichiers
def chemin(d):
    """« @PICTURES » : le dossier Images de cette personne, dans sa langue"""
    if d.startswith("@"):
        try: x = subprocess.run(["xdg-user-dir", d[1:]], capture_output=True, text=True, timeout=5).stdout.strip()
        except (OSError, subprocess.SubprocessError): x = ""
        return x if x and x.rstrip("/") != H else H + "/" + {"@DOWNLOAD": "Downloads"}.get(d, d[1:].capitalize())
    return os.path.expanduser(d)
def nom_fini(f): n = os.path.basename(f); return not n.startswith((".", "~")) and not n.endswith(("~", ".part", ".partiel", ".crdownload", ".download", ".tmp", ".swp", ".opdownload", ".aria2", ".kdeconnect"))
def convient(f, genre):
    """un vrai fichier fini d'arriver, du genre voulu"""
    n = os.path.basename(f)
    if not nom_fini(f) or not os.path.isfile(f) or os.path.islink(f): return False
    e = n.rsplit(".", 1)[-1].lower() if "." in n else ""; return not GENRES[genre] or e in GENRES[genre]
def fini(f):
    """le téléchargement est terminé : pas de morceau à côté, et la taille ne bouge plus"""
    if any(os.path.exists(f + x) for x in (".part", ".crdownload", ".aria2")) or glob.glob(glob.escape(os.path.splitext(f)[0]) + ".*.part"): return False
    try: s = os.path.getsize(f); return s > 0 or time.time() - os.path.getmtime(f) > 20
    except OSError: return False
def libre(d, n):
    """un nom qui n'existe pas encore dans ce dossier"""
    a, e = os.path.splitext(n); a, e = (a[:-4], ".tar" + e) if a.lower().endswith(".tar") else (a, e); i = 1; b = os.path.join(d, n)
    while os.path.lexists(b): i += 1; b = os.path.join(d, f"{a} ({i}){e}")
    return b
def rangement(d, f, date): return os.path.join(d, time.strftime("%Y/%m", time.localtime(os.path.getmtime(f)))) if date else d
def occupe(f):
    """un programme de cette personne est-il encore en train d'écrire ce fichier ?"""
    f = os.path.realpath(f)
    for p in glob.glob("/proc/[0-9]*/fd/*"):
        try:
            if os.readlink(p) == f and int(re.search(r"flags:\s*(\d+)", open(p.replace("/fd/", "/fdinfo/")).read())[1], 8) & 3: return True
        except (OSError, TypeError): continue
    return False
# --- l'état du PC
def _sys(f):
    try: return open(f).read().strip()
    except OSError: return ""
def batterie():
    """(pour cent ou None, branché ou None)"""
    p = b = None
    for d in sorted(glob.glob(SYS + "/*")):
        t = _sys(d + "/type")
        if t == "Battery" and _sys(d + "/scope") != "Device": c = _sys(d + "/capacity"); p = int(c) if c.isdigit() and p is None else p; b = _sys(d + "/status") in ("Charging", "Full", "Not charging") if b is None else b
        elif t in ("Mains", "USB") and _sys(d + "/online") in ("0", "1"): b = _sys(d + "/online") == "1" or bool(b)
    return p, b
def reseaux():
    """les noms des réseaux Wi-Fi reliés"""
    try: t = subprocess.run(["nmcli", "-t", "-f", "TYPE,NAME", "connection", "show", "--active"], capture_output=True, text=True, timeout=8, env={**os.environ, "LC_ALL": "C.UTF-8"}).stdout
    except (OSError, subprocess.SubprocessError): return set()
    return {re.sub(r"\\(.)", r"\1", l.split(":", 1)[1]) for l in t.splitlines() if l.startswith("802-11-wireless:")}
def _entree(app):
    """ce que dit l'entrée du menu : (commande, nom des fenêtres)"""
    for d in (H + "/.local/share/applications", H + "/.local/share/flatpak/exports/share/applications", "/var/lib/flatpak/exports/share/applications", "/usr/local/share/applications", "/usr/share/applications"):
        try: L = open(f"{d}/{app}.desktop", encoding="utf-8", errors="replace").read().split("\n[")[0].splitlines()
        except OSError: continue
        g = lambda k: next((l[len(k):].strip() for l in L if l.startswith(k)), ""); return g("Exec="), g("StartupWMClass=")
    return "", ""
def programme(app):
    """le nom du programme derrière une entrée du menu"""
    P = [x.strip('"') for x in _entree(app)[0].split() if not x.startswith("%")]
    while P and (os.path.basename(P[0]) in ("env", "sh", "pkexec", "gamemoderun") or "=" in P[0]): P.pop(0)
    if P and os.path.basename(P[0]) == "flatpak": return next((x for x in reversed(P) if x.count(".") >= 2 and not x.startswith("-")), "")
    return os.path.basename(P[0]) if P else ""
def processus():
    """{nom du programme: [numéros]} de cette personne"""
    r = {}; moi = os.getuid()
    for d in glob.glob("/proc/[0-9]*"):
        try:
            if os.stat(d).st_uid != moi: continue
            c = open(d + "/cmdline", "rb").read().decode("utf-8", "replace").split("\0"); n = {os.path.basename(c[0])}
            if re.match(r"(python|perl|bash|sh|node|java)[\d.]*$", os.path.basename(c[0])): n |= {os.path.basename(x) for x in c[1:3] if x.startswith("/") or re.fullmatch(r"[\w.-]+", x) and not x.startswith("-")}
            m = re.search(r"app-flatpak-(.+)-\d+\.scope", open(d + "/cgroup").read()); m and n.add(m[1].replace("\\x2d", "-"))
        except OSError: continue
        for x in n - {""}: r.setdefault(x, []).append(int(d[6:]))
    return r
FENETRES = set()      # les noms des fenêtres ouvertes, tenus à jour par le gardien
def noms(app): e = _entree(app)[1]; return {x.lower() for x in (e, app, app.split(".")[-1], programme(app)) if x}
def par_fenetre(p): return p in ("libreoffice", "soffice", "thunar")      # un seul programme pour plusieurs logiciels, ou toujours en marche : seules ses fenêtres comptent
def tourne(app, P=None):
    p = programme(app)
    if FENETRES & (noms(app) - ({"libreoffice"} if p == "libreoffice" else set())): return True
    if not p or par_fenetre(p): return False
    return any(x == p or x.startswith((p + "-bin", p + ".bin", p + ".real")) for x in (processus() if P is None else P))
def lieu():
    """(latitude, longitude) : la ville du majordome, sinon celle du fuseau horaire"""
    v = lire(H + "/.config/djetos-majordome.json", {}).get("ville")
    try: return float(v[2]), float(v[3])
    except (TypeError, IndexError, ValueError, KeyError): pass
    try: z = os.path.realpath("/etc/localtime").split("zoneinfo/")[-1]; c = next(l.split("\t")[1] for l in open("/usr/share/zoneinfo/zone.tab") if not l.startswith("#") and l.split("\t")[2].strip() == z)
    except (OSError, StopIteration, IndexError): return 48.85, 2.35
    m = re.fullmatch(r"([+-])(\d{2})(\d{2})(?:\d{2})?([+-])(\d{3})(\d{2})(?:\d{2})?", c); return ((int(m[2]) + int(m[3]) / 60) * (-1 if m[1] == "-" else 1), (int(m[5]) + int(m[6]) / 60) * (-1 if m[4] == "-" else 1)) if m else (48.85, 2.35)
def minutes(h): return int(h[:2]) * 60 + int(h[3:])
def soleil(moment, jour=None):
    from djet_refuge import soleil as S
    j = jour or D.date.today(); la, lo = lieu(); r = S(la, lo, j, round(D.datetime(j.year, j.month, j.day, 12).astimezone().utcoffset().total_seconds() / 60)); return None if r is None else round(r[0 if moment == "lever" else 1]) % 1440
def verifie(si, n=None):
    """toutes les conditions sont-elles remplies ?"""
    n = n or time.localtime(); m = n.tm_hour * 60 + n.tm_min
    for s in si:
        t = s["t"]
        if t == "entre": a, b = minutes(s["de"]), minutes(s["a"]); ok = a <= m < b if a <= b else m >= a or m < b
        elif t == "jours": ok = n.tm_wday in s["jours"]
        elif t == "secteur": b = batterie()[1]; ok = (b is None or b) == (s["etat"] == "branche")
        elif t == "wifi": ok = s["nom"] in reseaux()
        else: ok = tourne(s["app"]) == (s["etat"] == "ouvert")
        if not ok: return False
    return True
def heure_due(q, n, dernier):
    """un rendez-vous de l'horloge est-il dû ? « dernier » : instant du dernier passage. Un rendez-vous manqué PC éteint n'est rattrapé que si on l'a demandé"""
    if q["t"] == "souvent": return n - dernier >= q["n"] * 60
    l = time.localtime(n); m = l.tm_hour * 60 + l.tm_min; v = minutes(q["heure"]) if q["t"] == "heure" else soleil(q["moment"], D.date(l.tm_year, l.tm_mon, l.tm_mday))
    if v is None or q["t"] == "heure" and l.tm_wday not in q["jours"]: return False
    d = time.mktime((l.tm_year, l.tm_mon, l.tm_mday, v // 60, v % 60, 0, 0, 0, -1))
    return dernier < d <= n and (n - d < 120 or q.get("rattrape", False)) and m >= v
# --- agir
class Rate(Exception): pass
def lance(*a, attend=False):
    try: return subprocess.run(a, capture_output=True, timeout=3600) if attend else subprocess.Popen(a, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except (OSError, subprocess.SubprocessError): raise Rate("absent")
def lumiere(n):
    a = "xfpm-power-backlight-helper"; g = lambda x: subprocess.run([a, x], capture_output=True, text=True).stdout.strip()
    try: m = int(g("--get-max-brightness"))
    except (OSError, ValueError): raise Rate("ecran")
    lance("pkexec", shutil.which(a), "--set-brightness", str(max(1, round(m * max(3, n) / 100))), attend=True)
def sonne(muet, n=None):
    """à l'ouverture de la session, le son se prépare encore et remet ses anciens réglages : on insiste jusqu'à ce que ça tienne"""
    bon = 0
    for _ in range(25):
        r = lance("wpctl", "get-volume", VOL, attend=True); x = r.stdout.decode()
        if r.returncode == 0 and ("MUTED" in x) == muet and (n is None or abs(float(x.split()[1]) * 100 - n) < 1.5):
            bon += 1
            if bon > 2: return
        elif r.returncode == 0:
            bon = 0; lance("wpctl", "set-mute", VOL, str(int(muet)), attend=True); n is None or lance("wpctl", "set-volume", VOL, f"{n}%", attend=True); continue
        time.sleep(1)
    if not bon: raise Rate("son")
def _place(d, taille):
    os.makedirs(d, exist_ok=True)
    if shutil.disk_usage(d).free < taille + 50e6: raise Rate("place")
def agit(a, ctx, avis=lambda titre, texte: None):
    """fait une action ; ctx : {f: fichier courant, mont: support branché, nom}. Rend de quoi l'annuler, ou rien"""
    t = a["t"]; f = ctx.get("f"); nom = os.path.basename(f) if f else ctx.get("nom", "")
    dit = lambda x: x.replace("{nom}", nom).replace("{compte}", str(ctx.get("compte", 0))).replace("{heure}", time.strftime("%H:%M"))
    if t in AVEC_FICHIER and (not f or not os.path.isfile(f)): raise Rate("fichier")
    if t == "message": avis(ctx.get("titre", ""), dit(a["texte"]))
    elif t == "dire": import djet_voix; from djet_langue import CODE; djet_voix.dire(dit(a["texte"]), CODE).wait(timeout=120)
    elif t == "ouvrir": lance("gtk-launch", a["app"])
    elif t == "site": lance("xdg-open", a["adresse"])
    elif t == "fermer": lance("djet-rouages", "--fermer", a["app"], attend=True)
    elif t in ("range", "copie"):
        d = rangement(chemin(a["dossier"]), f, a["date"]); _place(d, os.path.getsize(f)); b = libre(d, nom); ctx.setdefault("faits", set()).add(b)
        if t == "range": shutil.move(f, b); ctx["f"] = b; return ["bouge", b, f]
        shutil.copy2(f, b); return ["efface", b]
    elif t == "decompresse":
        base = re.sub(r"\.(tar\.\w+|\w+)$", "", nom, flags=re.I) or nom + "-"; d = libre(os.path.dirname(f), base); L = subprocess.run(["bsdtar", "-tvf", f], capture_output=True); 
        if L.returncode: raise Rate("archive")
        taille = sum(int(m[1]) for m in re.finditer(rb"^\S+\s+\S+\s+\S+\s+\S+\s+(\d+)\s", L.stdout, re.M)); _place(os.path.dirname(f), taille)
        if taille > max(20e9, os.path.getsize(f) * 1500): raise Rate("archive")      # une bombe : quelques Ko qui remplissent le disque
        ctx.setdefault("faits", set()).add(d); os.makedirs(d); r = subprocess.run(["bsdtar", "-xf", f, "-C", d, "--no-same-owner", "--no-same-permissions"], capture_output=True)
        if r.returncode: shutil.rmtree(d, True); raise Rate("archive")
        return ["efface", d]
    elif t == "reduit":
        import gi; gi.require_version("GdkPixbuf", "2.0"); from gi.repository import GdkPixbuf, GLib
        try: i, w, h = GdkPixbuf.Pixbuf.get_file_info(f)
        except GLib.Error: i = None
        if not i or i.get_name() not in ("jpeg", "png"): raise Rate("image")
        if max(w, h) <= a["n"]: return None
        p = GdkPixbuf.Pixbuf.new_from_file_at_size(f, a["n"], a["n"]); p = p.apply_embedded_orientation() if i.get_name() == "jpeg" else p; s = os.path.join(DOS, "avant"); os.makedirs(s, exist_ok=True); v = libre(s, nom); shutil.copy2(f, v); p.savev(f + "~", i.get_name(), *((["quality"], ["90"]) if i.get_name() == "jpeg" else ([], []))); shutil.copystat(f, f + "~"); os.replace(f + "~", f); ctx.setdefault("faits", set()).add(f); return ["rend", v, f]
    elif t == "telephone": lance("djet-telepathie", f)
    elif t == "recupere":
        m = ctx.get("mont")
        if not m or not os.path.isdir(m): raise Rate("usb")
        L = [os.path.join(d, x) for d, S, N in os.walk(m) if not S.sort() for x in sorted(N) if convient(os.path.join(d, x), a["genre"])]; d = chemin(a["dossier"]); _place(d, sum(map(os.path.getsize, L))); n = 0; F = []
        for x in L:
            e = rangement(d, x, True); os.makedirs(e, exist_ok=True); t_, m_ = os.path.getsize(x), int(os.path.getmtime(x)); p, q = os.path.splitext(os.path.basename(x))
            if any(os.path.getsize(b) == t_ and abs(os.path.getmtime(b) - m_) < 3 for b in glob.glob(glob.escape(os.path.join(e, p)) + "*" + glob.escape(q))): continue      # déjà copié la dernière fois
            b = libre(e, os.path.basename(x)); ctx.setdefault("faits", set()).add(b); shutil.copy2(x, b); F.append(b); n += 1
        ctx["compte"] = n; return ["efface", *F] if 0 < n <= 2000 else None
    elif t == "foyer": import djet_foyer as F; c = a["cible"]; (F.joue(c[9:], "ambiance") if c.startswith("ambiance:") else F.joue(c, "allume" if a["etat"] == "allumer" else "eteint")) and _rate("foyer")
    elif t == "activite": lance("djet-orchestre", "--va", a["cible"], attend=True).returncode and _rate("activite")
    elif t == "fenetres": lance("djet-orchestre", "--range", attend=True)
    elif t == "radio": lance("djet-scene", "--radio", a["texte"])
    elif t == "pause": [subprocess.run(["gdbus", "call", "-e", "-d", n, "-o", "/org/mpris/MediaPlayer2", "-m", "org.mpris.MediaPlayer2.Player.Pause"], capture_output=True, timeout=5) for n in re.findall(r"org\.mpris\.MediaPlayer2\.[\w.-]+", subprocess.run(["gdbus", "call", "-e", "-d", "org.freedesktop.DBus", "-o", "/", "-m", "org.freedesktop.DBus.ListNames"], capture_output=True, text=True, timeout=5).stdout)]
    elif t in ("volume", "son"): sonne(a.get("etat") == "coupe", a.get("n") if t == "volume" else None)
    elif t == "calme": from djet_refuge import silence; silence(a["etat"] == "allume")
    elif t == "concentre": lance("djet-refuge", "--calme", str(a["n"]))
    elif t == "theme": lance("djet-style", "theme", a["etat"], attend=True)
    elif t == "luminosite": lumiere(a["n"])
    elif t == "energie" and __import__("djet_econome").utile(): lance("djet-econome", "--mode", {"economie": "economie", "equilibre": "auto", "puissance": "force"}[a["etat"]], attend=True).returncode and _rate("energie")
    elif t == "energie": lance("powerprofilesctl", "set", {"economie": "power-saver", "equilibre": "balanced", "puissance": "performance"}[a["etat"]], attend=True).returncode and _rate("energie")
    elif t == "sauvegarde": lance("djet-sauvegarde", "--auto", attend=True).returncode and _rate("sauvegarde")
    elif t == "capture": d = chemin("@PICTURES"); os.makedirs(d, exist_ok=True); b = libre(d, time.strftime("Capture %Y-%m-%d %H.%M.%S.png")); lance("xfce4-screenshooter", "-f", "-s", b, attend=True); ctx.setdefault("faits", set()).add(b); return ["efface", b]
    elif t == "attend": time.sleep(a["n"])
    elif t == "verrouille": lance("xflock4")
    elif t in ("veille", "eteint"):
        if lance("djet-rouages", "--compte", t, attend=True).returncode == 0: lance("systemctl", "suspend" if t == "veille" else "poweroff")
        else: raise Rate("annule")
def _rate(x): raise Rate(x)
VERROU = threading.Lock()
def joue(r, ctx, avis=lambda titre, texte: None):
    """toute la règle, dans l'ordre ; s'arrête à la première action ratée. Rend l'entrée du journal"""
    e = {"no": uuid.uuid4().hex, "quand": int(time.time()), "id": r["id"], "fait": [], "souci": "", "sur": os.path.basename(ctx["f"]) if ctx.get("f") else ctx.get("nom", ""), "defaire": []}
    for a in r["alors"]:
        try: u = agit(a, ctx, avis); u and e["defaire"].append(u); e["fait"].append(a)
        except Rate as x: e["souci"] = str(x); e["rate"] = a; break
        except (OSError, shutil.Error, subprocess.SubprocessError, ValueError): e["souci"] = "erreur"; e["rate"] = a; break
    if "compte" in ctx: e["compte"] = ctx["compte"]
    with VERROU: J = lire(DOS + "/journal.json", []); ecrire(DOS + "/journal.json", (J + [e])[-200:])
    return e
def ignore(L): n = time.time(); f = DOS + "/ignore.json"; ecrire(f, {**{k: v for k, v in lire(f, {}).items() if n - v < 120}, **{os.path.realpath(x): n for x in L}})      # le gardien laissera ces fichiers tranquilles
def defait(e):
    """annule une entrée du journal, la dernière action d'abord ; rend ce qui n'a pas pu l'être"""
    n = 0
    for u in reversed(e.get("defaire") or []):
        try:
            if u[0] == "bouge":
                if not os.path.exists(u[1]): raise OSError
                os.makedirs(os.path.dirname(u[2]), exist_ok=True); b = libre(os.path.dirname(u[2]), os.path.basename(u[2])); ignore([b]); shutil.move(u[1], b)
            elif u[0] == "rend": ignore([u[2]]); shutil.move(u[1], u[2])
            elif u[0] == "efface": [subprocess.run(["gio", "trash", "--", x], check=True, capture_output=True) for x in u[1:] if os.path.exists(x)]      # à la corbeille, jamais effacé pour de bon
        except (OSError, shutil.Error, subprocess.SubprocessError): n += 1
    J = lire(DOS + "/journal.json", []); [x.update(defaire=[], defait=True) for x in J if x.get("no") == e.get("no")]; ecrire(DOS + "/journal.json", J); return n
# --- le gardien : un petit programme sans fenêtre, présent seulement si au moins une règle est allumée
PID = (os.environ.get("XDG_RUNTIME_DIR") or DOS) + "/djetos-rouages.pid"
def gardien():
    try: p = int(open(PID).read()); return p if b"djet-rouages" in open(f"/proc/{p}/cmdline", "rb").read() else None
    except (OSError, ValueError): return None
def utile(c=None): c = c or tout(); return not c["pause"] and any(r["actif"] and not souci(r) for r in c["rouages"])
def veille():
    """lance, prévient ou arrête le gardien selon les règles"""
    p, u = gardien(), utile()
    if p: os.kill(p, signal.SIGUSR1 if u else signal.SIGTERM)
    elif u: lance("djet-rouages", "--garde")
# --- des idées toutes prêtes : (nom, règle)
IDEES = (
 ("Ranger mes photos téléchargées", {"quand": {"t": "fichier", "genre": "images"}, "alors": [{"t": "range", "dossier": "@PICTURES", "date": True}]}),
 ("Ranger mes PDF téléchargés", {"quand": {"t": "fichier", "genre": "pdf"}, "alors": [{"t": "range", "dossier": "@DOCUMENTS"}]}),
 ("Ouvrir les archives téléchargées", {"quand": {"t": "fichier", "genre": "archives"}, "alors": [{"t": "decompresse"}]}),
 ("Récupérer les photos d'une carte ou d'une clé", {"quand": {"t": "usb"}, "alors": [{"t": "recupere"}, {"t": "message", "texte": "@photos"}]}),
 ("Passer en sombre au coucher du soleil", {"quand": {"t": "soleil", "moment": "coucher"}, "alors": [{"t": "theme", "etat": "sombre"}]}),
 ("Revenir en clair au lever du soleil", {"quand": {"t": "soleil", "moment": "lever"}, "alors": [{"t": "theme", "etat": "clair"}]}),
 ("Économiser quand je débranche", {"quand": {"t": "secteur", "etat": "debranche"}, "alors": [{"t": "energie", "etat": "economie"}, {"t": "luminosite", "n": 45}]}),
 ("Me prévenir quand la batterie baisse", {"quand": {"t": "batterie", "n": 25}, "alors": [{"t": "message", "texte": "@batterie"}]}),
 ("La radio du matin", {"quand": {"t": "heure", "heure": "07:30", "jours": [0, 1, 2, 3, 4]}, "alors": [{"t": "volume", "n": 30}, {"t": "radio", "texte": "@radio"}]}),
 ("Silence quand je verrouille le PC", {"quand": {"t": "verrou", "etat": "verrouille"}, "alors": [{"t": "pause"}, {"t": "son", "etat": "coupe"}]}),
 ("Rendre le son quand je reviens", {"quand": {"t": "verrou", "etat": "deverrouille"}, "alors": [{"t": "son", "etat": "allume"}]}),
 ("Me rappeler de bouger", {"quand": {"t": "souvent", "n": 60}, "si": [{"t": "entre", "de": "09:00", "a": "18:00"}], "alors": [{"t": "message", "texte": "@bouge"}]}),
 ("Éteindre toutes les lampes à minuit", {"quand": {"t": "heure", "heure": "00:00"}, "alors": [{"t": "foyer", "cible": "tout", "etat": "eteindre"}]}),
 ("Éteindre le PC le soir", {"quand": {"t": "heure", "heure": "23:30"}, "alors": [{"t": "eteint"}]}),
)
