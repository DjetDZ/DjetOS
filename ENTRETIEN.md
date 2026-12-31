# Faire durer DjetOS

## Sortir une version

1. Changer `VERSION` et ajouter la version en tête de `nouveautes.json` (titre et nouveautés, dans les quatre langues).
2. Pousser sur `main`, lancer « Construire DjetOS » dans l'onglet Actions, attendre que tout soit vert.
3. Créer l'étiquette `v` + version. Les images et le paquet sont alors publiés, et le dépôt est mis à jour si la clé est en place.

Une version avec un tiret, comme `13.0-beta1`, ne va qu'aux PC qui ont coché « Recevoir les versions d'essai ».

Une version publiée ne change jamais : pour corriger, on sort la suivante.

## Le dépôt et ses clés

Les PC installés prennent leurs mises à jour dans la branche `depot`. `publier-depot.sh` la fabrique, et ne garde que les trois dernières versions de chaque suite.

DjetOS n'accepte que ce qui est signé par l'une de ces deux clés :

- `743A558C162592DA303645AD5432399ED0632FB0`, la principale. Sa partie privée va dans Settings, Secrets and variables, Actions, sous le nom `DEPOT_CLE`.
- `F889F29D9AC82845FFA11F2C7F2C17FAE80C371A`, celle de secours, à garder hors ligne.

Clé principale perdue ou volée : signer avec celle de secours une version qui contient un nouveau trousseau (`files/djetos-archive-keyring.gpg`) sans l'ancienne clé. Les deux clés perdues : les PC installés ne reçoivent plus les nouveautés de DjetOS. Ubuntu continue, lui, de les protéger.

## Chaque mois

GitHub refabrique les images, les essaie, et vérifie les services extérieurs (`tests/veille.py`) : modèles de voix, météo, filtres pour enfants, logiciels de la boutique, relais de La bouée, cartes et données d'itinéraire de L'atlas, livres et encyclopédies de La bibliothèque, radios et podcasts de La scène. Un échec arrive par courriel. GitHub suspend ces essais après 60 jours sans changement dans le projet : il suffit de les réactiver dans l'onglet Actions.

## Le relais de La bouée

Pour se trouver, les deux PC passent par les serveurs publics de magic-wormhole (rencontre) et de Debian (passage, seulement si les pare-feu empêchent la liaison directe). Ils sont tenus par des bénévoles et ne voient que des données chiffrées. S'ils ferment, ou si DjetOS grandit beaucoup, il faut un relais à soi : `pip install magic-wormhole-mailbox-server magic-wormhole-transit-relay`, puis changer les deux adresses dans `files/djet_bouee.py`. Une école ou une association peut donner les siennes sans toucher au code, dans `/etc/djetos/bouee.json` :

```json
{"rencontre": "ws://relais.exemple.org:4000/v1", "passage": "tcp:relais.exemple.org:4001"}
```

## Dates à retenir

| Quand | Quoi |
|---|---|
| Mai 2028 | `veille.py` commence à prévenir : un an avant la fin d'Ubuntu 24.04, encore présent sur les PC installés avant la 15.5 |
| 31 mai 2029 | Fin des corrections de sécurité d'Ubuntu 24.04 |
| Avril 2031 | Fin des corrections de sécurité d'Ubuntu 26.04 |

Les images partent d'Ubuntu 26.04 (`resolute`), et `djet-socle` y amène les PC installés en 24.04 (`noble`). Le même paquet `djetos` sert aux deux : tout ce qu'il contient doit marcher avec Python 3.12 et 3.14. Pour la base d'après, ajouter une ligne à `SUITE` dans `files/djet-socle` et changer `BASE` dans `build.sh`. Touchégg n'est plus dans Ubuntu 26.04 : `customize.sh` prend le paquet de son auteur et vérifie son empreinte.

## Les cartes de L'atlas

