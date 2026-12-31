"""Les fenêtres de L'interprète : le texte, les documents, l'écran."""
import json, os, subprocess, sys, tempfile, threading, time
from djet_fen import *
gi.require_version("PangoCairo", "1.0"); from gi.repository import GdkPixbuf, Pango, PangoCairo
import djet_traduit as T, djet_vol
from djet_langue import CODE as LANGUE
from djet_voix import dire
CONF = os.path.expanduser("~/.config/djetos-interprete.json"); X = T.Traducteur()
PLUS = b""".djet textview.traduit, .djet textview.traduit text { background: rgba(255,255,255,.05); color: #f4f6ff; font-size: 16px; } .djet .cadre { border-radius: 14px; background: rgba(255,255,255,.05); padding: 12px; } .djet .sortie { background: rgba(34,211,238,.10); } .djet .cadre textview, .djet .cadre textview text { background: transparent; } .depot { border: 2px dashed rgba(170,180,220,.45); border-radius: 18px; padding: 28px; } .flottant { background: #161c4a; border: 1px solid rgba(34,211,238,.35); } .djet.bulle { border: 1px solid rgba(34,211,238,.55); }"""
def reglages():
    try: d = json.load(open(CONF))
    except (OSError, ValueError): d = {}
    return {"autre": "en" if LANGUE != "en" else "fr", "recentes": []} | (d if isinstance(d, dict) else {})
def garde(**k):
    d = reglages() | k; f = CONF + ".neuf"
    try: os.makedirs(os.path.dirname(CONF), exist_ok=True); json.dump(d, open(f, "w")); os.replace(f, CONF)
    except OSError: pass
def nom(l): return T.nom(l, LANGUE, tr)
def souvent(): r = reglages(); return {LANGUE, "en", r["autre"], *r["recentes"][:3]}
def cible(de, voulue=None):
    """vers quelle langue traduire : celle de la personne, ou l'autre si le texte est déjà dans la sienne"""
    r = reglages(); return next(l for l in (voulue, LANGUE, r["autre"], "en", "fr") if l and l != de)
def retiens(de, a):
    r = reglages(); garde(autre=a if a != LANGUE else de if de and de in T.vers() else r["autre"], recentes=[l for l in dict.fromkeys([de, a, *r["recentes"]]) if l and l != LANGUE][:6])
def mo(o): return tr("{n} Mo").replace("{n}", str(max(1, round(o / 1e6))))
def installe_moteur(): return subprocess.run(["pkexec", "/usr/local/bin/djet-admin", "interprete"], capture_output=True).returncode == 0
class Choix(Gtk.ComboBoxText):
    """la liste des langues : les récentes d'abord, puis les autres par ordre alphabétique"""
    def __init__(s, codes, auto=False):
        super().__init__(); r = reglages(); N = [l for l in dict.fromkeys([LANGUE, *r["recentes"], "en"]) if l in codes]; auto and s.append("auto", tr("Reconnaître la langue")); [s.append(l, nom(l)) for l in N]; s.append("-", "—"); s.set_row_separator_func(lambda m, i: m[i][1] == "-"); [s.append(l, nom(l)) for l in sorted(set(codes) - set(N), key=lambda l: GLib.utf8_collate_key(nom(l), -1))]; s.set_wrap_width(1); s.set_size_request(220, -1); s.auto = auto
