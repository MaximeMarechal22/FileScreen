"""Historique des overlays affichés."""

import threading


# ── historique des overlays ────────────────────────────────────────────────
_history_entries = []          # liste de dicts, max 200 entrées
_history_lock    = threading.Lock()
_history_callback = None       # appelé (thread-safe via after) quand nouvel item

def _push_history(entry):
    """Ajoute une entrée à l'historique (thread-safe). Appelé depuis Overlay.show()."""
    with _history_lock:
        _history_entries.insert(0, entry)   # plus récent en tête
        if len(_history_entries) > 200:
            _history_entries.pop()
    cb = _history_callback
    if cb is not None:
        try: cb(entry)
        except Exception: pass
