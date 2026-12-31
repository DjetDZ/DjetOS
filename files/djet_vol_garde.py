"""L'envol, le gardien : le seul programme de DjetOS qui voit et dirige les fenêtres sous Wayland. Il garde aussi la configuration de labwc à jour."""
import json, os, signal, struct, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gi.repository import Gio, GLib
from pywayland.client import Display
from pywayland.protocol.wayland import WlOutput, WlSeat
from protocoles.wlr_foreign_toplevel_management_unstable_v1 import ZwlrForeignToplevelManagerV1
from protocoles.ext_workspace_v1 import ExtWorkspaceManagerV1
from protocoles.ext_idle_notify_v1 import ExtIdleNotifierV1
from protocoles.wlr_gamma_control_unstable_v1 import ZwlrGammaControlManagerV1
from protocoles.ext_data_control_v1 import ExtDataControlManagerV1
import djet_vol_reglages as R
from djet_vol import NOM
IFACE = f'<node><interface name="{NOM}"><method name="Fais"><arg type="as" direction="in"/><arg type="s" direction="out"/></method><signal name="Change"><arg type="s"/><arg type="u"/></signal></interface></node>'
MUETS = ("djet-voile",)
class Oreille:
    """pose des réponses aux événements ; la bibliothèque n'accepte que celles qui ne rendent rien"""
    def __init__(s, o): s.d = o.dispatcher
    def __setitem__(s, k, f):
        def g(*a): f(*a)
        s.d[k] = g
