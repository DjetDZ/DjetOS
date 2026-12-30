"""La fenêtre du foyer : la maison pièce par pièce, les ambiances, et les appareils."""
import threading, time
from djet_fen import *
from gi.repository import GdkPixbuf, Pango
import djet_foyer as F
from djet_langue import CODE
PLUS = b""".tuile { background: rgba(255,255,255,.055); border-radius: 16px; border: 1px solid rgba(160,180,255,.09); padding: 10px 12px; } .tuile.allumee { background: rgba(255,214,120,.13); border-color: rgba(255,214,120,.35); } .tuile.absente { opacity: .55; } .djet .degres { font-size: 24px; font-weight: bold; } .djet button.rond { border-radius: 22px; min-width: 42px; min-height: 42px; padding: 0; } .djet button.pastille { border-radius: 17px; min-width: 32px; min-height: 32px; padding: 0; } .djet scale { padding: 2px 6px; } .djet scale slider { background: #e6ebff; border: none; min-width: 14px; min-height: 14px; }"""
D = {"lampe": "M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2V16.500h5v-.6c0-.8.4-1.500 1-2A6 6 0 0 0 12 3Z M9.800 19h4.400 M10.600 21.200h2.800", "prise": "M12 3v8 M6.800 6.200a7.800 7.800 0 1 0 10.400 0", "chauffage": "M5 6v12 M9.700 6v12 M14.300 6v12 M19 6v12 M3.500 8.500h17 M3.500 15.500h17", "volet": "M4 4.500h16 M5.500 4.500v15 M18.500 4.500v15 M5.500 8.500h13 M5.500 12.200h13 M5.500 16h13"}
CACHE = {}
def dessin(g, c, t=24):
    if (g, c, t) not in CACHE:
        l = GdkPixbuf.PixbufLoader.new_with_type("svg"); l.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{t}" height="{t}" viewBox="0 0 24 24"><path d="{D[g]}" fill="{c if g == "lampe" and c != "#aab4dc" else "none"}" fill-opacity=".3" stroke="{c}" stroke-width="1.800" stroke-linecap="round" stroke-linejoin="round"/></svg>'.encode()); l.close(); CACHE[g, c, t] = l.get_pixbuf()
    return CACHE[g, c, t]
def aplat(c, t=22): p = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, 1, 1); l = GdkPixbuf.PixbufLoader.new_with_type("svg"); l.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{t}" height="{t}"><circle cx="{t / 2}" cy="{t / 2}" r="{t / 2 - 1}" fill="{c}"/></svg>'.encode()); l.close(); return l.get_pixbuf()
COULEURS = [("Blanc chaud", 2700, "#ffc98a"), ("Blanc doux", 3500, "#ffe0b8"), ("Blanc du jour", 5500, "#f4f6ff")]; TEINTES = [("Rouge", "#ff2a1a"), ("Orange", "#ff8a1f"), ("Jaune", "#ffd21f"), ("Vert", "#2ee06a"), ("Turquoise", "#1fd8d0"), ("Bleu", "#2a5cff"), ("Violet", "#8a3dff"), ("Rose", "#ff4fa8")]
GENRES = [("lampe", "Lampe"), ("prise", "Prise"), ("chauffage", "Chauffage"), ("volet", "Volet")]
SOUCIS = {"absent": "Ne répond pas", "cle": "Demande un mot de passe", "bouton": "Appuie d'abord sur le bouton de l'appareil", "refus": "A répondu quelque chose d'inattendu", "change": "Ce n'est plus le même appareil : oublie-le, puis cherche à nouveau"}
def tn(t, **k):
    t = tr(t)
    for a, b in k.items(): t = t.replace("{" + a + "}", f"\u2068{b}\u2069" if isinstance(b, str) else str(b))
    return t
