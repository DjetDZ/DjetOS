"""L'orchestre sous Wayland : les mêmes gestes, demandés au gardien de L'envol. Ici, la taille exacte d'une fenêtre est inconnue : on la pose dans une place, on ne la mesure pas."""
import math, os, time
import djet_orchestre as O, djet_vol as Vol, djet_vol_reglages as R
from djet_orchestre_fen import *
class Espace:
    def __init__(s, i): s.i = i
    def get_number(s): return s.i
    def __eq__(s, o): return isinstance(o, Espace) and o.i == s.i
class Fenetre:
    """ce que le reste de L'orchestre attend d'une fenêtre"""
    def __init__(s, chef, d): s.c = chef; s.d = d
    def get_xid(s): return s.d["id"]
    def get_name(s): return s.d["titre"] or s.d["app"]
    def get_class_instance_name(s): return s.d["app"]
    get_class_group_name = get_class_instance_name
    def get_workspace(s): return Espace(s.d["bureau"] or 0)
    def get_transient(s): return s if s.d["parent"] else None
    def is_minimized(s): return s.d["reduite"]
    def is_maximized(s): return s.d["agrandie"]
    def is_fullscreen(s): return s.d["plein"]
    def is_active(s): return s.d["active"]
    def is_skip_tasklist(s): return False
    def activate(s, _t=0): Vol.demande("devant", s.d["id"])
    def minimize(s): Vol.demande("reduit", s.d["id"])
    def unminimize(s, _t=0): Vol.demande("devant", s.d["id"])
    def maximize(s): Vol.demande("agrandit", s.d["id"])
    def get_icon(s):
        i = s.c.logiciels.info(s.c.app(s)); g = i and i.get_icon(); n = g and Gtk.IconTheme.get_default().lookup_by_gicon(g, 48, Gtk.IconLookupFlags.FORCE_SIZE)
        try: return n.load_icon() if n else Gtk.IconTheme.get_default().load_icon("application-x-executable", 48, Gtk.IconLookupFlags.FORCE_SIZE)
        except GLib.Error: return None
    def __eq__(s, o): return isinstance(o, Fenetre) and o.d["id"] == s.d["id"]
    def __hash__(s): return s.d["id"]
class Bureau_:
    def __init__(s, i): s.i = i
    def activate(s, _t=0): Vol.demande("va", s.i)
    def get_number(s): return s.i
class Rien:
    def souris(s): return 0, 0, False
    def minimum(s, _w): return (0, 0), False
    def noms(s, _l): pass
