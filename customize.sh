#!/bin/bash
# Étapes 0.2 à 0.5 : corrections, identité, logiciels, installateur
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
R=$PWD/rootfs
V=$(cat VERSION)
VARIANTE=${VARIANTE:-complete}; BASE=$(sed -n 's/^VERSION_CODENAME=//p' rootfs/usr/lib/os-release rootfs/etc/os-release | head -1)
cp /etc/resolv.conf "$R/etc/resolv.conf.build"; rm -f "$R/etc/resolv.conf"; mv "$R/etc/resolv.conf.build" "$R/etc/resolv.conf"
env | grep -i '^https\?_proxy=' | sed 's/^/export /' > "$R/tmp/proxy.sh" || true
mount -t proc proc "$R/proc"; mount -t sysfs sys "$R/sys"; mount --bind /dev "$R/dev"; mount --bind /dev/pts "$R/dev/pts"
trap 'umount -l "$R/dev/pts" "$R/dev" "$R/sys" "$R/proc" 2>/dev/null || true' EXIT
printf '#!/bin/sh\nexit 101\n' > "$R/usr/sbin/policy-rc.d"; chmod +x "$R/usr/sbin/policy-rc.d"
# matériel de centres de données ou de téléphones : jamais dans un PC
EXCLUS="mellanox mrvl/prestera qed netronome liquidio dpaa2 cxgb4 bnx2x qcom intel/qat intel/ice ath11k/IPQ* ath11k/QCN* ath12k/QCN* ath12k/IPQ* ath11k/WCN6750 ath10k/WCN3990"
[ "$VARIANTE" = legere ] && EXCLUS="$EXCLUS nvidia/tu* nvidia/ga* nvidia/ad* nvidia/gb* nvidia/gh* intel/vsc intel/ipu intel/avs intel/vpu ath12k"
[ "$VARIANTE" = pi ] && EXCLUS="$EXCLUS nvidia amdgpu radeon i915 xe intel"
: > "$R/etc/dpkg/dpkg.cfg.d/djetos"
for e in $EXCLUS; do echo "path-exclude=/usr/lib/firmware/$e/*" >> "$R/etc/dpkg/dpkg.cfg.d/djetos"; rm -rf "$R"/usr/lib/firmware/$e; done
# en double : la carte NVIDIA prend la version 570, et l'écriture chinoise à empattements ne sert qu'à l'imprimerie (l'autre reste)
while read -r e; do echo "path-exclude=$e" >> "$R/etc/dpkg/dpkg.cfg.d/djetos"; rm -f "$R"$e; done <<'O'
/usr/lib/firmware/nvidia/*/gsp/gsp-535.*
/usr/share/fonts/opentype/noto/NotoSerifCJK-*
O
# ce que rien n'ouvre : aides de Gnome sans leur lecteur, historiques des paquets (les licences restent), dictionnaires d'un moteur web absent, formules de MathJax (nos livres ne s'en servent pas)
for e in help help-langpack hunspell-bdic javascript/mathjax doc; do echo "path-exclude=/usr/share/$e/*" >> "$R/etc/dpkg/dpkg.cfg.d/djetos"; [ $e = doc ] || find "$R/usr/share/$e" -mindepth 1 -delete 2>/dev/null || true; done
echo "path-include=/usr/share/doc/*/copyright" >> "$R/etc/dpkg/dpkg.cfg.d/djetos"; find "$R/usr/share/doc" -mindepth 2 \( -type f -o -type l \) ! -name copyright -delete 2>/dev/null || true
# gestes à trois et quatre doigts sur le pavé tactile : Ubuntu 26.04 ne fournit plus Touchégg, son auteur si (GPL-3)
if [ "$VARIANTE" != pi ] && [ "$BASE" != noble ]; then
  T=touchegg_2.0.18_amd64.deb; mkdir -p cache; [ -e "cache/$T" ] || curl -fsSL --retry 3 -o "cache/$T" "https://github.com/JoseExposito/touchegg/releases/download/2.0.18/$T"
  echo "8e76be8b3bcbd62f0710b8686d896aa9abe22de3a81ab8c4013799ca8522ab5c  cache/$T" | sha256sum -c --quiet && cp "cache/$T" "$R/tmp/touchegg.deb"
fi
chroot "$R" env VARIANTE="$VARIANTE" BASE="$BASE" bash -euo pipefail <<'C'
. /tmp/proxy.sh
export DEBIAN_FRONTEND=noninteractive
rm -f /etc/apt/sources.list.d/djetos.sources   # remis à la fin, avec le paquet
apt-get update
LOURD="libreoffice-writer libreoffice-calc libreoffice-impress libreoffice-gtk3 libreoffice-l10n-fr gnome-software gnome-software-plugin-flatpak flatpak kdeconnect orca onboard mangohud gamemode mesa-vulkan-drivers"
[ "$VARIANTE" = legere ] && LOURD="abiword gnumeric synaptic"
# spice-vdagent : quand DjetOS est lui-même dans une machine virtuelle, l'écran et le copier-coller suivent
# quotidien : imprimantes et scanners sans pilote, aperçus, archives, disques, vidéo accélérée
QUOTIDIEN="alsa-utils xcape spice-vdagent alsa-topology-conf avahi-daemon libnss-mdns ipp-usb cups-browsed sane-utils sane-airscan powermgmt-base earlyoom smartmontools tumbler thunar-archive-plugin 7zip unzip xfce4-taskmanager xfce4-clipman-plugin gnome-disk-utility gnome-calculator catfish plocate bash-completion nano less man-db dnsmasq-base nftables va-driver-all mesa-vulkan-drivers iio-sensor-proxy usb-modeswitch modemmanager mobile-broadband-provider-info hunspell-fr network-manager-openvpn-gnome smbclient"
[ "$VARIANTE" != pi ] && QUOTIDIEN="$QUOTIDIEN thermald fwupd bolt fprintd libpam-fprintd"
if [ "$VARIANTE" != legere ]; then QUOTIDIEN="$QUOTIDIEN ffmpeg restic steam-devices x11-utils xclip gstreamer1.0-gtk3 evolution gir1.2-ecal-2.0 gir1.2-ebook-1.2 gir1.2-ebookcontacts-1.2 gir1.2-edataserver-1.2 syncthing tesseract-ocr tesseract-ocr-fra tesseract-ocr-eng tesseract-ocr-spa tesseract-ocr-ara $(for c in deu ita por nld pol tur; do printf "tesseract-ocr-%s " $c; done) $(for c in de it pt nl pl tr; do printf "libreoffice-l10n-%s " $c; done) hunspell-de-de hunspell-it hunspell-pt-pt hunspell-nl hunspell-pl hunspell-tr xdotool gocryptfs xserver-xephyr matchbox-window-manager printer-driver-gutenprint printer-driver-splix printer-driver-brlaser hplip simple-scan heif-gdk-pixbuf libheif-plugin-libde265 webp-pixbuf-loader tumbler-plugins-extra ffmpegthumbnailer fonts-noto-core fonts-noto-cjk fonts-liberation gparted hunspell-es hunspell-ar libreoffice-l10n-es libreoffice-l10n-ar libreoffice-l10n-en-gb nvidia-prime switcheroo-control python3-numpy"; fi
[ "$VARIANTE" = pi ] && QUOTIDIEN=${QUOTIDIEN/ nvidia-prime switcheroo-control/}
PC="btrfs-progs plymouth plymouth-themes calamares qml-module-qtquick2 qml-module-qtquick-controls2 qml-module-qtquick-layouts qml-module-qtquick-window2 grub-pc-bin grub-efi-amd64-bin grub2-common grub-common efibootmgr shim-signed grub-efi-amd64-signed mokutil firmware-sof-signed os-prober cryptsetup cryptsetup-initramfs timeshift"
[ "$VARIANTE" = pi ] && PC="linux-raspi linux-firmware-raspi flash-kernel cloud-guest-utils"
# conseillés par d'autres paquets, donc absents d'une image construite sans les « recommandés » : son sans craquement (rtkit), téléphones en USB, imprimantes, clés 4G et ADSL, vidéos du navigateur, BIOS, réglages des portables, équations
OUBLIS="rtkit libmtp-runtime usbmuxd system-config-printer-udev cups-pk-helper avahi-utils ppp gstreamer1.0-gl gstreamer1.0-x systemd-hwe-hwdb linux-sysctl-defaults qt6-wayland libfuse2t64 printer-driver-escpr foomatic-db-compressed-ppds openprinting-ppds pipewire-libcamera libcamera-ipa wsdd gnome-font-viewer transmission-gtk"
[ "$VARIANTE" = pi ] || OUBLIS="$OUBLIS fwupd-signed"; [ "$VARIANTE" = legere ] || OUBLIS="$OUBLIS libreoffice-math"
LANGUES=$(for c in es ar de it pt nl pl tr; do printf "language-pack-%s language-pack-gnome-%s " $c $c; done)
VOL=""; [ "$BASE" = noble ] || VOL="labwc xfce-polkit xwayland grim slurp wl-clipboard wtype wlr-randr gtklock swayidle wf-recorder wayvnc xdg-desktop-portal-wlr gir1.2-gtklayershell-0.1 python3-pywayland gir1.2-ayatanaappindicator3-0.1"          # L'envol
TOUT="$LOURD $PC $QUOTIDIEN $OUBLIS $LANGUES $VOL gir1.2-gstreamer-1.0 gstreamer1.0-plugins-good gstreamer1.0-plugins-bad gstreamer1.0-libav python3-mutagen gir1.2-webkit2-4.1 python3-libzim libarchive-tools x11vnc gir1.2-gtk-vnc-2.0 magic-wormhole    vlc vlc-plugin-base atril file-roller xfce4-screenshooter    packagekit appstream ca-certificates    parted dosfstools e2fsprogs rsync squashfs-tools    librsvg2-common xfce4-pulseaudio-plugin pulseaudio-utils vlc-l10n    systemd-resolved iputils-ping network-manager-openvpn-gnome bubblewrap mat2 wpasupplicant bluez blueman policykit-1-gnome pkexec xfce4-power-manager power-profiles-daemon xfce4-screensaver xfce4-notifyd    gvfs gvfs-backends gvfs-fuse udisks2 xdg-user-dirs xdg-user-dirs-gtk xdg-desktop-portal-gtk ntfs-3g exfatprogs    systemd-timesyncd unattended-upgrades cron ufw apparmor zram-tools at-spi2-core dbus-x11 curl fonts-noto-color-emoji    gstreamer1.0-libav gstreamer1.0-plugins-good cups system-config-printer    python3-gi gir1.2-gtk-3.0 gir1.2-wnck-3.0 python3-spake2 python3-cryptography python3-pykeepass python3-pyzbar python3-zxcvbn gir1.2-secret-1 gir1.2-atspi-2.0 xdotool python3-pikepdf python3-pil gir1.2-poppler-0.18 ghostscript python3-lxml python3-numpy iso-codes libjavascriptcoregtk-4.1-0 gstreamer1.0-nice gstreamer1.0-gtk3 gir1.2-gst-plugins-bad-1.0 gir1.2-gst-plugins-base-1.0 gir1.2-soup-3.0    alsa-ucm-conf ubuntu-drivers-common zstd    console-setup keyboard-configuration kbd pciutils usbutils zenity rfkill gnome-keyring libpam-gnome-keyring libsecret-1-0 qrencode mesa-utils libnotify-bin xorriso    espeak-ng speech-dispatcher speech-dispatcher-espeak-ng gnome-accessibility-themes gir1.2-gdkpixbuf-2.0 xinput x11-utils xclip x11-xserver-utils    language-pack-en language-pack-es language-pack-ar language-pack-gnome-en language-pack-gnome-es language-pack-gnome-ar"
# un paquet absent de cette base Ubuntu est signalé, sans tout arrêter
VOULUS=""; N=0; for p in $TOUT; do c=$(LC_ALL=C apt-cache policy "$p" | sed -n 's/^ *Candidate: *//p'); if [ -n "$c" ] && [ "$c" != "(none)" ]; then VOULUS="$VOULUS $p"; else echo "ABSENT de $BASE : $p"; N=$((N+1)); fi; done
[ $N -le 8 ] || { echo "Trop de paquets absents : $N"; exit 1; }
apt-get install -y --no-install-recommends $VOULUS
[ ! -e /tmp/touchegg.deb ] || apt-get install -y --no-install-recommends /tmp/touchegg.deb
# noyau récent pour les PC récents
if [ "$VARIANTE" != pi ] && [ "$BASE" = noble ] && ! dpkg -s linux-image-generic-hwe-24.04 >/dev/null 2>&1; then
  apt-get install -y --no-install-recommends linux-image-generic-hwe-24.04