Les cartes viennent de mapsforge (miroir d'Esslingen, puis serveur principal) et les données d'itinéraire de brouter.de. `cartes-catalogue.py` refait la liste `files/cartes.json` (tailles et zones), utile une fois par an. Si la veille annonce une nouvelle version des données d'itinéraire, remplacer `brouter.jar`, `lookups.dat` et les trois profils de `files/itineraires/` par ceux de la dernière version de BRouter.

## La ruche
Le poste principal écoute sur les ports 47800 (ordres) et 47801 (entrée d'un nouveau PC), ouverts seulement au réseau local. Les PC membres l'appellent, jamais l'inverse. Le code d'entrée sert à SPAKE2 : il ne circule pas, et change après 40 essais ratés. Ensuite chaque côté reconnaît l'autre par son certificat (TLS 1.3). Les ordres viennent d'une liste fermée, vérifiée une seconde fois par le PC membre (`djet_ruche.py`, fonction `ordre`). Données : `~/.local/share/djetos/ruche` sur le poste principal, `/var/lib/djetos/ruche` sur un membre. Essais : `tests/ruche.py`.

## Le labo
Le moteur (QEMU, SPICE, OVMF, swtpm) s'installe à la première ouverture. Chaque labo a son dossier dans `~/.local/share/djetos/labo`, avec son disque qcow2, ses réglages et ses photos. QEMU tourne avec les droits de l'utilisateur, dans son bac à sable, et se pilote par QMP. Le réseau est en mode utilisateur : un labo peut joindre Internet et le réseau local, mais rien ne peut entrer. Pour un système douteux, couper son Internet. Les adresses des images sont lues sur les sites officiels à chaque téléchargement (`CATALOGUE` dans `djet_labo.py`), puis la somme SHA-256 est vérifiée. Si un site change, `tests/labo_reel.py` le dit. Autres essais : `tests/labo.py`.

## Le passe-mondes
Android vient de Waydroid : son dépôt signé (`files/waydroid.gpg`, limité par une règle apt à quatre paquets) et ses images officielles, vérifiées par leur empreinte. La part administrateur est dans `djet-android`. Waydroid demande Wayland : Sway ouvre une seule fenêtre sur le bureau X11, sans décor ni raccourci (`djet_passe.py`, fonction `porte`). Android croit toujours avoir un clavier américain : `carte` lui écrit celui du bureau à chaque démarrage. `djet_passe_colle.py` relie les deux presse-papiers. Le dossier `~/Android` mène à `DjetOS` dans la mémoire d'Android, avec des droits partagés. F-Droid est vérifié avec `files/fdroid.gpg` (empreinte 37D2 C987 89D8 3119 4839 4E3E 41E7 044E 1DBA 2E89, publiée sur f-droid.org). Un nouvel Android dans Waydroid demande de changer `API` dans `djet_passe.py`. Essais : `tests/passe.py`, et `tests/passe_reel.sh` qui installe un vrai Android sur une machine de GitHub.

## L'horizon
L'habillage est dessiné par le code : `horizon.py` (les quatre paysages), `identite.py` (logo, démarrage, menu GRUB), `icones.py` (une icône par outil, dans `files/icones`), `theme.py` (fenêtres, à partir d'Arc). Un nouvel outil a besoin d'une ligne dans `icones.py`. `djet_horizon.py` calcule la hauteur du soleil à partir de la ville de la météo, ou de celle du fuseau horaire, et une minuterie de session change le fond toutes les dix minutes. Une photo choisie par l'utilisateur n'est jamais remplacée. Le menu GRUB n'a pas de police à lui : avec Secure Boot, seule celle du chargeur signé est acceptée. Essais : `tests/horizon.py`.

## La loupe
`djet_loupe.py` tient un index SQLite dans `~/.local/share/djetos/loupe.db`, lisible par son seul propriétaire : les noms de tous les fichiers visibles, et le texte des documents (FTS5, sans copie du texte). Restent dehors : les fichiers cachés, les liens, les autres disques (donc le coffre-fort ouvert et la mémoire d'Android), les dossiers qui contiennent `.loupe-non`, et le contenu des fichiers dont le nom parle de mots de passe. Le premier index se fait à la première ouverture, puis une minuterie le tient à jour. Le courrier est lu dans les bases `folders.db` d'Evolution ; si son format change, `mails()` ne rend plus rien et le reste continue. Un nouveau format de document s'ajoute dans `texte_de`. Essais : `tests/loupe.py`.

## La clef
`djet_clef.py` ouvre et écrit un fichier KeePass (KDBX 4) avec `pykeepass`, par défaut `~/.local/share/djetos/clef.kdbx`. Cette bibliothèque reprend à chaque écriture les graines de chiffrement de son modèle : `_graines()` les tire au sort avant chaque enregistrement, il ne faut jamais appeler `save()` sans elle. Le nouveau fichier est relu avant de remplacer l'ancien, qui reste à côté en `.avant`. Si un autre PC a changé le fichier entre-temps, `fusion()` garde les deux.

`djet_clef_fen.py` tient la clef ouverte dans un seul processus par session, et la referme après dix minutes, au verrouillage ou à la mise en veille. Un secret copié met en pause l'historique du presse-papiers (`/plugins/clipman/tweaks/inhibit`), porte la marque `x-kde-passwordManagerHint` et s'efface après vingt secondes.

Windows + K lit l'adresse de la page et la place du curseur par le service d'accessibilité, dans un programme à part (`djet_clef_page.py`) : sa bibliothèque ne supporte pas les fils d'exécution. Web répond toujours ; Firefox et Chrome seulement si leur accessibilité est active, sinon La clef se fie au titre et le dit. Dans une page web, le mot de passe n'est écrit que dans une case de mot de passe. `djet_clavier.py` recopie d'abord le vrai clavier sur celui de xdotool, qui reste américain. Essais : `tests/clef.py`, à lancer dans le système construit.

## Le greffier
`djet_greffe.py` ne contient que le travail sur les PDF, sans fenêtre : `Source` est un fichier ouvert, `Dossier` la pile de pages qu'on prépare. Poppler affiche et remplit les cases, `pikepdf` assemble et enregistre, cairo dessine ce qu'on ajoute. L'original n'est jamais modifié : `ecrit()` produit toujours un nouveau fichier, remplacé d'un coup.

Une page où quelque chose est caché devient une image : rien ne reste sous le trait noir. Ne jamais remplacer cela par un simple rectangle posé dessus.

Poppler écrit l'arabe et l'hébreu à l'envers dans les cases, et perd des lettres quand la police du formulaire ne les connaît pas. `_texte()` garde ces réponses de côté et `_reponse()` les dessine ; la vraie valeur est remise dans la case à l'enregistrement. `_prepare()` arrange une copie des formulaires mal faits : police absente, sans accents, ou consigne de tout redessiner. Des fichiers ont des parents qui tournent en rond : toute remontée est bornée.

Un PDF qui porte déjà une signature électronique, ou dont l'auteur interdit la modification, est signalé et respecté. Les signatures dessinées restent dans `~/.local/share/djetos/greffier`, lisibles par leur seul propriétaire. Ce ne sont pas des signatures électroniques certifiées, et l'outil le dit.

`djet_lettres.py` met en page les lettres et les CV, en PDF ou en ODT. Les modèles sont dans `greffier.json`, un texte complet par langue ; les passages entre crochets restent à remplir et l'outil prévient s'il en reste. `tests/greffe.py` et `tests/lettres.py` tournent dans le système construit.

## L'interprète
Le moteur est Bergamot, celui de Firefox, en WebAssembly (`files/interprete/bergamot.*`, tiré du paquet npm `@browsermt/bergamot-translator` 0.4.9). `djet_traduit_moteur.py` le fait tourner dans JavaScriptCore, déjà présent pour le navigateur, dans un processus à part qui s'arrête après trois minutes de silence. Il lui faut `/proc`, et un processeur avec AVX : sinon `noeud.js` fait le même travail dans Node, installé à la demande, dès que le processeur connaît SSE 4.1. Plus vieux encore, rien ne tourne et la fenêtre le dit. Deux langues chargées à la fois au plus : au-delà, sa mémoire (2 Go) déborde et il s'arrête.

Les langues sont téléchargées chez Mozilla. `catalogue.json.gz` fige leur adresse et leur empreinte : un fichier différent est refusé. Si Mozilla déplace ses fichiers, `python3 outils/interprete.py catalogue` refait la liste, et `tests/interprete.py --reseau` la vérifie chaque mois. Tout passe par l'anglais, sauf depuis ou vers lui.

`djet_traduit.py` protège ce qui ne doit pas changer (adresses, IBAN, noms de fichiers) : si un numéro revient différent, la phrase d'origine est rendue. `djet_traduit_doc.py` garde la mise en page en donnant au moteur des balises numérotées, qu'il replace autour des bons mots. `djet_traduit_pdf.py` retire les mots de la page et écrit la traduction à la même place ; une page scannée, ou dont les lettres sont illisibles pour un ordinateur, est lue par Tesseract puis recouverte.

`profils.json.gz` reconnaît la langue d'un texte (99 % sur une phrase, 86 % sur deux mots, mesuré sur neuf langues). `python3 outils/interprete.py profils DOSSIER` le refait à partir des profils de langdetect et de nos propres phrases.

## Le salon
`djet_salon.py` met les gens en relation, `djet_salon_media.py` filme et joue, `djet_salon_fen.py` montre, `djet_salon_veille.py` écoute quand la fenêtre est fermée (seulement si on l'a demandé). La page `docs/salon/` fait la même chose dans un navigateur, avec le même protocole : les deux doivent évoluer ensemble.

Rien n'est hébergé par DjetOS. Pour se trouver, les PC s'écrivent par des relais publics du réseau Nostr. Le lieu de rencontre et la clé de chiffrement viennent du code (étiré par PBKDF2, 600 000 tours) ou, entre proches, d'un secret échangé pendant un appel ; ce lieu change chaque jour. Un relais voit donc passer des messages chiffrés, avec une adresse IP et une heure, rien d'autre. L'image et le son passent ensuite d'un PC à l'autre en WebRTC ; un serveur STUN public dit seulement à chaque PC son adresse vue d'Internet. Quatre images identiques des deux côtés prouvent que personne n'est au milieu.

Certains réseaux d'entreprise ou d'hôtel, et quelques box, empêchent deux PC de se joindre. Il faudrait alors un serveur qui relaie tout (TURN) : DjetOS n'en fournit pas et le dit à l'écran. Une école ou une association peut mettre les siens dans `/etc/djetos/salon.json` : `{"relais": ["wss://…"], "stun": "stun://…:3478", "turn": "turn://nom:mot@…:3478"}`.

Si un relais ferme, retire-le de `RELAIS` dans `djet_salon.py` et dans `docs/salon/salon.js` : `tests/salon.py --reseau` les essaie chaque mois. Pour voir la fenêtre sans caméra, `DJET_SALON_ESSAI=2 djet-salon`.

## Le foyer
`djet_foyer.py` contient une classe par marque, avec trois fonctions : `essaie(ip)` reconnaît l'appareil, `lit(c)` rend ce qu'il pilote et dans quel état, `fait(c, n, …)` agit. Pour ajouter une marque, écris sa classe, inscris-la dans `MARQUES`, et ajoute un faux appareil dans `tests/foyer.py`. Tout passe par le réseau local : une adresse extérieure est refusée, sauf pour un Home Assistant dont on a tapé l'adresse.

La recherche frappe à chaque adresse du réseau, une par une, au lieu d'écouter les annonces des appareils : le pare-feu reste fermé. Les ponts signent eux-mêmes leur certificat ; la première empreinte est retenue et un changement est refusé. Mots de passe et jetons sont dans `~/.local/share/djetos/foyer/foyer.json`, lisible par la personne seulement.

« Tout éteindre » ne touche que les lampes, jamais une prise (un congélateur peut y être branché), sauf si on l'a coché. Une porte de garage n'obéit que si on la nomme.

Les ampoules et prises Tapo, Tuya et la plupart des chauffages qui passent par le nuage de leur fabricant ne se commandent pas directement : il faut Home Assistant. Matter et Zigbee aussi.

`python3 tests/foyer.py --faux=10.0.0.` garde les treize faux appareils en marche avec leurs vrais ports, pour essayer la fenêtre (il faut que ces adresses existent sur le PC).

## Le pinceau
`djet_pinceau.py` fait la photo, `djet_affiche.py` les affiches, `djet_affiche_modeles.py` les quinze modèles, `djet_pinceau_fen.py` la fenêtre. Rien n'est appliqué à la photo d'origine : `Photo.r` garde les réglages, et `rend()` les rejoue à la taille voulue.

Enlever le fond et effacer un objet demandent un petit moteur (`python3-onnxruntime`, installé au premier usage par `djet-admin pinceau`) et des réseaux téléchargés par `djet-modele` : ISNet, ou Silueta sous 5 Go de mémoire, et MI-GAN pour la gomme. Le moteur n'existe que sur la base 26.04. Le calcul tourne dans un programme à part (`djet_pinceau_reseau.py`), qui rend sa mémoire en partant.

« Cacher » remplace les pixels eux-mêmes. Dès que quelque chose a été caché ou effacé, la copie perd aussi le lieu et la vignette de l'ancienne photo.

Pour ajouter un modèle d'affiche, écris une fonction dans `djet_affiche_modeles.py`, ajoute-la à `MODELES`, et mets ses phrases dans `babel/phrases.txt`. `tests/pinceau.py` vérifie que chaque texte tient, dans la langue du système ; lance-le avec `LANG=de_DE.UTF-8 LANGUAGE=de` pour les mots longs. `--reseau PHOTO` télécharge les vrais réseaux.

## L'orchestre
`djet_orchestre.py` contient les dispositions et les réglages, sans aucune fenêtre ; `djet_orchestre_fen.py` ce qui se voit ; `djet_orchestre_garde.py` le gardien, lancé avec la session par `djet-session` si `utile()` répond oui (jamais sur un PC en mode léger tant qu'on ne s'en sert pas). Les raccourcis parlent au gardien par le bus de session (`org.djetos.Orchestre`) ; sans gardien, la commande fait le travail elle-même.

Une activité est un bureau virtuel : l'activité numéro 2 est le bureau numéro 2, et ses réglages sont dans `~/.config/djetos-orchestre.json`. Les images des fenêtres restent en mémoire, elles ne sont jamais écrites.

Le gestionnaire de fenêtres ne colle pas une fenêtre au bord de l'écran quand `wrap_windows` est actif, ce qui est son réglage d'origine : DjetOS le coupe.

Tout cela parle à X11. Le passage à Wayland (18.5) demandera une autre façon de lire et de déplacer les fenêtres : la classe `X` et la classe `Chef` sont les seules à changer.

`python3 tests/orchestre.py` vérifie les dispositions ; `--ecran`, dans un écran vide, ouvre de vraies fenêtres et mesure où elles sont.

## Le turbo
`djet_turbo.py` mesure et décide, sans fenêtre et sans dépendance ; `djet_turbo_boutiques.py` écrit dans les réglages de Steam, Lutris et Heroic ; `djet_turbo_fen.py` montre.

Une partie lancée par `djet-turbo --enveloppe CLÉ -- commande` écrit un relevé MangoHud dans un dossier de passage, effacé à la fin : seul un résumé est gardé dans `~/.config/djetos-turbo.json`. `diagnostic` dit ce qui freine et propose un seul changement ; `apres` compare la partie suivante et garde ou revient en arrière. Un réglage refusé n'est pas réessayé. Si notre code échoue, le jeu démarre quand même, sans nous.

L'image calculée en plus petit passe par gamescope (base 26.04 seulement). S'il refuse de démarrer, DjetOS s'en souvient et change la définition de l'écran le temps de la partie.

Dans Steam, seule l'option de lancement du jeu est touchée, Steam fermé, avec une copie `.avant-djetos` de l'original. « Les délier » remet les options d'avant. Un Steam en Flatpak ne voit pas nos commandes : il n'est pas relié.

ProtonDB et AreWeAntiCheatYet ne sont interrogés qu'après un clic sur « Demander », et l'interrupteur est dans « Mon PC ».

`python3 tests/turbo.py` invente 360 PC et vérifie qu'aucun jeu n'en sort moins fluide ; `--image`, sous un écran, fait une vraie mesure ; `--reseau` interroge les vrais services.

## L'économe
`djet_econome.py` lit les capteurs, prévoit et décide, sans fenêtre ni dépendance ; `djet_econome_garde.py` est le gardien lancé avec la session (une dizaine de Mo, un relevé par minute, réveillé par le noyau quand on branche) ; `djet_econome_fen.py` montre. Sur un PC sans batterie, le gardien ne tourne que si on a demandé à suivre la consommation.

Il y a cinq niveaux d'économie, de 0 à 4 (`voulu`). Tout ce qui est changé est noté avant dans `~/.config/djetos-econome.json`, à la clé `avant`, et rendu quand on branche, même après un arrêt brutal. Une luminosité changée à la main n'est plus touchée.

Sur batterie, la puissance est mesurée. Sur secteur, elle vient, dans l'ordre : d'une prise connectée du Foyer, du compteur de la carte mère, ou du compteur du processeur auquel s'ajoute une moyenne pour le reste, apprise sur batterie. La fenêtre dit toujours laquelle. Le compteur du processeur est réservé à l'administrateur (il peut trahir ce que fait un logiciel) : le service `djet-energie` n'en donne qu'une moyenne par minute, et seulement si `/etc/djetos/compteur` existe.

La limite de charge est écrite par `djet-admin charge 80`, retenue dans `/etc/djetos/charge` et refaite au démarrage par `djet-charge.service`.

Le réglage de veille « Jamais » n'est pas écrit, il est retiré : il vaut 14 dans xfce4-power-manager 4.18 et 0 dans la 4.20.

`python3 tests/econome.py` invente 400 portables qui doivent tenir jusqu'à une heure donnée ; `--reel` lance le vrai gardien. Pour une fausse batterie dans une machine virtuelle : `modprobe test_power`, puis `/sys/module/test_power/parameters/`.

## Le bazar
Une création est un fichier `.djet` : du texte JSON, jamais un programme. `djet_bazar.py` ne garde que ce qu'il connaît (`propre`) et refuse le reste ; chaque genre est ensuite confié à l'outil qui le fait vivre (Les rouages, L'étincelle, Le mentor, Le pinceau, L'orchestre, L'horizon). `djet_bazar_fen.py` montre.

Le bazar en ligne est le dossier `bazar/` de la branche `depot` : `catalogue.asc`, signé avec la clé du dépôt, puis `c/` (les créations) et `v/` (les vignettes), dont le catalogue donne les empreintes. Une création échangée en route est refusée, et un catalogue plus ancien que le dernier vu ne le remplace pas.

**Quand quelqu'un propose une création** (une demande avec l'étiquette « création ») :

1. télécharge le fichier `.djet.json` joint ;
2. `python3 bazar.py voir fichier.djet.json` montre tout ce qu'il contient, et signale une adresse, un numéro, des images ou une action sur les fichiers ;
3. si elle est bonne, `python3 bazar.py accepter fichier.djet.json` la range dans `bazar/recus/` ;
4. `./publier-bazar.sh` refait le bazar, le signe et le publie. Le numéro de version de DjetOS ne change pas.

`python3 bazar.py retirer IDENTIFIANT` enlève une création reçue ; il faut ensuite publier de nouveau.

La fabrication dessine les vignettes des affiches : elle se fait dans un DjetOS, pour avoir ses polices. Ailleurs, `bazar.py fabriquer DOSSIER --sans-signer` se lance dans l'image, puis `bazar.py signer DOSSIER` sur le poste qui a la clé, et `BAZAR=DOSSIER ./publier-bazar.sh` publie.

Nos créations sont décrites dans `bazar/creations.py`, leurs textes en dix langues dans `bazar/textes.txt`. Les paysages sont calculés par `bazar/paysages.py` : même relief à toute heure, seuls le ciel et la lumière changent.

`python3 bazar.py verifier` contrôle tout sans rien fabriquer ; `python3 tests/bazar.py` essaie dans une image, et `--reseau` vérifie le bazar en ligne.

## L'envol
Deux affichages vivent côte à côte : X11 avec xfwm4, celui de départ, et Wayland avec labwc, dans la session `djetos-envol`. Xfce fait le bureau dans les deux. Les sessions Wayland d'Xfce et de labwc sont mises de côté (`.djetos-orig`) pour qu'il n'y en ait qu'une.

- `djet-envol-session` ouvre labwc. S'il n'arrive pas jusqu'au bureau, ou si la personne ne répond pas à « Tu vois bien ton bureau ? » en une minute, `djet_envol.py` remet l'ancien.
- `djet_vol_reglages.py` écrit la configuration de labwc (`~/.config/djetos-envol/`) d'après les réglages d'Xfce. Elle est refaite à chaque changement : pour y ajouter quelque chose, `en-plus.xml` dans le même dossier.
- `djet_vol_garde.py`, le gardien, suit les fenêtres, les bureaux, l'inactivité et la teinte de l'écran, et répond par D-Bus (`org.djetos.Envol`).
- Les gestes : labwc ne laisse pas un programme déplacer une fenêtre. Chaque geste est donc un raccourci posé sur une touche de braille, qu'aucun clavier ne porte, et que le gardien « appuie ».
- `djet_vol.py` est ce que nos outils appellent. Il suffit de lui demander `VOL` pour savoir où l'on est.
- `envol/outil` se fait passer pour xdotool, xrandr, xclip, xprop et les autres, qui ne voient rien sous Wayland.
- `protocoles/` contient les protocoles traduits en Python par pywayland. Ils ne se modifient pas à la main.
- `outils/verrou.py` traduit l'écran verrouillé.

`python3 tests/envol.py` vérifie sans écran ; `sudo tests/envol_session.sh rootfs` ouvre une vraie session dans l'image, en mémoire, et s'en sert : fenêtres, activités, espion de touches, film, partage, verrou.

La touche Windows seule vaut Ctrl + Échap, qui ouvre le menu : par labwc sous Wayland, par `xcape` sous X11. « Une touche à la fois » la coupe.

## Les logiciels téléchargés
`djet-paquet` s'ouvre au double-clic sur un `.deb` ou une AppImage. `djet_paquet.py` lit la fiche et simule l'installation, sans aucun droit. `djet-paquet-poser` installe, en administrateur : il a sa propre autorisation (`org.djetos.paquet`), qui redemande le mot de passe à chaque fois, parce qu'un `.deb` donne tous les droits à son auteur. Il travaille sur sa propre copie, et seulement si son empreinte est celle du fichier montré à l'écran.

Une AppImage est rangée dans `~/Applications`. De sa fiche, on ne garde que le nom, la description et l'icône, jamais la commande. Le profil AppArmor `djetos-appimage` leur rend le seul droit dont beaucoup ont besoin (créer leur espace isolé).

`python3 tests/paquet.py --apt` essaie dans une image.
