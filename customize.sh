#!/bin/bash
# Étapes 0.2 à 0.5 : corrections, identité, logiciels, installateur
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
R=$PWD/rootfs
cp /etc/resolv.conf "$R/etc/resolv.conf.build"; rm -f "$R/etc/resolv.conf"; mv "$R/etc/resolv.conf.build" "$R/etc/resolv.conf"
env | grep -i '^https\?_proxy=' | sed 's/^/export /' > "$R/tmp/proxy.sh" || true
mount -t proc proc "$R/proc"; mount -t sysfs sys "$R/sys"; mount --bind /dev "$R/dev"; mount --bind /dev/pts "$R/dev/pts"
trap 'umount -l "$R/dev/pts" "$R/dev" "$R/sys" "$R/proc" 2>/dev/null || true' EXIT
printf '#!/bin/sh\nexit 101\n' > "$R/usr/sbin/policy-rc.d"; chmod +x "$R/usr/sbin/policy-rc.d"
chroot "$R" bash -euo pipefail <<'C'
. /tmp/proxy.sh
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends \
  libreoffice-writer libreoffice-calc libreoffice-impress libreoffice-gtk3 libreoffice-l10n-fr \
  vlc vlc-plugin-base atril file-roller xfce4-screenshooter \
  gnome-software gnome-software-plugin-flatpak flatpak packagekit appstream ca-certificates \
  plymouth plymouth-themes \
  calamares qml-module-qtquick2 qml-module-qtquick-controls2 qml-module-qtquick-layouts qml-module-qtquick-window2 \
  grub-pc-bin grub-efi-amd64-bin grub2-common grub-common efibootmgr parted dosfstools e2fsprogs rsync squashfs-tools \
  librsvg2-common xfce4-pulseaudio-plugin pulseaudio-utils vlc-l10n \
  wpasupplicant bluez blueman policykit-1-gnome pkexec xfce4-power-manager power-profiles-daemon xfce4-screensaver xfce4-notifyd \
  gvfs gvfs-backends gvfs-fuse udisks2 xdg-user-dirs xdg-user-dirs-gtk xdg-desktop-portal-gtk ntfs-3g exfatprogs \
  systemd-timesyncd unattended-upgrades cron ufw apparmor zram-tools at-spi2-core dbus-x11 curl fonts-noto-color-emoji \
  mesa-vulkan-drivers gstreamer1.0-libav gstreamer1.0-plugins-good cups system-config-printer \
  python3-gi gir1.2-gtk-3.0 timeshift gamemode mangohud \
  shim-signed grub-efi-amd64-signed mokutil \
  firmware-sof-signed alsa-ucm-conf zstd
# noyau récent pour les PC récents
if ! dpkg -s linux-image-generic-hwe-24.04 >/dev/null 2>&1; then
  apt-get install -y --no-install-recommends linux-image-generic-hwe-24.04
fi
apt-get purge -y linux-image-generic 'linux-image-6.8*' 'linux-modules-6.8*' 'linux-modules-extra-6.8*' ubuntu-wallpapers ubuntu-wallpapers-noble || true
apt-get -y full-upgrade
apt-get -y autoremove --purge
systemctl enable systemd-timesyncd bluetooth cups unattended-upgrades || true
C
sed -i 's/^ENABLED=.*/ENABLED=yes/' "$R/etc/ufw/ufw.conf"
printf 'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";\n' > "$R/etc/apt/apt.conf.d/20auto-upgrades"
printf 'ALGO=zstd\nPERCENT=50\n' > "$R/etc/default/zramswap"

