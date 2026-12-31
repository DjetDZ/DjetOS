"""La fenêtre de La loupe : une barre, des réponses, un aperçu. Tout se fait au clavier."""
import datetime as D, os, shutil, socket, subprocess, threading, time, urllib.parse
import djet_loupe as L, djet_vol
from djet_fen import Gtk, GLib, Gdk, V, couleurs, tr
from djet_langue import CODE, date_dite, grand
from gi.repository import Gio, GdkPixbuf, Pango
RUN = os.environ.get("XDG_RUNTIME_DIR") or f"/tmp/djet-{os.getuid()}"; PRISE = RUN + "/djet-loupe.prise"
CSS = b""".loupe { background: linear-gradient(168deg, #10153b, #1b1c4a); border: 1px solid rgba(150,170,255,.28); border-radius: 16px; } .loupe label { color: #e6ebff; } .loupe .petit { color: #9aa5d4; font-size: 12px; } .loupe .tete { color: #38c6f0; font-size: 12px; font-weight: bold; margin: 8px 14px 2px 14px; }
.loupe entry { font-size: 21px; padding: 12px 8px; background: transparent; border: none; box-shadow: none; color: #ffffff; } .loupe list, .loupe viewport, .loupe scrolledwindow { background: transparent; } .loupe row { padding: 5px 12px; margin: 1px 8px; border-radius: 10px; } .loupe row:selected { background: rgba(47,111,228,.55); } .loupe row:hover:not(:selected) { background: rgba(255,255,255,.05); }
.loupe .calcul { font-size: 24px; font-weight: bold; } .loupe .apercu { background: rgba(255,255,255,.045); border-radius: 12px; padding: 12px; } .loupe .pied { color: #7f8bbd; font-size: 12px; } .loupe .invite { font-size: 21px; color: #6f7bb0; } .loupe .trait { background: rgba(150,170,255,.16); min-height: 1px; } .loupe .nom { font-weight: bold; }"""
GENRE = {"photo": ("Photo", "image-x-generic"), "video": ("Vidéo", "video-x-generic"), "musique": ("Musique", "audio-x-generic"), "pdf": ("PDF", "application-pdf"), "texte": ("Texte", "x-office-document"), "tableau": ("Tableau", "x-office-spreadsheet"), "presentation": ("Présentation", "x-office-presentation"), "livre": ("Livre", "application-epub+zip"), "archive": ("Archive", "package-x-generic"), "dossier": ("Dossier", "folder"), "fichier": ("Fichier", "text-x-generic")}
ACTIONS = [("Éteindre", "eteindre arreter shutdown power off apagar ausschalten herunterfahren spegni desligar uitschakelen wylacz kapat إيقاف", "system-shutdown", ["xfce4-session-logout"]), ("Verrouiller l'écran", "verrouiller lock bloquear sperren blocca bloquear vergrendel zablokuj kilitle قفل", "system-lock-screen", ["xflock4"]),
 ("Fenêtres sombres", "sombre dark oscuro dunkel scuro escuro donker ciemny koyu داكن theme nuit", "weather-clear-night", ["djet-style", "theme", "sombre"]), ("Fenêtres claires", "clair light claro hell chiaro licht jasny acik فاتح theme jour", "weather-clear", ["djet-style", "theme", "clair"]),
 ("Capture d'écran", "capture ecran screenshot captura bildschirmfoto schermata schermafbeelding zrzut ekran goruntusu لقطة", "applets-screenshooter", ["xfce4-screenshooter"])]
def taille(n): U = ("Go", "Mo", "ko") if CODE == "fr" else ("GB", "MB", "kB"); v = f"{n / 1e9:.1f} {U[0]}" if n >= 1e9 else f"{n / 1e6:.1f} {U[1]}" if n >= 1e6 else f"{max(1, round(n / 1e3))} {U[2]}"; return v if CODE in ("en", "ar") else v.replace(".", ",")
def quand(t):
    d = D.datetime.fromtimestamp(t); j = (D.date.today() - d.date()).days
    return f"{tr('Aujourd’hui')} {d:%H:%M}" if j == 0 else f"{tr('Hier')} {d:%H:%M}" if j == 1 else grand(date_dite(d, jour=False, annee=d.year != D.date.today().year))
