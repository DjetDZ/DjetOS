"""Le salon, l'image et le son. Le Studio filme et encode une seule fois ; chaque Lien l'envoie à une personne et joue ce qu'elle renvoie (WebRTC, chiffré de bout en bout)."""
import json, os, re, subprocess, time
from djet_vol import VOL, film
import gi
for m in ("Gst", "GstWebRTC", "GstSdp", "GstApp"): gi.require_version(m, "1.0")
from gi.repository import GLib, Gst, GstApp, GstSdp, GstWebRTC
Gst.init(None); ESSAI = os.environ.get("DJET_SALON_ESSAI") in ("1", "2"); VOIR = not ESSAI or os.environ["DJET_SALON_ESSAI"] == "2"       # 1 : ni image ni son ; 2 : image fabriquée, mais montrée
PALIERS = [(1100000, 720, 25), (550000, 480, 25), (300000, 360, 20), (150000, 240, 15), (80000, 180, 10)]       # débit, hauteur, images par seconde
def plus_tard(f, *a): GLib.idle_add(lambda: (f(*a), False)[1])
def cameras():
    """les caméras branchées : (nom, chemin)"""
    if ESSAI: return [("Caméra d'essai", "/dev/video-essai")]
    M = Gst.DeviceMonitor.new(); M.add_filter("Video/Source", None); M.start(); R = {}
    for d in M.get_devices() or []:
        p = d.get_properties(); c = p and (p.get_string("device.path") or p.get_string("api.v4l2.path"))
        if c and c not in R: R[c] = d.get_display_name()
    M.stop(); return [(n, c) for c, n in sorted(R.items())]
def micros(genre="sources"):
    try: L = json.loads(subprocess.run(["pactl", "-f", "json", "list", genre], capture_output=True, text=True, timeout=5).stdout or "[]")
    except (OSError, ValueError, subprocess.TimeoutExpired): return []
    return [(x.get("description") or x["name"], x["name"]) for x in L if not x["name"].endswith(".monitor") and "djet_salon" not in x["name"]]
class Son:
    """enlève l'écho : sans casque, le micro entend les autres dans les haut-parleurs, et ils s'entendraient parler"""
    def __init__(s, micro=None, sortie=None):
        s.n = None; s.micro = micro; s.sortie = sortie
        if ESSAI: return
        a = ["pactl", "load-module", "module-echo-cancel", "aec_method=webrtc", "source_name=djet_salon_micro", "sink_name=djet_salon_sortie", "source_properties=device.description=DjetOS-Salon", "sink_properties=device.description=DjetOS-Salon"] + ([f"source_master={micro}"] if micro else []) + ([f"sink_master={sortie}"] if sortie else [])
        try: r = subprocess.run(a, capture_output=True, text=True, timeout=6); s.n = r.stdout.strip() if r.returncode == 0 and r.stdout.strip().isdigit() else None
        except (OSError, subprocess.TimeoutExpired): r = None
        if not s.n and not sortie and not micros("sinks"): s.sortie = False         # aucun haut-parleur : l'image et l'écrit marchent quand même
        if s.n: s.micro, s.sortie = "djet_salon_micro", "djet_salon_sortie"
    def ferme(s): s.n and subprocess.run(["pactl", "unload-module", s.n], capture_output=True, timeout=6); s.n = None
