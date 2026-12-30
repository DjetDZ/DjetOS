mkdir -p vues; export DISPLAY=:9 XDG_RUNTIME_DIR=/run/user/$(id -u) LANG=fr_FR.UTF-8; sudo mkdir -p $XDG_RUNTIME_DIR; sudo chown $(id -u) $XDG_RUNTIME_DIR; sudo loginctl enable-linger $USER; sleep 2; export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus
systemctl --user daemon-reload; systemctl --user start pipewire pipewire-pulse
Xvfb :9 -screen 0 1280x960x24 >/dev/null 2>&1 & sleep 2; xfwm4 >/dev/null 2>&1 & sleep 1; setxkbmap fr
vue() { import -window root vues/$1.png; }
A() { sudo /usr/bin/waydroid shell -- "$@"; }
P() { timeout 120 env PYTHONPATH=/usr/share/djetos /usr/bin/python3 -c "import djet_passe as P, sys, time; $1"; }
djet-passe-mondes >vues/fen.log 2>&1 & sleep 4; vue 01-installer
xdotool search --name "passe-mondes" windowactivate; xdotool key Tab Tab; W=$(xdotool search --name "passe-mondes" | tail -1); eval $(xdotool getwindowgeometry --shell $W); echo "$X $Y $WIDTH $HEIGHT"
# le bouton « Installer » : cherché par sa couleur est fragile, on passe par le même chemin que lui
time pkexec /usr/local/bin/djet-admin android installe VANILLA fr-FR Europe/Paris 200 oui > vues/installe.log 2>&1; echo "code $?"; grep -v Downloading vues/installe.log | tail -25; sudo ufw status; ls -la ~/Android /usr/local/bin/waydroid; cat /var/lib/waydroid/waydroid.cfg; systemctl is-enabled waydroid-container lxc-net
kill %3 2>/dev/null; pkill -f djet-passe-mondes; djet-passe-mondes >>vues/fen.log 2>&1 & sleep 3; vue 02-vide; pkill -f bin/djet-passe-mondes
T=$SECONDS; P "P.ouvre('tout'); time.sleep(6)"; vue 03-attente; P "P.attend()"; echo "prêt en $((SECONDS-T)) s"; sleep 12; vue 04-accueil; cat ~/.local/share/djetos/passe/journal | tail; head -80 /var/lib/waydroid/overlay/vendor/usr/keychars/wayland_keyboard.kcm | tail -20
A dumpsys input | grep -A22 "1: wayland_keyboard" | grep -i "layout\|map"; A logcat -d | grep -i "kcm\|KeyCharacterMap\|EventHub" | head
echo "bonjour été" > ~/Android/depuis-djetos.txt; ls -la ~/Android/; A sh -c 'ls -la /sdcard/DjetOS /data/media/0/DjetOS; cat /sdcard/DjetOS/depuis-djetos.txt; echo salut > /sdcard/DjetOS/depuis-android.txt'; cat ~/Android/depuis-android.txt; rm ~/Android/depuis-android.txt && echo effacé
getfacl -p ~/.local/share/waydroid/data ~/.local/share/waydroid/data/media/0; ls -la ~/.local/share/waydroid/data/icons | head -5
T=$SECONDS; P "print(P.fdroid()); print(P.applis()[:4])"; echo "F-Droid en $((SECONDS-T)) s"; sleep 3; djet-passe-mondes >>vues/fen.log 2>&1 & sleep 5; vue 05-applis; pkill -f bin/djet-passe-mondes; true
/usr/local/bin/waydroid app launch org.lineageos.jelly; sleep 6; W=$(P "print(P.fenetre())"); Y=$(xwininfo -id $W | awk '/Absolute upper-left Y/{print $4}'); X=$(xwininfo -id $W | awk '/Absolute upper-left X/{print $4}'); echo "fenêtre $W $X $Y"; xprop -id $W _NET_WM_ICON | head -c 300
xdotool mousemove $((X+160)) $((Y+42)) click 1; sleep 3; xdotool type --delay 200 "azqwm é&ç à"; sleep 1; xdotool keydown 108 key 19 key 26 key 12 keyup 108; sleep 1; xdotool key 34; sleep .3; xdotool key 26; sleep .3; xdotool key 50+34; sleep .3; xdotool key 31; xdotool key 60 61; sleep 3; vue 06-clavier
echo -n "collé été" | xclip -selection clipboard; xdotool key ctrl+a; sleep 1; xdotool key ctrl+v; sleep 4; vue 07-colle; xdotool type "XY"; xdotool key ctrl+a; sleep 1; echo -n rien | xclip -selection clipboard; xdotool key ctrl+c; sleep 3; cat /tmp/clip.log; A logcat -d | grep -i clip | tail -12; echo "presse-papiers : $(xclip -selection clipboard -o)"
(P "print('enlevé :', P.enleve('org.fdroid.fdroid'))" &) ; sleep 8; vue 08-enlever; xdotool mousemove $((X+370)) $((Y+510)) click 1; sleep 6; vue 08b; xdotool mousemove $((X+370)) $((Y+490)) click 1; sleep 6; P "print(sorted(P.installees()))"
P "P.accueil()"; sleep 3; vue 08c-accueil
xdotool windowactivate $W; xdotool key alt+F4; T=$SECONDS; while [ -n "$(P 'print(P.etat())')" ] && [ $((SECONDS-T)) -lt 60 ]; do sleep 1; done; echo "fermé en $((SECONDS-T)) s"; pgrep -a weston; sudo lxc-ls -P /var/lib/waydroid/lxc -f; tail -3 ~/.local/share/djetos/passe/journal
T=$SECONDS; P "P.garde({'taille':'tablette'}); P.ouvre('com.android.documentsui'); P.attend()"; echo "deuxième démarrage $((SECONDS-T)) s"; sleep 12; vue 09-tablette; P "print(P.eteins())"
sudo cp /var/lib/waydroid/waydroid.log vues/; cp ~/.local/share/djetos/passe/{journal,session} vues/
pkexec /usr/local/bin/djet-admin android enleve > vues/enleve.log 2>&1; echo "enlevé : $?"; ls -la /var/lib/waydroid ~/.local/share/waydroid ~/Android /etc/apt/sources.list.d ~/.local/share/applications; sudo ufw status; sudo chown -R $USER vues