fi
[ "$VARIANTE" = pi ] || [ "$BASE" != noble ] || apt-get purge -y linux-image-generic 'linux-image-6.8*' 'linux-modules-6.8*' 'linux-modules-extra-6.8*' ubuntu-wallpapers ubuntu-wallpapers-noble || true
# Ubuntu 26.04 glisse le bureau GNOME avec d'autres paquets : ici, le bureau est XFCE
[ "$BASE" = noble ] || { apt-get install -y --no-install-recommends gstreamer1.0-pipewire heif-thumbnailer; apt-get purge -y gnome-shell gnome-control-center ubuntu-wallpapers || true; }
apt-get -y full-upgrade
apt-get -y autoremove --purge
systemctl enable systemd-timesyncd bluetooth cups unattended-upgrades || true
# inutile sur un PC personnel, et ralentit le démarrage
systemctl disable NetworkManager-wait-online motd-news.timer ua-timer.timer ua-reboot-cmds ubuntu-advantage openvpn e2scrub_reap 2>/dev/null || true
C
sed -i 's/^ENABLED=.*/ENABLED=yes/' "$R/etc/ufw/ufw.conf"
printf 'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";\n' > "$R/etc/apt/apt.conf.d/20auto-upgrades"
# les paquets viennent d'Ubuntu : sans ces lignes, la sécurité ne se mettrait jamais à jour sous le nom DjetOS
cat > "$R/etc/apt/apt.conf.d/52djetos" <<'O'
Unattended-Upgrade::Allowed-Origins {
  "Ubuntu:${distro_codename}";
  "Ubuntu:${distro_codename}-security";
  "Ubuntu:${distro_codename}-updates";
};
Unattended-Upgrade::Remove-Unused-Kernel-Packages "true";
Unattended-Upgrade::Remove-Unused-Dependencies "true";
O
for x in info mirrors; do ln -sf Ubuntu.$x "$R/usr/share/python-apt/templates/DjetOS.$x"; done
# point de retour avant les mises à jour de nuit
mkdir -p "$R/etc/systemd/system/apt-daily-upgrade.service.d"
printf '[Service]\nExecStartPre=-/usr/local/bin/djet-point\nTimeoutStartSec=infinity\n' > "$R/etc/systemd/system/apt-daily-upgrade.service.d/djetos.conf"
# pavé tactile : toucher pour cliquer
mkdir -p "$R/etc/X11/xorg.conf.d"
printf 'Section "InputClass"\n  Identifier "Pave tactile DjetOS"\n  MatchIsTouchpad "on"\n  Driver "libinput"\n  Option "Tapping" "on"\n  Option "DisableWhileTyping" "on"\nEndSection\n' > "$R/etc/X11/xorg.conf.d/40-djetos-pave.conf"
printf 'ALGO=zstd\nPERCENT=50\n' > "$R/etc/default/zramswap"

