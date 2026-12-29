"""L'atlas, la fenêtre."""
import math, os, subprocess, urllib.parse
from collections import OrderedDict
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
import djet_atlas as A, djet_carte as K, djet_lieux as X
from djet_langue import tr, CODE, LD
MONDE = A.P + "/monde.map"; MARQUES = {"rue": "🛣", "city": "🏙", "town": "🏘", "village": "🏘", "hamlet": "🏠", "suburb": "🏘", "neighbourhood": "🏘", "locality": "📍", "island": "🏝"}
MODES = (("auto", "🚗", "En voiture"), ("velo", "🚲", "À vélo"), ("pied", "🚶", "À pied"))
FLECHES = {"départ": "🚩", "arrivée": "🏁", "gauche": "⬅", "droite": "➡", "légère gauche": "↖", "légère droite": "↗", "serré gauche": "↙", "serré droite": "↘", "rester gauche": "↖", "rester droite": "↗", "demi-tour": "↩", "sortie": "↗", "rond-point": "🔄", "tout droit": "⬆"}
PHRASES = {"départ": "Pars", "arrivée": "Tu es arrivé", "gauche": "Tourne à gauche", "droite": "Tourne à droite", "légère gauche": "Va légèrement à gauche", "légère droite": "Va légèrement à droite", "serré gauche": "Tourne serré à gauche", "serré droite": "Tourne serré à droite", "rester gauche": "Reste à gauche", "rester droite": "Reste à droite", "demi-tour": "Fais demi-tour", "sortie": "Prends la sortie", "rond-point": "Au rond-point, prends la sortie {0}", "tout droit": "Continue tout droit"}
ERREURS = {"reseau": "Le téléchargement n'a pas abouti. Vérifie Internet, puis réessaie : il reprendra où il s'est arrêté.", "place": "Il n'y a pas assez de place sur le disque.", "arret": "Arrêté. Le téléchargement reprendra où il en était.", "carte": "Ce fichier de carte est abîmé. Réessaie.", "chemin": "Aucun chemin trouvé entre ces deux endroits.", "donnees": "Les données d'itinéraire sont trop anciennes ou abîmées. Télécharge-les à nouveau.", "trop": "Ce trajet est trop long pour ce PC.", "moteur": "Le calcul d'itinéraire n'a pas démarré.", "gpx": "Ce fichier ne contient pas de trajet.", "java": "Il manque un composant pour calculer les itinéraires."}
REGIONS = {"franche-comte": "Franche-Comté", "rhone-alpes": "Rhône-Alpes", "ile-de-france": "Île-de-France", "pays-de-la-loire": "Pays de la Loire", "provence-alpes-cote-d-azur": "Provence-Alpes-Côte d’Azur", "midi-pyrenees": "Midi-Pyrénées", "champagne-ardenne": "Champagne-Ardenne", "languedoc-roussillon": "Languedoc-Roussillon", "nord-pas-de-calais": "Nord-Pas-de-Calais", "poitou-charentes": "Poitou-Charentes", "basse-normandie": "Basse-Normandie", "haute-normandie": "Haute-Normandie", "reunion": "La Réunion", "baden-wuerttemberg": "Baden-Württemberg", "thueringen": "Thüringen", "mecklenburg-vorpommern": "Mecklenburg-Vorpommern", "nordrhein-westfalen": "Nordrhein-Westfalen", "rheinland-pfalz": "Rheinland-Pfalz", "sachsen-anhalt": "Sachsen-Anhalt", "schleswig-holstein": "Schleswig-Holstein"}
def metres(m): v = lambda x: x if LD == "en" else x.replace(".", ","); return f"{round(m / 10) * 10} m" if m < 995 else v(f"{m / 1000:.1f}".replace(".0", "")) + " km" if m < 99500 else f"{round(m / 1000)} km"
def duree(s): m = max(1, round(s / 60)); return f"{m} min" if m < 60 else f"{m // 60} h {m % 60:02}"
def region(c):
    """le nom d'une carte : pays traduit, ou région telle quelle"""
    n = c[0].split("/")[-1]; k = c[6] if len(c) > 6 else ""; return X.pays(k, CODE) if k else REGIONS.get(n) or n.replace("-", " ").title()
def parent(c):
    """le pays d'une région"""
    p = c[0].split("/")[:-1]; D = {x[0]: x for x in A.catalogue()}
    return " · ".join(region(D.get("/".join(p[:i + 1]), ("/".join(p[:i + 1]), 0))) for i in range(1, len(p)))