# --- 2.0 assistant, mode jeu, retour arrière ---
install -m755 files/djet-admin files/djet-jeu files/djet-accueil files/djet-live "$R/usr/local/bin/"
install -m644 files/org.djetos.admin.policy "$R/usr/share/polkit-1/actions/"
mkdir -p "$R/usr/share/applications" "$R/etc/xdg/autostart"
printf '[Desktop Entry]\nType=Application\nName=Bienvenue dans DjetOS\nComment=Logiciels, mode jeu, sauvegarde\nExec=/usr/local/bin/djet-accueil\nIcon=/usr/share/djetos/logo.png\nCategories=Settings;System;\n' > "$R/usr/share/applications/djet-accueil.desktop"
printf '[Desktop Entry]\nType=Application\nName=Autorisations\nExec=/usr/lib/policykit-1-gnome/polkit-gnome-authentication-agent-1\nOnlyShowIn=XFCE;\n' > "$R/etc/xdg/autostart/djet-polkit.desktop"
printf '[Unit]\nDescription=Session live DjetOS\nConditionKernelCommandLine=boot=casper\nBefore=display-manager.service lightdm.service\n[Service]\nType=oneshot\nExecStart=/usr/local/bin/djet-live\n[Install]\nWantedBy=multi-user.target graphical.target\n' > "$R/etc/systemd/system/djet-live.service"
chroot "$R" systemctl enable djet-live.service
mkdir -p "$R/etc/lightdm/lightdm.conf.d"; printf '[Seat:*]\nuser-session=xfce\n' > "$R/etc/lightdm/lightdm.conf.d/50-djetos.conf"
sed -i 's/USERNAME="samy"/USERNAME="djetos"/; s/USERFULLNAME="Samy"/USERFULLNAME="DjetOS"/' "$R/etc/casper.conf"
# le nom DjetOS survit aux mises à jour
grep -q os-release.djetos-orig "$R/var/lib/dpkg/diversions" || chroot "$R" bash -c 'for f in /etc/os-release /usr/lib/os-release; do dpkg-divert --local --rename --divert $f.djetos-orig --add $f; done'
rm -f "$R/etc/os-release" "$R/usr/lib/os-release"
cat > "$R/usr/lib/os-release" <<'O'
NAME="DjetOS"
PRETTY_NAME="DjetOS 1.0"
ID=djetos
ID_LIKE="ubuntu debian"
VERSION_ID="1.0"
VERSION_CODENAME=noble
UBUNTU_CODENAME=noble
O
ln -s ../usr/lib/os-release "$R/etc/os-release"
printf 'DjetOS 1.0 \\n \\l\n' > "$R/etc/issue"

# --- 0.2 corrections ---
mkdir -p "$R/etc/NetworkManager/conf.d" "$R/etc/netplan"
: > "$R/etc/NetworkManager/conf.d/10-globally-managed-devices.conf"
printf 'network:\n  version: 2\n  renderer: NetworkManager\n' > "$R/etc/netplan/01-network-manager-all.yaml"
chmod 600 "$R/etc/netplan/01-network-manager-all.yaml"

# volume dans la barre
P="$R/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml"
grep -q pulseaudio "$P" || sed -i 's|<value type="int" value="4"/><value type="int" value="5"/>|<value type="int" value="4"/><value type="int" value="6"/><value type="int" value="5"/>|; s|<property name="plugin-5" type="string" value="clock"/>|<property name="plugin-5" type="string" value="clock"/>\n<property name="plugin-6" type="string" value="pulseaudio"/>|' "$P"

# --- 0.3 identité ---
B="$R/usr/share/djetos"; mkdir -p "$B"
python3 -I - "$B" <<'P'
import sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
out=sys.argv[1]; F="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
def logo(s):
    im=Image.new("RGBA",(s*4,s*4),(0,0,0,0)); d=ImageDraw.Draw(im); n=s*4
    d.ellipse((0,0,n-1,n-1),fill=(34,211,238,255))
    d.ellipse((n*.07,n*.07,n*.93,n*.93),fill=(16,20,48,255))
    d.text((n/2,n/2),"D",font=ImageFont.truetype(F,int(n*.6)),fill="white",anchor="mm")
    d.ellipse((n*.74,n*.10,n*.90,n*.26),fill=(244,114,182,255))
    return im.resize((s,s),Image.LANCZOS)
logo(256).save(out+"/logo.png")
W,H=1920,1080
im=Image.new("RGB",(W,H)); d=ImageDraw.Draw(im)
for y in range(H):
    t=y/H; d.line([(0,y),(W,y)],fill=(int(10+30*t),int(16-4*t),int(42+20*t)))
