"""Configuration : constantes, chemins, lecture/écriture de la config, token (keyring), journal, démarrage avec Windows."""

import sys
import threading
import json
import os
from datetime import datetime


# ── Version de l'application ───────────────────────────────────────────────
APP_VERSION = "2.8.0"   # ← à incrémenter à chaque release publiée sur GitHub
# ── config ─────────────────────────────────────────────────────────────────
# Le fichier de config est stocké HORS du dossier d'installation : une mise à
# jour (ou une réinstallation) ne le touche jamais. Une copie de secours est
# gardée dans %APPDATA%\FileScreen pour récupérer le token / l'ID du salon si le
# fichier principal est supprimé, vidé ou corrompu.
_APPDATA_DIR       = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "FileScreen")
CONFIG_FILE        = os.path.join(os.path.expanduser("~"), "filescreen_config.json")
CONFIG_BACKUP_FILE = os.path.join(_APPDATA_DIR, "config_backup.json")

# Bot + salon pré-configurés : injectés au build dans _brand_defaults.py (hors
# du code source public). Ainsi l'app se connecte toute seule, sans que personne
# ait à saisir quoi que ce soit. Absent (dépôt / sources) -> champs vides.
try:
    from _brand_defaults import DEFAULT_TOKEN as _BRAND_TOKEN, DEFAULT_CHANNEL as _BRAND_CHANNEL
except Exception:
    _BRAND_TOKEN = _BRAND_CHANNEL = ""

DEFAULT_CONFIG = {
    "token": _BRAND_TOKEN, "channel_id": _BRAND_CHANNEL, "username": "",
    "volume": 50, "announce_sound": True, "display_duration": 8,
    "random_position": False, "position": "haut", "show_text": True,
    "accent_color": "#e63333",
    "auto_update_check": True,
    "auto_connect": True,          # connexion au bot dès le lancement
    "start_with_windows": False,   # lancement automatique à l'ouverture de session
    "allow_screen_rotation": True,   # par défaut : les autres peuvent tourner MON écran
    "effects_all_screens": True,     # yeet / bounce / boomerang traversent tous mes écrans
                                     # (sécurisé : retour auto, désactivable dans Réglages)
}
# Clés « précieuses » : jamais écrasées par une valeur vide venue d'un fichier abîmé
_PRECIOUS_KEYS = ("token", "channel_id", "username")
_config_lock = threading.Lock()

def _read_json_file(path):
    """Lit un fichier JSON (dict). Retourne None s'il est absent ou illisible."""
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except FileNotFoundError:
        return None
    except Exception as e:
        print(f"[CONFIG] Fichier illisible ({path}) : {e}")
        return None

def _write_json_atomic(path, data):
    """Écrit via un fichier temporaire puis remplace : jamais de fichier à moitié écrit."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)

# ── token dans le Gestionnaire d'identifiants Windows (keyring) ───────────
# Le token d'un utilisateur n'est plus écrit en clair dans filescreen_config.json :
# il vit dans le coffre Windows. Si keyring échoue (backend absent, coffre
# verrouillé…), on se replie sur le JSON avec un avertissement : jamais de plantage.
# Le token embarqué par défaut (_brand_defaults) n'est jamais recopié dans keyring
# tant que l'utilisateur ne l'a pas remplacé par le sien.
_KEYRING_SERVICE = "FileScreen"
_KEYRING_ACCOUNT = "bot_token"
_keyring_backend = None          # None = pas encore initialisé, False = indisponible
_keyring_last    = None          # dernière valeur connue du coffre (évite des écritures inutiles)

def _get_keyring():
    """Backend keyring utilisable, ou None (avec un avertissement dans le journal)."""
    global _keyring_backend
    if _keyring_backend is None:
        try:
            import keyring
            backend = None
            if sys.platform == "win32":
                try:     # explicite : fiable aussi dans l'exe gelé (entry points absents)
                    from keyring.backends.Windows import WinVaultKeyring
                    backend = WinVaultKeyring()
                except Exception:
                    backend = None
            _keyring_backend = backend or keyring.get_keyring()
        except Exception as e:
            log(f"[SECURITE] keyring indisponible, token conservé dans le fichier de config : {e}")
            _keyring_backend = False
    return _keyring_backend or None

def keyring_get_token():
    """Token enregistré dans le coffre Windows ('' si absent ou coffre indisponible)."""
    global _keyring_last
    kr = _get_keyring()
    if kr is None:
        return ""
    try:
        tok = kr.get_password(_KEYRING_SERVICE, _KEYRING_ACCOUNT) or ""
        _keyring_last = tok
        return tok
    except Exception as e:
        log(f"[SECURITE] Lecture du coffre impossible : {e}")
        return ""

def keyring_set_token(token):
    """Enregistre (ou, si vide, supprime) le token dans le coffre. True si c'est fait."""
    global _keyring_last
    kr = _get_keyring()
    if kr is None:
        return False
    try:
        if _keyring_last == token:
            return True
        if token:
            kr.set_password(_KEYRING_SERVICE, _KEYRING_ACCOUNT, token)
        else:
            try: kr.delete_password(_KEYRING_SERVICE, _KEYRING_ACCOUNT)
            except Exception: pass
        _keyring_last = token
        return True
    except Exception as e:
        log(f"[SECURITE] Écriture dans le coffre impossible, repli sur le fichier de config : {e}")
        return False