class Langues:
    """ce qu'il faut télécharger avant de traduire, avec un accord et une jauge"""
    def __init__(s, w, boite): s.w = w; s.boite = boite; s.arret = threading.Event(); s.en = False
    def cache(s): s.w.vide(s.boite); s.boite.hide()
    def demande(s, de, a, suite):
        """appelle suite() quand tout est là ; rend vrai si c'est déjà le cas"""
        if s.en: return False
        try: P = T.manque(de, a)
        except T.Erreur as e: s.message(tr(str(e))); return False
        if not T.possible(): s.message(tr("Le processeur de ce PC est trop ancien pour traduire sans Internet.")); return False
        if not T.pret(): s._propose(tr("Ce PC a un processeur ancien : il lui faut un petit moteur en plus, à installer une seule fois."), tr("Installer"), lambda: s._moteur(de, a, suite)); return False
        if not P: s.cache(); return True
        s._propose(tr("{a} → {b} : il faut télécharger {n} une seule fois. Ensuite, tout se passe sans Internet.").replace("{a}", nom(de)).replace("{b}", nom(a)).replace("{n}", mo(T.poids(P))), tr("Télécharger"), lambda: s.va(P, suite)); return False
    def message(s, t, c="alerte"): s.w.vide(s.boite); l = s.w.lab(t, c, True); s.boite.pack_start(l, True, True, 0); s.boite.add(s.w.icone("window-close-symbolic", "Fermer", s.cache)); s.boite.show_all()
    def _propose(s, t, b, f): s.w.vide(s.boite); s.boite.pack_start(s.w.lab(t, None, True), True, True, 0); x = Gtk.Button(label=b, valign=Gtk.Align.CENTER); x.get_style_context().add_class("suggested-action"); x.connect("clicked", lambda _b: f()); s.boite.add(x); s.boite.show_all()
    def _moteur(s, de, a, suite): s.message(tr("Installation en cours…"), "petit"); s.w.fond(installe_moteur, lambda r, e: suite() if r and T.pret() and not T.manque(de, a) else s.demande(de, a, suite) if r else s.message(tr("L'installation n'a pas abouti.")))
    def va(s, P, suite):
        s.en = True; s.arret.clear(); s.w.vide(s.boite); v = V(6); j = Gtk.ProgressBar(); v.add(s.w.lab("Téléchargement des langues…")); v.add(j); s.boite.pack_start(v, True, True, 0); s.boite.add(s.w.icone("process-stop-symbolic", "Arrêter", s.arret.set)); s.boite.show_all()
        def fini(_r, e):
            s.en = False
            if e and str(e) == "arrêt": s.cache()
            elif e: s.message(tr(str(e)) if isinstance(e, T.Erreur) else tr("Le téléchargement n'a pas abouti. Vérifie ta connexion, puis réessaie."))
            else: s.cache(); suite()
        s.w.fond(lambda: T.telecharge(P, lambda f: GLib.idle_add(lambda: j.set_fraction(f) and False), s.arret.is_set), fini)
