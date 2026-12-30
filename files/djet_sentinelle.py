"""La sentinelle : l'état de la sécurité du PC, en clair. Un avis n'arrive que s'il y a quelque chose à faire."""
import glob, hashlib, json, os, pwd, re, subprocess, time, urllib.request
ETAT = "/var/lib/djetos/securite.json"; REPERE = "/var/lib/djetos/repere-securite.json"
def run(*c, t=60):
    try: return subprocess.run(c, capture_output=True, text=True, errors="replace", timeout=t, env={**os.environ, "LC_ALL": "C"}).stdout
    except (OSError, subprocess.TimeoutExpired): return ""
def lire(p):
    try: return open(p, errors="replace").read()
    except OSError: return ""
# --- les faits, relevés par le système toutes les trois heures
def ports(t):
    """ce qui écoute au-delà de ce PC : {(port, programme)}"""
    r = set()
    for l in t.splitlines():
        c = l.split()
        if len(c) < 5: continue
        a, _, p = c[4].rpartition(":"); a = a.split("%")[0].strip("[]"); m = re.search(r'"([^"]+)"', l)
        if a.startswith("127.") or a in ("::1", "::ffff:127.0.0.1") or not p.isdigit(): continue
        r.add((int(p), m[1] if m else "?"))
    return sorted(r)
def altere(t):
    """programmes livrés par un paquet dont le contenu a changé ; les réglages et la documentation ne comptent pas"""
    return sorted(m[1] for l in t.splitlines() if (m := re.match(r"..5\S*\s+(?!c )(/(?:usr/)?(?:s?bin|lib(?:64|exec)?)/\S+)", l)) and not re.search(r"\.pyc$|/modules\.|/locale|/djet|/share/|\.cache$|/os-release$", m[1]))
def sans_mdp(shadow, passwd):
    C = {l.split(":")[0]: l.split(":") for l in passwd.splitlines() if l.count(":") >= 6}; return sorted(l.split(":")[0] for l in shadow.splitlines() if l.split(":")[1:2] == [""] and l.split(":")[0] in C and not re.search(r"nologin|false$", C[l.split(":")[0]][6]))
def admins(passwd, group):
    A = {l.split(":")[0] for l in passwd.splitlines() if l.split(":")[2:3] == ["0"]}
    for l in group.splitlines():
        c = l.split(":")
        if c[0] in ("sudo", "admin", "wheel") and len(c) > 3: A |= {x for x in c[3].split(",") if x}
    return sorted(A)
def essais_rates(j):
    """échecs de connexion depuis hier : (depuis le réseau, devant le PC)"""
    return len(re.findall(r"sshd.*(?:Failed password|Invalid user|authentication failure)", j)), len(re.findall(r"(?:lightdm|xfce4-screensaver|login|sudo|su)\S*(?:\[\d+\])?:.*(?:authentication failure|FAILED LOGIN)", j))
def setuid():
    F = run("find", "/usr", "/opt", "-xdev", "-perm", "-4000", "-type", "f", t=300).split("\n"); r = []
    for f in filter(None, F):
        if not run("dpkg-query", "-S", f) and not run("dpkg-query", "-S", re.sub("^/usr", "", f)): r.append(f)
    return r
def ssh():
    """(écoute, mot de passe accepté)"""
    if not run("systemctl", "is-active", "ssh").startswith("active") and not run("systemctl", "is-active", "ssh.socket").startswith("active"): return False, False
    return True, "passwordauthentication yes" in run("sshd", "-T").lower() or not run("sshd", "-T")
