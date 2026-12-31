# RACINE=image PLEIN=dossier lance.sh SECONDES outils… : appuie sur tous les boutons de nos outils, dans un bac isolé ; résultats dans RACINE/tmp/s/j
D=$(dirname "$(readlink -f "$0")"); R=$(readlink -f "${RACINE:-rootfs}"); P=${PLEIN:?dossier de fichiers d essai}; mkdir -p $R/tmp/s/j $R/tmp/s/h $R/tmp/.X11-unix /tmp/.X11-unix; cp $D/singe.py $D/dedans.sh $R/tmp/s/; cp -r "$P" $R/tmp/s/plein; chmod 755 $R/tmp/s; chmod 777 $R/tmp/s/j
Xvfb :77 -screen 0 ${ECR:-1280x800}x24 -nolisten tcp -ac >/dev/null 2>&1 & x=$!; sleep 1
s=$1; shift; [ $# = 0 ] && set -- $(grep -ho "^Exec=/usr/local/bin/djet[^ ]*" $R/usr/share/applications/djet-*.desktop | sed 's#.*/##' | sort -u)
for u in 2091 2092 2093 2094; do mkdir -p $R/tmp/s/h$u; echo "singe$u:x:$u:$u:Singe:/tmp/s/h$u:/bin/sh" >> $R/etc/passwd; done
printf '%s\n' "$@" > $R/tmp/s/liste
unshare --mount --pid --fork --net bash -c "mount --rbind /dev $R/dev; mount -t proc proc $R/proc; mount --bind /tmp/.X11-unix $R/tmp/.X11-unix; for i in 1 2 3 4; do chroot $R bash /tmp/s/dedans.sh $s 209\$i \$(awk -v i=\$i 'NR%4==i%4' $R/tmp/s/liste) & done; wait"
sed -i '/^singe209/d' $R/etc/passwd; kill $x
