"""La bouée sur le vrai Internet : deux PC se trouvent par les relais publics, l'un voit l'écran de l'autre.  xvfb-run python3 tests/bouee_reelle.py"""
import json, os, socket, subprocess, sys, threading, time
sys.path.insert(0, "files"); import djet_bouee as B
def lance(role, nom, code, fd=None):
    p = subprocess.Popen([sys.executable, "-W", "ignore", "files/djet_bouee.py", role, nom, code] + ([str(fd)] if fd else []), stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, pass_fds=[fd] if fd else []); p.N = []
    def t():
        for l in p.stdout: print(role, l.strip(), flush=True); p.N.append(json.loads(l))
    threading.Thread(target=t, daemon=True).start(); return p
def attend(p, cle, s=60):
    f = time.time() + s
    while time.time() < f:
        for o in p.N:
            if cle in o: return o
        time.sleep(.1)
    sys.exit(f"rien reçu : {cle}")
def dis(p, **k): p.stdin.write(json.dumps(k) + "\n"); p.stdin.flush()
c = B.nouveau(); a = lance("aide", "Aidé", c); attend(a, "etat"); x, y = socket.socketpair(); y.set_inheritable(True); b = lance("aidant", "Aidant", c, y.fileno()); y.close()
attend(a, "demande"); dis(a, accepte=True); attend(b, "connecte"); x.settimeout(30); v = x.recv(12); assert v == b"RFB 003.008\n", v
dis(b, message="salut"); assert attend(a, "message")["message"] == "salut"; dis(a, fin=True); assert attend(b, "fin")["fin"] == "autre"; print("bouée réelle : reliés par les relais publics, écran reçu")
