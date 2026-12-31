"""Les fenêtres du greffier : la table de travail des PDF, la lettre et le CV avec leur page sous les yeux."""
import datetime as D, json, os, re, subprocess, time
import djet_greffe as G, djet_lettres as L, cairo
from djet_greffe import Dossier, Erreur, Secret
from djet_fen import Gtk, GLib, Gdk, V, Fen, couleurs, place, tr
from djet_langue import date_dite
from gi.repository import Gio, Pango
CSS = b""".djet .bureau { background: #2a2f55; } .djet .outil { padding: 5px 10px; } .djet .outil label { font-size: 12px; } .djet list { background: transparent; } .djet row.vignette { border-radius: 10px; margin: 3px 6px; padding: 6px; } .djet row.vignette:selected { background: rgba(47,111,228,.6); } .djet .choix { padding: 16px; } .djet .choix .nom, .djet .nom { font-weight: bold; } .djet .choix .nom { font-size: 17px; } .djet .champ { font-size: 12px; color: #8f9bd0; } .djet textview.saisie, .djet textview.saisie text { background: #fffbe6; color: #101a5c; font-size: 13px; caret-color: #101a5c; border-radius: 0; } .djet textview.saisie { border: 1px solid #2f6fe4; }
.djet .fait { background: rgba(74,222,128,.10); border: 1px solid rgba(74,222,128,.32); border-radius: 10px; padding: 7px 12px; } .djet .avis { background: rgba(251,191,36,.10); border: 1px solid rgba(251,191,36,.35); border-radius: 10px; padding: 7px 12px; } .djet textview, .djet textview text { background: rgba(255,255,255,.06); color: #e6ebff; border-radius: 8px; }"""
OUTILS = (("main", "Choisir", "edit-select-symbolic"), ("texte", "Texte", "insert-text-symbolic"), ("coche", "Cocher", "object-select-symbolic"), ("croix", "Croix", "window-close-symbolic"), ("date", "Date", "x-office-calendar-symbolic"), ("signature", "Signer", "document-edit-symbolic"), ("cache", "Cacher", "view-conceal-symbolic"))
PDFS = ("*.pdf", "*.PDF", *("*" + e for e in G.IMAGES), *("*" + e.upper() for e in G.IMAGES))
def lance(*c): subprocess.Popen(c, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
def dossier_docs(): return GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS) or G.H
def propre(t): return re.sub(r'[\\/:*?"<>|\n\t]+', " ", t).strip(" .")[:80]
class Feuille(Gtk.DrawingArea):
    """une page blanche posée sur le bureau, dessinée par une fonction (contexte, page) → nombre de pages"""
    def __init__(s, peint, larg=430): super().__init__(halign=Gtk.Align.CENTER, valign=Gtk.Align.START, margin=16); s.peint = peint; s.n = 0; s.total = 1; s.set_size_request(larg, int(larg * G.A4[1] / G.A4[0])); s.connect("draw", s.trace)
    def trace(s, _w, x):
        w, h = s.get_allocated_width(), s.get_allocated_height(); x.set_source_rgb(1, 1, 1); x.rectangle(0, 0, w, h); x.fill_preserve(); x.clip(); x.scale(w / G.A4[0], w / G.A4[0])
        try: s.total = s.peint(x, s.n)
        except (Erreur, GLib.Error, ValueError): pass
        if s.n >= s.total: s.n = s.total - 1; s.queue_draw()
