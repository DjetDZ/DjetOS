"""Le turbo, la fenêtre : un jeu, ce qui le freine, et un réglage."""
import datetime as D, json, os, subprocess
import djet_turbo as T, djet_turbo_boutiques as B, djet_jeux as J
from djet_fen import *
from gi.repository import GdkPixbuf, Gio, Pango
CSS4 = b""".djet button.mode { padding: 10px 12px; border-radius: 12px; background: rgba(255,255,255,.05); border: 2px solid transparent; box-shadow: none; } .djet button.mode:hover { background: rgba(255,255,255,.11); } .djet button.mode:checked { border-color: #22d3ee; background: rgba(34,211,238,.12); } .djet .enorme { font-size: 40px; font-weight: bold; } .djet list, .djet list row { background: transparent; } .djet list row { border-radius: 10px; padding: 4px; } .djet list row:selected { background: rgba(33,150,217,.55); } .djet .puce { border-radius: 9px; padding: 2px 9px; background: rgba(255,255,255,.10); font-weight: bold; } .djet .vert { color: #4ade80; } .djet .orange { color: #fbbf24; } .djet .rouge { color: #fb7185; } .djet scale slider { background: #dfe6ff; } .djet scale trough { background: rgba(255,255,255,.14); }"""
MODES = {"auto": ("Tout seul", "Je mesure chaque partie et je règle le jeu."), "beau": ("Le plus beau", "L'image d'abord, 40 images par seconde au moins."), "fluide": ("Le plus fluide", "Autant d'images que ton écran peut en montrer."), "calme": ("Au calme", "Moins de bruit, moins de chaleur, plus de batterie."), "aucun": ("Ne touche à rien", "Le jeu se lance comme il est.")}
CAUSES = {"bien": "Le jeu tient le rythme.", "carte": "C'est la carte graphique qui freine : elle travaille à fond.", "proc": "C'est le processeur, ou le jeu lui-même, qui freine. Baisser la qualité de l'image n'y changerait rien."}
CONSEILS = {"chaud": "Le PC chauffe trop et ralentit pour se protéger. Dégage les grilles d'aération et enlève la poussière.", "memoire": "La mémoire du PC est pleine. Ferme le navigateur et les autres logiciels avant de jouer.", "textures": "La mémoire de la carte graphique est pleine. Dans le jeu, baisse la qualité des textures d'un cran.", "saccades": "Le rythme est irrégulier. C'est courant la première fois, le temps que le jeu prépare ses effets : rejoue avant de juger.", "inutile": "Le jeu calcule plus d'images que ton écran n'en montre : une limite évite du bruit et de la chaleur pour rien.", "marge": "Il reste de la marge : l'image peut redevenir plus fine."}
AVIS = {"natif": ("Fait pour Linux", "vert"), "parfait": ("Marche parfaitement", "vert"), "bien": ("Marche bien, parfois après un réglage", "vert"), "moyen": ("Marche avec des défauts", "orange"), "difficile": ("Marche mal", "orange"), "bloque": ("Ne marche pas", "rouge")}
def rempli(t, **k):
    t = tr(t)
    for a, b in k.items(): t = t.replace("{" + a + "}", f"\u2068{b}\u2069")
    return t
def annonce(cle, quoi, v):
    """la phrase dite après une partie"""
    n = next((j["nom"] for j in J.tous() if j["cle"] == cle), tr("Ton jeu"))
    if quoi == "essai": return n, rempli("{n} images par seconde. La prochaine fois, j'essaie une image calculée à {p} % puis agrandie.", n=v["ips"], p=v["part"]) if v["part"] < 100 and v["cause"] == "carte" else rempli("{n} images par seconde. La prochaine fois, j'essaie une limite à {l}, pour un rythme plus régulier.", n=v["ips"], l=v["limite"]) if v["cause"] == "proc" else rempli("{n} images par seconde, plus que ton écran n'en montre. La prochaine fois, je limite à {l}.", n=v["ips"], l=v["limite"]) if v["limite"] else rempli("{n} images par seconde : il y a de la marge. La prochaine fois, j'essaie une image plus fine.", n=v["ips"])
    return n, rempli("C'est mieux : {a} images par seconde avant, {b} maintenant. Je garde.", a=v["avant"], b=v["apres"]) if quoi == "mieux" and v["apres"] > v["avant"] * 1.05 else tr("Le réglage essayé convient. Je garde.") if quoi == "mieux" else tr("L'essai n'a rien apporté. Je remets comme avant.")
