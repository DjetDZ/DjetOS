"""Un logiciel téléchargé sur un site : ce qu'il est, d'où il vient, ce qu'il changerait. .deb et AppImage."""
import configparser, glob, hashlib, os, re, shutil, struct, subprocess, tempfile
H = os.path.expanduser("~"); APPLIS = H + "/Applications"; MENU = H + "/.local/share/applications"; ICONES = H + "/.local/share/icons/djetos-appimage"
class Souci(Exception): pass
def lance(*c, **k): return subprocess.run(c, capture_output=True, text=True, errors="replace", **{"env": {**os.environ, "LC_ALL": "C.UTF-8"}, **k})
def machine(): return lance("dpkg", "--print-architecture").stdout.strip() or "amd64"
def empreinte(f):
    h = hashlib.sha256()
    with open(f, "rb") as x:
        for b in iter(lambda: x.read(1 << 20), b""): h.update(b)
    return h.hexdigest()
def genre(f):
    """« deb », « appimage », ou None"""
    try:
        with open(f, "rb") as x: t = x.read(64)
    except OSError: raise Souci("illisible")
    if t[:8] == b"!<arch>\n": return "deb"
    if t[:4] == b"\x7fELF" and t[8:10] == b"AI": return "appimage"
# --- les paquets .deb
def fiche(f):
    r = lance("dpkg-deb", "-f", f)
    if r.returncode: raise Souci("abime")
    d = dict(re.findall(r"^([A-Za-z][\w-]*): ?(.*(?:\n[ \t].*)*)", r.stdout, re.M)); n = d.get("Package", "")
    if not re.fullmatch(r"[a-z0-9][a-z0-9+.-]+", n) or not d.get("Version"): raise Souci("abime")
    q = lance("dpkg-query", "-W", "-f", "${db:Status-Status} ${Version}", n).stdout.split(); la = q[1] if len(q) > 1 and q[0] == "installed" else None; t, _, s = d.get("Description", "").partition("\n")
    s = "\n".join("" if l.strip() == "." else l.strip() for l in s.split("\n")).strip()
    return {"paquet": n, "version": d["Version"], "arch": d.get("Architecture", ""), "auteur": re.sub(r"\s*<[^>]*>", "", d.get("Maintainer", "")).strip(), "titre": t.strip(), "texte": s, "site": d.get("Homepage", ""), "taille": int(re.sub(r"\D", "", d.get("Installed-Size", "")) or 0) * 1024, "la": la,
            "etat": "neuf" if not la else "pareil" if la == d["Version"] else "nouveau" if lance("dpkg", "--compare-versions", d["Version"], "gt", la).returncode == 0 else "vieux"}
def convient(d): return d["arch"] in ("all", machine()) or d["arch"] in lance("dpkg", "--print-foreign-architectures").stdout.split()
def simule(f):
    """ce que l'installation changerait, sans rien toucher : ([ajoutés], [enlevés]) ; Souci si c'est impossible, None tant que ce PC ne connaît pas encore les paquets d'Ubuntu"""
    if not glob.glob("/var/lib/apt/lists/*ubuntu*_Packages*"): return None
    r = lance("apt-get", "-s", "-y", "install", os.path.abspath(f))
    if r.returncode:
        m = re.search(r"Depends: ([\w.+-]+)", r.stdout + r.stderr); raise Souci("manque " + m[1] if m else "manque")
    return re.findall(r"^Inst (\S+)", r.stdout, re.M), re.findall(r"^Remv (\S+)", r.stdout, re.M)
# --- les AppImage : tout le logiciel dans un seul fichier
def convient_elf(f):
    with open(f, "rb") as x: t = x.read(20)
    return struct.unpack("<H", t[18:20])[0] in {"amd64": (0x3E, 3), "arm64": (0xB7,)}.get(machine(), ())
