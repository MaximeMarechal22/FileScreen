"""
FileScreen v2.7.0
- Bot Discord -> overlay image/video/texte en temps reel
- Son video via ffmpeg embarque (static-ffmpeg)
- Barre de progression correcte pour images et videos
- Telechargements dans des threads separes (pas de blocage tkinter)
- UI redessinee, imports lourds differees pour demarrage rapide
- v2.1: cache images LRU, session requests persistante, pool threads, optimisations memoire
- v2.2: commandes avancees (@pseudo, !anim, #modif, !option), nouveau logo
- v2.3: syntaxe simplifiee (!chute au lieu de ![chute]), couleur d'accent personnalisable, UI amelioree, auto-update : verification au demarrage, pop-up si MàJ dispo, telechargement + relance installeur
- v2.4: tous les GIF Discord (Tenor sans cle API, Giphy, gifv/mp4, stickers, emojis animes,
  WebP/APNG animes), commandes appliquees aux GIF, frames GIF correctes + preparation parallele,
  recherche de MaJ manuelle (Reglages) + toutes les 6 h, config sauvegardee/restauree (token + salon),
  la file d'attente ne se bloque plus sur un message ignore
- v2.5: onglet Connexion repare, vrai statut de connexion (erreurs expliquees), seul l'intent
  Message Content requis, connexion automatique, lancement avec Windows, journal
  (%APPDATA%/FileScreen/filescreen.log), videos fluides (sans console ffmpeg, duree/taille
  plafonnees, animations d'entree), animations spin/glitch/flou sur les textes, menu
  « Effacer l'ecran » dans la zone de notification
- v2.6: onglet GIF (tendances, recherche Tenor, suggestions, favoris, recents, apercus animes,
  fenetre d'envoi avec cible/animation/taille/effets/duree/legende, envoi sur Discord par le bot
  avec le vrai expediteur, test sur son ecran), libelles complets dans la barre laterale,
  notifications toast, bouton Rejouer dans l'historique ; rotation des ecrans (!vertical, !envers,
  !horizontal) chez ceux qui l'autorisent, retour automatique, boutons dans l'onglet GIF
- v2.7: bot + salon pre-configures (l'app se connecte seule, rien a saisir), rotation
  autorisee par defaut (desactivable, retour auto), restauration multi-ecrans fiabilisee
- v2.7.1: GIF du selecteur Discord (Klipy…) affiches au lieu du texte du lien (attente de
  l'embed ajoute apres coup), liens de pieces jointes Discord expires rafraichis,
  defilement a la molette deux fois plus rapide, nouveaux effets !bounce (rebonds sur les
  bords), !boomerang, !saute, !orbite ; !yeet / !bounce sur tous les ecrans (#2ecrans /
  #1ecran, reglage par defaut dans Reglages, choix « Ecrans » dans la fenetre d'envoi)
"""

import sys
import threading

from commands import update_readme_table

if __name__ == "__main__" and "--gen-readme" in sys.argv:
    # python main.py --gen-readme : régénère le tableau des commandes du README (sans lancer l'appli)
    try:
        print("README.md mis à jour" if update_readme_table() else "README.md déjà à jour")
        sys.exit(0)
    except Exception as _e:
        print(f"Erreur : {_e}")
        sys.exit(1)


def main():
    import libs
    # Chargement différé des bibliothèques lourdes pendant l'affichage du splash
    threading.Thread(target=libs._load_heavy_libs, daemon=True).start()

    # ── Instance unique : mutex Windows ────────────────────────────────────
    # Si une instance tourne déjà, on la ramène au premier plan et on quitte.
    import ctypes, ctypes.wintypes
    _MUTEX_NAME = "FileScreen_SingleInstance_Mutex"
    _kernel32   = ctypes.windll.kernel32

    _mutex = _kernel32.CreateMutexW(None, False, _MUTEX_NAME)
    _already_running = (_kernel32.GetLastError() == 183)  # ERROR_ALREADY_EXISTS

    if _already_running:
        # Trouver la fenêtre principale de l'instance existante et la restaurer
        _hwnd = ctypes.windll.user32.FindWindowW(None, "FileScreen")
        if _hwnd:
            SW_RESTORE = 9
            ctypes.windll.user32.ShowWindow(_hwnd, SW_RESTORE)
            ctypes.windll.user32.SetForegroundWindow(_hwnd)
        sys.exit(0)

    # Charger l'accent AVANT le splash pour que C_RED soit correct dès le départ
    import theme
    from config import load_config
    _cfg_early = load_config()
    theme._set_accent(_cfg_early.get("accent_color", "#e63333"))

    from ui.splash import run_splash
    run_splash(_cfg_early)


if __name__ == "__main__":
    main()