class Turbo(Fen):
    def __init__(self, cle=None):
        super().__init__("Le turbo", 1020, 690); z = Gdk.Display.get_default().get_monitor(0).get_workarea(); self.resize(min(1020, z.width - 40), min(690, z.height - 60)); self.b.set_border_width(14); self.veut = cle; self.j = None; self.P = None; self.L = []; self.R = set(); b = self.onglet("jeux", "Jeux"); self.ruban = V(8); b.add(self.ruban); h = Gtk.Box(spacing=14); b.pack_start(h, True, True, 0); g = V(8); g.set_size_request(270, -1); h.add(g); self.q = Gtk.SearchEntry(placeholder_text=tr("Chercher un jeu…")); g.add(self.q); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); g.pack_start(s, True, True, 0); self.l = Gtk.ListBox(); s.add(self.l); self.l.connect("row-selected", lambda _l, r: r and self.montre(r.j)); self.l.set_filter_func(lambda r: self.q.get_text().lower() in r.j["nom"].lower()); self.q.connect("search-changed", lambda *_: self.l.invalidate_filter()); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); h.pack_start(s, True, True, 0); self.z = V(12); self.z.set_border_width(4); self.z.set_margin_end(12); s.add(self.z); self.mon_pc = self.liste(self.onglet("pc", "Mon PC"), 10); self.z.add(self.lab("Je cherche tes jeux…", "petit")); self.fond(lambda: (T.pc(), J.tous(), B.relies()), self.pose)
    def pose(self, r, e):
        if not r: self.vide(self.z); self.z.add(self.lab("Je n'ai pas pu lire tes jeux.", "alerte")); self.z.show_all(); return
        self.P, self.L, self.R = r; self.vide(self.l); c = T.lire(); choix = None
        for j in self.L:
            b = Gtk.Box(spacing=10); b.add(self.image(j["image"])); v = V(0); v.set_valign(Gtk.Align.CENTER); n = self.lab(j["nom"], None, True); n.set_line_wrap(False); n.set_ellipsize(Pango.EllipsizeMode.END); v.add(n); k = c["jeux"].get(j["cle"], {}).get("parties"); v.add(self.lab(rempli("{n} images par seconde", n=round(k[-1]["ips"])) if k else j["source"], "petit", True)); b.pack_start(v, True, True, 0); x = Gtk.ListBoxRow(); x.add(b); x.j = j; self.l.add(x); choix = choix or (x if self.veut in (None, j["cle"]) else None)
        self.l.show_all(); self.rubans(); self.page_pc(); self.vide(self.z)
        if choix: self.l.select_row(choix)
        elif not self.L: self.z.add(self.lab("Aucun jeu pour l'instant. Installe Steam, Heroic ou Lutris depuis la boutique, ou ajoute un jeu dans L'arcade.")); self.bouton("Ouvrir L'arcade", lambda: subprocess.Popen(["djet-arcade"], start_new_session=True), self.z, True); self.z.show_all()
    def image(self, i, h=44):
        if i.startswith("/"):
            try: return Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(i, h, h, True))
            except GLib.Error: i = "applications-games"
        x = Gtk.Image.new_from_gicon(Gio.Icon.new_for_string(i), Gtk.IconSize.DIALOG); x.set_pixel_size(h - 8); return x
    # --- ce qui manque
    def exterieurs(self): return [j["cle"] for j in self.L if j["source"] in ("Steam", "Epic", "GOG", "Lutris") and j["cmd"] and j["cmd"][0] != "flatpak"]
    def rubans(self):
        self.vide(self.ruban); n = [k for k in self.exterieurs() if k not in self.R]
        if n: c = self.carte(self.ruban); c.pack_start(self.lab(rempli("Jeux de Steam, Epic, GOG ou Lutris qui ne passent pas encore par Le turbo : {n}", n=len(n)), None, True), True, True, 0); self.bouton("Les relier", lambda: self.relie(n, True), c, True)
        if self.L and not self.P["gamescope"] and os.path.exists("/usr/bin/apt-cache"): c = self.carte(self.ruban); c.pack_start(self.lab("Pour calculer l'image en plus petit sans la rendre floue, il faut un petit outil (quelques Mo)."), True, True, 0); self.bi = self.bouton("Installer", self.installe, c)
        self.ruban.show_all()
    def installe(self):
        self.bi.set_sensitive(False); self.bi.set_label(tr("J'installe…"))
        def fini(r, e): self.P = T.pc(); self.rubans(); self.page_pc(); c = T.lire(); self.P["gamescope"] and (c.update(gamescope=True), T.ecrire(c)); r not in (0, 126, 127) and self.dit(tr("Le téléchargement n'a pas marché. Réessaie plus tard.") if r != 3 else tr("Cet outil n'existe pas pour cette base de DjetOS : ouvre Le socle pour passer à la 26.04. En attendant, je change la définition de l'écran pendant la partie."))
        self.fond(lambda: subprocess.run(["pkexec", "/usr/local/bin/djet-admin", "turbo"], capture_output=True).returncode, fini)
    def relie(self, L, oui):
        def fini(r, e):
            n, O = r or (0, [])
            if e: self.dit(tr("Un fichier de réglages n'a pas pu être lu. Rien n'a été changé dedans."))
            elif O: self.dit(rempli("Ferme d'abord {n}, complètement (aussi dans l'icône près de l'heure), puis recommence.", n=", ".join(O)))
            self.R = B.relies(); self.rubans(); self.page_pc()
        self.fond(lambda: B.relie(L, oui), fini)
    # --- un jeu
    def change(self, **k): self.r = T.jeu(self.j["cle"], **k)
    def montre(self, j):
        self.j = j; r = self.r = T.jeu(j["cle"]); z = self.z; self.vide(z); h = Gtk.Box(spacing=12); z.add(h); h.add(self.image(j["image"], 60)); v = V(2); v.set_valign(Gtk.Align.CENTER); v.add(self.lab(j["nom"], "grand", True)); v.add(self.lab(j["source"], "petit", True)); h.pack_start(v, True, True, 0); j["cmd"] and self.bouton("Jouer", lambda: subprocess.Popen(["djet-arcade", "--lancer", j["cle"]], start_new_session=True), h, True); g = Gtk.Grid(row_spacing=8, column_spacing=8, column_homogeneous=True); z.add(g); prem = None
        for i, (k, (t, d)) in enumerate(MODES.items()):
            b = Gtk.RadioButton.new_from_widget(prem); prem = prem or b; b.set_mode(False); b.get_style_context().add_class("mode"); w = V(2); w.add(self.lab(t)); w.add(self.lab(d, "petit")); b.add(w); b.set_active(k == r["mode"]); b.get_accessible().set_name(tr(t)); b.connect("toggled", lambda b, k=k: b.get_active() and k != self.r["mode"] and (self.change(mode=k, essai=None, refus=[], **({"part": 1.0, "limite": 0} if self.r["mode"] == "auto" or k == "auto" else {})), GLib.idle_add(lambda: (self.montre(j), False)[1]))); g.attach(b, i % 3, i // 3, 1, 1)
        self.resultat(z, r); j.get("appid") and self.avis(z, j); self.avance(z, j, r); z.show_all()
    def resultat(self, z, r):
        p = r["parties"]
        if not self.P["mangohud"]: z.add(self.lab("L'outil de mesure manque sur ce PC : installe le profil « Jeu » dans Bienvenue.", "alerte")); return
        if not p: z.add(self.lab("Je ne connais pas encore ce jeu.", "section")); z.add(self.lab("Joue au moins deux minutes : je mesurerai pendant la partie, sans rien afficher à l'écran, et je te dirai ce qui le freine." if r["mode"] != "aucun" else "Dans ce mode, je ne mesure rien.")); return
        m = p[-1]; g = T.diagnostic(m, self.P, r); h = Gtk.Box(spacing=18); z.add(h); v = V(0); h.add(v); but = min(T.cible(r["mode"], self.P["ecran"]["hz"]), T.effectif(r, self.P)[1] or 999); v.add(self.lab(str(round(m["ips"])), "enorme " + ("vert" if m["ips"] >= but * .92 else "orange" if m["ips"] >= 30 else "rouge"), True)); v.add(self.lab("images par seconde", "petit")); v.add(self.lab(rempli("{n} dans les pires moments", n=round(m["bas"])), "petit", True)); d = Gtk.DrawingArea(); d.set_size_request(-1, 110); d.connect("draw", self.courbe, p); h.pack_start(d, True, True, 0); z.add(self.lab(CAUSES[g["cause"]])); [z.add(self.lab(CONSEILS[c], "alerte" if c in ("chaud", "memoire", "textures") else "petit")) for c in g["conseils"]]; part, lim = T.effectif(r, self.P)
        if part < .99 or lim: z.add(self.lab(" · ".join(([rempli("Image calculée à {p} % puis agrandie", p=round(part * 100))] if part < .99 else []) + ([rempli("Limite : {l} images par seconde", l=lim)] if lim else [])) + ("  (" + tr("à l'essai") + ")" if r["essai"] else ""), None, True))
        if r["acquis"]:
            z.add(self.lab("Ce que j'ai gardé", "section"))
            for a in r["acquis"][:-4:-1]: z.add(self.lab(f"{D.date.fromtimestamp(a.get('date', 0)):%d/%m} : " + " · ".join(([rempli("image à {p} %", p=round(a["part"] * 100))] if a["part"] < .99 else []) + ([rempli("limite à {l}", l=a["limite"])] if a["limite"] else []) or [tr("image complète")]) + f"  →  {a['avant']} ▸ {a['apres']}", "petit", True))
    def courbe(self, w, cr, p):
        """les dernières parties : la moyenne en clair, les pires moments en dessous"""
        L, H = w.get_allocated_width(), w.get_allocated_height() - 16; haut = max(max(x["ips"] for x in p) * 1.1, self.P["ecran"]["hz"] * 1.05); n = max(len(p), 8); e = L / n; y = lambda v: H - v / haut * H; hz = min(self.P["ecran"]["hz"], haut); cr.set_source_rgba(*teintes.rvb(1, 1, 1, .22)); cr.set_dash([4, 4]); cr.set_line_width(1); cr.move_to(0, y(hz)); cr.line_to(L, y(hz)); cr.stroke(); cr.set_dash([]); cr.set_font_size(10); cr.set_source_rgba(*teintes.rvb(.9, .92, 1, .65)); cr.move_to(L - 24, y(hz) + 12); cr.show_text(str(round(hz)))
        for i, x in enumerate(p): l = min(26, e * .6); a = i * e + (e - l) / 2; cr.set_source_rgba(.13, .83, .93, .9 if i == len(p) - 1 else .5); cr.rectangle(a, y(x["ips"]), l, H - y(x["ips"])); cr.fill(); cr.set_source_rgba(*teintes.rvb(.04, .06, .19, .45)); cr.rectangle(a, y(min(x["bas"], x["ips"])), l, H - y(min(x["bas"], x["ips"]))); cr.fill(); cr.set_source_rgba(*teintes.rvb(.9, .92, 1, .8)); t = str(round(x["ips"])); q = cr.text_extents(t); cr.move_to(a + (l - q.width) / 2, H + 12); cr.show_text(t)
    # --- les autres joueurs
    def avis(self, z, j):
        h = self.carte(z); self.ha = h; h.pack_start(self.lab("L'avis des autres joueurs sur Linux", None), True, True, 0)
        if T.lire()["avis"]: self.demande(j)
        else: b = self.bouton("Demander", lambda: (lambda c: (c.update(avis=True), T.ecrire(c), self.page_pc(), self.demande(j)))(T.lire()), h); b.set_tooltip_text(tr("Demande à protondb.com et areweanticheatyet.com. Ces sites sauront quel jeu tu regardes."))
    def demande(self, j):
        def fini(r, e):
            if self.j is not j or not self.ha.get_parent(): return
            [self.ha.remove(x) for x in self.ha.get_children()[1:]]; a, t = r or (None, None)
            if t == "refuse": self.ha.add(self.lab("L'anti-triche refuse Linux", "puce rouge"))
            if a and t != "refuse": n, c = AVIS[a["niveau"]]; x = self.lab(tr(n) + f" ({a['nombre']})", "puce " + c, True); x.set_tooltip_text("protondb.com"); self.ha.add(x)
            if e: self.ha.add(self.lab("Vérifie ta connexion Internet, puis réessaie.", "petit"))
            elif not a and t != "refuse": self.ha.add(self.lab("Personne n'a encore donné son avis.", "petit"))
            self.ha.show_all()
        self.fond(lambda: (B.avis(j["appid"]), B.antitriche(j["appid"], j["nom"])), fini)
    # --- régler soi-même
    def avance(self, z, j, r):
        x = Gtk.Expander(label_widget=self.lab("Régler moi-même"), label_fill=True); z.add(x); v = V(10); x.set_halign(Gtk.Align.START); rv = Gtk.Revealer(reveal_child=getattr(self, "ouvert", False)); rv.add(v); z.add(rv); x.set_expanded(getattr(self, "ouvert", False)); x.connect("notify::expanded", lambda x, _p: (setattr(self, "ouvert", x.get_expanded()), rv.set_reveal_child(x.get_expanded()))); pris = r["mode"] == "aucun"
        def ligne(t, w): h = Gtk.Box(spacing=12); h.pack_start(self.lab(t), True, True, 0); w.set_valign(Gtk.Align.CENTER); w.get_accessible().set_name(tr(t)); h.add(w); v.add(h); return w
        def main(**k): self.change(**k, essai=None, refus=[], **({"mode": "fluide"} if self.r["mode"] == "auto" and ("part" in k or "limite" in k) else {})); GLib.idle_add(lambda: (self.montre(j), False)[1])          # un réglage choisi à la main n'est plus changé tout seul
        e = self.P["ecran"]; c = Gtk.ComboBoxText(sensitive=not pris); [c.append(str(p), f"\u2066{round(e['l'] * p / 2) * 2} × {round(e['h'] * p / 2) * 2}\u2069" + (f"  ({round(p * 100)} %)" if p < 1 else "")) for p in T.PARTS]; c.set_active_id(str(T.pas(r["part"]) if r["part"] < .99 else 1)); c.connect("changed", lambda c: main(part=float(c.get_active_id()))); ligne("Image calculée par le jeu", c); c = Gtk.ComboBoxText(sensitive=not pris); [c.append(str(l), str(l) if l else tr("Aucune")) for l in sorted({*T.LIMITES, r["limite"], e["hz"]}) if l <= max(e["hz"], r["limite"], 60)]; c.set_active_id(str(r["limite"])); c.connect("changed", lambda c: main(limite=int(c.get_active_id()))); ligne("Limite d'images par seconde", c); s = Gtk.Switch(active=r["compteur"]); s.connect("notify::active", lambda s, _p: self.change(compteur=s.get_active())); ligne("Afficher le compteur pendant la partie", s)
        if self.P["deux"]: c = Gtk.ComboBoxText(); [c.append(k, tr(t)) for k, t in (("auto", "Choix automatique"), ("puissante", "La plus puissante"), ("economie", "La plus économe"))]; c.set_active_id(r["carte"]); c.connect("changed", lambda c: self.change(carte=c.get_active_id())); ligne("Carte graphique", c)
        if j.get("appid") and j["cmd"][0] != "flatpak" and B.base_steam(): self.proton(v, ligne, j)
        if r["parties"]: self.bouton("Oublier ce que je sais de ce jeu", lambda: (self.change(part=1.0, limite=0, essai=None, acquis=[], parties=[], refus=[]), self.montre(j)), v)
    def proton(self, v, ligne, j):
        c = Gtk.ComboBoxText(); c.append("", tr("Celle de Steam")); [c.append(n, n) for n in B.protons()]; a = B.proton(j["appid"]); a and a not in B.protons() and c.append(a, a); c.set_active_id(a)
        def met(c):
            try: B.proton(j["appid"], c.get_active_id())
            except B.Ouvert: self.dit(rempli("Ferme d'abord {n}, complètement (aussi dans l'icône près de l'heure), puis recommence.", n="Steam")); GLib.idle_add(lambda: (self.montre(j), False)[1])
            except (OSError, ValueError): self.dit(tr("Un fichier de réglages n'a pas pu être lu. Rien n'a été changé dedans."))
        c.connect("changed", met); ligne("Version de Proton (jeux Windows)", c); h = Gtk.Box(spacing=10); v.add(h); h.pack_start(self.lab("Un jeu Windows qui ne démarre pas marche parfois avec une version faite par d'autres joueurs, GE-Proton (environ 600 Mo).", "petit"), True, True, 0)
        def prend():
            b.set_sensitive(False); f = lambda p: GLib.idle_add(lambda: (b.set_label(f"{p} %"), False)[1])
            def fini(r, e): b.set_label(tr("Télécharger")); b.set_sensitive(True); self.dit(rempli("{n} est installé. Choisis-le ici pour ce jeu, puis relance Steam.", n=r) if r else tr("Il n'y a pas assez de place sur le disque.") if str(e) == "place" else tr("Le téléchargement n'a pas marché. Réessaie plus tard.")); self.j is j and self.montre(j)
            self.fond(lambda: B.proton_installe(f), fini)
        b = self.bouton("Télécharger", prend, h)
    # --- le PC
    def page_pc(self):
        z = self.mon_pc; self.vide(z); P = self.P; e = P["ecran"]; G = {"nvidia": "NVIDIA", "amd": "AMD", "intel": "Intel"}
        def fait(t, d, c="", b=None): k = self.carte(z); v = V(2); v.add(self.lab(t)); v.add(self.lab(d, "petit " + c, True)); k.pack_start(v, True, True, 0); b and k.add(b)
        fait("Écran", f"{e['l']} × {e['h']}, {e['hz']} Hz"); fait("Carte graphique", " + ".join(G[c["genre"]] + (f" ({c['mem']:.0f} Go)" if c["mem"] >= 1 else "") for c in P["cartes"]) or tr("Inconnue")); fait("Mémoire", f"{P['ram']:.0f} Go", "" if P["ram"] > 7 else "orange"); fait("Mesure des parties", tr("Prête") if P["mangohud"] else tr("L'outil de mesure manque sur ce PC : installe le profil « Jeu » dans Bienvenue."), "vert" if P["mangohud"] else "orange"); fait("Image calculée en plus petit", tr("Prête") if P["gamescope"] and T.lire()["gamescope"] else tr("Ta carte graphique ne l'accepte pas : je change la définition de l'écran pendant la partie.") if P["gamescope"] else tr("Sans l'outil, je change la définition de l'écran pendant la partie."), "vert" if P["gamescope"] and T.lire()["gamescope"] else "orange"); c = T.lire(); s = Gtk.Switch(active=c["mesure"], valign=Gtk.Align.CENTER); s.get_accessible().set_name(tr("Mesurer mes parties")); s.connect("notify::active", lambda s, _p: (lambda c: (c.update(mesure=s.get_active()), T.ecrire(c)))(T.lire())); fait("Mesurer mes parties", tr("Les mesures restent sur ce PC. Seul leur résumé est gardé."), "", s); s = Gtk.Switch(active=c["avis"], valign=Gtk.Align.CENTER); s.get_accessible().set_name(tr("L'avis des autres joueurs sur Linux")); s.connect("notify::active", lambda s, _p: (lambda c: (c.update(avis=s.get_active()), T.ecrire(c), self.j and self.montre(self.j)))(T.lire())); fait("L'avis des autres joueurs sur Linux", tr("Demande à protondb.com et areweanticheatyet.com. Ces sites sauront quel jeu tu regardes."), "", s); X = self.exterieurs(); n = len([k for k in X if k in self.R])
        if n: fait("Steam, Epic, GOG et Lutris", rempli("Jeux qui passent par Le turbo, même lancés depuis leur propre logiciel : {n}", n=n), "", self.bouton("Les délier", lambda: self.relie([k for k in X if k in self.R], False)))
        z.show_all()
