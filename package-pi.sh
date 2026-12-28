#!/bin/bash
# Image de carte SD pour Raspberry Pi 3, 4 et 5
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"; R=$PWD/rootfs; V=$(cat VERSION); F=DjetOS-$V-RaspberryPi.img
K=$(ls "$R/lib/modules" | grep raspi | sort -V | tail -1)
mkdir -p "$R/boot/firmware/overlays"
printf 'LABEL=djetos-racine / ext4 defaults,noatime 0 1\nLABEL=DJETOS_BOOT /boot/firmware vfat defaults 0 1\n' > "$R/etc/fstab"
# compte de départ : mot de passe à changer dès la première connexion
chroot "$R" useradd -m -s /bin/bash -G adm,sudo,audio,video,plugdev,netdev -c DjetOS djetos
echo 'djetos:djetos' | chroot "$R" chpasswd; chroot "$R" passwd -e djetos
echo djetos-pi > "$R/etc/hostname"; printf '127.0.0.1 localhost\n127.0.1.1 djetos-pi\n' > "$R/etc/hosts"
# premier démarrage : agrandir le système à toute la carte
cat > "$R/usr/local/bin/djet-agrandir" <<'O'
#!/bin/sh
p=$(findmnt -no SOURCE /); d=/dev/$(lsblk -no PKNAME "$p")
growpart "$d" 2; resize2fs "$p"; systemctl disable djet-agrandir.service
O
chmod +x "$R/usr/local/bin/djet-agrandir"
printf '[Unit]\nDescription=Agrandir DjetOS à toute la carte\nAfter=local-fs.target\n[Service]\nType=oneshot\nExecStart=/usr/local/bin/djet-agrandir\n[Install]\nWantedBy=multi-user.target\n' > "$R/etc/systemd/system/djet-agrandir.service"
chroot "$R" systemctl enable djet-agrandir.service
mount -t proc proc "$R/proc"; mount --bind /dev "$R/dev"
chroot "$R" update-initramfs -c -k "$K" || chroot "$R" update-initramfs -u -k "$K"
umount "$R/dev" "$R/proc"
B=$R/boot/firmware
cp "$R/boot/vmlinuz-$K" "$B/vmlinuz"; cp "$R/boot/initrd.img-$K" "$B/initrd.img"
cp -r "$R"/usr/lib/linux-firmware-raspi/* "$B/"
D=$(ls -d "$R/lib/firmware/$K/device-tree" "$R/usr/lib/firmware/$K/device-tree" 2>/dev/null | head -1)
cp "$D"/broadcom/*.dtb "$B/"; cp "$D"/overlays/* "$B/overlays/"
echo 'root=LABEL=djetos-racine rootfstype=ext4 rootwait fixrtc console=serial0,115200 console=tty1 quiet' > "$B/cmdline.txt"
cat > "$B/config.txt" <<'O'
[all]
arm_64bit=1
kernel=vmlinuz
initramfs initrd.img followkernel
cmdline=cmdline.txt
dtparam=audio=on
dtparam=i2c_arm=on
dtparam=spi=on
disable_overscan=1
dtoverlay=vc4-kms-v3d
[pi4]
max_framebuffers=2
arm_boost=1
O
: > "$R/etc/machine-id"
T=$(( $(du -sm --exclude="$B" "$R" | cut -f1) * 115 / 100 + 600 ))
rm -f "$F"; truncate -s $((T + 520))M "$F"
printf 'label: dos\nstart=1MiB, size=512MiB, type=c, bootable\nstart=513MiB, type=83\n' | sfdisk -q "$F"
truncate -s 512M p1.img; mkfs.vfat -n DJETOS_BOOT p1.img >/dev/null; mcopy -s -i p1.img "$B"/* ::/
dd if=p1.img of="$F" bs=1M seek=1 conv=notrunc status=none; rm p1.img; rm -rf "$B"/*
mkfs.ext4 -q -L djetos-racine -E offset=$((513*1048576)) -d "$R" "$F" $((T))M
sfdisk -l "$F"
