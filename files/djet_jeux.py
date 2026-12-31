"""Tous les jeux du PC, d'où qu'ils viennent : Steam, Epic et GOG (Heroic), Lutris, consoles rétro, jeux du système et jeux ajoutés à la main."""
import glob, json, os, re, shutil, subprocess, time
H = os.path.expanduser("~"); BASE = f"{H}/.local/share/djetos/jeux.json"
def lire():
    try: d = json.load(open(BASE))
    except (OSError, ValueError): d = {}
    return {"favoris": [], "temps": {}, "vu": {}, "ajoutes": [], "roms": None, "infos": False, **d}
def ecrire(d): os.makedirs(os.path.dirname(BASE), exist_ok=True); json.dump(d, open(BASE + ".n", "w"), ensure_ascii=False); os.replace(BASE + ".n", BASE)
def jeu(cle, nom, image, cmd, source, **k): return dict(cle=cle, nom=nom, image=image, cmd=cmd, source=source, **k)
def _json(f):
    try: return json.load(open(f, encoding="utf-8", errors="replace"))
    except (OSError, ValueError): return None
def steam():
    r, vus = [], set(); flat = f"{H}/.var/app/com.valvesoftware.Steam/.local/share/Steam"
    for base in (f"{H}/.steam/steam", f"{H}/.local/share/Steam", f"{H}/.steam/debian-installation", flat):
        B = {base}
        try: B |= set(re.findall(r'"path"\s+"([^"]+)"', open(base + "/steamapps/libraryfolders.vdf", errors="replace").read()))
        except OSError: pass
        for b in B:
            for f in glob.glob(glob.escape(b) + "/steamapps/appmanifest_*.acf"):
                try: t = open(f, errors="replace").read()
                except OSError: continue
                i, n = re.search(r'"appid"\s+"(\d+)"', t), re.search(r'"name"\s+"([^"]+)"', t)
                if not i or not n or i[1] in vus or re.match(r"Proton|Steam Linux Runtime|Steamworks", n[1]): continue
                vus.add(i[1]); c = f"{base}/appcache/librarycache/{i[1]}"; im = [x for x in (c + "_library_600x900.jpg", c + "/library_600x900.jpg", *glob.glob(c + "/*/library_600x900.jpg")) if os.path.exists(x)]
                r.append(jeu("steam:" + i[1], n[1], im[0] if im else "steam", (["flatpak", "run", "com.valvesoftware.Steam"] if base == flat else ["steam"]) + ["-silent", f"steam://rungameid/{i[1]}"], "Steam", appid=i[1]))
    return r
def lutris():
    if not shutil.which("lutris"): return []
    try: l = json.loads(subprocess.run(["lutris", "-l", "-j", "-o"], capture_output=True, text=True, timeout=15).stdout or "[]")
    except (ValueError, subprocess.TimeoutExpired): return []
    return [jeu(f"lutris:{g['id']}", g["name"], g.get("coverPath") or "lutris", ["lutris", f"lutris:rungameid/{g['id']}"], "Lutris") for g in l]
def heroic():
    r = []
    for base, cmd in ((f"{H}/.config/heroic", ["heroic"]), (f"{H}/.var/app/com.heroicgameslauncher.hgl/config/heroic", ["flatpak", "run", "com.heroicgameslauncher.hgl"])):
        if not os.path.isdir(base): continue
        img = {}; noms = {}
        for f, k in (("legendary_library.json", "library"), ("gog_library.json", "games"), ("nile_library.json", "library")):
            for g in (_json(f"{base}/store_cache/{f}") or {}).get(k) or []: img[str(g.get("app_name"))] = g.get("art_square") or ""; noms[str(g.get("app_name"))] = g.get("title")
        I = [(a, x.get("title"), "legendary", "Epic") for a, x in (_json(f"{base}/legendaryConfig/legendary/installed.json") or {}).items() if not x.get("is_dlc")]
        I += [(str(x.get("appName")), None, "gog", "GOG") for x in (_json(f"{base}/gog_store/installed.json") or {}).get("installed", []) if not x.get("is_dlc")]
        for a, n, run, s in I:
            u = img.get(a, ""); import hashlib; c = [x for x in (f"{base}/images-cache/{hashlib.sha256(u.encode()).hexdigest()}",) if u and os.path.exists(x)]
            r.append(jeu(f"{run}:{a}", noms.get(a) or n or a, c[0] if c else "applications-games", cmd + ["--no-gui", f"heroic://launch/{run}/{a}"], s))
    return r
