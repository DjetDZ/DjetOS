"""L'économe, la fenêtre : combien de temps il reste, ce que ça coûte, et qui travaille."""
import datetime as D, math, os, re, subprocess, time
import djet_econome as E, djet_econome_garde as G
from djet_econome_garde import argent, duree, heure, rempli
from djet_fen import *
from djet_langue import date_dite, grand
from gi.repository import Gio, Pango
CSS5 = b""".djet button.mode { padding: 10px 12px; border-radius: 12px; background: rgba(255,255,255,.05); border: 2px solid transparent; box-shadow: none; } .djet button.mode:hover { background: rgba(255,255,255,.11); } .djet button.mode:checked { border-color: #4ade80; background: rgba(74,222,128,.10); } .djet .enorme { font-size: 32px; font-weight: bold; } .djet .vert { color: #4ade80; } .djet .orange { color: #fbbf24; } .djet .rouge { color: #fb7185; } .djet scale slider { background: #dfe6ff; } .djet scale value { color: #e6ebff; } .djet scale trough { background: rgba(255,255,255,.14); } .djet spinbutton, .djet spinbutton entry { font-size: 17px; }"""
MODES = {"auto": ("Tout seul", "Rien tant qu'il y a de la marge, puis des économies quand la batterie baisse."), "economie": ("Économies", "Tout de suite, même branché."), "equilibre": ("Normal", "Aucune économie, sauf si tu demandes de tenir."), "force": ("Pleine puissance", "Le PC va au plus vite, et chauffe plus.")}
def fr(x, n=1): return f"{x:.{n}f}".replace(".", ",") if E.monnaie() == "€" else f"{x:.{n}f}"
def tracer(f):
    d = Gtk.DrawingArea(); d.connect("draw", lambda w, cr: f(cr, w.get_allocated_width(), w.get_allocated_height())); return d
