"""La bibliothèque, la fenêtre."""
import json, os, re, subprocess, time, urllib.parse
import djet_biblio as B
from djet_langue import tr, CODE, LD, NOMS
from djet_fen import Fen, Gtk, Gdk, GLib, V, ouvrir
import gi, cairo
gi.require_version("WebKit2", "4.1"); gi.require_version("Soup", "3.0"); gi.require_version("GdkPixbuf", "2.0")
from gi.repository import WebKit2 as W, Soup, Gio, Pango, GdkPixbuf
P = "/usr/share/djetos"; CSP = "default-src livre: zim: data: 'unsafe-inline'; script-src 'none'; object-src 'none'"
ERREURS = {"abime": "Ce fichier est abîmé, je n'arrive pas à le lire.", "verrou": "Ce livre est verrouillé par le magasin qui l'a vendu : il ne s'ouvre qu'avec son logiciel.", "inconnu": "Je ne sais pas lire ce genre de fichier. Je lis les EPUB, les PDF, les bandes dessinées (CBZ, CBR) et le texte.", "reseau": "Le téléchargement n'a pas abouti. Vérifie Internet, puis réessaie : il reprendra où il s'est arrêté.", "place": "Il n'y a pas assez de place sur le disque.", "arret": "Arrêté. Le téléchargement reprendra où il en était.", "vide": "Je n'ai pas trouvé d'article sur cette page. Elle est peut-être réservée aux abonnés."}
TEINTES = {"jour": ("#fbfaf7", "#1d1f27", "#1d4ed8"), "sepia": ("#f4e8d0", "#43331f", "#8a4b12"), "nuit": ("#10132a", "#cdd3ee", "#7dd3fc")}
LETTRES = (("livre", "Livre", "'Noto Serif', 'DejaVu Serif', serif"), ("droite", "Simple", "'Noto Sans', sans-serif"), ("lisible", "Lisible", "'Atkinson Hyperlegible', 'Atkinson Hyperlegible Next', sans-serif"), ("dys", "Dyslexie", "'OpenDyslexic', sans-serif"), ("editeur", "Celle du livre", ""))
def erreur(e): return ERREURS.get(str(e), ERREURS["abime"])
def taille(m): return f"{m / 1000:.1f}".replace(".", "." if LD == "en" else ",") + " " + tr("Go") if m >= 1000 else f"{max(1, round(m))} " + tr("Mo")
def style(c, pages, large):
    """la feuille de style de la liseuse : teinte, lettres, marges, une ou deux pages"""
    f, t, l = TEINTES[c["teinte"]]; po = next((x[2] for x in LETTRES if x[0] == c["lettres"]), ""); n = 2 if large > 1080 and c["deux"] else 1; m = max(24, min(110, round(large / n * .075))); k = c["taille"]
    s = f"""html {{ background: {f} !important; color: {t} !important; font-size: {k}px !important; }} body {{ background: transparent !important; color: {t} !important; {'font-family: ' + po + ' !important;' if po else ''} line-height: {c['lignes']} !important; font-size: 1rem; overflow-wrap: break-word; hyphens: auto; }}
{'p, li, div, span, blockquote, dd, h1, h2, h3, h4, h5, h6, td { font-family: inherit !important; line-height: inherit !important; }' if po else ''} * {{ color: inherit !important; background-color: transparent !important; }} a:link, a:link * {{ color: {l} !important; }}
img, svg, video {{ max-width: 100% !important; max-height: 84vh !important; object-fit: contain; height: auto; }} pre {{ white-space: pre-wrap; }} table {{ max-width: 100%; }}
::highlight(djet-trouve) {{ background-color: #fde047; color: #111; }} ::highlight(djet-marque) {{ background-color: {'#7a5b00' if c['teinte'] == 'nuit' else '#ffe58a'}; }} ::highlight(djet-lu) {{ background-color: {'#23407a' if c['teinte'] == 'nuit' else '#bfe3ff'}; }} """
    if pages: s += f"html.djet-pages {{ height: 100vh; overflow: hidden !important; margin: 0 !important; padding: 0 !important; }} html.djet-pages body {{ box-sizing: border-box !important; margin: 0 !important; padding: 34px {m}px 30px !important; height: 100vh !important; width: auto !important; max-width: none !important; min-width: 0 !important; column-width: {large // n - 2 * m}px !important; column-gap: {2 * m}px !important; column-fill: auto !important; position: static !important; }} h1, h2, h3 {{ break-after: avoid; }} img, figure {{ break-inside: avoid; }}"
    else: s += "body { max-width: 46rem !important; margin: 0 auto !important; padding: 24px 28px 80px !important; }"
    return s
class Page(W.WebView):
    """une page web enfermée : pas de script venu du livre, pas de réseau, seulement les fichiers qu'on lui sert"""
    contexte = None
    def __init__(self, f, scheme):
        if not Page.contexte:
            c = Page.contexte = W.WebContext.new_ephemeral(); c.set_cache_model(W.CacheModel.DOCUMENT_VIEWER); c.get_website_data_manager().set_network_proxy_settings(W.NetworkProxyMode.CUSTOM, W.NetworkProxySettings.new("http://127.0.0.1:9", None)); Page.sources = {}
            for s in ("livre", "zim"): c.register_uri_scheme(s, Page.sert); c.get_security_manager().register_uri_scheme_as_secure(s)
        self.u = W.UserContentManager(); self.u.register_script_message_handler("djet"); self.u.connect("script-message-received::djet", lambda _, m: f.message(json.loads(m.get_js_value().to_string()))); self.u.add_script(W.UserScript(open(P + "/lecteur.js").read(), W.UserContentInjectedFrames.TOP_FRAME, W.UserScriptInjectionTime.END, None, None))
        super().__init__(web_context=Page.contexte, user_content_manager=self.u); self.f = f; self.scheme = scheme; s = self.get_settings(); s.set_enable_javascript_markup(False); s.set_enable_page_cache(False); s.set_enable_developer_extras(False); s.set_enable_media(False); s.set_enable_webgl(False); self.connect("decide-policy", self.decide); self.connect("context-menu", lambda *_: True); self.connect("web-process-terminated", lambda *_: f.plante())
    @staticmethod
    def sert(q):
        try: b, t = Page.sources[q.get_scheme()](urllib.parse.unquote(urllib.parse.urlsplit(q.get_uri()).path.lstrip("/")))
        except Exception as e: q.finish_error(GLib.Error.new_literal(Gio.io_error_quark(), str(e) or "absent", Gio.IOErrorEnum.NOT_FOUND)); return
        r = W.URISchemeResponse.new(Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(b)), len(b)); r.set_content_type(t + ("; charset=utf-8" if t.startswith("text/") or "xhtml" in t else "")); h = Soup.MessageHeaders.new(Soup.MessageHeadersType.RESPONSE); h.append("Content-Security-Policy", CSP); h.append("Access-Control-Allow-Origin", "*"); r.set_http_headers(h); q.finish_with_response(r)
    def decide(self, _, d, t):
        if t == W.PolicyDecisionType.RESPONSE: return False
        a = d.get_navigation_action(); u = a.get_request().get_uri()
        if a.get_navigation_type() == W.NavigationType.LINK_CLICKED or t == W.PolicyDecisionType.NEW_WINDOW_ACTION: d.ignore(); GLib.idle_add(lambda: (self.f.lien(u), False)[1]); return True
        if urllib.parse.urlsplit(u).scheme not in (self.scheme, "about"): d.ignore(); return True
        return False
    def js(self, t): self.evaluate_javascript("window.djet && (" + t + ")", -1, None, None, None, None)
