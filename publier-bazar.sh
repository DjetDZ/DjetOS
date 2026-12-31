#!/bin/bash
# Range Le bazar dans la branche « depot », à côté des paquets. Le catalogue est signé avec la clé du dépôt. Voir ENTRETIEN.md
set -euo pipefail
ICI=$(dirname "$(readlink -f "$0")"); cd "$ICI"; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; URL=${URL:-$(git remote get-url origin)}
if [ -n "${DEPOT_CLE:-}" ]; then export GNUPGHOME=$T/gnupg; mkdir -m 700 "$GNUPGHOME"; gpg --batch --quiet --import <<< "$DEPOT_CLE"; fi
git clone -q --depth 1 --branch depot "$URL" "$T/d"; mkdir -p "$T/d/bazar"
if [ -n "${BAZAR:-}" ]; then cp "$T/d/bazar/catalogue.asc" "$BAZAR/avant.asc" 2>/dev/null || true; rm -r "$T/d/bazar"; cp -r "$BAZAR" "$T/d/bazar"; rm -f "$T/d/bazar/avant.asc"; else python3 bazar.py fabriquer "$T/d/bazar"; fi
gpgv -q --keyring "$ICI/files/djetos-archive-keyring.gpg" "$T/d/bazar/catalogue.asc"
cd "$T/d"; for c in http.https://github.com/.extraheader; do v=$(git -C "$ICI" config --get $c || true); [ -z "$v" ] || git config $c "$v"; done
git checkout -q --orphan neuf; git add -A; git -c user.name=DjetDZ -c user.email=DjetDZ@users.noreply.github.com commit -q -m "Le bazar"; git branch -M depot; git push -q --force origin depot; echo "Le bazar est publié."
