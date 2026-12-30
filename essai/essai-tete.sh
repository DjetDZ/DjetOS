mkdir -p vues; export DISPLAY=:9 XDG_RUNTIME_DIR=/run/user/$(id -u) LANG=fr_FR.UTF-8; sudo mkdir -p $XDG_RUNTIME_DIR; sudo chown $(id -u) $XDG_RUNTIME_DIR; sudo loginctl enable-linger $USER; sleep 2; export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus
systemctl --user daemon-reload; systemctl --user start pipewire pipewire-pulse
Xvfb :9 -screen 0 1280x960x24 >/dev/null 2>&1 & sleep 2; xfwm4 >/dev/null 2>&1 & sleep 1; setxkbmap fr
vue() { import -window root vues/$1.png; }
A() { sudo /usr/bin/waydroid shell -- "$@"; }