def _split_token_for_disk(token):
    """Décide où vit le token : retourne ce qui doit être écrit dans le JSON ('' si coffre/défaut)."""
    token = (token or "").strip()
    if not token or token == _BRAND_TOKEN:
        return ""                            # le token embarqué n'est jamais écrit sur disque
                                             # (vider le coffre = action explicite : keyring_set_token(""))
    if keyring_set_token(token):
        return ""
    return token                             # repli : en clair dans le JSON (avertissement déjà loggé)

def load_config():
    cfg    = DEFAULT_CONFIG.copy()
    main   = _read_json_file(CONFIG_FILE)
    backup = _read_json_file(CONFIG_BACKUP_FILE)

    if main is not None:
        cfg.update(main)
    elif backup is not None:
        cfg.update(backup)
        print("[CONFIG] Config principale absente/illisible : restaurée depuis la sauvegarde")

    # Récupère token / salon / pseudo depuis la sauvegarde s'ils ont disparu
    restored = False
    if backup:
        for k in _PRECIOUS_KEYS:
            if not str(cfg.get(k, "")).strip() and str(backup.get(k, "")).strip():
                cfg[k] = backup[k]
                restored = True

    # Token : migration du clair vers le coffre Windows, puis lecture depuis le coffre.
    json_token = str(cfg.get("token", "")).strip()
    if json_token and json_token != _BRAND_TOKEN:
        if keyring_set_token(json_token):            # migration : sera retiré du JSON à la réécriture
            log("[SECURITE] Token déplacé du fichier de config vers le Gestionnaire d'identifiants Windows")
            restored = True
        else:
            log("[SECURITE] Avertissement : le token reste en clair dans le fichier de config")
    else:
        stored = keyring_get_token()
        cfg["token"] = stored                        # '' si rien -> repli sur le token embarqué ci-dessous

    # Bot/salon pré-configurés : complète ce qui est resté vide (ancien utilisateur
    # qui met à jour, config réinitialisée…) pour que l'app reste connectée.
    for k, v in (("token", _BRAND_TOKEN), ("channel_id", _BRAND_CHANNEL)):
        if not str(cfg.get(k, "")).strip() and v:
            cfg[k] = v
            restored = True
    if restored or (main is None and backup is not None):
        try: save_config(cfg)
        except Exception as e: print(f"[CONFIG] Réécriture impossible : {e}")
    return cfg

def save_config(cfg):
    data = dict(cfg)
    if "token" in data:
        data["token"] = _split_token_for_disk(data["token"])     # jamais de token en clair si le coffre marche
    with _config_lock:
        _write_json_atomic(CONFIG_FILE, data)
        try:
            _write_json_atomic(CONFIG_BACKUP_FILE, data)
        except Exception as e:
            print(f"[CONFIG] Sauvegarde de secours impossible : {e}")

# ── logs ───────────────────────────────────────────────────────────────────
_log_callback = None
_log_lock = threading.Lock()

LOG_FILE      = os.path.join(_APPDATA_DIR, "filescreen.log")
_LOG_MAX_SIZE = 1_000_000   # au-delà, l'ancien journal devient filescreen.log.1

def _write_log_file(line):
    """Journal persistant : l'exe n'a pas de console, c'est le seul moyen de
    comprendre un problème chez un utilisateur. Ne contient jamais le token."""
    with _log_lock:
        try:
            os.makedirs(_APPDATA_DIR, exist_ok=True)
            if os.path.exists(LOG_FILE) and os.path.getsize(LOG_FILE) > _LOG_MAX_SIZE:
                os.replace(LOG_FILE, LOG_FILE + ".1")
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {line}\n")
        except Exception:
            pass

def _open_log_file():
    try:
        if not os.path.exists(LOG_FILE):
            _write_log_file("[LOG] Journal créé")
        os.startfile(LOG_FILE)
    except Exception as e:
        print(f"[LOG] Ouverture impossible : {e}")

def log(msg):
    try: print(msg)
    except Exception: pass      # pas de console (exe) ou caractère non affichable
    _write_log_file(str(msg))
    cb = _log_callback  # [PERF] lecture atomique locale évite race condition
    if cb is not None:
        try: cb(msg)
        except Exception: pass

# ── lancement avec Windows ────────────────────────────────────────────────
_RUN_KEY   = r"Software\Microsoft\Windows\CurrentVersion\Run"
_RUN_VALUE = "FileScreen"

def _autostart_command():
    """Commande lancée à l'ouverture de session (None si lancé depuis les sources)."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --minimized'
    return None

def set_start_with_windows(enabled):
    """Ajoute/retire FileScreen du démarrage (HKCU, sans droits administrateur)."""
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        cmd = _autostart_command()
        if enabled and cmd:
            winreg.SetValueEx(k, _RUN_VALUE, 0, winreg.REG_SZ, cmd)
        else:
            try: winreg.DeleteValue(k, _RUN_VALUE)
            except FileNotFoundError: pass

def is_start_with_windows():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as k:
            return bool(winreg.QueryValueEx(k, _RUN_VALUE)[0])
    except Exception:
        return False
