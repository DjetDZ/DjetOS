"""Le pinceau, le moteur : retoucher une photo sans jamais toucher à l'original. Les réglages sont des nombres, appliqués à chaque affichage ; la photo de départ reste intacte.
Enlever un fond et effacer un objet demandent un petit réseau de neurones, téléchargé une fois ; il tourne sur le PC, dans un processus à part (djet_pinceau_reseau.py)."""
import io, json, math, os, subprocess, sys, time
import numpy as np
from PIL import Image, ImageChops, ImageCms, ImageDraw, ImageFilter, ImageOps
Image.MAX_IMAGE_PIXELS = 250_000_000; LIT = ("jpg", "jpeg", "png", "webp", "tif", "tiff", "bmp", "gif", "heic", "heif", "avif", "jxl"); VERS = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "webp": "WEBP"}
CURSEURS = ("lumiere", "contraste", "ombres", "blancs", "chaleur", "teinte", "couleurs", "nettete", "bords")       # tous de -100 à 100, 0 : rien
NEUTRE = {k: 0 for k in CURSEURS} | {"filtre": "", "force": 100, "quart": 0, "miroir": False, "penche": 0.0, "cadre": None, "fond": None}
class Souci(Exception): pass
def borne(x, a, b): return max(a, min(b, x))
# --- ouvrir
def ouvre(f):
    """la photo, à l'endroit, dans les couleurs de l'écran ; rend (image RGB ou RGBA, ce qu'il faut garder : EXIF)"""
    try: i = Image.open(f); i.load(); exif = i.getexif()
    except Image.DecompressionBombError: raise Souci("illisible")
    except Exception:
        try: import gi; gi.require_version("GdkPixbuf", "2.0"); from gi.repository import GdkPixbuf, GLib; p = GdkPixbuf.Pixbuf.new_from_file(f); p = p.apply_embedded_orientation() or p
        except Exception: raise Souci("illisible")
        return Image.frombytes("RGBA" if p.get_has_alpha() else "RGB", (p.get_width(), p.get_height()), p.get_pixels(), "raw", "RGBA" if p.get_has_alpha() else "RGB", p.get_rowstride()), None
    icc = i.info.get("icc_profile"); alpha = i.mode in ("RGBA", "LA", "PA") or "transparency" in i.info; i = ImageOps.exif_transpose(i)
    if i.mode.startswith(("I", "F")): a = np.asarray(i, np.float32); i = Image.fromarray((255 * (a - a.min()) / max(1e-6, a.max() - a.min())).astype(np.uint8))
    if icc and i.mode in ("RGB", "RGBA", "CMYK"):
        try: a = i.getchannel("A") if i.mode == "RGBA" else None; j = ImageCms.profileToProfile(i.convert("RGB") if i.mode == "RGBA" else i, ImageCms.ImageCmsProfile(io.BytesIO(icc)), ImageCms.createProfile("sRGB"), outputMode="RGB"); a and j.putalpha(a); i = j
        except (ImageCms.PyCMSError, OSError, ValueError): pass
    return i.convert("RGBA" if alpha else "RGB"), exif
