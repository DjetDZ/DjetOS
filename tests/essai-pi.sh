#!/bin/bash
# Contrôle le contenu de l'image Raspberry Pi (aucun vrai Raspberry Pi ici)
set -euo pipefail
F=$1; M=$(mktemp -d); L=$(losetup -fP --show "$F"); trap 'umount "$M" 2>/dev/null; losetup -d "$L"' EXIT; sleep 1
e2fsck -fn "${L}p2"
mount -o ro "${L}p1" "$M"; for f in vmlinuz initrd.img config.txt cmdline.txt start4.elf fixup4.dat bcm2710-rpi-3-b.dtb bcm2711-rpi-4-b.dtb bcm2712-rpi-5-b.dtb overlays/vc4-kms-v3d.dtbo; do [ -s "$M/$f" ] || { echo "MANQUE $f"; exit 1; }; done; umount "$M"
mount -o ro "${L}p2" "$M"; grep -q '^ID=djetos' "$M/usr/lib/os-release"; [ -x "$M/usr/local/bin/djet-accueil" ]; [ -e "$M/usr/share/xsessions/xfce.desktop" ]
chroot "$M" /usr/bin/python3 -c 'import gi; gi.require_version("Gtk","3.0"); from gi.repository import Gtk'
echo "Image Raspberry Pi complète"
