"""La ruche, les fenêtres : le poste principal, un PC membre, et ce qui s'affiche chez les membres."""
import json, os, re, socket, subprocess, sys, time
import datetime as D
import djet_ruche as R, djet_vol
from djet_langue import tr, date_dite
from djet_fen import Fen, Gtk, Gdk, GLib, V, ouvrir, couleurs
from gi.repository import Pango
ADMIN = ["pkexec", "/usr/local/bin/djet-admin", "ruche"]
DROITS = (("parler", "Afficher un message, ouvrir un site, envoyer un fichier"), ("attention", "Mettre l'écran en pause ou le verrouiller"), ("courant", "Allumer, éteindre et redémarrer"), ("logiciels", "Installer, enlever et mettre à jour les logiciels"), ("compte", "Ajouter un compte partagé, remis à neuf à chaque fermeture"))
QUOI = {"message": "Message", "site": "Ouvrir un site", "fichier": "Envoyer un fichier", "attention": "Écrans en pause", "libere": "Rendre les écrans", "verrouille": "Verrouiller", "allume": "Allumer", "eteint": "Éteindre", "redemarre": "Redémarrer", "maj": "Mettre à jour", "installe": "Installer", "enleve": "Enlever", "compte": "Compte partagé", "sanscompte": "Enlever le compte partagé"}
ETATS = (("fait", "fait"), ("lu", "lu"), ("encours", "en cours"), ("patiente", "bientôt"), ("envoye", "envoyé"), ("attente", "au prochain allumage"), ("absent", "personne ou PC éteint"), ("annule", "refusé par la personne"), ("refuse", "non autorisé sur ce PC"), ("rate", "raté"))
REFUS = {"injoignable": "Je ne trouve pas ce poste. Est-il allumé, et sur le même réseau ?", "ferme": "L'accueil est fermé. Clique sur « Ajouter des PC » sur le poste principal.", "code": "Ce code n'est pas le bon. Regarde celui affiché maintenant sur le poste principal.", "coupe": "La liaison a été coupée. Réessaie."}
SOUCIS = {"gros": "Ce fichier est trop gros (500 Mo au plus).", "place": "Il n'y a pas assez de place sur le disque.", "reseau": "Le poste principal ne répond pas. Réessaie plus tard."}
def f(t, *x):
    t = tr(t)
    for i, v in enumerate(x): t = t.replace(f"{{{i}}}", str(v))
    return t
def quand(n):
    d = D.datetime.fromtimestamp(n); j = (D.date.today() - d.date()).days; return (tr("Aujourd’hui") if j == 0 else tr("hier") if j == 1 else date_dite(d.date())) + f" {d:%H:%M}"
def noms_boutique():
    try: return {a[3]: a[0] for _, l in json.load(open("/usr/share/djetos/boutique.json")) for a in l}
    except (OSError, ValueError): return {}
