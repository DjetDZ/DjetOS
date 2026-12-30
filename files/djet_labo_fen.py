"""Le labo, les fenêtres : mes labos, en créer un, et celle où tourne l'autre système."""
import os, platform, subprocess, threading, time
import datetime as D
import djet_labo as L
from djet_langue import tr, CODE, date_dite
from djet_fen import Fen, Gtk, GLib, V, ouvrir
from gi.repository import GObject
SOUCIS = {"encours": "Ce téléchargement est déjà en cours dans une autre fenêtre.", "pasencore": "Aucune image de DjetOS n'est encore publiée.", "reseau": "Internet ne répond pas. Vérifie la connexion, puis réessaie.", "introuvable": "Le site officiel a changé : je ne trouve plus cette image. Télécharge-la toi-même, puis choisis « J'ai une image ».", "empreinte": "L'image reçue n'est pas celle annoncée par le site officiel. Elle a été effacée. Réessaie.", "place": "Il n'y a pas assez de place sur le disque.", "memoire": "Il ne reste pas assez de mémoire. Ferme des logiciels, ou donne moins de mémoire à ce labo dans ses réglages.", "format": "Ce fichier n'est pas une image que je sais ouvrir.", "image": "Le disque de ce labo est abîmé ou occupé.", "marche": "Éteins d'abord ce labo.", "cle": "Reprends d'abord la clé d'échange.", "gros": "Un fichier est trop gros pour la clé (4 Go au plus).", "oublie": "Ce labo oublie tout à chaque extinction : pas de photo possible.", "pose": "Rouvre d'abord ce labo, il est de côté.", "eteint": "Ce labo est éteint."}
def f(t, *x):
    t = tr(t)
    for i, v in enumerate(x): t = t.replace(f"{{{i}}}", str(v))
    return t
def souci(x): return tr(SOUCIS.get(str(x), "")) or tr("Le labo n'a pas démarré.") + "\n" + str(x)[:400]
def go(n): return f"{n / L.Go:.1f}".replace(".", "," if CODE != "en" else ".") + " " + tr("Go")
def quand(n):
    d = D.datetime.fromtimestamp(n); j = (D.date.today() - d.date()).days; return (tr("Aujourd’hui") if j == 0 else tr("hier") if j == 1 else date_dite(d.date())) + f" {d:%H:%M}"