def degres(x): return "—" if x is None else f"{x:.1f}".removesuffix(".0").replace(".", "." if CODE in ("en", "ar") else ",") + " °"
def teinte(a):
    """la couleur à montrer : celle de la lampe si elle est allumée"""
    if a["genre"] == "chauffage": return "#ff9a62"
    if a["genre"] == "volet": return "#9fd6f2" if a.get("pos") else "#aab4dc"
    if not a.get("allume") or not a["joint"]: return "#aab4dc"
    return a.get("couleur") or ("#ffc46b" if a.get("blanc", 3000) < 4600 else "#e8f0ff") if a["genre"] == "lampe" else "#4ade80"
class Tuile(Gtk.Box):
    """un appareil : on le touche pour l'allumer, on glisse pour régler"""
    def __init__(s, f, a):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6); s.f = f; s.a = a; s.muet = True; s.get_style_context().add_class("tuile"); s.set_size_request(236, -1); h = Gtk.Box(spacing=10); s.add(h); g = a["genre"]; s.im = Gtk.Image()
        if g in ("lampe", "prise"): s.b = Gtk.Button(relief=Gtk.ReliefStyle.NONE); s.b.get_style_context().add_class("rond"); s.b.add(s.im); s.b.connect("clicked", lambda _b: s.bascule()); h.add(s.b)
        else: h.add(s.im)
        v = V(0); v.set_valign(Gtk.Align.CENTER); h.pack_start(v, True, True, 0); s.n = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END, max_width_chars=16); v.add(s.n); s.d = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END, max_width_chars=20); s.d.get_style_context().add_class("petit"); v.add(s.d); s.gl = None; s.c = None
        if "couleur" in a["peut"] or "blanc" in a["peut"]: s.c = Gtk.Button(relief=Gtk.ReliefStyle.NONE, valign=Gtk.Align.CENTER, tooltip_text=tr("Couleur")); s.c.get_accessible().set_name(tn("Couleur : {n}", n=a["nom"])); s.c.get_style_context().add_class("pastille"); s.ci = Gtk.Image(); s.c.add(s.ci); s.c.connect("clicked", s.palette); h.add(s.c)
        if "lum" in a["peut"] or "pos" in a["peut"] and not a.get("tout_ou_rien"): s.gl = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 1 if "lum" in a["peut"] else 0, 100, 1); s.gl.set_draw_value(False); s.gl.get_accessible().set_name(tn("Réglage : {n}", n=a["nom"])); s.gl.connect("value-changed", lambda g: s.muet or s.agit(**{"lum" if "lum" in s.a["peut"] else "pos": round(g.get_value())})); s.add(s.gl)
        if g == "volet": b = Gtk.Box(spacing=8, homogeneous=True); s.add(b); [b.add(f.bouton(t, lambda p=p: s.agit(pos=p))) for t, p in (("Ouvrir", 100), ("Fermer", 0))]; [x.set_halign(Gtk.Align.FILL) for x in b.get_children()]
        if g == "chauffage": b = Gtk.Box(spacing=8); s.add(b); b.add(f.icone("list-remove-symbolic", "Moins chaud", lambda: s.chaud(-1))); s.t = Gtk.Label(); s.t.get_style_context().add_class("degres"); b.pack_start(s.t, True, True, 0); b.add(f.icone("list-add-symbolic", "Plus chaud", lambda: s.chaud(1)))
        s.dessine()
    def dessine(s, a=None):
        s.a = a = a or s.a; s.muet = True; s.im.set_from_pixbuf(dessin(a["genre"], teinte(a), 26)); s.n.set_text(a["nom"]); s.set_tooltip_text(a["nom"]); g = a["genre"]; c = s.get_style_context(); on = bool(a.get("allume")) and a["joint"] and g in ("lampe", "prise"); (c.add_class if on else c.remove_class)("allumee"); (c.remove_class if a["joint"] else c.add_class)("absente")
        w = a.get("watts"); s.d.set_text(tr("Ne répond pas") if not a["joint"] else tn("Il fait {n}", n=degres(a.get("temp"))) if g == "chauffage" else (tr("Ouvert") if a.get("pos", 0) >= 99 else tr("Fermé") if a.get("pos", 0) <= 0 else f"{a['pos']} %") if g == "volet" else (tr("Allumé") if a.get("allume") else tr("Éteint")) + (f" · {a['lum']} %" if on and a.get("lum") else "") + (f" · {w:.0f} W" if on and w else ""))
        if g in ("lampe", "prise"): s.b.get_accessible().set_name(f"{a['nom']}, {tr('Allumé') if a.get('allume') else tr('Éteint')}")
        if s.gl: s.gl.set_value(a.get("lum", 100) if "lum" in a["peut"] else a.get("pos", 0)); s.gl.set_sensitive(a["joint"])
        if s.c: s.ci.set_from_pixbuf(aplat(a.get("couleur") or next((h for _n, k, h in COULEURS[::-1] if a.get("blanc", 3000) >= k - 400), "#ffc98a"), 20))
        if g == "chauffage": s.t.set_text(degres(a.get("cible")))
        s.muet = False
    def agit(s, **k): s.f.envoie(s.a, **k); s.dessine()
    def bascule(s): s.agit(allume=not s.a.get("allume"))
    def chaud(s, x): b = s.a.get("bornes") or [5, 30]; c = s.a.get("cible"); s.agit(cible=F.borne((c if c is not None else 19) + x * max(.5, s.a.get("pas", .5)), *b))
    def palette(s, _b):
        p = Gtk.Popover(relative_to=s.c); g = Gtk.Grid(row_spacing=8, column_spacing=8, margin=12); p.add(g); L = [(n, {"blanc": k}, h) for n, k, h in COULEURS] if "blanc" in s.a["peut"] else []; T = [(n, {"couleur": h}, h) for n, h in TEINTES] if "couleur" in s.a["peut"] else []
        for i, (n, k, h) in enumerate(L + T): b = Gtk.Button(relief=Gtk.ReliefStyle.NONE, tooltip_text=tr(n), image=Gtk.Image.new_from_pixbuf(aplat(h, 28))); b.set_always_show_image(True); b.get_accessible().set_name(tr(n)); b.connect("clicked", lambda _b, k=k: (s.a.pop("blanc", None), s.a.pop("couleur", None), s.agit(**k))); j = i if i < len(L) else i - len(L) + 4; g.attach(b, j % 4, j // 4, 1, 1)
        if T: b = s.f.bouton("Autre couleur…", lambda: (p.popdown(), s.libre())); g.attach(b, 0, 9, 4, 1)
        g.show_all(); p.popup()
    def libre(s):
        w = Gtk.ColorChooserDialog(title=tr("Autre couleur"), transient_for=s.f, use_alpha=False); w.set_property("show-editor", True)
        if w.run() == Gtk.ResponseType.OK: c = w.get_rgba(); s.a.pop("blanc", None); s.agit(couleur=F.hexa(c.red * 255, c.green * 255, c.blue * 255))
        w.destroy()
class Foyer(Fen):
    def __init__(self):
        super().__init__("Le foyer", 860, 640); self.d = F.lire(); self.L = F.connus(self.d); self.T = {}; self.forme = None; self.attend = {}; self.verrou = threading.Lock(); self.touche = 0; self.occupe = False; self.vif = True; self.connect("destroy", lambda *_: setattr(self, "vif", False))
        self.m = self.onglet("maison", "Maison"); self.haut = Gtk.Box(spacing=10); self.m.add(self.haut); self.resume = self.lab("", "petit", True); self.haut.pack_start(self.resume, True, True, 0); self.bt = self.bouton("Tout éteindre", self.tout_eteindre); self.haut.add(self.bt); self.z = self.liste(self.m, 14)
        v = self.onglet("ambiances", "Ambiances"); v.add(self.lab("Règle tes lampes comme tu les aimes, puis enregistre : un clic les remettra pareil.", "petit")); self.bouton("Enregistrer l'ambiance du moment", self.nouvelle, v, True); self.za = self.liste(v)
        v = self.onglet("appareils", "Appareils"); h = Gtk.Box(spacing=8); v.add(h); self.bc = self.bouton("Chercher dans la maison", self.cherche, h, True); self.bouton("Ajouter une adresse", self.adresse, h); self.barre = Gtk.ProgressBar(no_show_all=True, margin_top=2); v.add(self.barre); self.info = self.lab("", "petit", True); v.add(self.info); h = Gtk.Box(spacing=10); v.add(h); h.add(self.lab("Ce PC est dans la pièce", "petit")); self.ci = Gtk.ComboBoxText(); self.ci.get_accessible().set_name(tr("Ce PC est dans la pièce")); h.add(self.ci); self.ci.connect("changed", self.ici); self.zl = self.liste(v)
        self.dessine(); self.ambiances(); self.appareils(); GLib.timeout_add(4000, lambda: (self.relit(), self.vif)[1]); self.relit()
        if not self.d["liens"]: GLib.idle_add(lambda: (self.p.set_visible_child_name("appareils"), self.info.set_text(tr("Clique sur « Chercher » : Le foyer reconnaît les lampes, prises, chauffages et volets reliés au Wi-Fi ou à un pont.")), False)[2])
    # --- lire et agir
    def relit(self):
        if self.occupe or not self.d["liens"]: return
        self.occupe = True; t = time.time()
        def fini(L, e):
            self.occupe = False
            if L is None or not self.vif or self.touche > t or self.attend: return          # on vient de toucher quelque chose : cette lecture est déjà vieille
            self.L = L; self.dessine(); self.marques()
        self.fond(lambda: F.etat(self.d), fini)
    def envoie(self, a, **k):
        """agit tout de suite à l'écran ; les ordres partent à la suite, et un curseur qui glisse n'envoie que sa dernière valeur"""
        self.touche = time.time(); a.update(F.sain(k)); a["genre"] == "lampe" and "allume" not in k and a.update(allume=True)
        with self.verrou:
            if a["id"] in self.attend: v = self.attend[a["id"]]; "couleur" in k and v.pop("blanc", None); "blanc" in k and v.pop("couleur", None); v.update(k); return
            self.attend[a["id"]] = dict(k)
        def travail():
            while True:
                time.sleep(.08)
                with self.verrou:
                    v = self.attend[a["id"]]
                    if not v: self.attend.pop(a["id"]); return
                    self.attend[a["id"]] = {}
                try: F.fait(self.d, dict(a), **v)
                except F.Rate:
                    with self.verrou: self.attend.pop(a["id"], None)
                    raise
        self.fond(travail, lambda _r, e: (setattr(self, "touche", time.time()), e and (a.update(joint=False), self.T.get(a["id"]) and self.T[a["id"]].dessine())))
    def tout_eteindre(self): L = [a for a in self.L if a["tout"] and a["genre"] in ("lampe", "prise") and a["joint"]]; [self.envoie(a, allume=False) for a in L]; self.dessine()
    # --- la maison
    def dessine(self):
        L = sorted((a for a in self.L if not a["cache"]), key=lambda a: (("lampe", "prise", "volet", "chauffage").index(a["genre"]), F.plat(a["nom"]))); P = sorted({a["piece"] for a in L}, key=lambda p: (not p, F.plat(p))); forme = [(p, [(a["id"], a["genre"], tuple(a["peut"])) for a in L if a["piece"] == p]) for p in P]; n = sum(bool(a.get("allume")) and a["joint"] and a["genre"] == "lampe" for a in L); self.resume.set_text(tr("Aucune lampe allumée") if not n else tr("Une lampe allumée") if n == 1 else tn("{n} lampes allumées", n=n)); self.bt.set_sensitive(any(a.get("allume") and a["tout"] and a["joint"] for a in L)); self.haut.set_visible(bool(L))
        if forme != self.forme:
            self.forme = forme; self.vide(self.z); self.T = {}; self.R = {}; L or self.z.add(self.lab("Rien pour l'instant. Va dans « Appareils » et clique sur « Chercher dans la maison ».", "petit"))
            for p in P:
                h = Gtk.Box(spacing=10); h.pack_start(self.lab(p or tr("Sans pièce"), "section", True), False, False, 0); self.z.add(h); X = [a["id"] for a in L if a["piece"] == p and a["genre"] == "lampe"]
                if len(X) > 1: self.R[p] = b = Gtk.Button(relief=Gtk.ReliefStyle.NONE); b.connect("clicked", lambda _b, X=X: self.piece(X)); h.pack_end(b, False, False, 0)
                f = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, max_children_per_line=6, row_spacing=10, column_spacing=10, valign=Gtk.Align.START); self.z.add(f)
                for a in L:
                    if a["piece"] == p: self.T[a["id"]] = t = Tuile(self, a); f.add(t); t.get_parent().set_can_focus(False)
            self.z.show_all()
        else: [self.T[a["id"]].dessine(a) for a in L]
        for p, b in self.R.items(): v = any(a.get("allume") and a["joint"] for a in L if a["piece"] == p and a["genre"] == "lampe"); b.set_label(tr("Éteindre" if v else "Allumer")); b.get_accessible().set_name(f"{tr('Éteindre' if v else 'Allumer')} : {p or tr('Sans pièce')}")
    def piece(self, X): A = [self.T[i].a for i in X]; v = not any(a.get("allume") and a["joint"] for a in A); [self.T[a["id"]].agit(allume=v) for a in A if a["joint"]]; self.dessine()
    # --- les ambiances
    def ambiances(self):
        self.vide(self.za)
        for i, x in enumerate(self.d["ambiances"]):
            c = self.carte(self.za); v = V(2); v.add(self.lab(x["nom"], None, True)); n = len(x["etat"]); v.add(self.lab(tr("Un appareil") if n == 1 else tn("{n} appareils", n=n), "petit", True)); c.pack_start(v, True, True, 0); b = self.bouton("Mettre", lambda x=x: self.met(x)); b.get_accessible().set_name(tn("Mettre {n}", n=x["nom"])); c.add(b); c.add(self.icone("user-trash-symbolic", "Effacer", lambda i=i, x=x: self.sur(tn("Effacer l'ambiance {n} ?", n=x["nom"])) and (self.d["ambiances"].pop(i), F.garder(self.d), self.ambiances())))
        self.za.show_all()
    def met(self, x): [self.envoie(a, **(x["etat"][a["id"]] if x["etat"][a["id"]].get("allume", True) else {"allume": False})) for a in self.L if a["id"] in x["etat"]]; self.dessine()
    def nouvelle(self):
        L = [a for a in self.L if a["joint"] and not a["cache"] and a["genre"] != "volet"]
        if not L: self.dit(tr("Aucun appareil ne répond pour l'instant.")); return
        w, g = self.dialogue("Enregistrer l'ambiance du moment"); w.set_default_size(420, -1); e = Gtk.Entry(placeholder_text=tr("Soirée film, réveil, dîner…"), activates_default=True, max_length=40); g.add(e); g.add(self.lab("Ce qu'elle remettra :", "petit")); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, min_content_height=min(260, 34 * len(L))); z = V(2); s.add(z); g.add(s); C = []
        for a in L: c = Gtk.CheckButton(label=a["nom"] + (f" ({a['piece']})" if a["piece"] else ""), active=a["genre"] == "lampe"); z.add(c); C.append((c, a))
        w.show_all(); r = w.run(); n = F.propre(e.get_text(), 40); X = [a for c, a in C if c.get_active()]; w.destroy()
        if r == 1 and n and X: self.d["ambiances"] = [x for x in self.d["ambiances"] if x["nom"] != n] + [{"nom": n, "etat": F.photo(X)}]; F.garder(self.d); self.ambiances()
    # --- les appareils
    def cherche(self):
        self.bc.set_sensitive(False); self.barre.show(); self.barre.set_fraction(0); self.info.set_text(tr("Je frappe à toutes les portes du réseau…"))
        def fini(R, e):
            self.bc.set_sensitive(True); self.barre.hide()
            if R is None: self.info.set_text(tr("La recherche n'a pas marché. Vérifie que le PC est relié au réseau de la maison.")); return
            K = {c["id"] for c in self.d["liens"]}; n = len([r for r in R if r["id"] not in K]); [F.ajoute(self.d, r) for r in R]; F.garder(self.d); self.info.set_text(tr("Rien de nouveau. Certains appareils demandent d'abord à être mis sur le Wi-Fi avec l'application de leur marque.") if not n else tr("Un nouvel appareil.") if n == 1 else tn("{n} nouveaux appareils.", n=n)); self.appareils(); self.relit()
        self.fond(lambda: F.cherche(avance=lambda x: GLib.idle_add(lambda: (self.barre.set_fraction(x), False)[1])), fini)
    def adresse(self):
        w, g = self.dialogue("Ajouter une adresse", "Ajouter"); g.add(self.lab("L'adresse de l'appareil sur ton réseau, comme 192.168.1.30, ou celle de ton Home Assistant.", "petit")); e = Gtk.Entry(activates_default=True, placeholder_text="192.168.1.30"); g.add(e); w.show_all(); r = w.run(); t = e.get_text().strip(); w.destroy()
        if r != 1 or not t: return
        if "://" in t or not F.re.fullmatch(r"[\d.]+", t):
            u = F.urllib.parse.urlsplit(t if "://" in t else "http://" + t)
            if not u.hostname or u.scheme not in ("http", "https"): self.info.set_text(tr("Cette adresse n'a pas la bonne forme.")); return
            F.ajoute(self.d, {"id": "maison-" + u.hostname, "marque": "maison", "ip": u.hostname, "nom": "Home Assistant", "url": f"{u.scheme}://{u.netloc}"}); F.garder(self.d); self.appareils(); return
        if not F.chez_nous(t): self.info.set_text(tr("Cette adresse n'est pas celle d'un appareil de la maison.")); return
        self.info.set_text(tr("Je regarde…")); self.fond(lambda: F.cherche([t]), lambda R, _e: (R and ([F.ajoute(self.d, x) for x in R], F.garder(self.d), self.appareils(), self.relit()), self.info.set_text(tr("Trouvé.") if R else tr("Aucun appareil connu à cette adresse."))))
    def marques(self):
        """les soucis changent sans redessiner toute la liste"""
        s = [(c["id"], c.get("_souci", ""), F.pret(c), len(self.d["vus"].get(c["id"]) or [])) for c in self.d["liens"]]
        if s != getattr(self, "_s", None): self.appareils()
    def appareils(self):
        self._s = [(c["id"], c.get("_souci", ""), F.pret(c), len(self.d["vus"].get(c["id"]) or [])) for c in self.d["liens"]]; self.vide(self.zl); P = self.pieces(); i = self.d["regle"].get("ici", {}).get("piece", ""); self.ci.handler_block_by_func(self.ici); self.ci.remove_all(); self.ci.append("", tr("Aucune")); [self.ci.append(p, p) for p in P]; self.ci.set_active_id(i if i in P else ""); self.ci.handler_unblock_by_func(self.ici)
        for c in sorted(self.d["liens"], key=lambda c: F.pret(c) and not c.get("_souci")):          # ce qui attend un geste d'abord
            M = F.MARQUES[c["marque"]]; k = self.carte(self.zl); v = V(6); k.pack_start(v, True, True, 0); h = Gtk.Box(spacing=10); v.add(h); t = V(0); h.pack_start(t, True, True, 0); t.add(self.lab(c["nom"] if c["nom"] != M.titre else M.titre, None, True)); s = c.get("_souci", ""); t.add(self.lab(M.titre + " · " + F.urllib.parse.urlsplit(c.get("url", "")).netloc if c.get("url") else f"{M.titre} · {c['ip']}", "petit", True))
            if not F.pret(c): self.bouton("Relier", lambda c=c: self.relie(c), h, True); t.add(self.lab("Il reste à le relier.", "alerte"))
            elif s: t.add(self.lab(SOUCIS.get(s, SOUCIS["refus"]), "alerte")); s == "cle" and self.bouton("Mot de passe" if not M.lien else "Relier", lambda c=c: self.motdepasse(c) if not F.MARQUES[c["marque"]].lien else self.relie(c), h, True)
            h.add(self.icone("user-trash-symbolic", "Oublier", lambda c=c: self.oublie(c)))
            for a in [a for a in (F.habille(self.d, c, x) for x in self.d["vus"].get(c["id"]) or []) if a]:
                r = Gtk.Box(spacing=10, margin_start=8); r.add(Gtk.Image.new_from_pixbuf(dessin(a["genre"], "#aab4dc", 18))); r.pack_start(self.lab(a["nom"] + (f"  ·  {a['piece']}" if a["piece"] else "") + (f"  ·  {tr('caché')}" if a["cache"] else ""), "petit", True), True, True, 0); b = self.icone("document-edit-symbolic", "Modifier", lambda a=a: self.modifie(a)); b.get_accessible().set_name(tn("Modifier {n}", n=a["nom"])); r.add(b); v.add(r)
        self.zl.show_all()
    def pieces(self): return sorted({a["piece"] for a in F.connus(self.d) if a["piece"]}, key=F.plat)
    def ici(self, c): self.d["regle"]["ici"] = {"piece": c.get_active_id() or ""}; F.garder(self.d)
    def oublie(self, c):
        if self.sur(tn("Oublier {n} ? Tu pourras le retrouver en cherchant à nouveau.", n=c["nom"]), "Oublier"): self.d["liens"].remove(c); self.d["vus"].pop(c["id"], None); F.garder(self.d); self.L = [a for a in self.L if a["lien"] != c["id"]]; self.appareils(); self.dessine()
    def modifie(self, a):
        w, g = self.dialogue("Modifier"); n = Gtk.Entry(text=a["nom"], max_length=60, activates_default=True); g.add(self.lab("Nom", "petit")); g.add(n); n.get_accessible().set_name(tr("Nom")); g.add(self.lab("Pièce", "petit")); p = Gtk.ComboBoxText.new_with_entry(); [p.append_text(x) for x in dict.fromkeys(self.pieces() + [tr(x) for x in ("Salon", "Cuisine", "Chambre", "Bureau", "Entrée", "Salle de bain")])]; p.get_child().set_text(a["piece"]); p.get_child().get_accessible().set_name(tr("Pièce")); g.add(p); t = c = x = None
        if a["genre"] in ("lampe", "prise") and "lum" not in a["peut"]: x = Gtk.CheckButton(label=tr("C'est une lampe"), active=a["genre"] == "lampe"); g.add(x)
        if a["genre"] in ("lampe", "prise"): t = Gtk.CheckButton(label=tr("S'éteint avec « Tout éteindre »"), active=a["tout"]); g.add(t)
        c = Gtk.CheckButton(label=tr("Cacher cet appareil"), active=a["cache"]); g.add(c); w.show_all(); r = w.run()
        if r == 1:
            q = {"nom": F.propre(n.get_text()), "piece": F.propre(p.get_child().get_text(), 40), "cache": c.get_active()}; t and q.update(tout=t.get_active()); x and q.update(genre="lampe" if x.get_active() else "prise"); self.d["regle"][a["id"]] = q; F.garder(self.d); self.L = [F.habille(self.d, next(l for l in self.d["liens"] if l["id"] == y["lien"]), {**y, "nom": y["nom"]}, y.get("souci", "")) if y["id"] == a["id"] else y for y in self.L]; self.appareils(); self.dessine()
        w.destroy()
    def motdepasse(self, c):
        w, g = self.dialogue("Mot de passe", "Relier"); g.add(self.lab(tn("Le mot de passe choisi dans la page de réglages de {n}.", n=c["nom"]), "petit", True)); e = Gtk.Entry(visibility=False, activates_default=True); g.add(e); w.show_all(); r = w.run(); t = e.get_text(); w.destroy()
        if r == 1 and t: c["secret"] = t; self.touche = 0; self.essaie(c)
    def essaie(self, c): self.fond(lambda: F._lit(c), lambda r, _e: (r and c.update(_souci=r[1]), r and r[0] is not None and self.d["vus"].update({c["id"]: r[0]}), F.garder(self.d), self.appareils(), self.relit()))
    def relie(self, c):
        """ponts : on presse le bouton ; Home Assistant : on colle un jeton"""
        M = F.MARQUES[c["marque"]]; w = Gtk.Dialog(title=tn("Relier {n}", n=c["nom"]), transient_for=self, modal=True, resizable=False); w.get_style_context().add_class("djet"); w.add_button(tr("Annuler"), 0); g = w.get_content_area(); g.set_border_width(18); g.set_spacing(12); info = self.lab("", "alerte"); info.set_max_width_chars(46); etat = {"va": True}
        def reussi(): etat["va"] = False; w.response(1)
        if M.lien == "jeton":
            l = self.lab("Dans Home Assistant : clique sur ton nom en bas à gauche, puis « Sécurité », puis « Créer un jeton » tout en bas. Colle-le ici.", None); l.set_max_width_chars(46); g.add(l); e = Gtk.Entry(visibility=False, activates_default=True); e.get_accessible().set_name(tr("Jeton")); g.add(e); w.add_button(tr("Relier"), 2); w.set_default_response(2); g.add(info); w.show_all()
            while w.run() == 2:
                c["secret"] = e.get_text().strip()
                try: M.lie(c); etat["va"] = False; break
                except F.Rate as x: c.pop("secret", None); info.set_text(tr("Ce jeton est refusé.") if str(x) == "cle" else tr(SOUCIS.get(str(x), SOUCIS["refus"])))
                except Exception: c.pop("secret", None); info.set_text(tr(SOUCIS["refus"]))
        else:
            l = self.lab({"hue": "Appuie sur le gros bouton rond du pont.", "dirigera": "Appuie une fois sur le bouton au dos du pont.", "nanoleaf": "Garde le bouton marche appuyé cinq à sept secondes, jusqu'à ce que le voyant clignote."}[c["marque"]], "grand"); l.set_max_width_chars(34); g.add(l); s = Gtk.Spinner(active=True); g.add(s); g.add(info); w.show_all()
            def boucle():
                while etat["va"]:
                    try: M.lie(c); GLib.idle_add(reussi); return
                    except F.Rate as x: GLib.idle_add(info.set_text, "" if str(x) == "bouton" else tr(SOUCIS.get(str(x), SOUCIS["refus"])))
                    except (KeyError, TypeError, IndexError, ValueError): GLib.idle_add(info.set_text, tr(SOUCIS["refus"]))
                    time.sleep(1.5)
            threading.Thread(target=boucle, daemon=True).start(); w.run()
        bon = not etat["va"]; etat["va"] = False; w.destroy()
        if bon: F.garder(self.d); self.essaie(c)
def principal(): ouvrir(Foyer, PLUS)
