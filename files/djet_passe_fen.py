"""Le passe-mondes, les fenêtres : installer Android, mes applis, ses réglages."""
import glob, locale, os, re, subprocess, sys, threading, time
import djet_passe as P
from djet_langue import tr, CODE
from djet_fen import Fen, Gtk, GLib, V, ouvrir, couleurs
from gi.repository import Gdk, GdkPixbuf
SOUCIS = {"enfant": "Android passerait à côté du filtre de ce compte enfant. Un parent peut enlever le filtre dans « Comptes enfants ».", "arm": "Android demande un PC avec un processeur Intel ou AMD.", "vieux": "Le processeur de ce PC est trop ancien pour Android.", "cle": "Installe d'abord DjetOS sur ce PC : Android a besoin de place pour se ranger.", "apk": "Ce fichier n'est pas une appli Android, ou il est abîmé.", "morceaux": "Cette appli est découpée en plusieurs morceaux. Cherche-la plutôt dans F-Droid ou le Play Store.", "telephone": "Cette appli est faite seulement pour les téléphones : elle ne peut pas marcher sur un PC.", "recent": "Cette appli demande un Android plus récent.", "refus": "Android a refusé.", "muet": "Android ne répond pas.", "arret": "Android s'est arrêté tout de suite.", "absent": "Android n'est pas installé.", "reseau": "Internet ne répond pas. Vérifie la connexion, puis réessaie.", "empreinte": "Le fichier reçu n'est pas signé par F-Droid. Il a été effacé."}
CSS = b""".djet .marche { color: #4ade80; } .attente { background: #0b1030; } .attente label { color: #e6ebff; font-size: 20px; } .attente .petit { font-size: 14px; color: #aab4dc; }"""
def f(t, *x):
    t = tr(t)
    for i, v in enumerate(x): t = t.replace(f"{{{i}}}", str(v))
    return t
def souci(x): return tr(SOUCIS[str(x)]) if str(x) in SOUCIS else tr("Android n'a pas démarré.") + "\n" + str(x)[:300]
def langue():
    l = (os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or "").split(".")[0]; return l.replace("_", "-") if re.fullmatch(r"[a-z]{2,3}_[A-Z]{2}", l) else {"en": "en-US", "ar": "ar-EG"}.get(CODE, f"{CODE}-{CODE.upper()}")
