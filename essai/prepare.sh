set -ex
uname -r; sudo apt-get update -qq; sudo apt-get install -y -qq linux-modules-extra-$(uname -r) >/dev/null || true
sudo modprobe binder_linux; ls -la /dev/binder* || true; grep binder /proc/filesystems
sudo curl -so /usr/share/keyrings/waydroid.gpg https://repo.waydro.id/waydroid.gpg
echo "deb [signed-by=/usr/share/keyrings/waydroid.gpg] https://repo.waydro.id/ noble main" | sudo tee /etc/apt/sources.list.d/waydroid.list
sudo apt-get update -qq; sudo apt-get install -y -qq --no-install-recommends waydroid weston cage xvfb xfwm4 dbus-x11 dbus-user-session xclip xdotool imagemagick x11-utils pipewire-pulse mesa-vulkan-drivers libgl1-mesa-dri >/dev/null
time sudo waydroid init -c https://ota.waydro.id/system -v https://ota.waydro.id/vendor -s VANILLA 2>&1 | tr '\r' '\n' | tail -3
printf '[properties]\nro.hardware.gralloc=default\nro.hardware.egl=swiftshader\n' | sudo tee -a /var/lib/waydroid/waydroid.cfg; sudo waydroid upgrade -o; cat /var/lib/waydroid/waydroid.cfg; sudo systemctl start waydroid-container