class Interprete(Fen):
    def __init__(self, texte="", fichiers=(), vers=None):
        super().__init__("L'interprète", 980, 660); self.tour = 0; self.fil = None; self.lecture = None; self.detecte = None; self.arret = threading.Event(); r = reglages()
        h = Gtk.Box(spacing=10); self.b.add(h); self.de = Choix(T.depuis(), True); self.a = Choix(T.vers()); self.de.set_active_id("auto"); self.a.set_active_id(vers or (cible(T.reconnait(texte, souvent())[0]) if texte else r["autre"])); self.de.get_accessible().set_name(tr("Langue du texte")); self.a.get_accessible().set_name(tr("Traduire vers"))
        h.pack_start(self.de, True, True, 0); h.add(self.icone("object-flip-horizontal-symbolic", "Échanger les deux langues", self.echange)); h.pack_start(self.a, True, True, 0); self.de.connect("changed", lambda *_: self.change()); self.a.connect("changed", lambda *_: self.change())
        self.bande = Gtk.Box(spacing=12); self.bande.get_style_context().add_class("carte"); self.bande.set_no_show_all(False); self.b.add(self.bande); self.lang = Langues(self, self.bande)
        g = Gtk.Box(spacing=14, homogeneous=True); self.b.pack_start(g, True, True, 0); self.e = self.zone(g); self.s = self.zone(g, True); self.te, self.ts = self.e.get_buffer(), self.s.get_buffer(); self.te.connect("changed", lambda *_: self.change())
        p = Gtk.Box(spacing=8); self.b.add(p); self.bouton("Traduire un document", self.choisir, p); self.bouton("Traduire l'écran", self.ecran, p); self.etat = self.lab("", "petit"); self.etat.set_ellipsize(Pango.EllipsizeMode.END); p.pack_start(self.etat, True, True, 6); p.add(self.icone("audio-volume-high-symbolic", "Écouter la traduction", self.parler)); p.add(self.icone("edit-copy-symbolic", "Copier la traduction", self.copier)); p.add(self.icone("folder-download-symbolic", "Mes langues", self.langues))
        self.drag_dest_set(Gtk.DestDefaults.ALL, [], Gdk.DragAction.COPY); self.drag_dest_add_uri_targets(); self.connect("drag-data-received", self.depose); self.e.drag_dest_unset(); self.connect("key-press-event", self.touche); self.connect("destroy", lambda *_: (self.arret.set(), self.lang.arret.set(), self.lecture and self.lecture.poll() is None and self.lecture.terminate()))
        GLib.idle_add(lambda: (self.lang.cache(), texte and self.te.set_text(texte), self.e.grab_focus(), fichiers and self.documents(fichiers)) and False)
    def zone(self, g, sortie=False):
        c = V(); c.get_style_context().add_class("cadre"); sortie and c.get_style_context().add_class("sortie"); s = Gtk.ScrolledWindow(); v = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, editable=not sortie, left_margin=6, right_margin=6, top_margin=4, pixels_below_lines=3); v.get_style_context().add_class("traduit"); v.get_accessible().set_name(tr("Traduction") if sortie else tr("Texte à traduire")); s.add(v); c.pack_start(s, True, True, 0); g.add(c); return v
    def touche(self, _w, e):
        if e.keyval == Gdk.KEY_Escape and not self.te.get_text(*self.te.get_bounds(), False): self.destroy(); return True
        if e.state & Gdk.ModifierType.CONTROL_MASK and e.keyval == Gdk.KEY_o: self.choisir(); return True
    def texte(self): return self.te.get_text(*self.te.get_bounds(), False)
    def rendu(self): return self.ts.get_text(*self.ts.get_bounds(), False)
    def change(self):
        self.tour += 1; self.fil and GLib.source_remove(self.fil); self.fil = GLib.timeout_add(380, self.traduire)
    def echange(self):
        de = self.de.get_active_id(); de = self.detecte if de == "auto" else de; a = self.a.get_active_id(); r = self.rendu()
        if not de or a not in T.depuis() or de not in T.vers(): return
        self.de.set_active_id(a); self.a.set_active_id(de); r.strip() and self.te.set_text(r)
    def traduire(self):
        self.fil = None; t = self.texte(); n = self.tour
        if not t.strip(): self.ts.set_text(""); self.etat.set_text(""); self.lang.en or self.lang.cache(); return False
        de = self.de.get_active_id(); a = self.a.get_active_id()
        if de == "auto":
            de, sur = T.reconnait(t, souvent()); self.detecte = de
            if de is None: self.ts.set_text(t); return False
            if de == a and sur > .8: a = cible(de); self.a.set_active_id(a); return False
            self.etat.set_text(tr("Langue reconnue : {l}").replace("{l}", nom(de)) + ".  " + tr("Relis avant d'envoyer : une traduction automatique peut se tromper."))
        else: self.detecte = de; self.etat.set_text(tr("Relis avant d'envoyer : une traduction automatique peut se tromper."))
        if de == a: self.ts.set_text(t); return False
        if not self.lang.demande(de, a, self.change): return False
        self.s.set_opacity(.55)
        def fini(r, e):
            if n != self.tour: return
            self.s.set_opacity(1)
            if e: str(e) != "arrêt" and self.lang.message(tr(str(e)) if isinstance(e, T.Erreur) else tr("Le moteur de traduction s'est arrêté.")); return
            self.ts.set_text(r); self.s.set_direction(Gtk.TextDirection.RTL if T.droite(a) else Gtk.TextDirection.LTR); retiens(de, a)
        self.fond(lambda: X.texte(t, de, a, stop=lambda: n != self.tour), fini); return False
    def parler(self):
        if self.lecture and self.lecture.poll() is None: self.lecture.terminate(); return
        t = self.rendu().strip(); self.lecture = dire(t[:6000], self.a.get_active_id().split("_")[0]) if t else None
    def copier(self): c = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD); c.set_text(self.rendu(), -1); c.store(); self.etat.set_text(tr("Copié."))
    def ecran(self): self.iconify(); GLib.timeout_add(500, lambda: (subprocess.Popen(["djet-interprete", "--ecran"], start_new_session=True), False)[1])
    def langues(self):
        w = Gtk.Dialog(title=tr("Mes langues"), transient_for=self, modal=True); w.get_style_context().add_class("djet"); w.add_button(tr("Fermer"), 0); g = w.get_content_area(); g.set_border_width(16); g.set_spacing(8); g.add(self.lab("Les langues déjà sur ce PC. Tu peux les effacer pour gagner de la place : elles se retéléchargent au besoin.", "petit")); z = V(6); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, min_content_height=260, min_content_width=460); s.add(z); g.add(s)
        def liste():
            self.vide(z); P = T.presentes(); P or z.add(self.lab("Aucune pour l'instant. La première traduction ira chercher ce qu'il faut."))
            for p in P: de, a = p.split("-"); c = self.carte(z); c.pack_start(self.lab(f"{nom('hr') if de == 'hbs' else nom(de)} → {nom(a)}", None, True), True, True, 0); c.add(self.lab(mo(T.taille(p)), "petit", True)); c.add(self.icone("user-trash-symbolic", "Effacer", lambda p=p: (X.ferme(), T.enleve(p), liste())))
            z.show_all()
        liste(); w.show_all(); w.run(); w.destroy()
    # --- les documents
    def depose(self, _w, _c, _x, _y, d, _i, _t): F = [GLib.filename_from_uri(u)[0] for u in d.get_uris() or [] if u.startswith("file://")]; F and self.documents(F)
    def choisir(self):
        from djet_traduit_doc import FORMATS
        F = self.fichiers("Choisir un document", [m for x in FORMATS for m in ("*." + x, "*." + x.upper())]); F and self.documents(F)
    def documents(self, F):
        import djet_traduit_doc as D
        w = Gtk.Dialog(title=tr("Traduire un document"), transient_for=self, modal=True); w.get_style_context().add_class("djet"); g = w.get_content_area(); g.set_border_width(18); g.set_spacing(10); w.set_size_request(560, -1); w.get_action_area().set_visible(False)
        noms = ", ".join(os.path.basename(f) for f in F); l = self.lab(noms, "section", True); l.set_ellipsize(Pango.EllipsizeMode.MIDDLE); l.set_line_wrap(False); g.add(l); h = Gtk.Box(spacing=10); g.add(h); de = Choix(T.depuis(), True); a = Choix(T.vers()); h.add(de); h.add(Gtk.Label(label="→")); h.add(a); bande = Gtk.Box(spacing=12); bande.get_style_context().add_class("carte"); g.add(bande); L = Langues(self, bande); g.add(self.lab("La mise en page est gardée. L'original ne change pas : la traduction va dans un nouveau fichier, à côté.", "petit")); j = Gtk.ProgressBar(no_show_all=True); g.add(j); m = self.lab("", None, True); m.set_no_show_all(True); g.add(m); p = Gtk.Box(spacing=8, halign=Gtk.Align.END); g.add(p); arret = threading.Event(); faits = []; occupe = [False]
        non = self.bouton("Annuler", lambda: (arret.set(), L.arret.set(), w.response(0)), p); oui = self.bouton("Traduire", lambda: va(), p, True); w.connect("delete-event", lambda *_: (arret.set(), L.arret.set()) and False)
        de.set_active_id("auto"); a.set_active_id(self.a.get_active_id())
        def devine(r, e):
            c = r[0] if r else None; c and c in T.depuis() and de.set_active_id(c); c and a.get_active_id() == c and a.set_active_id(cible(c)); verifie()
        def verifie(*_):
            d, v = de.get_active_id(), a.get_active_id(); oui.set_sensitive(d != "auto" and d != v and L.demande(d, v, verifie) and not occupe[0]); d == "auto" and L.cache()
        def va():
            d, v = de.get_active_id(), a.get_active_id(); occupe[0] = True; oui.set_sensitive(False); de.set_sensitive(False); a.set_sensitive(False); j.show(); m.hide(); arret.clear(); retiens(d, v); debut = time.time()
            def avance(n):
                def f(x): GLib.idle_add(lambda: j.set_fraction((n + x) / len(F)) and False)
                return f
            def travail():
                E = []
                for n, f in enumerate(F):
                    try: faits.append(D.document(f, X, d, v, nom(v).lower(), avance(n), arret.is_set))
                    except T.Erreur as e:
                        if str(e) == "arrêt": raise
                        E.append(os.path.basename(f) + " : " + tr(str(e)))
                return E
            def fini(E, e):
                occupe[0] = False; j.hide()
                if arret.is_set(): return
                de.set_sensitive(True); a.set_sensitive(True); m.show()
                if e or E: m.set_text("\n".join(E) if E else tr("Le moteur de traduction s'est arrêté.")); m.get_style_context().add_class("alerte"); oui.set_sensitive(True)
                if faits:
                    if not E: m.set_text(tr("Traduit : {n}").replace("{n}", ", ".join(map(os.path.basename, faits))) + "\n" + tr("Relis avant d'envoyer : une traduction automatique peut se tromper."))
                    self.vide(p); self.bouton("Voir le dossier", lambda: subprocess.Popen(["thunar", faits[-1]], start_new_session=True), p); self.bouton("Fermer", lambda: w.response(0), p); self.bouton("Ouvrir", lambda: (subprocess.Popen(["xdg-open", faits[-1]], start_new_session=True), w.response(0)), p, True); p.show_all()
            self.fond(travail, fini)
        def lis():
            for f in F:
                try: r = T.reconnait(D.echantillon(f), souvent())
                except Exception: r = None
                if r and r[0]: return r
        de.connect("changed", verifie); a.connect("changed", verifie); w.show_all(); L.cache(); oui.set_sensitive(False); self.fond(lis, devine); w.run(); arret.set(); w.destroy()