def fuseau(): r = os.path.realpath("/etc/localtime"); return r.split("/zoneinfo/")[-1] if "/zoneinfo/" in r else "Europe/Paris"
def densite(): return "240" if (Gdk.Display.get_default().get_monitor(0).get_geometry().height > 1500) else "200"
def admin(*a): return subprocess.run(["pkexec", "/usr/local/bin/djet-admin", "android", *a], capture_output=True, text=True)
class Passe(Fen):
    def __init__(self, args=()):
        super().__init__("Le passe-mondes", 820, 660); self.corps = V(14); self.b.pack_start(self.corps, True, True, 0); a = next((os.path.abspath(a) for a in args if os.path.isfile(a)), None); self.enc = False; self.connect("delete-event", lambda *_: self.enc and not self.sur(tr("L'installation n'est pas finie. Fermer quand même ?"), "Fermer")); self.debut(); a and P.pret() and GLib.idle_add(self.apk, a)
    def debut(self):
        self.vide(self.corps); e = P.empeche(); z = self.corps
        if e: z.add(self.lab(SOUCIS[e], "grand"))
        elif not P.pret(): self.installe()
        else: self.mes()
        z.show_all(); return False
    # --- installer Android
    def installe(self):
        z = self.corps; z.add(self.lab("Les applis Android à côté de tes logiciels.", "grand")); z.add(self.lab("Android tourne dans sa propre fenêtre, et ses applis se rangent dans ton menu."))
        a = Gtk.RadioButton(label=tr("Sans Google (conseillé) : les applis viennent de F-Droid, un magasin d'applis libres")); b = Gtk.RadioButton.new_with_label_from_widget(a, tr("Avec le Play Store : il faut un compte Google, et déclarer ce PC à Google")); z.add(a); z.add(b)
        z.add(self.lab("Les applis de banque et certaines applis protégées refusent souvent de s'ouvrir ailleurs que sur un téléphone.", "petit"))
        P.memoire() < 3.5 and z.add(self.lab("Ce PC a peu de mémoire : Android sera lent.", "alerte")); z.add(self.lab("1 Go à télécharger, 5 Go sur le disque.", "petit"))
        k = self.bouton("Installer Android", lambda: va(), z, True); e = self.lab("", "petit"); z.add(e); barre = Gtk.ProgressBar(show_text=True, no_show_all=True); z.add(barre)
        def va():
            import shutil
            if shutil.disk_usage("/").free < 7 * P.Go: return self.dit(tr("Il n'y a pas assez de place sur le disque."))
            k.set_sensitive(False); a.set_sensitive(False); b.set_sensitive(False); self.enc = True; e.set_text(tr("Je prépare…")); self.fond(lambda: self.suit(["installe", "GAPPS" if b.get_active() else "VANILLA", langue(), fuseau(), densite(), "oui" if P.lent() else "non"], e, barre), fini)
        def fini(r, x):
            self.enc = False
            if P.pret() and r and r[0] == 0: return self.debut()
            k.set_sensitive(True); a.set_sensitive(True); b.set_sensitive(True); barre.hide(); e.set_text("" if r and r[0] in (126, 127) else tr("L'installation n'a pas pu se faire. Vérifie Internet, puis réessaie.") + ("\n" + r[1] if r else ""))
    def suit(self, cmd, e, barre):
        """lance la part administrateur et montre où elle en est"""
        p = subprocess.Popen(["pkexec", "/usr/local/bin/djet-admin", "android", *cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace"); fin = ""; T = {"logiciels": "J'installe le nécessaire…", "android": "Je télécharge Android…", "fin": "Derniers réglages…"}
        def montre(t, v=None): e.set_text(t); barre.set_visible(v is not None); v is not None and (barre.set_fraction(v), barre.set_text(f"{v:.0%}")); return False
        for l in p.stdout:
            if l.startswith("etape "): l[6:].strip() in T and GLib.idle_add(montre, tr(T[l[6:].strip()]))
            elif m := re.search(r"\[Downloading\]\s+([\d.]+) MB/([\d.]+) MB", l): GLib.idle_add(montre, tr(T["android"]), min(1, float(m[1]) / max(1, float(m[2]))))
            elif re.search(r"Validating|Extracting", l): GLib.idle_add(montre, tr("Vérification…"))
            if l.strip() and not l.startswith("["): fin = l.strip()[:300]
        return p.wait(), fin
    # --- mes applis
    def mes(self):
        z = self.corps; h = Gtk.Box(spacing=8); z.add(h); self.et = self.lab("", "petit"); h.pack_start(self.et, True, True, 0); h.pack_end(self.icone("emblem-system-symbolic", "Réglages", self.regle), False, False, 0); h.pack_end(self.icone("folder-symbolic", "Dossier partagé avec Android", self.dossier), False, False, 0); h.pack_end(self.bouton("Ajouter une appli (.apk)", self.choisit), False, False, 0); self.bo = self.bouton("Ouvrir Android", lambda: self.ouvre("tout"), fort=True); h.pack_end(self.bo, False, False, 0)
        self.zl = self.liste(z); self.vu = None; self.suivre(self.zl)
    def suivre(self, w):
        if w.get_parent() is None: return False
        n = (P.etat(), P.applis())
        if n != self.vu: self.vu = n; self.montre(*n)
        GLib.timeout_add(2000, self.suivre, w); return False
    def montre(self, e, A):
        self.et.set_text(tr("Android est allumé" if e == "pret" else "Android démarre…" if e == "demarre" else "Android est éteint")); self.vide(self.zl); mag = {"org.fdroid.fdroid", "com.android.vending"} & {a[0] for a in A}
        if not mag and not P.google(): k = self.carte(self.zl); v = V(3); v.add(self.lab("Commence par le magasin d'applis", "section")); v.add(self.lab("F-Droid propose des milliers d'applis libres, gratuites et sans pistage.", "petit")); k.pack_start(v, True, True, 0); k.pack_end(self.bouton("Installer F-Droid", self.fdroid, fort=True), False, False, 0)
        if P.google(): k = self.carte(self.zl); v = V(3); v.add(self.lab("Le Play Store refuse de s'ouvrir ?", "section")); v.add(self.lab("Google veut connaître chaque appareil. Ouvre Android une fois, attends deux minutes, puis déclare ce PC.", "petit")); k.pack_start(v, True, True, 0); k.pack_end(self.bouton("Déclarer ce PC", self.declare), False, False, 0)
        for fournie, titre in ((False, "Mes applis"), (True, "Fournies avec Android")):
            L = [a for a in A if a[3] == fournie and a[0] != "com.android.inputmethod.latin"]
            if L: self.zl.add(self.lab(titre, "section"))
            for p, n, i, _ in L:
                k = self.carte(self.zl)
                try: im = Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(i, 36, 36))
                except GLib.Error: im = Gtk.Image.new_from_icon_name("application-x-executable", Gtk.IconSize.DND)
                k.add(im); k.pack_start(self.lab(n, brut=True), True, True, 0)
                fournie or k.pack_end(self.icone("edit-delete-symbolic", "Enlever", lambda p=p, n=n: self.enleve(p, n)), False, False, 0); k.pack_end(self.bouton("Ouvrir", lambda p=p: self.ouvre(p)), False, False, 0)
        if not A: self.zl.add(self.lab("Ouvre Android une première fois : ses applis apparaîtront ici et dans ton menu.", "petit"))
        self.zl.show_all()
    def attente(self, t): d = Gtk.Dialog(title=tr("Le passe-mondes"), transient_for=self, modal=True, deletable=False); d.get_style_context().add_class("djet"); g = d.get_content_area(); g.set_border_width(24); g.set_spacing(12); d.l = self.lab(t, brut=True); g.add(d.l); s = Gtk.Spinner(); s.start(); g.add(s); d.show_all(); return d
    def fais(self, texte, travail, apres=None):
        d = self.attente(texte)
        def fini(r, x): d.destroy(); self.dit(souci(x)) if x else apres and apres(r)
        self.fond(travail, fini)
    def ouvre(self, q): self.fond(lambda: P.ouvre(q), lambda r, x: x and self.dit(souci(x)))
    def avec(self, travail):
        """allume Android si besoin, puis travaille"""
        def t(): P.allume(); P.attend(); return travail()
        return t
    def choisit(self): r = self.fichiers("Choisis une appli Android", ("*.apk", "*.APK", "*.xapk", "*.apkm"), False); r and self.apk(r[0])
    def apk(self, a):
        try: p, ici, recent = P.lire_apk(a)
        except P.Souci as x: self.dit(souci(x)); return False
        if not ici or recent: self.dit(tr(SOUCIS["recent" if ici else "telephone"])); return False
        if self.sur(f("Installer « {0} » ({1}) dans Android ? N'installe que des applis venues d'un endroit sûr.", os.path.basename(a), p), "Installer"): self.fais(tr("J'installe l'appli. La première fois, Android met une à deux minutes à démarrer."), self.avec(lambda: P.installe(a)), lambda _: self.dit(tr("C'est installé. L'appli est dans ton menu.")))
        return False
    def fdroid(self): self.fais(tr("J'installe l'appli. La première fois, Android met une à deux minutes à démarrer."), self.avec(P.fdroid), lambda p: self.ouvre(p))
    def enleve(self, p, n): self.fais(f("Pour enlever « {0} », confirme dans la fenêtre d'Android.", n), self.avec(lambda: P.enleve(p)))
    def dossier(self):
        def fini(r=None, x=None): subprocess.Popen(["xdg-open", P.PARTAGE]) if os.path.isdir(P.PARTAGE) else self.dit(tr("Le dossier partagé n'a pas pu être préparé."))
        fini() if os.path.isdir(P.PARTAGE) else self.fond(lambda: admin("dossier"), fini)
    def declare(self):
        def fini(r, _):
            n = (r.stdout.strip().split("\n") or [""])[-1] if r else ""
            if not n: return self.dit(tr("Google n'a pas encore donné de numéro. Laisse Android allumé deux minutes, puis réessaie."))
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(n, -1); subprocess.Popen(["xdg-open", "https://www.google.com/android/uncertified/"]); self.dit(f("Le numéro {0} est copié : colle-le dans la page de Google qui s'ouvre, valide, puis éteins et rallume Android.", n))
        if P.etat() != "pret": return self.dit(tr("Ouvre d'abord Android."))
        self.fond(lambda: admin("google"), fini)
    # --- réglages
    def regle(self):
        w, g = self.dialogue("Réglages"); r = P.reglages(); g.add(self.lab("Taille de la fenêtre d'Android")); B = {}; a = None
        for k, t in (("telephone", "Téléphone"), ("tablette", "Tablette"), ("grand", "Tout l'écran")): a = Gtk.RadioButton.new_with_label_from_widget(a, tr(t)); B[k] = a; a.set_active(r.get("taille", "telephone") == k); g.add(a)
        s = Gtk.CheckButton(label=tr("Affichage de secours, plus lent : à cocher si la fenêtre reste noire"), active=P.secours()); g.add(s); g.add(self.lab("Ces réglages comptent au prochain démarrage d'Android.", "petit"))
        h = Gtk.Box(spacing=8); g.add(h); suite = []
        for t, n in (("Éteindre Android", "fin"), ("Mettre Android à jour", "maj"), ("Enlever Android", "enleve")): self.bouton(t, lambda n=n: (suite.append(n), w.response(2)), h)
        w.show_all(); o = w.run(); v, se = next(k for k, x in B.items() if x.get_active()), s.get_active(); w.destroy()
        if o == 1:
            P.garde({**r, "taille": v})
            if se != P.secours(): self.fais(tr("Je change l'affichage…"), lambda: (P.eteins(), admin("secours", "oui" if se else "non")))
        if o == 2 and suite[0] == "fin": self.fais(tr("J'éteins Android…"), P.eteins)
        if o == 2 and suite[0] == "maj": self.maj()
        if o == 2 and suite[0] == "enleve" and self.sur(tr("Enlever Android, ses applis et leurs données ? Le dossier partagé sera effacé aussi."), "Enlever"): self.fais(tr("J'enlève Android…"), lambda: (P.eteins(), admin("enleve")), lambda _: self.debut())
    def maj(self):
        d = self.attente(tr("Je cherche une mise à jour d'Android…")); b = Gtk.ProgressBar(show_text=True, no_show_all=True); d.get_content_area().add(b)
        def fini(r, x): d.destroy(); self.dit(tr("Android est à jour.") if r and r[0] == 0 else tr("La mise à jour n'a pas pu se faire. Vérifie Internet, puis réessaie."))
        self.fond(lambda: (P.eteins(), self.suit(["maj"], d.l, b))[1], fini)
def principal(a): ouvrir(lambda: Passe(a), CSS)
def lance(q, brut=None):
    """depuis le menu : ouvre une appli, ou dit pourquoi elle ne s'ouvre pas"""
    try:
        if P.empeche() or not P.pret(): return principal([])
        P.ouvre(q)
        if brut: P.attend(); P.w(*brut[0:])
    except P.Souci as x: couleurs(CSS); d = Gtk.MessageDialog(message_type=Gtk.MessageType.INFO, text=souci(x), title=tr("Le passe-mondes")); d.add_button(tr("Fermer"), 0); d.run()
def patiente():
    """le mot d'attente, dans la fenêtre d'Android, le temps qu'il démarre"""
    couleurs(CSS); w = Gtk.Window(); w.get_style_context().add_class("attente"); w.fullscreen(); b = V(18); b.set_valign(Gtk.Align.CENTER); b.set_border_width(24); s = Gtk.Spinner(); s.set_size_request(48, 48); s.start(); b.add(s); b.add(Gtk.Label(label=tr("Android démarre…"))); l = Gtk.Label(label=tr("La première fois, compte une à deux minutes."), wrap=True, justify=Gtk.Justification.CENTER); l.get_style_context().add_class("petit"); b.add(l); w.add(b); w.show_all(); w.connect("destroy", Gtk.main_quit); Gtk.main()
if __name__ == "__main__" and sys.argv[1:] == ["--patiente"]: patiente()
