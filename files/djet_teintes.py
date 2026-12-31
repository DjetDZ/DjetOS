"""Les outils DjetOS suivent le thème choisi : sombre, clair, ou contraste élevé. Leurs feuilles de style sont écrites pour le sombre ; ici, on les traduit."""
import re
MODE = None
CLAIR = {"0d1233": "eef1fb", "1b1c4a": "e0e6f9", "e6ebff": "1a2148", "dfe6ff": "1a2148", "f4f6ff": "1a2148", "e8f0ff": "1a2148", "cdd5f0": "343f70", "cdd3ee": "343f70", "aab4dc": "4b5684", "8f9bd0": "56618f", "9aa5d4": "56618f", "94a3b8": "56618f",
         "22d3ee": "0a6a85", "7dd3fc": "0a6a85", "9fd6f2": "0a6a85", "c4f5ff": "0a6a85", "bfe3ff": "0a6a85", "8ea2ff": "3346b8", "fbbf24": "855300", "fde047": "855300", "ffd21f": "855300", "fbd38d": "855300", "ffe27a": "855300", "ffe58a": "855300", "4ade80": "12713a", "f472b6": "a81e68", "f9a8d4": "a81e68", "d946ef": "a21caf", "fb7185": "b3193a", "fb923c": "9a4207",
         "141a3c": "ffffff", "0b1030": "f7f9ff", "0a0d28": "f7f9ff", "0a0d22": "f7f9ff", "101a5c": "d3dcf8", "1c2560": "d3dcf8", "2b3a8f": "b9c7f3", "38427a": "b9c7f3", "7a2030": "f8d3da", "10153b": "eef1fb", "0b0f28": "f7f9ff", "2a3264": "c3cdf0", "38c6f0": "0a6a85", "67e8f9": "0a6a85", "38bdf8": "0a6a85", "7f8bbd": "56618f", "6f7bb0": "56618f"}
CONTRASTE = {k: "ffffff" if int(v[:2], 16) > 0xb0 else "000000" for k, v in CLAIR.items()} | {"22d3ee": "00305f", "fbbf24": "6b3f00", "4ade80": "004d20", "fb7185": "8a0020"}
def mode():
    """à lire avant de poser notre thème : après, la réponse serait la nôtre"""
    global MODE
    if MODE is None:
        from gi.repository import Gtk
        s = Gtk.Settings.get_default(); n = (s.get_property("gtk-theme-name") if s else "").lower(); MODE = "contraste" if "contrast" in n and "inverse" not in n else "clair" if "clair" in n or "light" in n else "sombre"
    return MODE
def teint(css):
    """une feuille de style écrite pour le sombre, dans les couleurs du moment"""
    m = mode(); t = css.decode() if isinstance(css, bytes) else css
    t = re.sub(r"font-size:\s*([\d.]+)px", lambda x: f"font-size: {float(x[1]) * .75:g}pt", t)          # en points, les titres grandissent avec la taille de texte choisie ; en pixels, ils restaient minuscules
    if m == "sombre": return t.encode() if isinstance(css, bytes) else t
    C = CONTRASTE if m == "contraste" else CLAIR
    def regle(r):          # le texte blanc posé sur un bouton de couleur reste blanc
        return re.sub(r"#([0-9a-fA-F]{6})\b", lambda x: "#" + C.get(x[1].lower(), x[1]), r)
    t = regle(t); f = lambda c, k: lambda x: f"rgba({c},{min(1, float(x[1]) * k):.3f})"
    t = re.sub(r"rgba\(\s*255\s*,\s*255\s*,\s*255\s*,\s*([\d.]+)\s*\)", f("0,0,0", 1) if m == "contraste" else f("255,255,255", 9), t); t = re.sub(r"rgba\(\s*160\s*,\s*180\s*,\s*255\s*,\s*([\d.]+)\s*\)", f("0,0,0", 12) if m == "contraste" else f("40,60,160", 1.8), t)
    t = re.sub(r"rgba\(\s*(?:8\s*,\s*10\s*,\s*32|6\s*,\s*9\s*,\s*30)\s*,", "rgba(250,251,255,", t)
    t += " .djet button.suggested-action label { color: #ffffff; }" + (" .djet button:checked:not(.flat) label { color: #ffffff; }" if m == "clair" else "")
    return t.encode() if isinstance(css, bytes) else t
def pose():
    """notre thème, dans la bonne teinte ; le contraste élevé garde celui du système"""
    from gi.repository import Gtk
    m = mode(); s = Gtk.Settings.get_default()
    if m != "contraste": s.set_property("gtk-theme-name", "DjetOS-Clair" if m == "clair" else "DjetOS-Sombre")
def rvb(r, v, b, *a):
    """une couleur de dessin (0 à 1) écrite pour le sombre"""
    if mode() == "sombre": return (r, v, b, *a)
    h = "%02x%02x%02x" % tuple(round(x * 255) for x in (r, v, b)); C = CONTRASTE if MODE == "contraste" else CLAIR
    p = min(C, key=lambda k: max(abs(int(k[i:i + 2], 16) - int(h[i:i + 2], 16)) for i in (0, 2, 4)))          # les couleurs de dessin sont arrondies : la plus proche du tableau
    if max(abs(int(p[i:i + 2], 16) - int(h[i:i + 2], 16)) for i in (0, 2, 4)) <= 5 and min(r, v, b) <= .97: h = C[p]
    elif min(r, v, b) > .97 and a: return (.08, .12, .35, *a)          # voile blanc transparent
    return (*(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)), *a)
