"""La météo d'une ville choisie par l'utilisateur. Prévisions : MET Norway, CC BY 4.0. Seule la position de la ville est envoyée."""
import datetime as D, email.utils, json, os, time, urllib.error, urllib.parse, urllib.request
from zoneinfo import ZoneInfo
URL = os.environ.get("DJET_METEO", "https://api.met.no/weatherapi/locationforecast/2.0/compact"); CACHE = os.path.expanduser("~/.cache/djetos/meteo.json")
NOMS = (("thunder", "Orage", "weather-storm"), ("sleet", "Neige fondue", "weather-snow"), ("snow", "Neige", "weather-snow"), ("heavyrain", "Forte pluie", "weather-showers"), ("lightrain", "Pluie fine", "weather-showers-scattered"), ("rain", "Pluie", "weather-showers"), ("fog", "Brouillard", "weather-fog"), ("partlycloudy", "Éclaircies", "weather-few-clouds"), ("cloudy", "Nuageux", "weather-overcast"), ("fair", "Beau temps", "weather-few-clouds"), ("clearsky", "Grand soleil", "weather-clear"))
def temps(c, nuit=False):
    n, i = next(((n, i) for k, n, i in NOMS if k in c), ("Nuageux", "weather-overcast")); nuit = nuit or c.endswith("_night")
    return ("Ciel dégagé" if n in ("Grand soleil", "Beau temps") and nuit else n), i + ("-night" if nuit and i in ("weather-clear", "weather-few-clouds") else "")
def charger(la, lo):
    """les prévisions brutes ; garde la réponse tant que le service le demande, et la dernière connue si Internet manque"""
    cle = f"{la:.2f},{lo:.2f}"
    try: c = json.load(open(CACHE))
    except (OSError, ValueError): c = {}
    if c.get("cle") != cle: c = {}
    if c and time.time() < c["fin"]: return c["d"], c["le"]
    h = {"User-Agent": "DjetOS/1 github.com/DjetDZ/DjetOS"}
    if c.get("modif"): h["If-Modified-Since"] = c["modif"]
    fin = lambda r: max(time.time() + 600, (email.utils.parsedate_to_datetime(r["Expires"]).timestamp() if r.get("Expires") else 0))
    try:
        r = urllib.request.urlopen(urllib.request.Request(URL + "?" + urllib.parse.urlencode({"lat": f"{la:.2f}", "lon": f"{lo:.2f}"}), headers=h), timeout=12); c = dict(cle=cle, d=json.load(r), le=time.time(), fin=fin(r.headers), modif=r.headers.get("Last-Modified"))
    except urllib.error.HTTPError as e:
        if e.code != 304 or not c: return (c["d"], c["le"]) if c else (None, 0)
        c.update(fin=fin(e.headers), le=time.time())
    except (OSError, ValueError): return (c["d"], c["le"]) if c else (None, 0)
    os.makedirs(os.path.dirname(CACHE), exist_ok=True); json.dump(c, open(CACHE + ".n", "w")); os.replace(CACHE + ".n", CACHE); return c["d"], c["le"]
def heures(d, fuseau, debut, n):
    """[(heure locale, °C, vent m/s, code, pluie mm)] pour les n prochaines heures"""
    z = ZoneInfo(fuseau); r = []
    for x in d["properties"]["timeseries"]:
        t = D.datetime.fromisoformat(x["time"].replace("Z", "+00:00")).astimezone(z); a = x["data"]; k = a.get("next_1_hours") or a.get("next_6_hours")
        if t < debut - D.timedelta(minutes=59) or t >= debut + D.timedelta(hours=n) or not k: continue
        i = a["instant"]["details"]; r.append((t, i["air_temperature"], i.get("wind_speed", 0), k["summary"]["symbol_code"], (k.get("details") or {}).get("precipitation_amount", 0) or 0))
    return r
def resume(H):
    """ce qu'il faut retenir : maintenant, le mini, le maxi, et les conseils avec leur heure"""
    if not H: return None
    t = [x[1] for x in H]; c = []; p = [x for x in H if x[4] >= .3]; f = [x for x in H if x[1] <= 1]
    if any("thunder" in x[3] for x in H): c.append(("Orage vers {0}.", next(x for x in H if "thunder" in x[3])[0]))
    elif any("snow" in x[3] or "sleet" in x[3] for x in p): c.append(("Neige vers {0}.", next(x for x in p if "snow" in x[3] or "sleet" in x[3])[0]))
    elif p: c.append(("Il pleut : prends un parapluie." if p[0] is H[0] else "Pluie vers {0} : prends un parapluie.", p[0][0]))
    if f: c.append(("Ça peut geler sur la route.", None))
    if max(t) >= 31: c.append(("Grosse chaleur : pense à boire.", None))
    if max(x[2] for x in H) >= 14: c.append(("Vent fort vers {0}.", max(H, key=lambda x: x[2])[0]))
    return dict(maintenant=round(H[0][1]), mini=round(min(t)), maxi=round(max(t)), code=H[0][3], conseils=c)
