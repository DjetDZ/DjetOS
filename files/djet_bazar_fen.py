"""Le bazar, la fenêtre : regarder, comprendre ce qu'on ajoute, ajouter, et donner les siennes."""
import math, os, re, subprocess, threading, urllib.parse
import djet_bazar as B
from djet_fen import *
from djet_langue import CODE, NOMS
from gi.repository import Gio, GdkPixbuf, Pango
import cairo
L_ = CODE if CODE in NOMS else "en"
CSS6 = b""".djet .fiche { padding: 0; border-radius: 14px; background: rgba(255,255,255,.055); border: 1px solid rgba(255,255,255,.07); box-shadow: none; } .djet .fiche:hover { background: rgba(255,255,255,.12); border-color: rgba(255,255,255,.22); } .djet flowboxchild { background: transparent; padding: 4px; } .djet button.genre { padding: 5px 13px; border-radius: 16px; background: rgba(255,255,255,.06); border: 1px solid transparent; box-shadow: none; } .djet button.genre:hover { background: rgba(255,255,255,.13); } .djet button.genre:checked { background: rgba(251,146,60,.25); border-color: #fb923c; } .djet .pris { color: #4ade80; } .djet .orange { color: #fbbf24; }"""
GENRES = {"paysage": ("Paysages", "Paysage", "djet-horizon", "7c3aed", "f97316"), "affiche": ("Affiches", "Affiche", "djet-pinceau", "db2777", "f59e0b"), "appli": ("Petites applis", "Petite appli", "djet-etincelle", "0891b2", "2563eb"), "rouage": ("Rouages", "Rouage", "djet-rouages", "059669", "0e7490"), "cartes": ("Cartes à réviser", "Cartes à réviser", "djet-mentor", "7c3aed", "2563eb"), "activite": ("Activités", "Activité", "djet-orchestre", "4f46e5", "0ea5e9")}
MOMENTS = {"aube": "Aube", "jour": "Jour", "soir": "Soir", "nuit": "Nuit"}; SORTES = {"suivi": "Carnet", "calcul": "Calculatrice", "compteur": "Compteur", "minuteur": "Minuteur", "tirage": "Tirage au sort", "cases": "Liste à cocher"}
REFUS = {"gros": "Ce fichier est trop gros.", "image": "Une image de cette création ne s'ouvre pas.", "vide": "Cette création est vide.", "nom": "Cette création n'a pas de nom.", "abime": "Ce fichier est abîmé, ou ce n'est pas une création.", "recent": "Cette création demande une version plus récente de DjetOS.", "signature": "Ce qui est arrivé n'a pas la bonne signature. Rien n'a été ajouté.", "reseau": "Le bazar ne répond pas. Vérifie ta connexion Internet, puis réessaie.", "plein": "Tu as déjà douze activités, c'est le maximum."}
MANQUE = {"app": "choisis le logiciel", "dossier": "choisis le dossier", "adresse": "écris l'adresse du site", "texte": "écris le texte"}
def ronde(w, h, dessin, r=13, bas=False):
    """une surface aux coins ronds, en double finesse"""
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w * 2, h * 2); c = cairo.Context(s); c.scale(2, 2)
    for x, y, a, q in ((w - r, r, -90, r), (w - r, h - r, 0, r if bas else 0), (r, h - r, 90, r if bas else 0), (r, r, 180, r)):
        if q: c.arc(x, y, q, math.radians(a), math.radians(a + 90))
        else: c.line_to(w if a == 0 else 0, h)
    c.close_path(); c.clip(); dessin(c); s.set_device_scale(2, 2); return s