def court(p): r = os.path.relpath(os.path.dirname(p), L.H); return "~" if r == "." else r.replace("/", " › ")
def sonde(t, *mots): t = L.plat(t or ""); return all(m in t for m in mots)
class Logiciels:
    """les logiciels du menu, avec leurs noms et leurs mots-clés"""
    def __init__(s): s.lit(); s.m = Gio.AppInfoMonitor.get(); s.m.connect("changed", lambda *_: s.lit())
    def lit(s):
        s.A = []
        for a in Gio.AppInfo.get_all():
            if not a.should_show(): continue
            k = " ".join(a.get_keywords() or []) if hasattr(a, "get_keywords") else ""; g = a.get_generic_name() or "" if hasattr(a, "get_generic_name") else ""; en = (a.get_string("Name") or "") if hasattr(a, "get_string") else ""
            s.A.append((a, L.mots_de(a.get_name()), L.mots_de(f"{en} {g}"), L.mots_de(k + " " + (a.get_description() or "")), L.plat(a.get_name())))
    def cherche(s, q, h):
        M = [m for m in L.mots_de(q)]; M = [m for m in M if m not in L.CHERCHER] or M; R = []
        for a, n, g, k, p in s.A:
            t = 0
            for m in M:
                x = 10 if m in n else 8 if any(y.startswith(m) for y in n) else 6 if any(y.startswith(m) for y in g) else 4 if m in p and len(m) > 2 else 3 if len(m) > 2 and any(y.startswith(m) for y in k) else 0
                if not x: t = 0; break
                t += x
            if t: R.append((t / len(M) + min(4, h.get("app:" + a.get_id(), 0)) + (3 if p.startswith(L.plat(q).strip()) else 0), a))
        return sorted(R, key=lambda x: (-x[0], x[1].get_name()))[:5]
