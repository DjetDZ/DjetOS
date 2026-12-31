# L'habillage « Horizon » : recolore un thème Arc (GPL-3), l'arrondit, et dessine le cadre des fenêtres.  theme.py DOSSIER sombre|clair
import colorsys, glob, os, re, subprocess, sys, tempfile
from PIL import Image, ImageDraw
import numpy as np
D, GENRE = sys.argv[1], sys.argv[2]; ACCENT = (33, 150, 216); SOMBRE = GENRE == "sombre"
def couleur(r, g, b):
    """le bleu d'Arc devient celui de DjetOS, et ses gris sombres un bleu nuit"""
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    if .575 < h < .61 and s > .5: ah, al, as_ = colorsys.rgb_to_hls(*(c / 255 for c in ACCENT)); h, l, s = ah, max(0, min(1, l + al - .604)), as_ if l < .8 else s
    elif s < .36 and l < .62 and (s < .02 or .5 < h < .75) and l > .02: h, s, l = .655, .30 if l < .34 else .20, l * (.80 if l < .34 else .97)
    return tuple(round(c * 255) for c in colorsys.hls_to_rgb(h, l, s))
def css(t):
    t = re.sub(r"#([0-9a-fA-F]{6})\b", lambda m: "#%02x%02x%02x" % couleur(*(int(m[1][i:i + 2], 16) for i in (0, 2, 4))), t)
    return re.sub(r"(rgba?)\((\d+), ?(\d+), ?(\d+)", lambda m: f"{m[1]}(" + ", ".join(map(str, couleur(int(m[2]), int(m[3]), int(m[4])))), t)
def teinte(p):
    im = Image.open(p).convert("RGBA"); a = np.asarray(im).copy(); P = {tuple(c) for c in a[..., :3].reshape(-1, 3)}
    if len(P) > 4000: return
    T = {c: couleur(*map(int, c)) for c in P}; b = np.array([T[tuple(c)] for c in a[..., :3].reshape(-1, 3)], "uint8").reshape(a[..., :3].shape); a[..., :3] = b; Image.fromarray(a).save(p)
