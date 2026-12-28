#!/bin/bash
# Contrôle le contenu de l'image Raspberry Pi (aucun vrai Raspberry Pi ici)
set -euo pipefail
F=$1; M=$(mktemp -d); L=$(losetup -fP --show "$F"); trap 'umount "$M" 2>/dev/null || true; losetup -d "$L" || true' EXIT; sleep 1
e2fsck -fn "${L}p2"
mount -o ro "${L}p1" "$M"; for f in vmlinuz initrd.img config.txt cmdline.txt start4.elf fixup4.dat bcm2710-rpi-3-b.dtb bcm2711-rpi-4-b.dtb bcm2712-rpi-5-b.dtb overlays/vc4-kms-v3d.dtbo; do [ -s "$M/$f" ] || { echo "MANQUE $f"; exit 1; }; done; umount "$M"
mount -o ro "${L}p2" "$M"; grep -q '^ID=djetos' "$M/usr/lib/os-release"; [ -x "$M/usr/local/bin/djet-accueil" ]; [ -e "$M/usr/share/xsessions/xfce.desktop" ]
chroot "$M" /usr/bin/python3 -c 'import gi; gi.require_version("Gtk","3.0"); from gi.repository import Gtk'
echo "Image Raspberry Pi complète"

# Démarrage du système sur un ordinateur ARM virtuel, avec un noyau standard : le noyau du Raspberry Pi
# se fige dans l'émulateur, avec ou sans DjetOS. Le démarrage sur la vraie carte reste donc à essayer.
umount "$M"; T=$(mktemp -d); cp --sparse=always "$F" "$T/sd.img"
(cd "$T" && n=$(apt-cache depends linux-image-generic | grep -oE 'linux-image-[0-9][^ ]*-generic' | head -1) && apt-get download "$n" >/dev/null && dpkg -x "$n"*.deb x && (zcat x/boot/vmlinuz-* > noyau 2>/dev/null || cp x/boot/vmlinuz-* noyau))
L2=$(losetup -fP --show "$T/sd.img"); sleep 1; mount "${L2}p2" "$M"; sed -i '/boot.firmware/d' "$M/etc/fstab"; umount "$M"; losetup -d "$L2"
timeout 1500 qemu-system-aarch64 -M virt -cpu cortex-a72 -smp 2 -m 2G -display none -kernel "$T/noyau" \
  -drive file="$T/sd.img",format=raw,if=virtio -device virtio-gpu-pci -serial file:"$T/s0" \
  -append "root=/dev/vda2 rw console=ttyAMA0 systemd.show_status=1" &
Q=$!
for i in $(seq 1 145); do sleep 10; grep -qa "login:" "$T/s0" 2>/dev/null && { sleep 90; break; }; kill -0 $Q 2>/dev/null || break; done
kill $Q 2>/dev/null || true; cp "$T/s0" essai-pi.txt; tail -c 2500 essai-pi.txt
grep -qa "login:" essai-pi.txt || { echo "ARM virtuel : pas de démarrage complet"; exit 3; }
grep -qaE "(Started|Finished|Reached target).*(lightdm|graphical)" essai-pi.txt && echo "ARM virtuel : DjetOS démarre jusqu'à l'écran de connexion" || echo "ARM virtuel : DjetOS démarre, écran de connexion non vu"
