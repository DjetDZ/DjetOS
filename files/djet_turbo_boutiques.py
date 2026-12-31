"""Le turbo chez les autres : poser l'enveloppe dans Steam, Lutris et Heroic, changer de Proton, demander l'avis des joueurs.
Chaque fichier modifié est d'abord copié à côté (.avant-djetos), et on n'y touche jamais pendant que son logiciel tourne."""
import glob, hashlib, json, os, re, shlex, shutil, sqlite3, subprocess, tarfile, tempfile, urllib.request
import djet_turbo as T
H = os.path.expanduser("~"); OUTIL = "djet-turbo --enveloppe"; UA = {"User-Agent": "DjetOS"}
STEAM = [f"{H}/.local/share/Steam", f"{H}/.steam/debian-installation", f"{H}/.steam/steam", f"{H}/.steam/root"]
class Ouvert(Exception): """le logiciel tourne : il réécrirait ses réglages par-dessus les nôtres"""
def tourne(*noms):
    for p in glob.glob("/proc/[0-9]*"):
        try:
            if os.stat(p).st_uid == os.getuid() and (open(p + "/comm").read().strip().lower() in noms or any(os.path.basename(x.decode("utf-8", "replace")).lower() in noms for x in open(p + "/cmdline", "rb").read().split(b"\0")[:2])): return True
        except OSError: pass
    return False
def garde(f):
    if not os.path.exists(f + ".avant-djetos"): shutil.copy2(f, f + ".avant-djetos")
def remplace(f, t): garde(f); m = os.stat(f).st_mode; open(f + ".djetos", "w", encoding="utf-8", newline="").write(t); os.chmod(f + ".djetos", m); os.replace(f + ".djetos", f)
# --- le format de Steam : "clé" "valeur" ou "clé" { … }
JETON = re.compile(r'"((?:[^"\\]|\\.)*)"|([{}])|//[^\n]*')
def vdf(t):
    """l'arbre d'un fichier, avec la place de chaque morceau : {clé minuscule: (valeur ou dict, début, fin)} ; début et fin entourent la valeur, ou l'intérieur du bloc"""
    pile = [({}, None, 0)]; cle = None
    for m in JETON.finditer(t):
        if m[2] == "{": pile.append(({}, cle, m.end())); cle = None
        elif m[2] == "}":
            if len(pile) < 2: raise ValueError("accolade en trop")
            d, k, i = pile.pop(); pile[-1][0][(k or "").lower()] = (d, i, m.start()); cle = None
        elif m[1] is not None or m[0].startswith('"'):
            if cle is None: cle = m[1]
            else: pile[-1][0][cle.lower()] = (m[1], m.start(1), m.end(1)); cle = None
    if len(pile) != 1: raise ValueError("accolade manquante")
    return pile[0][0]
esc = lambda s: s.replace("\\", "\\\\").replace('"', '\\"'); des = lambda s: re.sub(r"\\(.)", r"\1", s)
def vdf_pose(t, chemin, valeur):
    """pose une valeur au bout d'un chemin de clés, en créant ce qui manque et en ne touchant à rien d'autre. valeur None : la ligne est vidée"""
    A = vdf(t); n = (A, 0, len(t)); i = 0
    while i < len(chemin) and isinstance(n[0], dict) and chemin[i].lower() in n[0]: n = n[0][chemin[i].lower()]; i += 1
    if i == len(chemin): return t[:n[1]] + esc(valeur or "") + t[n[2]:]
    if valeur is None: return t
    if not isinstance(n[0], dict): raise ValueError("une valeur à la place d'un bloc")
    tab = "\t" * i; reste = chemin[i:]; bloc = "\n" + tab + f'"{esc(reste[-1])}"\t\t"{esc(valeur)}"'
    for k in reversed(reste[:-1]): bloc = "\n" + tab + f'"{esc(k)}"\n{tab}{{' + bloc.replace("\n", "\n\t") + f"\n{tab}}}"
    return t[:n[1]] + bloc + t[n[1]:]
def vdf_lit(t, chemin):
    n = (vdf(t),)
    for k in chemin:
        if not isinstance(n[0], dict) or k.lower() not in n[0]: return None
        n = n[0][k.lower()]
    return des(n[0]) if isinstance(n[0], str) else n[0]