class Chef(Chef):
    def __init__(s): s.x = Rien(); s.e = s; s.c = O.lire(); s._l = None; s.vues = {}; s.avant = {}; s.attentes = []; s.miennes = {}; s.rappel = None
    # --- l'écran, comme Wnck le montrerait
    def force_update(s): pass
    def get_windows(s): return [Fenetre(s, d) for d in Vol.fenetres()]
    def get_windows_stacked(s): return s.get_windows()[::-1]
    def get_active_window(s): return next((w for w in s.get_windows() if w.is_active()), None)
    def heure(s): return 0
    def bureaux(s): b = Vol.demande("bureaux") or {"noms": [""], "ici": 0}; return [Bureau_(i) for i in range(len(b["noms"]))]
    def ici(s): return (Vol.demande("bureaux") or {"ici": 0})["ici"]
    def fenetres(s, i=None, reduites=False): return [w for w in s.get_windows() if (reduites or not w.is_minimized()) and (i is None or w.d["bureau"] == i) and w.d["app"] != "djet-voile"]
    def zones(s):
        d = Gdk.Display.get_default(); return [(g.x, g.y, g.width, g.height - (48 if i == 0 else 0)) for i in range(d.get_n_monitors()) for g in [d.get_monitor(i).get_geometry()]]
    def ecran(s, w):
        n = next((o for o in Vol.sorties() if o["nom"] == w.d["ecran"]), None) if len(s.zones()) > 1 else None; return next((i for i, z in enumerate(s.zones()) if n and (z[0], z[1]) == (n["x"], n["y"])), 0)
    def boite(s, w):
        """sa place si nous l'y avons mise ; sinon, une place plausible, pour la vue des activités seulement"""
        z = s.zones()[s.ecran(w)]; p = w.d["place"]
        if w.is_maximized(): return z
        if p.startswith("r"): x, y, l, h = (int(v) / 1000 for v in p[1:].split("-")); return z[0] + x * z[2], z[1] + y * z[3], l * z[2], h * z[3]
        k = w.d["id"] % 5; return z[0] + z[2] * (.14 + .05 * k), z[1] + z[3] * (.10 + .05 * k), z[2] * .55, z[3] * .6
    def souple(s, w): return not w.is_fullscreen()
    def photo(s, w, force=False): return None
    # --- ranger
    def cellules(s, forme, n, z, r=None): r = r if r is not None else 2 / 3 if forme == "deuxtiers" else .5; r = min(R.FRACTIONS, key=lambda q: abs(q - r)); return [R.nom_region(c) for c in O.cellules(forme, n, r, z[3] > z[2] * 1.05)]
    def range(s, forme, L=None, ecran=None):
        L = L if L is not None else s.fenetres(s.ici())
        if not L: return 0
        k = ecran if ecran is not None else s.ecran(L[0]); L = [w for w in L if s.ecran(w) == k and s.souple(w)]; z = s.zones()[k]; n = O.PLACES[forme] if forme != "auto" else min(len(L), O.capacite(z), 6); D = s.cellules(forme, n, z)[:len(L)]; s.avant = {w.get_xid(): w.d["place"] or "libre" for w in L[:len(D)]}; P = list(zip(L, D))
        for w, c in reversed(P): Vol.demande("pose", w.get_xid(), c)
        return len(P)
    def defait(s): a = s.get_active_window(); [Vol.demande("pose", i, p) for i, p in s.avant.items()]; s.avant = {}; a and a.activate()
    def pose(s, w, b):
        """b : une place gardée, en points ; on prend la plus ressemblante de celles qui existent"""
        z = s.zones()[s.ecran(w)]; q = ((b[0] - z[0]) / z[2], (b[1] - z[1]) / z[3], b[2] / z[2], b[3] / z[3]); Vol.demande("pose", w.get_xid(), min(R.regions(), key=lambda n: math.dist(q, R.regions()[n])))
    # --- les activités
    def enregistre(s, noms=True): O.ecrire(s.c); noms and (O.noms_bureaux(s.c["activites"]), Vol.demande("relire")); s.rappel and s.rappel()
    def nomme(s): pass
    def va(s, i): Vol.demande("va", i)
    def envoie(s, w, i): Vol.demande("envoie", w.get_xid(), i)
    def supprime(s, i):
        A = s.activites()
        if len(A) < 2: return
        s.deplace(i, len(A) - 1); [s.envoie(w, max(0, min(i, len(A) - 2))) for w in s.fenetres(len(A) - 1, True)]; s.ici() == len(A) - 1 and s.va(len(A) - 2); A.pop(); s.enregistre()
    def deplace(s, i, j):
        A = s.activites(); o = list(range(len(A))); o.insert(j, o.pop(i)); v = {a: b for b, a in enumerate(o)}; ici = s.ici()
        for w in s.fenetres(reduites=True): b = w.d["bureau"]; v.get(b, b) != b and s.envoie(w, v[b])
        A[:] = [A[k] for k in o]; s.enregistre(); v.get(ici, ici) != ici and s.va(v[ici])
