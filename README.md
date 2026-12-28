# DjetOS

Une distribution Linux en français, simple et prête à l'emploi, entièrement « vibe codée » : Samy imagine, Claude code.

![Assistant d'accueil](captures/accueil.png)

## Contenu

- Trois bureaux au choix (classique, dock, minimal), thème clair ou sombre
- La voix : décris ton problème en français simple, elle propose la réparation
- Assistant d'accueil : logiciels par profil (bureau, création, jeu, développement, école)
- Points de retour automatiques avant les mises à jour
- Installation à côté de Windows, disque chiffré, réparation depuis la clé USB
- Lien avec le téléphone, sauvegarde sur disque externe, export des réglages
- Français, anglais, espagnol, arabe
- Trois versions : complète, légère (vieux PC), Raspberry Pi (expérimentale)

## Essayer

1. Télécharge l'image `.iso` dans l'onglet **Releases**.
2. Écris-la sur une clé USB de 4 Go ou plus avec balenaEtcher (**la clé sera effacée**).
3. Démarre le PC sur la clé et clique sur **Tester mon PC**. Le [guide d'essai](ESSAIS.md) détaille chaque étape.

« Effacer le disque » dans l'installateur supprime tout le contenu du disque choisi. Sauvegarde tes données avant.

Il faut un PC 64 bits (x86-64), 2 Go de mémoire (4 conseillés) et 20 Go de disque.

## Construire l'image

Sur Ubuntu 24.04 : `sudo ./build.sh`, ou `sudo VARIANTE=legere ./build.sh`

| Fichier | Rôle |
|---|---|
| `build.sh` | système de base |
| `customize.sh` | logiciels, identité, installateur, assistant |
| `package.sh`, `package-pi.sh` | image ISO, carte SD Raspberry Pi |
| `tests/` | démarrage automatique de chaque image |
| `files/` | outils DjetOS |

## La suite

![Feuille de route](captures/saga-3.jpg)

## Origine

DjetOS est construit à partir des paquets d'Ubuntu 24.04 LTS. Ce projet est indépendant : il n'est ni affilié à Canonical, ni approuvé par Canonical. Chaque logiciel garde sa propre licence.
