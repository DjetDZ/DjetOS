. essai/essai-tete.sh
sudo apt-get install -y -qq --no-install-recommends cage wl-clipboard mousepad >/dev/null
env WLR_RENDERER=pixman WLR_BACKENDS=x11 WLR_X11_OUTPUTS=1 XDG_RUNTIME_DIR=$XDG_RUNTIME_DIR cage -d -- sh -c 'echo $WAYLAND_DISPLAY > /tmp/wd; exec sleep 1000' > vues/cage.log 2>&1 &
sleep 4; cat /tmp/wd vues/cage.log; xwininfo -root -tree | head -30; W=$(xwininfo -root -tree | grep -i "wlroots\|cage" | awk '{print $1}' | head -1); echo "W=$W"; xprop -id $W | head -20; xdotool windowsize $W 480 860; sleep 2; xwininfo -id $W | grep -i "width\|height"; vue 1
export WAYLAND_DISPLAY=$(cat /tmp/wd); echo -n "depuis X été" | wl-copy; sleep 1; echo "relu : $(timeout 5 wl-paste -n)"; (timeout 20 wl-paste --watch sh -c 'cat; echo " <- vu"' &) ; sleep 1; echo -n deux | wl-copy; sleep 2
GDK_BACKEND=wayland mousepad & sleep 4; vue 2; tail -5 vues/cage.log
sudo sed -i 's/x/x/' /dev/null; sudo chown -R $USER vues
