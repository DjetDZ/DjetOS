"""L'envol, la fenêtre : essayer le nouvel affichage, le garder ou revenir."""
import os, subprocess
import djet_envol as E
from djet_vol import VOL, flotte
from djet_fen import *
CSS5 = b""".djet .ecran { background: rgba(255,255,255,.05); border: 2px solid rgba(160,180,255,.12); border-radius: 16px; padding: 18px; } .djet .ecran.ici { border-color: #22d3ee; background: rgba(34,211,238,.08); } .djet .marque { color: #22d3ee; font-weight: bold; } .question { border: 2px solid #22d3ee; } .djet .rebours { font-size: 34px; font-weight: bold; color: #22d3ee; }"""
SOUCIS = {"base": "Il faut la base Ubuntu 26.04. Le socle peut y passer ton PC sans rien effacer.", "carte": "Ce PC n'a pas de carte graphique que le nouvel affichage sache piloter.", "paquets": "Il manque quelques pièces, à télécharger une fois (3 Mo).", "nvidia-vieux": "Le pilote de ta carte NVIDIA est trop ancien pour le nouvel affichage.", "nvidia": "Avec une carte NVIDIA, des images peuvent clignoter. Si c'est le cas, reviens à l'ancien.", "tablette": "Le clavier à l'écran du mode tablette n'est pas encore prêt pour le nouvel affichage.", "aides": "Tu te sers d'une aide qui ne marche pas encore ici : lecteur d'écran, clic sans bouton, clavier à l'écran ou touches adaptées. Reste plutôt sur l'ancien."}
GAINS = (("security-high-symbolic", "Un logiciel ne peut plus lire ce que tu tapes dans les autres fenêtres."), ("video-display-symbolic", "L'image arrive entière : plus de coupure en travers pendant une vidéo ou un défilement."), ("zoom-in-symbolic", "Chaque écran peut avoir sa propre taille d'affichage."))
PERTES = ("les gestes à trois doigts du pavé tactile", "les images des fenêtres dans la vue des activités, et la voisine proposée quand tu colles une fenêtre au bord", "le lecteur d'écran, le clic sans bouton, le clavier à l'écran et les touches adaptées")
class Envol(Fen):
    def __init__(self):
        super().__init__("L'envol", 780, 660); z = Gdk.Display.get_default().get_monitor(0).get_workarea(); self.resize(min(780, z.width - 40), min(660, z.height - 60)); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); self.z = V(14); s.add(self.z); self.b.pack_start(s, True, True, 0); self.dessine()
    def dessine(self):
        z = self.z; self.vide(z); S = E.pret(); bloque = next((k for k, b in S if b), None); z.add(self.lab("L'envol", "grand")); z.add(self.lab("DjetOS a deux façons de dessiner l'écran. La nouvelle, Wayland, est plus fluide et plus sûre. L'ancienne, X11, connaît tous les logiciels. Tu changes quand tu veux, rien n'est effacé.", "petit"))
        if E.lire().get("echec"): c = self.carte(z); c.pack_start(self.lab("Le nouvel affichage n'a pas tenu la dernière fois : je suis revenu à l'ancien." if E.lire()["echec"] == "plante" else "Tu n'as pas confirmé que l'image était bonne : je suis revenu à l'ancien affichage.", "alerte"), True, True, 0)
        g = Gtk.Box(spacing=14, homogeneous=True); z.add(g)
        for ici, nom, mot in ((not VOL, "L'ancien affichage", "Éprouvé, compatible avec tout."), (VOL, "Le nouvel affichage", "Plus fluide, plus sûr. Encore jeune.")):
            v = V(6); [v.get_style_context().add_class(k) for k in ("ecran", *(["ici"] if ici else []))]; v.add(self.lab(nom, "section")); v.add(self.lab(mot, "petit")); v.add(self.lab("Tu y es" if ici else " ", "marque")); g.add(v)
        for k, _ in S: c = self.carte(z); c.add(Gtk.Image.new_from_icon_name("dialog-warning-symbolic", Gtk.IconSize.LARGE_TOOLBAR)); c.pack_start(self.lab(SOUCIS[k], "alerte" if k != "paquets" else None), True, True, 0)
        h = Gtk.Box(spacing=10); z.add(h); self.h = h
        if VOL: self.bouton("Revenir à l'ancien affichage…", self.retour, h, True)
        elif not bloque: self.bouton("Essayer le nouvel affichage…", self.essai, h, True)
        if E.choisi() != VOL and not bloque: h.add(self.lab("Le changement se fera à ta prochaine connexion.", "petit"))
        z.add(self.lab("Ce que tu y gagnes", "section"))
        for i, t in GAINS: l = Gtk.Box(spacing=12); l.add(Gtk.Image.new_from_icon_name(i, Gtk.IconSize.LARGE_TOOLBAR)); l.pack_start(self.lab(t), True, True, 0); z.add(l)
        z.add(self.lab("Ce qui n'y est pas encore", "section"))
        for t in PERTES: z.add(self.lab("•  " + tr(t), "petit", True))
        x = Gtk.CheckButton(label=tr("Dessiner avec le processeur (si l'image clignote ou reste noire)"), active=E.doux()); x.connect("toggled", lambda x: E.doux(x.get_active())); z.add(x); z.show_all()
    def essai(self):
        if E.manque():
            self.h.set_sensitive(False); self.fond(lambda: subprocess.run(["pkexec", "/usr/local/bin/djet-admin", "envol"], capture_output=True).returncode, lambda r, e: (self.h.set_sensitive(True), self.essai() if not r and not e and not E.manque() else self.dit(tr("L'installation n'a pas abouti. Vérifie ta connexion Internet.")))); return
        if self.sur(tr("Ta session va se fermer : enregistre d'abord ton travail. En te reconnectant, tu seras sur le nouvel affichage. Si l'image n'est pas bonne, ne touche à rien : l'ancien revient tout seul en une minute."), "Fermer la session"): self.fond(E.active, lambda *_: E.sort())
    def retour(self):
        if self.sur(tr("Ta session va se fermer : enregistre d'abord ton travail. En te reconnectant, tu seras sur l'ancien affichage."), "Fermer la session"): self.fond(E.revient, lambda *_: E.sort())
