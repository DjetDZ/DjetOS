#!/usr/bin/python3
"""La veille : chaque mois, les services dont DjetOS dépend répondent-ils toujours comme prévu ?
Rend 1 si l'un d'eux a changé, fermé, ou si la base approche de sa fin."""
import csv, datetime, json, os, re, socket, ssl, struct, subprocess, sys, urllib.error, urllib.request, lzma
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); F = R + "/files"; ratés = []
def lire(f): return open(f, encoding="utf-8").read()
def ouvre(u, **h): return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "DjetOS-veille github.com/DjetDZ/DjetOS", **h}), timeout=40)
def essai(nom, f):
    for i in range(3):   # une coupure passagère n'est pas une panne
        try: r = f(); break
        except Exception as e: r = f"{type(e).__name__} : {e}"[:160]
    print(("ok    " if not r else "RATÉ  ") + nom + (f"  ({r})" if r else ""), flush=True); r and ratés.append(nom)
def fichier(x):
    def f():
        with ouvre(x["url"], Range="bytes=0-99") as r: n = int((r.headers.get("Content-Range") or "/0").rsplit("/", 1)[1]) or int(r.headers.get("Content-Length", 0))
        return None if n == x["taille"] else f"taille {n} au lieu de {x['taille']}"
    return f
def modeles(o):
    if isinstance(o, dict):
        if "url" in o and "taille" in o: yield o
        for v in o.values(): yield from modeles(v)
    elif isinstance(o, list):
        for v in o: yield from modeles(v)
def meteo(): j = json.load(ouvre("https://api.met.no/weatherapi/locationforecast/2.0/compact?lat=48.85&lon=2.35")); return None if "air_temperature" in j["properties"]["timeseries"][0]["data"]["instant"]["details"] else "format changé"
def fuites(): t = ouvre("https://api.pwnedpasswords.com/range/5BAA6").read().decode(); return None if re.search(r"^1E4C9B93F3F0682250B6CF8331B7EE68FD8:\d+", t, re.M) else "format changé"
def dns(ip, nom):
    """demande une adresse à un serveur de noms"""
    q = struct.pack(">6H", 7, 256, 1, 0, 0, 0) + b"".join(bytes([len(p)]) + p.encode() for p in nom.split(".")) + b"\0\0\1\0\1"; s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.settimeout(8); s.sendto(q, (ip, 53)); d = s.recv(2048); n = struct.unpack(">H", d[6:8])[0]; i = len(q); A = []
    for _ in range(n):
        i += 2 if d[i] & 192 else d.index(0, i) - i + 1; t, _, _, l = struct.unpack(">HHIH", d[i:i + 10]); i += 10
        if t == 1: A.append(".".join(map(str, d[i:i + l])))
        i += l
    return A
def quad9():
    c = ssl.create_default_context()
    with c.wrap_socket(socket.create_connection(("9.9.9.9", 853), 10), server_hostname="dns.quad9.net"): return None
def famille(ip): return lambda: None if dns(ip, "wikipedia.org") else "ne répond pas"
def strict(nom, ip): return lambda: None if ip in dns("1.1.1.1", nom) else f"{nom} ne vaut plus {ip}"
def paquets():
    t = lire(F + "/djet-admin"); P = {x for m in re.findall(r'P="([^"]+)"', t) for x in m.split() if ":" not in x and x != "wine32"} | set(re.search(r"--no-install-recommends (retroarch[^;]+?) ;;", t)[1].split()) | set(lire(R + "/dependances.txt").split())
    r = []      # les deux Ubuntu en service : celle des images, et celle des PC installés avant
    for suite in ("resolute", "noble"):
        N = set()
        for c in ("main", "restricted", "universe", "multiverse"): t = lzma.decompress(ouvre(f"http://archive.ubuntu.com/ubuntu/dists/{suite}/{c}/binary-amd64/Packages.xz").read()).decode(); N |= set(re.findall(r"^Package: (\S+)", t, re.M)) | {x.split()[0] for l in re.findall(r"^Provides: (.+)", t, re.M) for x in l.split(", ")}
        M = sorted(P - N); r += [f"{suite} : " + ", ".join(M)] if M else []
    return "introuvables dans " + " ; ".join(r) if r else None
def base():
    L = {l["series"]: datetime.date.fromisoformat(l["eol-server"]) for l in csv.DictReader(lire("/usr/share/distro-info/ubuntu.csv").splitlines()) if l["series"] in ("noble", "resolute") and l["eol-server"]}; a = datetime.date.today()
    r = [f"{c} : plus que {(d - a).days} jours de corrections" for c, d in L.items() if (d - a).days < 365]; return " ; ".join(r) + ", passer DjetOS à la base suivante" if r else None
