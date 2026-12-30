"""Le passe-mondes : un seul presse-papiers pour Android et le bureau. Texte seulement."""
import base64, os, subprocess, threading, time
import gi; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk, Gdk, GLib
C = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD); dernier = [""]
def donne(t):
    """au tour d'Android ; Sway refuserait ensuite ses copies à lui, trop vieilles à ses yeux : passer par un autre bureau et revenir lui redonne la main"""
    muet = dict(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); subprocess.run(["wl-copy", "-t", "text/plain;charset=utf-8"], input=t.encode(), **muet); time.sleep(.1); subprocess.run(["swaymsg", "workspace 2; workspace 1"], **muet)
def du_bureau(*_):
    def lu(_c, t):
        if t and t != dernier[0] and len(t) < 1 << 20: dernier[0] = t; donne(t)
    if C.wait_is_target_available(Gdk.Atom.intern("x-kde-passwordManagerHint", False)): return      # un mot de passe copié depuis La clef reste sur le bureau
    C.request_text(lu)
def d_android(t):
    if t and t != dernier[0]: dernier[0] = t; C.set_text(t, -1)
    return False
def ecoute():
    p = subprocess.Popen(["wl-paste", "--watch", "sh", "-c", "head -c 1400000 | base64 -w0; echo"], stdout=subprocess.PIPE)
    for l in p.stdout:
        try: GLib.idle_add(d_android, base64.b64decode(l).decode())
        except ValueError: pass      # une image, par exemple
C.connect("owner-change", du_bureau); du_bureau(); threading.Thread(target=ecoute, daemon=True).start(); Gtk.main()
