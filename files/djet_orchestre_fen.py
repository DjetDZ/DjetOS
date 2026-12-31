"""L'orchestre, ce qu'on voit : le choix d'une disposition, la vue des activités, la proposition à côté d'une fenêtre collée, les réglages."""
import copy, math, os, subprocess, time
import djet_orchestre as O
from djet_vol import VOL, flotte
from djet_fen import *
gi.require_version("Wnck", "3.0"); gi.require_version("GdkX11", "3.0")
from gi.repository import Wnck, GdkX11, GdkPixbuf, Pango
import cairo
VOL or Wnck.set_client_type(Wnck.ClientType.PAGER)
CSS3 = b""".voile { background: rgba(8,10,32,.93); } .panneau { background: rgba(16,20,56,.97); border-radius: 18px; border: 1px solid rgba(160,180,255,.18); } .panneau label, .voile label { color: #e6ebff; } .scene { background: rgba(255,255,255,.05); border-radius: 14px; border: 2px solid rgba(160,180,255,.10); } .scene.ici { border-color: #22d3ee; } .scene.cible { border-color: #fbbf24; background: rgba(251,191,36,.12); } button.nue, button.vignette { background: transparent; border: none; box-shadow: none; padding: 0; min-height: 0; min-width: 0; } button.vignette { border-radius: 7px; border: 2px solid transparent; } button.vignette:hover, button.vignette:focus { border-color: #22d3ee; } .voile button.titre, .panneau button.titre { background: rgba(255,255,255,.07); border: 1px solid rgba(160,180,255,.10); border-radius: 10px; color: #e6ebff; padding: 5px 12px; box-shadow: none; } .voile button.titre:hover, .voile button.titre:focus, .panneau button.titre:hover { background: rgba(255,255,255,.18); } button.forme { background: rgba(255,255,255,.05); border: 2px solid transparent; border-radius: 12px; padding: 10px; box-shadow: none; } button.forme:hover, button.forme:focus { border-color: #22d3ee; background: rgba(255,255,255,.11); } .nom { font-size: 17px; font-weight: bold; } .petit { color: #aab4dc; } .touche { background: rgba(255,255,255,.12); border-radius: 6px; padding: 1px 7px; font-weight: bold; }"""
NOMS = {"moitie": "Côte à côte", "deuxtiers": "Une large, une étroite", "trois": "Trois colonnes", "principal": "Une grande, deux petites", "quatre": "En quatre", "bandes": "Une au-dessus de l'autre"}
def classe(w, *k): [w.get_style_context().add_class(x) for x in k]; return w
def tn(t, **k):
    t = tr(t)
    for a, b in k.items(): t = t.replace("{" + a + "}", f"\u2068{b}\u2069")
    return t
def etiquette(t, *k, x=0, coupe=0): l = classe(Gtk.Label(label=t, xalign=x), *k); coupe and (l.set_ellipsize(Pango.EllipsizeMode.END), l.set_max_width_chars(coupe)); return l
def rgb(h): return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
def arrondi(cr, x, y, l, h, r): r = min(r, l / 2, h / 2); cr.new_sub_path(); [cr.arc(a, b, r, t, t + math.pi / 2) for a, b, t in ((x + l - r, y + r, -math.pi / 2), (x + l - r, y + h - r, 0), (x + r, y + h - r, math.pi / 2), (x + r, y + r, math.pi))]; cr.close_path()
def dessin(L, l=92, h=58, premier="#22d3ee"):
    """une petite image de disposition"""
    d = Gtk.DrawingArea(); d.set_size_request(l, h)
    def peint(d, cr):
        W, H = d.get_allocated_width(), d.get_allocated_height()
        for i, (x, y, a, b) in enumerate(L): cr.set_source_rgba(*rgb(premier if i == 0 else "#8ea2ff"), .95 if i == 0 else .55); arrondi(cr, x * W + 1.5, y * H + 1.5, a * W - 3, b * H - 3, 4); cr.fill()
    d.connect("draw", peint); return d
def pastille(a, t=22):
    """le symbole d'une activité, sur sa couleur"""
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, t, t); cr = cairo.Context(s); cr.set_source_rgb(*rgb(a["couleur"])); arrondi(cr, 0, 0, t, t, t * .3); cr.fill(); n = int(t * .66)
    i = Gtk.IconTheme.get_default().lookup_icon(O.SYMBOLES[a["icone"]], n, Gtk.IconLookupFlags.FORCE_SIZE)
    try: p = i and i.load_symbolic(Gdk.RGBA(.05, .07, .2, 1), None, None, None)[0]; p and (Gdk.cairo_set_source_pixbuf(cr, p, (t - p.get_width()) / 2, (t - p.get_height()) / 2), cr.paint())
    except GLib.Error: pass
    return Gdk.pixbuf_get_from_surface(s, 0, 0, t, t)
