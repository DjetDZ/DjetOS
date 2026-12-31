"""Le compteur du processeur, pour L'économe. Seul l'administrateur peut le lire : ce petit service donne une moyenne par minute, trop lente pour trahir ce que fait un logiciel."""
import glob, json, os, sys, time
Z = os.environ.get("DJET_RAPL", "/sys/class/powercap"); OU = os.environ.get("DJET_COMPTEUR", "/run/djetos-energie/watts")
def _n(f):
    try: return open(f).read().strip()
    except OSError: return ""
def releve():
    """{zone: (genre, microjoules, maximum)}"""
    R = {}
    for d in glob.glob(Z + "/intel-rapl:*"):
        n = _n(d + "/name"); g = "psys" if n == "psys" else "cpu" if n.startswith("package") else "ram" if n == "dram" else None; e = _n(d + "/energy_uj")
        if g and e.isdigit(): R[d] = (g, int(e), int(_n(d + "/max_energy_range_uj") or 0))
    return R
def moyenne(a, b, dt):
    W = {}
    for d, (g, e, m) in b.items():
        if d in a and dt > 0: x = e - a[d][1]; x += m if x < 0 else 0; x >= 0 and W.update({g: W.get(g, 0) + x / dt / 1e6})
    return {g: round(w, 1) for g, w in W.items() if 0 <= w < 2000}
def tourne(pause=60, fois=None):
    a = releve(); t = time.monotonic()
    if not a: sys.exit("Ce processeur n'a pas de compteur d'énergie.")
    attente = min(5, pause)
    while fois is None or fois > 0:
        time.sleep(attente); attente = pause; b = releve(); u = time.monotonic(); open(OU + "~", "w").write(json.dumps({"t": time.time(), **moyenne(a, b, u - t)})); os.chmod(OU + "~", 0o644); os.replace(OU + "~", OU); a, t = b, u; fois = fois and fois - 1
if __name__ == "__main__": sys.exit(0 if releve() else 1) if sys.argv[1:] == ["--possible"] else tourne()