g=Image.new("RGB",(W,H)); gd=ImageDraw.Draw(g)
gd.ellipse((1200,-400,2300,600),fill=(0,90,130)); gd.ellipse((-500,600,700,1500),fill=(110,25,100))
im=ImageChops.add(im,g.filter(ImageFilter.GaussianBlur(220))); im.save(out+"/connexion.png"); d=ImageDraw.Draw(im)
d.text((W/2,H/2),"DjetOS",font=ImageFont.truetype(F,150),fill=(235,240,255),anchor="mm")
im.save(out+"/wallpaper.png")
P
mkdir -p "$R/etc/lightdm/lightdm-gtk-greeter.conf.d" "$R/etc/xdg/autostart" "$R/usr/local/bin"
cat > "$R/etc/lightdm/lightdm-gtk-greeter.conf.d/50-djetos.conf" <<'O'
[greeter]
background=/usr/share/djetos/connexion.png
theme-name=Arc-Dark
icon-theme-name=Papirus-Dark
indicators=~host;~spacer;~clock;~spacer;~power
O
install -m755 files/djet-session "$R/usr/local/bin/djet-session"
printf '[Desktop Entry]\nType=Application\nName=DjetOS\nExec=/usr/local/bin/djet-session\n' > "$R/etc/xdg/autostart/djetos.desktop"
X="$R/etc/xdg/xfce4/xfconf/xfce-perchannel-xml"
grep -q button-icon "$X/xfce4-panel.xml" || sed -i 's|<property name="plugin-1" type="string" value="whiskermenu"/>|<property name="plugin-1" type="string" value="whiskermenu"><property name="button-icon" type="string" value="/usr/share/djetos/logo.png"/></property>|' "$X/xfce4-panel.xml"
T="$R/usr/share/plymouth/themes/djetos"; mkdir -p "$T"; cp "$B/logo.png" "$T/"
cat > "$T/djetos.plymouth" <<'O'
[Plymouth Theme]
Name=DjetOS
ModuleName=script
[script]
ImageDir=/usr/share/plymouth/themes/djetos
ScriptFile=/usr/share/plymouth/themes/djetos/djetos.script
O
cat > "$T/djetos.script" <<'O'
Window.SetBackgroundTopColor(0.04, 0.06, 0.16);
Window.SetBackgroundBottomColor(0.15, 0.05, 0.23);
logo = Image("logo.png");
s = Sprite(logo);
s.SetX(Window.GetWidth() / 2 - logo.GetWidth() / 2);
s.SetY(Window.GetHeight() / 2 - logo.GetHeight() / 2);
O

# --- 0.5 installateur ---
C="$R/etc/calamares"; mkdir -p "$C/modules" "$C/branding/djetos"
cp "$B/logo.png" "$B/wallpaper.png" "$C/branding/djetos/"
cat > "$C/settings.conf" <<'O'
---
modules-search: [ local, /usr/lib/x86_64-linux-gnu/calamares/modules ]
instances:
- id: djet
  module: shellprocess
  config: shellprocess-djet.conf
sequence:
- show: [ welcome, locale, keyboard, partition, users, summary ]
- exec: [ partition, mount, unpackfs, machineid, fstab, locale, keyboard, localecfg, shellprocess@djet, users, networkcfg, hwclock, grubcfg, bootloader, umount ]
- show: [ finished ]
branding: djetos
prompt-install: true
dont-chroot: false
O
cat > "$C/branding/djetos/branding.desc" <<'O'
---
componentName: djetos
strings:
  productName: DjetOS
  shortProductName: DjetOS
  version: "1.0"
  shortVersion: "1.0"
  versionedName: DjetOS 1.0
  shortVersionedName: DjetOS 1.0
  bootloaderEntryName: DjetOS
images:
  productLogo: logo.png
  productIcon: logo.png
  productWelcome: wallpaper.png
slideshow: show.qml
slideshowAPI: 2
style:
  SidebarBackground: "#101430"
  SidebarText: "#ffffff"
  SidebarBackgroundCurrent: "#22d3ee"
  SidebarTextCurrent: "#101430"