class Chef:
    """connaît les fenêtres et les bureaux, et sait les déplacer"""
    def __init__(s): s.x = O.X(); s.e = Wnck.Screen.get_default(); s.e.force_update(); s.c = O.lire(); s._l = None; s.vues = {}; s.avant = {}; s.attentes = []; s.miennes = {}; s.rappel = None
    @property
    def logiciels(s): s._l = s._l or O.Logiciels(); return s._l
    def app(s, w): return s.logiciels.de(w.get_class_instance_name(), w.get_class_group_name())
    def heure(s):
        try: return GdkX11.x11_get_server_time(Gdk.get_default_root_window())
        except Exception: return Gtk.get_current_event_time()
    def bureaux(s): return s.e.get_workspaces()
    def ici(s): b = s.e.get_active_workspace(); return b.get_number() if b else 0
    def fenetres(s, i=None, reduites=False):
        """les fenêtres d'un bureau, de la plus récente à la plus ancienne"""
        s.e.force_update(); B = s.bureaux(); b = B[i] if i is not None and i < len(B) else None
        return [w for w in reversed(s.e.get_windows_stacked()) if w.get_window_type() in (Wnck.WindowType.NORMAL,) and not w.is_skip_tasklist() and (reduites or not w.is_minimized()) and (i is None or w.get_workspace() is not None and w.get_workspace() == b) and "voile" not in (w.get_class_instance_name() or "")]
    def boite(s, w): x, y, l, h = w.get_geometry(); g, d, t, b = s.x.bords(w.get_xid())[1]; return x + g, y + t, l - g - d, h - t - b
    def zones(s):
        """la surface utile de chaque écran, en vrais points"""
        d = Gdk.Display.get_default(); R = []
        for i in range(d.get_n_monitors()): m = d.get_monitor(i); z = m.get_workarea(); k = m.get_scale_factor(); R.append((z.x * k, z.y * k, z.width * k, z.height * k))
        return R
    def ecran(s, w): x, y, l, h = s.boite(w); Z = s.zones(); return max(range(len(Z)), key=lambda i: max(0, min(x + l, Z[i][0] + Z[i][2]) - max(x, Z[i][0])) * max(0, min(y + h, Z[i][1] + Z[i][3]) - max(y, Z[i][1])))
    def souple(s, w):
        """peut-on changer sa taille ? Demandé à la source : sur un PC chargé, Wnck a un temps de retard, et une fenêtre tout juste agrandie passait pour figée, donc oubliée"""
        i = w.get_xid(); e = s.x.etat(i); return bool(e & {"MAXIMIZED_VERT", "MAXIMIZED_HORZ"} or s.x.a("_NET_WM_ACTION_RESIZE") in (s.x.prop(i, "_NET_WM_ALLOWED_ACTIONS") or [])) and not s.x.minimum(i)[1] and "FULLSCREEN" not in e
    def pose(s, w, b):
        i = w.get_xid(); w.is_minimized() and w.unminimize(s.heure()); Gdk.flush(); s.x.rapetisse(i); s.miennes[i] = (tuple(b), time.monotonic())
        m = s.x.minimum(i)[0]; z = s.zones()[s.ecran(w)] if m[0] > b[2] or m[1] > b[3] else None
        if z: l, h = max(b[2], min(m[0], z[2])), max(b[3], min(m[1], z[3])); b = (max(z[0], min(b[0], z[0] + z[2] - l)), max(z[1], min(b[1], z[1] + z[3] - h)), l, h)          # trop petite pour elle : elle déborde sur sa voisine, jamais hors de l'écran
        s.x.pose(i, b)
    def retient(s, L): s.avant = {w.get_xid(): (s.boite(w), w.is_maximized(), w.is_minimized()) for w in L}
    def range(s, forme, L=None, ecran=None):
        """range les fenêtres de l'écran où l'on est ; la fenêtre utilisée prend la première place"""
        w = s.e.get_active_window(); L = L if L is not None else s.fenetres(s.ici())
        if not L: return 0
        k = ecran if ecran is not None else s.ecran(w if w in L else L[0]); L = [w for w in L if s.ecran(w) == k and s.souple(w)]; z = s.zones()[k]; n = O.PLACES.get(forme, len(L)) if forme != "auto" else O.capacite(z); s.retient(L)
        n = n if forme != "auto" else min(n, len(L)); r = O.convient(forme, n, z, 2 / 3 if forme == "deuxtiers" else .5, s.c["marge"], [s.x.minimum(w.get_xid())[0] for w in L]); D = O.boites(forme, n, z, r, s.c["marge"])[:len(L)]
        P = list(zip(L, D)); G = {w for w in L if w.is_maximized()}; [s.pose(w, b) for w, b in reversed(P)]; L[0].activate(s.heure())
        s.tour = t = getattr(s, "tour", 0) + 1
        def encore(P=P):          # une fenêtre qui sortait du plein écran a pu manquer l'ordre
            if s.tour != t: return False          # un autre ordre est venu depuis : « remettre comme avant » ne doit pas être défait
            V = s.e.get_windows(); [s.pose(w, b) for w, b in P if w in V and ("MAXIMIZED_VERT" in s.x.etat(w.get_xid()) or sum(abs(x - y) for x, y in zip(s.boite(w), b)) > 40)]; return False
        [GLib.timeout_add(d, encore) for d in (350, 900)]; T = [(w, b) for w, b in P if w in G]; T and [GLib.timeout_add(d, encore, T) for d in (2000, 3600)]          # sur un PC chargé, sortir du plein écran prend parfois plus d'une seconde
        return min(len(L), len(D))
    def defait(s):
        s.tour = getattr(s, "tour", 0) + 1
        for w in s.e.get_windows():
            if w.get_xid() in s.avant: b, m, r = s.avant[w.get_xid()]; s.pose(w, b); m and w.maximize(); r and w.minimize()
        s.avant = {}
    # --- les images des fenêtres : prises à l'écran, gardées en mémoire, jamais écrites
    def photo(s, w, force=False):
        i = w.get_xid(); v = s.vues.get(i)
        if v and not force: return v
        if w.is_minimized() or w.get_workspace() is not None and w.get_workspace() != s.e.get_active_workspace(): return v
        Gdk.error_trap_push() if hasattr(Gdk, "error_trap_push") else None
        try:
            f = GdkX11.X11Window.foreign_new_for_display(Gdk.Display.get_default(), i); p = f and f.is_viewable() and Gdk.pixbuf_get_from_window(f, 0, 0, f.get_width(), f.get_height())
            if p:
                g, d, t, b = s.x.bords(i)[1]; p = p.new_subpixbuf(g, t, p.get_width() - g - d, p.get_height() - t - b) if g + d + t + b else p; k = min(1, 520 / max(1, p.get_width())); p = p.scale_simple(max(1, int(p.get_width() * k)), max(1, int(p.get_height() * k)), GdkPixbuf.InterpType.BILINEAR); s.vues[i] = v = p
        except (TypeError, GLib.Error): pass
        finally: Gdk.error_trap_pop_ignored() if hasattr(Gdk, "error_trap_pop_ignored") else None
        return v
    def image(s, w, l, h):
        """la fenêtre en petit ; à défaut, son icône sur une carte"""
        l, h = max(24, int(l)), max(18, int(h)); f = cairo.ImageSurface(cairo.FORMAT_ARGB32, l, h); cr = cairo.Context(f); arrondi(cr, 0, 0, l, h, 6); cr.clip(); cr.set_source_rgb(.16, .18, .36); cr.paint(); p = s.photo(w); ic = w.get_icon()
        if p: cr.save(); k = max(l / p.get_width(), h / p.get_height()); cr.scale(k, k); Gdk.cairo_set_source_pixbuf(cr, p, 0, 0); cr.paint(); cr.restore()
        if ic: t = min(ic.get_width(), int(min(l, h) * (.34 if p else .6)), 48); q = ic.scale_simple(max(8, t), max(8, t), GdkPixbuf.InterpType.BILINEAR); Gdk.cairo_set_source_pixbuf(cr, q, *((l - t - 4, h - t - 4) if p else ((l - t) / 2, (h - t) / 2))); cr.paint()
        return f
    # --- les activités
    def activites(s, plus=False):
        """une activité par bureau : ce qui est écrit suit ce qui existe"""
        A = s.c["activites"]; n = len(s.bureaux())
        if s.c.get("neuf"):          # la première fois : on garde les bureaux qui servent, les vides partent
            k = max([w.get_workspace().get_number() for w in s.fenetres(reduites=True) if w.get_workspace()] + [s.ici(), 0]) + 1; s.c["activites"] = A = [O.activite({"nom": tr("Bureau") if i == 0 else f"{tr('Bureau')} {i + 1}"}, i) for i in range(k)]; s.c["neuf"] = False; s.enregistre(); return A
        while plus and len(A) < n and len(A) < O.MAX: A.append(O.activite({"nom": f"{tr('Bureau')} {len(A) + 1}"}, len(A)))
        return A
    def enregistre(s, noms=True): O.ecrire(s.c); noms and (O.noms_bureaux(s.c["activites"]), s.nomme()); s.rappel and s.rappel()
    def nomme(s): s.x.noms([a["nom"] for a in s.c["activites"]])          # la barre des tâches et les autres logiciels lisent ces noms-là
    def va(s, i):
        [s.photo(w, True) for w in s.fenetres(s.ici())]; B = s.bureaux(); i < len(B) and B[i].activate(s.heure())
    def cree(s, d=None):
        A = s.activites()
        if len(A) >= O.MAX: return None
        A.append(O.activite(d or {"nom": f"{tr('Bureau')} {len(A) + 1}"}, len(A))); s.enregistre(); return len(A) - 1
    def supprime(s, i):
        """les fenêtres de l'activité passent dans la voisine, rien n'est fermé"""
        A = s.activites()
        if len(A) < 2: return
        s.deplace(i, len(A) - 1); L = s.fenetres(len(A) - 1, True); [s.x.message(w.get_xid(), "_NET_WM_DESKTOP", max(0, min(i, len(A) - 2)), 2) for w in L]; A.pop(); s.enregistre()
    def deplace(s, i, j):
        """change l'ordre des activités ; les fenêtres suivent"""
        A = s.activites(); o = list(range(len(A))); o.insert(j, o.pop(i)); v = {a: b for b, a in enumerate(o)}
        for w in s.fenetres(reduites=True): b = w.get_workspace(); b and v.get(b.get_number(), b.get_number()) != b.get_number() and s.x.message(w.get_xid(), "_NET_WM_DESKTOP", v[b.get_number()], 2)
        ici = s.ici(); A[:] = [A[k] for k in o]; s.enregistre(); B = s.bureaux(); ici in v and v[ici] != ici and v[ici] < len(B) and B[v[ici]].activate(s.heure())
    def envoie(s, w, i): s.photo(w, True); s.x.message(w.get_xid(), "_NET_WM_DESKTOP", i, 2)
    def garde(s, i):
        """retient les logiciels ouverts dans cette activité, et leur place ; rend leur nombre"""
        a = s.activites()[i]; Z = s.zones(); a["places"] = {}; L = []
        for w in reversed(s.fenetres(i, True)):
            q = s.app(w)
            if not q or q in L: continue
            L.append(q); z = Z[s.ecran(w)]; W, Ht = max(x + l for x, _, l, _ in Z), max(y + h for _, y, _, h in Z); b = s.boite(w) if not w.is_maximized() else z; a["places"][q] = [round(v, 4) for v in (b[0] / W, b[1] / Ht, b[2] / W, b[3] / Ht)]
        a["ouvre"] = L + [x for x in a["ouvre"] if not s.logiciels.info(x) and x not in L]; s.enregistre(False); return len(L)
    def ouvre(s, i, tout=True):
        """ouvre ce que l'activité demande et qui n'y est pas déjà ; chaque fenêtre ira à sa place en arrivant"""
        a = s.activites()[i]; deja = {s.app(w) for w in s.fenetres(i, True)}; n = 0
        for q in a["ouvre"]:
            if q in deja: continue
            info = s.logiciels.info(q); s.attentes.append({"app": q if info else None, "place": a["places"].get(q), "bureau": i, "fin": time.monotonic() + (45 if info else 20)}); n += bool(s.logiciels.ouvre(q, Gdk.Display.get_default().get_app_launch_context()))
        return n
    def place(s, a, q):
        """la place gardée d'un logiciel, ramenée dans l'écran d'aujourd'hui"""
        b = a["places"].get(q)
        if not b: return None
        Z = s.zones(); W, Ht = max(x + l for x, _, l, _ in Z), max(y + h for _, y, _, h in Z); x, y, l, h = b[0] * W, b[1] * Ht, b[2] * W, b[3] * Ht; z = min(Z, key=lambda z: math.dist((x + l / 2, y + h / 2), (z[0] + z[2] / 2, z[1] + z[3] / 2))); l, h = min(l, z[2]), min(h, z[3]); return tuple(round(v) for v in (max(z[0], min(x, z[0] + z[2] - l)), max(z[1], min(y, z[1] + z[3] - h)), l, h))
