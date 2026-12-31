"""ouvre un outil et appuie sur tout : erreurs Python, avertissements GTK, gels.  singe.py OUTIL SECONDES"""
import sys, time, runpy, os
T0 = time.time(); outil, duree = sys.argv[1], float(sys.argv[2]); sys.argv = [outil]
import gi; gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, GLib, Gdk
TAILLE = tuple(map(int, os.environ["TAILLE"].split("x"))) if os.environ.get("TAILLE") else None; NOMS = os.environ.get("NOMS"); CLAIR = os.environ.get("CLAIR"); vus, etat = set(), {"dernier": "ouverture", "t": None, "tic": time.time(), "n": 0, "textes": set(), "tours": 0, "pause": 0}
def dit(*a): print("@@", *a, file=sys.stderr, flush=True)
def tous(w):
    yield w
    if isinstance(w, Gtk.Container):
        for c in w.get_children(): yield from tous(c)
def texte(w):
    for x in tous(w):
        if isinstance(x, Gtk.Label) and x.get_text().strip(): return x.get_text().strip()[:50]
        if isinstance(x, Gtk.Image) and x.get_icon_name()[0]: return "icone:" + x.get_icon_name()[0]
    return w.get_tooltip_text() or ""
def tic():
    m = time.time(); ecart = m - etat["tic"] - .15
    if ecart > .4: dit(f"GEL {ecart:.1f}s après « {etat['dernier']} »")
    fs = [f for f in Gtk.Window.list_toplevels() if f.get_mapped() and f.get_window_type() == Gtk.WindowType.TOPLEVEL]
    if fs and etat["t"] is None: etat["t"] = m; dit(f"FENETRE {m-T0:.2f}")
    for f in fs if etat["t"] else []:
        if TAILLE and not isinstance(f, Gtk.FileChooserDialog):
            s = f.get_size(); k = ("trop", f.get_title(), etat["dernier"])
            if (s[0] > TAILLE[0] or s[1] > TAILLE[1]) and k not in vus: vus.add(k); dit("TROP", s, repr(f.get_title()), "après", etat["dernier"])
        for w in tous(f):
            t = w.get_text() if isinstance(w, Gtk.Label) else w.get_placeholder_text() if isinstance(w, Gtk.Entry) else w.get_title() if isinstance(w, Gtk.Window) else None
            if CLAIR and isinstance(w, (Gtk.Label, Gtk.Entry)) and t and w.get_mapped() and w.is_sensitive():
                c = w.get_style_context().get_color(w.get_state_flags()); l = .2126 * c.red ** 2.2 + .7152 * c.green ** 2.2 + .0722 * c.blue ** 2.2; p = w; ok = l < .3
                while p and not ok: x = p.get_style_context(); ok = isinstance(p, Gtk.Button) and (x.has_class("suggested-action") or x.has_class("destructive-action") or getattr(p, "get_active", bool)()) or x.has_class("pastille"); p = p.get_parent()
                if not ok and (t, "pale") not in vus: vus.add((t, "pale")); dit("PALE", repr(t[:60]), f"{l:.2f}", w.get_style_context().list_classes(), w.get_parent().get_style_context().list_classes())
            if NOMS and isinstance(w, (Gtk.Button, Gtk.Entry, Gtk.Switch, Gtk.ComboBox, Gtk.Scale, Gtk.TextView)) and w.get_mapped() and not isinstance(f, Gtk.FileChooserDialog):
                a = w.get_accessible(); rel = a.ref_relation_set(); nom = (a.get_name() or "").strip() or rel.contains(8) or texte(w) and not texte(w).startswith("icone:") or isinstance(w, Gtk.Entry) and w.get_placeholder_text()
                if not nom:
                    p = w; ch = []
                    while p and len(ch) < 4: ch.append(type(p).__name__); p = p.get_parent()
                    k = (f.get_title(), texte(w), *ch)
                    if k not in vus: vus.add(k); dit("SANSNOM", k)
            for t in (t, w.get_tooltip_text()):
                if t and t not in etat["textes"]: etat["textes"].add(t); dit("TEXTE", repr(t))
    if m - T0 > duree: dit(f"FIN {etat['n']} gestes"); os._exit(0)
    if etat["t"] and m - etat["t"] > 1.2 and m > etat["pause"]:
        fs.sort(key=lambda f: (isinstance(f, Gtk.Dialog) or f.get_modal(), f.is_active()), reverse=True); geste(fs)
    etat["tic"] = time.time(); return True
