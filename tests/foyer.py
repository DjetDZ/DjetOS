"""Le foyer : douze faux appareils parlent chacun leur langage ; on les trouve, on les règle, on relit. Puis les noms, les ambiances, les phrases et la prudence."""
import base64, hashlib, http.server, json, os, re, socket, socketserver, ssl, struct, subprocess, sys, tempfile, threading, time, urllib.parse
os.environ["HOME"] = T = tempfile.mkdtemp(); ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ICI + "/files", "/usr/share/djetos"]
import djet_foyer as F
nb = 0
def ok(t, v): global nb; nb += 1; print(("OK   " if v else "NON  ") + t, flush=True); v or os._exit(1)
subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-days", "30", "-subj", "/CN=001788fffe", "-keyout", T + "/k", "-out", T + "/c"], capture_output=True, check=True)
class Web:
    """un faux appareil web. f(methode, chemin, questions, corps, entetes) rend (code, réponse)"""
    def __init__(s, marque, ip, f, tls=False, port=0):
        class H(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            def va(h):
                u = urllib.parse.urlsplit(h.path); b = h.rfile.read(int(h.headers.get("Content-Length") or 0)); r = f(h.command, u.path, dict(urllib.parse.parse_qsl(u.query, True)), b, h.headers); x = b"" if r[1] is None else json.dumps(r[1]).encode(); h.send_response(r[0]); h.send_header("Content-Length", str(len(x))); h.send_header("Content-Type", "application/json"); [h.send_header(*z) for z in r[2:]]; h.end_headers(); h.wfile.write(x)
            do_GET = do_PUT = do_POST = do_PATCH = va
            def log_message(*a): pass
        s.S = http.server.ThreadingHTTPServer(ou(marque, ip, port), H); s.S.daemon_threads = True
        if tls: x = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); x.load_cert_chain(T + "/c", T + "/k"); s.S.socket = x.wrap_socket(s.S.socket, server_side=True)
        s.port = F.PORTS[marque, ip] = s.S.server_address[1]; threading.Thread(target=s.S.serve_forever, daemon=True).start()
def J(b): return json.loads(b or b"{}")
socketserver.BaseServer.handle_error = lambda *_: None; socketserver.TCPServer.allow_reuse_address = True; http.server.HTTPServer.server_bind = lambda s: (socketserver.TCPServer.server_bind(s), setattr(s, "server_name", "faux"), setattr(s, "server_port", s.server_address[1]))          # sans chercher de nom sur Internet
BASE = next((a[7:] for a in sys.argv if a.startswith("--faux=")), ""); VRAIS = {"shelly": 80, "tasmota": 80, "wled": 80, "hue": 443, "dirigera": 8443, "elgato": 9123, "nanoleaf": 16021, "wiz": 38899, "lifx": 56700, "yeelight": 55443, "kasa": 9999, "maison": 8123}
def ou(marque, ip, port=0): return ((BASE + ip.split(".")[-1]) if BASE else ip, VRAIS[marque] if BASE else port)          # --faux=10.0.0. : les faux appareils restent en marche, avec leurs vrais ports
A = {}        # l'état de chaque faux appareil
# --- Shelly de deuxième génération, avec mot de passe
def shelly2(m, ch, q, b, h):
    s = A["shelly2"]
    if ch == "/shelly": return 200, {"name": None, "id": "shellypro2-a1", "mac": "A8032ABE0001", "gen": 2, "app": "Pro2", "auth_en": True}
    a = h.get("Authorization", ""); d = dict(re.findall(r'(\w+)="?([^",]+)"?', a)); H = lambda t: hashlib.sha256(t.encode()).hexdigest(); u = ch + ("?" + urllib.parse.urlencode(q) if q else "")
    if d.get("response") != H(":".join((H("admin:shellypro2-a1:secret"), "n1", d.get("nc", ""), d.get("cnonce", ""), "auth", H(f"{m}:{d.get('uri')}")))): return 401, None, ("WWW-Authenticate", 'Digest qop="auth", realm="shellypro2-a1", nonce="n1", algorithm=SHA-256')
    if ch == "/rpc/Shelly.GetStatus": return 200, {"sys": {}, "wifi": {}, "switch:0": {"id": 0, "output": s["0"], "apower": 41.5 if s["0"] else 0, "temperature": {"tC": 40}}, "light:0": {"id": 0, "output": s["l"], "brightness": s["b"]}, "cover:0": {"id": 0, "state": "stopped", "current_pos": s["pos"]}, "thermostat:0": {"id": 0, "enable": True, "target_C": s["c"], "current_C": 18.4}}
    if ch == "/rpc/Shelly.GetConfig": return 200, {"sys": {"device": {"name": "Tableau"}}, "switch:0": {"name": "Cafetière"}, "light:0": {"name": None}, "cover:0": {"name": "Volet"}, "thermostat:0": {"name": "Radiateur"}}
    if ch == "/rpc/Switch.Set": s["0"] = q["on"] == "true"; return 200, {"was_on": False}
    if ch == "/rpc/Light.Set": s["l"] = q.get("on", "true") == "true"; s["b"] = int(q.get("brightness", s["b"])); return 200, None
    if ch == "/rpc/Cover.Open": s["pos"] = 100; return 200, None
    if ch == "/rpc/Cover.Close": s["pos"] = 0; return 200, None
    if ch == "/rpc/Cover.GoToPosition": s["pos"] = int(q["pos"]); return 200, None
    if ch == "/rpc/Thermostat.SetConfig": s["c"] = json.loads(q["config"])["target_C"]; return 200, {"restart_required": False}
    return 404, {"code": 404}