class Planche(Gtk.DrawingArea):
    """les pages d'un PDF ou d'une bande dessinée"""
    def __init__(self, f):
        super().__init__(can_focus=True); self.f = f; self.l = None; self.i = 0; self.zoom = 1; self.dx = self.dy = 0; self.cache = {}; self.pris = None; self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK); self.quand = 0
        for n, g in (("draw", self.dessin), ("button-press-event", self.appuie), ("button-release-event", self.lache), ("motion-notify-event", self.bouge), ("scroll-event", self.roule), ("size-allocate", lambda *_: self.cache.clear())): self.connect(n, g)
    def ouvre(self, l, i): self.l = l; self.cache.clear(); self.zoom = 1; self.va(i)
    def deux(self): w, h = self.get_allocated_width(), self.get_allocated_height(); return B.conf().get("deux", True) and w > h * 1.25 and self.l and self.l.nombre > 2 and self.zoom == 1
    def va(self, i): self.i = max(0, min(self.l.nombre - 1, i)); self.i -= (self.i % 2 == 0 and self.i > 0) if self.deux() else 0; self.dx = self.dy = 0; self.queue_draw(); self.f.message({"page": self.i, "total": self.l.nombre})
    def tourne(self, d): n = self.i + d * (2 if self.deux() and (self.i > 0 or d < 0) else 1); 0 <= n < self.l.nombre or (d < 0 and self.i > 0) and [n := 0]; 0 <= n < self.l.nombre and self.va(n)
    def grossit(self, k): self.zoom = max(1, min(5, self.zoom * k)); self.cache.clear(); self.va(self.i) if self.zoom == 1 else self.queue_draw()
    def image(self, i, w, h):
        k = (i, w, h)
        if k not in self.cache:
            if len(self.cache) > 8: self.cache.pop(next(iter(self.cache)))
            try:
                if isinstance(self.l, B.Pdf): s = self.l.dessine(i, w, h)
                else: l = GdkPixbuf.PixbufLoader(); l.write(self.l.image(i)); l.close(); p = l.get_pixbuf(); a, b = p.get_width(), p.get_height(); e = min(w / a, h / b); s = Gdk.cairo_surface_create_from_pixbuf(p.scale_simple(max(1, round(a * e)), max(1, round(b * e)), GdkPixbuf.InterpType.BILINEAR), 1, None)
            except (GLib.Error, B.Erreur, AttributeError): s = cairo.ImageSurface(cairo.FORMAT_RGB24, 40, 60)
            self.cache[k] = s
        return self.cache[k]
    def dessin(self, _, g):
        w, h = self.get_allocated_width(), self.get_allocated_height(); t = B.conf().get("teinte", "jour"); c = Gdk.RGBA(); c.parse("#0a0d1e" if t == "nuit" else "#23263a"); g.set_source_rgb(c.red, c.green, c.blue); g.paint()
        if not self.l: return
        d = self.deux() and self.i > 0 and self.i + 1 < self.l.nombre; W_ = round((w / 2 if d else w) * self.zoom) - (4 if d else 0); H_ = round(h * self.zoom); L = [self.image(j, W_, H_) for j in ((self.i, self.i + 1) if d else (self.i,))]; tw = sum(s.get_width() for s in L); x = (w - tw) / 2; th = max(s.get_height() for s in L); y = (h - th) / 2
        if self.zoom > 1: mx, my = max(0, (tw - w) / 2), max(0, (th - h) / 2); self.dx = max(-mx, min(mx, self.dx)); self.dy = max(-my, min(my, self.dy)); x += self.dx; y += self.dy
        for s in L:
            yy = y + (th - s.get_height()) / 2; g.set_source_surface(s, round(x), round(yy)); g.paint()
            if isinstance(self.l, B.Pdf) and t != "jour":
                g.rectangle(round(x), round(yy), s.get_width(), s.get_height())
                if t == "nuit": g.set_operator(cairo.OPERATOR_DIFFERENCE); g.set_source_rgb(.93, .92, .84); g.fill()
                else: g.set_operator(cairo.OPERATOR_MULTIPLY); g.set_source_rgb(.957, .91, .816); g.fill()
                g.set_operator(cairo.OPERATOR_OVER)
            x += s.get_width()
        n = self.i + (2 if d else 1); n < self.l.nombre and GLib.idle_add(lambda: (self.l and n < self.l.nombre and self.image(n, W_, H_), False)[1], priority=GLib.PRIORITY_LOW)
    def appuie(self, _, e): self.grab_focus(); self.pris = (e.x, e.y, self.dx, self.dy)
    def bouge(self, _, e):
        if self.pris and self.zoom > 1: self.dx = self.pris[2] + e.x - self.pris[0]; self.dy = self.pris[3] + e.y - self.pris[1]; self.queue_draw()
    def lache(self, _, e):
        p, self.pris = self.pris, None
        if p and abs(e.x - p[0]) + abs(e.y - p[1]) < 8 and self.zoom == 1: x = e.x / self.get_allocated_width(); self.tourne(1 if x > .5 else -1)
    def roule(self, _, e):
        d = e.delta_y if e.direction == Gdk.ScrollDirection.SMOOTH else {Gdk.ScrollDirection.UP: -1, Gdk.ScrollDirection.DOWN: 1}.get(e.direction, 0)
        if e.state & Gdk.ModifierType.CONTROL_MASK: d and self.grossit(1 / 1.15 if d > 0 else 1.15)
        elif self.zoom > 1: self.dy -= d * 60; self.queue_draw()
        elif d and time.time() - self.quand > .18: self.quand = time.time(); self.tourne(1 if d > 0 else -1)
        return True
