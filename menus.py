"""Traduit les noms et les descriptions du menu dans les fichiers .desktop.  menus.py RACINE"""
import glob, json, re, sys
R = sys.argv[1]; L = "en es ar de it pt nl pl tr".split(); cle = lambda s: s.replace("’", "'").strip(); T = {l: {cle(k): v for k, v in json.load(open(f"files/langues/{l}.json")).items()} for l in L}; manque = set()
for x in open("babel/menus.txt"):
    f, *v = x.rstrip("\n").split("|")
    for l, t in zip(L, v): T[l][cle(f)] = t
PROPRES = {"DjetOS", "Evolution"}
for p in glob.glob(R + "/usr/share/applications/djet-*.desktop") + glob.glob(R + "/usr/share/xsessions/djetos*.desktop") + glob.glob(R + "/etc/skel/Desktop/installer.desktop"):
    o = []; S = open(p, encoding="utf8").read().split("\n")
    for l in S:
        if re.match(r"(Name|GenericName|Comment)\[\w+\]=", l) and l[l.index("[") + 1:l.index("]")] in L: continue
        o.append(l); m = re.match(r"(Name|GenericName|Comment)=(.+)", l)
        if m and m[2] not in PROPRES:
            for g in L:
                t = T[g].get(cle(m[2]))
                if t: o.append(f"{m[1]}[{g}]={t}")
                else: manque.add((p.split("/")[-1], m[2]))
    open(p, "w", encoding="utf8").write("\n".join(o))
for a, b in sorted(manque): print("menu sans traduction :", a, "|", b)
# actions du clic droit dans les fichiers
for p in glob.glob(R + "/etc/xdg/xdg-xfce/Thunar/uca.xml"):
    s = open(p, encoding="utf8").read()
    def un(m):
        b = m[0]
        if "<unique-id>djetos-" not in b: return b
        b = re.sub(r'\n *<(name|description) xml:lang="[^"]*">[^<]*</\1>', "", b)
        def deux(x):
            t = [(g, T[g].get(cle(x[2]))) for g in L]
            for g, v in t: v or print("clic droit sans traduction :", g, x[2])
            return x[0] + "".join(f'\n    <{x[1]} xml:lang="{g}">{v}</{x[1]}>' for g, v in t if v)
        return re.sub(r"<(name|description)>([^<]*)</\1>", deux, b)
    open(p, "w", encoding="utf8").write(re.sub(r"<action>.*?</action>", un, s, flags=re.S))
