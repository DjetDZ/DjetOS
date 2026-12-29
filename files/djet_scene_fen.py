"""La scène, la fenêtre et le lecteur."""
import datetime, os, random, subprocess, threading, time, urllib.parse
import djet_scene as S
from djet_langue import tr, CODE, date_dite
from djet_fen import Fen, Gtk, Gdk, GLib, V, ouvrir
import gi
gi.require_version("Gst", "1.0"); gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gst, Gio, Pango, GdkPixbuf
Gst.init(None); SEC = Gst.SECOND; NOM = "org.mpris.MediaPlayer2.djetscene"
ERREURS = {"reseau": "Internet ne répond pas. Vérifie la connexion, puis réessaie.", "flux": "Cette adresse n'est pas celle d'un podcast.", "place": "Il n'y a pas assez de place sur le disque.", "arret": "Arrêté."}
GENRES = (("", "Les plus écoutées"), ("pop", "Pop"), ("rock", "Rock"), ("jazz", "Jazz"), ("classical", "Classique"), ("hip hop", "Rap"), ("electronic", "Électro"), ("news", "Infos"), ("talk", "Débats"), ("oldies", "Années passées"), ("kids", "Enfants"))
SONS = {"normal": (0, 0, 0), "graves": (6, 0, 1), "voix": (-6, 3, 4), "nuit": (-8, 0, -3)}
def heure(s): s = max(0, int(s)); return f"{s // 3600}:{s // 60 % 60:02}:{s % 60:02}" if s >= 3600 else f"{s // 60}:{s % 60:02}"
def morceaux_(n): return tr("1 morceau") if n == 1 else tr("{0} morceaux").replace("{0}", str(n))
def minutes(s): m = max(1, round(s / 60)); return f"{m} min" if m < 60 else f"{m // 60} h {m % 60:02}"
class Lecteur:
    """le son : une seule chose à la fois, sans blanc entre deux morceaux d'un album"""
    def __init__(self, f):
        self.f = f; self.file = S.File(); self.genre = None; self.quoi = None; self.enchaine = None; self.vitesse = 1; self.p = Gst.ElementFactory.make("playbin3", None) or Gst.ElementFactory.make("playbin", None); c = S.conf()
        if os.environ.get("DJET_SON"): self.p.set_property("audio-sink", Gst.parse_bin_from_description(os.environ["DJET_SON"], True))
        self.p.set_property("video-sink", Gst.ElementFactory.make("fakesink", None)); self.p.set_property("flags", 0x2 | 0x10 | 0x100)      # le son seul, volume logiciel, réserve pour les coupures de réseau
        try: b = Gst.parse_bin_from_description("scaletempo ! audioconvert ! rgvolume name=rg album-mode=true pre-amp=0 fallback-gain=-3 ! rglimiter ! equalizer-3bands name=eq ! audioconvert", True); self.rg, self.eq = b.get_by_name("rg"), b.get_by_name("eq"); self.p.set_property("audio-filter", b); self.regle(c.get("son", "normal"))
        except GLib.Error: self.rg = self.eq = None
        self.p.connect("about-to-finish", self.bientot); self.p.connect("source-setup", self.source); b = self.p.get_bus(); b.add_signal_watch(); b.connect("message", self.message); self.volume(c.get("volume", .8)); self.lance = False; self.saut = None
    def source(self, _, s): s.find_property("user-agent") and s.set_property("user-agent", S.UA["User-Agent"]); s.find_property("timeout") and s.get_factory().get_name() == "souphttpsrc" and s.set_property("timeout", 20)
    def regle(self, son):
        if not self.eq: return
        for i, v in enumerate(SONS.get(son, SONS["normal"])): self.eq.set_property(f"band{i}", float(v))
    def volume(self, v): self.p.set_property("volume", max(0, min(1, v)) ** 3); self.vol = v
    def adresse(self, x): return Gst.filename_to_uri(x["f"]) if "f" in x else x["url"]
    def joue(self, genre, x, ou=0):
        """genre : musique, radio ou podcast"""
        self.enchaine = None; self.p.set_state(Gst.State.NULL); self.genre, self.quoi = genre, x; self.saut = ou if ou > 3 else None; self.erreurs = 0; self.titre_radio = ""
        if genre != "podcast": self.vitesse = 1
        else: self.vitesse = S.conf().get("vitesse", 1)
        def va(u):
            if self.quoi is not x: return False
            self.p.set_property("uri", u); self.p.set_state(Gst.State.PLAYING); self.lance = True; self.f.change(); return False
        if genre == "radio": self.f.change(); threading.Thread(target=lambda: GLib.idle_add(va, S.flux(x["url"])), daemon=True).start()
        else:
            u = self.adresse(x)
            if genre == "podcast" and os.path.exists(S.fichier(x)): u = Gst.filename_to_uri(S.fichier(x))
            va(u)
    def bientot(self, _):
        """appelé par le son lui-même, juste avant la fin : on lui donne la suite pour qu'il n'y ait pas de blanc"""
        if self.genre != "musique" or self.f.fin_apres: return
        x = self.file.apres()
        if x and os.path.exists(x["f"]): self.enchaine = x; self.p.set_property("uri", self.adresse(x))
    def message(self, _, m):
        t = m.type
        if t == Gst.MessageType.STREAM_START and self.enchaine: x, self.enchaine = self.enchaine, None; self.file.suivant(); self.quoi = x; self.f.change()
        elif t == Gst.MessageType.ASYNC_DONE and (self.saut or self.vitesse != 1 and not getattr(self, "regle_", None) == self.quoi): s, self.saut = self.saut, None; self.regle_ = self.quoi; self.va(s if s else self.ou())
        elif t == Gst.MessageType.EOS: self.fin()
        elif t == Gst.MessageType.TAG and self.genre == "radio":
            ok, v = m.parse_tag().get_string(Gst.TAG_TITLE)
            if ok and v.strip() and v != self.titre_radio: self.titre_radio = v.strip()[:200]; self.f.change()
        elif t == Gst.MessageType.BUFFERING and self.genre != "musique":
            n = m.parse_buffering(); self.f.attente(n)
            if self.lance and self.genre == "podcast": self.p.set_state(Gst.State.PAUSED if n < 100 else Gst.State.PLAYING)
        elif t == Gst.MessageType.ERROR: self.p.set_state(Gst.State.NULL); self.panne()
    def panne(self):
        g = self.genre; self.erreurs = getattr(self, "erreurs", 0) + 1
        if g == "radio" and self.erreurs < 4 and self.lance: x = self.quoi; GLib.timeout_add(1500 * self.erreurs, lambda: (self.quoi is x and self.lance and (self.p.set_state(Gst.State.PLAYING)), False)[1]); return
        if g == "musique" and self.lance:
            self.rates = getattr(self, "rates", 0) + 1; n = self.file.suivant(True) if self.rates < 6 else None
            if n and n is not self.quoi: self.joue("musique", n); return
        self.lance = False; self.f.rate(g)
    def fin(self):
        g = self.genre
        if g == "podcast": S.note(self.quoi["id"], 0, True); self.f.podcast_fini(); self.arrete(); return
        if self.f.fin_apres or g != "musique": self.f.fin_apres = False; self.arrete(); return
        n = self.file.suivant(); self.joue("musique", n) if n else self.arrete()
    def arrete(self): self.p.set_state(Gst.State.READY); self.lance = False; self.f.change()
    def pause(self, oui=None):
        if not self.quoi: return
        self.lance = not self.lance if oui is None else not oui
        if self.genre == "radio" and not self.lance: self.p.set_state(Gst.State.NULL)      # une radio en pause reprend en direct
        else: self.p.set_state(Gst.State.PLAYING if self.lance else Gst.State.PAUSED)
        self.lance or self.retient(); self.f.change()
    def ou(self): ok, p = self.p.query_position(Gst.Format.TIME); return p / SEC if ok else 0
    def long(self): ok, d = self.p.query_duration(Gst.Format.TIME); return d / SEC if ok and d > 0 else float((self.quoi or {}).get("duree") or 0)
    def va(self, s): s = max(0, min(s, max(0, self.long() - .5) or s)); self.p.seek(self.vitesse, Gst.Format.TIME, Gst.SeekFlags.FLUSH | Gst.SeekFlags.ACCURATE, Gst.SeekType.SET, int(s * SEC), Gst.SeekType.NONE, 0); self.f.saute(s)
    def allure(self, v): self.vitesse = v; S.conf(vitesse=v); self.va(self.ou())
    def saute(self, n):
        if self.genre == "podcast": self.va(self.ou() + 30 * n); return
        if self.genre != "musique": return
        x = (self.file.precedent() if self.ou() < 4 else self.file.ici()) if n < 0 else self.file.suivant(True); x and self.joue("musique", x)
    def retient(self):
        if self.genre == "podcast" and self.quoi:
            p, d = self.ou(), self.long()
            if p > 5: S.note(self.quoi["id"], p, bool(d and p > d - 40) or S.ecoutes().get(self.quoi["id"], {}).get("fini", False))
