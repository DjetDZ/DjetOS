"""Les rouages, la fenêtre : mes rouages, des idées, le journal, et l'atelier où l'on en fabrique un."""
import os, re, subprocess, time
import djet_rouages as R
from djet_langue import tr, CODE, JOURS, grand, date_dite
from djet_fen import Fen, Gtk, GLib, V, ouvrir
from gi.repository import Gio, Pango
import datetime as D
QUAND = {"heure": "À une heure précise", "souvent": "Toutes les quelques minutes", "soleil": "Au lever ou au coucher du soleil", "fichier": "Quand un fichier arrive dans un dossier", "usb": "Quand je branche une clé ou une carte", "session": "Quand j'ouvre ma session", "verrou": "Quand je verrouille ou déverrouille le PC", "reveil": "Quand le PC sort de veille", "logiciel": "Quand un logiciel s'ouvre ou se ferme", "secteur": "Quand je branche ou débranche le chargeur", "batterie": "Quand la batterie baisse", "wifi": "Quand le Wi-Fi change", "bluetooth": "Quand un appareil Bluetooth se relie", "ecran": "Quand je branche ou débranche un écran"}
SI = {"entre": "Seulement à certaines heures", "jours": "Seulement certains jours", "secteur": "Selon le chargeur", "wifi": "Seulement sur ce Wi-Fi", "logiciel": "Selon un logiciel ouvert ou fermé"}
ALORS = {"message": "Afficher un message", "dire": "Dire une phrase à voix haute", "ouvrir": "Ouvrir un logiciel", "site": "Ouvrir un site", "fermer": "Fermer un logiciel", "range": "Déplacer le fichier dans un dossier", "copie": "Copier le fichier dans un dossier", "recupere": "Copier ce que contient la clé ou la carte", "decompresse": "Ouvrir l'archive dans un dossier", "reduit": "Réduire l'image", "telephone": "Envoyer le fichier au téléphone", "foyer": "Commander les lampes et appareils de la maison", "activite": "Aller à une activité", "fenetres": "Ranger les fenêtres", "radio": "Lancer une radio", "pause": "Mettre la musique en pause", "volume": "Régler le volume", "son": "Couper ou remettre le son", "calme": "Couper ou remettre les notifications", "concentre": "Me concentrer un moment", "theme": "Passer en clair ou en sombre", "luminosite": "Régler la luminosité", "energie": "Changer la puissance du PC", "sauvegarde": "Faire une sauvegarde", "capture": "Photographier l'écran", "attend": "Attendre un peu", "verrouille": "Verrouiller le PC", "veille": "Mettre le PC en veille", "eteint": "Éteindre le PC"}
GENRES = {"tout": "Tous les fichiers", "images": "Images", "documents": "Documents", "pdf": "PDF", "musique": "Musique", "videos": "Vidéos", "archives": "Archives", "livres": "Livres"}
CHOIX = {"allumer": "allumer", "eteindre": "éteindre", "lever": "au lever du soleil", "coucher": "au coucher du soleil", "verrouille": "je verrouille", "deverrouille": "je déverrouille", "ouvre": "s'ouvre", "ferme": "se ferme", "branche": "branché", "debranche": "débranché", "relie": "relié", "quitte": "quitté", "allume": "remettre", "coupe": "couper", "clair": "clair", "sombre": "sombre", "economie": "économie", "equilibre": "équilibré", "puissance": "pleine puissance"}
CHAMPS = {"minutes": "min", "secondes": "s", "pourcent": "%", "pixels": "px"}
MOTS = {"@radio": "France Info", "@photos": "Fichiers récupérés : {compte}", "@batterie": "La batterie baisse : pense à brancher le chargeur.", "@bouge": "Lève-toi et bouge une minute."}
MANQUE = {"fichier": "Cette action a besoin d'un fichier : choisis « Quand un fichier arrive dans un dossier ».", "usb": "Cette action a besoin d'une clé ou d'une carte : choisis « Quand je branche une clé ou une carte ».", "dossier": "Le dossier surveillé n'existe plus.", "app": "Choisis un logiciel.", "texte": "Il manque un texte.", "adresse": "L'adresse du site doit commencer par https://", "boucle": "Le fichier resterait dans le même dossier : choisis-en un autre."}
COURTS = {"tr": "Pzt Sal Çar Per Cum Cmt Paz".split(), "ar": [j.removeprefix("ال") for j in JOURS]}.get(CODE) or [grand(j)[:3] for j in JOURS]
DP, FL = " : " if CODE == "fr" else ": ", "←" if CODE == "ar" else "→"
def cite(t): return {"fr": "« {} »", "de": "„{}“", "pl": "„{}”", "es": "«{}»", "it": "«{}»", "pt": "«{}»", "ar": "«{}»"}.get(CODE, "“{}”").replace("{}", t)
def f(t, *x):
    t = tr(t)
    for i, v in enumerate(x): t = t.replace(f"{{{i}}}", str(v))
    return t
