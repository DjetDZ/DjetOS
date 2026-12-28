# DjetOS

Une distribution Linux en français, simple et prête à l'emploi, entièrement « vibe codée » : Samy imagine, Claude code.

![Assistant d'accueil](captures/accueil.png)

## Contenu

- Bureau XFCE avec une barre unique en bas, thème sombre
- LibreOffice, VLC, navigateur web, boutique d'applications
- Assistant d'accueil : logiciels par profil (bureau, création, jeu, développement, école)
- Mode jeu, points de retour avec Timeshift
- Installateur graphique, BIOS et UEFI, compatible Secure Boot

## Essayer

1. Télécharge l'image `.iso` dans l'onglet **Releases**.
2. Écris-la sur une clé USB de 4 Go ou plus avec balenaEtcher (**la clé sera effacée**).
3. Démarre le PC sur la clé.

« Effacer le disque » dans l'installateur supprime tout le contenu du disque choisi. Sauvegarde tes données avant.

Il faut un PC 64 bits (x86-64), 2 Go de mémoire (4 conseillés) et 20 Go de disque.

## Construire l'image

Sur Ubuntu 24.04 : `sudo ./build.sh`

| Fichier | Rôle |
|---|---|
| `build.sh` | système de base |
| `customize.sh` | logiciels, identité, installateur, assistant |
| `package.sh` | image ISO |
| `files/` | outils DjetOS |

## La suite

![Feuille de route](captures/prochaine-roadmap.jpg)

## Origine

DjetOS est construit à partir des paquets d'Ubuntu 24.04 LTS. Ce projet est indépendant : il n'est ni affilié à Canonical, ni approuvé par Canonical. Chaque logiciel garde sa propre licence.
