"""Les fenêtres de La clef : la liste, la fiche, et la petite fenêtre qui écrit à ta place."""
import ctypes, datetime as D, json, os, re, socket, subprocess, threading, time
import djet_clavier, djet_clef as K
from djet_clef import Clef, Erreur, Mauvais
from djet_clef_page import Guetteur
from djet_fen import Gtk, GLib, Gdk, V, Fen, couleurs, tr, teintes
from djet_langue import CODE, date_dite
import gi; gi.require_version("PangoCairo", "1.0"); from gi.repository import Gio, GdkPixbuf, Pango, PangoCairo
RUN = os.environ.get("XDG_RUNTIME_DIR") or f"/tmp/djet-{os.getuid()}"; PRISE = RUN + "/djet-clef.prise"; PAUSE = RUN + "/djet-clef.clipman"
CSS = b""".rang { border-radius: 10px; padding: 7px 10px; margin: 1px 0; } .djet list { background: transparent; } .djet row.rang:selected { background: rgba(47,111,228,.55); } .djet row.rang:hover:not(:selected) { background: rgba(255,255,255,.05); } .djet .nom { font-weight: bold; } .djet .champ { font-size: 12px; color: #8f9bd0; } .djet .valeur { font-size: 15px; } .djet .secret { font-family: "DejaVu Sans Mono", monospace; font-size: 15px; } .djet .code { font-family: "DejaVu Sans Mono", monospace; font-size: 25px; font-weight: bold; color: #7dd3fc; } .djet .code.fin { color: #fbbf24; } .djet .danger { color: #fb7185; font-weight: bold; }
.djet .avis { background: rgba(251,191,36,.10); border: 1px solid rgba(251,191,36,.35); border-radius: 10px; padding: 7px 12px; } .djet .sain { background: rgba(74,222,128,.10); border: 1px solid rgba(74,222,128,.32); border-radius: 10px; padding: 7px 12px; } .djet .faux { background: rgba(251,113,133,.12); border: 1px solid rgba(251,113,133,.45); border-radius: 10px; padding: 7px 12px; }
.djet button.lien { padding: 0; min-height: 0; border: none; background: transparent; box-shadow: none; } .djet button.lien:hover label { color: #67e8f9; } .djet levelbar trough { background: transparent; border: none; padding: 0; } .djet levelbar block { min-height: 6px; border-radius: 3px; border: none; } .djet levelbar block.empty { background: rgba(255,255,255,.10); } .djet levelbar block.f1 { background: #fb7185; } .djet levelbar block.f2 { background: #fbbf24; } .djet levelbar block.f3 { background: #38bdf8; } .djet levelbar block.f4 { background: #4ade80; }"""
TEINTES = ("#e11d74", "#7c3aed", "#2563eb", "#0891b2", "#059669", "#b45309", "#dc2626", "#4f46e5"); FORCE = ("Deviné tout de suite", "Faible", "Moyen", "Solide", "Très solide")
def previens(t, d=""): subprocess.Popen(["notify-send", "-a", "DjetOS", "-i", "djet-clef", "-h", "string:x-canonical-private-synchronous:clef", tr(t), d], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
def xdo(*a, entree=None): return subprocess.run(["xdotool", *a], input=entree, capture_output=True, text=True, timeout=30).stdout.strip()
# --- le presse-papiers, sans laisser de trace
class _Cible(ctypes.Structure): _fields_ = [("nom", ctypes.c_char_p), ("drapeaux", ctypes.c_uint), ("info", ctypes.c_uint)]
class Presse:
    """copie un secret : l'historique du bureau est mis en pause, les autres appareils sont prévenus de ne pas le prendre, et tout s'efface"""
    def __init__(s):
        s.g = ctypes.CDLL("libgtk-3.so.0"); g = s.g; P = ctypes.c_void_p; g.gdk_atom_intern.restype = P; g.gdk_atom_intern.argtypes = [ctypes.c_char_p, ctypes.c_int]; g.gtk_clipboard_get.restype = P; g.gtk_clipboard_get.argtypes = [P]
        s.DON, s.VIDE = ctypes.CFUNCTYPE(None, P, P, ctypes.c_uint, P), ctypes.CFUNCTYPE(None, P, P); g.gtk_clipboard_set_with_data.argtypes = [P, ctypes.POINTER(_Cible), ctypes.c_uint, s.DON, s.VIDE, P]; g.gtk_selection_data_set_text.argtypes = [P, ctypes.c_char_p, ctypes.c_int]; g.gtk_selection_data_set.argtypes = [P, P, ctypes.c_int, ctypes.c_char_p, ctypes.c_int]; g.gtk_clipboard_clear.argtypes = [P]
        s.c = g.gtk_clipboard_get(g.gdk_atom_intern(b"CLIPBOARD", 0)); s.a_nous = False; s.minuterie = 0; s.texte = b""; s.don, s.vide = s.DON(s._donne), s.VIDE(s._perdu); s.cibles = (_Cible * 4)(_Cible(b"UTF8_STRING", 0, 0), _Cible(b"text/plain;charset=utf-8", 0, 0), _Cible(b"STRING", 0, 0), _Cible(b"x-kde-passwordManagerHint", 0, 1))
        os.path.exists(PAUSE) and s.historique(True)      # laissé en pause par un arrêt brutal
    def _donne(s, _c, d, info, _u): s.g.gtk_selection_data_set(d, s.g.gdk_atom_intern(b"x-kde-passwordManagerHint", 0), 8, b"secret", 6) if info else s.g.gtk_selection_data_set_text(d, s.texte, len(s.texte))
    def _perdu(s, *_): s.a_nous = False
    def historique(s, marche):
        X = ["xfconf-query", "-c", "xfce4-panel", "-p", "/plugins/clipman/tweaks/inhibit"]; muet = dict(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if not marche:
            if subprocess.run(X, capture_output=True, text=True).stdout.strip() == "true": return      # déjà en pause, par choix
            open(PAUSE, "w").close(); subprocess.run([*X, "-n", "-t", "bool", "-s", "true"], **muet)
        elif os.path.exists(PAUSE): subprocess.run([*X, "-n", "-t", "bool", "-s", "false"], **muet); os.unlink(PAUSE)
    def copie(s, t, secondes):
        s.historique(False); s.texte = t.encode(); s.a_nous = False; s.g.gtk_clipboard_set_with_data(s.c, s.cibles, 4, s.don, s.vide, None); s.a_nous = True
        s.minuterie and GLib.source_remove(s.minuterie); s.minuterie = GLib.timeout_add_seconds(secondes, s.efface)
    def efface(s, *_):
        if s.minuterie: GLib.source_remove(s.minuterie) if GLib.main_current_source() is None or GLib.main_current_source().get_id() != s.minuterie else None; s.minuterie = 0
        if s.a_nous: s.g.gtk_clipboard_clear(s.c)
        s.texte = b""; GLib.timeout_add(600, lambda: (s.historique(True), False)[1]) if os.path.exists(PAUSE) else None; return False
# --- la fenêtre où l'on était
GUET = Guetteur()
def page(titre):
    """(adresse de la page affichée, le curseur est-il dans une case de mot de passe) ; (None, None, "") si le navigateur ne répond pas"""
    return GUET.demande(titre)
class Cible:
    def __init__(s):
        s.w = xdo("getactivewindow"); s.titre = xdo("getwindowname", s.w) if s.w else ""; s.url, s.mdp, s.case, s.lue = "", None, "", False
    def logiciel(s):
        try: return open(f"/proc/{int(xdo('getwindowpid', s.w))}/comm").read()
        except (OSError, ValueError): return ""
    def lit(s):
        t = time.time()
        for i in range(3 if s.titre else 0):          # à la première question, un navigateur met parfois un instant à répondre
            s.url, s.mdp, s.case = page(s.titre)
            if s.url or time.time() - t > 3: break
            time.sleep(.25)
        s.url = s.url or ""; s.web = s.logiciel().startswith("epiphany"); s.lue = True
    def la(s): return bool(s.w) and xdo("getactivewindow") == s.w
    def site(s): return K.hote(s.url) if s.url.startswith(("http://", "https://")) else ""
    def revient(s):
        subprocess.run(["xdotool", "windowactivate", "--sync", s.w], timeout=6, capture_output=True); time.sleep(.12)
        if not s.la(): raise Erreur("La fenêtre a changé : rien n'a été écrit.")
        if s.web and not s.url: raise Erreur("La page n'est pas encore prête : attends un instant, puis refais Windows + K.")
        for i in range(5 if s.url else 0):
            u, s.mdp, s.case = page(xdo("getwindowname", s.w))
            if u and K.hote(u) != K.hote(s.url): raise Erreur("La page a changé : rien n'a été écrit.")
            if s.mdp is not None: break
            time.sleep(.15)
        if s.url and s.mdp not in (True, False): raise Erreur("Clique d'abord dans la case à remplir, puis refais Windows + K.")
    def tape(s, t):
        if not s.la(): raise Erreur("La fenêtre a changé : je me suis arrêté.")
        djet_clavier.tape(t)
    def ecrit(s, f, quoi):
        """quoi : tout, mdp ou code"""
        djet_clavier.pareil(); s.revient()
        if quoi == "code": return s.tape(K.code(K.lit_otp(f["otp"]))[0])
        if quoi == "tout" and f["nom"] and s.mdp is not True:
            s.tape(f["nom"])
            if not f["mdp"]: return
            time.sleep(.3); xdo("key", "--clearmodifiers", "Tab"); time.sleep(.3)
            if s.url or s.mdp is not None:  # le navigateur dit où est le curseur : on n'écrit le mot de passe que dans une vraie case de mot de passe
                for _ in range(6):
                    fin = time.time() + 7       # un PC lent peut mettre plusieurs secondes : surtout ne pas refaire Tab, les deux arriveraient
                    while True:
                        _u, r, ou = page(xdo("getwindowname", s.w))
                        if (r is not None and ou != s.case) or time.time() > fin: break
                        time.sleep(.1)
                    if r != "autre" or ou == s.case: break
                    s.case = ou; xdo("key", "--clearmodifiers", "Tab")      # un lien « oublié ? », un bouton : la case est plus loin
                if r is not True: raise Erreur("Pas de case de mot de passe ici : je n'ai écrit que l'identifiant. Sur la page suivante, refais Windows + K.")
        if f["mdp"]: s.tape(f["mdp"])
def rond(t, d=34):
    a = Gtk.DrawingArea(valign=Gtk.Align.CENTER); a.set_size_request(d, d); c = Gdk.RGBA(); c.parse(TEINTES[sum(map(ord, t)) % len(TEINTES)]); l = (re.findall(r"\w", t) or ["?"])[0].upper()
    def trace(_w, x):
        x.set_source_rgb(c.red, c.green, c.blue); r = d * .28; x.new_sub_path()
        for i, (cx, cy) in enumerate(((d - r, r), (d - r, d - r), (r, d - r), (r, r))): x.arc(cx, cy, r, (i - 1) * 1.5708, i * 1.5708)
        x.fill(); x.set_source_rgb(1, 1, 1); p = a.create_pango_layout(l); p.set_font_description(Pango.FontDescription(f"Inter Bold {d * .36:.0f}")); w, h = p.get_pixel_size(); x.move_to((d - w) / 2, (d - h) / 2)
        PangoCairo.show_layout(x, p)
    a.connect("draw", trace); return a
class Jauge(Gtk.Box):
    """la solidité, avec des mots et pas seulement une couleur"""
    def __init__(s, infos=lambda: ()):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=4); s.infos = infos; s.n = Gtk.LevelBar(mode=Gtk.LevelBarMode.DISCRETE, max_value=4)
        for i in ("low", "high", "full"): s.n.remove_offset_value(i)
        for i in range(1, 5): s.n.add_offset_value(f"f{i}", i)
        s.t = Gtk.Label(xalign=0, wrap=True); s.t.get_style_context().add_class("petit"); s.add(s.n); s.add(s.t)
    def juge(s, m):
        f = K.force(m, s.infos()); s.n.set_value(max(1, f) if m else 0)
        s.t.set_text(tr(FORCE[f]) if m else "")
def saisie(cache=True, indice=""):
    e = Gtk.Entry(visibility=not cache, placeholder_text=tr(indice) if indice else None); e.get_accessible().set_name(tr(indice) if indice else "")
    if cache:
        e.set_input_purpose(Gtk.InputPurpose.PASSWORD); e.set_icon_from_icon_name(1, "view-reveal-symbolic"); e.set_icon_tooltip_text(1, tr("Montrer ou cacher"))
        def oeil(*_): v = not e.get_visibility(); e.set_visibility(v); e.set_icon_from_icon_name(1, "view-conceal-symbolic" if v else "view-reveal-symbolic")
        e.connect("icon-press", oeil)
    return e
class Coeur:
    """la clef ouverte, partagée par les deux fenêtres ; se referme toute seule"""
    def __init__(s): s.c = Clef(); s.r = K.reglages(); s.presse = Presse(); s.vu = time.monotonic(); s.fins = []; GLib.timeout_add_seconds(5, s.veille); s.ecoute()
    def touche(s): s.vu = time.monotonic()
    def veille(s):
        if s.c.ouverte and time.monotonic() - s.vu > s.r["minutes"] * 60: s.ferme()
        return True
    def ferme(s, *_):
        s.presse.efface()
        if s.c.ouverte: s.c.fermer(); [f() for f in s.fins]
    def ecoute(s):
        N = Gio.DBusSignalFlags.NONE; f = lambda c, e, p, i, n, v: v.unpack()[0] and s.ferme()
        try:
            s.b1 = Gio.bus_get_sync(Gio.BusType.SESSION); [s.b1.signal_subscribe(None, n, "ActiveChanged", None, None, N, f) for n in ("org.xfce.ScreenSaver", "org.freedesktop.ScreenSaver")]
            s.b2 = Gio.bus_get_sync(Gio.BusType.SYSTEM); s.b2.signal_subscribe("org.freedesktop.login1", "org.freedesktop.login1.Manager", "PrepareForSleep", None, None, N, f)
        except GLib.Error: pass
# --- la grande fenêtre
class Fenetre(Fen):
    def __init__(self, k):
        super().__init__("La clef", 900, 640); self.disconnect_by_func(Gtk.main_quit); self.k = k; self.c = k.c; self.id = None; self.vue = "tout"; self.montre_mdp = False; self.occupe = False; self.defauts = {}; self.fuites = {}; self.b.set_spacing(10); k.fins.append(self.affiche)
        self.connect("key-press-event", self.clavier); self.connect("button-press-event", lambda *_: k.touche()); self.connect("delete-event", self.cache); GLib.timeout_add(500, self.tictac); self.affiche()
    def cache(self, *_):
        self.hide()
        if not self.c.ouverte: Gtk.main_quit()
        else: previens("La clef reste ouverte", tr("Elle se referme seule après {n} minutes sans servir. Windows + K écrit à ta place.").format(n=self.k.r["minutes"]))
        return True
    def clavier(self, _w, e):
        self.k.touche(); c = e.state & Gdk.ModifierType.CONTROL_MASK; n = Gdk.keyval_name(e.keyval).lower()
        if not self.c.ouverte: return False
        if c and n == "f": self.q.grab_focus(); return True
        if c and n == "n": self.edite(); return True
        if c and n == "l": self.k.ferme(); return True
        if c and n == "b" and self.id: self.copie("nom"); return True
        if c and n == "t" and self.id: self.copie("otp"); return True
        if c and n == "c" and self.id and not isinstance(self.get_focus(), (Gtk.Entry, Gtk.Label, Gtk.TextView)): self.copie("mdp"); return True
        return False
    def affiche(self):
        self.vide(self.b); self.detail = None; self.codes = []
        if not self.c.ouverte: self.id = None; self.vue = "tout"; self.montre_mdp = False
        (self.dedans if self.c.ouverte else self.porte if self.c.existe else self.premiere)(); self.b.show_all()
    # --- dehors
    def porte(self):
        z = V(14); z.set_valign(Gtk.Align.CENTER); z.set_halign(Gtk.Align.CENTER); z.set_size_request(400, -1); self.b.pack_start(z, True, True, 0); z.add(Gtk.Image(icon_name="djet-clef", pixel_size=88)); z.add(self.lab("La clef est fermée", "grand", x=.5)); e = saisie(indice="Ton mot de passe principal"); e.get_style_context().add_class("grand"); z.add(e); m = self.lab("", "alerte", x=.5); b = self.bouton("Ouvrir", lambda: ouvre(), fort=True); b.set_halign(Gtk.Align.CENTER); z.add(b); z.add(m)
        def ouvre():
            t = e.get_text()
            if not t or self.occupe: return
            self.occupe = True; z.set_sensitive(False); m.set_text(tr("J'ouvre…"))
            def fini(_r, x):
                self.occupe = False; z.set_sensitive(True)
                if x: m.set_text(tr(str(x) if isinstance(x, Erreur) else "Impossible d'ouvrir la clef.")); e.grab_focus(); return
                self.k.touche(); self.affiche()
            self.fond(lambda: self.c.ouvrir(t), fini)
        e.connect("activate", lambda *_: ouvre()); GLib.idle_add(lambda: (e.grab_focus(), False)[1])
        if os.path.exists(self.c.f + ".avant"): z.set_tooltip_text(self.c.f)
    def premiere(self):
        z = V(12); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); s.add(z); z.set_halign(Gtk.Align.CENTER); z.set_valign(Gtk.Align.CENTER); z.set_size_request(560, -1); self.b.pack_start(s, True, True, 0); z.add(Gtk.Image(icon_name="djet-clef", pixel_size=80)); z.add(self.lab("Un seul mot de passe à retenir", "grand", x=.5))
        z.add(self.lab("La clef retient tous les autres, les invente et les écrit à ta place. Ils restent chiffrés sur ton PC, dans un fichier que d'autres logiciels savent ouvrir.", "petit", x=.5)); z.get_children()[-1].set_justify(Gtk.Justification.CENTER); a, b = saisie(), saisie(); a.get_accessible().set_name(tr("Ton mot de passe principal")); b.get_accessible().set_name(tr("Encore une fois")); j = Jauge(); m = self.lab("", "alerte"); [(z.add(self.lab(t, "champ")) if t else None, z.add(x)) for t, x in (("Ton mot de passe principal", a), ("", j), ("Encore une fois", b), ("", m))]; z.set_spacing(7); a.connect("changed", lambda *_: j.juge(a.get_text()))
        def propose(): p = K.phrase(); a.set_text(p); b.set_text(""); a.get_visibility() or a.emit("icon-press", 1, None); m.set_text(tr("Écris cette phrase sur un papier, puis recopie-la dessous."))
        h = Gtk.Box(spacing=8); z.add(h); go = self.bouton("Créer ma clef", lambda: cree(), h, True); self.bouton("Proposer une phrase", propose, h); self.bouton("J'ai déjà un fichier KeePass", self.adopte, h); z.add(self.lab("Personne ne peut retrouver ce mot de passe, ni toi, ni nous. Note-le sur un papier et range-le chez toi.", "alerte"))
        def cree():
            t = a.get_text()
            if t != b.get_text(): m.set_text(tr("Les deux ne sont pas pareils.")); return
            z.set_sensitive(False)
            def fini(_r, x):
                z.set_sensitive(True)
                if x: m.set_text(tr(str(x) if isinstance(x, Erreur) else "Impossible de créer la clef ici.")); return
                self.k.touche(); self.affiche()
            self.fond(lambda: self.c.creer(t), fini)
        b.connect("activate", lambda *_: go.clicked()); GLib.idle_add(lambda: (a.grab_focus(), False)[1])
    def adopte(self, f=None):
        f = f or next(iter(self.fichiers("Choisir ton fichier KeePass", ("*.kdbx",), False)), None)
        if f: self.k.r = K.reglages(chemin=os.path.abspath(f)); self.k.ferme(); self.c.f = self.k.r["chemin"]; self.affiche()
    # --- dedans
    def dedans(self):
        h = Gtk.Box(spacing=8); self.b.add(h); self.q = Gtk.SearchEntry(placeholder_text=tr("Chercher un site, un nom…")); self.q.get_accessible().set_name(tr("Chercher un site, un nom…")); h.pack_start(self.q, True, True, 0); self.q.connect("changed", lambda *_: self.remplit()); self.bouton("Ajouter", self.edite, h, True)
        m = Gtk.Menu()
        for t, f in (("Faire entrer des mots de passe…", self.importe), ("Vérifier mes mots de passe", self.verifie), ("Ma feuille de secours", self.feuille), (None, None), ("Corbeille", lambda: self.va("jetes")), ("Changer le mot de passe principal", self.change), ("Réglages", self.reglages)):
            i = Gtk.MenuItem(label=tr(t)) if t else Gtk.SeparatorMenuItem(); t and i.connect("activate", lambda _w, f=f: f()); m.append(i)
        m.show_all(); g = Gtk.MenuButton(popup=m, image=Gtk.Image(icon_name="open-menu-symbolic")); g.set_tooltip_text(tr("Autres actions")); g.get_accessible().set_name(tr("Autres actions")); h.add(g); h.add(self.icone("system-lock-screen-symbolic", "Refermer la clef", self.k.ferme))
        self.bandeau = V(0); self.b.add(self.bandeau); p = Gtk.Box(spacing=16); self.b.pack_start(p, True, True, 0); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); s.set_size_request(310, -1); self.gauche = s; self.l = Gtk.ListBox(); s.add(self.l); s.show_all(); s.set_no_show_all(True); p.pack_start(s, False, False, 0); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); self.detail = V(10); s.add(self.detail); p.pack_start(s, True, True, 0)
        self.l.connect("row-selected", lambda _l, r: r and self.choisit(r.id)); self.l.connect("row-activated", lambda _l, r: self.copie("mdp")); self.remplit(); self.controle(); GLib.idle_add(lambda: (self.q.grab_focus(), False)[1])
    def va(self, vue): self.vue = vue; self.id = None; self.remplit()
    def remplit(self):
        if not self.c.ouverte: return
        self.vide(self.l); q = self.q.get_text(); F = self.c.fiches(q, self.vue == "jetes")
        if self.vue == "defauts": F = [f for f in F if f["id"] in self.defauts or f["id"] in self.fuites]
        rang = None
        for f in F:
            r = Gtk.ListBoxRow(); r.id = f["id"]; r.get_style_context().add_class("rang"); h = Gtk.Box(spacing=10); r.add(h); h.add(rond(f["titre"])); v = V(0); v.set_valign(Gtk.Align.CENTER); h.pack_start(v, True, True, 0)
            for t, c in ((f["titre"], "nom"), (f["nom"] or K.hote(f["url"]), "petit")): t and v.add(self._court(t, c))
            if f["id"] in self.defauts or f["id"] in self.fuites: i = Gtk.Image(icon_name="dialog-warning-symbolic"); i.set_tooltip_text(self.defaut(f["id"])); i.get_style_context().add_class("alerte"); h.add(i)
            if f["otp"]: i = Gtk.Image(icon_name="alarm-symbolic"); i.set_tooltip_text(tr("Avec un code")); i.get_style_context().add_class("petit"); h.add(i)
            self.l.add(r); rang = r if f["id"] == self.id else rang
        if not F and (q or self.vue != "tout"): p = Gtk.ListBoxRow(selectable=False, activatable=False); p.id = None; p.add(self.lab("Rien de ce nom." if q else "Rien ici.", "petit")); self.l.add(p)
        self.l.show_all(); self.remplit_bandeau(); self.gauche.set_visible(bool(F or q or self.vue != "tout"))
        if rang: self.l.select_row(rang)
        elif F and (q or self.id is None): self.l.select_row(self.l.get_row_at_index(0))
        elif not F: self.id = None; self.vide(self.detail); self.vue == "tout" and not q and self.accueil()
    def gauche_droite(self, l): Gtk.Widget.get_default_direction() == Gtk.TextDirection.RTL and l.set_xalign(1); l.set_direction(Gtk.TextDirection.LTR)      # en arabe, « 493 982 » se lirait « 982 493 »
    def _court(self, t, c): l = Gtk.Label(label=t, xalign=0, ellipsize=Pango.EllipsizeMode.END); [l.get_style_context().add_class(x) for x in c.split()]; return l
    def remplit_bandeau(self):
        self.vide(self.bandeau); n = len(set(self.defauts) | set(self.fuites))
        if self.vue == "tout" and not n: return
        h = Gtk.Box(spacing=10); h.get_style_context().add_class("avis"); self.bandeau.add(h)
        if self.vue == "jetes": t = "Les fiches jetées. Elles restent ici tant que tu ne vides pas la corbeille."; b = [("Vider", self.vide_corbeille)] if self.c.fiches(jetees=True) else []
        elif self.vue == "defauts": t = "Change ceux-là en premier : va sur le site, demande un nouveau mot de passe, et laisse La clef l'inventer."; b = []
        else: t = tr("{n} mots de passe à changer").format(n=n) if n > 1 else tr("Un mot de passe à changer"); b = [("Voir lesquels", lambda: self.va("defauts"))]
        l = self.lab(t); h.pack_start(l, True, True, 0); [self.bouton(x, f, h) for x, f in b]; self.vue != "tout" and self.bouton("Tout revoir", lambda: self.va("tout"), h); self.bandeau.show_all()
    def defaut(self, i): return " ".join([tr({"faible": "Trop facile à deviner.", "pareil": "Le même sert ailleurs."}[d]) for d in self.defauts.get(i, [])] + ([tr("Il circule dans des listes volées.")] if i in self.fuites else []))
    def controle(self):
        if not self.c.ouverte: return
        def fini(r, e):
            if r is not None and self.c.ouverte and r != self.defauts: self.defauts = r; self.remplit()
        self.c.fiches(); self.fond(self.c.controle, fini)
    def accueil(self):
        z = self.detail; z.set_valign(Gtk.Align.CENTER); z.set_halign(Gtk.Align.CENTER); z.set_size_request(480, -1); z.add(Gtk.Image(icon_name="djet-clef", pixel_size=64)); z.add(self.lab("Ta clef est prête", "grand", x=.5)); z.add(self.lab("Commence par ce que tu veux :", "petit", x=.5))
        for t, d, f in (("Faire entrer des mots de passe…", "Ceux de Firefox, Chrome, Edge, Bitwarden ou de ton téléphone.", self.importe), ("Ajouter", "Un site, un identifiant, un mot de passe.", self.edite), ("Ma feuille de secours", "À imprimer et à ranger chez toi.", self.feuille)):
            b = Gtk.Button(); v = V(2); v.set_border_width(6); v.add(self.lab(t, "nom")); v.add(self.lab(d, "petit")); b.add(v); b.connect("clicked", lambda _w, f=f: f()); z.add(b)
        z.show_all()
    # --- une fiche
    def choisit(self, i, montre=False):
        self.id = i; self.montre_mdp = montre; self.dessine()
    def dessine(self):
        z = self.detail; self.vide(z); z.set_valign(Gtk.Align.START); z.set_halign(Gtk.Align.FILL); z.set_size_request(-1, -1); self.codes = []
        if not self.id: return
        try: f = self.f = self.c.fiche(self.id)
        except Erreur: self.id = None; return
        h = Gtk.Box(spacing=14); z.add(h); h.add(rond(f["titre"], 52)); v = V(0); v.set_valign(Gtk.Align.CENTER); h.pack_start(v, True, True, 0); v.add(self._court(f["titre"], "grand")); u = K.hote(f["url"])
        if u: b = Gtk.Button(relief=Gtk.ReliefStyle.NONE, halign=Gtk.Align.START); b.add(self._court(u, "section")); b.get_style_context().add_class("lien"); b.set_tooltip_text(tr("Ouvrir le site")); b.connect("clicked", lambda *_: self.site()); v.add(b)
        if self.vue == "jetes": self.bouton("Reprendre", lambda: self.agit(lambda: self.c.reprendre(self.id), oublie=True), h, True)
        else: h.add(self.icone("document-edit-symbolic", "Modifier", lambda: self.edite(self.id))); h.add(self.icone("user-trash-symbolic", "Mettre à la corbeille", lambda: (previens("Mise à la corbeille", tr("Tu peux la reprendre dans le menu, « Corbeille ».")), self.agit(lambda: self.c.jeter(self.id), oublie=True))))
        d = self.defaut(self.id)
        if d: x = self.carte(z); x.get_style_context().remove_class("carte"); x.get_style_context().add_class("avis"); x.add(self.lab(d + " " + tr("Change-le sur le site, puis ici."), brut=True))
        def ligne(nom, t, classe, boutons):
            c = self.carte(z); v = V(2); c.pack_start(v, True, True, 0); v.add(self.lab(nom, "champ")); l = self.lab(t, classe, brut=True); l.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR); l.set_selectable(classe != "code"); classe in ("code", "secret") and self.gauche_droite(l); v.add(l); [c.add(self.icone(*b)) for b in boutons]; return l, c, v
        if f["nom"]: ligne("Identifiant", f["nom"], "valeur", [("edit-copy-symbolic", "Copier l'identifiant", lambda: self.copie("nom"))])
        if f["mdp"]:
            l, c, v = ligne("Mot de passe", f["mdp"] if self.montre_mdp else "●" * 12, "secret", [("view-conceal-symbolic" if self.montre_mdp else "view-reveal-symbolic", "Montrer ou cacher", lambda: self.choisit(self.id, not self.montre_mdp)), ("edit-copy-symbolic", "Copier le mot de passe", lambda: self.copie("mdp"))]); l.set_selectable(self.montre_mdp); j = Jauge(lambda: (f["titre"], f["nom"], K.nom_site(f["url"]))); j.juge(f["mdp"]); v.add(j)
        if f["otp"]:
            try: o = K.lit_otp(f["otp"]); l, c, v = ligne("Code à usage unique", "", "code", [("edit-copy-symbolic", "Copier le code", lambda: self.copie("otp"))]); a = Gtk.DrawingArea(valign=Gtk.Align.CENTER); a.set_size_request(34, 34); c.add(a); c.reorder_child(a, 1); self.codes = [(o, l, a)]; a.connect("draw", self.cadran, o); self.tictac()
            except Erreur: pass
        if f["notes"]: ligne("Notes", f["notes"], "valeur", [])
        A = self.c.anciens(self.id)
        if A:
            x = Gtk.Expander(label=tr("Anciens mots de passe")); g = V(4); g.set_border_width(8); x.add(g); z.add(x)
            for m, t in A[:5]: r = Gtk.Box(spacing=8); w = self.lab(m, "secret", brut=True); self.gauche_droite(w); w.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR); r.pack_start(w, True, True, 0); w.set_selectable(True); r.add(self.lab(date_dite(D.datetime.fromtimestamp(t), jour=False, annee=True), "petit", brut=True)); g.add(r)
        f["modif"] and z.add(self.lab(tr("Modifié le {d}").format(d=date_dite(D.datetime.fromtimestamp(f["modif"]), jour=False, annee=True)), "petit", brut=True)); z.show_all()
    def cadran(self, w, x, o):
        r = K.code(o)[1] / o["duree"]; x.set_line_width(4); x.set_source_rgba(*teintes.rvb(1, 1, 1, .12)); x.arc(17, 17, 13, 0, 6.2832); x.stroke(); x.set_source_rgb(*((.98, .75, .14) if r < .2 else (.49, .83, .99))); x.arc(17, 17, 13, -1.5708, -1.5708 + 6.2832 * r); x.stroke()
    def tictac(self):
        for o, l, a in getattr(self, "codes", []):
            c, r = K.code(o); m = len(c) // 2; l.set_text(c if o["steam"] else c[:m] + " " + c[m:]); (l.get_style_context().add_class if r < o["duree"] * .2 else l.get_style_context().remove_class)("fin"); a.queue_draw()
        return True
    def site(self):
        u = self.f["url"]; Gio.AppInfo.launch_default_for_uri(u if "://" in u else "https://" + u, None) if K.hote(u) and u.split("://")[0] in ("http", "https", u) else None
    def copie(self, quoi):
        self.k.touche(); f = self.c.fiche(self.id) if self.id else None
        if not f or not f[quoi]: return
        t = K.code(K.lit_otp(f["otp"]))[0] if quoi == "otp" else f[quoi]; self.k.presse.copie(t, self.k.r["secondes"]); previens({"nom": "Identifiant copié", "mdp": "Mot de passe copié", "otp": "Code copié"}[quoi], tr("Colle-le avec Ctrl + V. Il s'efface dans {n} secondes.").format(n=self.k.r["secondes"]))
    def agit(self, f, oublie=False, apres=None):
        """fait, enregistre, redessine"""
        try: f()
        except Erreur as e: self.dit(tr(str(e))); return
        if oublie: self.id = None
        self.occupe = True; self.b.set_sensitive(False)
        def fini(_r, e):
            self.occupe = False; self.b.set_sensitive(True); self.k.touche()
            if e: self.dit(tr(str(e) if isinstance(e, Erreur) else "Impossible d'enregistrer : le disque est plein ou protégé."))
            self.remplit(); self.id and self.dessine(); self.controle(); apres and apres()
        self.fond(self.c.enregistrer, fini)
    def vide_corbeille(self):
        if self.sur(tr("Effacer pour toujours les fiches de la corbeille ?")): self.agit(self.c.vider, oublie=True)
    # --- ajouter, modifier
    def edite(self, i=None):
        f = self.c.fiche(i) if i else {k: "" for k in ("titre", "url", "nom", "mdp", "otp", "notes")}; w, z = self.dialogue("Modifier" if i else "Ajouter"); w.set_default_size(560, -1); E = {}
        noms = Gtk.ListStore(str); [noms.append([n]) for n in sorted({x["nom"] for x in self.c.fiches() if x["nom"]})]
        def champ(k, t, e): z.add(self.lab(t, "champ")); z.add(e); e.get_accessible().set_name(tr(t)); E[k] = e; return e
        a = champ("url", "Adresse du site", Gtk.Entry(text=f["url"], placeholder_text="exemple.fr")); t = champ("titre", "Nom", Gtk.Entry(text="" if not i else f["titre"])); a.connect("changed", lambda *_: t.set_placeholder_text(K.nom_site(a.get_text()).capitalize())); n = champ("nom", "Identifiant ou adresse mail", Gtk.Entry(text=f["nom"])); c = Gtk.EntryCompletion(model=noms, minimum_key_length=1); c.set_text_column(0); n.set_completion(c)
        h = Gtk.Box(spacing=8); m = saisie(); m.set_text(f["mdp"]); z.add(self.lab("Mot de passe", "champ")); h.pack_start(m, True, True, 0); m.get_accessible().set_name(tr("Mot de passe")); z.add(h); E["mdp"] = m; g = Gtk.MenuButton(label=tr("En inventer un")); h.add(g); p = Gtk.Popover(relative_to=g); g.set_popover(p); j = Jauge(lambda: (t.get_text(), n.get_text(), K.nom_site(a.get_text()))); z.add(j); m.connect("changed", lambda *_: j.juge(m.get_text())); j.juge(f["mdp"])
        q = V(8); q.set_border_width(12); p.add(q); q.add(self.lab("Il n'a pas besoin d'être facile à retenir : La clef s'en souvient.", "petit")); r1 = Gtk.RadioButton.new_with_label_from_widget(None, tr("Au hasard")); r2 = Gtk.RadioButton.new_with_label_from_widget(r1, tr("Une phrase, à recopier sur une télé ou un téléphone")); q.add(r1); q.add(r2); l = Gtk.Box(spacing=8); l.add(self.lab("Longueur")); s = Gtk.SpinButton.new_with_range(8, 64, 1); s.set_value(20); l.add(s); q.add(l); x = Gtk.CheckButton(label=tr("Avec des signes (!, #, @…)"), active=True); q.add(x)
        def invente(*_):
            v = K.phrase() if r2.get_active() else K.hasard(int(s.get_value()), x.get_active()); m.set_text(v); l.set_sensitive(r1.get_active()); x.set_sensitive(r1.get_active())
            if not m.get_visibility(): m.emit("icon-press", 1, None)
        q.add(self.bouton("Un autre", invente)); q.show_all(); g.connect("toggled", lambda b: b.get_active() and not m.get_text() and invente()); [y.connect(sg, invente) for y, sg in ((r1, "toggled"), (s, "value-changed"), (x, "toggled"))]
        z.add(self.lab("Code à usage unique (facultatif)", "champ")); h = Gtk.Box(spacing=8); o = Gtk.Entry(text=f["otp"], placeholder_text=tr("La clé donnée par le site, ou son QR code")); o.set_visibility(not f["otp"]); h.pack_start(o, True, True, 0); o.get_accessible().set_name(tr("Code à usage unique (facultatif)")); z.add(h); E["otp"] = o
        def recu(L):
            if not L: return
            r = L[0]; o.set_text(K.ecrit_otp(r)); o.set_visibility(False); t.get_text() or t.set_text(r["emetteur"]); n.get_text() or n.set_text(r["compte"]); d = Gtk.MessageDialog(transient_for=w, modal=True, message_type=Gtk.MessageType.INFO, text=tr("Code lu : {c}").format(c=K.code(r)[0]), secondary_text=tr("Recopie-le sur le site pour finir.")); d.add_button(tr("Fermer"), 0); d.run(); d.destroy()
        self.menu_qr(h, w, recu); z.add(self.lab("Notes", "champ")); s2 = Gtk.ScrolledWindow(); s2.set_size_request(-1, 70); no = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=8, top_margin=6); no.get_accessible().set_name(tr("Notes")); no.get_buffer().set_text(f["notes"]); s2.add(no); z.add(s2); er = self.lab("", "alerte"); z.add(er); [e.set_activates_default(True) for e in E.values()]; w.show_all(); a.grab_focus()
        while w.run() == 1:
            self.k.touche(); d = {k: e.get_text().strip() if k != "mdp" else e.get_text() for k, e in E.items()}; b = no.get_buffer(); d["notes"] = b.get_text(*b.get_bounds(), False); d["titre"] = d["titre"] or K.nom_site(d["url"]).capitalize()
            if not (d["titre"] or d["url"]): er.set_text(tr("Donne au moins un nom ou une adresse.")); continue
            if not self.c.ouverte: break
            try: self.id = self.c.pose(d, i)
            except Erreur as e: er.set_text(tr(str(e))); continue
            w.destroy(); self.vue = "tout"; self.q.set_text(""); self.agit(lambda: None); return
        w.destroy()
    # --- QR codes
    def menu_qr(self, h, w, recu):
        m = Gtk.Menu()
        for t, f in (("Lire le QR code affiché à l'écran", self.qr_ecran), ("Lire avec la caméra", self.qr_camera), ("Lire une image", self.qr_image)): i = Gtk.MenuItem(label=tr(t)); i.connect("activate", lambda _w, f=f: f(w, recu)); m.append(i)
        m.show_all(); h.add(Gtk.MenuButton(popup=m, label=tr("QR code"), valign=Gtk.Align.CENTER))
    def _pix(self, p):
        l, h, s, n, d = p.get_width(), p.get_height(), p.get_rowstride(), p.get_n_channels(), p.get_pixels(); return b"".join(d[y * s + 1:y * s + l * n:n] for y in range(h)), l, h
    def _lu(self, p, recu):
        try: L = K.codes_du_qr(K.lit_qr(*self._pix(p)))
        except Erreur as e: self.dit(tr(str(e))); return
        recu(L) if L else self.dit(tr("Je ne vois pas de QR code de connexion."))
    def qr_ecran(self, w, recu):
        W = [x for x in (w, self) if x]; [x.set_opacity(0) for x in W]
        def lit():
            r = Gdk.get_default_root_window(); p = Gdk.pixbuf_get_from_window(r, 0, 0, r.get_width(), r.get_height()); [x.set_opacity(1) for x in W]; self._lu(p, recu); return False
        GLib.timeout_add(500, lit)
    def qr_image(self, _w, recu):
        f = self.fichiers("Choisir l'image du QR code", ("*.png", "*.jpg", "*.jpeg", "*.webp", "*.gif", "*.bmp"), False)
        if not f: return
        try: p = GdkPixbuf.Pixbuf.new_from_file(f[0]); p = p.apply_embedded_orientation() or p; m = max(p.get_width(), p.get_height()); self._lu(p if m <= 2400 else p.scale_simple(p.get_width() * 2400 // m, p.get_height() * 2400 // m, 2), recu)
        except GLib.Error: self.dit(tr("Je n'arrive pas à lire cette image."))
    def qr_camera(self, w, recu):
        import gi; gi.require_version("Gst", "1.0"); from gi.repository import Gst; Gst.init(None); d = Gtk.Dialog(title=tr("Montre le QR code à la caméra"), transient_for=w or self, modal=True); d.get_style_context().add_class("djet"); d.add_button(tr("Annuler"), 0); im = Gtk.Image(); im.set_size_request(640, 480); d.get_content_area().add(im); L = []
        p = Gst.parse_launch(os.environ.get("DJET_CAMERA", "autovideosrc") + " ! videoconvert ! videoscale ! video/x-raw,format=RGB,width=640,height=480,pixel-aspect-ratio=1/1 ! appsink name=s max-buffers=1 drop=true sync=false"); s = p.get_by_name("s")
        def regarde():
            e = p.get_bus().pop_filtered(Gst.MessageType.ERROR)
            if e: im.clear(); d.response(2); return False
            x = s.emit("try-pull-sample", 0)
            if x:
                b = x.get_buffer(); q = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(b.extract_dup(0, b.get_size())), GdkPixbuf.Colorspace.RGB, False, 8, 640, 480, 1920); im.set_from_pixbuf(q.flip(True))
                try: L.extend(K.codes_du_qr(K.lit_qr(*self._pix(q))))
                except Erreur: pass
                if L: d.response(1); return False
            return True
        p.set_state(Gst.State.PLAYING); t = GLib.timeout_add(120, regarde); d.show_all(); r = d.run(); r == 0 and GLib.source_remove(t); p.set_state(Gst.State.NULL); d.destroy()
        if r == 2: self.dit(tr("Je ne trouve pas de caméra."))
        elif L: recu(L)
    # --- faire entrer
    def importe(self):
        w, z = self.dialogue("Faire entrer des mots de passe", "Fermer"); choix = []
        def rangee(t, d, b, f): c = self.carte(z); v = V(2); c.pack_start(v, True, True, 0); v.add(self.lab(t, "nom")); v.add(self.lab(d, "petit")); self.bouton(b, lambda: (choix.append(f), w.response(2)), c)
        rangee("De ce PC", "Ceux que Web, le navigateur de DjetOS, a déjà retenus.", "Faire entrer", self.importe_web); rangee("D'un autre navigateur ou gestionnaire", "Firefox, Chrome, Edge, Bitwarden, 1Password, LastPass : dans ses réglages, « Exporter les mots de passe », puis choisis ici le fichier obtenu.", "Choisir le fichier", self.importe_fichier); rangee("D'un fichier KeePass", "Un fichier .kdbx, avec son mot de passe.", "Choisir le fichier", self.importe_keepass)
        h = Gtk.Box(spacing=8); c = self.carte(z); v = V(2); c.pack_start(v, True, True, 0); v.add(self.lab("Les codes de ton téléphone", "nom")); v.add(self.lab("Dans Google Authenticator : « Transférer des comptes », « Exporter ». Montre ensuite le QR code à la caméra.", "petit")); c.add(h); self.menu_qr(h, w, lambda L: (w.response(2), choix.append(lambda: self.entre([{"titre": x["emetteur"] or x["compte"], "url": "", "nom": x["compte"], "mdp": "", "notes": "", "otp": K.ecrit_otp(x)} for x in L])))); w.show_all(); w.get_widget_for_response(0).hide(); [l.set_max_width_chars(54) for c in z.get_children() for v in c.get_children()[:1] if isinstance(v, Gtk.Box) for l in v.get_children() if isinstance(l, Gtk.Label)]; w.set_resizable(False); w.run(); w.destroy()
        if choix: GLib.idle_add(lambda: (choix[0](), False)[1])
    def entre(self, L, efface=None):
        if not L: self.dit(tr("Il n'y a aucun mot de passe là-dedans.")); return
        if not self.c.ouverte: return
        n, d = K.entrer(self.c, L)
        def fin():
            t = (tr("{n} fiches sont entrées.") if n > 1 else tr("Une fiche est entrée.") if n else tr("Tout était déjà là.")).format(n=n) + (" " + tr("{n} étaient déjà là.").format(n=d) if d and n else "")
            if efface and self.sur(t + "\n\n" + tr("Le fichier choisi contient tes mots de passe en clair. L'effacer maintenant ?")):
                try: K.effacer_fichier(efface)
                except OSError: self.dit(tr("Je n'ai pas pu effacer ce fichier. Efface-le toi-même."))
            elif not efface: self.dit(t)
        self.vue = "tout"; self.agit(lambda: None, apres=fin)
    def importe_web(self):
        try: L = K.lit_web()
        except Exception: self.dit(tr("Le trousseau du bureau ne répond pas.")); return
        self.entre(L)
    def importe_fichier(self, f=None):
        f = f or next(iter(self.fichiers("Choisir le fichier exporté", ("*.csv", "*.json", "*.txt"), False)), None)
        if not f: return
        try: L = K.lit_fichier(f)
        except (Erreur, OSError) as e: self.dit(tr(str(e))); return
        self.entre(L, f)
    def importe_keepass(self, f=None):
        f = f or next(iter(self.fichiers("Choisir ton fichier KeePass", ("*.kdbx",), False)), None)
        if not f: return
        w, z = self.dialogue("Fichier KeePass", "Ouvrir"); e = saisie(indice="Son mot de passe"); e.set_activates_default(True); z.add(self.lab(os.path.basename(f), "nom", brut=True)); z.add(e); w.show_all(); r = w.run(); m = e.get_text(); w.destroy()
        if r == 1: self.fond(lambda: K.lit_kdbx(f, m), lambda L, x: self.dit(tr(str(x) if isinstance(x, Erreur) else "Ce fichier est abîmé, ou ce n'est pas un fichier KeePass.")) if x else self.entre(L))
    # --- vérifier
    def verifie(self):
        F = [f for f in self.c.fiches() if f["mdp"]]
        if not F: self.dit(tr("Il n'y a pas encore de mot de passe.")); return
        if not self.sur(tr("Regarder aussi s'ils circulent dans des listes volées ?") + "\n\n" + tr("Il faut Internet. Seuls 5 caractères d'une empreinte partent, jamais le mot de passe : le service ne peut pas le deviner."), "Regarder"): self.defauts = self.c.controle(); self.bilan(); return
        self.b.set_sensitive(False); previens("Je vérifie tes mots de passe…")
        def va():
            from djet_sentinelle import fuite
            vus = {}
            for f in F:
                if f["mdp"] not in vus: vus[f["mdp"]] = fuite(f["mdp"])
            return {f["id"]: vus[f["mdp"]] for f in F if vus[f["mdp"]]}, self.c.controle()
        def fini(r, e):
            self.b.set_sensitive(True); self.k.touche()
            if e: self.dit(tr("Le service ne répond pas. Vérifie ta connexion.")); return
            self.fuites, self.defauts = r; self.bilan()
        self.fond(va, fini)
    def bilan(self):
        n = len(set(self.defauts) | set(self.fuites))
        if n: self.va("defauts")
        else: self.va("tout"); self.dit(tr("Tout va bien : aucun mot de passe faible, répété ou volé."))
    # --- la feuille de secours
    def feuille(self):
        d = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS) or K.H; f = os.path.join(d, tr("Feuille de secours") + ".pdf"); feuille(f, self.c.f); subprocess.Popen(["xdg-open", f], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    # --- réglages
    def change(self):
        w, z = self.dialogue("Changer le mot de passe principal"); a, b, c = saisie(indice="L'ancien"), saisie(indice="Le nouveau"), saisie(indice="Encore une fois"); j = Jauge(); b.connect("changed", lambda *_: j.juge(b.get_text())); er = self.lab("", "alerte"); [z.add(x) for x in (a, b, j, c, er)]; w.show_all()
        while w.run() == 1:
            if b.get_text() != c.get_text(): er.set_text(tr("Les deux ne sont pas pareils.")); continue
            try: self.c.changer(a.get_text(), b.get_text())
            except Erreur as e: er.set_text(tr(str(e))); continue
            w.destroy(); self.dit(tr("C'est changé. Pense à corriger ta feuille de secours.")); return
        w.destroy()
    def reglages(self):
        w, z = self.dialogue("Réglages"); r = self.k.r; S = {}
        for k, t, a, b in (("minutes", "Refermer la clef après (minutes)", 1, 120), ("secondes", "Effacer ce que je copie après (secondes)", 10, 120)): h = Gtk.Box(spacing=12); h.pack_start(self.lab(t), True, True, 0); s = Gtk.SpinButton.new_with_range(a, b, 1); s.set_value(r[k]); s.get_accessible().set_name(tr(t)); h.add(s); z.add(h); S[k] = s
        z.add(self.lab("Elle se referme aussi quand l'écran se verrouille ou que le PC s'endort.", "petit")); c = self.carte(z); v = V(2); c.pack_start(v, True, True, 0); v.add(self.lab("Où est le fichier", "nom")); l = self.lab(self.c.f.replace(K.H, "~", 1), "petit", brut=True); l.set_line_wrap_mode(Pango.WrapMode.CHAR); v.add(l); v.add(self.lab("Mets-le dans un dossier de La nuée pour l'avoir sur tes autres PC : il y est toujours chiffré.", "petit"))
        def deplace():
            d = self.fichiers("Choisir le dossier", dossier=True)
            if not d: return
            try: self.c.deplacer(d[0]); self.k.r = K.reglages(); l.set_text(self.c.f.replace(K.H, "~", 1))
            except (Erreur, OSError) as e: self.dit(tr(str(e) if isinstance(e, Erreur) else "Impossible d'enregistrer : le disque est plein ou protégé."))
        self.bouton("Déplacer", deplace, c); w.set_resizable(False); w.show_all()
        if w.run() == 1: self.k.r = K.reglages(**{k: int(s.get_value()) for k, s in S.items()})
        w.destroy()
def feuille(f, chemin):
    """une page à imprimer : le mot de passe s'y écrit à la main, il n'est jamais dans le fichier"""
    import cairo
    s = cairo.PDFSurface(f, 595, 842); x = cairo.Context(s); y = [56]; ar = CODE == "ar"
    def ecrit(t, taille, gras=False, gris=False, apres=10):
        l = PangoCairo.create_layout(x); l.set_font_description(Pango.FontDescription(f"Inter, Noto Sans {'Bold ' if gras else ''}{taille}")); l.set_width(483 * Pango.SCALE); l.set_wrap(Pango.WrapMode.WORD_CHAR); ar and l.set_alignment(Pango.Alignment.LEFT); l.set_text(t, -1); x.set_source_rgb(*((.35, .38, .5) if gris else (.07, .09, .22))); x.move_to(56, y[0]); PangoCairo.show_layout(x, l); y[0] += l.get_pixel_size()[1] + apres
    def ligne(t): ecrit(t, 11, True, apres=22); x.set_source_rgb(.6, .64, .75); x.set_line_width(1); x.move_to(56, y[0]); x.line_to(539, y[0]); x.stroke(); y[0] += 22
    ecrit(tr("Ma feuille de secours"), 24, True, apres=4); ecrit(tr("La clef de DjetOS") + " — " + date_dite(D.date.today(), jour=False, annee=True), 11, gris=True, apres=24); ecrit(tr("Imprime cette page, remplis-la à la main et range-la avec tes papiers importants. Ne la photographie pas, ne l'envoie pas."), 12, apres=24)
    ligne(tr("Mon mot de passe principal, écrit à la main")); ligne(tr("Où est gardée la copie du fichier (clé USB, disque, La nuée)")); y[0] += 6; ecrit(tr("Le fichier"), 14, True, apres=4); ecrit(chemin.replace(K.H, "~", 1), 11, apres=6); ecrit(tr("Il est au format KeePass (KDBX 4). Sans lui, le mot de passe ne sert à rien ; sans le mot de passe, le fichier ne s'ouvre pas."), 11, apres=20)
    ecrit(tr("Pour l'ouvrir sans DjetOS"), 14, True, apres=6)
    for t in ("Windows, Mac ou Linux : KeePassXC (keepassxc.org)", "Android : KeePassDX", "iPhone : KeePassium ou Strongbox"): ecrit("•  " + tr(t), 11, apres=4)
    y[0] += 16; ecrit(tr("Si quelqu'un doit s'en servir à ma place"), 14, True, apres=6); ecrit(tr("Ouvre le fichier avec l'un de ces logiciels et tape le mot de passe ci-dessus. Commence par la boîte mail : c'est elle qui permet de reprendre les autres comptes."), 11); s.finish()
# --- écrire à ma place
class Petite(Gtk.Window):
    def __init__(self, k, cible):
        super().__init__(title=tr("La clef"), decorated=True, resizable=False); self.set_icon_name("djet-clef"); self.k, self.c, self.cible = k, k.c, cible; self.set_keep_above(True); self.set_position(Gtk.WindowPosition.CENTER); self.set_default_size(500, -1); self.get_style_context().add_class("djet"); self.b = V(10); self.b.set_border_width(16); self.add(self.b); self.connect("key-press-event", self.clavier); self.partie = False; self.connect("destroy", self.finie); self.affiche(); self.show_all(); self.present_with_time(Gdk.CURRENT_TIME); GLib.timeout_add(80, lambda: (self.get_window() and self.get_window().focus(Gdk.CURRENT_TIME), False)[1])
    lab, bouton, icone, vide, carte, _court = Fen.lab, Fen.bouton, Fen.icone, Fen.vide, Fen.carte, Fenetre._court
    def finie(self, *_):
        if self.k.petite is not self: return            # une autre la remplace
        self.k.petite = None; (self.k.f and self.k.f.get_visible()) or self.c.ouverte or Gtk.main_quit()
    def clavier(self, _w, e):
        self.k.touche(); n = Gdk.keyval_name(e.keyval); m = e.state & Gdk.ModifierType.CONTROL_MASK; s = e.state & Gdk.ModifierType.SHIFT_MASK
        if n == "Escape": self.destroy(); return True
        if not self.c.ouverte or not hasattr(self, "l"): return False
        if n in ("Up", "Down"):
            r = self.l.get_selected_row(); i = (r.get_index() if r else -1) + (1 if n == "Down" else -1); r = self.l.get_row_at_index(max(0, i)); r and r.get_selectable() and (self.l.select_row(r), r.grab_focus(), self.q.grab_focus_without_selecting()); return True
        if n in ("Return", "KP_Enter") and (m or s): self.va("code" if s else "mdp"); return True
        return False
    def affiche(self):
        self.vide(self.b); t = self.cible.titre
        if not self.c.existe: self.b.add(self.lab("Tu n'as pas encore de clef.", "section")); self.bouton("Créer ma clef", lambda: (self.destroy(), self.k.grande()), self.b, True); return
        if not self.c.ouverte: self.fermee(); return
        if not self.cible.lue: self.b.add(self.lab("Je regarde l'adresse de la page…", "petit")); self.b.show_all(); return
        h = Gtk.Box(spacing=8); self.b.add(h); h.add(self.lab("J'écris dans :", "petit")); h.pack_start(self._court(t or "?", "nom"), True, True, 0); u = self.cible.site(); S, self.autres = self.c.pour(self.cible.url if u else "", t); self.sures = {f["id"] for f in S}; self.S = S
        sosie = next((f for f in self.c.pour("", t)[0] if K.hote(f["url"])), None) if u and not S else None
        if sosie: self.avis("faux", tr("Attention : ça ressemble à {t}, mais cette page est sur {u}, pas sur {d}. N'y écris rien si tu n'es pas sûr.").format(t=sosie["titre"], u=u, d=K.domaine(K.hote(sosie["url"]))))
        elif u: self.avis("sain" if S else "avis", tr("Adresse vérifiée : {u}").format(u=u) if S else tr("Aucune fiche pour {u}. Si tu croyais être ailleurs, c'est peut-être un faux site.").format(u=u))
        else: self.avis("avis", tr("Je ne vois pas l'adresse de cette fenêtre. Regarde-la toi-même avant d'écrire."))
        self.q = Gtk.SearchEntry(placeholder_text=tr("Chercher un site, un nom…")); self.q.get_accessible().set_name(tr("Chercher un site, un nom…")); self.b.add(self.q); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); s.set_size_request(-1, 210); self.l = Gtk.ListBox(activate_on_single_click=False); s.add(self.l); self.b.add(s); self.q.connect("changed", lambda *_: self.remplit()); self.q.connect("activate", lambda *_: self.va("tout")); self.l.connect("row-activated", lambda *_: self.va("tout")); self.l.connect("row-selected", lambda *_: self.boutons())
        self.pied = Gtk.Box(spacing=8); self.b.add(self.pied); self.b.show_all(); self.remplit(); self.q.grab_focus()
    def avis(self, c, t): h = Gtk.Box(); h.get_style_context().add_class(c); l = self.lab(t, brut=True); l.set_max_width_chars(52); h.add(l); self.b.add(h)
    def fermee(self):
        self.b.add(self.lab("La clef est fermée", "section")); e = saisie(indice="Ton mot de passe principal"); self.b.add(e); m = self.lab("", "alerte"); self.b.add(m)
        def ouvre(*_):
            t = e.get_text(); e.set_sensitive(False); m.set_text(tr("J'ouvre…"))
            def fini(_r, x):
                if self.k.petite is not self: return
                e.set_sensitive(True)
                if x: m.set_text(tr(str(x) if isinstance(x, Erreur) else "Impossible d'ouvrir la clef.")); e.grab_focus(); return
                self.k.touche(); self.k.f and self.k.f.affiche(); self.k.petite is self and self.affiche()
            Fen.fond(self, lambda: self.c.ouvrir(t), fini)
        e.connect("activate", ouvre); GLib.idle_add(lambda: (e.grab_focus(), False)[1])
    def remplit(self):
        self.vide(self.l); q = self.q.get_text(); F = self.c.fiches(q) if q else self.S; F = sorted(F, key=lambda f: f["id"] not in self.sures) if q else F
        for f in F[:40]:
            r = Gtk.ListBoxRow(); r.f = f; r.get_style_context().add_class("rang"); h = Gtk.Box(spacing=10); r.add(h); h.add(rond(f["titre"], 30)); v = V(0); h.pack_start(v, True, True, 0); v.add(self._court(f["titre"], "nom")); v.add(self._court(f["nom"] or K.hote(f["url"]), "petit")); f["otp"] and h.add(Gtk.Image(icon_name="alarm-symbolic")); self.l.add(r)
        if not F: r = Gtk.ListBoxRow(selectable=False, activatable=False); r.add(self.lab("Écris le nom du site pour chercher dans toute la clef." if not q else "Rien de ce nom.", "petit")); self.l.add(r)
        self.l.show_all(); F and self.l.select_row(self.l.get_row_at_index(0)); self.boutons()
    def boutons(self):
        self.vide(self.pied); r = self.l.get_selected_row()
        if not r: return
        b = self.bouton("Écrire", lambda: self.va("tout"), self.pied, True); b.set_tooltip_text(tr("Entrée : identifiant, puis mot de passe")); r.f["mdp"] and self.bouton("Le mot de passe seul", lambda: self.va("mdp"), self.pied).set_tooltip_text("Ctrl + ↵"); r.f["otp"] and self.bouton("Le code", lambda: self.va("code"), self.pied).set_tooltip_text(tr("Maj") + " + ↵"); self.pied.show_all()
    def va(self, quoi):
        r = self.l.get_selected_row()
        if not r or (quoi == "code" and not r.f["otp"]) or self.partie: return
        f = r.f; u = self.cible.site(); d = K.domaine(K.hote(f["url"]))
        if u and f["id"] not in self.sures and not Fen.sur(self, tr("Cette page est sur {u}, ta fiche est pour {d}. Un faux site ferait exactement ça. Écrire quand même ?").format(u=u, d=d or f["titre"]), "Écrire quand même"): return
        self.partie = True; self.hide(); f = self.c.fiche(f["id"])
        def fini(_r, e):
            if e: previens("La clef", tr(str(e)) if isinstance(e, Erreur) else tr("Je n'ai pas pu écrire dans cette fenêtre."))
            elif quoi == "tout" and f["otp"]: self.k.presse.copie(K.code(K.lit_otp(f["otp"]))[0], self.k.r["secondes"]); previens("Code copié", tr("Colle-le avec Ctrl + V. Il s'efface dans {n} secondes.").format(n=self.k.r["secondes"]))
            self.destroy()
        GLib.timeout_add(150, lambda: (Fen.fond(self, lambda: self.cible.ecrit(f, quoi), fini), False)[1])
