#!/bin/bash
# envol_session.sh RACINE : ouvre pour de vrai la session Wayland d'une image, sans écran, avec un compte d'essai
set -u; R=$(readlink -f "$1"); A=$(dirname "$(readlink -f "$0")"); U=essai-envol
mkdir -p "$R/tmp/.X11-unix"; chmod 1777 "$R/tmp" "$R/tmp/.X11-unix"; mount -t proc proc "$R/proc"; mount --bind /dev "$R/dev"; mount --bind /dev/pts "$R/dev/pts"; mount -t tmpfs -o mode=1777 tmpfs "$R/dev/shm"
chroot "$R" useradd -m -s /bin/bash -u 2099 $U; install -d -m700 -o 2099 "$R/run/user/2099"; cp "$A/envol.py" "$R/tmp/envol.py"
timeout 420 chroot --userspec=2099:2099 "$R" env -i HOME=/home/$U USER=$U LOGNAME=$U LANG=fr_FR.UTF-8 PATH=/usr/local/bin:/usr/bin:/bin XDG_RUNTIME_DIR=/run/user/2099 python3 /tmp/envol.py --session; r=$?
[ $r = 0 ] || { tail -40 "$R/run/user/2099/session.log"; tail -20 "$R/home/$U/.config/djetos-envol/journal"; }
[ -z "${VUES:-}" ] || cp "$R/run/user/2099/verrou.png" "$VUES" 2>/dev/null
pkill -9 -u 2099; sleep 1; umount "$R/dev/shm" "$R/dev/pts" "$R/dev" "$R/proc"; chroot "$R" userdel -rf $U 2>/dev/null; rm -rf "$R/tmp/envol.py" "$R/run/user/2099" "$R/tmp/.X11-unix"; exit $r