def faits(profond=False, avant=None):
    a = avant or {}; pw = lire("/etc/passwd"); s = run("mokutil", "--sb-state"); jour = run("journalctl", "--since", "-1 day", "--no-pager", "-o", "short", "-t", "sshd", "-t", "lightdm", "-t", "sudo", "-t", "su", "-t", "login", "-t", "xfce4-screensaver-dialog"); sh, mdp = ssh(); racine = run("findmnt", "-no", "SOURCE", "/").strip().split("[")[0]
    try: succes = os.path.getmtime("/var/lib/apt/periodic/unattended-upgrades-stamp")
    except OSError: succes = 0
    maj = [l.split()[1] for l in run("apt-get", "-s", "-o", "Debug::NoLocking=true", "dist-upgrade", t=120).splitlines() if l.startswith("Inst ") and re.search(r"-security\b", l)]
    d = dict(date=time.time(), parefeu="Status: active" in run("ufw", "status"), secureboot=None if not s.strip() else "enabled" in s, chiffre=bool(racine) and "crypt" in run("lsblk", "-nso", "TYPE", racine), apparmor=lire("/sys/module/apparmor/parameters/enabled").strip() == "Y",
        vides=sans_mdp(lire("/etc/shadow"), pw), auto=next((m[1].strip() for f in ["/etc/lightdm/lightdm.conf", *sorted(glob.glob("/etc/lightdm/lightdm.conf.d/*.conf"))] if (m := re.search(r"^\s*autologin-user\s*=\s*(\S+)", lire(f), re.M))), None), admins=admins(pw, lire("/etc/group")), ports=ports(run("ss", "-Htulpn")), ssh=sh, ssh_mdp=mdp, rates=list(essais_rates(jour)),
        maj=maj[:200], maj_auto='Unattended-Upgrade "1"' in run("apt-config", "dump"), maj_date=succes, redemarrer=os.path.exists("/run/reboot-required") and re.search(r"linux-image|libc6|openssl|libssl", lire("/run/reboot-required.pkgs")) is not None, depots=sorted({m for f in glob.glob("/etc/apt/sources.list.d/*") + ["/etc/apt/sources.list"] for m in re.findall(r"https?://([^/\s]+)", re.sub(r"(?m)^\s*#.*", "", lire(f)).replace("https://raw.githubusercontent.com/DjetDZ/DjetOS/depot", "")) if not re.search(r"(?:^|\.)(?:ubuntu\.com|mozilla\.org)$", m)}),
        profond=a.get("profond", 0), altere=a.get("altere", []), suid=a.get("suid", []))
    if profond: d.update(profond=time.time(), altere=altere(run("dpkg", "--verify", t=1500)), suid=setuid())
    return d
def releve():
    """garde aussi un repère : ce qui existait à la première visite n'est pas une nouveauté"""
    try: av = json.load(open(ETAT))["faits"]
    except (OSError, ValueError, KeyError): av = {}
    d = faits(bool(av.get("altere") or av.get("suid")) or time.time() - av.get("profond", 0) > 7 * 86400 and nuit_ou_secteur(), av)   # après une alerte, on revérifie à chaque fois
    try: r = json.load(open(REPERE))
    except (OSError, ValueError): r = {}
    for k in ("admins", "depots"): r.setdefault(k, d[k])
    if d["profond"]:
        for k in ("altere", "suid"): r.setdefault(k, d[k])
    r["admins"] = [x for x in r["admins"] if x in d["admins"]]
    for f, c in ((REPERE, r), (ETAT, dict(faits=d, repere=r))): os.makedirs(os.path.dirname(f), exist_ok=True); open(f + ".n", "w").write(json.dumps(c, ensure_ascii=False)); os.chmod(f + ".n", 0o644); os.replace(f + ".n", f)
def nuit_ou_secteur(): return not any(lire(p + "/status").strip() == "Discharging" for p in glob.glob("/sys/class/power_supply/BAT*"))
def accepter(cle):
    """« C'est moi » : la nouveauté devient normale"""
    r = json.load(open(REPERE)); d = json.load(open(ETAT)); f = d["faits"]
    if cle in ("admins", "depots", "altere", "suid"): r[cle] = f[cle]; json.dump(r, open(REPERE, "w")); d["repere"] = r; json.dump(d, open(ETAT, "w"))
