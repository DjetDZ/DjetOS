# fabrique files/cartes.json : toutes les cartes de download.mapsforge.org (par son miroir), leur taille et leur cadre (lu dans les 60 premiers octets de chacune)
import json, re, struct, time, urllib.request
B = "https://ftp-stud.hs-esslingen.de/pub/Mirrors/download.mapsforge.org/maps/v5/"; U = lambda u, h={}: urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "DjetOS", **h}), timeout=40).read()
R = []
def va(d):
    for h, t in re.findall(r'<a href="([^"?/][^"]*)">[^<]*</a>.*?\d\d:\d\d\s*(?:</td><td[^>]*>)?\s*([\d.]+[KMG]?|-)', U(B + d).decode()):
        if h.endswith("/"): d + h != "world/" and va(d + h)
        elif h.endswith(".map"):
            b = U(B + d + h, {"Range": "bytes=0-63"}); n = struct.unpack(">q", b[28:36])[0]; R.append([d + h[:-4], round(n / 1e6, 1), *(round(x / 1e6, 2) for x in struct.unpack(">4i", b[44:60]))]); time.sleep(.03)
va("")
# le code du pays, pour afficher son nom dans la langue du PC
from babel import Locale
E = {re.sub(r"[^a-z]", "", v.lower()): k for k, v in Locale("en").territories.items() if len(k) == 2 and k.isalpha()} | {"congobrazzaville": "CG", "congokinshasa": "CD", "ivorycoast": "CI", "swaziland": "SZ", "comores": "KM", "czechrepublic": "CZ", "macedonia": "MK", "turkey": "TR", "greatbritain": "GB", "faroeislands": "FO", "bosniaherzegovina": "BA", "myanmar": "MM", "eastimor": "TL", "easttimor": "TL"}
for r in R: k = E.get(re.sub(r"[^a-z]", "", r[0].split("/")[-1])); r.append(k if k and (r[0].count("/") == 1) else "")
json.dump(sorted(R), open("files/cartes.json", "w"), separators=(",", ":")); print(len(R), "cartes,", round(sum(r[1] for r in R) / 1000), "Go")