CSS = b""".djet .marche { color: #4ade80; } .djet .decote { color: #fbbf24; } .machine { background: #05060f; }"""
class Labo(Fen):
    def __init__(self, args=()):
        super().__init__("Le labo", 860, 660); self.fen = {}; self.charge = {}; self.arg = next((a for a in args if os.path.isfile(a)), None); self.corps = V(14); self.b.pack_start(self.corps, True, True, 0); self.connect("delete-event", self.ferme); self.debut()
    def debut(self):
        self.vide(self.corps); self.p = None; z = self.corps
        if platform.machine() != "x86_64": z.add(self.lab("Le labo demande un PC avec un processeur Intel ou AMD.", "grand"))
        elif not L.pret(): self.installe()
        else:
            self.mes(); a, self.arg = self.arg, None
            if a: GLib.idle_add(self.image, a)
        z.show_all()
    def installe(self):
        z = self.corps; z.add(self.lab("Essaie un autre système dans une fenêtre, sans toucher au tien.", "grand")); z.add(self.lab("Linux Mint, Ubuntu, Fedora, Windows : chacun vit dans son propre disque. Tu casses tout ? Tu reviens à la photo d'avant.")); z.add(self.lab("Il faut d'abord installer le moteur du labo : 30 Mo à télécharger.", "petit")); b = self.bouton("Installer le moteur", lambda: va(), z, True); e = self.lab("", "petit", True); z.add(e)
        def va():
            b.set_sensitive(False); e.set_text(tr("Installation en cours…")); self.fond(lambda: subprocess.run(["pkexec", "/usr/local/bin/djet-admin", "labo"], capture_output=True).returncode, fini)
        def fini(c, x):
            if L.pret(): return self.debut()
            b.set_sensitive(True); e.set_text(tr("L'installation n'a pas pu se faire. Vérifie Internet, puis réessaie."))
    # --- mes labos
    def mes(self):
        z = self.corps; h = Gtk.Box(spacing=8); z.add(h); h.pack_start(self.lab("Essaie un autre système dans une fenêtre, sans toucher au tien.", "petit"), True, True, 0); h.pack_end(self.bouton("Nouveau labo", self.nouveau, fort=True), False, False, 0); a = L.acceleration()
        if a != "ok": z.add(self.lab({"bios": "Ton processeur sait accélérer les labos, mais c'est éteint. Au démarrage du PC, ouvre les réglages de la carte mère (F2 ou Suppr) et active « Virtualization », « VT-x » ou « SVM ». En attendant, ce sera très lent.", "droits": "L'accélération n'est pas permise à ce compte. Ferme ta session, puis rouvre-la.", "non": "Ce processeur ne sait pas accélérer les labos : ce sera très lent."}[a], "alerte"))
        self.zl = self.liste(z); self.montre(); GLib.timeout_add(3000, self.suit, z.get_children()[-1])
    def suit(self, w):
        if w.get_parent() is None: return False
        e = [(l["id"], L.en_marche(l), l["pose"]) for l in L.tous()]
        if e != self.vus: self.montre()
        return True
    def montre(self):
        self.vide(self.zl); T = L.tous(); self.vus = [(l["id"], L.en_marche(l), l["pose"]) for l in T]
        if not T: self.zl.add(self.lab("Aucun labo pour l'instant. Clique sur « Nouveau labo ».", "petit"))
        for l, (_, m, p) in zip(T, self.vus):
            k = self.carte(self.zl); v = V(3); v.add(self.lab(l["nom"], "section", True)); v.add(self.lab("En marche" if m else "De côté : il reprendra où tu l'as laissé" if p else "Éteint", "marche" if m else "decote" if p else "petit")); v.add(self.lab(f("{0} de mémoire, {1} sur le disque", go(l["ram"] * 2 ** 20), go(L.taille(l))) + (("  ·  " + tr("oublie tout à l'extinction")) if l["oublie"] else "") + ("" if l["reseau"] else "  ·  " + tr("sans Internet")), "petit", True)); k.pack_start(v, True, True, 0)
            for w in (self.icone("edit-delete-symbolic", "Effacer", lambda l=l: self.efface(l)), self.icone("edit-copy-symbolic", "Dupliquer", lambda l=l: self.copie(l)), self.icone("emblem-system-symbolic", "Réglages", lambda l=l: self.regle(l)), self.icone("camera-photo-symbolic", "Photos", lambda l=l: self.photos(l)), self.bouton("Voir" if m else "Reprendre" if p else "Allumer", lambda l=l: self.allume(l), fort=True)): k.pack_end(w, False, False, 0)
        self.zl.show_all()
    def frais(self, l): return next((x for x in L.tous() if x["id"] == l["id"]), l)
    def allume(self, l, photo=""):
        w = self.fen.get(l["id"])
        if w: return w.present()
        l = self.frais(l); d = self.attente(f("« {0} » s'allume…", l["nom"]))
        def fini(_, x):
            d.destroy(); self.montre()
            if x: return self.dit(souci(x))
            self.fen[l["id"]] = Machine(self, self.frais(l))
        self.fond(lambda: L.revient(l, photo) or L.demarre(self.frais(l)) if photo else L.demarre(l), fini)
    def attente(self, t): d = Gtk.Dialog(title=tr("Le labo"), transient_for=self, modal=True, deletable=False); d.get_style_context().add_class("djet"); g = d.get_content_area(); g.set_border_width(24); g.set_spacing(12); g.add(self.lab(t, brut=True)); s = Gtk.Spinner(); s.start(); g.add(s); d.show_all(); return d
    def fais(self, texte, travail, apres=None):
        d = self.attente(texte)
        def fini(r, x): d.destroy(); self.montre(); self.dit(souci(x)) if x else apres and apres(r)
        self.fond(travail, fini)
    def efface(self, l):
        if L.en_marche(l): return self.dit(tr(SOUCIS["marche"]))
        if self.sur(f("Effacer « {0} » et tout ce qu'il contient ?", l["nom"])): self.fais(tr("J'efface…"), lambda: L.efface(l), lambda _: self.menage(l))
    def menage(self, l):
        i = l.get("iso")
        if i and i.startswith(L.IMG) and os.path.exists(i) and not L.servent(i) and self.sur(f("L'image « {0} » ne sert plus à aucun labo. L'effacer aussi ? Elle prend {1}.", os.path.basename(i), go(os.path.getsize(i)))): os.remove(i)
    def copie(self, l):
        if L.en_marche(l): return self.dit(tr(SOUCIS["marche"]))
        self.fais(tr("Je copie…"), lambda: L.copie(l, f("{0}, copie", l["nom"])))
    def regle(self, l):
        l = self.frais(l); w, g = self.dialogue("Réglages"); g.add(self.lab("Nom")); n = Gtk.Entry(text=l["nom"], max_length=60, activates_default=True); g.add(n); m = L.en_marche(l) or l["pose"]; r, c = self.puissance(g, l["ram"], l["coeurs"]); r.set_sensitive(not m); c.set_sensitive(not m); m and g.add(self.lab("Éteins ce labo pour changer sa puissance.", "petit")); i = Gtk.CheckButton(label=tr("Internet"), active=l["reseau"]); g.add(i); p = Gtk.CheckButton(label=tr("Copier et coller entre ce labo et DjetOS"), active=l["presse"]); g.add(p); x = Gtk.CheckButton(label=tr("Démarrer sur l'image, pas sur le disque"), active=bool(l.get("depuis_image")), sensitive=not m and bool(l["iso"])); g.add(x); w.show_all(); o = w.run(); v = (n.get_text().strip()[:60], int(r.get_value() * 1024), int(c.get_value()), i.get_active(), p.get_active(), x.get_active()); w.destroy()
        if o != 1: return
        l.update(nom=v[0] or l["nom"], ram=v[1], coeurs=v[2], presse=v[4], depuis_image=v[5]); L.garde(l); v[3] != l["reseau"] and self.essaie(lambda: L.reseau(l, v[3])); f_ = self.fen.get(l["id"]); f_ and f_.relit(l); self.montre()
    def essaie(self, travail):
        try: return travail()
        except L.Souci as x: self.dit(souci(x))
    def puissance(self, g, ram, coeurs):
        t = L.memoire()[0]; h = Gtk.Box(spacing=8); r = Gtk.SpinButton.new_with_range(.5, max(1, int(t - 1)), .5); r.set_digits(1); r.set_value(ram / 1024); h.add(self.lab("Mémoire")); h.add(r); h.add(self.lab(f("Go sur {0}", round(t)), "petit", True)); g.add(h); h = Gtk.Box(spacing=8); c = Gtk.SpinButton.new_with_range(1, os.cpu_count() or 1, 1); c.set_value(coeurs); h.add(self.lab("Cœurs du processeur")); h.add(c); h.add(self.lab(f("sur {0}", os.cpu_count() or 1), "petit", True)); g.add(h); return r, c
    # --- les photos
    def photos(self, l):
        l = self.frais(l); w = Gtk.Dialog(title=f("Photos de « {0} »", l["nom"]), transient_for=self, modal=True); w.get_style_context().add_class("djet"); w.set_default_size(520, 380); w.add_button(tr("Fermer"), 0); g = w.get_content_area(); g.set_border_width(16); g.set_spacing(10); g.add(self.lab("Une photo garde l'état du système. Prends-en une avant une expérience : tu pourras revenir en arrière d'un clic.", "petit")); z = self.liste(g)
        def prend(): self.fond(lambda: L.photographie(self.frais(l)), lambda r, x: x and self.dit(souci(x)) or remplit())
        g.add(self.bouton("Prendre une photo", prend, fort=True))
        def revient(n):
            if L.en_marche(l): return self.dit(tr(SOUCIS["marche"]))
            if self.sur(tr("Revenir à cette photo ? Ce qui a été fait depuis sera perdu."), "Revenir"): w.response(0); self.allume(l, n)
        def oublie(n): self.sur(tr("Effacer cette photo ?")) and self.fond(lambda: L.oublie_photo(l, n), lambda *_: remplit())
        def remplit():
            self.vide(z); P = self.essaie(lambda: L.photos(l)) or []; P or z.add(self.lab("Aucune photo.", "petit"))
            for n, d, m in P: k = self.carte(z); v = V(2); v.add(self.lab(quand(d), brut=True)); v.add(self.lab("Prise en marche, avec les fenêtres ouvertes" if m else "Prise éteint", "petit")); k.pack_start(v, True, True, 0); k.pack_end(self.icone("edit-delete-symbolic", "Effacer", lambda n=n: oublie(n)), False, False, 0); k.pack_end(self.bouton("Revenir", lambda n=n: revient(n)), False, False, 0)
            z.show_all()
        remplit(); w.show_all(); w.run(); w.destroy(); self.montre()
    # --- en créer un
    def nouveau(self):
        z = self.corps; self.vide(z); h = Gtk.Box(spacing=8); z.add(h); self.bouton("Retour", self.debut, h); h.add(self.lab("Quel système veux-tu essayer ?", "section")); s = self.liste(z)
        k = self.carte(s); v = V(2); v.add(self.lab("Windows", "section")); v.add(self.lab("Télécharge l'image chez Microsoft, puis choisis-la ici. Il te faut une licence pour l'utiliser au-delà de l'essai.", "petit")); k.pack_start(v, True, True, 0); k.pack_end(self.bouton("J'ai l'image", lambda: self.choisit("windows")), False, False, 0); k.pack_end(self.bouton("Site de Microsoft", lambda: subprocess.Popen(["xdg-open", L.WINDOWS])), False, False, 0)
        self.barres = {}; I = {os.path.basename(i): i for i in L.images()}
        for c in L.CATALOGUE:
            k = self.carte(s); v = V(2); v.add(self.lab(c[1], "section", True)); v.add(self.lab(c[2], "petit")); b = Gtk.ProgressBar(no_show_all=True, show_text=True); v.add(b); k.pack_start(v, True, True, 0); w = self.bouton("Télécharger", lambda c=c: self.prend(c), fort=True); k.pack_end(w, False, False, 0); self.barres[c[0]] = (b, w); c[0] in self.charge and self.avance(c[0])
        k = self.carte(s); v = V(2); v.add(self.lab("J'ai une image", "section")); v.add(self.lab("Un fichier .iso téléchargé ailleurs, ou le disque d'une autre machine virtuelle (.ova, .vdi, .vmdk, .vhdx, .qcow2).", "petit")); k.pack_start(v, True, True, 0); k.pack_end(self.bouton("Choisir", self.choisit), False, False, 0)
        if I:
            s.add(self.lab("Déjà téléchargées", "section"))
            for n, i in I.items(): k = self.carte(s); k.pack_start(self.lab(f"{n}  ·  {go(os.path.getsize(i))}", brut=True), True, True, 0); k.pack_end(self.icone("edit-delete-symbolic", "Effacer", lambda i=i, n=n: (self.dit(f("Cette image sert à : {0}", ", ".join(L.servent(i)))) if L.servent(i) else self.sur(f("Effacer « {0} » ?", n)) and os.remove(i), self.nouveau())), False, False, 0); k.pack_end(self.bouton("Utiliser", lambda i=i: self.image(i)), False, False, 0)
        z.show_all()
    def prend(self, c):
        if c[0] in self.charge: self.charge[c[0]]["stop"].set(); return
        e = self.charge[c[0]] = {"a": 0, "t": 0, "stop": threading.Event(), "der": time.time()}
        def dit(a, t): e.update(a=a, t=t)
        def fini(r, x):
            self.charge.pop(c[0], None); vu = c[0] in getattr(self, "barres", {}) and self.barres[c[0]][1].get_parent() is not None
            if vu: b, w = self.barres[c[0]]; b.hide(); w.set_label(tr("Télécharger"))
            if x: return str(x) != "arret" and self.dit(souci(x))
            self.prepare(c[1], c[3], r, c[4], c[5], c[6])
        self.fond(lambda: L.telecharge(*L.derniere(c[7]), dit, e["stop"]), fini); self.avance(c[0])
    def avance(self, k):
        def tic():
            e = self.charge.get(k)
            if not e or self.barres[k][1].get_parent() is None: return False
            b, w = self.barres[k]; b.show(); w.set_label(tr("Arrêter")); b.set_fraction(min(1, e["a"] / e["t"]) if e["t"] else 0); b.set_text(tr("Je cherche la dernière version…") if not e["t"] else tr("Vérification…") if e["a"] >= e["t"] else f"{go(e['a'])} / {go(e['t'])}"); return True
        tic(); GLib.timeout_add(500, tic)
    def choisit(self, famille=""):
        r = self.fichiers("Choisis une image", [m for e in (".iso", *(L.FORMATS if not famille else ())) for m in ("*" + e, "*" + e.upper())], False); r and self.image(r[0], famille)
    def image(self, i, famille=""):
        n = os.path.basename(i); b, e = os.path.splitext(n); w = famille == "windows" or b.lower().startswith(("win", "fr-fr_windows", "en-us_windows"))
        if e.lower() == ".iso": c = next((c for c in L.CATALOGUE if b.lower().replace("-", "").startswith(c[0]) or c[0] in b.lower()), None); return self.prepare("Windows" if w else c[1] if c else b[:40], "windows", i, 4, 64, "uefi-sur") if w else self.prepare(c[1] if c else b[:40], c[3] if c else "autre", i, c[4] if c else 4, c[5] if c else 30, c[6] if c else "uefi")
        if e.lower() in L.FORMATS: return self.prepare(b[:40], "autre", "", 4, 0, "bios", i)
        self.dit(tr(SOUCIS["format"]))
    def prepare(self, nom, famille, iso, ram, disque, firmware, source=""):
        w, g = self.dialogue("Nouveau labo", "Créer"); w.set_default_size(480, 0); g.add(self.lab("Nom")); n = Gtk.Entry(text=nom, max_length=60, activates_default=True); g.add(n); m, c = L.ressources(ram); r, c = self.puissance(g, m, c); d = Gtk.SpinButton.new_with_range(4, 500, 5); d.set_value(disque or 30)
        if disque: h = Gtk.Box(spacing=8); h.add(self.lab("Disque")); h.add(d); h.add(self.lab("Go au plus. Il ne prend que la place utilisée.", "petit")); g.add(h)
        if source: u = Gtk.CheckButton(label=tr("Démarrage moderne (UEFI). À cocher si rien ne s'affiche")); g.add(u)
        o = Gtk.CheckButton(label=tr("Tout oublier à chaque extinction")); g.add(o); w.show_all(); x = w.run(); v = dict(nom=n.get_text(), famille=famille, iso=iso, ram=int(r.get_value() * 1024), coeurs=int(c.get_value()), disque=int(d.get_value()), firmware="uefi" if source and u.get_active() else firmware, oublie=o.get_active(), source=source); w.destroy()
        if x == 1: self.debut(); self.fais(tr("Je copie le disque…") if source else tr("Je prépare…"), lambda: L.cree(**v), self.allume)
    def ferme(self, *_):
        if self.charge and not self.sur(tr("Un téléchargement est en cours. Il reprendra où il en est la prochaine fois. Fermer ?"), "Fermer"): return True
        if self.fen: self.hide(); return True      # les fenêtres des labos restent ; la dernière fermée arrête tout
        return False
    def parti(self, l): self.fen.pop(l["id"], None); self.montre() if hasattr(self, "zl") and self.zl.get_parent() else None; not self.fen and not self.get_visible() and Gtk.main_quit()