def reduit(i, n): return i if max(i.size) <= n else i.resize((max(1, round(i.width * n / max(i.size))), max(1, round(i.height * n / max(i.size)))), Image.LANCZOS, reducing_gap=3)
# --- la lumière et les couleurs : des courbes, une par couleur
FILTRES = {"": {}, "vif": dict(couleurs=35, contraste=18, nettete=20), "doux": dict(contraste=-22, ombres=25, couleurs=-12, chaleur=8), "cinema": dict(contraste=15, couleurs=-8, _bas=(6, 26, 44), _haut=(255, 236, 205)), "ancien": dict(contraste=-14, couleurs=-28, chaleur=18, bords=35, _bas=(48, 34, 30), _haut=(250, 238, 208)), "froid": dict(chaleur=-28, contraste=10, couleurs=-10), "chaud": dict(chaleur=30, couleurs=10, lumiere=4), "noirblanc": dict(couleurs=-100, contraste=16), "sepia": dict(couleurs=-100, contraste=6, _bas=(38, 22, 10), _haut=(255, 240, 214)), "nuit": dict(lumiere=-22, contraste=22, chaleur=-32, couleurs=-15, bords=30)}
def _courbe(v, bas, haut):
    """de 0 à 1 vers 0 à 1, une valeur par niveau de gris, puis les teintes des ombres et des clairs"""
    x = np.linspace(0, 1, 256); lin = np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4) * 2 ** (v["lumiere"] / 45)
    s = .8; lin = np.where(lin > s, s + (1 - s) * (1 - np.exp(-(lin - s) / (1 - s))), lin) if v["lumiere"] > 0 else lin          # les clairs s'arrondissent au lieu de brûler
    y = np.where(lin <= .0031308, lin * 12.92, 1.055 * np.maximum(lin, 1e-9) ** (1 / 2.4) - .055); y /= y[-1] if v["lumiere"] > 0 else 1
    y = y + v["ombres"] / 100 * .55 * y * (1 - np.clip(y, 0, 1)) ** 3 * 2.2; y = y + v["blancs"] / 100 * .5 * (1 - y) * np.clip(y, 0, 1) ** 3 * 2.2 * (1 if v["blancs"] > 0 else 1.6); c = v["contraste"] / 100
    if c > 0: y = y + c * .9 * (y * y * (3 - 2 * y) - y) * 1.1
    elif c < 0: y = .5 + (y - .5) * (1 + c * .6)
    y = np.clip(y, 0, 1); k, t = v["chaleur"] / 100, v["teinte"] / 100; L = []
    for i, g in enumerate((1 + .22 * k + .06 * t, 1 + .02 * k - .12 * t, 1 - .26 * k + .06 * t)):
        z = 1 - (1 - y) ** g if g > 1 else y ** (1 / max(.2, g)); z = np.clip(y * .5 + z * .5 if g > 1 else z, 0, 1)
        if bas is not None: z = bas[i] / 255 + z * (haut[i] - bas[i]) / 255
        L += [int(q) for q in np.clip(np.round(z * 255), 0, 255)]
    return L
def valeurs(r):
    """les curseurs, le filtre ajouté à sa force"""
    f = FILTRES.get(r["filtre"], {}); k = r["force"] / 100; v = {c: borne(r[c] + f.get(c, 0) * k, -100, 100) for c in CURSEURS}
    b, h = (tuple(q * k for q in f["_bas"]), tuple(255 - (255 - q) * k for q in f["_haut"])) if "_bas" in f else (None, None); return v, b, h
def couleurs(i, r, echelle=1.0):
    """echelle : taille de l'aperçu par rapport à la vraie photo, pour que la netteté se voie pareil"""
    v, b, h = valeurs(r); a = i.getchannel("A") if i.mode == "RGBA" else None; j = i.convert("RGB")
    if v["couleurs"]:
        s = 1 + v["couleurs"] / 100 * (1 if v["couleurs"] < 0 else 1.2); R, G, B = .2126 * (1 - s), .7152 * (1 - s), .0722 * (1 - s); j = j.convert("RGB", (R + s, G, B, 0, R, G + s, B, 0, R, G, B + s, 0))
    if b is not None or any(v[k] for k in ("lumiere", "contraste", "ombres", "blancs", "chaleur", "teinte")): j = j.point(_courbe(v, b, h))
    n = v["nettete"]
    if n > 0: j = j.filter(ImageFilter.UnsharpMask(max(.4, 2.2 * echelle), int(n * 1.6), 2))
    elif n < 0: j = j.filter(ImageFilter.GaussianBlur(-n / 100 * max(i.size) / 160))
    if v["bords"]: w, hh = j.size; q = Image.radial_gradient("L").resize((w, hh), Image.BILINEAR).point([int(borne((x / 255 - .35) / .65, 0, 1) ** 1.6 * abs(v["bords"]) * 2) for x in range(256)]); j.paste((0, 0, 0) if v["bords"] > 0 else (255, 255, 255), mask=q)
    a and j.putalpha(a); return j
