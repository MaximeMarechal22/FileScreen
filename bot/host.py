"""Contrôles de l'hôte : config partagée, ne pas déranger, file d'attente consultable, mode panique."""

import threading
import time

from config import log, save_config
from overlay.audio import stop_all_sounds
from overlay.overlay_queue import _destroy_active_overlays, _overlay_busy, clear_overlay
from overlay.rotation import restore_screens
from bot import state as botstate
from overlay import overlay_queue


# ════════════════════════════════════════════════════════
#  CONTRÔLES DE L'HÔTE : retour visuel (réactions), ne pas déranger,
#  personnes autorisées / bloquées, file d'attente consultable, mode panique
#  Tout ce qui touche Discord passe par la boucle du bot (run_coroutine_threadsafe) ;
#  rien ici ne touche tkinter en dehors de `_app_root.after(0, …)`.
# ════════════════════════════════════════════════════════


def _host_cfg():
    """Config à consulter pour les règles d'accès / ne pas déranger."""
    return botstate._app_cfg if botstate._app_cfg is not None else botstate.bot_config

def _persist_host_cfg():
    cfg = botstate._app_cfg
    if cfg is None:
        return
    try: save_config(cfg)
    except Exception as e: log(f"[CONFIG] Sauvegarde impossible : {e}")

# ── Ne pas déranger ──────────────────────────────────────────────────────────
DND_FOREVER = -1                     # valeur de config « jusqu'à réactivation »
_dnd_until  = 0.0                    # 0 = inactif ; DND_FOREVER ; sinon horodatage de fin

def load_dnd_from_config(cfg):
    global _dnd_until
    try: _dnd_until = float(cfg.get("dnd_until", 0) or 0)
    except Exception: _dnd_until = 0.0
    dnd_remaining()                  # purge si déjà expiré

def dnd_remaining(now=None):
    """None = inactif ; float('inf') = jusqu'à réactivation ; sinon secondes restantes."""
    global _dnd_until
    now = time.time() if now is None else now
    u = _dnd_until
    if not u:
        return None
    if u == DND_FOREVER:
        return float("inf")
    if u <= now:
        _dnd_until = 0.0
        return None
    return u - now

def dnd_active():
    return dnd_remaining() is not None

def set_dnd(minutes=None):
    """Active « ne pas déranger » pendant `minutes` (None = jusqu'à réactivation). Sauvegardé."""
    global _dnd_until
    _dnd_until = DND_FOREVER if minutes is None else time.time() + minutes * 60
    cfg = botstate._app_cfg
    if cfg is not None:
        cfg["dnd_until"] = _dnd_until
        _persist_host_cfg()
    log(f"[DND] Ne pas déranger : {'jusqu à réactivation' if minutes is None else f'{minutes} min'}")

def clear_dnd():
    global _dnd_until
    _dnd_until = 0.0
    cfg = botstate._app_cfg
    if cfg is not None:
        cfg["dnd_until"] = 0
        _persist_host_cfg()
    log("[DND] Ne pas déranger désactivé")

def format_dnd_remaining(rem=None):
    """« 12 min », « 45 s », « jusqu'à réactivation » ou « » si inactif."""
    rem = dnd_remaining() if rem is None else rem
    if rem is None: return ""
    if rem == float("inf"): return "jusqu'à réactivation"
    rem = int(rem + 0.999)
    if rem >= 3600: return f"{rem // 3600} h {(rem % 3600) // 60:02d} min"
    if rem >= 60:   return f"{rem // 60} min {rem % 60:02d} s"
    return f"{rem} s"

# ── Mode panique ─────────────────────────────────────────────────────────────
PANIC_DND_MINUTES = 30

def panic_all(minutes=PANIC_DND_MINUTES):
    """Tout couper : file vidée, overlays fermés, écrans remis à l'endroit, sons coupés,
    puis « ne pas déranger » pour `minutes` minutes. Appelable depuis n'importe quel thread."""
    log("[PANIQUE] Tout couper")
    set_dnd(minutes)                            # d'abord : plus rien n'entre pendant le nettoyage
    clear_overlay()                             # vide la file + ferme les overlays
    stop_all_sounds()
    threading.Thread(target=restore_screens, daemon=True).start()
    root = overlay_queue._app_root
    if root is not None:                        # 2e passage : un overlay en cours de préparation
        def _again():                           # a pu s'afficher entre-temps
            _destroy_active_overlays(); _overlay_busy.clear(); stop_all_sounds()
        try: root.after(1500, _again)
        except Exception: pass
