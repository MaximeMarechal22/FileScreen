"""File d'attente des overlays et fenêtre principale (référence globale)."""

import tkinter as tk
import threading
import queue as _queue
import itertools as _itertools

from commands import parse_commands


# ── overlay queue ──────────────────────────────────────────────────────────
_overlay_queue = _queue.Queue()
_overlay_busy  = threading.Event()   # set = un overlay est en cours d'affichage
_overlay_busy.clear()                # au départ, libre
_app_root      = None                # référence globale à la fenêtre principale

def _destroy_active_overlays():
    """Détruit toutes les fenêtres Toplevel actives (overlay en cours)."""
    if _app_root is None: return
    for w in list(_app_root.winfo_children()):
        try:
            if isinstance(w, tk.Toplevel):
                w.destroy()
        except Exception: pass

def clear_overlay():
    """!clear — vide toute la queue ET l'overlay en cours."""
    queue_clear_pending()
    if _app_root:
        def _do():
            _destroy_active_overlays()
            _overlay_busy.clear()
        _app_root.after(0, _do)

def skip_to_next_overlay():
    """!skip — ferme uniquement l'overlay en cours, passe au suivant."""
    if _app_root:
        def _do():
            _destroy_active_overlays()
            _overlay_busy.clear()
        _app_root.after(0, _do)

# ── File d'attente consultable ───────────────────────────────────────────────
_queue_seq = _itertools.count(1)

def queue_snapshot():
    """Copie de la file : liste de dicts {id, content, config, feedback, ts}."""
    with _overlay_queue.mutex:
        return list(_overlay_queue.queue)

def queue_describe(item):
    """« alice — gif », « bob — texte : salut… »"""
    c = item.get("content", {})
    kind = {"gifv": "gif", "text": "texte"}.get(c.get("type"), c.get("type", "?"))
    extra = ""
    if c.get("type") == "text":
        t = parse_commands(c.get("text", "") or "")[5]
        extra = f" : {t[:40]}{'…' if len(t) > 40 else ''}"
    return f"{c.get('author') or '?'} — {kind}{extra}"

def queue_remove(item_id):
    """Retire un élément en attente. True s'il y était encore."""
    found = None
    with _overlay_queue.mutex:
        for it in _overlay_queue.queue:
            if it.get("id") == item_id:
                found = it; break
        if found is not None:
            _overlay_queue.queue.remove(found)
    if found is not None and found.get("feedback") is not None:
        found["feedback"].cancelled()
    return found is not None

def queue_clear_pending():
    """Vide la file d'attente (sans toucher à l'overlay en cours). Retourne le nombre retiré."""
    n = 0
    while True:
        try: it = _overlay_queue.get_nowait()
        except _queue.Empty: break
        n += 1
        if it.get("feedback") is not None:
            it["feedback"].cancelled()
    return n
