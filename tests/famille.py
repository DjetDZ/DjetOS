#!/usr/bin/python3
"""Le filtre des enfants : les moteurs de recherche répondent en version filtrée, en IPv4, et jamais en IPv6 par un autre chemin. À lancer dans le système (administrateur, avec dnsmasq)."""
import ast, os, re, socket, struct, subprocess, sys, tempfile, time
S = open(os.environ.get("OUTIL", "/usr/local/bin/djet-famille")).read(); T = tempfile.mkdtemp(); os.chmod(T, 0o755)
N = {}; code = [n for n in ast.parse(S).body if isinstance(n, ast.FunctionDef) and n.name in ("adresse", "reseau") or isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("FILTRES", "ADRESSES")]
class P:
    @staticmethod
    def getpwnam(n): return type("u", (), {"pw_uid": 1234})
N.update(portes=lambda n: None, pwd=P, PORT=5397, DNS=T + "/dns.conf", lire=lambda p, d: d, enfants=lambda: {"lea": {"filtre": True}}, run=lambda *c, **k: subprocess.CompletedProcess(c, 0, "", ""), amont=lambda: ["127.0.0.1#5398"], os=os)
exec(compile(ast.Module(code, []), "djet-famille", "exec"), N); N["reseau"]()
noms = [x for _, X in N["FILTRES"].values() for x in X]; open(T + "/amont.conf", "w").write("port=5398\nlisten-address=127.0.0.1\nbind-interfaces\nno-resolv\nno-hosts\n" + "".join(f"host-record={x},192.0.2.9,2001:db8::9\n" for x in noms + ["autre.test"]))
D = [subprocess.Popen(["dnsmasq", "-k", "-C", f"{T}/{f}.conf", "--user=root", f"--pid-file={T}/{f}.pid"]) for f in ("amont", "dns")]; time.sleep(1.5)
def q(n, t):
    m = struct.pack(">6H", 7, 256, 1, 0, 0, 0) + b"".join(bytes([len(x)]) + x.encode() for x in n.split(".")) + b"\0" + struct.pack(">2H", t, 1); s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.settimeout(5); s.sendto(m, ("127.0.0.1", 5397)); d = s.recv(4096); return struct.unpack(">H", d[6:8])[0], d
try:
    assert q("autre.test", 28)[0] == 1, "le faux serveur ne répond pas en IPv6"
    for n, (ip, X) in N["FILTRES"].items():
        for x in X:
            k, d = q(x, 1); assert k == 1 and bytes(map(int, ip.split("."))) in d, f"{x} non filtré"
            assert q(x, 28)[0] == 0, f"{x} contourne le filtre en IPv6"
    assert q("dns.google", 1)[0] == 0
finally: [p.kill() for p in D]
print("filtre des enfants : tout est bon")
