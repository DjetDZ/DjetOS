# L'identité dessinée de DjetOS : logo, vignettes des bureaux, écrans de démarrage.  identite.py DOSSIER   (après horizon.py, même dossier)
import math, sys
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
out = sys.argv[1]; F = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"; FN = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
C = lambda h: tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
def degrade(n, a, b):
    y, x = np.mgrid[0:n, 0:n] / n; t = np.clip((x + y) / 2, 0, 1)[..., None]; return Image.fromarray((np.array(C(a)) * (1 - t) + np.array(C(b)) * t).astype("uint8"), "RGB")
def masque(n, dessin): m = Image.new("L", (n, n)); dessin(ImageDraw.Draw(m)); return m
def anneau(s, point=True):
    """un D dans son orbite, et le satellite qui tourne autour"""
    n = s * 4; im = Image.new("RGBA", (n, n)); im.paste(degrade(n, "3fe0ff", "3b6cf0"), (0, 0), masque(n, lambda d: d.ellipse((0, 0, n - 1, n - 1), fill=255)))
    im.paste(degrade(n, "1b2358", "0a0e2a"), (0, 0), masque(n, lambda d: d.ellipse((n * .065, n * .065, n * .935, n * .935), fill=255))); d = ImageDraw.Draw(im)
    d.text((n * .505, n / 2), "D", font=ImageFont.truetype(F, int(n * .58)), fill="white", anchor="mm")
    if point: d.ellipse((n * .725, n * .085, n * .915, n * .275), fill=C("0a0e2a") + (255,)); d.ellipse((n * .74, n * .10, n * .90, n * .26), fill=C("f472b6") + (255,))
    return im.resize((s, s), Image.LANCZOS)
anneau(256).save(out + "/logo.png"); anneau(256, False).save(out + "/anneau.png")
a = Image.new("RGBA", (168, 168)); ImageDraw.Draw(a).ellipse((2, 2, 165, 165), fill=C("f472b6") + (255,)); a.resize((42, 42), Image.LANCZOS).save(out + "/satellite.png")
nuit = Image.open(out + "/horizon-nuit.jpg").convert("RGB")
# vignettes des trois bureaux, en double finesse
for nom, barres in (("classique", [(0, 268, 450, 300)]), ("dock", [(0, 0, 450, 18), (110, 252, 340, 290)]), ("minimal", [(0, 0, 450, 16)])):
    v = nuit.resize((533, 300), Image.LANCZOS).crop((41, 0, 491, 300)); d = ImageDraw.Draw(v)
    for b in barres: d.rounded_rectangle(b, 9 if b[0] else 0, fill=(26, 28, 56))
    if nom != "minimal":
        x0, y = (22, 284) if nom == "classique" else (134, 271)
        for k in range(4): d.rounded_rectangle((x0 + k * 52 - 11, y - 11, x0 + k * 52 + 11, y + 11), 6, fill=[C("22b8e6"), C("f472b6"), C("fbbf24"), C("4ade80")][k])
    v.save(out + f"/bureau-{nom}.png")
