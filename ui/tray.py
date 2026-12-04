"""Zone de notification (pystray) : icône, menu, masquer/quitter."""

from bot.host import clear_dnd, dnd_active, dnd_remaining, format_dnd_remaining, set_dnd
from config import log
from overlay.overlay_queue import clear_overlay
from overlay.rotation import restore_screens
from ui.logo import _LOGO_B64_48


class TrayMixin:
    def _start_tray(self):
        try:
            import pystray
            from PIL import Image as _PILtray
            import base64 as _b64t, io as _iot
            import threading as _thr
            try:
                _img = _PILtray.open(_iot.BytesIO(_b64t.b64decode(_LOGO_B64_48))).convert("RGBA")
                _bg = _PILtray.new("RGBA", (64, 64), (13, 13, 13, 255))
                _img.thumbnail((60, 60), _PILtray.LANCZOS)
                _bg.alpha_composite(_img, ((64 - _img.width) // 2, (64 - _img.height) // 2))
                _img = _bg.convert("RGB")
            except Exception:
                _img = _PILtray.new("RGB", (64, 64), (230, 51, 51))
            def _dnd_title(item=None):
                rem = dnd_remaining()
                return "Ne pas déranger" + (f" ({format_dnd_remaining(rem)})" if rem is not None else "")
            def _dnd(minutes):
                def _f(icon=None, item=None):
                    set_dnd(minutes)
                    self._refresh_tray_menu()
                return _f
            def _dnd_off(icon=None, item=None):
                clear_dnd(); self._refresh_tray_menu()
            menu = pystray.Menu(
                pystray.MenuItem("Ouvrir FileScreen", self._show_from_tray, default=True),
                pystray.MenuItem("Tout couper (panique)", lambda icon=None, item=None: self._panic_from_thread()),
                pystray.MenuItem(_dnd_title, pystray.Menu(
                    pystray.MenuItem("15 minutes", _dnd(15)),
                    pystray.MenuItem("30 minutes", _dnd(30)),
                    pystray.MenuItem("1 heure", _dnd(60)),
                    pystray.MenuItem("Jusqu'à réactivation", _dnd(None)),
                    pystray.MenuItem("Désactiver", _dnd_off, enabled=lambda item: dnd_active()),
                )),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Effacer l'écran", lambda icon=None, item=None: clear_overlay()),
                pystray.MenuItem("Rétablir l'orientation de l'écran", lambda icon=None, item=None: restore_screens()),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Quitter", self._quit_app),
            )
            self._tray_icon = pystray.Icon("FileScreen", _img, "FileScreen", menu)
            _thr.Thread(target=self._tray_icon.run, daemon=True).start()
            log("[TRAY] Icône systray démarrée.")
        except Exception as _e:
            self._tray_icon = None
            log(f"[TRAY] pystray non disponible : {_e}")

    def _refresh_tray_menu(self):
        """Réévalue les libellés du menu de la zone de notification (temps restant…)."""
        try:
            if self._tray_icon is not None:
                self._tray_icon.update_menu()
        except Exception: pass

    def _hide_to_tray(self):
        if self._tray_icon is not None:
            self.withdraw()
        else:
            self._quit_app()

    def _show_from_tray(self, icon=None, item=None):
        self.after(0, self.deiconify)
        self.after(0, self.lift)

    def _quit_app(self, icon=None, item=None):
        try: restore_screens()
        except Exception: pass
        try: self._panic_hotkey.stop()
        except Exception: pass
        if self._tray_icon:
            try:
                self._tray_icon.stop()
            except Exception:
                pass
            self._tray_icon = None
        self.after(0, self.destroy)