def principal(a):
    pool = ProcessPoolExecutor(max(1, min(4, (os.cpu_count() or 2) - 1)), mp_context=get_context("spawn")); pool.submit(int, 0)
    from djet_fen import Fen, Gtk, Gdk, GLib, V, ouvrir
    import gi, cairo
    gi.require_version("PangoCairo", "1.0"); from gi.repository import Pango, PangoCairo
    class Vue(Gtk.DrawingArea):
        """la carte ; le centre est en fractions du monde, un carré de 512 points par tuile"""
        def __init__(self, f):
            super().__init__(can_focus=True); self.f = f; c = A.conf(); v = c.get("vue") or [46.6, 2.5, 5]; self.z = v[2]; self.centre(v[0], v[1], v[2], False); self.nuit = bool(c.get("nuit")); self.cache = OrderedDict(); self.att = {}; self.places = None; self.textes = OrderedDict(); self.trajet = None; self.points = []; self.pris = None; self.vise = None; self.F = []; self.recharge()
            self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK | Gdk.EventMask.KEY_PRESS_MASK); self.cum = 0
            for n, g in (("draw", self.dessin), ("button-press-event", self.appuie), ("button-release-event", self.lache), ("motion-notify-event", self.bouge), ("scroll-event", self.roule), ("key-press-event", self.touche)): self.connect(n, g)
            self.get_accessible().set_name(tr("Carte"))
        def recharge(self):
            self.F = (MONDE, *A.installees()); self.boites = []
            for f in self.F[1:]:
                try: self.boites.append(K.Carte(f).boite)
                except (OSError, ValueError, IndexError): pass
            self.cache.clear(); self.places = None; self.queue_draw()
        def centre(self, la, lo, z=None, dessine=True):
            if z: self.z = max(2, min(19, z))
            x, y = K.tuile(la, lo, 0); self.x, self.y = x, y; dessine and self.queue_draw()
        def ici(self): return K.coin(self.x, self.y, 0)
        def monde(self): return 512 * 2 ** (self.z - 1)
        def geo(self, px, py): m = self.monde(); w, h = self.get_allocated_width(), self.get_allocated_height(); return K.coin((self.x + (px - w / 2) / m) % 1, min(1, max(0, self.y + (py - h / 2) / m)), 0)
        def ecran(self, la, lo): m = self.monde(); x, y = K.tuile(la, lo, 0); return (x - self.x) * m + self.get_allocated_width() / 2, (y - self.y) * m + self.get_allocated_height() / 2
        def cadre(self, pts):
            """montre tous ces points"""
            T = [K.tuile(a, o, 0) for a, o in pts]; x0, x1, y0, y1 = min(t[0] for t in T), max(t[0] for t in T), min(t[1] for t in T), max(t[1] for t in T); w, h = max(200, self.get_allocated_width() - 90), max(200, self.get_allocated_height() - 90); z = 17
            while z > 2 and ((x1 - x0) * 256 * 2 ** z > w or (y1 - y0) * 256 * 2 ** z > h): z -= 1
            self.x, self.y, self.z = (x0 + x1) / 2, (y0 + y1) / 2, z; self.queue_draw()
        def zoome(self, d, px=None, py=None):
            z = max(2, min(19, self.z + d)); w, h = self.get_allocated_width(), self.get_allocated_height(); px = w / 2 if px is None else px; py = h / 2 if py is None else py
            if z != self.z: m = self.monde(); gx, gy = self.x + (px - w / 2) / m, self.y + (py - h / 2) / m; self.z = z; m = self.monde(); self.x, self.y = gx - (px - w / 2) / m, gy - (py - h / 2) / m; self.borne(); self.queue_draw()
        def borne(self): self.x %= 1; self.y = min(1, max(0, self.y))
        def appuie(self, _, e):
            self.grab_focus()
            if e.button == 1 and e.type == Gdk.EventType._2BUTTON_PRESS: self.zoome(1, e.x, e.y); self.pris = None
            elif e.button == 1: self.pris = (e.x, e.y, self.x, self.y, False)
            elif e.button == 3: self.f.touche_carte(*self.geo(e.x, e.y))
        def bouge(self, _, e):
            if not self.pris: return
            a, b, x, y, g = self.pris
            if g or math.hypot(e.x - a, e.y - b) > 5: m = self.monde(); self.x, self.y = x - (e.x - a) / m, y - (e.y - b) / m; self.borne(); self.pris = (a, b, x, y, True); self.queue_draw()
        def lache(self, _, e):
            p, self.pris = self.pris, None
            if p and not p[4]: self.f.touche_carte(*self.geo(e.x, e.y))
        def roule(self, _, e):
            if e.direction == Gdk.ScrollDirection.SMOOTH:
                self.cum += -e.delta_y
                if abs(self.cum) < 1: return True
                d = 1 if self.cum > 0 else -1; self.cum = 0
            else: d = {Gdk.ScrollDirection.UP: 1, Gdk.ScrollDirection.DOWN: -1}.get(e.direction, 0)
            d and self.zoome(d, e.x, e.y); return True
        def touche(self, _, e):
            k = Gdk.keyval_name(e.keyval); p = 120 / self.monde(); D = {"Left": (-p, 0), "Right": (p, 0), "Up": (0, -p), "Down": (0, p)}
            if k in D: self.x += D[k][0]; self.y += D[k][1]; self.borne(); self.queue_draw()
            elif k in ("plus", "KP_Add", "equal"): self.zoome(1)
            elif k in ("minus", "KP_Subtract"): self.zoome(-1)
            elif k in ("Return", "KP_Enter"): self.f.touche_carte(*self.ici())
            else: return False
            return True
        def demande(self, q):
            if q in self.att or len(self.att) > 40: return
            F = self.F; self.att[q] = 1
            def fini(t):
                try: r = t.result()
                except Exception: r = None
                GLib.idle_add(lambda: (self.recu(q, r, F), False)[1])
            try: pool.submit(K.carre, (F, *q[:4], CODE)).add_done_callback(fini)
            except RuntimeError: pass
        def recu(self, q, r, F):
            self.att.pop(q, None)
            if F is not self.F: self.queue_draw(); return
            if r: b = bytearray(r[0]); self.cache[q] = (cairo.ImageSurface.create_for_data(b, cairo.FORMAT_RGB24, 512, 512), r[1], b)
            while len(self.cache) > 110: self.cache.popitem(last=False)
            self.queue_draw()
        def dessin(self, _, g):
            w, h = self.get_allocated_width(), self.get_allocated_height(); P = K.NUIT if self.nuit else K.JOUR; g.set_source_rgb(*K.teinte(P["mer"])); g.paint(); m = self.monde(); n = 1 << (self.z - 1); ox, oy = round(self.x * m - w / 2), round(self.y * m - h / 2); vus = []; manque = []
            for Y in range(max(0, oy // 512), min(n - 1, (oy + h) // 512) + 1):
                for Xt in range(ox // 512, (ox + w) // 512 + 1):
                    q = (Xt % n, Y, self.z, self.nuit); t = self.cache.get(q); px, py = Xt * 512 - ox, Y * 512 - oy
                    if t: self.cache.move_to_end(q); g.set_source_surface(t[0], px, py); g.rectangle(px, py, 512, 512); g.fill(); vus.append((q, Xt))
                    else: manque.append((math.hypot(px + 256 - w / 2, py + 256 - h / 2), q)); self.secours(g, q, px, py)
            actuels = {q for _, q in manque}
            for q in [q for q in self.att if q not in actuels and q[2:] != (self.z, self.nuit)]: self.att.pop(q)
            for _, q in sorted(manque): self.demande(q)
            self.trajet and self.ligne(g, P); self.etiquettes(g, vus, ox, oy, P, w, h); self.epingles(g, P); self.echelle(g, w, h, P)
            la, lo = self.ici(); nu = self.z >= 9 and not any(b[0] <= la <= b[2] and b[1] <= lo <= b[3] for b in self.boites)
            if nu != self.f.nu.get_visible(): GLib.idle_add(lambda: (self.f.nu.set_visible(nu), False)[1])
            if self.trajet and self.trajet.metres and self.vise: self.rond(g, *self.ecran(*self.vise), 8, P["route"])
        def secours(self, g, q, px, py):
            """en attendant : un carré plus large agrandi, ou les plus petits réduits"""
            for d in range(1, 5):
                t = self.cache.get((q[0] >> d, q[1] >> d, q[2] - d, q[3]))
                if t: e = 1 << d; g.save(); g.rectangle(px, py, 512, 512); g.clip(); g.translate(px - (q[0] % e) * 512, py - (q[1] % e) * 512); g.scale(e, e); g.set_source_surface(t[0], 0, 0); g.get_source().set_filter(cairo.FILTER_BILINEAR); g.paint(); g.restore(); return
            for i in (0, 1):
                for j in (0, 1):
                    t = self.cache.get((q[0] * 2 + i, q[1] * 2 + j, q[2] + 1, q[3]))
                    if t: g.save(); g.translate(px + i * 256, py + j * 256); g.scale(.5, .5); g.set_source_surface(t[0], 0, 0); g.rectangle(0, 0, 512, 512); g.fill(); g.restore()
        def texte(self, t, taille, gras=False, ital=False, large=0):
            k = (t, round(taille * 2), gras, ital, large); l = self.textes.get(k)
            if not l:
                l = self.create_pango_layout(t); d = Pango.FontDescription("Noto Sans"); d.set_absolute_size(taille * 1.28 * Pango.SCALE); gras and d.set_weight(Pango.Weight.SEMIBOLD); ital and d.set_style(Pango.Style.ITALIC); l.set_font_description(d); l.set_alignment(Pango.Alignment.CENTER)
                if large: l.set_width(large * Pango.SCALE); l.set_wrap(Pango.WrapMode.WORD)
                e = l.get_pixel_size(); l = self.textes[k] = (l, e[0], e[1])
                if len(self.textes) > 3000: self.textes.popitem(last=False)
            return l
        def pose(self, vus):
            """choisit les étiquettes qui tiennent sans se toucher, les plus importantes d'abord"""
            L = []; cases = {}; deja = {}
            def libre(b):
                C = [(i, j) for i in range(int(b[0] // 100), int(b[2] // 100) + 1) for j in range(int(b[1] // 60), int(b[3] // 60) + 1)]
                if any(b[0] < o[2] and b[2] > o[0] and b[1] < o[3] and b[3] > o[1] for c in C for o in cases.get(c, ())): return False
                [cases.setdefault(c, []).append(b) for c in C]; return True
            for e in sorted(((p, ge, t, x + Xt * 512, y + q[1] * 512, ta, an, lo) for q, Xt in vus for p, ge, t, x, y, ta, an, lo in self.cache[q][1]), key=lambda e: (e[0], -e[7])):
                p, ge, t, x, y, ta, an, lo = e
                if ge in ("rue", "ref", "riviere"):
                    if any(math.hypot(x - a, y - b) < (260 if ge == "rue" else 190) for a, b in deja.get(t, ())): continue
                if ge == "point": ic, _, n = t.partition("\0"); l = self.texte(ic, 11.5); l2 = self.texte(n, ta, False, False, 110) if n else None; bw = max(l[1], min(110, l2[1]) if l2 else 0) / 2 + 2; b = (x - bw, y - l[2] / 2, x + bw, y + l[2] / 2 + (l2[2] if l2 else 0)); o = (l, l2)
                elif ge == "ref": o = self.texte(t, ta, True); b = (x - o[1] / 2 - 6, y - o[2] / 2 - 3, x + o[1] / 2 + 6, y + o[2] / 2 + 3)
                elif ge in ("rue", "riviere"):
                    o = self.texte(t, ta, False, ge == "riviere")
                    if o[1] > lo * .92: continue
                    c, s = abs(math.cos(an)), abs(math.sin(an)); bx, by = (o[1] * c + o[2] * s) / 2 + 2, (o[1] * s + o[2] * c) / 2 + 1; b = (x - bx, y - by, x + bx, y + by)
                else: o = self.texte(t, ta, ge == "lieu", ge == "eau", 130 if ge in ("aire", "eau") else 0); W_ = min(o[1], 130) if ge in ("aire", "eau") else o[1]; b = (x - W_ / 2 - 3, y - o[2] / 2 - 2, x + W_ / 2 + 3, y + o[2] / 2 + 2)
                if libre(b): deja.setdefault(t, []).append((x, y)); L.append((ge, o, x, y, an, b))
            return L
        def etiquettes(self, g, vus, ox, oy, P, w, h):
            k = (self.z, self.nuit, frozenset(vus))
            if not self.places or self.places[0] != k: self.places = (k, self.pose(vus))
            tx, ha, ri = K.teinte(P["texte"]), K.teinte(P["halo"]), K.teinte(P["rivt"]); g.set_line_join(cairo.LINE_JOIN_ROUND)
            def ecrit(o, x, y, c, an=0, halo=2.6, large=0):
                l, a, b = o; g.save(); g.translate(x, y); an and g.rotate(an); g.move_to(-(large or a) / 2, -b / 2)
                if halo: PangoCairo.layout_path(g, l); g.set_source_rgba(*ha, .88); g.set_line_width(halo); g.stroke(); g.move_to(-(large or a) / 2, -b / 2)
                g.set_source_rgb(*c); PangoCairo.show_layout(g, l); g.restore()
            for ge, o, x, y, an, b in self.places[1]:
                x -= ox; y -= oy
                if x < -200 or y < -60 or x > w + 200 or y > h + 60: continue
                if ge == "point": ecrit(o[0], x, y, tx, 0, 0); o[1] and ecrit(o[1], x, y + o[0][2] / 2 + o[1][2] / 2 - 2, tx, 0, 2.4, 110)
                elif ge == "ref": bw, bh = o[1] / 2 + 5, o[2] / 2 + 1; self.boite(g, x - bw, y - bh, 2 * bw, 2 * bh, 4); g.set_source_rgb(*K.teinte("#3454b4" if not self.nuit else "#28357a")); g.fill(); ecrit(o, x, y, (1, 1, 1), 0, 0)
                elif ge == "lieu": ecrit(o, x, y, tx, 0, 3.4)
                elif ge in ("eau", "riviere"): ecrit(o, x, y, ri, an, 2.2, 130 if ge == "eau" else 0)
                elif ge == "num": ecrit(o, x, y, tx, 0, 0)
                else: ecrit(o, x, y, tx, an, 2.6, 130 if ge == "aire" else 0)
        def boite(self, g, x, y, w, h, r): p = math.pi / 2; g.new_path(); g.arc(x + w - r, y + r, r, -p, 0); g.arc(x + w - r, y + h - r, r, 0, p); g.arc(x + r, y + h - r, r, p, 2 * p); g.arc(x + r, y + r, r, 2 * p, 3 * p); g.close_path()
        def rond(self, g, x, y, r, c): g.new_path(); g.arc(x, y, r + 3, 0, 7); g.set_source_rgb(1, 1, 1); g.fill(); g.arc(x, y, r, 0, 7); g.set_source_rgb(*K.teinte(c)); g.fill()
        def ligne(self, g, P):
            T = self.trajet
            if not hasattr(T, "proj"): T.proj = [K.tuile(a, o, 0) for a, o in T.pts]
            m = self.monde(); w, h = self.get_allocated_width() / 2, self.get_allocated_height() / 2; g.new_path(); d = None
            for i, (x, y) in enumerate(T.proj):
                a, b = (x - self.x) * m + w, (y - self.y) * m + h
                if d is None: g.move_to(a, b); d = (a, b)
                elif abs(a - d[0]) + abs(b - d[1]) > 2 or i == len(T.proj) - 1: g.line_to(a, b); d = (a, b)
            g.set_line_cap(cairo.LINE_CAP_ROUND); g.set_line_join(cairo.LINE_JOIN_ROUND); g.set_source_rgba(1, 1, 1, .9) if not self.nuit else g.set_source_rgba(0, 0, 0, .7); g.set_line_width(10); g.stroke_preserve(); g.set_source_rgb(*K.teinte(P["route"])); g.set_line_width(5.5); g.stroke()
        def epingles(self, g, P):
            for la, lo, t, c in self.points:
                x, y = self.ecran(la, lo); g.new_path(); g.arc(x, y - 24, 12, math.pi * .85, math.pi * .15); g.line_to(x, y); g.close_path(); g.set_source_rgb(*K.teinte(c)); g.fill_preserve(); g.set_source_rgb(1, 1, 1); g.set_line_width(2); g.stroke(); l = self.texte(t, 9.5, True); g.move_to(x - l[1] / 2, y - 24 - l[2] / 2); g.set_source_rgb(1, 1, 1); PangoCairo.show_layout(g, l[0])
        def echelle(self, g, w, h, P):
            la = self.ici()[0]; mpp = 40075016 * math.cos(math.radians(la)) / self.monde(); v = 110 * mpp; n = 10 ** math.floor(math.log10(v)); d = next(k * n for k in (5, 2, 1) if k * n <= v); L = d / mpp; g.set_line_cap(cairo.LINE_CAP_BUTT); f1 = self.texte(metres(d), 9)[1]; f2 = self.texte("© OpenStreetMap", 9)[1]
            for x, a in ((6, L + f1 + 24), (w - f2 - 16, f2 + 10)): self.boite(g, x, h - 28, a, 22, 6); g.set_source_rgba(*K.teinte(P["fond"]), .82); g.fill()
            for c, e in ((P["halo"], 5), (P["texte"], 2)): g.set_source_rgb(*K.teinte(c)); g.set_line_width(e); g.move_to(14, h - 20); g.line_to(14, h - 14); g.line_to(14 + L, h - 14); g.line_to(14 + L, h - 20); g.stroke()
            for t, x in ((metres(d), 20 + L), ("© OpenStreetMap", w - f2 - 11)):
                l = self.texte(t, 9); g.move_to(x, h - 26); PangoCairo.layout_path(g, l[0]); g.set_source_rgba(*K.teinte(P["halo"]), .9); g.set_line_width(3); g.stroke(); g.move_to(x, h - 26); g.set_source_rgb(*K.teinte(P["texte"])); PangoCairo.show_layout(g, l[0])
    class Atlas(Fen):
        def __init__(self, a):
            super().__init__("L'atlas", 1080, 700); self.b.set_border_width(0); self.R = A.Routeur(); self.fixe = {}; self.bouts = {"de": None, "a": None}; self.mode = A.conf().get("mode", "auto"); self.autre = 0; self.trav = None; self.num = 0; h = Gtk.Box(); self.b.pack_start(h, True, True, 0); g = self.g = V(10); g.set_border_width(14); g.set_size_request(350, -1); h.pack_start(g, False, False, 0)
            self.p = Gtk.Stack(); s = Gtk.StackSwitcher(stack=self.p, halign=Gtk.Align.CENTER); g.add(s); g.pack_start(self.p, True, True, 0); self.pc = V(10); self.pi = V(10); self.pm = V(10); [self.p.add_titled(w, n, tr(t)) for w, n, t in ((self.pc, "chercher", "Chercher"), (self.pi, "itineraire", "Itinéraire"), (self.pm, "cartes", "Mes cartes"))]
            o = Gtk.Overlay(); h.pack_start(o, True, True, 0); self.v = Vue(self); self.v.set_hexpand(True); o.add(self.v); z = V(6); z.set_halign(Gtk.Align.END); z.set_valign(Gtk.Align.START); z.set_margin_top(12); z.set_margin_end(12); o.add_overlay(z)
            for t, i, f in (("＋", "Agrandir", lambda: self.v.zoome(1)), ("−", "Réduire", lambda: self.v.zoome(-1)), ("🌙", "Carte de nuit ou de jour", self.nuit)): x = Gtk.Button(label=t); x.set_tooltip_text(tr(i)); x.get_accessible().set_name(tr(i)); x.get_style_context().add_class("carte-b"); x.connect("clicked", lambda _, f=f: f()); z.add(x)
            self.fiche = Gtk.Box(spacing=10, halign=Gtk.Align.CENTER, valign=Gtk.Align.END, margin_bottom=34); self.fiche.get_style_context().add_class("fiche"); self.fiche.set_no_show_all(True); o.add_overlay(self.fiche)
            self.nu = Gtk.Button(label=tr("Ajouter la carte de cet endroit"), halign=Gtk.Align.CENTER, valign=Gtk.Align.START, margin_top=14); self.nu.get_style_context().add_class("suggested-action"); self.nu.connect("clicked", lambda *_: (self.cc.set_text(""), self.liste_cartes(), self.p.set_visible_child_name("cartes"))); self.nu.set_no_show_all(True); o.add_overlay(self.nu)
            self.panneau_chercher(); self.panneau_trajet(); self.panneau_cartes(); self.connect("destroy", self.quitte); GLib.idle_add(lambda: (self.ouvre(a), False)[1])
        def quitte(self, *_): A.conf(vue=[*self.v.ici(), self.v.z], mode=self.mode); self.stop = True; self.R.ferme(); pool.shutdown(wait=False, cancel_futures=True)
        def nuit(self): self.v.nuit = not self.v.nuit; A.conf(nuit=self.v.nuit); self.v.queue_draw()
        def ouvre(self, a):
            if a and a[0].startswith("file://"): a = [urllib.parse.unquote(a[0][7:])]
            if a and a[0].lower().endswith(".gpx") and os.path.exists(a[0]):
                try: self.montre_trace(A.lire_gpx(a[0]))
                except (A.Erreur, OSError) as e: self.dit(tr(ERREURS.get(str(e), ERREURS["gpx"])))
            elif a: q = urllib.parse.unquote(" ".join(a)); self.ch.set_text(q[4:].split("?")[0].split(";")[0] if q.startswith("geo:") else q); self.va_chercher(True)
            if any(not os.path.exists(f[:-4] + ".index") for f in A.installees()): self.fond(self.finir, lambda *_: None)
            if a: return
            if not A.installees(): self.p.set_visible_child_name("cartes"); self.debut()
        def finir(self):
            """le PC s'est éteint pendant la préparation d'une carte : on termine sans rien demander"""
            for f in A.installees():
                if not os.path.exists(f[:-4] + ".index"): self.stop = False; A.indexe(f, stop=lambda: getattr(self, "stop", False))
        def debut(self):
            """première ouverture : on se place sur la ville du majordome, sinon celle du fuseau horaire"""
            import json
            try: v = json.load(open(A.H + "/.config/djetos-majordome.json")).get("ville")
            except (OSError, ValueError, AttributeError): v = None
            if v: self.v.centre(float(v[2]), float(v[3]), 7)
            else:
                try: t = os.path.realpath("/etc/localtime").split("zoneinfo/")[-1].split("/")[-1].replace("_", " "); r = X.cherche(t)
                except OSError: r = None
                r and self.v.centre(r[2], r[3], 6)
            self.liste_cartes()
        # --- chercher
        def panneau_chercher(self):
            b = self.pc; self.ch = Gtk.SearchEntry(placeholder_text=tr("Adresse, ville, restaurant…")); b.add(self.ch); self.ch.connect("search-changed", lambda *_: self.va_chercher()); self.ch.connect("activate", lambda *_: self.va_chercher(True)); self.zr = self.liste(b, 2); self.accueil()
        def accueil(self):
            z = self.zr; self.vide(z); G = A.conf().get("lieux", [])
            if G:
                z.add(self.lab("Mes lieux", "section"))
                for l in G: r = self.ligne(("⭐", l[0], ""), lambda l=l: self.montre((l[0], "⭐", l[1], l[2], ""))); x = self.icone("edit-delete-symbolic", "Retirer", lambda l=l: (A.conf(lieux=[y for y in A.conf().get("lieux", []) if y != l]), self.accueil())); r.pack_end(x, False, False, 0); z.add(r)
            else: z.add(self.lab("Écris une adresse, une ville ou un lieu : « 12 rue de la République Belfort », « pharmacie », « gare de Besançon ».", "petit")); z.add(self.lab("Un clic sur la carte montre ce qu'il y a à cet endroit.", "petit"))
            z.show_all()
        def ligne(self, r, f):
            l = Gtk.Box(); b = Gtk.Button(relief=Gtk.ReliefStyle.NONE); c = Gtk.Box(spacing=10); b.add(c); c.add(self.lab(r[0], None, True)); k = V(0); c.pack_start(k, True, True, 0); t = self.lab(r[1], None, True); t.set_ellipsize(Pango.EllipsizeMode.END); t.set_line_wrap(False); t.set_max_width_chars(30); k.add(t); r[2] and k.add(self.lab(r[2], "petit", True)); b.connect("clicked", lambda *_: f()); l.pack_start(b, True, True, 0); return l
        def resultats(self, z, q, choisi, premier=False):
            """cherche à côté, et n'affiche que la dernière demande"""
            self.num += 1; n = self.num; la, lo = self.v.ici()
            def fini(r, e):
                if n != self.num: return
                self.vide(z); r = r or []
                if premier and r: choisi(r[0])
                for x in r: k = A.km(la, lo, x[2], x[3]); d = metres(k * 1000) if k < 100 else ""; z.add(self.ligne((MARQUES.get(x[1], x[1]), x[0], " · ".join(y for y in (x[4], d) if y)), lambda x=x: choisi(x)))
                if not r: z.add(self.lab("Rien trouvé dans tes cartes." if A.installees() else "Ajoute d'abord une carte, dans l'onglet « Mes cartes ».", "petit"))
                z.show_all()
            self.fond(lambda: A.cherche(q, la, lo), fini)
        def va_chercher(self, premier=False):
            q = self.ch.get_text().strip()
            if len(q) < 2: self.num += 1; self.dernier = None; self.accueil(); return
            if q == getattr(self, "dernier", None) and not premier: return      # la recherche est déjà partie avec Entrée
            self.dernier = q; self.resultats(self.zr, q, self.montre, premier)
        def montre(self, r):
            z = {"city": 12, "town": 13, "village": 14, "suburb": 14, "hamlet": 15, "rue": 16}.get(r[1], 17); self.v.centre(r[2], r[3], z); self.carte_lieu(r)
        def touche_carte(self, la, lo):
            def fini(r, e): self.carte_lieu((r[0] if r else f"{la:.5f}, {lo:.5f}", r[1] if r else "📍", la, lo, ""))
            self.fond(lambda: A.pres(la, lo, max(12, 9 * 40075016 * math.cos(math.radians(la)) / self.v.monde())) if self.v.z >= 13 else None, fini)
        def carte_lieu(self, r):
            f = self.fiche; self.vide(f); self.v.points = [(r[2], r[3], "", "#e11d74")] + ([p for p in self.v.points if p[2]] if self.v.trajet else []); n = f"\u2066{r[0]}\u2069" if r[0][:1] in "-0123456789" else r[0]; t = self.lab(f"{MARQUES.get(r[1], r[1])}  {n}", None, True); t.set_max_width_chars(34); f.add(t); self.bouton("Y aller", lambda: self.bout("a", r), f, True); self.bouton("Partir d'ici", lambda: self.bout("de", r), f); f.add(self.icone("starred-symbolic", "Garder dans mes lieux", lambda: self.garde(r))); f.add(self.icone("window-close-symbolic", "Fermer", self.ferme_fiche)); f.set_no_show_all(False); f.show_all(); self.v.queue_draw()
        def ferme_fiche(self): self.fiche.hide(); self.v.points = [p for p in self.v.points if p[2]]; self.v.queue_draw()
        def garde(self, r):
            w, g = self.dialogue("Garder dans mes lieux"); e = Gtk.Entry(text=r[0], activates_default=True); g.add(self.lab("Quel nom lui donner ? Maison, travail…")); g.add(e); w.show_all()
            if w.run() == 1 and e.get_text().strip(): A.conf(lieux=[l for l in A.conf().get("lieux", []) if l[0] != e.get_text().strip()] + [[e.get_text().strip()[:60], r[2], r[3]]]); self.accueil()
            w.destroy()
        # --- itinéraire
        def panneau_trajet(self):
            b = self.pi; self.en = {}
            for k, t in (("de", "Départ"), ("a", "Arrivée")):
                e = self.en[k] = Gtk.SearchEntry(placeholder_text=tr(t)); e.get_accessible().set_name(tr(t)); b.add(e); e.connect("search-changed", lambda e, k=k: self.tape(k)); e.connect("activate", lambda e, k=k: self.tape(k, True))
            l = Gtk.Box(spacing=6, homogeneous=True); b.add(l); self.bm = {}
            for m, i, t in MODES: x = self.bm[m] = Gtk.ToggleButton(label=i, active=m == self.mode); x.set_tooltip_text(tr(t)); x.get_accessible().set_name(tr(t)); x.connect("clicked", lambda _, m=m: self.change(m)); l.add(x)
            self.zi = self.liste(b, 4); self.zi.add(self.lab("Choisis un départ et une arrivée, ici ou d'un clic sur la carte.", "petit"))
        def change(self, m):
            if getattr(self, "fige", False): return
            self.fige = True; self.mode = m; [x.set_active(k == m) for k, x in self.bm.items()]; self.fige = False; self.autre = 0; self.calcule()
        def tape(self, k, premier=False):
            if self.en[k].get_text() == self.fixe.get(k): return      # texte posé par le programme, pas par la personne
            q = self.en[k].get_text().strip(); self.fixe[k] = None; self.bouts[k] = None; m = next((l for l in A.conf().get("lieux", []) if A.plat(l[0]) == A.plat(q)), None)
            if m and premier: self.bout(k, (m[0], "⭐", m[1], m[2], ""))
            elif len(q) > 1: self.resultats(self.zi, q, lambda r: self.bout(k, r), premier)
        def bout(self, k, r):
            self.num += 1; self.bouts[k] = r; t = r[0] + (f", {r[4]}" if r[4] and r[4] not in r[0] else ""); self.fixe[k] = t; self.en[k].set_text(t); self.fiche.hide(); self.p.set_visible_child_name("itineraire"); self.autre = 0; self.v.trajet = None; self.epingle(); self.vide(self.zi)
            if all(self.bouts.values()): self.calcule()
            else: self.zi.add(self.lab("Il manque le départ." if not self.bouts["de"] else "Il manque l'arrivée.", "petit")); self.zi.show_all(); self.v.centre(r[2], r[3])
        def epingle(self): self.v.points = [(self.bouts[k][2], self.bouts[k][3], t, c) for k, t, c in (("de", "A", "#16a34a"), ("a", "B", "#e11d74")) if self.bouts[k]]; self.v.queue_draw()
        def calcule(self):
            if not all(self.bouts.values()): return
            z = self.zi; self.vide(z); P = [self.bouts[k][2:4] for k in ("de", "a")]
            if not A.java(): self.besoin(z, tr("Pour calculer un itinéraire sans Internet, DjetOS installe un composant (Java, environ 50 Mo). Une seule fois."), self.installe_java); return
            M = A.manque(P)
            if M: self.taille(z, M); return
            z.add(self.lab("Je cherche le meilleur chemin…", "petit")); z.show_all(); self.num += 1; n = self.num; m, au = self.mode, self.autre
            def travail(): T = self.R.trajet(P, m, au); T.E = T.etapes(lambda la, lo: (A.pres(la, lo, 30, rues=True) or (None,))[0]); return T
            def fini(T, e):
                if n != self.num: return
                self.vide(z)
                if e: z.add(self.lab(ERREURS.get(str(e), ERREURS["moteur"]), "alerte")); str(e) == "donnees" and self.bouton("Télécharger à nouveau", lambda: self.charge([A.carre(*p) for p in P]), z); z.show_all(); return
                self.montre_trajet(T)
            self.fond(travail, fini)
        def besoin(self, z, t, f): z.add(self.lab(t, None, True)); self.bouton("Installer", f, z, True); z.show_all()
        def installe_java(self):
            z = self.zi; self.vide(z); z.add(self.lab("Installation en cours…", "petit")); z.show_all()
            def fini(r, e):
                if A.java(): self.calcule()
                else: self.vide(z); z.add(self.lab("L'installation n'a pas abouti. Vérifie Internet, puis réessaie.", "alerte")); self.bouton("Réessayer", self.installe_java, z); z.show_all()
            self.fond(lambda: subprocess.run(["pkexec", "djet-admin", "itineraires"], capture_output=True), fini)
        def taille(self, z, M):
            z.add(self.lab("Je regarde ce qu'il faut télécharger…", "petit")); z.show_all()
            def fini(r, e):
                self.vide(z)
                if e: z.add(self.lab("Il manque les données d'itinéraire de cette région, et Internet ne répond pas.", "alerte")); self.bouton("Réessayer", self.calcule, z)
                elif sum(r) == 0: self.calcule(); return
                else: z.add(self.lab(tr("Il faut télécharger les données d'itinéraire de cette zone : {0} Mo. Elles servent ensuite sans Internet.").replace("{0}", str(round(sum(r)))), None, True)); self.bouton("Télécharger", lambda: self.charge([c for c, t in zip(M, r) if t]), z, True)
                z.show_all()
            self.fond(lambda: [A.poids(c) for c in M], fini)
        def charge(self, C):
            z = self.zi; self.vide(z); z.add(self.lab("Téléchargement…", "petit")); b = Gtk.ProgressBar(); z.add(b); self.stop = False; self.bouton("Arrêter", lambda: setattr(self, "stop", True), z); z.show_all(); self.R.ferme()
            def travail(): [A.prepare_segment(c, lambda f, i=i: GLib.idle_add(lambda: (b.set_fraction((i + f) / len(C)), False)[1]), lambda: self.stop) for i, c in enumerate(C)]
            def fini(r, e):
                if e: self.vide(z); z.add(self.lab(ERREURS.get(str(e), ERREURS["reseau"]), "alerte")); self.bouton("Réessayer", lambda: self.charge(C), z); z.show_all()
                else: self.calcule()
            self.fond(travail, fini)
        def montre_trajet(self, T):
            z = self.zi; self.v.vise = None; self.v.trajet = T; self.epingle(); self.v.cadre(T.pts); z.add(self.lab(f"{duree(T.sec)}  ·  {metres(T.metres)}", "grand", True)); T.mode != "auto" and T.montee > 5 and z.add(self.lab(tr("{0} m de montée").replace("{0}", str(round(T.montee))), "petit", True))
            if T.mode != "auto" and any(a is not None for a in T.alt): d = Gtk.DrawingArea(); d.set_size_request(-1, 70); d.connect("draw", self.profil, T); z.add(d)
            l = Gtk.Box(spacing=6); z.add(l); self.bouton("Autre chemin", lambda: (setattr(self, "autre", (self.autre + 1) % 4), self.calcule()), l); self.bouton("Enregistrer", lambda: self.enregistre(T), l); os.path.exists("/usr/bin/kdeconnect-cli") and self.bouton("Téléphone", lambda: self.telephone(T), l); av = 0
            for i, (m, s, x, n, k) in enumerate(T.E):
                t = tr(PHRASES[s]).replace("{0}", str(x)); d = metres(m - av) if i else ""; av = m; z.add(self.ligne((FLECHES[s], t + (f" · {n}" if n else ""), (tr("après {0}").replace("{0}", d) if d and float(d.split()[0].replace(",", ".")) else "")), lambda k=k: self.vise(T, k)))
            z.show_all()
        def vise(self, T, k): self.v.vise = T.pts[k]; self.v.centre(*T.pts[k], max(16, self.v.z))
        def profil(self, w, g, T):
            L, H = w.get_allocated_width(), w.get_allocated_height(); a = [x for x in T.alt if x is not None]; b, h = min(a), max(a); e = max(30, h - b); g.move_to(0, H)
            for c, x in zip(T.cumul, T.alt): x is not None and g.line_to(c / T.cumul[-1] * L, H - 6 - (x - b) / e * (H - 22))
            g.line_to(L, H); g.close_path(); g.set_source_rgba(.13, .83, .93, .35); g.fill(); g.set_source_rgb(.8, .85, 1); g.select_font_face("Noto Sans"); g.set_font_size(11); g.move_to(2, 11); g.show_text(f"{round(h)} m"); g.move_to(2, H - 4); g.show_text(f"{round(b)} m")
        def fichier(self): return "".join(c for c in f"{self.bouts['de'][0]} - {self.bouts['a'][0]}" if c.isalnum() or c in " -_'")[:70].strip() or "Trajet"
        def enregistre(self, T):
            d = Gtk.FileChooserDialog(title=tr("Enregistrer"), transient_for=self, action=Gtk.FileChooserAction.SAVE); d.add_button(tr("Annuler"), 0); d.add_button(tr("Enregistrer"), 1); d.set_do_overwrite_confirmation(True); d.set_current_name(self.fichier() + ".gpx")
            if d.run() == 1: open(d.get_filename(), "w").write(T.gpx(self.fichier()))
            d.destroy()
        def telephone(self, T): f = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), self.fichier() + ".gpx"); open(f, "w").write(T.gpx(self.fichier())); subprocess.Popen(["djet-telepathie", f], start_new_session=True)
        def montre_trace(self, P):
            T = A.Trajet([(o, a) for a, o in P], 0, 0, 0, [], "pied"); T.metres = T.cumul[-1]; self.v.trajet = T; self.bouts = {"de": ("", "", *P[0], ""), "a": ("", "", *P[-1], "")}; self.epingle(); self.bouts = {"de": None, "a": None}; self.v.cadre(P); self.p.set_visible_child_name("itineraire"); self.vide(self.zi); self.zi.add(self.lab(metres(T.metres), "grand", True)); self.zi.show_all()
        # --- les cartes
        def panneau_cartes(self): b = self.pm; self.cc = Gtk.SearchEntry(placeholder_text=tr("Pays ou région…")); b.add(self.cc); self.cc.connect("search-changed", lambda *_: self.liste_cartes()); self.zp = V(6); b.add(self.zp); self.zc = self.liste(b, 4); self.liste_cartes(); self.p.connect("notify::visible-child-name", lambda *_: self.p.get_visible_child_name() == "cartes" and self.liste_cartes())
        def liste_cartes(self):
            z = self.zc; self.vide(z); q = A.plat(self.cc.get_text()); I = {A.cle(f): f for f in A.installees()}; C = A.catalogue()
            if q: self.offre(z, sorted((c for c in C if q in A.plat(region(c) + " " + parent(c) + " " + c[0])), key=lambda c: (not A.plat(region(c)).startswith(q), c[1]))[:25], I)
            else:
                if I: z.add(self.lab("Sur ce PC", "section")); D = {c[0]: c for c in C}; self.offre(z, [D.get(k, (k, os.path.getsize(f) / 1e6)) for k, f in I.items()], I)
                z.add(self.lab("Pour l'endroit affiché", "section")); P = [c for c in A.proches(*self.v.ici()) if c[0] not in I]; self.offre(z, P, I); P or z.add(self.lab("Déplace la carte, ou écris le nom d'un pays.", "petit"))
            z.show_all()
        def offre(self, z, C, I):
            for c in C:
                l = self.carte(z); k = V(0); l.pack_start(k, True, True, 0); t = self.lab(region(c), None, True); t.set_max_width_chars(22); k.add(t); k.add(self.lab(" · ".join(x for x in (parent(c), f"{max(1, round(c[1]))} " + tr("Mo")) if x), "petit", True))
                if c[0] in I: l.add(self.icone("edit-delete-symbolic", "Retirer cette carte", lambda c=c: self.retire(c)))
                elif not self.trav: self.bouton("Ajouter", lambda c=c: self.ajoute(c), l)
        def retire(self, c):
            if self.sur(tr("Retirer la carte « {0} » ?").replace("{0}", region(c)), "Retirer"): A.retire(c[0]); self.v.recharge(); self.liste_cartes()
        def ajoute(self, c):
            z = self.zp; self.vide(z); self.stop = False; self.trav = c; t = self.lab(region(c), "section", True); z.add(t); s = self.lab("Téléchargement…", "petit"); z.add(s); b = Gtk.ProgressBar(); z.add(b); self.bouton("Arrêter", lambda: setattr(self, "stop", True), z); z.show_all(); self.liste_cartes()
            def avance(q, f):
                def g(): s.set_text(tr("Téléchargement…") if q == "carte" else tr("Je prépare la recherche, tu peux déjà regarder la carte.")); b.set_fraction(f); q == "index" and len(self.v.F) != 1 + len(A.installees()) and self.v.recharge(); return False
                GLib.idle_add(g)
            def fini(r, e): self.trav = None; self.vide(z); e and z.add(self.lab(ERREURS.get(str(e), ERREURS["reseau"]), "alerte")); z.show_all(); self.v.recharge(); self.liste_cartes()
            self.fond(lambda: A.installe(c[0], avance, lambda: getattr(self, "stop", False)), fini)
    ouvrir(lambda: Atlas(a), b".fiche { background: #141a3c; border-radius: 12px; padding: 10px 14px; border: 1px solid #38427a; } .carte-b { background: #141a3c; color: #e6ebff; border-radius: 8px; min-width: 30px; min-height: 30px; padding: 2px; font-size: 16px; }")