def ameliore(i):
    """des réglages proposés d'après la photo : on garde la main dessus"""
    p = reduit(i.convert("RGB"), 400); a = np.asarray(p, np.float32) / 255; l = a @ np.array([.2126, .7152, .0722], np.float32); b, m, h = (float(np.percentile(l, q)) for q in (1, 50, 99)); r = {}
    r["ombres"] = int(borne((.10 - float(np.percentile(l, 15))) * 260, 0, 40)) if m > .22 else 0; r["blancs"] = -int(borne((float((l > .97).mean()) - .01) * 300, 0, 35)); n = np.clip(l * 255, 0, 255).astype(np.uint8); but = m + (.44 - m) * (.55 if m > .3 else .3 if h > .6 else .75)          # une scène de nuit avec ses lumières reste une scène de nuit

    def essai(L, c): return np.asarray(_courbe({**dict.fromkeys(CURSEURS, 0), **r, "lumiere": L, "contraste": c}, None, None)[:256], np.float32)[n] / 255
    L = c = 0          # la lumière qui amène le milieu de la photo au bon endroit, puis le contraste qui manque encore ; deux tours suffisent
    for _ in range(2): L = min(range(-30, 91, 3), key=lambda k: abs(float(np.median(essai(k, c))) - but) + abs(k) / 4000); e = essai(L, 0); c = int(borne((.90 - float(np.percentile(e, 99) - np.percentile(e, 1))) * 70, -8, 30))
    r["lumiere"], r["contraste"] = L, c
    g = l[..., None] * 0 + a; s = a.max(-1) - a.min(-1); gris = s < .18; r["couleurs"] = int(borne((.30 - float(s.mean())) * 90, 0, 22))
    if gris.mean() > .08: q = a[gris].mean(0); r["chaleur"] = int(borne(-(float(q[0] - q[2])) * 160, -25, 25)); r["teinte"] = int(borne((float(q[1]) - float(q[0] + q[2]) / 2) * 200, -15, 15))
    r["nettete"] = 14; return r
# --- la forme : tourner, redresser, recadrer
def tourne(i, r):
    if r["quart"] % 4: i = i.transpose({1: Image.ROTATE_270, 2: Image.ROTATE_180, 3: Image.ROTATE_90}[r["quart"] % 4])
    if r["miroir"]: i = i.transpose(Image.FLIP_LEFT_RIGHT)
    a = r["penche"]
    if abs(a) > .04:          # on redresse, puis on garde le plus grand rectangle sans coin vide
        w, h = i.size; t = math.radians(abs(a)); c, s = math.cos(t), math.sin(t); long, court = max(w, h), min(w, h)
        if court <= 2 * s * c * long: x = .5 * court; W, H = (x / s, x / c) if w >= h else (x / c, x / s)
        else: k = c * c - s * s; W, H = (w * c - h * s) / k, (h * c - w * s) / k
        i = i.rotate(-a, Image.BICUBIC, expand=False); W, H = max(1, int(W)), max(1, int(H)); x, y = (w - W) // 2, (h - H) // 2; i = i.crop((x, y, x + W, y + H))
    return i
def recadre(i, r):
    c = r["cadre"]
    if not c: return i
    w, h = i.size; x, y = int(c[0] * w), int(c[1] * h); return i.crop((x, y, max(x + 1, round(c[2] * w)), max(y + 1, round(c[3] * h))))
def cadre_pour(w, h, rapport):
    """le plus grand cadre centré de ces proportions"""
    if w / h > rapport: k = h * rapport / w; return [(1 - k) / 2, 0, (1 + k) / 2, 1]
    k = w / rapport / h; return [0, (1 - k) / 2, 1, (1 + k) / 2]