A["shelly2"] = {"0": True, "l": False, "b": 60, "pos": 100, "c": 19}; Web("shelly", "127.0.1.1", shelly2)
def shelly1(m, ch, q, b, h):
    s = A["shelly1"]
    if ch == "/shelly": return 200, {"type": "SHRGBW2", "mac": "E09806A9BBE4", "auth": False, "fw": "x"}
    if ch == "/status": return 200, {"lights": [{"ison": s["on"], "mode": s["mode"], "red": s["c"][0], "green": s["c"][1], "blue": s["c"][2], "white": 0, "gain": s["g"], "brightness": s["g"], "temp": s["t"]}], "meters": [{"power": 7.2}]}
    if ch == "/settings": return 200, {"name": "Ruban", "mode": "color", "lights": [{"name": None}]}
    if ch == "/light/0":
        if "turn" in q: s["on"] = q["turn"] == "on"
        s["mode"] = q.get("mode", s["mode"]); s["g"] = int(q.get("gain", s["g"])); s["t"] = int(q.get("temp", s["t"])); s["c"] = [int(q.get(k, v)) for k, v in zip(("red", "green", "blue"), s["c"])]; return 200, {}
    return 404, None
A["shelly1"] = {"on": True, "mode": "color", "c": [255, 0, 0], "g": 80, "t": 3000}; Web("shelly", "127.0.1.2", shelly1)
# --- Tasmota et WLED
def tasmota(m, ch, q, b, h):
    s = A["tasmota"]; c = q.get("cmnd", "")
    if ch != "/cm": return 404, None
    if s.get("mot") and q.get("password") != s["mot"]: return 401, {"WARNING": "Need user=<username>&password=<password>"}
    x = re.fullmatch(r"(\w+) ?(.*)", c); k, v = x[1], x[2]
    if k == "Power": s["on"] = v == "ON"
    elif k == "Dimmer": s["d"] = int(v); s["on"] = True
    elif k == "HSBColor1": s["h"] = int(v); s["coul"] = True
    elif k == "HSBColor2": s["s"] = int(v)
    elif k == "CT": s["ct"] = int(v); s["s"] = 0
    return 200, {"Status": {"DeviceName": "Bureau", "FriendlyName": ["Lampe bureau"], "Power": 1}, "StatusNET": {"Mac": "DC:4F:22:00:11:22"}, "StatusSNS": {"Time": "x"}, "StatusSTS": {"POWER": "ON" if s["on"] else "OFF", "Dimmer": s["d"], "Color": "x", "HSBColor": f"{s['h']},{s['s']},{s['d']}", "CT": s["ct"], "Wifi": {}}}
