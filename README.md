# FileScreen

**FileScreen** est une application Windows qui permet d'afficher des images, vidéos ou textes en overlay sur l'écran, déclenchés en temps réel depuis un salon Discord.

---

## Fonctionnalités

- **Onglet GIF** — parcours les GIF tendance, recherche (« bravo », « mdr »…), garde tes favoris ⭐, et envoie un GIF dans le salon en un clic : choisis la cible, l'animation, la taille, les effets, la durée et une légende. Tout le monde le voit en overlay, avec ton pseudo. Tu peux aussi le tester sur ton écran avant

- **Overlay en temps réel** — un bot Discord écoute un salon et affiche le média sur l'écran de l'hôte
- **Images & vidéos** — lecture via ffmpeg embarqué (pas d'installation séparée requise)
- **Tous les GIF Discord** — pièces jointes, GIF du sélecteur Discord (Tenor), Giphy, liens directs, GIF au format vidéo (gifv/mp4, Imgur…), stickers animés, emojis animés envoyés seuls, WebP/PNG animés. Toutes les commandes (`@pseudo`, animations, `#modif`, `!long`…) s'appliquent aussi aux GIF, qui sont joués au moins une fois en entier
- **Animations d'entrée** — chute, spin, glitch, tremble, zoom, yeet, fondu, flou
- **Modificateurs visuels** — grand, petit, retourne, miroir, noir & blanc
- **Ciblage par pseudo** — un overlay peut ne s'afficher que pour un utilisateur précis (`@pseudo`)
- **Son d'annonce** — bip sonore configurable à l'arrivée d'un overlay
- **Couleur d'accent personnalisable** — interface adaptée à ta charte
- **Rotation des écrans** — `!vertical`, `!envers` (ou les boutons de l'onglet GIF) font tourner l'écran de tous ceux qui ont l'app ouverte… **et qui l'ont autorisé** dans Réglages. Retour automatique après 10 s (30 s avec `!long`), `!horizontal` / `!clear` / la fermeture de l'app remettent l'écran droit, et un redémarrage aussi
- **Historique des overlays** — les 200 derniers affichages sont conservés, et chacun peut être rejoué sur ton écran
- **Connexion automatique & lancement avec Windows** — FileScreen peut démarrer avec la session, réduit dans la zone de notification, et se connecter tout seul au bot
- **Statut de connexion fiable** — en cas de problème (token invalide, intent manquant, salon introuvable), l'onglet Connexion explique quoi corriger
- **Vidéos fluides** — lecture synchronisée avec le son, jouées en entier jusqu'à 60 s (3 min avec `!long`, 1 s avec `!flash`)
- **Journal** — `%APPDATA%\FileScreen\filescreen.log`, accessible depuis l'onglet Connexion
- **Auto-update** — recherche des mises à jour au démarrage, toutes les 6 h et à la demande (bouton dans Réglages) ; le token du bot et l'ID du salon sont conservés

---

## Syntaxe des commandes Discord

Les commandes s'écrivent directement dans le message Discord, avec le lien ou texte à afficher. Tape **`!aide`** (ou `!help`) dans le salon : le bot répond avec cette liste.

**La règle des préfixes :**

- **`!` = comportement / action** : contrôle (`!skip`, `!clear`), animation d'entrée, son, durée, rotation de l'écran, aide.
- **`#` = style / apparence du média** : taille, retournement, miroir, noir & blanc (et la zone où voyagent les effets : `#1ecran` / `#2ecrans`).
- **`@` = destinataire** : cible un pseudo précis.

Une commande mal tapée (`!chtue`) reçoit un ❓ et une réponse du bot : « Commande inconnue : !chtue — tu voulais dire !chute ? ». Les hashtags ou mots éloignés de toute commande ne déclenchent rien.

> Le tableau ci-dessous est **généré** depuis le registre des commandes de `commands.py` (`python main.py --gen-readme`) : ne le modifie pas à la main.

<!-- COMMANDES:DEBUT -->
| Catégorie | Commande | Effet | Exemple |
|---|---|---|---|
| Aide | `!aide` (alias `!help`) | Affiche cette liste de commandes dans le salon | `!aide` |
| Contrôle | `!skip` | Ferme l'affichage en cours, passe au suivant | `!skip` |
| Contrôle | `!clear` | Ferme tout, vide la file d'attente et remet l'écran droit | `!clear` |
| Ciblage | `@pseudo` | Envoie uniquement à ce pseudo (plusieurs @ possibles ; rien = tout le monde) | `@alice @bob image.png` |
| Animations | `!chute` | Tombe du haut avec rebond | `!chute photo.png` |
| Animations | `!spin` | Arrive en tournant sur lui-même | `!spin meme.gif` |
| Animations | `!glitch` | Distorsion RGB à l'apparition | `!glitch #nb meme.jpg` |
| Animations | `!tremble` | Tremble frénétiquement 1,5 s | `!tremble image.png` |
| Animations | `!zoom` | Zoom brutal depuis le centre | `!zoom image.png` |
| Animations | `!yeet` | Traverse l'écran (tous tes écrans) en diagonale | `!yeet #petit video.mp4` |
| Animations | `!fondu` | Apparition en fondu doux | `!fondu image.png` |
| Animations | `!flou` | Flou progressif avant apparition | `!flou image.png` |
| Animations | `!bounce` | Rebondit sur les bords des écrans (logo DVD) | `!bounce image.png` |
| Animations | `!boomerang` | File jusqu'au bord et revient | `!boomerang image.png` |
| Animations | `!saute` | Sautille sur place | `!saute image.png` |
| Animations | `!orbite` | Tourne en rond | `!orbite image.png` |
| Modificateurs | `#grand` | 80 % de l'écran | `#grand image.png` |
| Modificateurs | `#petit` | Miniature 180 px | `#petit image.png` |
| Modificateurs | `#retourne` | Image à l'envers | `!tremble #retourne image.png` |
| Modificateurs | `#miroir` | Effet miroir horizontal | `#miroir image.png` |
| Modificateurs | `#nb` | Noir et blanc | `#nb image.png` |
| Modificateurs | `#2ecrans` | Yeet / bounce / boomerang sur tous les écrans | `!bounce #2ecrans image.png` |
| Modificateurs | `#1ecran` | Yeet / bounce / boomerang sur l'écran principal seulement | `!yeet #1ecran image.png` |
| Écrans | `!vertical` | Tourne l'écran à 90° (chez ceux qui l'autorisent, retour auto) | `@alice !vertical` |
| Écrans | `!envers` | Met l'écran à l'envers | `!envers !long` |
| Écrans | `!horizontal` | Remet l'écran droit | `!horizontal` |
| Écrans | `!rotation 270` | Angle au choix : 90, 180 ou 270 | `!rotation 270` |
| Son & durée | `!fort` | Son à fond (déjà le cas : le son est bloqué à 100 %) | `!fort meme.mp4` |
| Son & durée | `!muet` | Affiche sans son | `!muet clip.mp4` |
| Son & durée | `!long` | Reste 30 secondes (écran tourné : 30 s au lieu de 10 s) | `!long photo.png` |
| Son & durée | `!flash` | Disparaît après 1 seconde | `!flash image.png` |
<!-- COMMANDES:FIN -->

**Exemples :**
```
https://exemple.com/image.png @alice !chute #grand
Une blague en texte @bob !glitch
https://exemple.com/clip.mp4 !muet !long
https://tenor.com/view/... @alice !spin #grand #miroir
```

---

## Retour visuel dans Discord

Le bot réagit au message d'origine : ⏳ mis en file d'attente (un autre overlay est en cours), ✅ affiché, ❌ échec d'affichage (média illisible…), ❓ commande inconnue, 🔕 « ne pas déranger » actif, 🚫 expéditeur refusé. Si le bot n'a pas la permission d'ajouter des réactions, l'overlay s'affiche quand même (l'erreur est notée dans le journal).

