"""La fenêtre commune des outils DjetOS : mêmes couleurs, mêmes cartes, mêmes boutons."""
import os, sys, threading
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib, Gdk
from djet_langue import tr, sens
import djet_teintes as teintes
sens(Gtk)
CSS = b""".djet > scrolledwindow, .djet > scrolledwindow > viewport { background: transparent; border: none; } .djet { background: linear-gradient(168deg, #0d1233, #1b1c4a); } .djet label { color: #e6ebff; } .djet .petit { color: #aab4dc; } .djet .section { font-size: 15px; font-weight: bold; color: #22d3ee; } .djet .grand { font-size: 22px; font-weight: bold; } .djet .alerte { color: #fbbf24; } .djet .bien { color: #4ade80; } .djet .heure { color: #f472b6; font-weight: bold; } .carte { background: rgba(255,255,255,.055); border-radius: 12px; border: 1px solid rgba(160,180,255,.09); padding: 8px 12px; } .djet viewport, .djet scrolledwindow, .djet flowbox, .djet flowboxchild { background: transparent; } .djet entry.grand { font-size: 16px; padding: 8px 12px; } .djet progressbar trough { min-height: 8px; background: rgba(255,255,255,.08); border: none; border-radius: 4px; } .djet progressbar progress { min-height: 8px; background: linear-gradient(90deg, #22d3ee, #d946ef); border: none; border-radius: 4px; }"""
def couleurs(plus=b"", voile=False):
    if voile: teintes.MODE = "sombre"          # un écran posé sur le bureau garde son fond de nuit
    p = Gtk.CssProvider(); p.load_from_data(teintes.teint(CSS + plus)); teintes.pose(); Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, 600)
ICONE = os.path.basename(sys.argv[0])
def V(e=6): return Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=e)
def place():
    """la place libre sur l'écran, barre et bords de fenêtre déduits"""
    m = Gdk.Display.get_default().get_monitor(0); z = m.get_workarea(); g = m.get_geometry(); return z.width - 12, min(z.height, g.height - 45) - 36
class Borne(Gtk.ScrolledWindow):
    """le contenu d'une fenêtre : tant qu'il tient à l'écran, rien ne change ; sinon il défile au lieu de dépasser"""
    def __init__(self, b, large):
        self.large = large; super().__init__(hscrollbar_policy=Gtk.PolicyType.NEVER, vscrollbar_policy=Gtk.PolicyType.AUTOMATIC, can_focus=False); self.add(b); b.set_focus_vadjustment(self.get_vadjustment()); self.haut = place()[1]
    def do_get_request_mode(self): return self.get_child().get_request_mode()
    def _borne(self, r): return min(r[0], self.haut), min(r[1], self.haut)
    def do_get_preferred_height(self): b = self.get_child(); return self._borne(b.get_preferred_height_for_width(max(self.large, b.get_preferred_width()[0])))          # à la largeur prévue : pour la plus étroite possible, les textes repliés demandaient une fenêtre immense et vide
    def do_get_preferred_height_for_width(self, w): return self._borne(self.get_child().get_preferred_height_for_width(w))
class Fen(Gtk.Window):
    def __init__(self, titre, w=760, h=640):
        super().__init__(title=tr(titre)); l, m = place(); self.set_default_size(min(w, l), min(h, m)); self.set_position(Gtk.WindowPosition.CENTER); self.set_icon_name(ICONE if Gtk.IconTheme.get_default().has_icon(ICONE) else "djet-accueil"); self.get_style_context().add_class("djet"); self.connect("destroy", Gtk.main_quit)
        self.b = V(14); self.b.set_border_width(20); self.add(Borne(self.b, min(w, l))); self.p = None
    def lab(self, t, c=None, brut=False, x=0): l = Gtk.Label(label=t if brut else tr(t), xalign=x, wrap=True); l.set_max_width_chars(80); c and [l.get_style_context().add_class(k) for k in c.split()]; return l
    def bouton(self, t, f, l=None, fort=False): x = Gtk.Button(label=tr(t), halign=Gtk.Align.START, valign=Gtk.Align.CENTER); x.connect("clicked", lambda *_: f()); fort and x.get_style_context().add_class("suggested-action"); l and l.add(x); return x
    def icone(self, i, t, f): x = Gtk.Button.new_from_icon_name(i, Gtk.IconSize.BUTTON); x.set_relief(Gtk.ReliefStyle.NONE); x.set_valign(Gtk.Align.CENTER); x.set_tooltip_text(tr(t)); x.get_accessible().set_name(tr(t)); x.connect("clicked", lambda *_: f()); return x
    def onglet(self, cle, titre):
        if not self.p: self.p = Gtk.Stack(); self.b.add(Gtk.StackSwitcher(stack=self.p, halign=Gtk.Align.CENTER)); self.b.pack_start(self.p, True, True, 0)
        b = V(12); self.p.add_titled(b, cle, tr(titre)); return b
    def liste(self, b, e=6): z = V(e); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); s.add(z); b.pack_start(s, True, True, 0); return z
    def vide(self, z): [z.remove(w) for w in z.get_children()]
    def carte(self, z=None, e=12): c = Gtk.Box(spacing=e); c.get_style_context().add_class("carte"); z and z.add(c); return c
    def sur(self, question, oui="Effacer"): d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION, text=question); d.add_button(tr("Non"), 0); d.add_button(tr(oui), 1); r = d.run(); d.destroy(); return r == 1
    def dit(self, t): d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.INFO, text=t); d.add_button(tr("Fermer"), 0); d.run(); d.destroy()
    def dialogue(self, titre, ok="Enregistrer"):
        w = Gtk.Dialog(title=tr(titre), transient_for=self, modal=True, window_position=Gtk.WindowPosition.CENTER_ON_PARENT); w.get_style_context().add_class("djet"); w.add_button(tr("Annuler"), 0); w.add_button(tr(ok), 1); w.set_default_response(1); w.get_widget_for_response(1).get_style_context().add_class("suggested-action"); g = w.get_content_area(); g.set_border_width(16); g.set_spacing(8); return w, g
    def fichiers(self, titre, motifs=(), plusieurs=True, dossier=False, ou=None):
        d = Gtk.FileChooserDialog(title=tr(titre), transient_for=self, action=Gtk.FileChooserAction.SELECT_FOLDER if dossier else Gtk.FileChooserAction.OPEN, select_multiple=plusieurs and not dossier); d.add_button(tr("Annuler"), 0); d.add_button(tr("Choisir"), 1); d.set_default_response(1); z = Gdk.Display.get_default().get_monitor(0).get_workarea(); GLib.idle_add(lambda: (d.resize(min(820, z.width - 80), min(540, z.height - 80)), False)[1])
        if motifs: f = Gtk.FileFilter(); [f.add_pattern(m) for m in motifs]; d.set_filter(f)
        ou and d.set_current_folder(ou); r = d.run(); f = d.get_filenames(); d.destroy(); return f if r == 1 else []
    def fond(self, travail, fini):
        """fait le travail à côté pour que la fenêtre réponde toujours ; fini(résultat, erreur)"""
        def t():
            try: r, e = travail(), None
            except Exception as x: r, e = None, x
            GLib.idle_add(lambda: (fini(r, e), False)[1])
        threading.Thread(target=t, daemon=True).start()
def ouvrir(f, plus=b"", voile=False): couleurs(plus, voile); w = f(); w.show_all(); Gtk.main()