CSS = b""".djet .pc { padding: 10px 14px; border-radius: 12px; background: rgba(255,255,255,.07); border: 2px solid transparent; } .djet .pc:hover { background: rgba(255,255,255,.12); } .djet .pc:checked { border-color: #22d3ee; background: rgba(34,211,238,.16); } .djet .absent { opacity: .55; } .djet .code { font-size: 44px; font-weight: bold; letter-spacing: 6px; color: #fbbf24; } .djet .geant { font-size: 46px; font-weight: bold; }"""
class Ruche(Fen):
    def __init__(self, gardien):
        super().__init__("La ruche", 960, 680); self.gardien = gardien; self.choix = set(); self.vu = None; self.N = noms_boutique(); self.corps = V(14); self.b.pack_start(self.corps, True, True, 0); self.tic = 0; self.aiguille()
    def aiguille(self):
        self.vide(self.corps); self.p = None; self.vu = None; self.tic += 1; n = self.tic; m = R.demande("membre", q="vue")
        if m.get("ruche"): self.zm = V(0); self.corps.pack_start(self.zm, True, True, 0); self.membre(m); self.suis(n, json.dumps(m))
        elif os.path.exists(R.DOS + "/ruche.json"):
            self.gardien() or subprocess.Popen(["djet-ruche", "--reine"], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); self.reine(); self.regarde(n)
        else: self.debut()
        self.corps.show_all()
    def onglet(self, cle, titre):
        b, self.b = self.b, self.corps
        try: return super().onglet(cle, titre)
        finally: self.b = b
    # --- première fois
    def debut(self):
        z = self.corps; z.add(self.lab("Les PC d'une école, d'une association ou d'une famille, gérés depuis un seul.", "grand"))
        for t, x, b, g in (("Ce PC gère les autres", "Tu prépares un code, puis tu le tapes sur chaque PC. Ensuite tu installes, mets à jour, éteins et envoies des fichiers à tous d'un clic.", "Créer une ruche", self.cree), ("Ce PC est géré par un autre", "Tape le code affiché sur le poste principal, et choisis ce qu'il pourra faire ici.", "Rejoindre une ruche", self.rejoint)):
            k = self.carte(z); v = V(4); v.add(self.lab(t, "section")); v.add(self.lab(x, "petit")); k.pack_start(v, True, True, 0); k.pack_end(self.bouton(b, g, fort=True), False, False, 0)
        z.add(self.lab("Personne ne peut regarder l'écran d'un autre PC avec La ruche : elle montre si le PC est allumé et qui l'utilise, jamais ce qu'il fait.", "petit"))
    def cree(self):
        w, g = self.dialogue("Créer une ruche", "Créer"); g.add(self.lab("Quel nom verront les autres PC ?")); e = Gtk.Entry(text=socket.gethostname(), max_length=40, activates_default=True); e.set_text(""); e.set_placeholder_text(tr("Par exemple : École Jules-Ferry")); g.add(e); w.show_all(); o = w.run(); n = R.texte(e.get_text(), 40); w.destroy()
        if o != 1 or not n: return
        def va(): r = subprocess.run(ADMIN + ["reseau", "oui"], capture_output=True, text=True); return r.returncode
        def fini(c, x):
            if c or x: return self.dit(tr("Il faut l'accord d'un administrateur de ce PC."))
            R.identite(R.DOS); R.ecrire(R.DOS + "/ruche.json", {"nom": n, "prochains": []}); self.aiguille(); GLib.timeout_add(1500, lambda: (self.accueille(), False)[1])
        self.fond(va, fini)
    # --- le poste principal
    def reine(self):
        b = self.onglet("pc", "PC"); h = Gtk.Box(spacing=8); b.add(h); self.titre = self.lab("", "section", True); h.pack_start(self.titre, True, True, 0); self.gr = Gtk.ComboBoxText(no_show_all=True); self.gr.connect("changed", lambda *_: self.filtre()); h.add(self.gr); self.tout = self.bouton("Tout choisir", self.choisit_tout, h); self.bouton("Ajouter des PC", self.accueille, h, True)
        s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); self.fl = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, min_children_per_line=2, max_children_per_line=4, row_spacing=8, column_spacing=8, valign=Gtk.Align.START); s.add(self.fl); b.pack_start(s, True, True, 0); self.cartes = {}
        self.fl.set_filter_func(lambda c: self.gr.get_active_id() in (None, "*") or c.groupe == self.gr.get_active_id())
        self.barre = V(8); b.add(self.barre); self.combien = self.lab("", "petit", True); self.barre.add(self.combien); g = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=12, min_children_per_line=4, row_spacing=6, column_spacing=6); self.barre.add(g); self.actions = []
        for t, x in (("Message", self.message), ("Ouvrir un site", self.site), ("Envoyer un fichier", self.fichier), ("Écrans en pause", self.pause), ("Rendre les écrans", lambda: self.ordre("libere")), ("Verrouiller", lambda: self.ordre("verrouille")), ("Allumer", lambda: self.ordre("allume")), ("Éteindre", lambda: self.eteint("eteint")), ("Redémarrer", lambda: self.eteint("redemarre")), ("Logiciels", self.logiciels), ("Mettre à jour", lambda: self.ordre("maj")), ("Compte partagé", self.compte)): w = self.bouton(t, x); g.add(w); self.actions.append(w)
        b = self.onglet("suivi", "Suivi"); self.ls = self.liste(b); b = self.onglet("rendus", "Fichiers rendus"); b.add(self.lab("Les fichiers rendus depuis les autres PC, avec le bouton « Rendre un fichier ». Ils sont rangés par PC dans Documents / Ruche.", "petit")); self.lr = self.liste(b); b = self.onglet("reglages", "Réglages"); self.lg = self.liste(b); self.etat = {"membres": {}, "ordres": []}; self.montre_choix()
    def regarde(self, n):
        """demande l'état au gardien toutes les deux secondes, et ne redessine que ce qui a changé"""
        def recu(r, x):
            if n != self.tic: return
            if r and r.get("membres") is not None and json.dumps(r) != self.vu: self.vu = json.dumps(r); self.etat = r; self.montre()
            GLib.timeout_add(2000 if r else 700, lambda: (n == self.tic and self.regarde(n), False)[1])
        self.fond(lambda: R.demande("reine", q="vue"), recu)
    def filtre(self): self.fl.invalidate_filter(); self.choix &= {i for i in self.cartes if self.visible(i)}; [b.set_active(i in self.choix) for i, b in self.cartes.items()]; self.montre_choix()
    def visible(self, i): return self.gr.get_active_id() in (None, "*") or self.etat["membres"].get(i, {}).get("groupe") == self.gr.get_active_id()
    def choisit_tout(self): L = {i for i in self.cartes if self.visible(i)}; self.choix = set() if self.choix >= L else L; [b.set_active(i in self.choix) for i, b in self.cartes.items()]
    def montre_choix(self):
        n = len(self.choix); self.combien.set_text(tr("Choisis un ou plusieurs PC pour agir dessus.") if not n else tr("1 PC choisi") if n == 1 else f("{0} PC choisis", n)); [w.set_sensitive(n > 0) for w in self.actions]; self.tout.set_label(tr("Ne rien choisir" if n and self.choix >= {i for i in self.cartes if self.visible(i)} else "Tout choisir"))
    def montre(self):
        M = self.etat["membres"]; self.titre.set_text(self.etat["nom"] + "  ·  " + f("allumés : {0} sur {1}", sum(m["la"] for m in M.values()), len(M))); G = sorted({m["groupe"] for m in M.values() if m["groupe"]}); a = self.gr.get_active_id()
        if [r[1] for r in self.gr.get_model()][1:] != G: self.gr.remove_all(); [self.gr.append(k, t) for k, t in [("*", tr("Tous les groupes"))] + [(x, x) for x in G]]; self.gr.set_active_id(a if a in G else "*")
        self.gr.set_visible(bool(G)); self.vide(self.fl); self.cartes = {}; self.choix &= set(M)
        for i, m in sorted(M.items(), key=lambda x: (x[1]["groupe"], [int(y) if y.isdigit() else y.lower() for y in re.split(r"(\d+)", x[1]["nom"])])):
            c = Gtk.FlowBoxChild(); c.groupe = m["groupe"]; b = Gtk.ToggleButton(active=i in self.choix); b.get_style_context().add_class("pc"); v = V(2); b.add(v); c.add(b); h = Gtk.Box(spacing=6); t = self.lab(m["nom"], "section", True); t.set_line_wrap(False); t.set_ellipsize(Pango.EllipsizeMode.END); t.set_max_width_chars(16); h.pack_start(t, True, True, 0); h.pack_end(self.icone("document-edit-symbolic", "Modifier", lambda i=i: self.modifie(i)), False, False, 0); v.add(h); e = m["etat"]
            m["groupe"] and v.add(self.lab(m["groupe"], "petit", True)); v.add(self.lab(("● " + (tr("Allumé, compte partagé ouvert") if e.get("personne") == R.PARTAGE else f("Allumé, utilisé par {0}", e["personne"]) if e.get("personne") else tr("Allumé, personne dessus"))) if m["la"] else tr("Éteint") + (", " + f("vu {0}", quand(m["vu"])) if m["vu"] else ""), "bien" if m["la"] else "petit", True)); [v.add(self.lab(x, "alerte", True)) for x in self.alertes(m)]; m["la"] or b.get_style_context().add_class("absent"); b.connect("toggled", lambda b, i=i: ((self.choix.add if b.get_active() else self.choix.discard)(i), self.montre_choix())); b.get_accessible().set_name(m["nom"]); self.fl.add(c); self.cartes[i] = b
        if not M: c = Gtk.FlowBoxChild(); c.groupe = ""; c.add(self.lab("Aucun PC pour l'instant. Clique sur « Ajouter des PC ».", "petit")); self.fl.add(c)
        self.fl.show_all(); self.montre_choix(); self.suivi(); self.reglages()
    def alertes(self, m):
        e = m["etat"]; r = []
        if m["la"] and e.get("occupe"): r.append(tr("Mise à jour en cours") if e["occupe"] == "maj" else f("Installation : {0}", self.N.get(e["occupe"], "…")) if ":" in e["occupe"] else tr("Travail en cours"))
        if e.get("disque") and e.get("libre", 99) < max(5, e["disque"] * .06): r.append(f("Disque presque plein : {0} Go libres", e["libre"]))
        if e.get("redemarrer"): r.append(tr("À redémarrer pour finir"))
        elif e.get("maj", 0) > 0: r.append(f("{0} mises à jour à faire", e["maj"]) if e["maj"] > 1 else tr("1 mise à jour à faire"))
        if m["la"] and e.get("batterie", 100) <= 15 and not e.get("branche"): r.append(f("Batterie : {0} %", e["batterie"]))
        return r
    def modifie(self, i):
        m = self.etat["membres"][i]; w, g = self.dialogue("Modifier"); g.add(self.lab("Nom")); n = Gtk.Entry(text=m["nom"], max_length=40, activates_default=True); g.add(n); g.add(self.lab("Groupe, par exemple une salle")); q = Gtk.ComboBoxText.new_with_entry(); [q.append_text(x) for x in sorted({m["groupe"] for m in self.etat["membres"].values() if m["groupe"]})]; q.get_child().set_text(m["groupe"]); g.add(q); e = m["etat"]
        g.add(self.lab(f("DjetOS {0}, disque de {1} Go dont {2} libres", e.get("systeme", "?"), e.get("disque", "?"), e.get("libre", "?")), "petit", True)); D_ = [tr(t) for k, t in DROITS if k not in m["droits"]]; D_ and g.add(self.lab(tr("Non autorisé sur ce PC :") + " " + ", ".join(D_), "petit", True)); w.add_button(tr("Retirer de la ruche"), 2); w.show_all(); o = w.run(); a, b = n.get_text(), q.get_child().get_text(); w.destroy()
        if o == 1: self.envoie(q="renomme", id=i, nom=a, groupe=b)
        if o == 2 and self.sur(f("Retirer « {0} » de la ruche ?", m["nom"]), "Retirer"): self.envoie(q="oublie", id=i)
    def envoie(self, apres=None, **k): self.fond(lambda: R.demande("reine", **k), lambda r, x: self.dit(tr("Ça n'a pas marché. Réessaie.")) if x or not isinstance(r, dict) or "souci" in r else apres and apres(r))
    def ordre(self, quoi, **p): self.envoie(q="ordre", ids=sorted(self.choix), o={"quoi": quoi, **p}, apres=lambda r: self.annonce(quoi))
    def annonce(self, quoi): self.combien.set_text(tr("C'est parti. Le détail est dans « Suivi »."))
    def saisie(self, titre, aide, ok="Envoyer", debut=""):
        w, g = self.dialogue(titre, ok); g.add(self.lab(aide)); e = Gtk.Entry(text=debut, max_length=600, activates_default=True, width_chars=50); g.add(e); w.show_all(); o = w.run(); t = e.get_text().strip(); w.destroy(); return t if o == 1 else None
    def message(self): t = self.saisie("Message", "Il s'affichera sur les PC choisis, avec le nom de la ruche."); t and self.ordre("message", texte=t)
    def site(self):
        t = self.saisie("Ouvrir un site", "L'adresse à ouvrir sur les PC choisis.", "Ouvrir", "https://")
        if not t: return
        t = t if re.match(r"https?://", t) else "https://" + t; self.ordre("site", adresse=t) if re.fullmatch(r"https?://[^\s\"'<>\\]+\.[^\s\"'<>\\]+", t) else self.dit(tr("Cette adresse n'est pas valable."))
    def fichier(self):
        for x in self.fichiers("Choisis les fichiers à envoyer"): self.ordre("fichier", source=x) if os.path.isfile(x) and os.path.getsize(x) <= R.FICHIER_MAX else self.dit(tr(SOUCIS["gros"]))
    def pause(self): t = self.saisie("Écrans en pause", "Les écrans choisis affichent ce texte jusqu'à ce que tu les rendes, 30 minutes au plus.", "Mettre en pause", tr("Regardez par ici, s'il vous plaît")); t is not None and self.ordre("attention", texte=t)
    def eteint(self, q): self.sur(f("Éteindre les PC choisis ({0}) ?" if q == "eteint" else "Redémarrer les PC choisis ({0}) ?", len(self.choix)) + "\n" + tr("Si quelqu'un est devant, il a une minute pour enregistrer ou refuser."), "Éteindre" if q == "eteint" else "Redémarrer") and self.ordre(q)
    def logiciels(self):
        w = Gtk.Dialog(title=tr("Logiciels"), transient_for=self, modal=True); w.get_style_context().add_class("djet"); w.set_default_size(620, 560); w.add_button(tr("Fermer"), 0); g = w.get_content_area(); g.set_border_width(16); g.set_spacing(8); C = [self.etat["membres"][i] for i in self.choix]; g.add(self.lab(f("Sur les PC choisis ({0})", len(C)), "section", True)); r = Gtk.SearchEntry(); g.add(r); p = Gtk.CheckButton(label=tr("Aussi sur les PC qui rejoindront la ruche plus tard")); L = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); s.add(L); g.pack_start(s, True, True, 0); g.add(p)
        def va(c, q, b): self.ordre(q, cible=c); p.get_active() and q == "installe" and self.envoie(q="prochains", oui=True, v={"quoi": q, "cible": c}); b.set_sensitive(False); b.set_label(tr("Demandé"))
        for rayon, l in json.load(open("/usr/share/djetos/boutique.json")):
            for n, desc, _, c in l:
                if not c.startswith(("apt:", "flatpak:")): continue
                k = sum(c in m["etat"].get("logiciels", []) for m in C); x = Gtk.ListBoxRow(activatable=False); h = Gtk.Box(spacing=10, border_width=4); x.add(h); x.mots = f"{n} {tr(desc)} {tr(rayon)}".lower(); v = V(0); v.add(self.lab(n, brut=True)); v.add(self.lab(tr(desc) + ("  ·  " + f("installé sur {0} sur {1}", k, len(C)) if k else ""), "petit", True)); h.pack_start(v, True, True, 0); L.add(x)
                if k: b = Gtk.Button(label=tr("Enlever"), valign=Gtk.Align.CENTER); b.connect("clicked", lambda b, c=c: va(c, "enleve", b)); h.pack_end(b, False, False, 0)
                if k < len(C): b = Gtk.Button(label=tr("Installer"), valign=Gtk.Align.CENTER); b.connect("clicked", lambda b, c=c: va(c, "installe", b)); h.pack_end(b, False, False, 0)
        L.set_filter_func(lambda x: r.get_text().lower().strip() in x.mots); r.connect("search-changed", lambda _: L.invalidate_filter()); w.show_all(); w.run(); w.destroy()
    def compte(self):
        w, g = self.dialogue("Compte partagé", "Ajouter"); g.add(self.lab("Un compte sans mot de passe, pour les élèves ou les visiteurs. À chaque fermeture, tout ce qui y a été fait est effacé et le compte repart à neuf.")); e = Gtk.Entry(text=tr("Élève"), max_length=40, activates_default=True); g.add(e); c = Gtk.CheckButton(label=tr("Filtrer les sites pour adultes"), active=True); g.add(c); p = Gtk.CheckButton(label=tr("Aussi sur les PC qui rejoindront la ruche plus tard")); g.add(p); w.add_button(tr("Enlever ce compte"), 2); w.show_all(); o = w.run(); n, x, z = e.get_text().strip() or tr("Élève"), c.get_active(), p.get_active(); w.destroy()
        if o == 1: self.ordre("compte", nom=n, filtre=x); z and self.envoie(q="prochains", oui=True, v={"quoi": "compte", "nom": n, "filtre": x})
        if o == 2 and self.sur(tr("Enlever le compte partagé des PC choisis ?"), "Enlever"): self.ordre("sanscompte")
    def accueille(self):
        """montre le code, et les PC qui arrivent"""
        w = Gtk.Dialog(title=tr("Ajouter des PC"), transient_for=self, modal=True); w.set_default_size(620, 320); w.get_style_context().add_class("djet"); w.add_button(tr("Terminé"), 0); g = w.get_content_area(); g.set_border_width(20); g.set_spacing(10); g.add(self.lab("Sur chaque PC à ajouter, ouvre La ruche, choisis « Rejoindre une ruche », puis tape ce code :")); c = self.lab("…", "code", True, .5); c.set_selectable(True); g.add(c); a = self.lab("", "petit", True, .5); g.add(a); n = self.lab("", "bien", True, .5); g.add(n); g.add(self.lab("Le même code sert pour tous. Il cesse de marcher quand tu fermes cette fenêtre, ou au bout de 30 minutes.", "petit")); vie = [True]
        def recu(r, _):
            if not vie[0]: return
            if r and r.get("code"): c.set_text(f"{r['code'][:4]} {r['code'][4:]}")
            if r and "adresses" in r: a.set_text(r["adresses"] and tr("Adresse de ce poste, si on te la demande :") + " " + ", ".join(r["adresses"]) or ""); n.set_text(r["nouveaux"] and "✓ " + ", ".join(r["nouveaux"]) or "")
            GLib.timeout_add(1500, lambda: (vie[0] and self.fond(lambda: R.demande("reine", q="vue"), recu), False)[1])
        self.fond(lambda: R.demande("reine", q="code"), recu); w.show_all(); w.run(); vie[0] = False; w.destroy(); self.fond(lambda: R.demande("reine", q="ferme"), lambda *_: None)
    def titre_ordre(self, o): x = o.get("texte") or o.get("adresse") or o.get("nom") or self.N.get(o.get("cible"), o.get("cible")) or ""; return tr(QUOI.get(o["quoi"], "?")) + (f" : {x}" if x and x is not True else "")
    def suivi(self):
        self.vide(self.ls); M = self.etat["membres"]
        if not self.etat["ordres"]: self.ls.add(self.lab("Rien pour l'instant.", "petit"))
        for o in [o for o in self.etat["ordres"][::-1] if o["cibles"]][:60]:
            k = self.carte(self.ls); v = V(2); k.pack_start(v, True, True, 0); v.add(self.lab(self.titre_ordre(o), brut=True)); T = o["cibles"]; r = []
            for e, t in ETATS:
                L = [M[i]["nom"] + (f" ({x['detail']})" if e == "rate" and x["detail"] else "") for i, x in T.items() if x["etat"] == e and i in M]
                if L: r.append((e, f"{tr('affiché' if e == 'fait' and o['quoi'] == 'message' else t)} : {len(L)}" + (f" ({', '.join(L)})" if len(L) <= 6 else "")))
            v.add(self.lab(quand(o["quand"]), "petit", True)); [v.add(self.lab(t, "bien" if e in ("fait", "lu") else "alerte" if e in ("rate", "refuse", "annule") else "petit", True)) for e, t in r]
        self.ls.show_all(); self.vide(self.lr); L = self.etat.get("rendus", [])[::-1]; L or self.lr.add(self.lab("Rien pour l'instant.", "petit"))
        for x in L: k = self.carte(self.lr); v = V(2); v.add(self.lab(os.path.basename(x["fichier"]), brut=True)); v.add(self.lab(f"{x['pc']}, {x['qui']}  ·  {quand(x['quand'])}", "petit", True)); k.pack_start(v, True, True, 0); k.pack_end(self.bouton("Voir dans le dossier", lambda d=os.path.dirname(x["fichier"]): subprocess.Popen(["xdg-open", d])), False, False, 0)
        self.lr.show_all()
    def reglages(self):
        z = self.lg; self.vide(z); z.add(self.lab("Fait sur chaque nouveau PC", "section")); P = self.etat.get("prochains", []); P or z.add(self.lab("Rien de prévu. Dans « Logiciels », coche « Aussi sur les PC qui rejoindront la ruche plus tard ».", "petit"))
        for p in P: k = self.carte(z); k.pack_start(self.lab(self.titre_ordre(p), brut=True), True, True, 0); k.pack_end(self.icone("edit-delete-symbolic", "Enlever", lambda p=p: self.envoie(q="prochains", oui=False, v=p)), False, False, 0)
        z.add(self.lab("À savoir", "section")); [z.add(self.lab(t, "petit")) for t in ("Les PC répondent tant que ta session est ouverte ici. Ce qui n'est pas passé attend, puis part tout seul.", "Pour qu'un PC s'allume à distance, il faut un câble réseau et l'option « Wake on LAN » dans les réglages de sa carte mère.", "Personne ne peut regarder l'écran d'un autre PC avec La ruche : elle montre si le PC est allumé et qui l'utilise, jamais ce qu'il fait.")]; z.add(self.bouton("Dissoudre la ruche", self.dissout)); z.show_all()
    def dissout(self):
        if not self.sur(tr("Dissoudre la ruche ? Les autres PC ne seront plus gérés d'ici. Rien n'est effacé chez eux."), "Dissoudre"): return
        import shutil, signal; p = self.gardien(); p and os.kill(p, signal.SIGTERM); time.sleep(.5); shutil.rmtree(R.DOS, True); subprocess.Popen(ADMIN + ["reseau", "non"]); self.aiguille()
    # --- un PC membre
    def suis(self, n, avant):
        """la page d'un membre se met à jour toute seule"""
        def recu(r, x):
            if n != self.tic: return
            if not r: return self.aiguille() if not os.path.isdir(R.MEM) else self.suis(n, avant)
            v = json.dumps(r)
            if v != avant: h = self.defile.get_vadjustment().get_value(); self.vide(self.zm); self.membre(r); self.zm.show_all(); GLib.idle_add(lambda: self.defile.get_vadjustment().set_value(h) and False)
            self.suis(n, v)
        GLib.timeout_add(3000, lambda: (n == self.tic and self.fond(lambda: R.demande("membre", q="vue"), recu), False)[1])
    def membre(self, m):
        z = self.liste(self.zm, 10); self.defile = self.zm.get_children()[0]; z.add(self.lab(f("Ce PC fait partie de « {0} »", m["ruche"]), "grand", True)); z.add(self.lab(f("Il s'y appelle {0}.", m["nom"]) + " " + tr("Le poste principal répond." if m["la"] else "Le poste principal est éteint ou absent."), "bien" if m["la"] else "petit", True)); h = Gtk.Box(spacing=8); z.add(h); self.bouton("Rendre un fichier", self.rend, h, True); self.bouton("Quitter la ruche", self.quitte, h)
        z.add(self.lab("Ce que le poste principal peut faire ici", "section")); [z.add(self.lab(("✓ " if k in m["droits"] else "✗ ") + tr(t), None if k in m["droits"] else "petit", True)) for k, t in DROITS]; z.add(self.lab("Ce qu'il voit", "section")); z.add(self.lab("Si ce PC est allumé, le nom du compte ouvert, la place sur le disque, les mises à jour, la batterie et les logiciels de la boutique installés. Il ne voit ni l'écran, ni les fichiers, ni les sites visités.", "petit")); z.add(self.lab("Ce qu'il a demandé", "section")); E = dict(ETATS)
        for t in m["faits"]:
            if t.get("quoi") in QUOI: k = self.carte(z); v = V(2); v.add(self.lab(tr(QUOI[t["quoi"]]) + (f" : {self.N.get(t['dit'], t['dit'])}" if t.get("dit") else ""), brut=True)); v.add(self.lab(quand(t["quand"]) + "  ·  " + tr(E.get(t["etat"], "en cours")), "petit", True)); k.pack_start(v, True, True, 0)
        m["faits"] or z.add(self.lab("Rien pour l'instant.", "petit"))
    def rend(self):
        L = self.fichiers("Choisis le fichier à rendre", plusieurs=False)
        if not L or not os.path.isfile(L[0]): return
        t = os.path.getsize(L[0])
        if t > R.FICHIER_MAX: return self.dit(tr(SOUCIS["gros"]))
        def va():
            with open(L[0], "rb") as x: return R.demande("membre", x, q="rendre", nom=os.path.basename(L[0]), taille=t)
        self.fond(va, lambda r, x: self.dit(f("« {0} » est bien arrivé.", os.path.basename(L[0])) if r and r.get("bien") else tr(SOUCIS.get((r or {}).get("souci"), SOUCIS["reseau"]))))
    def quitte(self):
        if self.sur(tr("Quitter la ruche ? Ce PC ne sera plus géré à distance. Le compte partagé, s'il y en a un, sera enlevé."), "Quitter"): self.fond(lambda: subprocess.run(ADMIN + ["quitter"], capture_output=True).returncode, lambda c, x: self.dit(tr("Il faut l'accord d'un administrateur de ce PC.")) if c or x else self.aiguille())
    def rejoint(self):
        w, g = self.dialogue("Rejoindre une ruche", "Rejoindre"); w.set_default_size(520, 0); g.add(self.lab("Le code affiché sur le poste principal")); c = Gtk.Entry(placeholder_text="1234 5678", max_length=12, activates_default=True); g.add(c); g.add(self.lab("Le poste principal")); q = Gtk.ComboBoxText.new_with_entry(); e = q.get_child(); e.set_placeholder_text(tr("Je cherche…")); g.add(q); g.add(self.lab("Le nom de ce PC dans la ruche")); n = Gtk.Entry(text=socket.gethostname(), max_length=40); g.add(n); g.add(self.lab("Ce qu'il pourra faire ici", "section")); B = []
        for k, t in DROITS: b = Gtk.CheckButton(label=tr(t), active=True); g.add(b); B.append((k, b))
        A = {}; vie = [True]
        def trouve(L, _):
            if not vie[0]: return
            for x, a, _i in L or []:
                t = f"{x} ({a})"
                if t not in A: A[t] = a; q.append_text(t)
            if L and not e.get_text(): q.set_active(0)
            e.set_placeholder_text(tr("Je ne l'ai pas trouvé : tape son adresse")); L or GLib.timeout_add(3000, lambda: (vie[0] and self.fond(R.cherche, trouve), False)[1])
        self.fond(R.cherche, trouve); w.show_all(); o = w.run(); vie[0] = False; t = e.get_text().strip(); r = {"code": c.get_text(), "adresse": A.get(t, t), "nom": n.get_text().strip() or socket.gethostname(), "droits": [k for k, b in B if b.get_active()]}; w.destroy()
        if o != 1: return
        if len(re.sub(r"\D", "", r["code"])) != 8 or not r["adresse"]: return self.dit(tr("Il faut le code à huit chiffres et le poste principal."))
        def fini(p, x):
            if x or p.returncode in (126, 127): return self.dit(tr("Il faut l'accord d'un administrateur de ce PC."))
            if p.returncode: return self.dit(tr(REFUS.get(p.stdout.strip(), REFUS["coupe"])))
            GLib.timeout_add(1500, lambda: (self.aiguille(), False)[1])
        self.fond(lambda: subprocess.run(ADMIN + ["rejoindre"], input=json.dumps(r) + "\n", capture_output=True, text=True), fini)