class Biblio(Fen):
    def __init__(self, a):
        super().__init__("La bibliothèque", 1080, 720); self.b.set_border_width(0); c = B.conf(); self.c = {"teinte": "jour", "lettres": "livre", "taille": 20, "lignes": 1.55, "deux": True, **{k: v for k, v in c.items() if k in ("teinte", "lettres", "taille", "lignes", "deux")}}; self.c["teinte"] = self.c["teinte"] if self.c["teinte"] in TEINTES else "jour"
        self.l = None; self.voix = None; self.e = None; self.trav = None; self.retour = []; self.stop = False; self.g = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE); self.b.pack_start(self.g, True, True, 0); self.accueil = V(12); self.accueil.set_border_width(16); self.g.add_named(self.accueil, "accueil"); b, self.b = self.b, self.accueil
        o = [self.onglet(k, t) for k, t in (("livres", "Mes livres"), ("articles", "Articles"), ("gratuits", "Livres gratuits"), ("encyclopedie", "Encyclopédie"))]; self.b = b; self.o_livres(o[0]); self.o_articles(o[1]); self.o_gratuits(o[2]); self.o_encyclopedie(o[3]); self.liseuse(); self.p.connect("notify::visible-child-name", lambda *_: self.change()); self.connect("key-press-event", self.touche); self.connect("destroy", lambda *_: (self.tais(), setattr(self, "stop", True))); self.drag_dest_set(Gtk.DestDefaults.ALL, [Gtk.TargetEntry.new("text/uri-list", 0, 0)], Gdk.DragAction.COPY); self.connect("drag-data-received", lambda _w, _c, _x, _y, d, *_: self.recoit([urllib.parse.unquote(u[7:]) for u in d.get_uris() if u.startswith("file://")]))
        GLib.idle_add(lambda: (self.debut(a), False)[1])
    def debut(self, a):
        self.etagere()
        if a[:1] == ["--chercher"]: self.p.set_visible_child_name("encyclopedie"); self.ce.set_text(" ".join(a[1:])); self.cherche_zim(True)
        elif a and a[0].startswith(("http://", "https://")): self.p.set_visible_child_name("articles"); self.garde(a[0])
        elif a: f = urllib.parse.unquote(a[0][7:]) if a[0].startswith("file://") else a[0]; self.lis(f)
    def change(self):
        n = self.p.get_visible_child_name(); {"livres": self.etagere, "articles": self.liste_articles, "gratuits": self.ouvre_gratuits, "encyclopedie": self.ouvre_zim}[n]()
    # --- mes livres
    def o_livres(self, b):
        h = Gtk.Box(spacing=8); b.add(h); self.cl = Gtk.SearchEntry(placeholder_text=tr("Titre ou auteur…"), hexpand=True); h.add(self.cl); self.cl.connect("search-changed", lambda *_: self.etagere()); self.bouton("Ajouter des livres", lambda: self.recoit(self.fichiers("Ajouter des livres", ["*" + e for e in B.GENRES] + ["*" + e.upper() for e in B.GENRES])), h, True); self.zv = V(8); b.add(self.zv); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); b.pack_start(s, True, True, 0); self.fl = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, valign=Gtk.Align.START, max_children_per_line=12, column_spacing=10, row_spacing=14); s.add(self.fl); self.vus = None
    def etagere(self):
        q = B.plat(self.cl.get_text()); self.num = n = getattr(self, "num", 0) + 1; v = self.zv; self.vide(v); A = B.ailleurs()
        if A and not q: c = self.carte(v); c.pack_start(self.lab(tr("{0} livre(s) dans Téléchargements").replace("{0}", str(len(A))), None, True), True, True, 0); self.bouton("Les ranger ici", lambda: self.recoit(A, True), c)
        v.show_all()
        def travail(): return [(f, B.fiche(f), B.ou(f)) for f in B.livres()]
        def fini(L, e):
            if n != self.num: return
            self.vide(self.fl); L = [x for x in L or [] if q in B.plat(x[1]["titre"] + " " + x[1]["auteur"])]
            for f, d, o in L: self.fl.add(self.tranche(f, d, o))
            if not L: v.add(self.lab("Rien trouvé." if q else "Ta bibliothèque est vide. Ajoute tes livres, ou choisis-en dans « Livres gratuits ».", "petit")); v.show_all()
            self.fl.show_all()
        self.fond(travail, fini)
    def tranche(self, f, d, o):
        b = Gtk.Button(relief=Gtk.ReliefStyle.NONE); k = V(5); b.add(k); c = f"{B.DOS}/fiches/{B.cle(f)}.png"; i = None
        if d.get("couv"):
            try: i = Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file(c))
            except GLib.Error: pass
        if not i: i = Gtk.DrawingArea(); i.set_size_request(145, 210); i.connect("draw", self.fausse, d["titre"], d["auteur"])
        i.set_valign(Gtk.Align.END); i.set_halign(Gtk.Align.CENTER); z = V(0); z.set_size_request(150, 215); z.pack_end(i, False, False, 0); k.add(z); t = self.lab(d["titre"], None, True, .5); t.set_lines(2); t.set_ellipsize(Pango.EllipsizeMode.END); t.set_max_width_chars(17); t.set_justify(Gtk.Justification.CENTER); k.add(t); p = o.get("part"); s = tr("Verrouillé" if d["souci"] == "verrou" else "Abîmé") if d.get("souci") else tr("Terminé") if o.get("fini") else f"{round(p * 100)} %" if p else d["auteur"]; u = self.lab(s, "petit", True, .5); u.set_ellipsize(Pango.EllipsizeMode.END); u.set_line_wrap(False); u.set_max_width_chars(17); k.add(u); b.set_tooltip_text(d["titre"] + (" · " + d["auteur"] if d["auteur"] else "")); b.connect("clicked", lambda *_: self.lis(f)); b.connect("button-press-event", lambda _w, e: e.button == 3 and (self.menu(f, d, e), True)[1]); b.connect("popup-menu", lambda _w: (self.menu(f, d, None), True)[1]); return b
    def fausse(self, w, g, t, a):
        """une couverture pour les livres qui n'en ont pas"""
        L, H = w.get_allocated_width(), w.get_allocated_height(); n = sum(map(ord, t)); C = ((.18, .22, .5), (.42, .14, .36), (.1, .36, .38), (.45, .26, .1), (.2, .36, .18), (.4, .12, .16)); r, v, b = C[n % 6]; g.set_source_rgb(r, v, b); g.paint(); g.set_source_rgba(1, 1, 1, .25); g.set_line_width(2); g.rectangle(8, 8, L - 16, H - 16); g.stroke(); l = w.create_pango_layout(t); gi.require_version("PangoCairo", "1.0"); from gi.repository import PangoCairo; l.set_font_description(Pango.FontDescription("Noto Serif Bold 11")); l.set_width((L - 32) * Pango.SCALE); l.set_height(-6); l.set_ellipsize(Pango.EllipsizeMode.END); l.set_wrap(Pango.WrapMode.WORD_CHAR); l.set_alignment(Pango.Alignment.CENTER); g.set_source_rgb(1, 1, 1); g.move_to(16, 30); PangoCairo.show_layout(g, l)
        if a: l.set_font_description(Pango.FontDescription("Noto Sans 8")); l.set_text(a, -1); l.set_height(-2); g.move_to(16, H - 44); PangoCairo.show_layout(g, l)
    def menu(self, f, d, e):
        m = Gtk.Menu()
        def x(t, g): i = Gtk.MenuItem(label=t); i.connect("activate", lambda *_: g()); m.append(i)
        x(tr("Lire"), lambda: self.lis(f)); x(tr("Marquer comme terminé"), lambda: (B.marque(f, fini=True, part=1), self.etagere()))
        for n, o in B.liseuses(): x(tr("Copier sur {0}").replace("{0}", n), lambda n=n, o=o: self.envoie(f, n, o))
        if os.path.exists("/usr/bin/kdeconnect-cli"): x(tr("Envoyer sur mon téléphone"), lambda: subprocess.Popen(["djet-telepathie", f], start_new_session=True))
        x(tr("Montrer dans le dossier"), lambda: subprocess.Popen(["xdg-open", os.path.dirname(f)], start_new_session=True)); x(tr("Mettre à la corbeille"), lambda: self.jette(f, d)); m.show_all(); m.attach_to_widget(self); m.popup_at_pointer(e)
    def jette(self, f, d):
        if self.sur(tr("Mettre « {0} » à la corbeille ?").replace("{0}", d["titre"]), "Mettre à la corbeille"):
            try: Gio.File.new_for_path(f).trash(None)
            except GLib.Error: self.dit(tr("Je n'ai pas pu mettre ce livre à la corbeille."))
            self.etagere()
    def envoie(self, f, n, o):
        import shutil
        if n == "Kindle" and not f.lower().endswith((".pdf", ".txt")): self.dit(tr("Une Kindle branchée en USB ne lit pas ce format. Passe par « Envoyer vers Kindle » sur le site d'Amazon.")); return
        def fini(r, e): self.dit(tr("Copié. Pense à éjecter la liseuse avant de la débrancher.") if not e else tr("La copie n'a pas abouti."))
        self.fond(lambda: (shutil.copyfile(f, f"{o}/{os.path.basename(f)}"), os.sync()), fini)
    def recoit(self, F, bouge=False):
        F = [f for f in F if f.lower().endswith(B.GENRES)]
        F and self.fond(lambda: [B.ajoute(f, bouge) for f in F], lambda r, e: (self.p.set_visible_child_name("livres"), self.etagere(), e and self.dit(erreur("place"))))
    # --- les articles
    def o_articles(self, b):
        h = Gtk.Box(spacing=8); b.add(h); self.ca = Gtk.Entry(placeholder_text=tr("Colle l'adresse d'un article…"), hexpand=True); h.add(self.ca); self.ca.connect("activate", lambda *_: self.garde(self.ca.get_text())); self.ba = self.bouton("Garder", lambda: self.garde(self.ca.get_text()), h, True); self.za = V(6); b.add(self.za); self.ze = self.liste(b); self.w = None
    def liste_articles(self, propose=True):
        z = self.ze; self.vide(z); p = self.za
        if propose and not self.w:
            self.vide(p); u = B.adresse(Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text())
            if u and not any(B.lire(a + "/fiche.json", {}).get("url") == u for a in B.articles()): c = self.carte(p); l = self.lab(u, "petit", True); l.set_line_wrap(False); l.set_ellipsize(Pango.EllipsizeMode.MIDDLE); c.pack_start(l, True, True, 0); self.bouton("Garder l'article copié", lambda: self.garde(u), c)
            p.show_all()
        A = B.articles()
        for a in A:
            m = B.lire(a + "/fiche.json", {}); o = B.ou(a); c = self.carte(z); x = Gtk.Button(relief=Gtk.ReliefStyle.NONE); k = V(2); x.add(k); t = self.lab(m.get("titre", ""), None, True); t.set_max_width_chars(70); k.add(t); k.add(self.lab(" · ".join(y for y in (m.get("site", ""), f"{m.get('minutes', 1)} min", tr("Lu") if o.get("fini") else "") if y), "petit", True)); x.connect("clicked", lambda _, a=a: self.lis(a)); c.pack_start(x, True, True, 0); c.add(self.icone("web-browser-symbolic", "Ouvrir la page d'origine", lambda m=m: Gtk.show_uri_on_window(self, m.get("url", ""), Gdk.CURRENT_TIME))); c.add(self.icone("edit-delete-symbolic", "Retirer", lambda a=a: (__import__("shutil").rmtree(a, True), self.liste_articles(False))))
        if not A: z.add(self.lab("Copie l'adresse d'un article dans ton navigateur, puis viens ici : je le garde sans les publicités, pour le lire plus tard, même sans Internet.", "petit"))
        z.show_all()
    def garde(self, u):
        u = B.adresse(u); p = self.za; self.vide(p)
        if not u: p.add(self.lab("Ce n'est pas l'adresse d'une page. Elle commence par https://", "alerte")); p.show_all(); return
        if self.w: self.w.destroy()
        p.add(self.lab("Je récupère l'article…", "petit")); p.show_all(); self.ca.set_text(""); c = W.WebContext.new_ephemeral(); w = self.w = W.WebView.new_with_context(c); w.get_settings().set_enable_media(False); w.set_size_request(1000, 800); f = self.wf = Gtk.OffscreenWindow(); f.add(w); f.show_all(); etat = {"n": 0}
        def fin(e=None):
            if self.w is not w: return
            self.w = None; f.destroy(); self.vide(p); e and p.add(self.lab(erreur(e), "alerte")); p.show_all(); self.liste_articles(False)
        def recu(v, r):
            if self.w is not w: return
            try: j = json.loads(v.evaluate_javascript_finish(r).to_string())
            except (GLib.Error, ValueError, TypeError): j = None
            if not j or len(j.get("content") or "") < 500:
                etat["n"] += 1
                if etat["n"] < 6: GLib.timeout_add(1200, lambda: (extrait(), False)[1]); return
            if not j: fin("vide"); return
            self.fond(lambda: B.garde(j, v.get_uri()), lambda _r, e: fin(e))
        def extrait():
            if self.w is w: w.evaluate_javascript(open(P + "/readability.js").read() + ";(()=>{const r=new Readability(document.cloneNode(true)).parse();return JSON.stringify(r&&{title:r.title,content:r.content,byline:r.byline,siteName:r.siteName,lang:r.lang||document.documentElement.lang})})()", -1, None, None, None, recu)
        def charge(_, e): e == W.LoadEvent.FINISHED and not etat.get("lu") and (etat.update(lu=1), GLib.timeout_add(700, lambda: (extrait(), False)[1]))
        w.connect("load-changed", charge); w.connect("load-failed", lambda _w, _e, _u, x: (x.code != 302 and GLib.idle_add(lambda: (fin("reseau"), False)[1]), True)[1]); w.connect("web-process-terminated", lambda *_: fin("vide")); GLib.timeout_add_seconds(25, lambda: (not etat.get("lu") and self.w is w and (etat.update(lu=1), extrait()), False)[1]); GLib.timeout_add_seconds(60, lambda: (self.w is w and fin("reseau"), False)[1]); w.load_uri(u)
    # --- les livres gratuits
    def o_gratuits(self, b):
        h = Gtk.Box(spacing=8); b.add(h); self.cg = Gtk.SearchEntry(placeholder_text=tr("Titre ou auteur…"), hexpand=True); h.add(self.cg); self.cg.connect("search-changed", lambda *_: self.liste_gratuits()); self.lg = Gtk.ComboBoxText(); [self.lg.append(k, NOMS.get(k, k)) for k in B.CODES if k not in ("ar", "tr")]; self.lg.set_active_id(CODE if CODE not in ("ar", "tr") else "en"); self.lg.get_accessible().set_name(tr("Langue")); h.add(self.lg); self.lg.connect("changed", lambda *_: self.liste_gratuits()); self.zg = self.liste(b); b.add(self.lab("Livres du Projet Gutenberg dont les auteurs sont morts depuis plus de 70 ans.", "petit"))
    def ouvre_gratuits(self):
        z = self.zg
        if not B.liste_vieille() or getattr(self, "lp", False): self.liste_gratuits(); return
        self.lp = True; self.vide(z); z.add(self.lab("Je récupère la liste des livres (6 Mo)…", "petit")); z.show_all()
        def fini(r, e):
            self.lp = False
            if e and not os.path.exists(B.LISTE): self.vide(z); z.add(self.lab(erreur("reseau"), "alerte")); self.bouton("Réessayer", self.ouvre_gratuits, z); z.show_all()
            else: self.liste_gratuits()
        self.fond(B.prend_liste, fini)
    def liste_gratuits(self):
        if not os.path.exists(B.LISTE): return
        q = self.cg.get_text().strip(); l = self.lg.get_active_id(); self.ng = n = getattr(self, "ng", 0) + 1
        def fini(R, e):
            if n != self.ng: return
            z = self.zg; self.vide(z)
            for num, t, a in R or []: c = self.carte(z); k = V(0); c.pack_start(k, True, True, 0); x = self.lab(t, None, True); x.set_max_width_chars(70); k.add(x); k.add(self.lab(a, "petit", True)); b = self.bouton("Prendre", lambda: 0, c); b.connect("clicked", lambda b, num=num, t=t: self.prend(b, num, t))
            if not R: z.add(self.lab("Rien trouvé.", "petit"))
            z.show_all()
        CH = {"fr": "aventures", "en": "adventures", "es": "novela", "de": "märchen", "it": "romanzo", "pt": "romance", "nl": "verhalen", "pl": ""}; self.fond(lambda: B.gratuits(q or CH.get(l, ""), l), fini)
    def prend(self, b, num, t):
        b.set_sensitive(False); b.set_label("…")
        def fini(f, e): b.set_label(tr("Lire") if f else tr("Réessayer")); b.set_sensitive(True); f and setattr(b, "livre", f)
        if getattr(b, "livre", None): b.set_label(tr("Lire")); b.set_sensitive(True); self.lis(b.livre); return
        self.fond(lambda: B.prend_livre(num, t, lambda x: GLib.idle_add(lambda: (b.set_label(f"{round(x * 100)} %"), False)[1])), fini)
    # --- l'encyclopédie
    def o_encyclopedie(self, b):
        h = Gtk.Box(spacing=6); b.add(h); self.hz = h; self.bz = self.icone("go-previous-symbolic", "Page d'avant", self.recule_zim); h.add(self.bz); h.add(self.icone("go-home-symbolic", "Accueil", lambda: self.va_zim(self.e.accueil()))); self.ce = Gtk.SearchEntry(placeholder_text=tr("Chercher un sujet…"), hexpand=True); h.add(self.ce); self.ce.connect("search-changed", lambda *_: self.cherche_zim()); self.ce.connect("activate", lambda *_: self.cherche_zim(True)); self.kz = Gtk.ComboBoxText(); h.add(self.kz); self.kz.connect("changed", lambda *_: self.choisit_zim()); h.add(self.icone("media-playlist-shuffle-symbolic", "Un article au hasard", lambda: self.va_zim(self.e.hasard()))); h.add(self.icone("list-add-symbolic", "Ajouter une encyclopédie", lambda: self.catalogue())); self.sz = Gtk.Stack(); b.pack_start(self.sz, True, True, 0); self.vz = V(8); self.sz.add_named(self.vz, "catalogue"); r = V(0); self.rz = self.liste(r, 2); self.sz.add_named(r, "resultats"); self.fz = Gtk.Frame(shadow_type=Gtk.ShadowType.NONE); self.sz.add_named(self.fz, "page"); self.pz = None; self.hist = []
    def ouvre_zim(self):
        Z = B.zims(); self.hz.set_visible(bool(Z))
        if not Z: self.e = None; self.catalogue(); return
        if self.e and self.e.f in Z: return
        self.fz_ = True; self.kz.remove_all(); self.T = {}
        for f in Z:
            try: self.T[f] = B.Encyclopedie(f); self.kz.append(f, self.T[f].titre)
            except Exception: continue
        self.fz_ = False; d = B.conf().get("zim"); self.kz.set_active_id(d if d in self.T else next(iter(self.T), None)); self.kz.set_visible(len(self.T) > 1)
    def choisit_zim(self):
        if getattr(self, "fz_", False) or not self.kz.get_active_id(): return
        self.e = self.T[self.kz.get_active_id()]; B.conf(zim=self.e.f); self.hist = []
        if not self.pz: self.pz = Page(self, "zim"); Page.sources["zim"] = self.sert_zim; self.fz.add(self.pz); self.fz.show_all()
        self.va_zim(self.e.accueil()) if not self.ce.get_text().strip() else self.cherche_zim(True)
    def sert_zim(self, n): b, t, _ = self.e.page(n); return b, t
    def va_zim(self, n, ancre="", garde=True):
        if not n: return
        try: n = self.e.page(n)[2]
        except KeyError: return
        garde and self.hist[-1:] != [n] and self.hist.append(n); self.bz.set_sensitive(len(self.hist) > 1); self.pz.load_uri("zim://e/" + urllib.parse.quote(n) + ("#" + ancre if ancre else "")); self.sz.set_visible_child_name("page")
    def recule_zim(self):
        if self.sz.get_visible_child_name() != "page" and self.hist: self.sz.set_visible_child_name("page"); return
        if len(self.hist) > 1: self.hist.pop(); self.va_zim(self.hist[-1], garde=False)
    def cherche_zim(self, premier=False):
        q = self.ce.get_text().strip()
        if not self.e: self.ouvre_zim()
        if not self.e or len(q) < 2 or q == getattr(self, "qz", None) and not premier: return
        self.qz = q; self.nz = n = getattr(self, "nz", 0) + 1; E = [self.e] + [x for x in self.T.values() if x is not self.e]
        def fini(R, x):
            if n != self.nz: return
            z = self.rz; self.vide(z)
            def va(e, c): self.change_zim(e); self.va_zim(c)
            u = next((r for r in R or [] if B.plat(q) in (B.plat(r[0]), B.plat(r[2]))), None)
            if premier and u: va(u[3], u[1]); return
            for t, c, _, e in R or []: b = Gtk.Button(relief=Gtk.ReliefStyle.NONE); k = V(0); b.add(k); k.add(self.lab(t, None, True)); len(E) > 1 and k.add(self.lab(e.titre, "petit", True)); b.connect("clicked", lambda _, e=e, c=c: va(e, c)); z.add(b)
            if not R: z.add(self.lab("Rien trouvé.", "petit"))
            z.show_all(); self.sz.set_visible_child_name("resultats")
        self.fond(lambda: [(*r, e) for e in E for r in e.cherche(q, 30 if e is E[0] else 8)], fini)
    def change_zim(self, e):
        if e is self.e: return
        self.fz_ = True; self.kz.set_active_id(e.f); self.fz_ = False; self.e = e; self.hist = []; B.conf(zim=e.f)
    def catalogue(self):
        v = self.vz; self.sz.set_visible_child_name("catalogue")
        if self.trav: return
        self.vide(v); v.add(self.lab("Une encyclopédie entière sur ton PC : choisis-la une fois, elle marche ensuite sans Internet.", None)); h = Gtk.Box(spacing=8); v.add(h); c = Gtk.SearchEntry(placeholder_text=tr("Filtrer…"), hexpand=True); h.add(c); l = Gtk.ComboBoxText(); [l.append(k, NOMS.get(k, k)) for k in B.CODES]; l.set_active_id(CODE); h.add(l); self.zt = V(6); v.add(self.zt); z = self.liste(v); F = {"mini": "les débuts d'articles", "nopic": "sans les images", "maxi": "avec les images"}; I = {re.sub(r"_\d{4}-\d\d\.zim$", "", os.path.basename(f)): f for f in B.zims()}; R = []
        def montre():
            self.vide(z); q = B.plat(c.get_text()); vus = 0
            for f in B.zims() if not q else ():
                k = self.carte(z); t = self.T[f].titre if f in getattr(self, "T", {}) else os.path.basename(f); k.pack_start(self.lab(t + " · " + taille(os.path.getsize(f) / 1e6), "bien", True), True, True, 0); k.add(self.icone("edit-delete-symbolic", "Retirer cette encyclopédie", lambda f=f, t=t: self.retire_zim(f, t)))
            for n, fo, t, m, u, a in R:
                if q not in B.plat(t + " " + n) or re.sub(r"_\d{4}-\d\d\.zim$", "", os.path.basename(u)) in I: continue
                vus += 1
                if vus > 40: break
                k = self.carte(z); x = V(0); k.pack_start(x, True, True, 0); x.add(self.lab(t, None, True)); x.add(self.lab(" · ".join(y for y in (tr(F[fo]) if fo in F else "", tr("{0} articles").replace("{0}", f"{a:,}".replace(",", " ")) if a else "") if y), "petit", True)); k.add(self.lab(taille(m), "petit", True)); self.bouton("Ajouter", lambda t=t, u=u: self.prend_zim(t, u), k)
            z.show_all()
        def charge(*_):
            self.vide(z); z.add(self.lab("Je regarde ce qui existe…", "petit")); z.show_all(); g = l.get_active_id()
            def fini(r, e):
                if g != l.get_active_id(): return
                R[:] = r or []; montre()
                if e: z.add(self.lab(erreur("reseau"), "alerte")); self.bouton("Réessayer", charge, z); z.show_all()
            self.fond(lambda: B.catalogue_zim(g), fini)
        c.connect("search-changed", lambda *_: montre()); l.connect("changed", charge); v.show_all(); charge()
    def prend_zim(self, t, u):
        if self.trav: return
        self.trav = u; self.stop = False; z = self.zt; self.vide(z); c = self.carte(z); k = V(4); c.pack_start(k, True, True, 0); k.add(self.lab(t, None, True)); b = Gtk.ProgressBar(); k.add(b); self.bouton("Arrêter", lambda: setattr(self, "stop", True), c); z.show_all()
        def fini(f, e):
            self.trav = None; self.vide(z)
            if e: z.add(self.lab(erreur(e), "alerte")); self.bouton("Réessayer", lambda: self.prend_zim(t, u), z); z.show_all()
            else: B.conf(zim=f); self.e = None; self.ouvre_zim()
        self.fond(lambda: B.prend_zim(u, lambda x: GLib.idle_add(lambda: (b.set_fraction(x), False)[1]), lambda: self.stop), fini)
    def retire_zim(self, f, t):
        if self.sur(tr("Retirer « {0} » de ce PC ?").replace("{0}", t), "Retirer"): self.T.pop(f, None); self.e = None if self.e and self.e.f == f else self.e; os.remove(f); self.e or self.ouvre_zim(); self.catalogue()
    # --- la liseuse
    def liseuse(self):
        b = V(0); self.g.add_named(b, "livre"); h = Gtk.Box(spacing=4); h.set_border_width(6); b.add(h); h.add(self.icone("go-previous-symbolic", "Retour à la bibliothèque", self.ferme)); self.tl = self.lab("", None, True); self.tl.set_line_wrap(False); self.tl.set_ellipsize(Pango.EllipsizeMode.END); h.pack_start(self.tl, True, True, 6)
        def pop(i, t, f): x = Gtk.MenuButton(relief=Gtk.ReliefStyle.NONE); x.add(Gtk.Image.new_from_icon_name(i, Gtk.IconSize.BUTTON)); x.set_tooltip_text(tr(t)); x.get_accessible().set_name(tr(t)); p = Gtk.Popover.new(x); k = V(8); k.set_border_width(12); p.add(k); x.set_popover(p); h.add(x); x.connect("toggled", lambda w: w.get_active() and (self.vide(k), f(k), k.show_all())); return x
        self.br = self.icone("edit-undo-symbolic", "Revenir où j'étais", self.revient); h.add(self.br); self.bs = pop("view-list-symbolic", "Sommaire et repères", self.p_sommaire); self.bc = pop("edit-find-symbolic", "Chercher dans le livre", self.p_cherche); self.bv = self.icone("audio-volume-high-symbolic", "Lire à voix haute", self.parle); h.add(self.bv); self.bm = self.icone("bookmark-new-symbolic", "Poser un repère ici", self.repere); h.add(self.bm); pop("preferences-desktop-font-symbolic", "Taille et couleurs", self.p_style); h.add(self.icone("view-fullscreen-symbolic", "Plein écran", self.plein))
        self.sl = Gtk.Stack(); b.pack_start(self.sl, True, True, 0); self.fp = Gtk.Frame(shadow_type=Gtk.ShadowType.NONE); ov = Gtk.Overlay(); ov.add(self.fp); self.sl.add_named(ov, "texte"); self.pl = Planche(self); self.sl.add_named(self.pl, "images"); self.pg = None; self.zc = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER, valign=Gtk.Align.END, margin_bottom=14); self.zc.get_style_context().add_class("fiche"); self.zc.set_no_show_all(True); ov.add_overlay(self.zc); d = Gtk.Box(spacing=10); d.set_border_width(6); b.add(d); self.gl = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 1, .001); self.gl.set_draw_value(False); self.gl.get_accessible().set_name(tr("Avancement")); self.gl.connect("change-value", self.glisse); d.pack_start(self.gl, True, True, 6); self.tp = self.lab("", "petit", True); d.add(self.tp); self.hb, self.db = h, d
    def lis(self, f):
        try: l = B.ouvrir_livre(f)
        except B.Erreur as e: self.dit(erreur(e)); return
        except Exception: self.dit(erreur("abime")); return
        self.tais(); self.l = l; self.f = f; self.retour = []; self.br.set_sensitive(False); self.choix_ = ""; self.zc.hide(); o = B.ou(f); self.tl.set_text(l.titre + (" · " + l.auteur if l.auteur else "")); self.bc.set_visible(not isinstance(l, B.Images)); self.bv.set_visible(not isinstance(l, B.Images)); self.g.set_visible_child_name("livre")
        if l.genre == "images": self.sl.set_visible_child_name("images"); self.pl.ouvre(l, o.get("ch", 0)); self.pl.grab_focus(); return
        self.sl.set_visible_child_name("texte")
        if not self.pg: self.pg = Page(self, "livre"); self.fp.add(self.pg); self.fp.show_all()
        Page.sources["livre"] = l.page; self.chapitre(min(o.get("ch", 0), len(l.pages) - 1), part=o.get("dans", 0)); self.pg.grab_focus()
    def chapitre(self, i, part=0, ancre=None, trouve=None): self.ch = i; self.att = (part, ancre, trouve); self.pg.load_uri("livre://l/" + urllib.parse.quote(self.l.pages[i]) + f"?{time.time()}")
    def zim_actif(self): return self.g.get_visible_child_name() == "accueil"
    def message(self, m):
        if self.zim_actif():
            if m.get("pret"): self.regle_zim()
            return
        if not self.l: return
        if m.get("pret") and self.l.genre == "texte":
            self.regle(); p, a, t = self.att; self.pg.js("djet.surligne(" + json.dumps([x[1:3] for x in B.ou(self.f).get("marques", []) if x[0] == self.ch]) + ")")
            if t: self.pg.js(f"djet.trouve({json.dumps(t[0])},{t[1]})")
            elif a is not None: self.pg.js(f"djet.ancre({json.dumps(a)})")
            else: self.pg.js(f"djet.part({p})")
            if self.voix == "suite": self.pg.js("djet.paroles()")
        elif "large" in m: self.regle()
        elif "total" in m: self.avance(m["page"], m["total"])
        elif "bord" in m:
            i = self.ch + m["bord"]
            if 0 <= i < len(self.l.pages): self.chapitre(i, 0 if m["bord"] > 0 else 1)
            elif m["bord"] > 0: B.marque(self.f, fini=True, part=1)
        elif "choisi" in m: self.choisi(m["choisi"])
        elif "marque" in m and min(m["marque"]) >= 0 and m["marque"][1] > m["marque"][0]: L = B.ou(self.f).get("marques", []) + [[self.ch, *m["marque"], m["texte"]]]; B.marque(self.f, marques=L[-500:]); self.pg.js("djet.surligne(" + json.dumps([x[1:3] for x in L if x[0] == self.ch]) + ")"); self.zc.hide()
        elif "paroles" in m: self.commence(m["paroles"])
    def plante(self): self.g.get_visible_child_name() == "livre" and self.l and self.l.genre == "texte" and self.chapitre(self.ch)
    def regle(self): self.pg.js(f"djet.regle({json.dumps(style(self.c, True, self.pg.get_allocated_width()))}, true)"); c = Gdk.RGBA(); c.parse(TEINTES[self.c['teinte']][0]); self.pg.set_background_color(c)
    def regle_zim(self): n = self.c["teinte"] == "nuit" and self.hist[-1:] != [self.e.accueil()]; self.pz.js("djet.regle(" + json.dumps(f"html {{ font-size: {round(self.c['taille'] * .8)}px; }} body {{ max-width: 60rem; margin: 0 auto !important; padding: 12px 24px 60px !important; }} " + ("html { background: #fff; min-height: 100vh; filter: invert(.9) hue-rotate(180deg); } img, video { filter: invert(1) hue-rotate(180deg); }" if n else "html { background: #fff; }")) + ", false)")
    def avance(self, p, t):
        l = self.l
        if l.genre == "images": part = (p + 1) / t if t > 1 else 1; self.tp.set_text(f"{p + 1} / {t}"); B.marque(self.f, ch=p, part=part, fini=p + 1 + self.pl.deux() >= t)
        else: q = l.poids(); d = p / max(1, t - 1) if t > 1 else 0; part = (sum(q[:self.ch]) + q[self.ch] * ((p + 1) / t)) / sum(q); self.dans = d; self.tp.set_text(f"{p + 1} / {t}  ·  {round(part * 100)} %"); B.marque(self.f, ch=self.ch, dans=round(d, 4), part=round(part, 4), fini=self.ch == len(l.pages) - 1 and p + 1 >= t)
        self.gl.handler_block_by_func(self.glisse); self.gl.set_value(part); self.gl.handler_unblock_by_func(self.glisse); self.part = part
    def glisse(self, _, s, v):
        v = max(0, min(1, v)); l = self.l
        if l.genre == "images": self.pl.va(round(v * (l.nombre - 1))); return False
        q = l.poids(); c = v * sum(q); i = 0
        while i < len(q) - 1 and c > q[i]: c -= q[i]; i += 1
        self.gg and GLib.source_remove(self.gg) if getattr(self, "gg", None) else None
        def va(): self.gg = None; self.note_retour(); self.chapitre(i, c / q[i]) if i != self.ch else self.pg.js(f"djet.part({c / q[i]})"); return False
        self.gg = GLib.timeout_add(180, va); return False
    def note_retour(self): self.retour.append((self.ch, getattr(self, "dans", 0)) if self.l.genre == "texte" else (self.pl.i, 0)); self.retour = self.retour[-30:]; self.br.set_sensitive(True)
    def revient(self):
        if self.retour: i, d = self.retour.pop(); self.br.set_sensitive(bool(self.retour)); self.chapitre(i, d) if self.l.genre == "texte" else self.pl.va(i)
    def lien(self, u):
        s = urllib.parse.urlsplit(u); n = urllib.parse.unquote(s.path.lstrip("/")); a = urllib.parse.unquote(s.fragment)
        if s.scheme == "zim": self.pz.js(f"djet.ancre({json.dumps(a)})") if a and self.hist and n == self.hist[-1] else self.va_zim(n, a)
        elif s.scheme == "livre":
            if n in self.l.pages: self.note_retour(); i = self.l.pages.index(n); self.chapitre(i, ancre=a or None) if i != self.ch else self.pg.js(f"djet.ancre({json.dumps(a)})")
        elif s.scheme in ("http", "https") and self.sur(tr("Ouvrir cette adresse dans le navigateur ?") + "\n\n" + u[:200], "Ouvrir"): Gtk.show_uri_on_window(self, u, Gdk.CURRENT_TIME)
    def choisi(self, t):
        z = self.zc; self.vide(z)
        if not t: z.hide(); return
        court = len(t) < 60; x = self.lab("« " + (t if court else t[:57] + "…") + " »", "petit", True); x.set_line_wrap(False); z.add(x); self.bouton("Surligner", lambda: self.pg.js("djet.choix()"), z); self.bouton("Copier", lambda: (Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(t, -1), z.hide()), z)
        if court and B.zims(): self.bouton("Chercher dans l'encyclopédie", lambda: (self.ferme(), self.ce.set_text(t), self.p.set_visible_child_name("encyclopedie"), self.cherche_zim(True)), z)
        z.set_no_show_all(False); z.show_all(); z.set_no_show_all(True)
    def p_sommaire(self, k):
        s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True); s.set_max_content_height(460); s.set_size_request(380, -1); z = V(1); s.add(z); k.add(s); l = self.l; o = B.ou(self.f); im = l.genre == "images"
        def va(i, a=None, part=None): self.bs.get_popover().popdown(); self.note_retour(); self.pl.va(i) if im else self.chapitre(i, part or 0, a if part is None else None)
        def li(t, f, p=0): b = Gtk.Button(relief=Gtk.ReliefStyle.NONE); x = self.lab(t, None, True); x.set_max_width_chars(44); x.set_margin_start(p * 14); b.add(x); b.connect("clicked", lambda *_: f()); return b
        if o.get("reperes"):
            z.add(self.lab("Mes repères", "section"))
            for r in o["reperes"]: c = Gtk.Box(); c.pack_start(li("🔖  " + r[2], lambda r=r: va(r[0], part=r[1])), True, True, 0); c.add(self.icone("edit-delete-symbolic", "Retirer", lambda r=r: (B.marque(self.f, reperes=[x for x in B.ou(self.f)["reperes"] if x != r]), self.bs.get_popover().popdown()))); z.add(c)
        if o.get("marques"):
            z.add(self.lab("Mes passages surlignés", "section"))
            for m in o["marques"][-60:]: c = Gtk.Box(); c.pack_start(li("🖍  " + m[3][:110], lambda m=m: (self.bs.get_popover().popdown(), self.note_retour(), self.chapitre(m[0], trouve=(m[3][:60].split("\n")[0], 0)))), True, True, 0); c.add(self.icone("edit-delete-symbolic", "Retirer", lambda m=m: (B.marque(self.f, marques=[x for x in B.ou(self.f)["marques"] if x != m]), self.bs.get_popover().popdown(), self.pg.js("djet.surligne(" + json.dumps([x[1:3] for x in B.ou(self.f)["marques"] if x[0] == self.ch]) + ")")))); z.add(c)
        z.add(self.lab("Sommaire", "section")); [z.add(li(t, lambda i=i, a=a: va(i, a or None), p)) for p, t, i, a in l.sommaire[:800]]; l.sommaire or z.add(self.lab("Ce livre n'a pas de sommaire.", "petit"))
    def p_cherche(self, k):
        e = Gtk.SearchEntry(placeholder_text=tr("Un mot, un nom…")); e.set_size_request(400, -1); k.add(e); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True); s.set_max_content_height(420); z = V(1); s.add(z); k.add(s); num = [0]
        def va(i, m, r): self.bc.get_popover().popdown(); self.note_retour(); self.pl.va(i) if self.l.genre == "images" else self.chapitre(i, trouve=(m, r))
        def ch(*_):
            q = e.get_text().strip(); num[0] += 1; n = num[0]; l = self.l
            if len(q) < 2: self.vide(z); return
            def fini(R, x):
                if n != num[0]: return
                self.vide(z); c = {}
                for r in (R or [])[:120]:
                    j = c[r[0]] = c.get(r[0], -1) + 1; b = Gtk.Button(relief=Gtk.ReliefStyle.NONE); w = self.lab(r[1] or tr("Page {0}").replace("{0}", str(r[0] + 1)), None, True); w.set_max_width_chars(48); b.add(w); b.connect("clicked", lambda _, r=r, j=j: va(r[0], q, j)); z.add(b)
                if not R: z.add(self.lab("Rien trouvé.", "petit"))
                z.show_all()
            self.fond(lambda: B.cherche_dans(l, q), fini)
        e.connect("search-changed", ch); e.grab_focus()
    def p_style(self, k):
        def met(**x): self.c.update(x); B.conf(**x); self.regle() if self.l.genre == "texte" else (self.pl.cache.clear(), self.pl.va(self.pl.i))
        def rang(t, L, c): k.add(self.lab(t, "petit")); h = Gtk.Box(spacing=6, homogeneous=True); k.add(h); g = []; [h.add(self.choix(n, v == self.c[c], lambda v=v: met(**{c: v}), g)) for v, n in L]
        rang("Couleur de la page", (("jour", "Jour"), ("sepia", "Sépia"), ("nuit", "Nuit")), "teinte")
        if self.l.genre == "texte":
            k.add(self.lab("Taille du texte", "petit")); h = Gtk.Box(spacing=6, homogeneous=True); k.add(h); [self.bouton(t, lambda d=d: met(taille=max(12, min(44, self.c["taille"] + d))), h).set_halign(Gtk.Align.FILL) for t, d in (("A−", -2), ("A+", 2))]; rang("Interligne", ((1.35, "Serré"), (1.55, "Normal"), (1.9, "Aéré")), "lignes"); k.add(self.lab("Lettres", "petit")); f = Gtk.FlowBox(selection_mode=0, max_children_per_line=3, min_children_per_line=3, homogeneous=True); k.add(f); g = []; [f.add(self.choix(n, v == self.c["lettres"], lambda v=v: met(lettres=v), g)) for v, n, _ in LETTRES]
        d = Gtk.CheckButton(label=tr("Deux pages côte à côte sur un écran large"), active=self.c["deux"]); d.connect("toggled", lambda w: met(deux=w.get_active())); k.add(d)
        if self.l.genre == "images": h = Gtk.Box(spacing=6, homogeneous=True); k.add(h); self.bouton("Agrandir", lambda: self.pl.grossit(1.25), h).set_halign(Gtk.Align.FILL); self.bouton("Réduire", lambda: self.pl.grossit(.8), h).set_halign(Gtk.Align.FILL)
    def choix(self, t, oui, f, g): r = Gtk.RadioButton.new_with_label_from_widget(g[0] if g else None, tr(t)); g.append(r); r.set_mode(False); r.set_active(oui); r.connect("toggled", lambda w: w.get_active() and f()); return r
    def repere(self):
        l = self.l; im = l.genre == "images"; i, d = (self.pl.i, 0) if im else (self.ch, getattr(self, "dans", 0)); n = next((t for _, t, j, _ in reversed(l.sommaire) if j <= i), ""); r = [i, d, (n[:60] + " · " if n else "") + f"{round(getattr(self, 'part', 0) * 100)} %"]; L = B.ou(self.f).get("reperes", []); r in L or B.marque(self.f, reperes=L + [r]); self.tp.set_text(tr("Repère posé"))
    # --- la voix
    def parle(self):
        if self.voix: self.tais(); return
        if self.l.genre == "images": P = [(self.pl.i, t) for t in self.l.paroles(self.pl.i)]; self.commence(P) if P else self.dit(tr("Il n'y a pas de texte à lire sur cette page : c'est une image.")); return
        self.voix = "attend"; self.pg.js("djet.paroles()")
    def commence(self, P):
        if not self.voix and self.l.genre == "texte": return
        self.tais(False); self.file = [(P[i][0], t) for i, t in B.phrases([x[1] for x in P])]; self.bv.get_image().set_from_icon_name("media-playback-stop-symbolic", Gtk.IconSize.BUTTON); self.voix = "suite"; self.dis()
    def dis(self):
        if self.voix is None: return
        if not self.file:
            if self.l.genre == "images":
                if self.pl.i + 1 < self.l.nombre: self.pl.va(self.pl.i + 1); P = [(self.pl.i, t) for t in self.l.paroles(self.pl.i)]; P and self.commence(P); P or self.tais()
                else: self.tais()
            elif self.ch + 1 < len(self.l.pages): self.voix = "suite"; self.chapitre(self.ch + 1)
            else: self.tais()
            return
        import djet_voix as VX
        i, t = self.file.pop(0); self.l.genre == "texte" and self.pg.js(f"djet.lit({i})"); l = self.l.langue if self.l.langue in B.CODES else CODE
        try: v = self.voix = VX.dire(t, l)
        except OSError: self.tais(); return
        GLib.child_watch_add(v.pid, lambda *_: self.voix is v and (setattr(self, "voix", "suite"), self.dis()))
    def tais(self, tout=True):
        v, self.voix = self.voix, None
        if v and not isinstance(v, str):
            try: os.killpg(v.pid, 15)
            except OSError: pass
        self.file = []; subprocess.Popen(["spd-say", "-C"], stderr=subprocess.DEVNULL) if v and tout else None; tout and hasattr(self, "bv") and self.bv.get_image().set_from_icon_name("audio-volume-high-symbolic", Gtk.IconSize.BUTTON); tout and self.pg and self.pg.js("djet.lit(-1)")
    # --- le reste
    def ferme(self): self.tais(); self.zc.hide(); self.l and self.sort(); self.g.set_visible_child_name("accueil"); self.l = None; self.change()
    def sort(self): getattr(self, "grand", False) and self.plein()
    def plein(self): p = getattr(self, "grand", False); self.grand = not p; (self.unfullscreen if p else self.fullscreen)(); [w.set_visible(p) for w in (self.hb, self.db)]
    def touche(self, _, e):
        k = Gdk.keyval_name(e.keyval); ctrl = e.state & Gdk.ModifierType.CONTROL_MASK
        if self.g.get_visible_child_name() != "livre" or not self.l or isinstance(self.get_focus(), Gtk.Entry): return False
        t = (lambda d: self.pl.tourne(d)) if self.l.genre == "images" else (lambda d: self.pg.js(f"djet.tourne({d})")); s = -1 if getattr(self.l, "droite", False) else 1
        if k in ("Right", "KP_Right"): t(s)
        elif k in ("Left", "KP_Left"): t(-s)
        elif k in ("Page_Down", "Down") or k == "space" and not isinstance(self.get_focus(), Gtk.Button): t(1)
        elif k in ("Page_Up", "Up", "BackSpace"): t(-1)
        elif k == "F11" or k == "f" and not ctrl: self.plein()
        elif k == "Escape": self.sort() if getattr(self, "grand", False) else self.ferme()
        elif ctrl and k in ("plus", "equal", "KP_Add", "minus", "KP_Subtract"):
            d = 1 if k in ("plus", "equal", "KP_Add") else -1
            if self.l.genre == "images": self.pl.grossit(1.25 if d > 0 else .8)
            else: self.c["taille"] = max(12, min(44, self.c["taille"] + 2 * d)); B.conf(taille=self.c["taille"]); self.regle()
        elif ctrl and k == "f": self.bc.get_visible() and self.bc.set_active(True)
        elif ctrl and k == "d": self.repere()
        else: return False
        return True
def principal(a): ouvrir(lambda: Biblio(a), b".djet popover { background: #141a3c; } .djet flowboxchild { padding: 2px; } .fiche { background: #141a3c; border-radius: 12px; padding: 8px 12px; border: 1px solid #38427a; }")