A["tasmota"] = {"on": False, "d": 50, "h": 0, "s": 0, "ct": 300}; Web("tasmota", "127.0.1.3", tasmota)
def wled(m, ch, q, b, h):
    s = A["wled"]
    if ch == "/json/info": return 200, {"ver": "0.15", "leds": {"count": 30}, "name": "Étagère", "mac": "aabbccddeeff"}
    if ch == "/json/state":
        if m == "POST": x = J(b); s["on"] = x.get("on", s["on"]); s["bri"] = x.get("bri", s["bri"]); [s["seg"][z["id"]].update(z) for z in x.get("seg", [])]
        return 200, s
    if ch == "/json": return 200, {"state": s, "info": {"name": "Étagère"}}
    return 404, None
A["wled"] = {"on": True, "bri": 128, "seg": [{"id": 0, "on": True, "col": [[255, 160, 0], [0, 0, 0], [0, 0, 0]], "fx": 3}, {"id": 1, "on": True, "col": [[1, 1, 1]], "fx": 0}]}; Web("wled", "127.0.1.4", wled)
# --- le pont Hue : https, et un bouton à presser
A["hue"] = {"bouton": False, "1": {"on": True, "bri": 200, "hue": 8000, "sat": 140, "ct": 366, "xy": [.4, .4], "colormode": "ct", "reachable": True}, "2": {"on": False, "reachable": False}}
def hue(m, ch, q, b, h):
    s = A["hue"]
    if ch == "/api/config": return 200, {"name": "Pont Hue", "bridgeid": "001788FFFE23A1B2", "apiversion": "1.60.0"}
    if ch == "/api" and m == "POST": return 200, [{"success": {"username": "cleduPont"}}] if s["bouton"] else [{"error": {"type": 101, "address": "", "description": "link button not pressed"}}]
    if not ch.startswith("/api/cleduPont/"): return 200, [{"error": {"type": 1, "address": "/", "description": "unauthorized user"}}]
    ch = ch[15:]
    if ch == "lights": return 200, {"1": {"name": "Suspension", "type": "Extended color light", "state": s["1"]}, "2": {"name": "Guirlande", "type": "On/Off plug-in unit", "state": s["2"]}}
    if ch == "groups": return 200, {"1": {"name": "Salon", "type": "Room", "lights": ["1"]}, "2": {"name": "Tout", "type": "Zone", "lights": ["1", "2"]}}
    x = re.fullmatch(r"lights/(\d)/state", ch)
    if x and m == "PUT": d = J(b); s[x[1]].update(d); s[x[1]]["colormode"] = "hs" if "hue" in d else "ct" if "ct" in d else s[x[1]].get("colormode"); return 200, [{"success": {}}]
    return 404, None
Web("hue", "127.0.1.5", hue, tls=True)
# --- IKEA Dirigera : https, un code, puis un bouton
A["dirigera"] = {"bouton": False, "v": None, "isOn": True, "lightLevel": 70, "colorTemperature": 2700, "blindsCurrentLevel": 0}
def dirigera(m, ch, q, b, h):
    s = A["dirigera"]
    if ch == "/v1/oauth/authorize": s["v"] = q["code_challenge"]; return 200, {"code": "c0de"}
    if ch == "/v1/oauth/token": d = dict(urllib.parse.parse_qsl(b.decode())); bon = base64.urlsafe_b64encode(hashlib.sha256(d["code_verifier"].encode()).digest()).rstrip(b"=").decode() == s["v"] and d["code"] == "c0de" and len(d["code_verifier"]) == 128; return (200, {"access_token": "jeton"}) if s["bouton"] and bon else (403, {"error": "Button not pressed"})
    if h.get("Authorization") != "Bearer jeton": return 401, None
    if ch == "/v1/devices": return 200, [{"id": "l_1", "deviceType": "light", "isReachable": True, "room": {"name": "Chambre"}, "attributes": {"customName": "Chevet", "isOn": s["isOn"], "lightLevel": s["lightLevel"], "colorTemperature": s["colorTemperature"], "colorMode": "temperature"}}, {"id": "b_1", "deviceType": "blinds", "attributes": {"customName": "Store", "blindsCurrentLevel": s["blindsCurrentLevel"]}}, {"id": "g", "deviceType": "gateway", "attributes": {}}]
    if m == "PATCH": a = J(b)[0]["attributes"]; len(a) == 1 or set(a) == {"colorHue", "colorSaturation"} or ok("Dirigera : un réglage à la fois", False); s.update({"blindsCurrentLevel" if k == "blindsTargetLevel" else k: v for k, v in a.items()}); return 202, None
    return 404, None