class Econome(Fen):
    def __init__(self, page=None):
        super().__init__("L'économe", 980, 690); z = Gdk.Display.get_default().get_monitor(0).get_workarea(); self.resize(min(980, z.width - 40), min(690, z.height - 60)); self.b.set_border_width(14); self.c = E.lire(); self.pile = E.batterie(); self.ici = self.liste(self.onglet("ici", "Maintenant"), 12); self.jours = self.liste(self.onglet("jours", "Mes journées"), 12); self.regl = self.liste(self.onglet("regl", "Réglages"), 10); [x.set_margin_end(12) for x in (self.ici, self.jours, self.regl)]; self.noms = None
        E.utile(self.c) and not G.previens() and subprocess.Popen(["djet-econome", "--garde"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); self.v = E.etat(); self.page_ici(); self.page_jours(); self.page_regl(); self.connect("map", lambda *_: page and self.p.set_visible_child_name(page)); self.tour = 0; GLib.timeout_add_seconds(4, self.vit)
    def vit(self):
        """les chiffres suivent, sans redessiner toute la fenêtre"""
        self.tour += 1; v = E.etat()
        if bool(v) != bool(self.v) or v and self.v and (v["branche"], v["niveau"]) != (self.v["branche"], self.v["niveau"]) or self.tour % 15 == 0: self.v = v; self.c = E.lire(); self.page_ici(); self.page_jours()
        else: self.v = v or self.v; self.chiffres()
        return True
    def change(self, **k): self.c = E.change(**k); G.previens(); GLib.timeout_add(1300, lambda: (setattr(self, "v", E.etat()), self.page_ici(), False)[2])
    def inter(self, z, t, d, actif, f): c = self.carte(z); v = V(2); v.set_valign(Gtk.Align.CENTER); v.add(self.lab(t)); d and v.add(self.lab(d, "petit")); c.pack_start(v, True, True, 0); s = Gtk.Switch(active=actif, valign=Gtk.Align.CENTER); s.get_accessible().set_name(tr(t)); s.connect("notify::active", lambda s, _p: f(s.get_active())); c.add(s); return s
    # --- maintenant
    def page_ici(self):
        z = self.ici; self.vide(z); self.pile = E.batterie(); h = Gtk.Box(spacing=22); z.add(h); self.cadran = tracer(self.dessine); self.cadran.set_size_request(168, 168); h.add(self.cadran); v = V(4); v.set_valign(Gtk.Align.CENTER); h.pack_start(v, True, True, 0); self.gros = self.lab("", "enorme", True); self.sous = self.lab("", None, True); self.petit = self.lab("", "petit", True); [v.add(x) for x in (self.gros, self.sous, self.petit)]; self.chiffres()
        if self.pile: self.tenir(z); self.modes(z)
        elif not self.c["suivre"]: self.commencer(z)
        n = self.v["niveau"] if self.v else 0
        if n:
            V_ = E.voulu(n, self.c); A = self.c["avant"]; F_ = [t for t, o in (("processeur au calme", V_["profil"] == "power-saver" and not self.v.get("jeu")), ("rangements en pause", V_["fond"]), ("écran baissé", A.get("lum")), ("écran à 60 images par seconde", "hz" in A), ("effets coupés", A.get("effets")), ("Bluetooth éteint, rien n'y était relié", A.get("bt"))) if o]; z.add(self.lab("Ce que je fais en ce moment", "section")); z.add(self.lab(grand(", ".join(tr(x) for x in F_)) + ".", None, True))
        self.travailleurs(z); z.show_all()
    def chiffres(self):
        b = self.pile = E.batterie(); br = E.branche(); v = self.v or {}; w, src = E.puissance({**self.c, "prise": ""}, b, br); w, src = (v.get("watts"), v.get("source")) if v and (src is None or self.c["prise"]) else (w, src)
        if b and b["pct"] is not None:
            self.gros.set_text(f"{round(b['pct'])} %"); r = v.get("reste") if not br else None; x = E.pleine(b, (E.limite() or {}).get("valeur", 100)) if br else None
            self.sous.set_text(rempli("Encore {d}, jusque vers {h}", d=duree(r), h=heure(time.time() + r)) if r else rempli("Pleine dans {d}", d=duree(x)) if x else tr("Je calcule combien de temps il reste…") if not br else tr("Branché, la charge s'arrête exprès pour ménager la batterie") if b["etat"] == "garde" else tr("Branché"))
        elif w: self.gros.set_text(rempli("{w} watts", w=round(w))); j = self.v and self.v["jours"].get(D.date.today().isoformat()) or {}; self.sous.set_text(rempli("Aujourd'hui : {k} kWh.", k=fr(j["kwh"], 2)).rstrip(".") + (" · " + argent(j["kwh"], self.c) if E.prix(self.c) else "") if j.get("kwh", 0) > .005 else "")
        else: self.gros.set_text(tr("Ce PC est branché en permanence")); self.sous.set_text(tr("Le premier relevé arrive dans une minute.") if self.c["suivre"] else "")
        D_ = {"batterie": "Mesuré par la batterie", "prise": "Mesuré par ta prise connectée", "compteur": "Mesuré par la carte mère, écran non compris", "processeur": "Estimé : le processeur est mesuré, le reste est une moyenne"}; self.petit.set_text(((rempli("{w} watts", w=fr(w)) + " · " if b else "") + tr(D_[src])) if w and src in D_ else ""); self.cadran.queue_draw()
    def dessine(self, cr, L, H):
        r = min(L, H) / 2 - 11; b = self.pile; br = E.branche(); w = (self.v or {}).get("watts"); p = b["pct"] / 100 if b and b["pct"] is not None else min(1, (w or 0) / 250); cr.translate(L / 2, H / 2); cr.set_line_width(14); cr.set_line_cap(1); cr.set_source_rgba(*teintes.rvb(1, 1, 1, .09)); cr.arc(0, 0, r, 0, 7); cr.stroke(); c = (.13, .83, .93) if not b else (.29, .87, .50) if p > .5 or br else (.98, .75, .14) if p > .2 else (.98, .44, .52); cr.set_source_rgb(*teintes.rvb(*c))
        if p > .005: cr.arc(0, 0, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * p); cr.stroke()
        l = (self.c["tenir"] - time.time()) if b and self.c["tenir"] > time.time() and not br else 0; v = (self.v or {}).get("reste")
        if l and v: a = -math.pi / 2 + 2 * math.pi * max(0, p - (p - .04) * l / v) if v > l else -math.pi / 2; cr.set_source_rgba(*teintes.rvb(1, 1, 1, .9)); cr.arc(r * math.cos(a), r * math.sin(a), 4, 0, 7); cr.fill()          # ce qu'il restera à l'heure dite
        cr.set_source_rgba(*teintes.rvb(.9, .92, 1, .95))
        if br or not b: P = ((3, -34), (-17, 5), (-3, 5), (-6, 34), (17, -7), (3, -7)); cr.move_to(*P[0]); [cr.line_to(*q) for q in P[1:]]; cr.close_path(); cr.set_line_width(4); cr.set_line_join(1); cr.stroke_preserve(); cr.fill()
        else: cr.set_line_width(4); cr.rectangle(-17, -26, 34, 56); cr.stroke(); cr.rectangle(-7, -35, 14, 6); cr.fill(); cr.rectangle(-11, 24 - 44 * p, 22, 44 * p); cr.fill()
    def tenir(self, z):
        c = self.carte(z); t = self.c["tenir"]; v = self.v or {}
        if t > time.time():
            r = v.get("reste"); ok = r and r > (t - time.time()) * .98; x = V(2); x.add(self.lab(rempli("Tenir jusqu'à {h}", h=heure(t)), None, True)); x.add(self.lab(tr("Commence dès que tu débranches.") if v.get("branche") else rempli("Ça tient, avec {d} d'avance.", d=duree(r - (t - time.time()))) if ok else rempli("À ce rythme, arrêt vers {h}. J'augmente les économies petit à petit.", h=heure(time.time() + r)) if r and v.get("niveau", 0) < E.MAX else rempli("Tout est déjà réduit, arrêt vers {h}. Branche le PC avant.", h=heure(time.time() + r)) if r else tr("Je calcule combien de temps il reste…"), "petit " + ("vert" if ok else "" if v.get("branche") or not r else "orange"), True)); c.pack_start(x, True, True, 0); self.bouton("Annuler", lambda: self.change(tenir=0), c); return
        x = V(2); x.add(self.lab("Tenir jusqu'à une heure précise")); x.add(self.lab("Je baisse juste ce qu'il faut, et je te préviens si ce n'est pas possible.", "petit")); c.pack_start(x, True, True, 0); d = D.datetime.now() + D.timedelta(hours=2, minutes=30); H = Gtk.SpinButton.new_with_range(0, 23, 1); M = Gtk.SpinButton.new_with_range(0, 55, 5); H.set_value(d.hour); M.set_value(d.minute // 5 * 5); f = Gtk.Box(spacing=6, valign=Gtk.Align.CENTER); f.set_direction(Gtk.TextDirection.LTR)
        for s, n in ((H, "Heure"), (M, "Minutes")): s.set_wrap(True); s.set_width_chars(2); s.get_accessible().set_name(tr(n)); s.connect("output", lambda s: (s.set_text(f"{s.get_value_as_int():02}"), True)[1])
        f.add(H); f.add(self.lab(":")); f.add(M); c.add(f); self.bouton("Tenir", lambda: self.change(tenir=E.vise(f"{H.get_value_as_int()}:{M.get_value_as_int():02}"), **({"mode": "auto"} if self.c["mode"] == "force" else {})), c, True)
    def modes(self, z):
        g = Gtk.Grid(column_spacing=8, column_homogeneous=True); z.add(g); prem = None
        for i, (k, (t, d)) in enumerate(MODES.items()): b = Gtk.RadioButton.new_from_widget(prem); prem = prem or b; b.set_mode(False); b.get_style_context().add_class("mode"); w = V(2); w.set_valign(Gtk.Align.START); w.add(self.lab(t)); w.add(self.lab(d, "petit")); b.add(w); b.set_active(k == self.c["mode"]); b.get_accessible().set_name(tr(t)); b.connect("toggled", lambda b, k=k: b.get_active() and k != self.c["mode"] and self.change(mode=k)); g.attach(b, i, 0, 1, 1)
    def commencer(self, z): c = self.carte(z); v = V(2); v.add(self.lab("Savoir ce que ce PC consomme")); v.add(self.lab("Je relève le compteur du processeur une fois par minute. Rien ne sort du PC.", "petit")); c.pack_start(v, True, True, 0); self.bouton("Commencer", self.compteur, c, True)
    def compteur(self):
        def fini(r, e):
            if r in (126, 127): return
            if r: self.dit(tr("Le processeur de ce PC n'a pas de compteur. Une prise connectée qui mesure le courant peut le remplacer : ajoute-la dans Le foyer, puis choisis-la dans les réglages.")); return
            self.change(suivre=True); self.v = None; subprocess.Popen(["djet-econome", "--garde"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.fond(lambda: subprocess.run(["pkexec", "/usr/local/bin/djet-admin", "compteur", "oui"], capture_output=True).returncode, fini)
    def appli(self, n):
        if self.noms is None:
            self.noms = {}
            for a in sorted(Gio.AppInfo.get_all(), key=lambda a: ((a.get_id() or "").lower() != os.path.basename((a.get_executable() or "").strip()).lower() + ".desktop", len(a.get_commandline() or ""))):
                x = os.path.basename((a.get_executable() or "").strip()); y = re.findall(r"[\w.+-]+", (a.get_commandline() or "")); a.should_show() and [self.noms.setdefault(k.lower(), a) for k in ([x] if x not in ("env", "sh", "bash", "flatpak", "python3") else []) + ([q for q in y if q.count(".") >= 2 or q.startswith("--command")] if x == "flatpak" else []) if k]
        k = n.lower(); a = self.noms.get(k) or self.noms.get(re.sub(r"[-.]?(bin|esr|real|stable|x86_64)$", "", k)); return (tr("Le système"), None) if n == "systeme" else (tr("Le bureau"), None) if n == "bureau" else (a.get_name(), a.get_icon()) if a else (n, None)
    def travailleurs(self, z):
        H = (self.v or {}).get("heure") or {}; T = sum(H.values())
        if T < 5: return
        z.add(self.lab("Ce qui a fait travailler le processeur depuis une heure", "section")); L = sorted(H.items(), key=lambda x: -x[1])[:6]; g = Gtk.Grid(row_spacing=7, column_spacing=12); z.add(g)
        for i, (n, s) in enumerate(L):
            if s / T < .02: break
            nom, ic = self.appli(n); im = Gtk.Image.new_from_gicon(ic or Gio.ThemedIcon.new("computer" if n in ("systeme", "bureau") else "application-x-executable"), Gtk.IconSize.LARGE_TOOLBAR); im.set_pixel_size(24); g.attach(im, 0, i, 1, 1); l = self.lab(nom, None, True); l.set_line_wrap(False); l.set_ellipsize(Pango.EllipsizeMode.END); l.set_width_chars(20); l.set_max_width_chars(20); g.attach(l, 1, i, 1, 1); p = s / T
            def barre(cr, W, h, p=p, max_=L[0][1] / T): rtl = self.get_direction() == Gtk.TextDirection.RTL; x = max(5, W * p / max_); cr.set_source_rgba(*teintes.rvb(.29, .87, .50, .75)); cr.rectangle(W - x if rtl else 0, h / 2 - 5, x, 10); cr.fill()
            d = tracer(barre); d.set_hexpand(True); d.set_size_request(-1, 18); g.attach(d, 2, i, 1, 1); g.attach(self.lab(f"{round(100 * p)} %", "petit", True, 1), 3, i, 1, 1)
    # --- les journées
    def page_jours(self):
        z = self.jours; self.vide(z); v = self.v or {}; J = v.get("jours") or E.jours(); M = v.get("mesures") or []; P = [m for m in M if m[2] is not None and m[0] > time.time() - 86400]
        if len(P) > 2: z.add(self.lab("La batterie depuis hier", "section")); d = tracer(lambda cr, L, H: self.niveau(cr, L, H, P)); d.set_size_request(-1, 165); z.add(d)
        L = [(D.date.today() - D.timedelta(days=i)) for i in range(13, -1, -1)]; K = [J.get(d.isoformat(), {}).get("kwh", 0) for d in L]
        if sum(K) > .005:
            z.add(self.lab("Chaque jour, en kWh", "section")); d = tracer(lambda cr, W, H: self.barres(cr, W, H, L, K)); d.set_size_request(-1, 150); z.add(d); n = sum(1 for x in K[:-1] if x > .005); m = sum(K[:-1]) / n if n else 0
            if n >= 2: an = m * 365 * n / len([1 for d in L[:-1] if d.isoformat() >= min(J)]); z.add(self.lab(rempli("En moyenne {k} kWh les jours où il sert. À ce rythme, environ {a} kWh par an", k=fr(m, 2), a=round(an)) + (f", {argent(an, self.c)}" if E.prix(self.c) else "") + ".", None, True))
        else: z.add(self.lab("Rien à montrer pour l'instant. Reviens demain : une journée suffit."))
        b = self.pile
        if b and b["sante"]:
            z.add(self.lab("La santé de la batterie", "section")); s = b["sante"]; z.add(self.lab(rempli("Elle garde {s} % de sa capacité d'origine", s=s) + (", " + rempli("après {n} charges complètes", n=b["cycles"]) if b["cycles"] else "") + ". " + tr("Comme neuve." if s >= 90 else "C'est une usure normale." if s >= 70 else "Elle tient nettement moins longtemps qu'au début." if s >= 50 else "Elle est en fin de vie : une neuve changerait tout."), "" if s >= 70 else "orange", True))
        N = [x for x in v.get("veilles") or [] if not x.get("branche") and x.get("duree", 0) > 3600]
        if N:
            z.add(self.lab("Ce que la veille a pris", "section"))
            for x in N[:-6:-1]: z.add(self.lab(grand(date_dite(D.date.fromtimestamp(x["t"]))) + " : " + rempli("{d} de veille, {p} % de batterie", d=duree(x["duree"]), p=fr(max(0, x["perdu"]))), None, True))
            y = sum(max(0, x["perdu"]) for x in N) / sum(x["duree"] for x in N) * 3600
            if y > 1.2: z.add(self.lab("C'est beaucoup pour une veille. Pour une nuit entière, éteins plutôt le PC.", "orange"))
        z.show_all()
    def niveau(self, cr, L, H, P):
        t1 = time.time(); t0 = t1 - 86400; H -= 16; X = lambda t: (t - t0) / 86400 * L; Y = lambda p: 24 + (H - 24) * (1 - p / 100); cr.set_font_size(10)
        for p in (0, 50, 100): cr.set_source_rgba(*teintes.rvb(1, 1, 1, .12)); cr.set_line_width(1); cr.move_to(0, Y(p)); cr.line_to(L, Y(p)); cr.stroke(); cr.set_source_rgba(*teintes.rvb(.9, .92, 1, .6)); cr.move_to(2, Y(p) + (11 if p else -3)); cr.show_text(f"{p} %")
        d = D.datetime.fromtimestamp(t0).replace(minute=0, second=0, microsecond=0)
        for i in range(1, 25):
            q = d + D.timedelta(hours=i)
            if q.hour % 6 == 0: x = X(q.timestamp()); cr.set_source_rgba(*teintes.rvb(.9, .92, 1, .6)); cr.move_to(x - 13, H + 13); cr.show_text(q.strftime("%H:%M")); cr.set_source_rgba(*teintes.rvb(1, 1, 1, .10)); cr.move_to(x, 24); cr.line_to(x, H); cr.stroke()
        for a, b in zip(P, P[1:]):
            vide = b[0] - a[0] > 1500; c = (.13, .83, .93) if b[1] else (.29, .87, .50); xa, xb = X(a[0]), X(b[0])
            if not vide: cr.set_source_rgba(*teintes.rvb(*c, .20)); cr.move_to(xa, Y(a[2])); cr.line_to(xb, Y(b[2])); cr.line_to(xb, H); cr.line_to(xa, H); cr.close_path(); cr.fill()
            cr.set_source_rgba(*teintes.rvb(*c, .35 if vide else 1)); cr.set_dash([3, 4] if vide else []); cr.set_line_width(2.4); cr.move_to(xa, Y(a[2])); cr.line_to(xb, Y(b[2])); cr.stroke()
        cr.set_dash([]); x = L - sum(cr.text_extents(tr(t)).x_advance + 32 for t in ("Sur batterie", "Branché")) + 12
        for c, t in (((.29, .87, .50), tr("Sur batterie")), ((.13, .83, .93), tr("Branché"))): cr.set_source_rgb(*teintes.rvb(*c)); cr.rectangle(x, 3, 9, 9); cr.fill(); cr.set_source_rgba(*teintes.rvb(.9, .92, 1, .8)); cr.move_to(x + 13, 11); cr.show_text(t); x += cr.text_extents(t).x_advance + 32
    def barres(self, cr, W, H, L, K):
        e = W / len(L); l = min(38, e * .62); h = H - 34; m = max(K) or 1; cr.set_font_size(10)
        for i, (d, k) in enumerate(zip(L, K)):
            x = i * e + (e - l) / 2; y = h * k / m; cr.set_source_rgba(.29, .87, .50, 1 if d == D.date.today() else .6); cr.rectangle(x, 18 + h - y, l, y); cr.fill(); cr.set_source_rgba(*teintes.rvb(.9, .92, 1, .75))
            for t, Y in ((f"{d.day}/{d.month}", H - 3), (fr(k, 2) if k >= .005 else "", 14 + h - y)): q = cr.text_extents(t); cr.move_to(x + (l - q.width) / 2, Y); cr.show_text(t)
    # --- les réglages
    def page_regl(self):
        z = self.regl; self.vide(z); c = self.c; l = E.limite() if self.pile else None
        if self.pile:
            z.add(self.lab("Ménager la batterie", "section"))
            if l:
                def pose(oui):
                    if self.sourd: return
                    def fini(r, e):
                        if r: self.sourd = True; s.set_active(not oui); self.sourd = False; r not in (126, 127) and self.dit(tr("Ce PC a refusé le réglage."))
                    self.fond(lambda: subprocess.run(["pkexec", "/usr/local/bin/djet-admin", "charge", "80" if oui else "100"], capture_output=True).returncode, fini)
                self.sourd = False; s = self.inter(z, "Arrêter la charge à 80 %", "Une batterie toujours pleine s'use plus vite. Bien si le PC reste souvent branché.", l["valeur"] < 100, pose)
            else: z.add(self.lab("Ce PC ne sait pas arrêter la charge avant 100 %.", "petit"))
            z.add(self.lab("Quand « Tout seul » économise", "section"))
            for k, t in (("bas", "Un peu, sous"), ("tres_bas", "Plus fort, sous")): h = self.carte(z); h.pack_start(self.lab(t), True, True, 0); a = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 5, 90, 5); a.set_value(c[k]); a.set_size_request(260, -1); a.set_value_pos(Gtk.PositionType.RIGHT); a.connect("format-value", lambda _a, v: f"{round(v)} %"); a.get_accessible().set_name(tr(t)); a.connect("value-changed", lambda a, k=k: self.attends(k, int(a.get_value()))); h.add(a)
            for k, t, d in (("luminosite", "Baisser la luminosité", "Si tu la changes toi-même, je n'y touche plus."), ("frequence", "Écran à 60 images par seconde", "Seulement si l'écran du PC va plus vite."), ("effets", "Couper les effets du bureau", ""), ("bluetooth", "Éteindre le Bluetooth inutilisé", ""), ("gourmands", "Me dire quel logiciel vide la batterie", "")): self.inter(z, t, d, c[k], lambda v, k=k: self.change(**{k: v}))
        self.sommeil(z); z.add(self.lab("Les chiffres", "section")); h = self.carte(z); v = V(2); v.add(self.lab("Prix d'un kWh")); v.add(self.lab("Il est écrit sur ta facture d'électricité.", "petit")); h.pack_start(v, True, True, 0); p = Gtk.SpinButton.new_with_range(0, 1000, .01); p.set_digits(4 if (E.prix(c) or 0) < 1 else 2); p.set_value(E.prix(c) or 0); p.set_valign(Gtk.Align.CENTER); p.get_accessible().set_name(tr("Prix d'un kWh")); p.connect("value-changed", lambda p: self.attends("prix", round(p.get_value(), 4))); h.add(p); h.add(self.lab(E.monnaie(), None, True)); self.prises(z)
        if not self.pile: self.inter(z, "Savoir ce que ce PC consomme", "Je relève le compteur du processeur une fois par minute. Rien ne sort du PC.", c["suivre"], lambda v: self.compteur() if v else (self.change(suivre=False), subprocess.Popen(["pkexec", "/usr/local/bin/djet-admin", "compteur", "non"])))
        z.show_all()
    def attends(self, k, v):
        """un curseur qu'on glisse n'écrit qu'une fois lâché"""
        T = self.__dict__.setdefault("minuteurs", {}); k in T and GLib.source_remove(T.pop(k)); T[k] = GLib.timeout_add(500, lambda: (T.pop(k, None), self.change(**{k: v}), False)[2])
    XF = "/xfce4-power-manager/"
    def sommeil(self, z):
        L = lambda k: int(x) if (x := (E._cmd("xfconf-query", "-c", "xfce4-power-manager", "-p", self.XF + k) or "").strip()).isdigit() else None
        def pose(k, v, *plus): [E._cmd("xfconf-query", "-c", "xfce4-power-manager", "-p", self.XF + a, "-n", "-t", t, "-s", str(b)) for a, t, b in ((k, "uint", v), *plus)]
        # « jamais » est la valeur d'origine : 14 dans la version 4.18, 0 dans la 4.20. On enlève donc le réglage au lieu de l'écrire
        z.add(self.lab("Quand je ne touche plus au PC", "section")); g = Gtk.Grid(row_spacing=8, column_spacing=14); c = self.carte(z); c.pack_start(g, True, True, 0); Q = (["battery"] if self.pile else []) + ["ac"]
        for i, q in enumerate(Q): len(Q) > 1 and g.attach(self.lab("Sur batterie" if q == "battery" else "Branché", "petit"), i + 1, 0, 1, 1)
        for j, (t, T, D_) in enumerate((("L'écran s'éteint après", "dpms-on-{}-off", {"battery": 10, "ac": 15}), ("Le PC se met en veille après", "inactivity-on-{}", {"battery": 0, "ac": 0}))):
            x = self.lab(t); x.set_hexpand(True); g.attach(x, 0, j + 1, 1, 1)
            for i, q in enumerate(Q):
                a = L(T.format(q)); a = D_[q] if a is None or j and a == 14 else a; jamais = 0; m = Gtk.ComboBoxText(); [m.append(str(n), rempli("{m} min", m=n) if n != jamais else tr("Jamais")) for n in sorted({5, 10, 15, 20, 30, 60, a} - {0, 14}) + [jamais]]; m.set_active_id(str(a)); m.get_accessible().set_name(tr(t)); g.attach(m, i + 1, j + 1, 1, 1)
                m.connect("changed", lambda m, q=q, j=j, T=T: E._cmd("xfconf-query", "-c", "xfce4-power-manager", "-p", self.XF + T.format(q), "-r") if j and m.get_active_id() == "0" else pose(T.format(q), int(m.get_active_id()), *(((f"dpms-on-{q}-sleep", "uint", max(0, int(m.get_active_id()) - 1)), ("dpms-enabled", "bool", "true")) if j == 0 else ((f"inactivity-sleep-mode-on-{q}", "uint", 1),))))
    def prises(self, z):
        """une prise du foyer qui mesure le courant de ce PC"""
        try: import djet_foyer as F; L = [(f"{a['lien']}|{a['n']}", a["nom"]) for a in F.connus() if a.get("watts") is not None]
        except Exception: L = []
        if self.c["prise"] and self.c["prise"] not in [k for k, _ in L]: L.append((self.c["prise"], self.c["prise"].split("|")[0]))
        if not L: return
        h = self.carte(z); v = V(2); v.add(self.lab("Prise connectée qui alimente ce PC")); v.add(self.lab("Sa mesure remplace mon estimation.", "petit")); h.pack_start(v, True, True, 0); m = Gtk.ComboBoxText(valign=Gtk.Align.CENTER); m.append("", tr("Aucune")); [m.append(k, n) for k, n in L]; m.set_active_id(self.c["prise"]); m.get_accessible().set_name(tr("Prise connectée qui alimente ce PC")); m.connect("changed", lambda m: self.change(prise=m.get_active_id() or "", suivre=True)); h.add(m)
