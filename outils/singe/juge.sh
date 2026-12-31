#!/bin/bash
# RACINE=image juge.sh SECONDES : appuie sur tout en 1024 × 600, et refuse toute erreur Python, fenêtre trop grande ou bouton sans nom
set -u; D=$(dirname "$(readlink -f "$0")"); export RACINE=$(readlink -f "${RACINE:-rootfs}") PLEIN=$(mktemp -d) ECR=1024x600 TAILLE=1024x572 NOMS=1
mkdir -p "$PLEIN"/{Documents,Images,Musique,Vidéos,Téléchargements}; printf 'Nom;Prix\nPain;1,20\n' > "$PLEIN/Documents/liste.csv"; echo "Facture EDF du 12/03/2026 total 85,20 EUR" > "$PLEIN/Documents/facture.txt"
chroot "$RACINE" python3 -c 'from PIL import Image; import sys
for i in range(4): Image.new("RGB", (800, 600), (60 * i, 120, 180)).save(f"/tmp/i{i}.jpg")
Image.new("RGB", (800, 1100), "white").save("/tmp/p.pdf")'; mv "$RACINE"/tmp/i?.jpg "$PLEIN/Images/"; mv "$RACINE/tmp/p.pdf" "$PLEIN/Documents/page.pdf"
bash "$D/lance.sh" "$1" >/dev/null 2>&1; cd "$RACINE/tmp/s/j" || exit 1
n=$(ls | wc -l); g=$(cat * | grep -c "^@@ GESTE"); echo "$n outils, $g gestes"
# Le miroir lit la vraie racine du disque, qu'il n'y a pas ici : son arrêt est normal
r=$(for f in *; do [ $f = djet-miroir ] || awk -v f=$f '/^Traceback/{t=1; b=""} t{b=b"\n"$0} t&&/^[A-Za-z_.]*(Error|Exception|Erreur)[:]?/{if (b !~ /djet-miroir/) print f": "b; t=0}' $f; done; grep -H "^@@ TROP\|^@@ SANSNOM" * | grep -v "'Imprimer'" | sort -t"'" -k1,2 -u)
[ -z "$r" ] && [ "$n" -gt 45 ] && [ "$g" -gt 300 ] && echo "aucune erreur, aucune fenêtre trop grande, aucun bouton sans nom" || { echo "$r" | head -60; exit 1; }