# --- ce qui regarde l'utilisateur seul
def personnel():
    H = os.path.expanduser("~"); r = dict(demarrage=sorted(os.path.basename(f) for f in glob.glob(H + "/.config/autostart/*.desktop") if not re.search(r"(?m)^Hidden\s*=\s*true|\A(?!(?s:.*^Exec.*^Exec))(?s:.*)^Exec=/usr/local/bin/djet-[a-z-]+( --[a-z]+)?$", lire(f)) and not os.path.exists("/etc/xdg/autostart/" + os.path.basename(f))), cles=len([l for l in lire(H + "/.ssh/authorized_keys").splitlines() if l.strip() and not l.startswith("#")]), ouvert=False, copie=None)
    try: r["ouvert"] = bool(os.stat(H).st_mode & 0o007)
    except OSError: pass
    for f in (H + "/.config/djetos/phenix.json", H + "/.config/djetos-sauvegarde.json"):
        try: r["copie"] = max(r["copie"] or 0, json.load(open(f)).get("date") or 0)
        except (OSError, ValueError): pass
    return r
# --- le jugement : (clé, niveau, phrase, valeurs, bouton). 0 bien, 1 à voir, 2 à régler ; None : pour information
def juger(d, r, p, n=None):
    n = n or time.time(); R = []; J = lambda *a, v=(), b=None: R.append((a[0], a[1], a[2], [str(x) for x in v], b)); neuf = lambda k: [x for x in d.get(k, []) if x not in r.get(k, d.get(k, []))]
    J("parefeu", 0, "Le pare-feu bloque les connexions venues de l'extérieur.") if d["parefeu"] else J("parefeu", 2, "Le pare-feu est éteint : les autres appareils du réseau peuvent atteindre ce PC.", b=("Le rallumer", "parefeu"))
    vieux = (n - d["maj_date"]) / 86400 if d["maj_date"] else None
    if not d["maj_auto"]: J("maj", 2, "Les mises à jour de sécurité automatiques sont coupées.", b=("Les remettre", "majauto"))
    elif d["maj"] and (vieux is None or vieux > 4): J("maj", 2, "{0} corrections de sécurité attendent d'être installées.", v=[len(d["maj"])], b=("Les installer", "maj"))
    elif d["maj"]: J("maj", 1, "{0} corrections de sécurité arrivent toutes seules cette nuit.", v=[len(d["maj"])], b=("Les installer maintenant", "maj"))
    else: J("maj", 0, "Les corrections de sécurité sont à jour.")
    if d["redemarrer"]: J("redemarrer", 1, "Une correction importante attend un redémarrage.")
    for u in d["vides"]: J("vide-" + u, 2, "Le compte {0} n'a pas de mot de passe : n'importe qui peut l'ouvrir.", v=[u], b=("Lui en donner un", "comptes"))
    if d["auto"]: J("auto", 1, "Le PC s'ouvre sans demander de mot de passe (compte {0}).", v=[d["auto"]], b=("Le demander", "autologin"))
    if neuf("admins"): J("admins", 2, "Nouveau compte avec tous les droits : {0}. Si ce n'est pas toi, supprime-le.", v=[", ".join(neuf("admins"))], b=("C'est moi", "ok:admins"))
    if d["ssh"] and d["ssh_mdp"]: J("ssh", 1, "On peut se connecter à ce PC à distance avec un simple mot de passe (SSH).", b=("Exiger une clé", "sshcle") if p["cles"] else ("Couper l'accès", "sshoff"))
    if d["rates"][0] >= 20: J("intrus", 2 if d["ssh_mdp"] else 1, "{0} essais de mot de passe ratés depuis le réseau en un jour. Quelqu'un essaie d'entrer.", v=[d["rates"][0]], b=("Couper l'accès", "sshoff"))
    if d["rates"][1] >= 10: J("local", 1, "{0} mots de passe ratés sur ce PC en un jour. Si ce n'est pas toi, change le tien.", v=[d["rates"][1]])
    if neuf("altere"): J("altere", 2, "Des programmes du système ont été modifiés : {0}.", v=[", ".join(neuf("altere")[:3])], b=("C'est moi", "ok:altere"))
    if neuf("suid"): J("suid", 2, "Un programme inconnu a tous les droits : {0}.", v=[", ".join(neuf("suid")[:3])], b=("C'est moi", "ok:suid"))
    if not neuf("altere") and not neuf("suid") and d["profond"]: J("intact", 0, "Les programmes du système sont intacts.") if not d["altere"] and not d["suid"] else J("intact", None, "{0} programmes du système diffèrent de l'original, déjà connus de toi.", v=[len(d["altere"]) + len(d["suid"])])
    if neuf("depots"): J("depots", 1, "Nouvelle source de logiciels : {0}. Elle peut installer des programmes sur ce PC.", v=[", ".join(neuf("depots"))], b=("C'est moi", "ok:depots"))
    if p["ouvert"]: J("ouvert", 1, "Les autres comptes de ce PC peuvent lire tes fichiers.", b=("Les fermer", "dossier"))
    c = (n - p["copie"]) / 86400 if p["copie"] else None
    if c is None: J("copie", 1, "Aucune copie de tes fichiers : un virus ou un disque cassé peut tout emporter.", b=("Ouvrir Le phénix", "phenix"))
    elif c > 14: J("copie", 1, "Dernière copie de tes fichiers il y a {0} jours.", v=[int(c)], b=("Ouvrir Le phénix", "phenix"))
    else: J("copie", 0, "Tes fichiers ont une copie récente.")
    if not d["apparmor"]: J("apparmor", 2, "La protection des programmes (AppArmor) est éteinte.")
    J("secureboot", 0, "Le démarrage est vérifié (Secure Boot).") if d["secureboot"] else J("secureboot", None, "Le démarrage n'est pas vérifié : Secure Boot s'active dans le BIOS du PC.")
    J("chiffre", 0, "Le disque est chiffré : illisible en cas de vol.") if d["chiffre"] else J("chiffre", None, "Le disque n'est pas chiffré. Pour tes papiers importants, utilise le coffre-fort.", b=("Ouvrir le coffre-fort", "coffre"))
    return sorted(R, key=lambda x: -(x[1] if x[1] is not None else .5))