class Greffier(Fen):
    def __init__(self):
        super().__init__("Le greffier", 1060, 690); self.disconnect_by_func(Gtk.main_quit); self.connect("destroy", Gtk.main_quit); self.b.set_border_width(14); self.b.set_spacing(10); self.vue = ""; self.D = None; self.connect("delete-event", lambda *_: not self.quitte_pdf()); self.connect("key-press-event", self.clavier)
        self.drag_dest_set(Gtk.DestDefaults.ALL, [], Gdk.DragAction.COPY); self.drag_dest_add_uri_targets(); self.connect("drag-data-received", lambda _w, _c, _x, _y, d, _i, _t: self.ouvre([f for f in (GLib.filename_from_uri(u)[0] for u in d.get_uris() if u.startswith("file:")) if f])); self.accueil()
    def quitte_pdf(self): return not (self.vue == "pdf" and self.D and self.D.change and not self.sauve) or self.sur(tr("Quitter sans enregistrer ce que tu as fait sur ce document ?"), "Quitter")
    def retour(self):
        self.valide()
        if self.quitte_pdf(): self.accueil()
    def tete(self, titre):
        self.vide(self.b); h = Gtk.Box(spacing=8); self.b.add(h); h.add(self.icone("go-previous-symbolic", "Retour", self.retour)); t = self.lab(titre, "section"); t.set_valign(Gtk.Align.CENTER); h.add(t); return h
    # --- l'entrée
    def accueil(self):
        self.vue = "accueil"; self.D = None; self.saisie = None; self.vide(self.b); z = V(16); z.set_halign(Gtk.Align.CENTER); z.set_valign(Gtk.Align.CENTER); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); s.add(z); self.b.pack_start(s, True, True, 0); z.add(Gtk.Image(icon_name="djet-greffier", pixel_size=72)); z.add(self.lab("Que veux-tu faire ?", "grand", x=.5)); h = Gtk.Box(spacing=12, homogeneous=True); z.add(h)
        for i, t, d, f in (("document-edit-symbolic", "Un PDF", "Remplir, signer, cacher, assembler des pages ou des photos.", self.choisit), ("mail-unread-symbolic", "Une lettre", "Résilier, réclamer, postuler : le texte est prêt, tu complètes.", self.lettre), ("avatar-default-symbolic", "Un CV", "Trois styles, une page propre, prête à envoyer.", self.cv)):
            b = Gtk.Button(); b.get_style_context().add_class("choix"); v = V(8); v.set_size_request(230, -1); v.add(Gtk.Image(icon_name=i, pixel_size=44)); v.add(self.lab(t, "nom", x=.5)); l = self.lab(d, "petit", x=.5); l.set_justify(Gtk.Justification.CENTER); l.set_max_width_chars(26); v.add(l); b.add(v); b.connect("clicked", lambda _w, f=f: f()); h.add(b)
        R = brouillons()
        if R:
            z.add(self.lab("Reprendre un brouillon", "section"))
            for f, d in R[:6]:
                c = self.carte(z); c.add(Gtk.Image(icon_name="mail-unread-symbolic" if d["sorte"] == "lettre" else "avatar-default-symbolic", pixel_size=22)); l = self.lab(titre_de(d), "nom", brut=True); l.set_ellipsize(Pango.EllipsizeMode.END); l.set_line_wrap(False); c.pack_start(l, True, True, 0); c.add(self.lab(date_dite(D.datetime.fromtimestamp(os.path.getmtime(f)), jour=False), "petit", brut=True)); self.bouton("Ouvrir", lambda f=f, d=d: (self.lettre if d["sorte"] == "lettre" else self.cv)(d["doc"], f), c); c.add(self.icone("user-trash-symbolic", "Effacer", lambda f=f: (os.unlink(f), self.accueil()) if self.sur(tr("Effacer ce brouillon ?")) else None))
        else: z.add(self.lab("Tu peux aussi déposer un fichier ici. L'original n'est jamais changé, et rien n'est envoyé.", "petit", x=.5))
        self.b.show_all()
    def choisit(self): f = self.fichiers("Choisir un PDF ou des photos", PDFS); f and self.ouvre(f)
    def ouvre(self, F, ou=None):
        """ouvre, ou ajoute au document déjà sur la table"""
        F = [f for f in F if f.lower().endswith((".pdf", *G.IMAGES)) or open(f, "rb").read(5) == b"%PDF-"]
        if not F: self.dit(tr("Je sais ouvrir les PDF et les images.")); return
        d = self.D if self.vue == "pdf" else Dossier(); neuf = d is not self.D; self.neuf_f = F[0] if neuf else self.neuf_f; avant = len(d.pages)
        for f in F:
            mdp = None
            while True:
                try: p = d.ajoute(f, mdp, ou); ou = None if ou is None else ou + d.sources[-1].n; break
                except Secret as e:
                    mdp = self.demande_mdp(f, str(e))
                    if mdp is None: break
                except Exception as e: self.dit(os.path.basename(f) + "\n\n" + tr(str(e) if isinstance(e, Erreur) else "Ce fichier n'est pas un PDF lisible.")); break
        if len(d.pages) == avant: return
        if neuf: d.avant = []; self.D = d; self.table()
        else: self.sauve = False; self.vignettes(); self.va(min(p, len(d.pages) - 1))
    def demande_mdp(self, f, t):
        w, z = self.dialogue("Document protégé", "Ouvrir"); z.add(self.lab(os.path.basename(f), "nom", brut=True)); z.add(self.lab(t)); e = Gtk.Entry(visibility=False, activates_default=True, input_purpose=Gtk.InputPurpose.PASSWORD); e.get_accessible().set_name(tr("Mot de passe")); z.add(e); w.show_all(); r = w.run(); m = e.get_text(); w.destroy(); return m if r == 1 else None
    # --- la table de travail
    def table(self):
        self.vue = "pdf"; self.n = 0; self.outil = "main"; self.choisi = None; self.sauve = False; self.saisie = None; self.zoom = 0; self.cible = None; self.fantome = None; self.dessin = None; self.apercus = {}; h = self.tete(os.path.basename(self.neuf_f)); h.get_children()[1].set_ellipsize(Pango.EllipsizeMode.MIDDLE); h.get_children()[1].set_line_wrap(False); h.get_children()[1].set_max_width_chars(28); m = Gtk.Box(halign=Gtk.Align.CENTER); m.get_style_context().add_class("linked"); h.pack_start(m, True, True, 0); self.bout = {}; g = None
        for k, t, i in OUTILS:
            b = Gtk.RadioButton(draw_indicator=False, group=g); g = g or b; b.get_style_context().add_class("outil"); v = Gtk.Box(spacing=6); v.add(Gtk.Image(icon_name=i)); v.add(Gtk.Label(label=tr(t))); b.add(v); b.connect("toggled", lambda b, k=k: b.get_active() and self.prend(k)); m.add(b); self.bout[k] = b
        self.bout["signature"].connect("clicked", lambda b: b.get_active() and self.signer()); h.add(self.icone("edit-undo-symbolic", "Annuler", lambda: self.defait(False))); h.add(self.icone("edit-redo-symbolic", "Refaire", lambda: self.defait(True))); self.bouton("Enregistrer", self.enregistre, h, True)
        self.info = V(0); self.b.add(self.info); S = self.D.sources
        if any(s.signe for s in S): self.annonce("avis", tr("Ce document porte déjà une signature électronique : le modifier l'annulerait. Demande plutôt l'original."))
        elif any(s.adobe for s in S): self.annonce("avis", tr("Ce formulaire est fait pour Adobe Reader seulement. S'il s'affiche mal, demande une version simple."))
        elif any(not s.libre for s in S): self.annonce("avis", tr("L'auteur de ce PDF interdit de le modifier.") + (" " + tr("Tu peux seulement remplir ses cases.") if S[0].remplissable else ""))
        elif any(c["genre"] != "signature" for i in range(min(len(self.D.pages), 30)) for c in self.D.champs(i)): self.annonce("fait", tr("Ce formulaire a des cases à remplir : clique dedans, puis Tab pour passer à la suivante."))
        p = Gtk.Box(spacing=12); self.b.pack_start(p, True, True, 0); g = V(6); p.pack_start(g, False, False, 0); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); s.set_size_request(168, -1); self.l = Gtk.ListBox(selection_mode=Gtk.SelectionMode.MULTIPLE); s.add(self.l); g.pack_start(s, True, True, 0); self.l.connect("selected-rows-changed", self.selection); q = Gtk.Box(halign=Gtk.Align.CENTER); g.add(q)
        for i, t, f in (("list-add-symbolic", "Ajouter des pages ou des photos", self.ajoute), ("object-rotate-right-symbolic", "Tourner", lambda: self.pages(self.D.tourne)), ("go-up-symbolic", "Monter", lambda: self.bouge(-1)), ("go-down-symbolic", "Descendre", lambda: self.bouge(1)), ("document-save-as-symbolic", "Extraire dans un nouveau PDF", self.extrait), ("user-trash-symbolic", "Enlever la page", lambda: self.pages(self.D.supprime))): q.add(self.icone(i, t, f))
        s = self.defile = Gtk.ScrolledWindow(); s.get_style_context().add_class("bureau"); p.pack_start(s, True, True, 0); self.c = Gtk.Fixed(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, margin=18); s.add(self.c); [f(Gtk.Adjustment()) for f in (s.get_child().set_focus_vadjustment, s.get_child().set_focus_hadjustment)]; a = self.a = Gtk.DrawingArea(can_focus=True); self.c.put(a, 0, 0); a.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK | Gdk.EventMask.SCROLL_MASK); a.connect("draw", self.trace); a.connect("button-press-event", self.presse); a.connect("button-release-event", self.lache); a.connect("motion-notify-event", self.glisse); a.connect("leave-notify-event", lambda *_: (setattr(self, "souris", None), a.queue_draw())); s.connect("scroll-event", self.molette); s.connect("size-allocate", lambda *_: self.zoom == 0 and GLib.idle_add(self.mesure)); self.souris = None; self.k = 1
        z = Gtk.Box(spacing=4, halign=Gtk.Align.CENTER); self.b.add(z); z.add(self.icone("go-previous-symbolic", "Page d'avant", lambda: self.va(self.n - 1))); self.ou = self.lab("", "petit", brut=True); z.add(self.ou); z.add(self.icone("go-next-symbolic", "Page d'après", lambda: self.va(self.n + 1))); z.add(self.icone("zoom-out-symbolic", "Plus petit", lambda: self.agrandit(1 / 1.2))); z.add(self.icone("zoom-in-symbolic", "Plus grand", lambda: self.agrandit(1.2))); z.add(self.icone("zoom-fit-best-symbolic", "Toute la page", lambda: self.agrandit(0))); self.reglage = Gtk.Box(spacing=6, margin_start=20); z.add(self.reglage); self.b.show_all(); self.vignettes(); self.va(0)
    def annonce(self, classe, t, *boutons):
        self.vide(self.info); h = Gtk.Box(spacing=8); h.get_style_context().add_class(classe); l = self.lab(t, brut=True); l.set_max_width_chars(110); h.pack_start(l, True, True, 0); [self.bouton(a, f, h) for a, f in boutons]; h.add(self.icone("window-close-symbolic", "Fermer", lambda: self.vide(self.info))); self.info.add(h); self.info.show_all()
    # vignettes
    def vignettes(self):
        self.muet = True; self.vide(self.l)
        for i in range(len(self.D.pages)):
            r = Gtk.ListBoxRow(); r.get_style_context().add_class("vignette"); v = V(3); a = Gtk.DrawingArea(halign=Gtk.Align.CENTER); w, h = self.D.taille(i); k = 112 / max(w, h * .75); a.set_size_request(int(w * k), int(h * k)); a.connect("draw", self.mini, i, k); v.add(a); v.add(self.lab(str(i + 1), "petit", brut=True, x=.5)); e = Gtk.EventBox(); e.add(v); r.add(e); r.get_accessible().set_name(f"{tr('Page')} {i + 1}"); self.l.add(r)
            e.connect("button-release-event", lambda _w, v, i=i: (v.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK)) or GLib.timeout_add(30, lambda: (self.va(i), False)[1]) and False)
            e.drag_source_set(Gdk.ModifierType.BUTTON1_MASK, [Gtk.TargetEntry.new("djet-page", Gtk.TargetFlags.SAME_APP, 0)], Gdk.DragAction.MOVE); e.connect("drag-data-get", lambda _w, _c, d, _i, _t, i=i: d.set(Gdk.Atom.intern("djet-page", False), 8, str(i).encode())); r.drag_dest_set(Gtk.DestDefaults.ALL, [Gtk.TargetEntry.new("djet-page", Gtk.TargetFlags.SAME_APP, 0)], Gdk.DragAction.MOVE); r.connect("drag-data-received", lambda _w, _c, _x, _y, d, _i, _t, i=i: GLib.idle_add(self.depose, int(d.get_data()), i))
        self.l.show_all(); self.muet = False
    def mini(self, a, x, i, k):
        if i >= len(self.D.pages): return
        p = self.D.pages[i]; c = (id(self.D.sources[p["src"]]), p["i"], p["tour"], json.dumps(p["objets"], default=str), json.dumps(self.D.reponses[p["src"]], default=str)); s = self.apercus.get(c); q = a.get_scale_factor()
        if s is None: s = self.apercus[c] = cairo.ImageSurface(cairo.FORMAT_RGB24, a.get_allocated_width() * q, a.get_allocated_height() * q); y = cairo.Context(s); y.scale(k * q, k * q); self.D.peint(y, i); len(self.apercus) > 400 and self.apercus.pop(next(iter(self.apercus)))
        x.scale(1 / q, 1 / q); x.set_source_surface(s, 0, 0); x.paint()
    def rangs(self): return sorted(r.get_index() for r in self.l.get_selected_rows()) or [self.n]
    def selection(self, _l):
        R = self.l.get_selected_rows()
        if self.muet or not R or self.n in [r.get_index() for r in R]: return
        self.va(R[-1].get_index(), False)
    def depose(self, a, b):
        if a != b: self.valide(); self.D.deplace(a, b); self.sauve = False; self.vignettes(); self.va(b)
        return False
    def bouge(self, d):
        n = self.n + d
        if 0 <= n < len(self.D.pages): self.depose(self.n, n)
    def pages(self, f):
        self.valide()
        try: f(self.rangs())
        except Erreur as e: self.dit(tr(str(e))); return
        self.sauve = False; self.vignettes(); self.va(min(self.n, len(self.D.pages) - 1))
    def ajoute(self): f = self.fichiers("Choisir un PDF ou des photos", PDFS); f and self.ouvre(f, self.n + 1)
    # la page
    def va(self, n, vignette=True):
        if not 0 <= n < len(self.D.pages): return
        self.valide(); self.n = n; self.choisi = None; self.champs = self.D.champs(n); self.ou.set_text(f"{n + 1} / {len(self.D.pages)}")
        if vignette: self.muet = True; self.l.unselect_all(); r = self.l.get_row_at_index(n); r and self.l.select_row(r); self.muet = False
        self.mesure(); self.regles(); v = self.defile.get_vadjustment(); v.set_value(0); GLib.timeout_add(60, lambda: (self.saisie or v.set_value(0), False)[1])
    def mesure(self):
        if self.vue != "pdf" or not self.D: return False
        w, h = self.D.taille(self.n); A, B = self.defile.get_allocated_width() - 40, self.defile.get_allocated_height() - 40; k = self.zoom or max(.25, min(A / w, max(B / h, min(1.25, A / w)))); self.k = k; self.a.set_size_request(int(w * k), int(h * k)); self.a.queue_draw(); return False
    def agrandit(self, f): self.valide(); self.zoom = 0 if f == 0 else max(.3, min(5, self.k * f)); self.mesure()
    def molette(self, _w, e):
        d = e.direction; dy = e.get_scroll_deltas()[2] if d == Gdk.ScrollDirection.SMOOTH else -1 if d == Gdk.ScrollDirection.UP else 1 if d == Gdk.ScrollDirection.DOWN else 0
        if e.state & Gdk.ModifierType.CONTROL_MASK: dy and self.agrandit(1.12 if dy < 0 else 1 / 1.12); return True
        v = self.defile.get_vadjustment(); t = time.monotonic()
        if dy > 0 and v.get_value() >= v.get_upper() - v.get_page_size() - 1 or dy < 0 and v.get_value() <= 0:
            if t - getattr(self, "tourne_a", 0) > .45: self.tourne_a = t; self.va(self.n + (1 if dy > 0 else -1))
            return True
        return False
    def trace(self, a, x):
        q = a.get_scale_factor(); p = self.D.pages[self.n]; c = (self.n, p["src"], p["i"], p["tour"], self.k, q, json.dumps(self.D.reponses[p["src"]], default=str)); w, h = a.get_allocated_width(), a.get_allocated_height()
        if not self.fantome or self.fantome[0] != c: s = cairo.ImageSurface(cairo.FORMAT_RGB24, max(1, w * q), max(1, h * q)); y = cairo.Context(s); y.scale(self.k * q, self.k * q); self.D.peint(y, self.n, False); self.fantome = (c, s)
        x.save(); x.scale(1 / q, 1 / q); x.set_source_surface(self.fantome[1], 0, 0); x.paint(); x.restore(); x.scale(self.k, self.k)
        if self.outil == "main":
            for f in self.champs:
                if not f["bloque"]: x.set_source_rgba(.18, .44, .9, .13); x.rectangle(f["x"], f["y"], f["w"], f["h"]); x.fill()
        for o in p["objets"]:
            if self.saisie and self.saisie.get("objet") is o: continue
            G.dessine(x, o)
        if self.choisi:
            o = self.choisi; w, h = G.mesure(o); x.set_source_rgb(.18, .44, .9); x.set_line_width(1 / self.k); x.set_dash([4 / self.k, 3 / self.k]); x.rectangle(o["x"] - 2, o["y"] - 2, w + 4, h + 4); x.stroke(); x.set_dash([])
            if o["genre"] != "texte": x.rectangle(o["x"] + w - 2, o["y"] + h - 2, 9 / self.k, 9 / self.k); x.fill()
        if self.souris and self.outil in ("coche", "croix", "signature", "date") and not self.cible: o = self.nouveau(*self.souris); o and (x.push_group(), G.dessine(x, o), x.pop_group_to_source(), x.paint_with_alpha(.45))
        if self.cible and self.cible[0] == "cache": _g, a0, b0, c0, d0 = self.cible; x.set_source_rgba(0, 0, 0, .75); x.rectangle(min(a0, c0), min(b0, d0), abs(c0 - a0), abs(d0 - b0)); x.fill()
    def nouveau(self, x, y):
        o = self.outil
        if o in ("coche", "croix"): t = getattr(self, "case", 13); return {"genre": o, "x": x - t / 2, "y": y - t / 2, "w": t, "h": t}
        if o == "date": d = {"genre": "texte", "x": x, "y": y - 8, "taille": self.corps(), "texte": D.date.today().strftime("%d/%m/%Y") if L.CODE != "en" else date_dite(D.date.today(), jour=False, annee=True)}; return d
        if o == "signature" and self.dessin: w = getattr(self, "larg", 150); h = w / G.forme(self.dessin); return {"genre": "signature", "x": x - w / 2, "y": y - h / 2, "w": w, "h": h, "dessin": self.dessin}
    def corps(self): return getattr(self, "taille", 14)
    def sous(self, x, y):
        for o in reversed(self.D.pages[self.n]["objets"]):
            w, h = G.mesure(o)
            if o["x"] - 3 <= x <= o["x"] + w + 3 and o["y"] - 3 <= y <= o["y"] + h + 3: return o
    def presse(self, _w, e):
        if e.button != 1: return False
        x, y = e.x / self.k, e.y / self.k; self.valide(); self.a.grab_focus(); o = self.sous(x, y)
        if self.outil == "main":
            if self.choisi and self.choisi["genre"] != "texte":
                c = self.choisi; w, h = G.mesure(c)
                if abs(x - c["x"] - w - 2) < 9 / self.k and abs(y - c["y"] - h - 2) < 9 / self.k: self.D.note(); self.choisi = c = self.retrouve(c); self.cible = ("taille", c, c["w"] / max(c["h"], 1)); return True
            if o:
                if e.type == Gdk.EventType._2BUTTON_PRESS and o["genre"] == "texte": self.ecris(objet=o); return True
                self.choisi = o; self.cible = ("bouge", o, x - o["x"], y - o["y"], False); self.regles(); self.a.queue_draw(); return True
            self.choisi = None; self.regles(); c = next((c for c in self.champs if not c["bloque"] and c["x"] <= x <= c["x"] + c["w"] and c["y"] <= y <= c["y"] + c["h"]), None); c and self.champ(c); self.a.queue_draw(); return True
        if self.outil == "texte": self.ecris(objet=o) if o and o["genre"] == "texte" else self.ecris(neuf=(x, y - self.corps() * .7)); return True
        if self.outil == "cache": self.cible = ("cache", x, y, x, y); return True
        if self.outil == "signature" and not self.dessin: self.signer(); return True
        n = self.nouveau(x, y)
        if n: self.D.pose(self.n, n); self.touche(); (self.outil in ("signature", "date")) and (self.bout["main"].set_active(True), setattr(self, "choisi", n), self.regles())
        return True
    def retrouve(self, o): return next((q for q in self.D.pages[self.n]["objets"] if q is o or q == o), None)
    def glisse(self, _w, e):
        x, y = e.x / self.k, e.y / self.k; self.souris = (x, y); W, H = self.D.taille(self.n); c = self.cible
        if not c: f = self.outil == "main" and (self.sous(x, y) or next((c for c in self.champs if not c["bloque"] and c["x"] <= x <= c["x"] + c["w"] and c["y"] <= y <= c["y"] + c["h"]), None)); self.a.get_window().set_cursor(Gdk.Cursor.new_from_name(self.a.get_display(), "pointer" if f else "text" if self.outil == "texte" else "crosshair" if self.outil == "cache" else "default"))
        elif c[0] == "bouge":
            _g, o, a, b, note = c
            if not note and abs(x - a - o["x"]) + abs(y - b - o["y"]) < 2: return
            if not note: self.D.note(); self.cible = ("bouge", o, a, b, True)
            w, h = G.mesure(o); o["x"] = max(-w / 2, min(W - w / 2, x - a)); o["y"] = max(-h / 2, min(H - h / 2, y - b))
        elif c[0] == "taille":
            o = c[1]; o["w"] = max(8, x - o["x"]); o["h"] = max(5, y - o["y"]) if o["genre"] == "cache" else o["w"] / c[2]
            if o["genre"] == "signature": self.larg = o["w"]
            elif o["genre"] in ("coche", "croix"): self.case = o["w"]
        elif c[0] == "cache": self.cible = ("cache", c[1], c[2], x, y)
        self.a.queue_draw()
    def lache(self, _w, e):
        c, self.cible = self.cible, None
        if c and c[0] == "cache" and abs(c[3] - c[1]) > 3 and abs(c[4] - c[2]) > 3: self.D.pose(self.n, {"genre": "cache", "x": min(c[1], c[3]), "y": min(c[2], c[4]), "w": abs(c[3] - c[1]), "h": abs(c[4] - c[2])}); self.touche()
        elif c and (c[0] == "taille" or c[0] == "bouge" and c[4]): self.touche()
        self.a.queue_draw()
    def touche(self): self.sauve = False; self.l.queue_draw(); self.a.queue_draw()
    def prend(self, k):
        self.valide(); self.outil = k; self.choisi = None; self.a.queue_draw(); self.regles()
        if k == "cache": self.annonce("avis", tr("Trace un rectangle sur ce que tu veux cacher. À l'enregistrement, la page devient une image : ce qui est dessous disparaît pour de bon."))
    def regles(self):
        """ce qu'on peut faire de l'objet choisi, ou de l'outil"""
        self.vide(self.reglage); o = self.choisi
        if o and o["genre"] == "texte" or not o and self.outil in ("texte", "date"):
            self.reglage.add(self.lab("Taille", "petit")); s = Gtk.SpinButton.new_with_range(6, 72, 1); s.set_value(o["taille"] if o else self.corps()); s.get_accessible().set_name(tr("Taille")); self.reglage.add(s)
            def change(_s): self.taille = s.get_value(); o and (self.D.note(), o.__setitem__("taille", s.get_value()), self.touche())
            s.connect("value-changed", change)
        if o:
            if o["genre"] != "cache" and len(self.D.pages) > 1: self.bouton("Sur toutes les pages", lambda: (self.D.partout(self.n, o), self.touche()), self.reglage)
            self.reglage.add(self.icone("user-trash-symbolic", "Enlever", self.enleve))
        self.reglage.show_all()
    def enleve(self):
        if self.choisi: o = self.choisi; self.choisi = None; self.D.enleve(self.n, o); self.regles(); self.touche()
    def defait(self, refaire):
        self.valide()
        if (self.D.refait if refaire else self.D.annule)(): n = min(self.n, len(self.D.pages) - 1); self.vignettes(); self.va(n); self.touche()
    # écrire directement sur la page
    def editeur(self, x, y, w, h, texte, lignes, taille):
        t = Gtk.TextView(left_margin=3, right_margin=3, top_margin=1, wrap_mode=Gtk.WrapMode.WORD_CHAR if lignes else Gtk.WrapMode.NONE, accepts_tab=False); t.get_style_context().add_class("saisie"); p = Gtk.CssProvider(); p.load_from_data(f".djet textview.saisie, .djet textview.saisie text {{ font-size: {max(8, taille * self.k):.1f}px; }}".encode()); t.get_style_context().add_provider(p, 700); t.set_size_request(int(w * self.k), int(h * self.k)); b = t.get_buffer(); b.set_text(texte); b.select_range(*b.get_bounds()) if texte else None; self.c.put(t, int(x * self.k), int(y * self.k)); t.show(); GLib.idle_add(lambda: (t.grab_focus(), False)[1]); return t
    def ecris(self, objet=None, neuf=None):
        o = objet; x, y = (o["x"], o["y"]) if o else neuf; W, _h = self.D.taille(self.n); s = o["taille"] if o else self.corps(); w, h = G.mesure(o) if o else (120, s); self.choisi = None; t = self.editeur(x - 3 / self.k, y - 1, max(140, min(w + 40, W - x)), h * 1.3 + 3, o["texte"] if o else "", True, s); self.saisie = {"vue": t, "objet": o, "ou": (x, y), "taille": s}; t.connect("key-press-event", self.touche_texte); self.a.queue_draw()
        t.set_wrap_mode(Gtk.WrapMode.NONE)
    def champ(self, c):
        if c["genre"] == "case": self.D.repond(self.n, c["id"], True if c["choix"] else not c["valeur"]); self.champs = self.D.champs(self.n); self.touche(); return
        if c["genre"] == "signature": self.dessin = None; self.pour = c; self.signer(); return
        if c["genre"] == "liste" and c["choix"] and not c["libre"]:
            m = Gtk.Menu(); [(i := Gtk.MenuItem(label=v or " "), i.connect("activate", lambda _w, v=v: (self.D.repond(self.n, c["id"], v), setattr(self, "champs", self.D.champs(self.n)), self.touche())), m.append(i)) for v in c["choix"]]; m.show_all(); r = Gdk.Rectangle(); r.x, r.y, r.width, r.height = (int(c[k] * self.k) for k in "xywh"); m.popup_at_rect(self.a.get_window(), r, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None); return
        t = self.editeur(c["x"], c["y"], c["w"], c["h"], c["valeur"], c.get("lignes"), min(13, max(8, c["h"] * .62)) if not c.get("lignes") else 11); self.saisie = {"vue": t, "champ": c}; t.connect("key-press-event", self.touche_texte); c["nom"] and t.set_tooltip_text(c["nom"])
        if c.get("max"): t.get_buffer().connect("insert-text", lambda b, i, v, _n: b.get_char_count() + len(v) > c["max"] and b.stop_emission_by_name("insert-text"))
    def touche_texte(self, t, e):
        n = Gdk.keyval_name(e.keyval); s = self.saisie
        if n == "Escape": self.oublie(); return True
        if n in ("Tab", "ISO_Left_Tab") and "champ" in s:
            C = [c for c in self.champs if c["genre"] in ("texte", "liste") and not c["bloque"]]; i = next((i for i, c in enumerate(C) if c["id"] == s["champ"]["id"]), 0) + (-1 if n == "ISO_Left_Tab" or e.state & Gdk.ModifierType.SHIFT_MASK else 1); self.valide()
            if 0 <= i < len(C): c = next(c for c in self.champs if c["id"] == C[i]["id"]); self.champ(c); self.montre(c)
            return True
        if n in ("Return", "KP_Enter") and ("champ" in s and not s["champ"].get("lignes") or e.state & Gdk.ModifierType.CONTROL_MASK): self.valide(); return True
        return False
    def montre(self, c): v = self.defile.get_vadjustment(); y = c["y"] * self.k; (y < v.get_value() or y + 40 > v.get_value() + v.get_page_size()) and v.set_value(max(0, y - v.get_page_size() / 3))
    def oublie(self): s, self.saisie = self.saisie, None; s and self.c.remove(s["vue"]); self.a.queue_draw()
    def valide(self):
        s = getattr(self, "saisie", None)
        if not s or self.vue != "pdf": return
        self.saisie = None; b = s["vue"].get_buffer(); t = b.get_text(*b.get_bounds(), False); self.c.remove(s["vue"])
        if "champ" in s:
            if t != s["champ"]["valeur"]: self.D.repond(self.n, s["champ"]["id"], t); self.champs = self.D.champs(self.n); self.touche()
        elif s["objet"]:
            o = s["objet"]
            if not t.strip(): self.D.enleve(self.n, o)
            elif t != o["texte"]: self.D.note(); (self.retrouve(o) or o)["texte"] = t
            self.touche()
        elif t.strip(): self.D.pose(self.n, {"genre": "texte", "x": s["ou"][0], "y": s["ou"][1], "taille": s["taille"], "texte": t.rstrip()}); self.touche()
        self.a.queue_draw()
    def clavier(self, _w, e):
        n = Gdk.keyval_name(e.keyval); c = e.state & Gdk.ModifierType.CONTROL_MASK
        if self.vue != "pdf" or self.saisie: return False
        if isinstance(self.get_focus(), (Gtk.Entry, Gtk.SpinButton)): return False
        if c and n in ("z", "Z"): self.defait(n == "Z"); return True
        if c and n == "y": self.defait(True); return True
        if c and n == "s": self.enregistre(); return True
        if n in ("Delete", "BackSpace") and self.choisi: self.enleve(); return True
        if n == "Escape": self.bout["main"].set_active(True); self.choisi = None; self.a.queue_draw(); return True
        if n in ("Page_Down", "Page_Up"): self.va(self.n + (1 if n == "Page_Down" else -1)); return True
        if n in ("Left", "Right", "Up", "Down") and self.choisi: self.D.note(); o = self.choisi; o["x"] += {"Left": -1, "Right": 1}.get(n, 0); o["y"] += {"Up": -1, "Down": 1}.get(n, 0); self.touche(); return True
        return False
    # --- la signature
    ouverte = False
    def signer(self):
        if self.ouverte: return False
        self.ouverte = True; d = choisit_signature(self)
        if self.vue == "pdf":
            c = getattr(self, "pour", None); self.pour = None
            if d and c: f = G.forme(d); w = min(c["w"], c["h"] * f); self.D.pose(self.n, {"genre": "signature", "x": c["x"] + (c["w"] - w) / 2, "y": c["y"] + (c["h"] - w / f) / 2, "w": w, "h": w / f, "dessin": d}); self.touche()
            elif d: self.dessin = d; self.outil != "signature" and self.bout["signature"].set_active(True); self.dessin = d; self.annonce("fait", tr("Clique à l'endroit où tu veux signer. Tu pourras ensuite la déplacer et changer sa taille."))
            elif self.outil == "signature": self.bout["main"].set_active(True)
        self.ouverte = False
        return False
    # --- enregistrer
    def enregistre(self, pages=None):
        self.valide(); D_ = self.D; signe = any(o["genre"] == "signature" for p in D_.pages for o in p["objets"]); cache = any(o["genre"] == "cache" for p in D_.pages for o in p["objets"]); suite = tr("extrait") if pages is not None else tr("signé") if signe else tr("caviardé") if cache else tr("rempli") if any(D_.reponses.values()) else tr("assemblé") if len(D_.sources) > 1 else tr("modifié"); f = os.path.splitext(self.neuf_f)[0] + ".pdf"; ou = os.path.dirname(os.path.abspath(f)); ou = ou if os.access(ou, os.W_OK) else dossier_docs(); prop = G.nom_libre(os.path.join(ou, os.path.basename(f)), suite)
        w, z = self.dialogue("Enregistrer un nouveau PDF"); z.add(self.lab("Nom du fichier", "champ")); e = Gtk.Entry(text=os.path.basename(prop)[:-4], activates_default=True, width_chars=46); e.get_accessible().set_name(tr("Nom du fichier")); z.add(e); z.add(self.lab("Dossier", "champ")); d = Gtk.FileChooserButton(title=tr("Dossier"), action=Gtk.FileChooserAction.SELECT_FOLDER); d.set_current_folder(ou); z.add(d); formulaire = any(c["genre"] != "signature" for i in range(len(D_.pages)) for c in D_.champs(i)); q = Gtk.CheckButton(label=tr("Figer les réponses : plus personne ne pourra les changer"), active=signe); formulaire and not cache and len(D_.sources) == 1 and z.add(q); g = Gtk.CheckButton(label=tr("Alléger, pour l'envoyer par mail")); z.add(g); m = Gtk.CheckButton(label=tr("Demander un mot de passe pour l'ouvrir")); z.add(m); p = Gtk.Entry(visibility=False, sensitive=False, activates_default=True); p.get_accessible().set_name(tr("Mot de passe")); z.add(p); m.connect("toggled", lambda b: (p.set_sensitive(b.get_active()), b.get_active() and p.grab_focus())); er = self.lab("", "alerte"); z.add(er); z.add(self.lab("L'original n'est pas touché.", "petit")); w.set_resizable(False); w.show_all(); e.select_region(0, -1)
        while w.run() == 1:
            n = propre(e.get_text())
            if not n: er.set_text(tr("Donne un nom au fichier.")); continue
            if m.get_active() and len(p.get_text()) < 4: er.set_text(tr("Choisis un mot de passe d'au moins 4 signes.")); continue
            s = os.path.join(d.get_filename() or ou, n + ".pdf")
            if any(os.path.exists(s) and os.path.samefile(s, x.f) for x in D_.sources): er.set_text(tr("C'est le nom de l'original. Choisis-en un autre.")); continue
            if os.path.exists(s) and not self.sur(tr("Ce fichier existe déjà. Le remplacer ?"), "Remplacer"): continue
            w.set_sensitive(False); er.set_text(tr("J'enregistre…"))
            for _ in range(20): Gtk.main_iteration_do(False)
            try: D_.ecrit(s, pages, q.get_active(), p.get_text() if m.get_active() else "", g.get_active())
            except Exception as x: w.set_sensitive(True); er.set_text(tr(str(x) if isinstance(x, Erreur) else "Je n'ai pas réussi à écrire ce PDF.")); continue
            w.destroy(); pages is None and setattr(self, "sauve", True); self.annonce("fait", tr("Enregistré : {f}").format(f=os.path.basename(s)) + f"  ({max(1, os.path.getsize(s) // 1000)} {'ko' if L.CODE == 'fr' else 'kB'})", ("Ouvrir", lambda: lance("xdg-open", s)), ("Envoyer par mail", lambda: lance("xdg-email", "--attach", s)), ("Voir le dossier", lambda: lance("xdg-open", os.path.dirname(s)))); return
        w.destroy()
    def extrait(self): self.valide(); self.enregistre(self.rangs())
    # --- lettre et CV : à gauche les mots, à droite la page
    def deux(self, titre, peint):
        h = self.tete(titre); self.boutons = Gtk.Box(spacing=8, halign=Gtk.Align.END); h.pack_start(self.boutons, True, True, 0); self.info = V(0); self.b.add(self.info); p = Gtk.Box(spacing=14); self.b.pack_start(p, True, True, 0); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); s.set_size_request(470, -1); self.g = V(6); self.g.set_margin_end(10); s.add(self.g); p.pack_start(s, True, True, 0); v = V(4); p.pack_start(v, False, False, 0); l = min(478, place()[0] - 580); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER if l == 478 else Gtk.PolicyType.AUTOMATIC); s.get_style_context().add_class("bureau"); s.set_size_request(l, -1); self.f = Feuille(peint, l - 48); s.add(self.f); v.pack_start(s, True, True, 0); q = Gtk.Box(halign=Gtk.Align.CENTER); v.add(q)
        def page(d): self.f.n = max(0, min(self.f.total - 1, self.f.n + d)); self.f.queue_draw()
        q.add(self.icone("go-previous-symbolic", "Page d'avant", lambda: page(-1))); q.add(self.icone("go-next-symbolic", "Page d'après", lambda: page(1)))
    def ligne(self, z, t, d, k, change, lignes=0, aide=""):
        z.add(self.lab(t, "champ")); 
        if lignes:
            e = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=8, right_margin=8, top_margin=6, bottom_margin=6, accepts_tab=False); b = e.get_buffer(); b.set_text(d[k]); b.connect("changed", lambda b: (d.__setitem__(k, b.get_text(*b.get_bounds(), False)), change())); e.set_size_request(-1, 20 * lignes + 12)
        else: e = Gtk.Entry(text=d[k], placeholder_text=tr(aide) if aide else None); e.connect("changed", lambda e: (d.__setitem__(k, e.get_text()), change()))
        e.get_accessible().set_name(tr(t)); z.add(e); return e
    def change_doc(self): self.f.queue_draw(); self.minuterie and GLib.source_remove(self.minuterie); self.minuterie = GLib.timeout_add(700, self.garde)
    def garde(self):
        self.minuterie = 0
        if self.vue in ("lettre", "cv"): garde_brouillon(self.fichier, self.vue, self.doc)
        return False
    def lettre(self, doc=None, f=None, modele=None):
        if doc is None and modele is None:
            M = L.modeles(); w, z = self.dialogue("Quelle lettre ?"); w.get_widget_for_response(1).hide(); R = []
            for m in [*M, {"id": "", "titre": tr("Une lettre vide"), "objet": "", "corps": ""}]: b = Gtk.Button(label=m["titre"]); b.get_child().set_xalign(0); b.connect("clicked", lambda _b, m=m: (R.append(m), w.response(1))); z.add(b)
            z.add(self.lab("Ces textes sont des points de départ, pas un conseil juridique.", "petit")); w.set_resizable(False); w.show_all(); w.get_widget_for_response(1).hide(); w.run(); w.destroy()
            if not R: return
            modele = R[0]
        self.vue = "lettre"; self.minuterie = 0; self.fichier = f or nouveau("lettre"); d = self.doc = doc or L.lettre_vide(modele); self.deux("Une lettre", lambda x, n: L.peint_lettre(x, d, n)); g = self.g; ch = self.change_doc
        self.bouton("Retoucher dans LibreOffice", lambda: self.sort_odt("lettre"), self.boutons); self.bouton("Enregistrer en PDF", lambda: self.sort_pdf("lettre"), self.boutons, True); x = Gtk.Expander(label=tr("Moi"), expanded=not d["moi"]["nom"]); g.add(x); v = V(5); v.set_border_width(6); x.add(v)
        for k, t in (("nom", "Prénom et nom"), ("adresse", "Adresse"), ("ville", "Code postal et ville"), ("tel", "Téléphone"), ("mail", "Adresse mail")): self.ligne(v, t, d["moi"], k, lambda: (L.moi(**d["moi"]), ch()))
        self.ligne(g, "Destinataire", d, "dest", ch, 3); h = Gtk.Box(spacing=8, homogeneous=True); g.add(h); a = V(4); h.add(a); self.ligne(a, "Lieu", d, "lieu", ch); a = V(4); h.add(a); a.add(self.lab("Date", "champ")); q = Gtk.MenuButton(label=date_dite(D.date.fromisoformat(d["date"]), jour=False, annee=True)); a.add(q); p = Gtk.Popover(); k = Gtk.Calendar(); j = D.date.fromisoformat(d["date"]); k.select_month(j.month - 1, j.year); k.select_day(j.day); p.add(k); k.show(); q.set_popover(p)
        def jour(_k): y, m, j = k.get_date(); d["date"] = D.date(y, m + 1, max(1, j)).isoformat(); q.set_label(date_dite(D.date(y, m + 1, max(1, j)), jour=False, annee=True)); ch()
        k.connect("day-selected", jour); self.ligne(g, "Objet", d, "objet", ch); t = self.t = self.ligne(g, "Texte", d, "corps", ch, 13); b = t.get_buffer(); trou = b.create_tag("trou", background="#fbbf24", foreground="#1b1c4a")
        def marque(*_):
            b.remove_tag(trou, *b.get_bounds()); c = b.get_text(*b.get_bounds(), False)
            for m in re.finditer(r"\[[^\]\n]{2,60}\]", c): b.apply_tag(trou, b.get_iter_at_offset(m.start()), b.get_iter_at_offset(m.end()))
        def clic(_t, _e):
            i = b.get_iter_at_mark(b.get_insert()).get_offset(); c = b.get_text(*b.get_bounds(), False); m = next((m for m in re.finditer(r"\[[^\]\n]{2,60}\]", c) if m.start() < i < m.end()), None); m and not b.get_has_selection() and b.select_range(b.get_iter_at_offset(m.start()), b.get_iter_at_offset(m.end())); return False
        b.connect("changed", marque); t.connect("button-release-event", clic); marque(); L.trous(d["corps"]) and g.add(self.lab("Les passages jaunes sont à remplacer : clique dessus et écris.", "petit")); h = Gtk.Box(spacing=8); g.add(h); s = self.bouton("Signer", lambda: signe(), h); e = self.bouton("Enlever la signature", lambda: (d.__setitem__("signature", None), e.hide(), ch()), h)
        def signe():
            z = choisit_signature(self)
            if z: d["signature"] = z; e.show(); ch()
        self.b.show_all(); e.set_visible(bool(d["signature"]))
    def cv(self, doc=None, f=None):
        if doc is None:
            R = [(f, d) for f, d in brouillons() if d["sorte"] == "cv"]
            if R and self.vue != "cv" and self.sur(tr("Repartir de ton dernier CV, « {n} » ?").format(n=titre_de(R[0][1])), "Oui"): doc = R[0][1]["doc"]
        self.vue = "cv"; self.minuterie = 0; self.fichier = f or nouveau("cv"); d = self.doc = doc or L.cv_vide(); self.deux("Un CV", lambda x, n: L.peint_cv(x, d, n)); g = self.g; ch = self.change_doc; self.bouton("Retoucher dans LibreOffice", lambda: self.sort_odt("cv"), self.boutons); self.bouton("Enregistrer en PDF", lambda: self.sort_pdf("cv"), self.boutons, True)
        h = Gtk.Box(spacing=8); g.add(h); r = None
        for k, t in (("sobre", "Sobre"), ("bandeau", "Bandeau"), ("colonne", "Colonne")): r = Gtk.RadioButton.new_with_label_from_widget(r, tr(t)); r.set_mode(False); r.set_active(d["style"] == k); r.connect("toggled", lambda b, k=k: b.get_active() and (d.__setitem__("style", k), ch())); h.add(r)
        for k, c in L.COULEURS.items():
            b = Gtk.Button(relief=Gtk.ReliefStyle.NONE); a = Gtk.DrawingArea(); a.set_size_request(20, 20); a.connect("draw", lambda _a, x, c=c, k=k: (x.set_source_rgb(*c), x.arc(10, 10, 8, 0, 6.2832), x.fill_preserve(), x.set_source_rgba(1, 1, 1, 1 if d["couleur"] == k else .25), x.set_line_width(2), x.stroke()) and None); b.add(a); b.get_accessible().set_name(tr("Couleur")); b.connect("clicked", lambda _b, k=k: (d.__setitem__("couleur", k), h.queue_draw(), ch())); h.add(b)
        for k, t, i in (("nom", "Prénom et nom", ""), ("titre", "Métier ou poste visé", "")): self.ligne(g, t, d, k, ch, 0, i)
        q = Gtk.Box(spacing=8, homogeneous=True); g.add(q)
        for k, t in (("tel", "Téléphone"), ("mail", "Adresse mail"), ("ville", "Ville")): v = V(4); q.add(v); self.ligne(v, t, d, k, ch)
        self.ligne(g, "Autres informations, une par ligne (permis, site…)", d, "plus", ch, 2); h2 = Gtk.Box(spacing=8); g.add(h2); self.bouton("Ajouter une photo", lambda: photo(), h2); e = self.bouton("Enlever la photo", lambda: (d.__setitem__("photo", ""), e.hide(), ch()), h2)
        def photo():
            f = self.fichiers("Choisir une photo", tuple("*" + x for x in G.IMAGES) + tuple("*" + x.upper() for x in G.IMAGES), False)
            if not f: return
            try: i = G.photo(f[0], 900)
            except Erreur as x: self.dit(tr(str(x))); return
            os.makedirs(G.DOS, mode=0o700, exist_ok=True); n = f"{G.DOS}/photo-{time.time_ns()}.jpg"; i.convert("RGB").save(n, quality=90); os.chmod(n, 0o600); d["photo"] = n; e.show(); ch()
        self.ligne(g, "Toi en deux phrases", d, "profil", ch, 3)
        for k, t, a, b in (("experiences", "Expérience", "Poste", "Entreprise et ville"), ("formations", "Formation", "Diplôme", "École et ville")): self.etapes(g, d, k, t, a, b, ch)
        for k, t in (("competences", "Compétences, une par ligne"), ("langues", "Langues, une par ligne"), ("interets", "Centres d'intérêt, un par ligne")): self.ligne(g, t, d, k, ch, 3)
        self.b.show_all(); e.set_visible(bool(d["photo"]))
    def etapes(self, g, d, cle, titre, a, b, ch):
        g.add(self.lab(titre, "section")); z = V(8); g.add(z)
        def refait():
            self.vide(z)
            for i, e in enumerate(d[cle]):
                c = self.carte(z); v = V(4); c.pack_start(v, True, True, 0); h = Gtk.Box(spacing=8, homogeneous=True); v.add(h); x = V(4); h.add(x); self.ligne(x, a, e, "quoi", ch); x = V(4); h.add(x); self.ligne(x, "Dates", e, "dates", ch, 0, "2022 – 2024"); self.ligne(v, b, e, "ou", ch); self.ligne(v, "Ce que tu y as fait, une idée par ligne", e, "detail", ch, 3); x = V(2); c.add(x)
                def bouge(i=i, s=-1):
                    if 0 <= i + s < len(d[cle]): d[cle].insert(i + s, d[cle].pop(i)); refait(); ch()
                x.add(self.icone("go-up-symbolic", "Monter", bouge)); x.add(self.icone("go-down-symbolic", "Descendre", lambda f=bouge, i=i: f(i, 1))); x.add(self.icone("user-trash-symbolic", "Enlever", lambda i=i: (d[cle].pop(i), refait(), ch())))
            self.bouton("Ajouter", lambda: (d[cle].append({"quoi": "", "ou": "", "dates": "", "detail": ""}), refait(), ch()), z); z.show_all()
        refait()
    def nom_doc(self, sorte):
        d = self.doc; return propre((d["objet"] or tr("Lettre")) if sorte == "lettre" else f"CV {d['nom']}" + (f" - {d['titre']}" if d["titre"] else "")) or "CV"
    def ou_mettre(self, sorte, ext):
        q = Gtk.FileChooserDialog(title=tr("Enregistrer"), transient_for=self, action=Gtk.FileChooserAction.SAVE, do_overwrite_confirmation=True); q.add_button(tr("Annuler"), 0); q.add_button(tr("Enregistrer"), 1); q.set_default_response(1); os.makedirs(dossier_docs(), exist_ok=True); q.set_current_folder(dossier_docs()); q.set_current_name(self.nom_doc(sorte) + ext); r = q.run(); f = q.get_filename(); q.destroy(); return None if r != 1 or not f else f if f.lower().endswith(ext) else f + ext
    def sort_pdf(self, sorte):
        T = L.trous(self.doc["objet"] + "\n" + self.doc["corps"]) if sorte == "lettre" else []
        if T and not self.sur(tr("Il reste des passages à remplacer :") + "\n\n" + "  ".join(dict.fromkeys(T)) + "\n\n" + tr("Enregistrer quand même ?"), "Enregistrer"): return
        f = self.ou_mettre(sorte, ".pdf")
        if not f: return
        try: L.pdf(f, self.doc, sorte)
        except (OSError, cairo.Error): self.dit(tr("Impossible d'enregistrer ici : le disque est plein ou protégé.")); return
        self.annonce("fait", tr("Enregistré : {f}").format(f=os.path.basename(f)), ("Ouvrir", lambda: lance("xdg-open", f)), ("Envoyer par mail", lambda: lance("xdg-email", "--attach", f)), ("Voir le dossier", lambda: lance("xdg-open", os.path.dirname(f))))
    def sort_odt(self, sorte):
        f = self.ou_mettre(sorte, ".odt")
        if not f: return
        try: L.odt(f, self.doc, sorte); lance("xdg-open", f)
        except OSError: self.dit(tr("Impossible d'enregistrer ici : le disque est plein ou protégé."))