def nom_app(a):
    try: return Gio.DesktopAppInfo.new(a + ".desktop").get_display_name()
    except (TypeError, AttributeError): return a or "…"
def dossier(d): p = R.chemin(d); return tr("Dossier personnel") if p == R.H else p.replace(R.H + "/", "") if p.startswith(R.H + "/") else p
def jours(J):
    if len(J) == 7: return tr("tous les jours")
    if J == [0, 1, 2, 3, 4]: return tr("en semaine")
    if J == [5, 6]: return tr("le week-end")
    return ", ".join(JOURS[j] for j in J)
def dit_quand(q):
    t = q["t"]; e = q.get("etat")
    if t == "heure": return f("À {0}, {1}", q["heure"], jours(q["jours"]))
    if t == "souvent": return f("Toutes les {0} min", q["n"])
    if t == "soleil": return grand(tr(CHOIX[q["moment"]]))
    if t == "fichier": return f("Un fichier arrive dans {0} ({1})", dossier(q["dossier"]), tr(GENRES[q["genre"]]))
    if t == "logiciel": return f("{0} s'ouvre" if e == "ouvre" else "{0} se ferme", nom_app(q["app"]))
    if t == "secteur": return tr("Je branche le chargeur" if e == "branche" else "Je débranche le chargeur")
    if t == "ecran": return tr("Je branche un écran" if e == "branche" else "Je débranche un écran")
    if t == "verrou": return tr("Je verrouille le PC" if e == "verrouille" else "Je déverrouille le PC")
    if t == "batterie": return f("La batterie passe sous {0} %", q["n"])
    if t == "wifi": return f("Wi-Fi relié : {0}" if e == "relie" else "Wi-Fi quitté : {0}", q["nom"].strip() or tr("n'importe lequel"))
    if t in ("usb", "bluetooth"): return tr({"usb": "Je branche une clé ou une carte", "bluetooth": "Un appareil Bluetooth se relie"}[t]) + (f" ({q['nom'].strip()})" if q["nom"].strip() else "")
    return tr({"session": "J'ouvre ma session", "reveil": "Le PC sort de veille"}[t])
def dit_si(s):
    t = s["t"]
    if t == "entre": return f("entre {0} et {1}", s["de"], s["a"])
    if t == "jours": return jours(s["jours"])
    if t == "secteur": return tr("chargeur branché" if s["etat"] == "branche" else "sur batterie")
    if t == "wifi": return "Wi-Fi " + s["nom"]
    return f("{0} est ouvert" if s["etat"] == "ouvert" else "{0} est fermé", nom_app(s["app"]))
def au_foyer():
    """ce que Les rouages peuvent commander dans la maison : (clé, nom)"""
    import djet_foyer as F; L = [a for a in F.connus() if not a["cache"]]; return [("tout", tr("Toutes les lampes"))] + [(p, p) for p in sorted({a["piece"] for a in L if a["piece"]}, key=F.plat)] + [(a["id"], a["nom"]) for a in L if a["genre"] != "chauffage"] + [("ambiance:" + x["nom"], x["nom"]) for x in F.lire()["ambiances"]] if L else []