# --- une petite fenêtre près de la souris, pour un texte sélectionné
class Bulle(Fen):
    def __init__(self, t, vers=None, parle=False):
        super().__init__("L'interprète", 460, 120); self.t = t.strip()[:6000]; self.lecture = None; self.b.set_border_width(16); self.b.set_spacing(10); self.get_style_context().add_class("bulle"); self.set_type_hint(Gdk.WindowTypeHint.UTILITY); self.set_decorated(False); self.set_keep_above(True); self.set_skip_taskbar_hint(True); self.parle = parle; self.voulue = vers; self.pret_a_fermer = False; djet_vol.flotte(self)
        h = Gtk.Box(spacing=8); self.b.add(h); self.qui = self.lab("", "petit", True); h.pack_start(self.qui, True, True, 0); self.a = Choix(T.vers()); h.add(self.a); h.add(self.icone("window-close-symbolic", "Fermer", self.destroy)); self.r = self.lab("", None, True); self.r.set_selectable(True); self.r.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR); self.r.set_max_width_chars(52); self.r.modify_font(Pango.FontDescription.from_string("Inter 13")); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True, max_content_height=360); s.add(self.r); self.b.add(s); self.bande = Gtk.Box(spacing=12); self.bande.get_style_context().add_class("carte"); self.b.add(self.bande); self.lang = Langues(self, self.bande)
        p = Gtk.Box(spacing=8); self.b.add(p); self.bouton("Copier", self.copier, p, True); self.bouton("Écouter", self.parler, p); self.bouton("Ouvrir dans L'interprète", self.grand, p)
        self.de = T.reconnait(self.t, souvent())[0]; self.a.set_active_id(cible(self.de, vers)); self.a.connect("changed", lambda *_: self.va()); self.connect("key-press-event", lambda _w, e: e.keyval == Gdk.KEY_Escape and (self.destroy() or True)); self.connect("destroy", lambda *_: (self.lang.arret.set(), self.lecture and self.lecture.poll() is None and self.lecture.terminate()))
        self.connect("size-allocate", lambda *_: self.place()); GLib.idle_add(lambda: (self.lang.cache(), self.va()) and False)
    def place(self):
        if getattr(self, "pose", None) is None: d = Gdk.Display.get_default(); _s, x, y = d.get_default_seat().get_pointer().get_position(); z = d.get_monitor_at_point(x, y).get_workarea(); self.pose = (x, y, z) if not djet_vol.VOL else (z.x + z.width // 2 - 240, z.y + z.height // 5, z)          # sous Wayland, personne ne sait où est la souris
        x, y, z = self.pose; w, h = self.get_size(); self.move(max(z.x + 8, min(x + 12, z.x + z.width - w - 8)), max(z.y + 8, min(y + 16, z.y + z.height - h - 8)))
    def va(self):
        a = self.a.get_active_id(); de = self.de
        if not de: self.r.set_text(tr("Je ne reconnais pas de texte à traduire.")); return
        self.qui.set_text(f"{nom(de)} → {nom(a)}")
        if de == a: self.r.set_text(self.t); return
        if not self.lang.demande(de, a, self.va): self.r.set_text(self.t); return
        def fini(r, e): self.r.set_text(r if not e else tr(str(e)) if isinstance(e, T.Erreur) else tr("Le moteur de traduction s'est arrêté.")); e or retiens(de, a); self.parle and not e and self.parler(); self.parle = False; self.resize(460, 60)
        self.r.set_text("…"); self.fond(lambda: X.texte(self.t, de, a), fini)
    def copier(self): c = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD); c.set_text(self.r.get_text(), -1); c.store(); self.destroy()
    def parler(self):
        if self.lecture and self.lecture.poll() is None: self.lecture.terminate(); return
        self.lecture = dire(self.r.get_text()[:6000], self.a.get_active_id().split("_")[0])
    def grand(self): f = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, dir=os.environ.get("XDG_RUNTIME_DIR"), encoding="utf8"); f.write(self.t); f.close(); subprocess.Popen(["djet-interprete", "--vers", self.a.get_active_id(), "--lire", f.name], start_new_session=True); self.destroy()
