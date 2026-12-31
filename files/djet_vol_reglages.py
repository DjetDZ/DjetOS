"""L'envol, les réglages : écrit la configuration de labwc d'après celle de Xfce. Un raccourci, un thème ou un clavier changé dans les réglages habituels vaut pour les deux affichages."""
import os, re, subprocess
from xml.sax.saxutils import quoteattr as q, escape
import djet_orchestre as O
H = os.path.expanduser("~"); DOS = f"{H}/.config/djetos-envol"
def xf(c, p=None):
    """les réglages d'un canal de Xfce : {chemin: valeur}, ou la valeur d'un seul"""
    r = subprocess.run(["xfconf-query", "-c", c, *(["-p", p] if p else ["-lv"])], capture_output=True, text=True).stdout
    if p: return r.strip()
    return {m[1]: m[2].strip() for m in re.finditer(r"^(/.*?)(?:\s{2,}(.*))?$", r, re.M)} if r else {}
def liste(c, p): return [l for l in xf(c, p).split("\n")[2:] if l]
# --- les gestes : ce que nos outils demandent au gestionnaire de fenêtres. Il n'a pas de porte pour ça ; il a des raccourcis.
# Chaque geste est un raccourci sur une touche de braille, qu'aucun clavier ne porte, et que le gardien « appuie » pour nous.
FRACTIONS = (.5, 1 / 3, 2 / 3)
def regions():
    """toutes les places où L'orchestre peut poser une fenêtre : {nom: (x, y, largeur, hauteur)} en fractions"""
    R = {}
    for f in O.FORMES:
        for n in range(1, 7):
            for r in FRACTIONS:
                for haut in (False, True):
                    for c in O.cellules(f, n, r, haut): R.setdefault(nom_region(c), c)
    return R
def nom_region(c): return "r" + "-".join(str(round(v * 1000)) for v in c)
def gestes():
    a = lambda n, **k: f'<action name="{n}"' + "".join(f" {x}={q(str(y))}" for x, y in k.items()) + "/>"
    G = {"libre": a("UnSnap"), "plein": a("Maximize"), "cache": a("Iconify"), "devant": a("ToggleAlwaysOnTop"), "partout": a("ToggleOmnipresent"), "loupe+": a("ZoomIn"), "loupe-": a("ZoomOut"), "loupe": a("ToggleMagnify"), "leve": a("Raise"), "centre": a("AutoPlace", policy="center"), "menu": a("ShowMenu", menu="root-menu"), "suivante": a("NextWindow")}
    for i in range(O.MAX): G[f"bureau{i}"] = a("GoToDesktop", to=i + 1); G[f"envoie{i}"] = a("SendToDesktop", to=i + 1, follow="no")
    va = lambda d: a("MoveToEdge", direction=d, snapWindows="no")          # aller-retour : partie de l'autre côté du bord, la fenêtre ne le trouverait pas
    G.update({"bord-droit": va("left") + va("right"), "bord-bas": va("up") + va("down")})
    return {**G, **{n: a("SnapToRegion", region=n) for n in regions()}}
def bords(n):
    """une fenêtre trop large ou trop haute pour la place n déborde de l'écran : par où la ramener"""
    x, y, l, h = regions().get(n, (0, 0, 0, 0)); return [*(["bord-droit"] if x > .01 and x + l > .99 else []), *(["bord-bas"] if y > .01 and y + h > .99 else [])]