---

## Mode panique, ne pas déranger, autorisations

Tout se règle dans l'onglet **Contrôle** de l'appli.

- **Mode panique** : raccourci clavier global (**Ctrl+Alt+Échap** par défaut, modifiable), bouton ⛔ dans l'appli, ou entrée « Tout couper (panique) » dans le menu de l'icône de la zone de notification. Il vide la file d'attente, ferme tous les overlays, remet les écrans à l'endroit, coupe les sons, puis active « ne pas déranger » pendant 30 minutes.
- **Ne pas déranger** : 15 min, 30 min, 1 h ou jusqu'à réactivation. Pendant ce mode, les messages sont ignorés (ils ne sont pas mis en file) et le bot réagit 🔕. Le temps restant s'affiche dans l'appli et dans le menu de la zone de notification.
- **File d'attente** : liste des éléments en attente (auteur + type), suppression d'un élément ou de toute la file.
- **Autorisations** : liste de personnes bloquées et liste de personnes autorisées, par **ID Discord** (le pseudo affiché n'est qu'une info). Par défaut : tout le monde sauf les bloqués ; option « seulement les autorisés ». Un message refusé reçoit 🚫.

---

## Installation

1. Télécharge le dernier installeur `.exe` depuis la page [Releases](../../releases)
2. Lance l'installeur et suis les étapes
3. L'app est livrée **pré-configurée** (bot + salon) : elle se connecte toute seule au premier démarrage. Renseigne seulement ton **pseudo** dans l'onglet Connexion (pour le ciblage `@pseudo`).
   - Pour utiliser **ton propre** bot : un **assistant pas à pas** s'ouvre au premier lancement si aucun token / salon n'est configuré (créer le bot, activer l'intent Message Content, l'inviter avec les permissions minimales, coller le token et l'ID du salon, tester la connexion). Il reste accessible depuis l'onglet Connexion.

> Le bot Discord doit avoir les permissions **Voir le salon**, **Lire l'historique des messages** et **Envoyer des messages** (pour l'onglet GIF) sur le salon configuré.
> Dans le [portail développeur Discord](https://discord.com/developers/applications), onglet **Bot**, active **Message Content Intent** (les autres intents privilégiés ne sont pas nécessaires).
>
> Astuce : pour l'ID du salon, active le mode développeur de Discord puis clic droit sur le salon › **Copier l'identifiant** (un lien de salon collé est aussi accepté).

---

## Mise à jour

FileScreen vérifie automatiquement si une nouvelle version est disponible : au démarrage, puis toutes les 6 heures (désactivable dans **Réglages › Mises à jour**). Si c'est le cas, une pop-up s'affiche avec les notes de version. Clique sur **Mettre à jour** : l'installeur est téléchargé et lancé, puis l'app se ferme et se réinstalle toute seule.

Tu peux aussi lancer une recherche à tout moment avec le bouton **Rechercher des mises à jour** dans **Réglages › Mises à jour**.

**Tes réglages sont conservés** : la configuration (token du bot, ID du salon, pseudo…) est enregistrée hors du dossier d'installation, dans `%USERPROFILE%\filescreen_config.json`, avec une copie de secours dans `%APPDATA%\FileScreen\config_backup.json`. Elle est sauvegardée juste avant le lancement de l'installeur, et si le fichier principal est supprimé, vidé ou corrompu, FileScreen la restaure automatiquement depuis la copie.

Tu peux aussi télécharger manuellement le dernier installeur sur la page [Releases](../../releases).

---

## Lancer depuis le code source

### Prérequis

- Python 3.10+
- Les dépendances suivantes :

```
pip install -r requirements.txt
```

### Lancer

```bash
python main.py
```

Pour régénérer le tableau des commandes de ce README après avoir modifié le registre `COMMANDS` de `commands.py` :

```bash
python main.py --gen-readme
```

---

## Publier une mise à jour (pour les développeurs)

1. Incrémente `APP_VERSION` dans `config.py` (ex: `"2.5.0"`)
2. Compile l'installeur : `powershell -ExecutionPolicy Bypass -File build.ps1`
   (prérequis : Python 3.14 et [Inno Setup 6](https://jrsoftware.org/isinfo.php) — `winget install JRSoftware.InnoSetup`).
   Résultat : `dist\FileScreen_Setup.exe`
3. Sur GitHub, crée une **Release** avec le tag `v2.5.0`
4. Upload `FileScreen_Setup.exe` en tant qu'**asset** de la release
5. FileScreen détectera automatiquement la nouvelle version (au démarrage, toutes les 6 h, ou via le bouton **Rechercher des mises à jour**)

> L'exécutable est construit avec **cx_Freeze** (`setup_freeze.py`) et l'installeur avec **Inno Setup** (`installer/FileScreen.iss`).
> Ne change pas `AppId=FileScreen` dans le script Inno : c'est ce qui permet de mettre à jour les installations existantes au lieu d'en créer une deuxième.

---

## Dépendances

| Librairie | Rôle |
|---|---|
| `customtkinter` | Interface graphique moderne |
| `discord.py` | Bot Discord |
| `requests` | Téléchargements HTTP |
| `Pillow` | Traitement des images |
| `pygame` | Son d'annonce |
| `opencv-python` | Lecture vidéo frame par frame |
| `static-ffmpeg` | ffmpeg embarqué (son vidéo) |
| `numpy` | Génération du bip sonore |
| `pystray` | Icône de la zone de notification |
| `keyring` | Token rangé dans le Gestionnaire d'identifiants Windows |

---

## Sécurité

- **Le token par défaut est embarqué dans l'installeur et peut être extrait.** cx_Freeze empaquette le code, il ne le chiffre pas : quiconque installe l'app peut retrouver le token du bot pré-configuré. Considère-le comme semi-public et ne donne au bot que le strict nécessaire.
- **Permissions minimales recommandées pour le bot** (jamais *Administrator*) : View Channel, Send Messages, Read Message History, Add Reactions, Embed Links, Attach Files. Intent privilégié requis : **Message Content** uniquement.
- **Régénérer le token** (s'il a fuité) : [portail développeur](https://discord.com/developers/applications) › ton application › **Bot** › **Reset Token**, puis mets à jour le token embarqué, reconstruis l'installeur et publie une nouvelle release. L'ancien token est invalide dès le reset.
- **Alternative future possible** : un serveur relais qui garde le token et ne transmet que les messages du salon aux applis (le token ne serait plus distribué du tout). **Non implémenté.**
- **Ton propre token** (si tu utilises ton bot) est stocké dans le **Gestionnaire d'identifiants Windows** (bibliothèque `keyring`), et non en clair dans `filescreen_config.json`. Un token trouvé en clair dans l'ancien fichier de config est déplacé automatiquement au démarrage. Si le coffre est indisponible, FileScreen se rabat sur le fichier de config (avertissement dans le journal). Le token embarqué par défaut n'est pas recopié dans le coffre tant que tu ne le remplaces pas.

---

## Licence

Ce projet est distribué sous **licence MIT** — voir le fichier [`LICENSE`](LICENSE).