# --- chez les membres, à la demande du poste principal
def dit(ruche, texte):
    def fen():
        w = Fen("La ruche", 520, 200); w.set_keep_above(True); w.stick(); w.set_urgency_hint(True); w.b.add(w.lab(f("Message de {0}", ruche), "section", True)); l = w.lab(texte, "grand", True); l.set_max_width_chars(44); l.set_selectable(True); w.b.pack_start(l, True, True, 0); x = w.bouton("Compris", w.destroy, w.b, True); GLib.timeout_add(150, lambda: (x.grab_focus(), l.select_region(0, 0), False)[2]); return w
    ouvrir(fen, CSS); sys.exit(0)
def regarde(ruche, texte):
    """un grand écran calme ; il s'en va tout seul au bout de 30 minutes, ou si le poste principal disparaît"""
    couleurs(CSS); E = Gdk.Screen.get_default(); W = []
    for i in range(E.get_display().get_n_monitors()):
        g = E.get_display().get_monitor(i).get_geometry(); w = Gtk.Window(type=Gtk.WindowType.POPUP); w.get_style_context().add_class("djet"); djet_vol.flotte(w, "seul", plein=True); w.move(g.x, g.y); w.set_default_size(g.width, g.height); v = V(24); v.set_valign(Gtk.Align.CENTER); v.set_halign(Gtk.Align.CENTER); w.add(v)
        for t, c in ((texte or tr("Regardez par ici, s'il vous plaît"), "geant"), (f("Écran mis en pause par {0}. Ton travail est toujours là.", ruche), "petit")): l = Gtk.Label(label=t, wrap=True, justify=Gtk.Justification.CENTER); l.set_max_width_chars(30 if c == "geant" else 80); l.get_style_context().add_class(c); v.add(l)
        w.show_all(); W.append(w)
    n = [0]
    def tient():      # un menu ouvert peut tenir le clavier : on réessaie
        n[0] += 1; [w.get_window().raise_() for w in W]; return E.get_display().get_default_seat().grab(W[0].get_window(), Gdk.SeatCapabilities.ALL, True, None, None, None) != Gdk.GrabStatus.SUCCESS and n[0] < 60
    tient() and GLib.timeout_add(500, tient); GLib.timeout_add_seconds(2, lambda: ([w.get_window().raise_() for w in W], True)[1]); GLib.timeout_add_seconds(1800, Gtk.main_quit); Gtk.main()