# --- 2.0 assistant, mode jeu, retour arrière ---
install -m755 files/djet-admin files/djet-installer files/djet-jeu files/djet-accueil files/djet-live files/djet-point files/djet-materiel files/djet-reparer files/djet-style files/djet-horizon files/djet-loupe files/djet-clef files/djet-greffier files/djet-interprete files/djet-salon files/djet-foyer files/djet-pinceau files/djet-envol files/djet-envol-session files/djet-bazar files/djet-econome files/djet-turbo files/djet-orchestre files/djet-aide files/djet-reglages files/djet-sauvegarde files/djet-essai files/djet-windows files/djet-paquet files/djet-paquet-poser files/djet-sesame files/djet-maj files/djet-guetteur files/djet-console files/djet-famille files/djet-boutique files/djet-forge files/djet-tablette files/djet-ecoute files/djet-dire files/djet-modele files/djet-cerveau files/djet-vitesse files/djet-si files/djet-coffre files/djet-bulle files/djet-invisible files/djet-socle files/djet-eveil files/djet-copiste files/djet-double files/djet-telepathie files/djet-passeur files/djet-nuee files/djet-galaxie files/djet-plume files/djet-tresor files/djet-album files/djet-majordome files/djet-studio files/djet-arcade files/djet-mentor files/djet-etincelle files/djet-egal files/djet-bouee files/djet-refuge files/djet-atlas files/djet-bibliotheque files/djet-scene files/djet-rouages files/djet-ruche files/djet-labo files/djet-passe-mondes files/djet-android files/djet-partage files/djet-phenix files/djet-sentinelle files/djet-miroir "$R/usr/local/bin/"
install -m644 files/djetos-bulle.apparmor "$R/etc/apparmor.d/djetos-bulle"; install -m644 files/djetos-appimage.apparmor "$R/etc/apparmor.d/djetos-appimage"
mkdir -p "$R/usr/share/djetos/langues"; install -m644 files/djet_langue.py files/djet_teintes.py files/djet_voix.py files/djet_ordres.py files/djet_moteur.py files/djet_dates.py files/djet_agenda.py files/djet_fen.py files/djet_horizon.py files/djet_loupe.py files/djet_loupe_fen.py files/djet_clef.py files/djet_clef_fen.py files/djet_clavier.py files/djet_clef_page.py files/djet_greffe.py files/djet_menus.py files/djet_traduit.py files/djet_traduit_moteur.py files/djet_traduit_doc.py files/djet_traduit_pdf.py files/djet_interprete_fen.py files/djet_vol.py files/djet_vol_garde.py files/djet_vol_reglages.py files/djet_envol.py files/djet_paquet.py files/djet_envol_fen.py files/djet_orchestre_vol.py files/djet_bazar.py files/djet_bazar_fen.py files/djet_econome.py files/djet_econome_garde.py files/djet_econome_fen.py files/djet_energie.py files/djet_turbo.py files/djet_turbo_boutiques.py files/djet_turbo_fen.py files/djet_orchestre.py files/djet_orchestre_fen.py files/djet_orchestre_garde.py files/djet_pinceau.py files/djet_pinceau_reseau.py files/djet_pinceau_fen.py files/djet_affiche.py files/djet_affiche_modeles.py files/djet_foyer.py files/djet_foyer_fen.py files/djet_salon.py files/djet_salon_media.py files/djet_salon_fen.py files/djet_salon_veille.py files/djet_lettres.py files/djet_greffier_fen.py files/djet_tresor.py files/djet_lieux.py files/villes.gz files/djet_album.py files/djet_meteo.py files/djet_studio.py files/djet_jeux.py files/djet_mentor.py files/mentor.json files/djet_etincelle.py files/rond.svg files/djet_phenix.py files/djet_egal.py files/djet_bouee.py files/djet_refuge.py files/djet_atlas.py files/djet_biblio.py files/djet_scene.py files/djet_scene_fen.py files/djet_rouages.py files/djet_rouages_fen.py files/djet_ruche.py files/djet_ruche_fen.py files/djet_labo.py files/djet_labo_fen.py files/djet_passe.py files/djet_passe_fen.py files/djet_passe_colle.py files/clavier-android.kcm files/waydroid.gpg files/fdroid.gpg files/djet_biblio_fen.py files/lecteur.js files/readability.js files/djet_atlas_fen.py files/djet_carte.py files/cartes.json files/monde.map files/djet_sentinelle.py files/boutique.json files/greffier.json files/modeles.json "$R/usr/share/djetos/"; install -m644 files/langues/*.json "$R/usr/share/djetos/langues/"
mkdir -p "$R/usr/share/djetos/itineraires"; install -m644 files/itineraires/* "$R/usr/share/djetos/itineraires/"
mkdir -p "$R/etc/systemd/user/timers.target.wants"
printf '[Unit]\nDescription=Sauvegarde quotidienne DjetOS\n[Service]\nType=oneshot\nExecStart=/usr/local/bin/djet-sauvegarde --auto\n' > "$R/etc/systemd/user/djet-sauvegarde.service"
printf '[Unit]\nDescription=Sauvegarde quotidienne DjetOS\n[Timer]\nOnStartupSec=10min\nOnUnitActiveSec=1h\n[Install]\nWantedBy=timers.target\n' > "$R/etc/systemd/user/djet-sauvegarde.timer"
ln -sf ../djet-sauvegarde.timer "$R/etc/systemd/user/timers.target.wants/djet-sauvegarde.timer"
printf '[Unit]\nDescription=Nouveautés de DjetOS\n[Service]\nType=oneshot\nTimeoutStartSec=120\nSuccessExitStatus=4\nExecStart=/usr/local/bin/djet-maj --auto\n' > "$R/etc/systemd/user/djet-maj.service"
printf '[Unit]\nDescription=Nouveautés de DjetOS\n[Timer]\nOnStartupSec=5min\nOnUnitActiveSec=1d\n[Install]\nWantedBy=timers.target\n' > "$R/etc/systemd/user/djet-maj.timer"
ln -sf ../djet-maj.timer "$R/etc/systemd/user/timers.target.wants/djet-maj.timer"
unite() { printf '%b' "$2" > "$R/etc/systemd/$1"; }
# L'économe : le compteur du processeur, seulement si on le demande
unite system/djet-energie.service '[Unit]\nDescription=Compteur du processeur pour L’économe\nConditionPathExists=/sys/class/powercap/intel-rapl:0\nConditionPathExists=/etc/djetos/compteur\n[Service]\nExecStart=/usr/bin/python3 -I /usr/share/djetos/djet_energie.py\nRuntimeDirectory=djetos-energie\nRuntimeDirectoryMode=0755\nUMask=0022\nNice=10\nMemoryMax=40M\nCapabilityBoundingSet=CAP_DAC_READ_SEARCH\nNoNewPrivileges=yes\nProtectSystem=strict\nProtectHome=yes\nPrivateTmp=yes\nPrivateNetwork=yes\nRestrictAddressFamilies=AF_UNIX\n[Install]\nWantedBy=multi-user.target\n'
unite system/djet-charge.service '[Unit]\nDescription=La charge s’arrête avant 100 %\nConditionPathExists=/etc/djetos/charge\nAfter=suspend.target hibernate.target hybrid-sleep.target\n[Service]\nType=oneshot\nExecStart=/usr/local/bin/djet-econome --limite-refaire\n[Install]\nWantedBy=multi-user.target suspend.target hibernate.target hybrid-sleep.target\n'
# le guetteur : relevé toutes les heures, avis à l'utilisateur
unite system/djet-guetteur.service '[Unit]\nDescription=Le guetteur de DjetOS\n[Service]\nType=oneshot\nNice=10\nExecStart=/usr/local/bin/djet-guetteur --releve\n'
unite system/djet-guetteur.timer '[Unit]\nDescription=Le guetteur de DjetOS\n[Timer]\nOnBootSec=3min\nOnUnitActiveSec=1h\n[Install]\nWantedBy=timers.target\n'
unite system/djet-miroir-arret.service '[Unit]\nDescription=Le jumeau prend la place du système\nConditionKernelCommandLine=!boot=casper\nRequiresMountsFor=/boot /var/log /var/cache\nAfter=local-fs.target boot.mount\nBefore=NetworkManager.service lightdm.service accounts-daemon.service cron.service cups.service bluetooth.service\n[Service]\nType=oneshot\nRemainAfterExit=yes\nExecStart=/bin/true\nExecStop=/usr/local/bin/djet-miroir --arret\nTimeoutStopSec=240\n[Install]\nWantedBy=multi-user.target\n'
unite system/djet-miroir-demarrage.service '[Unit]\nDescription=Le miroir vérifie le démarrage\nConditionKernelCommandLine=!boot=casper\n[Service]\nType=simple\nExecStart=/usr/local/bin/djet-miroir --demarrage\nSuccessExitStatus=3\n[Install]\nWantedBy=multi-user.target\n'
unite system/djet-miroir.service '[Unit]\nDescription=Mise à jour dans le jumeau\nAfter=network-online.target\n[Service]\nType=oneshot\nNice=15\nIOSchedulingClass=idle\nExecCondition=/usr/local/bin/djet-miroir --possible\nExecStart=/usr/local/bin/djet-miroir --preparer --auto\nTimeoutStartSec=2h\nSuccessExitStatus=3\n'
unite system/djet-miroir.timer '[Unit]\nDescription=Mise à jour dans le jumeau\n[Timer]\nOnBootSec=25min\nOnUnitActiveSec=1d\n[Install]\nWantedBy=timers.target\n'
unite user/djet-miroir-avis.service '[Unit]\nDescription=Avis du miroir\nConditionPathExists=/boot/djetos-miroir/etat.json\n[Service]\nType=oneshot\nExecStart=/usr/local/bin/djet-miroir --avis\n'
unite user/djet-miroir-avis.timer '[Unit]\nDescription=Avis du miroir\n[Timer]\nOnStartupSec=2min\n[Install]\nWantedBy=timers.target\n'
unite user/djet-loupe.service '[Unit]\nDescription=La loupe range ce qu’elle a trouvé\nConditionPathExists=%h/.local/share/djetos/loupe.db\n[Service]\nType=oneshot\nNice=19\nIOSchedulingClass=idle\nCPUSchedulingPolicy=idle\nMemoryMax=600M\nTimeoutStartSec=20min\nExecStart=/usr/local/bin/djet-loupe --indexer\n'
unite user/djet-loupe.timer '[Unit]\nDescription=La loupe range ce qu’elle a trouvé\n[Timer]\nOnStartupSec=8min\nOnUnitActiveSec=40min\n[Install]\nWantedBy=timers.target\n'
ln -sf ../djet-loupe.timer "$R/etc/systemd/user/timers.target.wants/djet-loupe.timer"
unite user/djet-horizon.service '[Unit]\nDescription=Le paysage suit la lumière du jour\nConditionPathExists=/usr/bin/xfconf-query\n[Service]\nType=oneshot\nNice=10\nExecStart=/usr/local/bin/djet-horizon --pas\n'
unite user/djet-horizon.timer '[Unit]\nDescription=Le paysage suit la lumière du jour\n[Timer]\nOnCalendar=*:0/10\nAccuracySec=1min\n[Install]\nWantedBy=timers.target\n'
ln -sf ../djet-horizon.timer "$R/etc/systemd/user/timers.target.wants/djet-horizon.timer"
ln -sf ../djet-miroir-avis.timer "$R/etc/systemd/user/timers.target.wants/djet-miroir-avis.timer"
unite system/djet-sentinelle.service '[Unit]\nDescription=Bilan de sécurité\n[Service]\nType=oneshot\nNice=15\nIOSchedulingClass=idle\nTimeoutStartSec=45min\nExecStart=/usr/local/bin/djet-sentinelle --releve\n'
unite system/djet-sentinelle.timer '[Unit]\nDescription=Bilan de sécurité\n[Timer]\nOnBootSec=6min\nOnUnitActiveSec=3h\n[Install]\nWantedBy=timers.target\n'
unite user/djet-sentinelle-avis.service '[Unit]\nDescription=Avis de la sentinelle\n[Service]\nType=exec\nKillMode=process\nExecStart=/usr/local/bin/djet-sentinelle --auto\n'
unite user/djet-sentinelle-avis.timer '[Unit]\nDescription=Avis de la sentinelle\n[Timer]\nOnStartupSec=9min\nOnUnitActiveSec=1h\n[Install]\nWantedBy=timers.target\n'
ln -sf ../djet-sentinelle-avis.timer "$R/etc/systemd/user/timers.target.wants/djet-sentinelle-avis.timer"
unite user/djet-guetteur-avis.service '[Unit]\nDescription=Avis du guetteur\n[Service]\nType=oneshot\nExecStart=/usr/local/bin/djet-guetteur --auto\n'
unite user/djet-guetteur-avis.timer '[Unit]\nDescription=Avis du guetteur\n[Timer]\nOnStartupSec=4min\nOnUnitActiveSec=30min\n[Install]\nWantedBy=timers.target\n'
ln -sf ../djet-guetteur-avis.timer "$R/etc/systemd/user/timers.target.wants/djet-guetteur-avis.timer"
# la ruche : le gardien d'un PC membre, et le compte partagé remis à neuf
unite system/djet-ruche.service '[Unit]\nDescription=La ruche, PC membre\nConditionPathExists=/var/lib/djetos/ruche/membre.json\nAfter=network.target\n[Service]\nExecStart=/usr/local/bin/djet-ruche --membre\nRestart=on-failure\nRestartSec=10\nKillMode=process\n[Install]\nWantedBy=multi-user.target\n'
unite system/djet-partage.service '[Unit]\nDescription=Compte partagé remis à neuf\nConditionPathExists=/etc/djetos/partage.json\nBefore=display-manager.service\n[Service]\nType=oneshot\nExecStart=/usr/local/bin/djet-partage --demarrage\n[Install]\nWantedBy=multi-user.target\n'
# comptes enfants : temps d'écran chaque minute, noms de sites filtrés
unite system/djet-famille.service '[Unit]\nDescription=Temps d ecran des enfants\nConditionPathExists=/etc/djetos/enfants.json\n[Service]\nType=oneshot\nExecStart=/usr/local/bin/djet-famille --garde\n'
unite system/djet-famille.timer '[Unit]\nDescription=Temps d ecran des enfants\n[Timer]\nOnBootSec=20s\nOnUnitActiveSec=60s\nAccuracySec=1s\n[Install]\nWantedBy=timers.target\n'
unite system/djet-famille-reseau.service '[Unit]\nDescription=Filtre de sites des enfants\nConditionPathExists=/etc/djetos/enfants.json\nAfter=ufw.service nftables.service\nBefore=display-manager.service\n[Service]\nType=oneshot\nRemainAfterExit=yes\nExecStart=/usr/local/bin/djet-famille --reseau\n[Install]\nWantedBy=multi-user.target\n'
unite system/djet-famille-dns.service '[Unit]\nDescription=Noms de sites pour les enfants\n[Service]\nExecStart=/usr/sbin/dnsmasq --keep-in-foreground --conf-file=/etc/djetos/dns-enfants.conf --user=nobody\nRestart=on-failure\n'
mkdir -p "$R/usr/share/pam-configs"
printf 'Name: Temps d ecran des enfants (DjetOS)\nDefault: yes\nPriority: 0\nAccount-Type: Additional\nAccount:\n\t[success=2 default=ignore]\tpam_succeed_if.so quiet user notingroup djetos-bloques\n\toptional\tpam_echo.so file=/usr/share/djetos/temps-fini\n\trequisite\tpam_deny.so\n' > "$R/usr/share/pam-configs/djetos-famille"
echo "Ton temps d'écran est terminé pour le moment." > "$R/usr/share/djetos/temps-fini"
# session « Grand écran » au choix à la connexion
mkdir -p "$R/usr/share/xsessions"
printf '[Desktop Entry]\nName=DjetOS Grand écran\nComment=Comme une console, pour la télé\nExec=/usr/local/bin/djet-console --session\nType=Application\n' > "$R/usr/share/xsessions/djetos-grand-ecran.desktop"
for x in "djet-console|Grand écran|Big Screen|Jouer sur la télé à la manette|applications-games|Game;" "djet-famille|Comptes enfants|Child accounts|Temps d’écran et sites filtrés|system-users|Settings;System;" "djet-boutique|Boutique DjetOS|DjetOS Store|Une sélection de logiciels|system-software-install|System;PackageManager;" "djet-forge|La forge|The Forge|Fabrique ta propre édition de DjetOS|package-x-generic|System;" "djet-guetteur|Santé du PC|PC Health|Disque, batterie, chaleur|utilities-system-monitor|System;"; do IFS='|' read -r e n en co ic ca <<< "$x"
  printf '[Desktop Entry]\nType=Application\nName=%s\nName[en]=%s\nComment=%s\nExec=/usr/local/bin/%s\nIcon=%s\nCategories=%s\n' "$n" "$en" "$co" "$e" "$ic" "$ca" > "$R/usr/share/applications/$e.desktop"; done
[ -e "$R/usr/share/applications/djet-famille.desktop" ] && echo 'Keywords=enfant;famille;contrôle parental;filtre;' >> "$R/usr/share/applications/djet-famille.desktop"
# --- 5.1 voix et 5.2 moteur d'IA, dans la version complète
if [ "$VARIANTE" = complete ]; then
  PY=$(ls "$R/usr/lib" | sed -n 's/^python\(3\.[0-9]*\)$/\1/p' | sort -V | tail -1); [ -e "cache/voix-$PY/djetos-voix/siwis.onnx" ] || DJET_MODELES=files/modeles.json python3 files/djet-modele voix --dans "cache/voix-$PY" --python "$PY" | tail -1
  rm -rf "$R/usr/share/djetos-voix"; cp -r "cache/voix-$PY/djetos-voix" "$R/usr/share/"; chmod -R a+rX "$R/usr/share/djetos-voix"
  ./moteur-ia.sh; mkdir -p "$R/usr/lib/djetos"; rm -rf "$R/usr/lib/djetos/ia"; cp -a cache/ia "$R/usr/lib/djetos/ia"
  printf '[Desktop Entry]\nType=Application\nName=Le murmure\nName[en]=The Whisper\nComment=Parle à ton ordinateur (Windows + Espace)\nExec=/usr/local/bin/djet-ecoute\nIcon=audio-input-microphone\nCategories=Utility;\n' > "$R/usr/share/applications/djet-ecoute.desktop"
  printf '[Desktop Entry]\nType=Application\nName=Le double\nName[en]=The Double\nName[es]=El Doble\nName[ar]=البديل\nComment=Demande, il prépare, tu donnes ton accord, il le fait\nExec=/usr/local/bin/djet-double\nIcon=system-run\nCategories=Utility;\nKeywords=assistant;ranger;rappel;fichiers;\n' > "$R/usr/share/applications/djet-double.desktop"
  printf '[Desktop Entry]\nType=Application\nName=Le cerveau\nName[en]=The Brain\nComment=Une IA sur ton ordinateur, sans Internet\nExec=/usr/local/bin/djet-cerveau %%f\nIcon=applications-science\nCategories=Utility;Office;\n' > "$R/usr/share/applications/djet-cerveau.desktop"
fi
# KDE Connect à travers le pare-feu, sur le réseau local seulement
# 3702 : les PC Windows du réseau, dans le gestionnaire de fichiers
# 1714-1764 : Télépathie ; 22000 et 21027 : La nuée ; 8910 et 8911 : Galaxie, vers la télé
for n in "10.0.0.0/8" "172.16.0.0/12" "192.168.0.0/16"; do for x in tcp:1714:1764 udp:1714:1764 tcp:22000 udp:22000 udp:21027 tcp:8910 udp:8911 udp:3702; do pr=${x%%:*}; po=${x#*:}
  L="### tuple ### allow $pr $po 0.0.0.0/0 any $n in"; case $po in *:*) M="-m multiport --dports $po" ;; *) M="--dport $po" ;; esac
  grep -qF "$L" "$R/etc/ufw/user.rules" || sed -i "s|^### RULES ###|### RULES ###\n\n$L\n-A ufw-user-input -p $pr $M -s $n -j ACCEPT|" "$R/etc/ufw/user.rules"
done
  L="### tuple ### allow udp 32768:60999 0.0.0.0/0 3702 $n in"          # leurs réponses, qui reviennent sur un port au hasard
  grep -qF "$L" "$R/etc/ufw/user.rules" || sed -i "s|^### RULES ###|### RULES ###\n\n$L\n-A ufw-user-input -p udp -m multiport --dports 32768:60999 -m multiport --sports 3702 -s $n -j ACCEPT|" "$R/etc/ufw/user.rules"
done
install -m644 files/org.djetos.admin.policy "$R/usr/share/polkit-1/actions/"
mkdir -p "$R/usr/share/applications" "$R/etc/xdg/autostart"
printf '[Desktop Entry]\nType=Application\nName=Bienvenue dans DjetOS\nName[en]=Welcome to DjetOS\nName[es]=Bienvenido a DjetOS\nName[ar]=مرحبًا بك في DjetOS\nComment=Logiciels, mode jeu, sauvegarde\nExec=/usr/local/bin/djet-accueil\nIcon=/usr/share/djetos/logo.png\nCategories=Settings;System;\n' > "$R/usr/share/applications/djet-accueil.desktop"
printf '[Desktop Entry]\nType=Application\nName=La voix\nName[en]=The Voice\nName[es]=La Voz\nName[ar]=الصوت\nGenericName=Aide de DjetOS\nComment=Décris ton problème, DjetOS le répare\nExec=/usr/local/bin/djet-aide\nIcon=help-browser\nCategories=Settings;System;Utility;\nKeywords=aide;problème;réparer;panne;bug;lent;nettoyer;place;espace disque;heure;date;\n' > "$R/usr/share/applications/djet-aide.desktop"
printf '[Desktop Entry]\nType=Application\nName=Coffre-fort\nName[en]=Safe\nName[es]=Caja fuerte\nName[ar]=الخزنة\nComment=Un dossier chiffré pour tes papiers\nExec=/usr/local/bin/djet-coffre\nIcon=dialog-password\nTryExec=gocryptfs\nCategories=Utility;\nKeywords=chiffrer;secret;mot de passe;\n' > "$R/usr/share/applications/djet-coffre.desktop"
printf '[Desktop Entry]\nType=Application\nName=La bulle\nName[en]=The Bubble\nName[es]=La Burbuja\nName[ar]=الفقاعة\nComment=Ouvre un fichier louche sans risque pour les tiens\nExec=/usr/local/bin/djet-bulle %%f\nIcon=security-high\nTryExec=Xephyr\nCategories=Utility;\nKeywords=isoler;virus;sécurité;\n' > "$R/usr/share/applications/djet-bulle.desktop"
printf '[Desktop Entry]\nType=Application\nName=Invisible\nName[en]=Invisible\nName[es]=Invisible\nName[ar]=غير مرئي\nComment=Vie privée, VPN, photos sans infos cachées\nExec=/usr/local/bin/djet-invisible\nIcon=network-vpn\nCategories=Settings;Network;\nKeywords=vpn;vie privée;dns;\n' > "$R/usr/share/applications/djet-invisible.desktop"
printf '[Desktop Entry]\nType=Application\nName=Le copiste\nName[en]=The Scribe\nName[es]=El Copista\nName[ar]=الناسخ\nComment=Lit le texte des photos et des scans, écrit ce que tu dictes\nExec=/usr/local/bin/djet-copiste %%F\nIcon=scanner\nTryExec=tesseract\nCategories=Office;Utility;\nKeywords=ocr;texte;dictée;scan;photo;\n' > "$R/usr/share/applications/djet-copiste.desktop"
printf '[Desktop Entry]\nType=Application\nName=Galaxie\nName[en]=Galaxy\nName[es]=Galaxia\nName[ar]=المجرة\nComment=Tes appareils réunis : PC, téléphone, télé\nExec=/usr/local/bin/djet-galaxie\nIcon=preferences-system-network\nCategories=Network;Utility;\nKeywords=télé;tv;téléphone;dlna;\n' > "$R/usr/share/applications/djet-galaxie.desktop"
printf '[Desktop Entry]\nType=Application\nName=Télépathie\nName[en]=Telepathy\nName[es]=Telepatía\nName[ar]=التخاطر\nComment=Copier ici, coller là-bas\nExec=/usr/local/bin/djet-telepathie\nIcon=phone\nTryExec=kdeconnect-cli\nCategories=Network;Utility;\nKeywords=copier;coller;téléphone;partage;\n' > "$R/usr/share/applications/djet-telepathie.desktop"
printf '[Desktop Entry]\nType=Application\nName=La nuée\nName[en]=The Cloud\nName[es]=La Nube\nName[ar]=السحابة\nComment=Un dossier commun à tous tes appareils\nExec=/usr/local/bin/djet-nuee\nIcon=folder-remote\nTryExec=syncthing\nCategories=Network;Utility;\nKeywords=cloud;synchroniser;dossier;\n' > "$R/usr/share/applications/djet-nuee.desktop"
printf '[Desktop Entry]\nType=Application\nName=Le passeur\nName[en]=The Ferryman\nName[es]=El Barquero\nName[ar]=العابر\nComment=Rapporte tes fichiers depuis Windows\nExec=/usr/local/bin/djet-passeur\nIcon=drive-harddisk\nCategories=Utility;System;\nKeywords=windows;importer;migration;\n' > "$R/usr/share/applications/djet-passeur.desktop"
printf '[Desktop Entry]\nType=Application\nName=La plume\nName[en]=The Quill\nName[es]=La Pluma\nName[ar]=الريشة\nComment=Agenda, contacts et courrier\nExec=/usr/local/bin/djet-plume\nIcon=x-office-calendar\nTryExec=evolution\nCategories=Office;\nKeywords=agenda;calendrier;contact;mail;rendez-vous;\n' > "$R/usr/share/applications/djet-plume.desktop"
# clic droit dans le gestionnaire de fichiers
mkdir -p "$R/etc/xdg/xdg-xfce/Thunar"; sed 's|^</actions>|  <action>\n    <icon>security-high</icon>\n    <patterns>*</patterns>\n    <name>Ouvrir dans une bulle</name>\n    <name xml:lang="en">Open in a bubble</name>\n    <name xml:lang="es">Abrir en una burbuja</name>\n    <name xml:lang="ar">فتح في فقاعة</name>\n    <unique-id>djetos-bulle</unique-id>\n    <command>djet-bulle %f</command>\n    <description>Sans accès à tes fichiers ni à Internet</description>\n    <audio-files/>\n    <image-files/>\n    <other-files/>\n    <text-files/>\n    <video-files/>\n  </action>\n  <action>\n    <icon>edit-clear</icon>\n    <patterns>*</patterns>\n    <name>Copier sans les infos cachées</name>\n    <name xml:lang="en">Copy without hidden info</name>\n    <name xml:lang="es">Copiar sin datos ocultos</name>\n    <name xml:lang="ar">نسخ بدون المعلومات المخفية</name>\n    <unique-id>djetos-nettoyer</unique-id>\n    <command>djet-invisible nettoyer %F</command>\n    <description>Efface le lieu, l’appareil et l’auteur</description>\n    <audio-files/>\n    <image-files/>\n    <other-files/>\n    <video-files/>\n  </action>\n  <action>\n    <icon>wallet-open</icon>\n    <patterns>*.pdf;*.PDF;*.jpg;*.jpeg;*.JPG;*.png</patterns>\n    <name>Ranger dans mes papiers</name>\n    <name xml:lang="en">File in my papers</name>\n    <name xml:lang="es">Guardar en mis papeles</name>\n    <name xml:lang="ar">حفظ في أوراقي</name>\n    <unique-id>djetos-tresor</unique-id>\n    <command>djet-tresor %F</command>\n    <description>Lit le montant, la date et l’échéance</description>\n    <image-files/>\n    <other-files/>\n  </action>\n  <action>\n    <icon>phone</icon>\n    <patterns>*</patterns>\n    <name>Envoyer à un appareil</name>\n    <name xml:lang="en">Send to a device</name>\n    <name xml:lang="es">Enviar a un dispositivo</name>\n    <name xml:lang="ar">إرسال إلى جهاز</name>\n    <unique-id>djetos-telepathie</unique-id>\n    <command>djet-telepathie %F</command>\n    <description>Téléphone ou autre PC relié</description>\n    <audio-files/>\n    <image-files/>\n    <other-files/>\n    <text-files/>\n    <video-files/>\n  </action>\n  <action>\n    <icon>video-display</icon>\n    <patterns>*</patterns>\n    <name>Jouer sur la télé</name>\n    <name xml:lang="en">Play on the TV</name>\n    <name xml:lang="es">Ver en la tele</name>\n    <name xml:lang="ar">تشغيل على التلفاز</name>\n    <unique-id>djetos-tele</unique-id>\n    <command>djet-galaxie --tele %F</command>\n    <description>Sur une télé connectée du même réseau</description>\n    <audio-files/>\n    <image-files/>\n    <video-files/>\n  </action>\n  <action>\n    <icon>scanner</icon>\n    <patterns>*.png;*.jpg;*.jpeg;*.webp;*.tif;*.tiff;*.bmp;*.heic;*.pdf;*.PNG;*.JPG;*.PDF</patterns>\n    <name>Lire le texte</name>\n    <name xml:lang="en">Read the text</name>\n    <name xml:lang="es">Leer el texto</name>\n    <name xml:lang="ar">قراءة النص</name>\n    <unique-id>djetos-copiste</unique-id>\n    <command>djet-copiste %F</command>\n    <description>Sort le texte d’une image ou d’un PDF</description>\n    <image-files/>\n    <other-files/>\n  </action>\n  <action>\n    <icon>djet-greffier</icon>\n    <patterns>*.pdf;*.PDF;*.jpg;*.jpeg;*.png;*.JPG</patterns>\n    <name>Remplir ou signer</name>\n    <name xml:lang="en">Fill in or sign</name>\n    <name xml:lang="es">Rellenar o firmar</name>\n    <name xml:lang="ar">ملء أو توقيع</name>\n    <unique-id>djetos-greffier</unique-id>\n    <command>djet-greffier %F</command>\n    <description>Ouvre le PDF ou les photos dans Le greffier</description>\n    <image-files/>\n    <other-files/>\n  </action>\n  <action>\n    <icon>djet-pinceau</icon>\n    <patterns>*</patterns>\n    <name>Retoucher la photo</name>\n    <unique-id>djetos-pinceau</unique-id>\n    <command>djet-pinceau %f</command>\n    <description>Ouvre la photo dans Le pinceau</description>\n    <image-files/>\n  </action>\n  <action>\n    <icon>djet-pinceau</icon>\n    <patterns>*</patterns>\n    <name>Enlever le fond</name>\n    <unique-id>djetos-pinceau-fond</unique-id>\n    <command>djet-pinceau --fond %F</command>\n    <description>Pose à côté une copie sans fond</description>\n    <image-files/>\n  </action>\n  <action>\n    <icon>djet-interprete</icon>\n    <patterns>*.docx;*.odt;*.pptx;*.odp;*.xlsx;*.ods;*.epub;*.html;*.htm;*.txt;*.md;*.srt;*.vtt;*.pdf;*.PDF</patterns>\n    <name>Traduire</name>\n    <unique-id>djetos-interprete</unique-id>\n    <command>djet-interprete %F</command>\n    <description>Traduit le document en gardant sa mise en page</description>\n    <other-files/>\n    <text-files/>\n  </action>\n</actions>|' "$R/etc/xdg/Thunar/uca.xml" > "$R/etc/xdg/xdg-xfce/Thunar/uca.xml"
if [ "$VARIANTE" != pi ]; then
printf '[Desktop Entry]\nType=Application\nName=Logiciels Windows\nName[en]=Windows software\nName[es]=Programas de Windows\nName[ar]=برامج ويندوز\nComment=Ouvre les fichiers .exe et .msi\nExec=/usr/local/bin/djet-windows %%f\nIcon=application-x-ms-dos-executable\nCategories=System;Utility;\nMimeType=application/x-ms-dos-executable;application/x-msdownload;application/vnd.microsoft.portable-executable;application/x-msi;\n' > "$R/usr/share/applications/djet-windows.desktop"
printf '[Desktop Entry]\nType=Application\nName=Installer un logiciel\nComment=Installe les logiciels téléchargés sur un site\nExec=/usr/local/bin/djet-paquet %%f\nIcon=djet-paquet\nCategories=System;Utility;\nNoDisplay=true\nMimeType=application/vnd.debian.binary-package;application/x-debian-package;application/vnd.appimage;application/x-iso9660-appimage;application/x-appimage;\n' > "$R/usr/share/applications/djet-paquet.desktop"
mkdir -p "$R/etc/xdg"; printf '[Default Applications]\napplication/vnd.debian.binary-package=djet-paquet.desktop\napplication/x-debian-package=djet-paquet.desktop\napplication/vnd.appimage=djet-paquet.desktop\napplication/x-iso9660-appimage=djet-paquet.desktop\napplication/x-appimage=djet-paquet.desktop\napplication/x-keepass2=djet-clef.desktop\napplication/x-djetos-affiche=djet-pinceau.desktop\napplication/x-djetos-creation=djet-bazar.desktop\ntext/html=org.gnome.Epiphany.desktop\napplication/xhtml+xml=org.gnome.Epiphany.desktop\ntext/plain=org.xfce.mousepad.desktop\ntext/markdown=org.xfce.mousepad.desktop\ntext/x-log=org.xfce.mousepad.desktop\ntext/x-python=org.xfce.mousepad.desktop\ntext/x-python3=org.xfce.mousepad.desktop\ntext/x-shellscript=org.xfce.mousepad.desktop\napplication/x-shellscript=org.xfce.mousepad.desktop\napplication/json=org.xfce.mousepad.desktop\napplication/xml=org.xfce.mousepad.desktop\ntext/css=org.xfce.mousepad.desktop\napplication/javascript=org.xfce.mousepad.desktop\ntext/javascript=org.xfce.mousepad.desktop\ntext/x-csrc=org.xfce.mousepad.desktop\ntext/x-c++src=org.xfce.mousepad.desktop\ntext/x-java=org.xfce.mousepad.desktop\napplication/toml=org.xfce.mousepad.desktop\napplication/yaml=org.xfce.mousepad.desktop\napplication/x-yaml=org.xfce.mousepad.desktop\ntext/x-readme=org.xfce.mousepad.desktop\nimage/jpeg=org.xfce.ristretto.desktop\nimage/png=org.xfce.ristretto.desktop\nimage/webp=org.xfce.ristretto.desktop\nimage/gif=org.xfce.ristretto.desktop\nimage/bmp=org.xfce.ristretto.desktop\nimage/tiff=org.xfce.ristretto.desktop\nimage/svg+xml=org.xfce.ristretto.desktop\nimage/avif=org.xfce.ristretto.desktop\nimage/x-icon=org.xfce.ristretto.desktop\nimage/heif=org.xfce.ristretto.desktop\nimage/heic=org.xfce.ristretto.desktop\nimage/jxl=org.xfce.ristretto.desktop\nimage/jp2=org.xfce.ristretto.desktop\nimage/x-tga=org.xfce.ristretto.desktop\nimage/x-portable-pixmap=org.xfce.ristretto.desktop\nimage/x-portable-anymap=org.xfce.ristretto.desktop\nimage/x-exr=org.xfce.ristretto.desktop\nimage/qoi=org.xfce.ristretto.desktop\nimage/vnd.adobe.photoshop=djet-pinceau.desktop\nimage/vnd.dxf=libreoffice-draw.desktop\nx-scheme-handler/smb=thunar.desktop\nx-scheme-handler/ftp=thunar.desktop\nx-scheme-handler/sftp=thunar.desktop\nvideo/mp4=vlc.desktop\nvideo/x-matroska=vlc.desktop\nvideo/webm=vlc.desktop\nvideo/quicktime=vlc.desktop\nvideo/x-msvideo=vlc.desktop\nvideo/mpeg=vlc.desktop\nvideo/ogg=vlc.desktop\nvideo/x-ms-wmv=vlc.desktop\nvideo/3gpp=vlc.desktop\nvideo/mp2t=vlc.desktop\nvideo/x-flv=vlc.desktop\ninode/directory=thunar.desktop\napplication/pdf=atril.desktop\napplication/x-ms-dos-executable=djet-windows.desktop\napplication/x-msdownload=djet-windows.desktop\napplication/vnd.microsoft.portable-executable=djet-windows.desktop\napplication/x-msi=djet-windows.desktop\napplication/vnd.android.package-archive=djet-passe-mondes.desktop\napplication/x-cd-image=gnome-disk-image-mounter.desktop\naudio/mpeg=djet-scene.desktop\naudio/flac=djet-scene.desktop\naudio/x-flac=djet-scene.desktop\naudio/ogg=djet-scene.desktop\naudio/x-vorbis+ogg=djet-scene.desktop\naudio/x-opus+ogg=djet-scene.desktop\naudio/mp4=djet-scene.desktop\naudio/aac=djet-scene.desktop\naudio/x-wav=djet-scene.desktop\naudio/vnd.wave=djet-scene.desktop\naudio/x-ms-wma=djet-scene.desktop\naudio/x-aiff=djet-scene.desktop\naudio/x-mpegurl=djet-scene.desktop\naudio/x-scpls=djet-scene.desktop\napplication/epub+zip=djet-bibliotheque.desktop\napplication/vnd.comicbook+zip=djet-bibliotheque.desktop\napplication/vnd.comicbook-rar=djet-bibliotheque.desktop\n' > "$R/etc/xdg/mimeapps.list"
fi
printf '[Desktop Entry]\nType=Application\nName=Autorisations\nExec=/usr/local/bin/djet-si mot-de-passe\nOnlyShowIn=XFCE;\n' > "$R/etc/xdg/autostart/djet-polkit.desktop"
mkdir -p "$R/etc/xdg/xdg-xfce/autostart"; for x in polkit-gnome-authentication-agent-1 xfce-polkit; do printf '[Desktop Entry]\nType=Application\nName=%s\nHidden=true\n' $x > "$R/etc/xdg/xdg-xfce/autostart/$x.desktop"; done
printf '[Unit]\nDescription=Session live DjetOS\nConditionKernelCommandLine=boot=casper\nBefore=display-manager.service lightdm.service\n[Service]\nType=oneshot\nExecStart=/usr/local/bin/djet-live\n[Install]\nWantedBy=multi-user.target graphical.target\n' > "$R/etc/systemd/system/djet-live.service"
# en machine virtuelle seulement : un bilan sur le port série, lu par les essais automatiques
cat > "$R/usr/local/bin/djet-bilan" <<'O'
#!/bin/sh
sleep 15; for i in 1 2 3 4 5 6 7 8 9 10 11 12; do getent hosts github.com >/dev/null && n=ok && break; sleep 5; done
printf '\n%s\n' "DJETOS noms=${n:-echec} pannes=$(systemctl --failed --no-legend --plain | cut -d' ' -f1 | tr '\n' ',') memoire=$(awk '/MemTotal/{t=$2} /MemAvailable/{a=$2} END{print int((t-a)/1024)}' /proc/meminfo)" > /dev/ttyS0
O
chmod +x "$R/usr/local/bin/djet-bilan"
printf '[Unit]\nDescription=Bilan pour les essais automatiques\nAfter=graphical.target\nConditionKernelCommandLine=boot=casper\nConditionVirtualization=vm\nConditionPathExists=/dev/ttyS0\n[Service]\nExecStart=/usr/local/bin/djet-bilan\n[Install]\nWantedBy=graphical.target\n' > "$R/etc/systemd/system/djet-bilan.service"
chroot "$R" systemctl enable djet-live.service djet-bilan.service djet-guetteur.timer djet-sentinelle.timer djet-miroir.timer djet-miroir-arret.service djet-miroir-demarrage.service djet-famille.timer djet-famille-reseau.service
chroot "$R" pam-auth-update --package
# 7.1 démarrage : l'écran de connexion n'attend plus le réseau ; le reste part après le bureau
S="$R/etc/systemd/system"; mkdir -p "$S/gpu-manager.service.d" "$R/etc/xdg/xdg-xfce/autostart" "$R/etc/systemd/user" "$R/etc/udev/rules.d" "$R/etc/default/grub.d"
cat > "$S/systemd-user-sessions.service" <<'O'
# copie de l'unité de systemd, sans l'attente du réseau
[Unit]
Description=Permit User Sessions
Documentation=man:systemd-user-sessions.service(8)
After=remote-fs.target nss-user-lookup.target home.mount
[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/lib/systemd/systemd-user-sessions start
ExecStop=/usr/lib/systemd/systemd-user-sessions stop
O
# ce service ne sert qu'aux cartes NVIDIA avec pilote propriétaire
printf '[Unit]\nConditionPathExists=|/usr/bin/nvidia-smi\nConditionPathExists=|/etc/X11/xorg.conf\nConditionPathExists=|/usr/share/X11/xorg.conf.d/11-nvidia-prime.conf\n' > "$S/gpu-manager.service.d/djetos.conf"
printf '[Unit]\nDescription=Services lancés après le bureau\nAfter=graphical.target\n[Service]\nExecStart=/usr/local/bin/djet-vitesse suite\n[Install]\nWantedBy=graphical.target\n' > "$S/djet-suite.service"
printf '[Unit]\nDescription=Bluetooth dans la barre\nConditionEnvironment=DISPLAY\n[Service]\nExecStart=/usr/bin/blueman-applet\n' > "$R/etc/systemd/user/djet-bluetooth.service"
printf 'ACTION=="add", SUBSYSTEM=="bluetooth", TAG+="systemd", ENV{SYSTEMD_USER_WANTS}+="djet-bluetooth.service"\n' > "$R/etc/udev/rules.d/90-djetos-bluetooth.rules"
for x in "touchegg ancien-affichage touchegg" "xfce4-screensaver ancien-affichage xfce4-screensaver" "blueman bluetooth blueman-applet" "print-applet imprimante system-config-printer-applet" "org.kde.kdeconnect.daemon telephone $(sed -n 's/^Exec=//p' "$R/etc/xdg/autostart/org.kde.kdeconnect.daemon.desktop" 2>/dev/null)"; do set -- $x
  [ -e "$R/etc/xdg/autostart/$1.desktop" ] && printf '[Desktop Entry]\nType=Application\nName=%s\nExec=/usr/local/bin/djet-si %s %s\nNoDisplay=true\n' "$1" "$2" "$3" > "$R/etc/xdg/xdg-xfce/autostart/$1.desktop"
done; true
# menu de démarrage : court, sauf si Windows est là
printf "if lsblk -no FSTYPE 2>/dev/null | grep -qiE 'ntfs|bitlocker'; then GRUB_TIMEOUT=8; else GRUB_TIMEOUT=3; fi\nif [ -e /boot/grub/themes/djetos/theme.txt ]; then GRUB_THEME=/boot/grub/themes/djetos/theme.txt; fi\n" > "$R/etc/default/grub.d/50-djetos.cfg"
# 7.5 le socle : le passage à l'Ubuntu suivant se fait au redémarrage, sans session ouverte
cat > "$S/djet-socle.service" <<'O'
[Unit]
Description=Passage à la version suivante du socle
DefaultDependencies=no
Requires=sysinit.target dbus.socket
After=sysinit.target system-update-pre.target dbus.socket
Before=shutdown.target system-update.target
ConditionPathExists=/var/lib/djetos/socle/etat.json
SuccessAction=reboot
FailureAction=reboot
[Service]
Type=oneshot
ExecStart=/usr/local/bin/djet-socle --passer
[Install]
WantedBy=system-update.target
O
printf '[Desktop Entry]\nType=Application\nName=Le socle\nName[en]=The Foundation\nName[es]=La Base\nName[ar]=الأساس\nComment=Passe à l’Ubuntu suivant sans réinstaller\nExec=/usr/local/bin/djet-socle\nIcon=system-software-update\nCategories=Settings;System;\nKeywords=ubuntu;version;mise à niveau;\n' > "$R/usr/share/applications/djet-socle.desktop"
printf '[Unit]\nDescription=Dis DjetOS\nAfter=pipewire-pulse.service\nConditionPathExists=%%h/.config/djetos-eveil\n[Service]\nExecStart=/usr/local/bin/djet-eveil --veille\nRestart=on-failure\nRestartSec=20\n' > "$R/etc/systemd/user/djet-eveil.service"
printf '[Unit]\nDescription=La nuée\nConditionPathExists=%%h/.config/djetos-nuee\n[Service]\nExecStart=/usr/local/bin/djet-nuee --servir\nRestart=on-failure\nRestartSec=15\nNice=10\nIOSchedulingClass=idle\n[Install]\nWantedBy=default.target\n' > "$R/etc/systemd/user/djet-nuee.service"
printf '[Desktop Entry]\nType=Application\nName=Le miroir\nName[en]=The Mirror\nName[es]=El Espejo\nName[ar]=المرآة\nComment=Mises à jour sans risque et système d’avant\nExec=/usr/local/bin/djet-miroir\nIcon=system-software-update\nCategories=Settings;System;\nKeywords=mise à jour;revenir en arrière;version;\n' > "$R/usr/share/applications/djet-miroir.desktop"
printf '[Desktop Entry]\nType=Application\nName=La sentinelle\nName[en]=The Sentinel\nName[es]=El Centinela\nName[ar]=الحارس\nComment=Le bilan de sécurité du PC\nExec=/usr/local/bin/djet-sentinelle\nIcon=security-high\nCategories=Settings;System;Security;\nKeywords=sécurité;virus;pare-feu;mot de passe;arnaque;piratage;\n' > "$R/usr/share/applications/djet-sentinelle.desktop"
printf '[Desktop Entry]\nType=Application\nName=Le phénix\nName[en]=The Phoenix\nName[es]=El Fénix\nName[ar]=العنقاء\nComment=Retrouver tout ton PC sur un autre\nExec=/usr/local/bin/djet-phenix\nIcon=drive-harddisk\nCategories=Utility;System;\nKeywords=sauvegarde;secours;restaurer;disque;perdu;fichier effacé;\n' > "$R/usr/share/applications/djet-phenix.desktop"
printf '[Desktop Entry]\nType=Application\nName=L’égal\nName[en]=The Equal\nName[es]=El Igual\nName[ar]=المتساوي\nComment=Voir mal, entendre mal, sans souris : DjetOS s’adapte\nExec=/usr/local/bin/djet-egal\nIcon=preferences-desktop-accessibility\nCategories=Settings;Utility;Accessibility;\nKeywords=accessibilité;zoom;grossir;loupe;contraste;malvoyant;sourd;sous-titres;dyslexie;handicap;gros;texte;\n' > "$R/usr/share/applications/djet-egal.desktop"
printf '[Desktop Entry]\nType=Application\nName=La bouée\nComment=Un proche voit ton écran et te guide, avec ton accord\nExec=/usr/local/bin/djet-bouee\nIcon=preferences-desktop-remote-desktop\nTryExec=x11vnc\nCategories=Network;RemoteAccess;\nKeywords=aide;distance;assistance;proche;dépannage;écran;partage;teamviewer;anydesk;remote;help;\n' > "$R/usr/share/applications/djet-bouee.desktop"
printf '[Desktop Entry]\nType=Application\nName=Le refuge\nComment=Se concentrer, faire des pauses, finir la soirée au calme\nExec=/usr/local/bin/djet-refuge\nIcon=weather-clear-night\nCategories=Utility;Settings;\nKeywords=concentration;pause;pomodoro;focus;nuit;lumière bleue;soir;sommeil;yeux;temps;distraction;minuteur;\n' > "$R/usr/share/applications/djet-refuge.desktop"
printf '[Desktop Entry]\nType=Application\nName=L’atlas\nComment=Cartes et itinéraires sans Internet\nExec=/usr/local/bin/djet-atlas %%u\nIcon=applications-internet\nCategories=Education;Geography;Utility;Maps;\nMimeType=x-scheme-handler/geo;application/gpx+xml;\nKeywords=carte;plan;itinéraire;route;gps;adresse;vélo;randonnée;maps;map;directions;\n' > "$R/usr/share/applications/djet-atlas.desktop"
printf '[Desktop Entry]\nType=Application\nName=La bibliothèque\nComment=Livres, articles et encyclopédie, même sans Internet\nExec=/usr/local/bin/djet-bibliotheque %%u\nIcon=accessories-dictionary\nCategories=Office;Education;Literature;Viewer;\nMimeType=application/epub+zip;application/vnd.comicbook+zip;application/vnd.comicbook-rar;application/x-cbz;application/x-cbr;application/x-cb7;\nKeywords=livre;lire;epub;pdf;bd;liseuse;article;wikipédia;encyclopédie;ebook;book;read;library;\n' > "$R/usr/share/applications/djet-bibliotheque.desktop"
printf '[Desktop Entry]\nType=Application\nName=La scène\nComment=Ta musique, les radios et les podcasts\nExec=/usr/local/bin/djet-scene %%U\nIcon=multimedia-audio-player\nCategories=AudioVideo;Audio;Player;Music;\nMimeType=audio/mpeg;audio/flac;audio/x-flac;audio/ogg;audio/x-vorbis+ogg;audio/x-opus+ogg;audio/mp4;audio/aac;audio/x-wav;audio/vnd.wave;audio/x-ms-wma;audio/x-aiff;audio/x-mpegurl;audio/x-scpls;\nKeywords=musique;radio;podcast;album;chanson;mp3;écouter;lecteur;music;player;\n' > "$R/usr/share/applications/djet-scene.desktop"
printf '[Desktop Entry]\nType=Application\nName=Les rouages\nComment=Quand ceci arrive, ton PC fait cela\nExec=/usr/local/bin/djet-rouages\nIcon=preferences-system-time\nCategories=Utility;Settings;\nKeywords=automatique;automatiser;règle;routine;horaire;éteindre;ranger;automation;\n' > "$R/usr/share/applications/djet-rouages.desktop"
printf '[Desktop Entry]\nType=Application\nName=La ruche\nComment=Les PC d’une école, d’une association ou d’une famille, gérés depuis un seul.\nExec=/usr/local/bin/djet-ruche\nIcon=network-workgroup\nCategories=Utility;Settings;Network;\nKeywords=école;classe;salle;parc;réseau;plusieurs;gérer;distance;school;\n' > "$R/usr/share/applications/djet-ruche.desktop"
printf '[Desktop Entry]\nType=Application\nName=Le labo\nComment=Essaie un autre système dans une fenêtre, sans toucher au tien.\nExec=/usr/local/bin/djet-labo %%f\nIcon=computer\nCategories=System;Emulator;Utility;\nMimeType=application/x-cd-image;application/x-qemu-disk;application/x-virtualbox-vdi;application/x-vmdk-disk;application/x-virtualbox-ova;\nKeywords=machine;virtuelle;virtualbox;vm;linux;windows;iso;essayer;\n' > "$R/usr/share/applications/djet-labo.desktop"
[ "$VARIANTE" = pi ] && rm "$R/usr/share/applications/djet-labo.desktop"
printf '[Desktop Entry]\nType=Application\nName=Le passe-mondes\nComment=Les applis Android à côté de tes logiciels.\nExec=/usr/local/bin/djet-passe-mondes %%f\nIcon=phone\nCategories=Utility;System;Emulator;\nMimeType=application/vnd.android.package-archive;\nKeywords=android;apk;appli;téléphone;play;store;google;fdroid;mobile;\n' > "$R/usr/share/applications/djet-passe-mondes.desktop"
[ "$VARIANTE" = pi ] && rm "$R/usr/share/applications/djet-passe-mondes.desktop"
printf '[Desktop Entry]\nType=Application\nName=L’horizon\nComment=Le paysage, les couleurs et la forme de ton bureau\nExec=/usr/local/bin/djet-horizon\nIcon=djet-horizon\nCategories=Settings;\nKeywords=fond;thème;apparence;couleurs;bureau;\n' > "$R/usr/share/applications/djet-horizon.desktop"
printf '[Desktop Entry]\nType=Application\nName=La loupe\nComment=Retrouver un fichier, un mail, un réglage (Windows + F)\nExec=/usr/local/bin/djet-loupe\nIcon=djet-loupe\nCategories=Utility;\nKeywords=chercher;trouver;recherche;fichier;\n' > "$R/usr/share/applications/djet-loupe.desktop"
printf '[Desktop Entry]\nType=Application\nName=La clef\nComment=Tes mots de passe et tes codes, chiffrés sur ton PC (Windows + K)\nExec=/usr/local/bin/djet-clef %%f\nIcon=djet-clef\nCategories=Utility;Security;\nMimeType=application/x-keepass2;\nKeywords=mot de passe;code;keepass;identifiant;\n' > "$R/usr/share/applications/djet-clef.desktop"
mkdir -p "$R/usr/share/mime/packages"; printf '<?xml version="1.0" encoding="UTF-8"?>\n<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">\n<mime-type type="application/x-keepass2"><comment>KeePass</comment><icon name="djet-clef"/><magic priority="60"><match type="string" offset="0" value="\\x03\\xd9\\xa2\\x9a\\x67\\xfb\\x4b\\xb5"/></magic><glob pattern="*.kdbx"/></mime-type>\n</mime-info>\n' > "$R/usr/share/mime/packages/djetos-clef.xml"; chroot "$R" update-mime-database /usr/share/mime
printf '[Desktop Entry]\nType=Application\nName=Le greffier\nComment=Remplir et signer un PDF, écrire une lettre, faire un CV\nExec=/usr/local/bin/djet-greffier %%F\nIcon=djet-greffier\nCategories=Office;\nMimeType=application/pdf;\nKeywords=pdf;signer;signature;formulaire;lettre;cv;fusionner;\n' > "$R/usr/share/applications/djet-greffier.desktop"
mkdir -p "$R/usr/share/djetos/interprete"; install -m644 files/interprete/* "$R/usr/share/djetos/interprete/"
printf '[Desktop Entry]\nType=Application\nName=L’interprète\nComment=Traduire un texte, un document ou l’écran, sans Internet (Windows + T)\nExec=/usr/local/bin/djet-interprete %%F\nIcon=djet-interprete\nCategories=Office;Utility;\nKeywords=traduire;traduction;traducteur;langue;anglais;translate;\n' > "$R/usr/share/applications/djet-interprete.desktop"
printf '[Desktop Entry]\nType=Application\nName=Le salon\nComment=Voir ses proches en vidéo\nExec=/usr/local/bin/djet-salon\nIcon=djet-salon\nCategories=Network;VideoConference;\nKeywords=appel;vidéo;visio;appeler;caméra;famille;visioconférence;call;\n' > "$R/usr/share/applications/djet-salon.desktop"
printf '[Desktop Entry]\nType=Application\nName=Le foyer\nComment=Les lampes, les prises, le chauffage et les volets de la maison\nExec=/usr/local/bin/djet-foyer\nIcon=djet-foyer\nCategories=Utility;\nKeywords=domotique;lampe;lumière;prise;chauffage;volet;maison;connectée;hue;ikea;shelly;home assistant;smart home;\n' > "$R/usr/share/applications/djet-foyer.desktop"
printf '[Desktop Entry]\nType=Application\nName=Le pinceau\nComment=Retoucher une photo, enlever un fond, faire une affiche\nExec=/usr/local/bin/djet-pinceau %%f\nIcon=djet-pinceau\nCategories=Graphics;\nMimeType=application/x-djetos-affiche;image/jpeg;image/png;image/webp;image/heif;image/avif;image/tiff;image/bmp;\nKeywords=photo;retouche;recadrer;fond;détourer;gomme;affiche;flyer;invitation;canva;photoshop;paint;gimp;\n' > "$R/usr/share/applications/djet-pinceau.desktop"
printf '<?xml version="1.0" encoding="UTF-8"?>\n<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">\n<mime-type type="application/x-djetos-affiche"><comment>Affiche</comment><comment xml:lang="en">Poster</comment><icon name="djet-pinceau"/><glob pattern="*.affiche"/></mime-type>\n</mime-info>\n' > "$R/usr/share/mime/packages/djetos-pinceau.xml"; chroot "$R" update-mime-database /usr/share/mime
printf '[Desktop Entry]\nType=Application\nName=L’orchestre\nComment=Les fenêtres se rangent, chaque activité a son bureau\nExec=/usr/local/bin/djet-orchestre\nIcon=djet-orchestre\nCategories=Settings;Utility;\nKeywords=fenêtre;bureau;activité;ranger;côte à côte;mosaïque;espace de travail;snap;workspace;tiling;\n' > "$R/usr/share/applications/djet-orchestre.desktop"
printf '[Desktop Entry]\nType=Application\nName=Le turbo\nComment=Chaque jeu trouve son meilleur réglage\nExec=/usr/local/bin/djet-turbo\nIcon=djet-turbo\nCategories=Settings;Utility;\nKeywords=jeu;fps;fluide;lag;saccade;images par seconde;performance;proton;steam;gamescope;boost;\n' > "$R/usr/share/applications/djet-turbo.desktop"
printf '[Desktop Entry]\nType=Application\nName=L’économe\nComment=Plus d’autonomie, moins de courant, des chiffres clairs\nExec=/usr/local/bin/djet-econome\nIcon=djet-econome\nCategories=Settings;Utility;\nKeywords=batterie;autonomie;énergie;électricité;consommation;watt;kwh;charge;veille;luminosité;économie;battery;power;\n' > "$R/usr/share/applications/djet-econome.desktop"
printf '[Desktop Entry]\nType=Application\nName=Le bazar\nComment=Les créations des autres, à ajouter d’un clic\nExec=/usr/local/bin/djet-bazar %%f\nIcon=djet-bazar\nCategories=Settings;Utility;\nMimeType=application/x-djetos-creation;\nKeywords=création;partager;fond d’écran;paysage;affiche;application;carte;communauté;modèle;télécharger;wallpaper;share;\n' > "$R/usr/share/applications/djet-bazar.desktop"
printf '<?xml version="1.0" encoding="UTF-8"?>\n<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">\n<mime-type type="application/x-djetos-creation"><comment>Création DjetOS</comment><comment xml:lang="en">DjetOS creation</comment><icon name="djet-bazar"/><glob pattern="*.djet"/><glob pattern="*.djet.json" weight="80"/></mime-type>\n</mime-info>\n' > "$R/usr/share/mime/packages/djetos-bazar.xml"; chroot "$R" update-mime-database /usr/share/mime
# L'envol : l'affichage Wayland, au choix. Les vieux outils de X11 y sont remplacés par « outil », et la session d'Xfce par la nôtre
mkdir -p "$R/usr/share/djetos/protocoles" "$R/usr/share/djetos/envol" "$R/usr/share/wayland-sessions"; (cd files/protocoles; find . -name '*.py' -exec install -Dm644 {} "$R/usr/share/djetos/protocoles/{}" \;)
for f in files/verrou/*.mo; do install -Dm644 $f "$R/usr/share/locale-langpack/$(basename $f .mo)/LC_MESSAGES/gtklock.mo"; done
install -m755 files/envol/outil "$R/usr/share/djetos/envol/outil"; for n in xdotool xrandr xwininfo xclip xset setxkbmap xprop xflock4 xfce4-screenshooter; do ln -sfn outil "$R/usr/share/djetos/envol/$n"; done
printf '[Desktop Entry]\nType=Application\nName=DjetOS, nouvel affichage\nName[en]=DjetOS, new display\nName[es]=DjetOS, nueva pantalla\nName[de]=DjetOS, neue Anzeige\nName[it]=DjetOS, nuovo schermo\nComment=Wayland : plus fluide et plus sûr\nExec=/usr/local/bin/djet-envol-session\nTryExec=labwc\nDesktopNames=XFCE\n' > "$R/usr/share/wayland-sessions/djetos-envol.desktop"
for f in xfce-wayland labwc; do g=/usr/share/wayland-sessions/$f.desktop; [ ! -e "$R$g" ] || chroot "$R" dpkg-divert --quiet --local --rename --divert $g.djetos-orig --add $g; done
printf '[Desktop Entry]\nType=Application\nName=L’envol\nComment=Un affichage nouvelle génération, plus fluide et plus sûr\nExec=/usr/local/bin/djet-envol\nIcon=djet-envol\nCategories=Settings;\nKeywords=wayland;x11;écran;affichage;session;fluide;déchirure;tearing;labwc;display;\n' > "$R/usr/share/applications/djet-envol.desktop"
mkdir -p "$R/usr/share/fonts/djetos"; install -m644 files/polices/* "$R/usr/share/fonts/djetos/"; chroot "$R" fc-cache -f >/dev/null 2>&1 || true
printf '[Desktop Entry]\nType=Application\nName=L’étincelle\nName[en]=The Spark\nName[es]=La Chispa\nName[ar]=الشرارة\nComment=Décris une petite application, DjetOS la fabrique\nExec=/usr/local/bin/djet-etincelle\nIcon=applications-development\nCategories=Utility;\nKeywords=créer;application;carnet;calculatrice;minuteur;compteur;\n' > "$R/usr/share/applications/djet-etincelle.desktop"
printf '[Desktop Entry]\nType=Application\nName=Le mentor\nName[en]=The Mentor\nName[es]=El Mentor\nName[ar]=المرشد\nComment=Réviser, apprendre à coder, se faire aider pour les devoirs\nExec=/usr/local/bin/djet-mentor %%f\nIcon=accessories-dictionary\nCategories=Education;\nKeywords=école;devoirs;réviser;cartes;python;coder;leçon;\n' > "$R/usr/share/applications/djet-mentor.desktop"
printf '[Desktop Entry]\nType=Application\nName=L’arcade\nName[en]=The Arcade\nName[es]=El Salón Arcade\nName[ar]=صالة الألعاب\nComment=Tous tes jeux au même endroit, et tes manettes\nExec=/usr/local/bin/djet-arcade\nIcon=input-gaming\nCategories=Game;\nKeywords=jeu;jeux;manette;steam;epic;gog;console;rétro;\n' > "$R/usr/share/applications/djet-arcade.desktop"
printf '[Desktop Entry]\nType=Application\nName=Le studio\nName[en]=The Studio\nName[es]=El Estudio\nName[ar]=الاستوديو\nComment=Filmer l’écran, couper une vidéo, ajouter sa voix\nExec=/usr/local/bin/djet-studio %%F\nIcon=camera-video\nTryExec=ffmpeg\nCategories=AudioVideo;Video;AudioVideoEditing;\nMimeType=video/mp4;video/x-matroska;video/quicktime;video/webm;\nKeywords=filmer;écran;vidéo;couper;montage;enregistrer;\n' > "$R/usr/share/applications/djet-studio.desktop"
printf '[Desktop Entry]\nType=Application\nName=Le majordome\nName[en]=The Butler\nName[es]=El Mayordomo\nName[ar]=كبير الخدم\nComment=Ta journée préparée : météo, programme, échéances\nExec=/usr/local/bin/djet-majordome\nIcon=weather-few-clouds\nCategories=Office;\nKeywords=meteo;météo;journée;matin;programme;\n' > "$R/usr/share/applications/djet-majordome.desktop"
printf '[Desktop Entry]\nType=Application\nName=L’album\nName[en]=The Album\nName[es]=El Álbum\nName[ar]=الألبوم\nComment=Photos par date et par lieu, sans doublons\nExec=/usr/local/bin/djet-album\nIcon=multimedia-photo-manager\nCategories=Graphics;Photography;\nKeywords=photo;image;souvenir;doublon;importer;carte;\n' > "$R/usr/share/applications/djet-album.desktop"
printf '[Desktop Entry]\nType=Application\nName=Le trésor\nName[en]=The Treasure\nName[es]=El Tesoro\nName[ar]=الكنز\nComment=Factures classées et budget\nExec=/usr/local/bin/djet-tresor %%F\nIcon=wallet-open\nCategories=Office;Finance;\nMimeType=application/pdf;image/jpeg;image/png;\nKeywords=facture;budget;banque;compte;garantie;papiers;abonnement;\n' > "$R/usr/share/applications/djet-tresor.desktop"
[ -e "$R/usr/share/glib-2.0/schemas/org.gnome.evolution-data-server.calendar.gschema.xml" ] && { printf '[org.gnome.evolution-data-server.calendar]\nnotify-enable-display=false\nnotify-enable-audio=false\n' > "$R/usr/share/glib-2.0/schemas/95_djetos.gschema.override"; }
printf '[org.gnome.desktop.interface]\ncolor-scheme='"'prefer-dark'"'\n' > "$R/usr/share/glib-2.0/schemas/96_djetos-sombre.gschema.override"; chroot "$R" glib-compile-schemas /usr/share/glib-2.0/schemas 2>/dev/null
# alertes de l'agenda : celles d'Evolution garderaient 120 Mo en mémoire toute la journée
printf '[Desktop Entry]\nType=Application\nName=Evolution\nHidden=true\n' > "$R/etc/xdg/xdg-xfce/autostart/org.gnome.Evolution-alarm-notify.desktop"
printf '[Unit]\nDescription=Alertes de l’agenda\nConditionPathExists=%%h/.config/djetos-agenda\n[Service]\nType=oneshot\nExecStart=/usr/local/bin/djet-plume --alertes\n' > "$R/etc/systemd/user/djet-plume.service"
printf '[Unit]\nDescription=Alertes de l’agenda\n[Timer]\nOnStartupSec=40\nOnCalendar=*:02\n[Install]\nWantedBy=timers.target\n' > "$R/etc/systemd/user/djet-plume.timer"
printf '[Unit]\nDescription=Échéances à venir\nConditionPathExists=%%h/.local/share/djetos/tresor.db\n[Service]\nType=oneshot\nExecStart=/usr/local/bin/djet-tresor --rappels\n' > "$R/etc/systemd/user/djet-tresor.service"
printf '[Unit]\nDescription=Échéances à venir\n[Timer]\nOnCalendar=*-*-* 09:30\nPersistent=true\nRandomizedDelaySec=60\n[Install]\nWantedBy=timers.target\n' > "$R/etc/systemd/user/djet-tresor.timer"
printf '[Unit]\nDescription=La journée préparée\n[Service]\nType=exec\nKillMode=process\nExecStart=/usr/local/bin/djet-majordome --matin\n' > "$R/etc/systemd/user/djet-majordome.service"
printf '[Unit]\nDescription=La journée préparée\n[Timer]\nOnCalendar=*-*-* 05:00\nPersistent=true\nRandomizedDelaySec=120\n[Install]\nWantedBy=timers.target\n' > "$R/etc/systemd/user/djet-majordome.timer"
printf '[Unit]\nDescription=Copie de secours\nConditionPathExists=%%h/.config/djetos/phenix.json\n[Service]\nType=oneshot\nNice=15\nIOSchedulingClass=idle\nSuccessExitStatus=1\nExecStart=/usr/local/bin/djet-phenix --auto\n' > "$R/etc/systemd/user/djet-phenix.service"
printf '[Unit]\nDescription=Copie de secours\n[Timer]\nOnStartupSec=15min\nOnUnitActiveSec=2h\n[Install]\nWantedBy=timers.target\n' > "$R/etc/systemd/user/djet-phenix.timer"
mkdir -p "$R/etc/systemd/user/default.target.wants"; ln -sf ../djet-nuee.service "$R/etc/systemd/user/default.target.wants/"
chroot "$R" systemctl enable djet-suite.service djet-socle.service; chroot "$R" djet-vitesse systeme
# premier démarrage : Windows doit figurer au menu s'il est présent
cat > "$R/usr/local/bin/djet-premier" <<'O'
#!/bin/sh
touch /var/lib/djetos-premier
mkdir -p /var/lib/djetos; [ -e /var/lib/djetos/histoire ] || printf '%s\t%s\n' "$(date +%s)" "$(dpkg-query -W -f '${Version}' djetos)" > /var/lib/djetos/histoire
# Timeshift choisirait sinon la petite partition /boot
if [ ! -e /etc/timeshift/timeshift.json ]; then
  sed "s/\"backup_device_uuid\" : \"\"/\"backup_device_uuid\" : \"$(findmnt -no UUID /)\"/" /etc/timeshift/default.json > /etc/timeshift/timeshift.json
  [ "$(findmnt -no FSTYPE /)" = btrfs ] && sed -i 's/"btrfs_mode" : "false"/"btrfs_mode" : "true"/' /etc/timeshift/timeshift.json
fi
[ -e /boot/grub/grub.cfg ] || exit 0
if [ -n "$(os-prober 2>/dev/null)" ] && ! grep -qi "windows" /boot/grub/grub.cfg; then update-grub; fi
O
chmod +x "$R/usr/local/bin/djet-premier"
printf '[Unit]\nDescription=Premier démarrage de DjetOS\nConditionPathExists=!/var/lib/djetos-premier\nConditionKernelCommandLine=!boot=casper\nAfter=multi-user.target\n[Service]\nType=oneshot\nExecStart=/usr/local/bin/djet-premier\n[Install]\nWantedBy=graphical.target\n' > "$R/etc/systemd/system/djet-premier.service"
chroot "$R" systemctl enable djet-premier.service
mkdir -p "$R/etc/lightdm/lightdm.conf.d"; printf '[Seat:*]\nuser-session=xfce\nsession-cleanup-script=/usr/local/bin/djet-partage\n' > "$R/etc/lightdm/lightdm.conf.d/50-djetos.conf"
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
sed -i "s/=noble/=$BASE/" "$R/usr/lib/os-release"; ln -s ../usr/lib/os-release "$R/etc/os-release"
printf 'DjetOS 1.0 \\n \\l\n' > "$R/etc/issue"

# --- 0.2 corrections ---
mkdir -p "$R/etc/NetworkManager/conf.d" "$R/etc/netplan"
: > "$R/etc/NetworkManager/conf.d/10-globally-managed-devices.conf"
printf 'network:\n  version: 2\n  renderer: NetworkManager\n' > "$R/etc/netplan/01-network-manager-all.yaml"
chmod 600 "$R/etc/netplan/01-network-manager-all.yaml"

# volume dans la barre
P="$R/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml"
grep -q pulseaudio "$P" || sed -i 's|<value type="int" value="4"/><value type="int" value="5"/>|<value type="int" value="4"/><value type="int" value="6"/><value type="int" value="5"/>|; s|<property name="plugin-5" type="string" value="clock"/>|<property name="plugin-5" type="string" value="clock"/>\n<property name="plugin-6" type="string" value="pulseaudio"/>|' "$P"
# date de l'horloge écrite comme dans le pays (29/12/2026, 29.12.2026…)
grep -q digital-date-format "$P" || sed -i 's|<property name="\(plugin-[0-9]*\)" type="string" value="clock"/>|<property name="\1" type="string" value="clock"><property name="digital-date-format" type="string" value="%x"/></property>|' "$P"

# --- 0.3 identité ---
B="$R/usr/share/djetos"; mkdir -p "$B"
python3 horizon.py "$B"; python3 -W ignore identite.py "$B"
for l in "wallpaper.png nuit" "wallpaper-clair.png jour" "connexion.png soir"; do set -- $l; ln -sf "horizon-$2.jpg" "$B/$1"; done      # les anciens noms restent : ceux qui mettent à jour voient le nouveau paysage
mkdir -p "$R/etc/lightdm/lightdm-gtk-greeter.conf.d" "$R/etc/xdg/autostart" "$R/usr/local/bin"
cat > "$R/etc/lightdm/lightdm-gtk-greeter.conf.d/50-djetos.conf" <<'O'
[greeter]
user-background=false
background=/usr/share/djetos/connexion.png
theme-name=DjetOS-Sombre
font-name=Inter 11
icon-theme-name=Papirus-Dark
indicators=~host;~spacer;~clock;~spacer;~session;~a11y;~power
reader=orca
keyboard=onboard
a11y-states=
O
install -m755 files/djet-session "$R/usr/local/bin/djet-session"
printf '[Desktop Entry]\nType=Application\nName=DjetOS\nExec=/usr/local/bin/djet-session\n' > "$R/etc/xdg/autostart/djetos.desktop"
X="$R/etc/xdg/xfce4/xfconf/xfce-perchannel-xml"
grep -q button-icon "$X/xfce4-panel.xml" || sed -i 's|<property name="plugin-1" type="string" value="whiskermenu"/>|<property name="plugin-1" type="string" value="whiskermenu"><property name="button-icon" type="string" value="/usr/share/djetos/logo.png"/></property>|' "$X/xfce4-panel.xml"
T="$R/usr/share/plymouth/themes/djetos"; mkdir -p "$T"; cp "$B/anneau.png" "$B/satellite.png" "$B/phrase.png" "$B/champ.png" "$B/point.png" "$B/passage.png" "$B/plein.png" "$B/vide.png" "$B/planete.png" "$T/"
cat > "$T/djetos.plymouth" <<'O'
[Plymouth Theme]
Name=DjetOS
ModuleName=script
[script]
ImageDir=/usr/share/plymouth/themes/djetos
ScriptFile=/usr/share/plymouth/themes/djetos/djetos.script
O
cat > "$T/djetos.script" <<'O'
Window.SetBackgroundTopColor(0.02, 0.03, 0.09);
Window.SetBackgroundBottomColor(0.08, 0.11, 0.31);
terre = Image("planete.png"); terre = terre.Scale(Window.GetWidth(), Math.Int(Window.GetWidth() / 5));
pl = Sprite(terre); pl.SetPosition(0, Window.GetHeight() - terre.GetHeight(), -5);
logo = Image("anneau.png");
s = Sprite(logo);
s.SetX(Window.GetWidth() / 2 - logo.GetWidth() / 2);
s.SetY(Window.GetHeight() / 2 - logo.GetHeight() / 2);
cx = Window.GetWidth() / 2;
cy = Window.GetHeight() / 2;
sat = Image("satellite.png"); ss = Sprite(sat); ss.SetZ(5);
angle = -0.785;
fun tourne() {
  angle += 0.045;
  ss.SetX(cx + Math.Cos(angle) * 119 - sat.GetWidth() / 2);
  ss.SetY(cy + Math.Sin(angle) * 119 - sat.GetHeight() / 2);
}
Plymouth.SetRefreshFunction(tourne);
base = Window.GetHeight() / 2 + logo.GetHeight() / 2;
phrase = Image("phrase.png"); champ = Image("champ.png"); point = Image("point.png");
sp = Sprite(phrase); sp.SetPosition(cx - phrase.GetWidth() / 2, base + 24, 1); sp.SetOpacity(0);
sc = Sprite(champ); sc.SetPosition(cx - champ.GetWidth() / 2, base + 78, 1); sc.SetOpacity(0);
points = [];
fun demande(texte, n) {
  sp.SetOpacity(1); sc.SetOpacity(1);
  for (i = 0; i < 20; i++) {
    if (!points[i]) {
      points[i] = Sprite(point);
      points[i].SetPosition(cx - champ.GetWidth() / 2 + 12 + i * 20, base + 97, 2);
    }
    if (i < n) points[i].SetOpacity(1); else points[i].SetOpacity(0);
  }
}
fun normal() {
  sp.SetOpacity(0); sc.SetOpacity(0);
  for (i = 0; points[i]; i++) points[i].SetOpacity(0);
}
Plymouth.SetDisplayPasswordFunction(demande);
Plymouth.SetDisplayNormalFunction(normal);
texte = Image("passage.png"); plein = Image("plein.png");   # déclarés ici : une variable créée dans une fonction disparaît avec elle
st = Sprite(texte); st.SetPosition(cx - texte.GetWidth() / 2, base + 50, 1); st.SetOpacity(0);
fv = Sprite(Image("vide.png").Scale(400, 8)); fv.SetPosition(cx - 200, base + 24, 1); fv.SetOpacity(0);
fp = Sprite(); fp.SetPosition(cx - 200, base + 24, 2);
fun passage(p) {
  st.SetOpacity(1); fv.SetOpacity(1);
  l = Math.Int(p * 4); if (l < 2) l = 2;
  fp.SetImage(plein.Scale(l, 8));
}
Plymouth.SetSystemUpdateFunction(passage);
O

# --- 2.1 thème DjetOS, dérivé d'Arc (GPL-3) avec les couleurs de la marque
for t in "Arc-Dark DjetOS-Sombre sombre" "Arc-Lighter DjetOS-Clair clair"; do set -- $t
  D="$R/usr/share/themes/$2"; rm -rf "$D"; cp -a "$R/usr/share/themes/$1" "$D"
  sed -i "s/^Name=.*/Name=$2/; s/^GtkTheme=.*/GtkTheme=$2/; s/^MetacityTheme=.*/MetacityTheme=$2/" "$D/index.theme"
  python3 -I theme.py "$D" "$3"