def touche(i): return "braille_dots_" + "".join(str(b + 1) for b in range(8) if (i + 1) >> b & 1)
def touches(): return {g: touche(i) for i, g in enumerate(gestes())}
# --- les raccourcis de Xfce
FEN = {"close_window_key": '<action name="Close"/>', "hide_window_key": '<action name="Iconify"/>', "maximize_window_key": '<action name="ToggleMaximize"/>', "maximize_horiz_key": '<action name="ToggleMaximize" direction="horizontal"/>', "maximize_vert_key": '<action name="ToggleMaximize" direction="vertical"/>', "fullscreen_key": '<action name="ToggleFullscreen"/>', "above_key": '<action name="ToggleAlwaysOnTop"/>', "stick_window_key": '<action name="ToggleOmnipresent"/>', "shade_window_key": '<action name="ToggleShade"/>', "raise_window_key": '<action name="Raise"/>', "lower_window_key": '<action name="Lower"/>', "move_window_key": '<action name="Move"/>', "resize_window_key": '<action name="Resize"/>', "popup_menu_key": '<action name="ShowMenu" menu="client-menu" atCursor="no"/>', "cycle_windows_key": '<action name="NextWindow"/>', "cycle_reverse_windows_key": '<action name="PreviousWindow"/>', "switch_window_key": '<action name="NextWindow"/>', "show_desktop_key": '<action name="Execute" command="djet-envol --bureau"/>', "left_workspace_key": '<action name="GoToDesktop" to="left"/>', "right_workspace_key": '<action name="GoToDesktop" to="right"/>', "prev_workspace_key": '<action name="GoToDesktop" to="left"/>', "next_workspace_key": '<action name="GoToDesktop" to="right"/>', "move_window_prev_workspace_key": '<action name="SendToDesktop" to="left"/>', "move_window_next_workspace_key": '<action name="SendToDesktop" to="right"/>', "move_window_left_key": '<action name="SendToDesktop" to="left"/>', "move_window_right_key": '<action name="SendToDesktop" to="right"/>',
    **{f"tile_{x}_key": f'<action name="SnapToEdge" direction="{x.replace("_", "-")}" combine="yes"/>' for x in ("left", "right", "up", "down", "up_left", "up_right", "down_left", "down_right")}, **{f"workspace_{i}_key": f'<action name="GoToDesktop" to="{i}"/>' for i in range(1, 13)}, **{f"move_window_workspace_{i}_key": f'<action name="SendToDesktop" to="{i}"/>' for i in range(1, 13)}}
MODS = {"primary": "C", "control": "C", "ctrl": "C", "alt": "A", "mod1": "A", "super": "W", "mod4": "W", "shift": "S"}
def combinaison(k):
    """« <Primary><Alt>t » devient « C-A-t »"""
    M = re.findall(r"<(\w+)>", k); t = re.sub(r"<\w+>", "", k)
    if not t or any(m.lower() not in MODS for m in M): return None
    return "-".join([*dict.fromkeys(MODS[m.lower()] for m in M), {"HomePage": "XF86HomePage", "Page_Up": "Prior", "Page_Down": "Next"}.get(t, t)])
SEULES = ("super_l", "super_r", "alt_l", "alt_r", "control_l", "control_r")
def raccourcis(X):
    """[(combinaison, action)] : ceux choisis par la personne passent avant ceux d'origine"""
    R = {}
    for genre in ("commands", "xfwm4"):
        base = {p.split("/", 3)[3]: v for p, v in X.items() if p.startswith(f"/{genre}/default/")}; choix = {p.split("/", 3)[3]: v for p, v in X.items() if p.startswith(f"/{genre}/custom/")}
        L = choix if choix.pop("override", "") == "true" else {**base, **choix}
        for k, v in L.items():
            if "/" in k or not v or (genre == "xfwm4" and k in ("Up", "Down", "Left", "Right", "Escape")): continue
            c = combinaison(k); a = FEN.get(v) if genre == "xfwm4" else f"<action name=\"Execute\" command={q(v)}/>"
            if c and a: R[c.lower()] = (c, a)
    if "c-escape" in R:          # comme sous Windows : la touche Windows seule vaut Ctrl + Échap, elle ouvre le menu
        for k in ("Super_L", "Super_R"): R.setdefault(k.lower(), (k, R["c-escape"][1]))
    return list(R.values())