def dit_alors(a):
    t = a["t"]; x = tr(ALORS[t]); e = a.get("etat")
    if t in ("message", "dire"): return x + DP + cite(re.sub(r"{\w+}", "…", a["texte"]))
    if t in ("ouvrir", "fermer"): return f"{tr('Ouvrir' if t == 'ouvrir' else 'Fermer')} {nom_app(a['app'])}"
    if t == "site": return f"{tr('Ouvrir')} {a['adresse'].split('//')[-1].rstrip('/')}"
    if t in ("range", "copie"): return f("Déplacer dans {0}" if t == "range" else "Copier dans {0}", dossier(a["dossier"]) + (" / 2026 / 01".replace("2026", time.strftime("%Y")).replace("01", time.strftime("%m")) if a["date"] else ""))
    if t == "recupere": return f("Copier dans {0}", dossier(a["dossier"])) + f" ({tr(GENRES[a['genre']])})"
    if t == "foyer": n = dict(au_foyer()).get(a["cible"], "…"); return tr("Ambiance") + DP + n if a["cible"].startswith("ambiance:") else f("Allumer : {0}" if e == "allumer" else "Éteindre : {0}", n)
    if t in ("radio", "activite"): return x + DP + a["texte" if t == "radio" else "cible"]
    if t == "son": return tr("Couper le son" if e == "coupe" else "Remettre le son")
    if t == "calme": return tr("Couper les notifications" if e == "allume" else "Remettre les notifications")
    if t == "theme": return tr("Passer en sombre" if e == "sombre" else "Passer en clair")
    if t == "energie": return x + DP + tr(CHOIX[e])
    if "n" in a: return f"{x}{DP}{a['n']} {CHAMPS[dict((k, g) for k, g, _ in R.ALORS[t])['n']]}"
    return x
