#!/bin/bash
# Contrôle le contenu de l'image Raspberry Pi (aucun vrai Raspberry Pi ici)
set -euo pipefail
F=$1; M=$(mktemp -d); L=$(losetup -fP --show "$F"); trap 'umount "$M" 2>/dev/null; losetup -d "$L"' EXIT; sleep 1
e2fsck -fn "${L}p2"
mount -o ro "${L}p1" "$M"; for f in vmlinuz initrd.img config.txt cmdline.txt start4.elf fixup4.dat bcm2710-rpi-3-b.dtb bcm2711-rpi-4-b.dtb bcm2712-rpi-5-b.dtb overlays/vc4-kms-v3d.dtbo; do [ -s "$M/$f" ] || { echo "MANQUE $f"; exit 1; }; done; umount "$M"
mount -o ro "${L}p2" "$M"; grep -q '^ID=djetos' "$M/usr/lib/os-release"; [ -x "$M/usr/local/bin/djet-accueil" ]; [ -e "$M/usr/share/xsessions/xfce.desktop" ]
chroot "$M" /usr/bin/python3 -c 'import gi; gi.require_version("Gtk","3.0"); from gi.repository import Gtk'
echo "Image Raspberry Pi complète"

# démarrage dans un Raspberry Pi 3 émulé (le Pi 4 et le Pi 5 ne s'émulent pas complètement)
umount "$M"; T=$(mktemp -d); mount -o ro "${L}p1" "$M"
zcat "$M/vmlinuz" > "$T/noyau" 2>/dev/null || cp "$M/vmlinuz" "$T/noyau"
cp "$M/initrd.img" "$T/"; cp "$M/bcm2710-rpi-3-b.dtb" "$T/"; umount "$M"
cp --sparse=always "$F" "$T/sd.img"; truncate -s 16G "$T/sd.img"
timeout 1200 qemu-system-aarch64 -M raspi3b -m 1G -display none -no-reboot -kernel "$T/noyau" -initrd "$T/initrd.img" -dtb "$T/bcm2710-rpi-3-b.dtb" \
  -drive file="$T/sd.img",format=raw,if=sd -serial file:"$T/s0" -serial file:"$T/s1" \
  -append "root=LABEL=djetos-racine rootfstype=ext4 rootwait console=ttyS1,115200 console=ttyAMA0,115200 systemd.show_status=1 dwc_otg.fiq_fsm_enable=0" &
Q=$!
for i in $(seq 1 115); do sleep 10; grep -qa "login:" "$T"/s0 "$T"/s1 2>/dev/null && break; kill -0 $Q 2>/dev/null || break; done
kill $Q 2>/dev/null || true; cat "$T"/s0 "$T"/s1 > essai-pi.txt; tail -c 1500 essai-pi.txt
grep -qa "login:" essai-pi.txt && echo "Raspberry Pi 3 émulé : DjetOS démarre" || { echo "Raspberry Pi 3 émulé : pas de démarrage complet"; exit 3; }