class Gardien:
    def __init__(s, change=lambda *_: None):
        s.change = change; s.F = {}; s.ordre = []; s.n = 0; s.B = []; s.sorties = {}; s.repos = None; s.choix = 0; s.teintes = {}; s.kelvin = 6500; s.T = R.touches(); s.a_caler = {}
        s.d = Display(); s.d.connect(); s.r = s.d.get_registry(); Oreille(s.r)["global"] = s._global; Oreille(s.r)["global_remove"] = s._parti; s.seat = s.tl = s.ws = s.gam = None; s.d.roundtrip(); s.d.roundtrip(); s.d.roundtrip()
        for f in s.F.values(): f["bureau"] = s.ici() if f["bureau"] is None else f["bureau"]
    # --- le serveur annonce ce qu'il sait faire
    def _global(s, r, i, n, v):
        if n == WlSeat.name and not s.seat: s.seat = r.bind(i, WlSeat, min(v, 5)); s._assis()
        elif n == WlOutput.name: o = r.bind(i, WlOutput, min(v, 4)); s.sorties[i] = {"o": o, "nom": str(i)}; Oreille(o)["name"] = lambda _o, t, i=i: s.sorties[i].__setitem__("nom", t); Oreille(o)["mode"] = lambda _o, k, l, h, _r, i=i: s._definition(i, k, l, h); s.kelvin != 6500 and GLib.idle_add(lambda: (s.teinte(s.kelvin), False)[1])
        elif n == ZwlrForeignToplevelManagerV1.name: s.tl = r.bind(i, ZwlrForeignToplevelManagerV1, min(v, 3)); Oreille(s.tl)["toplevel"] = s._fenetre
        elif n == ExtWorkspaceManagerV1.name: s.ws = r.bind(i, ExtWorkspaceManagerV1, 1); Oreille(s.ws)["workspace"] = s._bureau
        elif n == ZwlrGammaControlManagerV1.name: s.gam = r.bind(i, ZwlrGammaControlManagerV1, 1)
        elif n == ExtIdleNotifierV1.name: s.idle = r.bind(i, ExtIdleNotifierV1, 1); s._assis()
        elif n == ExtDataControlManagerV1.name: s.dc = r.bind(i, ExtDataControlManagerV1, 1); s._assis()
    idle = dc = note = appareil = None
    def _assis(s):
        """ce qui demande à la fois le poste (clavier, souris) et un protocole, dans l'ordre où ils arrivent"""
        if s.seat and s.idle and not s.note:
            s.note = s.idle.get_idle_notification(1000, s.seat); Oreille(s.note)["idled"] = lambda *_: setattr(s, "repos", time.monotonic() - 1); Oreille(s.note)["resumed"] = lambda *_: setattr(s, "repos", None)
        if s.seat and s.dc and not s.appareil:
            s.appareil = s.dc.get_data_device(s.seat); s.offres = []
            def choisi(_a, offre):
                s.choix = time.monotonic() if offre is not None else 0
                offre is not None and s.offres.append(offre); [o.destroy() for o in s.offres[:-1]]; s.offres = s.offres[-1:]
            Oreille(s.appareil)["data_offer"] = lambda _a, o: None; Oreille(s.appareil)["selection"] = lambda _a, o: o is not None and o.destroy(); Oreille(s.appareil)["primary_selection"] = choisi
    def _definition(s, i, courant, l, h):
        """xfdesktop ne redessine pas le fond quand seule la hauteur de l'écran change : on le relance"""
        if not courant & 1 or i not in s.sorties: return
        a = s.sorties[i].get("taille"); s.sorties[i]["taille"] = (l, h)
        if a and a[0] == l and a[1] != h: GLib.timeout_add(900, lambda: (subprocess.Popen("pkill -x -u $(id -u) xfdesktop && sleep .3 && exec xfdesktop", shell=True, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL), False)[1])
    def _parti(s, _r, i): s.sorties.pop(i, None); s.teintes.pop(i, None)
    # --- les fenêtres
    def _fenetre(s, _m, h):
        s.n += 1; f = {"id": s.n, "h": h, "app": "", "titre": "", "active": False, "reduite": False, "agrandie": False, "plein": False, "bureau": s.ici() if s.B else None, "ecran": "", "parent": False, "place": "", "pret": False}; s.F[s.n] = f; D = Oreille(h); i = s.n
        D["title"] = lambda _h, t: f.__setitem__("titre", t or ""); D["app_id"] = lambda _h, t: f.__setitem__("app", t or ""); D["parent"] = lambda _h, p: f.__setitem__("parent", p is not None)
        def etat(_h, L):
            E = set(struct.unpack(f"{len(L) // 4}I", L))
            av = f["active"]; f.update(agrandie=0 in E, reduite=1 in E, active=2 in E, plein=3 in E)
            if f["active"] and not av:
                [g.__setitem__("active", False) for g in s.F.values() if g is not f]; i in s.ordre and s.ordre.remove(i); s.ordre.insert(0, i)
                GLib.timeout_add(150, lambda: (f["active"] and not f["reduite"] and s.B and f.__setitem__("bureau", s.ici()), False)[1])          # on n'utilise qu'une fenêtre du bureau affiché ; mais son nom arrive parfois avant le changement de bureau
        D["state"] = etat; D["output_enter"] = lambda _h, o: f.__setitem__("ecran", next((x["nom"] for x in s.sorties.values() if x["o"] is o), f["ecran"]))
        def pret(_h):
            neuf = not f["pret"]; f["pret"] = True; neuf and i not in s.ordre and s.ordre.append(i); s.change("neuve" if neuf else "etat", i)
        D["done"] = pret
        def fini(_h): s.F.pop(i, None); i in s.ordre and s.ordre.remove(i); h.destroy(); s.change("fermee", i)
        D["closed"] = fini
    def liste(s): return [{k: v for k, v in s.F[i].items() if k not in ("h", "pret")} for i in s.ordre if i in s.F and s.F[i]["app"] not in MUETS and s.F[i]["pret"]]
    # --- les bureaux
    def _bureau(s, _m, w):
        b = {"w": w, "nom": "", "ici": False}; s.B.append(b); D = Oreille(w); D["name"] = lambda _w, t: b.__setitem__("nom", t)
        def etat(_w, e):
            av = b["ici"]; b["ici"] = bool(e & 1)
            if b["ici"] and not av: GLib.idle_add(lambda: (s.change("bureau", s.B.index(b) if b in s.B else 0), False)[1])
        D["state"] = etat; D["removed"] = lambda _w: (b in s.B and s.B.remove(b), w.destroy())
    def ici(s): return next((i for i, b in enumerate(s.B) if b["ici"]), 0)
    # --- les ordres
    def fait(s): s.d.flush(); s.d.roundtrip()
    def geste(s, *G):
        k = [x for g in G if g in s.T for x in ("-k", s.T[g])]
        if not k: return False
        r = subprocess.run(["wtype", *k], capture_output=True, timeout=6).returncode == 0; s.fait(); return r
    def devant(s, i):
        f = s.F.get(i)
        if not f: return False
        b = f["bureau"]
        if b is not None and b != s.ici() and b < len(s.B): s.va(b)
        f["reduite"] and f["h"].unset_minimized(); f["h"].activate(s.seat)
        for _ in range(12):
            s.fait()
            if f["active"]: return True
            time.sleep(.02)
        return f["active"]
    def va(s, i):
        if not 0 <= i < len(s.B): return False
        s.B[i]["w"].activate(); s.ws.commit()
        for _ in range(12):
            s.fait()
            if s.ici() == i: return True
            time.sleep(.02)
        return False
    def envoie(s, i, b):
        """une fenêtre change de bureau : on la prend, on l'envoie, on rend la main à celle d'avant"""
        f = s.F.get(i); av = next((x for x in s.ordre if s.F[x]["active"]), None)
        if not f or f["bureau"] == b: return bool(f)
        ici = s.ici(); s.devant(i) and s.geste(f"envoie{b}"); f["bureau"] = b; s.ici() != ici and s.va(ici); av and av != i and s.F.get(av, {}).get("bureau") == ici and s.devant(av); return True
    def pose(s, i, region):
        f = s.F.get(i)
        if not f or not s.devant(i): return False
        f["place"] = "" if region == "libre" else region
        if R.bords(region): s.a_caler[i] = R.bords(region); s.calage and GLib.source_remove(s.calage); s.calage = GLib.timeout_add(280, s.cale)
        return s.geste(region)
    calage = 0
    def cale(s):
        """le temps que les logiciels aient pris leur taille : ceux qui débordent reviennent dans l'écran"""
        s.calage = 0; L, s.a_caler = s.a_caler, {}; av = next((x for x in s.ordre if s.F[x]["active"]), None)
        for i, g in L.items():
            if i in s.F and s.F[i]["bureau"] == s.ici() and not s.F[i]["reduite"] and s.devant(i): s.geste(*g)
        av and s.devant(av); return False
    def bureau_vide(s):
        """montre le bureau, puis remet les fenêtres"""
        V = [i for i in s.ordre if s.F[i]["bureau"] == s.ici() and not s.F[i]["reduite"]]
        if V: s.caches = V; [s.F[i]["h"].set_minimized() for i in V]
        else: [s.F[i]["h"].unset_minimized() for i in reversed(getattr(s, "caches", [])) if i in s.F]; s.caches = []
        s.fait(); return True
    def teinte(s, k):
        """réchauffe l'écran. Le serveur rend les couleurs normales si nous disparaissons"""
        if not s.gam: return 0
        s.kelvin = k
        if k >= 6500: [t["g"].destroy() for t in s.teintes.values()]; s.teintes = {}; s.fait(); return len(s.sorties)
        import djet_refuge; m = djet_refuge.rgb(k); n = 0
        for i, o in list(s.sorties.items()):
            t = s.teintes.get(i)
            if not t: t = s.teintes[i] = {"g": s.gam.get_gamma_control(o["o"]), "n": 0}; Oreille(t["g"])["gamma_size"] = lambda _g, z, t=t: t.__setitem__("n", z); Oreille(t["g"])["failed"] = lambda _g, i=i: s.teintes.pop(i, None); s.fait()
            if t["n"] < 2: continue
            f = os.memfd_create("teinte"); z = t["n"]; os.write(f, b"".join(struct.pack(f"{z}H", *(round(65535 * j / (z - 1) * c) for j in range(z))) for c in m)); os.lseek(f, 0, 0); t["g"].set_gamma(f); s.fait(); os.close(f); n += 1
        return n
    def fais(s, a):
        n = lambda k=1: int(a[k]) if len(a) > k and a[k].lstrip("-").isdigit() else 0; o = a[0] if a else ""
        if o == "fenetres": s.fait(); return s.liste()
        if o == "devant": return s.devant(n())
        if o in ("ferme", "reduit", "agrandit", "rapetisse"):
            f = s.F.get(n()); f and {"ferme": f["h"].close, "reduit": f["h"].set_minimized, "agrandit": f["h"].set_maximized, "rapetisse": f["h"].unset_maximized}[o](); s.fait(); return bool(f)
        if o == "geste": return s.geste(*a[1:])
        if o == "pose": return s.pose(n(), a[2])
        if o == "bureaux": s.fait(); return {"noms": [b["nom"] for b in s.B], "ici": s.ici()}
        if o == "va": return s.va(n())
        if o == "envoie": return s.envoie(n(), n(2))
        if o == "bureau-vide": return s.bureau_vide()
        if o == "inactif": s.fait(); return 0 if s.repos is None else time.monotonic() - s.repos
        if o == "choix": s.fait(); return time.monotonic() - s.choix if s.choix else None
        if o == "teinte": return s.teinte(n())
        if o == "relire": relis(); return True
        return None
