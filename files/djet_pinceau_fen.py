"""Le pinceau, la fenêtre : l'accueil, l'atelier photo et l'atelier d'affiches."""
import copy, math, os, subprocess, tempfile, threading
from djet_fen import *
gi.require_version("PangoCairo", "1.0")
from gi.repository import GdkPixbuf, Gio, Pango
import cairo, numpy as np
from PIL import Image, ImageDraw
import djet_pinceau as P, djet_affiche as A
CSS2 = b""".toile { background: #0a0d28; border-radius: 14px; } .djet button.outil { padding: 6px 10px; } .djet button.outil:checked { background: #2196d9; } .modele { background: rgba(255,255,255,.05); border-radius: 12px; border: 1px solid rgba(160,180,255,.09); padding: 8px; } .modele:hover { background: rgba(255,255,255,.11); } .djet .bandeau { background: rgba(8,10,32,.86); border-radius: 12px; padding: 8px 14px; } .djet textview, .djet textview text { background: rgba(255,255,255,.07); color: #e6ebff; border-radius: 8px; } .djet scale { padding: 0 4px; } .djet scale slider { background: #dfe6ff; } .djet scale trough { background: rgba(255,255,255,.14); }"""
NOMS = {"lumiere": "Lumière", "contraste": "Contraste", "ombres": "Ombres", "blancs": "Parties claires", "chaleur": "Chaleur", "teinte": "Teinte", "couleurs": "Couleurs", "nettete": "Netteté", "bords": "Bords sombres"}
FILTRES = {"": "Aucun", "vif": "Vif", "doux": "Doux", "cinema": "Cinéma", "ancien": "Ancien", "froid": "Froid", "chaud": "Chaud", "noirblanc": "Noir et blanc", "sepia": "Sépia", "nuit": "Nuit"}
CADRES = [("Libre", None), ("Carré", 1), ("Photo 3:2", 1.5), ("Photo 2:3", 2 / 3), ("Écran 16:9", 16 / 9), ("Portrait 4:5", .8), ("Story 9:16", 9 / 16), ("Identité 35 × 45", 35 / 45)]
FORMATS = {"a4": "A4 debout", "a4p": "A4 couché", "a3": "A3", "a5": "A5", "carte": "Carte postale", "carre": "Carré (réseaux)", "story": "Story", "paysage": "Écran"}
FORMES = {"rect": "Rectangle", "arrondi": "Coins ronds", "rond": "Rond", "ligne": "Ligne", "triangle": "Triangle", "etoile": "Étoile", "coeur": "Cœur", "bulle": "Bulle", "eclat": "Éclat", "fleche": "Flèche"}
DECORS = {"confettis": "Confettis", "rayons": "Rayons", "vagues": "Vagues", "fanions": "Fanions", "pois": "Pois", "guirlande": "Guirlande", "bandes": "Bandes"}
SOUCIS = {"illisible": "Cette image ne s'ouvre pas.", "vide": "Aucun sujet ne se détache sur cette photo.", "calcul": "Le calcul n'a pas marché.", "memoire": "Ce PC n'a pas assez de mémoire libre. Ferme d'autres logiciels et réessaie.", "genre": "Ce type de fichier n'est pas possible ici."}
PALETTE = "#ffffff #f4e9d8 #ffd21f #ff8a1f #e8443a #ff4fa8 #8a3dff #2a5cff #22d3ee #1f8a5c #7a4b2a #111111".split()
def tn(t, **k):
    t = tr(t)
    for a, b in k.items(): t = t.replace("{" + a + "}", f"\u2068{b}\u2069" if isinstance(b, str) else str(b))
    return t
def surface(i):
    a = np.asarray(i.convert("RGBA"), np.uint16); al = a[..., 3:]; b = np.empty(a.shape, np.uint8); b[..., :3] = (a[..., 2::-1] * al + 127) // 255; b[..., 3] = al[..., 0]; b = np.ascontiguousarray(b); return cairo.ImageSurface.create_for_data(b, cairo.FORMAT_ARGB32, i.width, i.height, i.width * 4)
def damier(cr, x, y, w, h, t=12):
    cr.save(); cr.rectangle(x, y, w, h); cr.clip(); cr.set_source_rgb(.78, .8, .86); cr.paint(); cr.set_source_rgb(.93, .94, .97)
    for j in range(int(h / t) + 1): [cr.rectangle(x + (2 * i + j % 2) * t, y + j * t, t, t) for i in range(int(w / t / 2) + 1)]
    cr.fill(); cr.restore()
