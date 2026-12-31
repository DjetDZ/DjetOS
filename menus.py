"""Traduit les noms et les descriptions du menu dans les fichiers .desktop.  menus.py RACINE"""
import glob, json, re, sys
R = sys.argv[1]; L = "en es ar de it pt nl pl tr".split(); cle = lambda s: s.replace("’", "'").strip(); T = {l: {cle(k): v for k, v in json.load(open(f"files/langues/{l}.json")).items()} for l in L}; manque = set()
for x in open("babel/menus.txt"):
    f, *v = x.rstrip("\n").split("|")
    for l, t in zip(L, v): T[l][cle(f)] = t
MOTL = {x.split("|")[0]: dict(zip(L, x.rstrip("\n").split("|")[1:])) for x in open("babel/mots.txt")}; assert all(len(v) == len(L) for v in MOTL.values())          # les mots simples, langue par langue
def mots(*t): return ";".join(dict.fromkeys(m for x in t for m in (x or "").split(";") if m)) + ";"
PROPRES = {"DjetOS", "Evolution"}
for p in glob.glob(R + "/usr/share/applications/djet-*.desktop") + glob.glob(R + "/usr/share/xsessions/djetos*.desktop") + glob.glob(R + "/etc/skel/Desktop/installer.desktop"):
    o = []; S = open(p, encoding="utf8").read().split("\n")
    for l in S:
        if re.match(r"(Name|GenericName|Comment|Keywords)\[\w+\]=", l) and l[l.index("[") + 1:l.index("]")] in L: continue
        o.append(l); m = re.match(r"(Name|GenericName|Comment)=(.+)", l)
        if m and m[2] not in PROPRES:
            for g in L:
                t = T[g].get(cle(m[2]))
                if t: o.append(f"{m[1]}[{g}]={t}")
                else: manque.add((p.split("/")[-1], m[2]))
        if l.startswith("Keywords=") and (w := MOTL.get(p.split("/")[-1][:-8])): o += [f"Keywords[{g}]={mots(l[9:], w[g])}" for g in L]
    open(p, "w", encoding="utf8").write("\n".join(o))
for a, b in sorted(manque): print("menu sans traduction :", a, "|", b)
# actions du clic droit dans les fichiers
for p in glob.glob(R + "/etc/xdg/xdg-xfce/Thunar/uca.xml"):
    s = open(p, encoding="utf8").read()
    def un(m):
        b = m[0]
        if "<unique-id>djetos-" not in b: return b
        b = re.sub(r'\n *<(name|description) xml:lang="[^"]*">[^<]*</\1>', "", b)
        def deux(x):
            t = [(g, T[g].get(cle(x[2]))) for g in L]
            for g, v in t: v or print("clic droit sans traduction :", g, x[2])
            return x[0] + "".join(f'\n    <{x[1]} xml:lang="{g}">{v}</{x[1]}>' for g, v in t if v)
        return re.sub(r"<(name|description)>([^<]*)</\1>", deux, b)
    open(p, "w", encoding="utf8").write(re.sub(r"<action>.*?</action>", un, s, flags=re.S))
# les logiciels d'Ubuntu dont les traductions sont rangées ailleurs que dans leur fiche : le menu les trouve, mais ni la voix ni nos outils. Une copie traduite passe devant (/usr/local d'abord). Et on cache ce qui double nos outils
import configparser, gettext, os
CACHES = ("syncthing-start", "syncthing-ui", "x11vnc", "gammastep-indicator", "org.kde.kdeconnect.nonplasma"); FR = ["fr", *L]
MIEUX = {"transmission-gtk": dict.fromkeys(FR, "Transmission (torrents)"), "org.gnome.FileRoller": dict(zip(FR, "Gestionnaire d’archives|Archive Manager|Gestor de archivos comprimidos|مدير الأرشيفات|Archivverwaltung|Gestore di archivi|Gestor de arquivos|Archiefbeheer|Menedżer archiwów|Arşiv Yöneticisi".split("|"))),
         "simple-scan": dict(zip(FR, "Scanner de documents|Document Scanner|Escáner de documentos|ماسح المستندات|Dokument-Scanner|Scanner di documenti|Digitalizador de documentos|Documentenscanner|Skaner dokumentów|Belge Tarayıcı".split("|"))),
         "onboard": dict(zip(FR, "Clavier à l’écran|On-Screen Keyboard|Teclado en pantalla|لوحة مفاتيح الشاشة|Bildschirmtastatur|Tastiera su schermo|Teclado no ecrã|Schermtoetsenbord|Klawiatura ekranowa|Ekran Klavyesi".split("|"))),
         "onboard-settings": dict(zip(FR, "Réglages du clavier à l’écran|On-Screen Keyboard Settings|Ajustes del teclado en pantalla|إعدادات لوحة مفاتيح الشاشة|Bildschirmtastatur einrichten|Impostazioni della tastiera su schermo|Definições do teclado no ecrã|Instellingen schermtoetsenbord|Ustawienia klawiatury ekranowej|Ekran Klavyesi Ayarları".split("|")))}