fond, haut, trait = ("#1c1e3b", "#171932", "#2e3160") if SOMBRE else ("#f4f6fc", "#e9edf8", "#cdd4e8")
PLUS = f"""
/* Horizon : des angles doux et de l'air */
button, entry, spinbutton, combobox button, .linked > button:only-child, searchbar entry {{ border-radius: 8px; }}
.linked > button:not(:only-child), .linked > entry:not(:only-child), spinbutton button, combobox > .linked > button {{ border-radius: 0; }}
.linked:not(.vertical) > button:first-child, .linked:not(.vertical) > entry:first-child {{ border-radius: 8px 0 0 8px; }}
.linked:not(.vertical) > button:last-child, .linked:not(.vertical) > entry:last-child {{ border-radius: 0 8px 8px 0; }}
button.circular, button.close, button.titlebutton {{ border-radius: 999px; }}
button {{ transition: background-color 120ms ease-out, border-color 120ms ease-out; }}
button.suggested-action {{ background-image: linear-gradient(to bottom right, #22b8e6, #2f6fe4); border-color: transparent; color: #ffffff; }}
button.suggested-action:hover {{ background-image: linear-gradient(to bottom right, #45c9f0, #4683ee); }}
button.suggested-action:disabled {{ background-image: none; }}
menu, .menu, .context-menu, popover.background {{ border-radius: 10px; padding: 5px; }}
menu menuitem, .menu menuitem {{ border-radius: 6px; padding: 5px 8px; }}
tooltip {{ border-radius: 8px; }}
decoration {{ border-radius: 11px 11px 0 0; }}
.maximized decoration, .tiled decoration, .fullscreen decoration {{ border-radius: 0; }}
headerbar, .titlebar {{ border-radius: 11px 11px 0 0; }}
.maximized headerbar, .maximized .titlebar, .tiled headerbar {{ border-radius: 0; }}
scrollbar slider {{ border-radius: 99px; min-width: 5px; min-height: 5px; }}
progressbar progress, progressbar trough, levelbar trough, levelbar block, scale trough, scale highlight {{ border-radius: 99px; }}
progressbar progress {{ background-image: linear-gradient(to right, #22b8e6, #2f6fe4); border-color: transparent; }}
notebook > header tab {{ border-radius: 8px 8px 0 0; }}
frame > border, .frame {{ border-radius: 6px; }}
check:not(:checked):not(:indeterminate), radio:not(:checked):not(:indeterminate) {{ -gtk-icon-source: none; background-image: none; background-color: alpha({'#ffffff' if SOMBRE else '#1c2250'}, .05); border: 1px solid alpha({'#b9c4ff' if SOMBRE else '#1c2250'}, .42); min-width: 13px; min-height: 13px; border-radius: 4px; }}
radio:not(:checked):not(:indeterminate) {{ border-radius: 99px; }}
checkbutton check:dir(ltr), radiobutton radio:dir(ltr) {{ margin-right: 7px; }}
checkbutton check:dir(rtl), radiobutton radio:dir(rtl) {{ margin-left: 7px; }}
checkbutton label:not(:only-child):first-child, checkbutton label:not(:only-child):last-child, radiobutton label:not(:only-child):first-child, radiobutton label:not(:only-child):last-child {{ margin-left: 0; margin-right: 0; }}
menu check:not(:checked), menu radio:not(:checked), menuitem check:not(:checked), menuitem radio:not(:checked) {{ border-color: alpha({'#b9c4ff' if SOMBRE else '#1c2250'}, .30); }}
.xfce4-panel.panel.background {{ background-color: alpha(#171932, .94); color: #dfe4ff; border: none; box-shadow: inset 0 1px alpha(#8ea2ff, .16); }}
.xfce4-panel.panel.background button {{ border-radius: 8px; border: none; margin: 3px 1px; padding: 0 6px; background-color: transparent; background-image: none; box-shadow: none; color: #dfe4ff; }}
.xfce4-panel.panel.background button label, .xfce4-panel.panel.background button image {{ color: #dfe4ff; }}
.xfce4-panel.panel.background button:hover {{ background-color: alpha(#ffffff, .10); }}
.xfce4-panel.panel.background button:active, .xfce4-panel.panel.background button:checked {{ background-color: alpha(#ffffff, .16); }}
.xfce4-panel.panel.background #clock-button label {{ padding: 0 7px; }}
.xfce4-panel.panel.background .tasklist > button {{ margin: 3px 2px; }}
.xfce4-panel.panel.background .tasklist > button label {{ color: #a9b2dc; }}
.xfce4-panel.panel.background .tasklist > button:checked, .xfce4-panel.panel.background .tasklist > button:active {{ background-color: alpha(#ffffff, .13); box-shadow: inset 0 -2px #2ab4ea; }}
.xfce4-panel.panel.background .tasklist > button:checked label {{ color: #ffffff; }}
#XfceNotifyWindow {{ border-radius: 14px; border: 1px solid {trait}; }}
#login_window {{ border-radius: 18px; border: 1px solid alpha(#ffffff, .14); background-color: alpha(#14163a, .82); box-shadow: none; }}
#login_window #content_frame, #login_window #buttonbox_frame {{ background-color: transparent; border: none; box-shadow: none; }}
#panel_window {{ background-color: transparent; background-image: none; border: none; box-shadow: none; color: #ffffff; text-shadow: 0 1px 3px alpha(#000000, .6); }}
#panel_window menubar, #panel_window menubar > menuitem {{ background-color: transparent; color: #ffffff; border: none; box-shadow: none; }}
"""
for v in ("gtk-3.0", "gtk-4.0"):
    g = f"{D}/{v}/gtk.gresource"
    if not os.path.exists(g): continue
    t = tempfile.mkdtemp(); noms = subprocess.run(["gresource", "list", g], capture_output=True, text=True, check=True).stdout.split(); pre = os.path.commonpath(noms); liste = ""
    for n in noms:
        rel = os.path.relpath(n, pre); p = f"{t}/{rel}"; os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "wb").write(subprocess.run(["gresource", "extract", g, n], capture_output=True, check=True).stdout)
        if p.endswith(".png"): teinte(p)
        if p.endswith(".css"): s = open(p).read(); open(p, "w").write(css(s) + (PLUS if v == "gtk-3.0" else ""))
        liste += f"<file>{rel}</file>"
    open(f"{t}/x.xml", "w").write(f'<gresources><gresource prefix="{pre}">{liste}</gresource></gresources>'); subprocess.run(["glib-compile-resources", f"--sourcedir={t}", f"--target={g}", f"{t}/x.xml"], check=True)
for d, _, fs in os.walk(D):
    for f in fs:
        if "gtk-2.0" in d and f.endswith(".png"): teinte(os.path.join(d, f))
        if "gtk-2.0" in d and (f.endswith(".rc") or f == "gtkrc"): p = os.path.join(d, f); s = open(p).read(); open(p, "w").write(css(s))