Web("dirigera", "127.0.1.6", dirigera, tls=True)
# --- Elgato et Nanoleaf
def elgato(m, ch, q, b, h):
    if ch == "/elgato/accessory-info": return 200, {"productName": "Elgato Key Light", "serialNumber": "CN11A1A00001", "displayName": "Éclairage caméra"}
    if ch == "/elgato/lights": m == "PUT" and A["elgato"].update(J(b)["lights"][0]); return 200, {"numberOfLights": 1, "lights": [A["elgato"]]}
    return 404, None
A["elgato"] = {"on": 0, "brightness": 20, "temperature": 213}; Web("elgato", "127.0.1.7", elgato)
A["nanoleaf"] = {"bouton": False, "on": True, "brightness": 50, "hue": 120, "sat": 100, "ct": 4000, "mode": "hs"}
def nanoleaf(m, ch, q, b, h):
    s = A["nanoleaf"]
    if ch == "/api/v1/new": return (200, {"auth_token": "nano"}) if s["bouton"] else (403, None)
    if not ch.startswith("/api/v1/nano/"): return 401, None
    if ch.endswith("/state") and m == "PUT": d = J(b); s.update({k: v["value"] for k, v in d.items()}); s["mode"] = "ct" if "ct" in d else "hs" if "hue" in d else s["mode"]; return 204, None
    return 200, {"name": "Triangles", "serialNo": "S1", "state": {"on": {"value": s["on"]}, **{k: {"value": s[k], "min": 0, "max": 100} for k in ("brightness", "hue", "sat", "ct")}, "colorMode": s["mode"]}}
Web("nanoleaf", "127.0.1.8", nanoleaf)
# --- ceux qui parlent sans http
class U(threading.Thread):
    def __init__(s, marque, ip, f): super().__init__(daemon=True); s.f = f; s.s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.s.bind(ou(marque, ip)); F.PORTS[marque, ip] = s.s.getsockname()[1]; s.start()
    def run(s):
        while True:
            d, a = s.s.recvfrom(4096)
            for r in s.f(d) or []: s.s.sendto(r, a)
def wiz(d):
    s = A["wiz"]; d = J(d); s["n"] = s.get("n", 0) + 1
    if s["n"] % 5 == 1: return []          # un paquet perdu de temps en temps
    if d["method"] == "getSystemConfig": r = {"mac": "a8bb50000001", "moduleName": "ESP01_SHRGB1C_31", "fwVersion": "1.25.0"}
    elif d["method"] == "getPilot": r = {"mac": "a8bb50000001", "rssi": -60, "sceneId": 0, **s["p"]}
    else: p = d["params"]; ("temp" in p) and [s["p"].pop(k, None) for k in "rgb"]; ("r" in p) and s["p"].pop("temp", None); s["p"].update(p); r = {"success": True}
    return [json.dumps({"method": d["method"], "env": "pro", "result": r}).encode()]
A["wiz"] = {"p": {"state": True, "temp": 2700, "dimming": 100}}; U("wiz", "127.0.1.9", wiz)
def lifx(d):
    s = A["lifx"]; t, = struct.unpack_from("<H", d, 32); c = d[36:]; rep = lambda k, x: d[:2] and struct.pack("<HH", 36 + len(x), 0x1400) + d[4:8] + bytes.fromhex("d073d50000010000") + bytes(6) + d[22:24] + bytes(8) + struct.pack("<HH", k, 0) + x
    if t == 2: return [rep(3, struct.pack("<BI", 5, 7)), rep(3, struct.pack("<BI", 1, 56700))]
    if t == 32: return [rep(33, struct.pack("<III", 1, 27, 0))]
    if t == 101: return [rep(107, struct.pack("<HHHHhH32sQ", *s["c"], 0, s["p"], "Lampe à lave".encode(), 0))]
    if t == 102: s["c"] = list(struct.unpack_from("<HHHH", c, 1)); return [rep(45, b"")] if d[22] & 2 else []
    if t == 117: s["p"], = struct.unpack_from("<H", c); return [rep(45, b"")] if d[22] & 2 else []
