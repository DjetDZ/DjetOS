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