def comptes(): return sorted({os.path.realpath(f) for b in STEAM for f in glob.glob(b + "/userdata/[0-9]*/config/localconfig.vdf") if "/userdata/0/" not in f})
APPS = ["UserLocalConfigStore", "Software", "Valve", "Steam", "apps"]
def avec(o, cle):
    """les options de lancement d'un jeu Steam, avec notre enveloppe devant la commande"""
    if OUTIL in (o or ""): return o
    e = f"{OUTIL} {cle} --"; return o.replace("%command%", f"{e} %command%", 1) if "%command%" in (o or "") else f"{e} %command%" + (f" {o}" if (o or "").strip() else "")
def sans(o):
    x = re.sub(r"djet-turbo --enveloppe \S+ -- ", "", o or ""); m = re.fullmatch(r"%command%(?: (.*))?", x); return (m[1] or "") if m else x
def steam(oui, ids):
    if tourne("steam", "steamwebhelper"): raise Ouvert("Steam")
    n = 0
    for f in comptes():
        t = u = open(f, encoding="utf-8", errors="surrogateescape", newline="").read()
        for i in ids:
            v = vdf_lit(u, APPS + [i, "LaunchOptions"]); w = avec(v or "", "steam:" + i) if oui else sans(v or "")
            if w != (v or ""): u = vdf_pose(u, APPS + [i, "LaunchOptions"], w); n += 1
        if u != t:
            vdf(u); garde(f); m = os.stat(f).st_mode; open(f + ".djetos", "w", encoding="utf-8", errors="surrogateescape", newline="").write(u); os.chmod(f + ".djetos", m); os.replace(f + ".djetos", f)
    return n
def steam_relies():
    r = set()
    for f in comptes():
        try: A = vdf_lit(open(f, encoding="utf-8", errors="replace").read(), APPS) or {}
        except (OSError, ValueError): continue
        r |= {"steam:" + i for i, x in A.items() if isinstance(x[0], dict) and OUTIL in (x[0].get("launchoptions") or ("",))[0]}
    return r
# --- Lutris : un fichier YAML par jeu, dont le nom est dans sa base
def lutris_fichiers():
    r = {}
    try: b = sqlite3.connect(f"file:{H}/.local/share/lutris/pga.db?mode=ro", uri=True); L = b.execute("select id, configpath from games where installed = 1").fetchall(); b.close()
    except sqlite3.Error: return r
    for i, c in L:
        f = next((x for x in (f"{H}/.local/share/lutris/games/{c}.yml", f"{H}/.config/lutris/games/{c}.yml") if c and os.path.exists(x)), None)
        if f: r[f"lutris:{i}"] = f
    return r
def lutris(oui, cles):
    if tourne("lutris"): raise Ouvert("Lutris")
    import yaml; F = lutris_fichiers(); n = 0
    for k in cles:
        if k not in F: continue
        d = yaml.safe_load(open(F[k], encoding="utf-8")) or {}
        if not isinstance(d, dict): continue
        s = d.get("system") if isinstance(d.get("system"), dict) else {}; p = str(s.get("prefix_command") or ""); q = (f"{OUTIL} {k} -- " + p).strip() if oui and OUTIL not in p else re.sub(r"djet-turbo --enveloppe \S+ -- ?", "", p).strip() if not oui else p
        if q == p: continue
        s = {**s, "prefix_command": q}; q or s.pop("prefix_command"); d["system"] = s; s or d.pop("system"); remplace(F[k], yaml.safe_dump(d, allow_unicode=True, sort_keys=False)); n += 1
    return n
