"""L'orchestre, le gardien : range les fenêtres qui arrivent, propose la voisine, annonce l'activité, ouvre ses logiciels."""
import json, math, os, signal, subprocess, sys, time
import djet_orchestre as O
from djet_orchestre_fen import *
from gi.repository import Gio
NOM = O.NOM; appelle = O.appelle; DOC = '<node><interface name="org.djetos.Orchestre"><method name="Fais"><arg type="as" direction="in"/><arg type="b" direction="out"/></method></interface></node>'
VUES = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "djetos-orchestre.json")          # ce qui ne vaut que pour cette session : activités déjà ouvertes, notifications coupées par nous
def session(**k):
    try: d = json.load(open(VUES))
    except (OSError, ValueError): d = {}
    if k: d.update(k); json.dump(d, open(VUES, "w"))
    return d
class Gardien:
    def __init__(s, chef):
        s.chef = c = chef; s.ordre = {}; s.suivies = {}; s.collees = {}; s.prevu = {}; s.libres = set(); s.essais = {}; s.nees = {}; s.tire = {}; c.rappel = lambda: (setattr(s, "prevu", {}), s.icone(), s.tout()); e = c.e; s.calme_a_nous = session().get("calme", False); s.pris = None; c.activites(True)
        e.connect("window-opened", lambda _e, w: s.arrive(w)); e.connect("window-closed", lambda _e, w: s.part(w)); e.connect("active-workspace-changed", lambda *_: s.change()); e.connect("active-window-changed", s.active); e.connect("workspace-created", lambda *_: s.bureaux(True)); e.connect("workspace-destroyed", lambda *_: s.bureaux()); Gdk.Screen.get_default().connect("monitors-changed", lambda *_: GLib.timeout_add(800, lambda: (s.tout(), False)[1]))
        [s.suit(w) for w in e.get_windows()]; s.menu = None; s.i = Gtk.StatusIcon(); s.i.set_title("DjetOS"); s.i.connect("activate", lambda *_: s.vue()); s.i.connect("popup-menu", s.clic_droit); s.i.connect("scroll-event", lambda _i, v: s.voisine(-1 if v.direction in (Gdk.ScrollDirection.UP, Gdk.ScrollDirection.LEFT) else 1)); s.icone(); GLib.timeout_add(1500, lambda: (s.change(False), s.tout(), False)[-1])
    # --- l'icône près de l'heure
    def ici(s): A = s.chef.activites(); i = s.chef.ici(); return A[i] if i < len(A) else None
    i = None
    def icone(s):
        if not s.i: return
        a = s.ici(); A = s.chef.c["activites"]; s.i.set_visible(len(A) > 1 or bool(a and a["seules"])); a and (s.i.set_from_pixbuf(pastille(a, 22)), s.i.set_tooltip_text(a["nom"]))
    def voisine(s, d): n = len(s.chef.bureaux()); i = s.chef.ici() + d; 0 <= i < n and s.chef.va(i); return True
    def clic_droit(s, _i, b, t):
        m = s.menu = Gtk.Menu()
        def ligne(n, f, coche=None): x = Gtk.MenuItem(label=n) if coche is None else Gtk.CheckMenuItem(label=n, active=coche); x.connect("activate", lambda *_: f()); m.append(x)
        for i, a in enumerate(s.chef.activites()): ligne(a["nom"], lambda i=i: s.chef.va(i), i == s.chef.ici())
        m.append(Gtk.SeparatorMenuItem()); a = s.ici(); a and ligne(tr("Les fenêtres se rangent seules"), lambda: s.seules(not a["seules"]), a["seules"]); ligne(tr("Ranger les fenêtres"), s.choix); ligne(tr("Régler mes activités"), lambda: subprocess.Popen(["djet-orchestre"], start_new_session=True)); m.show_all(); m.popup(None, None, Gtk.StatusIcon.position_menu, s.i, b, t)
    # --- ce qu'on demande de l'extérieur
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
        elif a[0] == "relire": c.c = O.lire(); c.activites(); c.nomme(); s.prevu = {}; s.icone(); s.change(False); s.tout()
        elif a[0] == "stop": s.calme(False); Gtk.main_quit()
        else: return a[0] == "rien"
        return True
    def vue(s): v = Surface.vivante; v.ferme() if isinstance(v, Vue) else Vue(s.chef, lambda i, n=False: subprocess.Popen(["djet-orchestre", "--regle", str(i), *(["--neuve"] if n else [])], start_new_session=True)).montre()
    def choix(s): v = Surface.vivante; v.ferme() if isinstance(v, Choix) else Choix(s.chef, s.seules).montre()
    def seules(s, oui): a = s.ici(); a and (a.update(seules=oui), s.chef.enregistre(False), s.prevu.clear(), s.libres.clear(), s.icone(), s.tout())
    # --- on change d'activité
    def bureaux(s, plus=False): s.chef.activites(plus); s.icone(); s.chef.nomme()
    def change(s, dit=True):
        a = s.ici(); s.icone()
        if not a: return
        dit and not isinstance(Surface.vivante, Vue) and len(s.chef.c["activites"]) > 1 and Annonce(a); s.calme(a["calme"])
        if a["lance"]:
            v = session().get("vues", [])
            if a["id"] not in v: session(vues=v + [a["id"]]); i = s.chef.ici(); GLib.timeout_add(500, lambda: (s.chef.ouvre(i), False)[1])
        GLib.timeout_add(120, lambda: (s.tout(), False)[1])
    def calme(s, oui):
        if oui and not s.calme_a_nous and not O.silencieux(): O.silence(True); s.calme_a_nous = True; session(calme=True)
        elif not oui and s.calme_a_nous: O.silence(False); s.calme_a_nous = False; session(calme=False)
    # --- une fenêtre arrive, bouge, part
    def suit(s, w):
        i = w.get_xid()
        if i in s.suivies or w.get_window_type() != Wnck.WindowType.NORMAL: return
        s.suivies[i] = [w.connect("geometry-changed", s.bouge), w.connect("state-changed", s.etat), w.connect("workspace-changed", lambda _w: s.plus_tard())]; s.collees[i] = s.chef.boite(w)
    def arrive(s, w):
        s.suit(w)
        if w.get_window_type() != Wnck.WindowType.NORMAL or w.is_skip_tasklist() or "voile" in (w.get_class_instance_name() or ""): return
        i = w.get_xid(); s.nees[i] = time.monotonic(); GLib.timeout_add(60, lambda: (s.accueille(w), False)[1])
    def accueille(s, w):
        c = s.chef; i = w.get_xid()
        if i not in s.suivies: return
        n = time.monotonic(); c.attentes = [x for x in c.attentes if x["fin"] > n]; q = c.app(w); A = c.activites(); t = next((x for x in c.attentes if x["app"] == q and q), None) or next((x for x in c.attentes if x["app"] is None), None) if c.attentes else None
        if t:
            c.attentes.remove(t); b = w.get_workspace(); b and b.get_number() != t["bureau"] and c.envoie(w, t["bureau"]); p = t["bureau"] < len(A) and not A[t["bureau"]]["seules"] and t["app"] and c.place(A[t["bureau"]], t["app"])
            if p: [GLib.timeout_add(d, lambda: (i in s.suivies and s.chef.boite(w) != p and c.pose(w, p), False)[1]) for d in (0, 700)]
        elif q:
            k = next((j for j, a in enumerate(A) if q in a["toujours"]), None)
            if k is not None and k != c.ici() and k < len(c.bureaux()) and w.get_transient() is None: c.envoie(w, k); GLib.timeout_add(150, lambda: (c.va(k), w.activate(c.heure()), False)[-1])
        s.plus_tard(80)
    def part(s, w): i = w.get_xid(); s.suivies.pop(i, 0); [d.pop(i, 0) for d in (s.collees, s.prevu, s.essais, s.nees, s.chef.vues, s.chef.miennes, s.chef.avant)]; s.libres.discard(i); s.plus_tard()
    def active(s, e, avant): avant and avant.get_window_type() == Wnck.WindowType.NORMAL and s.chef.photo(avant, True)
    def etat(s, w, masque, _n):
        i = w.get_xid()
        if masque & (Wnck.WindowState.MAXIMIZED_HORIZONTALLY | Wnck.WindowState.MAXIMIZED_VERTICALLY): (s.libres.add if w.is_maximized() and time.monotonic() - s.nees.get(i, 0) > 2 else s.libres.discard)(i)          # agrandie exprès : on la laisse, jusqu'à ce qu'elle reprenne sa taille
        s.plus_tard()
    def bouge(s, w):
        i = w.get_xid(); m = s.chef.miennes.get(i)
        if m and time.monotonic() - m[1] < .7: s.collees[i] = s.chef.boite(w); return
        if i not in s.tire: s.tire[i] = s.collees.get(i); GLib.timeout_add(70, s.surveille, w)
    def surveille(s, w):
        """on attend que la souris lâche la fenêtre"""
        if s.chef.x.souris()[2]: return True
        i = w.get_xid(); avant = s.tire.pop(i, None)
        if i not in s.suivies: return False
        GLib.timeout_add(90, lambda: (i in s.suivies and s.posee(w, avant), False)[1]); return False
    def posee(s, w, avant):
        i = w.get_xid(); c = s.chef; b = c.boite(w); s.collees[i] = b
        if b == avant or w.is_maximized() or w.is_minimized() or time.monotonic() - s.nees.get(i, 0) < 1.2 and i not in s.prevu: return
        if i in s.prevu and (s.ici() or {}).get("seules"): s.apres_geste(w, b); return
        z = c.zones()[c.ecran(w)]; R = O.reste(b, z, 12) if c.c["propose"] and w.is_active() and Surface.vivante is None else []
        if not R or O.reste(avant or (0, 0, 0, 0), z, 12) == R: return
        # une place déjà prise par une autre fenêtre collée n'est plus à prendre
        P = [c.boite(q) for q in c.fenetres(c.ici()) if q is not w]; R = [r for r in R if not any(abs(p[0] - r[0]) < 14 and abs(p[1] - r[1]) < 14 and abs(p[2] - r[2]) < 28 and abs(p[3] - r[3]) < 28 for p in P)]
        if R and P: v = Propose(c, w, R); v.montre() if not v.vide else v.ferme()
    # --- les fenêtres se rangent seules
    def plus_tard(s, ms=150):
        s.pris and GLib.source_remove(s.pris)
        def va(): s.pris = None; s.tout(); return False
        s.pris = GLib.timeout_add(ms, va)
    def rangeables(s): c = s.chef; L = [w for w in c.fenetres(c.ici()) if c.souple(w) and w.get_transient() is None and w.get_xid() not in s.libres]; return L
    def tout(s):
        a = s.ici(); c = s.chef
        if not a or not a["seules"]: s.prevu = {}; return
        L = s.rangeables(); s.prevu = {i: b for i, b in s.prevu.items() if i in {w.get_xid() for w in L}}; Z = c.zones()
        for k, z in enumerate(Z):
            M = {w.get_xid(): w for w in L if c.ecran(w) == k}; cle = (a["id"], k); T = [i for i in s.ordre.get(cle, []) if i in s.suivies]; T += [i for i in reversed(list(M)) if i not in T]; s.ordre[cle] = T; o = [i for i in T if i in M]          # une fenêtre réduite ou agrandie garde son tour
            if not o: continue
            n = min(len(o), O.capacite(z)); D = O.boites(a["forme"], n, z, O.convient(a["forme"], n, z, a["part"], c.c["marge"], [c.x.minimum(i)[0] for i in o[:n]]), c.c["marge"])
            for r, i in enumerate(o):
                b = D[min(r, n - 1)]; w = M[i]; e = c.boite(w)
                if s.prevu.get(i) != b: s.essais[i] = 0          # trois essais au plus : un logiciel peut refuser une taille
                s.prevu[i] = b
                if max(abs(x - y) for x, y in zip(e, b)) > 3 and s.essais.get(i, 0) < 3: s.essais[i] = s.essais.get(i, 0) + 1; c.pose(w, b); GLib.timeout_add(450, lambda: (s.plus_tard(), False)[1]) if s.essais[i] < 3 else None
    def apres_geste(s, w, b):
        """on a tiré un bord : le partage change ; on a déplacé la fenêtre : elle échange sa place"""
        a = s.ici(); c = s.chef; k = c.ecran(w); z = c.zones()[k]; i = w.get_xid(); p = s.prevu[i]; T = s.ordre.get((a["id"], k), []); o = [j for j in T if j in s.prevu]; s.essais = {}
        if abs(b[2] - p[2]) > 12 or abs(b[3] - p[3]) > 12:
            haut = z[3] > z[2] * 1.05; q, l = (1, 3) if haut else (0, 2); D = O.boites(a["forme"], min(len(o), O.capacite(z)), z, a["part"], c.c["marge"]); m = c.c["marge"]
            if len(D) > 1:
                premiere = abs(p[q] - D[0][q]) < 4; bord = b[q] + b[l] + m / 2 if premiere else b[q] - m / 2 if abs(b[q] - p[q]) > 12 else None
                if bord is not None: a["part"] = round(max(.2, min(.8, (bord - z[q]) / z[l])), 3); c.enregistre(False)
        elif i in o:
            X, Y, _b = c.x.souris(); j = next((j for j in o if j != i and O.dans(X, Y, [s.prevu[j]]) is not None), None)          # là où pointe la souris
            if j: x, y = T.index(i), T.index(j); T[x], T[y] = T[y], T[x]
        s.tout()
def garde():
    if appelle("rien") is not None: return
    couleurs(CSS3, True)
    if VOL: import djet_orchestre_vol as W; g = W.Gardien(W.Chef(), session)
    else: g = Gardien(Chef())
    def recoit(_c, _q, _o, _i, _m, p, r): L = p.unpack()[0]; r.return_value(GLib.Variant("(b)", (True,))) if L[:1] in (["vue"], ["choix"]) else None; v = g.fais(L); L[:1] in (["vue"], ["choix"]) or r.return_value(GLib.Variant("(b)", (bool(v),)))
    Gio.bus_own_name(Gio.BusType.SESSION, NOM, Gio.BusNameOwnerFlags.DO_NOT_QUEUE, lambda c, _n: c.register_object("/", Gio.DBusNodeInfo.new_for_xml(DOC).interfaces[0], recoit, None, None), None, lambda *_: Gtk.main_quit())
    # à la priorité ordinaire : plus haut, GTK reste bloqué en quittant sous Wayland
    for x in (signal.SIGTERM, signal.SIGINT): GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, x, lambda: (g.calme(False), Gtk.main_quit(), False)[-1])
    Gtk.main()
