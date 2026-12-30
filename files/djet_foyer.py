"""Le foyer, le moteur : lampes, prises, chauffage et volets de la maison, commandés directement sur le réseau, sans compte ni nuage.
Chaque marque a sa classe : essaie(ip) reconnaît un appareil, lit(c) rend ce qu'il pilote et dans quel état, fait(c, n, …) agit."""
import base64, colorsys, concurrent.futures as F, difflib, hashlib, http.client, ipaddress, json, os, re, secrets, socket, ssl, struct, subprocess, time, unicodedata, urllib.parse
DOS = os.path.expanduser("~/.local/share/djetos/foyer"); FIC = DOS + "/foyer.json"; PORTS = {}        # PORTS : seulement pour les essais, où plusieurs faux appareils partagent un PC
class Rate(Exception):
    """souci connu : absent, cle (mot de passe ou jeton refusé), bouton (il faut appuyer sur le pont), refus, change (ce n'est plus le même appareil)"""
def propre(t, n=60): return "".join(x for x in str(t or "") if x.isprintable()).strip()[:n]
def borne(x, a, b): return max(a, min(b, x))
def mired(k): return round(1e6 / max(1, k))
def rvb(h): h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
def hexa(r, g, b): return "#%02x%02x%02x" % tuple(int(borne(round(x), 0, 255)) for x in (r, g, b))
def tsv(h): return colorsys.rgb_to_hsv(*(x / 255 for x in rvb(h)))
def de_tsv(t, s): return hexa(*(x * 255 for x in colorsys.hsv_to_rgb(t % 1, borne(s, 0, 1), 1)))
def nb(x, d=None): return x if isinstance(x, (int, float)) and not isinstance(x, bool) else d
# --- parler aux appareils
def chez_nous(ip):
    try: a = ipaddress.ip_address(ip); return a.is_private or a.is_link_local
    except ValueError: return False
def _port(m, ip, p): return PORTS.get((m, ip), p)
def _digest(methode, chemin, entete, mot):
    """la preuve du mot de passe demandée par les Shelly récents, sans l'envoyer en clair"""
    d = dict(re.findall(r'(\w+)="?([^",]+)"?', entete)); H = lambda t: hashlib.sha256(t.encode()).hexdigest(); cn = secrets.token_hex(8); a = H(f"admin:{d.get('realm')}:{mot}"); b = H(f"{methode}:{chemin}")
    return f'Digest username="admin", realm="{d.get("realm")}", nonce="{d.get("nonce")}", uri="{chemin}", algorithm=SHA-256, qop=auth, nc=00000001, cnonce="{cn}", response="{H(":".join((a, d.get("nonce", ""), "00000001", cn, "auth", b)))}"'
def http_(ip, port, chemin, methode="GET", corps=None, entetes=None, tls=None, delai=4, mot=None, brut=False, sur=False):
    """tls : l'empreinte attendue, ou "" la première fois ; rend (réponse, empreinte). sur : certificat vérifié comme sur le web"""
    H = {"User-Agent": "DjetOS", "Connection": "close"} | (entetes or {}); e = ""
    if corps is not None and not isinstance(corps, (str, bytes)): corps = json.dumps(corps); H.setdefault("Content-Type", "application/json")
    for tour in range(2):
        try:
            if tls is None and not sur: c = http.client.HTTPConnection(ip, port, timeout=delai)
            else:
                x = ssl.create_default_context()
                if not sur: x.check_hostname = False; x.verify_mode = ssl.CERT_NONE         # les ponts signent eux-mêmes leur certificat : on retient son empreinte, et on refuse qu'elle change
                c = http.client.HTTPSConnection(ip, port, timeout=delai, context=x)
            c.connect()
            if tls is not None:
                e = hashlib.sha256(c.sock.getpeercert(True)).hexdigest()
                if tls and tls != e: raise Rate("change")
            c.request(methode, chemin, corps, H); r = c.getresponse(); d = r.read(8 << 20)
        except (OSError, http.client.HTTPException): raise Rate("absent")
        finally:
            try: c.close()
            except (UnboundLocalError, OSError): pass
        if r.status == 401 and mot and not tour: w = r.headers.get("WWW-Authenticate", ""); H["Authorization"] = _digest(methode, chemin, w, mot) if w.lower().startswith("digest") else "Basic " + base64.b64encode(f"admin:{mot}".encode()).decode(); continue
        break
    if r.status in (401, 403) and not brut: raise Rate("cle")
    if r.status >= 400 and not brut: raise Rate("refus")
    if not d: return None, e
    try: return json.loads(d), e
    except ValueError: raise Rate("refus")
def udp(ip, port, m, delai=1.2, fois=2, accepte=lambda d: True):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect((ip, port))
        for _ in range(fois):
            s.settimeout(delai); fin = time.time() + delai
            try:
                s.send(m)
                while time.time() < fin:
                    d = s.recv(8192)
                    if accepte(d): return d
            except OSError: continue
    except OSError: pass
    finally: s.close()
    raise Rate("absent")
def tcp(ip, port, m, fini, delai=3):
    try:
        with socket.create_connection((ip, port), delai) as s:
            s.settimeout(delai); s.sendall(m); d = b""
            while not fini(d):
                x = s.recv(65536)
                if not x: break
                d += x
                if len(d) > 1 << 20: break
            return d
    except OSError: raise Rate("absent")
# --- les marques
class Marque:
    """port : ce qui trahit l'appareil sur le réseau ; lien : bouton (à presser sur l'appareil), jeton (à copier), ou rien"""
    port = 80; second = None; lien = ""; udp = False; titre = ""