XML = """<node><interface name="org.mpris.MediaPlayer2"><method name="Raise"/><method name="Quit"/><property name="CanQuit" type="b" access="read"/><property name="CanRaise" type="b" access="read"/><property name="HasTrackList" type="b" access="read"/><property name="Identity" type="s" access="read"/><property name="DesktopEntry" type="s" access="read"/><property name="SupportedUriSchemes" type="as" access="read"/><property name="SupportedMimeTypes" type="as" access="read"/></interface>
<interface name="org.mpris.MediaPlayer2.Player"><method name="Next"/><method name="Previous"/><method name="Pause"/><method name="PlayPause"/><method name="Stop"/><method name="Play"/><method name="Seek"><arg type="x" direction="in"/></method><method name="SetPosition"><arg type="o" direction="in"/><arg type="x" direction="in"/></method><method name="OpenUri"><arg type="s" direction="in"/></method><signal name="Seeked"><arg type="x"/></signal><property name="PlaybackStatus" type="s" access="read"/><property name="Rate" type="d" access="read"/><property name="MinimumRate" type="d" access="read"/><property name="MaximumRate" type="d" access="read"/><property name="Metadata" type="a{sv}" access="read"/><property name="Volume" type="d" access="readwrite"/><property name="Position" type="x" access="read"/><property name="CanGoNext" type="b" access="read"/><property name="CanGoPrevious" type="b" access="read"/><property name="CanPlay" type="b" access="read"/><property name="CanPause" type="b" access="read"/><property name="CanSeek" type="b" access="read"/><property name="CanControl" type="b" access="read"/></interface></node>"""
class Mpris:
    """les touches du clavier, le casque et la barre du bureau commandent la musique"""
    def __init__(self, f, c):
        self.f = f; self.c = c; n = Gio.DBusNodeInfo.new_for_xml(XML)
        for i in n.interfaces: c.register_object("/org/mpris/MediaPlayer2", i, self.appel, self.lit, self.ecrit)
    def lit(self, _c, _s, _o, _i, n):
        l = self.f.l; m = l.genre == "musique"
        v = {"CanQuit": ("b", True), "CanRaise": ("b", True), "HasTrackList": ("b", False), "Identity": ("s", tr("La scène")), "DesktopEntry": ("s", "djet-scene"), "SupportedUriSchemes": ("as", ["file"]), "SupportedMimeTypes": ("as", ["audio/mpeg", "audio/flac", "audio/ogg", "audio/mp4"]), "PlaybackStatus": ("s", "Playing" if l.lance else "Paused" if l.quoi else "Stopped"), "Rate": ("d", float(l.vitesse)), "MinimumRate": ("d", .5), "MaximumRate": ("d", 2.), "Volume": ("d", float(l.vol)), "Position": ("x", int(l.ou() * 1e6)), "CanGoNext": ("b", m), "CanGoPrevious": ("b", m), "CanPlay": ("b", bool(l.quoi)), "CanPause": ("b", bool(l.quoi)), "CanSeek": ("b", l.genre != "radio"), "CanControl": ("b", True)}
        return self.fiche() if n == "Metadata" else GLib.Variant(*v[n]) if n in v else None
    def fiche(self):
        l = self.f.l; t, a, _ = self.f.dit_quoi(); d = {"mpris:trackid": GLib.Variant("o", "/org/djetos/scene/" + (S.cle(l.quoi.get("f") or l.quoi.get("url") or "x") if l.quoi else "rien"))}
        if l.quoi:
            d.update({"xesam:title": GLib.Variant("s", t), "xesam:artist": GLib.Variant("as", [l.quoi.get("artiste") or a])}); l.long() and d.update({"mpris:length": GLib.Variant("x", int(l.long() * 1e6))}); l.quoi.get("album") and d.update({"xesam:album": GLib.Variant("s", l.quoi["album"])})
            if self.f.image_: d["mpris:artUrl"] = GLib.Variant("s", Gst.filename_to_uri(self.f.image_))
        return GLib.Variant("a{sv}", d)
    def ecrit(self, _c, _s, _o, _i, n, v): n == "Volume" and self.f.gv.set_value(max(0, min(1, v.get_double()))); return True
    def appel(self, _c, _s, _o, _i, m, p, r):
        l = self.f.l; a = p.unpack(); {"Raise": lambda: self.f.present(), "Quit": lambda: self.f.destroy(), "Next": lambda: l.saute(1), "Previous": lambda: l.saute(-1), "Pause": lambda: l.pause(True), "Play": lambda: l.pause(False), "PlayPause": l.pause, "Stop": lambda: l.pause(True), "Seek": lambda: l.va(l.ou() + a[0] / 1e6), "SetPosition": lambda: l.va(a[1] / 1e6), "OpenUri": lambda: (self.f.present(), self.f.ouvre([a[0]]))}[m](); r.return_value(None)
    def dit(self):
        P = {n: self.lit(0, 0, 0, 0, n) for n in ("PlaybackStatus", "Metadata", "CanGoNext", "CanGoPrevious", "CanPlay", "CanPause", "CanSeek", "Rate")}; self.c.emit_signal(None, "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties", "PropertiesChanged", GLib.Variant("(sa{sv}as)", ("org.mpris.MediaPlayer2.Player", P, [])))
    def saute(self, s): self.c.emit_signal(None, "/org/mpris/MediaPlayer2", "org.mpris.MediaPlayer2.Player", "Seeked", GLib.Variant("(x)", (int(s * 1e6),)))
