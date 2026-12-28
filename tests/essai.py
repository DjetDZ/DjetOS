#!/usr/bin/python3
"""Démarre l'image DjetOS dans une machine virtuelle et vérifie que le bureau s'affiche.
usage : essai.py IMAGE.iso bios|uefi [secondes]"""
import json, os, shutil, socket, subprocess, sys, tempfile, time
from PIL import Image
iso, mode, limite = sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 600
d = tempfile.mkdtemp()
cmd = ["qemu-system-x86_64", "-m", "4096", "-smp", "2", "-display", "none", "-vga", "std",
       "-qmp", f"unix:{d}/q,server,nowait", "-device", "qemu-xhci",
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
        coin = im.getpixel((w - 8, 40)); barre = im.getpixel((w // 2, h - 6))
        # fond d'écran bleu en haut à droite, barre des tâches gris foncé en bas
        ok = ok + 1 if coin[2] > 120 and coin[0] < 60 and max(barre) < 80 and max(barre) - min(barre) < 25 and min(barre) > 25 else 0
        if ok >= 3:
            print(f"{mode} : bureau affiché en {time.time() - debut:.0f} s"); sys.exit(0)
    print(f"{mode} : le bureau ne s'est pas affiché"); sys.exit(1)
finally:
    vm.kill(); shutil.rmtree(d, ignore_errors=True)
