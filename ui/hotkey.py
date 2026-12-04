"""Raccourci clavier global (RegisterHotKey Win32)."""

import sys
import threading
import re
import ctypes

from config import log


# ── Raccourci clavier global (RegisterHotKey Win32, sans dépendance) ───────────
_HK_MODS = {"ctrl": 0x2, "control": 0x2, "alt": 0x1, "maj": 0x4, "shift": 0x4, "win": 0x8}
_HK_KEYS = {"esc": 0x1B, "escape": 0x1B, "echap": 0x1B, "échap": 0x1B, "espace": 0x20, "space": 0x20,
            "pause": 0x13, "suppr": 0x2E, "delete": 0x2E, "inser": 0x2D, "insert": 0x2D,
            "accueil": 0x24, "home": 0x24, "fin": 0x23, "end": 0x23, "tab": 0x09}
DEFAULT_PANIC_HOTKEY = "ctrl+alt+échap"

def parse_hotkey(text):
    """« ctrl+alt+échap » -> (modificateurs, code touche) ou None si invalide
    (il faut au moins un modificateur et exactement une touche)."""
    mods, vk = 0, None
    for part in re.split(r"\s*\+\s*", (text or "").strip().lower()):
        if not part:
            return None
        if part in _HK_MODS:
            mods |= _HK_MODS[part]
        elif vk is not None:
            return None
        elif part in _HK_KEYS:
            vk = _HK_KEYS[part]
        elif re.fullmatch(r"f([1-9]|1[0-2]|1[3-9]|2[0-4])", part):
            vk = 0x70 + int(part[1:]) - 1
        elif re.fullmatch(r"[a-z0-9]", part):
            vk = ord(part.upper())
        else:
            return None
    if not mods or vk is None:
        return None
    return mods, vk

class PanicHotkey:
    """Écoute un raccourci global dans un thread dédié (boucle de messages Win32)."""
    _WM_HOTKEY, _WM_QUIT, _NOREPEAT = 0x0312, 0x0012, 0x4000

    def __init__(self, on_trigger):
        self.on_trigger = on_trigger
        self._thread = None
        self._tid = None

    def start(self, text):
        """Enregistre le raccourci. Retourne (ok, message)."""
        self.stop()
        if sys.platform != "win32":
            return False, "Raccourci global disponible sous Windows uniquement"
        parsed = parse_hotkey(text)
        if parsed is None:
            return False, "Raccourci invalide (ex : ctrl+alt+échap, ctrl+shift+f12)"
        mods, vk = parsed
        ready, result = threading.Event(), {}

        def _run():
            import ctypes.wintypes as wt
            u32, k32 = ctypes.windll.user32, ctypes.windll.kernel32
            self._tid = k32.GetCurrentThreadId()
            ok = bool(u32.RegisterHotKey(None, 1, mods | self._NOREPEAT, vk))
            result["ok"] = ok
            result["err"] = ctypes.GetLastError() if not ok else 0
            ready.set()
            if not ok:
                return
            msg = wt.MSG()
            try:
                while u32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                    if msg.message == self._WM_HOTKEY:
                        try: self.on_trigger()
                        except Exception as e: log(f"[PANIQUE] Erreur : {e}")
            finally:
                u32.UnregisterHotKey(None, 1)

        self._thread = threading.Thread(target=_run, daemon=True, name="panic_hotkey")
        self._thread.start()
        ready.wait(2)
        if result.get("ok"):
            log(f"[PANIQUE] Raccourci actif : {text}")
            return True, f"Raccourci actif : {text}"
        self._thread = None
        log(f"[PANIQUE] Raccourci {text} non enregistré (code {result.get('err')})")
        return False, f"Raccourci « {text} » indisponible (déjà utilisé par une autre application ?)"

    def stop(self):
        t, tid = self._thread, self._tid
        self._thread = None
        if t is not None and tid:
            try: ctypes.windll.user32.PostThreadMessageW(tid, self._WM_QUIT, 0, 0)
            except Exception: pass
            t.join(1)
