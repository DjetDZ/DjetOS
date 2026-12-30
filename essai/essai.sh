mkdir -p vues; export DISPLAY=:9 XDG_RUNTIME_DIR=/run/user/$(id -u); sudo mkdir -p $XDG_RUNTIME_DIR; sudo chown $(id -u) $XDG_RUNTIME_DIR; sudo loginctl enable-linger $USER; sleep 2; export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus
systemctl --user daemon-reload; systemctl --user start pipewire pipewire-pulse; export WAYLAND_DISPLAY=djet-monde
Xvfb :9 -screen 0 1280x800x24 >/dev/null 2>&1 & sleep 2; xfwm4 >/dev/null 2>&1 & sleep 1; setxkbmap fr
vue() { import -window root vues/$1.png; }
A() { sudo waydroid shell -- "$@"; }
# réseau comme dans DjetOS
sudo ufw allow 22/tcp; sudo ufw allow in on waydroid0 to any port 53; sudo ufw allow in on waydroid0 to any port 67 proto udp; sudo ufw route allow in on waydroid0; sudo ufw --force enable; sudo ufw status
# langue et densité
sudo sed -i 's/^ro.hardware.egl=swiftshader/&\nro.product.locale=fr-FR\nro.sf.lcd_density=213/' /var/lib/waydroid/waydroid.cfg; sudo waydroid upgrade -o; tail -5 /var/lib/waydroid/waydroid_base.prop
D=~/.local/share/waydroid/data; mkdir -p ~/Android $D; sudo apt-get install -y -qq acl >/dev/null; setfacl -m g:1023:rwx,d:g:1023:rwx,d:u:$(id -u):rwx ~/Android
sudo mkdir -p $D/media/0/DjetOS; sudo chown -R 1023:1023 $D/media; sudo chmod 770 $D/media $D/media/0; sudo mount --bind ~/Android $D/media/0/DjetOS; echo "bonjour été" > ~/Android/depuis-djetos.txt
weston --backend=x11-backend.so --renderer=pixman --shell=kiosk-shell.so --socket=djet-monde --width=480 --height=720 --idle-time=0 --no-config >vues/weston.log 2>&1 & sleep 3
T=$SECONDS; PYTHONPATH=$PWD/essai waydroid session start >vues/session.log 2>&1 &
for i in $(seq 90); do sleep 2; [ "$(A getprop sys.boot_completed 2>/dev/null)" = 1 ] && break; done; echo "Android prêt en $((SECONDS-T)) s"; sleep 8
waydroid show-full-ui & sleep 12; vue 1; A getprop | grep -i "locale\|density\|timezone\|abilist"
A dumpsys input > vues/input.txt; A logcat -d > vues/logcat.txt
A ls -la /sdcard/ /sdcard/DjetOS; A sh -c 'cat /sdcard/DjetOS/depuis-djetos.txt; echo "salut android" > /sdcard/DjetOS/depuis-android.txt; ls -la /data/media/0/DjetOS'; ls -la ~/Android; cat ~/Android/depuis-android.txt; getfacl ~/Android/depuis-android.txt; rm ~/Android/depuis-android.txt && echo effacé
waydroid app intent android.intent.action.VIEW https://f-droid.org/fr/ & sleep 25; vue 2
waydroid app launch com.android.settings & sleep 8; W=$(xdotool search --name "Weston Compositor" | tail -1); xdotool getwindowgeometry $W; xdotool mousemove 240 160 click 1; sleep 4; xdotool type --delay 150 "azqwm é&ç"; sleep 4; vue 3
echo -n "collé été" | xclip -selection clipboard; xdotool key ctrl+v; sleep 3; vue 4; xdotool key ctrl+a; sleep 1; xdotool key ctrl+c; sleep 3; echo "presse-papiers : $(xclip -selection clipboard -o)"
A sh -c 'ls /system/usr/keylayout /system/usr/keychars /vendor/usr 2>&1 | head -40; cat /system/usr/keychars/Generic.kcm | head -60'
free -m; T=$SECONDS; waydroid session stop; echo "arrêt $((SECONDS-T)) s"; pgrep -a weston; sudo cp /var/lib/waydroid/waydroid.log vues/; sudo umount $D/media/0/DjetOS; sudo chown -R $USER vues