class Shelly(Marque):
    titre = "Shelly"
    def essaie(ip):
        d, _ = http_(ip, _port("shelly", ip, 80), "/shelly", delai=2)
        if not isinstance(d, dict) or not d.get("mac"): return None
        g = 2 if nb(d.get("gen"), 1) >= 2 else 1; return {"id": "shelly-" + propre(d["mac"], 20).lower(), "nom": propre(d.get("name") or d.get("id") or d.get("type") or "Shelly"), "gen": g, "verrou": bool(d.get("auth_en") or d.get("auth"))}
    def _v(c, ch): return http_(c["ip"], _port("shelly", c["ip"], 80), ch, mot=c.get("secret"), delai=25 if "BluTRV" in ch else 4)[0]          # une vanne à pile met du temps à se réveiller
    def lit(c):
        L = []; n0 = c.get("nom", "Shelly")
        if c.get("gen") == 1:
            s = Shelly._v(c, "/status"); r = Shelly._v(c, "/settings"); M = s.get("meters") or s.get("emeters") or []; W = lambda i: nb((M[i] if i < len(M) else {}).get("power"))
            N = lambda k, i, t: propre(((r.get(k) or [{}] * 9)[i:i + 1] or [{}])[0].get("name") or (r.get("name") if t == 1 else "") or (n0 if t == 1 else f"{r.get('name') or n0} {i + 1}"))
            if s.get("rollers") and r.get("mode", "roller") == "roller": return [{"n": f"roller:{i}", "nom": N("rollers", i, len(s["rollers"])), "genre": "volet", "peut": ["pos"], "pos": nb(x.get("current_pos"), 50)} for i, x in enumerate(s["rollers"])]
            for i, x in enumerate(s.get("thermostats") or []): L.append({"n": f"trv:{i}", "nom": N("thermostats", i, 1), "genre": "chauffage", "peut": ["cible"], "allume": True, "temp": nb((x.get("tmp") or {}).get("value")), "cible": nb((x.get("target_t") or {}).get("value"))})
            for i, x in enumerate(s.get("lights") or []):
                k = "color" if x.get("mode") == "color" else "white"; coul = "red" in x; e = {"n": f"light:{i}", "nom": N("lights", i, len(s["lights"])), "genre": "lampe", "peut": ["lum"] + (["couleur"] if coul else []) + (["blanc"] if "temp" in x else []), "allume": bool(x.get("ison")), "lum": nb(x.get("gain") if k == "color" else x.get("brightness"), 100), "watts": W(i)}
                if coul and k == "color": e["couleur"] = hexa(*(nb(x.get(q), 0) for q in ("red", "green", "blue")))
                elif nb(x.get("temp")): e["blanc"] = x["temp"]
                L.append(e)
            if not L: L = [{"n": f"relay:{i}", "nom": N("relays", i, len(s["relays"])), "genre": "prise", "peut": [], "allume": bool(x.get("ison")), "watts": W(i)} for i, x in enumerate(s.get("relays") or [])]
            return L
        s = Shelly._v(c, "/rpc/Shelly.GetStatus"); r = Shelly._v(c, "/rpc/Shelly.GetConfig"); K = [k for k in s if re.fullmatch(r"(switch|light|rgbw?|cct|cover|thermostat|blutrv):\d+", k) and isinstance(s[k], dict)]; app = propre(((r.get("sys") or {}).get("device") or {}).get("name") or n0)
        for k in sorted(K):
            x = s[k]; t = k.split(":")[0]; e = {"n": k, "nom": propre((r.get(k) or {}).get("name") or (app if len(K) == 1 else f"{app} {int(k.split(':')[1]) + 1}"))}
            if t == "cover": L.append(e | {"genre": "volet", "peut": ["pos"], "pos": nb(x.get("current_pos"), 100 if x.get("state") == "open" else 0)}); continue
            if t in ("thermostat", "blutrv"): L.append(e | {"genre": "chauffage", "peut": ["cible"], "allume": bool(x.get("enable", True)), "temp": nb(x.get("current_C")), "cible": nb(x.get("target_C"))}); continue
            e |= {"allume": bool(x.get("output")), "watts": nb(x.get("apower")), "genre": "prise" if t == "switch" else "lampe", "peut": [] if t == "switch" else ["lum"] + (["couleur"] if t.startswith("rgb") else []) + (["blanc"] if t == "cct" else [])}
            if t != "switch": e["lum"] = nb(x.get("brightness"), 100)
            if isinstance(x.get("rgb"), list) and len(x["rgb"]) == 3: e["couleur"] = hexa(*x["rgb"])
            if nb(x.get("ct")): e["blanc"] = x["ct"]
            L.append(e)
        return L
    def fait(c, n, **k):
        t, i = n.split(":"); q = lambda u, **a: Shelly._v(c, u + "?" + urllib.parse.urlencode(a))
        if c.get("gen") == 1:
            if t == "roller": return q(f"/roller/{i}", go="to_pos", roller_pos=k["pos"]) if 0 < k["pos"] < 100 else q(f"/roller/{i}", go="open" if k["pos"] else "close")
            if t == "trv": return q(f"/settings/thermostats/{i}", target_t_enabled=1, target_t=k["cible"])
            a = {} if "allume" not in k else {"turn": "on" if k["allume"] else "off"}
            if t == "light":
                if "couleur" in k: r, g, b = rvb(k["couleur"]); a |= {"mode": "color", "red": r, "green": g, "blue": b}
                if "blanc" in k: a |= {"mode": "white", "temp": k["blanc"]}
                if "lum" in k: a |= {"brightness": k["lum"], "gain": k["lum"]}
            return q(f"/{t}/{i}", **a)
        if t == "cover": return q("/rpc/Cover.GoToPosition", id=i, pos=k["pos"]) if 0 < k["pos"] < 100 else q("/rpc/Cover." + ("Open" if k["pos"] else "Close"), id=i)
        if t == "blutrv": return q("/rpc/BluTRV.Call", id=i, method="Trv.SetTarget", params=json.dumps({"id": 0, "target_C": k["cible"]})) if "cible" in k else None
        if t == "thermostat": return q("/rpc/Thermostat.SetConfig", id=i, config=json.dumps({"target_C": k["cible"]} if "cible" in k else {"enable": k["allume"]}))
        a = {"id": i} | ({"on": "true" if k["allume"] else "false"} if "allume" in k else {})
        if "lum" in k: a["brightness"] = k["lum"]
        if "couleur" in k: a["rgb"] = json.dumps(list(rvb(k["couleur"])))
        if "blanc" in k: a["ct"] = k["blanc"]
        return q("/rpc/" + {"switch": "Switch", "light": "Light", "rgb": "RGB", "rgbw": "RGBW", "cct": "CCT"}[t] + ".Set", **a)
class Tasmota(Marque):
    titre = "Tasmota"
    def _cmd(ip, m, mot=None, delai=4):
        d, _ = http_(ip, _port("tasmota", ip, 80), "/cm?" + urllib.parse.urlencode(({"user": "admin", "password": mot} if mot else {}) | {"cmnd": m}, quote_via=urllib.parse.quote), delai=delai, brut=True)
        if not isinstance(d, dict): raise Rate("refus")
        if "Need user" in str(d.get("WARNING", "")): raise Rate("cle")
        return d
    def essaie(ip):
        try: d = Tasmota._cmd(ip, "Status 0", delai=2.5)
        except Rate as e:
            if str(e) == "cle": return {"id": "tasmota-" + ip, "nom": "Tasmota", "verrou": True}
            raise
        m = isinstance(d, dict) and (d.get("StatusNET") or {}).get("Mac"); return {"id": "tasmota-" + propre(m, 20).replace(":", "").lower(), "nom": propre((d.get("Status") or {}).get("DeviceName") or "Tasmota")} if m else None
    def lit(c):
        d = Tasmota._cmd(c["ip"], "Status 0", c.get("secret")); s = d.get("StatusSTS") or {}; F_ = (d.get("Status") or {}).get("FriendlyName") or []; K = sorted(k for k in s if re.fullmatch(r"POWER\d*", k)); w = ((d.get("StatusSNS") or {}).get("ENERGY") or {}).get("Power"); L = []; lampe = "Dimmer" in s
        for i, k in enumerate(K):
            e = {"n": k, "nom": propre((F_[i:i + 1] or [""])[0] or c.get("nom")), "allume": s[k] == "ON", "genre": "prise", "peut": [], "watts": nb(w[i] if isinstance(w, list) and i < len(w) else w)}
            if lampe and i == len(K) - 1:
                e |= {"genre": "lampe", "peut": ["lum"] + (["couleur"] if "HSBColor" in s else []) + (["blanc"] if "CT" in s else []), "lum": nb(s["Dimmer"], 100)}; h = [float(x) for x in str(s.get("HSBColor", "")).split(",") if re.fullmatch(r"[\d.]+", x)]
                if len(h) == 3 and h[1] > 0: e["couleur"] = de_tsv(h[0] / 360, h[1] / 100)
                elif nb(s.get("CT")): e["blanc"] = round(1e6 / s["CT"])
            L.append(e)
        return L
    def fait(c, n, **k):
        M = []
        if "couleur" in k: t, s, _ = tsv(k["couleur"]); M += [f"HSBColor1 {round(t * 360)}", f"HSBColor2 {round(s * 100)}"]
        if "blanc" in k: M.append(f"CT {borne(mired(k['blanc']), 153, 500)}")
        if "lum" in k: M.append(f"Dimmer {k['lum']}")
        if "allume" in k: M.append(f"{n.replace('POWER', 'Power')} {'ON' if k['allume'] else 'OFF'}")
        for m in M: Tasmota._cmd(c["ip"], m, c.get("secret"))
class Wled(Marque):
    titre = "WLED"
    def essaie(ip): d, _ = http_(ip, _port("wled", ip, 80), "/json/info", delai=2); return {"id": "wled-" + propre(d.get("mac"), 20).lower(), "nom": propre(d.get("name") or "WLED")} if isinstance(d, dict) and d.get("mac") and "leds" in d else None
    def lit(c):
        d, _ = http_(c["ip"], _port("wled", c["ip"], 80), "/json"); s = d["state"]; g = next((x for x in s.get("seg") or [] if x.get("on", True)), {}); r = ((g.get("col") or [[255, 255, 255]])[0] + [0, 0, 0])[:3]; return [{"n": "0", "nom": propre((d.get("info") or {}).get("name") or c.get("nom")), "genre": "lampe", "peut": ["lum", "couleur"], "allume": bool(s.get("on")), "lum": max(1, round(nb(s.get("bri"), 255) / 2.55)), "couleur": hexa(*r)}]
    def fait(c, n, **k):
        m = {}
        if "allume" in k: m["on"] = k["allume"]
        if "lum" in k: m["bri"] = max(1, round(k["lum"] * 2.55))
        if "couleur" in k: d, _ = http_(c["ip"], _port("wled", c["ip"], 80), "/json/state"); m["seg"] = [{"id": x.get("id", i), "col": [list(rvb(k["couleur"]))], "fx": 0} for i, x in enumerate(d.get("seg") or [{}])]
        http_(c["ip"], _port("wled", c["ip"], 80), "/json/state", "POST", m)