def geste(fs):
    for f in fs[:3]:
        if isinstance(f, Gtk.FileChooserDialog): choisit(f); return
        frais = []
        for w in tous(f):
            if not (w.get_mapped() and w.is_sensitive()): continue
            k = (type(w).__name__, f.get_title(), texte(w), w.get_name())
            if k in vus: continue
            if isinstance(w, (Gtk.Button, Gtk.ComboBox, Gtk.Switch, Gtk.Entry, Gtk.ListBoxRow, Gtk.FlowBoxChild, Gtk.Notebook, Gtk.Scale)):
                frais.append((isinstance(w, Gtk.RadioButton) + 2 * (k[2] in ("Fermer", "Quitter", "Annuler", "Terminer")), len(frais), k, w))
        if frais:
            onglet, _i, k, w = min(frais, key=lambda x: x[:2]); vus.add(k); etat["n"] += 1; etat["dernier"] = f"{k[0]} {k[2]!r} dans {k[1]!r}"
            if onglet: etat["pause"] = time.time() + .7
            GLib.timeout_add(1, joue, w); return
        if f is fs[0] and isinstance(f, Gtk.Dialog): break
    if fs and (isinstance(fs[0], Gtk.Dialog)): etat["dernier"] = "fermer dialogue"; fs[0].response(Gtk.ResponseType.CANCEL)
    elif fs and etat["tours"] < 3:          # le contenu a pu changer : on repasse par les onglets
        etat["tours"] += 1; [vus.discard(k) for k in list(vus) if k[0] == "RadioButton"]
def choisit(f):
    import fnmatch, mimetypes
    H = os.environ["HOME"]; a = f.get_action(); etat["dernier"] = "fichier choisi"; etat["choix"] = etat.get("choix", 0) + 1
    if etat["choix"] % 4 == 0: f.response(Gtk.ResponseType.CANCEL); return
    if a == Gtk.FileChooserAction.SELECT_FOLDER: f.set_filename(H + "/Images")
    elif a == Gtk.FileChooserAction.OPEN:
        T = [os.path.join(d, x) for s in ("Documents", "Images", "Vidéos", "Musique", "Téléchargements") for d, _s, X in os.walk(f"{H}/{s}") for x in sorted(X)]; P = []
        for g in f.list_filters()[:1]:
            for genre, v in g.to_gvariant().unpack()[1]: P.append((genre, v))
        T = [t for t in T if not P or any(fnmatch.fnmatch(t.lower(), v.lower()) if g == 0 else fnmatch.fnmatch(mimetypes.guess_type(t)[0] or "", v) for g, v in P)]
        if not T: dit("PAS DE FICHIER pour", P); f.response(Gtk.ResponseType.CANCEL); return
        f.set_filename(T[etat["choix"] % len(T)])
    def ok(): dit("CHOIX", f.get_filename()); f.response(next((r for r in (Gtk.ResponseType.ACCEPT, Gtk.ResponseType.OK) if f.get_widget_for_response(r)), Gtk.ResponseType.ACCEPT)); return False
    etat["pause"] = time.time() + 1; GLib.timeout_add(600, ok)
def joue(w):
    d = time.time(); q = etat["dernier"]; dit("GESTE", q)
    try:
        if isinstance(w, Gtk.Entry):
            if isinstance(w, Gtk.SpinButton): w.spin(Gtk.SpinType.STEP_FORWARD, 1)
            else: w.set_text("test 12"); w.activate()
        elif isinstance(w, Gtk.Button): w.clicked()
        elif isinstance(w, Gtk.Switch): w.set_active(not w.get_active())
        elif isinstance(w, Gtk.ComboBox): n = w.get_model().iter_n_children(None) if w.get_model() else 0; n > 1 and w.set_active((w.get_active() + 1) % n)
        elif isinstance(w, Gtk.Notebook): [w.set_current_page(i) for i in range(w.get_n_pages())]
        elif isinstance(w, Gtk.Scale): a = w.get_adjustment(); w.set_value((a.get_lower() + a.get_upper()) / 2)
        else: w.activate()
    except Exception as e: dit("ERREUR geste", repr(e))
    d = time.time() - d
    if d > .35 : dit(f"LENT {d:.1f}s {q}")
    return False
GLib.timeout_add(150, tic)
runpy.run_path(outil, run_name="__main__")
dit("SORTIE", etat["n"], "gestes, après", etat["dernier"])