class Poste(Coeur):
    """un seul La clef par session : les autres lancements lui parlent"""
    def __init__(s): super().__init__(); s.f = s.petite = None; s.fins.append(lambda: s.petite and s.petite.destroy()); s.fins.append(lambda: (s.f and s.f.get_visible()) or Gtk.main_quit())
    def grande(s, f=None):
        if not s.f: s.f = Fenetre(s); s.f.show_all()
        s.touche(); s.f.show(); s.f.present_with_time(Gdk.CURRENT_TIME); GLib.timeout_add(60, lambda: (s.f.get_window() and s.f.get_window().focus(Gdk.CURRENT_TIME), False)[1])
        if f and f.lower().endswith(".kdbx"):
            if os.path.abspath(f) == os.path.abspath(s.c.f): return
            if not s.c.existe: s.f.adopte(f)
            elif s.c.ouverte: s.f.importe_keepass(f)
            else: s.f.dit(tr("Ouvre d'abord ta clef, puis fais entrer ce fichier par le menu."))
        elif f and s.c.ouverte: s.f.importe_fichier(f)
        elif f: s.f.dit(tr("Ouvre d'abord ta clef, puis fais entrer ce fichier par le menu."))
    def ecrire(s):
        """la petite fenêtre vient tout de suite : sinon on taperait son mot de passe dans la page ; l'adresse se lit pendant ce temps"""
        p, s.petite = s.petite, None; p and p.destroy(); c = Cible(); s.petite = p = Petite(s, c); Fen.fond(None, c.lit, lambda *_: s.petite is p and s.c.ouverte and p.affiche())
    def ordre(s, m):
        a = m.get("a")
        if a == "ecrire": s.ecrire()
        elif a == "fermer": s.ferme()
        elif a == "montrer": s.grande(m.get("f"))
        return False
