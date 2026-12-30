"""Le petit service qui écoute quand Le salon est fermé : léger, sans fenêtre ni caméra. Il n'ouvre une fenêtre que si un proche appelle."""
import os, re, subprocess, sys, time
from gi.repository import GLib
import djet_salon as S
def ouvert():
    """la fenêtre du salon est ouverte : c'est elle qui sonnera"""
    try: return os.path.exists("/proc/" + open(S.OUVERT).read().strip()) and b"salon" in open("/proc/" + open(S.OUVERT).read().strip() + "/cmdline", "rb").read()
    except OSError: return False
def veille():
    B = GLib.MainLoop(); vus = {}; enfants = {}
    def dit(q, p, d):
        s = d.get("salle")
        if q == "raccroche": [e.terminate() for (x, _), e in list(enfants.items()) if x == p["secret"]]; return
        if q != "sonne" or not re.fullmatch(r"[0-9a-f]{64}", str(s)): return
        if s in vus or ouvert(): return
        vus[s] = time.time()
        sonnette.envoie(p, "ici"); e = enfants[p["secret"], s] = subprocess.Popen([sys.executable, os.path.abspath(sys.argv[0]), "--sonne", p["nom"]])
        def fin(_p, c): enfants.pop((p["secret"], s), None); oui = os.waitstatus_to_exitcode(c) == 10 if c >= 0 else False; c == 15 or sonnette.envoie(p, "pris" if oui else "refus"); oui and subprocess.Popen([sys.executable, os.path.abspath(sys.argv[0]), "--salle", s], start_new_session=True)
        GLib.child_watch_add(GLib.PRIORITY_DEFAULT, e.pid, fin)
    sonnette = S.Sonnette(S.Relais(), dit); h = [None]
    def relit():
        try: t = os.stat(S.DOS + "/proches.json").st_mtime
        except OSError: t = 0
        if t != h[0]: h[0] = t; sonnette.relit()
        return True
    GLib.timeout_add_seconds(20, relit); B.run()