class Hue(Marque):
    titre = "Philips Hue"; port = 443; second = 80; lien = "bouton"          # le tout premier pont, rond, ne connaît que le port 80
    def _v(c, ch, m="GET", corps=None):
        d, e = http_(c["ip"], _port("hue-rond", c["ip"], 80) if c.get("rond") else _port("hue", c["ip"], 443), "/api" + ch, m, corps, tls=None if c.get("rond") else c.get("cert", "")); e and c.setdefault("cert", e); x = d[0].get("error") if isinstance(d, list) and d and isinstance(d[0], dict) else None
        if x: raise Rate({1: "cle", 101: "bouton"}.get(x.get("type"), "refus"))
        return d
    def essaie(ip):
        rond = {}
        try: d, _ = http_(ip, _port("hue", ip, 443), "/api/config", tls="", delai=2.5)
        except Rate: d, _ = http_(ip, _port("hue-rond", ip, 80), "/api/config", delai=2.5); rond = {"rond": True}
        return {"id": "hue-" + propre(d["bridgeid"], 20).lower(), "nom": propre(d.get("name") or "Hue")} | rond if isinstance(d, dict) and d.get("bridgeid") else None
    def lie(c): d = Hue._v(c, "", "POST", {"devicetype": "djetos#" + (re.sub(r"[^\w-]", "", socket.gethostname())[:18] or "pc")}); c["secret"] = d[0]["success"]["username"]; return True
    def lit(c):
        d = Hue._v(c, f"/{c['secret']}/lights"); P = {}; L = []
        for g in Hue._v(c, f"/{c['secret']}/groups").values(): g.get("type") == "Room" and P.update({str(i): propre(g.get("name"), 40) for i in g.get("lights", [])})
        for i, x in d.items():
            s = x.get("state") or {}; e = {"n": str(i), "nom": propre(x.get("name")), "piece": P.get(str(i), ""), "allume": bool(s.get("on")), "joint": s.get("reachable", True) is not False, "genre": "lampe" if "bri" in s or "light" in str(x.get("type")).lower() else "prise", "peut": (["lum"] if "bri" in s else []) + (["couleur"] if "hue" in s or "xy" in s else []) + (["blanc"] if "ct" in s else [])}
            if "bri" in s: e["lum"] = max(1, round(nb(s["bri"], 254) / 2.54))
            if s.get("colormode") in ("hs", "xy") and nb(s.get("hue")) is not None: e["couleur"] = de_tsv(s["hue"] / 65535, nb(s.get("sat"), 0) / 254)
            elif nb(s.get("ct")): e["blanc"] = round(1e6 / s["ct"])
            L.append(e)
        return L
    def fait(c, n, **k):
        m = {}
        if "allume" in k: m["on"] = k["allume"]
        if "lum" in k: m["bri"] = max(1, round(k["lum"] * 2.54))
        if "couleur" in k: t, s, _ = tsv(k["couleur"]); m |= {"hue": round(t * 65535), "sat": round(s * 254)}
        if "blanc" in k: m["ct"] = borne(mired(k["blanc"]), 153, 500)
        Hue._v(c, f"/{c['secret']}/lights/{int(n)}/state", "PUT", m)