def depot():
    j = json.load(ouvre("https://raw.githubusercontent.com/DjetDZ/DjetOS/depot/nouveautes.json")); t = ouvre("https://raw.githubusercontent.com/DjetDZ/DjetOS/depot/dists/stable/InRelease").read(); r = subprocess.run(["gpgv", "--keyring", F + "/djetos-archive-keyring.gpg"], input=t, capture_output=True); return None if j and r.returncode == 0 else "signature refusée"
def boutique(i): return lambda: ouvre(f"https://flathub.org/api/v2/appstream/{i}").read(1) and None
def bouee(quoi):
    import socket; sys.path.insert(0, F); import djet_bouee as B; r, p = B.relais()
    if quoi == "rencontre":
        h, port = r.split("//")[1].split("/")[0].split(":"); s = socket.create_connection((h, int(port)), 20); s.sendall(f"GET /v1 HTTP/1.1\r\nHost: {h}:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
        l = s.recv(200).split(b"\r\n")[0].decode(); return None if " 101" in l else l
    _, h, port = p.split(":")[:3]; socket.create_connection((h, int(port)), 20).close()
def atlas_adresses(): sys.path.insert(0, F); import djet_atlas as A; return A.CARTES
def atlas(quoi):
    sys.path.insert(0, F); import djet_atlas as A
    if quoi == "routes":
        with ouvre(A.ROUTAGE + "segments4/E5_N40.rd5", Range="bytes=0-99") as r: n = int((r.headers.get("Content-Range") or "/0").rsplit("/", 1)[1])
        v = [t.split(b":")[1].split()[0] for t in (ouvre(A.ROUTAGE + "profiles2/lookups.dat").read(200), open(F + "/itineraires/lookups.dat", "rb").read(200))]; return "taille suspecte" if n < 2e7 else f"données version {v[0]}, moteur prévu pour {v[1]}" if v[0] != v[1] else None
    with ouvre(quoi + "europe/monaco.map", Range="bytes=0-19") as r: return None if r.read(20) == b"mapsforge binary OSM" else "format changé"
if __name__ == "__main__":
    for x in modeles(json.load(open(F + "/modeles.json"))): essai("modèle " + x["url"].rsplit("/", 1)[1], fichier(x))
    essai("météo MET Norway", meteo); essai("mots de passe divulgués", fuites); essai("noms chiffrés Quad9", quad9); essai("La bouée, rencontre", lambda: bouee("rencontre")); essai("La bouée, passage", lambda: bouee("passage"))
    for ip in ("1.1.1.3", "1.0.0.3"): essai("filtre famille " + ip, famille(ip))
    essai("recherche filtrée Google", strict("forcesafesearch.google.com", "216.239.38.120")); essai("YouTube modéré", strict("restrictmoderate.youtube.com", "216.239.38.119")); [essai("recherche filtrée " + n, lambda n=n: None if dns("1.1.1.3", n) else "n'existe plus") for n in ("strict.bing.com", "safe.duckduckgo.com", "strict-safe-search.ecosia.org")]
    for u in atlas_adresses(): essai("L'atlas, cartes " + u.split("/")[2], lambda u=u: atlas(u))
    essai("L'atlas, itinéraires", lambda: atlas("routes"))
    essai("Android, images", lambda: None if json.load(ouvre("https://ota.waydro.id/system/lineage/waydroid_x86_64/VANILLA.json"))["response"][0]["version"].startswith("20.") else "nouvelle version d'Android : revoir API dans djet_passe.py"); essai("Android, logiciels", lambda: None if b"Package: waydroid\n" in ouvre("https://repo.waydro.id/dists/noble/main/binary-all/Packages").read() else "paquet absent"); essai("F-Droid", lambda: ouvre("https://f-droid.org/F-Droid.apk.asc").read(1) and None)
    essai("Flathub", lambda: ouvre("https://dl.flathub.org/repo/flathub.flatpakrepo").read(1) and None)
    for i in sorted(set(re.findall(r'flatpak:([\w.-]+)', lire(F + "/boutique.json")))): essai("boutique " + i, boutique(i))
    if os.path.exists("/etc/apt/sources.list.d/ubuntu.sources"): essai("logiciels Ubuntu", paquets)
    if os.path.exists("/usr/share/distro-info/ubuntu.csv"): essai("base Ubuntu", base)
    essai("dépôt DjetOS", depot)
    print(f"\n{len(ratés)} problème(s)"); sys.exit(1 if ratés else 0)