class Machine(Fen):
    """la fenêtre d'un labo en marche"""
    def __init__(self, labo, l):
        super().__init__("Le labo", 1040, 760); self.disconnect_by_func(Gtk.main_quit); self.labo, self.l = labo, l; self.set_title(l["nom"]); self.plein = False; self.b.set_border_width(0); self.b.set_spacing(0); self.barre = Gtk.Box(spacing=4, border_width=6); self.b.add(self.barre); self.fini = False; b = self.barre
        import gi; gi.require_version("SpiceClientGtk", "3.0"); gi.require_version("SpiceClientGLib", "2.0"); from gi.repository import SpiceClientGLib as S, SpiceClientGtk as SG
        self.S, self.SG = S, SG; b.add(self.icone("view-fullscreen-symbolic", "Plein écran (F11)", self.pleinecran)); self.net = Gtk.ToggleButton(active=l["reseau"]); self.net.add(Gtk.Image.new_from_icon_name("network-transmit-receive-symbolic", Gtk.IconSize.BUTTON)); self.net.set_relief(Gtk.ReliefStyle.NONE); self.net.connect("toggled", self.internet); b.add(self.net); self.titre_net()
        self.cle = self.bouton("Donner des fichiers", self.donne, b); b.add(self.icone("camera-photo-symbolic", "Prendre une photo", self.photo)); b.add(self.icone("input-keyboard-symbolic", "Envoyer Ctrl + Alt + Suppr", self.trois)); self.etat = self.lab("", "petit", True); b.pack_start(self.etat, True, True, 6); b.pack_end(self.bouton("Éteindre", self.eteint), False, False, 0); b.pack_end(self.bouton("Mettre de côté", self.cote), False, False, 0)
        self.zone = Gtk.Box(); self.zone.get_style_context().add_class("machine"); self.b.pack_start(self.zone, True, True, 0); self.connect("delete-event", self.ferme); self.connect("key-press-event", lambda _, e: e.keyval == 0xffc8 and (self.pleinecran(), True)[1]); os.path.exists(L.ici(l) + "/cle.img") and self.cle.set_label(tr("Reprendre les fichiers")); self.relie(); self.show_all(); GLib.timeout_add(1500, self.suit)
    def relie(self):
        self.ses = self.S.Session(); self.ses.set_property("unix-path", L.prise(self.l, "spice")); self.ses.set_property("enable-usbredir", False); self.ses.set_property("enable-smartcard", False); self.ecran = None; self.pp = self.SG.GtkSession.get(self.ses); self.pp.set_property("auto-usbredir", False); self.pp.set_property("auto-clipboard", self.l["presse"]); self.son = self.S.Audio.get(self.ses, None)
        def canal(_, c):
            if isinstance(c, self.S.DisplayChannel) and c.get_property("channel-id") == 0 and not self.ecran: d = self.ecran = self.SG.Display.new(self.ses, 0); d.set_property("grab-keyboard", False); d.set_property("scaling", True); d.set_property("only-downscale", True); d.set_property("resize-guest", True); self.zone.pack_start(d, True, True, 0); d.show(); d.grab_focus()
        GObject.GObject.connect(self.ses, "channel-new", canal); GObject.GObject.connect(self.ses, "disconnected", lambda *_: GLib.timeout_add(800, self.suit)); self.S.Session.connect(self.ses)      # « connect » est aussi une commande de SPICE
    def suit(self):
        if self.fini: return False
        if L.en_marche(self.l): return True
        self.part(); return False
    def part(self):
        """le labo s'est éteint, ou est mis de côté"""
        if self.fini: return
        self.fini = True; self.S.Session.disconnect(self.ses); l = self.labo.frais(self.l)
        def range_(): r = L.reprend(l) if os.path.exists(L.ici(l) + "/cle.img") else (None, []); L.range_apres(l); return r
        self.fond(range_, lambda r, x: (r and r[1] and self.recu(r), self.destroy(), self.labo.parti(l)))
    def relit(self, l): self.l = l; self.set_title(l["nom"]); self.pp.set_property("auto-clipboard", l["presse"]); self.net.get_active() != l["reseau"] and self.net.set_active(l["reseau"])
    def titre_net(self): t = tr("Internet est ouvert. Cliquer pour le couper" if self.net.get_active() else "Internet est coupé. Cliquer pour l'ouvrir"); self.net.set_tooltip_text(t); self.net.get_accessible().set_name(t)
    def internet(self, *_): o = self.net.get_active(); self.titre_net(); self.l["reseau"] != o and self.labo.essaie(lambda: L.reseau(self.l, o)); self.dis(tr("Internet est ouvert." if o else "Internet est coupé."))
    def dis(self, t): self.etat.set_text(t); GLib.timeout_add_seconds(6, lambda: self.etat.get_text() == t and self.etat.set_text("") and False)
    def pleinecran(self): self.plein = not self.plein; (self.fullscreen if self.plein else self.unfullscreen)(); self.barre.set_visible(not self.plein)
    def trois(self): self.ecran and self.ecran.send_keys([0xffe3, 0xffe9, 0xffff], self.SG.DisplayKeyEvent.CLICK)
    def photo(self): self.dis(tr("Photo en cours…")); self.fond(lambda: L.photographie(self.l), lambda r, x: self.dit(souci(x)) if x else self.dis(tr("Photo prise. Elle est dans « Photos ».")))
    def donne(self):
        if os.path.exists(L.ici(self.l) + "/cle.img"):
            if not self.sur(tr("Dans ce labo, éjecte d'abord la clé ECHANGE. C'est fait ?"), "Oui"): return
            self.dis(tr("Je reprends la clé…")); return self.fond(lambda: L.reprend(self.l), lambda r, x: (self.cle.set_label(tr("Donner des fichiers")), self.dit(souci(x)) if x else self.recu(r) if r[1] else self.dis(tr("Rien de nouveau sur la clé."))))
        F = self.fichiers("Choisis les fichiers à donner")
        if F: self.dis(tr("Je prépare la clé…")); self.fond(lambda: L.branche(self.l, F), lambda r, x: self.dit(souci(x)) if x else (self.cle.set_label(tr("Reprendre les fichiers")), self.dis(tr("Une clé USB nommée ECHANGE vient d'être branchée dans ce labo."))))
    def recu(self, r):
        if self.sur(f("Rangés dans {0} : {1}", r[0].replace(L.H + "/", ""), ", ".join(r[1][:8]) + ("…" if len(r[1]) > 8 else "")), "Voir dans le dossier"): subprocess.Popen(["xdg-open", r[0]])
    def cote(self): self.dis(tr("Je mets de côté…")); self.barre.set_sensitive(False); self.fond(lambda: L.met_de_cote(self.l), lambda r, x: (self.barre.set_sensitive(True), self.dit(souci(x))) if x else self.part())
    def eteint(self):
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION, text=tr("Éteindre ce labo ?"), secondary_text=tr("« Demander » appuie sur son bouton d'arrêt : il se ferme proprement. « Débrancher » coupe tout, comme une panne de courant.")); [d.add_button(tr(t), i) for i, t in enumerate(("Annuler", "Redémarrer", "Débrancher", "Demander"))]; d.set_default_response(3); r = d.run(); d.destroy()
        if r == 1: self.labo.essaie(lambda: L.redemarre(self.l))
        if r == 2: self.fond(lambda: L.coupe(self.l), lambda *_: self.part())
        if r == 3: self.dis(tr("Demandé. S'il pose une question, réponds-lui.")); self.labo.essaie(lambda: L.bouton(self.l)); GLib.timeout_add_seconds(40, lambda: not self.fini and self.dis(tr("Il ne s'éteint pas. Ferme-le de l'intérieur, ou choisis « Débrancher ».")) and False)
    def ferme(self, *_):
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION, text=tr("Que faire de ce labo ?"), secondary_text=tr("De côté, il reprendra exactement où tu en es.")); [d.add_button(tr(t), i) for i, t in enumerate(("Annuler", "Éteindre", "Mettre de côté"))]; d.set_default_response(2); r = d.run(); d.destroy(); r == 1 and GLib.idle_add(self.eteint); r == 2 and self.cote(); return True
def principal(a): ouvrir(lambda: Labo(a), CSS)
