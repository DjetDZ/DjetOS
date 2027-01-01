"""aucun de nos outils n'emploie un nom qui n'existe pas (pyflakes, import * compris)"""
import ast, glob, os, re, subprocess, sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/files")
def noms(m, vus=()):
    """ce qu'un « from m import * » apporte"""
    if m in vus or not os.path.exists(m + ".py"): return set()
    r = set()
    for n in ast.walk(ast.parse(open(m + ".py", encoding="utf8").read())):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names: r |= noms(n.module, (*vus, m)) if a.name == "*" else {a.asname or a.name.split(".")[0]}
        elif isinstance(n, (ast.FunctionDef, ast.ClassDef)): r.add(n.name)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store): r.add(n.id)
    return r
F = [f for f in sorted(glob.glob("djet*")) if os.path.isfile(f) and (f.endswith(".py") or open(f, errors="ignore").readline().startswith("#!/usr/bin/python3"))]; faux = []
for l in subprocess.run([sys.executable, "-m", "pyflakes", *F], capture_output=True, text=True).stdout.splitlines():
    if "undefined name" in l and "unable to detect" not in l: faux.append(l)
    elif m := re.search(r"'(\w+)' may be undefined, or defined from star imports: (.*)", l):
        if not any(m[1] in noms(x) for x in m[2].split(", ")): faux.append(l)
assert subprocess.run([sys.executable, "-m", "pyflakes", "--version"], capture_output=True).returncode == 0, "pyflakes manque"
print("\n".join(faux) or f"noms : {len(F)} fichiers, tout existe"); sys.exit(bool(faux))
