# prépare files/villes.gz : les villes du monde (GeoNames, licence CC BY 4.0) et le nom des pays
import gzip, json, re, sys
from babel import Locale
d = json.load(open(sys.argv[1])); r = []
for x in d.values():
    n = x["name"]
    if re.search(r"^(?:Paris|Lyon|Marseille) \d|arrondissement|^\d", n, re.I) or "|" in n: continue
    r.append((x["latitude"], x["longitude"], n, x["countrycode"], x["population"], x["timezone"]))
r.sort(); z = sorted({x[5] for x in r}); k = {t: i for i, t in enumerate(z)}; P = {l: {c: Locale(l).territories.get(c, c) for c in {x[3] for x in r}} for l in ("fr", "en", "es", "ar")}
N = {}   # « Algiers » se dit « Alger » : les noms traduits des grandes villes viennent des fuseaux horaires
E = Locale("en").time_zones; vus = {x[2] for x in r}
for l in ("fr", "es", "ar"):
    N[l] = {}
    for t, v in Locale(l).time_zones.items():
        e = E.get(t, {}).get("city") or t.split("/")[-1].replace("_", " ")
        if v.get("city") and e in vus and v["city"] != e: N[l][e] = v["city"]
A = """Geneva Genève Ginebra جنيف|Bern Berne Berna برن|Basel Bâle Basilea بازل|Zürich Zurich Zúrich زيورخ|Munich Munich Múnich ميونخ|Cologne Cologne Colonia كولونيا|Köln Cologne Colonia كولونيا|Frankfurt_am_Main Francfort Fráncfort فرانكفورت|Hamburg Hambourg Hamburgo هامبورغ|Stuttgart Stuttgart Stuttgart شتوتغارت|Freiburg Fribourg-en-Brisgau Friburgo فرايبورغ|Milan Milan Milán ميلانو|Turin Turin Turín تورينو|Naples Naples Nápoles نابولي|Venice Venise Venecia البندقية|Florence Florence Florencia فلورنسا|Genoa Gênes Génova جنوة|Barcelona Barcelone Barcelona برشلونة|Sevilla Séville Sevilla إشبيلية|Valencia Valence_(Espagne) Valencia فالنسيا|Granada Grenade Granada غرناطة|Córdoba Cordoue Córdoba قرطبة|Antwerpen Anvers Amberes أنتويرب|Antwerp Anvers Amberes أنتويرب|Gent Gand Gante خنت|Brugge Bruges Brujas بروج|The_Hague La_Haye La_Haya لاهاي|Kraków Cracovie Cracovia كراكوف|Krakow Cracovie Cracovia كراكوف|New_York_City New_York Nueva_York نيويورك|Philadelphia Philadelphie Filadelfia فيلادلفيا|New_Orleans La_Nouvelle-Orléans Nueva_Orleans نيو_أورلينز|Beijing Pékin Pekín بكين|Edinburgh Édimbourg Edimburgo إدنبرة|Marrakesh Marrakech Marrakech مراكش|Fes Fès Fez فاس|Tangier Tanger Tánger طنجة|Alexandria Alexandrie Alejandría الإسكندرية|Mecca La_Mecque La_Meca مكة|Medina Médine Medina المدينة|Oran Oran Orán وهران|Constantine Constantine Constantina قسنطينة|Lyon Lyon Lyon ليون|Marseille Marseille Marsella مرسيليا|Strasbourg Strasbourg Estrasburgo ستراسبورغ|Bordeaux Bordeaux Burdeos بوردو|Toulouse Toulouse Tolosa تولوز|Nice Nice Niza نيس|Luxembourg Luxembourg Luxemburgo لوكسمبورغ|Krung_Thep Bangkok Bangkok بانكوك|Hanoi Hanoï Hanói هانوي|Lisbon Lisbonne Lisboa لشبونة|Porto Porto Oporto بورتو"""
for x in A.split("|"):
    e, *v = [y.replace("_", " ") for y in x.split()]
    if e in vus:
        for l, y in zip(("fr", "es", "ar"), v):
            if y != e: N[l][e] = y
        # il y a une Alexandria et un Medina ailleurs : seule la plus grande ville du nom est traduite
G = {}
for x in r:
    if x[4] > G.get(x[2], (0,))[0]: G[x[2]] = (x[4], x[3])
o = json.dumps([P, z, N, {n: G[n][1] for l in N for n in N[l] if n in G}], ensure_ascii=False, separators=(",", ":")) + "\n" + "\n".join(f"{a:.3f}|{b:.3f}|{n}|{c}|{p}|{k[t]}" for a, b, n, c, p, t in r)
with open("files/villes.gz", "wb") as f, gzip.GzipFile(fileobj=f, mode="wb", mtime=0, compresslevel=9) as g: g.write(o.encode())
print(len(r), "villes")
