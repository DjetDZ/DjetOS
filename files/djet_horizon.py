"""L'horizon : le paysage du bureau suit la vraie lumière du jour. Tout se calcule ici, sans Internet et sans demander où tu es."""
import datetime as D, json, math, os, re, subprocess
ICI = os.environ.get("DJET_PARTAGE", "/usr/share/djetos"); ZONES = "/usr/share/zoneinfo"; H = os.path.expanduser("~"); CONF = f"{H}/.config/djetos-horizon.json"
MOMENTS = ("aube", "jour", "soir", "nuit"); EDITION = "/usr/share/djetos-edition/wallpaper.png"
PAYS = f"{H}/.local/share/djetos/paysages"
def image(m):
    """l'image d'un moment : celle du paysage ajouté depuis Le bazar, sinon celle de DjetOS"""
    p = conf()["paysage"]
    if p:
        i = MOMENTS.index(m)
        for q in (m, *(MOMENTS[k] for k in ((3, 1, 2), (2, 0, 3), (1, 3, 0), (2, 0, 1))[i])):          # un paysage n'a pas toujours les quatre
            if os.path.isfile(f"{PAYS}/{p}/{q}.jpg"): return f"{PAYS}/{p}/{q}.jpg"
    return f"{ICI}/horizon-{m}.jpg"
def conf(**k):
    """suit : le fond suit l'heure ; accorde : clair le jour, sombre la nuit ; fixe : le paysage choisi à la main"""
    try: c = json.load(open(CONF)); c = c if isinstance(c, dict) else {}
    except (OSError, ValueError): c = {}
    c = {"suit": True, "accorde": False, "fixe": "nuit", "paysage": "", **c}
    if c["fixe"] not in MOMENTS: c["fixe"] = "nuit"
    if not re.fullmatch(r"[a-z0-9-]{0,60}", str(c["paysage"])): c["paysage"] = ""
    if k: c.update(k); os.makedirs(os.path.dirname(CONF), exist_ok=True); json.dump(c, open(CONF + ".n", "w")); os.replace(CONF + ".n", CONF)
    return c
# --- où : la ville choisie pour la météo, sinon celle du fuseau horaire
def fuseau():
    c = os.path.realpath("/etc/localtime"); return c.split("/zoneinfo/", 1)[1] if "/zoneinfo/" in c else "Europe/Paris"
def degres(t):
    """« +4852+00220 » : deux nombres en degrés, minutes et parfois secondes"""
    def un(s): n = s[1:]; e = 2 if len(n) in (4, 6) else 3; return (-1 if s[0] == "-" else 1) * (int(n[:e]) + int(n[e:e + 2]) / 60 + int(n[e + 2:] or 0) / 3600)
    a, b = re.fullmatch(r"([+-]\d+)([+-]\d+)", t).groups(); return un(a), un(b)
def lieu(z=None):
    """(nom, latitude, longitude)"""
    if z is None:
        try:
            v = json.load(open(f"{H}/.config/djetos-majordome.json"))["ville"]
            if v: return str(v[0]), float(v[2]), float(v[3])
        except (OSError, ValueError, KeyError, TypeError, IndexError): pass
        z = fuseau()
    for f in ("zone.tab", "zone1970.tab"):
        try:
            for l in open(f"{ZONES}/{f}"):
                if not l.startswith("#") and (p := l.rstrip("\n").split("\t"))[2] == z: return z.split("/")[-1].replace("_", " "), *degres(p[1])
        except OSError: pass
    o = D.datetime.now().astimezone().utcoffset(); return z.split("/")[-1].replace("_", " "), 45.0, (o.total_seconds() / 240 if o else 0)      # fuseau inconnu : l'heure du PC donne la longitude
# --- le soleil : à quelle hauteur, et monte-t-il
def hauteur(t, la, lo):
    """hauteur du soleil en degrés à l'instant t (avec fuseau) ; formule courte, juste à un quart de degré près"""
    j = t.timestamp() / 86400 - 10957.5; r = math.radians; g = r(357.529 + .98560028 * j); l = r(280.459 + .98564736 * j) + r(1.915) * math.sin(g) + r(.020) * math.sin(2 * g); e = r(23.439)
    ad = math.atan2(math.cos(e) * math.sin(l), math.cos(l)); de = math.asin(math.sin(e) * math.sin(l)); h = r((280.46062 + 360.98564737 * j + lo) % 360) - ad
    return math.degrees(math.asin(math.sin(r(la)) * math.sin(de) + math.cos(r(la)) * math.cos(de) * math.cos(h)))
def moment(t, la, lo):
    a = hauteur(t, la, lo)
    return "nuit" if a < -7 else "jour" if a > 7 else "aube" if hauteur(t + D.timedelta(minutes=4), la, lo) > a else "soir"
def lever_coucher(t, la, lo):
    """(lever, coucher) du jour de t, à la minute ; None s'il n'y en a pas (nuit polaire, soleil de minuit)"""
    j = t.replace(hour=0, minute=0, second=0, microsecond=0); r = [None, None]; p = hauteur(j, la, lo) > -.833
    for m in range(1, 1440):
        q = hauteur(j + D.timedelta(minutes=m), la, lo) > -.833
        if q != p: r[0 if q else 1] = r[0 if q else 1] or j + D.timedelta(minutes=m); p = q
    return tuple(r)
# --- le bureau
def run(*c): return subprocess.run(c, capture_output=True, text=True)
def regle(canal, p, typ, v): run("xfconf-query", "-c", canal, "-p", p, "-n", "-t", typ, "-s", v)
def fonds(): return [l for l in run("xfconf-query", "-c", "xfce4-desktop", "-l").stdout.split() if l.endswith("/last-image")]
def a_nous(f): return not f or f.startswith((ICI + "/", PAYS + "/", "/usr/share/djetos/", "/usr/share/backgrounds/xfce/"))
def poser(f):
    """change le fond partout où il vient de DjetOS ; la photo que tu as choisie reste en place"""
    n = 0
    for p in fonds():
        v = run("xfconf-query", "-c", "xfce4-desktop", "-p", p).stdout.strip()
        if a_nous(v): n += 1; v != f and regle("xfce4-desktop", p, "string", f)
    return n
def sombre(): return run("xfconf-query", "-c", "xsettings", "-p", "/Net/ThemeName").stdout.strip()
def maintenant(): return D.datetime.now().astimezone()
def voulu(t=None, c=None):
    """le paysage à montrer"""
    c = c or conf(); return moment(t or maintenant(), *lieu()[1:]) if c["suit"] else c["fixe"]
def pas(t=None):
    """appelé toutes les dix minutes, et dès qu'un réglage change"""
    c = conf(); t = t or maintenant(); m = voulu(t, c)
    if not os.path.exists(EDITION) or c["suit"] and os.path.exists(CONF): poser(image(m))      # une édition de la forge garde son propre fond
    if c["accorde"]:
        th = sombre(); v = "clair" if hauteur(t, *lieu()[1:]) > -1 else "sombre"
        if th in ("DjetOS-Sombre", "DjetOS-Clair") and th != "DjetOS-" + v.capitalize(): run("djet-style", "theme", v)
    return m
def remettre():
    """oublie la photo personnelle : le paysage de DjetOS revient"""
    for p in fonds(): regle("xfce4-desktop", p, "string", image(voulu()))