class Confirme(Gtk.Window):
    """la première fois : sans réponse en une minute, c'est que l'on ne voit rien"""
    def __init__(self, fini, n=60):
        super().__init__(title=tr("L'envol"), decorated=False); self.fini = fini; self.n = n; self.get_style_context().add_class("djet"); self.get_style_context().add_class("question"); flotte(self, "seul"); b = V(14); b.set_border_width(30); self.add(b); l = lambda t, c, brut=False: Fen.lab(self, t, c, brut, .5); b.add(l("Tu vois bien ton bureau ?", "grand")); b.add(l("Voici le nouvel affichage. Si tu ne réponds pas, je reviens à l'ancien.", "petit")); self.r = l(str(n), "rebours", True); b.add(self.r); h = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER); b.add(h); Fen.bouton(self, "Revenir à l'ancien", lambda: self.rend(False), h); x = Fen.bouton(self, "Oui, je le garde", lambda: self.rend(True), h, True); self.show_all(); x.grab_focus(); GLib.timeout_add_seconds(1, self.tic)
    def tic(self):
        self.n -= 1; self.r.set_text(str(max(0, self.n))); self.n <= 0 and self.fini and self.rend(False); return bool(self.fini)
    def rend(self, oui): f, self.fini = self.fini, None; self.destroy(); f and f(oui)
def confirme():
    couleurs(CSS5)
    def fini(oui): E.ecrire(confirme=oui); oui or (E.revient("noir"), E.sort()); Gtk.main_quit()
    Confirme(fini); Gtk.main()
def fenetre(): ouvrir(Envol, CSS5)
