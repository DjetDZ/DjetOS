"""les outils en thème clair et en contraste élevé : tout texte reste lisible (contraste d'au moins 4,5), et plus aucun outil n'impose le sombre"""
import glob, os, re, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, R + "/files"); import djet_teintes as T
def lum(h): f = lambda c: c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4; return sum(k * f(int(h[i:i + 2], 16) / 255) for k, i in ((.2126, 0), (.7152, 2), (.0722, 4)))
def ecart(a, b): a, b = sorted((lum(a), lum(b)), reverse=True); return (a + .05) / (b + .05)
n, faux = 0, []; TEXTES = [k for k in T.CLAIR if lum(k) > .25]; FONDS = ("0d1233", "1b1c4a", "141a3c", "0b0f28", "10153b")
for nom, C in (("clair", T.CLAIR), ("contraste", T.CONTRASTE)):
    for t in TEXTES:
        for f in FONDS:
            n += 1; e = ecart(C[t], C[f]); e < (7 if nom == "contraste" else 4.5) and faux.append(f"{nom} : #{t} → #{C[t]} sur #{C[f]} = {e:.1f}")
T.MODE = "clair"; x = T.teint(b".djet { background: #0d1233; color: #E6EBFF; border: 1px solid rgba(160,180,255,.10); }"); assert b"#eef1fb" in x and b"#1a2148" in x and b"rgba(40,60,160,0.180)" in x, x
T.MODE = "sombre"; assert T.teint(b"#0d1233") == b"#0d1233" and T.rvb(1, 1, 1, .2) == (1, 1, 1, .2)
T.MODE = "clair"; assert T.rvb(.9, .92, 1)[0] < .2 and T.rvb(1, 1, 1, .1)[3] == .1
for f in glob.glob(R + "/files/djet-*"):
    if os.path.isfile(f) and re.search(r'"gtk-theme-name", "DjetOS-Sombre"', open(f, encoding="utf8", errors="ignore").read()) and not f.endswith("djet-console"): faux.append(f + " impose le sombre")
print("\n".join(faux) or f"teintes : {n} associations lisibles"); sys.exit(bool(faux))
