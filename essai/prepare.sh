set -ex
sudo apt-get update -qq; sudo apt-get install -y -qq linux-modules-extra-$(uname -r) >/dev/null || true
sudo apt-get install -y -qq --no-install-recommends xvfb xfwm4 dbus-x11 dbus-user-session xclip xdotool imagemagick x11-utils pipewire-pulse libgl1-mesa-dri python3-gi gir1.2-gtk-3.0 acl adwaita-icon-theme x11-xkb-utils >/dev/null
sudo mkdir -p /usr/share/djetos; sudo cp -r files/* /usr/share/djetos/; sudo install -m755 files/djet-passe-mondes files/djet-android files/djet-admin /usr/local/bin/
printf '#!/bin/bash\nexec sudo env PKEXEC_UID=%s "$@"\n' $(id -u) | sudo tee /usr/local/bin/pkexec; sudo chmod 755 /usr/local/bin/pkexec
sudo ufw allow 22/tcp; sudo ufw --force enable; sudo locale-gen fr_FR.UTF-8; sudo timedatectl set-timezone Europe/Paris
sudo cp -r files/theme/DjetOS-Sombre /usr/share/themes/