MULTI = {"XF86AudioRaiseVolume": "djet-envol --son +", "XF86AudioLowerVolume": "djet-envol --son -", "XF86AudioMute": "djet-envol --son muet", "XF86AudioMicMute": "djet-envol --son micro", "XF86MonBrightnessUp": "djet-envol --lumiere +", "XF86MonBrightnessDown": "djet-envol --lumiere -", "XF86AudioPlay": "djet-envol --lecture PlayPause", "XF86AudioPause": "djet-envol --lecture PlayPause", "XF86AudioStop": "djet-envol --lecture Stop", "XF86AudioNext": "djet-envol --lecture Next", "XF86AudioPrev": "djet-envol --lecture Previous"}          # sous X11, la barre et la gestion d'énergie les attrapent ; ici, personne
# --- le clavier et la souris
def clavier():
    """disposition, variante et options : celles choisies dans Xfce, sinon celles du système"""
    k = xf("keyboard-layout"); d = {}
    try: d = dict(re.findall(r'^(XKB\w+)="?([^"\n]*)"?', open("/etc/default/keyboard").read(), re.M))
    except OSError: pass
    if k.get("/Default/XkbDisable") == "false" and k.get("/Default/XkbLayout"): d.update({"XKBLAYOUT": k["/Default/XkbLayout"], "XKBVARIANT": k.get("/Default/XkbVariant", "")}); o = [k.get("/Default/XkbOptions/" + x, "") for x in ("Group", "Compose")]; any(o) and d.update({"XKBOPTIONS": ",".join(x for x in o if x)})
    return {"XKB_DEFAULT_" + n: d.get("XKB" + n, "") for n in ("MODEL", "LAYOUT", "VARIANT", "OPTIONS")}
def pointeurs():
    """les réglages de la souris et du pavé tactile, repris de Xfce"""
    P = xf("pointers"); D = {}
    for p, v in P.items():
        m = re.fullmatch(r"/([^/]+)/(.+)", p); m and D.setdefault(m[1], {}).__setitem__(m[2], v)
    r = ""
    for n, d in D.items():
        L = []; vrai = lambda v: "yes" if v in ("1", "true") else "no"
        if "RightHanded" in d: L.append(("leftHanded", "no" if d["RightHanded"] == "true" else "yes"))
        if "ReverseScrolling" in d: L.append(("naturalScroll", vrai(d["ReverseScrolling"])))
        if "Properties/libinput_Tapping_Enabled" in d: L.append(("tap", vrai(d["Properties/libinput_Tapping_Enabled"])))
        if "Properties/libinput_Disable_While_Typing_Enabled" in d: L.append(("disableWhileTyping", vrai(d["Properties/libinput_Disable_While_Typing_Enabled"])))
        try: L.append(("pointerSpeed", f"{max(-1, min(1, float(d['Properties/libinput_Accel_Speed'].replace(',', '.')))):.2f}"))
        except (KeyError, ValueError): pass
        if L: r += f"<device category={q(n.replace('_', ' '))}>" + "".join(f"<{a}>{b}</{a}>" for a, b in L) + "</device>"
    return r
def bureaux():
    n = max(1, min(O.MAX, int(xf("xfwm4", "/general/workspace_count") or 1))) if (xf("xfwm4", "/general/workspace_count") or "1").isdigit() else 1; N = liste("xfwm4", "/general/workspace_names"); A = O.lire()["activites"]
    if A: return [a["nom"] for a in A]
    return [N[i] if i < len(N) and N[i] else str(i + 1) for i in range(n)]