A["lifx"] = {"c": [0, 0, 65535, 3500], "p": 65535}; U("lifx", "127.0.1.10", lifx)
class C:
    def __init__(s, marque, ip, f):
        class H(socketserver.BaseRequestHandler):
            def handle(h): f(h.request)
        s.S = socketserver.ThreadingTCPServer(ou(marque, ip), H); s.S.daemon_threads = True; F.PORTS[marque, ip] = s.S.server_address[1]; threading.Thread(target=s.S.serve_forever, daemon=True).start()
def yeelight(c):
    s = A["yeelight"]
    for l in c.makefile("rb"):
        d = J(l); p = d["params"]; m = d["method"]; c.sendall(b'{"method":"props","params":{"power":"on"}}\r\n')          # une annonce au milieu, comme les vraies
        if m == "get_prop": r = [str(s.get(k, "")) for k in p]
        elif m != "set_power" and s["power"] == "off": c.sendall(json.dumps({"id": d["id"], "error": {"code": -1, "message": "client quota exceeded"}}).encode() + b"\r\n"); continue
        else: s.update({"set_power": lambda: {"power": p[0]}, "set_bright": lambda: {"bright": p[0]}, "set_rgb": lambda: {"rgb": p[0], "color_mode": 1}, "set_ct_abx": lambda: {"ct": p[0], "color_mode": 2}}[m]()); r = ["ok"]
        c.sendall(json.dumps({"id": d["id"], "result": r}).encode() + b"\r\n")
A["yeelight"] = {"power": "off", "bright": 100, "ct": 4000, "rgb": 16711680, "color_mode": 2, "name": "Entrée", "hue": 0, "sat": 0}; C("yeelight", "127.0.1.11", yeelight)
def kasa(c):
    n = int.from_bytes(c.recv(4), "big"); d = b""
    while len(d) < n: d += c.recv(4096)
    k = 171; o = bytearray()
    for x in d: o.append(k ^ x); k = x
    q = json.loads(o); s = A["kasa"]; r = {}
    if "system" in q: r["system"] = {"get_sysinfo": {"alias": "Sapin", "mac": "50:C7:BF:00:00:01", "model": "HS110(EU)", "feature": "TIM:ENE", "relay_state": s["on"], "err_code": 0}} if "get_sysinfo" in q["system"] else (s.update(on=q["system"]["set_relay_state"]["state"]), {"set_relay_state": {"err_code": 0}})[1]
    if "emeter" in q: r["emeter"] = {"get_realtime": {"power_mw": 12500, "err_code": 0}}
    k = 171; o = bytearray()
    for x in json.dumps(r).encode(): k ^= x; o.append(k)
    m = len(o).to_bytes(4, "big") + bytes(o); c.sendall(m[:9]); time.sleep(.02); c.sendall(m[9:])
A["kasa"] = {"on": 1}; C("kasa", "127.0.1.12", kasa)
# --- Home Assistant
A["maison"] = {"climate.sejour": {"state": "heat", "attributes": {"friendly_name": "Thermostat", "current_temperature": 19.2, "temperature": 20, "min_temp": 7, "max_temp": 28}}, "light.cuisine": {"state": "off", "attributes": {"friendly_name": "Plan de travail", "supported_color_modes": ["brightness"], "color_mode": None}}, "cover.garage": {"state": "closed", "attributes": {"friendly_name": "Porte du garage", "device_class": "garage", "supported_features": 3}}, "sensor.x": {"state": "3", "attributes": {}}}
def maison(m, ch, q, b, h):
    s = A["maison"]
    if ch == "/manifest.json": return 200, {"name": "Home Assistant"}
    if h.get("Authorization") != "Bearer longjeton": return 401, None
    if ch == "/api/config": return 200, {"location_name": "Chez nous"}
    if ch == "/api/template": return 200, {"Cuisine": ["light.cuisine"], "Séjour": ["climate.sejour"]}
    if ch == "/api/states": return 200, [{"entity_id": k, **v} for k, v in s.items()]
    x = re.fullmatch(r"/api/services/(\w+)/(\w+)", ch); d = J(b); e = s[d["entity_id"]]
    if x[2] == "set_temperature": e["attributes"]["temperature"] = d["temperature"]
    else: e["state"] = {"turn_on": "on", "turn_off": "off", "open_cover": "open", "close_cover": "closed"}[x[2]]; "brightness_pct" in d and e["attributes"].update(brightness=round(d["brightness_pct"] * 2.55), color_mode="brightness")
    return 200, []