# --- le fond : le masque dit ce qu'on garde, de 0 à 255
def decolle(i, m):
    """les cheveux et les bords ont pris la couleur de l'ancien fond : on la remplace par celle du sujet, prise juste à côté"""
    a = np.asarray(m, np.float32) / 255
    if a.min() > .98: return i.convert("RGB")
    n = max(2, max(i.size) // 220); c = np.asarray(i.convert("RGB"), np.float32); plein = (a > .92).astype(np.float32); flou = lambda x: np.asarray(Image.fromarray(np.clip(x, 0, 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(n)).filter(ImageFilter.BoxBlur(n)), np.float32)
    p = flou(plein * 255) / 255; F = np.stack([flou(c[..., k] * plein) for k in range(3)], -1) / np.maximum(p, .02)[..., None]; k = (np.clip((.97 - a) / .5, 0, 1) * np.clip(p * 6, 0, 1))[..., None]; return Image.fromarray(np.clip(c * (1 - k) + F * k, 0, 255).astype(np.uint8))
def pose_fond(i, m, fond):
    """fond : {"t": "vide"} | {"t": "couleur", "c": "#rrggbb"} | {"t": "flou", "n": 0 à 100} | {"t": "image", "f": chemin}"""
    m = m if m.size == i.size else m.resize(i.size, Image.BILINEAR); t = fond["t"]
    if i.mode == "RGBA": m = ImageChops.multiply(m, i.getchannel("A"))
    if t == "flou":          # le sujet déborde dans un flou ordinaire : on floute un fond dont il a été retiré
        n = max(2, max(i.size) / 400 * (4 + fond.get("n", 50) / 4)); q = ImageChops.invert(m); d = i.convert("RGB"); vide = Image.new("RGB", i.size); vide.paste(d, mask=q); A = np.asarray(vide.filter(ImageFilter.GaussianBlur(n)), np.float32); B = np.asarray(q.filter(ImageFilter.GaussianBlur(n)), np.float32)[..., None] / 255; k = np.clip(B * 12, 0, 1); C = np.asarray(d.filter(ImageFilter.GaussianBlur(n * 2)), np.float32); f = Image.fromarray(np.clip(A / np.maximum(B, .004) * k + C * (1 - k), 0, 255).astype(np.uint8)); f.paste(d, mask=m); return f
    s = decolle(i, m)
    if t == "vide": s.putalpha(m); return s
    if t == "image":
        try: f, _ = ouvre(fond["f"])
        except Souci: f = Image.new("RGB", i.size, "#ffffff")
        f = ImageOps.fit(f.convert("RGB"), i.size, Image.LANCZOS)
    else: f = Image.new("RGB", i.size, fond.get("c", "#ffffff"))
    f.paste(s, mask=m); return f
def nettoie_masque(m, force=1.0):
    """un masque plus franc : les voiles deviennent vides, le sujet devient plein"""
    return m.point([int(borne((x / 255 - .08 * force) / (1 - .16 * force), 0, 1) * 255) for x in range(256)])
# --- cacher : un visage, une plaque, une adresse. Les gros carrés sont une moyenne, brouillée : le détail n'y est plus
def cache(i, zone, genre="carres"):
    x, y, X, Y = (int(q) for q in zone); x, y, X, Y = max(0, x), max(0, y), min(i.width, X), min(i.height, Y)
    if X - x < 2 or Y - y < 2: return i
    j = i.copy()
    if genre == "noir": j.paste((0, 0, 0, 255) if i.mode == "RGBA" else (0, 0, 0), (x, y, X, Y)); return j
    z = j.crop((x, y, X, Y)).convert("RGB"); n = max(1, max(z.size) / 9); p = np.asarray(z.resize((max(1, round(z.width / n)), max(1, round(z.height / n))), Image.BOX), np.float32); p = np.clip(p + np.random.default_rng().normal(0, 9, p.shape), 0, 255).astype(np.uint8); q = Image.fromarray(p); j.paste(q.resize(z.size, Image.NEAREST) if genre == "carres" else q.resize(z.size, Image.BICUBIC).filter(ImageFilter.GaussianBlur(n / 2)), (x, y)); return j
# --- la photo ouverte : son histoire, son aperçu, son enregistrement
class Photo:
    APERCU = 1500
    def __init__(s, f=None, image=None):
        s.f = f; s.base, s.exif = ouvre(f) if f else (image, None); s.masque = None; s.r = dict(NEUTRE); s.passe = []; s.futur = []; s.petits = {}
    def note(s):
        """avant chaque geste : de quoi revenir en arrière. Les images ne sont pas recopiées"""
        s.passe.append((s.base, s.masque, dict(s.r))); s.passe = s.passe[-60:]; s.futur = []
    def _va(s, A, B):
        if not A: return False
        B.append((s.base, s.masque, dict(s.r))); s.base, s.masque, s.r = A.pop(); return True
    def annule(s): return s._va(s.passe, s.futur)
    def refait(s): return s._va(s.futur, s.passe)
    def change(s): return s.base is not s.origine() or s.r != NEUTRE or bool(s.r["fond"])
    def origine(s): return s.passe[0][0] if s.passe else s.base
    def _petit(s, i, n):
        k = (id(i), n)
        if k not in s.petits or s.petits[k][0] is not i: s.petits = {a: b for a, b in list(s.petits.items())[-5:]}; s.petits[k] = (i, reduit(i, n))
        return s.petits[k][1]
    def rend(s, n=None, cadre=True, r=None):
        """n : le plus grand côté de l'aperçu, ou rien pour la vraie taille"""
        r = r or s.r; i = s._petit(s.base, n) if n else s.base; k = max(i.size) / max(s.base.size)
        if r["fond"] and s.masque: i = pose_fond(i, s._petit(s.masque, n) if n else s.masque, r["fond"])
        i = tourne(i, r); i = recadre(i, r) if cadre else i; return couleurs(i, r, k)
    def vers_base(s, x, y, w, h):
        """un point de l'image tournée et non recadrée (w × h) vers la photo de départ, en pixels"""
        r = s.r; W, H = s.base.size; W, H = (H, W) if r["quart"] % 2 else (W, H); q = tourne(_Taille(W, H), {**r, "quart": 0, "miroir": False}).size if abs(r["penche"]) > .04 else (W, H)
        X, Y = x / w * q[0] - q[0] / 2, y / h * q[1] - q[1] / 2
        if abs(r["penche"]) > .04: t = math.radians(-r["penche"]); X, Y = X * math.cos(t) - Y * math.sin(t), X * math.sin(t) + Y * math.cos(t)
        X, Y = X + W / 2, Y + H / 2
        if r["miroir"]: X = W - X
        for _ in range(r["quart"] % 4): X, Y, W, H = Y, W - X, H, W
        return X, Y
    def enregistre(s, f, qualite=92):
        e = f.rsplit(".", 1)[-1].lower(); g = VERS.get(e)
        if not g: raise Souci("genre")
        i = s.rend(); p = {}
        if g == "JPEG":
            if i.mode == "RGBA": b = Image.new("RGB", i.size, "#ffffff"); b.paste(i, mask=i.getchannel("A")); i = b
            p = {"quality": qualite, "subsampling": 0 if qualite > 90 else 2, "optimize": True}
        elif g == "WEBP": p = {"quality": qualite, "method": 4}
        if s.exif and s.base is not s.origine(): x = Image.Exif(); d = s.exif.get(0x0132); d and x.__setitem__(0x0132, d); p["exif"] = x.tobytes()          # quelque chose a été caché ou effacé : ni lieu, ni vignette de l'ancienne photo
        elif s.exif and g != "PNG": x = s.exif; [x.__delitem__(k) for k in (0x0112, 0x0100, 0x0101) if k in x]; p["exif"] = x.tobytes()          # la date et l'appareil restent ; l'orientation est déjà appliquée
        i.save(f + ".neuf", g, **p); os.replace(f + ".neuf", f); return i.size
class _Taille:
    """une image qui n'a que sa taille : pour calculer sans pixels"""
    def __init__(s, w, h): s.size = (w, h); s.width, s.height = w, h
    def rotate(s, *_a, **_k): return s
    def crop(s, b): return _Taille(b[2] - b[0], b[3] - b[1])
def copie(f, mot, e=None):
    """le nom d'une copie à côté de l'original, jamais déjà pris"""
    a, x = os.path.splitext(f); x = "." + (e or (x[1:].lower() if x[1:].lower() in VERS else "jpg")); d = os.path.dirname(a); a = a if os.access(d or ".", os.W_OK) else os.path.join(os.path.expanduser("~"), os.path.basename(a)); b = f"{a} ({mot}){x}"; n = 1
    while os.path.exists(b): n += 1; b = f"{a} ({mot} {n}){x}"
    return b
# --- les réseaux : enlever le fond, effacer
MODELES = {"fond": "pinceau-fond", "leger": "pinceau-leger", "gomme": "pinceau-gomme"}; DOS = os.path.expanduser("~/.local/share/djetos/pinceau"); FICHIERS = {"fond": "isnet.onnx", "leger": "silueta.onnx", "gomme": "migan.onnx"}
def memoire():
    try: return int(next(l for l in open("/proc/meminfo") if l.startswith("MemTotal")).split()[1]) / 1e6
    except (OSError, StopIteration, ValueError): return 4
def lequel(quoi): return "leger" if quoi == "fond" and memoire() < 4.6 else quoi          # le grand réseau demande près de 2 Go le temps du calcul
def moteur():
    import importlib.util; return importlib.util.find_spec("onnxruntime") is not None
def modele(quoi): f = os.path.join(os.environ.get("DJET_PINCEAU_MODELES", DOS), FICHIERS[lequel(quoi)]); return f if os.path.exists(f) else None
def pret(quoi): return moteur() and bool(modele(quoi))
def reseau(quoi, i, m=None):
    """fait tourner le réseau à part : sa mémoire est rendue dès qu'il a fini"""
    if not pret(quoi): raise Souci("moteur")
    import tempfile, shutil; d = tempfile.mkdtemp(prefix="pinceau-", dir=os.environ.get("XDG_RUNTIME_DIR") if i.width * i.height < 5e6 else None)
    try:
        i.convert("RGB").save(d + "/i.bmp"); m and m.save(d + "/m.bmp"); r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "djet_pinceau_reseau.py"), lequel(quoi), modele(quoi), d], capture_output=True, text=True, timeout=300)
        if r.returncode or not os.path.exists(d + "/o.bmp"): raise Souci("memoire" if r.returncode in (-9, 137) else "calcul")
        o = Image.open(d + "/o.bmp"); o.load(); return o
    except (OSError, subprocess.SubprocessError): raise Souci("calcul")
    finally: shutil.rmtree(d, True)
