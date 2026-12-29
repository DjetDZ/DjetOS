import datetime as D, http.server, json, os, sys, tempfile, threading, time; os.environ["HOME"] = tempfile.mkdtemp(); sys.path.insert(0, "files"); vus = []
from zoneinfo import ZoneInfo
Z = ZoneInfo("Europe/Paris"); N = D.datetime(2026, 12, 29, 6, 20, tzinfo=Z)
def donnees(f):
    s = []
    for h in range(60): t = N.replace(minute=0) + D.timedelta(hours=h); a, v, c, p = f(h); s.append({"time": t.astimezone(D.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "data": {"instant": {"details": {"air_temperature": a, "wind_speed": v}}, "next_1_hours": {"summary": {"symbol_code": c}, "details": {"precipitation_amount": p}}}})
    return {"properties": {"timeseries": s}}
class S(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        vus.append((self.path, self.headers["User-Agent"], self.headers["If-Modified-Since"])); c = 304 if self.headers["If-Modified-Since"] else 200; self.send_response(c); self.send_header("Expires", time.strftime("%a, %d %b %Y %H:%M:%S GMT", time.gmtime(time.time() + 1800))); self.send_header("Last-Modified", "Tue, 29 Dec 2026 05:00:00 GMT"); self.end_headers(); c == 200 and self.wfile.write(json.dumps(donnees(lambda h: (h / 2 - 2, 3, "rain" if h == 8 else "cloudy", 1.2 if h == 8 else 0))).encode())
    def log_message(self, *a): pass
s = http.server.HTTPServer(("127.0.0.1", 0), S); threading.Thread(target=s.serve_forever, daemon=True).start(); os.environ["DJET_METEO"] = f"http://127.0.0.1:{s.server_port}/x"; import djet_meteo as W
d, le = W.charger(47.63586, 7.00498); W.charger(47.63586, 7.00498); assert len(vus) == 1 and vus[0][0] == "/x?lat=47.64&lon=7.00" and "DjetOS" in vus[0][1], vus
c = json.load(open(W.CACHE)); c["fin"] = 0; json.dump(c, open(W.CACHE, "w")); assert W.charger(47.63586, 7.00498)[0] == d and vus[1][2], vus   # pas changé : on garde
c = json.load(open(W.CACHE)); c["fin"] = 0; json.dump(c, open(W.CACHE, "w")); s.shutdown(); s.server_close(); assert W.charger(47.63586, 7.00498)[0] == d and W.charger(1, 1) == (None, 0)   # sans Internet
h = W.heures(d, "Europe/Paris", N, 16); assert len(h) == 17 and h[0][0].hour == 6, (len(h), h[0]); r = W.resume(h); assert (r["maintenant"], r["mini"], r["maxi"]) == (-2, -2, 6) and [t for t, _ in r["conseils"]] == ["Pluie vers {0} : prends un parapluie.", "Ça peut geler sur la route."] and r["conseils"][0][1].hour == 14, r
r = W.resume(W.heures(donnees(lambda h: (33, 16 if h == 5 else 2, "clearsky_day", 0)), "Europe/Paris", N, 16)); assert [t[:5] for t, _ in r["conseils"]] == ["Gross", "Vent "] and W.temps("clearsky_night")[0] == "Ciel dégagé" and W.temps("heavyrainshowersandthunder_day")[0] == "Orage" and W.temps("partlycloudy_day")[0] == "Éclaircies"
print("météo : prévisions, conseils et panne d'Internet compris")
