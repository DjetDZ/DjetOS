. essai/essai-tete.sh
P() { timeout 120 env PYTHONPATH=/usr/share/djetos /usr/bin/python3 -c "import djet_passe as P, sys, time; $1"; }
pkexec /usr/local/bin/djet-admin android installe VANILLA fr-FR Europe/Paris 200 oui > vues/installe.log 2>&1; echo "code $?"
P "P.ouvre('org.lineageos.jelly'); P.attend()"; sleep 10; vue 1
export WAYLAND_DISPLAY=$(cat $XDG_RUNTIME_DIR/djet-passe.nom); (timeout 150 wl-paste --watch sh -c 'echo "change : $(head -c 80)"' > vues/watch.log 2>&1 &)
xdotool mousemove 165 71 click 1; sleep 3; xdotool type --delay 200 "bonjour"; sleep 1; xdotool key ctrl+a; sleep 1; xdotool key ctrl+c; sleep 3; wl-paste -l; echo "relu : $(timeout 5 wl-paste -n)"; vue 2
xdotool key ctrl+x; sleep 3; wl-paste -l;  echo "relu : $(timeout 5 wl-paste -n)"; cat vues/watch.log; A logcat -d | grep -i "clipb\|hwcomposer\|wayland" | tail -30
sudo chown -R $USER vues