def nom(r): return r["nom"] or dit_quand(r["quand"])
CSS = b""".djet .mot { font-size: 12px; font-weight: bold; color: #f472b6; letter-spacing: 1px; } .djet .jour { padding: 4px 9px; min-width: 0; } .djet .jour:checked { background: #22d3ee; color: #0b1030; } .djet .jour:checked label { color: #0b1030; } .eteint { opacity: .6; }"""
class Rouages(Fen):
    def __init__(self, avis=None):
        super().__init__("Les rouages", 880, 660); self.avis = avis or (lambda t, m: None); self.z = V(12); e = Gtk.Box(spacing=12); e.add(self.lab("Quand ceci arrive, fais cela.", "petit")); self.bp = self.bouton("Tout mettre en pause", self.pause); e.pack_end(self.bp, False, False, 0); self.b.add(e); self.entete = e
        b = self.onglet("mes", "Mes rouages"); self.bouton("Nouveau rouage", lambda: self.atelier(), b, True); self.lm = self.liste(b)
        b = self.onglet("idees", "Idées"); b.add(self.lab("Un clic pour l'ajouter. Tu peux ensuite tout changer.", "petit")); self.li = self.liste(b)
        b = self.onglet("journal", "Journal"); b.add(self.lab("Ce que les rouages ont fait. Ce qui est déplacé ou copié peut être annulé.", "petit")); self.lj = self.liste(b)
        self.idees(); self.montre(); self.p.connect("notify::visible-child-name", lambda *_: self.p.get_visible_child_name() == "journal" and self.journal()); self.connect("key-press-event", lambda _, e: self.z.get_parent() and Gtk.accelerator_name(e.keyval, 0) == "Escape" and self.retour())
    def garde(self): R.veille(); self.montre()
    def pause(self): c = R.tout(); c["pause"] = not c["pause"]; R.garde(c); self.garde()
    def montre(self):
        c = R.tout(); self.vide(self.lm); self.bp.set_label(tr("Tout remettre en route" if c["pause"] else "Tout mettre en pause")); self.bp.set_sensitive(bool(c["rouages"]))
        if not c["rouages"]: self.lm.add(self.lab("Aucun rouage pour l'instant. Prends une idée toute prête, ou fabrique le tien.", "petit"))
        for r in c["rouages"]:
            k = self.carte(self.lm); s = Gtk.Switch(active=r["actif"], valign=Gtk.Align.CENTER); s.get_accessible().set_name(nom(r)); s.connect("notify::active", lambda s, _, r=r: self.bascule(r, s.get_active())); k.add(s); v = V(3); v.add(self.lab(nom(r), "section", True)); x = R.souci(r)
            q = ([dit_quand(r["quand"])] if r["nom"] else []) + ([tr("seulement si") + " " + ", ".join(map(dit_si, r["si"]))] if r["si"] else []); q and v.add(self.lab(" · ".join(q), brut=True)); v.add(self.lab(FL + " " + f"  {FL}  ".join(map(dit_alors, r["alors"])), "petit", True)); x and v.add(self.lab(MANQUE[x], "alerte")); (not r["actif"] or c["pause"]) and v.get_style_context().add_class("eteint")
            k.pack_start(v, True, True, 0); [k.pack_end(w, False, False, 0) for w in (self.icone("edit-delete-symbolic", "Effacer", lambda r=r: self.efface(r)), self.icone("document-edit-symbolic", "Modifier", lambda r=r: self.atelier(r)), self.icone("media-playback-start-symbolic", "Essayer maintenant", lambda r=r: self.essaie(r)))]
        self.lm.show_all()
    def bascule(self, r, oui):
        if oui and R.souci(r): self.dit(tr(MANQUE[R.souci(r)])); return self.montre()
        R.pose({**r, "actif": oui}); GLib.idle_add(lambda: (self.garde(), False)[1])
    def efface(self, r):
        if self.sur(f("Effacer « {0} » ?", nom(r))): R.enleve(r["id"]); self.garde()
    # --- les idées
    def idees(self):
        self.vide(self.li)
        for n, r in R.IDEES:
            if any(a["t"] == "foyer" for a in r["alors"]) and not au_foyer(): continue
            r = R.propre({**r, "nom": tr(n)}); r["alors"] = [{**a, "texte": tr(MOTS[a["texte"]])} if a.get("texte") in MOTS else a for a in r["alors"]]
            k = self.carte(self.li); v = V(3); v.add(self.lab(n, "section")); v.add(self.lab(dit_quand(r["quand"]) + f"  {FL}  " + f"  {FL}  ".join(map(dit_alors, r["alors"])), "petit", True)); k.pack_start(v, True, True, 0); k.pack_end(self.bouton("Ajouter", lambda r=r: self.ajoute(r)), False, False, 0)
        self.li.show_all()
    def ajoute(self, r): R.pose({**r, "id": ""}); self.garde(); self.p.set_visible_child_name("mes")
    # --- le journal
    def journal(self):
        self.vide(self.lj); J = R.lire(R.DOS + "/journal.json", [])[::-1][:80]; N = {r["id"]: nom(r) for r in R.tout()["rouages"]}
        if not J: self.lj.add(self.lab("Rien pour l'instant.", "petit"))
        for e in J:
            k = self.carte(self.lj); d = D.datetime.fromtimestamp(e["quand"]); v = V(2); v.add(self.lab(f"{tr('Aujourd’hui') if d.date() == D.date.today() else date_dite(d.date())} {d:%H:%M}  ·  {N.get(e['id'], tr('Rouage effacé'))}", brut=True))
            e["sur"] and v.add(self.lab(e["sur"], "petit", True)); e["fait"] and v.add(self.lab(FL + " " + f"  {FL}  ".join(map(dit_alors, e["fait"])), "petit", True)); e["souci"] and v.add(self.lab(tr("Annulé.") if e["souci"] == "annule" else f("Pas fini : {0}.", tr(R.SOUCIS.get(e["souci"], R.SOUCIS["erreur"]))), "alerte", True)); e.get("defait") and v.add(self.lab("Annulé ensuite.", "petit"))
            k.pack_start(v, True, True, 0); e["defaire"] and k.pack_end(self.bouton("Annuler", lambda e=e: self.defait(e)), False, False, 0)
        self.lj.show_all()
    def defait(self, e): self.fond(lambda: R.defait(e), lambda n, x: (self.journal(), (n or x) and self.dit(tr("Une partie n'a pas pu être annulée : le fichier a été déplacé ou modifié depuis."))))
    # --- essayer tout de suite
    def essaie(self, r):
        x = R.souci(r); q = r["quand"]; ctx = {"titre": nom(r)}
        if x: return self.dit(tr(MANQUE[x]))
        if q["t"] == "fichier" and R.AVEC_FICHIER & {a["t"] for a in r["alors"]}:
            L = self.fichiers("Choisis un fichier pour l'essai", [f"*.{e}" for e in R.GENRES[q["genre"]] for e in (e, e.upper())], False, ou=R.chemin(q["dossier"]))
            if not L: return
            ctx["f"] = L[0]
        if q["t"] == "usb" and any(a["t"] == "recupere" for a in r["alors"]):
            L = self.fichiers("Choisis la clé ou la carte", plusieurs=False, dossier=True, ou="/media")
            if not L: return
            ctx.update(mont=L[0], nom=os.path.basename(L[0]))
        def va(): s = ctx["faits"] = set(); e = R.joue(r, ctx, self.avis); s and R.ignore(s); return e
        self.fond(va, lambda e, x: self.dit(f("Pas fini : {0}.", tr(R.SOUCIS["erreur"])) if x else f("Pas fini : {0}.", tr(R.SOUCIS.get(e["souci"], R.SOUCIS["erreur"]))) if e["souci"] and e["souci"] != "annule" else tr("C'est fait. Le détail est dans le journal.")) if x or e["souci"] != "annule" else None)
    # --- l'atelier
    def retour(self): self.b.remove(self.z); [w.show() for w in self.b.get_children()]; self.montre(); return True
    def atelier(self, r=None):
        self.r = {"id": r["id"], "nom": r["nom"], "actif": r["actif"], "quand": dict(r["quand"]), "si": [dict(x) for x in r["si"]], "alors": [dict(x) for x in r["alors"]]} if r else {"id": "", "nom": "", "actif": True, "quand": R._champs("heure", R.QUAND["heure"], {}), "si": [], "alors": []}
        [w.hide() for w in self.b.get_children()]; self.z = V(10); self.b.pack_start(self.z, True, True, 0); h = Gtk.Box(spacing=10); self.nom = Gtk.Entry(text=self.r["nom"], placeholder_text=tr("Nom (facultatif)"), max_length=80); self.nom.connect("changed", lambda e: self.r.update(nom=e.get_text().strip())); h.pack_start(self.nom, True, True, 0); self.z.add(h); self.corps = self.liste(self.z, 10)
        self.manque = self.lab("", "alerte"); self.z.add(self.manque); p = Gtk.Box(spacing=8); self.z.add(p); self.bouton("Annuler", self.retour, p); self.bok = self.bouton("Enregistrer", self.enregistre, p, True); self.dessine(); self.z.show_all(); self.verifie()
    def enregistre(self): R.pose({**self.r, "id": self.r["id"] or None}); self.retour(); self.garde()
    def verifie(self):
        x = R.souci(self.r) if self.r["alors"] else "vide"; self.bok.set_sensitive(not x); self.manque.set_text("" if not x else tr("Ajoute au moins une action.") if x == "vide" else tr(MANQUE[x]))
    def dessine(self):
        self.vide(self.corps); r = self.r
        self.corps.add(self.lab("QUAND", "mot")); self.bloc(r["quand"], QUAND, R.QUAND, lambda n: r.update(quand=n))
        self.corps.add(self.lab("SEULEMENT SI", "mot")); [self.bloc(s, SI, R.SI, lambda n, i=i: r["si"].__setitem__(i, n), r["si"], i) for i, s in enumerate(r["si"])]; self.plus("Ajouter une condition", r["si"], SI, R.SI, 5)
        self.corps.add(self.lab("ALORS", "mot")); [self.bloc(a, ALORS, R.ALORS, lambda n, i=i: r["alors"].__setitem__(i, n), r["alors"], i) for i, a in enumerate(r["alors"])]; self.plus("Ajouter une action", r["alors"], ALORS, R.ALORS, 12); self.corps.show_all(); self.verifie()
    def permis(self, t):
        q = self.r["quand"]["t"]; return (t not in R.AVEC_FICHIER or q == "fichier") and (t != "recupere" or q == "usb")
    def plus(self, titre, L, N, C, maxi):
        if len(L) >= maxi: return
        m = Gtk.MenuButton(label=tr(titre), halign=Gtk.Align.START); o = Gtk.Popover(); z = V(0); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True, max_content_height=330, propagate_natural_width=True); s.add(z); o.add(s); m.set_popover(o)
        for t, n in N.items():
            if N is ALORS and not self.permis(t): continue
            x = Gtk.ModelButton(text=tr(n), xalign=0); x.connect("clicked", lambda _, t=t: (o.popdown(), L.append(R._champs(t, C[t], {"texte": tr("France Info")} if t == "radio" else {})), GLib.idle_add(self.dessine))); z.add(x)
        s.show_all(); self.corps.add(m)
    def bloc(self, x, N, C, change, L=None, i=0):
        k = self.carte(self.corps); v = V(8); h = Gtk.Box(spacing=8); c = Gtk.ComboBoxText(halign=Gtk.Align.START, valign=Gtk.Align.CENTER); T = [t for t in N if N is not ALORS or self.permis(t) or t == x["t"]]; [c.append(t, tr(N[t])) for t in T]; c.set_active_id(x["t"]); c.connect("changed", lambda c: (change(R._champs(c.get_active_id(), C[c.get_active_id()], {k: v for k, v in x.items() if k != "etat"})), GLib.idle_add(self.dessine))); h.add(c); v.add(h)
        if L is not None:
            h.pack_end(self.icone("edit-delete-symbolic", "Enlever", lambda: (L.pop(i), GLib.idle_add(self.dessine))), False, False, 0); len(L) > 1 and L is self.r["alors"] and i and h.pack_end(self.icone("go-up-symbolic", "Monter", lambda: (L.insert(i - 1, L.pop(i)), GLib.idle_add(self.dessine))), False, False, 0)
        F = C[x["t"]]; g = Gtk.Box(spacing=10); F and v.add(g)
        for cle, genre, _ in F: w = self.champ(x, cle, genre); g.pack_start(w, genre in ("texte", "adresse"), genre in ("texte", "adresse"), 0)
        k.pack_start(v, True, True, 0)
    def champ(self, x, cle, genre):
        def met(v): x[cle] = v; self.verifie()
        if genre == "heure":
            b = Gtk.Box(spacing=4); H = [Gtk.SpinButton.new_with_range(0, m, 1) for m in (23, 59)]
            for s, v in zip(H, x[cle].split(":")): s.set_wrap(True); s.set_width_chars(2); s.connect("output", lambda s: (s.set_text(f"{s.get_value_as_int():02}"), True)[1]); s.set_value(int(v)); s.connect("value-changed", lambda _: met(":".join(f"{s.get_value_as_int():02}" for s in H)))
            b.add(self.lab({"de": "de", "a": "à"}.get(cle, "à"))); b.add(H[0]); b.add(self.lab(":", brut=True)); b.add(H[1]); b.set_direction(Gtk.TextDirection.LTR); return b
        if genre == "jours":
            b = Gtk.Box(spacing=3)
            for j in range(7):
                t = Gtk.ToggleButton(label=COURTS[j], active=j in x[cle]); t.get_accessible().set_name(JOURS[j]); t.set_tooltip_text(JOURS[j]); t.get_style_context().add_class("jour"); b.add(t)
                def bouge(t, j=j):
                    S = set(x[cle]) ^ {j}
                    if S: met(sorted(S))
                    else: t.handler_block_by_func(bouge); t.set_active(True); t.handler_unblock_by_func(bouge)      # au moins un jour
                t.connect("toggled", bouge)
            return b
        if genre == "oui": c = Gtk.CheckButton(label=tr("Rattraper si le PC était éteint" if cle == "rattrape" else "Un dossier par année et par mois"), active=x[cle]); c.connect("toggled", lambda c: met(c.get_active())); return c
        if genre in CHAMPS:
            a, z, p = {"minutes": (5 if x["t"] == "souvent" else 1, 1440, 5), "secondes": (1, 600, 5), "pourcent": (1 if x["t"] == "batterie" else 0, 100, 5), "pixels": (100, 8000, 100)}[genre]; b = Gtk.Box(spacing=6); s = Gtk.SpinButton.new_with_range(a, z, p); s.set_value(x[cle]); s.connect("value-changed", lambda s: met(s.get_value_as_int())); b.add(s); b.add(self.lab(CHAMPS[genre], brut=True)); return b
        if genre == "dossier":
            b = Gtk.Button(label="📁 " + dossier(x[cle]), tooltip_text=tr("Choisir un dossier")); b.get_child().set_ellipsize(Pango.EllipsizeMode.MIDDLE); b.get_child().set_max_width_chars(32)
            def choisit(_): L = self.fichiers("Choisir un dossier", plusieurs=False, dossier=True, ou=R.chemin(x[cle])); L and (met(L[0]), b.set_label("📁 " + dossier(L[0])))
            b.connect("clicked", choisit); return b
        if genre == "app": b = Gtk.Button(label=nom_app(x[cle]) if x[cle] else tr("Choisir un logiciel")); b.connect("clicked", lambda _: self.logiciel(lambda a: (met(a), b.set_label(nom_app(a))))); return b
        if genre == "genre" or genre in R.CHOIX:
            c = Gtk.ComboBoxText(valign=Gtk.Align.CENTER); M = {"allume": "couper", "coupe": "remettre"} if x["t"] == "calme" else {"ouvert": "ouvert", "ferme": "fermé"} if genre == "ouvert" else CHOIX; [c.append(k, tr(GENRES[k] if genre == "genre" else M[k])) for k in (GENRES if genre == "genre" else R.CHOIX[genre])]; c.set_active_id(x[cle]); c.connect("changed", lambda c: met(c.get_active_id())); return c
        if genre == "foyer":
            c = Gtk.ComboBoxText(valign=Gtk.Align.CENTER); K = au_foyer(); [c.append(k, n) for k, n in K]; c.set_active_id(x[cle]) or (K and (c.set_active(0), met(K[0][0]))); c.connect("changed", lambda c: met(c.get_active_id())); return c if K else self.lab("Relie d'abord tes lampes dans Le foyer.", "alerte")
        if genre == "activite":
            import djet_orchestre; c = Gtk.ComboBoxText(valign=Gtk.Align.CENTER); K = [a["nom"] for a in djet_orchestre.lire()["activites"]]; [c.append(n, n) for n in K]; c.set_active_id(x[cle]) or (K and (c.set_active(0), met(K[0]))); c.connect("changed", lambda c: met(c.get_active_id())); return c if K else self.lab("Crée d'abord tes activités dans L'orchestre.", "alerte")
        if genre == "wifi":
            c = Gtk.ComboBoxText.new_with_entry(); e = c.get_child(); e.set_text(x[cle]); e.set_placeholder_text(tr("n'importe lequel") if x["t"] == "wifi" and x is self.r["quand"] else tr("Nom du réseau")); e.connect("changed", lambda e: met(e.get_text().strip()))
            def reseaux(L, _): [c.append_text(n) for n in L or []]
            self.fond(connus, reseaux); return c
        e = Gtk.Entry(text=x[cle], hexpand=True, max_length=500, placeholder_text=tr("Nom de la clé (facultatif)") if x["t"] == "usb" else tr("Nom de l'appareil (facultatif)") if x["t"] == "bluetooth" else tr("Nom de la radio") if x["t"] == "radio" else "https://" if genre == "adresse" else tr("Ton texte. {nom} : le fichier, {heure} : l'heure")); e.connect("changed", lambda e: met(e.get_text())); return e
    def logiciel(self, fini):
        w, g = self.dialogue("Choisir un logiciel", "Choisir"); w.set_default_size(420, 460); r = Gtk.SearchEntry(); g.add(r); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); L = Gtk.ListBox(); s.add(L); g.pack_start(s, True, True, 0); A = sorted((a for a in Gio.AppInfo.get_all() if a.should_show() and a.get_id()), key=lambda a: a.get_display_name().lower())
        for a in A: b = Gtk.Box(spacing=10, border_width=4); b.add(Gtk.Image.new_from_gicon(a.get_icon() or Gio.ThemedIcon.new("application-x-executable"), Gtk.IconSize.LARGE_TOOLBAR)); b.add(self.lab(a.get_display_name(), brut=True)); x = Gtk.ListBoxRow(); x.add(b); x.id = a.get_id().removesuffix(".desktop"); x.nom = a.get_display_name().lower(); L.add(x)
        L.set_filter_func(lambda x: r.get_text().lower().strip() in x.nom); r.connect("search-changed", lambda _: L.invalidate_filter()); L.connect("row-activated", lambda *_: w.response(1)); L.set_activate_on_single_click(False); r.connect("activate", lambda _: w.response(1)); w.show_all(); o = w.run(); x = L.get_selected_row(); x = x if x and x.get_child_visible() else next((y for y in L.get_children() if y.get_child_visible()), None) if r.get_text() else None; w.destroy(); o == 1 and x and fini(x.id)
def connus():
    t = subprocess.run(["nmcli", "-t", "-f", "TYPE,NAME", "connection", "show"], capture_output=True, text=True, timeout=8, env={**os.environ, "LC_ALL": "C.UTF-8"}).stdout; return sorted({l.split(":", 1)[1].replace("\\:", ":") for l in t.splitlines() if l.startswith("802-11-wireless:")})
def principal(avis):
    def f():
        w = Rouages(avis); R.tout()["rouages"] or GLib.idle_add(lambda: w.p.set_visible_child_name("idees")); return w      # rien encore : on montre d'abord des idées
    ouvrir(f, CSS)