# --- l'écran figé : on entoure une zone, la traduction s'écrit par-dessus
def photo(g): from gi.repository import GdkPixbuf; l = GdkPixbuf.PixbufLoader(); l.write(djet_vol.photo((g.x, g.y, g.width, g.height)) or b""); l.close(); return l.get_pixbuf()
class Ecran(Gtk.Window):
    def __init__(self, vers=None):
        super().__init__(type=Gtk.WindowType.TOPLEVEL, title=tr("L'interprète")); self.vers = vers; self.z = None; self.B = None; self.dep = None; self.info = tr("Entoure ce que tu veux traduire. Échap pour quitter."); self.occupe = False; d = Gdk.Display.get_default(); _s, x, y = d.get_default_seat().get_pointer().get_position(); m = d.get_monitor_at_point(x, y); self.g = m.get_geometry(); self.k = m.get_scale_factor()
        self.pb = Gdk.pixbuf_get_from_window(Gdk.get_default_root_window(), self.g.x, self.g.y, self.g.width, self.g.height) if not djet_vol.VOL else photo(self.g); djet_vol.flotte(self, "seul", plein=True); self.set_decorated(False); self.set_keep_above(True); self.set_skip_taskbar_hint(True); self.move(self.g.x, self.g.y); self.set_default_size(self.g.width, self.g.height); self.get_style_context().add_class("djet"); djet_vol.VOL or self.fullscreen()
        o = Gtk.Overlay(); self.add(o); self.a = Gtk.DrawingArea(); self.a.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK); o.add(self.a); self.a.get_accessible().set_name(self.info); self.fx = Gtk.Fixed(); o.add_overlay(self.fx); o.set_overlay_pass_through(self.fx, True)
        self.p = Gtk.Box(spacing=8); self.p.get_style_context().add_class("carte"); self.p.get_style_context().add_class("flottant"); self.ch = Choix(T.vers()); self.p.add(self.ch); self.w = Outils(self); self.w.bouton("Copier", self.copier, self.p, True); self.w.bouton("Recommencer", self.encore, self.p); self.w.bouton("Fermer", self.destroy, self.p); self.fx.put(self.p, 0, 0); self.bande = Gtk.Box(spacing=12); self.bande.get_style_context().add_class("carte"); self.bande.get_style_context().add_class("flottant"); self.bande.set_size_request(560, -1); self.fx.put(self.bande, 0, 0); self.lang = Langues(self.w, self.bande)
        self.a.connect("draw", self.peint); self.a.connect("button-press-event", self.appuie); self.a.connect("motion-notify-event", self.bouge); self.a.connect("button-release-event", self.lache); self.connect("key-press-event", lambda _w, e: e.keyval == Gdk.KEY_Escape and (self.destroy() or True)); self.connect("destroy", Gtk.main_quit); self.ch.connect("changed", lambda *_: self.B and self.traduit()); self.connect("realize", lambda *_: self.a.get_window() and self.a.get_window().set_cursor(Gdk.Cursor.new_from_name(d, "crosshair")))
        self.connect("map", lambda *_: (self.p.hide(), self.lang.cache(), self.a.get_window().set_cursor(Gdk.Cursor.new_from_name(d, "crosshair"))) and None)
    def appuie(self, _a, e):
        if e.button == 1 and not self.occupe and self.B is None: self.dep = (e.x, e.y); self.z = None
    def bouge(self, _a, e):
        if self.dep: x, y = self.dep; self.z = (min(x, e.x), min(y, e.y), abs(e.x - x), abs(e.y - y)); self.a.queue_draw()
    def lache(self, _a, e):
        if not self.dep: return
        self.bouge(_a, e); self.dep = None
        if not self.z or self.z[2] < 12 or self.z[3] < 8: self.z = (0, 0, self.g.width, self.g.height)       # un simple clic : tout l'écran
        self.lit()
    def encore(self): self.z = self.B = None; self.p.hide(); self.lang.cache(); self.info = tr("Entoure ce que tu veux traduire. Échap pour quitter."); self.a.queue_draw()
    def lit(self):
        import djet_traduit_pdf as P
        import numpy as np
        self.occupe = True; self.info = tr("Je lis…"); self.a.queue_draw(); k = self.pb.get_width() / self.g.width; x, y, w, h = (int(v * k) for v in self.z); w = min(w, self.pb.get_width() - x); h = min(h, self.pb.get_height() - y); q = self.pb.new_subpixbuf(x, y, w, h); f = 1 if max(w, h) > 2600 else 2 if max(w, h) > 900 else 3
        def travail():
            with tempfile.TemporaryDirectory(prefix="interprete-", dir=os.environ.get("XDG_RUNTIME_DIR")) as d:
                b = np.frombuffer(q.read_pixel_bytes().get_data(), np.uint8); s = q.get_rowstride(); n = q.get_n_channels(); a = np.stack([b[i * s:i * s + w * n] for i in range(h)]).reshape(h, w, n)[:, :, :3]; from PIL import Image
                im = Image.fromarray(a).convert("L"); im = Image.eval(im, lambda v: 255 - v) if np.median(np.asarray(im)) < 110 else im; im.resize((w * f, h * f), Image.LANCZOS).save(d + "/z.png"); La = P.liseurs(); mien = [P.LUES[l] for l in dict.fromkeys(("en", LANGUE, *souvent())) if P.LUES.get(l) in La + ["ara"]][:3] or La[:3]; B = P.lignes_image(d + "/z.png", mien, 96 * f); de, sur = T.reconnait(" ".join(b["texte"] for b in B), souvent())
                if (de in P.LUES and P.LUES[de] not in mien) or not B or sur < .5:
                    B2 = P.lignes_image(d + "/z.png", [P.LUES[de]] if de in P.LUES and sur >= .5 else La + (["ara"] if P.liseurs("ar") == ["ara"] else []), 96 * f); d2 = T.reconnait(" ".join(b["texte"] for b in B2), souvent())
                    if B2 and (not B or d2[1] >= sur): B, de = B2, d2[0]
            for b in B: b["c"], b["papier"] = P.teintes(a, {c: max(0, int(b[c] / f)) for c in ("x", "y", "x2", "y2")}); [b.__setitem__(c, b[c] / f / k + (self.z[0] if c in ("x", "x2") else self.z[1] if c in ("y", "y2") else 0)) for c in ("x", "y", "x2", "y2", "h")]; b["cadres"] = [tuple(v / f / k + self.z[i % 2] for i, v in enumerate(r)) for r in b["cadres"]]
            return B, de
        def fini(r, e):
            self.occupe = False
            if e or not r[0] or not r[1]: self.info = tr("Je ne vois pas de texte ici. Recommence en entourant plus large."); self.B = None; self.a.queue_draw(); return
            self.B, self.de = r; self.ch.set_active_id(cible(self.de, self.vers)); self.traduit()
        self.w.fond(travail, fini)
    def traduit(self):
        a = self.ch.get_active_id(); x, y, w, h = self.z; self.p.show_all(); r = self.p.get_preferred_size()[1]; H = self.g.height; yp = y + h + 8 if y + h + 8 + r.height < H - 8 else max(8, y - r.height - 8) if y > r.height + 16 else H - r.height - 16; self.fx.move(self.p, int(max(8, min(x, self.g.width - r.width - 8))), int(yp)); self.fx.move(self.bande, int(max(8, min(x, self.g.width - 580))), int(yp - 90 if yp > 200 else yp + r.height + 8))
        if self.de == a or not self.lang.demande(self.de, a, self.traduit): self.info = ""; self.a.queue_draw(); return
        self.info = tr("Je traduis…"); self.a.queue_draw(); self.occupe = True
        def fini(R, e):
            self.occupe = False; self.info = ""
            if e: self.lang.message(tr(str(e)) if isinstance(e, T.Erreur) else tr("Le moteur de traduction s'est arrêté."))
            else: retiens(self.de, a); [b.__setitem__("trad", t) for b, t in zip(self.B, R)]
            self.sens = T.droite(a); self.a.queue_draw()
        B = self.B; self.w.fond(lambda: X.traduis([b["texte"] for b in B], self.de, a), fini)
    def copier(self): c = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD); c.set_text("\n".join(b.get("trad", b["texte"]) for b in self.B or []), -1); c.store(); self.destroy()
    def peint(self, a, x):
        W, H = a.get_allocated_width(), a.get_allocated_height(); k = self.pb.get_width() / self.g.width; x.save(); x.scale(1 / k, 1 / k); Gdk.cairo_set_source_pixbuf(x, self.pb, 0, 0); x.paint(); x.restore(); x.set_source_rgba(.03, .04, .12, .5); x.rectangle(0, 0, W, H)
        if self.z: x.rectangle(*self.z)
        x.set_fill_rule(1); x.fill(); x.set_fill_rule(0)
        if self.z: x.set_source_rgb(.13, .83, .93); x.set_line_width(2); x.rectangle(*self.z); x.stroke()
        for b in self.B or []:
            if "trad" not in b: continue
            x.set_source_rgb(*b["papier"]); [(x.rectangle(u - 3, v - 2, u2 - u + 6, v2 - v + 4), x.fill()) for u, v, u2, v2 in b["cadres"]]
        for b in self.B or []:
            if "trad" in b: self.ecrit(x, b)
        if self.info:
            l = a.create_pango_layout(self.info); l.set_font_description(Pango.FontDescription.from_string("Inter 14")); w, h = l.get_pixel_size(); X_, Y_ = (W - w) / 2, 40; x.set_source_rgba(.05, .07, .2, .94); self.rond(x, X_ - 20, Y_ - 12, w + 40, h + 24, 16); x.fill(); x.set_source_rgb(.95, .97, 1); x.move_to(X_, Y_); PangoCairo.show_layout(x, l)
    def rond(self, x, a, b, w, h, r): x.new_sub_path(); x.arc(a + w - r, b + r, r, -1.571, 0); x.arc(a + w - r, b + h - r, r, 0, 1.571); x.arc(a + r, b + h - r, r, 1.571, 3.142); x.arc(a + r, b + r, r, 3.142, 4.712); x.close_path()
    def ecrit(self, x, b):
        l = self.a.create_pango_layout(b["trad"]); w, h = b["x2"] - b["x"] + 6, b["y2"] - b["y"]; libre = min([c["x"] - 6 for c in self.B if c is not b and c["x"] >= b["x2"] and c["y"] < b["y2"] and c["y2"] > b["y"]] + [self.z[0] + self.z[2]]) - b["x"]; large = max(w, min(libre, w * 1.7)) if b["lignes"] == 1 else w; bas = min([c["y"] - 1 for c in self.B if c is not b and c["y"] >= b["y2"] - 1 and c["x"] < b["x2"] and c["x2"] > b["x"]] + [self.g.height]); haut = max(h + 3, min(bas - b["y"], h * 1.25)); l.set_width(int(large * Pango.SCALE)); l.set_wrap(Pango.WrapMode.WORD_CHAR); t = b["h"] * .98
        while True:
            f = Pango.FontDescription.from_string("Inter, Noto Sans"); f.set_absolute_size(t * Pango.SCALE); l.set_font_description(f); lo, r = l.get_pixel_size()
            if r <= haut or t < 8: break
            t *= .94
        x.set_source_rgb(*b["papier"]); x.rectangle(b["x"] - 3, b["y"] - 2, max(lo, 1) + 6 if not self.sens else w, max(r, h) + 4); x.fill(); x.set_source_rgb(*b["c"]); x.move_to(b["x"] + (w - large if self.sens else 0), b["y"] + max(0, (h - r) / 2) if b["lignes"] == 1 else b["y"]); PangoCairo.show_layout(x, l)