COEURS = {".nes": ("nestopia", "fceumm", "mesen"), ".sfc": ("snes9x", "bsnes_mercury_performance"), ".smc": ("snes9x",), ".gb": ("gambatte", "mgba", "sameboy"), ".gbc": ("gambatte", "mgba"), ".gba": ("mgba", "vbam"), ".md": ("genesis_plus_gx", "picodrive"), ".gen": ("genesis_plus_gx",), ".sms": ("genesis_plus_gx",), ".gg": ("genesis_plus_gx",), ".n64": ("mupen64plus_next", "parallel_n64"), ".z64": ("mupen64plus_next", "parallel_n64"), ".nds": ("desmume", "melonds"), ".pce": ("mednafen_pce_fast", "beetle_pce_fast"), ".cue": ("mednafen_psx", "pcsx_rearmed", "beetle_psx"), ".chd": ("mednafen_psx", "pcsx_rearmed"), ".a26": ("stella", "stella2014")}
CONSOLES = {".nes": "NES", ".sfc": "Super Nintendo", ".smc": "Super Nintendo", ".gb": "Game Boy", ".gbc": "Game Boy Color", ".gba": "Game Boy Advance", ".md": "Mega Drive", ".gen": "Mega Drive", ".sms": "Master System", ".gg": "Game Gear", ".n64": "Nintendo 64", ".z64": "Nintendo 64", ".nds": "Nintendo DS", ".pce": "PC Engine", ".cue": "PlayStation", ".chd": "PlayStation", ".a26": "Atari 2600"}
PAQUETS = {"snes9x": "libretro-snes9x", "nestopia": "libretro-nestopia", "gambatte": "libretro-gambatte", "mgba": "libretro-mgba", "genesis_plus_gx": "libretro-genesisplusgx", "desmume": "libretro-desmume", "mednafen_psx": "libretro-beetle-psx", "mednafen_pce_fast": "libretro-beetle-pce-fast"}
def coeur(ext):
    for n in COEURS.get(ext, ()):
        for m in (f"/usr/lib/*/libretro/{n}_libretro.so", f"/usr/lib/libretro/{n}_libretro.so", f"{H}/.config/retroarch/cores/{n}_libretro.so", f"{H}/.var/app/org.libretro.RetroArch/config/retroarch/cores/{n}_libretro.so"):
            g = glob.glob(m)
            if g: return g[0]
def retro(dossier):
    r = []
    if not dossier or not os.path.isdir(dossier): return r
    fl = not shutil.which("retroarch") and os.path.isdir(f"{H}/.var/app/org.libretro.RetroArch")
    for d, S, F in os.walk(dossier):
        S[:] = [s for s in S if not s.startswith(".")]
        for f in sorted(F):
            n, e = os.path.splitext(f); e = e.lower()
            if e not in CONSOLES or f.startswith("."): continue
            p = os.path.join(d, f); im = next((x for x in (os.path.join(d, n + y) for y in (".png", ".jpg")) if os.path.exists(x)), "applications-games"); c = coeur(e)
            r.append(jeu("retro:" + p, re.sub(r"\s*[\[(][^\])]*[\])]", "", n).strip() or n, im, ((["flatpak", "run", "org.libretro.RetroArch"] if fl else ["retroarch"]) + ["-f", "-L", c, p]) if c else None, CONSOLES[e], manque=None if c else COEURS[e][0]))
    return r
def systeme():
    from gi.repository import Gio, GLib
    r = []
    for a in Gio.AppInfo.get_all():
        if not a.should_show() or "Game" not in (a.get_categories() or "").split(";") or a.get_id() in ("steam.desktop", "net.lutris.Lutris.desktop", "djet-console.desktop", "djet-arcade.desktop", "com.heroicgameslauncher.hgl.desktop", "retroarch.desktop", "org.libretro.RetroArch.desktop", "com.valvesoftware.Steam.desktop"): continue
        i = a.get_icon(); c = [x for x in GLib.shell_parse_argv(re.sub(r"%[a-zA-Z]", "", a.get_commandline() or "true"))[1] if x]
        if any("rungameid" in x or "heroic://" in x for x in c): continue   # raccourci d'un jeu déjà dans la liste
        r.append(jeu("appli:" + a.get_id(), a.get_display_name(), i.to_string() if i else "applications-games", c, "DjetOS"))
    return r
def commande(f):
    """comment lancer un fichier de jeu ajouté à la main"""
    e = os.path.splitext(f)[1].lower()
    return ["djet-windows", f] if e in (".exe", ".msi", ".bat") else ["java", "-jar", f] if e == ".jar" else ["love", f] if e == ".love" else [f]
