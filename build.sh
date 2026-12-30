#!/bin/bash
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
R=$PWD/rootfs; I=$PWD/iso
# VARIANTE : complete (défaut), legere (vieux PC), pi (Raspberry Pi, à lancer sur une machine ARM)
export VARIANTE=${VARIANTE:-complete}
# BASE : resolute (Ubuntu 26.04, défaut) ou noble (Ubuntu 24.04)
export BASE=${BASE:-resolute}; HWE=linux-image-generic; [ $BASE = noble ] && HWE=linux-image-generic-hwe-24.04
OUTILS="grub-pc-bin grub-efi-amd64-bin grub-common"; NOYAU="$HWE casper"; MIROIR=http://archive.ubuntu.com/ubuntu/; SECU=http://security.ubuntu.com/ubuntu/
if [ "$VARIANTE" = pi ]; then OUTILS="fdisk xz-utils"; NOYAU=""; MIROIR=http://ports.ubuntu.com/ubuntu-ports/; SECU=$MIROIR; fi
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y debootstrap squashfs-tools xorriso $OUTILS mtools dosfstools binutils python3-pil python3-numpy libglib2.0-bin libglib2.0-dev-bin fonts-dejavu-core
rm -rf "$R" "$I"; mkdir -p /usr/share/debootstrap/scripts; [ -e /usr/share/debootstrap/scripts/$BASE ] || ln -s gutsy /usr/share/debootstrap/scripts/$BASE
debootstrap --variant=minbase $BASE "$R" $MIROIR
cat > "$R/etc/apt/sources.list.d/ubuntu.sources" <<O
Types: deb
URIs: $MIROIR
Suites: $BASE $BASE-updates $BASE-backports
Components: main universe restricted multiverse
Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg

Types: deb
URIs: $SECU
Suites: $BASE-security
Components: main universe restricted multiverse
Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg
O
rm -f "$R/etc/apt/sources.list"
cp /etc/resolv.conf "$R/etc/resolv.conf"
# proxy du cloud, retiré avant l'empaquetage
env | grep -i '^https\?_proxy=' | sed 's/^/export /' > "$R/tmp/proxy.sh" || true
mount -t proc proc "$R/proc"; mount -t sysfs sys "$R/sys"; mount --bind /dev "$R/dev"; mount --bind /dev/pts "$R/dev/pts"
trap 'umount -l "$R/dev/pts" "$R/dev" "$R/sys" "$R/proc" 2>/dev/null || true' EXIT
printf '#!/bin/sh\nexit 101\n' > "$R/usr/sbin/policy-rc.d"; chmod +x "$R/usr/sbin/policy-rc.d"
chroot "$R" env NOYAU="$NOYAU" bash -euo pipefail <<'C'
. /tmp/proxy.sh
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends $NOYAU initramfs-tools systemd-sysv sudo locales \
  xserver-xorg xinit lightdm lightdm-gtk-greeter xfce4 xfce4-terminal xfce4-whiskermenu-plugin \
  thunar-volman mousepad ristretto epiphany-browser network-manager network-manager-gnome \
  pipewire-audio pavucontrol arc-theme papirus-icon-theme fonts-dejavu language-pack-fr language-pack-gnome-fr
locale-gen fr_FR.UTF-8
update-locale LANG=fr_FR.UTF-8
echo 'XKBLAYOUT="fr"' > /etc/default/keyboard
ln -sf /usr/share/zoneinfo/Europe/Paris /etc/localtime
C
# identité
cat > "$R/etc/os-release" <<'O'
NAME="DjetOS"
PRETTY_NAME="DjetOS 1.0"
ID=djetos
ID_LIKE="ubuntu debian"
VERSION_ID="1.0"
VERSION_CODENAME=noble
UBUNTU_CODENAME=noble
O
sed -i --follow-symlinks "s/=noble/=$BASE/" "$R/etc/os-release"
cat > "$R/etc/casper.conf" <<'O'
export USERNAME="djetos"
export USERFULLNAME="DjetOS"
export HOST="djetos"
export BUILD_SYSTEM="Ubuntu"
export FLAVOUR="DjetOS"
O
# apparence façon Windows : barre unique en bas
X="$R/etc/xdg/xfce4/xfconf/xfce-perchannel-xml"; mkdir -p "$X"
cat > "$X/xsettings.xml" <<'O'
<?xml version="1.0" encoding="UTF-8"?>
<channel name="xsettings" version="1.0"><property name="Net" type="empty">
<property name="ThemeName" type="string" value="Arc-Dark"/>
<property name="IconThemeName" type="string" value="Papirus-Dark"/>
</property></channel>
O
cat > "$X/xfce4-panel.xml" <<'O'
<?xml version="1.0" encoding="UTF-8"?>
<channel name="xfce4-panel" version="1.0">
<property name="configver" type="int" value="2"/>
<property name="panels" type="array"><value type="int" value="1"/>
<property name="panel-1" type="empty">
<property name="position" type="string" value="p=8;x=0;y=0"/>
<property name="length" type="uint" value="100"/>
<property name="position-locked" type="bool" value="true"/>
<property name="size" type="uint" value="40"/>
<property name="plugin-ids" type="array"><value type="int" value="1"/><value type="int" value="2"/><value type="int" value="3"/><value type="int" value="4"/><value type="int" value="5"/></property>
</property></property>
<property name="plugins" type="empty">
<property name="plugin-1" type="string" value="whiskermenu"/>
<property name="plugin-2" type="string" value="tasklist"/>
<property name="plugin-3" type="string" value="separator"><property name="expand" type="bool" value="true"/><property name="style" type="uint" value="0"/></property>
<property name="plugin-4" type="string" value="systray"/>
<property name="plugin-5" type="string" value="clock"/>
</property></channel>
O
chroot "$R" apt-get clean
rm -rf "$R/tmp/"* "$R/usr/sbin/policy-rc.d" "$R/var/lib/apt/lists/"*
: > "$R/etc/machine-id"
ln -sf /run/systemd/resolve/stub-resolv.conf "$R/etc/resolv.conf"
[ "$VARIANTE" = pi ] || chroot "$R" update-initramfs -u
umount -l "$R/dev/pts" "$R/dev" "$R/sys" "$R/proc"
./customize.sh
if [ "$VARIANTE" = pi ]; then ./package-pi.sh; else ./package.sh; fi
