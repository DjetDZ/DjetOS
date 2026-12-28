# recolore un thème Arc aux couleurs de DjetOS : theme.py DOSSIER
import colorsys, os, re, subprocess, sys, tempfile
from PIL import Image
import numpy as np
D = sys.argv[1]
def teinte(p):
    im = Image.open(p).convert("RGBA"); a = np.asarray(im).copy(); h = np.asarray(im.convert("RGB").convert("HSV")).copy()
    m = (h[..., 1] > 70) & (h[..., 0] > 143) & (h[..., 0] < 160)      # le bleu d'Arc
    if not m.any(): return
    h[..., 0][m] = 135; h[..., 1][m] = np.minimum(255, h[..., 1][m] * 1.32); h[..., 2][m] = (h[..., 2][m] * .86).astype("uint8")
    rgb = np.asarray(Image.fromarray(h, "HSV").convert("RGB")); a[..., :3][m] = rgb[m]; Image.fromarray(a).save(p)
def css(t):
    def f(m):
        r, g, b = (int(m[1][i:i+2], 16) / 255 for i in (0, 2, 4)); h, l, s = colorsys.rgb_to_hls(r, g, b)
        if .575 < h < .61 and s > .5: h, l, s = .523, l * .74, .76
        return "#%02x%02x%02x" % tuple(round(c * 255) for c in colorsys.hls_to_rgb(h, l, s))
    t = re.sub(r"#([0-9a-fA-F]{6})\b", f, t); return re.sub(r"rgba\(82, ?148, ?226", "rgba(26, 163, 189", t)
for v in ("gtk-3.0", "gtk-4.0"):
    g = f"{D}/{v}/gtk.gresource"
    if not os.path.exists(g): continue
    t = tempfile.mkdtemp(); noms = subprocess.run(["gresource", "list", g], capture_output=True, text=True, check=True).stdout.split()
    pre = os.path.commonpath(noms); liste = ""
    for n in noms:
        rel = os.path.relpath(n, pre); p = f"{t}/{rel}"; os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").write(subprocess.run(["gresource", "extract", g, n], capture_output=True, check=True).stdout)
        if p.endswith(".png"): teinte(p)
        if p.endswith(".css"): s = open(p).read(); open(p, "w").write(css(s))
        liste += f"<file>{rel}</file>"
    open(f"{t}/x.xml", "w").write(f'<gresources><gresource prefix="{pre}">{liste}</gresource></gresources>')
    subprocess.run(["glib-compile-resources", f"--sourcedir={t}", f"--target={g}", f"{t}/x.xml"], check=True)
for d, _, fs in os.walk(D):
    for f in fs:
        if f.endswith(".png") and ("xfwm4" in d or "gtk-2.0" in d): teinte(os.path.join(d, f))