def detoure(i):
    """le masque du sujet, à la taille de la photo"""
    m = nettoie_masque(reseau("fond", reduit(i, 2048)).convert("L")); m = m.resize(i.size, Image.BICUBIC) if m.size != i.size else m
    if np.asarray(reduit(m, 200), np.float32).mean() < 1.2: raise Souci("vide")
    return m
def gomme(i, m):
    """efface ce que couvre le masque (255 : à effacer) et reconstruit ce qu'il y avait derrière ; seul le voisinage est calculé, à sa vraie taille quand c'est possible"""
    b = m.point(lambda v: 255 if v > 60 else 0).getbbox()
    if not b: return i
    c = max(b[2] - b[0], b[3] - b[1]); g = int(max(c * .75, 160)); z = (max(0, b[0] - g), max(0, b[1] - g), min(i.width, b[2] + g), min(i.height, b[3] + g)); p = i.crop(z).convert("RGB"); q = m.crop(z).filter(ImageFilter.MaxFilter(2 * max(1, c // 90) + 1)); s = reduit(p, 1400); o = reseau("gomme", s, q.resize(s.size, Image.BILINEAR).point(lambda v: 0 if v > 60 else 255)); o = o.convert("RGB").resize(p.size, Image.LANCZOS) if o.size != p.size else o.convert("RGB")
    f = q.point(lambda v: 255 if v > 60 else 0).filter(ImageFilter.GaussianBlur(max(1, c / 120))); p.paste(o, mask=f); j = i.copy(); a = j.getchannel("A") if j.mode == "RGBA" else None; k = j.convert("RGB"); k.paste(p, z[:2]); a and k.putalpha(a); return k
