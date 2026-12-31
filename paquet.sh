#!/bin/bash
# Paquet « djetos » : tous les outils et l'identité, pour les mises à jour sans réinstallation
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"; R=$PWD/rootfs; V=$(sed 's/-/~/' VERSION); P=$(mktemp -d); mkdir "$P/DEBIAN"; chmod 755 "$P"
cp VERSION "$R/usr/share/djetos/version"
(cd "$R"; for f in usr/local/bin/djet-* usr/share/djetos usr/share/keyrings/djetos-archive-keyring.gpg usr/share/polkit-1/actions/org.djetos.* usr/share/applications/djet-*.desktop usr/local/share/applications/*.desktop etc/xdg/autostart/djet*.desktop etc/xdg/mimeapps.list usr/share/mime/packages/djetos-*.xml etc/apt/apt.conf.d/52djetos usr/share/python-apt/templates/DjetOS.* \
  etc/systemd/system/djet-*.service etc/systemd/system/djet-*.timer usr/share/pam-configs/djetos-famille usr/share/xsessions/djetos-grand-ecran.desktop usr/share/wayland-sessions/djetos-envol.desktop usr/share/locale-langpack/*/LC_MESSAGES/gtklock.mo usr/share/xfce4/backdrops/xubuntu-wallpaper.png etc/systemd/system/apt-daily-upgrade.service.d/djetos.conf etc/systemd/user/djet-* etc/systemd/system/systemd-user-sessions.service etc/systemd/system/gpu-manager.service.d/djetos.conf etc/xdg/xdg-xfce/autostart/*.desktop etc/xdg/xdg-xfce/Thunar/uca.xml etc/apparmor.d/djetos-bulle etc/apparmor.d/djetos-appimage etc/udev/rules.d/90-djetos-bluetooth.rules etc/default/grub.d/50-djetos.cfg usr/share/glib-2.0/schemas/95_djetos.gschema.override usr/share/themes/DjetOS-Sombre usr/share/themes/DjetOS-Clair \
  usr/share/fonts/djetos usr/share/themes/DjetOS-Sombre usr/share/themes/DjetOS-Clair usr/share/icons/hicolor/scalable/apps/djet-*.svg usr/share/plymouth/themes/djetos etc/grub.d/06_djetos etc/lightdm/lightdm.conf.d/50-djetos.conf etc/lightdm/lightdm-gtk-greeter.conf.d/50-djetos.conf; do
  case $f in *djet-agrandir*) continue ;; esac; [ -e "$f" ] && cp -a --parents "$f" "$P/"; done; true)
find "$P" -name __pycache__ -prune -exec rm -rf {} +
cat > "$P/DEBIAN/control" <<O
Package: djetos
Version: $V
Architecture: all
Maintainer: DjetOS <DjetDZ@users.noreply.github.com>
Section: misc
Priority: optional
Depends: $(tr '\n' ' ' < dependances.txt | sed 's/ *$//; s/ /, /g')
Recommends: xfce-polkit, wsdd, gnome-font-viewer, transmission-gtk, libfuse2t64, printer-driver-escpr, rtkit, libmtp-runtime, usbmuxd, system-config-printer-udev, cups-pk-helper, avahi-utils, ppp, gstreamer1.0-gl, gstreamer1.0-x, systemd-hwe-hwdb, x11vnc, gir1.2-gtk-vnc-2.0, magic-wormhole, restic, ffmpeg, evolution, gir1.2-ecal-2.0, gir1.2-ebook-1.2, gir1.2-edataserver-1.2, syncthing, tesseract-ocr, gocryptfs, xserver-xephyr, matchbox-window-manager
Homepage: https://github.com/DjetDZ/DjetOS
Description: Outils et identité de DjetOS
 Assistant d'accueil, La voix, sauvegarde, réparation, thèmes.
O
cat > "$P/DEBIAN/postinst" <<'O'
#!/bin/sh
set -e
[ "$1" = configure ] || exit 0
V=$(cat /usr/share/djetos/version)
[ -w /usr/lib/os-release ] && sed -i "s/^PRETTY_NAME=.*/PRETTY_NAME=\"DjetOS $V\"/; s/^VERSION_ID=.*/VERSION_ID=\"$V\"/" /usr/lib/os-release
printf 'DjetOS %s \\n \\l\n' "$V" > /etc/issue
command -v pam-auth-update >/dev/null && pam-auth-update --package || true
for u in /etc/systemd/system/djet-*.service /etc/systemd/system/djet-*.timer; do grep -q "^\\[Install\\]" "$u" || continue; systemctl enable "$(basename "$u")" >/dev/null 2>&1 || true; done
djet-vitesse systeme || true
/usr/local/bin/djet-maj --depot || true
mkdir -p /var/lib/djetos; H=/var/lib/djetos/histoire
[ -e $H ] || [ -z "$2" ] || printf '%s\t%s\n' "$(stat -c %Y /var/lib/djetos-premier 2>/dev/null || date +%s)" "$2" > $H
[ "$(tail -n1 $H 2>/dev/null | cut -f2)" = "$V" ] || printf '%s\t%s\n' "$(date +%s)" "$V" >> $H
[ -e /sys/kernel/security/apparmor ] && apparmor_parser -r /etc/apparmor.d/djetos-bulle /etc/apparmor.d/djetos-appimage 2>/dev/null || true
if [ -n "$2" ] && dpkg --compare-versions "$2" lt 18.5.11 && command -v ufw >/dev/null; then          # voir les PC Windows du réseau de la maison
  for n in 10.0.0.0/8 172.16.0.0/12 192.168.0.0/16; do ufw allow proto udp from $n to any port 3702 >/dev/null 2>&1 || true; ufw allow proto udp from $n port 3702 to any port 32768:60999 >/dev/null 2>&1 || true; done
fi
mkdir -p /etc/systemd/user/default.target.wants; ln -sf ../djet-nuee.service /etc/systemd/user/default.target.wants/
for t in /etc/systemd/user/djet-*.timer; do mkdir -p /etc/systemd/user/timers.target.wants; ln -sf "../$(basename "$t")" /etc/systemd/user/timers.target.wants/; done
if [ -d /run/systemd/system ]; then
  systemctl daemon-reload || true
  for u in /etc/systemd/system/djet-*.timer; do systemctl start "$(basename "$u")" || true; done
fi
for f in xfce-wayland labwc; do g=/usr/share/wayland-sessions/$f.desktop; dpkg-divert --quiet --local --rename --divert $g.djetos-orig --add $g || true; done      # L'envol remplace ces sessions-là
# nos modules préparés d'avance : sans cela, Python les relit et les traduit à chaque ouverture d'un outil
python3 -m compileall -q -f /usr/share/djetos >/dev/null 2>&1 || true
command -v update-desktop-database >/dev/null && update-desktop-database -q || true
# le menu de démarrage lit son thème dans /boot, seul endroit qu'il voit quand le disque est chiffré
[ ! -d /boot/grub ] || [ "$(dpkg --print-architecture)" = arm64 ] || { mkdir -p /boot/grub/themes/djetos; cp /usr/share/djetos/grub/* /boot/grub/themes/djetos/; }
command -v fc-cache >/dev/null && fc-cache /usr/share/fonts/djetos || true
# l'écran de démarrage n'est refait que s'il a changé
E=$(cat /usr/share/plymouth/themes/djetos/* /usr/share/djetos/grub/* 2>/dev/null | md5sum); mkdir -p /var/lib/djetos
if [ -n "$2" ] && [ "$E" != "$(cat /var/lib/djetos/demarrage 2>/dev/null)" ]; then
  command -v update-initramfs >/dev/null && update-initramfs -u || true
  [ -e /boot/grub/grub.cfg ] && update-grub || true
elif [ -n "$2" ] && dpkg --compare-versions "$2" lt 7.1 && [ -e /boot/grub/grub.cfg ]; then update-grub || true
fi
echo "$E" > /var/lib/djetos/demarrage
O
printf '#!/bin/sh\n[ "$1" = remove ] && find /usr/share/djetos -name "*.pyc" -delete\nexit 0\n' > "$P/DEBIAN/prerm"; chmod 755 "$P/DEBIAN/postinst" "$P/DEBIAN/prerm"; rm -f djetos_*_all.deb; dpkg-deb --root-owner-group -Zxz -b "$P" "djetos_${V}_all.deb"; rm -rf "$P"