# --- brouillons
def nouveau(sorte): return f"{G.DOS}/{sorte}-{time.time_ns()}.json"
def garde_brouillon(f, sorte, d): L.garde(os.path.basename(f)[:-5], {"sorte": sorte, "doc": d})
def brouillons():
    R = []
    if os.path.isdir(G.DOS):
        for n in os.listdir(G.DOS):
            if re.fullmatch(r"(lettre|cv)-\d+\.json", n):
                d = L.lit(n[:-5], {})
                if d.get("sorte") in ("lettre", "cv") and isinstance(d.get("doc"), dict): v = L.lettre_vide() if d["sorte"] == "lettre" else L.cv_vide(); d["doc"] = v | d["doc"]; R.append((f"{G.DOS}/{n}", d))
    return sorted(R, key=lambda r: -os.path.getmtime(r[0]))
def titre_de(d): x = d["doc"]; return (x["objet"] or tr("Lettre")) if d["sorte"] == "lettre" else "CV " + " — ".join(v for v in (x["nom"], x["titre"]) if v)
# --- la signature : dessinée, photographiée ou écrite
def choisit_signature(self):
    S = G.signatures(); w, z = self.dialogue("Ta signature", "Utiliser"); w.get_widget_for_response(1).hide(); choix = []; p = Gtk.Stack(); T = []
    def vignette(d, l=150, h=64): a = Gtk.DrawingArea(); a.set_size_request(l, h); a.connect("draw", lambda _a, x: (x.set_source_rgb(1, 1, 1), x.paint(), x.set_source_rgb(*G.ENCRE), x.translate(6, 6), G.signe(x, d, l - 12, h - 12)) and None); return a
    if S:
        z.add(self.lab("Les tiennes", "section")); f = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=3, column_spacing=8, row_spacing=8); z.add(f)
        for d in S:
            v = Gtk.Box(); b = Gtk.Button(); b.add(vignette(d)); b.get_accessible().set_name(tr("Utiliser cette signature")); b.connect("clicked", lambda _b, d=d: (choix.append(d), w.response(1))); v.add(b); v.add(self.icone("user-trash-symbolic", "Effacer cette signature", lambda d=d, v=v: (S.remove(d), G.garde_signatures(S), v.get_parent().destroy()))); f.add(v)
        z.add(self.lab("En faire une nouvelle", "section"))
    z.add(Gtk.StackSwitcher(stack=p, halign=Gtk.Align.CENTER)); z.add(p); v = V(8); a = Gtk.DrawingArea(); a.set_size_request(520, 190); a.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.BUTTON1_MOTION_MASK); v.add(a); p.add_titled(v, "dessin", tr("Dessiner"))
    def trace(_a, x): W, H = a.get_allocated_width(), a.get_allocated_height(); x.set_source_rgb(1, 1, 1); x.paint(); x.set_source_rgb(.8, .83, .92); x.set_line_width(1); x.move_to(40, H * .72); x.line_to(W - 40, H * .72); x.stroke(); x.set_source_rgb(*G.ENCRE); G.trace_traits(x, [t for t in T if t], 1, 1, 3)
    a.connect("draw", trace); a.connect("button-press-event", lambda _a, e: (T.append([(e.x, e.y)]), a.queue_draw())); a.connect("motion-notify-event", lambda _a, e: T and (abs(e.x - T[-1][-1][0]) + abs(e.y - T[-1][-1][1]) > 2) and (T[-1].append((e.x, e.y)), a.queue_draw())); h = Gtk.Box(spacing=8); v.add(h); self.bouton("Recommencer", lambda: (T.clear(), a.queue_draw()), h); self.bouton("Garder cette signature", lambda: nouvelle(lambda: G.depuis_traits(T)), h, True); v.add(self.lab("À la souris, au doigt ou au stylet. Plus grand que nature : elle sera réduite.", "petit"))
    v = V(8); v.set_valign(Gtk.Align.CENTER); p.add_titled(v, "photo", tr("Photographier")); v.add(self.lab("Signe au stylo foncé sur une feuille blanche, prends-la en photo, puis choisis l'image. Le papier disparaît, il ne reste que l'encre.", "petit"))
    def photo(): f = self.fichiers("Choisir la photo de ta signature", tuple("*" + x for x in G.IMAGES) + tuple("*" + x.upper() for x in G.IMAGES), False); f and nouvelle(lambda: G.depuis_photo(f[0]))
    self.bouton("Choisir l'image", photo, v, True); v = V(8); v.set_valign(Gtk.Align.CENTER); p.add_titled(v, "nom", tr("Écrire")); n = Gtk.Entry(text=L.moi()["nom"]); n.get_accessible().set_name(tr("Prénom et nom")); v.add(n); q = {"sorte": "nom", "nom": n.get_text() or " "}; m = vignette(q, 420, 110); v.add(m); n.connect("changed", lambda _e: (q.__setitem__("nom", n.get_text() or " "), m.queue_draw())); self.bouton("Garder cette signature", lambda: n.get_text().strip() and nouvelle(lambda: dict(q)), v, True); er = self.lab("", "alerte"); z.add(er); z.add(self.lab("Une image de signature suffit pour beaucoup de papiers courants. Pour un acte qui exige une signature électronique certifiée, passe par le service demandé.", "petit"))
    def nouvelle(f):
        try: d = f()
        except Erreur as e: er.set_text(tr(str(e))); return
        S.append(d); G.garde_signatures(S); choix.append(d); w.response(1)
    w.set_resizable(False); w.show_all(); w.get_widget_for_response(1).hide(); r = w.run(); w.destroy(); return choix[-1] if r == 1 and choix else None
def principal(a):
    couleurs(CSS); w = Greffier(); w.show_all()
    if a[:1] == ["--lettre"]: m = next((m for m in L.modeles() if m["id"] == (a[1:2] or [""])[0]), None); GLib.idle_add(lambda: (w.lettre(modele=m), False)[1])
    elif a[:1] == ["--cv"]: GLib.idle_add(lambda: (w.cv(), False)[1])
    elif a: F = [os.path.abspath(f) for f in a if os.path.isfile(f)]; F and GLib.idle_add(lambda: (w.ouvre(F), False)[1])
    Gtk.main()