class Surface(Gtk.Window):
    """une fenêtre passagère, sans cadre, au-dessus de tout ; Échap ou un clic ailleurs la ferme"""
    vivante = None
    def __init__(s, chef, plein=False):
        super().__init__(type_hint=Gdk.WindowTypeHint.DIALOG, decorated=False, skip_taskbar_hint=True, skip_pager_hint=True, app_paintable=True); s.set_wmclass("djet-voile", "djet-voile"); s.chef = chef; flotte(s, plein=plein); s.set_keep_above(True); s.set_role("voile"); v = s.get_screen().get_rgba_visual(); v and s.set_visual(v); s.connect("draw", lambda _w, cr: (cr.set_operator(cairo.OPERATOR_SOURCE), cr.set_source_rgba(0, 0, 0, 0), cr.paint(), cr.set_operator(cairo.OPERATOR_OVER), False)[-1]); s.stick()
        if Surface.vivante: Surface.vivante.ferme()
        Surface.vivante = s; s.connect("key-press-event", s.touche); s.connect("focus-out-event", lambda *_: (GLib.timeout_add(150, s.perdu), False)[1]); s.connect("destroy", lambda *_: setattr(Surface, "vivante", None) if Surface.vivante is s else None); s.garde_ouvert = False; s.fini = None
    def perdu(s): Surface.vivante is s and not s.is_active() and not s.garde_ouvert and s.ferme(); return False
    premier = None
    def montre(s):
        s.show_all(); s.premier and s.premier.grab_focus()
        if VOL: return
        s.get_window().focus(s.chef.heure()); s.present_with_time(s.chef.heure()); GLib.timeout_add(120, lambda: (Surface.vivante is s and not s.is_active() and s.present_with_time(s.chef.heure()), False)[1])
    def ferme(s): f = s.fini; s.fini = None; s.destroy(); f and f()
    def touche(s, _w, e):
        if e.keyval == Gdk.KEY_Escape: s.ferme(); return True
        return False