def rc():
    X = xf("xfce4-keyboard-shortcuts"); th = xf("xfwm4", "/general/theme") or "DjetOS-Sombre"; po = re.match(r"(.*?)\s*(\d+)$", xf("xfwm4", "/general/title_font") or "Inter Semi-Bold 10"); fam, t = (po[1], po[2]) if po else ("Inter", "10"); gras = "bold" if re.search(r"bold", fam, re.I) else "normal"; fam = re.sub(r"\s*(Semi-)?Bold\b", "", fam, flags=re.I).strip() or "Inter"; m = O.lire()["marge"]; T = touches()
    if not os.path.isdir(f"/usr/share/themes/{th}/labwc"): th = "DjetOS-Clair" if "clair" in (xf("xsettings", "/Net/ThemeName")).lower() else "DjetOS-Sombre"
    R = raccourcis(X); pris = {c.lower() for c, _ in R}; b = []
    for c, a in R: b.append(f"<keybind key={q(c)}{' onRelease=' + q('yes') if c.lower() in SEULES else ''}>{a}</keybind>")
    b += [f"<keybind key={q(k)} allowWhenLocked=\"yes\"><action name=\"Execute\" command={q(v)}/></keybind>" for k, v in MULTI.items() if k.lower() not in pris]
    b += [f"<keybind key={q(T[g])}>{a}</keybind>" for g, a in gestes().items()]
    pc = lambda v: f"{v * 100:.4f}%"; reg = "".join(f'<region name="{n}" x="{pc(c[0])}" y="{pc(c[1])}" width="{pc(c[2])}" height="{pc(c[3])}"/>' for n, c in regions().items())
    police = f"<font><name>{escape(fam)}</name><size>{t}</size><weight>{gras}</weight></font>"
    return f"""<?xml version="1.0"?>
<!-- écrit par L'envol à chaque ouverture : change plutôt les réglages de DjetOS, ou ajoute les tiens dans {DOS}/en-plus.xml -->
<labwc_config>
<core><decoration>server</decoration><gap>{m}</gap><xwaylandPersistence>yes</xwaylandPersistence></core>
<placement><policy>center</policy></placement>
<theme><name>{escape(th)}</name><icon>{escape(xf("xsettings", "/Net/IconThemeName") or "Papirus")}</icon><titlebar><layout>icon:iconify,max,close</layout></titlebar><cornerRadius>10</cornerRadius><dropShadows>yes</dropShadows>{police}</theme>
<windowSwitcher preview="yes" outlines="no"><osd show="yes" style="thumbnail"/></windowSwitcher>
<snapping><range inner="12" outer="12"/><topMaximize>yes</topMaximize></snapping>
<desktops><popupTime>700</popupTime><names>{"".join(f"<name>{escape(n)}</name>" for n in bureaux())}</names></desktops>
<regions>{reg}</regions>
<keyboard><numlock>on</numlock>{chr(10).join(b)}</keyboard>
<mouse><default/><context name="Root"><mousebind button="Left" action="Press"/><mousebind button="Right" action="Press"/></context></mouse>
<libinput><device category="default"><tap>yes</tap></device>{pointeurs()}</libinput>
<magnifier><width>-1</width><height>-1</height><initScale>1.6</initScale><increment>0.4</increment></magnifier>
{en_plus()}
</labwc_config>
"""
def en_plus():
    try: return open(DOS + "/en-plus.xml").read()
    except OSError: return ""
def environnement():
    c = xf("xsettings", "/Gtk/CursorThemeName") or "Adwaita"; t = xf("xsettings", "/Gtk/CursorThemeSize") or "24"
    return "".join(f"{k}={v}\n" for k, v in {**clavier(), "XCURSOR_THEME": c, "XCURSOR_SIZE": t if t.isdigit() and int(t) > 0 else "24"}.items() if v)
def menu(tr=lambda t: t):
    e = lambda t, a: f"<item label={q(tr(t))}>{a}</item>"; x = lambda c: f'<action name="Execute" command={q(c)}/>'
    f = lambda n, **k: f'<action name="{n}"' + "".join(f' {a}="{b}"' for a, b in k.items()) + "/>"
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<openbox_menu>
<menu id="client-menu">{e("Réduire la fenêtre", f("Iconify"))}{e("Agrandir la fenêtre", f("ToggleMaximize"))}{e("Plein écran", f("ToggleFullscreen"))}{e("Toujours devant", f("ToggleAlwaysOnTop"))}{e("Sur tous les bureaux", f("ToggleOmnipresent"))}<menu id="client-send-to-menu" label={q(tr("Envoyer vers"))}/>{e("Ranger les fenêtres", x("djet-orchestre --choix"))}<separator/>{e("Fermer", f("Close"))}</menu>
<menu id="root-menu">{e("La loupe", x("djet-loupe"))}{e("Fichiers", x("thunar"))}{e("Réglages", x("xfce4-settings-manager"))}</menu>
</openbox_menu>
"""
def ecris(tr=lambda t: t):
    """rend vrai si quelque chose a changé"""
    os.makedirs(DOS, exist_ok=True); change = False
    for n, t in (("rc.xml", rc()), ("environment", environnement()), ("menu.xml", menu(tr))):
        try: av = open(f"{DOS}/{n}", encoding="utf-8").read()
        except OSError: av = None
        if av != t: open(f"{DOS}/{n}~", "w", encoding="utf-8").write(t); os.replace(f"{DOS}/{n}~", f"{DOS}/{n}"); change = True
    return change
