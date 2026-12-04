"""Génère _brand_defaults.py (bot + salon pré-configurés) pour le build.

Le fichier produit contient le token du bot : il est volontairement HORS du
dépôt (listé dans .gitignore) et n'est écrit que dans l'exécutable construit.

Sources, par ordre de priorité :
  1. variables d'environnement FILESCREEN_TOKEN / FILESCREEN_CHANNEL
  2. la configuration locale (~/filescreen_config.json)
  3. le Gestionnaire d'identifiants Windows (le token y est rangé depuis la v2.8)
  4. le _brand_defaults.py déjà présent (le token par défaut n'est plus écrit dans
     la config ni dans le coffre : sans ça, un rebuild l'effacerait)

Le token n'est jamais affiché ; seul un accusé (présent / longueur) l'est.
Lancé sans token disponible, écrit des valeurs vides (build « sources »).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "_brand_defaults.py")


def _from_config():
    path = os.path.join(os.path.expanduser("~"), "filescreen_config.json")
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            d = json.load(f)
        return str(d.get("token", "")), str(d.get("channel_id", ""))
    except Exception:
        return "", ""


def _from_keyring():
    try:
        import keyring
        return keyring.get_password("FileScreen", "bot_token") or ""
    except Exception:
        return ""


def _from_existing_defaults():
    """(token, salon) du _brand_defaults.py actuel, sans jamais les afficher."""
    try:
        import re
        with open(OUT, "r", encoding="utf-8") as f:
            src = f.read()
        tok = re.search(r"^DEFAULT_TOKEN = (['\"])(.*)\1$", src, re.M)
        ch = re.search(r"^DEFAULT_CHANNEL = (['\"])(.*)\1$", src, re.M)
        return (tok.group(2) if tok else ""), (ch.group(2) if ch else "")
    except Exception:
        return "", ""


def main():
    token = os.environ.get("FILESCREEN_TOKEN", "").strip()
    channel = os.environ.get("FILESCREEN_CHANNEL", "").strip()
    if not token or not channel:
        c_token, c_channel = _from_config()
        token = token or c_token
        channel = channel or c_channel
    if not token:
        token = _from_keyring()
    if not token or not channel:
        e_token, e_channel = _from_existing_defaults()
        token = token or e_token
        channel = channel or e_channel

    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("# Généré par make_brand_defaults.py — NE PAS VERSIONNER (contient le token).\n")
        f.write(f"DEFAULT_TOKEN = {token!r}\n")
        f.write(f"DEFAULT_CHANNEL = {channel!r}\n")

    # N'affiche jamais le token lui-même.
    print(f"[brand] _brand_defaults.py écrit : token {'présent (' + str(len(token)) + ' car.)' if token else 'ABSENT'}, "
          f"salon {channel or 'ABSENT'}")
    if not token:
        print("[brand] Aucun token : l'app demandera la configuration au premier lancement.")


if __name__ == "__main__":
    main()