class Choix(Surface):
    """Windows + Z : une disposition, d'un clic ou d'un chiffre"""
    def __init__(s, chef, auto=None):
        super().__init__(chef); s.active = chef.e.get_active_window(); s.auto = auto; b = classe(V(12), "panneau", "djet-choix"); b.set_border_width(0); m = V(12); m.set_border_width(20); b.add(m); s.add(b); h = Gtk.Box(spacing=12); m.add(h); h.pack_start(etiquette(tr("Ranger les fenêtres"), "nom"), True, True, 0); L = chef.fenetres(chef.ici()); s.n = len(L)
        g = Gtk.Grid(row_spacing=10, column_spacing=10, column_homogeneous=True); m.add(g); s.B = []
        for i, f in enumerate(O.FORMES):
            x = classe(Gtk.Button(), "forme"); v = V(6); v.add(dessin(O.cellules(f, O.PLACES[f], 2 / 3 if f == "deuxtiers" else .5))); l = etiquette(tr(NOMS[f]), "petit", x=.5); l.set_line_wrap(True); l.set_max_width_chars(16); l.set_justify(Gtk.Justification.CENTER); v.add(l); v.add(classe(Gtk.Label(label=str(i + 1), halign=Gtk.Align.CENTER), "touche")); x.add(v); x.connect("clicked", lambda _b, f=f: s.prend(f)); g.attach(x, i % 3, i // 3, 1, 1); s.B.append(x)
        h = Gtk.Box(spacing=10); m.add(h); x = classe(Gtk.Button(label=tr("Tout ranger")), "titre"); x.connect("clicked", lambda *_: s.prend("auto")); h.add(x)
        if chef.avant: x = classe(Gtk.Button(label=tr("Remettre comme avant")), "titre"); x.connect("clicked", lambda *_: (s.ferme(), chef.defait())); h.add(x)
        a = chef.activites()[chef.ici()] if chef.ici() < len(chef.activites()) else None
        if a and auto: x = Gtk.CheckButton(label=tr("Ici, les fenêtres se rangent seules"), active=a["seules"]); x.connect("toggled", lambda x: (s.ferme(), auto(x.get_active()))); m.add(x)
        m.add(etiquette(tr("Tape un chiffre ou clique. La fenêtre que tu utilises prend la première place."), "petit") if s.n else etiquette(tr("Aucune fenêtre à ranger ici."), "petit")); s.set_position(Gtk.WindowPosition.CENTER)
    def prend(s, f): s.ferme(); s.active and s.chef.fenetres(s.chef.ici()) and s.active.activate(s.chef.heure()); GLib.timeout_add(120, lambda: (s.chef.range(f), False)[1])
    def touche(s, w, e):
        c = chr(Gdk.keyval_to_unicode(e.keyval) or 32); k = {Gdk.KEY_KP_1 + i: str(i + 1) for i in range(6)}.get(e.keyval) or c; k = {"&": "1", "é": "2", '"': "3", "'": "4", "(": "5", "-": "6"}.get(k, k)          # la rangée du haut d'un clavier français, sans Maj
        if k in "123456" and k.strip(): s.prend(O.FORMES[int(k) - 1]); return True
        return super().touche(w, e)
class Propose(Surface):
    """une fenêtre vient d'être collée à un bord : laquelle mettre à côté ?"""
    def __init__(s, chef, w, places):
        super().__init__(chef); s.ancre = w; s.places = places; s.premier = None; k = s.get_scale_factor(); x, y, l, h = (round(v / k) for v in places[0]); L = [q for q in chef.fenetres(chef.ici(), True) if q is not w and chef.souple(q)][:9]; b = classe(V(14), "panneau"); s.add(b); m = V(14); m.set_border_width(18); b.pack_start(m, True, True, 0); m.add(etiquette(tr("Et à côté ?"), "nom", x=.5)); f = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, column_spacing=10, row_spacing=10, valign=Gtk.Align.CENTER, halign=Gtk.Align.CENTER, max_children_per_line=max(1, l // 210), min_children_per_line=1); r = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); r.add(f); m.pack_start(r, True, True, 0)
        for q in L:
            c = classe(Gtk.Button(), "forme"); v = V(6); v.add(Gtk.Image(surface=chef.image(q, 170, 106))); v.add(etiquette(q.get_name(), "petit", x=.5, coupe=20)); c.add(v); c.get_accessible().set_name(q.get_name()); c.connect("clicked", lambda _b, q=q: s.prend(q)); f.add(c); s.premier = s.premier or c
        s.connect("button-press-event", lambda *_: (s.ferme(), True)[1]); s.set_default_size(l - 24, h - 24); s.move(x + 12, y + 12); s.vide = not L
    def prend(s, q):
        c = s.chef; b = s.places[0]; reste = s.places[1:]; a = s.ancre; s.ferme(); c.pose(q, b); q.activate(c.heure())
        if reste and any(x not in (a, q) for x in c.fenetres(c.ici(), True)): GLib.timeout_add(350, lambda: (lambda p: (not p.vide and p.montre() or p.vide and p.ferme(), False)[1])(Propose(c, a, reste)))
class Vue(Surface):
    """Windows + Tab : toutes les activités, avec leurs fenêtres. On clique, on glisse d'une activité à l'autre"""
    CIBLE = [Gtk.TargetEntry.new("application/x-djet-fenetre", Gtk.TargetFlags.SAME_APP, 0)]
    def __init__(s, chef, regle=None):
        super().__init__(chef, True); s.regle = regle; s.garde_ouvert = False; d = Gdk.Display.get_default(); x, y, _b = chef.x.souris(); k = s.get_scale_factor(); m = d.get_monitor_at_point(x // k, y // k).get_geometry(); s.m = m; s.set_default_size(m.width, m.height); s.move(m.x, m.y); VOL or s.fullscreen_on_monitor(s.get_screen(), next(i for i in range(d.get_n_monitors()) if d.get_monitor(i).get_geometry().x == m.x and d.get_monitor(i).get_geometry().y == m.y)); [chef.photo(w, True) for w in chef.fenetres(chef.ici())]; e = classe(Gtk.EventBox(), "voile"); s.add(e); s.e = e; e.connect("button-press-event", lambda *_: (s.ferme(), True)[1]); s.remplit()
    def remplit(s):
        c = s.chef; w = s.e.get_child(); w and s.e.remove(w); A = c.activites(); m = s.m; n = len(A) + (len(A) < O.MAX); col = min(n, 2 if n == 4 or m.width < m.height else 3 if n <= 6 else 4); lig = math.ceil(n / col); Z = c.zones(); W, Ht = max(z[0] + z[2] for z in Z), max(z[1] + z[3] for z in Z); l = min((m.width - 80 - 24 * (col - 1)) / col, ((m.height - 90 - 24 * (lig - 1)) / lig - 50) * W / Ht, 620); h = l * Ht / W; k = l / W
        g = Gtk.Grid(row_spacing=24, column_spacing=24, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER); s.e.add(g); s.cartes = []
        for i, a in enumerate(A):
            v = V(8); t = Gtk.Box(spacing=8); v.add(t); b = classe(Gtk.Button(), "titre"); q = Gtk.Box(spacing=8); q.add(Gtk.Image.new_from_pixbuf(pastille(a, 20))); q.add(etiquette(a["nom"], coupe=22)); b.add(q); b.get_accessible().set_name(a["nom"]); b.connect("clicked", lambda _b, i=i: (s.ferme(), c.va(i))); t.add(b); s.cartes.append(b)
            for ic, nom, f in (("emblem-system-symbolic", "Régler cette activité", lambda i=i: (s.ferme(), s.regle and s.regle(i))), ("media-playback-start-symbolic", "Ouvrir ses logiciels", lambda i=i: (s.ferme(), c.va(i), c.ouvre(i)))):
                if ic.startswith("media") and not a["ouvre"]: continue
                z = classe(Gtk.Button.new_from_icon_name(ic, Gtk.IconSize.MENU), "titre"); z.set_tooltip_text(tr(nom)); z.get_accessible().set_name(tr(nom)); z.connect("clicked", lambda _b, f=f: f()); t.pack_end(z, False, False, 0)
            o = classe(Gtk.EventBox(), "scene", *(["ici"] if i == c.ici() else [])); o.set_size_request(int(l), int(h)); o.connect("button-press-event", lambda _w, _e, i=i: (s.ferme(), c.va(i), True)[2]); x = Gtk.Fixed(); o.add(x); v.add(o); F = [w for w in c.fenetres(i, True)]
            if not F: vide = etiquette(tr("Rien d'ouvert"), "petit", x=.5); vide.set_size_request(int(l) - 6, int(h) - 6); x.put(vide, 0, 0)
            for w in reversed(F):
                bx, by, bl, bh = c.boite(w); L, Hh = max(46, min(l - 8, bl * k)), max(34, min(h - 8, bh * k)); p = classe(Gtk.Button(), "vignette"); p.add(Gtk.Image(surface=c.image(w, L - 4, Hh - 4))); p.set_tooltip_text(w.get_name()); p.get_accessible().set_name(w.get_name()); w.is_minimized() and p.set_opacity(.55); p.connect("clicked", lambda _b, w=w, i=i: (s.ferme(), c.va(i) if i != c.ici() else None, w.activate(c.heure()))); p.connect("button-press-event", lambda _b, e, w=w: e.button == 2 and (w.close(c.heure()), GLib.timeout_add(300, lambda: (Surface.vivante is s and s.remplit(), False)[1]), True)[2]); p.drag_source_set(Gdk.ModifierType.BUTTON1_MASK, s.CIBLE, Gdk.DragAction.MOVE); p.connect("drag-begin", lambda _b, x, w=w: (setattr(s, "pris", w), setattr(s, "garde_ouvert", True), Gtk.drag_set_icon_surface(x, c.image(w, 150, 94)))); p.connect("drag-end", lambda *_: (setattr(s, "garde_ouvert", False), s.present())); x.put(p, int(max(1, min(l - L - 4, bx * k))), int(max(1, min(h - Hh - 4, by * k))))
            o.drag_dest_set(Gtk.DestDefaults.ALL, s.CIBLE, Gdk.DragAction.MOVE); o.connect("drag-motion", lambda o, *_: (classe(o, "cible"), False)[1]); o.connect("drag-leave", lambda o, *_: o.get_style_context().remove_class("cible")); o.connect("drag-drop", lambda _o, x, _x, _y, t, i=i: (c.envoie(s.pris, i), x.finish(True, False, t), GLib.timeout_add(250, lambda: (Surface.vivante is s and s.remplit(), False)[1]), True)[-1]); g.attach(v, i % col, i // col, 1, 1)
        if len(A) < O.MAX:
            i = len(A); v = V(8); t = etiquette(tr("Nouvelle activité"), "petit"); t.set_size_request(-1, 34); v.add(t); o = classe(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6), "scene"); o.set_size_request(int(l), int(h)); f = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, column_spacing=6, row_spacing=6, min_children_per_line=3 if l > 380 else 2, max_children_per_line=3 if l > 380 else 2); o.pack_start(f, True, True, 10); v.add(o); noms = {O.plat(a["nom"]) for a in A}
            for d in [{"nom": tr(n), "icone": ic, "couleur": O.COULEURS[k], "ouvre": [y for y in (q + ".desktop" for q in Q) if c.logiciels.info(y)][:2]} for n, ic, k, Q in O.IDEES] + [None]:
                if d and O.plat(d["nom"]) in noms: continue
                b = classe(Gtk.Button(), "titre"); q = Gtk.Box(spacing=7); q.add(Gtk.Image.new_from_pixbuf(pastille(d or {"couleur": "#94a3b8", "icone": "bureau"}, 18))); q.add(Gtk.Label(label=d["nom"] if d else tr("Autre…"))); b.add(q); b.connect("clicked", lambda _b, d=d: s.nouvelle(d)); f.add(b)
            g.attach(v, i % col, i // col, 1, 1)
        s.e.show_all()
    def nouvelle(s, d):
        i = s.chef.cree(d)
        if i is None: return
        s.ferme(); s.regle and s.regle(i, True)
    def touche(s, w, e):
        n = Gdk.keyval_name(e.keyval) or ""; k = {"ampersand": "1", "eacute": "2", "quotedbl": "3", "apostrophe": "4", "parenleft": "5", "minus": "6", "egrave": "7", "underscore": "8", "ccedilla": "9"}.get(n, n.replace("KP_", ""))
        if k.isdigit() and 0 < int(k) <= len(s.cartes): s.ferme(); s.chef.va(int(k) - 1); return True
        if n == "Tab" and e.state & Gdk.ModifierType.SUPER_MASK: s.ferme(); return True
        return super().touche(w, e)
class Annonce(Gtk.Window):
    """le nom de l'activité où l'on arrive, une seconde, au milieu de l'écran"""
    def __init__(s, a):
        super().__init__(type=Gtk.WindowType.POPUP); v = s.get_screen().get_rgba_visual(); v and s.set_visual(v); s.set_app_paintable(True); s.connect("draw", lambda _w, cr: (cr.set_operator(cairo.OPERATOR_SOURCE), cr.set_source_rgba(0, 0, 0, 0), cr.paint(), cr.set_operator(cairo.OPERATOR_OVER), False)[-1]); b = classe(Gtk.Box(spacing=14), "panneau"); s.add(b); m = Gtk.Box(spacing=14); m.set_border_width(18); b.add(m); m.add(Gtk.Image.new_from_pixbuf(pastille(a, 36))); m.add(etiquette(a["nom"], "nom")); b.show_all(); l, h = b.get_preferred_width()[1], b.get_preferred_height()[1]; g = Gdk.Display.get_default(); z = (g.get_primary_monitor() or g.get_monitor(0)).get_geometry(); s.move(z.x + (z.width - l) // 2, z.y + int(z.height * .72)); s.input_shape_combine_region(cairo.Region()); s.show(); GLib.timeout_add(1100, lambda: (s.destroy(), False)[1])
# --- les réglages
class Reglages(Fen):
    def __init__(s, chef, garde=None, i=None, neuve=False):
        super().__init__("L'orchestre", 800, 620); s.chef = chef; s.garde = garde or (lambda *_: None); chef.activites(); b = s.onglet("activites", "Activités"); b.add(s.lab("Une activité, c'est un bureau rien que pour elle : ses fenêtres, ses logiciels, ses réglages. Windows + Tab les montre toutes.", "petit")); h = Gtk.Box(spacing=8); b.add(h); s.bouton("Nouvelle activité", s.ajoute, h, True); s.bouton("Voir toutes mes activités", lambda: s.garde("vue"), h); s.za = s.liste(b, 8); s.rangement(); s.actives(); i is not None and GLib.idle_add(lambda: (s.regle(i, neuve), False)[1])
    def ajoute(s): i = s.chef.cree(); s.actives(); i is not None and s.regle(i, True)
    def actives(s):
        s.vide(s.za); A = s.chef.activites()
        for i, a in enumerate(A):
            c = s.carte(s.za); c.add(Gtk.Image.new_from_pixbuf(pastille(a, 34))); v = V(2); v.set_valign(Gtk.Align.CENTER); v.add(etiquette(a["nom"], "nom")); D = [", ".join(s.chef.logiciels.nom(x) for x in a["ouvre"][:4])] if a["ouvre"] else []; a["seules"] and D.append(tr("fenêtres rangées")); a["calme"] and D.append(tr("au calme")); D and v.add(etiquette(" · ".join(D), "petit", coupe=60)); c.pack_start(v, True, True, 0)
            s.bouton("Y aller", lambda i=i: s.chef.va(i), c); i and c.add(s.icone("go-up-symbolic", "Monter", lambda i=i: (s.chef.deplace(i, i - 1), GLib.timeout_add(200, lambda: (s.actives(), False)[1])))); c.add(s.icone("document-edit-symbolic", "Régler cette activité", lambda i=i: s.regle(i))); len(A) > 1 and c.add(s.icone("user-trash-symbolic", "Effacer", lambda i=i, a=a: s.sur(tn("Effacer « {n} » ? Ses fenêtres passent dans l'activité voisine.", n=a["nom"])) and (s.chef.supprime(i), GLib.timeout_add(200, lambda: (s.actives(), False)[1]))))
        s.za.show_all()
    def regle(s, i, neuve=False):
        c = s.chef; A = c.activites()
        if i >= len(A): return
        a = copy.deepcopy(A[i]); w, z = s.dialogue("Régler cette activité"); w.set_default_size(620, min(600, place()[1])); z.set_spacing(10); r = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); v = V(12); r.add(v); z.pack_start(r, True, True, 0); h = Gtk.Box(spacing=12); v.add(h); im = Gtk.Image.new_from_pixbuf(pastille(a, 44)); h.add(im); n = Gtk.Entry(text=a["nom"], activates_default=True, max_length=40); n.get_accessible().set_name(tr("Nom")); h.pack_start(n, True, True, 0); f = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=12, min_children_per_line=8, column_spacing=2, row_spacing=2); v.add(f)
        def aspect(**k): a.update(k); im.set_from_pixbuf(pastille(a, 44))
        for k, ic in O.SYMBOLES.items(): b = Gtk.Button.new_from_icon_name(ic, Gtk.IconSize.BUTTON); b.set_relief(Gtk.ReliefStyle.NONE); b.get_accessible().set_name(k); b.connect("clicked", lambda _b, k=k: aspect(icone=k)); f.add(b)
        h = Gtk.Box(spacing=6); v.add(h)
        for k in O.COULEURS: b = Gtk.Button(relief=Gtk.ReliefStyle.NONE); d = Gtk.DrawingArea(); d.set_size_request(24, 24); d.connect("draw", lambda _d, cr, k=k: (cr.set_source_rgb(*rgb(k)), cr.arc(12, 12, 11, 0, 6.3), cr.fill())); b.add(d); b.get_accessible().set_name(k); b.connect("clicked", lambda _b, k=k: aspect(couleur=k)); h.add(b)
        v.add(s.lab("Ce qu'elle ouvre", "section")); zo = V(4); v.add(zo)
        def ouvre():
            s.vide(zo)
            for x in a["ouvre"]: l = s.carte(zo, 8); q = c.logiciels.info(x); ic = q and q.get_icon(); l.add(Gtk.Image.new_from_gicon(ic, Gtk.IconSize.LARGE_TOOLBAR) if ic else Gtk.Image.new_from_icon_name("folder" if os.path.isdir(x) else "web-browser" if x.startswith("http") else "text-x-generic", Gtk.IconSize.LARGE_TOOLBAR)); l.pack_start(etiquette(c.logiciels.nom(x), coupe=44), True, True, 0); q and l.add(coche(tr("Toujours ici"), x in a["toujours"], lambda v, x=x: a["toujours"].append(x) if v and x not in a["toujours"] else not v and x in a["toujours"] and a["toujours"].remove(x), tr("Ce logiciel s'ouvrira toujours dans cette activité, d'où qu'on le lance."))); l.add(s.icone("list-remove-symbolic", "Enlever", lambda x=x: (a["ouvre"].remove(x), x in a["toujours"] and a["toujours"].remove(x), a["places"].pop(x, 0), ouvre())))
            zo.show_all()
        def coche(t, v, f, aide=None): x = Gtk.CheckButton(label=t, active=v); x.connect("toggled", lambda x: f(x.get_active())); x.set_tooltip_text(aide); return x
        def plus(x): x and x not in a["ouvre"] and (a["ouvre"].append(x), ouvre())
        def prend():
            A[i].update(copy.deepcopy(a)); k = c.garde(i); a.update(ouvre=list(A[i]["ouvre"]), places=dict(A[i]["places"])); ouvre(); s.dit(tr("Aucune fenêtre dans cette activité pour l'instant.")) if not k else None
        def adresse():
            d, y = s.dialogue("Une page web", "Ajouter"); e = Gtk.Entry(placeholder_text="https://", activates_default=True); y.add(e); d.show_all(); r = d.run(); t = e.get_text().strip(); d.destroy(); r == 1 and "." in t and " " not in t and plus(t if t.startswith(("http://", "https://")) else "https://" + t)
        h = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, column_spacing=6, row_spacing=6, max_children_per_line=4); v.add(h)
        for t, f in (("Un logiciel…", lambda: plus(s.logiciel(w))), ("Un fichier…", lambda: [plus(x) for x in s.fichiers("Choisir un fichier", (), False)]), ("Un dossier…", lambda: [plus(x) for x in s.fichiers("Choisir un dossier", dossier=True)]), ("Une page web…", adresse)): h.add(s.bouton(t, f))
        x = s.bouton("Garder ce qui est ouvert maintenant, à sa place", prend, v); x.set_tooltip_text(tr("Les logiciels ouverts dans cette activité s'ajoutent, et chacun retrouvera sa place et sa taille."))
        v.add(coche(tr("Tout ouvrir la première fois que j'y vais"), a["lance"], lambda x: a.update(lance=x), tr("Une fois par session, quand tu arrives dans cette activité."))); v.add(s.lab("Comment elle se comporte", "section")); v.add(coche(tr("Les fenêtres se rangent seules"), a["seules"], lambda x: a.update(seules=x), tr("Chaque nouvelle fenêtre prend sa place, sans rien recouvrir."))); v.add(coche(tr("Couper les notifications"), a["calme"], lambda x: a.update(calme=x))); ouvre(); w.show_all(); neuve and n.grab_focus(); r = w.run(); a["nom"] = " ".join(n.get_text().split())[:40] or a["nom"]; w.destroy()
        if r == 1: A[i] = O.activite(a, i); c.enregistre(); s.garde("relire")
        s.actives()
    def logiciel(s, w):
        """choisir un logiciel du menu"""
        d, z = s.dialogue("Choisir un logiciel", "Ajouter"); d.set_transient_for(w); d.set_default_size(420, 480); z.set_spacing(8); q = Gtk.SearchEntry(); z.add(q); r = Gtk.ScrolledWindow(); l = Gtk.ListBox(); r.add(l); z.pack_start(r, True, True, 0)
        for i in s.chef.logiciels.liste(): b = Gtk.Box(spacing=10, border_width=6); ic = s.chef.logiciels.info(i).get_icon(); b.add(Gtk.Image.new_from_gicon(ic, Gtk.IconSize.LARGE_TOOLBAR) if ic else Gtk.Image()); n = s.chef.logiciels.nom(i); b.add(Gtk.Label(label=n)); x = Gtk.ListBoxRow(); x.add(b); x.i = i; x.n = O.plat(n); l.add(x)
        l.set_filter_func(lambda x: O.plat(q.get_text()) in x.n); q.connect("search-changed", lambda *_: l.invalidate_filter()); l.connect("row-activated", lambda *_: d.response(1)); d.show_all(); r = d.run(); x = l.get_selected_row(); d.destroy(); return x.i if r == 1 and x else None
    def rangement(s):
        c = s.chef; z = s.liste(s.onglet("fenetres", "Fenêtres"), 10)
        def option(t, d, v, f): k = s.carte(z); b = V(2); b.add(s.lab(t)); b.add(s.lab(d, "petit")); k.pack_start(b, True, True, 0); x = Gtk.Switch(active=v, valign=Gtk.Align.CENTER); x.get_accessible().set_name(tr(t)); x.connect("notify::active", lambda x, _p: f(x.get_active())); k.add(x)
        option("Proposer une fenêtre à côté", "Quand tu colles une fenêtre à un bord, l'autre moitié te montre celles que tu peux y mettre.", c.c["propose"], lambda v: (c.c.update(propose=v), c.enregistre(False), s.garde("relire")))
        k = s.carte(z); b = V(2); b.add(s.lab("Espace entre les fenêtres")); b.add(s.lab("Pour les dispositions et les fenêtres qui se rangent seules.", "petit")); k.pack_start(b, True, True, 0); x = Gtk.ComboBoxText(valign=Gtk.Align.CENTER); [x.append(str(v), tr(t)) for v, t in ((0, "Aucun"), (8, "Un peu"), (16, "Large"))]; x.set_active_id(str(c.c["marge"])); x.get_accessible().set_name(tr("Espace entre les fenêtres")); x.connect("changed", lambda x: (c.c.update(marge=int(x.get_active_id())), c.enregistre(False), s.garde("relire"))); k.add(x)
        z.add(s.lab("Au clavier", "section")); g = Gtk.Grid(row_spacing=8, column_spacing=16); z.add(g)
        for i, (t, d) in enumerate((("Windows + Z", "Choisir une disposition"), ("Windows + Tab", "Voir toutes mes activités"), ("Windows + ← ou →", "Coller la fenêtre à gauche ou à droite"), ("Windows + ↑ ou ↓", "Agrandir ou réduire la fenêtre"), ("Ctrl + Alt + ← ou →", "Passer à l'activité voisine"), ("Windows + 1 à 5", "Aller droit à une activité"), ("Windows + D", "Montrer le bureau"))): g.attach(classe(Gtk.Label(label=tr(t), halign=Gtk.Align.START), "touche"), 0, i, 1, 1); g.attach(s.lab(d), 1, i, 1, 1)
        z.add(s.lab("À la souris : tire une fenêtre par son titre jusqu'à un bord ou un coin de l'écran. Dans la vue des activités, fais glisser une fenêtre de l'une à l'autre.", "petit"))
