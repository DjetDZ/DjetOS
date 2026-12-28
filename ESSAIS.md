# Essayer DjetOS sur un vrai PC

## 1. Sans rien installer (10 minutes)

1. Écris l'image `.iso` sur une clé USB avec balenaEtcher. **La clé sera effacée.**
2. Éteins le PC, branche la clé, rallume et ouvre le menu de démarrage : F12, F11, F9, F8 ou Échap selon la marque. Choisis la clé.
3. Sur le bureau, clique sur **Tester mon PC** et réponds aux questions.
4. Photographie l'écran final, ou scanne son QR code pour envoyer le bilan.

Rien n'est installé tant que tu ne cliques pas sur « Installer DjetOS ». Pour revenir à ton système, redémarre sans la clé.

L'écran reste noir au démarrage ? Choisis « mode sans échec » dans le premier menu, et signale-le.

## 2. À côté de Windows

Seulement si l'étape 1 est bonne. L'installation modifie le disque : une erreur ou une coupure peut faire perdre des données.

1. Copie tes fichiers importants sur un autre disque.
2. Dans Windows, note ta clé de récupération BitLocker si le disque est chiffré, et désactive le démarrage rapide.
3. Dans Windows, avec « Gestion des disques », réduis la partition principale d'au moins 30 Go.
4. Démarre sur la clé, lance l'installateur et installe DjetOS dans l'espace libéré. **Ne choisis pas « Effacer le disque ».**
5. Vérifie que Windows et DjetOS démarrent tous les deux.

## 3. Raspberry Pi 3, 4 ou 5

1. Écris l'image `RaspberryPi.img.xz` sur une carte SD de 16 Go ou plus. **La carte sera effacée.**
2. Démarre, puis connecte-toi : compte `djetos`, mot de passe `djetos`, à changer aussitôt.
3. Ouvre Bienvenue dans DjetOS, Entretien, **Tester mon PC**.

## Bilans reçus

| Ordinateur | Version | Résultat |
|---|---|---|
| Aucun pour l'instant | | |