class Dirigera(Marque):
    titre = "IKEA Dirigera"; port = 8443; lien = "bouton"
    def essaie(ip):
        try: d, _ = http_(ip, _port("dirigera", ip, 8443), "/v1/oauth/authorize?audience=homesmart.local&response_type=code&code_challenge=" + "x" * 43 + "&code_challenge_method=S256", tls="", delai=2.5)
        except Rate as e:
            if str(e) == "absent": raise
            return None
        return {"id": "dirigera-" + ip, "nom": "Dirigera"} if isinstance(d, dict) and d.get("code") else None
    def lie(c):
        """demande un code, puis attend que l'on appuie sur le bouton du pont"""
        p = _port("dirigera", c["ip"], 8443)
        if not c.get("_code"): v = "".join(secrets.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~") for _ in range(128)); d, e = http_(c["ip"], p, "/v1/oauth/authorize?" + urllib.parse.urlencode({"audience": "homesmart.local", "response_type": "code", "code_challenge": base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest()).rstrip(b"=").decode(), "code_challenge_method": "S256"}), tls=c.get("cert", "")); c["cert"] = e; c["_code"] = [d["code"], v]
        try: d, _ = http_(c["ip"], p, "/v1/oauth/token", "POST", urllib.parse.urlencode({"code": c["_code"][0], "name": "DjetOS", "grant_type": "authorization_code", "code_verifier": c["_code"][1]}), {"Content-Type": "application/x-www-form-urlencoded"}, tls=c["cert"])
        except Rate as e: raise Rate("bouton" if str(e) in ("cle", "refus") else str(e))
        c["secret"] = d["access_token"]; c.pop("_code"); return True
    def _v(c, ch, m="GET", corps=None): return http_(c["ip"], _port("dirigera", c["ip"], 8443), "/v1" + ch, m, corps, {"Authorization": "Bearer " + c["secret"]}, tls=c.get("cert", ""))[0]
    def lit(c):
        L = []
        for x in Dirigera._v(c, "/devices"):
            a = x.get("attributes") or {}; t = x.get("deviceType"); g = {"light": "lampe", "outlet": "prise", "blinds": "volet"}.get(t)
            if not g: continue
            e = {"n": str(x["id"]), "nom": propre(a.get("customName") or a.get("model")), "piece": propre((x.get("room") or {}).get("name"), 40), "joint": x.get("isReachable", True) is not False, "genre": g, "peut": []}
            if g == "volet": L.append(e | {"peut": ["pos"], "pos": 100 - nb(a.get("blindsCurrentLevel"), 0)}); continue
            e |= {"allume": bool(a.get("isOn")), "watts": nb(a.get("currentActivePower")), "peut": (["lum"] if nb(a.get("lightLevel")) is not None else []) + (["couleur"] if nb(a.get("colorHue")) is not None else []) + (["blanc"] if nb(a.get("colorTemperature")) is not None else [])}
            if "lum" in e["peut"]: e["lum"] = max(1, a["lightLevel"])
            if a.get("colorMode") == "color" and "couleur" in e["peut"]: e["couleur"] = de_tsv(a["colorHue"] / 360, nb(a.get("colorSaturation"), 1))
            elif "blanc" in e["peut"]: e["blanc"] = a["colorTemperature"]
            L.append(e)
        return L
    def fait(c, n, **k):
        A = []          # une demande par réglage : le pont refuse les mélanges
        if "couleur" in k: t, s, _ = tsv(k["couleur"]); A.append({"colorHue": round(t * 360), "colorSaturation": round(s, 2)})
        if "blanc" in k: A.append({"colorTemperature": k["blanc"]})
        if "lum" in k: A.append({"lightLevel": k["lum"]})
        if "allume" in k: A.append({"isOn": k["allume"]})
        if "pos" in k: A.append({"blindsTargetLevel": 100 - k["pos"]})
        for a in A: Dirigera._v(c, "/devices/" + urllib.parse.quote(n), "PATCH", [{"attributes": a}])
class Elgato(Marque):
    titre = "Elgato"; port = 9123
    def essaie(ip): d, _ = http_(ip, _port("elgato", ip, 9123), "/elgato/accessory-info", delai=2); return {"id": "elgato-" + propre(d.get("serialNumber"), 20).lower(), "nom": propre(d.get("displayName") or d.get("productName") or "Elgato")} if isinstance(d, dict) and d.get("serialNumber") else None
    def lit(c):
        d, _ = http_(c["ip"], _port("elgato", c["ip"], 9123), "/elgato/lights"); L = []
        for i, x in enumerate(d.get("lights") or []):
            e = {"n": str(i), "nom": c.get("nom", "Elgato"), "genre": "lampe", "peut": ["lum", "couleur" if "hue" in x else "blanc"], "allume": bool(x.get("on")), "lum": max(1, nb(x.get("brightness"), 100))}
            if "hue" in x: e["peut"] = ["lum", "couleur", "blanc"]; e["couleur"] = de_tsv(x["hue"] / 360, nb(x.get("saturation"), 100) / 100)
            elif nb(x.get("temperature")): e["blanc"] = round(1e6 / x["temperature"])
            L.append(e)
        return L
    def fait(c, n, **k):
        m = {}
        if "allume" in k: m["on"] = int(k["allume"])
        if "lum" in k: m["brightness"] = k["lum"]
        if "blanc" in k: m["temperature"] = borne(mired(k["blanc"]), 143, 344)
        if "couleur" in k: t, s, _ = tsv(k["couleur"]); m |= {"hue": round(t * 360), "saturation": round(s * 100)}
        http_(c["ip"], _port("elgato", c["ip"], 9123), "/elgato/lights", "PUT", {"numberOfLights": 1, "lights": [{}] * int(n) + [m]})
class Nanoleaf(Marque):
    titre = "Nanoleaf"; port = 16021; lien = "bouton"
    def essaie(ip):
        try: http_(ip, _port("nanoleaf", ip, 16021), "/api/v1/djetos/", delai=2)
        except Rate as e:
            if str(e) == "absent": raise
        return {"id": "nanoleaf-" + ip, "nom": "Nanoleaf"}
    def lie(c):
        try: d, _ = http_(c["ip"], _port("nanoleaf", c["ip"], 16021), "/api/v1/new", "POST")
        except Rate as e: raise Rate("bouton" if str(e) in ("cle", "refus") else str(e))
        c["secret"] = d["auth_token"]; return True
    def lit(c):
        d, _ = http_(c["ip"], _port("nanoleaf", c["ip"], 16021), f"/api/v1/{c['secret']}/"); s = d["state"]; v = lambda k, x=0: nb((s.get(k) or {}).get("value"), x); e = {"n": "0", "nom": propre(d.get("name") or "Nanoleaf"), "genre": "lampe", "peut": ["lum", "couleur", "blanc"], "allume": bool((s.get("on") or {}).get("value")), "lum": max(1, v("brightness", 100))}
        return [e | ({"blanc": v("ct", 4000)} if s.get("colorMode") == "ct" else {"couleur": de_tsv(v("hue") / 360, v("sat") / 100)})]
    def fait(c, n, **k):
        m = {}
        if "allume" in k: m["on"] = {"value": k["allume"]}
        if "lum" in k: m["brightness"] = {"value": k["lum"]}
        if "blanc" in k: m["ct"] = {"value": borne(k["blanc"], 1200, 6500)}
        if "couleur" in k: t, s, _ = tsv(k["couleur"]); m |= {"hue": {"value": round(t * 360) % 360}, "sat": {"value": round(s * 100)}}
        http_(c["ip"], _port("nanoleaf", c["ip"], 16021), f"/api/v1/{c['secret']}/state", "PUT", m)
class Wiz(Marque):
    titre = "WiZ"; port = 38899; udp = True
    def _v(ip, m, **p):
        d = json.loads(udp(ip, _port("wiz", ip, 38899), json.dumps({"method": m, "params": p}).encode(), 1, 3))
        if not isinstance(d, dict) or "error" in d: raise Rate("refus")
        return d.get("result") or {}
    def essaie(ip): d = Wiz._v(ip, "getSystemConfig"); return {"id": "wiz-" + propre(d["mac"], 20).lower(), "nom": "WiZ", "module": propre(d.get("moduleName"), 40)} if d.get("mac") else None
    def lit(c):
        d = Wiz._v(c["ip"], "getPilot"); m = c.get("module", "").upper(); prise = "SOCKET" in m; e = {"n": "0", "nom": c.get("nom", "WiZ"), "genre": "prise" if prise else "lampe", "allume": bool(d.get("state")), "peut": [] if prise else ["lum"] + (["couleur"] if "RGB" in m or "r" in d else []) + (["blanc"] if "RGB" in m or "TW" in m or "temp" in d else [])}
        if prise: p = nb(d.get("pc")); e["watts"] = None if p is None else p / 1000; return [e]
        e["lum"] = nb(d.get("dimming"), 100)
        if nb(d.get("temp")): e["blanc"] = d["temp"]
        elif "r" in d and d["r"] is not None: e["couleur"] = hexa(d["r"], nb(d.get("g"), 0), nb(d.get("b"), 0))
        return [e]
    def fait(c, n, **k):
        m = {}
        if "allume" in k: m["state"] = k["allume"]
        if "lum" in k: m["dimming"] = max(10, k["lum"])
        if "blanc" in k: m["temp"] = borne(k["blanc"], 2200, 6500)
        if "couleur" in k: m |= dict(zip("rgb", rvb(k["couleur"])))
        if m.get("state") is False: m = {"state": False}
        Wiz._v(c["ip"], "setPilot", **m)
class Yeelight(Marque):
    titre = "Yeelight"; port = 55443
    def _v(ip, m, *p):
        d = tcp(ip, _port("yeelight", ip, 55443), (json.dumps({"id": 1, "method": m, "params": list(p)}) + "\r\n").encode(), lambda d: any(b'"id"' in l for l in d.split(b"\r\n")[:-1]))
        for l in d.split(b"\r\n"):
            if b'"id"' in l:
                r = json.loads(l)
                if "error" in r: raise Rate("refus")
                return r.get("result") or []
        raise Rate("absent")
    def _p(ip): return dict(zip(("power", "bright", "ct", "rgb", "color_mode", "name", "hue", "sat"), Yeelight._v(ip, "get_prop", "power", "bright", "ct", "rgb", "color_mode", "name", "hue", "sat")))
    def essaie(ip):
        d = Yeelight._p(ip); i = ip
        try: i = (re.search(rb"\bid:\s*(0x[0-9a-f]+)", udp(ip, _port("yeelight-id", ip, 1982), b'M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1982\r\nMAN: "ssdp:discover"\r\nST: wifi_bulb\r\n', .8, 1)) or [0, ip.encode()])[1].decode()
        except Rate: pass
        return {"id": "yeelight-" + i, "nom": propre(d.get("name") or "Yeelight")} if d.get("power") in ("on", "off") else None
    def lit(c):
        d = Yeelight._p(c["ip"]); z = lambda k: int(d.get(k)) if str(d.get(k, "")).isdigit() else None; e = {"n": "0", "nom": propre(d.get("name") or c.get("nom")), "genre": "lampe", "allume": d.get("power") == "on", "lum": z("bright") or 100, "peut": ["lum"] + (["couleur"] if z("rgb") is not None else []) + (["blanc"] if z("ct") else [])}
        if d.get("color_mode") in ("1", "3") and z("rgb") is not None: v = z("rgb"); t, s, _ = tsv(hexa(v >> 16 & 255, v >> 8 & 255, v & 255)); e["couleur"] = de_tsv(t, s)
        elif z("ct"): e["blanc"] = z("ct")
        return [e]
    def fait(c, n, **k):
        ip = c["ip"]; v = Yeelight._v; doux = ("smooth", 300)
        if k.get("allume") is False: return v(ip, "set_power", "off", *doux)
        v(ip, "set_power", "on", *doux)          # une ampoule éteinte refuse les réglages
        if "couleur" in k: r, g, b = rvb(k["couleur"]); v(ip, "set_rgb", max(1, r << 16 | g << 8 | b), *doux)
        if "blanc" in k: v(ip, "set_ct_abx", borne(k["blanc"], 1700, 6500), *doux)
        if "lum" in k: v(ip, "set_bright", k["lum"], *doux)
class Lifx(Marque):
    titre = "LIFX"; port = 56700; udp = True
    def _m(ip, t, corps=b"", rep=None, cible=bytes(8)):
        """un message LIFX : trente-six octets d'en-tête, puis le contenu ; rend le contenu de la réponse"""
        src = secrets.randbits(31) | 2; m = struct.pack("<HHI8s6sBBQHH", 36 + len(corps), 0x1400 | (0x2000 if cible == bytes(8) else 0), src, cible, bytes(6), 1 if rep else 2, 1, 0, t, 0) + corps
        d = udp(ip, _port("lifx", ip, 56700), m, .9, 3, lambda d: len(d) >= 36 and d[4:8] == src.to_bytes(4, "little") and struct.unpack_from("<H", d, 32)[0] == (rep or 45)); return d[36:], d[8:16]
    def essaie(ip): _, m = Lifx._m(ip, 2, rep=3); return {"id": "lifx-" + m[:6].hex(), "nom": "LIFX", "mac": m.hex()}
    def _c(c): return bytes.fromhex(c.get("mac", "0" * 16))
    def lit(c):
        d, _ = Lifx._m(c["ip"], 101, rep=107, cible=Lifx._c(c)); t, s, l, k, _r, p, nom = struct.unpack_from("<HHHHhH32s", d)
        if "prod" not in c: v, _ = Lifx._m(c["ip"], 32, rep=33, cible=Lifx._c(c)); c["prod"] = struct.unpack_from("<II", v)[1]
        e = {"n": "0", "nom": propre(nom.split(b"\0")[0].decode("utf8", "replace") or c.get("nom")), "genre": "lampe", "allume": p > 0, "lum": max(1, round(l / 655.35)), "peut": ["lum", "blanc"] + ([] if c["prod"] in BLANCS_LIFX else ["couleur"])}; return [e | ({"couleur": de_tsv(t / 65535, s / 65535)} if s > 1300 else {"blanc": k})]
    def fait(c, n, **k):
        if {"lum", "couleur", "blanc"} & set(k):
            d, _ = Lifx._m(c["ip"], 101, rep=107, cible=Lifx._c(c)); t, s, l, b = struct.unpack_from("<HHHH", d)
            if "couleur" in k: x, y, _ = tsv(k["couleur"]); t, s, b = round(x * 65535), round(y * 65535), b or 3500
            if "blanc" in k: s, b = 0, borne(k["blanc"], 1500, 9000)
            if "lum" in k: l = round(k["lum"] * 655.35)
            Lifx._m(c["ip"], 102, struct.pack("<BHHHHI", 0, t, s, l, b, 300), cible=Lifx._c(c))
        if "allume" in k: Lifx._m(c["ip"], 117, struct.pack("<HI", 65535 if k["allume"] else 0, 300), cible=Lifx._c(c))
BLANCS_LIFX = {10, 11, 12, 13, 18, 19, 39, 50, 51, 54, 60, 61, 66, 67, 81, 82, 85, 86, 87, 88, 96, 100, 101, 102, 113, 114, 125, 126, 127, 128, 131, 132, 133, 134}        # les modèles sans couleur
class Kasa(Marque):
    titre = "TP-Link Kasa"; port = 9999
    def _v(ip, **m):
        k = 171; o = bytearray()
        for x in json.dumps(m, separators=(",", ":")).encode(): k ^= x; o.append(k)
        d = tcp(ip, _port("kasa", ip, 9999), len(o).to_bytes(4, "big") + o, lambda d: len(d) >= 4 and len(d) >= 4 + int.from_bytes(d[:4], "big")); k = 171; o = bytearray()
        for x in d[4:]: o.append(k ^ x); k = x
        try: return json.loads(o)
        except ValueError: raise Rate("refus")
    def essaie(ip):
        s = Kasa._v(ip, system={"get_sysinfo": {}})["system"]["get_sysinfo"]; m = s.get("mac") or s.get("mic_mac") or s.get("deviceId"); return {"id": "kasa-" + propre(m, 40).replace(":", "").lower(), "nom": propre(s.get("alias") or "Kasa")} if m else None
    def lit(c):
        s = Kasa._v(c["ip"], system={"get_sysinfo": {}})["system"]["get_sysinfo"]; w = None
        if "ENE" in str(s.get("feature", "")) and not s.get("children"):
            try: r = Kasa._v(c["ip"], emeter={"get_realtime": {}})["emeter"]["get_realtime"]; w = nb(r.get("power"), nb(r.get("power_mw"), 0) / 1000)
            except (Rate, KeyError): pass
        if s.get("children"): return [{"n": str(x["id"]), "nom": propre(x.get("alias")), "genre": "prise", "peut": [], "allume": bool(x.get("state"))} for x in s["children"]]
        if "light_state" not in s: return [{"n": "", "nom": propre(s.get("alias")), "genre": "lampe" if "brightness" in s else "prise", "peut": ["lum"] if "brightness" in s else [], "allume": bool(s.get("relay_state")), "watts": w} | ({"lum": max(1, s["brightness"])} if "brightness" in s else {})]
        l = s["light_state"]; q = l if l.get("on_off") else l.get("dft_on_state") or {}; e = {"n": "", "nom": propre(s.get("alias")), "genre": "lampe", "allume": bool(l.get("on_off")), "lum": max(1, nb(q.get("brightness"), 100)), "peut": (["lum"] if s.get("is_dimmable") else []) + (["couleur"] if s.get("is_color") else []) + (["blanc"] if s.get("is_variable_color_temp") else [])}
        if s.get("is_color") and not q.get("color_temp"): e["couleur"] = de_tsv(nb(q.get("hue"), 0) / 360, nb(q.get("saturation"), 0) / 100)
        elif q.get("color_temp"): e["blanc"] = q["color_temp"]
        return [e]
    def fait(c, n, **k):
        ctx = {"context": {"child_ids": [n]}} if n else {}; s = Kasa._v(c["ip"], system={"get_sysinfo": {}})["system"]["get_sysinfo"]
        if "light_state" in s:
            m = {"ignore_default": 1, "transition_period": 300} | ({"on_off": int(k["allume"])} if "allume" in k else {})
            if "lum" in k: m["brightness"] = k["lum"]
            if "blanc" in k: m |= {"color_temp": borne(k["blanc"], 2500, 9000), "hue": 0, "saturation": 0}
            if "couleur" in k: t, x, _ = tsv(k["couleur"]); m |= {"color_temp": 0, "hue": round(t * 360) % 360, "saturation": round(x * 100)}
            bande = "length" in s; service, ordre = ("smartlife.iot.lightStrip", "set_light_state") if bande else ("smartlife.iot.smartbulb.lightingservice", "transition_light_state"); r = Kasa._v(c["ip"], **{service: {ordre: m}}).get(service, {}).get(ordre, {})
        else:
            r = {}
            if "lum" in k: r = Kasa._v(c["ip"], **{"smartlife.iot.dimmer": {"set_brightness": {"brightness": k["lum"]}}}).get("smartlife.iot.dimmer", {}).get("set_brightness", {})
            if "allume" in k: r = Kasa._v(c["ip"], **ctx, system={"set_relay_state": {"state": int(k["allume"])}}).get("system", {}).get("set_relay_state", {})
        if r.get("err_code"): raise Rate("refus")
class Maison(Marque):
    """Home Assistant : par lui passent le Zigbee, le Z-Wave, Matter, et des centaines de marques, chauffages compris"""
    titre = "Home Assistant"; port = 8123; lien = "jeton"
    def _u(c): u = urllib.parse.urlsplit(c.get("url") or f"http://{c['ip']}:{_port('maison', c['ip'], 8123)}"); return u.hostname, u.port or (443 if u.scheme == "https" else 80), u.scheme == "https"
    def _v(c, ch, m="GET", corps=None):
        h, p, s = Maison._u(c); local = s and (h.endswith(".local") or chez_nous(h)); d, e = http_(h, p, "/api" + ch, m, corps, {"Authorization": "Bearer " + c.get("secret", "")}, tls=c.get("cert", "") if local else None, sur=s and not local, delai=8)
        if local: c.setdefault("cert", e)
        return d
    def essaie(ip):
        d, _ = http_(ip, _port("maison", ip, 8123), "/manifest.json", delai=2.5); return {"id": "maison-" + ip, "nom": "Home Assistant"} if isinstance(d, dict) and d.get("name") == "Home Assistant" else None
    def lie(c): x = Maison._v(c, "/config"); c["nom"] = propre(x.get("location_name") or "Home Assistant"); return True
    def lit(c):
        P = {}; L = []
        try:
            t = Maison._v(c, "/template", "POST", {"template": "{% set ns = namespace(r={}) %}{% for a in areas() %}{% set ns.r = dict(ns.r, **{area_name(a): area_entities(a)}) %}{% endfor %}{{ ns.r | to_json }}"}); P = {e: propre(a, 40) for a, E in (t if isinstance(t, dict) else {}).items() for e in E}
        except Rate: pass
        for x in Maison._v(c, "/states"):
            n = x["entity_id"]; g = {"light": "lampe", "switch": "prise", "climate": "chauffage", "cover": "volet"}.get(n.split(".")[0]); a = x.get("attributes") or {}; s = x.get("state")
            if not g or g == "volet" and not int(nb(a.get("supported_features"), 0)) & 3: continue
            e = {"n": n, "nom": propre(a.get("friendly_name") or n), "piece": P.get(n, ""), "joint": s not in ("unavailable", "unknown"), "genre": g, "peut": []}
            if g == "chauffage": L.append(e | {"peut": ["cible"], "allume": s not in ("off", "unavailable"), "temp": nb(a.get("current_temperature")), "cible": nb(a.get("temperature")), "bornes": [nb(a.get("min_temp"), 5), nb(a.get("max_temp"), 30)], "pas": nb(a.get("target_temp_step"), .5)}); continue
            if g == "volet": L.append(e | {"porte": a.get("device_class") in ("garage", "gate", "door"), "peut": ["pos"], "pos": nb(a.get("current_position"), 100 if s == "open" else 0), "tout_ou_rien": not int(nb(a.get("supported_features"), 0)) & 4}); continue
            e["allume"] = s == "on"; M = set(a.get("supported_color_modes") or [])
            if g == "lampe":
                e["peut"] = (["lum"] if M - {"onoff", "unknown"} else []) + (["couleur"] if M & {"hs", "xy", "rgb", "rgbw", "rgbww"} else []) + (["blanc"] if "color_temp" in M else [])
                if "lum" in e["peut"]: e["lum"] = max(1, round(nb(a.get("brightness"), 255) / 2.55))
                if a.get("color_mode") == "color_temp" and nb(a.get("color_temp_kelvin")): e["blanc"] = a["color_temp_kelvin"]
                elif isinstance(a.get("hs_color"), (list, tuple)): e["couleur"] = de_tsv(a["hs_color"][0] / 360, a["hs_color"][1] / 100)
            L.append(e)
        return L
    def fait(c, n, **k):
        d = n.split(".")[0]; q = lambda s, **a: Maison._v(c, f"/services/{d}/{s}", "POST", {"entity_id": n} | a)
        if "cible" in k: return q("set_temperature", temperature=k["cible"])
        if "pos" in k: return q("set_cover_position", position=k["pos"]) if 0 < k["pos"] < 100 else q("open_cover" if k["pos"] else "close_cover")
        if k.get("allume") is False: return q("turn_off")
        a = {}
        if "lum" in k: a["brightness_pct"] = k["lum"]
        if "couleur" in k: a["rgb_color"] = list(rvb(k["couleur"]))
        if "blanc" in k: a["color_temp_kelvin"] = k["blanc"]
        return q("turn_on", **a)
MARQUES = {"shelly": Shelly, "hue": Hue, "dirigera": Dirigera, "maison": Maison, "wiz": Wiz, "yeelight": Yeelight, "lifx": Lifx, "kasa": Kasa, "tasmota": Tasmota, "wled": Wled, "elgato": Elgato, "nanoleaf": Nanoleaf}
# --- ce qu'on sait de la maison
def lire():
    try: d = json.load(open(FIC, encoding="utf8"))
    except (OSError, ValueError): d = {}
    d = d if isinstance(d, dict) else {}; return {"liens": [c for c in d.get("liens") or [] if isinstance(c, dict) and c.get("marque") in MARQUES and c.get("id")], "regle": d.get("regle") if isinstance(d.get("regle"), dict) else {}, "vus": d.get("vus") if isinstance(d.get("vus"), dict) else {}, "ambiances": [a for a in d.get("ambiances") or [] if isinstance(a, dict) and a.get("nom")]}
def garder(d):
    """les jetons des ponts sont dedans : personne d'autre ne lit ce fichier"""
    os.makedirs(DOS, mode=0o700, exist_ok=True); f = os.open(FIC + "~", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600); os.write(f, json.dumps({**d, "liens": [{k: v for k, v in c.items() if k[0] != "_"} for c in d["liens"]]}, ensure_ascii=False).encode()); os.close(f); os.replace(FIC + "~", FIC)
def voisins():
    """les adresses du réseau de la maison, jamais celles d'un VPN ni d'une machine virtuelle"""
    try: L = json.loads(subprocess.run(["ip", "-j", "-4", "addr", "show", "scope", "global"], capture_output=True, text=True, timeout=5).stdout or "[]")
    except (OSError, ValueError, subprocess.SubprocessError): return []
    R = []
    for x in L:
        if re.match(r"(lo|docker|br-|veth|virbr|tun|tap|wg|ppp|waydroid|proton|tailscale|zt)", x.get("ifname", "")): continue
        for a in x.get("addr_info") or []:
            if a.get("family") == "inet" and chez_nous(a["local"]): R += [str(i) for i in ipaddress.ip_network(f"{a['local']}/{max(24, a.get('prefixlen', 24))}", False).hosts() if str(i) != a["local"]]
    return list(dict.fromkeys(R))
def presents(ips):
    """ne garde que les adresses où quelqu'un répond : un petit paquet à chacune, puis on lit qui s'est fait connaître"""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    for tour in range(2):
        for i, ip in enumerate(ips):
            try: s.sendto(b"", (ip, 9))
            except OSError: pass
            i % 64 == 63 and time.sleep(.05)
        time.sleep(1.2)
    s.close()
    try: V = {x["dst"] for x in json.loads(subprocess.run(["ip", "-j", "-4", "neigh"], capture_output=True, text=True, timeout=5).stdout or "[]") if x.get("lladdr") and "FAILED" not in x.get("state", [])}
    except (OSError, ValueError, subprocess.SubprocessError): V = set()
    return [ip for ip in ips if ip in V] or ips
def _ouvert(ip, port):
    try: socket.create_connection((ip, port), 1).close(); return True
    except OSError: return False
def _essaie(m, ip):
    M = MARQUES[m]
    if not M.udp and not _ouvert(ip, _port(m, ip, M.port)) and not (M.second and _ouvert(ip, _port(m + "-rond", ip, M.second))): return None
    try: r = M.essaie(ip)
    except (Rate, ValueError, KeyError, TypeError, AttributeError, IndexError, struct.error): return None
    return r and r | {"marque": m, "ip": ip}
def cherche(ips=None, avance=lambda x: None, marques=None):
    """frappe à chaque porte du réseau de la maison ; rend les appareils reconnus"""
    ips = presents(voisins()) if ips is None else ips; T = [(m, ip) for ip in ips for m in (marques or MARQUES)]; R = {}; fait = 0
    with F.ThreadPoolExecutor(160) as X:
        for f in F.as_completed([X.submit(_essaie, *t) for t in T]):
            fait += 1; r = f.result(); fait % 8 == 0 and avance(fait / len(T))
            if r: R[r["id"]] = r
    return sorted(R.values(), key=lambda r: (r["marque"], r["nom"]))
def ajoute(d, r):
    """un appareil trouvé rejoint la maison ; s'il y était déjà, son adresse est mise à jour"""
    v = next((c for c in d["liens"] if c["id"] == r["id"]), None)
    if v: v["ip"] = r["ip"]; return v
    d["liens"].append(r); return r
def pret(c): return not MARQUES[c["marque"]].lien or bool(c.get("secret"))
def _lit(c):
    try: return MARQUES[c["marque"]].lit(c), ""
    except Rate as e: return None, str(e)
    except (ValueError, KeyError, TypeError, AttributeError, IndexError, struct.error): return None, "refus"
def etat(d):
    """relit toute la maison d'un coup ; rend la liste des appareils, avec les noms et les pièces choisis ici. Ce qui ne répond pas garde son dernier état, marqué absent"""
    L = []; C = [c for c in d["liens"] if pret(c)]
    with F.ThreadPoolExecutor(max(1, min(24, len(C)))) as X: R = list(X.map(_lit, C))
    for c, (l, souci) in zip(C, R):
        if l is not None: d["vus"][c["id"]] = l
        c["_souci"] = souci
        for a in d["vus"].get(c["id"]) or []: L.append(habille(d, c, a, souci))
    return [a for a in L if a]
def habille(d, c, a, souci=""):
    i = f"{c['id']}/{a['n']}"; r = d["regle"].get(i) or {}; g = r.get("genre") or a["genre"]; return {**a, "id": i, "lien": c["id"], "marque": c["marque"], "nom": r.get("nom") or a.get("nom") or MARQUES[c["marque"]].titre, "piece": r["piece"] if "piece" in r else a.get("piece", ""), "genre": g, "cache": bool(r.get("cache")), "tout": r.get("tout", g == "lampe"), "joint": not souci and a.get("joint", True), "souci": souci}
def connus(d=None):
    """les appareils tels qu'on les a vus la dernière fois, sans rien demander au réseau"""
    d = d or lire(); C = {c["id"]: c for c in d["liens"]}; return [habille(d, C[i], a) for i, L in d["vus"].items() if i in C for a in L if isinstance(a, dict) and "n" in a and a.get("genre")]
def sain(k):
    """des réglages bornés, quoi qu'on ait demandé"""
    r = {}
    if "allume" in k: r["allume"] = bool(k["allume"])
    if nb(k.get("lum")) is not None: r["lum"] = int(borne(round(k["lum"]), 1, 100))
    if nb(k.get("pos")) is not None: r["pos"] = int(borne(round(k["pos"]), 0, 100))
    if nb(k.get("cible")) is not None: r["cible"] = borne(round(k["cible"] * 2) / 2, 5, 30)
    if nb(k.get("blanc")) is not None: r["blanc"] = int(borne(round(k["blanc"]), 1500, 9000))
    if re.fullmatch(r"#[0-9a-fA-F]{6}", str(k.get("couleur"))): r["couleur"] = k["couleur"].lower(); r.pop("blanc", None)
    return r
def fait(d, a, **k):
    """agit sur un appareil ; ne garde que ce qu'il sait faire. Régler une lampe l'allume"""
    k = {x: v for x, v in sain(k).items() if x == "allume" and a["genre"] != "volet" or x in a["peut"]}
    if a["genre"] == "volet" and "pos" not in k: return
    if not k: return
    if a["genre"] == "lampe" and "allume" not in k: k["allume"] = True
    if k.get("allume") is False: k = {"allume": False}
    c = next((c for c in d["liens"] if c["id"] == a["lien"]), None)
    if not c or c["marque"] != "maison" and not chez_nous(c.get("ip", "")): raise Rate("absent")
    try: MARQUES[c["marque"]].fait(c, a["n"], **k)
    except (ValueError, KeyError, TypeError, AttributeError, IndexError, struct.error): raise Rate("refus")
    a.update(k); ("couleur" in k) and a.pop("blanc", None); ("blanc" in k) and a.pop("couleur", None)
def ensemble(d, L, f):
    """la même chose sur plusieurs appareils à la fois ; f(a) rend les réglages, ou rien. Rend ceux qui n'ont pas répondu"""
    def un(a):
        k = f(a)
        try: k and fait(d, a, **k); return None
        except Rate: return a
    with F.ThreadPoolExecutor(max(1, min(24, len(L)))) as X: return [a for a in X.map(un, L) if a]
def eteint_tout(d, L): return ensemble(d, [a for a in L if a["tout"] and a["genre"] in ("lampe", "prise") and a["joint"]], lambda a: {"allume": False})
# --- les ambiances : l'état de plusieurs lampes, retenu sous un nom
def photo(L): return {a["id"]: {k: a[k] for k in ("allume", "lum", "couleur", "blanc", "cible", "pos") if a.get(k) is not None} for a in L if a["joint"]}
def ambiance(d, A, L): return ensemble(d, [a for a in L if a["id"] in (A.get("etat") or {})], lambda a: {k: v for k, v in A["etat"][a["id"]].items()} if A["etat"][a["id"]].get("allume", True) else {"allume": False})
# --- comprendre une phrase : « allume la lampe du salon », « mets la chambre en bleu », « 20 degrés dans le bureau »
def plat(t): t = unicodedata.normalize("NFKD", str(t).lower()); t = "".join(c for c in t if unicodedata.category(c) != "Mn"); t = re.sub("[أإآٱ]", "ا", t).replace("ى", "ي").replace("ة", "ه"); return " ".join(re.sub(r"[^\w%]+", " ", t).split())
_C = {"rouge": "#ff2a1a", "orange": "#ff8a1f", "jaune": "#ffd21f", "vert": "#2ee06a", "turquoise": "#1fd8d0", "bleu": "#2a5cff", "violet": "#8a3dff", "rose": "#ff4fa8"}
def _m(t): return {c: k for k, L in zip(_C, t.split("|")) for c in L.split()}
MOTS = {
"fr": dict(on=r"(?:r?allume[rz]?)", off=r"(?:eteins?|eteindre|eteignez|coupe[rz]?)", ouvre=r"(?:ouvre[rz]?|ouvrir|leve[rz]?|remonte[rz]?)", ferme=r"(?:ferme[rz]?|descends?|descendre)", plus=r"(?:plus (?:fort|clair|chaud|lumineux)|monte[rz]?|augmente[rz]?)", moins=r"(?:moins (?:fort|clair|chaud|lumineux)|plus (?:sombre|froid|doux)|baisse[rz]?|diminue[rz]?|tamise[rz]?)", mets=r"(?:mets?|mettre|regle[rz]?|passe[rz]?|lance[rz]?|active[rz]?)", lampe=r"(?:lumieres?|lampes?|eclairages?|ampoules?|lampadaires?)", prise=r"prises?", chauffage=r"(?:chauffages?|radiateurs?|thermostats?|degres?)", volet=r"(?:volets?|stores?|rideaux?)", tout=r"(?:tout|toutes|tous|partout)", demi=r"moitie", maxi=r"(?:a fond|maximum|au max)", mini=r"(?:minimum|veilleuse)", ambiance=r"ambiance", ici=r"\bici\b", chaud=r"blanc chaud", froid=r"blanc froid", blanc=r"\bblanc(?:he)?\b", couleurs=_m("rouge rouges|orange oranges|jaune jaunes|vert verte vertes|turquoise|bleu bleue bleues|violet violette mauve|rose roses")),
"en": dict(on=r"(?:(?:turn|switch|put)\b.*\bon|light up)", off=r"(?:(?:turn|switch|put)\b.*\b(?:off|out))", ouvre=r"(?:open|raise)", ferme=r"(?:close|shut|lower the (?:blinds?|shutters?|curtains?))", plus=r"(?:brighter|warmer|turn up|raise|increase)", moins=r"(?:dimmer|cooler|dim|turn down|lower|decrease)", mets=r"(?:set|make|put|start|turn)", lampe=r"(?:lights?|lamps?|bulbs?)", prise=r"(?:plugs?|outlets?|sockets?)", chauffage=r"(?:heating|heater|heat|radiators?|thermostats?|degrees?)", volet=r"(?:blinds?|shutters?|curtains?)", tout=r"(?:all|everything|everywhere)", demi=r"half", maxi=r"(?:maximum|full|max)", mini=r"(?:minimum|night ?light)", ambiance=r"(?:scene|mood)", ici=r"\bhere\b", chaud=r"warm white", froid=r"cool white|cold white", blanc=r"\bwhite\b", couleurs=_m("red|orange|yellow|green|turquoise cyan|blue|purple violet|pink")),
"es": dict(on=r"(?:enciende|encender|prende|prender)", off=r"(?:apaga|apagar)", ouvre=r"(?:abre|abrir|sube las? (?:persianas?|cortinas?))", ferme=r"(?:cierra|cerrar|baja las? (?:persianas?|cortinas?))", plus=r"(?:sube|subir|aumenta|mas (?:fuerte|claro|calor|luz))", moins=r"(?:baja|bajar|reduce|atenua|menos (?:fuerte|luz|calor))", mets=r"(?:pon|poner|ajusta|cambia|activa)", lampe=r"(?:luz|luces|lamparas?|bombillas?)", prise=r"enchufes?", chauffage=r"(?:calefaccion|radiador(?:es)?|termostatos?|grados?)", volet=r"(?:persianas?|cortinas?|estores?)", tout=r"(?:todo|todas|todos)", demi=r"mitad", maxi=r"(?:maximo|a tope)", mini=r"minimo", ambiance=r"ambiente", ici=r"\baqui\b", chaud=r"blanco calido", froid=r"blanco frio", blanc=r"\bblanc[oa]\b", couleurs=_m("rojo roja|naranja|amarillo amarilla|verde|turquesa|azul|violeta morado|rosa")),
"ar": dict(on=r"(?:شغل|اضي|اضئ|اشعل|انر|افتح (?:ال)?(?:نور|ضوء|اضاءه|انوار))", off=r"(?:اطفي|اطفئ|اطفا|اغلق (?:ال)?(?:نور|ضوء|اضاءه|انوار))", ouvre=r"(?:افتح|ارفع)", ferme=r"(?:اغلق|انزل)", plus=r"(?:زد|زود|ارفع)", moins=r"(?:خفف|اخفض|قلل)", mets=r"(?:اضبط|ضع|اجعل|غير)", lampe=r"(?:ال)?(?:نور|ضوء|اضاءه|انوار|اضواء|مصباح|مصابيح|لمبه)", prise=r"(?:ال)?(?:مقبس|قابس)", chauffage=r"(?:ال)?(?:تدفئه|مدفاه|حراره|درجه|درجات)", volet=r"(?:ال)?(?:ستائر|ستاره|ستار)", tout=r"(?:كل|جميع)", demi=r"(?:ال)?نصف", maxi=r"(?:ال)?(?:اقصي|حد الاقصي)", mini=r"(?:ال)?(?:ادني|حد الادني)", ambiance=r"(?:ال)?اجواء", ici=r"\bهنا\b", chaud=r"ابيض دافي", froid=r"ابيض بارد", blanc=r"\b(?:ال)?ابيض\b", couleurs=_m("احمر الاحمر|برتقالي البرتقالي|اصفر الاصفر|اخضر الاخضر|فيروزي الفيروزي|ازرق الازرق|بنفسجي البنفسجي|وردي الوردي"))}
TEINTS = {c for M in MOTS.values() for c in M["couleurs"]}
VIDES = set("le la les l un une de du des d dans sur au aux a en et mon ma mes the of in at to and my el los las una del al en mi mis y في من على ال".split())
def _mots(t):
    """les mots qui comptent dans un nom ; « lumières » et « lumière » sont le même"""
    return [re.sub(r"(?<=\w{3})[sx]$", "", re.sub(r"^(?:وال|بال|لل|ال)(?=\w{2})", "", m)) for m in plat(t).split() if m not in VIDES]
def _dans(nom, P):
    """le nom est-il dit dans la phrase ? rend une note : deux par mot, un de moins s'il est dit un peu de travers. Un mot de couleur n'est jamais un nom mal dit : « violet » n'est pas « volet »"""
    N = _mots(nom)
    if N and all(m in P for m in N): return 2 * len(N)
    return 2 * len(N) - 1 if N and all(m in P or len(m) > 4 and difflib.get_close_matches(m, [x for x in P if x[0] == m[0] and x not in TEINTS], 1, .82) for m in N) else 0
def comprend(t, code, L, A=(), n=None, ici=""):
    """rend (appareils, réglages ou fonction, genre d'ordre), ou rien si la phrase ne parle pas de la maison"""
    M = MOTS.get(code) or MOTS["en"]; p = plat(t); P = _mots(t); dit = lambda k: re.search(rf"(?<!\w){M[k]}(?!\w)", p); L = [a for a in L if not a["cache"]]
    x = max(((_dans(a["nom"], P), i) for i, a in enumerate(A)), default=(0, 0))
    G = next((g for g in ("chauffage", "volet", "prise", "lampe") if dit(g)), ""); off, on = dit("off"), dit("on")
    ouvre, ferme = dit("ouvre"), dit("ferme"); plus, moins = dit("plus"), dit("moins"); teinte = next((_C[M["couleurs"][m]] for m in p.split() if m in M["couleurs"]), None); blanc = 2700 if dit("chaud") else 5500 if dit("froid") else 4000 if dit("blanc") else None
    N = sorted({a["piece"] for a in L if a["piece"]}, key=lambda z: -_dans(z, P)); piece = N[0] if N and _dans(N[0], P) else ""; B = sorted(L, key=lambda a: -_dans(a["nom"], P)); b = _dans(B[0]["nom"], P) if B else 0
    if x[0] and (dit("ambiance") or dit("mets") or on) and x[0] >= max(b, 1) and not (n or teinte or blanc): return [a for a in L if a["id"] in A[x[1]]["etat"]], A[x[1]], "ambiance"
    if not (off or on or ouvre or ferme or plus or moins or dit("mets") or G == "chauffage" and n): return None
    if b and b >= _dans(piece, P) and not (piece and G and b == _dans(piece, P)): S = [a for a in B if _dans(a["nom"], P) == b]; S = [a for a in S if a["piece"] == piece] or S if piece else S; S = S if dit("tout") else S[:1] if len({a["genre"] for a in S}) > 1 or not G else [a for a in S if a["genre"] == G][:1] or S[:1]
    else:
        if not (G or piece or dit("tout") and off): return None
        z = piece or (ici if (dit("ici") or not dit("tout")) and any(a["piece"] == ici for a in L) else ""); g = G or "lampe"; S = [a for a in L if not a.get("porte") and (not z or a["piece"] == z) and (a["genre"] == g or not G and off and a["genre"] == "prise" and a["tout"])]
    if not S: return ([], {}, "rien") if G or piece else None
    if any(a["genre"] == "chauffage" for a in S):
        S = [a for a in S if a["genre"] == "chauffage"]
        if n and 5 <= n <= 30: return S, {"cible": n}, "cible"
        if plus or moins: s = 1 if plus and not moins else -1; return S, (lambda a: {"cible": (a.get("cible") or 19) + s}), "cible"
        return (S, {"allume": bool(on)}, "on" if on else "off") if on or off else None
    if any(a["genre"] == "volet" for a in S):
        S = [a for a in S if a["genre"] == "volet"]; v = n if n is not None else 50 if dit("demi") else 0 if ferme or moins or off else 100 if ouvre or plus or on else None; return None if v is None else (S, {"pos": v}, "volet")
    if off: return S, {"allume": False}, "off"
    k = {}
    if n is not None and G != "chauffage": k["lum"] = n
    elif dit("demi"): k["lum"] = 50
    elif dit("maxi"): k["lum"] = 100
    elif dit("mini"): k["lum"] = 5
    if teinte: k["couleur"] = teinte
    elif blanc: k["blanc"] = blanc
    if k: return S, k, "regle"
    if plus or moins: s = 25 if plus and not moins else -25; return [a for a in S if "lum" in a["peut"]], (lambda a: {"lum": (a.get("lum") or 50) + s} if a.get("allume") else {"lum": 30} if s > 0 else None), "regle"
    return (S, {"allume": True}, "on") if on else None
def obeit(t, code, n=None):
    """exécute une phrase ; rend (genre d'ordre, noms, ratés)"""
    d = lire(); L = connus(d); r = comprend(t, code, L, d["ambiances"], n, d["regle"].get("ici", {}).get("piece", ""))
    if not r: return None
    S, k, g = r
    if g == "ambiance": R = ambiance(d, k, L); return g, [k["nom"]], R
    if callable(k):          # « plus fort » : il faut l'état du moment
        N = {a["id"]: a for a in etat(d)}; S = [N.get(a["id"], a) for a in S]
    R = ensemble(d, S, k if callable(k) else lambda a: k); return g, [a["nom"] for a in S], R
def nombre_dit(t):
    """« trente pour cent », « vingt et un degrés » : les nombres en toutes lettres, en français"""
    N = {k: i for i, k in enumerate("zero un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize".split())} | {"vingt": 20, "vingts": 20, "trente": 30, "quarante": 40, "cinquante": 50, "soixante": 60, "cent": 100}; v, vu = 0, False; M = plat(t).split()
    for i, m in enumerate(M):
        if m in N and not (m in ("un", "cent") and not vu and (m == "un" or i and M[i - 1] == "pour")):
            if m == "cent" and i and M[i - 1] == "pour": break
            v = v * 20 if m.startswith("vingt") and v in (4, 4.0) else v + N[m]; vu = True
        elif vu and m != "et": break
    return v if vu else None
def vise(L, q):
    """« tout », une pièce, un numéro d'appareil ou un nom"""
    p = plat(q); return [a for a in L if a["id"] == q] or [a for a in L if p == "tout" and a["tout"]] or [a for a in L if plat(a["nom"]) == p] or [a for a in L if a["piece"] and plat(a["piece"]) == p and a["genre"] == "lampe" and not a["cache"]]
def joue(quoi, ordre):
    """pour Les rouages et la ligne de commande ; rend 0, 1 (ne répond pas) ou 2 (inconnu)"""
    d = lire(); L = connus(d)
    if ordre == "ambiance": x = next((x for x in d["ambiances"] if plat(x["nom"]) == plat(quoi)), None); return 2 if not x else int(bool(ambiance(d, x, L)))
    S = vise(L, quoi)
    if not S: return 2
    if ordre == "bascule": N = {a["id"]: a for a in etat(d)}; S = [N.get(a["id"], a) for a in S]; v = not any(a.get("allume") for a in S); return int(bool(ensemble(d, S, lambda a: {"allume": v})))
    if ordre in ("allume", "eteint"): return int(bool(ensemble(d, S, lambda a: {"pos": 100 if ordre == "allume" else 0} if a["genre"] == "volet" else {"allume": ordre == "allume"})))
    if re.fullmatch(r"#[0-9a-fA-F]{6}", ordre): return int(bool(ensemble(d, S, lambda a: {"couleur": ordre})))
    if re.fullmatch(r"\d+(\.\d+)?", ordre): n = float(ordre); return int(bool(ensemble(d, S, lambda a: {"cible": n} if a["genre"] == "chauffage" else {"pos": n} if a["genre"] == "volet" else {"lum": n} if n else {"allume": False})))
    return 2
DITS = {"fr": dict(on="J'allume {n}.", off="J'éteins {n}.", cible="Je règle {n}.", regle="Je règle {n}.", volet="Je m'occupe de {n}.", ambiance="Je mets {n}.", rien="Je n'ai pas trouvé cet appareil.", tout="tout", ouvre="J'ouvre Le foyer, pour relier tes lampes."), "en": dict(on="Turning on {n}.", off="Turning off {n}.", cible="Setting {n}.", regle="Setting {n}.", volet="Moving {n}.", ambiance="Setting {n}.", rien="I could not find that device.", tout="everything", ouvre="Opening The Hearth, to connect your lights."), "es": dict(on="Enciendo {n}.", off="Apago {n}.", cible="Ajusto {n}.", regle="Ajusto {n}.", volet="Muevo {n}.", ambiance="Pongo {n}.", rien="No he encontrado ese aparato.", tout="todo", ouvre="Abro El Hogar, para conectar tus luces."), "ar": dict(on="أشغل {n}.", off="أطفئ {n}.", cible="أضبط {n}.", regle="أضبط {n}.", volet="أحرك {n}.", ambiance="أضع {n}.", rien="لم أجد هذا الجهاز.", tout="كل شيء", ouvre="أفتح المنزل لربط مصابيحك.")}
def voix(t, code, n=None):
    """pour la commande vocale : (ordre, commande, réponse), ou rien si la phrase ne parle pas de la maison"""
    M = MOTS.get(code) or MOTS["en"]; R = DITS.get(code) or DITS["en"]; d = lire(); L = connus(d)
    if not L: p = plat(t); return ("foyer", ["djet-foyer"], R["ouvre"]) if re.search(rf"(?<!\w)(?:{M['on']}|{M['off']})(?!\w)", p) and re.search(rf"(?<!\w){M['lampe']}(?!\w)", p) else None
    r = comprend(t, code, L, d["ambiances"], n, d["regle"].get("ici", {}).get("piece", ""))
    if not r: return None
    S, k, g = r; P = {a["piece"] for a in S}; q = k["nom"] if g == "ambiance" else S[0]["nom"] if len(S) == 1 else next(iter(P)) if len(P) == 1 and "" not in P else R["tout"]; return "foyer", None if g == "rien" else ["djet-foyer", "--dit", t], R[g].replace("{n}", q)