done
XX="$R/etc/xdg/xfce4/xfconf/xfce-perchannel-xml"; sed -i '/Super&gt;Tab.*switch_window_key/d' "$XX/xfce4-keyboard-shortcuts.xml"; sed -i 's/value="Arc-Dark"/value="DjetOS-Sombre"/' "$XX/xsettings.xml"; grep -q FontName "$XX/xsettings.xml" || sed -i 's|</property></channel>|</property>\n<property name="Gtk" type="empty"><property name="FontName" type="string" value="Inter 10"/></property></channel>|' "$XX/xsettings.xml"
printf '<?xml version="1.0" encoding="UTF-8"?>\n<channel name="xfwm4" version="1.0"><property name="general" type="empty"><property name="theme" type="string" value="DjetOS-Sombre"/><property name="title_font" type="string" value="Inter Semi-Bold 10"/><property name="title_alignment" type="string" value="center"/><property name="button_layout" type="string" value="O|HMC"/><property name="wrap_windows" type="bool" value="false"/><property name="workspace_count" type="int" value="1"/></property></channel>\n' > "$XX/xfwm4.xml"
printf '<?xml version="1.0" encoding="UTF-8"?>\n<channel name="xfce4-terminal" version="1.0"><property name="color-foreground" type="string" value="#e6ebff"/><property name="color-background" type="string" value="#0d1233"/><property name="color-cursor" type="string" value="#2ab4ea"/><property name="color-palette" type="string" value="#1b1f4c;#f0647c;#4ade80;#fbbf24;#5b8df6;#c084fc;#38c6f0;#c3cdf5;#59629e;#ff8fa3;#86efac;#fde047;#8fb3ff;#d8b4fe;#7ddcf7;#ffffff"/><property name="scrolling-bar" type="string" value="TERMINAL_SCROLLBAR_NONE"/></channel>\n' > "$XX/xfce4-terminal.xml"
sed -i 's/^theme-name=.*/theme-name=DjetOS-Sombre/' "$R/etc/lightdm/lightdm-gtk-greeter.conf.d/50-djetos.conf"
# avant que les réglages ne soient lus, Xfce cherche l'image de Xubuntu : sans elle, la première ouverture commençait sur un écran noir
mkdir -p "$R/usr/share/xfce4/backdrops"; ln -sfn /usr/share/djetos/wallpaper.png "$R/usr/share/xfce4/backdrops/xubuntu-wallpaper.png"
# le fond par défaut d'XFCE devient celui de DjetOS, même après une mise à jour
D=/usr/share/backgrounds/xfce; F=$(strings "$R/usr/bin/xfdesktop" | grep -m1 "^$D/" || true)
if [ -n "$F" ] && ! grep -qF "$F" "$R/var/lib/dpkg/diversions"; then chroot "$R" dpkg-divert --local --rename --divert "$F.orig" --add "$F"; fi
[ -n "$F" ] && ln -sf /usr/share/djetos/wallpaper.png "$R$F"
# --- 2.5 menu de démarrage aux couleurs de DjetOS
mkdir -p "$R/etc/grub.d"
cat > "$R/etc/grub.d/06_djetos" <<'O'
#!/bin/sh
cat <<'E'
set color_normal=light-gray/black
set color_highlight=white/blue
set menu_color_normal=white/black
set menu_color_highlight=white/blue
E
O
chmod +x "$R/etc/grub.d/06_djetos"
G="$B/grub"; mkdir -p "$G"; mv "$B/grub-fond.jpg" "$G/fond.jpg"; for x in "$B"/grub-choix_*.png; do mv "$x" "$G/${x##*/grub-}"; done
cat > "$G/theme.txt" <<'O'
# le menu de démarrage DjetOS ; aucune police jointe : avec Secure Boot, GRUB n'accepte que la sienne
title-text: ""
desktop-image: "fond.jpg"
desktop-image-scale-method: "crop"
desktop-color: "#050817"
terminal-left: "0"
terminal-top: "0"
terminal-width: "100%"
terminal-height: "100%"
terminal-border: "0"
+ boot_menu {
  left = 50%-300
  top = 42%
  width = 600
  height = 40%
  item_color = "#c3cdf5"
  selected_item_color = "#ffffff"
  item_height = 24
  item_padding = 8
  item_spacing = 26
  scrollbar = false
  selected_item_pixmap_style = "choix_*.png"
}
+ label {
  id = "__timeout__"
  left = 0
  top = 92%
  width = 100%
  align = "center"
  color = "#8f9bd0"
  text = "%d s"
}
O