class Gardien:
    """la même présence que sous X11, moins ce que Wayland ne dit pas : les bords collés et les tailles tirées à la main"""
    def __init__(s, chef, session):
        s.chef = chef; s.session = session; chef.rappel = lambda: (s.icone(), s.tout()); s.calme_a_nous = session().get("calme", False); s.pris = None; s.ordre = {}; s.i = None; s.etats = {}; s.occupe = False; chef.activites(True); Vol.suit(s.nouvelle); s.icone(); GLib.timeout_add(1500, lambda: (s.change(False), s.tout(), False)[-1])
    def ici(s): A = s.chef.activites(); i = s.chef.ici(); return A[i] if i < len(A) else None
    def nouvelle(s, quoi, i):
        if quoi == "bureau": s.change()
        elif quoi == "neuve": GLib.timeout_add(60, lambda: (s.accueille(i), False)[1])
        elif quoi == "fermee": s.etats.pop(i, 0); s.plus_tard()
        elif not s.occupe:
            w = next((w for w in s.chef.get_windows() if w.get_xid() == i), None); e = w and (w.is_minimized(), w.is_maximized(), w.d["bureau"])
            if w and s.etats.get(i) != e: s.etats[i] = e; s.plus_tard()
    def icone(s):
        a = s.ici(); A = s.chef.c["activites"]; vu = len(A) > 1 or bool(a and a["seules"])
        if not vu and not s.i or not a: return
        m = Gtk.Menu()
        def ligne(n, f, coche=None): x = Gtk.MenuItem(label=n) if coche is None else Gtk.CheckMenuItem(label=n, active=coche); x.connect("activate", lambda *_: f()); m.append(x)
        for i, b in enumerate(A): ligne(b["nom"], lambda i=i: s.chef.va(i), i == s.chef.ici())
        m.append(Gtk.SeparatorMenuItem()); ligne(tr("Voir toutes les activités"), s.vue); ligne(tr("Les fenêtres se rangent seules"), lambda: s.seules(not a["seules"]), a["seules"]); ligne(tr("Ranger les fenêtres"), s.choix); ligne(tr("Régler mes activités"), lambda: subprocess.Popen(["djet-orchestre"], start_new_session=True))
        f = f"{os.environ.get('XDG_RUNTIME_DIR', '/tmp')}/djet-activite-{a['icone']}-{a['couleur'][1:]}.png"; os.path.exists(f) or pastille(a, 22).savev(f, "png", [], [])
        if s.i: s.i.change(m)
        else: s.i = Vol.Icone("djet-orchestre", f, "DjetOS", m)
        s.i.image(f, a["nom"]); s.i.set_tooltip_text(a["nom"]); s.i.set_visible(vu)
    def fais(s, a):
        c = s.chef; a = list(a) or ["vue"]
        if a[0] == "vue": s.vue()
        elif a[0] == "choix": s.choix()
        elif a[0] == "range": c.range(a[1] if len(a) > 1 and a[1] in O.FORMES else "auto")
        elif a[0] == "defait": c.defait()
        elif a[0] == "seules": s.seules({"on": True, "off": False}.get(a[1] if len(a) > 1 else "", not (s.ici() or {}).get("seules")))
        elif a[0] == "va":
            i = O.trouve(a[1], c.activites())
            if i is None: return False
            c.va(i)
        elif a[0] == "relire": c.c = O.lire(); c.activites(); Vol.demande("relire"); s.icone(); s.change(False); s.tout()
        elif a[0] == "stop": s.calme(False); Gtk.main_quit()
        else: return a[0] == "rien"
        return True
    def vue(s): v = Surface.vivante; v.ferme() if isinstance(v, Vue) else Vue(s.chef, lambda i, n=False: subprocess.Popen(["djet-orchestre", "--regle", str(i), *(["--neuve"] if n else [])], start_new_session=True)).montre()
    def choix(s): v = Surface.vivante; v.ferme() if isinstance(v, Choix) else Choix(s.chef, s.seules).montre()
    def seules(s, oui): a = s.ici(); a and (a.update(seules=oui), s.chef.enregistre(False), s.icone(), s.tout())
    def change(s, dit=True):
        a = s.ici(); s.icone()
        if not a: return
        s.calme(a["calme"])
        if a["lance"]:
            v = s.session().get("vues", [])
            if a["id"] not in v: s.session(vues=v + [a["id"]]); i = s.chef.ici(); GLib.timeout_add(500, lambda: (s.chef.ouvre(i), False)[1])
        s.plus_tard(120)
    def calme(s, oui):
        if oui and not s.calme_a_nous and not O.silencieux(): O.silence(True); s.calme_a_nous = True; s.session(calme=True)
        elif not oui and s.calme_a_nous: O.silence(False); s.calme_a_nous = False; s.session(calme=False)
    def accueille(s, i):
        c = s.chef; w = next((w for w in c.get_windows() if w.get_xid() == i), None)
        if not w or w.d["app"] == "djet-voile": return
        n = time.monotonic(); c.attentes = [x for x in c.attentes if x["fin"] > n]; q = c.app(w); A = c.activites(); t = next((x for x in c.attentes if x["app"] == q and q), None) or next((x for x in c.attentes if x["app"] is None), None) if c.attentes else None
        if t:
            c.attentes.remove(t); w.d["bureau"] != t["bureau"] and c.envoie(w, t["bureau"]); p = t["bureau"] < len(A) and not A[t["bureau"]]["seules"] and t["app"] and c.place(A[t["bureau"]], t["app"]); p and t["bureau"] == c.ici() and c.pose(w, p)
        elif q:
            k = next((j for j, a in enumerate(A) if q in a["toujours"]), None)
            if k is not None and k != c.ici() and k < len(c.bureaux()) and w.get_transient() is None: c.envoie(w, k); c.va(k); w.activate()
        s.plus_tard(80)
    def plus_tard(s, ms=150):
        s.pris and GLib.source_remove(s.pris)
        def va(): s.pris = None; s.tout(); return False
        s.pris = GLib.timeout_add(ms, va)
    def tout(s):
        a = s.ici(); c = s.chef
        if not a or not a["seules"]: return
        L = [w for w in c.fenetres(c.ici()) if c.souple(w) and w.get_transient() is None and not w.is_maximized()]; act = c.get_active_window(); bouge = False; s.occupe = True
        for k, z in enumerate(c.zones()):
            M = {w.get_xid(): w for w in L if c.ecran(w) == k}; cle = (a["id"], k); T = [i for i in s.ordre.get(cle, []) if i in M]; T += [i for i in reversed(list(M)) if i not in T]; s.ordre[cle] = T
            if not T: continue
            n = min(len(T), O.capacite(z), 6); D = c.cellules(a["forme"], n, z, a["part"])
            for r, i in enumerate(T):
                if M[i].d["place"] != D[min(r, len(D) - 1)]: Vol.demande("pose", i, D[min(r, len(D) - 1)]); bouge = True
        bouge and act and act.activate(); GLib.timeout_add(200, lambda: (setattr(s, "occupe", False), False)[1])