def lutris_relies(): return {k for k, f in lutris_fichiers().items() if OUTIL in open(f, encoding="utf-8", errors="replace").read()}
# --- Heroic (Epic, GOG) : un fichier JSON par jeu. La version Flatpak ne voit pas nos outils : on n'y touche pas
HEROIC = f"{H}/.config/heroic/GamesConfig"
def heroic(oui, cles):
    if tourne("heroic"): raise Ouvert("Heroic")
    n = 0
    for k in cles:
        a = k.split(":", 1)[1]; f = f"{HEROIC}/{a}.json"
        if not re.fullmatch(r"[\w.-]+", a) or not os.path.isdir(HEROIC): continue
        try: d = json.load(open(f, encoding="utf-8"))
        except (OSError, ValueError):
            if os.path.exists(f) or not oui: continue
            d = {a: {}, "version": "v0", "explicit": True}
        g = d.get(a) if isinstance(d.get(a), dict) else {}; W = [w for w in g.get("wrapperOptions") or [] if isinstance(w, dict) and w.get("exe") != "djet-turbo"]
        if oui: W = [{"exe": "djet-turbo", "args": f"--enveloppe {k} --"}] + W
        if W == (g.get("wrapperOptions") or []): continue
        d[a] = {**g, "wrapperOptions": W}; t = json.dumps(d, ensure_ascii=False, indent=2); n += 1
        if os.path.exists(f): remplace(f, t)
        else: open(f, "w", encoding="utf-8").write(t)
    return n
def heroic_relies():
    r = set()
    for f in glob.glob(HEROIC + "/*.json"):
        m = re.search(r"djet-turbo.*?--enveloppe (\S+) --", open(f, encoding="utf-8", errors="replace").read(), re.S); m and r.add(m[1])
    return r
def relies(): return steam_relies() | lutris_relies() | heroic_relies()
def relie(cles, oui=True):
    """pose ou retire l'enveloppe ; rend (nombre changé, [logiciels à fermer d'abord])"""
    n, O = 0, []
    for f, L in ((steam, [k[6:] for k in cles if k.startswith("steam:")]), (lutris, [k for k in cles if k.startswith("lutris:")]), (heroic, [k for k in cles if k.startswith(("legendary:", "gog:"))])):
        if not L: continue
        try: n += f(oui, L)
        except Ouvert as e: O.append(str(e))
    return n, O
# --- Proton : essayer une autre version pour un jeu Windows qui ne démarre pas
def base_steam(): return next((os.path.realpath(b) for b in STEAM if os.path.isdir(b + "/steamapps")), None)
def nom_proton(f):
    """le nom que Steam donne à cet outil : celui écrit dans son fichier, pas toujours celui du dossier"""
    try: m = re.search(r'"compat_tools"\s*\{(?:\s|//[^\n]*)*"([^"]+)"', open(f, encoding="utf-8", errors="replace").read())
    except OSError: m = None
    return m[1] if m else os.path.basename(os.path.dirname(f))
def protons(): b = base_steam(); return sorted({nom_proton(f) for f in glob.glob(b + "/compatibilitytools.d/*/compatibilitytool.vdf")}, reverse=True) if b else []
def proton_dernier(ouvre=urllib.request.urlopen):
    """(nom, adresse, adresse de l'empreinte, taille) de la dernière version de GE-Proton"""
    d = json.load(ouvre(urllib.request.Request("https://api.github.com/repos/GloriousEggroll/proton-ge-custom/releases/latest", headers=UA), timeout=30)); A = {a["name"]: a for a in d["assets"]}; n = next(x for x in A if re.fullmatch(r"GE-Proton[\w.-]+\.tar\.gz", x) and "aarch64" not in x and "arm64" not in x); s = n[:-7] + ".sha512sum"; return n[:-7], A[n]["browser_download_url"], A[s]["browser_download_url"], A[n]["size"]
