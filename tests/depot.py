#!/usr/bin/python3
"""Le dépôt : ajout, signature, tri des versions, refus d'un paquet ou d'un index modifié."""
import json, os, shutil, subprocess, sys, tempfile
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); T = tempfile.mkdtemp(); D = T + "/depot"; G = T + "/g"; os.makedirs(G, mode=0o700)
for f in ("depot.py",): shutil.copy(f"{R}/{f}", T)
E = {**os.environ, "GNUPGHOME": G}
def sh(*c, ok=True, **k): r = subprocess.run(c, env=E, capture_output=True, text=True, **k); assert not ok or r.returncode == 0, r.stderr; return r
sh("gpg", "--batch", "--passphrase", "", "--quick-gen-key", "Essai <a@b.c>", "ed25519", "sign", "never"); E["CLE"] = [l.split(":")[9] for l in sh("gpg", "--list-keys", "--with-colons").stdout.splitlines() if l.startswith("fpr")][0]
os.makedirs(T + "/files"); open(T + "/files/djetos-archive-keyring.gpg", "wb").write(subprocess.run(["gpg", "--export", E["CLE"]], env=E, capture_output=True).stdout)
def deb(v, plus=""):
    p = f"{T}/p"; shutil.rmtree(p, ignore_errors=True); os.makedirs(p + "/DEBIAN"); open(p + "/x", "w").write(v + plus); open(p + "/DEBIAN/control", "w").write(f"Package: djetos\nVersion: {v}\nArchitecture: all\nMaintainer: x <a@b.c>\nDescription: x\n"); f = f"{T}/djetos_{v}_all.deb"; sh("dpkg-deb", "--root-owner-group", "-b", p, f); return f
V = ["12.5", "13.1", "13.2~beta1", "13.2", "13.3"]; json.dump([{"version": v, "titre": v, "notes": {"fr": ["x"]}} for v in V], open(T + "/nouveautes.json", "w")); O = ("python3", T + "/depot.py", D)
sh(*O, "ajouter", "stable", deb("12.5")); sh(*O, "ajouter", "essai", deb("13.2~beta1")); r = [(x["version"], x["canal"]) for x in json.load(open(D + "/nouveautes.json"))]; assert r == [("12.5", "stable"), ("13.2~beta1", "essai")], r
assert sh(*O, "ajouter", "stable", deb("99"), ok=False).returncode, "version inconnue acceptée"
assert sh(*O, "ajouter", "stable", deb("12.5", "autre"), ok=False).returncode, "version publiée remplacée"
for v in ("13.1", "13.2", "13.3"): sh(*O, "ajouter", "stable", deb(v))
P = open(D + "/dists/stable/main/binary-amd64/Packages").read(); assert [l[9:] for l in P.splitlines() if l.startswith("Version: ")] == ["13.3", "13.2", "13.1"], P
assert sorted(os.listdir(D + "/pool")) == ["djetos_13.1_all.deb", "djetos_13.2.beta1_all.deb", "djetos_13.2_all.deb", "djetos_13.3_all.deb"], os.listdir(D + "/pool")
sh(*O, "verifier"); f = D + "/dists/stable/main/binary-amd64/Packages"; t = open(f).read(); open(f, "w").write(t.replace("13.3", "13.4")); assert sh(*O, "verifier", ok=False).returncode, "index modifié accepté"
open(f, "w").write(t); open(D + "/pool/djetos_13.3_all.deb", "ab").write(b"x"); assert sh(*O, "verifier", ok=False).returncode, "paquet modifié accepté"
shutil.rmtree(T); print("dépôt : tout est bon")