class Scene(Fen):
    def __init__(self, a, bus):
        super().__init__("La scène", 1080, 720); self.b.set_border_width(0); self.b.set_spacing(0); self.fin_apres = False; self.image_ = None; self.M = []; self.album = None; self.num = {}; self.ch = set(); self.mp = None; self.l = Lecteur(self); h = V(10); h.set_border_width(14); self.b.pack_start(h, True, True, 0); b, self.b = self.b, h
        self.o = {k: self.onglet(k, t) for k, t in (("musique", "Ma musique"), ("radio", "Radios"), ("podcast", "Podcasts"))}; self.b = b; self.o_musique(self.o["musique"]); self.o_radio(self.o["radio"]); self.o_podcast(self.o["podcast"]); self.barre(b); self.mp = Mpris(self, bus) if bus else None
        self.drag_dest_set(Gtk.DestDefaults.ALL, [Gtk.TargetEntry.new("text/uri-list", 0, 0)], Gdk.DragAction.COPY); self.connect("drag-data-received", lambda _w, _c, _x, _y, d, *_: self.recoit([urllib.parse.unquote(u[7:]) for u in d.get_uris() if u.startswith("file://")])); self.p.connect("notify::visible-child-name", lambda *_: self.vient()); self.connect("key-press-event", self.touche); self.connect("destroy", self.quitte); GLib.timeout_add(500, self.temps); GLib.timeout_add_seconds(15, lambda: (self.l.lance and self.l.retient(), True)[1]); GLib.idle_add(lambda: (self.debut(a), False)[1])
    def quitte(self, *_): self.l.retient(); S.conf(volume=self.l.vol); self.l.p.set_state(Gst.State.NULL)
    def debut(self, a): self.scan(); a and self.ouvre(a)
    def ouvre(self, a):
        if a[:1] == ["--radio"]: self.p.set_visible_child_name("radio"); self.cr.set_text(" ".join(a[1:])); self.cherche_radio(True); return
        F = []
        for x in a:
            x = urllib.parse.unquote(x[7:]) if x.startswith("file://") else x
            if os.path.isdir(x): F += [os.path.join(d, n) for d, _, N in sorted(os.walk(x)) for n in sorted(N) if n.lower().endswith(S.SONS)]
            elif x.lower().endswith((".m3u", ".m3u8", ".pls")) and os.path.exists(x): F += S.lit_m3u(x)
            elif x.startswith(("http://", "https://")): F.append(x)
            elif os.path.exists(x): F.append(os.path.abspath(x))
        W = [x for x in F if x.startswith("http")]; F = [x for x in F if not x.startswith("http")]
        if F: self.fond(lambda: [{"f": x, **S.etiquettes(x)} for x in F[:3000]], lambda r, e: r and self.lit(r, 0))
        elif W: self.l.joue("radio", {"nom": urllib.parse.urlsplit(W[0]).hostname, "url": W[0], "logo": "", "id": W[0]})
    def vient(self): n = self.p.get_visible_child_name(); n == "radio" and not self.zr.get_children() and self.mes_radios(); n == "podcast" and self.pp.get_visible_child_name() == "liste" and self.mes_podcasts()
    def derniere(self, k, travail, fini):
        """ne garde que la réponse à la dernière demande"""
        self.num[k] = n = self.num.get(k, 0) + 1; self.fond(travail, lambda r, e: n == self.num[k] and fini(r, e))
    # --- la barre du bas
    def barre(self, b):
        g = Gtk.Box(spacing=12); g.get_style_context().add_class("lecteur"); b.add(g); self.im = Gtk.Image(); self.im.set_size_request(64, 64); g.add(self.im); k = V(0); k.set_valign(Gtk.Align.CENTER); k.set_size_request(210, -1); g.add(k); self.t1 = self.lab("", None, True); self.t2 = self.lab("", "petit", True)
        for t in (self.t1, self.t2): t.set_line_wrap(False); t.set_ellipsize(Pango.EllipsizeMode.END); t.set_max_width_chars(26); k.add(t)
        c = V(2); c.set_valign(Gtk.Align.CENTER); g.pack_start(c, True, True, 0); h = Gtk.Box(spacing=4, halign=Gtk.Align.CENTER); c.add(h); self.bm = self.bascule("media-playlist-shuffle-symbolic", "Mélanger", self.melange); h.add(self.bm); self.bp = self.icone("media-skip-backward-symbolic", "Précédent", lambda: self.l.saute(-1)); h.add(self.bp); self.bj = self.icone("media-playback-start-symbolic", "Lecture ou pause", self.l.pause); self.bj.get_style_context().add_class("rond"); h.add(self.bj); self.bn = self.icone("media-skip-forward-symbolic", "Suivant", lambda: self.l.saute(1)); h.add(self.bn); self.br = self.icone("media-playlist-repeat-symbolic", "Répéter", self.repete); h.add(self.br)
        h = Gtk.Box(spacing=8); c.add(h); self.p1 = self.lab("", "petit", True); h.add(self.p1); self.gp = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 1, 1); self.gp.set_draw_value(False); self.gp.get_accessible().set_name(tr("Avancement")); self.gp.connect("change-value", lambda _w, _s, v: (setattr(self, "tire", v), self.lache_bientot(), False)[2]); h.pack_start(self.gp, True, True, 0); self.p2 = self.lab("", "petit", True); h.add(self.p2); self.tire = None
        h = Gtk.Box(spacing=0, valign=Gtk.Align.CENTER); g.add(h); self.bc = self.icone("emblem-favorite-symbolic", "Garder", self.coeur); h.add(self.bc); self.ba = self.menu("preferences-system-time-symbolic", "Vitesse et minuterie", self.p_temps); h.add(self.ba); h.add(self.menu("audio-speakers-symbolic", "Son", self.p_son)); h.add(self.menu("view-list-symbolic", "À suivre", self.p_file)); self.bl = self.menu("format-justify-center-symbolic", "Paroles", self.p_paroles); h.add(self.bl)
        self.gv = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 1, .02); self.gv.set_draw_value(False); self.gv.set_size_request(90, -1); self.gv.set_value(self.l.vol); self.gv.get_accessible().set_name(tr("Volume")); self.gv.set_tooltip_text(tr("Volume")); self.gv.connect("value-changed", lambda w: self.l.volume(w.get_value())); h.add(self.gv); self.change()
    def bascule(self, i, t, f): x = Gtk.ToggleButton(relief=Gtk.ReliefStyle.NONE, valign=Gtk.Align.CENTER); x.add(Gtk.Image.new_from_icon_name(i, Gtk.IconSize.BUTTON)); x.set_tooltip_text(tr(t)); x.get_accessible().set_name(tr(t)); x.connect("toggled", lambda w: f(w.get_active())); return x
    def menu(self, i, t, f):
        x = Gtk.MenuButton(relief=Gtk.ReliefStyle.NONE, valign=Gtk.Align.CENTER); x.add(Gtk.Image.new_from_icon_name(i, Gtk.IconSize.BUTTON)); x.set_tooltip_text(tr(t)); x.get_accessible().set_name(tr(t)); p = Gtk.Popover.new(x); k = V(8); k.set_border_width(12); p.add(k); x.set_popover(p); x.connect("toggled", lambda w: w.get_active() and (self.vide(k), f(k, p), k.show_all())); return x
    def lache_bientot(self):
        getattr(self, "tl", None) and GLib.source_remove(self.tl)
        def va(): v, self.tire, self.tl = self.tire, None, None; v is not None and self.l.va(v); return False
        self.tl = GLib.timeout_add(160, va)
    def melange(self, oui): self.l.file.bascule(oui)
    def repete(self): f = self.l.file; f.repete = {"non": "tout", "tout": "un", "un": "non"}[f.repete]; self.change()
    def dit_quoi(self):
        """(titre, sous-titre, image) de ce qui passe"""
        l = self.l; x = l.quoi
        if not x: return tr("Rien ne joue"), "", None
        if l.genre == "radio": return l.titre_radio or x["nom"], x["nom"] if l.titre_radio else tr("En direct"), x.get("logo")
        if l.genre == "podcast": return x["titre"], x.get("podcast", ""), x.get("image") or x.get("image_podcast")
        return x["titre"], " · ".join(y for y in (x["artiste"], x["album"]) if y), None
    def change(self):
        if not hasattr(self, "bj"): return
        l = self.l; t, a, i = self.dit_quoi(); self.t1.set_text(t); self.t2.set_text(a); self.t1.set_tooltip_text(t); self.set_title((t + " · " if l.lance else "") + tr("La scène")); self.bj.get_image().set_from_icon_name("media-playback-pause-symbolic" if l.lance else "media-playback-start-symbolic", Gtk.IconSize.LARGE_TOOLBAR); m = l.genre == "musique"; pod = l.genre == "podcast"
        def la(w, oui, clair=1): w.set_sensitive(oui); w.set_opacity(clair if oui else 0)      # un bouton inutile s'efface sans faire bouger les autres
        la(self.bm, not l.genre or m)
        for w in (self.bp, self.bn): la(w, l.genre != "radio"); l.quoi or w.set_sensitive(False)
        self.bp.get_image().set_from_icon_name("media-seek-backward-symbolic" if pod else "media-skip-backward-symbolic", Gtk.IconSize.BUTTON); self.bn.get_image().set_from_icon_name("media-seek-forward-symbolic" if pod else "media-skip-forward-symbolic", Gtk.IconSize.BUTTON); self.bp.set_tooltip_text(tr("Reculer de 30 secondes" if pod else "Précédent")); self.bn.set_tooltip_text(tr("Avancer de 30 secondes" if pod else "Suivant")); self.bj.set_sensitive(bool(l.quoi)); self.gp.set_sensitive(bool(l.quoi) and l.genre != "radio"); r = l.file.repete; self.br.get_image().set_from_icon_name("media-playlist-repeat-song-symbolic" if r == "un" else "media-playlist-repeat-symbolic", Gtk.IconSize.BUTTON); la(self.br, not l.genre or m, .45 if r == "non" else 1); self.br.set_tooltip_text(tr({"non": "Répéter", "tout": "Répète tout", "un": "Répète ce morceau"}[r])); la(self.bc, bool(l.quoi) and not pod, 1 if l.quoi and not pod and self.aime() else .45); la(self.bl, m); self.marque(); self.temps(); self.pochette(l.quoi, i)
    def pochette(self, x, u):
        k = (id(x), u)
        if getattr(self, "kp", None) == k: self.mp and self.mp.dit(); return
        self.kp = k
        def fini(f, e): self.image_ = f; self.met_image(self.im, f, 64, "media-optical-symbolic" if self.l.genre == "musique" else "network-wireless-symbolic" if self.l.genre == "radio" else "audio-x-generic-symbolic"); self.mp and self.mp.dit()
        self.derniere("pochette", lambda: None if not x else S.pochette(x) if "f" in x else S.image(u), fini)
    def met_image(self, w, f, n, secours):
        try: w.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(f, n, n)) if f else w.set_from_icon_name(secours, Gtk.IconSize.DIALOG)
        except GLib.Error: w.set_from_icon_name(secours, Gtk.IconSize.DIALOG)
    def temps(self):
        l = self.l
        if l.genre == "radio": self.p1.set_text(""); self.p2.set_text(tr("En direct") if l.lance else ""); self.gp.set_value(0); return True
        if self.tire is not None: self.p1.set_text(heure(self.tire)); return True
        d = l.long() if l.quoi else 0; p = min(l.ou(), d or 1e9) if l.quoi else 0; self.gp.set_range(0, max(1, d)); self.gp.set_value(p); self.p1.set_text(heure(p) if l.quoi else ""); self.p2.set_text(heure(d) if d else "")
        if getattr(self, "lyr", None): self.suit_paroles(p)
        return True
    def saute(self, s): self.mp and self.mp.saute(s)
    def attente(self, n): self.p2.set_text(f"{n} %") if n < 100 else None
    def rate(self, g): self.change(); self.t2.set_text(tr({"radio": "Cette radio ne répond pas.", "podcast": "Cet épisode ne répond pas."}.get(g, "Ce morceau ne se lit pas.")))
    def coeur(self):
        x = self.l.quoi
        if not x: return
        if self.l.genre == "radio": L = S.conf().get("radios", []); S.conf(radios=[r for r in L if r["id"] != x["id"]] if self.aime() else L + [x]); self.p.get_visible_child_name() == "radio" and not self.cr.get_text() and self.mes_radios()
        else: L = S.listes(); f = L.setdefault("♥", []); f.remove(x["f"]) if x["f"] in f else f.append(x["f"]); S.garde_listes(L)
        self.change()
    def aime(self): x = self.l.quoi; return any(r["id"] == x["id"] for r in S.conf().get("radios", [])) if self.l.genre == "radio" else x.get("f") in S.listes().get("♥", [])
    def choix(self, t, oui, f, g): r = Gtk.RadioButton.new_with_label_from_widget(g[0] if g else None, t); g.append(r); r.set_mode(False); r.set_active(oui); r.connect("toggled", lambda w: w.get_active() and f()); return r
    def p_temps(self, k, p):
        if self.l.genre == "podcast": k.add(self.lab("Vitesse", "petit")); h = Gtk.Box(spacing=4, homogeneous=True); k.add(h); g = []; [h.add(self.choix(f"{v:g}×".replace(".", ","), self.l.vitesse == v, lambda v=v: self.l.allure(v), g)) for v in (.8, 1, 1.25, 1.5, 2)]
        k.add(self.lab("Arrêter la musique", "petit")); h = Gtk.Box(spacing=4, homogeneous=True); k.add(h); f = getattr(self, "arret", None)
        def met(m):
            f = getattr(self, "arret", None); f and GLib.source_remove(f[0]); self.arret = None; self.fin_apres = m == "fin"
            if isinstance(m, int): self.arret = (GLib.timeout_add_seconds(m * 60, self.endort), time.time() + m * 60)
            p.popdown()
        [self.bouton(tr("{0} min").replace("{0}", str(m)), lambda m=m: met(m), h) for m in (15, 30, 60)]; self.bouton("À la fin de ce morceau", lambda: met("fin"), k)
        if f or self.fin_apres: k.add(self.lab(tr("Arrêt dans {0}").replace("{0}", minutes(f[1] - time.time())) if f else tr("Arrêt à la fin de ce morceau"), "bien", True)); self.bouton("Annuler", lambda: met(None), k)
    def endort(self):
        """baisse doucement, puis s'arrête"""
        self.arret = None; v = self.l.vol; n = [20]
        def bas():
            n[0] -= 1; self.l.volume(v * n[0] / 20)
            if n[0] > 0: return True
            self.l.lance and self.l.pause(True); self.l.volume(v); return False
        GLib.timeout_add(400, bas); return False
    def p_son(self, k, p):
        c = S.conf(); g = []; k.add(self.lab("Son", "petit")); [k.add(self.choix(tr(t), c.get("son", "normal") == v, lambda v=v: (S.conf(son=v), self.l.regle(v)), g)) for v, t in (("normal", "Normal"), ("graves", "Plus de graves"), ("voix", "Voix claires"), ("nuit", "Nuit, pour ne pas déranger"))]
    def p_file(self, k, p):
        f = self.l.file; L = f.ordre[f.i + 1:f.i + 41] if self.l.genre == "musique" else []; s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True); s.set_max_content_height(380); s.set_size_request(340, -1); z = V(0); s.add(z); k.add(self.lab("À suivre", "section")); k.add(s)
        for n, i in enumerate(L):
            m = f.L[i]; c = Gtk.Box(); b = Gtk.Button(relief=Gtk.ReliefStyle.NONE); q = V(0); b.add(q)
            for t, s_ in ((m["titre"], None), (m["artiste"], "petit")): w = self.lab(t, s_, True); w.set_line_wrap(False); w.set_ellipsize(Pango.EllipsizeMode.END); w.set_max_width_chars(34); t and q.add(w)
            b.connect("clicked", lambda _, n=n: (setattr(f, "i", f.i + 1 + n), self.l.joue("musique", f.ici()), p.popdown())); c.pack_start(b, True, True, 0); c.add(self.icone("list-remove-symbolic", "Retirer", lambda n=n: (f.retire(f.i + 1 + n), p.popdown()))); z.add(c)
        if not L: z.add(self.lab("Rien après ce morceau.", "petit"))
    def p_paroles(self, k, p):
        x = self.l.quoi; P = S.paroles(x["f"]) if x and "f" in x else []; s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True); s.set_max_content_height(420); s.set_size_request(380, -1); z = V(6); s.add(z); k.add(s); W = [(t, self.lab(l or " ", None if t is None else "petit", True, .5)) for t, l in P]; [z.add(w) for _, w in W]
        if not P: z.add(self.lab("Ce fichier ne contient pas de paroles.", "petit"))
        self.lyr = (W, s, z) if P and P[0][0] is not None else None; p.connect("closed", lambda *_: setattr(self, "lyr", None))
    def suit_paroles(self, t):
        W, s, z = self.lyr; n = max((i for i, (a, _) in enumerate(W) if a <= t + .3), default=-1)
        for i, (_, w) in enumerate(W): c = w.get_style_context(); (c.remove_class if i == n else c.add_class)("petit"); (c.add_class if i == n else c.remove_class)("section")
        if n >= 0: y = W[n][1].get_allocation().y; a = s.get_vadjustment(); a.set_value(y - s.get_allocated_height() / 2)
    # --- ma musique
    def o_musique(self, b):
        h = Gtk.Box(spacing=8); b.add(h); self.bv = self.icone("go-previous-symbolic", "Retour", self.recule); h.add(self.bv); self.bv.set_no_show_all(True); self.cm = Gtk.SearchEntry(placeholder_text=tr("Titre, artiste, album…"), hexpand=True); h.add(self.cm); self.cm.connect("search-changed", lambda *_: self.montre()); self.vue = "albums"; g = []; h2 = Gtk.Box(spacing=0); h2.get_style_context().add_class("linked"); h.add(h2); self.gvue = {}
        for v, t in (("albums", "Albums"), ("artistes", "Artistes"), ("titres", "Titres"), ("listes", "Listes")): r = self.choix(tr(t), v == "albums", lambda v=v: self.va_vue(v), g); self.gvue[v] = r; h2.add(r)
        h.add(self.icone("view-refresh-symbolic", "Relire mon dossier Musique", lambda: self.scan(True))); self.zi = V(4); b.add(self.zi); self.sm = Gtk.Stack(); b.pack_start(self.sm, True, True, 0); self.ma = Gtk.ListStore(GdkPixbuf.Pixbuf, str, object); self.ia = Gtk.IconView(model=self.ma, pixbuf_column=0, item_width=170, activate_on_single_click=True, selection_mode=Gtk.SelectionMode.SINGLE, margin=4, column_spacing=8, row_spacing=10); r = Gtk.CellRendererText(wrap_mode=Pango.WrapMode.WORD_CHAR, wrap_width=165, alignment=Pango.Alignment.CENTER, xalign=.5, yalign=0); self.ia.pack_start(r, False); self.ia.add_attribute(r, "markup", 1); self.ia.connect("item-activated", lambda _, c: self.va_album(self.ma[c][2])); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); s.add(self.ia); self.sm.add_named(s, "grille")
        k = V(8); self.sm.add_named(k, "morceaux"); self.et = Gtk.Box(spacing=16); k.add(self.et); self.mt = Gtk.ListStore(str, str, str, str, str, object); self.tv = Gtk.TreeView(model=self.mt, headers_visible=False, enable_search=False); self.cols = []
        for i, (e, w) in enumerate(((0, 40), (1, 0), (2, 230), (3, 230), (4, 60))): r = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END if i in (1, 2, 3) else 0, xalign=1 if i in (0, 4) else 0, ypad=5); c = Gtk.TreeViewColumn("", r, text=i); c.set_sizing(Gtk.TreeViewColumnSizing.FIXED); w and c.set_fixed_width(w); c.set_expand(not w); self.tv.append_column(c); self.cols.append(c)
        self.tv.set_fixed_height_mode(True); self.tv.connect("row-activated", lambda _, c, _k: self.lit([r[5] for r in self.mt], c.get_indices()[0])); self.tv.connect("button-press-event", self.clic); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); s.add(self.tv); k.pack_start(s, True, True, 0); r = V(0); self.zl = self.liste(r, 4); self.sm.add_named(r, "liste"); self.vides = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, 160, 160); self.vides.fill(0x2a2f5aff)
        try: i = Gtk.IconTheme.get_default().load_icon("media-optical", 96, Gtk.IconLookupFlags.FORCE_SIZE); i.composite(self.vides, 32, 32, 96, 96, 32, 32, 1, 1, GdkPixbuf.InterpType.BILINEAR, 200)
        except (GLib.Error, TypeError): pass
    def scan(self, voulu=False):
        z = self.zi; self.vide(z); deja = S.lire(S.DOS + "/musique.json", [])
        if deja and not self.M: self.M = [m for m in deja if os.path.exists(m["f"])]; self.montre()
        l = self.lab("Je regarde ta musique…", "petit"); z.add(l); b = Gtk.ProgressBar(); z.add(b); z.show_all(); (deja and not voulu) and z.hide()
        def fini(M, e): z.hide(); neuf = M is not None and M != self.M; self.M = M if M is not None else self.M; (neuf or not self.M or voulu) and self.montre()
        self.derniere("scan", lambda: S.indexe(avance=lambda x: GLib.idle_add(lambda: (b.set_fraction(x), False)[1])), fini)
    def recoit(self, F):
        """des morceaux ou des dossiers glissés sur la fenêtre : copiés dans le dossier Musique"""
        import shutil
        def copie():
            d = S.dossier(); os.makedirs(d, exist_ok=True)
            for f in F:
                b = os.path.join(d, os.path.basename(f.rstrip("/")))
                if os.path.exists(b) or os.path.abspath(d).startswith(os.path.abspath(f) + "/"): continue
                if os.path.isdir(f): shutil.copytree(f, b)
                elif f.lower().endswith(S.SONS + (".m3u", ".m3u8")): shutil.copy2(f, b)
        F and self.fond(copie, lambda r, e: (e and self.dit(tr(ERREURS["place"])), self.p.set_visible_child_name("musique"), self.scan(True)))
    def va_vue(self, v): self.vue = v; self.album = None; self.montre()
    def recule(self): self.album = None; self.montre()
    def montre(self):
        q = self.cm.get_text().strip(); self.bv.set_visible(bool(self.album))
        if self.album and not q: self.va_album(self.album); return
        M = S.cherche(self.M, q) if q else self.M
        if not self.M: self.vide(self.zl); self.zl.add(self.lab(tr("Je n'ai pas trouvé de musique. Mets tes morceaux dans le dossier « {0} », ou glisse-les dessus.").replace("{0}", os.path.basename(S.dossier())), None, True)); self.bouton("Ouvrir ce dossier", lambda: (os.makedirs(S.dossier(), exist_ok=True), subprocess.Popen(["xdg-open", S.dossier()], start_new_session=True)), self.zl); self.zl.show_all(); self.sm.set_visible_child_name("liste"); return
        if self.vue == "albums" and not q: self.grille(S.albums(M))
        elif self.vue == "artistes" and not q: self.artistes(M)
        elif self.vue == "listes" and not q: self.montre_listes()
        else: self.vide(self.et); self.morceaux(sorted(M, key=lambda m: (S.plat(m["titre"]), S.plat(m["artiste"]))) if not q else M); not M and self.et.add(self.lab("Rien trouvé.", "petit")); self.et.show_all()
    def artiste(self, a): return tr("Plusieurs artistes") if a == "*" else a or tr("Artiste inconnu")
    def grille(self, A):
        self.ma.clear(); self.sm.set_visible_child_name("grille"); e = GLib.markup_escape_text; self.num["grille"] = n = self.num.get("grille", 0) + 1
        for t, a, L in A[:4000]: self.ma.append([self.vides, f"{e(t or tr('Sans album'))}\n<small><span alpha='65%'>{e(self.artiste(a))}</span></small>", (t, a, L)])
        def travail():
            for i, (_, _, L) in enumerate(A[:4000]):
                if self.num["grille"] != n: return
                f = S.pochette(L[0])
                if f: GLib.idle_add(met, i, f)
        def met(i, f):
            if self.num["grille"] == n:
                try: self.ma[i][0] = GdkPixbuf.Pixbuf.new_from_file_at_scale(f, 160, 160, True)
                except (GLib.Error, IndexError): pass
            return False
        threading.Thread(target=travail, daemon=True).start()
    def va_album(self, x):
        t, a, L = x; self.album = x; self.bv.set_visible(True); h = self.et; self.vide(h); i = Gtk.Image(); self.met_image(i, S.pochette(L[0]) if L else None, 150, "media-optical-symbolic"); h.add(i); k = V(6); k.set_valign(Gtk.Align.CENTER); h.pack_start(k, True, True, 0); w = self.lab(t or tr("Sans album"), "grand", True); k.add(w); an = max((m["an"] for m in L), default=0); k.add(self.lab(" · ".join(y for y in (self.artiste(a) if a is not None else "", str(an) if an and a is not None else "", morceaux_(len(L)), minutes(sum(m["duree"] for m in L)) if L else "") if y), "petit", True)); r = Gtk.Box(spacing=8); k.add(r); self.bouton("Lire", lambda: self.lit(L, 0), r, True); self.bouton("Mélanger", lambda: (self.bm.set_active(True), self.lit(L, random.randrange(len(L)))), r)
        if a is None: self.bouton("Enregistrer en fichier…", lambda: self.exporte(t, L), r); t != "♥" and self.bouton("Effacer la liste", lambda: self.efface_liste(t), r)
        h.show_all(); self.morceaux(L, a not in (None, "*"))
    def morceaux(self, L, album=False):
        self.mt.clear(); self.tv.set_model(None)
        for m in L: self.mt.append(["", m["titre"], m["artiste"], "" if album else m["album"], heure(m["duree"]) if m["duree"] else "", m])
        self.suite_ = album; self.tv.set_model(self.mt); self.cols[3].set_visible(not album); self.cols[2].set_visible(not album or len({m["artiste"] for m in L}) > 1); self.sm.set_visible_child_name("morceaux"); self.marque()
    def marque(self):
        x = (self.l.quoi or {}).get("f")
        for r in self.mt if hasattr(self, "mt") else (): v = "▶" if r[5]["f"] == x and x else str(r[5]["piste"] or "") if getattr(self, "suite_", False) else ""; r[0] != v and r.__setitem__(0, v)
    def artistes(self, M):
        G = {}
        for m in M: a = m["de"] or m["artiste"]; G.setdefault(S.plat(a), [a, []])[1].append(m)
        z = self.zl; self.vide(z); self.sm.set_visible_child_name("liste")
        for _, (a, L) in sorted(G.items(), key=lambda x: (not x[0], x[0]))[:1500]: b = Gtk.Button(relief=Gtk.ReliefStyle.NONE); k = V(0); b.add(k); k.add(self.lab(a or tr("Artiste inconnu"), None, True)); k.add(self.lab(morceaux_(len(L)), "petit", True)); b.connect("clicked", lambda _, a=a, L=L: self.va_artiste(a, L)); z.add(b)
        z.show_all()
    def va_artiste(self, a, L): self.album = (a or tr("Artiste inconnu"), "*", [m for x in S.albums(L) for m in x[2]]); self.va_album(self.album)
    def montre_listes(self):
        z = self.zl; self.vide(z); self.sm.set_visible_child_name("liste"); T = {m["f"]: m for m in self.M}; h = Gtk.Box(spacing=8); z.add(h); self.bouton("Nouvelle liste", lambda: self.nouvelle([]), h); self.bouton("Ouvrir une liste (M3U)", self.importe, h)
        for n, F in sorted(S.listes().items(), key=lambda x: (x[0] != "♥", S.plat(x[0]))): L = [T[f] for f in F if f in T]; b = Gtk.Button(relief=Gtk.ReliefStyle.NONE); k = V(0); b.add(k); k.add(self.lab("♥  " + tr("Mes préférés") if n == "♥" else n, None, True)); k.add(self.lab(morceaux_(len(L)), "petit", True)); b.connect("clicked", lambda _, n=n, L=L: L and self.va_album((n, None, L))); z.add(b)
        R = sorted(self.M, key=lambda m: -m.get("vu", 0))[:60]; b = Gtk.Button(relief=Gtk.ReliefStyle.NONE); b.add(self.lab("Ajoutés récemment")); b.connect("clicked", lambda *_: R and self.va_album((tr("Ajoutés récemment"), "*", R))); z.add(b); z.show_all()
    def nouvelle(self, L):
        w, g = self.dialogue("Nouvelle liste"); e = Gtk.Entry(activates_default=True, placeholder_text=tr("Son nom")); g.add(e); w.show_all()
        if w.run() == 1 and e.get_text().strip(): n = e.get_text().strip()[:60]; P = S.listes(); P.setdefault(n, []); P[n] += [m["f"] for m in L if m["f"] not in P[n]]; S.garde_listes(P)
        w.destroy(); self.vue == "listes" and not self.album and self.montre()
    def importe(self):
        for f in self.fichiers("Ouvrir une liste (M3U)", ["*.m3u", "*.m3u8", "*.pls"]): P = S.listes(); P[os.path.splitext(os.path.basename(f))[0]] = [x for x in S.lit_m3u(f) if not x.startswith("http")]; S.garde_listes(P)
        self.montre()
    def exporte(self, n, L):
        d = Gtk.FileChooserDialog(title=tr("Enregistrer"), transient_for=self, action=Gtk.FileChooserAction.SAVE); d.add_button(tr("Annuler"), 0); d.add_button(tr("Enregistrer"), 1); d.set_do_overwrite_confirmation(True); d.set_current_folder(S.dossier()) if os.path.isdir(S.dossier()) else None; d.set_current_name((tr("Mes préférés") if n == "♥" else n).replace("/", "-") + ".m3u8")
        if d.run() == 1: S.ecrit_m3u(d.get_filename(), L)
        d.destroy()
    def efface_liste(self, n):
        if self.sur(tr("Effacer la liste « {0} » ? Les morceaux restent sur le PC.").replace("{0}", n), "Effacer"): P = S.listes(); P.pop(n, None); S.garde_listes(P); self.recule()
    def lit(self, L, i): self.l.rates = 0; x = self.l.file.met(L, i); x and self.l.joue("musique", x)
    def clic(self, w, e):
        if e.button != 3: return False
        c = w.get_path_at_pos(int(e.x), int(e.y))
        if not c: return True
        w.set_cursor(c[0]); x = self.mt[c[0]][5]; m = Gtk.Menu()
        def y(t, f, s=None): i = Gtk.MenuItem(label=t); f and i.connect("activate", lambda *_: f()); (s or m).append(i); return i
        def file(apres): (self.l.file.ajoute([x], apres) if self.l.genre == "musique" and self.l.quoi else self.lit([x], 0))
        y(tr("Lire ensuite"), lambda: file(True)); y(tr("Ajouter à la file"), lambda: file(False)); s = Gtk.Menu(); y(tr("Ajouter à une liste"), None).set_submenu(s)
        def dans(n): P = S.listes(); x["f"] in P.setdefault(n, []) or P[n].append(x["f"]); S.garde_listes(P); self.change()
        y("♥  " + tr("Mes préférés"), lambda: dans("♥"), s); [y(n, lambda n=n: dans(n), s) for n in S.listes() if n != "♥"]; y(tr("Nouvelle liste"), lambda: self.nouvelle([x]), s)
        if self.album and self.album[1] is None: n = self.album[0]; y(tr("Retirer de cette liste"), lambda: (S.garde_listes({**S.listes(), n: [f for f in S.listes()[n] if f != x["f"]]}), self.va_album((n, None, [z for z in self.album[2] if z is not x]))))
        os.path.exists("/usr/bin/kdeconnect-cli") and y(tr("Envoyer sur mon téléphone"), lambda: subprocess.Popen(["djet-telepathie", x["f"]], start_new_session=True)); y(tr("Montrer dans le dossier"), lambda: subprocess.Popen(["xdg-open", os.path.dirname(x["f"])], start_new_session=True)); m.show_all(); m.attach_to_widget(self); m.popup_at_pointer(e); return True
    # --- les radios
    def o_radio(self, b):
        import djet_lieux as X
        h = Gtk.Box(spacing=8); b.add(h); self.cr = Gtk.SearchEntry(placeholder_text=tr("Nom d'une radio…"), hexpand=True); h.add(self.cr); self.cr.connect("search-changed", lambda *_: self.cherche_radio()); self.gr = Gtk.ComboBoxText(); [self.gr.append(k or "-", tr(t)) for k, t in GENRES]; self.gr.set_active(0); h.add(self.gr); self.pr = Gtk.ComboBoxText(); P = sorted(((X.pays(c, CODE), c) for c in "FR BE CH CA DE AT ES IT PT GB US IE NL PL TR MA DZ TN EG SA SN CI BR MX AR JP SE NO DK FI GR RO CZ HU UA LU".split()), key=lambda x: S.plat(x[0])); self.pr.append("-", tr("Tous les pays")); [self.pr.append(c, n) for n, c in P]; d = S.conf().get("pays") or self.pays(); self.pr.set_active_id(d) or self.pr.set_active(0); h.add(self.pr); self.gr.connect("changed", lambda *_: self.cherche_radio(force=True)); self.pr.connect("changed", lambda *_: (S.conf(pays=self.pr.get_active_id()), self.cherche_radio(force=True))); s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); b.pack_start(s, True, True, 0); self.zr = V(10); s.add(self.zr)
    def pays(self):
        """le pays du fuseau horaire du PC, sinon celui de la langue"""
        try:
            z = os.path.realpath("/etc/localtime").split("zoneinfo/")[-1]
            for l in open("/usr/share/zoneinfo/zone.tab"):
                p = l.split("\t")
                if len(p) > 2 and p[2].strip() == z: return p[0]
        except OSError: pass
        return {"en": "GB", "ar": "DZ"}.get(CODE, CODE.upper())
    def carreaux(self, L, fait): f = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, valign=Gtk.Align.START, min_children_per_line=2, max_children_per_line=5, column_spacing=8, row_spacing=8); [f.add(fait(x)) for x in L]; return f
    def tuile(self, titre, sous, u, f, secours="network-wireless-symbolic", coins=None):
        b = Gtk.Button(relief=Gtk.ReliefStyle.NONE); b.get_style_context().add_class("carte"); h = Gtk.Box(spacing=10); b.add(h); i = Gtk.Image.new_from_icon_name(secours, Gtk.IconSize.DIALOG); i.set_size_request(48, 48); h.add(i); k = V(0); k.set_valign(Gtk.Align.CENTER); h.pack_start(k, True, True, 0)
        for t, s in ((titre, None), (sous, "petit")): w = self.lab(t, s, True); w.set_line_wrap(False); w.set_ellipsize(Pango.EllipsizeMode.END); w.set_width_chars(14); w.set_max_width_chars(22); k.add(w)
        b.set_tooltip_text(titre); b.connect("clicked", lambda *_: f())
        def va(): p = S.image(u); p and GLib.idle_add(lambda: (self.met_image(i, p, 48, secours), False)[1])
        u and self.plus_tard(va); return b
    def plus_tard(self, f):
        """les petites images se chargent quatre à la fois"""
        if not hasattr(self, "px"): from concurrent.futures import ThreadPoolExecutor; self.px = ThreadPoolExecutor(4)
        self.px.submit(f)
    def tuile_radio(self, r): return self.tuile(r["nom"], r.get("genres") or r.get("pays") or "", r.get("logo"), lambda: self.l.joue("radio", r))
    def mes_radios(self):
        z = self.zr; self.vide(z); L = S.conf().get("radios", [])
        if L: z.add(self.lab("Mes radios", "section")); z.add(self.carreaux(L, self.tuile_radio))
        z.show_all(); self.cherche_radio(force=True, garde=True)
    def cherche_radio(self, joue=False, force=False, garde=False):
        q = self.cr.get_text().strip(); z = self.zr; g = self.gr.get_active_id(); g = "" if g == "-" else g; p = self.pr.get_active_id(); p = "" if p == "-" else p
        if not q and not force and not garde: self.mes_radios(); return
        if q and len(q) < 2: return
        if not garde: self.vide(z); L = S.conf().get("radios", []) if not q else []; L and [z.add(self.lab("Mes radios", "section")), z.add(self.carreaux(L, self.tuile_radio))]
        w = self.lab("Je cherche…", "petit"); z.add(w); z.show_all()
        def travail(): r = S.radios(q, p, g); return r or (S.radios(q, "", g) if q and p else r)
        def fini(R, e):
            z.remove(w) if w.get_parent() is z else None
            if e: z.add(self.lab(ERREURS["reseau"], "alerte")); self.bouton("Réessayer", self.mes_radios, z)
            elif R: z.add(self.lab("Trouvées" if q else dict(GENRES)[g], "section")); z.add(self.carreaux(R, self.tuile_radio)); joue and self.l.joue("radio", R[0])
            else: z.add(self.lab("Rien trouvé.", "petit"))
            z.show_all()
        self.derniere("radio", travail, fini)
    # --- les podcasts
    def o_podcast(self, b):
        h = Gtk.Box(spacing=8); b.add(h); self.bo = self.icone("go-previous-symbolic", "Retour", self.mes_podcasts); h.add(self.bo); self.bo.set_no_show_all(True); self.cp = Gtk.SearchEntry(placeholder_text=tr("Un sujet, un nom, ou l'adresse d'un podcast…"), hexpand=True); h.add(self.cp); self.cp.connect("activate", lambda *_: self.cherche_podcast()); self.cp.connect("search-changed", lambda *_: not self.cp.get_text().strip() and self.mes_podcasts()); self.bouton("Chercher", self.cherche_podcast, h); self.mo = self.menu("open-menu-symbolic", "Plus", self.p_opml); h.add(self.mo); self.pp = Gtk.Stack(); b.pack_start(self.pp, True, True, 0); r = V(0); self.zo = self.liste(r, 8); self.pp.add_named(r, "liste"); r = V(0); self.ze = self.liste(r, 6); self.pp.add_named(r, "episodes")
    def p_opml(self, k, p):
        def ouvre():
            p.popdown()
            for f in self.fichiers("Reprendre mes abonnements (OPML)", ["*.opml", "*.xml"], False):
                try: [S.abonne(x) for x in S.lit_opml(f)]
                except S.Erreur: self.dit(tr("Ce fichier ne contient pas d'abonnements."))
            self.mes_podcasts()
        def garde():
            p.popdown(); d = Gtk.FileChooserDialog(title=tr("Enregistrer"), transient_for=self, action=Gtk.FileChooserAction.SAVE); d.add_button(tr("Annuler"), 0); d.add_button(tr("Enregistrer"), 1); d.set_current_name("podcasts.opml"); d.run() == 1 and S.ecrit_opml(d.get_filename()); d.destroy()
        self.bouton("Reprendre mes abonnements (OPML)", ouvre, k); S.abonnements() and self.bouton("Enregistrer mes abonnements (OPML)", garde, k)
    def mes_podcasts(self):
        z = self.zo; self.vide(z); self.pp.set_visible_child_name("liste"); self.bo.hide(); A = S.abonnements(); self.ouvert = None
        if not A: z.add(self.lab("Cherche un podcast, puis abonne-toi : les nouveaux épisodes arriveront ici.", "petit")); z.show_all(); return
        z.add(self.lab("Mes podcasts", "section")); z.add(self.carreaux(A, lambda a: self.tuile(a["titre"], a["de"], a["image"], lambda: self.va_podcast(a["url"]), "audio-x-generic-symbolic"))); w = self.lab("Je regarde les nouveaux épisodes…", "petit"); z.add(w); z.show_all()
        def fini(R, e):
            w.destroy(); R = R or []; C = [(p, x) for p, x in R if S.ecoutes().get(x["id"], {}).get("ou")]; N = [y for y in R if y not in C]
            for t, L in (("À reprendre", C[:5]), ("Nouveaux épisodes", N[:40])):
                if L: z.add(self.lab(t, "section")); [z.add(self.episode(p, x, True)) for p, x in L]
            z.show_all()
        self.derniere("podcast", S.nouveautes, fini)
    def cherche_podcast(self):
        q = self.cp.get_text().strip()
        if q.startswith(("http://", "https://", "feed://")): self.va_podcast(q.replace("feed://", "https://")); return
        if len(q) < 2: return
        z = self.zo; self.vide(z); self.bo.show(); self.pp.set_visible_child_name("liste"); z.add(self.lab("Je cherche…", "petit")); z.show_all(); pa = S.conf().get("pays") or self.pays()
        def fini(R, e):
            self.vide(z)
            if e: z.add(self.lab(ERREURS["reseau"], "alerte")); self.bouton("Réessayer", self.cherche_podcast, z)
            elif R: z.add(self.carreaux(R, lambda a: self.tuile(a["titre"], a["de"], a["image"], lambda: self.va_podcast(a["url"]), "audio-x-generic-symbolic")))
            else: z.add(self.lab("Rien trouvé.", "petit"))
            z.show_all()
        self.derniere("podcast", lambda: S.cherche_podcasts(q, pa if pa != "-" else "FR"), fini)
    def va_podcast(self, u, n=60, neuf=False):
        z = self.ze; self.vide(z); self.bo.show(); self.pp.set_visible_child_name("episodes"); z.add(self.lab("J'ouvre le podcast…", "petit")); z.show_all(); self.ouvert = u
        def fini(p, e):
            self.vide(z)
            if e or not p: z.add(self.lab(ERREURS.get(str(e), ERREURS["reseau"]), "alerte")); self.bouton("Réessayer", lambda: self.va_podcast(u), z); z.show_all(); return
            h = Gtk.Box(spacing=16); z.add(h); i = Gtk.Image.new_from_icon_name("audio-x-generic-symbolic", Gtk.IconSize.DIALOG); i.set_size_request(130, 130); i.set_valign(Gtk.Align.START); h.add(i); k = V(6); h.pack_start(k, True, True, 0); k.add(self.lab(p["titre"], "grand", True)); p["de"] and k.add(self.lab(p["de"], "petit", True)); t = self.lab(p["texte"], "petit", True); t.set_lines(4); t.set_ellipsize(Pango.EllipsizeMode.END); k.add(t); r = Gtk.Box(spacing=8); k.add(r); ab = any(a["url"] == u for a in S.abonnements()); self.bouton("Se désabonner" if ab else "S'abonner", lambda: (S.desabonne(u) if ab else S.abonne(p), self.va_podcast(u, n)), r, not ab); self.bouton("Actualiser", lambda: self.va_podcast(u, n, True), r); self.plus_tard(lambda: (lambda f: f and GLib.idle_add(lambda: (self.met_image(i, f, 130, "audio-x-generic-symbolic"), False)[1]))(S.image(p["image"])))
            [z.add(self.episode(p, x)) for x in p["episodes"][:n]]; len(p["episodes"]) > n and self.bouton("Voir plus d'épisodes", lambda: self.va_podcast(u, n + 200), z); z.show_all()
        self.derniere("podcast", lambda: S.podcast(u, neuf), fini)
    def episode(self, p, x, nom=False):
        c = self.carte(); E = S.ecoutes().get(x["id"], {}); d = datetime.datetime.fromtimestamp(x["quand"]) if x["quand"] else None; d = "" if not d else date_dite(d) if (datetime.datetime.now() - d).days < 300 else date_dite(d, False, True); y = {**x, "podcast": p["titre"], "image_podcast": p["image"]}; b = self.icone("media-playback-start-symbolic", "Lire", lambda: self.l.joue("podcast", y, E.get("ou", 0))); c.add(b); k = V(2); c.pack_start(k, True, True, 0); t = self.lab(x["titre"], None, True); t.set_max_width_chars(60); k.add(t); reste = E.get("ou") and x["duree"] and x["duree"] - E["ou"]; k.add(self.lab(" · ".join(z for z in (p["titre"] if nom else "", d, tr("Écouté") if E.get("fini") else tr("reste {0}").replace("{0}", minutes(reste)) if reste else minutes(x["duree"]) if x["duree"] else "") if z), "petit", True)); c.set_tooltip_text(x["texte"][:600]); f = S.fichier(x)
        def met():
            for w in g.get_children(): g.remove(w)
            if x["id"] in self.ch: g.add(self.lab("…", "petit", True))
            elif os.path.exists(f): g.add(self.icone("user-trash-symbolic", "Effacer la copie du PC", lambda: (os.remove(f), met())))
            else: g.add(self.icone("folder-download-symbolic", "Garder sur le PC", garde))
            g.show_all()
        def garde():
            self.ch.add(x["id"]); met()
            def fini(r, e): self.ch.discard(x["id"]); met(); e and self.dit(tr(ERREURS.get(str(e), ERREURS["reseau"])))
            self.fond(lambda: S.garde(x, lambda v: GLib.idle_add(lambda: ([w.set_text(f"{round(v * 100)} %") for w in g.get_children() if isinstance(w, Gtk.Label)], False)[1])), fini)
        g = Gtk.Box(valign=Gtk.Align.CENTER); c.add(g); met(); ok = self.icone("object-select-symbolic", "Marquer comme écouté", lambda: (S.note(x["id"], 0, not S.ecoutes().get(x["id"], {}).get("fini")), self.podcast_fini())); ok.set_opacity(1 if E.get("fini") else .45); c.add(ok); return c
    def podcast_fini(self): self.p.get_visible_child_name() == "podcast" and (self.va_podcast(self.ouvert) if getattr(self, "ouvert", None) else self.mes_podcasts())
    def touche(self, _, e):
        k = Gdk.keyval_name(e.keyval); c = e.state & Gdk.ModifierType.CONTROL_MASK
        if c and k == "f": {"musique": self.cm, "radio": self.cr, "podcast": self.cp}[self.p.get_visible_child_name()].grab_focus(); return True
        if isinstance(self.get_focus(), Gtk.Entry): return False
        if k == "space": self.l.pause()
        elif c and k in ("Right", "Left"): self.l.saute(1 if k == "Right" else -1)
        else: return False
        return True