def fuite(mdp):
    """combien de fois ce mot de passe a fuité. Seuls 5 caractères d'une empreinte partent : le service ne peut pas deviner le mot de passe"""
    h = hashlib.sha1(mdp.encode()).hexdigest().upper(); q = urllib.request.Request(os.environ.get("DJET_FUITES", "https://api.pwnedpasswords.com/range/") + h[:5], headers={"User-Agent": "DjetOS", "Add-Padding": "true"})
    for l in urllib.request.urlopen(q, timeout=15).read().decode().splitlines():
        a, _, n = l.partition(":")
        if a == h[5:]: return int(n)
    return 0
def avis(R, vus, demarrage, n=None):
    """(phrases à montrer, mémoire) : une fois par problème, puis un rappel par mois ; jamais plus d'un avis « à voir » par semaine"""
    n = n or time.time(); m = {"pb": {}, "demarrage": demarrage, "calme": vus.get("calme", 0)}; o = []
    for c, k, t, v, _ in R:
        if not k: continue
        d, av = vus.get("pb", {}).get(c, [0, 0])
        if k == 2 and (av < 2 or n - d > 7 * 86400): o.append((2, t, v)); d = n
        elif k == 1 and n - d > 30 * 86400:
            if n - m["calme"] > 7 * 86400: o.append((1, t, v)); m["calme"] = d = n
            else: k = 0
        m["pb"][c] = [d, max(k, 0)]
    for x in demarrage:
        if "demarrage" in vus and x not in vus["demarrage"]: o.append((1, "Un nouveau programme démarre avec ta session : {0}.", [re.sub(r"\.desktop$", "", x)]))
    return o, m
