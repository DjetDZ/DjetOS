"""Les fenêtres du salon : préparer un appel, parler, sonner chez un proche."""
import json, os, re, subprocess, tempfile, time, urllib.request
from djet_fen import *
from gi.repository import Gio, GdkPixbuf, Pango
import djet_salon as S, djet_salon_media as M
CONF = os.path.expanduser("~/.config/djetos-salon.json")
PLUS = b""".tuile { background: #0a0d28; border-radius: 16px; border: 2px solid rgba(255,255,255,.06); } .tuile.parle { border-color: #22d3ee; } .djet .rond { background: #2b3a8f; border-radius: 60px; font-size: 40px; font-weight: bold; color: #fff; min-width: 96px; min-height: 96px; } .djet .pastille { background: rgba(5,7,26,.78); border-radius: 10px; padding: 3px 11px; color: #fff; } .djet .code { font-size: 30px; font-weight: bold; letter-spacing: 3px; } .barre button { border-radius: 28px; min-width: 40px; min-height: 40px; } .djet button.eteint { background: #7a2030; } .djet button.fin { background: #d42a3c; color: #fff; -gtk-icon-palette: success #fff, warning #fff, error #fff; } .bandeau { background: #1c2560; border-radius: 14px; padding: 8px 14px; } .djet .fil { background: rgba(255,255,255,.05); border-radius: 14px; padding: 10px; }"""
def reglages():
    try: d = json.load(open(CONF))
    except (OSError, ValueError): d = {}
    if not isinstance(d, dict): d = {}
    if not d.get("nom"): d["nom"] = (GLib.get_real_name() if GLib.get_real_name() not in ("Unknown", "") else GLib.get_user_name()).split(" ")[0].capitalize()
    return d
def retiens(**k):
    d = reglages() | k
    try: os.makedirs(os.path.dirname(CONF), exist_ok=True); json.dump(d, open(CONF + ".neuf", "w"), ensure_ascii=False); os.replace(CONF + ".neuf", CONF)
    except OSError: pass
def tn(t, **k):
    t = tr(t)
    for a, b in k.items(): t = t.replace("{" + a + "}", f"\u2068{b}\u2069" if isinstance(b, str) else str(b))         # un prénom garde son sens d'écriture, dans une phrase arabe comme ailleurs
    return t
def initiale(n): return (n.strip()[:1] or "?").upper()
AUTO = os.path.expanduser("~/.config/autostart/djet-salon.desktop")
def joignable(): return os.path.exists(AUTO)
def rends_joignable(oui):
    """le petit veilleur démarre avec la session, seulement si on l'a demandé"""
    if not oui: os.path.exists(AUTO) and os.unlink(AUTO); subprocess.run(["pkill", "-u", str(os.getuid()), "-f", "djet-salon --veille"]); return
    if not joignable(): os.makedirs(os.path.dirname(AUTO), exist_ok=True); open(AUTO, "w").write("[Desktop Entry]\nType=Application\nName=Le salon\nExec=/usr/local/bin/djet-salon --veille\nX-GNOME-Autostart-enabled=true\n"); subprocess.Popen([sys.executable, os.path.abspath(sys.argv[0]), "--veille"], start_new_session=True)
class Tuile(Gtk.Overlay):
    """une personne : son image, ou son initiale quand la caméra est coupée"""
    def __init__(s, nom):
        super().__init__(); s.nom = nom; f = Gtk.EventBox(); f.get_style_context().add_class("tuile"); s.cadre = f; s.add(f); s.pile = Gtk.Stack(homogeneous=False, margin=3); f.add(s.pile); r = Gtk.Label(label=initiale(nom), halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER); r.get_style_context().add_class("rond"); s.pile.add_named(r, "rond"); s.boite = Gtk.AspectFrame(ratio=16 / 9, obey_child=False, shadow_type=Gtk.ShadowType.NONE); s.pile.add_named(s.boite, "image"); s.n = s.pastille(nom, Gtk.Align.START, Gtk.Align.END); s.sceau = None; s.vue = None; s.muet = False; s.set_size_request(200, 120); s.set_hexpand(True); s.set_vexpand(True)
    def pastille(s, t, h, v): l = Gtk.Label(label=t, halign=h, valign=v, margin=12, ellipsize=Pango.EllipsizeMode.END); l.get_style_context().add_class("pastille"); s.add_overlay(l); s.set_overlay_pass_through(l, False); l.show(); return l
    def pose(s, vue):
        s.boite.get_child() and s.boite.remove(s.boite.get_child()); s.vue = vue
        if vue: s.boite.add(vue); s.boite.show_all()
        s.montre(bool(vue))
    def forme(s, r): s.boite.set_property("ratio", max(.3, min(4, r)))
    def montre(s, oui): s.boite.show(); s.pile.set_visible_child_name("image" if oui and s.vue else "rond")
    def parle(s, oui): c = s.cadre.get_style_context(); (c.add_class if oui else c.remove_class)("parle")
    def etat(s, micro): s.muet = not micro; s.n.set_text(s.nom + ("  🔇" if s.muet else ""))
    def verifie(s, I):
        if not s.sceau: s.sceau = s.pastille("", Gtk.Align.END, Gtk.Align.START); s.sceau.set_direction(Gtk.TextDirection.LTR)
        s.sceau.set_text(" ".join(I)); s.sceau.set_tooltip_text(tr("Si vous voyez les mêmes images tous les deux, personne ne s'est glissé entre vous."))