Web("maison", "127.0.1.13", maison)
if BASE: [A[m].update(bouton=True) for m in ("hue", "dirigera", "nanoleaf") if "--presse" in sys.argv]; print("prêts", flush=True); [(time.sleep(1), os.path.exists("/tmp/presse") and [A[m].update(bouton=True) for m in ("hue", "dirigera", "nanoleaf")]) for _ in range(86400)]
IPS = [f"127.0.1.{i}" for i in range(1, 16)]
# --- trouver
t = time.time(); R = F.cherche(IPS); print("      trouvés en %.1f s" % (time.time() - t)); ok("les treize appareils sont reconnus, et eux seuls", sorted(r["marque"] for r in R) == sorted(["shelly", "shelly", "tasmota", "wled", "hue", "dirigera", "elgato", "nanoleaf", "wiz", "lifx", "yeelight", "kasa", "maison"]))
d = F.lire(); [F.ajoute(d, r) for r in R]; L = {c["marque"] + ("2" if c.get("gen") == 2 else ""): c for c in d["liens"]}; ok("un lien à faire : ponts et jetons", sorted(m for m, c in L.items() if not F.pret(c)) == ["dirigera", "hue", "maison", "nanoleaf"])
def rate(f, *a):
    try: f(*a)
    except F.Rate as e: return str(e)
for m in ("hue", "dirigera", "nanoleaf"): ok(f"{m} : le bouton d'abord", rate(F.MARQUES[m].lie, L[m]) == "bouton"); A[m]["bouton"] = True; ok(f"{m} : relié", F.MARQUES[m].lie(L[m]) and F.pret(L[m]))
L["maison"]["secret"] = "faux"; ok("un mauvais jeton est refusé", rate(F.Maison.lie, L["maison"]) == "cle"); L["maison"]["secret"] = "longjeton"; ok("Home Assistant : relié", F.Maison.lie(L["maison"]) and L["maison"]["nom"] == "Chez nous")
E = F.etat(d); ok("Shelly protégé : il demande son mot de passe", L["shelly2"]["_souci"] == "cle" and L["shelly2"]["verrou"]); L["shelly2"]["secret"] = "secret"; A["tasmota"]["mot"] = "thé"; F.etat(d); ok("Tasmota protégé aussi, et reconnu quand même", L["tasmota"]["_souci"] == "cle" and F.cherche(["127.0.1.3"])[0]["verrou"]); L["tasmota"]["secret"] = "thé"; E = F.etat(d); ok("toute la maison répond", not [c for c in d["liens"] if c["_souci"]] and len(E) == 20); N = {a["nom"]: a for a in E}
ok("noms, pièces et mesures", (N["Suspension"]["piece"], N["Chevet"]["piece"], N["Plan de travail"]["piece"], N["Cafetière"]["watts"], N["Sapin"]["watts"], N["Radiateur"]["temp"]) == ("Salon", "Chambre", "Cuisine", 41.5, 12.5, 18.4)); ok("une lampe injoignable derrière son pont se voit", not N["Guirlande"]["joint"])
# --- régler, relire
def proche(a, b): return a and max(abs(x - y) for x, y in zip(F.rvb(a), F.rvb(b))) <= 9
for n, a in N.items():
    if n == "Guirlande": continue
    K = [{"allume": True}] * (a["genre"] in ("lampe", "prise")) + [{"lum": 40}] * ("lum" in a["peut"]) + [{"couleur": c} for c in ("#2a5cff", "#ff8a1f")] * ("couleur" in a["peut"]) + [{"blanc": 3000}] * ("blanc" in a["peut"]) + [{"allume": False}] * (a["genre"] in ("lampe", "prise")) + [{"cible": 21.5}] * ("cible" in a["peut"]) + [{"pos": 100}, {"pos": 0}] * ("pos" in a["peut"]); ko = []
    for k in K:
        F.fait(d, a, **k); b = next(x for x in F.etat(d) if x["id"] == a["id"])
        for x, v in k.items():
            r = b.get(x); r is not None and (proche(r, F.de_tsv(*F.tsv(v)[:2])) if x == "couleur" else abs(r - v) < 40 if x == "blanc" else r == v) or ko.append((k, r))
    ok(f"{F.MARQUES[a['marque']].titre} : {n}, {len(K)} réglages", not ko or print(ko))
