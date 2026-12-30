mkdir -p vues; export DISPLAY=:9 XDG_RUNTIME_DIR=/run/user/$(id -u); sudo mkdir -p $XDG_RUNTIME_DIR; sudo chown $(id -u) $XDG_RUNTIME_DIR; sudo loginctl enable-linger $USER; sleep 2; export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus
systemctl --user daemon-reload; systemctl --user start pipewire.socket pipewire-pulse.socket pipewire pipewire-pulse; ls -la $XDG_RUNTIME_DIR $XDG_RUNTIME_DIR/pulse
export WAYLAND_DISPLAY=djet-monde
Xvfb :9 -screen 0 1280x800x24 >/dev/null 2>&1 & sleep 2; xfwm4 >/dev/null 2>&1 & sleep 2
vue() { import -window root vues/$1.png; }
weston --backend=x11-backend.so --renderer=pixman --shell=kiosk-shell.so --socket=djet-monde --width=480 --height=720 --idle-time=0 --no-config >vues/weston.log 2>&1 & sleep 3
T=$SECONDS; WAYLAND_DISPLAY=djet-monde waydroid session start >vues/session.log 2>&1 &
for i in $(seq 90); do sleep 2; [ "$(sudo waydroid shell getprop sys.boot_completed 2>/dev/null)" = 1 ] && break; done; echo "Android prêt en $((SECONDS-T)) s"; free -m; sleep 10; vue 1
waydroid show-full-ui & sleep 15; vue 2; waydroid status; waydroid app list | head -40
waydroid app launch org.lineageos.jelly & sleep 12; vue 3
curl -sLo /tmp/f.apk https://f-droid.org/F-Droid.apk; time waydroid app install /tmp/f.apk; sleep 6; waydroid app list | grep Name; waydroid app launch org.fdroid.fdroid & sleep 20; vue 4
sudo waydroid shell -- ping -c 2 f-droid.org; ls ~/.local/share/applications; cat ~/.local/share/applications/waydroid.org.fdroid*; ls ~/.local/share/waydroid; ls ~/.local/share/waydroid/data | head
sudo waydroid shell -- settings list global | head -5; sudo cp /var/lib/waydroid/waydroid.log vues/; sudo waydroid logcat -d > vues/logcat.txt 2>&1; sudo chown -R $USER vues
