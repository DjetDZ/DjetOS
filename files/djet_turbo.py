"""Le turbo : mesurer une partie, comprendre ce qui freine, régler le jeu, vérifier que c'est mieux.
Ce fichier n'a besoin que de Python : il est aussi lancé par Steam, Lutris et Heroic, au milieu de leurs propres bibliothèques."""
import csv, glob, json, math, os, re, shutil, statistics, subprocess, sys, time
H = os.path.expanduser("~"); CONF = f"{H}/.config/djetos-turbo.json"; ICI = "/usr/local/bin/djet-turbo"
MODES = ("auto", "beau", "fluide", "calme", "aucun"); PARTS = (1, .85, .77, .67, .59, .5); LIMITES = (0, 30, 40, 45, 60, 75, 90, 120, 144, 165)
ETAT = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "djet-turbo")
PROPRE = {"mode": "auto", "part": 1.0, "limite": 0, "compteur": False, "carte": "auto", "essai": None, "acquis": [], "parties": [], "refus": []}
def lire():
    try: d = json.load(open(CONF))
    except (OSError, ValueError): d = {}
    d = d if isinstance(d, dict) else {}; J = d.get("jeux"); return {"jeux": {str(k): propre(v) for k, v in J.items()} if isinstance(J, dict) else {}, "gamescope": d.get("gamescope", True) is not False, "avis": bool(d.get("avis")), "mesure": d.get("mesure", True) is not False}
def ecrire(d): os.makedirs(os.path.dirname(CONF), exist_ok=True); t = f"{CONF}.{os.getpid()}"; json.dump(d, open(t, "w"), ensure_ascii=False); os.replace(t, CONF)
def propre(r):
    r = r if isinstance(r, dict) else {}; n = lambda k, a, b, d: float(r[k]) if isinstance(r.get(k), (int, float)) and not isinstance(r.get(k), bool) and a <= r[k] <= b else d
    return {"mode": r.get("mode") if r.get("mode") in MODES else "auto", "part": n("part", .4, 1, 1.0), "limite": int(n("limite", 0, 500, 0)), "compteur": bool(r.get("compteur")), "carte": r.get("carte") if r.get("carte") in ("auto", "puissante", "economie") else "auto", "essai": r.get("essai") if isinstance(r.get("essai"), dict) and isinstance(r["essai"].get("avant"), dict) else None, "acquis": [x for x in r.get("acquis") or [] if isinstance(x, dict)][-20:] if isinstance(r.get("acquis"), list) else [], "parties": [x for x in r.get("parties") or [] if isinstance(x, dict) and isinstance(x.get("ips"), (int, float))][-15:] if isinstance(r.get("parties"), list) else [], "refus": [str(x) for x in r.get("refus") or []][-20:] if isinstance(r.get("refus"), list) else []}
def jeu(cle, **k):
    """les réglages d'un jeu ; avec des mots-clés, les change"""
    d = lire(); r = d["jeux"].get(cle) or propre({})
    if k: r.update(k); d["jeux"][cle] = r; ecrire(d)
    return r
# --- le PC
def _lit(f, d=""):
    try: return open(f, errors="replace").read().strip()
    except OSError: return d
def ecran():
    """largeur, hauteur, images par seconde de l'écran principal, et les définitions possibles"""
    try: t = subprocess.run(["xrandr", "--current"], capture_output=True, text=True, timeout=8, env=dehors()).stdout
    except (OSError, subprocess.SubprocessError): t = ""
    B = re.split(r"^(?=\S)", t, flags=re.M); C = [b for b in B if re.match(r"\S+ connected", b) and "*" in b]; b = next((x for x in C if " primary " in x.split("\n")[0]), C[0] if C else "")
    if not b: return {"nom": "", "l": 1920, "h": 1080, "hz": 60, "modes": []}
    M = [(int(m[1]), int(m[2]), [float(x) for x in re.findall(r"([\d.]+)[*+ ]", m[3] + " ")], m[3]) for m in re.finditer(r"^\s+(\d+)x(\d+)i?\s+(.*)$", b, re.M)]; a = next(m for m in M if "*" in m[3]); hz = float(re.search(r"([\d.]+)\*", a[3])[1]); return {"nom": b.split()[0], "l": a[0], "h": a[1], "hz": round(hz) or 60, "modes": sorted({(m[0], m[1]) for m in M}, reverse=True)}
def cartes():
    """[(genre, puissante ?)] : les cartes graphiques du PC"""
    r = []
    for c in sorted(glob.glob(os.environ.get("DJET_DRM", "/sys/class/drm") + "/card[0-9]")):
        v = {"0x10de": "nvidia", "0x1002": "amd", "0x8086": "intel"}.get(_lit(c + "/device/vendor"))
        if v: r.append({"genre": v, "mem": int(_lit(c + "/device/mem_info_vram_total") or 0) / 1e9, "maitre": _lit(c + "/device/boot_vga") == "1"})
    return r
