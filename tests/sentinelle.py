import http.server, os, sys, threading, time; sys.path.insert(0, "files"); import djet_sentinelle as S
SS = '''udp UNCONN 0 0 127.0.0.53%lo:53 0.0.0.0:* users:(("systemd-resolve",pid=1,fd=1))
tcp LISTEN 0 128 0.0.0.0:22 0.0.0.0:* users:(("sshd",pid=1,fd=3))
tcp LISTEN 0 128 [::1]:631 [::]:* users:(("cupsd",pid=1,fd=3))
udp UNCONN 0 0 *:1716 *:* users:(("kdeconnectd",pid=9,fd=1))'''; assert S.ports(SS) == [(22, "sshd"), (1716, "kdeconnectd")], S.ports(SS)
V = "??5?????? c /etc/adduser.conf\n??5??????   /usr/bin/ls\n??5??????   /usr/local/bin/djet-aide\nmissing     /usr/share/doc/x\n??5??????   /lib/systemd/system/x.service\n??5??????   /usr/lib/os-release\n??5??????   /usr/share/x"; assert S.altere(V) == ["/lib/systemd/system/x.service", "/usr/bin/ls"], S.altere(V)
P = "root:x:0:0::/root:/bin/bash\nsamy:x:1000:1000::/home/samy:/bin/bash\nluc:x:1001:1::/h:/bin/bash\nsys:x:3:3::/:/usr/sbin/nologin\nvil:x:0:9::/:/bin/sh"; assert S.sans_mdp("root:*:1::\nsamy:$y$x:1::\nluc::1::\nsys::1::", P) == ["luc"] and S.admins(P, "sudo:x:27:samy\nadm:x:4:luc") == ["root", "samy", "vil"]
J = "a sshd[3]: Failed password for root from 1.2.3.4\n" * 25 + "a lightdm[2]: pam_unix(lightdm:auth): authentication failure; user=x\n"; assert S.essais_rates(J) == (25, 1), S.essais_rates(J)
n = time.time(); D = dict(date=n, parefeu=True, secureboot=True, chiffre=True, apparmor=True, vides=[], auto=None, admins=["root", "samy"], ports=[], ssh=False, ssh_mdp=False, rates=[0, 0], maj=[], maj_auto=True, maj_date=n, redemarrer=False, depots=[], profond=n, altere=[], suid=[]); R = dict(admins=["root", "samy"], depots=[], altere=[], suid=[]); U = dict(demarrage=[], cles=0, ouvert=False, copie=n)
pb = lambda d={}, u={}: {x[0]: x[1] for x in S.juger({**D, **d}, R, {**U, **u}, n) if x[1]}
assert pb() == {}; assert pb(dict(parefeu=False)) == {"parefeu": 2}; assert pb(dict(maj=["a"])) == {"maj": 1} and pb(dict(maj=["a"], maj_date=n - 9 * 86400)) == {"maj": 2} and pb(dict(maj_auto=False)) == {"maj": 2}
assert pb(dict(admins=["root", "samy", "vil"])) == {"admins": 2} and pb(dict(suid=["/usr/x"], altere=["/bin/ls"])) == {"suid": 2, "altere": 2} and pb(dict(vides=["luc"], auto="samy")) == {"vide-luc": 2, "auto": 1}; assert pb(dict(ssh=True, ssh_mdp=True, rates=[40, 0])) == {"ssh": 1, "intrus": 2}; assert pb(u=dict(copie=None, ouvert=True)) == {"copie": 1, "ouvert": 1}; assert pb(dict(secureboot=None, chiffre=False)) == {}
for x in S.juger({**D, "vides": ["luc"], "depots": ["x.org"]}, R, U): x[2].format(*x[3])
Q = lambda **d: S.juger({**D, **d}, R, U, n); o, m = S.avis(Q(parefeu=False, auto="s", depots=["x.org"]), {}, ["a.desktop"], n); assert [k for k, _, _ in o] == [2, 1], o   # un urgent, un seul « à voir », et rien sur ce qui démarrait déjà
o, m2 = S.avis(Q(parefeu=False, auto="s", depots=["x.org"]), m, ["a.desktop", "vilain.desktop"], n + 3600); assert [t for _, t, _ in o] == ["Un nouveau programme démarre avec ta session : {0}."], o
o, m3 = S.avis(Q(parefeu=False, auto="s", depots=["x.org"]), m2, ["a.desktop", "vilain.desktop"], n + 8 * 86400); assert [k for k, _, _ in o] == [2, 1], o; assert S.avis(Q(), m3, ["a.desktop"], n + 9 * 86400)[0] == []; o, _ = S.avis(Q(parefeu=False), S.avis(Q(), m3, [], n)[1], [], n + 60); assert len(o) == 1   # revenu : on le redit
class F(http.server.BaseHTTPRequestHandler):
    def do_GET(self): vu.append(self.path); self.send_response(200); self.end_headers(); self.wfile.write(b"1E4C9B93F3F0682250B6CF8331B7EE68FD8:9999\r\n0000000000000000000000000000000000A:0\r\n")
    def log_message(self, *a): pass
vu = []; s = http.server.HTTPServer(("127.0.0.1", 0), F); threading.Thread(target=s.serve_forever, daemon=True).start(); os.environ["DJET_FUITES"] = f"http://127.0.0.1:{s.server_port}/r/"; assert S.fuite("password") == 9999 and S.fuite("un mot de passe rare 42") == 0 and vu[0] == "/r/5BAA6", vu
print("sentinelle : contrôles, jugement et avis justes")