class Salon(Fen):
    def __init__(self, code=None, salle=None, appelle=None):
        super().__init__("Le salon", 900, 640); self.r = reglages(); self.rel = S.Relais(self.reseau); self.st = None; self.salle = None; self.T = {}; self.moi = None; self.son = None; self.page_ok = False; self.code = None; self.hote = False; self.sonne = None; self.tourne = 0; self.inhibe = []; self.connect("destroy", lambda *_: self.quitte()); self.sonnette = S.Sonnette(self.rel, self.on_sonne); open(S.OUVERT, "w").write(str(os.getpid()))
        self.pages = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE); self.b.pack_start(self.pages, True, True, 0); self.accueil(); self.appel(); self.connect("key-press-event", self.touche); self.fond(self.cherche_page, lambda r, e: setattr(self, "page_ok", bool(r)))
        GLib.idle_add(lambda: (self.prepare(), code and self.rejoint(code), salle and self.entre(bytes.fromhex(salle), ouverte=True), appelle and self.appelle(appelle)) and False)
    def cherche_page(self):
        """l'invitation par lien n'est proposée que si la page est vraiment en ligne"""
        return b"salon.js" in urllib.request.urlopen(urllib.request.Request(S.conf()["page"], headers={"User-Agent": "DjetOS"}), timeout=12).read(20000)
    def reseau(self, n): self.pas_relie = not n; hasattr(self, "info") and self.salle and not self.T and self.dis("" if n else tr("Je cherche Internet…"), True)
    # --- avant l'appel
    def accueil(self):
        g = Gtk.Box(spacing=22, homogeneous=True); self.pages.add_named(g, "accueil"); v = V(10); g.add(v); self.essai = Tuile(self.r["nom"]); self.essai.set_size_request(-1, 230); v.add(self.essai); self.c_cam = Gtk.ComboBoxText(); self.c_mic = Gtk.ComboBoxText(); self.c_hp = Gtk.ComboBoxText()
        for t, c, k in (("Caméra", self.c_cam, "camera"), ("Micro", self.c_mic, "micro"), ("Haut-parleurs", self.c_hp, "sortie")): h = Gtk.Box(spacing=10); l = self.lab(t, "petit"); l.set_size_request(110, -1); h.add(l); c.get_accessible().set_name(tr(t)); [setattr(x, "props", x.props) for x in ()]; r = c.get_cells(); r and r[0].set_property("ellipsize", Pango.EllipsizeMode.END); h.pack_start(c, True, True, 0); v.add(h); c.connect("changed", lambda c, k=k: self.choisi(k, c.get_active_id()))
        self.niveau = Gtk.LevelBar(min_value=0, max_value=1); self.niveau.get_accessible().set_name(tr("Niveau du micro")); v.add(self.niveau); d = V(10); g.add(d); d.add(self.lab("Ton prénom", "petit")); self.e_nom = Gtk.Entry(text=self.r["nom"], max_length=40); self.e_nom.get_accessible().set_name(tr("Ton prénom")); self.e_nom.connect("changed", lambda e: e.get_text().strip() and (retiens(nom=e.get_text().strip()), self.r.__setitem__("nom", e.get_text().strip()))); d.add(self.e_nom)
        x = self.bouton("Commencer un appel", self.commence, d, True); x.set_halign(Gtk.Align.FILL); h = Gtk.Box(spacing=8); self.e_code = Gtk.Entry(placeholder_text=tr("Code reçu : 48 29 13 07 75 21")); self.e_code.get_accessible().set_name(tr("Le code de l'appel")); self.e_code.connect("activate", lambda _e: self.rejoint(self.e_code.get_text())); h.pack_start(self.e_code, True, True, 0); self.bouton("Rejoindre", lambda: self.rejoint(self.e_code.get_text()), h); d.add(h); self.err = self.lab("", "alerte", True); d.add(self.err); d.add(self.lab("Tes proches", "section")); self.z_proches = self.liste(d); h = Gtk.Box(spacing=10); self.s_joi = Gtk.Switch(active=joignable(), valign=Gtk.Align.CENTER); self.s_joi.get_accessible().set_name(tr("Sonner même quand Le salon est fermé")); self.s_joi.connect("notify::active", lambda s, _p: rends_joignable(s.get_active())); h.add(self.s_joi); h.pack_start(self.lab("Sonner même quand Le salon est fermé", "petit"), True, True, 0); d.add(h); d.add(self.lab("L'image et le son vont directement d'un PC à l'autre, chiffrés. Rien n'est enregistré.", "petit")); self.proches()
    def proches(self):
        self.vide(self.z_proches); L = S.proches(); L or self.z_proches.add(self.lab("Pendant un appel, clique sur « Garder » : la prochaine fois, un clic suffira pour sonner chez cette personne.", "petit"))
        for p in L: c = self.carte(self.z_proches, 10); c.pack_start(self.lab(p["nom"], None, True), True, True, 0); b = Gtk.Button(label=tr("Appeler")); b.get_style_context().add_class("suggested-action"); b.get_accessible().set_name(tn("Appeler {n}", n=p["nom"])); b.connect("clicked", lambda _b, p=p: self.appelle(p)); c.add(b); c.add(self.icone("document-edit-symbolic", "Renommer", lambda p=p: self.renomme(p))); c.add(self.icone("user-trash-symbolic", "Enlever", lambda p=p: self.sur(tn("Enlever {n} de tes proches ?", n=p["nom"]), "Enlever") and (S.garde([q for q in S.proches() if q["secret"] != p["secret"]]), self.sonnette.relit(), self.proches())))
        self.z_proches.show_all()
    def renomme(self, p):
        w, g = self.dialogue("Renommer"); e = Gtk.Entry(text=p["nom"], activates_default=True); g.add(e); w.show_all()
        if w.run() == 1 and e.get_text().strip(): S.garde([q | {"nom": S.propre(e.get_text(), 40)} if q["secret"] == p["secret"] else q for q in S.proches()]); self.proches()
        w.destroy()
    def prepare(self):
        def remplit(c, L, choisi, rien): c.handler_block_by_func if 0 else None; c.remove_all(); [c.append(i, n) for n, i in L]; rien and c.append("", tr(rien)); c.set_active_id(choisi if choisi in [i for _, i in L] else (L[0][1] if L else "")) or c.set_active(0)
        def la(r, e):
            if e or not self.get_window(): return
            self.plein = False; cam, mic, hp = r; remplit(self.c_cam, cam, self.r.get("camera"), "Sans caméra"); remplit(self.c_mic, [(tr("Micro habituel"), "")] + mic, self.r.get("micro"), None); remplit(self.c_hp, [(tr("Haut-parleurs habituels"), "")] + hp, self.r.get("sortie"), None); self.plein = True; self.studio()
        self.fond(lambda: (M.cameras(), M.micros("sources"), M.micros("sinks")), la)
    def choisi(self, k, v):
        if not getattr(self, "plein", False): return
        self.r[k] = v; retiens(**{k: v}); self.studio(k == "camera")
    def studio(self, image_seule=False):
        """allume la caméra et le micro choisis"""
        if self.st and image_seule: pass
        else:
            self.st and self.st.ferme(); self.son and self.son.ferme(); self.son = M.Son(self.c_mic.get_active_id() or None, self.c_hp.get_active_id() or None); L = self.st.liens if self.st else []; self.st = M.Studio(self.son, self.panne); self.st.liens = L; b = self.st.a.get_bus(); b.connect("message::element", self.voix)
        self.filme("camera")
    def voix(self, _b, m):
        t = m.get_structure()
        if t and t.get_name() == "level": n = max(0, min(1, (M.niveau(t) + 60) / 50)); self.niveau.set_value(n); self.moi and self.moi.parle(n > .45 and not self.st.muet)
    def panne(self, q): self.dis(tr("Le micro ne répond pas. Vérifie qu'il est branché, ou choisis-en un autre.") if q[0] == "micro" else tr("La caméra ne répond pas. Un autre logiciel s'en sert peut-être déjà.")); q[0] != "micro" and (self.moi or self.essai).montre(False)
    def filme(self, genre, zone=None):
        t = self.moi or self.essai; ou = self.c_cam.get_active_id()
        if genre == "camera" and not ou: self.st.arrete(); t.pose(None); self.annonce(); return
        try: self.st.filme(genre, ou, zone, t.pose, lambda r: (self.moi or self.essai).forme(r))
        except GLib.Error: t.pose(None); self.panne((genre, ""))
        self.annonce()
    def dis(self, t, reste=False):
        l = self.info if self.salle else self.err; l.set_text(t); self.n_dit = n = getattr(self, "n_dit", 0) + 1; t and not reste and GLib.timeout_add_seconds(8, lambda: (n == self.n_dit and l.set_text(""), False)[1])
    # --- entrer dans une salle
    def commence(self): self.hote = True; self.code = S.nouveau_code(); self.entre(None, dedans=True); self.invite()
    def rejoint(self, t):
        c = S.lire_code(t)
        if not c: self.err.set_text(tr("Ce code n'a pas la bonne forme : il a douze chiffres.")); return
        self.hote = False; self.code = c; self.entre(None)
    def entre(self, secret, **o):
        if self.salle: return
        def va(s, e=None):
            self.T = {}; self.vide(self.grille); self.vide(self.frappes); self.vide(self.fil); self.moi = Tuile(tr("Moi")); self.grille.add(self.moi); v = self.essai.vue; self.essai.pose(None); self.moi.pose(v); self.moi.forme(self.essai.boite.get_property("ratio")); c = S.conf(); self.salle = S.Salle(self.rel, s, self.r["nom"], lambda offre, envoie, dit: M.Lien(self.st, offre, envoie, dit, c["stun"], c["turn"], self.son.sortie), self.quoi, **o); self.pages.set_visible_child_name("appel"); self.pages.show_all(); self.panneau.hide(); self.set_focus(None); self.range(); self.dis("" if self.salle.dedans else tr("On prévient les autres. Patiente un instant…"), True); self.debut = time.time(); self.t_mes = GLib.timeout_add(2500, self.mesure); self.veille(True)
        self.st or self.studio(); va(secret) if secret else self.fond(lambda: S.secret_du_code(self.code), va)
    def appelle(self, p):
        """sonne chez un proche, trois quarts de minute au plus"""
        k = S.secrets.token_bytes(32); self.salle or self.entre(k, ouverte=True); k = getattr(self, "cle_salle", None) if self.salle and getattr(self, "cle_salle", None) else k; self.cle_salle = k; self.sonne = p; fin = time.time() + 45
        def coup():
            if self.sonne is not p or not self.salle: return False
            if time.time() > fin: self.sonne = None; self.sonnette.envoie(p, "raccroche"); self.sans_reponse(tn("{n} ne répond pas.", n=p["nom"])); return False
            self.sonnette.envoie(p, "sonne", nom=self.r["nom"], salle=k.hex()); return True
        self.dis(tn("Ça sonne chez {n}…", n=p["nom"]), True); GLib.timeout_add(700, lambda: (coup(), GLib.timeout_add(3000, coup), False)[-1])
    def sans_reponse(self, t): self.dis(t); s = self.salle; GLib.timeout_add(2500, lambda: (self.salle is s and not self.T and not self.hote and self.raccroche(t), False)[1])
    def on_sonne(self, q, p, d):
        if q == "sonne" and re.fullmatch(r"[0-9a-f]{64}", str(d.get("salle"))):
            if getattr(self, "vu_salle", None) == d["salle"]: return
            self.vu_salle = d["salle"]
            if self.salle: self.sonnette.envoie(p, "refus", occupe=True); return
            self.sonnerie = Sonnerie(p["nom"], lambda oui: (self.sonnette.envoie(p, "pris" if oui else "refus"), oui and self.entre(bytes.fromhex(d["salle"]), ouverte=True))); self.sonnerie.show_all()
        elif q == "raccroche": s = getattr(self, "sonnerie", None); s and not s.dit and (setattr(s, "dit", True), s.destroy()); self.vu_salle = None
        elif self.sonne and p["secret"] == self.sonne["secret"]:
            if q == "ici": self.dis(tn("Ça sonne chez {n}…", n=p["nom"]), True)
            elif q == "pris": self.sonne = None; self.dis(tn("{n} arrive…", n=p["nom"]))
            elif q == "refus": self.sonne = None; self.sans_reponse(tn("{n} est déjà en appel." if d.get("occupe") else "{n} ne peut pas répondre.", n=p["nom"]))
    # --- pendant l'appel
    def appel(self):
        v = V(10); self.pages.add_named(v, "appel"); self.frappes = V(8); v.add(self.frappes); h = Gtk.Box(spacing=12); v.pack_start(h, True, True, 0); self.colonnes = 0; self.grille = Gtk.Grid(row_homogeneous=True, column_homogeneous=True, row_spacing=10, column_spacing=10); self.grille.connect("size-allocate", lambda *_: GLib.idle_add(lambda: (self.range(), False)[1])); h.pack_start(self.grille, True, True, 0); self.panneau = V(8); self.panneau.set_size_request(280, -1); h.add(self.panneau); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); self.fil = V(8); self.fil.get_style_context().add_class("fil"); s.add(self.fil); self.panneau.pack_start(s, True, True, 0); self.ascenseur = s; self.e_mot = Gtk.Entry(placeholder_text=tr("Écrire un message")); self.e_mot.get_accessible().set_name(tr("Écrire un message")); self.e_mot.connect("activate", self.ecrit); self.panneau.add(self.e_mot); self.info = self.lab("", None, True, .5); self.info.set_halign(Gtk.Align.CENTER); v.add(self.info); b = Gtk.Box(spacing=10, halign=Gtk.Align.CENTER); b.get_style_context().add_class("barre"); v.add(b)
        def rond(i, t, f): x = self.icone(i, t, f); x.set_relief(Gtk.ReliefStyle.NORMAL); b.add(x); return x
        self.b_mic = rond("audio-input-microphone-symbolic", "Couper ou remettre le micro (Ctrl + M)", self.micro); self.b_cam = rond("camera-web-symbolic", "Couper ou remettre la caméra (Ctrl + E)", self.camera); self.b_ecr = rond("video-display-symbolic", "Montrer mon écran", self.ecran); rond("contact-new-symbolic", "Inviter quelqu'un", self.invite); rond("mail-message-new-symbolic", "Écrire un message", self.messages); x = rond("call-stop-symbolic", "Raccrocher", self.raccroche); x.get_style_context().add_class("fin")
    def range(self):
        """autant de colonnes qu'il faut pour que les images soient les plus grandes possible"""
        if not self.moi: return
        E = [self.moi] + list(self.T.values()); n = len(E); w = self.grille.get_allocated_width(); h = self.grille.get_allocated_height(); w, h = (w, h) if w > 50 and h > 50 else (860, 480); c = max(range(1, n + 1), key=lambda c: min(w / c, 1.6 * h / -(-n // c)))
        if self.grille.get_children() and set(self.grille.get_children()) == set(E) and c == self.colonnes: return
        self.colonnes = c; [self.grille.remove(e) for e in self.grille.get_children()]; [self.grille.attach(e, i % c, i // c, 1, 1) for i, e in enumerate(E)]; self.grille.show_all(); [e.montre(e.pile.get_visible_child_name() == "image") for e in E]
    def quoi(self, q, p):
        if q == "frappe": self.frappe(p); self.present()
        elif q == "arrive": self.T.setdefault(p.id, Tuile(p.nom)); self.sonne = None; self.enleve_frappe(p); self.range(); self.dis(tn("On se relie à {n}…", n=p.nom))
        elif q == "lien": t = self.T.get(p.id); t and (t.pose(p.lien.vue), t.montre(False))
        elif q == "dedans": self.dis("")
        elif q == "relie":
            t = self.T.get(p.id)
            if t: t.verifie(S.verification(*p.lien.empreintes())); self.dis("")
        elif q == "image": t = self.T.get(p[0].id); t and t.montre(True)
        elif q == "forme": t = self.T.get(p[0].id); t and t.forme(p[1])
        elif q == "canal": self.annonce(p[0]); p[0].genre == "pc" and not any(c.get("avec") == p[0].nom for c in S.proches()) and self.propose_garde(p[0])
        elif q == "niveau": t = self.T.get(p[0].id); t and t.parle(p[1] > -38)
        elif q == "message": self.message(*p)
        elif q == "coupe": self.dis(tn("La liaison avec {n} se refait…", n=p.nom), True)
        elif q == "impossible": self.dis(tn("Impossible de se relier à {n}. Essayez un autre réseau, par exemple un partage de connexion.", n=p.nom), True)
        elif q == "part":
            self.enleve_frappe(p); t = self.T.pop(p.id, None)
            if t: t.pose(None); self.range(); self.dis(tn("{n} a raccroché.", n=p.nom)); self.T or self.salle.dedans and not self.hote and GLib.timeout_add(2500, lambda: (not self.T and self.raccroche(), False)[1])
        elif q in ("refuse", "plein"): self.raccroche(tr("Personne ne t'a ouvert.") if q == "refuse" else tr("La salle est pleine."))
    def frappe(self, p):
        c = Gtk.Box(spacing=10, halign=Gtk.Align.CENTER); c.get_style_context().add_class("bandeau"); c.qui = p.id; c.add(self.lab(tn("{n} veut entrer", n=p.nom), None, True)); self.bouton("Accueillir", lambda: self.salle and self.salle.accueille(p), c, True); self.bouton("Refuser", lambda: self.salle and (self.salle.refuse(p), self.enleve_frappe(p)), c); self.frappes.add(c); c.show_all(); bip("message")
    def enleve_frappe(self, p): [self.frappes.remove(c) for c in self.frappes.get_children() if getattr(c, "qui", None) == p.id]
    def bandeau(self, t, oui, f, cle): c = Gtk.Box(spacing=10, halign=Gtk.Align.CENTER); c.get_style_context().add_class("bandeau"); c.qui = cle; c.add(self.lab(t, None, True)); self.bouton(oui, lambda: (self.frappes.remove(c), f()), c, True); self.bouton("Plus tard", lambda: self.frappes.remove(c), c); self.frappes.add(c); c.show_all()
    def propose_garde(self, p):
        """une fois l'appel bien installé, proposer de garder la personne"""
        def f():
            if self.salle and self.salle.P.get(p.id) is p and p.lien and not getattr(p, "garde", False) and not any(q["nom"] == p.nom for q in S.proches()): self.bandeau(tn("Garder {n} dans tes proches ? La prochaine fois, un clic suffira pour l'appeler.", n=p.nom), "Garder", lambda: self.garde(p), "g" + p.id)
            return False
        GLib.timeout_add_seconds(20, f)
    def garde(self, p): p.propose = S.secrets.token_hex(32); p.lien and p.lien.parle(t="garde", secret=p.propose) and self.dis(tn("On demande à {n}…", n=p.nom))
    def gardee(self, p, secret):
        S.ajoute(p.nom, secret); self.sonnette.relit(); self.proches(); self.dis(tn("{n} est dans tes proches.", n=p.nom))
        if not self.s_joi.get_active(): self.bandeau(tn("Laisser {n} sonner ici même quand Le salon est fermé ?", n=p.nom), "Oui", lambda: self.s_joi.set_active(True), "j")
    def message(self, p, d):
        t = d.get("t"); w = self.T.get(p.id)
        if t == "mot": self.note(p.nom, S.propre(str(d.get("x")).replace("\n", " "), 1000)); bip("message")
        elif t == "etat" and w: w.etat(d.get("micro") is not False); w.montre(d.get("image") is not False and bool(p.lien and p.lien.recu["video"]))
        elif t == "garde" and re.fullmatch(r"[0-9a-f]{64}", str(d.get("secret"))) and not getattr(p, "garde", False):
            self.enleve_frappe(type("x", (), {"id": "g" + p.id})); p.garde = True; self.bandeau(tn("{n} aimerait que vous vous gardiez dans vos proches, pour vous appeler d'un clic.", n=p.nom), "Garder", lambda: (p.lien and p.lien.parle(t="garde-oui"), self.gardee(p, d["secret"])), "g" + p.id)
        elif t == "garde-oui" and getattr(p, "propose", None): p.garde = True; k, p.propose = p.propose, None; self.gardee(p, k)
    def note(self, nom, x): v = V(0); l = self.lab(nom, "petit", True); v.add(l); m = self.lab(x, None, True); m.set_max_width_chars(28); m.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR); m.set_selectable(True); v.add(m); self.fil.add(v); self.panneau.show_all(); GLib.timeout_add(60, lambda: (self.ascenseur.get_vadjustment().set_value(1e9), False)[1])
    def tous(self, **d): return [p.lien.parle(**d) for p in (self.salle.P.values() if self.salle else ()) if p.lien]
    def annonce(self, p=None): d = {"t": "etat", "micro": not (self.st and self.st.muet), "image": bool(self.st and self.st.v)}; p.lien.parle(**d) if p and p.lien else self.tous(**d)
    def ecrit(self, e):
        x = e.get_text().strip()
        if x: self.tous(t="mot", x=x[:1000]); self.note(tr("Moi"), x); e.set_text("")
    def messages(self): self.panneau.set_visible(not self.panneau.get_visible()); self.panneau.get_visible() and (self.panneau.show_all(), self.e_mot.grab_focus())
    def marque(self, b, eteint): c = b.get_style_context(); (c.add_class if eteint else c.remove_class)("eteint")
    def micro(self): self.st.micro(self.st.muet); self.marque(self.b_mic, self.st.muet); self.moi.etat(not self.st.muet); self.annonce()
    def camera(self):
        if self.st.v: self.st.arrete(); self.moi.pose(None); self.annonce()
        else: self.filme("camera")
        self.marque(self.b_cam, not self.st.v)
    def ecran(self):
        if self.st.genre == "ecran": self.filme("camera"); self.dis(""); self.marque(self.b_cam, not self.st.v); return
        d = Gdk.Display.get_default(); n = d.get_n_monitors()
        def va(i): g = d.get_monitor(i).get_geometry(); k = d.get_monitor(i).get_scale_factor(); self.filme("ecran", (g.x * k, g.y * k, g.width * k, g.height * k)); self.dis(tr("Les autres voient ton écran. Clique encore sur le bouton pour arrêter."), True); self.marque(self.b_cam, False)
        if n < 2: va(0); return
        m = Gtk.Menu()
        for i in range(n): x = Gtk.MenuItem(label=tn("Écran {n}", n=i + 1)); x.connect("activate", lambda _x, i=i: va(i)); m.append(x)
        m.show_all(); m.popup_at_widget(self.b_ecr, Gdk.Gravity.NORTH, Gdk.Gravity.SOUTH, None)
    def invite(self):
        w = Gtk.Dialog(title=tr("Inviter quelqu'un"), transient_for=self, modal=True, resizable=False); w.get_style_context().add_class("djet"); w.add_button(tr("Fermer"), 0); g = w.get_content_area(); g.set_border_width(18); g.set_spacing(10)
        if self.code and self.code.isdigit():
            g.add(self.lab("Donne ce code, au téléphone ou par message :", "petit")); l = self.lab(S.joli(self.code), "code", True, .5); l.set_selectable(True); l.set_direction(Gtk.TextDirection.LTR); g.add(l); h = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER); g.add(h); copie = lambda t: (lambda c: (c.set_text(t, -1), c.store()))(Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)); self.bouton("Copier le code", lambda: copie(S.joli(self.code)), h); g.add(self.lab("L'autre personne ouvre Le salon sur son DjetOS et tape ce code. Tu verras son nom, et c'est toi qui ouvres.", "petit"))
            if self.page_ok:
                self.bouton("Copier l'adresse", lambda: copie(S.conf()["page"]), h, True); g.add(self.lab("Sur un téléphone ou un PC Windows, elle ouvre cette page, puis tape le code :", "petit")); g.add(self.lab(S.conf()["page"], None, True, .5)); f = os.path.join(tempfile.mkdtemp(prefix="salon-"), "q.png"); r = subprocess.run(["qrencode", "-s", "5", "-m", "2", "-o", f, S.conf()["page"]], capture_output=True); i = Gtk.Image.new_from_file(f) if r.returncode == 0 else None; i and g.add(i)
        L = [p for p in S.proches()]
        if L and self.salle and (self.salle.ouverte or not self.code): g.add(self.lab("Ou sonne chez un proche :", "petit")); [self.bouton(p["nom"], lambda p=p: (w.response(0), self.appelle(p)), g) for p in L]
        elif not self.code: g.add(self.lab("Tu n'as pas encore d'autre proche enregistré. Commence un appel avec un code pour en inviter.", "petit"))
        [l.set_max_width_chars(48) for l in g.get_children() if isinstance(l, Gtk.Label)]; w.show_all(); w.run(); w.destroy()
    def mesure(self):
        """toutes les deux secondes et demie : si quelqu'un nous reçoit mal, l'image s'allège"""
        if not self.salle: return False
        L = [p.lien for p in self.salle.P.values() if p.lien and p.lien.etat == "connected"]; R = []
        def lu(a, b): R.append((a, b)); len(R) == len(L) and self.st and self.st.adapte(max(x for x, _ in R), max(y for _, y in R))
        [l.mesure(lu) for l in L]; return True
    def veille(self, oui):
        """l'écran ne s'éteint pas pendant un appel"""
        for n, o, i in (("org.freedesktop.ScreenSaver", "/org/freedesktop/ScreenSaver", "org.freedesktop.ScreenSaver"), ("org.freedesktop.PowerManagement", "/org/freedesktop/PowerManagement/Inhibit", "org.freedesktop.PowerManagement.Inhibit")):
            try:
                b = Gio.bus_get_sync(Gio.BusType.SESSION, None)
                if oui: self.inhibe.append((n, o, i, b.call_sync(n, o, i, "Inhibit", GLib.Variant("(ss)", ("Le salon", "appel")), None, 0, 1500, None).unpack()[0]))
            except GLib.Error: pass
        if not oui:
            for n, o, i, c in self.inhibe:
                try: Gio.bus_get_sync(Gio.BusType.SESSION, None).call_sync(n, o, i, "UnInhibit", GLib.Variant("(u)", (c,)), None, 0, 1500, None)
                except GLib.Error: pass
            self.inhibe = []
    def raccroche(self, t=None):
        if not self.salle: return
        if self.sonne: self.sonnette.envoie(self.sonne, "raccroche"); self.sonne = None
        self.salle.ferme(); self.salle = None; self.code = None; self.hote = False; self.cle_salle = None; GLib.source_remove(self.t_mes); self.veille(False); [x.pose(None) for x in self.T.values()]; self.T = {}; self.st.muet and self.micro(); self.moi.pose(None); self.moi = None; self.marque(self.b_cam, False); self.pages.set_visible_child_name("accueil"); self.err.set_text(t or tr("L'appel est terminé.")); self.filme("camera")
    def touche(self, _w, e):
        if self.salle and e.state & Gdk.ModifierType.CONTROL_MASK:
            f = {Gdk.KEY_m: self.micro, Gdk.KEY_e: self.camera}.get(Gdk.keyval_to_lower(e.keyval)); f and f(); return bool(f)
    def quitte(self): os.path.exists(S.OUVERT) and os.unlink(S.OUVERT); self.salle and self.salle.ferme(); self.st and self.st.ferme(); self.son and self.son.ferme(); self.sonnette.ferme(); c = GLib.MainContext.default(); fin = time.time() + .5; [c.iteration(False) for _ in iter(lambda: time.time() < fin, False)]; self.rel.ferme()
def bip(n):
    f = f"/usr/share/sounds/freedesktop/stereo/{n}.oga"; os.path.exists(f) and not M.ESSAI and subprocess.Popen(["pw-play", f], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
class Sonnerie(Fen):
    """quelqu'un appelle. fini(vrai ou faux)"""
    def __init__(s, nom, fini, seule=False):
        super().__init__("Le salon", 420, 260); seule or s.disconnect_by_func(Gtk.main_quit); s.fini = fini; s.dit = False; s.set_keep_above(True); s.set_urgency_hint(True); s.b.set_valign(Gtk.Align.CENTER); r = Gtk.Label(label=initiale(nom), halign=Gtk.Align.CENTER); r.get_style_context().add_class("rond"); s.b.add(r); s.b.add(s.lab(tn("{n} t'appelle", n=nom), "grand", True, .5)); h = Gtk.Box(spacing=14, halign=Gtk.Align.CENTER); s.b.add(h); s.bouton("Répondre", lambda: s.va(True), h, True); s.bouton("Plus tard", lambda: s.va(False), h); s.connect("destroy", lambda *_: s.va(False)); s.n = 0; s.coup(); s.t = GLib.timeout_add(3000, s.coup)
    def coup(s):
        if s.dit: return False
        s.n += 1; s.n > 16 and s.va(False); s.dit or bip("phone-incoming-call"); return not s.dit
    def va(s, oui):
        if s.dit: return
        s.dit = True; s.fini(oui); s.destroy()
def principal(a):
    couleurs(PLUS)
    if a[:1] == ["--sonne"]: r = []; Sonnerie(S.propre(a[1] if len(a) > 1 else "?", 40), r.append, True).show_all(); Gtk.main(); os._exit(10 if r and r[0] else 1)
    o = {}
    if a[:1] == ["--salle"] and re.fullmatch(r"[0-9a-f]{64}", a[1] if len(a) > 1 else ""): o["salle"] = a[1]
    elif a[:1] == ["--appelle"]: o["appelle"] = S.trouve(" ".join(a[1:]))
    elif a and not a[0].startswith("--"): o["code"] = " ".join(a)
    w = Salon(**o); w.show_all(); w.panneau.hide(); Gtk.main()