def pc():
    m = int((re.search(r"MemTotal:\s+(\d+)", _lit("/proc/meminfo")) or [0, 8e6])[1]) / 1e6; C = cartes(); return {"ecran": ecran(), "cartes": C, "ram": m, "deux": len(C) > 1, "portable": bool(glob.glob("/sys/class/power_supply/BAT*")), "gamescope": gamescope(), "mangohud": bool(shutil.which("mangohud"))}
def gamescope(): return shutil.which("gamescope") or next((f for f in ("/usr/games/gamescope",) if os.path.exists(f)), None)
def sur_batterie(): L = [_lit(f) for f in glob.glob("/sys/class/power_supply/*/online")]; return bool(L) and "1" not in L and bool(glob.glob("/sys/class/power_supply/BAT*"))
def dehors():
    """l'environnement sans les bibliothèques de Steam : pour nos propres commandes"""
    return {k: v for k, v in os.environ.items() if k not in ("LD_LIBRARY_PATH", "LD_PRELOAD", "PYTHONHOME", "PYTHONPATH", "MANGOHUD", "MANGOHUD_CONFIG")}
# --- lire une partie
def mesure(f):
    """résume un relevé de MangoHud ; None si c'est trop court pour dire quelque chose"""
    try: L = list(csv.reader(open(f, errors="replace")))
    except OSError: return None
    i = next((i for i, l in enumerate(L) if "frametime" in l and "fps" in l), None)
    if i is None: return None
    N = L[i]; T = []
    for l in L[i + 1:]:
        if len(l) != len(N): continue
        try: T.append([float(x or 0) for x in l])
        except ValueError: continue
    col = lambda k: [l[N.index(k)] for l in T] if k in N else []; ft = [x for x in col("frametime") if 0 < x < 5000]
    if len(ft) < 200 or sum(ft) < 20000: return None
    # une pause ou un chargement (plus d'une seconde sans image) ne compte pas dans la fluidité
    ft = [x for x in ft if x < 1000]; s = sorted(ft, reverse=True); k = max(1, len(s) // 100); med = lambda c: round(statistics.median(c), 1) if c else 0; haut = lambda c: round(sorted(c)[int(len(c) * .97)], 1) if c else 0
    sw = col("swap_used"); return {"date": int(os.path.getmtime(f)), "duree": round(sum(ft) / 1000), "ips": round(1000 * len(ft) / sum(ft), 1), "bas": round(1000 * k / sum(s[:k]), 1), "carte": med(col("gpu_load")), "proc": med(col("cpu_load")), "vram": haut(col("gpu_vram_used")), "tcarte": haut(col("gpu_temp")), "tproc": haut(col("cpu_temp")), "ram": haut(col("ram_used")), "echange": round(max(sw) - min(sw), 2) if sw else 0}
def cible(mode, hz):
    """les images par seconde visées"""
    return {"fluide": hz, "beau": 40, "calme": 40}.get(mode, 60 if hz < 100 else 90)
def pas(p): return min(PARTS, key=lambda x: abs(x - p))
def calme(hz): return next((x for x in (40, 45, 30) if hz % x == 0), 30 if hz <= 75 else round(hz / 3))
def diagnostic(m, P, r):
    """ce qui freine, et ce qu'on propose. Rend {"cause", "conseils": [clé], "propose": {part, limite} ou None}"""
    hz = P["ecran"]["hz"]; but = min(cible(r["mode"], hz), hz); C = []; vt = max([c["mem"] for c in P["cartes"]] or [0]); part, lim = r["part"], r["limite"]; vraie = effectif(r, P)[1]; atteint = vraie and m["ips"] >= vraie * .93
    if m["tcarte"] >= 88 or m["tproc"] >= 95: C.append("chaud")
    if m["echange"] > .5 or m["ram"] > .92 * P["ram"]: C.append("memoire")
    if vt and m["vram"] > .93 * vt: C.append("textures")
    irregulier = m["bas"] < .55 * m["ips"]
    if m["ips"] >= but * .95 or atteint:
        if irregulier and m["ips"] > 45: C.append("saccades")
        cause = "bien"; veut = None
        if r["mode"] in ("auto", "fluide") and not lim and m["ips"] > hz * 1.15: veut = {"part": part, "limite": hz}; C.append("inutile")          # plus d'images que l'écran n'en montre : du bruit et de la chaleur pour rien
        elif r["mode"] == "auto" and part < 1 and m["ips"] > but * 1.6 and not atteint: veut = {"part": PARTS[max(0, PARTS.index(pas(part)) - 1)], "limite": lim}; C.append("marge")
        return {"cause": cause, "conseils": C, "propose": veut}
    if m["carte"] >= 88 or not m["carte"] and m["proc"] < 85:
        besoin = part * (m["ips"] / (but * 1.03)) ** (1 / 1.6); veut = next((p for p in PARTS if p <= besoin + .02), PARTS[-1])          # le nombre d'images suit à peu près la surface à calculer
        if r["mode"] == "beau": veut = max(veut, .77)
        return {"cause": "carte", "conseils": C, "propose": {"part": veut, "limite": lim} if veut < part - .01 else None}
    # le processeur, ou le jeu lui-même : baisser la définition ne sert à rien, un rythme tenu est plus agréable
    tenu = next((x for x in (90, 60, 45, 40, 30) if x <= hz and x <= m["bas"] * 1.08), 0); return {"cause": "proc", "conseils": C, "propose": {"part": part, "limite": tenu} if irregulier and tenu and tenu != lim and m["ips"] * .5 <= tenu < m["ips"] else None}
def note(m, but):
    """une seule note pour comparer deux parties : les images par seconde et surtout la régularité, sans compter ce qui dépasse le but"""
    return min(m["ips"], but) * .4 + min(m["bas"], but) * .6
def apres(cle, m, P):
    """range la mesure, juge l'essai en cours et propose la suite. Rend ce qu'on peut dire à la personne : (quoi, valeurs) ou None"""
    d = lire(); r = d["jeux"].get(cle) or propre({}); r["parties"] = (r["parties"] + [{**m, "part": r["part"], "limite": r["limite"], "mode": r["mode"]}])[-15:]; dit = None; hz = P["ecran"]["hz"]; but = min(cible(r["mode"], hz), hz); E = r["essai"]
    if E:
        a = E["avant"]; b1, b2 = (min(but, x) if x else but for x in (E.get("limite", 0), r["limite"])); gain = note(m, max(b1, b2)) - note(a, max(b1, b2)); r["essai"] = None; valeurs = {"avant": round(a["ips"]), "apres": round(m["ips"]), "bas_avant": round(a["bas"]), "bas_apres": round(m["bas"])}; voulu = f'{r["part"]:.2f}/{r["limite"]}'
        # moins d'images que l'écran n'en montre n'est pas une perte ; une définition baissée doit rapporter pour de bon
        ok = m["bas"] >= a["bas"] * .95 and (m["bas"] >= .8 * m["ips"] or m["ips"] >= hz * .9 or m["bas"] > a["bas"] * 1.1) if r["limite"] != E.get("limite", 0) else gain > max(2, .05 * note(a, but)) if r["part"] < E.get("part", 1) else m["ips"] >= but * .93
        if ok: r["acquis"].append({"date": m["date"], "part": r["part"], "limite": r["limite"], **valeurs}); dit = ("mieux", valeurs)
        else: r["refus"].append(voulu); r["part"], r["limite"] = E.get("part", 1.0), E.get("limite", 0); dit = ("retour", valeurs)
    if r["mode"] == "auto" and not (dit and dit[0] == "retour"):
        g = diagnostic(m, P, r); v = g["propose"]
        if v and f'{v["part"]:.2f}/{v["limite"]}' not in r["refus"]: r["essai"] = {"avant": m, "part": r["part"], "limite": r["limite"]}; r.update(v); dit = dit or ("essai", {"ips": round(m["ips"]), "part": round(v["part"] * 100), "limite": v["limite"], "cause": g["cause"]})
    d["jeux"][cle] = r; ecrire(d); return dit
def effectif(r, P):
    """ce qu'on applique : (part, limite) d'après le mode"""
    hz = P["ecran"]["hz"]
    if r["mode"] == "aucun": return 1.0, 0
    if r["mode"] == "beau": return max(r["part"], .77), r["limite"]
    if r["mode"] == "calme": return r["part"], r["limite"] or calme(hz)
    return r["part"], r["limite"]
# --- lancer
def enveloppe(cmd, r, P, dossier=None, gs=True, natif=False):
    """rend (commande, variables, moyen) ; moyen : gamescope, ecran (on change la définition de l'écran) ou rien. natif : un jeu que l'on lance nous-mêmes"""
    part, lim = effectif(r, P); E = {}; e = P["ecran"]; moyen = None; c = list(cmd)
    if P["deux"] and r["carte"] != "economie" and (r["carte"] == "puissante" or not sur_batterie() or r["mode"] != "calme"): E |= {"__NV_PRIME_RENDER_OFFLOAD": "1", "__GLX_VENDOR_LIBRARY_NAME": "nvidia", "__VK_LAYER_NV_optimus": "NVIDIA_only"} if any(x["genre"] == "nvidia" for x in P["cartes"]) else {"DRI_PRIME": "1"}
    if P["mangohud"] and (r["mode"] != "aucun" or r["compteur"]):
        K = []
        if lim: K.append(f"fps_limit={lim}")
        if dossier and r["mode"] != "aucun": K += [f"output_folder={dossier}", "autostart_log=40", "log_duration=1500", "log_interval=0"]
        K += ["fps", "frametime", "gpu_temp", "cpu_temp", "font_size=20", "background_alpha=0.3"] if r["compteur"] else ["alpha=0", "background_alpha=0", "fps_only"]
        E |= {"MANGOHUD": "1", "MANGOHUD_CONFIG": ",".join(K)}
        if natif: c = ["mangohud"] + c
    if part < .99:
        l, h = (round(x * part / 2) * 2 for x in (e["l"], e["h"]))
        if gs and P["gamescope"]:
            c = ["env", "-u", "LD_PRELOAD", P["gamescope"], "-w", str(l), "-h", str(h), "-W", str(e["l"]), "-H", str(e["h"]), "-F", "fsr", "-f", "-r", str(lim or e["hz"]), "--", "env", *([f"LD_PRELOAD={os.environ['LD_PRELOAD']}"] if os.environ.get("LD_PRELOAD") else []), *c]; moyen = "gamescope"
        else:
            M = [m for m in e["modes"] if abs(m[0] / m[1] - e["l"] / e["h"]) < .03 and m[0] < e["l"]]
            if M and e["nom"]: moyen = ("ecran", min(M, key=lambda m: abs(m[0] - l)))
    if natif and shutil.which("gamemoderun"): c = ["gamemoderun"] + c
    return c, E, moyen
def definition(e, m=None): subprocess.run(["xrandr", "--output", e["nom"], "--mode", f"{(m or (e['l'], e['h']))[0]}x{(m or (e['l'], e['h']))[1]}", *(["--rate", str(e["hz"])] if not m else [])], capture_output=True, env=dehors())
def partout():
    """le compteur demandé pour tous les jeux, dans L'arcade"""
    try: return bool(json.load(open(f"{H}/.local/share/djetos/jeux.json")).get("infos"))
    except (OSError, ValueError, AttributeError): return False
def joue(cle, cmd, natif=False, cwd=None, apres_coup=True, devant=()):
    """lance le jeu avec ses réglages, puis tire les leçons de la partie. Rend le code du jeu"""
    d = lire(); r = dict(d["jeux"].get(cle) or propre({})); r["compteur"] = r["compteur"] or partout(); P = pc(); T = f"{ETAT}-{os.getpid()}"; os.makedirs(T, exist_ok=True); c, E, moyen = enveloppe(cmd, r, P, T if d["mesure"] else None, d["gamescope"], natif); env = {**os.environ, **E}; mj = shutil.which("djet-jeu"); avant = subprocess.run([mj, "etat"], capture_output=True, text=True, env=dehors()).stdout.strip() if mj else "on"
    if avant == "off": subprocess.run([mj, "on"], capture_output=True, env=dehors())
    if r["mode"] == "calme" and shutil.which("powerprofilesctl"): subprocess.run(["powerprofilesctl", "set", "balanced"], capture_output=True, env=dehors())
    try:
        if isinstance(moyen, tuple): definition(P["ecran"], moyen[1])
        t = time.monotonic(); code = _attend([*devant, *c], env, cwd); s = time.monotonic() - t
        if moyen == "gamescope" and code and s < 12: d = lire(); d["gamescope"] = False; ecrire(d); c, E, moyen = enveloppe(cmd, r, P, T if d["mesure"] else None, False, natif); isinstance(moyen, tuple) and definition(P["ecran"], moyen[1]); t = time.monotonic(); code = _attend([*devant, *c], {**os.environ, **E}, cwd); s = time.monotonic() - t          # cette carte graphique ne veut pas de gamescope : on s'en passe désormais
    finally:
        if isinstance(moyen, tuple): definition(P["ecran"])
        if avant == "off": subprocess.run([mj, "off"], capture_output=True, env=dehors())
    F = sorted((f for f in glob.glob(T + "/*.csv") if not f.endswith("_summary.csv")), key=os.path.getsize); m = mesure(F[-1]) if F else None; dit = apres(cle, m, P) if m and r["mode"] != "aucun" else None; [os.remove(f) for f in glob.glob(T + "/*")]; os.rmdir(T); apres_coup and dit and subprocess.Popen([sys.executable, ICI, "--annonce", cle, dit[0], json.dumps(dit[1])], env=dehors(), start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return code
def _attend(c, env, cwd):
    import signal
    try: p = subprocess.Popen(c, env=env, cwd=cwd)
    except OSError as e: print(e, file=sys.stderr); return 127
    for x in (signal.SIGTERM, signal.SIGINT): signal.signal(x, lambda s, _f: p.send_signal(s))
    return p.wait()