# l'écran de démarrage : le bord de la planète, sur un ciel uni (le même calcul que horizon.py, sans grain ni étoiles)
W, H = 1600, 320; y, x = np.mgrid[0:H, 0:W].astype(float); x /= W; y /= W; R = 1.55; cy = .07 + R; d = np.sqrt((x - .5) ** 2 + (y - cy) ** 2) - R
lu = np.exp(-np.clip(d, 0, None) / .006) * .75 + np.exp(-np.clip(d, 0, None) / .035) * .28; dedans = np.clip(-d * W + .5, 0, 1); sol = np.exp(np.clip(d, None, 0) / .010) * .35
k = lu * (1 - dedans) + sol * dedans; base = np.array(C("4f7bff")); q = np.zeros((H, W, 4), "uint8"); terre = np.array(C("070a22")); pr = np.where(dedans > 0, 1.0, np.clip(lu, 0, 1)); f = (1 - dedans)[..., None]
rgb = f * np.minimum(255, base + 90 * np.clip(lu - .45, 0, 1)[..., None]) + (1 - f) * (terre * (1 - sol[..., None]) + base * sol[..., None]); q[..., :3] = np.clip(rgb, 0, 255); bas = np.clip((H / W - y) / .03, 0, 1); q[..., 3] = 255 * np.clip(np.where(dedans > 0, np.maximum(dedans, lu), pr), 0, 1)
q[..., 3] = np.clip(q[..., 3] + np.random.default_rng(5).uniform(-1.4, 1.4, (H, W)) * (q[..., 3] > 3) * (q[..., 3] < 252), 0, 255); Image.fromarray(q).save(out + "/planete.png", optimize=True)
f1 = ImageFont.truetype(F, 26); q = Image.new("RGBA", (620, 50)); ImageDraw.Draw(q).text((310, 25), "Phrase secrète du disque", font=f1, fill=(230, 235, 255), anchor="mm"); q.save(out + "/phrase.png")
# écran du passage au système suivant : toutes les langues en deux colonnes, car aucune police n'est disponible à ce moment-là
TEXTES = ("Mise à niveau en cours. N'éteins pas le PC.","Upgrade in progress. Do not turn off the PC.","Actualización en curso. No apagues el PC.","الترقية جارية. لا تطفئ الحاسوب.","Upgrade läuft. Schalte den PC nicht aus.","Aggiornamento in corso. Non spegnere il PC.","Atualização em curso. Não desligues o PC.","Upgrade bezig. Zet de pc niet uit.","Trwa aktualizacja. Nie wyłączaj komputera.","Yükseltme sürüyor. Bilgisayarı kapatma.")
q = Image.new("RGBA", (1000, 206)); d = ImageDraw.Draw(q); f2 = ImageFont.truetype(FN, 19)
for i, t in enumerate(TEXTES): d.text((250 + 500 * (i % 2), 22 + i // 2 * 40), t, font=f2, fill=(230, 235, 255) if i == 0 else (150, 162, 205), anchor="mm")
q.save(out + "/passage.png"); Image.new("RGBA", (4, 8), C("2ab4ea")).save(out + "/plein.png"); Image.new("RGBA", (4, 8), (45, 50, 90)).save(out + "/vide.png")
q = Image.new("RGBA", (1680, 216)); ImageDraw.Draw(q).rounded_rectangle((6, 6, 1673, 209), 64, fill=(16, 20, 52, 235), outline=C("2ab4ea"), width=7); q.resize((420, 54), Image.LANCZOS).save(out + "/champ.png")
q = Image.new("RGBA", (64, 64)); ImageDraw.Draw(q).ellipse((6, 6, 58, 58), fill="white"); q.resize((16, 16), Image.LANCZOS).save(out + "/point.png")
# le menu de démarrage : GRUB lit le JPEG simple (pas le progressif)
g = nuit.resize((1920, 1080), Image.LANCZOS); l = anneau(150); g.paste(l, (885, 150), l); ImageDraw.Draw(g).text((960, 350), "DjetOS", font=ImageFont.truetype(F, 52), fill="white", anchor="mm"); g.save(out + "/grub-fond.jpg", quality=86, subsampling=0)
n = 12; q = Image.new("RGBA", (n * 3 * 4, n * 3 * 4)); ImageDraw.Draw(q).rounded_rectangle((0, 0, n * 12 - 1, n * 12 - 1), 9 * 4, fill=C("2f6fe4") + (225,)); q = q.resize((n * 3, n * 3), Image.LANCZOS)
for j, a in enumerate(("nw n ne", "w c e", "sw s se")):
    for i, b in enumerate(a.split()): q.crop((i * n, j * n, i * n + n, j * n + n)).save(out + f"/grub-choix_{b}.png")