def joli(f): return re.sub(r"[-_. ]+(x86[-_]64|amd64|aarch64|arm64|linux|setup)\b.*$", "", re.sub(r"(?i)\.appimage$", "", os.path.basename(f)), flags=re.I).replace("_", " ").strip(" -.") or "AppImage"
def cle(n): return re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-")[:60] or "appli"
def rend_lancable(f): os.chmod(f, os.stat(f).st_mode | 0o100)
def _regarde(f, d):
    """la fiche et l'icône que l'AppImage porte en elle"""
    R = d + "/squashfs-root"; A = ["*.desktop", ".DirIcon", "*.png", "*.svg"]; vus = set()
    while A and len(vus) < 24:
        m = A.pop(0); vus.add(m)
        try: lance(f, "--appimage-extract", m, cwd=d, timeout=60)
        except (OSError, subprocess.TimeoutExpired): return {}, None
        for p in glob.glob(R + "/**/*", recursive=True) + glob.glob(R + "/.DirIcon"):          # souvent des raccourcis vers le vrai fichier, resté dans l'AppImage
            if os.path.islink(p) and not os.path.exists(p): c = os.path.normpath(os.path.join(os.path.dirname(os.path.relpath(p, R)), os.readlink(p))); c[:1] not in "/." and c not in vus and c not in A and A.append(c)
    F = sorted(glob.glob(R + "/*.desktop")); e = {}
    if F:
        c = configparser.RawConfigParser(strict=False, interpolation=None); c.optionxform = str
        try: c.read(F[0], encoding="utf-8"); e = dict(c["Desktop Entry"])
        except (configparser.Error, KeyError, UnicodeDecodeError): pass
    i = os.path.basename(e.get("Icon", "")); L = [p for s in (".png", ".svg", "") if i for p in (f"{R}/{i}{s}", f"{R}/usr/share/icons/hicolor/256x256/apps/{i}{s}", f"{R}/usr/share/icons/hicolor/scalable/apps/{i}{s}")] + [R + "/.DirIcon"]
    r = os.path.realpath(R); return e, next((p for p in L if os.path.isfile(p) and os.path.realpath(p).startswith(r + "/")), None)
def _propre(t): return re.sub(r"[\x00-\x1f\x7f]+", " ", str(t)).strip()[:200]
def ajoute(f):
    """range l'AppImage dans ~/Applications et la met dans le menu ; rend le nom et la clé"""
    os.makedirs(APPLIS, exist_ok=True); os.makedirs(MENU, exist_ok=True); os.makedirs(ICONES, exist_ok=True); f = os.path.abspath(f)
    with tempfile.TemporaryDirectory(prefix="djet-paquet-") as d:
        rend_lancable(f); e, i = _regarde(f, d); n = _propre(e.get("Name") or joli(f)); k = cle(n); b = f"{APPLIS}/{k}.AppImage"
        if os.path.abspath(b) != f: shutil.copy2(f, b + "~"); os.replace(b + "~", b); os.path.dirname(f) != APPLIS and os.path.exists(f) and os.remove(f)
        rend_lancable(b); ic = "application-x-executable"
        if i:
            with open(i, "rb") as x: t = x.read(512)
            ic = f"{ICONES}/{k}.{'png' if t[:4] == bytes([137]) + b'PNG' else 'svg'}"; shutil.copyfile(i, ic)
    L = ["[Desktop Entry]", "Type=Application", f"Name={n}", *(f"{c}={_propre(v)}" for c, v in e.items() if re.fullmatch(r"(Comment|GenericName|Keywords)(\[\w+\])?|Categories|MimeType|StartupWMClass", c)), f'Exec="{b}" %U', f"TryExec={b}", f"Icon={ic}", "Terminal=" + ("true" if e.get("Terminal", "").lower() == "true" else "false"), f"X-DjetOS-AppImage={k}", "Actions=retirer;", "", "[Desktop Action retirer]", "Name=Uninstall", "Name[fr]=Désinstaller", "Name[es]=Desinstalar", "Name[de]=Deinstallieren", "Name[it]=Disinstalla", "Name[pt]=Desinstalar", "Name[nl]=Verwijderen", "Name[pl]=Odinstaluj", "Name[tr]=Kaldır", "Name[ar]=إلغاء التثبيت", f"Exec=djet-paquet --retirer {k}", ""]
    open(f"{MENU}/appimage-{k}.desktop", "w", encoding="utf-8").write("\n".join(L)); shutil.which("update-desktop-database") and lance("update-desktop-database", "-q", MENU); return n, k
def nom(k):
    try: return re.search(r"^Name=(.*)", open(f"{MENU}/appimage-{cle(k)}.desktop", encoding="utf-8").read(), re.M)[1]
    except (OSError, TypeError): return None
def retire(k): k = cle(k); [os.remove(p) for p in (f"{APPLIS}/{k}.AppImage", f"{MENU}/appimage-{k}.desktop", *glob.glob(f"{ICONES}/{k}.*")) if os.path.exists(p)]
def ouvre(f): rend_lancable(f); return subprocess.Popen([os.path.abspath(f)], cwd=H, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
