"""Les paysages du bazar, dessinés par calcul : huit lieux, quatre moments du jour.  paysages.py DOSSIER [LARGEUR HAUTEUR] [NOM…]"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
C = lambda h: (np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255) ** 2.2
W, H = 2560, 1440
def cadre(l, h): global W, H, X, Y; W, H = l, h; Y, X = np.mgrid[0:H, 0:W].astype(np.float32); X /= W; Y /= H
def degrade(t, E): p = [e[0] for e in E]; c = np.array([C(e[1]) for e in E]); return np.stack([np.interp(t, p, c[:, k]) for k in range(3)], -1).astype(np.float32)
def flou(a, r):
    r = max(.35, r * W / 2560); n = int(np.ceil(r * 3)); k = np.exp(-.5 * (np.arange(-n, n + 1) / r) ** 2); k /= k.sum(); a = np.clip(a, 0, 1).astype(np.float32)
    for axe in (0, 1): p = np.pad(a, [(n, n) if x == axe else (0, 0) for x in (0, 1)], "edge"); a = sum(q * (p[i:i + H] if axe == 0 else p[:, i:i + W]) for i, q in enumerate(k)).astype(np.float32)
    return a
def bruit1(g, n, base, oct=7, rug=.5):
    """une ligne de crête : des vagues de plus en plus fines"""
    y = np.zeros(n, np.float32); a = 1; t = np.linspace(0, 1, n)
    for k in range(oct): m = int(base * 2 ** k) + 2; p = g.random(m); x = t * (m - 1); i = np.minimum(x.astype(int), m - 2); f = x - i; f = f * f * (3 - 2 * f) if k < 3 else f; y += a * (p[i] * (1 - f) + p[i + 1] * f); a *= rug
    return (y - y.min()) / (y.max() - y.min())
def bruit2(g, bx, by, oct=5, rug=.55):
    s = np.zeros((H, W), np.float32); a = 1; T = 0
    for k in range(oct): p = (g.random((int(by * 2 ** k) + 2, int(bx * 2 ** k) + 2)) * 255).astype("uint8"); s += a * np.asarray(Image.fromarray(p).resize((W, H), Image.BICUBIC), np.float32) / 255; T += a; a *= rug
    return s / T
def pose(im, m, c): m = m[..., None]; return im * (1 - m) + c * m
def sous(l, doux=1.2): return np.clip((Y * H - (l * H)[None, :]) / doux + .5, 0, 1)
# ciel, brume (couleur des lointains), encre (couleur du premier plan), astre : place, hauteur, taille, couleur, force ; étoiles
CIELS = {
 "aube": dict(ciel=[(0, "1b1b4b"), (.35, "5a3a7e"), (.6, "c8607f"), (.8, "f7a072"), (1, "ffd9a0")], brume="f0a58a", encre="1d1636", astre=(.28, .60, .020, "fff0cf", 1.0), etoiles=.25),
 "jour": dict(ciel=[(0, "1c6cc9"), (.45, "4fa5e8"), (.8, "a6daf6"), (1, "e8f6ff")], brume="b9ddf2", encre="143447", astre=(.76, .16, .017, "ffffff", .7), etoiles=0),
 "soir": dict(ciel=[(0, "160f3f"), (.35, "51206f"), (.62, "c13c6b"), (.82, "f77b45"), (1, "ffcf6e")], brume="e2694f", encre="160b2b", astre=(.68, .63, .026, "ffe3a3", 1.15), etoiles=.15),
 "nuit": dict(ciel=[(0, "03051a"), (.45, "0a1236"), (.8, "18245c"), (1, "2c3f86")], brume="1f2f6b", encre="04061a", astre=(.74, .20, .014, "dfe9ff", .45), etoiles=1.0)}
def ciel(m, g, bas=.72, nuages=.5, bandes=2.6, teinte=None):
    g = np.random.default_rng(int(g.integers(1, 1 << 30)))          # le ciel a ses propres tirages : le relief reste le même à toute heure
    c = {**CIELS[m], **((teinte or {}).get(m) or {})}; im = degrade(np.clip(Y / bas, 0, 1), c["ciel"]); ax, ay, ta, tc, f = c["astre"]; tc = C(tc); r = np.hypot((X - ax) * W / H, Y - ay)
    if c["etoiles"]:
        E = np.zeros((H, W), np.float32); n = int(1500 * c["etoiles"] ** .5); x, y = g.integers(2, W - 2, n), (g.random(n) ** 1.25 * H * bas).astype(int); e = g.random(n) ** 4; E[y, x] = .3 + .7 * e; fin = flou(E, .9) * 7; gr = np.zeros((H, W), np.float32); s = e > .5; gr[y[s], x[s]] = 1; im += (np.clip(fin + flou(gr, 2.4) * 22, 0, 1.4) * c["etoiles"] * np.clip(1.15 - Y / bas, 0, 1))[..., None] * C("dfe8ff")
    if nuages:
        q = bruit2(g, 2, 2 * bandes * 2.4, 6); q = np.clip((q - (.62 - .16 * nuages)) / .30, 0, 1) ** 1.4 * np.clip(Y / .12, .25, 1) * np.clip((bas - Y) / .10, 0, 1); lum = np.exp(-r / .35) * f; k = degrade(np.clip(Y / bas + .12, 0, 1), c["ciel"]) * (1.05 if m == "nuit" else 1.25) + lum[..., None] * tc * .5; im = pose(im, q * (.35 if m == "nuit" else .75), k)
    im += (f * .50 * np.exp(-r / .085) + f * (.20 if m != "nuit" else .07) * np.exp(-r / .30))[..., None] * tc; d = np.clip((ta - r) / (.0014), 0, 1) * (1 if m != "jour" else .9); im = pose(im, d, tc * 1.5)
    return im, c
def plans(im, c, g, n, haut, bas, base=2.5, ampl=.22, rug=.52, lisse=False, teinte=None, neige=0, m="jour"):
    """des reliefs qui s'éloignent : les plus loin prennent la couleur de l'air"""
    br, en = C(c["brume"]), C(c["encre"]); L = []
    for k in range(n):
        t = k / max(1, n - 1); l = haut + (bas - haut) * t ** 1.15 - ampl * (1 - .45 * t) * (bruit1(g, W, base * (1 + .6 * k), 3 if lisse else 8, .35 if lisse else rug) - .35); u = br * (1 - t) ** 1.3 + (en if teinte is None else C(teinte[m]) * (1 - t * .75)) * (1 - (1 - t) ** 1.3); pr = np.clip((Y - l[None, :]) / .20, 0, 1); q = u[None, None, :] * (1 - .35 * pr[..., None]) + br * (.40 * (1 - t) * pr)[..., None]
        if neige and t < .7: v = np.clip((bruit2(np.random.default_rng(k + 5), 26, 20, 4) - .42) * 5, 0, 1) * np.clip(1 - (Y - l[None, :]) / (neige * (1 - .5 * t)), 0, 1); q = q + v[..., None] * (br * .4 + {"nuit": .10, "jour": .85}.get(m, .45)) * (1 - .4 * t)
        im = pose(im, sous(l), q); L.append(l)
    return im, L
def silhouettes(im, dessin, c, r=0):
    i = Image.new("L", (W * 2, H * 2), 0); dessin(ImageDraw.Draw(i), W * 2, H * 2); a = np.asarray(i.resize((W, H), Image.LANCZOS), np.float32) / 255; return pose(im, flou(a, r) if r else a, c)
def sapins(l, g, n, t0, t1, ecart=.02):
    def d(D, w, h):
        for x in np.sort(g.random(n)):
            y = l[min(W - 1, int(x * W))] + ecart * g.random(); t = t0 + (t1 - t0) * g.random() ** 1.6; e = t * (.20 + .06 * g.random()); D.rectangle([x * w - t * h * .012, y * h - t * h * .1, x * w + t * h * .012, y * h + .02 * h], fill=255)
            for k in range(9): q = k / 9; ya = y - t + t * q * .93; la = e * (q + .10) * (1 + .18 * (g.random() - .5)); D.polygon([(x * w, ya * h), ((x * w + la * h * .62), (ya + t * .17) * h), (x * w, (ya + t * .13) * h), ((x * w - la * h * .62), (ya + t * .17) * h)], fill=255)
    return d
def eau(im, l, c, g, m, force=.55):
    """le miroir de ce qui est au-dessus, brouillé par les vagues"""
    y0 = int(l * H); n = H - y0; p = np.linspace(0, 1, n); s = np.clip((y0 - (p * n * .95)).astype(int), 0, y0 - 1); r = im[s].copy(); b = bruit2(g, 5, 150, 4, .6)[y0:]; dec = ((b - .5) * (18 + 130 * p[:, None]) * W / 2560).astype(int); ix = np.clip(np.arange(W)[None, :] + dec, 0, W - 1); r = np.take_along_axis(r, ix[..., None].repeat(3, 2), 1); t = np.clip((b - .5) * 2.4, -.5, .7)[..., None]; fond = C(c["encre"]) * .5 + C(c["ciel"][0][1]) * .5; r = r * (force + .25 * t) + fond * (1 - force) * (.45 + .3 * (1 - p[:, None, None]))
    ax, _, _, tc, f = c["astre"]; e = np.exp(-((X[y0:] - ax) / (.012 + .055 * p[:, None])) ** 2) * np.clip((b - .53) * 9, 0, 1) * f; r += e[..., None] * C(tc) * .8; im[y0:] = r; h = np.exp(-np.abs(Y - l) / .004) * .25; return im + h[..., None] * C(c["brume"])
def fin(im, g, vig=.22):
    im = im * (1 - vig * np.clip(((X - .5) ** 2 + (Y - .5) ** 2) * 2.2, 0, 1))[..., None]; im = im / (1 + .20 * im.max(-1, keepdims=True)) * 1.12; im = np.clip(im, 0, 1) ** (1 / 2.2) * 255 + g.normal(0, 1.0, (H, W, 1)); return Image.fromarray(np.clip(im, 0, 255).astype("uint8"))
# --- les lieux
def cimes(m):
    g = np.random.default_rng(11); im, c = ciel(m, g, .70, .45); im, L = plans(im, c, g, 5, .56, .95, 2.2, .34, .54, neige=.20, m=m); return silhouettes(im, sapins(L[-1], g, 150, .05, .15), C(c["encre"]) * .7), g
def dunes(m):
    g = np.random.default_rng(23); im, c = ciel(m, g, .66, .12); S = {"aube": "c9775f", "jour": "e3b06a", "soir": "b3483a", "nuit": "1a2350"}; ax = c["astre"][0]
    for k in range(5):
        t = k / 4; l = .60 + .30 * t - .15 * (1 - .2 * t) * (bruit1(g, W, 1.6 + .5 * k, 2, .30) - .3); p = np.gradient(l) * W; o = np.clip(.62 + (p if ax > .5 else -p) * 1.3, .22, 1.15); cr = np.clip(1 - (Y - l[None, :]) / .16, 0, 1); s = C(S[m]) * (.95 - .30 * t) * o[None, :, None] * (.45 + .55 * cr[..., None]) + C(c["brume"]) * (.55 * (1 - t) ** 1.5); rides = np.sin((Y * 900 + 26 * bruit2(np.random.default_rng(k + 40), 4, 5, 3)) * (1 - .3 * t)) * .035 * np.clip((Y - l[None, :]) / .05, 0, 1) * t; im = pose(im, sous(l), s * (1 + rides[..., None]))
    return im, g
def lac(m):
    g = np.random.default_rng(37); im, c = ciel(m, g, .62, .5); im, L = plans(im, c, g, 4, .50, .635, 2.0, .26, .53, neige=.13, m=m); l = np.full(W, .652) - .012 * bruit1(g, W, 5, 5); im = silhouettes(im, sapins(l, g, 420, .025, .075, .004), C(c["encre"]) * .8); im = pose(im, sous(l), C(c["encre"]) * .8); return eau(im, .66, c, g, m), g
def foret(m):
    g = np.random.default_rng(41); im, c = ciel(m, g, .80, .25); br, en = C(c["brume"]), C(c["encre"])
    for k in range(6):
        t = k / 5; l = .50 + .50 * t ** 1.1 - .10 * (bruit1(g, W, 2 + k, 5) - .4); u = br * (1 - t) ** 1.25 + en * (1 - (1 - t) ** 1.25); im = silhouettes(im, sapins(l, g, int(420 / (1 + 1.6 * k)), .06 + .10 * t, .12 + .34 * t, .03), u); im = pose(im, sous(l + .01), u); br_ = np.clip(1 - np.abs(Y - l[None, :] - .03) / .10, 0, 1) * (bruit2(np.random.default_rng(k + 60), 3, 6, 4) * .9) * (1 - t) * .75; im = pose(im, br_, br * 1.05)
    return im, g
def ville(m):
    g = np.random.default_rng(53); im, c = ciel(m, g, .74, .35); br, en = C(c["brume"]), C(c["encre"]); allume = {"nuit": .42, "soir": .30, "aube": .12, "jour": 0}[m]
    for k in range(4):
        t = k / 3; u = br * (1 - t) ** 1.2 * .85 + en * (1 - (1 - t) ** 1.2); B = []; x = -.02
        while x < 1.02: l = (.016 + .030 * g.random()) * (1 + .7 * t); h = (.10 + .34 * g.random() ** 2.0) * (1 - .30 * t) * (1.25 - .9 * abs(x - .56)); B.append((x, l * .94, .76 + .07 * t - h, g.random())); x += l
        def d(D, w, h_):
            for x, l, y, q in B:
                D.rectangle([x * w, y * h_, (x + l) * w, h_], fill=255)
                if q > .80: D.rectangle([(x + l * .47) * w, (y - .06) * h_, (x + l * .53) * w, y * h_], fill=255); D.rectangle([(x + l * .3) * w, (y - .018) * h_, (x + l * .7) * w, y * h_], fill=255)
                elif q > .60: D.polygon([(x * w, y * h_), ((x + l) * w, y * h_), ((x + l) * w, (y - .03) * h_)], fill=255)
        im = silhouettes(im, d, u)
        if allume:
            ga = np.random.default_rng(k + 200); i = np.zeros((H, W), np.float32); pw, ph = max(1.4, W / 2560 * (2.2 + 2.2 * t)), max(1.6, H / 1440 * (3 + 3 * t))
            for x, l, y, q in B:
                nx = int(l * W / (pw * 2.3)); ny = int((.98 - y) * H / (ph * 2.3))
                for a in range(1, nx):
                    for b in range(1, ny):
                        if ga.random() < allume * (.35 + .8 * q): X0, Y0 = int(x * W + a * pw * 2.3), int(y * H + b * ph * 2.3); X0 > 0 and i[Y0:Y0 + int(ph), X0:X0 + max(1, int(pw))].fill(.35 + .65 * ga.random())
            im += (np.clip(i + flou(i, 5) * .8, 0, 1) * (.35 + .65 * t))[..., None] * C("ffd08a") * 1.1
    return eau(im, .865, c, g, m, .5), g
def ocean(m):
    g = np.random.default_rng(67); im, c = ciel(m, g, .60, .75, 3.4); l = np.full(W, .62, np.float32); f = np.exp(-((np.linspace(0, 1, W) - .20) / .10) ** 2) * .13 * (.7 + .5 * bruit1(g, W, 9, 6)); l2 = .60 - f; u = C(c["brume"]) * .35 + C(c["encre"]) * .65; im = pose(im, sous(np.where(f > .012, l2, .7)), u); im = eau(im, .60, c, g, m, .62)
    x, y = .235, .485
    def phare(D, w, h): D.polygon([((x - .0052) * w, .60 * h), ((x + .0052) * w, .60 * h), ((x + .0034) * w, y * h), ((x - .0034) * w, y * h)], fill=255); D.rectangle([(x - .0046) * w, (y - .004) * h, (x + .0046) * w, y * h], fill=255); D.rectangle([(x - .0024) * w, (y - .022) * h, (x + .0024) * w, y * h], fill=255); D.pieslice([(x - .0036) * w, (y - .032) * h, (x + .0036) * w, (y - .012) * h], 180, 360, fill=255)
    im = silhouettes(im, phare, C(c["encre"]) * .8)
    if m in ("nuit", "soir"):
        a = np.arctan2(Y - y + .012, (X - x) * W / H); r = np.hypot((X - x) * W / H, Y - y + .012); im += ((np.exp(-(a / .045) ** 2) + np.exp(-((np.abs(a) - np.pi) / .045) ** 2)) * np.exp(-r / .55) * (.42 if m == "nuit" else .2) + np.exp(-r / .010) * 1.3)[..., None] * C("fff1c4")
    return im, g
AURORE = {"nuit": dict(ciel=[(0, "02061a"), (.5, "06203a"), (.85, "0d4152"), (1, "1b6a6a")], brume="12505a", encre="020a14", astre=(.85, .13, .009, "e6f2ff", .25)), "aube": dict(ciel=[(0, "0c1c3e"), (.5, "2c4a78"), (.8, "8d86a8"), (1, "f1c3a7")], brume="a99fb8", etoiles=.6, encre="0c1830"), "soir": dict(ciel=[(0, "0a1034"), (.5, "2b2a66"), (.8, "7c4d83"), (1, "e39a7d")], brume="7a5a8c", etoiles=.7, encre="0a0f26")}
def aurore(m):
    g = np.random.default_rng(79); im, c = ciel(m, g, .70, .10, teinte=AURORE); f = {"nuit": 1.0, "soir": .55, "aube": .40, "jour": 0}[m]
    for k in range(3 if f else 0):
        l = .50 - .08 * k + .20 * (bruit1(g, W, 1.3 + .5 * k, 3, .45) - .5); h = .20 + .20 * bruit1(g, W, 5, 5); v = (.35 + .65 * bruit1(g, W, 60, 4, .7)) * np.clip(np.sin(np.linspace(.2, 2.9, W) + k * .5), .1, 1); q = (l[None, :] - Y) / h[None, :]; a = np.where(q > 0, np.exp(-q * 2.6) * np.clip(q * 14, 0, 1), 0) * v[None, :]; a = flou(a, 3); t = np.clip(q, 0, 1)[..., None]; im += (a * f * .85)[..., None] * (C("49ffb0") * (1 - t) + C("9a5bff") * t)
    im, L = plans(im, c, g, 4, .60, .78, 2.4, .20, .53, neige=.12, m=m); im = eau(im, .80, c, g, m, .75); return im, g
def orbite(m):
    """une géante à anneaux, vue d'une lune"""
    g = np.random.default_rng(97); T = {"aube": dict(ciel=[(0, "0b0a24"), (.5, "3a1f55"), (1, "e08a78")], etoiles=.8), "jour": dict(ciel=[(0, "0b2348"), (.5, "2f6f95"), (1, "c9e4dc")], etoiles=.35, brume="8fbfc4", encre="12303c", astre=(.90, .12, .008, "ffffff", .6)), "soir": dict(ciel=[(0, "12082a"), (.5, "5c1f4f"), (1, "ff9a5a")], etoiles=.7), "nuit": dict(ciel=[(0, "02030f"), (.6, "0a0f2c"), (1, "27235e")], astre=(.92, .10, .006, "dfe9ff", .3))}
    im, c = ciel(m, g, .80, 0, teinte=T); px, py, R = .36, .34, .235; dx, dy = (X - px) * W / H, Y - py; r = np.hypot(dx, dy); i = -.36; u, v = dx * np.cos(i) - dy * np.sin(i), dx * np.sin(i) + dy * np.cos(i); P = {"aube": ("f3b79a", "b0607a"), "jour": ("f2e3c6", "c79a72"), "soir": ("ffc48a", "a3405e"), "nuit": ("8f9be0", "3b3f8f")}[m]; b = .5 + .5 * np.sin(v / R * 13 + 1.6 * np.sin(v / R * 5) + (bruit2(g, 5, 5, 4) - .5) * 3.2); z = np.sqrt(np.clip(1 - (r / R) ** 2, 0, 1)); lx, ly = .75, -.45; e = np.clip((dx / R * lx + dy / R * ly + z * .55) * 1.15, .03, 1.1)
    def anneaux(im, devant):
        q = np.hypot(u, v / .22) / R; a = np.clip((q - 1.30) / .02, 0, 1) * np.clip((2.25 - q) / .03, 0, 1) * (.35 + .5 * (.5 + .5 * np.sin(q * 46)) * (.6 + .4 * np.sin(q * 171))) * (1 - .8 * np.exp(-((q - 1.86) / .035) ** 2)); a = a * ((v > 0) if devant else (v <= 0)); ombre = np.where((r < R * 1.02) & (not devant), 0, 1); return pose(im, a * .85 * ombre, C(P[0]) * .95)
    im = anneaux(im, False); im = pose(im, np.clip((R - r) * H / 1.4 + .5, 0, 1), (C(P[0]) * b[..., None] + C(P[1]) * (1 - b[..., None])) * e[..., None]); im = anneaux(im, True); im += (np.exp(-np.abs(r - R) / .012) * .16)[..., None] * C(P[0]); im, L = plans(im, c, g, 4, .74, .95, 3.2, .17, .56, m=m); return im, g
LIEUX = {"cimes": cimes, "dunes": dunes, "lac": lac, "foret": foret, "ville": ville, "ocean": ocean, "aurore": aurore, "orbite": orbite}
def image(lieu, m, l=2560, h=1440): cadre(l, h); im, g = LIEUX[lieu](m); return fin(im, g)
if __name__ == "__main__":
    a = sys.argv[1:]; d = a.pop(0); t = (int(a.pop(0)), int(a.pop(0))) if a and a[0].isdigit() else (2560, 1440); os.makedirs(d, exist_ok=True)
    for n in a or LIEUX:
        for m in CIELS: image(n, m, *t).save(f"{d}/{n}-{m}.jpg", quality=86, optimize=True, progressive=True)