F.fait(d, N["Lampadaire"] if "Lampadaire" in N else N["Entrée"], lum=30); ok("régler une lampe éteinte l'allume", A["yeelight"]["power"] == "on" and A["yeelight"]["bright"] == 30)
ok("valeurs folles ramenées à la raison", F.sain({"lum": 900, "cible": 80, "pos": -3, "couleur": "rouge; rm", "blanc": 1, "autre": 1}) == {"lum": 100, "cible": 30, "pos": 0, "blanc": 1500})
# --- la prudence
ok("jamais hors de la maison", rate(F.fait, {"liens": [{"id": "x", "marque": "shelly", "ip": "8.8.8.8", "gen": 1}]}, {"lien": "x", "n": "relay:0", "genre": "prise", "peut": []} | {}, ) is None and rate(lambda: F.fait({"liens": [{"id": "x", "marque": "shelly", "ip": "8.8.8.8", "gen": 1}]}, {"lien": "x", "n": "relay:0", "genre": "prise", "peut": []}, allume=True)) == "absent")
F.garder(d); ok("les jetons sont à l'abri", os.stat(F.FIC).st_mode & 0o77 == 0 and "_souci" not in open(F.FIC).read()); c = L["hue"]["cert"]; L["hue"]["cert"] = "0" * 64; ok("un faux pont est refusé", F._lit(L["hue"]) == (None, "change")); L["hue"]["cert"] = c
open(F.FIC, "w").write('{"liens": [3, {"marque": "inconnue"}], "regle": 4, "vus": []}'); ok("un fichier abîmé ne casse rien", F.lire() == {"liens": [], "regle": {}, "vus": {}, "ambiances": []}); F.garder(d)
A["kasa"]["on"] = 1; E = F.etat(F.lire()); G = next(a for a in E if a["nom"] == "Sapin"); F.fait(d, N["Plan de travail"], allume=True); F.eteint_tout(d, E); ok("tout éteindre laisse les prises tranquilles", A["kasa"]["on"] == 1 and A["maison"]["light.cuisine"]["state"] == "off" and not A["wled"]["on"]); d["regle"][G["id"]] = {"tout": True, "nom": "Le sapin", "piece": "Salon"}; E = F.etat(d); F.eteint_tout(d, E); ok("sauf si on l'a voulu", A["kasa"]["on"] == 0 and any(a["nom"] == "Le sapin" and a["piece"] == "Salon" for a in E))
# --- les ambiances
S = [a for a in E if a["nom"] in ("Suspension", "Étagère")]; F.ensemble(d, S, lambda a: {"couleur": "#8a3dff", "lum": 20}); d["ambiances"] = [{"nom": "Soirée film", "etat": F.photo([a for a in F.etat(d) if a["nom"] in ("Suspension", "Étagère")])}]; F.ensemble(d, S, lambda a: {"allume": False}); ok("une ambiance revient telle quelle", not F.ambiance(d, d["ambiances"][0], F.etat(d)) and all(a["allume"] and a["lum"] == 20 and proche(a["couleur"], F.de_tsv(*F.tsv("#8a3dff")[:2])) for a in F.etat(d) if a["nom"] in ("Suspension", "Étagère"))); F.garder(d)
# --- un appareil qui change d'adresse, un autre qui disparaît
ok("nouvelle adresse, même appareil", F.ajoute(d, {**R[0], "ip": "127.0.1.99"})["ip"] == "127.0.1.99" and len(d["liens"]) == 13); E = F.etat(d); x = [a for a in E if a["lien"] == R[0]["id"]]; ok("absent, mais on garde son nom", x and not x[0]["joint"] and x[0]["souci"] == "absent" and len(E) == 20)
# --- les phrases
D = [("Lampadaire", "Salon", "lampe", ["lum", "couleur", "blanc"]), ("Plafonnier", "Salon", "lampe", ["lum"]), ("Lampe de chevet", "Chambre", "lampe", ["lum", "blanc"]), ("Télé", "Salon", "prise", []), ("Radiateur", "Salon", "chauffage", ["cible"]), ("Radiateur", "Chambre", "chauffage", ["cible"]), ("Volet", "Chambre", "volet", ["pos"]), ("Bureau", "Bureau", "lampe", ["lum"]), ("Machine à café", "Cuisine", "prise", []), ("Garage", "Dehors", "volet", ["pos"])]
P = [dict(id=str(i), nom=a, piece=b, genre=c, peut=e, cache=False, tout=c == "lampe", allume=True, lum=50, cible=19, joint=True, porte=a == "Garage") for i, (a, b, c, e) in enumerate(D)]; Z = [{"nom": "Soirée film", "etat": {"0": {"allume": True}}}]
for c, t, n, v in (("fr", "allume la lumière du salon", None, ("01", {"allume": True})), ("fr", "éteins tout", None, ("0127", {"allume": False})), ("fr", "mets le lampadaire en bleu", None, ("0", {"couleur": "#2a5cff"})), ("fr", "mets la lampe de chevet à 30 %", 30, ("2", {"lum": 30})), ("fr", "mets 20 degrés dans la chambre", 20, ("5", {"cible": 20})), ("fr", "ferme les volets", None, ("6", {"pos": 0})), ("fr", "ouvre le garage", None, ("9", {"pos": 100})), ("fr", "éteins la télé", None, ("3", {"allume": False})), ("fr", "mets la chambre en blanc chaud", None, ("2", {"blanc": 2700})),
    ("fr", "mets le lampadaire en violet à 30 %", 30, ("0", {"lum": 30, "couleur": "#8a3dff"})), ("fr", "allume le lampadère", None, ("0", {"allume": True})), ("en", "turn off everything", None, ("0127", {"allume": False})), ("en", "set the bureau light to half", None, ("7", {"lum": 50})), ("es", "apaga la luz del salón", None, ("01", {"allume": False})), ("ar", "اطفئ الأنوار", None, ("0127", {"allume": False})), ("fr", "éteins l'ordinateur", None, None), ("fr", "mets la musique", None, None), ("fr", "ouvre internet", None, None), ("fr", "monte le volume", None, None), ("fr", "ouvre mes documents", None, None), ("fr", "baisse la luminosité", None, None), ("fr", "mets le thème sombre", None, None), ("fr", "cherche une lampe pas chère", None, None), ("en", "open the settings", None, None)):
    r = F.comprend(t, c, P, Z, n); ok(f"« {t} »", (r and ("".join(sorted(a["id"] for a in r[0])), r[1])) == v or print(r))
