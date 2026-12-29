"""Traductions des outils DjetOS : le français est la langue d'origine."""
import json, os
def _code():
    for v in ("LC_ALL", "LC_MESSAGES", "LANG"):
        if os.environ.get(v): return os.environ[v][:2].lower()
    return "fr"
CODE = _code()
T = {}
if CODE != "fr":
    for c in (CODE, "en"):          # langue inconnue : anglais
        try: T = json.load(open(f"/usr/share/djetos/langues/{c}.json")); break
        except OSError: pass
def tr(s): return T.get(s, s)
def sens(Gtk):                      # arabe : interface de droite à gauche
    if CODE == "ar": Gtk.Widget.set_default_direction(Gtk.TextDirection.RTL)
    from gi.repository import GObject
    GObject.add_emission_hook(Gtk.Widget, "map", lambda w: nommer(w, Gtk))
def _texte(w, Gtk):
    if isinstance(w, Gtk.Label): return w.get_text().strip()
    if isinstance(w, Gtk.Container) and not isinstance(w, (Gtk.Entry, Gtk.TextView, Gtk.Switch, Gtk.Button)): return next((t for t in (_texte(c, Gtk) for c in w.get_children()) if t), "")
    return ""
def nommer(w, Gtk):
    """pour le lecteur d'écran : une commande sans nom prend celui de l'étiquette d'à côté"""
    try:
        if isinstance(w, (Gtk.Entry, Gtk.TextView, Gtk.Switch, Gtk.Range, Gtk.ComboBox, Gtk.Button)) and not isinstance(w, Gtk.Scrollbar):
            a = w.get_accessible(); p = w.get_property("placeholder-text") if isinstance(w, Gtk.Entry) else ""
            if not (a.get_name() or "").strip() and not w.list_mnemonic_labels():
                n = (p or w.get_tooltip_text() or "").strip(); x = w
                for _ in range(4):
                    if n or not x.get_parent() or isinstance(x, Gtk.Window): break
                    q = x.get_parent(); C = q.get_children()
                    if isinstance(q, Gtk.Grid): r = q.child_get_property(x, "top-attach"); L = [c for c in C if q.child_get_property(c, "top-attach") == r] or C
                    elif x in C: i = C.index(x); L = C[i + 1:] + C[:i][::-1] if isinstance(w, Gtk.Switch) else C[:i][::-1]
                    else: L = []
                    n = next((t for t in (_texte(c, Gtk) for c in L if c is not x) if t), ""); x = q
                n = n or (w.get_toplevel().get_title() or "" if isinstance(w.get_toplevel(), Gtk.Window) else "")
                n and a.set_name(n)
    except Exception: pass   # un nom manquant ne doit jamais gêner l'outil
    return True
