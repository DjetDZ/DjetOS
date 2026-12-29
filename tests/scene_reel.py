"""La scène avec le vrai Internet : annuaire des radios, une radio et un épisode vraiment lus, les trois annuaires de podcasts"""
import json, os, sys, tempfile
if __name__ == "__main__":
    os.environ["HOME"] = tempfile.mkdtemp(); sys.path.insert(0, "files"); import djet_scene as S, gi; gi.require_version("Gst", "1.0"); from gi.repository import Gst; Gst.init(None)
    def joue(u, s=25):
        """lit vraiment, sans haut-parleur : rend les secondes de son décodées"""
        p = Gst.ElementFactory.make("playbin3", None); p.set_property("audio-sink", Gst.parse_bin_from_description("fakesink sync=true", True)); p.set_property("video-sink", Gst.ElementFactory.make("fakesink", None)); p.set_property("uri", u); p.set_state(Gst.State.PLAYING); b = p.get_bus(); r = 0
        for _ in range(s):
            m = b.timed_pop_filtered(Gst.SECOND, Gst.MessageType.ERROR | Gst.MessageType.EOS); ok, x = p.query_position(Gst.Format.TIME); r = max(r, x / Gst.SECOND if ok else 0)
            if m and m.type == Gst.MessageType.ERROR: print("  erreur :", m.parse_error()[0].message[:120]); break
            if r > 3: break
        p.set_state(Gst.State.NULL); return r
    R = S.radios(pays="FR"); print(len(R), "radios :", [r["nom"] for r in R[:6]]); assert len(R) > 20; ok = 0
    for r in R[:8]: x = joue(S.flux(r["url"])); print(f"  {r['nom']} : {x:.1f} s"); ok += x > 2
    assert ok >= 6, "trop de radios muettes"; assert S.radios("fip") and S.radios(genre="jazz") and S.radios(pays="DZ")
    for n, u in (("itunes", "https://itunes.apple.com/search?media=podcast&limit=3&country=FR&term=histoire"), ("gpodder", "https://gpodder.net/search.json?q=histoire"), ("fyyd", "https://api.fyyd.de/0.2/search/podcast?count=2&title=histoire")):
        try: print("annuaire", n, len(json.dumps(json.loads(S.web(u)))), "octets")
        except (OSError, ValueError) as e: print("annuaire", n, "muet :", e)
    P = S.cherche_podcasts("histoire"); print(len(P), "podcasts :", [p["titre"] for p in P[:4]]); assert len(P) > 5; ok = 0
    for p in P[:6]:
        try: e = S.podcast(p["url"])["episodes"]; x = joue(e[0]["url"]) if e else 0; print(f"  {p['titre']} : {len(e)} épisodes, {x:.1f} s lues"); ok += x > 2
        except S.Erreur as z: print(" ", p["titre"], z)
    assert ok >= 2; print("scène : vraies sources justes")