class Outils:
    """les petits gestes de Fen, pour une fenêtre qui n'en est pas une"""
    lab, bouton, icone, vide, fond = Fen.lab, Fen.bouton, Fen.icone, Fen.vide, Fen.fond
    def __init__(s, w): s.w = w
def selection():
    """le texte surligné à l'instant (moins d'une minute), sinon rien : une vieille sélection ne doit pas surprendre"""
    if djet_vol.VOL: q = djet_vol.demande("choix"); t = djet_vol.colle(True) if q is not None and q < 60 else ""; return t if t and T.lettres(t) else None
    c = Gtk.Clipboard.get(Gdk.SELECTION_PRIMARY); t = c.wait_for_text()
    if not t or not T.lettres(t): return None
    d = c.wait_for_contents(Gdk.atom_intern("TIMESTAMP", False))
    try: import gi; gi.require_version("GdkX11", "3.0"); from gi.repository import GdkX11; quand = int.from_bytes(d.get_data()[:4], sys.byteorder)
    except (AttributeError, ValueError, ImportError): return None
    a = Gtk.Invisible(); a.add_events(Gdk.EventMask.PROPERTY_CHANGE_MASK); a.realize(); ici = GdkX11.x11_get_server_time(a.get_window()); return t if 0 <= (ici - quand) % (1 << 32) < 60000 else None
def principal(a):
    vers = None; parle = False; F = []; t = None; mode = None
    while a:
        x = a.pop(0)
        if x == "--vers" and a: vers = a.pop(0)
        elif x == "--texte" and a: t = a.pop(0); mode = mode or "bulle"
        elif x == "--lire" and a:
            f = a.pop(0); mode = "grand"
            try: t = open(f, encoding="utf8").read(); f.startswith(os.environ.get("XDG_RUNTIME_DIR", "\0")) and os.unlink(f)
            except OSError: t = ""
        elif x == "--dire": parle = True
        elif x == "--ecran": mode = "ecran"
        elif x == "--ici": mode = "ici"
        elif not x.startswith("-"): F.append(os.path.abspath(x))
    vers = vers if vers in T.vers() else None; couleurs(PLUS)
    if mode == "ici": t = selection(); mode = "bulle" if t else "ecran"
    if mode == "ecran": w = Ecran(vers)
    elif mode == "bulle": w = Bulle(t, vers, parle)
    else: w = Interprete(t or "", [f for f in F if os.path.isfile(f)], vers)
    w.show_all(); Gtk.main(); X.ferme()