def demande(m):
    try:
        x = socket.socket(socket.AF_UNIX); x.settimeout(2); x.connect(PRISE); x.sendall(json.dumps(m).encode() + b"\n"); r = x.recv(100).decode(); x.close(); return r.strip() or "oui"
    except OSError: return None
def principal(a):
    m = {"a": "ecrire"} if a[:1] == ["--ecrire"] else {"a": "fermer"} if a[:1] == ["--fermer"] else {"a": "etat"} if a[:1] == ["--etat"] else {"a": "montrer", "f": os.path.abspath(a[0]) if a else None}; r = demande(m)
    if m["a"] == "etat": print(r or ("fermee" if Clef().existe else "absente")); return
    if r or m["a"] == "fermer": return
    try: ctypes.CDLL(None).prctl(4, 0, 0, 0, 0)        # ni copie de la mémoire en cas de plantage, ni regard d'un autre programme
    except (OSError, AttributeError): pass
    couleurs(CSS); s = Poste(); os.path.exists(PRISE) and os.unlink(PRISE); x = socket.socket(socket.AF_UNIX); u = os.umask(0o177); x.bind(PRISE); os.umask(u); x.listen(4)
    def sert():
        while True:
            c, _ = x.accept()
            try:
                c.settimeout(2); o = json.loads(c.makefile().readline())
                if o.get("a") == "etat": c.sendall(("ouverte" if s.c.ouverte else "fermee" if s.c.existe else "absente").encode())
                else: c.sendall(b"oui"); GLib.idle_add(s.ordre, o)
            except (OSError, ValueError): pass
            finally: c.close()
    threading.Thread(target=sert, daemon=True).start(); GLib.idle_add(s.ordre, m); Gtk.main(); GUET.arrete(); s.presse.efface(); os.path.exists(PAUSE) and s.presse.historique(True); os.path.exists(PRISE) and os.unlink(PRISE)
