"""Quelle page est à l'écran, et où est le curseur ? Demandé au navigateur par le service d'accessibilité.
Un programme à part, sans fil ni fenêtre : ce service supporte mal d'être partagé, et s'il se bloque, La clef continue."""
import json, os, select, subprocess, sys, time
class Guetteur:
    """côté La clef : pose la question, n'attend jamais plus de quelques secondes"""
    p = None
    def demande(s, titre, attente=11):
        try:
            if s.p is None or s.p.poll() is not None: s.p = subprocess.Popen([sys.executable or "/usr/bin/python3", os.path.abspath(__file__)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            s.p.stdin.write((json.dumps(titre) + "\n").encode()); s.p.stdin.flush(); fin = time.time() + attente; b = b""
            while not b.endswith(b"\n"):
                if not select.select([s.p.stdout], [], [], max(0, fin - time.time()))[0]: raise TimeoutError
                c = os.read(s.p.stdout.fileno(), 65536)
                if not c: raise TimeoutError
                b += c
            return tuple(json.loads(b))      # adresse, genre de la case, et où elle est : après Tab, on attend qu'elle change
        except (OSError, ValueError, TimeoutError): s.arrete(); return None, None, ""
    def arrete(s):
        if s.p: s.p.kill(); s.p.wait(); s.p.stdin.close(); s.p.stdout.close(); s.p = None
def sert():
    import gi; gi.require_version("Atspi", "2.0"); from gi.repository import Atspi, GLib
    Atspi.init(); Atspi.set_timeout(800, 3000); S = Atspi.StateType; R = Atspi.Role; bureau = Atspi.get_desktop(0); garde = ["", None]; fin = [0]
    def docs(o, p=0):
        if o is None or p > 45 or time.time() > fin[0]: return None
        try:
            r = o.get_role()
            if r == R.DOCUMENT_WEB: return o if o.get_state_set().contains(S.SHOWING) else None
            if r in (R.MENU_BAR, R.TOOL_BAR, R.TABLE, R.LIST, R.PAGE_TAB, R.PUSH_BUTTON, R.LABEL, R.ENTRY): return None
            for i in range(min(o.get_child_count(), 200)):
                d = docs(o.get_child_at_index(i), p + 1)
                if d: return d
        except GLib.Error: pass
    def curseur(o, p=0):
        """vrai : case de mot de passe ; faux : une autre case ; « autre » : un lien, un bouton"""
        if o is None or p > 60 or time.time() > fin[0]: return None
        try:
            r = o.get_role()
            if r in (R.PASSWORD_TEXT, R.ENTRY, R.TEXT, R.LINK, R.PUSH_BUTTON, R.TOGGLE_BUTTON, R.CHECK_BOX, R.RADIO_BUTTON, R.COMBO_BOX, R.IMAGE) and o.get_state_set().contains(S.FOCUSED): e = o.get_extents(Atspi.CoordType.WINDOW); return [r == R.PASSWORD_TEXT if r in (R.PASSWORD_TEXT, R.ENTRY, R.TEXT) else "autre", f"{r} {e.x} {e.y} {e.width}"]
            for i in range(min(o.get_child_count(), 400)):
                d = curseur(o.get_child_at_index(i), p + 1)
                if d is not None: return d
        except GLib.Error: pass
    def lue(d): A = d.get_document_attributes() or {}; return A.get("URI") or A.get("DocURL") or d.get_document_attribute_value("DocURL") or ""
    def page(titre):
        t, d = garde; (d or bureau).clear_cache()         # sans quoi il répondrait avec les états d'avant
        if d is not None and t == titre:          # la page d'il y a un instant : inutile de la rechercher dans tout le navigateur
            try:
                if d.get_state_set().contains(S.SHOWING) and lue(d): return lue(d), curseur(d)
            except GLib.Error: pass
        garde[:] = ["", None]
        for i in range(bureau.get_child_count()):
            try:
                a = bureau.get_child_at_index(i)
                for j in range(a.get_child_count() if a else 0):
                    f = a.get_child_at_index(j)
                    if f is None or (f.get_name() or "").strip() != titre.strip(): continue
                    d = docs(f)
                    if d: garde[:] = [titre, d]; return lue(d), curseur(d)
                    return "", curseur(f)
            except GLib.Error: pass
        return None, None
    c = GLib.MainContext.default(); rien = [None, ""]
    for l in iter(sys.stdin.readline, ""):
        while c.pending(): c.iteration(False)
        fin[0] = time.time() + 9
        try: r = page(json.loads(l))
        except Exception: r = None, None
        print(json.dumps([r[0], *(r[1] or rien)]), flush=True)
if __name__ == "__main__": sert()