def proton_installe(avance=lambda p: None, ouvre=urllib.request.urlopen):
    b = base_steam()
    if not b: raise RuntimeError("steam")
    n, u, s, t = proton_dernier(ouvre); D = b + "/compatibilitytools.d"; os.makedirs(D, exist_ok=True)
    deja = next((x for x in protons() if n == x or n.startswith(x + "-x86")), None)
    if deja: return deja
    if shutil.disk_usage(D).free < t * 5: raise RuntimeError("place")
    attendu = ouvre(urllib.request.Request(s, headers=UA), timeout=30).read().decode().split()[0].lower(); h = hashlib.sha512(); lu = 0
    with tempfile.TemporaryDirectory(dir=D, prefix=".arrive-") as x:
        with ouvre(urllib.request.Request(u, headers=UA), timeout=60) as r, open(x + "/p", "wb") as o:
            for m in iter(lambda: r.read(1 << 20), b""): o.write(m); h.update(m); lu += len(m); avance(min(99, 100 * lu // t))
        if h.hexdigest() != attendu: raise RuntimeError("empreinte")
        with tarfile.open(x + "/p") as z: z.extractall(x + "/d", filter="tar")
        L = os.listdir(x + "/d")
        if len(L) != 1 or not os.path.exists(f"{x}/d/{L[0]}/proton"): raise RuntimeError("contenu")
        n = nom_proton(f"{x}/d/{L[0]}/compatibilitytool.vdf"); n = n if re.fullmatch(r"[\w.+-]+", n) and n[0] != "." else L[0]
        if not os.path.exists(f"{D}/{n}"): os.replace(f"{x}/d/{L[0]}", f"{D}/{n}")
    return n
PROTON = ["InstallConfigStore", "Software", "Valve", "Steam", "CompatToolMapping"]
def proton(appid, nom=None):
    """la version de Proton d'un jeu ; avec un nom, la change ("" : celle de Steam)"""
    b = base_steam(); f = f"{b}/config/config.vdf"
    try: t = open(f, encoding="utf-8", errors="surrogateescape", newline="").read()
    except OSError: return ""
    if nom is None: return vdf_lit(t, PROTON + [appid, "name"]) or ""
    if tourne("steam", "steamwebhelper"): raise Ouvert("Steam")
    if nom and nom not in protons(): raise ValueError(nom)
    for k, v in (("name", nom), ("config", ""), ("priority", "250" if nom else "0")): t = vdf_pose(t, PROTON + [appid, k], v)
    vdf(t); garde(f); m = os.stat(f).st_mode; open(f + ".djetos", "w", encoding="utf-8", errors="surrogateescape", newline="").write(t); os.chmod(f + ".djetos", m); os.replace(f + ".djetos", f); return nom
# --- l'avis des autres : seulement si on le demande, car le site apprend quel jeu on regarde
NIVEAUX = {"native": "natif", "platinum": "parfait", "gold": "bien", "silver": "moyen", "bronze": "difficile", "borked": "bloque"}; ANTI = f"{H}/.cache/djetos/anticheat.json"
def avis(appid, ouvre=urllib.request.urlopen):
    """{"niveau", "nombre"} d'après ProtonDB, None si personne n'a répondu ; sans internet, l'erreur remonte"""
    if not str(appid).isdigit(): return None
    try: d = json.load(ouvre(urllib.request.Request(f"https://www.protondb.com/api/v1/reports/summaries/{appid}.json", headers=UA), timeout=20)); return {"niveau": NIVEAUX.get(d.get("tier")), "nombre": int(d.get("total") or 0)} if NIVEAUX.get(d.get("tier")) else None
    except urllib.error.HTTPError as e:
        if e.code == 404: return None
        raise
    except (ValueError, AttributeError): return None
def antitriche(appid, nom, ouvre=urllib.request.urlopen):
    """"refuse", "accepte" ou None : ce que l'anti-triche du jeu fait de Linux, d'après AreWeAntiCheatYet (gardé une semaine)"""
    import time
    if not os.path.exists(ANTI) or time.time() - os.path.getmtime(ANTI) > 7 * 86400:
        try: b = ouvre(urllib.request.Request("https://raw.githubusercontent.com/AreWeAntiCheatYet/AreWeAntiCheatYet/master/games.json", headers=UA), timeout=30).read(20_000_000); json.loads(b); os.makedirs(os.path.dirname(ANTI), exist_ok=True); open(ANTI, "wb").write(b)
        except (OSError, ValueError): pass
    try: L = json.load(open(ANTI, encoding="utf-8"))
    except (OSError, ValueError): return None
    p = lambda s: re.sub(r"[^a-z0-9]", "", str(s).lower()); g = next((g for g in L if isinstance(g, dict) and str((g.get("storeIds") or {}).get("steam") if isinstance(g.get("storeIds"), dict) else "") == str(appid or "-")), None) or next((g for g in L if isinstance(g, dict) and p(g.get("name")) == p(nom)), None); s = (g or {}).get("status"); return "refuse" if s in ("Denied", "Broken") else "accepte" if s in ("Supported", "Running") else None