O
cat > "$C/branding/djetos/show.qml" <<'O'
import QtQuick 2.0
import calamares.slideshow 1.0
Presentation {
    Slide { Text { anchors.centerIn: parent; text: "Installation de DjetOS…"; font.pointSize: 20 } }
}
O
cat > "$C/modules/welcome.conf" <<'O'
---
requirements:
  requiredStorage: 10
  requiredRam: 2.0
  check: [ storage, ram, root ]
  required: [ storage, root ]
O
printf -- '---\nregion: "Europe"\nzone: "Paris"\n' > "$C/modules/locale.conf"
cat > "$C/modules/partition.conf" <<'O'
---
efi:
  mountPoint: "/boot/efi"
userSwapChoices: [ none ]
initialPartitioningChoice: none
enableLuksAutomatedPartitioning: false
defaultFileSystemType: "ext4"
partitionLayout:
  - name: "root"
    filesystem: "ext4"
    mountPoint: "/"
    size: 100%
O
cat > "$C/modules/mount.conf" <<'O'
---
extraMounts:
  - { device: proc, fs: proc, mountPoint: /proc }
  - { device: sys, fs: sysfs, mountPoint: /sys }
  - { device: /dev, mountPoint: /dev, options: [ bind ] }
  - { device: tmpfs, fs: tmpfs, mountPoint: /run }
  - { device: /run/udev, mountPoint: /run/udev, options: [ bind ] }
extraMountsEfi:
  - { device: efivarfs, fs: efivarfs, mountPoint: /sys/firmware/efi/efivars }
O
cat > "$C/modules/unpackfs.conf" <<'O'
---
unpack:
  - source: /cdrom/casper/filesystem.squashfs
    sourcefs: squashfs
    destination: ""
O
cat > "$C/modules/users.conf" <<'O'
---
defaultGroups: [ adm, cdrom, sudo, audio, video, plugdev, netdev ]
sudoersGroup: sudo
hostname:
  template: "djetos-pc"
setRootPassword: false
doAutologin: false
passwordRequirements:
  minLength: 6
O
cat > "$C/modules/shellprocess-djet.conf" <<'O'
---
dontChroot: false
timeout: 600
script:
  - "rm -f /etc/skel/Desktop/installer.desktop /etc/resolv.conf"
  - "ln -sf /run/systemd/resolve/stub-resolv.conf /etc/resolv.conf"
  - "DEBIAN_FRONTEND=noninteractive apt-get purge -y casper calamares"
  - "update-initramfs -u"
O
cat > "$C/modules/bootloader.conf" <<'O'
---
efiBootLoader: "grub"
grubInstall: "grub-install"
grubMkconfig: "grub-mkconfig"
grubCfg: "/boot/grub/grub.cfg"
grubProbe: "grub-probe"
efiBootMgr: "efibootmgr"
efiBootloaderId: "ubuntu"   # exigé par le GRUB signé (Secure Boot)
installEFIFallback: false
O
printf -- '---\nrestartNowMode: user-unchecked\nrestartNowCommand: "systemctl reboot"\n' > "$C/modules/finished.conf"
cat > "$R/etc/default/grub" <<'O'
GRUB_DEFAULT=0
GRUB_TIMEOUT=3
GRUB_DISTRIBUTOR="DjetOS"
GRUB_CMDLINE_LINUX_DEFAULT="quiet splash"
GRUB_CMDLINE_LINUX=""
O
mkdir -p "$R/etc/skel/Desktop"
cat > "$R/etc/skel/Desktop/installer.desktop" <<'O'
[Desktop Entry]
Type=Application
Name=Installer DjetOS
Exec=sudo -E calamares
Icon=/usr/share/djetos/logo.png
Terminal=false
O
chmod +x "$R/etc/skel/Desktop/installer.desktop"

chroot "$R" bash -euo pipefail <<'C'
update-alternatives --install /usr/share/plymouth/themes/default.plymouth default.plymouth /usr/share/plymouth/themes/djetos/djetos.plymouth 200
update-alternatives --set default.plymouth /usr/share/plymouth/themes/djetos/djetos.plymouth
update-initramfs -u
apt-get clean
appstreamcli refresh --force || true
C
rm -rf "$R/tmp/"* "$R/usr/sbin/policy-rc.d"
ln -sf /run/systemd/resolve/stub-resolv.conf "$R/etc/resolv.conf"
