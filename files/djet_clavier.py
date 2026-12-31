"""Écrire à la place de quelqu'un, avec son clavier à lui."""
import os, re, subprocess
import djet_vol
def _x(c, entree=None): return subprocess.run(c, input=entree, capture_output=True, timeout=30).stdout
def pareil():
    """le clavier d'essai du serveur graphique, dont se sert xdotool, reste américain quand le vrai est français : sans cette copie, « samy » s'écrirait « sq;y »"""
    if djet_vol.VOL: return
    try:
        E = os.environ.get("DISPLAY", ":0"); L = _x(["xinput", "list"]).decode("utf8", "replace")
        m = re.search(r"Virtual core keyboard\s+id=(\d+)", L); t = re.search(r"XTEST keyboard\s+id=(\d+)", L)
        if not (m and t): return
        a, b = (_x(["xkbcomp", "-w", "0", "-i", i, E, "-"]) for i in (m[1], t[1]))
        if a and a != b: _x(["xkbcomp", "-w", "0", "-i", t[1], "-", E], a)
    except (OSError, subprocess.SubprocessError): pass
def connus(t):
    """les signes de t qui ont leur touche"""
    from gi.repository import Gdk; k = Gdk.Keymap.get_for_display(Gdk.Display.get_default()); return "".join(c for c in set(t) if k.get_entries_for_keyval(Gdk.unicode_to_keyval(ord(c)))[0])
def tape(t, connus=""):
    """le texte passe par l'entrée standard : la liste des programmes ne le montre pas. Un signe absent du clavier est prêté un instant à une touche : il lui faut du temps"""
    if djet_vol.VOL: djet_vol.tape(t); return
    s = "[ -~" + re.escape(connus) + "]"
    for m in re.findall(f"{s}+|.", t): _x(["xdotool", "type", "--clearmodifiers", "--delay", "9" if re.match(s, m) else "160", "--file", "-"], m.encode())
