"""phrases de nos outils qui n'ont pas de traduction : lit le code, sans rien ouvrir.  outils/oublis_traduction.py"""
import ast, glob, json, os, re, sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); T = json.load(open("files/langues/en.json"))
FR = re.compile(r"[éèêàçùîôœ]|\b(le|la|les|un|une|des|du|de|ton|ta|tes|ce|cette|pour|avec|dans|sur|sans|est|pas|que|qui|tu|et|ou|il|elle|plus|ici)\b", re.I); N = {}
for f in sorted(glob.glob("files/djet*")):
    if not os.path.isfile(f): continue
    s = open(f, encoding="utf8", errors="ignore").read()
    if not (f.endswith(".py") or s.startswith("#!/usr/bin/python3")): continue
    try: A = ast.parse(s)
    except SyntaxError: continue
    docs = {id(n.body[0].value) for n in ast.walk(A) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body and isinstance(n.body[0], ast.Expr)}
    dans_f = {id(v) for n in ast.walk(A) if isinstance(n, ast.JoinedStr) for v in n.values}
    for n in ast.walk(A):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs and id(n) not in dans_f:
            t = n.value
            if t in T or len(t) < 8 or " " not in t.strip() or not FR.search(t) or re.search(r"[<>\\/_=|$^]|\(\?", t) or not t[:1].isupper(): continue
            N.setdefault(t, f[6:])
for t, f in sorted(N.items(), key=lambda x: x[1]): print(f"{f:26} {t[:170]!r}")
print(len(N), "phrases"); sys.exit(0)
