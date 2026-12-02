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

Les commandes s'écrivent directement dans le message Discord, avec le lien ou texte à afficher.

| Commande | Effet |
|---|---|
| `@pseudo` | Cible un utilisateur précis (sans `@` = tout le monde) |
| `!chute` `!spin` `!glitch` `!tremble` `!zoom` `!yeet` `!fondu` `!flou` | Animation d'entrée |
| `#grand` `#petit` | Taille de l'overlay |
| `#retourne` `#miroir` | Transformation visuelle |
| `#nb` | Noir & blanc |
| `!fort` | Volume au maximum |
| `!muet` | Coupe le son |
| `!long` | Durée étendue (30 s) |
| `!flash` | Durée très courte (1 s) |
| `!clear` | Efface l'overlay en cours, vide la file d'attente et remet l'écran droit |
| `!vertical` `!envers` `!rotation 270` | Tourne l'écran (chez ceux qui l'autorisent, retour auto 10 s / 30 s avec `!long`) |
| `!horizontal` | Remet l'écran droit |

**Exemples :**
```
https://exemple.com/image.png @alice !chute #grand
Une blague en texte @bob !glitch
https://exemple.com/clip.mp4 !muet !long
https://tenor.com/view/... @alice !spin #grand #miroir
```

---

## Installation

1. Télécharge le dernier installeur `.exe` depuis la page [Releases](../../releases)
2. Lance l'installeur et suis les étapes
3. L'app est livrée **pré-configurée** (bot + salon) : elle se connecte toute seule au premier démarrage. Renseigne seulement ton **pseudo** dans l'onglet Connexion (pour le ciblage `@pseudo`).
   - Pour utiliser **ton propre** bot, remplace le token et l'ID du salon dans l'onglet Connexion.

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

---

## Publier une mise à jour (pour les développeurs)

1. Incrémente `APP_VERSION` dans `main.py` (ex: `"2.5.0"`)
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

---

## Licence

Ce projet est distribué sans licence particulière — usage personnel uniquement.