def tous():
    d = lire(); r = []
    for s in (steam, lutris, heroic, lambda: retro(d["roms"]), systeme, lambda: [jeu("fichier:" + x["f"], x["nom"], x.get("image") or "applications-games", commande(x["f"]), "Ajouté") for x in d["ajoutes"] if os.path.exists(x["f"])]):
        try: r += s()
        except Exception as e: print("jeux :", e)   # une boutique illisible ne cache pas les autres
    vus = set(); o = []
    for j in r:
        if j["cle"] in vus: continue
        vus.add(j["cle"]); j["favori"] = j["cle"] in d["favoris"]; j["temps"] = d["temps"].get(j["cle"], 0); j["vu"] = d["vu"].get(j["cle"], 0); o.append(j)
    return sorted(o, key=lambda j: (not j["favori"], -j["vu"], j["nom"].lower()))
def favori(cle):
    d = lire(); d["favoris"] = [x for x in d["favoris"] if x != cle] if cle in d["favoris"] else d["favoris"] + [cle]; ecrire(d)
def noter(cle, secondes):
    d = lire(); d["vu"][cle] = time.time()
    if secondes >= 60: d["temps"][cle] = d["temps"].get(cle, 0) + int(secondes)
    ecrire(d)
def tourne(appid):
    """un jeu Steam tourne-t-il ? Steam rend la main tout de suite : on cherche le jeu parmi les programmes"""
    c = f"SteamAppId={appid}".encode()
    for f in glob.glob("/proc/[0-9]*/environ"):
        try:
            if c in open(f, "rb").read().split(b"\0"): return True
        except OSError: pass
    return False
def lancer(j, attente=90):
    """joue : mode jeu pendant la partie, temps compté, bureau rendu comme avant"""
    if not j.get("cmd"): return 1
    d = lire(); noter(j["cle"], 0); env = {**os.environ, **({"MANGOHUD": "1"} if d["infos"] and shutil.which("mangohud") else {})}; avant = subprocess.run(["djet-jeu", "etat"], capture_output=True, text=True).stdout.strip() if shutil.which("djet-jeu") else "on"
    if avant == "off": subprocess.run(["djet-jeu", "on"], capture_output=True)
    portee = ["systemd-run", "--user", "--scope", "--collect", "-q", "--"] if shutil.which("systemd-run") and os.path.exists(os.environ.get("XDG_RUNTIME_DIR", "/x") + "/systemd/private") and subprocess.run(["systemctl", "--user", "show-environment"], capture_output=True).returncode == 0 else []
    if j["cmd"][0].startswith("/") and not os.access(j["cmd"][0], os.X_OK): os.chmod(j["cmd"][0], 0o755)   # un jeu téléchargé n'a souvent pas ce droit
    try:
        t = time.time(); ou = os.path.dirname(j["cmd"][0]) if j["cmd"][0].startswith("/") else None
        if j["source"] not in ("Steam", "Epic", "GOG", "Lutris"): import djet_turbo; r = djet_turbo.joue(j["cle"], j["cmd"], True, ou, devant=portee); noter(j["cle"], time.time() - t); return r          # lancé par nous : Le turbo s'en charge directement
        p = subprocess.Popen(portee + j["cmd"], env=env, cwd=ou)
        if j.get("appid"):
            while time.time() - t < attente and not tourne(j["appid"]): time.sleep(2)
            t = time.time()
            while tourne(j["appid"]): time.sleep(5)
        else: p.wait()
        noter(j["cle"], time.time() - t); return p.returncode or 0
    except OSError as e: print(e); return 1
    finally:
        if avant == "off": subprocess.run(["djet-jeu", "off"], capture_output=True)
# --- manettes : l'interface joystick du noyau, sans bibliothèque
def manettes():
    """[{js, nom, batterie}]"""
    r = []
    for f in sorted(glob.glob(os.environ.get("DJET_MANETTE", "/dev/input/js*"))):
        b = os.path.basename(f); s = f"/sys/class/input/{b}/device"
        try: n = open(s + "/name").read().strip()
        except OSError: n = b
        bat = None
        for p in glob.glob(s + "/device/power_supply/*/"):
            try: bat = open(p + "capacity").read().strip() + " %"
            except OSError:
                try: bat = open(p + "capacity_level").read().strip()
                except OSError: pass
        r.append(dict(js=f, nom=n, batterie=bat, lisible=os.access(f, os.R_OK)))
    return r
