"""wifi.py RACINE : les cartes Wi-Fi d'Intel gardent une dizaine de générations du même pilote ; le noyau ne charge que la plus récente qu'il connaît.
On garde, par carte, les deux dernières qu'il accepte et toutes celles qui sont plus récentes que lui. Affiche les fichiers à enlever, un par ligne."""
import collections, glob, os, re, subprocess, sys
R = (sys.argv + [""])[1].rstrip("/"); D = R + "/usr/lib/firmware/intel/iwlwifi"; N = r"(iwlwifi-.+?)-(c?)(\d+)\.ucode"
def versions():
    m = glob.glob(R + "/usr/lib/modules/*/kernel/drivers/net/wireless/intel/iwlwifi/iwlwifi.ko*"); M = []
    for f in m:
        t = subprocess.run(["chroot", R or "/", "zstd", "-dc", f[len(R):]], capture_output=True, check=True).stdout if f.endswith(".zst") else open(f, "rb").read()
        v = collections.defaultdict(int)
        for l in re.findall(rb"firmware=([\x20-\x7e]+)", t):
            if x := re.search(N, l.decode()): v[x[1], x[2]] = max(v[x[1], x[2]], int(x[3]))
        M.append(v)
    return M
def trop(noms, M):
    F = collections.defaultdict(list); r = []
    for n in noms:
        if x := re.fullmatch(N + r"(\.zst|\.xz)?", n): F[x[1], x[2]].append((int(x[3]), n))
    for k, L in F.items():
        L.sort(reverse=True)
        if not M or any(not m.get(k) for m in M): continue          # le noyau ne dit rien de cette carte : on ne touche à rien
        garde = {n for v, n in L if v > max(m[k] for m in M)}
        for m in M: garde |= {n for v, n in L if v <= m[k]} and {n for _, n in [x for x in L if x[0] <= m[k]][:2]}
        r += [n for _, n in L if n not in garde]
    return sorted(r)
if __name__ == "__main__": M = versions(); [print("/usr/lib/firmware/intel/iwlwifi/" + n) for n in trop(os.listdir(D), M)]