def relis(tr=None):
    """réécrit la configuration ; labwc ne la relit que si elle a changé"""
    from djet_langue import tr as t
    if R.ecris(tr or t): p = os.environ.get("LABWC_PID"); p and p.isdigit() and os.kill(int(p), signal.SIGHUP); return True
    return False
SUIVIS = ("xfce4-keyboard-shortcuts", "xfwm4", "keyboard-layout", "pointers", "xsettings")
def garde():
    c = Gio.bus_get_sync(Gio.BusType.SESSION); m = GLib.MainLoop(); fil = [0]
    g = Gardien(lambda quoi, i: c.emit_signal(None, "/", NOM, "Change", GLib.Variant("(su)", (quoi, i))))
    def appel(_c, _q, _p, _i, _m, v, r):
        try: x = g.fais(v.unpack()[0])
        except Exception as e: print("envol :", repr(e), file=sys.stderr, flush=True); x = None
        r.return_value(GLib.Variant("(s)", (json.dumps(x),)))
    c.register_object("/", Gio.DBusNodeInfo.new_for_xml(IFACE).interfaces[0], appel, None, None); Gio.bus_own_name_on_connection(c, NOM, Gio.BusNameOwnerFlags.NONE, None, lambda *_: m.quit())
    def lit(_f, cond):
        if cond & (GLib.IO_HUP | GLib.IO_ERR): m.quit(); return False
        try: g.d.read(); g.d.dispatch(); g.d.flush()
        except Exception as e: print("envol :", repr(e), file=sys.stderr, flush=True); m.quit(); return False
        return True
    GLib.io_add_watch(g.d.get_fd(), GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, lit)
    def tard(*_): fil[0] and GLib.source_remove(fil[0]); fil[0] = GLib.timeout_add(400, lambda: (fil.__setitem__(0, 0), relis(), False)[2])
    c.signal_subscribe("org.xfce.Xfconf", "org.xfce.Xfconf", None, None, None, 0, lambda *a: a[5].unpack()[0] in SUIVIS and tard())
    relis(); GLib.unix_signal_add(GLib.PRIORITY_HIGH, signal.SIGTERM, m.quit); m.run()
