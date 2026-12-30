#!/usr/bin/python3
"""Démarre l'image DjetOS dans une machine virtuelle et vérifie que le bureau s'affiche.
usage : essai.py IMAGE.iso bios|uefi [secondes]"""
import json, os, re, shutil, socket, subprocess, sys, tempfile, time
from PIL import Image
iso, mode, limite = sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 600
d = tempfile.mkdtemp()
cmd = ["qemu-system-x86_64", "-m", "4096", "-smp", "2", "-display", "none", "-vga", "std",
       "-qmp", f"unix:{d}/q,server,nowait", "-serial", f"file:{d}/serie", "-device", "qemu-xhci",
       "-drive", f"if=none,id=c,format=raw,readonly=on,file={iso}", "-device", "usb-storage,drive=c,bootindex=1"]
if os.access("/dev/kvm", os.W_OK): cmd += ["-enable-kvm", "-cpu", "host"]
if mode == "uefi":   # Secure Boot activé
    shutil.copy("/usr/share/OVMF/OVMF_VARS_4M.ms.fd", f"{d}/vars")
    cmd += ["-machine", "q35,smm=on", "-global", "driver=cfi.pflash01,property=secure,value=on",
            "-drive", "if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.ms.fd",
            "-drive", f"if=pflash,format=raw,file={d}/vars"]
vm = subprocess.Popen(cmd)
try:
    for _ in range(50):
        if os.path.exists(f"{d}/q"): break
        time.sleep(.2)
    s = socket.socket(socket.AF_UNIX); s.connect(f"{d}/q"); f = s.makefile("rw"); f.readline()
    def q(c, **a):
        f.write(json.dumps({"execute": c, "arguments": a}) + "\n"); f.flush()
        while True:
            r = json.loads(f.readline())
            if "return" in r or "error" in r: return r
    q("qmp_capabilities")
    debut, ok = time.time(), 0
    while time.time() - debut < limite and vm.poll() is None:
        time.sleep(5); q("screendump", filename=f"{d}/s.ppm"); time.sleep(1)
        try: im = Image.open(f"{d}/s.ppm").convert("RGB")
        except Exception: continue
        w, h = im.size
        im.save(f"essai-{mode}.png")
        # la barre du bureau : une bande bleu nuit unie en bas, différente du paysage juste au-dessus (qui change avec l'heure)
        bande = [im.getpixel((int(w * x / 100), h - 8)) for x in range(35, 78, 4)]; dessus = im.getpixel((w // 2, h - 70))
        ok = ok + 1 if all(abs(a - b) <= t for p in bande for a, b, t in zip(p, (25, 28, 54), (10, 11, 14))) and sum(abs(a - b) for a, b in zip(dessus, bande[4])) > 12 else 0
        if ok >= 3:
            print(f"{mode} : bureau affiché en {time.time() - debut:.0f} s")
            while time.time() - debut < limite + 120:   # le système dit lui-même si le réseau et les services vont bien
                b = re.findall(r"DJETOS noms=.*", open(f"{d}/serie", errors="replace").read())
                if b: print(b[0].strip()); sys.exit(0 if "noms=ok" in b[0] and "pannes= " in b[0] else 1)
                time.sleep(3)
            print("pas de bilan reçu"); sys.exit(1)
    print(f"{mode} : le bureau ne s'est pas affiché"); sys.exit(1)
finally:
    vm.kill(); shutil.rmtree(d, ignore_errors=True)