if [ "$VARIANTE" != pi ]; then   # pas d'installateur ni de GRUB sur Raspberry Pi
# --- 0.5 installateur ---
C="$R/etc/calamares"; mkdir -p "$C/modules" "$C/branding/djetos"
cp "$B/logo.png" "$C/branding/djetos/"; cp files/installateur.qss "$C/branding/djetos/stylesheet.qss"; cp files/installateur-bas.png "$C/branding/djetos/bas.png"; python3 -c 'import sys; from PIL import Image; Image.open(sys.argv[1]).resize((1600, 900)).crop((0, 330, 1600, 900)).save(sys.argv[2], quality=90)' "$B/horizon-nuit.jpg" "$C/branding/djetos/fond.jpg"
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
  productWelcome: fond.jpg
slideshow: show.qml
slideshowAPI: 2
style:
  SidebarBackground: "#0d1233"
  SidebarText: "#ffffff"
  SidebarBackgroundCurrent: "#2563c9"
  SidebarTextCurrent: "#ffffff"
O
cat > "$C/branding/djetos/show.qml" <<'O'
import QtQuick 2.0
import calamares.slideshow 1.0
Presentation {
    id: p
    Timer { interval: 14000; running: true; repeat: true; onTriggered: p.goToNextSlide() }
    Rectangle { anchors.fill: parent; z: -1; gradient: Gradient { GradientStop { position: 0; color: "#050817" } GradientStop { position: 1; color: "#151c4e" } } }
    Image { anchors.fill: parent; z: -1; source: "fond.jpg"; fillMode: Image.PreserveAspectCrop; verticalAlignment: Image.AlignBottom }
    property var pages: ({
        fr: [["Bienvenue dans DjetOS", "L'installation prend quelques minutes. Laisse-la travailler."], ["Un problème ? Écris-le.", "« Je n'ai plus de son », « mon PC rame » : La voix comprend et propose la réparation."], ["Choisis tes logiciels", "Bureau, création, jeu, développement, école : un clic installe ce qu'il faut."], ["Tes logiciels Windows aussi", "Double-clique sur un .exe, DjetOS s'occupe du reste. Tous ne sont pas compatibles."], ["Jamais coincé", "Un point de retour est créé avant chaque mise à jour."]],
        en: [["Welcome to DjetOS", "Installation takes a few minutes. Just let it work."], ["A problem? Write it down.", "\"I have no sound\", \"my PC is slow\": The Voice understands and offers a fix."], ["Choose your software", "Office, creation, gaming, development, school: one click installs what you need."], ["Your Windows software too", "Double-click an .exe and DjetOS does the rest. Not all are compatible."], ["Never stuck", "A restore point is created before every update."]],
        es: [["Bienvenido a DjetOS", "La instalación tarda unos minutos. Déjala trabajar."], ["¿Un problema? Escríbelo.", "«No tengo sonido», «mi PC va lento»: La Voz entiende y propone la reparación."], ["Elige tus programas", "Oficina, creación, juegos, desarrollo, escuela: un clic instala lo necesario."], ["También tus programas de Windows", "Haz doble clic en un .exe y DjetOS hace el resto. No todos son compatibles."], ["Nunca atascado", "Se crea un punto de restauración antes de cada actualización."]],
        ar: [["مرحبًا بك في DjetOS", "يستغرق التثبيت بضع دقائق. دعه يعمل."], ["مشكلة؟ اكتبها.", "«لا يوجد صوت»، «جهازي بطيء»: الصوت يفهم ويقترح الإصلاح."], ["اختر برامجك", "مكتب، إبداع، ألعاب، تطوير، مدرسة: نقرة واحدة تكفي."], ["وبرامج ويندوز أيضًا", "انقر مرتين على ملف .exe وسيتكفل DjetOS بالباقي. ليست كلها متوافقة."], ["لن تعلق أبدًا", "تُنشأ نقطة استعادة قبل كل تحديث."]],
        de: [["Willkommen bei DjetOS", "Die Installation dauert ein paar Minuten. Lass sie einfach laufen."], ["Ein Problem? Schreib es auf.", "„Ich habe keinen Ton“, „mein PC ist langsam“: Die Stimme versteht dich und schlägt eine Lösung vor."], ["Wähl deine Programme", "Büro, Kreatives, Spiele, Entwicklung, Schule: Ein Klick installiert das Nötige."], ["Auch deine Windows-Programme", "Doppelklick auf eine .exe, DjetOS macht den Rest. Nicht alle sind kompatibel."], ["Nie festgefahren", "Vor jedem Update wird ein Wiederherstellungspunkt angelegt."]],
        it: [["Benvenuto in DjetOS", "L'installazione richiede qualche minuto. Lasciala lavorare."], ["Un problema? Scrivilo.", "«Non ho più audio», «il mio PC è lento»: La Voce capisce e propone la riparazione."], ["Scegli i tuoi programmi", "Ufficio, creatività, giochi, sviluppo, scuola: un clic installa ciò che serve."], ["Anche i tuoi programmi Windows", "Fai doppio clic su un .exe, DjetOS pensa al resto. Non tutti sono compatibili."], ["Mai bloccato", "Prima di ogni aggiornamento viene creato un punto di ripristino."]],
        pt: [["Bem-vindo ao DjetOS", "A instalação demora alguns minutos. Deixa-a trabalhar."], ["Um problema? Escreve-o.", "«Fiquei sem som», «o meu PC está lento»: A Voz percebe e propõe a reparação."], ["Escolhe os teus programas", "Escritório, criação, jogos, programação, escola: um clique instala o que é preciso."], ["Os teus programas Windows também", "Faz duplo clique num .exe, o DjetOS trata do resto. Nem todos são compatíveis."], ["Nunca ficas preso", "É criado um ponto de restauro antes de cada atualização."]],
        nl: [["Welkom bij DjetOS", "De installatie duurt een paar minuten. Laat hem rustig werken."], ["Een probleem? Schrijf het op.", "‘Ik heb geen geluid’, ‘mijn pc is traag’: De Stem begrijpt het en stelt een oplossing voor."], ["Kies je programma's", "Kantoor, creatief, games, ontwikkeling, school: één klik installeert wat je nodig hebt."], ["Ook je Windows-programma's", "Dubbelklik op een .exe en DjetOS doet de rest. Niet alles is compatibel."], ["Nooit vast", "Voor elke update wordt een herstelpunt gemaakt."]],
        pl: [["Witaj w DjetOS", "Instalacja trwa kilka minut. Pozwól jej działać."], ["Problem? Napisz o nim.", "„Nie mam dźwięku”, „mój komputer działa wolno”: Głos rozumie i proponuje naprawę."], ["Wybierz swoje programy", "Biuro, twórczość, gry, programowanie, szkoła: jedno kliknięcie instaluje to, co trzeba."], ["Także programy z Windows", "Kliknij dwukrotnie plik .exe, a DjetOS zajmie się resztą. Nie wszystkie są zgodne."], ["Nigdy w kropce", "Przed każdą aktualizacją powstaje punkt przywracania."]],
        tr: [["DjetOS'a hoş geldin", "Kurulum birkaç dakika sürer. Bırak çalışsın."], ["Bir sorun mu var? Yaz.", "“Ses yok”, “bilgisayarım yavaş”: Ses anlar ve onarım önerir."], ["Yazılımlarını seç", "Ofis, yaratıcılık, oyun, geliştirme, okul: tek tıkla gerekenler kurulur."], ["Windows yazılımların da", "Bir .exe dosyasına çift tıkla, gerisini DjetOS halleder. Hepsi uyumlu değildir."], ["Asla takılıp kalma", "Her güncellemeden önce bir geri dönüş noktası oluşturulur."]]
    })
    property var ici: pages[Qt.locale().name.substring(0, 2)] || pages.en
    Repeater { model: 5
        Slide { anchors.fill: parent
            Column { anchors.centerIn: parent; width: parent.width * 0.8; spacing: 22
                Image { source: "logo.png"; width: 84; height: 84; anchors.horizontalCenter: parent.horizontalCenter }
                Text { text: p.ici[index][0]; color: "#ffffff"; font.pixelSize: 32; font.bold: true; width: parent.width; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter }
                Text { text: p.ici[index][1]; color: "#cdd6f2"; font.pixelSize: 19; width: parent.width; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter }
            } } }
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
enableLuksAutomatedPartitioning: true
luksGeneration: luks2
defaultFileSystemType: "btrfs"
availableFileSystemTypes: [ "btrfs", "ext4" ]
partitionLayout:
  - name: "boot"          # jamais chiffrée : la phrase secrète se tape en français, pas dans GRUB
    filesystem: "ext4"
    noEncrypt: true
    mountPoint: "/boot"
    size: 1G
  - name: "root"          # btrfs : les jumeaux du miroir et les points de retour y sont instantanés
    filesystem: "btrfs"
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
btrfsSubvolumes:
  - { mountPoint: /, subvolume: /@ }
  - { mountPoint: /home, subvolume: /@home }
  - { mountPoint: /var/cache, subvolume: /@cache }
  - { mountPoint: /var/log, subvolume: /@log }
mountOptions:
  - filesystem: default
    options: [ defaults ]
  - filesystem: efi
    options: [ defaults, umask=0077 ]
  - filesystem: btrfs
    options: [ defaults, noatime, "compress=zstd:1" ]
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
  - "rm -rf /etc/skel/Desktop /etc/resolv.conf"
  - "ln -sf /run/systemd/resolve/stub-resolv.conf /etc/resolv.conf"
  - "DEBIAN_FRONTEND=noninteractive apt-get purge -y casper calamares"
  - "update-initramfs -c -k all"
  # profils de sécurité préparés ici : le premier démarrage n'attend plus
  - "-mount -t securityfs securityfs /sys/kernel/security"
  - "-apparmor_parser --write-cache --skip-kernel-load /etc/apparmor.d"
  - "-umount /sys/kernel/security"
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
GRUB_TIMEOUT=5
GRUB_DISABLE_OS_PROBER=false
GRUB_DISTRIBUTOR="DjetOS"
GRUB_CMDLINE_LINUX_DEFAULT="quiet splash"
GRUB_CMDLINE_LINUX=""
O
mkdir -p "$R/etc/skel/Desktop"
cat > "$R/etc/skel/Desktop/installer.desktop" <<'O'
[Desktop Entry]
Type=Application
Name=Installer DjetOS
Name[en]=Install DjetOS
Name[es]=Instalar DjetOS
Name[ar]=تثبيت DjetOS
Exec=djet-installer
Icon=/usr/share/djetos/logo.png
Terminal=false
O
chmod +x "$R/etc/skel/Desktop/installer.desktop"
fi

chroot "$R" env VARIANTE="$VARIANTE" BASE="$BASE" bash -euo pipefail <<'C'
if [ "$VARIANTE" != pi ]; then
update-alternatives --install /usr/share/plymouth/themes/default.plymouth default.plymouth /usr/share/plymouth/themes/djetos/djetos.plymouth 200
update-alternatives --set default.plymouth /usr/share/plymouth/themes/djetos/djetos.plymouth
update-initramfs -u
fi
# l'inventaire des lecteurs audio et vidéo, fait d'avance : sur un disque lent, la première musique attendait dix secondes. Ce qui dépend de la carte graphique ou d'une caméra reste à découvrir sur place
I=/tmp/inventaire; mkdir -p $I; G=$(echo /usr/lib/*/gstreamer-1.0); mkdir -p $I/apart
for p in nvcodec qsv va msdk vulkan v4l2codecs video4linux2 kms decklink uvcgadget uvch264 opengl; do [ ! -e $G/libgst$p.so ] || mv $G/libgst$p.so $I/apart/; done
HOME=$I python3 -c 'import gi; gi.require_version("Gst", "1.0"); from gi.repository import Gst; Gst.init(None)' >/dev/null 2>&1 || true
mv $I/apart/* $G/; mkdir -p /etc/skel/.cache; rm -rf /etc/skel/.cache/gstreamer-1.0; [ ! -d $I/.cache/gstreamer-1.0 ] || mv $I/.cache/gstreamer-1.0 /etc/skel/.cache/; chmod 700 /etc/skel/.cache; chmod -R a+rX /etc/skel/.cache/gstreamer-1.0 2>/dev/null || true; rm -rf /tmp/inventaire
apt-get clean
if [ "$VARIANTE" = legere ]; then rm -rf /var/lib/apt/lists/*; else
  appstreamcli refresh --force || true
  # listes de paquets : retéléchargées à la première mise à jour ; le catalogue de la boutique reste
  find /var/lib/apt/lists -type f \( -name '*_Packages' -o -name '*_Contents*' -o -name '*Translation*' \) -delete
fi
C
sed -i "s/1\.0/$V/g" "$R/usr/lib/os-release" "$R/etc/issue" $([ "$VARIANTE" = pi ] || echo "$R/etc/calamares/branding/djetos/branding.desc")
# Wi-Fi d'Intel : jusqu'à douze générations du même pilote par carte, le noyau n'en charge qu'une
if [ -d "$R/usr/lib/firmware/intel/iwlwifi" ]; then for f in $(python3 outils/wifi.py "$R"); do echo "path-exclude=$f" >> "$R/etc/dpkg/dpkg.cfg.d/djetos"; rm -f "$R$f"; done; fi
chroot "$R" dpkg-query -W -f '${Package}\n' | sort -u - files/paquets-noble.txt > "$R/usr/share/djetos/paquets-base.txt"      # les deux bases : le paquet djetos sert aussi aux PC restés en 24.04
# les outils appartiennent à un paquet : ils se mettent à jour sans réinstaller
install -Dm644 files/djetos-archive-keyring.gpg "$R/usr/share/keyrings/djetos-archive-keyring.gpg"
# chaque outil a son icône
mkdir -p "$R/usr/share/icons/hicolor/scalable/apps"; install -m644 files/icones/djet-*.svg "$R/usr/share/icons/hicolor/scalable/apps/"
for f in "$R"/usr/share/applications/djet-*.desktop; do n=$(basename "$f" .desktop); [ ! -e "files/icones/$n.svg" ] || sed -i "s|^Icon=.*|Icon=$n|" "$f"; done
python3 menus.py "$R"; ./paquet.sh; cp djetos_*_all.deb "$R/tmp/djetos.deb"; chroot "$R" dpkg -i /tmp/djetos.deb; rm -f "$R/var/lib/djetos/histoire"
rm -rf "$R/tmp/"* "$R/usr/sbin/policy-rc.d"
ln -sf /run/systemd/resolve/stub-resolv.conf "$R/etc/resolv.conf"