ok("une ambiance à la voix", F.comprend("lance la soirée film", "fr", P, Z)[2] == "ambiance"); ok("« ici » : la pièce de ce PC", [a["id"] for a in F.comprend("allume la lumière", "fr", P, Z, None, "Bureau")[0]] == ["7"]); r = F.comprend("monte le chauffage du salon", "fr", P, Z); ok("« monte le chauffage »", r[1](P[4]) == {"cible": 20} and len(r[0]) == 1)
r = F.obeit("mets la suspension en rouge", "fr"); ok("une phrase, et la lampe obéit", r[1] == ["Suspension"] and not r[2] and A["hue"]["1"]["colormode"] == "hs")
r = F.voix("éteins la suspension", "fr"); ok("la réponse parlée", r == ("foyer", ["djet-foyer", "--dit", "éteins la suspension"], "J'éteins Suspension.") or print(r)); ok("ligne de commande et rouages", F.joue("tout", "eteint") in (0, 1) and not A["wled"]["on"] and F.joue("Étagère", "allume") == 0 and A["wled"]["on"] and F.joue("inconnu", "allume") == 2 and F.joue("Soirée film", "ambiance") == 0); os.unlink(F.FIC); ok("rien de relié : on ouvre la fenêtre", F.voix("allume la lumière", "fr")[1] == ["djet-foyer"] and F.voix("allume la radio", "fr") is None)
print(nb, "essais, tous bons", flush=True); os._exit(0)