def rvba(h): c = Gdk.RGBA(); c.parse(h); return c
def hexa(c): return "#%02x%02x%02x" % tuple(round(255 * max(0, min(1, v))) for v in (c.red, c.green, c.blue))
class Pinceau(Fen):
    def __init__(self, f=None, action=None, modele=None):
        super().__init__("Le pinceau", 1080, 700); z = Gdk.Display.get_default().get_monitor(0).get_workarea(); self.resize(min(1080, z.width - 40), min(700, z.height - 60)); self.b.set_border_width(12); self.pages = Gtk.Stack(); self.o = Gtk.Overlay(); self.o.add(self.pages); self.b.pack_start(self.o, True, True, 0); self.attente = Gtk.Box(spacing=10, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, no_show_all=True); self.attente.get_style_context().add_class("bandeau"); self.rouet = Gtk.Spinner(visible=True); self.attente.add(self.rouet); self.mot = Gtk.Label(visible=True); self.attente.add(self.mot); self.o.add_overlay(self.attente); self.ph = None; self.doc = None; self.occupe = False
        self.accueil(); self.atelier(); self.affiche(); self.connect("key-press-event", self.touche); self.connect("delete-event", lambda *_: not self.partir()); self.drag_dest_set(Gtk.DestDefaults.ALL, [Gtk.TargetEntry.new("text/uri-list", 0, 0)], Gdk.DragAction.COPY); self.connect("drag-data-received", lambda _w, _c, _x, _y, s, _i, _t: self.recu([Gio.File.new_for_uri(u).get_path() for u in s.get_uris() or []]))
        if f: GLib.idle_add(lambda: (self.ouvre(f, action), False)[1])
        elif modele: GLib.idle_add(lambda: (self.nouvelle(modele), False)[1])
    def recu(self, L):
        L = [f for f in L if f]
        if not L: return
        if self.pages.get_visible_child_name() == "affiche" and not L[0].endswith(".affiche"): self.pose_photo(L[0])
        elif self.partir(): self.ouvre(L[0])
    def travaille(self, mot, f, fini):
        """un calcul long, à côté ; la fenêtre reste vivante mais on ne touche à rien d'autre"""
        if self.occupe: return
        self.occupe = True; self.mot.set_text(tr(mot)); self.attente.show(); self.rouet.start()
        def f2(r, e): self.occupe = False; self.attente.hide(); self.rouet.stop(); self.dit(tr(SOUCIS.get(str(e), SOUCIS["calcul"]))) if e else fini(r)
        self.fond(f, f2)
    # --- l'accueil
    def accueil(self):
        s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); v = V(16); v.set_border_width(8); s.add(v); self.pages.add_named(s, "accueil"); v.add(self.lab("Une photo", "section")); h = Gtk.Box(spacing=10); v.add(h); self.bouton("Retoucher une photo", self.choisit, h, True); self.bouton("Enlever le fond", lambda: self.choisit("fond"), h); v.add(self.lab("Tu peux aussi faire glisser une photo ici. L'original n'est jamais modifié : tu enregistres une copie.", "petit")); h = Gtk.Box(spacing=10); v.add(h); h.pack_start(self.lab("Une affiche, une invitation, une annonce", "section"), True, True, 0); self.bouton("Ouvrir une affiche", self.choisit_affiche, h); g = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=8, min_children_per_line=3, row_spacing=10, column_spacing=10, homogeneous=True); v.add(g); import djet_affiche_modeles as M; self.M = M; L = []
        for i, (n, f) in enumerate(M.MODELES):
            b = Gtk.Button(relief=Gtk.ReliefStyle.NONE); b.get_style_context().add_class("modele"); w = V(6); b.add(w); im = Gtk.Image(); im.set_size_request(150, 170); w.pack_start(im, True, True, 0); w.add(self.lab(n, "petit", x=.5)); b.connect("clicked", lambda _b, i=i: self.nouvelle(i)); g.add(b); L.append((im, f))
        def vignette():
            if not L: return False
            im, f = L.pop(0); d = M.fabrique(f, tr); d.montre_vides = True; k = max(1, self.get_scale_factor()); w, h = d.d["w"], d.d["h"]; c = min(170 / h, 150 / w); s = cairo.ImageSurface(cairo.FORMAT_ARGB32, max(1, int(w * c * k)), max(1, int(h * c * k))); cr = cairo.Context(s); cr.scale(c * k, c * k); A.dessine(cr, d); s.set_device_scale(k, k); im.set_from_surface(s); return True
        GLib.idle_add(vignette, priority=GLib.PRIORITY_LOW)
    def photos(self): return self.fichiers("Choisir une photo", [f"*.{e}" for x in P.LIT for e in (x, x.upper())], False, ou=os.path.dirname(self.ph.f) if self.ph and self.ph.f else self.dossier())
    def choisit(self, action=None):
        L = self.photos(); L and self.ouvre(L[0], action)
    def choisit_affiche(self): L = self.fichiers("Ouvrir une affiche", ["*.affiche"], False, ou=self.dossier()); L and self.ouvre(L[0])
    def partir(self):
        """avant de quitter un travail pas enregistré"""
        c = self.pages.get_visible_child_name(); sale = c == "photo" and self.ph and self.ph.passe and self.ph.passe != self.garde or c == "affiche" and self.doc and self.doc.copie() != self.gardee
        return not sale or self.question(tr("Partir sans enregistrer ?"), "Partir")
    def question(self, t, oui): return Fen.sur(self, t, oui)
    def rentre(self):
        if self.partir(): self.ph = None; self.pages.set_visible_child_name("accueil"); self.set_title(tr("Le pinceau"))
    def ouvre(self, f, action=None):
        if f.lower().endswith(".affiche"):
            try: self.doc = A.lit(f)
            except Exception: self.dit(tr("Cette affiche ne s'ouvre pas.")); return
            self.montre_affiche(); return
        def fini(ph): self.ph = ph; self.garde = []; self.vue = None; self.pages.set_visible_child_name("photo"); self.set_title(os.path.basename(f)); self.outil("fond" if action == "fond" else "reglages"); self.synchronise(); self.redessine(); action == "fond" and self.enleve_fond()
        self.travaille("J'ouvre la photo…", lambda: P.Photo(f), fini)
    # --- l'atelier photo
    def atelier(self):
        v = V(8); self.pages.add_named(v, "photo"); h = Gtk.Box(spacing=8); v.add(h); self.bouton("Retour", self.rentre, h); h.add(self.icone("edit-undo-symbolic", "Annuler (Ctrl + Z)", lambda: self.hist("annule"))); h.add(self.icone("edit-redo-symbolic", "Refaire (Ctrl + Maj + Z)", lambda: self.hist("refait"))); self.bcomp = Gtk.Button(label=tr("Voir l'original")); self.bcomp.connect("pressed", lambda _b: self.compare(True)); self.bcomp.connect("released", lambda _b: self.compare(False)); h.add(self.bcomp); x = self.bouton("Enregistrer une copie", self.enregistre, None, True); h.pack_end(x, False, False, 0); h.pack_end(self.bouton("Ajouter du texte", self.vers_affiche), False, False, 0)
        c = Gtk.Box(spacing=10); v.pack_start(c, True, True, 0); self.toile = Gtk.DrawingArea(); e = Gtk.EventBox(); e.get_style_context().add_class("toile"); e.add(self.toile); c.pack_start(e, True, True, 0); self.toile.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK); self.toile.connect("draw", self.peint); self.toile.connect("button-press-event", self.presse); self.toile.connect("motion-notify-event", self.glisse); self.toile.connect("button-release-event", self.lache); self.toile.connect("leave-notify-event", lambda *_: (setattr(self, "souris", None), self.toile.queue_draw())); self.toile.connect("size-allocate", lambda *_: self.redessine()); self.souris = None; self.vue = None; self.traits = []; self.tire = None; self.fait = None; self.orig = False; self.garde = []; self.attend = 0
        d = V(8); d.set_size_request(290, -1); c.add(d); g = Gtk.Grid(row_spacing=4, column_spacing=4, column_homogeneous=True); d.add(g); self.O = {}
        for i, (k, n) in enumerate((("reglages", "Réglages"), ("filtres", "Filtres"), ("cadre", "Cadre"), ("fond", "Fond"), ("gomme", "Gomme"), ("cacher", "Cacher"))): b = Gtk.ToggleButton(label=tr(n)); b.get_style_context().add_class("outil"); b.connect("clicked", lambda b, k=k: self.outil(k)); g.attach(b, i % 3, i // 3, 1, 1); self.O[k] = b
        self.cotes = Gtk.Stack(); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); s.add(self.cotes); d.pack_start(s, True, True, 0); self.cotes.set_vhomogeneous(False)
        def page(k): z = V(8); z.set_border_width(4); self.cotes.add_named(z, k); return z
        z = page("reglages"); self.bouton("Améliorer tout seul", self.auto, z, True); self.C = {}
        for k in P.CURSEURS: z.add(self.lab(NOMS[k], "petit")); self.C[k] = self.curseur(z, k, -100, 100)
        self.bouton("Remettre à zéro", lambda: self.regle(**{k: 0 for k in P.CURSEURS}), z)
        z = page("filtres"); z.add(self.lab("Force", "petit")); self.C["force"] = self.curseur(z, "force", 0, 100); self.gf = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=2, min_children_per_line=2, homogeneous=True); z.add(self.gf); self.F = {}
        for k, n in FILTRES.items(): b = Gtk.Button(relief=Gtk.ReliefStyle.NONE); b.get_style_context().add_class("modele"); w = V(4); b.add(w); im = Gtk.Image(); w.add(im); w.add(self.lab(n, "petit", x=.5)); b.connect("clicked", lambda _b, k=k: self.regle(filtre=k)); self.gf.add(b); self.F[k] = im
        z = page("cadre"); z.add(self.lab("Redresser", "petit")); self.C["penche"] = self.curseur(z, "penche", -20, 20, .1); h = Gtk.Box(spacing=6); z.add(h); h.add(self.icone("object-rotate-left-symbolic", "Tourner à gauche", lambda: self.regle(quart=(self.ph.r["quart"] - 1) % 4, cadre=None))); h.add(self.icone("object-rotate-right-symbolic", "Tourner à droite", lambda: self.regle(quart=(self.ph.r["quart"] + 1) % 4, cadre=None))); h.add(self.icone("object-flip-horizontal-symbolic", "Miroir", lambda: self.regle(miroir=not self.ph.r["miroir"], cadre=None))); z.add(self.lab("Proportions", "petit")); f = Gtk.Grid(row_spacing=6, column_spacing=6, column_homogeneous=True); z.add(f); self.rapport = None
        for i, (n, r) in enumerate(CADRES): b = self.bouton(n, lambda r=r: self.proportions(r)); b.set_halign(Gtk.Align.FILL); f.attach(b, i % 2, i // 2, 1, 1)
        self.bouton("Toute la photo", lambda: self.regle(cadre=None), z)
        z = page("fond"); self.bouton("Enlever le fond", self.enleve_fond, z, True); self.zf = V(8); z.add(self.zf); self.zf.add(self.lab("À la place", "petit")); f = Gtk.Grid(row_spacing=6, column_spacing=6, column_homogeneous=True); self.zf.add(f)
        for i, (n, k) in enumerate((("Rien (transparent)", lambda: self.met_fond({"t": "vide"})), ("L'ancien fond, flou", lambda: self.met_fond({"t": "flou", "n": 50})), ("Une autre photo", self.fond_photo), ("L'ancien fond", lambda: self.met_fond(None)))): b = self.bouton(n, k); b.set_halign(Gtk.Align.FILL); b.get_child().set_line_wrap(True); b.get_child().set_justify(Gtk.Justification.CENTER); f.attach(b, i % 2, i // 2, 1, 1)
        self.zf.add(self.pastilles(lambda c: self.met_fond({"t": "couleur", "c": c}))); self.zf.add(self.lab("Corriger au pinceau", "petit")); h = Gtk.Box(spacing=6); self.zf.add(h); self.pin = {}
        for k, n in (("garde", "Garder"), ("ote", "Enlever")): b = Gtk.ToggleButton(label=tr(n)); b.get_style_context().add_class("outil"); b.connect("toggled", lambda b, k=k: b.get_active() and [x.set_active(False) for q, x in self.pin.items() if q != k]); h.add(b); self.pin[k] = b
        self.zf.add(self.lab("Taille du pinceau", "petit")); self.tp = [self.taille(self.zf)]
        z = page("gomme"); z.add(self.lab("Peins sur ce qui doit disparaître, puis clique sur « Effacer ». Le pinceau imagine ce qu'il y avait derrière.", "petit")); z.add(self.lab("Taille du pinceau", "petit")); self.tp.append(self.taille(z)); h = Gtk.Box(spacing=6); z.add(h); self.be = self.bouton("Effacer", self.efface, h, True); self.bouton("Recommencer", lambda: (self.traits.clear(), self.toile.queue_draw()), h)
        z = page("cacher"); z.add(self.lab("Entoure un visage, une plaque ou une adresse : ce qu'il y a dessous est détruit dans la copie, pas seulement recouvert.", "petit")); self.gc = Gtk.ComboBoxText(); [self.gc.append(k, tr(n)) for k, n in (("carres", "Gros carrés"), ("flou", "Flou"), ("noir", "Noir"))]; self.gc.set_active_id("carres"); self.gc.get_accessible().set_name(tr("Cacher")); z.add(self.gc)
    def curseur(self, z, k, a, b, pas=1):
        s = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, a, b, pas); s.set_value_pos(Gtk.PositionType.RIGHT); s.set_draw_value(True); s.set_has_origin(a >= 0); a < 0 and s.add_mark(0, Gtk.PositionType.BOTTOM, None); s.get_accessible().set_name(tr(NOMS.get(k, {"force": "Force", "penche": "Redresser"}.get(k, k)))); s.muet = False; s.connect("value-changed", lambda s: s.muet or self.regle(_suite=k, **{k: round(s.get_value(), 1) if pas < 1 else int(s.get_value())})); s.connect("button-release-event", lambda *_: setattr(self, "suite", None)); z.add(s); return s
    def taille(self, z): s = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 6, 160, 2); s.set_draw_value(False); s.set_value(44); s.get_accessible().set_name(tr("Taille du pinceau")); s.connect("value-changed", lambda s: [x.set_value(s.get_value()) for x in self.tp if x is not s and x.get_value() != s.get_value()]); z.add(s); return s
    def pastilles(self, f, col=6):
        g = Gtk.Grid(row_spacing=4, column_spacing=4)
        for i, c in enumerate(PALETTE): b = Gtk.Button(relief=Gtk.ReliefStyle.NONE); d = Gtk.DrawingArea(); d.set_size_request(24, 24); d.connect("draw", lambda _d, cr, c=c: (cr.set_source_rgb(*A.couleur(c)), cr.arc(12, 12, 11, 0, 6.3), cr.fill_preserve(), cr.set_source_rgba(1, 1, 1, .25), cr.set_line_width(1), cr.stroke())); b.add(d); b.get_accessible().set_name(c); b.connect("clicked", lambda _b, c=c: f(c)); g.attach(b, i % col, i // col, 1, 1)
        def autre():
            d = Gtk.ColorChooserDialog(title=tr("Autre couleur"), transient_for=self, use_alpha=False, show_editor=True); r = d.run(); c = d.get_rgba(); d.destroy(); r == Gtk.ResponseType.OK and f(hexa(c))
        g.attach(self.bouton("Autre couleur", autre), 0, len(PALETTE) // col + 1, col, 1); return g
    suite = None
    def regle(self, _suite=None, **k):
        """change des réglages ; un curseur qui glisse ne compte que pour un seul geste"""
        if not self.ph or all(self.ph.r.get(a) == b for a, b in k.items()): return
        if not _suite or self.suite != _suite: self.ph.note()
        self.suite = _suite; self.ph.r.update(k); _suite or self.synchronise(); self.redessine()
    def synchronise(self):
        for k, s in self.C.items(): s.muet = True; s.set_value(self.ph.r[k]); s.muet = False
        self.zf.set_sensitive(self.ph.masque is not None)
    def hist(self, q):
        if self.pages.get_visible_child_name() == "affiche": self.hist_affiche(q); return
        if self.ph and not self.occupe and getattr(self.ph, q)(): self.suite = None; self.traits.clear(); self.synchronise(); self.redessine()
    muet = False
    def outil(self, k):
        if self.muet: return
        self.muet = True; self.fait = k; self.traits.clear(); self.suite = None; self.cotes.set_visible_child_name(k)
        [b.set_active(q == k) for q, b in self.O.items()]; self.muet = False
        k == "filtres" and self.vignettes(); self.redessine()
    def vignettes(self):
        i = P.reduit(self.ph.rend(400, r={**self.ph.r, "filtre": ""}), 110)
        for k, im in self.F.items(): im.set_from_surface(surface(P.couleurs(i, {**P.NEUTRE, "filtre": k})))
    def redessine(self):
        if not self.ph or self.attend: return
        def f():
            self.attend = 0
            if not self.ph: return False
            a = self.toile.get_allocation(); k = self.get_scale_factor(); n = int(max(200, min(P.Photo.APERCU, max(a.width, a.height) * k))); entier = self.fait in ("cadre", "gomme", "cacher") or self.fait == "fond" and any(b.get_active() for b in self.pin.values()); i = P.reduit(self.ph.origine(), n) if self.orig else self.ph.rend(n, cadre=not entier); self.vue = surface(i); self.dim = i.size; self.trans = i.mode == "RGBA"; self.toile.queue_draw(); return False
        self.attend = GLib.idle_add(f)
    def compare(self, o): self.orig = o; self.redessine()
    def place(self):
        """où est l'image dans la toile : x, y, échelle"""
        a = self.toile.get_allocation(); w, h = self.dim; m = 14; k = min((a.width - 2 * m) / w, (a.height - 2 * m) / h); return (a.width - w * k) / 2, (a.height - h * k) / 2, k
    def peint(self, _w, cr):
        if not self.vue: return
        x, y, k = self.place(); w, h = self.dim; self.trans and damier(cr, x, y, w * k, h * k); cr.save(); cr.translate(x, y); cr.scale(k, k); cr.set_source_surface(self.vue, 0, 0); cr.get_source().set_filter(cairo.FILTER_GOOD); cr.paint(); cr.restore()
        if self.orig: return
        if self.fait == "cadre":
            c = self.ph.r["cadre"] or [0, 0, 1, 1]; X, Y, U, V_ = x + c[0] * w * k, y + c[1] * h * k, x + c[2] * w * k, y + c[3] * h * k; cr.set_source_rgba(0, 0, 0, .55); cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD); cr.rectangle(x, y, w * k, h * k); cr.rectangle(X, Y, U - X, V_ - Y); cr.fill(); cr.set_source_rgba(1, 1, 1, .4); cr.set_line_width(1); [(cr.move_to(X + (U - X) * i / 3, Y), cr.line_to(X + (U - X) * i / 3, V_), cr.move_to(X, Y + (V_ - Y) * i / 3), cr.line_to(U, Y + (V_ - Y) * i / 3)) for i in (1, 2)]; cr.stroke(); cr.set_source_rgb(1, 1, 1); cr.set_line_width(2); cr.rectangle(X, Y, U - X, V_ - Y); cr.stroke(); [(cr.arc(a, b, 7, 0, 6.3), cr.fill()) for a in (X, U) for b in (Y, V_)]
        for T, r, c in self.traits: cr.set_source_rgba(*c); cr.set_line_width(2 * r); cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.set_line_join(cairo.LINE_JOIN_ROUND); cr.push_group(); cr.set_source_rgb(*c[:3]); cr.move_to(x + T[0][0] * k, y + T[0][1] * k); [cr.line_to(x + p[0] * k, y + p[1] * k) for p in T]; len(T) == 1 and cr.line_to(x + T[0][0] * k + .1, y + T[0][1] * k); cr.stroke(); cr.pop_group_to_source(); cr.paint_with_alpha(c[3])
        if self.fait == "cacher" and self.tire: a, b = self.tire[1:3], self.souris or self.tire[1:3]; cr.set_source_rgba(1, .85, .2, .25); cr.rectangle(a[0], a[1], b[0] - a[0], b[1] - a[1]); cr.fill_preserve(); cr.set_source_rgb(1, .85, .2); cr.set_line_width(2); cr.stroke()
        if self.pinceau() and self.souris: cr.set_source_rgba(1, 1, 1, .9); cr.set_line_width(1.5); cr.arc(*self.souris, self.tp[0].get_value() / 2, 0, 6.3); cr.stroke()
    def pinceau(self):
        """gomme, ou correction du fond ; rend la couleur du trait"""
        if self.fait == "gomme": return (1, .25, .6, .55)
        if self.fait == "fond" and self.ph and self.ph.masque: return (.2, .9, .5, .5) if self.pin["garde"].get_active() else (1, .3, .25, .5) if self.pin["ote"].get_active() else None
    def presse(self, _w, e):
        if self.occupe or not self.vue or e.button != 1: return
        x, y, k = self.place(); c = self.pinceau()
        if c: self.traits.append([[((e.x - x) / k, (e.y - y) / k)], self.tp[0].get_value() / 2, c]); self.tire = ("trait",)
        elif self.fait == "cacher": self.tire = ("zone", e.x, e.y); self.souris = (e.x, e.y)
        elif self.fait == "cadre":
            w, h = self.dim; q = self.ph.r["cadre"] or [0, 0, 1, 1]; B = [(i, j) for i in (0, 2) for j in (1, 3) if math.hypot(x + q[i] * w * k - e.x, y + q[j] * h * k - e.y) < 26]; u, v = (e.x - x) / w / k, (e.y - y) / h / k
            if B: self.ph.note(); self.tire = ("coin", *B[0], list(q))
            elif q[0] < u < q[2] and q[1] < v < q[3] and q != [0, 0, 1, 1]: self.ph.note(); self.tire = ("tout", u, v, list(q))
            else: self.ph.note(); self.tire = ("coin", 2, 3, [u, v, u, v]) if 0 <= u <= 1 and 0 <= v <= 1 else None
        self.toile.queue_draw()
    def glisse(self, _w, e):
        self.souris = (e.x, e.y)
        if self.tire and self.vue:
            x, y, k = self.place(); w, h = self.dim; u, v = P.borne((e.x - x) / w / k, 0, 1), P.borne((e.y - y) / h / k, 0, 1)
            if self.tire[0] == "trait": self.traits[-1][0].append(((e.x - x) / k, (e.y - y) / k))
            elif self.tire[0] == "coin":
                _, i, j, q = self.tire; q = list(q); q[i], q[j] = u, v; q = [min(q[0], q[2]), min(q[1], q[3]), max(q[0], q[2]), max(q[1], q[3])]
                if self.rapport:          # le coin opposé reste en place, la hauteur suit la largeur
                    L = q[2] - q[0]; H = L * w / h / self.rapport; bas = v >= self.tire[3][1 if j == 3 else 3]; f = self.tire[3][1 if j == 3 else 3]; H = min(H, 1 - f if bas else f); L = H * self.rapport * h / w; dr = u >= self.tire[3][0 if i == 2 else 2]; g = self.tire[3][0 if i == 2 else 2]; q = [g if dr else g - L, f if bas else f - H, g + L if dr else g, f + H if bas else f]
                if q[2] - q[0] > .02 and q[3] - q[1] > .02: self.ph.r["cadre"] = q
            elif self.tire[0] == "tout": _, a, b, q = self.tire; d, f = P.borne(u - a, -q[0], 1 - q[2]), P.borne(v - b, -q[1], 1 - q[3]); self.ph.r["cadre"] = [q[0] + d, q[1] + f, q[2] + d, q[3] + f]
        self.toile.queue_draw()
    def lache(self, _w, e):
        t, self.tire = self.tire, None
        if not t or not self.vue: return
        x, y, k = self.place(); w, h = self.dim
        if t[0] == "zone" and abs(e.x - t[1]) > 5 and abs(e.y - t[2]) > 5:
            a, b = (self.ph.vers_base((p - x) / k, (q - y) / k, w, h) for p, q in ((t[1], t[2]), (e.x, e.y))); c = (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])); self.ph.note(); self.ph.base = P.cache(self.ph.base, c, self.gc.get_active_id()); self.redessine()
        elif t[0] == "trait" and self.fait == "fond": self.corrige()
        self.toile.queue_draw()
    def masque_traits(self, m, v):
        """les traits du pinceau, reportés sur un masque à la taille de la photo"""
        d = ImageDraw.Draw(m); w, h = self.dim; _x, _y, k = self.place(); e = max(self.ph.base.size) / max(w, h)
        for T, r, _c in self.traits:
            Q = [self.ph.vers_base(a, b, w, h) for a, b in T]; R = r / k * e; [d.ellipse((a - R, b - R, a + R, b + R), fill=v) for a, b in Q]; len(Q) > 1 and d.line([c for p in Q for c in p], fill=v, width=max(1, int(2 * R)))
        return m
    def corrige(self): self.ph.note(); m = self.ph.masque.copy(); self.masque_traits(m, 255 if self.pin["garde"].get_active() else 0); self.ph.masque = m; self.traits.clear(); self.redessine()
    def auto(self): self.regle(**P.ameliore(P.recadre(P.tourne(P.reduit(self.ph.base, 900), self.ph.r), self.ph.r)))
    def proportions(self, r):
        self.rapport = r
        if r: w, h = P.tourne(P._Taille(*(self.ph.base.size[::-1] if self.ph.r["quart"] % 2 else self.ph.base.size)), {**self.ph.r, "quart": 0, "miroir": False}).size; self.regle(cadre=P.cadre_pour(w, h, r))
    def enleve_fond(self):
        if self.moteur("fond", self.enleve_fond): return
        b = self.ph.base
        def fini(m): self.ph.note(); self.ph.masque = m; self.ph.r["fond"] = self.ph.r["fond"] or {"t": "vide"}; self.synchronise(); self.redessine()
        self.travaille("Je cherche le sujet de la photo…", lambda: P.detoure(b), fini)
    def met_fond(self, f): self.regle(fond=f)
    def fond_photo(self): L = self.photos(); L and self.met_fond({"t": "image", "f": L[0]})
    def efface(self):
        if not self.traits or self.moteur("gomme", self.efface): return
        m = self.masque_traits(Image.new("L", self.ph.base.size, 0), 255); b = self.ph.base
        def fini(i): self.ph.note(); self.ph.base = i; self.traits.clear(); self.redessine()
        self.travaille("J'efface…", lambda: P.gomme(b, m), fini)
    def enregistre(self):
        ph = self.ph; vide = ph.r["fond"] and ph.r["fond"]["t"] == "vide" and ph.masque or ph.base.mode == "RGBA"; f = P.copie(ph.f or os.path.expanduser("~/photo.jpg"), tr("retouchée"), "png" if vide else None); d = Gtk.FileChooserDialog(title=tr("Enregistrer une copie"), transient_for=self, action=Gtk.FileChooserAction.SAVE, do_overwrite_confirmation=True); d.add_button(tr("Annuler"), 0); d.add_button(tr("Enregistrer"), 1); d.set_default_response(1); d.set_current_folder(os.path.dirname(f)); d.set_current_name(os.path.basename(f)); r = d.run(); g = d.get_filename(); d.destroy()
        if r != 1 or not g: return
        g = self.simple(g if g.rsplit(".", 1)[-1].lower() in P.VERS else g + (".png" if vide else ".jpg"))
        self.travaille("J'enregistre…", lambda: ph.enregistre(g), lambda _t: (setattr(self, "garde", list(ph.passe)), self.annonce(tn("Enregistré : {n}", n=os.path.basename(g)))))
    def annonce(self, t): self.rouet.hide(); self.mot.set_text(t); self.attente.show(); GLib.timeout_add(2600, lambda: (self.occupe or self.attente.hide(), self.rouet.show(), False)[-1])
    def moteur(self, quoi, apres):
        """la première fois, le petit réseau est téléchargé ; rend vrai s'il manque"""
        if P.pret(quoi): return False
        n = {"fond": 180, "leger": 45, "gomme": 28}[P.lequel(quoi)] + (0 if P.moteur() else 20)
        if not self.question(tn("Il faut télécharger {n} Mo, une seule fois. Ensuite, tout se passe sur ton PC : tes photos ne partent nulle part.", n=n), "Télécharger"): return True
        def va():
            if not P.moteur() and subprocess.run(["pkexec", "/usr/local/bin/djet-admin", "pinceau"], capture_output=True).returncode: raise P.Souci("moteur")
            import importlib; importlib.invalidate_caches(); p = subprocess.Popen(["djet-modele", P.MODELES[P.lequel(quoi)]], stdout=subprocess.PIPE, text=True)
            for l in p.stdout: l.strip().isdigit() and GLib.idle_add(self.mot.set_text, tr("Je télécharge…") + f" {l.strip()} %")
            if p.wait(): raise P.Souci("reseau")
        self.occupe = True; self.mot.set_text(tr("Je télécharge…")); self.attente.show(); self.rouet.start()
        def fini(_r, e): self.occupe = False; self.attente.hide(); self.dit(tr("Le téléchargement n'a pas marché. Vérifie Internet et la place sur le disque.") if str(e) == "reseau" else tr("Le moteur n'a pas pu être installé. Il demande la base 26.04 de DjetOS : ouvre Le socle pour y passer.")) if e else apres()
        self.fond(va, fini); return True
    # --- l'atelier d'affiches
    def affiche(self):
        v = V(8); self.pages.add_named(v, "affiche"); h = Gtk.Box(spacing=8); v.add(h); self.bouton("Retour", self.rentre, h); h.add(self.icone("edit-undo-symbolic", "Annuler (Ctrl + Z)", lambda: self.hist_affiche("annule"))); h.add(self.icone("edit-redo-symbolic", "Refaire (Ctrl + Maj + Z)", lambda: self.hist_affiche("refait")))
        for n, f in (("Texte", self.plus_texte), ("Photo", lambda: self.pose_photo()), ): self.bouton(n, f, h)
        for n, K, t in (("Forme", FORMES, "forme"), ("Décor", DECORS, "decor")):
            m = Gtk.MenuButton(label=tr(n)); p = Gtk.Popover(); g = V(0); p.add(g); m.set_popover(p); h.add(m)
            for k, x in K.items(): b = Gtk.ModelButton(text=tr(x)); b.connect("clicked", lambda _b, t=t, k=k: self.plus({"t": t, "forme": k})); g.add(b)
            g.show_all()
        h.pack_end(self.bouton("Exporter", self.exporte, None, True), False, False, 0); h.pack_end(self.bouton("Imprimer", self.imprime), False, False, 0); h.pack_end(self.bouton("Enregistrer", self.garde_affiche), False, False, 0)
        c = Gtk.Box(spacing=10); v.pack_start(c, True, True, 0); self.page = Gtk.DrawingArea(can_focus=True); e = Gtk.EventBox(); e.get_style_context().add_class("toile"); e.add(self.page); c.pack_start(e, True, True, 0); self.page.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK); self.page.connect("draw", self.peint_page); self.page.connect("button-press-event", self.presse_page); self.page.connect("motion-notify-event", self.glisse_page); self.page.connect("button-release-event", self.lache_page); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); s.set_size_request(290, -1); self.ins = V(8); self.ins.set_border_width(4); s.add(self.ins); c.add(s); self.sel = None; self.prise = None; self.gardee = ""; self.H = []; self.HF = []; self.cache_page = None; self.aimants = []
    def nouvelle(self, i): self.doc = self.M.fabrique(self.M.MODELES[i][1], tr); self.montre_affiche()
    def vers_affiche(self):
        """la photo retouchée devient le fond d'une page à ses dimensions, prête à recevoir du texte"""
        ph = self.ph
        def fini(i): w, h = i.size; d = A.Doc({"w": w, "h": h, "u": "px"}); k, _t = d.ajoute_image(i); d.d["objets"] = [A.objet({"t": "image", "src": k, "x": 0, "y": 0, "w": w, "h": h}, w, h)]; self.doc = d; self.montre_affiche(); self.gardee = ""; self.plus_texte()
        self.travaille("Un instant…", lambda: P.reduit(ph.rend(), 4000), fini)
    def montre_affiche(self): self.doc.montre_vides = True; self.sel = None; self.H = []; self.HF = []; self.gardee = self.doc.copie(); self.pages.set_visible_child_name("affiche"); self.set_title(os.path.basename(self.doc.f) if self.doc.f else tr("Le pinceau")); self.change_page()
    def note_page(self): self.H.append(self.doc.copie()); self.H = self.H[-80:]; self.HF = []
    def hist_affiche(self, q):
        X, Y = (self.H, self.HF) if q == "annule" else (self.HF, self.H)
        if X: Y.append(self.doc.copie()); self.doc.remet(X.pop()); i = self.sel and self.sel["id"]; self.sel = next((o for o in self.doc.d["objets"] if o["id"] == i), None); self.change_page()
    def change_page(self, inspecteur=True): self.cache_page = None; self.page.queue_draw(); inspecteur and self.inspecte()
    def lieu(self): a = self.page.get_allocation(); w, h = self.doc.d["w"], self.doc.d["h"]; k = min((a.width - 40) / w, (a.height - 40) / h); return (a.width - w * k) / 2, (a.height - h * k) / 2, k
    def peint_page(self, _w, cr):
        if not self.doc: return
        x, y, k = self.lieu(); w, h = self.doc.d["w"], self.doc.d["h"]; e = self.get_scale_factor()
        if not self.cache_page or self.cache_page[1] != k: s = cairo.ImageSurface(cairo.FORMAT_RGB24, max(1, int(w * k * e)), max(1, int(h * k * e))); c = cairo.Context(s); c.scale(k * e, k * e); A.dessine(c, self.doc); s.set_device_scale(e, e); self.cache_page = (s, k)
        cr.set_source_rgba(0, 0, 0, .35); cr.rectangle(x + 4, y + 5, w * k, h * k); cr.fill(); cr.set_source_surface(self.cache_page[0], x, y); cr.paint(); cr.set_source_rgba(1, .3, .7, .9); cr.set_line_width(1)
        for t, p in self.aimants: cr.move_to(x + p * k, y) if t == "x" else cr.move_to(x, y + p * k); cr.line_to(x + p * k, y + h * k) if t == "x" else cr.line_to(x + w * k, y + p * k); cr.stroke()
        if self.sel:
            C = [(x + a * k, y + b * k) for a, b in A.coins(self.sel)]; cr.set_source_rgb(.13, .83, .93); cr.set_line_width(2); cr.move_to(*C[0]); [cr.line_to(*p) for p in C[1:]]; cr.close_path(); cr.stroke(); r = self.poignee_tour(C); cr.move_to((C[0][0] + C[1][0]) / 2, (C[0][1] + C[1][1]) / 2); cr.line_to(*r); cr.stroke()
            for p in C + [r] + self.flancs(C): cr.arc(*p, 6, 0, 6.3); cr.set_source_rgb(1, 1, 1); cr.fill_preserve(); cr.set_source_rgb(.13, .6, .85); cr.stroke()
    def poignee_tour(self, C): a, b = (C[0][0] + C[1][0]) / 2, (C[0][1] + C[1][1]) / 2; c, d = (C[2][0] + C[3][0]) / 2, (C[2][1] + C[3][1]) / 2; n = math.hypot(a - c, b - d) or 1; return a + (a - c) / n * 26, b + (b - d) / n * 26
    def flancs(self, C): return [((C[1][0] + C[2][0]) / 2, (C[1][1] + C[2][1]) / 2), ((C[0][0] + C[3][0]) / 2, (C[0][1] + C[3][1]) / 2)] + ([((C[2][0] + C[3][0]) / 2, (C[2][1] + C[3][1]) / 2)] if self.sel["t"] != "texte" else [])
    def presse_page(self, _w, e):
        if not self.doc or e.button != 1: return
        self.page.grab_focus(); x, y, k = self.lieu(); X, Y = (e.x - x) / k, (e.y - y) / k; o = self.sel
        if o:
            C = [(x + a * k, y + b * k) for a, b in A.coins(o)]; pres = lambda p: math.hypot(p[0] - e.x, p[1] - e.y) < 15
            if pres(self.poignee_tour(C)): self.prise = ("tour", copy.deepcopy(o), X, Y); return
            for i, p in enumerate(C):
                if pres(p): self.prise = ("coin", copy.deepcopy(o), X, Y, i); return
            for i, p in enumerate(self.flancs(C)):
                if pres(p): self.prise = ("flanc", copy.deepcopy(o), X, Y, i); return
        n = o if o and A.dedans(o, X, Y) and e.type == Gdk.EventType._2BUTTON_PRESS else A.sous(self.doc, X, Y, 8 / k); change = n is not o; self.sel = n
        if n: self.prise = ("bouge", copy.deepcopy(n), X, Y)
        if e.type == Gdk.EventType._2BUTTON_PRESS and n: self.prise = None; n["t"] == "image" and not n["src"] and self.pose_photo(dans=n); n["t"] in ("texte", "languettes") and hasattr(self, "tv") and (self.tv.grab_focus(), self.tv.get_buffer().select_range(*self.tv.get_buffer().get_bounds()))
        change and self.inspecte(); self.page.queue_draw()
    bouge = False
    def glisse_page(self, _w, e):
        if not self.prise or not self.sel: return
        x, y, k = self.lieu(); X, Y = (e.x - x) / k, (e.y - y) / k; q, a, X0, Y0, *r = self.prise; o = self.sel
        if not self.bouge:
            if math.hypot(X - X0, Y - Y0) * k < 3: return
            self.note_page(); self.bouge = True
        self.aimants = []; W, H = self.doc.d["w"], self.doc.d["h"]
        if q == "bouge":
            o["x"], o["y"] = a["x"] + X - X0, a["y"] + Y - Y0
            if not o["rot"] and not e.state & Gdk.ModifierType.CONTROL_MASK:          # le centre et les bords de la page attirent un peu
                for c, t, M in (("x", "w", W), ("y", "h", H)):
                    for p, d in ((M / 2, o[t] / 2), (0, 0), (M, o[t]), (M * .07, 0), (M * .93, o[t])):
                        if abs(o[c] + d - p) * k < 7: o[c] = p - d; self.aimants.append((c, p)); break
        elif q == "tour":
            t = math.degrees(math.atan2(X - a["x"] - a["w"] / 2, -(Y - a["y"] - a["h"] / 2))); t = min(range(-360, 361, 45), key=lambda v: abs(v - t)) if min(abs(v - t) for v in range(-360, 361, 45)) < 4 else t; o["rot"] = round(t, 1)
        else:
            t = math.radians(a["rot"]); cx, cy = a["x"] + a["w"] / 2, a["y"] + a["h"] / 2; u = (X - cx) * math.cos(t) + (Y - cy) * math.sin(t); v = -(X - cx) * math.sin(t) + (Y - cy) * math.cos(t); m = 12 / k
            if q == "coin":
                i = r[0]; s = 1 if i in (1, 2) else -1; z = 1 if i in (2, 3) else -1; f = max(m / a["w"], (s * u + a["w"] / 2) / a["w"], (z * v + a["h"] / 2) / a["h"]); w, h = a["w"] * f, a["h"] * f; fx, fy = -s, -z; o["t"] == "texte" and o.update(taille=max(6, a["taille"] * f))
            else: i = r[0]; w, h = (max(m, (u if i == 0 else -u) + a["w"] / 2), a["h"]) if i < 2 else (a["w"], max(m, v + a["h"] / 2)); fx, fy = (-1, 0) if i == 0 else (1, 0) if i == 1 else (0, -1)
            o["w"], o["h"] = w, h
            if o["t"] == "texte": o["h"] = A.hauteur(o)
            px, py = cx + fx * a["w"] / 2 * math.cos(t) - fy * a["h"] / 2 * math.sin(t), cy + fx * a["w"] / 2 * math.sin(t) + fy * a["h"] / 2 * math.cos(t); fy = -1 if o["t"] == "texte" and q == "flanc" else fy; py = cy + fx * a["w"] / 2 * math.sin(t) + fy * a["h"] / 2 * math.cos(t); px = cx + fx * a["w"] / 2 * math.cos(t) - fy * a["h"] / 2 * math.sin(t); nx, ny = px - fx * o["w"] / 2 * math.cos(t) + fy * o["h"] / 2 * math.sin(t), py - fx * o["w"] / 2 * math.sin(t) - fy * o["h"] / 2 * math.cos(t); o["x"], o["y"] = nx - o["w"] / 2, ny - o["h"] / 2
        self.change_page(False)
    def lache_page(self, *_): self.aimants = []; b = self.bouge; self.prise = None; self.bouge = False; b and self.change_page()
    def plus(self, o, garde=True):
        garde and self.note_page(); d = self.doc.d; W, H = d["w"], d["h"]; m = min(W, H); t = o["t"]
        if t == "texte": o = {**A.TEXTE, "texte": tr("Ton texte"), "taille": m * .09, "w": W * .8, "x": W * .1, "y": H * .42, "gras": True, "couleur": self.contraste(), **o}; o["h"] = A.hauteur(o)
        elif t == "forme": n = m * .3; o = {"w": W * .6 if o["forme"] == "ligne" else n, "h": m * .008 if o["forme"] == "ligne" else n, **o}; o |= {"x": (W - o["w"]) / 2, "y": (H - o["h"]) / 2}
        elif t == "decor": g = o["forme"] in ("fanions", "guirlande"); o = {"x": 0, "y": 0, "w": W, "h": m * .2 if g else H, "n": {"rayons": 18, "fanions": 12, "guirlande": 14, "bandes": 20}.get(o["forme"], 60), "couleurs": {"rayons": ["#ffd21f", "#ffe27a"], "bandes": ["#22d3ee", "#ffffff"], "vagues": ["#22d3ee", "#2a5cff", "#8a3dff"]}.get(o["forme"], ["#ff4fa8", "#ffd21f", "#22d3ee"]), **o}
        o = A.objet(o, W, H); L = d["objets"]; (L.insert(next((i for i, x in enumerate(L) if x["t"] != "decor"), len(L)), o) if t == "decor" else L.append(o)); self.sel = o; self.change_page(); return o
    def contraste(self): r, g, b = A.couleur(self.doc.d["fond"]["c"]); return "#111111" if r * .3 + g * .59 + b * .11 > .55 and not any(o["t"] == "image" and o["w"] >= self.doc.d["w"] * .95 for o in self.doc.d["objets"]) else "#ffffff"
    def plus_texte(self): self.plus({"t": "texte"}); hasattr(self, "tv") and (self.tv.grab_focus(), self.tv.get_buffer().select_range(*self.tv.get_buffer().get_bounds()))
    def pose_photo(self, f=None, dans=None):
        dans = dans or (self.sel if self.sel and self.sel["t"] == "image" else None)
        if not f:
            L = self.photos()
            if not L: return
            f = L[0]
        def fini(i):
            self.note_page(); k, (w, h) = self.doc.ajoute_image(i); d = self.doc.d
            if dans and dans in d["objets"]: dans["src"] = k; self.change_page(); return
            e = min(d["w"] * .6 / w, d["h"] * .5 / h); self.plus({"t": "image", "src": k, "w": w * e, "h": h * e, "x": (d["w"] - w * e) / 2, "y": (d["h"] - h * e) / 2}, False)
        self.travaille("J'ouvre la photo…", lambda: P.reduit(P.ouvre(f)[0], 3000), fini)
    # --- les réglages de l'objet choisi
    def inspecte(self):
        self.vide(self.ins); z = self.ins; o = self.sel; hasattr(self, "tv") and delattr(self, "tv"); d = self.doc.d if self.doc else None
        if not d: return
        def met(k, v, redessine=False, suite=None):
            if o[k] == v: return
            (suite and self.derniere == (o["id"], k)) or self.note_page(); self.derniere = (o["id"], k) if suite else None; o[k] = v
            if o["t"] == "texte": h = o["h"]; o["h"] = A.hauteur(o)
            self.change_page(redessine)
        def bascule(b, k, n): x = Gtk.ToggleButton(label=tr(n), active=bool(o[k])); x.get_style_context().add_class("outil"); x.connect("toggled", lambda x: met(k, x.get_active())); b.add(x)
        def glisse(n, k, a, b): z.add(self.lab(n, "petit")); s = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1); s.set_draw_value(False); s.set_value((o[k] - a) / (b - a) * 100); s.get_accessible().set_name(tr(n)); s.connect("value-changed", lambda s: met(k, type(o[k])(a + s.get_value() / 100 * (b - a)), suite=True)); z.add(s)
        def liste(K, k): c = Gtk.ComboBoxText(); [c.append(a, tr(b)) for a, b in K.items()]; c.set_active_id(o[k]); c.connect("changed", lambda c: met(k, c.get_active_id(), True)); z.add(c)
        self.derniere = None
        if not o:
            z.add(self.lab("La page", "section")); z.add(self.lab("Format", "petit")); c = Gtk.ComboBoxText(); [c.append(a, tr(b)) for a, b in FORMATS.items()]; c.set_active_id(d["format"] or None); c.connect("changed", lambda c: self.format(c.get_active_id())); z.add(c); z.add(self.lab("Couleur du fond", "petit")); z.add(self.pastilles(lambda v: (self.note_page(), d["fond"].update(c=v), self.change_page(False)))); z.add(self.lab("Dégradé vers", "petit")); z.add(self.pastilles(lambda v: (self.note_page(), d["fond"].update(c2=v), self.change_page(False)))); d["fond"]["c2"] and self.bouton("Sans dégradé", lambda: (self.note_page(), d["fond"].update(c2=""), self.change_page()), z); self.bouton("Une photo en fond", self.photo_fond, z); z.add(self.lab("Clique sur un élément pour le changer. Double-clique sur un texte pour l'écrire.", "petit")); z.show_all(); return
        t = o["t"]
        if t in ("texte", "languettes"):
            z.add(self.lab("Texte", "section")); self.tv = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=8, right_margin=8, top_margin=6, bottom_margin=6); self.tv.set_size_request(-1, 84); self.tv.get_accessible().set_name(tr("Texte")); b = self.tv.get_buffer(); b.set_text(o["texte"]); b.connect("changed", lambda b: met("texte", b.get_text(*b.get_bounds(), False), suite=True)); z.add(self.tv); c = Gtk.ComboBoxText(); [c.append(p, p) for p in A.POLICES]; c.set_active_id(o["police"]); c.get_cells()[0].set_property("ellipsize", Pango.EllipsizeMode.END); c.set_cell_data_func(c.get_cells()[0], lambda _c, r, m, i: r.set_property("family", m[i][0])); c.get_accessible().set_name(tr("Police")); c.connect("changed", lambda c: met("police", c.get_active_id())); z.add(c)
        if t == "texte":
            h = Gtk.Box(spacing=4); z.add(h); bascule(h, "gras", "Gras"); bascule(h, "ital", "Italique"); bascule(h, "maj", "Majuscules"); h = Gtk.Box(spacing=4); z.add(h)
            for k, i, n in (("g", "format-justify-left-symbolic", "À gauche"), ("c", "format-justify-center-symbolic", "Au milieu"), ("d", "format-justify-right-symbolic", "À droite")): h.add(self.icone(i, n, lambda k=k: met("align", k)))
            bascule(h, "ombre", "Ombre"); glisse("Taille", "taille", min(d["w"], d["h"]) * .012, min(d["w"], d["h"]) * .4); glisse("Interligne", "inter", .7, 2); z.add(self.lab("Couleur", "petit")); z.add(self.pastilles(lambda v: met("couleur", v))); z.add(self.lab("Contour", "petit")); z.add(self.pastilles(lambda v: met("contour", v, True))); o["contour"] and self.bouton("Sans contour", lambda: met("contour", "", True), z)
        elif t == "languettes": z.add(self.lab("Nombre", "petit")); s = Gtk.SpinButton.new_with_range(3, 16, 1); s.set_value(o["n"]); s.connect("value-changed", lambda s: met("n", s.get_value_as_int())); z.add(s); z.add(self.lab("Couleur", "petit")); z.add(self.pastilles(lambda v: met("couleur", v)))
        elif t == "image":
            z.add(self.lab("Photo", "section")); self.bouton("Changer la photo" if o["src"] else "Choisir une photo", lambda: self.pose_photo(dans=o), z, not o["src"]); o["src"] and self.bouton("Enlever le fond", lambda: self.detoure_image(o), z); z.add(self.lab("Forme", "petit")); liste({k: FORMES[k] for k in ("rect", "arrondi", "rond")}, "forme"); h = Gtk.Box(spacing=4); z.add(h); bascule(h, "ombre", "Ombre"); glisse("Bord", "bord", 0, min(d["w"], d["h"]) * .05); z.add(self.pastilles(lambda v: met("bordc", v))); o["src"] and (glisse("Cadrer de gauche à droite", "dx", 0, 1), glisse("Cadrer de haut en bas", "dy", 0, 1))
        elif t == "forme": z.add(self.lab("Forme", "section")); liste(FORMES, "forme"); z.add(self.lab("Couleur", "petit")); z.add(self.pastilles(lambda v: met("c", v))); z.add(self.lab("Contour", "petit")); z.add(self.pastilles(lambda v: (met("trait", v), o["ep"] or met("ep", min(d["w"], d["h"]) * .008)))); glisse("Épaisseur du contour", "ep", 0, min(d["w"], d["h"]) * .04)
        elif t == "decor": z.add(self.lab("Décor", "section")); liste(DECORS, "forme"); glisse("Quantité", "n", 3, 160); self.bouton("Autre tirage", lambda: met("graine", o["graine"] + 1), z); z.add(self.lab("Couleurs", "petit")); z.add(self.pastilles(lambda v: met("couleurs", (o["couleurs"] + [v])[-max(2, min(5, len(o["couleurs"]))):])))
        glisse("Opacité", "opac", .05, 1); h = Gtk.Box(spacing=2); z.add(h)
        for i, n, f in (("go-up-symbolic", "Mettre devant", lambda: self.ordre(1)), ("go-down-symbolic", "Mettre derrière", lambda: self.ordre(-1)), ("edit-copy-symbolic", "Dupliquer (Ctrl + D)", self.double), ("user-trash-symbolic", "Effacer (Suppr)", self.supprime)): h.add(self.icone(i, n, f))
        z.show_all()
    def format(self, f):
        """change de format : tout suit, à l'échelle"""
        d = self.doc.d
        if not f or f == d["format"]: return
        self.note_page(); W, H, u = A.FORMATS[f]; k = min(W / d["w"], H / d["h"]); x, y = (W - d["w"] * k) / 2, (H - d["h"] * k) / 2
        for o in d["objets"]:
            plein = o["w"] >= d["w"] * .98 and o["t"] in ("decor", "image", "forme", "languettes"); haut = o["h"] >= d["h"] * .98; o.update(x=0 if plein else x + o["x"] * k, y=0 if haut or o["y"] <= 0 and plein else H - o["h"] * k if plein and o["y"] + o["h"] >= d["h"] - 2 else y + o["y"] * k, w=W if plein else o["w"] * k, h=H if haut else o["h"] * k)
            for q in ("taille", "bord", "ep"): q in o and o.update({q: o[q] * k})
        d.update(format=f, w=W, h=H, u=u); self.change_page()
    def ordre(self, s): L = self.doc.d["objets"]; i = L.index(self.sel); j = max(0, min(len(L) - 1, i + s)); i != j and (self.note_page(), L.insert(j, L.pop(i)), self.change_page(False))
    def double(self): m = min(self.doc.d["w"], self.doc.d["h"]) * .04; self.note_page(); o = {**copy.deepcopy(self.sel), "id": os.urandom(4).hex()}; o["x"] += m; o["y"] += m; self.doc.d["objets"].append(o); self.sel = o; self.change_page()
    def supprime(self): self.note_page(); self.doc.d["objets"].remove(self.sel); self.sel = None; self.change_page()
    def photo_fond(self):
        def pose(): d = self.doc.d; o = A.objet({"t": "image", "x": 0, "y": 0, "w": d["w"], "h": d["h"]}, d["w"], d["h"]); self.note_page(); d["objets"].insert(0, o); self.sel = o; self.pose_photo(dans=o)
        pose()
    def detoure_image(self, o):
        if self.moteur("fond", lambda: self.detoure_image(o)): return
        import io; b = self.doc.images[o["src"]]
        def f(): i = Image.open(io.BytesIO(b)); i.load(); m = P.detoure(i); r = P.pose_fond(i, m, {"t": "vide"}); z = m.point(lambda v: 255 if v > 20 else 0).getbbox(); return r.crop(z), z, i.size
        def fini(r): i, z, (w, h) = r; self.note_page(); k, _ = self.doc.ajoute_image(i); e = max(o["w"] / w, o["h"] / h); cx, cy = o["x"] + o["w"] / 2, o["y"] + o["h"] / 2; o.update(src=k, forme="rect", bord=0, w=(z[2] - z[0]) * e, h=(z[3] - z[1]) * e); o.update(x=cx - o["w"] / 2, y=cy - o["h"] / 2); self.change_page()
        self.travaille("Je cherche le sujet de la photo…", f, fini)
    def dossier(self): return GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES) or os.path.expanduser("~")
    def demande(self, titre, nom, K):
        d = Gtk.FileChooserDialog(title=tr(titre), transient_for=self, action=Gtk.FileChooserAction.SAVE, do_overwrite_confirmation=True); d.add_button(tr("Annuler"), 0); d.add_button(tr("Enregistrer"), 1); d.set_default_response(1); d.set_current_folder(os.path.dirname(self.doc.f) if self.doc.f else self.dossier()); d.set_current_name(nom + "." + K[0][0])
        if len(K) > 1: h = Gtk.Box(spacing=8); c = Gtk.ComboBoxText(); [c.append(a, tr(b)) for a, b in K]; c.set_active(0); c.connect("changed", lambda c: d.set_current_name(os.path.splitext(d.get_current_name())[0] + "." + c.get_active_id())); h.add(self.lab("Type")); h.add(c); h.show_all(); d.set_extra_widget(h)
        r = d.run(); f = d.get_filename(); e = c.get_active_id() if len(K) > 1 else K[0][0]; d.destroy(); return self.simple(f if f.rsplit(".", 1)[-1].lower() in [k for k, _ in K] else f"{f}.{e}") if r == 1 and f else None
    def simple(self, f):
        """« nom.pdf.pdf » : l'extension tapée en trop s'en va"""
        b, e = os.path.splitext(f); return b if f and os.path.splitext(b)[1].lower() == e.lower() and not os.path.exists(b) else f
    def nom(self): return os.path.splitext(os.path.basename(self.doc.f))[0] if self.doc.f else (next((o["texte"].replace("\n", " ").replace("/", " ").strip()[:40] for o in self.doc.d["objets"] if o["t"] == "texte" and len(o["texte"].strip()) > 2), "") or tr("Affiche"))
    def garde_affiche(self):
        f = self.doc.f or self.demande("Enregistrer l'affiche", self.nom(), [("affiche", "Affiche à modifier plus tard")])
        if f: self.doc.garde(f); self.gardee = self.doc.copie(); self.set_title(os.path.basename(f)); self.annonce(tn("Enregistré : {n}", n=os.path.basename(f)))
    def exporte(self):
        f = self.demande("Exporter", self.nom(), [("pdf", "PDF, pour imprimer"), ("png", "Image PNG"), ("jpg", "Image JPEG, plus légère")] if self.doc.d["u"] == "mm" else [("png", "Image PNG"), ("jpg", "Image JPEG, plus légère"), ("pdf", "PDF, pour imprimer")])
        if not f: return
        d = A.Doc(copy.deepcopy(self.doc.d), self.doc.images); self.travaille("J'enregistre…", lambda: A.exporte(d, f), lambda _r: self.annonce(tn("Enregistré : {n}", n=os.path.basename(f))))
    def imprime(self):
        d = A.Doc(copy.deepcopy(self.doc.d), self.doc.images); w, h = d.d["w"], d.d["h"]; o = Gtk.PrintOperation(n_pages=1, job_name=self.nom(), use_full_page=True, unit=Gtk.Unit.POINTS); s = Gtk.PageSetup(); s.set_orientation(Gtk.PageOrientation.LANDSCAPE if w > h else Gtk.PageOrientation.PORTRAIT); n = {"a3": "iso_a3", "a5": "iso_a5", "carte": "iso_a6"}.get(d.d["format"], "iso_a4"); s.set_paper_size(Gtk.PaperSize.new(n)); o.set_default_page_setup(s)
        def trace(_o, c, _n): cr = c.get_cairo_context(); W, H = c.get_width(), c.get_height(); k = min(W / w, H / h); cr.translate((W - w * k) / 2, (H - h * k) / 2); cr.scale(k, k); A.dessine(cr, d)
        o.connect("draw-page", trace)
        try: o.run(Gtk.PrintOperationAction.PRINT_DIALOG, self)
        except GLib.Error: self.dit(tr("L'impression n'a pas pu démarrer."))
    # --- le clavier
    def touche(self, _w, e):
        n = Gdk.keyval_name(e.keyval) or ""; c = e.state & Gdk.ModifierType.CONTROL_MASK; m = e.state & Gdk.ModifierType.SHIFT_MASK; p = self.pages.get_visible_child_name(); t = isinstance(self.get_focus(), (Gtk.TextView, Gtk.Entry))
        if c and n.lower() == "z" and not t: self.hist("refait" if m else "annule"); return True
        if c and n.lower() == "s" and p != "accueil": (self.enregistre if p == "photo" else self.garde_affiche)(); return True
        if p == "photo" and n in ("Return", "KP_Enter") and self.fait == "gomme": self.efface(); return True
        if p != "affiche" or t: return False
        if n == "Escape" and self.sel: self.sel = None; self.change_page(); return True
        if not self.sel: return False
        if n in ("Delete", "BackSpace"): self.supprime(); return True
        if c and n.lower() == "d": self.double(); return True
        if n in ("Left", "Right", "Up", "Down") and self.page.has_focus(): d = min(self.doc.d["w"], self.doc.d["h"]) * (.02 if m else .003); self.note_page(); self.sel["x"] += {"Left": -d, "Right": d}.get(n, 0); self.sel["y"] += {"Up": -d, "Down": d}.get(n, 0); self.change_page(False); return True
        return False
def principal(**k): ouvrir(lambda: Pinceau(**k), CSS2)