def deco(genre, w, h, taille=46):
    """l'image d'une création qui n'en a pas : la couleur de sa famille et l'icône de son outil"""
    a, b = GENRES[genre][3:]; C = lambda x: [int(x[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    def d(c):
        g = cairo.LinearGradient(0, 0, w, h); g.add_color_stop_rgb(0, *C(a)); g.add_color_stop_rgb(1, *C(b)); c.set_source(g); c.paint()
        for x, y, r in ((.88, .1, .5), (.05, 1, .42)): c.set_source_rgba(1, 1, 1, .09); c.arc(x * w, y * h, r * h, 0, 7); c.fill()
        try: p = Gtk.IconTheme.get_default().load_icon(GENRES[genre][2], taille * 2, Gtk.IconLookupFlags.FORCE_SIZE); c.save(); c.translate(w / 2 - taille / 2, h / 2 - taille / 2); c.scale(.5, .5); Gdk.cairo_set_source_pixbuf(c, p, 0, 0); c.paint(); c.restore()
        except GLib.Error: pass
    return ronde(w, h, d, bas=True)
def feuille(b, w, h):
    """une affiche entière, posée sur une table"""
    l = GdkPixbuf.PixbufLoader(); l.write(b); l.close(); p = l.get_pixbuf(); e = min(w * 1.6 / p.get_width(), (h - 14) * 2 / p.get_height()); p = p.scale_simple(round(p.get_width() * e), round(p.get_height() * e), GdkPixbuf.InterpType.BILINEAR)
    def d(c):
        g = cairo.LinearGradient(0, 0, w, h); g.add_color_stop_rgb(0, .25, .20, .42); g.add_color_stop_rgb(1, .12, .11, .27); c.set_source(g); c.paint(); x, y = (w - p.get_width() / 2) / 2, (h - p.get_height() / 2) / 2
        for k in range(6): c.set_source_rgba(0, 0, 0, .07); c.rectangle(x - k + 1, y - k + 3, p.get_width() / 2 + 2 * k - 2, p.get_height() / 2 + 2 * k - 2); c.fill()
        c.translate(x, y); c.scale(.5, .5); Gdk.cairo_set_source_pixbuf(c, p, 0, 0); c.paint()
    return ronde(w, h, d, bas=True)
def photo(b, w, h, tout=False, **k):
    """une image reçue, recadrée pour remplir le cadre, ou entière"""
    l = GdkPixbuf.PixbufLoader(); l.write(b); l.close(); p = l.get_pixbuf(); e = (min if tout else max)(w * 2 / p.get_width(), h * 2 / p.get_height()); p = p.scale_simple(max(1, round(p.get_width() * e)), max(1, round(p.get_height() * e)), GdkPixbuf.InterpType.BILINEAR)
    if tout: w, h = p.get_width() // 2, p.get_height() // 2
    def d(c): c.scale(.5, .5); Gdk.cairo_set_source_pixbuf(c, p, w - p.get_width() / 2, h - p.get_height() / 2 if not tout else 0); c.paint()
    return ronde(w, h, d, **k)
def dit_contenu(d):
    """ce que la création fera, en phrases : [(titre, [lignes])]"""
    g, c = d["genre"], d["contenu"]
    if g == "rouage": import djet_rouages_fen as R; return [("Quand", [R.dit_quand(c["quand"])])] + ([("Seulement si", [R.dit_si(s) for s in c["si"]])] if c["si"] else []) + [("Alors", [R.dit_alors(a) for a in c["alors"]])]
    if g == "appli":
        k = next((c[x] for x in ("champs", "compteurs", "etapes", "elements", "cases") if c.get(x)), []); n = lambda x: x if isinstance(x, str) else x["nom"] + (f" ({x['unite']})" if x.get("unite") else "") + (f" : {x['secondes'] // 60} min {x['secondes'] % 60:02}" if x.get("secondes") else ""); return [(SORTES[c["genre"]], [n(x) for x in k])] + ([("Résultats", [x["nom"] for x in c.get("resultats") or c.get("calculs")])] if c.get("resultats") or c.get("calculs") else [])
    if g == "cartes": return [(tr("{0} cartes").replace("{0}", str(len(c["cartes"]))), ["   →   ".join(x) for x in c["cartes"][:8]] + (["…"] if len(c["cartes"]) > 8 else []))]
    if g == "activite":
        def nom(i):
            try: a = Gio.DesktopAppInfo.new(i)
            except TypeError: a = None
            return a.get_display_name() if a else tr("{0} (pas installé)").replace("{0}", i.removesuffix(".desktop"))
        return [("Ouvre", [nom(i) for i in c["ouvre"]])] + ([("Réglages", [tr(t) for k, t in (("calme", "Notifications coupées"), ("seules", "Les fenêtres se rangent seules")) if c.get(k)])] if c.get("calme") or c.get("seules") else [])
    return []
class Bazar(Fen):
    def __init__(self, fichier=None, genre=None):
        super().__init__("Le bazar", 1010, 700); z = Gdk.Display.get_default().get_monitor(0).get_workarea(); self.resize(min(1010, z.width - 40), min(700, z.height - 60)); self.b.set_border_width(14); self.C = []; self.genre = genre if genre in GENRES else ""; self.vues = {}; self.verrou = threading.Semaphore(4)
        b = self.onglet("voir", "Découvrir"); self.pages = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=140); b.pack_start(self.pages, True, True, 0); v = V(10); self.pages.add_named(v, "tout"); h = Gtk.Box(spacing=8); v.add(h); self.q = Gtk.SearchEntry(placeholder_text=tr("Chercher une création…")); self.q.set_size_request(210, -1); h.add(self.q); self.q.connect("search-changed", lambda *_: (self.g.invalidate_filter(), self.vide_())); s = Gtk.ScrolledWindow(vscrollbar_policy=Gtk.PolicyType.NEVER); s.set_propagate_natural_width(True); gb = Gtk.Box(spacing=6); s.add(gb); h.pack_start(s, True, True, 0); prem = None
        for k, n in (("", "Tout"), *((k, x[0]) for k, x in GENRES.items())): r = Gtk.RadioButton.new_with_label_from_widget(prem, tr(n)); prem = prem or r; r.set_mode(False); r.get_style_context().add_class("genre"); r.set_active(k == self.genre); r.connect("toggled", lambda r, k=k: r.get_active() and self.choisit(k)); gb.add(r)
        self.avis = self.lab("", "petit", True); self.avis.set_no_show_all(True); v.add(self.avis); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); v.pack_start(s, True, True, 0); self.g = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, column_spacing=6, row_spacing=6, max_children_per_line=6, min_children_per_line=2, valign=Gtk.Align.START); s.add(self.g); self.g.set_filter_func(self.garde); self.un = self.liste_dans("un"); self.pris = self.liste(self.onglet("pris", "Mes ajouts"), 8); self.donner = self.liste(self.onglet("donner", "Partager"), 8); self.p.connect("notify::visible-child-name", lambda *_: {"pris": self.page_pris, "donner": self.page_donner}.get(self.p.get_visible_child_name(), lambda: None)())
        self.page_pris(); self.page_donner(); self.recharge(True); fichier and GLib.idle_add(lambda: (self.fichier(fichier), False)[1])
    def liste_dans(self, n): z = V(12); z.set_border_width(4); z.set_margin_end(12); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); s.add(z); self.pages.add_named(s, n); return z
    # --- découvrir
    def recharge(self, vite=False):
        """montre tout de suite ce qu'on connaît déjà, puis demande les nouveautés"""
        def fini(r, e):
            if r: self.C = r[0]["creations"]; self.remplis()
            if vite: self.fond(lambda: B.catalogue(True), lambda r, e: (r and r[0]["creations"] != self.C and (setattr(self, "C", r[0]["creations"]), self.remplis()), self.dit_etat(r, e)))
        self.dit_etat(None, None) if not self.C else None; self.fond(lambda: B.catalogue(False), fini)
    def dit_etat(self, r, e):
        t = "" if r and r[1] else tr("Voici ce que j'avais gardé : le bazar ne répond pas en ce moment.") if self.C and (r or e) else tr(REFUS.get(str(e), REFUS["reseau"])) if e else tr("J'ouvre les étals…"); self.avis.set_text(t); self.avis.set_visible(bool(t))
        if e and not self.C: self.vide(self.g); c = Gtk.FlowBoxChild(); c.add(self.bouton("Réessayer", lambda: self.recharge(True), None, True)); c.cle = None; self.g.add(c); self.g.show_all()
    def choisit(self, k): self.genre = k; self.g.invalidate_filter(); self.vide_()
    def garde(self, c):
        e = c.cle
        if e is None: return True
        t = B._slug(f"{B.dans(e['nom'], L_)} {B.dans(e['mot'], L_)} {e['auteur']}"); return (not self.genre or e["genre"] == self.genre) and all(m in t for m in B._slug(self.q.get_text()).split("-") if self.q.get_text().strip()) and (not e.get("langue") or e["langue"] == L_ or bool(self.q.get_text().strip()))
    def vide_(self): n = sum(1 for c in self.g.get_children() if self.garde(c)); self.C and (self.avis.set_text("" if n else tr("Rien de ce nom pour l'instant.")), self.avis.set_visible(not n))
    def remplis(self):
        self.vide(self.g); P = B.pris(); self.vues = {}; O = list(GENRES); T = {g: [e for e in self.C if e["genre"] == g] for g in O}; L = [T[g][i] for i in range(max([len(x) for x in T.values()] or [0])) for g in O if i < len(T[g])]          # un peu de tout dès le haut de la page
        for e in L:
            b = Gtk.Button(relief=Gtk.ReliefStyle.NONE); b.get_style_context().add_class("fiche"); v = V(0); v.set_border_width(7); b.add(v); im = Gtk.Image.new_from_surface(deco(e["genre"], 214, 122)); v.add(im); w = V(1); w.set_margin_top(7); w.set_margin_start(3); w.set_margin_bottom(2); n = self.lab(B.dans(e["nom"], L_), None, True); n.set_line_wrap(False); n.set_ellipsize(Pango.EllipsizeMode.END); n.set_max_width_chars(22); w.add(n); w.add(self.lab(("✓ " + tr("Ajouté") if e["id"] in P else tr(GENRES[e["genre"]][1])) + (f" · {e['auteur']}" if e["auteur"] else ""), "petit" + (" pris" if e["id"] in P else ""), True)); v.add(w); b.get_accessible().set_name(f"{B.dans(e['nom'], L_)}, {tr(GENRES[e['genre']][1])}"); b.set_tooltip_text(B.dans(e["mot"], L_)); b.connect("clicked", lambda _b, e=e: self.ouvre(e)); c = Gtk.FlowBoxChild(can_focus=False); c.add(b); c.cle = e; self.g.add(c); self.vues[e["id"]] = im
            if e.get("vignette"): threading.Thread(target=self.vignette, args=(e, im), daemon=True).start()
        self.g.show_all()
    def vignette(self, e, im):
        with self.verrou:
            try: s = B.vignette(e)
            except Exception: return
        def met():
            try: im.set_from_surface(feuille(s, 214, 122) if e["genre"] == "affiche" else photo(s, 214, 122, bas=True))
            except (GLib.Error, TypeError): pass
            return False
        GLib.idle_add(met)
    # --- une création
    def ouvre(self, e):
        z = self.un; self.vide(z); self.bouton("← " + tr("Tout voir"), self.retour, z); z.add(self.lab(B.dans(e["nom"], L_), "grand", True)); z.add(self.lab("Je vais la chercher…", "petit")); z.show_all(); self.pages.set_visible_child_name("un"); self.p.set_visible_child_name("voir"); self.fond(lambda: B.traduit(B.telecharge(e), L_), lambda d, x: self.montre(d, e, x))
    def retour(self): self.pages.set_visible_child_name("tout"); self.remplis()
    def fichier(self, f):
        """un .djet reçu d'ailleurs"""
        self.p.set_visible_child_name("voir"); self.pages.set_visible_child_name("un"); self.vide(self.un); self.fond(lambda: B.traduit(B.lit(f), L_), lambda d, x: self.montre(d, None, x))
    def montre(self, d, e, x):
        z = self.un; self.vide(z); self.bouton("← " + tr("Tout voir"), self.retour, z)
        if not d: z.add(self.lab(REFUS.get(str(x), REFUS["abime"]), "alerte")); z.show_all(); return
        i = e["id"] if e else "f-" + B.somme(B.octets(d))[:12]; p = B.pris().get(i); g = d["genre"]; h = Gtk.Box(spacing=20); z.add(h); im = Gtk.Image(valign=Gtk.Align.START); I = d["contenu"].get("images") or {}
        try:
            if g == "affiche": import io, djet_affiche as A; q = A.image(A.Doc(d["contenu"]["doc"], {k: B._64(b) for k, b in I.items()}), 760); o = io.BytesIO(); q.convert("RGB").save(o, "PNG"); im.set_from_surface(photo(o.getvalue(), 330, 380, True, bas=True))
            elif g == "paysage": im.set_from_surface(photo(B._64(I.get("soir") or next(iter(I.values()))), 460, 259, bas=True))
            else: im.set_from_surface(deco(g, 250, 180, 84))
        except Exception: im.set_from_surface(deco(g, 250, 180, 84))
        h.add(im); v = V(6); h.pack_start(v, True, True, 0); v.add(self.lab(d["nom"], "grand", True)); v.add(self.lab(tr(GENRES[g][1]) + (" · " + tr("par {0}").replace("{0}", d["auteur"]) if d["auteur"] else ""), "petit", True)); d["mot"] and v.add(self.lab(d["mot"], None, True)); e or v.add(self.lab("Ce fichier ne vient pas du bazar. Il ne peut contenir aucun programme, mais lis bien ce qu'il fait.", "orange")); l = Gtk.Box(spacing=8); l.set_margin_top(8); v.add(l)
        if p and B.la(p): self.bouton("Ouvrir", lambda: self.lance(p), l, True); self.bouton("Enlever", lambda: self.ote(i) and self.montre(d, e, None), l)
        else: self.bouton("Ajouter", lambda: self.ajoute(d, i, e, l), l, True)
        if g == "paysage" and len(I) > 1:
            r = Gtk.Box(spacing=10); z.add(r)
            for m in B.MOMENTS:
                if m in I: w = V(4); w.add(Gtk.Image.new_from_surface(photo(B._64(I[m]), 218, 123, bas=True))); w.add(self.lab(MOMENTS[m], "petit", x=.5)); r.add(w)
        for t, L in dit_contenu(d):
            z.add(self.lab(t, "section")); [z.add(self.lab(x, None, True)) for x in L]
        e or not B.ecrits(d) or g in ("rouage", "cartes", "appli") or (z.add(self.lab("Textes", "section")), z.add(self.lab("\n".join(B.ecrits(d))[:1500], "petit", True))); z.show_all()
    def ajoute(self, d, i, e, l):
        l.set_sensitive(False)
        try: _, r = B.ajoute(d, i, e["sha256"] if e else "", d["langue"] or "fr")
        except B.Refus as x: l.set_sensitive(True); self.dit(tr(REFUS.get(str(x), REFUS["abime"]))); return
        except Exception as x: l.set_sensitive(True); self.dit(tr("Je n'ai pas réussi à l'ajouter.") + f"\n{x}"); return
        self.montre(d, e, None); r and self.dit(tr("C'est ajouté, mais en pause : il reste une chose à remplir.") + (f" ({tr(MANQUE[r])})" if r in MANQUE else "") + " " + tr("Ouvre Les rouages pour finir."))
    def lance(self, p): c = {"rouage": ["djet-rouages"], "appli": ["djet-etincelle", "--ouvrir", str(p["ref"])], "cartes": ["djet-mentor"], "activite": ["djet-orchestre"], "affiche": ["djet-pinceau", str(p["ref"])], "paysage": ["djet-horizon"]}[p["genre"]]; subprocess.Popen(c, start_new_session=True)
    # --- ce qui est déjà là
    def page_pris(self):
        z = self.pris; self.vide(z); P = B.pris(); N = {e["id"]: e for e in self.C}; n = 0
        for i, p in sorted(P.items(), key=lambda x: x[1].get("date", ""), reverse=True):
            if not B.la(p): continue
            n += 1; c = self.carte(z); c.add(Gtk.Image.new_from_icon_name(GENRES[p["genre"]][2], Gtk.IconSize.DND)); v = V(1); v.add(self.lab(p["nom"], None, True)); v.add(self.lab(tr(GENRES[p["genre"]][1]) + (f" · {p['auteur']}" if p.get("auteur") else ""), "petit", True)); c.pack_start(v, True, True, 0); e = N.get(i)
            if e and p.get("sha256") and e["sha256"] != p["sha256"]: self.bouton("Voir la nouvelle version", lambda e=e: self.ouvre(e), c, True)
            self.bouton("Ouvrir", lambda p=p: self.lance(p), c); self.bouton("Enlever", lambda i=i: self.ote(i) and (self.page_pris(), self.C and self.remplis()), c)
        if not n: z.add(self.lab("Ce que tu ajoutes se retrouve ici, et s'enlève d'un clic."))
        z.show_all()
    def ote(self, i):
        p = B.pris().get(i) or {}; q = B.perte(p) if p else ""
        if q and not self.sur(tr(q).replace("{0}", p.get("nom", "")), "Enlever"): return False
        B.enleve(i); return True
    # --- donner les siennes
    def page_donner(self):
        z = self.donner; self.vide(z); z.add(self.lab("Donne une de tes créations : un petit fichier à envoyer à un proche, ou à proposer au bazar pour tout le monde. Tes données ne partent jamais avec.")); l = Gtk.Box(spacing=8); z.add(l); self.bouton("Une affiche…", self.prend_affiche, l); self.bouton("Mes photos en paysage…", self.prend_photos, l); self.bouton("Ouvrir un fichier reçu…", lambda: (F := self.fichiers("Ouvrir une création", ["*.djet", "*.djet.json"], False)) and self.fichier(F[0]), l); M = B.miennes()
        for g, r, n in M: c = self.carte(z); c.add(Gtk.Image.new_from_icon_name(GENRES[g][2], Gtk.IconSize.DND)); v = V(1); v.add(self.lab(n or tr("Sans nom"), None, True)); v.add(self.lab(GENRES[g][1], "petit")); c.pack_start(v, True, True, 0); self.bouton("Partager…", lambda g=g, r=r, n=n: self.partage(g, r, n), c)
        if not M: z.add(self.lab("Tes rouages, tes petites applis, tes paquets de cartes et tes activités apparaîtront ici.", "petit"))
        z.show_all()
    def prend_affiche(self): F = self.fichiers("Choisir une affiche", ["*.affiche"], False, ou=B.documents("PICTURES")); F and self.partage("affiche", F[0], os.path.splitext(os.path.basename(F[0]))[0])
    def prend_photos(self):
        F = self.fichiers("Choisir de une à quatre photos", ["*.jpg", "*.jpeg", "*.png", "*.webp"], True, ou=B.documents("PICTURES"))[:4]
        if F: F = sorted(F); O = {1: ("jour",), 2: ("jour", "nuit"), 3: ("jour", "soir", "nuit"), 4: B.MOMENTS}[len(F)]; self.partage("paysage", dict(zip(O, F)), "")
    def partage(self, g, r, n):
        w, b = self.dialogue("Partager", "Enregistrer le fichier"); w.set_default_size(560, 520); G = {}
        for k, t, x in (("nom", "Nom", n), ("mot", "En une phrase, à quoi ça sert", ""), ("auteur", "Ton pseudo (facultatif)", "")): b.add(self.lab(t)); G[k] = Gtk.Entry(text=x or "", max_length=60 if k == "nom" else 300 if k == "mot" else 40); G[k].get_accessible().set_name(tr(t)); b.add(G[k])
        try: E = B.ecrits(B.fabrique(g, r, n or "x")) if g != "paysage" else []
        except B.Refus as x: w.destroy(); self.dit(tr(REFUS.get(str(x), REFUS["abime"]))); return
        b.add(self.lab("Voici tout ce qui est écrit dedans. Relis : un nom, une adresse ou un numéro partirait avec." if g != "paysage" else "Le lieu et la date des photos sont retirés. Ne donne que des photos que tu as prises toi-même.", "orange")); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); s.set_size_request(-1, 150); t_ = self.lab("\n".join(E) or "—", "petit", True); t_.set_valign(Gtk.Align.START); s.add(t_); b.pack_start(s, True, True, 0); w.add_button(tr("Proposer au bazar"), 2); b.show_all()
        while (q := w.run()) in (1, 2):
            if G["nom"].get_text().strip(): break
            G["nom"].grab_focus()
        T = {k: x.get_text() for k, x in G.items()}; w.destroy()
        if q not in (1, 2): return
        def fini(f, e):
            if e: self.dit(tr(REFUS.get(str(e), REFUS["abime"])))
            elif q == 1: self.dit(tr("Le fichier est prêt : {0}").replace("{0}", f.replace(B.H + "/", "")) + "\n" + tr("Envoie-le à qui tu veux : un double-clic l'ouvre dans Le bazar.")); subprocess.Popen(["xdg-open", os.path.dirname(f)], start_new_session=True)
            elif self.sur(tr("Le bazar est tenu sur GitHub : il faut y avoir un compte gratuit. J'ouvre la page, tu y glisses le fichier {0}. Ta création sera relue, puis tout le monde pourra l'utiliser et la modifier librement.").replace("{0}", os.path.basename(f)), "D'accord"): subprocess.Popen(["xdg-open", os.path.dirname(f)], start_new_session=True); subprocess.Popen(["xdg-open", "https://github.com/DjetDZ/DjetOS/issues/new?" + urllib.parse.urlencode({"template": "creation.yml", "title": T["nom"]})], start_new_session=True)
        def ecrit(): d = B.fabrique(g, r, T["nom"], T["mot"], T["auteur"], L_); f = B._place(B.documents() + "/" + tr("Partages"), d["nom"], ".djet" if q == 1 else ".djet.json"); open(f, "wb").write(B.octets(d)); return f
        self.fond(ecrit, fini)
