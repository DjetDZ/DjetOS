# Les paysages de DjetOS : la courbe d'une planète à quatre moments du jour.  horizon.py DOSSIER [LARGEUR HAUTEUR]
import sys
import numpy as np
from PIL import Image, ImageFilter
out = sys.argv[1]; W, H = (int(x) for x in sys.argv[2:4]) if len(sys.argv) > 3 else (3840, 2160)
C = lambda h: np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], float) / 255
def melange(t, etapes):
    """un dégradé entre plusieurs couleurs, calculé en lumière pour rester vif au milieu"""
    p = [e[0] for e in etapes]; c = np.array([C(e[1]) ** 2.2 for e in etapes]); return np.stack([np.interp(t, p, c[:, k]) for k in range(3)], -1)
# ciel : du haut vers l'horizon ; lueur : couleur au bord ; soleil : place (en largeur), hauteur sur l'horizon, force ; sol : planète, du bord vers le bas
M = {
 "nuit": dict(ciel=[(0, "050817"), (.45, "0a1030"), (.8, "141a4d"), (1, "2a2f7a")], lueur="4f7bff", halo="3f6dff", soleil=(.70, -.02, .15), feu="7fd8ff", etoiles=1.0, sol=[(0, "141d52"), (.25, "0b1034"), (1, "04061a")]),
 "aube": dict(ciel=[(0, "0b1036"), (.4, "2a1d5c"), (.72, "7a2f74"), (.9, "e0676a"), (1, "ffb27a")], lueur="ffb27a", halo="ff8fa3", soleil=(.30, .012, 1.0), feu="ffe9c9", etoiles=.45, sol=[(0, "4a2560"), (.2, "20164a"), (1, "090a26")]),
 "jour": dict(ciel=[(0, "1f6fd1"), (.45, "4aa0ea"), (.8, "9ad3f7"), (1, "e2f5ff")], lueur="ffffff", halo="bfeaff", soleil=(.66, .34, .75), feu="ffffff", etoiles=0, sol=[(0, "5fb4e6"), (.2, "2d7fc4"), (1, "14467f")]),
 "soir": dict(ciel=[(0, "120c38"), (.38, "3b1a66"), (.7, "a12f6d"), (.88, "f26a4b"), (1, "ffc266")], lueur="ffb347", halo="ff6f91", soleil=(.70, .004, 1.1), feu="fff0c2", etoiles=.25, sol=[(0, "5a1f55"), (.2, "2a1246"), (1, "0c0822")]),
}
y, x = np.mgrid[0:H, 0:W].astype(np.float32); x /= W; y /= W; h = H / W
R = 1.55; cy = h * .70 + R      # le sommet de la planète est à 70 % de la hauteur
d = np.sqrt((x - .5) ** 2 + (y - cy) ** 2) - R      # distance au bord : positive dans le ciel
for nom, m in M.items():
    g = np.random.default_rng(15); t = np.clip(1 - d / (h * .72), 0, 1); im = melange(t, m["ciel"]); lu, ha, fe = (C(m[k]) ** 2.2 for k in ("lueur", "halo", "feu")); sx, sy, f = m["soleil"]
    if m["etoiles"]:
        E = np.zeros((H, W), np.float32); n = int(1500 * m["etoiles"]); ex, ey = g.integers(4, W - 4, n), (g.random(n) ** 1.35 * H * .72).astype(int); ef = g.random(n) ** 5
        E[ey, ex] = .35 + .65 * ef; k = W / 3840; fin = np.asarray(Image.fromarray((E * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(1.1 * k)), np.float32) / 255 * 6
        gros = np.zeros((H, W), np.float32); s = ef > .55; gros[ey[s], ex[s]] = 1; gros = np.asarray(Image.fromarray((gros * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(2.6 * k)), np.float32) / 255 * 26
        im += ((fin + gros) * m["etoiles"] * np.clip((d - .02) / .16, 0, 1))[..., None] * np.array([.86, .92, 1.0])
    ang = np.arctan2(x - .5, cy - y); a0 = np.arcsin((sx - .5) / R); px, py = .5 + (R + sy) * np.sin(a0), cy - (R + sy) * np.cos(a0); r = np.sqrt((x - px) ** 2 + (y - py) ** 2); le_long = np.exp(-((ang - a0) / .16) ** 2)
    im += (f * .55 * np.exp(-r / .11))[..., None] * fe + (f * .35 * np.exp(-r / .30))[..., None] * ha      # le halo du soleil
    im += (np.exp(-np.clip(d, 0, None) / .010) * (.18 + .9 * f * le_long))[..., None] * lu      # l'atmosphère
    disque = np.clip((.0125 - r) / .0012, 0, 1) if f > .5 else 0; im += (disque * 3.0 * np.ones_like(d))[..., None] * fe
    p = np.clip(-d / (h * .34), 0, 1); sol = melange(p, m["sol"]); sol += (np.exp(d.clip(None, 0) / .012) * (.10 + .75 * f * le_long))[..., None] * lu + (np.exp(d.clip(None, 0) / .07) * .30 * f * np.exp(-((ang - a0) / .26) ** 2))[..., None] * ha
    b = np.clip(-d * W / 1.6 + .5, 0, 1)[..., None]; im = im * (1 - b) + sol * b
    im = im / (1 + .22 * im.max(-1, keepdims=True)) * 1.10; im = np.clip(im, 0, 1) ** (1 / 2.2) * 255 + g.normal(0, 1.1, (H, W, 1))      # un grain léger, contre les bandes
    Image.fromarray(np.clip(im, 0, 255).astype("uint8")).save(f"{out}/horizon-{nom}.jpg", quality=88, subsampling=0, optimize=True)