# les mots simples que les gens tapent, en français et en anglais ; les autres langues gardent ceux du logiciel
MOTS = {"nm-connection-editor": "wifi;wi-fi;réseau;internet;vpn;network", "org.gnome.DiskUtility": "clé usb;formater;disque;partition;effacer;format;usb", "org.gnome.Calculator": "calculer;calcul;maths",
        "libreoffice-calc": "tableur;excel;feuille de calcul;tableau;spreadsheet;xlsx;budget", "libreoffice-writer": "traitement de texte;word;document;courrier;docx;texte", "libreoffice-impress": "présentation;powerpoint;diaporama;exposé;slides;pptx",
        "org.xfce.mousepad": "note;notes;bloc-notes;texte;notepad;txt", "org.pulseaudio.pavucontrol": "son;volume;micro;casque;haut-parleur;sound", "org.xfce.ristretto": "photo;image;voir;picture", "atril": "pdf;lire;document", "transmission-gtk": "torrent;télécharger;magnet;partage;download", "org.gnome.font-viewer": "police;typographie;ttf;otf;écriture;font"}
def traductions(d, l):
    for b in ("locale-langpack", "locale"):
        for x in (l, l + "_BR"):
            p = f"{R}/usr/share/{b}/{x}/LC_MESSAGES/{d}.mo"
            if os.path.exists(p): return gettext.GNUTranslations(open(p, "rb"))
O = R + "/usr/local/share/applications"; os.makedirs(O, exist_ok=True); [os.remove(p) for p in glob.glob(O + "/*.desktop")]; n = 0
for p in sorted(glob.glob(R + "/usr/share/applications/*.desktop")):
    i = os.path.basename(p)[:-8]
    if i in CACHES: open(f"{O}/{i}.desktop", "w").write(f"[Desktop Entry]\nType=Application\nName={i}\nExec=true\nNoDisplay=true\n"); continue
    c = configparser.RawConfigParser(strict=False, interpolation=None); c.optionxform = str; c.read(p, encoding="utf8"); d = c["Desktop Entry"]; g = d.get("X-Ubuntu-Gettext-Domain") or d.get("X-GNOME-Gettext-Domain")
    if i.startswith("djet-") or d.get("NoDisplay", "").lower() == "true" or not (i in MOTS or i in MIEUX or g and not d.get("Name[fr]")): continue
    if "TryExec" not in d and d.get("Exec"): d["TryExec"] = d["Exec"].split()[0]
    for l in FR:
        t = g and traductions(g, l)
        for k in ("Name", "GenericName", "Comment", "Keywords"):
            v = MIEUX.get(i, {}).get(l) if k == "Name" else None; v = v or (t and d.get(k) and t._catalog.get(d[k]))
            if v: d[f"{k}[{l}]"] = v
    if i in MOTS:
        for k in ("Keywords", "Keywords[fr]"): d[k] = mots(d.get(k), MOTS[i])
        for g, w in MOTL.get(i, {}).items(): d[f"Keywords[{g}]"] = mots(d.get(f"Keywords[{g}]") or d["Keywords"], w)
    if v := MIEUX.get(i, {}).get("en"): d["Name"] = v
    for k in ("X-Ubuntu-Gettext-Domain", "X-GNOME-Gettext-Domain"): d.pop(k, None)          # sinon le menu retraduit à sa façon, et garde l'anglais quand le nom est de nous
    with open(f"{O}/{i}.desktop", "w", encoding="utf8") as f: c.write(f, space_around_delimiters=False)
    n += 1
print("menu :", n, "logiciels traduits")
TERMINAL = dict(zip(FR, "Ouvrir un terminal ici|Open a Terminal Here|Abrir una terminal aquí|افتح طرفية هنا|Terminal hier öffnen|Apri un terminale qui|Abrir um terminal aqui|Hier een terminal openen|Otwórz tu terminal|Burada Terminal Aç".split("|")))
for p in glob.glob(R + "/etc/xdg/xdg-xfce/Thunar/uca.xml"):
    s = open(p, encoding="utf8").read(); m = re.search(r"<name>Open Terminal Here</name>", s)
    if m:
        a = s.rfind("<action>", 0, m.start()); b = s.index("</action>", a); x = s[a:b]
        for l, t in TERMINAL.items(): x = re.sub(rf'\n *<name xml:lang="{l}">[^<]*</name>', "", x)
        open(p, "w", encoding="utf8").write(s[:a] + x.replace("<name>Open Terminal Here</name>", "<name>Open Terminal Here</name>" + "".join(f'\n    <name xml:lang="{l}">{t}</name>' for l, t in TERMINAL.items())) + s[b:])