# --- le cadre des fenêtres : coins ronds, titre au centre, trois boutons discrets
X = f"{D}/xfwm4"; os.makedirs(X, exist_ok=True); [os.remove(f) for f in glob.glob(glob.escape(X) + "/*.png")]
H, R, E = 32, 11, 8; rgb = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5)); T, L = rgb(haut), rgb(trait)
def pose(im, nom):
    """xfwm4 perce tout ce qui n'est pas entièrement opaque : le bord est donc net"""
    im = im.resize((im.width // E, im.height // E), Image.BOX); im.putalpha(im.getchannel("A").point(lambda v: 255 if v > 120 else 0)); im.save(f"{X}/{nom}.png")
for etat in ("active", "inactive"):
    b = tuple(round(x * (1 if etat == "active" else .93 if SOMBRE else .985)) for x in T); lum = tuple(min(255, x + (34 if SOMBRE else 14)) for x in b)
    for i in range(1, 6): im = Image.new("RGBA", (8 * E, H * E), b + (255,)); ImageDraw.Draw(im).rectangle((0, 0, im.width, E - 1), fill=lum + (255,)); pose(im, f"title-{i}-{etat}")
    for cote in ("left", "right"):
        im = Image.new("RGBA", (R * E, H * E)); d = ImageDraw.Draw(im); x0 = 0 if cote == "left" else -R * E
        d.rounded_rectangle((x0, 0, x0 + 2 * R * E - 1, H * E + R * E), R * E, fill=lum + (255,)); d.rounded_rectangle((x0 + E, E, x0 + 2 * R * E - 1 - E, H * E + R * E), (R - 1) * E, fill=b + (255,))
        bord = 0 if cote == "left" else (R - 1) * E; d.rectangle((bord, R * E, bord + E - 1, H * E), fill=L + (255,)); pose(im, f"top-{cote}-{etat}")
        Image.new("RGBA", (1, 8), L + (255,)).save(f"{X}/{cote}-{etat}.png"); Image.new("RGBA", (1, 1), L + (255,)).save(f"{X}/bottom-{cote}-{etat}.png")
    Image.new("RGBA", (8, 1), L + (255,)).save(f"{X}/bottom-{etat}.png")
def bouton(nom, dessin):
    for etat in ("active", "inactive", "prelight", "pressed"):
        W = 22 if nom == "menu" else 30; b = tuple(round(x * (1 if etat != "inactive" else .93 if SOMBRE else .985)) for x in T); lum = tuple(min(255, x + (34 if SOMBRE else 14)) for x in b); im = Image.new("RGBA", (W * E, H * E), b + (255,)); d = ImageDraw.Draw(im); d.rectangle((0, 0, im.width, E - 1), fill=lum + (255,))
        c = (225, 230, 250) if SOMBRE else (52, 58, 96); cx, cy, r = W * E // 2, (H * E) // 2 + E // 2, 11 * E
        if etat in ("prelight", "pressed"): d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(((236, 82, 104) if etat == "prelight" else (200, 56, 80)) if nom == "close" else tuple(round(x + (y - x) * (.16 if etat == "prelight" else .26)) for x, y in zip(b, c))) + (255,)); c = (255, 255, 255) if nom == "close" else c
        if etat == "inactive": c = tuple(round(x + (y - x) * .5) for x, y in zip(b, c))
        dessin(d, cx, cy, c + (255,)); pose(im, f"{nom}-{etat}")
e = round(1.5 * E)
def trace(d, p, c):
    d.line(p, fill=c, width=e, joint="curve"); [d.ellipse((x - e / 2, y - e / 2, x + e / 2, y + e / 2), fill=c) for x, y in (p[0], p[-1])]
k = round(4.2 * E)
bouton("close", lambda d, x, y, c: (trace(d, [(x - k, y - k), (x + k, y + k)], c), trace(d, [(x - k, y + k), (x + k, y - k)], c)))
bouton("maximize", lambda d, x, y, c: d.rounded_rectangle((x - k, y - k, x + k, y + k), 2 * E, outline=c, width=e)); bouton("maximize-toggled", lambda d, x, y, c: (d.rounded_rectangle((x - k, y - k + 2 * E, x + k - 2 * E, y + k), 2 * E, outline=c, width=e), trace(d, [(x - k + 3 * E, y - k), (x + k, y - k), (x + k, y + k - 3 * E)], c)))
bouton("hide", lambda d, x, y, c: trace(d, [(x - k, y), (x + k, y)], c)); bouton("menu", lambda d, x, y, c: None); bouton("shade", lambda d, x, y, c: trace(d, [(x - k, y + k // 2), (x, y - k // 2), (x + k, y + k // 2)], c)); bouton("shade-toggled", lambda d, x, y, c: trace(d, [(x - k, y - k // 2), (x, y + k // 2), (x + k, y - k // 2)], c)); bouton("stick", lambda d, x, y, c: d.ellipse((x - k // 2, y - k // 2, x + k // 2, y + k // 2), fill=c)); bouton("stick-toggled", lambda d, x, y, c: d.ellipse((x - k // 2, y - k // 2, x + k // 2, y + k // 2), outline=c, width=e))
open(f"{X}/themerc", "w").write(f"button_offset=6\nbutton_spacing=0\nshow_app_icon=true\nfull_width_title=true\ntitle_shadow_active=false\ntitle_shadow_inactive=false\ntitle_horizontal_offset=4\nactive_text_color={'#e6eaff' if SOMBRE else '#2a2f55'}\ninactive_text_color={'#8d94bd' if SOMBRE else '#8b91b0'}\nshadow_delta_height=6\nshadow_delta_width=0\nshadow_delta_x=0\nshadow_delta_y=-4\nshadow_opacity=55\nframe_border_top=0\nmaximized_offset=0\n")
# --- le même cadre pour l'affichage Wayland (labwc)
W = f"{D}/labwc"; os.makedirs(W, exist_ok=True); [os.remove(f) for f in glob.glob(glob.escape(W) + "/*.svg")]; hx = lambda c: "#%02x%02x%02x" % tuple(c); ina = tuple(round(x * (.93 if SOMBRE else .985)) for x in T); tx, ti = ("#e6eaff", "#8d94bd") if SOMBRE else ("#2a2f55", "#8b91b0"); fond = "#141a3c" if SOMBRE else "#ffffff"
SV = {"close": '<path d="M8.8 8.8l8.4 8.4M8.8 17.2l8.4-8.4"/>', "max": '<rect x="8.8" y="8.8" width="8.4" height="8.4" rx="2"/>', "max_toggled": '<rect x="8.8" y="10.8" width="6.4" height="6.4" rx="2"/><path d="M11.8 8.8h5.4v5.4"/>', "iconify": '<path d="M8.8 13h8.4"/>', "menu": ""}
for n, g in SV.items():
    for e in ("active", "inactive"):
        for h in ("", "_hover"):
            c = "#ffffff" if h and n == "close" else tx if h or e == "active" else ti; f = ("#ec5268" if n == "close" else hx(tuple(round(x + (y - x) * .16) for x, y in zip(T, rgb(tx))))) if h else ""
            open(f"{W}/{n}{h}-{e}.svg", "w").write(f'<svg xmlns="http://www.w3.org/2000/svg" width="26" height="26" viewBox="0 0 26 26">{f"""<circle cx="13" cy="13" r="11" fill="{f}"/>""" if f else ""}<g fill="none" stroke="{c}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">{g}</g></svg>')
open(f"{W}/themerc", "w").write("\n".join(f"{k}: {v}" for k, v in {"border.width": 1, "window.titlebar.padding.width": 6, "window.titlebar.padding.height": 2, "window.active.border.color": hx(L), "window.inactive.border.color": hx(L), "window.active.title.bg.color": hx(T), "window.inactive.title.bg.color": hx(ina), "window.active.label.text.color": tx, "window.inactive.label.text.color": ti, "window.label.text.justify": "Center", "window.button.width": 26, "window.button.height": 26, "window.button.spacing": 2, "window.button.hover.bg.corner-radius": 13, "window.active.button.unpressed.image.color": tx, "window.inactive.button.unpressed.image.color": ti, "window.active.shadow.size": 48, "window.inactive.shadow.size": 28,
    "menu.border.color": hx(L), "menu.items.bg.color": fond, "menu.items.text.color": tx, "menu.items.active.bg.color": hx(ACCENT), "menu.items.active.text.color": "#ffffff", "menu.items.padding.x": 12, "menu.items.padding.y": 6, "menu.separator.color": hx(L), "menu.width.min": 180, "menu.width.max": 320, "osd.bg.color": fond, "osd.border.color": hx(L), "osd.border.width": 1, "osd.label.text.color": tx, "osd.window-switcher.style-thumbnail.item.width": 260, "osd.window-switcher.style-thumbnail.item.height": 190, "osd.window-switcher.style-thumbnail.padding": 12, "osd.window-switcher.style-thumbnail.item.padding": 8, "osd.window-switcher.style-thumbnail.item.active.border.color": hx(ACCENT), "osd.window-switcher.style-thumbnail.item.icon.size": 32, "osd.window-switcher.preview.border.color": hx(ACCENT), "snapping.overlay.region.bg.color": hx(ACCENT) + "40", "snapping.overlay.edge.bg.color": hx(ACCENT) + "40", "snapping.overlay.region.border.color": hx(ACCENT), "snapping.overlay.edge.border.color": hx(ACCENT)}.items()) + "\n")
