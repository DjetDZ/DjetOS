# DjetOS

Une distribution Linux en français, simple et prête à l'emploi, pour tous les profils.

![Assistant d'accueil](captures/accueil.png)

## Contenu

**Simple**
- La voix : écris ton problème en français simple, elle propose la réparation
- Le murmure : parle à ton PC (Super + Espace), il ouvre, règle et répare, sans Internet
- Le cerveau : un assistant pour expliquer, corriger et résumer, qui tourne sur ton PC
- Boutique DjetOS : une sélection de logiciels, un clic pour installer
- Trois bureaux au choix (classique, dock, minimal), thème clair ou sombre, mode tablette
- Français, anglais, espagnol, arabe

**Pour chacun**
- Logiciels par profil : bureau, création, jeu, développement, école
- Logiciels Windows ouverts d'un double clic, avec Wine (tous ne sont pas compatibles)
- Grand écran : une interface de console pour la télé, à la manette
- Comptes enfants : temps d'écran et sites filtrés

**Solide**
- Point de retour avant chaque mise à jour, mises à jour de sécurité automatiques
- DjetOS reçoit ses nouveautés sans réinstaller
- Le guetteur prévient avant la panne : disque, batterie, chaleur
- Installation à côté de Windows, disque chiffré, réparation depuis la clé USB
- Sauvegarde sur disque externe, lien avec le téléphone, export des réglages

**À toi**
- La forge : fabrique ta propre édition de DjetOS
- Trois versions : complète, légère (vieux PC), Raspberry Pi (expérimentale)

## Essayer

1. Télécharge l'image `.iso` dans l'onglet **Releases**.
2. Écris-la sur une clé USB de 4 Go ou plus avec balenaEtcher (**la clé sera effacée**).
3. Démarre le PC sur la clé et clique sur **Tester mon PC**. Le [guide d'essai](ESSAIS.md) détaille chaque étape.

« Effacer le disque » dans l'installateur supprime tout le contenu du disque choisi. Sauvegarde tes données avant.

Il faut un PC 64 bits (x86-64), 2 Go de mémoire (4 conseillés) et 20 Go de disque.

## Construire l'image

Sur Ubuntu 24.04 : `sudo ./build.sh`, ou `sudo VARIANTE=legere ./build.sh`. Avec `BASE=resolute`, l'image part d'Ubuntu 26.04 (expérimental).

| Fichier | Rôle |
|---|---|
| `build.sh` | système de base |
| `customize.sh` | logiciels, identité, installateur, assistant |
| `package.sh`, `package-pi.sh` | image ISO, carte SD Raspberry Pi |
| `tests/` | démarrage automatique de chaque image |
| `moteur-ia.sh` | moteur du cerveau (llama.cpp) |
| `paquet.sh` | paquet `djetos`, pour les mises à jour |
| `files/` | outils DjetOS |

## La suite

![Feuille de route](captures/saga-4.jpg)

## Origine

DjetOS est construit à partir des paquets d'Ubuntu 24.04 LTS. Ce projet est indépendant : il n'est ni affilié à Canonical, ni approuvé par Canonical. Chaque logiciel garde sa propre licence.

Voix et modèles : [Vosk](https://alphacephei.com/vosk/) (Apache 2.0), [Piper](https://pypi.org/project/piper-tts/) (GPL-3.0) avec la voix SIWIS (CC BY 4.0, université d'Édimbourg), llama.cpp (MIT), Qwen3.5 (Apache 2.0, téléchargé à la demande).
