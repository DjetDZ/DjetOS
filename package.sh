#!/bin/bash
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"; R=$PWD/rootfs; I=$PWD/iso; V=$(cat VERSION); [ "${VARIANTE:-complete}" = legere ] && V="$V-legere"
mkdir -p "$I/casper" "$I/boot/grub/themes/djetos" "$I/boot/grub/fonts"; cp "$R"/usr/share/djetos/grub/* "$I/boot/grub/themes/djetos/"; cp "$R/usr/share/grub/unicode.pf2" "$I/boot/grub/fonts/"
rm -f "$I/casper/filesystem.squashfs" DjetOS-$V.iso
cp "$R"/boot/vmlinuz-* "$I/casper/vmlinuz"; cp "$R"/boot/initrd.img-* "$I/casper/initrd"
mksquashfs "$R" "$I/casper/filesystem.squashfs" -comp xz -noappend -no-progress -wildcards -e 'boot/initrd.img-*'      # déjà dans casper/ ; l'installateur fabrique la sienne
cat > "$I/boot/grub/grub.cfg" <<O
set timeout=6
set menu_color_normal=white/black
set menu_color_highlight=white/blue
if loadfont unicode; then
  set gfxmode=auto
  if [ "\$grub_platform" = pc ]; then insmod all_video; fi
  insmod gfxterm
  insmod gfxmenu
  insmod jpeg
  insmod png
  terminal_output gfxterm
  set theme=/boot/grub/themes/djetos/theme.txt
fi
menuentry "DjetOS $V" {
  linux /casper/vmlinuz boot=casper fsck.mode=skip quiet splash ---
  initrd /casper/initrd
}
submenu "Other languages / Otros idiomas / Weitere Sprachen" {
  menuentry "English" { linux /casper/vmlinuz boot=casper fsck.mode=skip locale=en_US.UTF-8 keyboard-configuration/layoutcode=us quiet splash ---
    initrd /casper/initrd }
  menuentry "Español" { linux /casper/vmlinuz boot=casper fsck.mode=skip locale=es_ES.UTF-8 keyboard-configuration/layoutcode=es quiet splash ---
    initrd /casper/initrd }
  menuentry "Arabic / العربية" { linux /casper/vmlinuz boot=casper fsck.mode=skip locale=ar_DZ.UTF-8 keyboard-configuration/layoutcode=ara quiet splash ---
    initrd /casper/initrd }
  menuentry "Deutsch" { linux /casper/vmlinuz boot=casper fsck.mode=skip locale=de_DE.UTF-8 keyboard-configuration/layoutcode=de quiet splash ---
    initrd /casper/initrd }
  menuentry "Italiano" { linux /casper/vmlinuz boot=casper fsck.mode=skip locale=it_IT.UTF-8 keyboard-configuration/layoutcode=it quiet splash ---
    initrd /casper/initrd }
  menuentry "Português" { linux /casper/vmlinuz boot=casper fsck.mode=skip locale=pt_PT.UTF-8 keyboard-configuration/layoutcode=pt quiet splash ---
    initrd /casper/initrd }
  menuentry "Nederlands" { linux /casper/vmlinuz boot=casper fsck.mode=skip locale=nl_NL.UTF-8 keyboard-configuration/layoutcode=us quiet splash ---
    initrd /casper/initrd }
  menuentry "Polski" { linux /casper/vmlinuz boot=casper fsck.mode=skip locale=pl_PL.UTF-8 keyboard-configuration/layoutcode=pl quiet splash ---
    initrd /casper/initrd }
  menuentry "Türkçe" { linux /casper/vmlinuz boot=casper fsck.mode=skip locale=tr_TR.UTF-8 keyboard-configuration/layoutcode=tr quiet splash ---
    initrd /casper/initrd }
}
menuentry "DjetOS $V (mode sans échec)" {
  linux /casper/vmlinuz boot=casper fsck.mode=skip nomodeset ---
  initrd /casper/initrd
}
O
# démarrage : BIOS + UEFI avec Secure Boot (chargeurs signés par Microsoft et Canonical)
mkdir -p "$I/.disk" "$I/EFI/BOOT"; echo "DjetOS $V" > "$I/.disk/info"
cp "$R/usr/lib/shim/shimx64.efi.signed.latest" "$I/EFI/BOOT/BOOTX64.EFI" 2>/dev/null || cp "$R/usr/lib/shim/shimx64.efi.signed" "$I/EFI/BOOT/BOOTX64.EFI"
cp "$R/usr/lib/shim/mmx64.efi" "$I/EFI/BOOT/"
cp "$R/usr/lib/grub/x86_64-efi-signed/gcdx64.efi.signed" "$I/EFI/BOOT/grubx64.efi"
rm -f efi.img; truncate -s 10M efi.img; mkfs.vfat -n DJETOS_EFI efi.img >/dev/null
mmd -i efi.img ::/EFI ::/EFI/BOOT; mcopy -i efi.img "$I"/EFI/BOOT/* ::/EFI/BOOT/
mkdir -p "$I/boot/grub/i386-pc"; cp /usr/lib/grub/i386-pc/*.mod /usr/lib/grub/i386-pc/*.lst "$I/boot/grub/i386-pc/"
grub-mkimage -O i386-pc-eltorito -p /boot/grub -o "$I/boot/grub/bios.img" biosdisk iso9660 part_msdos part_gpt search normal linux configfile
xorriso -as mkisofs -r -J -joliet-long -V DJETOS -o DjetOS-$V.iso \
  --grub2-mbr /usr/lib/grub/i386-pc/boot_hybrid.img --protective-msdos-label -partition_offset 16 \
  -append_partition 2 C12A7328-F81F-11D2-BA4B-00A0C93EC93B efi.img -appended_part_as_gpt \
  -c /boot.catalog -b /boot/grub/bios.img -no-emul-boot -boot-load-size 4 -boot-info-table --grub2-boot-info \
  -eltorito-alt-boot -e --interval:appended_partition_2:all:: -no-emul-boot "$I"
sha256sum DjetOS-$V.iso | tee DjetOS-$V.iso.sha256; ls -lh DjetOS-$V.iso
