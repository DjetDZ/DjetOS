"""la demande de mot de passe (djet-sesame), avec un faux polkit sur un bus à part ; un écran doit être ouvert sur DISPLAY.  sesame.py"""
import importlib.machinery, importlib.util, os, subprocess as S, sys, time
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUTIL = "/usr/local/bin/djet-sesame" if os.path.exists("/usr/local/bin/djet-sesame") and "ici" not in sys.argv else R + "/files/djet-sesame"
if "DANS" not in os.environ: sys.exit(S.run(["dbus-run-session", "--", sys.executable, *sys.argv], env={**os.environ, "DANS": "1", "LANG": "fr_FR.UTF-8", "XDG_SESSION_ID": "7"}).returncode)
os.environ["DBUS_SYSTEM_BUS_ADDRESS"] = os.environ["DBUS_SESSION_BUS_ADDRESS"]
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("PolkitAgent", "1.0")
from gi.repository import Gio, GLib, GObject, PolkitAgent
n = 0
def ok(x, t):
    global n
    if not x: print("RATÉ :", t); sys.exit(1)
    n += 1
def attends(f, s=6):
    d = time.time(); c = GLib.MainContext.default()
    while not f() and time.time() - d < s: c.iteration(False) or time.sleep(.01)
    return f()
if len(sys.argv) > 1 and sys.argv[1] == "etranger":          # un autre programme se fait passer pour polkit
    c = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    try: c.call_sync(sys.argv[2], "/org/djetos/Sesame", "org.freedesktop.PolicyKit1.AuthenticationAgent", "BeginAuthentication", GLib.Variant("(sssa{ss}sa(sa{sv}))", ("a", "piège", "", {}, "k", [])), None, 0, 4000, None); print("accepté")
    except GLib.Error as e: print("refusé" if "NotAuthorized" in e.message else e.message)
    sys.exit()
class Session(GObject.Object):          # ce que fait libpolkit-agent, sans son programme root
    __gsignals__ = {"request": (0, None, (str, bool)), "completed": (0, None, (bool,)), "show-error": (0, None, (str,)), "show-info": (0, None, (str,))}
    uids = []
    @staticmethod
    def new(qui, cookie): s = Session(); s.mort = False; Session.uids.append(qui.get_uid()); return s
    def initiate(self): GLib.idle_add(lambda: (self.mort or self.emit("request", "Password: ", False), False)[1])
    def response(self, t): GLib.idle_add(lambda: (self.emit("completed", t == "bon"), False)[1])
    def cancel(self): self.mort = True
PolkitAgent.Session = Session
X = '<node><interface name="org.freedesktop.PolicyKit1.Authority"><method name="RegisterAuthenticationAgent"><arg type="(sa{sv})" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/></method></interface></node>'
c = Gio.DBusConnection.new_for_address_sync(os.environ["DBUS_SESSION_BUS_ADDRESS"], Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None); inscrits = []
def appel(_c, de, _o, _i, _m, a, r): inscrits.append((de, a.unpack())); r.return_value(None)
def nom(k): return c.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", k, GLib.Variant("(su)", ("org.freedesktop.PolicyKit1", 0)) if k == "RequestName" else GLib.Variant("(s)", ("org.freedesktop.PolicyKit1",)), None, 0, 3000, None)
import threading, warnings; warnings.simplefilter("ignore")
def serveur():          # dans son fil : l'agent s'inscrit par un appel qui bloque
    x = GLib.MainContext.new(); x.push_thread_default(); c.register_object("/org/freedesktop/PolicyKit1/Authority", Gio.DBusNodeInfo.new_for_xml(X).interfaces[0], appel, None, None); pret.set(); GLib.MainLoop.new(x, False).run()
pret = threading.Event(); threading.Thread(target=serveur, daemon=True).start(); pret.wait(); nom("RequestName")
l = importlib.machinery.SourceFileLoader("sesame", OUTIL); m = importlib.util.module_from_spec(importlib.util.spec_from_loader("sesame", l)); l.exec_module(m); m.REPOS = 9999
a = m.Agent(); ok(inscrits and inscrits[0][1][0] == ("unix-session", {"session-id": "7"}) and inscrits[0][1][1] == "fr_FR.UTF-8", "inscription")
fait = []
def demande(cookie, ids=((0,),)):
    c.call(a.c.get_unique_name(), m.OBJET, m.IFACE, "BeginAuthentication", GLib.Variant("(sssa{ss}sa(sa{sv}))", ("x", "Mettre à jour DjetOS", "", {}, cookie, [("unix-user", {"uid": GLib.Variant("u", u[0])}) for u in ids])), None, 0, 20000, None, lambda s, r: fait.append((cookie, s.call_finish(r).unpack())))
    ok(attends(lambda: cookie in a.d and a.d[cookie].attend), "fenêtre " + cookie); return a.d[cookie]
p = S.Popen([sys.executable, __file__, "etranger", a.c.get_unique_name()], stdout=S.PIPE, text=True, env=os.environ); attends(lambda: p.poll() is not None); ok(p.stdout.read().strip() == "refusé" and not a.d, "seul polkit est écouté")
d = demande("un"); ok(d.f.get_title() == "Mot de passe demandé" and not d.e.get_visibility(), "texte et saisie cachée"); attends(lambda: False, .6); h = d.f.get_size()[1]; ok(h < 200, f"hauteur {h}")
d.e.set_text("faux"); d.envoie(); ok(attends(lambda: d.attend and d.m.get_text()) == "Ce n'est pas le bon mot de passe.", "mauvais mot de passe"); ok(d.e.get_text() == "" and not fait, "champ vidé, polkit attend toujours")
d.e.set_text("bon"); d.envoie(); ok(attends(lambda: fait) and fait == [("un", ())] and not a.d, "bon mot de passe")
d = demande("deux")
for i in range(3): attends(lambda: d.attend); d.e.set_text("faux"); d.envoie(); attends(lambda: d.attend or d.clos)
ok(attends(lambda: len(fait) == 2), "trois erreurs : la demande s'arrête")
d = demande("trois"); d.annule(); ok(attends(lambda: len(fait) == 3), "annuler")
d = demande("quatre"); c.call_sync if 0 else c.call(a.c.get_unique_name(), m.OBJET, m.IFACE, "CancelAuthentication", GLib.Variant("(s)", ("quatre",)), None, 0, 5000, None, None); ok(attends(lambda: len(fait) == 4) and not a.d, "polkit annule")
import pwd; autre = next(p.pw_uid for p in pwd.getpwall() if p.pw_uid not in (0, os.getuid())); d = demande("cinq", ((0,), (autre,))); ok(d.qui is not None, "choix du compte"); u = Session.uids[-1]; d.qui.set_active(1); ok(attends(lambda: d.attend) and Session.uids[-1] != u, "changer de compte"); d.annule(); attends(lambda: len(fait) == 5)
k = len(inscrits); nom("ReleaseName"); attends(lambda: False, .3); a.maitre = "ancien"; nom("RequestName"); ok(attends(lambda: len(inscrits) > k), "polkit redémarré : l'agent se réinscrit")
print(n, "vérifications réussies")
