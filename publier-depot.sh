#!/bin/bash
# Range le paquet djetos dans la branche « depot », signée. Une version avec un tiret (13.0-beta1) va dans la suite « essai ».
# Clé : variable DEPOT_CLE (contenu de la clé privée), sinon le trousseau GnuPG en place. Voir ENTRETIEN.md
set -euo pipefail
ICI=$(dirname "$(readlink -f "$0")"); cd "$ICI"; V=$(sed 's/-/~/' VERSION); DEB=$ICI/$(ls djetos_*_all.deb); S=stable; case $V in *~*) S=essai ;; esac
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; URL=${URL:-$(git remote get-url origin)}
if [ -n "${DEPOT_CLE:-}" ]; then export GNUPGHOME=$T/gnupg; mkdir -m 700 "$GNUPGHOME"; gpg --batch --quiet --import <<< "$DEPOT_CLE"; fi
git clone -q --depth 1 --branch depot "$URL" "$T/d" 2>/dev/null || { mkdir "$T/d"; git -C "$T/d" init -q -b depot; git -C "$T/d" remote add origin "$URL"; }
if grep -qsx "Version: $V" "$T/d/dists/$S/main/binary-amd64/Packages"; then echo "DjetOS $V est déjà dans le dépôt."; exit 0; fi
python3 depot.py "$T/d" ajouter $S "$DEB"
cd "$T/d"; for c in http.https://github.com/.extraheader; do v=$(git -C "$ICI" config --get $c || true); [ -z "$v" ] || git config $c "$v"; done
# une seule page d'histoire : la branche ne garde que les versions en service
git checkout -q --orphan neuf; git add -A; git -c user.name=DjetDZ -c user.email=DjetDZ@users.noreply.github.com commit -q -m "DjetOS $V"; git branch -M depot; git push -q --force origin depot
echo "DjetOS $V publié dans le dépôt ($S)."
