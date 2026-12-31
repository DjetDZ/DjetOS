"""L'économe, le gardien : un relevé par minute, l'histoire des jours, et les économies au bon moment. Il dort entre deux relevés ; le noyau le réveille quand on branche ou débranche."""
import datetime as D, json, os, select, signal, socket, subprocess, sys, time
import djet_econome as E
from djet_langue import tr
def duree(s):
    m = max(0, round((s or 0) / 60)); return tr("{h} h {m} min").replace("{h}", str(m // 60)).replace("{m}", f"{m % 60:02}") if m >= 60 else tr("{m} min").replace("{m}", str(m))
def heure(t): return D.datetime.fromtimestamp(t).strftime("%H:%M")
def rempli(t, **k):
    t = tr(t)
    for a, b in k.items(): t = t.replace("{" + a + "}", str(b))
    return t
def dit(titre, texte): E._cmd("notify-send", "-i", "djet-econome", "-t", "12000", titre, texte)
def argent(kwh, c):
    p = E.prix(c)
    if p is None or kwh is None: return ""
    x = kwh * p; m = E.monnaie(); return rempli("{n} centimes", n=round(x * 100)) if m == "€" and x < .995 else f"{x:.2f} {m}".replace(".", ",") if m == "€" else f"{x:.2f} {m}"
def resume():
    """l'état en une ou deux phrases, pour la voix"""
    v = E.etat(); b = v["batterie"] if v else E.batterie(); c = E.lire(); R = []
    if b and b["pct"] is not None:
        p = round(b["pct"]); r = v and v["reste"]
        if not (v["branche"] if v else E.branche()): R.append(rempli("Il reste {p} % de batterie, environ {d} : jusque vers {h}.", p=p, d=duree(r), h=heure(time.time() + r)) if r else rempli("Il reste {p} % de batterie.", p=p))
        else: x = v and v["pleine"]; R.append(rempli("La batterie est à {p} %, et pleine dans {d}.", p=p, d=duree(x)) if x else rempli("La batterie est à {p} %, et le PC est branché.", p=p))
    if v and v["watts"]: R.append(rempli("Le PC consomme environ {w} watts.", w=round(v["watts"])))
    j = v and v["jours"].get(D.date.today().isoformat())
    if j and not b and j["kwh"] > .01: R.append(rempli("Aujourd'hui : {k} kWh.", k=f"{j['kwh']:.2f}".replace(".", ",")) + (f" {argent(j['kwh'], c)}." if E.prix(c) else ""))
    return " ".join(R) or tr("Je ne mesure pas encore ce PC. Ouvre L'économe pour commencer.")
def promesse(t):
    """ce qu'on peut dire tout de suite d'une heure visée"""
    v = E.etat()
    if not t: return tr("C'est noté : plus d'heure à tenir.")
    if not E.batterie(): return tr("Ce PC n'a pas de batterie.")
    if E.branche(): return rempli("D'accord : dès que tu débranches, je m'arrange pour tenir jusqu'à {h}.", h=heure(t))
    r = v and v["reste"]; return rempli("D'accord, je m'arrange pour tenir jusqu'à {h}.", h=heure(t)) if not r or r * 1.9 > t - time.time() else rempli("Ce sera difficile : à ce rythme, la batterie s'arrête vers {h}. Je fais au mieux.", h=heure(time.time() + r))
def _dodo(): return time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic()
class Garde:
    def __init__(s, bureau=None, parle=dit):
        s.B = bureau or E.Bureau(); s.parle = parle; s.c = E.lire(); s.dec = E.Decideur(); s.tr = E.Travail(); s.J = E.jours(); s.M = []; s.V = []; s.w = None; s.mono = None; s.dodo = _dodo(); s.br = None; s.n = None; s.pct = None; s.cinq = []; s.heure = []; s.forts = {}; s.avertis = {}; s.repere = None; s.disque = time.monotonic(); s.relire = True
        try: d = json.load(open(E.DOS + "/mesures.json")); s.M = [x for x in d["mesures"] if isinstance(x, list) and len(x) == 5 and x[0] > time.time() - 3 * 86400]; s.V = [x for x in d["veilles"] if isinstance(x, dict)][-20:]
        except (OSError, ValueError, KeyError, TypeError): pass
    def jour(s, t): return s.J.setdefault(D.date.fromtimestamp(t).isoformat(), {"kwh": 0, "secteur": 0, "bat": 0, "sec": 0, "sur": 0, "eco": 0, "apps": {}})
    def pas(s, t=None, mono=None, dodo=None):
        t = t or time.time(); mono = mono if mono is not None else time.monotonic(); dodo = _dodo() if dodo is None else dodo; b = E.batterie(); br = E.branche()
        if s.relire: s.c = {**E.lire(), **{k: s.c[k] for k in ("base", "typique", "avant")}}
        c = s.c; dt = min(180, mono - s.mono) if s.mono is not None else 0; s.mono = mono; w, src = E.puissance(c, b, br)
        # la veille : ce qu'elle a pris à la batterie
        dormi = dodo - s.dodo; s.dodo = dodo
        if dormi > 600 and b and s.pct is not None and b["pct"] is not None: s.V = (s.V + [{"t": t, "duree": round(dormi), "perdu": round(s.pct - b["pct"], 1), "branche": bool(br or s.br)}])[-20:]; s.repere = None
        # une batterie qui ne donne pas sa puissance : on la déduit de ce qui s'en va
        if b and not br and b["now"] is not None:
            if s.repere is None or s.br: s.repere = (mono, b["now"])
            if w is None and mono - s.repere[0] >= 300: x = (s.repere[1] - b["now"]) * 3600 / (mono - s.repere[0]); w, src = (x, "batterie") if x > .3 else (None, None); mono - s.repere[0] > 1200 and setattr(s, "repere", (mono, b["now"]))
        else: s.repere = None
        if br != s.br: s.w = c["typique"] if not br else None
        if b and not br and w: s.w = E.lisse(s.w, w, dt or 60); dt and c.update(typique=round(E.lisse(c["typique"], w, dt, 10800), 2))
        k = E._compteur()
        if src == "batterie" and k and k.get("cpu") and not k.get("psys") and dt: c["base"] = round(E.lisse(c["base"], E.borne(w - k["cpu"] - (k.get("ram") or 0) - (E._gpu() or 0), 0, 200), dt, 3600), 2)
        j = s.jour(t); j["sec" if br else "bat"] += dt
        if w and dt: j["kwh"] += w * dt / 3.6e6; j["sur"] += dt; br and j.update(secteur=j["secteur"] + (w + (b["watts"] or 0 if b and b["etat"] == "charge" else 0)) * dt / 3.6e6)
        R = s.tr.releve()
        for n, x in R.items(): j["apps"][n] = round(j["apps"].get(n, 0) + x, 1)
        s.heure = (s.heure + [(t, R)])[-60:]; s.gourmands(R, dt, t, br, b)
        # les économies
        n = s.dec.pas(c, b, br, s.w, mono, t)
        if n != s.n or br != s.br or s.relire:
            if s.n is None and c["avant"]: c["avant"] = E.applique(0, c, s.B, br)          # le PC s'est arrêté en pleine économie : on repart de ses vrais réglages
            a = E.applique(n, c, s.B, br)
            if a != c["avant"]: c["avant"] = a; s.pose()
        if n: j["eco"] += dt
        s.annonce(n, b, br, t); s.n, s.br = n, br; s.pct = b["pct"] if b else None; s.relire = False
        s.cinq.append((t, b["pct"] if b else None, w, n))
        if t - s.cinq[0][0] >= 285: X = [x[2] for x in s.cinq if x[2]]; s.M = [m for m in s.M if m[0] > t - 3 * 86400] + [[round(t), int(br), round(b["pct"], 1) if b and b["pct"] is not None else None, round(sum(X) / len(X), 1) if X else None, n]]; s.cinq = []
        H = {}
        for u, r in s.heure:
            if u > t - 3600:
                for a, x in r.items(): H[a] = H.get(a, 0) + x
        s.vif = {"t": t, "branche": br, "batterie": b, "watts": round(w, 1) if w else None, "source": src, "moyenne": round(s.w, 2) if s.w else None, "reste": E.reste(b, s.w) if not br else None, "pleine": E.pleine(b), "niveau": n, "jeu": s.B.jeu(), "heure": H, "mesures": s.M, "veilles": s.V, "jours": s.J}
        try: json.dump(s.vif, open(E.VIF + "~", "w")); os.replace(E.VIF + "~", E.VIF)
        except OSError: pass
        if mono - s.disque > 900: s.garde()
        return n
    def gourmands(s, R, dt, t, br, b):
        """un logiciel qui occupe presque un cœur pendant un quart d'heure, sur batterie : dit une fois par jour"""
        for n in set(s.forts) | set(R):
            if dt >= 30 and not br and b and n not in ("systeme", "bureau") and R.get(n, 0) / dt > .7: s.forts[n] = s.forts.get(n, 0) + dt
            elif dt: s.forts.pop(n, None)
            if s.c["gourmands"] and s.forts.get(n, 0) >= 900 and s.avertis.get(n) != D.date.fromtimestamp(t): s.avertis[n] = D.date.fromtimestamp(t); s.parle(tr("L'économe"), rempli("{n} fait beaucoup travailler ton PC depuis un quart d'heure, et vide la batterie. Ferme-le si tu ne t'en sers pas.", n=n))
    def annonce(s, n, b, br, t):
        c = s.c
        if c["tenir"]:
            if br:
                if t >= c["tenir"]: c["tenir"] = 0; s.pose("tenir")
            elif t >= c["tenir"]: t - c["tenir"] < 600 and s.parle(tr("L'économe"), rempli("Il est {h} : la batterie a tenu.", h=heure(c["tenir"]))); c["tenir"] = 0; s.pose("tenir")
            elif n == E.MAX and s.w and s.avertis.get("tenir") != c["tenir"] and s.dec.t < s.mono - 200 and E.reste(b, s.w) < (c["tenir"] - t) * .97: s.avertis["tenir"] = c["tenir"]; s.parle(tr("L'économe"), rempli("Même en économisant tout, la batterie s'arrêtera vers {h}. Branche le PC avant.", h=heure(t + E.reste(b, s.w))))
        elif c["mode"] == "auto" and not br and n >= 2 and (s.n or 0) < 2 and s.n is not None: r = E.reste(b, s.w); s.parle(rempli("Il reste {p} % de batterie", p=round(b["pct"])), tr("Je baisse l'écran et je mets les rangements en pause.") + (" " + rempli("Encore {d} environ.", d=duree(r)) if r else ""))
    def pose(s, *plus): E.ecrire({**E.lire(), **{k: s.c[k] for k in ("base", "typique", "avant", *plus)}})
    def garde(s):
        s.disque = time.monotonic(); os.makedirs(E.DOS, exist_ok=True); s.J = dict(sorted(s.J.items())[-400:])
        for k, j in list(s.J.items())[:-1]: j["apps"] = dict(sorted(j["apps"].items(), key=lambda x: -x[1])[:12])
        for f, d in (("jours", s.J), ("mesures", {"mesures": s.M, "veilles": s.V})): json.dump(d, open(f"{E.DOS}/{f}.json~", "w")); os.replace(f"{E.DOS}/{f}.json~", f"{E.DOS}/{f}.json")
        s.pose()
def seul():
    """un seul gardien par session"""
    try: p = int(E._lit(E.PID)); return not (p != os.getpid() and b"djet-econome" in open(f"/proc/{p}/cmdline", "rb").read())
    except (OSError, ValueError): return True
def previens():
    """les réglages ont changé : le gardien les relit tout de suite"""
    try: p = int(E._lit(E.PID)); b"djet-econome" in open(f"/proc/{p}/cmdline", "rb").read() and os.kill(p, signal.SIGUSR1); return True
    except (OSError, ValueError): return False
def tourne():
    if not seul(): return
    open(E.PID, "w").write(str(os.getpid())); G = Garde(); r, e = os.pipe(); os.set_blocking(e, False); signal.set_wakeup_fd(e); fin = []
    signal.signal(signal.SIGUSR1, lambda *_: setattr(G, "relire", True)); [signal.signal(x, lambda *_: fin.append(1)) for x in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP)]
    try: n = socket.socket(socket.AF_NETLINK, socket.SOCK_DGRAM, 15); n.bind((0, 1)); n.setblocking(False)          # ce que dit le noyau quand on branche le chargeur
    except OSError: n = None
    def pas():
        try: G.pas()
        except Exception as x: print("économe :", repr(x), file=sys.stderr); G.relire = False
    pas()
    while not fin:
        t = time.monotonic() + 60
        while not fin and not G.relire and (a := t - time.monotonic()) > 0:
            q = select.select([r] + ([n] if n else []), [], [], a)[0]
            if r in q: os.read(r, 64)
            if n in q:
                vu = False
                try:
                    while True: vu |= b"SUBSYSTEM=power_supply" in n.recv(8192)
                except OSError: pass
                if vu and E.branche() != G.br: time.sleep(1.5); break
        if not fin: pas()
    G.garde()