class Studio:
    def __init__(s, son, dit=lambda q: None):
        s.son = son; s.dit = dit; s.liens = []; s.genre = None; s.v = s.a = s.enc = None; s.palier = 1; s.haut = 0; s.muet = False; s.calme = 0; s.apercu = None; s.vole = 0; s._audio()
    def _pipeline(s, texte, quoi):
        p = Gst.parse_launch(texte); b = p.get_bus(); b.add_signal_watch(); b.connect("message::error", lambda _b, m, p=p: s._erreur(p, quoi, m)); return p
    def _erreur(s, p, quoi, m): e = m.parse_error()[0].message; p.set_state(Gst.State.NULL); s.dit((quoi, e))
    def _sort(s, p, nom, f): x = p.get_by_name(nom); x.set_property("emit-signals", True); x.connect("new-sample", lambda k: (f(k.emit("pull-sample").get_buffer()), Gst.FlowReturn.OK)[1])
    def _audio(s):
        src = "audiotestsrc is-live=true wave=pink-noise volume=0.2" if ESSAI else "pulsesrc " + (f'device="{s.son.micro}" ' if s.son.micro else "") + "buffer-time=40000 latency-time=10000"
        s.a = s._pipeline(f"{src} ! queue ! audioconvert ! audioresample ! audio/x-raw,rate=48000,channels=1 ! volume name=vol ! level name=niveau interval=200000000 ! opusenc bitrate=32000 inband-fec=true packet-loss-percentage=10 dtx=true audio-type=voice ! appsink name=s sync=false max-buffers=50 drop=true", "micro"); s._sort(s.a, "s", lambda b: [l.audio(b) for l in list(s.liens)]); s.a.get_by_name("vol").set_property("mute", s.muet); s.a.set_state(Gst.State.PLAYING)
    def micro(s, oui): s.muet = not oui; s.a and s.a.get_by_name("vol").set_property("mute", s.muet)
    def filme(s, genre, ou=None, zone=None, pose=lambda vue: None, forme=lambda r: None):
        """genre : camera, ecran ou None ; pose(vue) met l'image de contrôle dans la fenêtre avant de filmer (sans quoi elle s'en ouvrirait une à elle)"""
        s.arrete(); s.genre = genre
        if not genre: return None
        ecran = genre == "ecran"
        if ESSAI and os.environ.get("DJET_SALON_IMAGE") and not ecran: src = f'filesrc location="{os.environ["DJET_SALON_IMAGE"]}" ! decodebin ! imagefreeze is-live=true ! videoconvert ! videoscale ! video/x-raw,width=1280,height=720,framerate=25/1'
        elif ESSAI: src = f"videotestsrc is-live=true pattern={'smpte' if ecran else 'ball'} ! video/x-raw,width=1280,height=720,framerate=25/1"
        elif ecran and VOL: x, y, w, h = (v // 2 * 2 for v in zone); T = os.environ.get("XDG_RUNTIME_DIR", "/tmp") + "/djet-salon.image"; s.tire = film((x, y, w, h), 10, T); src = f"filesrc location={T} ! rawvideoparse format=bgrx width={w} height={h} framerate=10/1"
        elif ecran: x, y, w, h = zone; src = f"ximagesrc use-damage=false show-pointer=true startx={x} starty={y} endx={x + w - 1} endy={y + h - 1} ! video/x-raw,framerate=10/1"
        else: src = f'v4l2src device="{ou}" ! {s._format(ou)}'
        s.v = s._pipeline(f"{src} ! queue max-size-buffers=2 leaky=downstream ! videoconvert ! tee name=t  t. ! queue max-size-buffers=1 leaky=downstream ! videoscale ! videorate drop-only=true ! capsfilter name=f ! videoconvert ! vp8enc name=e deadline=1 cpu-used=8 threads=4 end-usage=cbr lag-in-frames=0 keyframe-max-dist=250 error-resilient=default buffer-size=600 buffer-initial-size=400 buffer-optimal-size=500 undershoot=95 max-intra-bitrate=900 {'static-threshold=100 max-quantizer=48' if ecran else ''} ! appsink name=s sync=false max-buffers=4  t. ! queue max-size-buffers=1 leaky=downstream ! videoscale ! video/x-raw,height=480,pixel-aspect-ratio=1/1 ! {'' if ecran else 'videoflip method=horizontal-flip ! '}videoconvert ! {'gtksink name=vue sync=false' if VOIR else 'fakesink'}", genre)
        s.enc = s.v.get_by_name("e"); s._regle(); s._sort(s.v, "s", s._image); s.apercu = None if not VOIR else s.v.get_by_name("vue").get_property("widget"); pose(s.apercu); VOIR and forme_de(s.v.get_by_name("vue"), forme); s.v.set_state(Gst.State.PLAYING); return s.apercu
    def _format(s, ou):
        """la caméra donne souvent sa meilleure image en JPEG"""
        M = Gst.DeviceMonitor.new(); M.add_filter("Video/Source", None); M.start(); J = False
        for d in M.get_devices() or []:
            p = d.get_properties()
            if p and ou in (p.get_string("device.path"), p.get_string("api.v4l2.path")) and d.get_caps(): J |= d.get_caps().can_intersect(Gst.Caps.from_string("image/jpeg,width=1280,height=720"))
        M.stop(); return "image/jpeg,width=1280,height=720 ! jpegdec" if J else "decodebin"
    def _regle(s):
        if not s.v: return
        d, h, i = PALIERS[s.palier]
        if s.genre == "ecran": h, i = (900 if d > 400000 else 720), 10
        s.v.get_by_name("f").set_property("caps", Gst.Caps.from_string(f"video/x-raw,height={h},pixel-aspect-ratio=1/1,framerate=[1/1,{i}/1]")); s.enc.set_property("target-bitrate", d)
    def _image(s, b): s.vole += b.get_size(); [l.video(b) for l in list(s.liens)]
    def cle(s):
        """quelqu'un arrive ou a perdu une image : il lui faut une image entière"""
        t = time.time(); att = .4 - t + getattr(s, "_cle", 0)
        if att > 0: s._apres = getattr(s, "_apres", None) or GLib.timeout_add(int(att * 1000) + 20, lambda: (setattr(s, "_apres", None), s.cle(), False)[-1]); return
        if s.enc: s._cle = t; s.enc.get_static_pad("src").send_event(Gst.Event.new_custom(Gst.EventType.CUSTOM_UPSTREAM, _structure("GstForceKeyUnit, all-headers=(boolean)true")))
    def adapte(s, perte, delai):
        """perte de 0 à 1, chez la personne la moins bien reliée : on descend vite, on remonte prudemment"""
        if perte > .08 or delai > .8: s.calme = 0; bas = min(len(PALIERS) - 1, s.palier + 1)
        else: s.calme += 1; bas = s.palier - 1 if s.calme >= 6 + 4 * (len(s.liens) - 1) and s.palier > (0 if len(s.liens) < 3 else 1) else s.palier; s.calme = 0 if bas != s.palier else s.calme
        if bas != s.palier: s.palier = bas; s._regle()
    def arrete(s):
        if s.v: s.v.get_bus().remove_signal_watch(); s.v.set_state(Gst.State.NULL)
        s.v = s.enc = s.apercu = None; s.genre = None; s.tire and s.tire.kill(); s.tire = None
    tire = None
    def ferme(s): s.arrete(); s.a and (s.a.get_bus().remove_signal_watch(), s.a.set_state(Gst.State.NULL)); s.a = None
class Lien:
    """la liaison avec une personne. envoie(t, …) passe par le lieu de rencontre ; dit(quoi, valeur) prévient la fenêtre"""
    def __init__(s, studio, offre, envoie, dit, stun=None, turn=None, sortie=None):
        s.studio = studio; s.envoie = envoie; s.dit = dit; s.offre = offre; s.canal = None; s.pistes = []; s.minuteur = None; s.etat = "?"; s.mort = False; s.attend = []; s.recu = {"video": 0, "audio": 0}; s.distant = False; s.ne = time.time()
        s.p = p = Gst.Pipeline.new(None); w = s.w = Gst.ElementFactory.make("webrtcbin"); w.set_property("bundle-policy", GstWebRTC.WebRTCBundlePolicy.MAX_BUNDLE); w.set_property("latency", 120); stun and w.set_property("stun-server", stun); turn and w.set_property("turn-server", turn); p.add(w)
        s.va, s.vv = s._entree("audio/x-opus,channel-mapping-family=(int)0,channels=(int)1,rate=(int)48000", "rtpopuspay pt=111", "application/x-rtp,media=audio,encoding-name=OPUS,payload=111,clock-rate=48000,encoding-params=(string)2", "a"), s._entree("video/x-vp8,profile=(string)0", "rtpvp8pay pt=96 picture-id-mode=15-bit", "application/x-rtp,media=video,encoding-name=VP8,payload=96,clock-rate=90000", "v")
        t = w.emit("get-transceiver", 1); t and t.set_property("do-nack", True)          # l'image seulement : Chrome refuse un son renvoyé
        s.vue = None
        s.kv = Gst.ElementFactory.make("gtksink" if VOIR else "fakesink"); s.vue = s.kv.get_property("widget") if VOIR else None
        if ESSAI or sortie is False: s.ka = Gst.ElementFactory.make("fakesink"); s.ka.set_property("sync", True)
        else: s.ka = Gst.ElementFactory.make("pulsesink"); sortie and s.ka.set_property("device", sortie); s.ka.set_property("buffer-time", 60000)
        VOIR and forme_de(s.kv, lambda r: s.dit("forme", r)); s.vol = Gst.ElementFactory.make("volume"); s.kv.set_property("sync", False); s.kv.set_property("qos", False); s.kv.set_property("async", False); s.ka.set_property("async", False)
        w.connect("on-ice-candidate", lambda _w, i, c: plus_tard(s._piste, i, c)); w.connect("pad-added", s._arrive); w.connect("notify::connection-state", lambda *_: plus_tard(s._etat)); w.connect("on-data-channel", lambda _w, c: plus_tard(s._canal, c)); offre and w.connect("on-negotiation-needed", lambda _w: plus_tard(s._propose))
        b = p.get_bus(); b.add_signal_watch(); b.connect("message::error", lambda _b, m: s._etat("failed")); b.connect("message::element", s._message); p.set_state(Gst.State.PLAYING)
        if offre: c = w.emit("create-data-channel", "salon", None); c and s._canal(c)
        studio.liens.append(s); s.image = True; s.garde = GLib.timeout_add(1000, s._veille); s.fige = [0, 0]
    def _veille(s):
        """l'autre filme mais plus rien n'arrive : on lui redemande une image entière, jusqu'à ce qu'elle vienne"""
        n = s.recu["video"]; s.fige = [n, 0 if n != s.fige[0] or not s.image else s.fige[1] + 1]; s.etat == "connected" and s.fige[1] >= 2 and s.parle(t="cle"); return True
    def _entree(s, caps, pay, sortie, nom):
        q = Gst.parse_bin_from_description(f"appsrc name={nom} is-live=true format=time do-timestamp=true max-buffers=60 leaky-type=downstream caps=\"{caps}\" ! {pay} name=p{nom} ! capsfilter caps=\"{sortie}\"", True); s.p.add(q); q.link(s.w); a = q.get_by_name(nom)
        if nom == "v": a.connect("enough-data", lambda _a: plus_tard(s.studio.cle)); a.get_static_pad("src").add_probe(Gst.PadProbeType.EVENT_UPSTREAM, lambda _p, i: (i.get_event().get_structure() and "ForceKeyUnit" in i.get_event().get_structure().get_name() and plus_tard(s.studio.cle), Gst.PadProbeReturn.OK)[1])
        return a
    def _pousse(s, a, b):
        if s.etat != "connected" or s.mort: return
        c = b.copy(); c.pts = c.dts = Gst.CLOCK_TIME_NONE; a.emit("push-buffer", c)
    def audio(s, b): s._pousse(s.va, b)
    def video(s, b): s._pousse(s.vv, b)
    # --- se mettre d'accord
    def _propose(s):
        if s.mort or getattr(s, "propose", False): return
        s.propose = True; s.w.emit("create-offer", None, Gst.Promise.new_with_change_func(lambda p, *_: plus_tard(s._local, p.get_reply(), "offer", "offre")))
    def _local(s, r, cle, t):
        if s.mort or r is None or not r.has_field(cle): return
        d = r.get_value(cle); s.w.emit("set-local-description", d, Gst.Promise.new()); s.envoie(t, sdp=d.sdp.as_text())
    def recoit(s, d):
        """offre, réponse ou piste venue de l'autre"""
        if s.mort: return
        if d["t"] == "piste":
            L = [(int(i), str(c)[:500]) for i, c in d.get("pistes", [])[:40]]; s.distant or s.attend.extend(L); s.distant and [s.w.emit("add-ice-candidate", i, c) for i, c in L]; return
        genre = GstWebRTC.WebRTCSDPType.OFFER if d["t"] == "offre" else GstWebRTC.WebRTCSDPType.ANSWER; ok, m = GstSdp.SDPMessage.new_from_text(str(d.get("sdp"))[:60000])
        if ok != GstSdp.SDPResult.OK: return
        s.distante = str(d["sdp"]); s.w.emit("set-remote-description", GstWebRTC.WebRTCSessionDescription.new(genre, m), Gst.Promise.new_with_change_func(lambda *_: plus_tard(s._pose, d["t"])))
    def _pose(s, t):
        if s.mort: return
        s.distant = True; [s.w.emit("add-ice-candidate", i, c) for i, c in s.attend]; s.attend = []
        if t == "offre": s.w.emit("create-answer", None, Gst.Promise.new_with_change_func(lambda p, *_: plus_tard(s._local, p.get_reply(), "answer", "reponse")))
    def _piste(s, i, c):
        s.pistes.append([i, c])
        if not s.minuteur: s.minuteur = GLib.timeout_add(150, s._pistes)
    def _pistes(s): s.minuteur = None; s.mort or s.envoie("piste", pistes=s.pistes); s.pistes = []; return False
    def empreintes(s):
        l = s.w.get_property("local-description"); f = lambda t: (re.search(r"a=fingerprint:sha-256 ([0-9A-Fa-f:]+)", t or "") or [None, None])[1]; return f(l.sdp.as_text() if l else ""), f(getattr(s, "distante", ""))
    # --- ce qui arrive
    def _arrive(s, _w, pad):
        if pad.get_direction() != Gst.PadDirection.SRC: return
        video = (pad.get_current_caps() or pad.query_caps(None)).get_structure(0).get_string("media") == "video"; T = ["rtpvp8depay", "queue", "vp8dec", "videoconvert"] if video else ["rtpopusdepay", "opusdec", "audioconvert", "audioresample"]; E = [Gst.ElementFactory.make(t) for t in T] + ([s.kv] if video else [s.vol, Gst.ElementFactory.make("level"), s.ka])
        if video:          # sur un PC lent, une image en retard vaut mieux que pas d'image
            E[0].set_property("wait-for-keyframe", True); E[0].set_property("request-keyframe", True); E[2].set_property("threads", 2); E[2].set_property("qos", False); E[1].set_property("max-size-buffers", 3)
        else: E[1].set_property("plc", True); E[1].set_property("use-inband-fec", True); E[5].set_property("interval", 200000000)
        for e in E: s.p.add(e)
        for a, b in zip(E, E[1:]): a.link(b)
        for e in reversed(E): e.sync_state_with_parent()
        k = "video" if video else "audio"; E[-1].get_static_pad("sink").add_probe(Gst.PadProbeType.BUFFER, lambda *_: (s._compte(k), Gst.PadProbeReturn.OK)[1]); pad.link(E[0].get_static_pad("sink"))
        if video: GLib.timeout_add(300, s._demande_cle, E[0].get_static_pad("sink"))
    def _demande_cle(s, pad): s.mort or s.recu["video"] or pad.push_event(Gst.Event.new_custom(Gst.EventType.CUSTOM_UPSTREAM, _structure("GstForceKeyUnit, all-headers=(boolean)true"))); return not s.mort and not s.recu["video"] and time.time() - s.ne < 40
    def _compte(s, k):
        s.recu[k] += 1
        if k == "video": s.vu = time.time(); s.recu[k] == 1 and plus_tard(s.dit, "image", True)
    def _message(s, _b, m):
        t = m.get_structure()
        if t and t.get_name() == "level":
            s.dit("niveau", niveau(t))
    def _etat(s, force=None):
        if s.mort: return
        e = force or ("new", "connecting", "connected", "disconnected", "failed", "closed")[int(s.w.get_property("connection-state"))]
        if e == s.etat: return
        s.etat = e; e == "connected" and GLib.timeout_add(400, lambda: (s.studio.cle(), False)[1]); s.dit("etat", e)
    def _canal(s, c):
        s.canal = c; c.connect("on-message-string", lambda _c, t: plus_tard(s._entend, t)); c.connect("on-open", lambda _c: plus_tard(s.dit, "canal", True))
        if int(c.get_property("ready-state")) == 2: plus_tard(s.dit, "canal", True)
    def _entend(s, t):
        try: d = json.loads(t[:20000])
        except ValueError: return
        if not isinstance(d, dict): return
        if d.get("t") == "cle": s.studio.cle(); return
        if d.get("t") == "etat": s.image = d.get("image") is not False
        s.dit("message", d)
    def parle(s, **d):
        """un petit message direct : écrit, micro coupé, proche à garder"""
        if s.canal and not s.mort and int(s.canal.get_property("ready-state")) == 2: s.canal.emit("send-string", json.dumps(d, ensure_ascii=False)); return True
        return False
    def muet(s, oui): s.vol.set_property("mute", oui)
    def mesure(s, fini):
        """fini(perte, délai) : ce que l'autre dit recevoir de nous"""
        def lu(p, *_):
            r = p.get_reply(); pe, de = 0, 0
            for i in range(r.n_fields() if r else 0):
                v = r.get_value(r.nth_field_name(i))
                if isinstance(v, Gst.Structure) and "remote-inbound" in v.to_string()[:200]: x = v.to_string(); a, b = re.search(r"fraction-lost=\(double\)([\d.e+-]+)", x), re.search(r"round-trip-time=\(double\)([\d.e+-]+)", x); pe = max(pe, float(a[1]) if a else 0); de = max(de, float(b[1]) if b else 0)
            plus_tard(fini, pe, de)
        if s.etat == "connected" and not s.mort: s.w.emit("get-stats", None, Gst.Promise.new_with_change_func(lu))
    def ferme(s):
        if s.mort: return
        s.mort = True; GLib.source_remove(s.garde); s in s.studio.liens and s.studio.liens.remove(s); s.minuteur and GLib.source_remove(s.minuteur); s.p.get_bus().remove_signal_watch(); s.p.set_state(Gst.State.NULL)
def forme_de(sortie, f):
    """prévient quand les proportions de l'image changent"""
    def vu(p, _q):
        c = p.get_current_caps(); k = c and c.get_structure(0); ok, l = k.get_int("width") if k else (False, 0); h = k.get_int("height")[1] if ok else 0
        if h: a = k.get_fraction("pixel-aspect-ratio"); plus_tard(f, l * (a[1] / a[2] if a[0] and a[2] else 1) / h)
    sortie.get_static_pad("sink").connect("notify::caps", vu)
def niveau(t):
    """le volume mesuré, en décibels"""
    v = re.search(r"rms=[^<]*<\s*(?:\(double\)\s*)?(-?[\d.]+(?:e[+-]?\d+)?|-inf)", t.to_string()); return float(v[1]) if v and v[1] != "-inf" else -90
def _structure(t): r = Gst.Structure.new_from_string(t); return r[0] if isinstance(r, tuple) else r