def compte(quoi, ruche):
    """une minute pour enregistrer ou refuser ; code 0 si on y va, 1 si la personne refuse"""
    couleurs(CSS); w = Fen("La ruche", 480, 210); w.set_keep_above(True); w.stick(); w.set_urgency_hint(True); r = [0, 60]; w.b.add(w.lab(f("{0} demande d'éteindre ce PC." if quoi == "poweroff" else "{0} demande de redémarrer ce PC.", ruche), "grand", True)); w.b.add(w.lab("Enregistre ton travail. Tu peux refuser si tu n'as pas fini.", "petit")); l = w.lab("60 s", "heure", True); w.b.add(l); b = Gtk.Box(spacing=8); w.b.add(b)
    def non(): r[0] = 1; Gtk.main_quit()
    w.connect("delete-event", lambda *_: (non(), True)[1]); x = w.bouton("Je n'ai pas fini", non, b); w.bouton("D'accord, tout de suite", Gtk.main_quit, b, True)
    def tic():
        r[1] -= 1; l.set_text(f"{r[1]} s"); r[1] <= 0 and Gtk.main_quit(); return r[1] > 0
    GLib.timeout_add_seconds(1, tic); w.show_all(); x.grab_focus(); Gtk.main(); sys.exit(r[0])
def principal(gardien): ouvrir(lambda: Ruche(gardien), CSS)