class Loupe(Gtk.Window):
    def __init__(self):
        super().__init__(title=tr("La loupe"), decorated=False, resizable=False, skip_taskbar_hint=True, skip_pager_hint=True); self.set_icon_name("djet-loupe"); djet_vol.flotte(self); self.set_keep_above(True); self.set_role("djet-loupe"); v = self.get_screen().get_rgba_visual(); v and self.set_visual(v); self.set_app_paintable(True)
        self.connect("draw", self.fond); self.num = 0; self.dialogue = False; self.vu = 0; self.apps = Logiciels(); self.c = V(0); self.c.get_style_context().add_class("loupe"); self.add(self.c)
        h = Gtk.Box(spacing=6, border_width=6, margin_start=10, margin_end=8); self.c.add(h); h.add(Gtk.Image(icon_name="edit-find-symbolic", pixel_size=22)); self.e = Gtk.Entry(placeholder_text=tr("Un fichier, un logiciel, un mail, un calcul…"), has_frame=False); o = Gtk.Overlay(); o.add(self.e); self.invite = Gtk.Label(label=self.e.get_placeholder_text(), xalign=0, margin_start=9, ellipsize=Pango.EllipsizeMode.END); self.invite.get_style_context().add_class("invite"); o.add_overlay(self.invite); o.set_overlay_pass_through(self.invite, True); self.e.set_placeholder_text(""); self.e.get_accessible().set_name(self.invite.get_text()); h.pack_start(o, True, True, 0)
        self.g = Gtk.Button.new_from_icon_name("emblem-system-symbolic", Gtk.IconSize.BUTTON); self.g.set_relief(Gtk.ReliefStyle.NONE); self.g.set_tooltip_text(tr("Réglages")); self.g.set_valign(Gtk.Align.CENTER); self.g.connect("clicked", lambda *_: self.reglages()); h.add(self.g)
        self.t = Gtk.Box(); self.t.get_style_context().add_class("trait"); self.c.add(self.t); self.b = Gtk.Box(spacing=0); self.c.pack_start(self.b, True, True, 0)
        self.s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); self.s.set_size_request(500, 430); self.l = Gtk.ListBox(activate_on_single_click=True); self.l.set_header_func(self.tete); self.l.connect("row-activated", lambda _l, r: self.ouvre(r)); self.l.connect("row-selected", lambda _l, r: self.apercu(r)); self.s.add(self.l); self.b.pack_start(self.s, True, True, 0)
        self.d = V(10); self.d.set_size_request(290, -1); self.d.set_border_width(10); self.b.pack_start(self.d, False, False, 0); self.pied = Gtk.Label(xalign=0, margin=8, margin_start=16); self.pied.get_style_context().add_class("pied"); self.c.add(self.pied)
        self.e.connect("changed", lambda *_: self.cherche()); self.e.connect("activate", lambda *_: self.ouvre(self.l.get_selected_row())); self.connect("key-press-event", self.touche); self.connect("focus-out-event", lambda *_: GLib.timeout_add(120, self.quitte_focus) and False); self.connect("delete-event", lambda *_: self.cache() or True)
    def fond(self, w, c): c.set_source_rgba(0, 0, 0, 0); c.set_operator(1); c.paint(); c.set_operator(2); return False
    # --- montrer et cacher
    def montre(self, q=""):
        self.vu += 1; s = Gdk.Display.get_default(); p = s.get_default_seat().get_pointer().get_position(); z = s.get_monitor_at_point(p[1], p[2]).get_workarea(); djet_vol.VOL and self.move(z.x + max(0, (z.width - 820) // 2), z.y + max(8, int(z.height * .14))); self.c.show_all(); self.g.show(); self.e.set_text(q); self.e.set_position(-1); not q and self.cherche(); self.present_with_time(Gtk.get_current_event_time() or Gdk.CURRENT_TIME); w = 820
        self.move(z.x + max(0, (z.width - w) // 2), z.y + max(8, int(z.height * .14))); self.e.grab_focus_without_selecting(); GLib.timeout_add(60, lambda: (self.get_window() and self.get_window().focus(Gdk.CURRENT_TIME), self.e.grab_focus_without_selecting(), False)[2])
        threading.Thread(target=self.rafraichit, daemon=True).start()
    def rafraichit(self):
        """les fichiers créés depuis le dernier passage ; le contenu attendra la minuterie, sauf la toute première fois"""
        try:
            import fcntl; b = L.db(); premier = not L.lu(b, "fini"); v = open(L.DOS + "/loupe.verrou", "w"); fcntl.flock(v, fcntl.LOCK_EX | fcntl.LOCK_NB); n = L.noms(b); v.close(); GLib.idle_add(self.etat)
            if n != (0, 0): GLib.idle_add(lambda: (self.cherche(True), False)[1])
            if premier: subprocess.Popen(["nice", "-n", "15", "djet-loupe", "--indexer"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError: pass
    def cache(self): self.hide(); self.num += 1; vu = self.vu; GLib.timeout_add_seconds(1800, lambda: (self.vu == vu and not self.get_visible() and Gtk.main_quit(), False)[1])
    def quitte_focus(self): (not self.has_toplevel_focus() and not self.dialogue and self.get_visible()) and self.cache(); return False
    def etat(self):
        n, m = L.compte(); r = len(L.a_lire(L.db(), L.conf())); self.pied.set_text(tr("↑ ↓ choisir   Entrée ouvrir   Ctrl + Entrée voir le dossier   Échap fermer") if self.e.get_text() else grand(tr("fichiers connus : {0}")).replace("{0}", f"{n:n}") + (" · " + tr("documents à lire : {0}").replace("{0}", f"{r:n}") if r else "") + " · " + tr("Rien ne quitte ce PC.")); return False
    # --- chercher
    def cherche(self, garde=False):
        q = self.e.get_text().strip(); self.num += 1; n = self.num; choisi = garde and self.l.get_selected_row(); choisi = choisi and choisi.x["cle"]; [self.l.remove(r) for r in self.l.get_children()]; self.etat(); X = []; self.invite.set_visible(not q); self.d.set_visible(bool(q)); self.s.set_size_request(500 if q else 800, 430)
        if not q: self.debut(); return
        self.h = L.habitudes(q); c = L.calcule(q, CODE not in ("en", "ar"))
        if c: X.append(dict(sorte="Calcul", titre=c[1], sous=c[0] + " =", icone="accessories-calculator", cle="calcul", calcul=True, fait=lambda: self.copie(c[1]), geste="Entrée copie le résultat"))
        A = self.apps.cherche(q, self.h); F = L.fichiers(q, 30); fort = F and F[0]["points"] > 9; net_app = bool(A) and A[0][0] >= 8; A = [x for x in A if x[0] >= 6] or A[:2] if net_app else A[:3]
        B = [dict(sorte="Logiciels", titre=a.get_name(), sous=a.get_description() or "", gicon=a.get_icon(), icone="application-x-executable", cle="app:" + a.get_id(), fait=lambda a=a: self.lance_app(a), geste="Ouvrir") for t, a in A[:3 if fort else 5]]; X += B if net_app or not fort else []
        M = L.mots_de(q); Y = [dict(sorte="Réglages et aide", titre=tr(t), sous=tr("Action"), icone=i, cle="fait:" + t, fait=lambda x=x: self.lance(x), geste="Faire") for t, k, i, x in ACTIONS if M and all(len(m) > 2 and any(y.startswith(m) for y in L.mots_de(f"{t} {tr(t)} {k}")) for m in M)]; X = [x for x in X if x["sorte"] == "Calcul"] + Y + [x for x in X if x["sorte"] != "Calcul"] if Y and not net_app else X + Y
        X += [dict(sorte="Réglages et aide", titre=tr(t), sous=tr("La voix propose la réparation"), icone="djet-aide", cle="aide:" + t, fait=lambda t=t: self.lance(["djet-aide", tr(t)]), geste="Ouvrir La voix") for t, p in ([] if Y else L.pannes(q))]
        X += [self.fiche(f) for f in F] + ([] if net_app or not fort else B); net = dict(sorte="Internet", titre=tr("Chercher « {0} » sur Internet").replace("{0}", q), sous="DuckDuckGo", icone="web-browser", cle="net", fait=lambda: self.lance(["xdg-open", "https://duckduckgo.com/?q=" + urllib.parse.quote(q)]), geste="Ouvrir le navigateur"); X.append(net); self.ajoute(X)
        R = self.l.get_children(); r = next((r for r in R if r.x["cle"] == choisi), None) or max(R[:12], key=lambda r: (self.h.get(r.x["cle"], 0) >= 2, -r.get_index())) if R else None; r and self.l.select_row(r)
        GLib.timeout_add(170, lambda: (n == self.num and threading.Thread(target=self.lents, args=(q, n), daemon=True).start(), False)[1])
    def fiche(self, f): p = f["chemin"]; g = GENRE[f["genre"]]; return dict(sorte="Fichiers", titre=os.path.basename(p), sous=court(p) + " · " + quand(f["date"]), icone=g[1], cle=p, f=f, fait=lambda: self.ouvre_fichier(p), geste="Ouvrir")
    def debut(self):
        """rien de tapé : les derniers documents, pour repartir où on en était"""
        b = L.db(); R = b.execute("select * from fichiers where genre in ('pdf','texte','tableau','presentation','photo') order by date desc limit 40").fetchall(); R = [x for x in R if os.path.exists(x["chemin"])]; P = [x["id"] for x in R if x["genre"] == "photo"][3:]; self.ajoute([dict(self.fiche(dict(x)), sorte="Récents") for x in R if x["id"] not in P][:9])
    def lents(self, q, n):
        """courrier, agenda, contacts et pages : lus à côté, pour que la frappe reste vive"""
        X = []; r = L.comprendre(q); M = r["mots"]
        try: X += [dict(sorte="Courrier", titre=m["objet"] or tr("(sans objet)"), sous=m["de"] + " · " + quand(m["date"]), icone="mail-message", cle=f"mail:{m['boite']}:{m['dossier']}:{m['uid']}", fait=lambda m=m: self.lance(["evolution", L.lien_mail(m)]), geste="Ouvrir le message") for m in L.mails(q, 6)]
        except Exception: pass
        if M and n == self.num:
            try:
                import djet_agenda as A
                X += [dict(sorte="Contacts", titre=k["nom"], sous=" · ".join(k["mail"][:1] + k["tel"][:1]), icone="contact-new", cle="contact:" + k["nom"], fait=lambda k=k: self.lance(["xdg-email", k["mail"][0]]) if k["mail"] else self.copie(k["tel"][0] if k["tel"] else k["nom"]), geste="Écrire" if k["mail"] else "Copier") for k in A.contacts(M[0]) if sonde(k["nom"] + " " + " ".join(k["mail"] + k["tel"]), *M)][:4]
                if os.path.exists(A.MARQUE): a = r["debut"] or D.date.today() - D.timedelta(365); d = ((r["fin"] or a + D.timedelta(730)) - a).days; E = [e for e in A.evenements(a, d) if sonde(e["titre"] + " " + e["lieu"], *M)]; E.sort(key=lambda e: abs(((e["debut"].date() if isinstance(e["debut"], D.datetime) else e["debut"]) - D.date.today()).days)); X += [dict(sorte="Agenda", titre=e["titre"], sous=grand(date_dite(e["debut"], annee=e["debut"].year != D.date.today().year)) + ("" if e["journee"] else f" · {e['debut']:%H:%M}"), icone="x-office-calendar", cle="rdv:" + e["titre"], fait=lambda: self.lance(["djet-plume"]), geste="Ouvrir La plume") for e in E[:4]]
            except Exception: pass      # sans Evolution, le reste marche
        if L.conf()["pages"]:
            try: X += [dict(sorte="Pages visitées", titre=p["titre"], sous=p["url"], icone="web-browser", cle=p["url"], fait=lambda p=p: self.lance(["xdg-open", p["url"]]), geste="Ouvrir") for p in L.pages(q)]
            except Exception: pass
        X and GLib.idle_add(lambda: (n == self.num and self.ajoute(X, True), False)[1])
    def ajoute(self, X, avant_net=False):
        i = next((r.get_index() for r in self.l.get_children() if r.x["sorte"] == "Internet"), -1) if avant_net else -1
        for x in X:
            r = Gtk.ListBoxRow(); r.x = x; h = Gtk.Box(spacing=12); r.add(h); g = x.get("gicon"); m = Gtk.Image.new_from_gicon(g, Gtk.IconSize.DND) if g else Gtk.Image(icon_name=x["icone"]); m.set_pixel_size(30); h.add(m); v = V(0); v.set_valign(Gtk.Align.CENTER); t = Gtk.Label(label=x["titre"], xalign=0, ellipsize=Pango.EllipsizeMode.MIDDLE if "f" in x else Pango.EllipsizeMode.END); t.get_style_context().add_class("calcul" if x.get("calcul") else "nom")
            v.add(t); x["sous"] and v.add(self.petit(x["sous"])); h.pack_start(v, True, True, 0); r.show_all(); self.l.insert(r, i); i += i >= 0
        self.l.invalidate_headers(); not self.l.get_selected_row() and self.l.get_children() and self.e.get_text() and self.l.select_row(self.l.get_children()[0])
    def petit(self, t, lignes=1): l = Gtk.Label(label=t, xalign=0, ellipsize=Pango.EllipsizeMode.END); l.get_style_context().add_class("petit"); return l
    def tete(self, r, avant):
        if avant and avant.x["sorte"] == r.x["sorte"]: return r.set_header(None)
        t = Gtk.Label(label=tr(r.x["sorte"]), xalign=0); t.get_style_context().add_class("tete"); t.show(); r.set_header(t)
    # --- l'aperçu
    def apercu(self, r):
        [self.d.remove(w) for w in self.d.get_children()]
        if not r or not self.e.get_text(): return self.d.hide()
        x = r.x; v = V(8); v.get_style_context().add_class("apercu"); self.d.pack_start(v, True, True, 0); f = x.get("f"); self.im = Gtk.Image(icon_name=x["icone"], pixel_size=84, margin=14); x.get("gicon") and (self.im.set_from_gicon(x["gicon"], Gtk.IconSize.DIALOG), self.im.set_pixel_size(84)); v.add(self.im)
        t = Gtk.Label(label=x["titre"], wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, max_width_chars=30, lines=3, ellipsize=Pango.EllipsizeMode.END, justify=Gtk.Justification.CENTER); t.get_style_context().add_class("nom"); v.add(t); self.d.set_size_request(300, -1); v.set_size_request(280, -1)
        if f:
            i = self.petit(tr(GENRE[f["genre"]][0]) + ("" if f["genre"] == "dossier" else " · " + taille(f["taille"])) + " · " + quand(f["date"])); i.set_xalign(.5); v.add(i); self.ex = Gtk.Label(wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, xalign=0, max_width_chars=30, width_chars=30, lines=7, ellipsize=Pango.EllipsizeMode.END); self.ex.get_style_context().add_class("petit"); v.add(self.ex); n = self.num; GLib.timeout_add(110, lambda: (self.l.get_selected_row() is r and threading.Thread(target=self.detail, args=(f, r), daemon=True).start(), False)[1])
        elif x["sous"] and not x.get("calcul"): i = Gtk.Label(label=x["sous"], wrap=True, max_width_chars=32, justify=Gtk.Justification.CENTER, lines=5, ellipsize=Pango.EllipsizeMode.END); i.get_style_context().add_class("petit"); v.add(i)
        b = V(6); b.set_valign(Gtk.Align.END); v.pack_end(b, False, False, 0); o = Gtk.Button(label=tr(x["geste"])); o.get_style_context().add_class("suggested-action"); o.connect("clicked", lambda *_: self.ouvre(r)); b.add(o)
        if f:
            h = Gtk.Box(spacing=6, homogeneous=True); b.add(h)
            for n, g in (("Dossier", lambda: self.dossier(f["chemin"])), ("Copier", lambda: self.copie_fichier(f["chemin"]))): k = Gtk.Button(label=tr(n)); k.connect("clicked", lambda _b, g=g: g()); h.pack_start(k, True, True, 0)
        self.d.show_all()
    def detail(self, f, r):
        p = f["chemin"]; e = os.path.splitext(p)[1].lower(); pix = None; ex = None
        try:
            if e in L.IMAGES | {".gif", ".svg", ".heic", ".avif"}: pix = GdkPixbuf.Pixbuf.new_from_file_at_scale(p, 246, 170, True).apply_embedded_orientation()
            elif e == ".pdf":
                k = subprocess.run(["pdftoppm", "-q", "-png", "-singlefile", "-scale-to", "340", p], capture_output=True, timeout=8).stdout; q = GdkPixbuf.PixbufLoader(); q.write(k); q.close(); pix = q.get_pixbuf(); w = 246; pix = pix.scale_simple(round(170 * pix.get_width() / pix.get_height()), 170, GdkPixbuf.InterpType.BILINEAR) if pix.get_height() > pix.get_width() else pix.scale_simple(w, round(w * pix.get_height() / pix.get_width()), GdkPixbuf.InterpType.BILINEAR)
        except Exception: pix = None
        try: M = L.comprendre(self.e.get_text())["mots"]; t = "" if f["genre"] == "dossier" or f["taille"] > 30e6 else L.texte_de(p, L.conf()["photos"] and f["dans"]) if L.conf()["dedans"] else ""; ex = t and L.extrait(t, M)
        except Exception: ex = None
        if f["genre"] == "dossier":
            try: N = sorted(x for x in os.listdir(p) if x[0] != "."); ex = ("\n".join(N[:6]) + (f"\n+ {len(N) - 6}" if len(N) > 6 else "") or tr("Dossier vide"), [])
            except OSError: pass
        def pose():
            if self.l.get_selected_row() is not r: return False
            pix and self.im.set_from_pixbuf(pix)
            if ex:
                m, i = "", 0
                for a, b in ex[1]: m += GLib.markup_escape_text(ex[0][i:a]) + '<span foreground="#7ddcf7" weight="bold">' + GLib.markup_escape_text(ex[0][a:b]) + "</span>"; i = b
                self.ex.set_markup(m + GLib.markup_escape_text(ex[0][i:]))
            return False
        GLib.idle_add(pose)
    # --- agir
    def ouvre(self, r):
        if not r: return
        L.retenir(r.x["cle"], self.e.get_text()) if r.x["cle"] not in ("calcul", "net") and self.e.get_text().strip() else None; r.x["fait"](); self.cache()
    def lance(self, c): subprocess.Popen(c, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    def lance_app(self, a):
        try: a.launch([], Gdk.Display.get_default().get_app_launch_context())
        except GLib.Error: pass
    def ouvre_fichier(self, p): self.lance(["xdg-open", p])
    def dossier(self, p):
        try: Gio.bus_get_sync(Gio.BusType.SESSION).call_sync("org.freedesktop.FileManager1", "/org/freedesktop/FileManager1", "org.freedesktop.FileManager1", "ShowItems", GLib.Variant("(ass)", ([GLib.filename_to_uri(p)], "")), None, 0, 4000)
        except GLib.Error: self.lance(["xdg-open", os.path.dirname(p)])
        self.cache()
    def copie(self, t): c = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD); c.set_text(t.replace("\u202f", ""), -1); c.store()
    def copie_fichier(self, p):
        """à coller dans un dossier ou dans un mail"""
        u = GLib.filename_to_uri(p); c = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD); s = subprocess.Popen(["xclip", "-selection", "clipboard", "-t", "x-special/gnome-copied-files"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) if shutil.which("xclip") else None
        if s: s.communicate(f"copy\n{u}".encode())
        else: c.set_text(p, -1); c.store()
        self.cache()
    def touche(self, _w, e):
        k = Gdk.keyval_name(e.keyval); ctrl = e.state & Gdk.ModifierType.CONTROL_MASK; R = self.l.get_children(); r = self.l.get_selected_row()
        if k == "Escape": self.cache(); return True
        if k in ("Down", "Up", "Page_Down", "Page_Up") and R:
            i = (r.get_index() if r else -1) + {"Down": 1, "Up": -1, "Page_Down": 6, "Page_Up": -6}[k]; r = R[max(0, min(len(R) - 1, i))]; self.l.select_row(r); y = r.translate_coordinates(self.l, 0, 0); a = self.s.get_vadjustment(); h = r.get_allocated_height(); y and (a.set_value(y[1] - 24) if y[1] - 24 < a.get_value() or r.get_index() == 0 else y[1] + h > a.get_value() + a.get_page_size() and a.set_value(y[1] + h - a.get_page_size() + 8)); return True
        if k in ("Return", "KP_Enter") and ctrl and r and "f" in r.x: L.retenir(r.x["cle"], self.e.get_text()); self.dossier(r.x["cle"]); return True
        if k in ("Return", "KP_Enter") and not self.e.has_focus() and isinstance(self.get_focus(), Gtk.ListBoxRow): self.ouvre(r); return True
        return False
    # --- les réglages
    def reglages(self):
        self.dialogue = True; c = L.conf(); w = Gtk.Dialog(title=tr("La loupe"), transient_for=self, modal=True); w.get_style_context().add_class("djet"); w.set_keep_above(True); w.add_button(tr("Fermer"), 0); g = w.get_content_area(); g.set_border_width(18); g.set_spacing(10); avant = dict(c)
        def ligne(cle, t, d): h = Gtk.Box(spacing=12); i = Gtk.Switch(valign=Gtk.Align.CENTER, active=c[cle]); v = V(0); a = Gtk.Label(label=tr(t), xalign=0); b = Gtk.Label(label=tr(d), xalign=0, wrap=True, max_width_chars=58); b.get_style_context().add_class("petit"); v.add(a); v.add(b); h.add(i); h.pack_start(v, True, True, 0); g.add(h); i.connect("notify::active", lambda *_: L.conf(**{cle: i.get_active()}))
        ligne("dedans", "Chercher dans les documents", "Le texte des PDF, des lettres, des tableaux et des livres, pas seulement leur nom."); ligne("photos", "Lire le texte des photos", "Un ticket ou une affiche photographiés se retrouvent par leurs mots. Plus long, fait quand le PC est tranquille."); ligne("pages", "Chercher dans les pages visitées", "L'historique de tes navigateurs, lu sur ce PC seulement.")
        a = Gtk.Label(label=tr("Dossiers laissés de côté"), xalign=0, margin_top=6); g.add(a); z = V(4); g.add(z)
        def liste():
            [z.remove(x) for x in z.get_children()]
            for p in L.conf()["exclus"]: h = Gtk.Box(spacing=8); t = Gtk.Label(label=p.replace(L.H, "~", 1), xalign=0, ellipsize=Pango.EllipsizeMode.START); h.pack_start(t, True, True, 0); b = Gtk.Button.new_from_icon_name("list-remove-symbolic", Gtk.IconSize.BUTTON); b.set_tooltip_text(tr("Enlever")); b.connect("clicked", lambda _b, p=p: (L.conf(exclus=[x for x in L.conf()["exclus"] if x != p]), liste())); h.add(b); z.add(h)
            z.show_all()
        def ajout():
            d = Gtk.FileChooserDialog(title=tr("Dossier à laisser de côté"), transient_for=w, action=Gtk.FileChooserAction.SELECT_FOLDER); d.add_button(tr("Annuler"), 0); d.add_button(tr("Choisir"), 1); d.set_keep_above(True); d.set_current_folder(L.H); r = d.run(); p = d.get_filename(); d.destroy(); r == 1 and p and p != L.H and (L.conf(exclus=sorted({*L.conf()["exclus"], p})), liste())
        b = Gtk.Button(label=tr("Ajouter un dossier…"), halign=Gtk.Align.START); b.connect("clicked", lambda *_: ajout()); g.add(b); t = Gtk.Label(label=tr("Le coffre-fort, les fichiers cachés et le contenu des fichiers de mots de passe ne sont jamais lus."), xalign=0, wrap=True, max_width_chars=64); t.get_style_context().add_class("petit"); g.add(t); liste(); w.show_all(); w.run(); w.destroy(); self.dialogue = False; n = L.conf()
        for k in ("dedans", "photos"):
            if avant[k] and not n[k]: L.relire(k)
        if n != avant: subprocess.Popen(["nice", "-n", "15", "djet-loupe", "--indexer"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.present(); self.e.grab_focus_without_selecting(); GLib.timeout_add(1500, self.etat)
def principal(q=""):
    """une seule Loupe par session : elle reste prête une demi-heure, pour revenir aussitôt"""
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try: s.settimeout(2); s.connect(PRISE); s.sendall(q.encode() + b"\n"); return
    except OSError: s.close()
    try: os.remove(PRISE)
    except OSError: pass
    p = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); p.bind(PRISE); os.chmod(PRISE, 0o600); p.listen(4); couleurs(CSS); w = Loupe()
    def ecoute():
        while True:
            c, _ = p.accept(); c.settimeout(2)
            try: t = c.recv(2000).decode("utf-8", "replace").strip()
            except OSError: t = ""
            c.close(); GLib.idle_add(lambda: (w.cache() if w.get_visible() and not t else w.montre(t), False)[1])
    threading.Thread(target=ecoute, daemon=True).start(); w.montre(q); Gtk.main()
    try: os.remove(PRISE)
    except OSError: pass
