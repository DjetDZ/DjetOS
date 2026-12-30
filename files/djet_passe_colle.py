"""Le passe-mondes : un seul presse-papiers pour Android et le bureau. Texte seulement."""
import base64, subprocess, threading
import gi; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk, Gdk, GLib
C = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD); dernier = [""]
def du_bureau(*_):
    def lu(_c, t):
        if t and t != dernier[0] and len(t) < 1 << 20: dernier[0] = t; subprocess.run(["wl-copy", "-t", "text/plain;charset=utf-8"], input=t.encode(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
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