def principal(a):
    try: bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    except GLib.Error: bus = None
    if bus:
        r = bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "RequestName", GLib.Variant("(su)", (NOM, 4)), None, 0, 3000, None).unpack()[0]
        if r == 3:      # déjà ouverte : elle prend la suite
            c = lambda m, v=None: bus.call_sync(NOM, "/org/mpris/MediaPlayer2", *m, v, None, 0, 5000, None)
            [c(("org.mpris.MediaPlayer2.Player", "OpenUri"), GLib.Variant("(s)", (x if "://" in x else Gst.filename_to_uri(os.path.abspath(x)),))) for x in a[:1] if not x.startswith("--")]; c(("org.mpris.MediaPlayer2", "Raise")); return
    ouvrir(lambda: Scene(a, bus), b".djet popover { background: #141a3c; } .lecteur { background: #0b0f28; border-top: 1px solid #2a3264; padding: 10px 14px; } .rond { background: #22b8d6; border-radius: 40px; min-width: 40px; min-height: 40px; } .djet iconview { background: transparent; color: #e6ebff; } .djet iconview:selected, .djet iconview:hover { background: rgba(120,140,255,.18); border-radius: 10px; } .djet treeview { background: transparent; color: #e6ebff; } .djet treeview:selected { background: #2b3a86; } .djet treeview:hover { background: rgba(120,140,255,.14); }")
