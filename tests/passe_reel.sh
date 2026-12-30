# Le passe-mondes en vrai, sur une machine de GitHub : Android s'installe, démarre dans sa fenêtre, parle au clavier, au presse-papiers et aux fichiers, puis s'enlève sans rien laisser.  bash tests/passe_reel.sh
set -uo pipefail; cd "$(dirname "$(readlink -f "$0")")/.."; V=${VUES:-/tmp/vues}; mkdir -p "$V"; R=0
ok() { if [ "$1" = 0 ]; then echo "ok    $2"; else echo "RATÉ  $2"; R=1; fi; }
{ sudo apt-get update; sudo apt-get install -y "linux-modules-extra-$(uname -r)"; sudo apt-get install -y --no-install-recommends xvfb xfwm4 dbus-user-session xclip xdotool imagemagick x11-utils pipewire-pulse libgl1-mesa-dri python3-gi gir1.2-gtk-3.0 acl adwaita-icon-theme x11-xkb-utils librsvg2-common; } >/dev/null 2>&1
sudo mkdir -p /usr/share/djetos; sudo cp -r files/* /usr/share/djetos/; sudo install -m755 files/djet-passe-mondes files/djet-android files/djet-admin /usr/local/bin/; [ -f files/logo.png ] || convert -size 256x256 xc:'#22d3ee' /tmp/logo.png && sudo cp -n /tmp/logo.png /usr/share/djetos/ 2>/dev/null
printf '#!/bin/bash\nexec sudo env PKEXEC_UID=%s "$@"\n' "$(id -u)" | sudo tee /usr/local/bin/pkexec >/dev/null; sudo chmod 755 /usr/local/bin/pkexec; { sudo ufw allow 22/tcp; sudo ufw --force enable; sudo locale-gen fr_FR.UTF-8; } >/dev/null 2>&1
export DISPLAY=:9 XDG_RUNTIME_DIR=/run/user/$(id -u) LANG=fr_FR.UTF-8; sudo mkdir -p "$XDG_RUNTIME_DIR"; sudo chown "$(id -u)" "$XDG_RUNTIME_DIR"; sudo loginctl enable-linger "$USER"; sleep 2; export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; systemctl --user daemon-reload; systemctl --user start pipewire pipewire-pulse
Xvfb :9 -screen 0 1280x960x24 >/dev/null 2>&1 & sleep 2; xfwm4 >/dev/null 2>&1 & sleep 1; setxkbmap fr
vue() { import -window root "$V/$1.png"; }
A() { sudo /usr/bin/waydroid shell -- "$@"; }
P() { timeout 180 env PYTHONPATH=/usr/share/djetos /usr/bin/python3 -c "import djet_passe as P, sys, time; $1"; }
djet-passe-mondes >/dev/null 2>&1 & sleep 4; vue 1-installer; pkill -f bin/djet-passe-mondes
pkexec /usr/local/bin/djet-admin android installe "${IMAGE:-VANILLA}" fr-FR Europe/Paris 200 oui > "$V/installe.log" 2>&1; ok $? "Android installé, signature et empreintes vérifiées"; [ "$(P 'print(P.pret())')" = True ]; ok $? "tout est en place"
T=$SECONDS; P "P.ouvre('tout'); time.sleep(5)"; vue 2-attente; P "P.attend()"; ok $? "Android démarré en $((SECONDS-T)) s"; sleep 10; vue 3-accueil
echo "bonjour été" > ~/Android/a.txt; [ "$(A cat /sdcard/DjetOS/a.txt | tr -d '\r')" = "bonjour été" ]; ok $? "Android lit le dossier partagé"; A sh -c 'echo salut > /sdcard/DjetOS/b.txt'; [ "$(cat ~/Android/b.txt)" = salut ] && rm ~/Android/b.txt; ok $? "DjetOS lit et efface ce qu'Android y met"
P "P.fdroid()"; ok $? "F-Droid téléchargé, signature vérifiée, installé"; (djet-passe-mondes >/dev/null 2>&1 &); sleep 5; vue 4-applis; pkill -f bin/djet-passe-mondes
waydroid app launch org.lineageos.jelly 2>/dev/null; sleep 8; W=$(P "print(P.fenetre())"); X=$(xwininfo -id "$W" | awk '/Absolute upper-left X/{print $4}'); Y=$(xwininfo -id "$W" | awk '/Absolute upper-left Y/{print $4}')
copie() { xdotool key ctrl+a; sleep 1; xdotool key ctrl+c; sleep 3; timeout 5 xclip -selection clipboard -o; }
xdotool mousemove $((X+160)) $((Y+42)) click 1; sleep 3; xdotool key ctrl+a; xdotool type --delay 200 "azqwm é&ç à"; xdotool keydown 108 key 19 key 26 keyup 108; xdotool key 34; sleep .3; xdotool key 26; sleep 2; vue 5-clavier; C=$(copie); [ "$C" = "azqwm é&ç à@€ê" ]; ok $? "clavier français et copie depuis Android : « $C »"
echo -n "venu du bureau, été" | xclip -selection clipboard; sleep 2; xdotool key ctrl+a; xdotool key ctrl+v; sleep 2; xdotool key 53; sleep 1; vue 5b-colle; C=$(copie); [ "$C" = "venu du bureau, étéx" ]; ok $? "colle dans Android : « $C »"
(P "P.enleve('org.fdroid.fdroid')" &); sleep 8; vue 6-enlever; xdotool mousemove $((X+395)) $((Y+463)) click 1; sleep 6; P "sys.exit('org.fdroid.fdroid' in P.installees())"; ok $? "F-Droid enlevé"
[ "$IMAGE" = GAPPS ] 2>/dev/null && { P "sys.exit('com.android.vending' not in P.installees())"; ok $? "le Play Store est là"; pkexec /usr/local/bin/djet-admin android google; ok $? "numéro d'appareil"; waydroid app launch com.android.vending; sleep 15; vue 7-play; }
xdotool windowactivate "$W" key alt+F4; for _ in $(seq 60); do [ -z "$(P 'print(P.etat())')" ] && break; sleep 1; done; [ -z "$(pgrep -x sway)" ] && sudo lxc-ls -P /var/lib/waydroid/lxc -f | grep -q STOPPED; ok $? "fenêtre fermée, Android éteint"
T=$SECONDS; P "P.garde({'taille': 'tablette'}); P.ouvre('com.android.documentsui'); P.attend()"; ok $? "rouvert en tablette en $((SECONDS-T)) s"; sleep 10; vue 8-tablette; P "P.eteins()"; cp ~/.local/share/djetos/passe/{journal,session,ecran} "$V/"
pkexec /usr/local/bin/djet-admin android enleve > "$V/enleve.log" 2>&1; ok $? "Android enlevé"; [ ! -e /var/lib/waydroid ] && [ ! -e ~/.local/share/waydroid ] && [ ! -L ~/Android ] && [ ! -e /usr/local/bin/waydroid ] && ! ls ~/.local/share/applications/waydroid.* >/dev/null 2>&1 && ! sudo ufw status | grep -q waydroid0; ok $? "il ne reste rien"
sudo chown -R "$USER" "$V"; exit $R
