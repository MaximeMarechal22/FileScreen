
import sys
import threading

from bot.client import start_bot, stop_bot
from bot.host import load_dnd_from_config
from config import load_config, log
from libs import ctk
from theme import C_BG
from ui.hotkey import PanicHotkey
from ui.logo import _LOGO_B64_256, _LOGO_B64_48
from bot import state as botstate
from ui.tray import TrayMixin
from ui.layout import LayoutMixin
from ui.tab_reglages import ReglagesTabMixin
from ui.tab_connexion import ConnexionTabMixin
from ui.tab_commandes import CommandesTabMixin
from ui.tab_controle import ControleTabMixin
from ui.wizard import WizardMixin
from ui.tab_historique import HistoriqueTabMixin
from ui.tab_gif import GifTabMixin


def _build_memedrop_app_class():
    class MemedropApp(TrayMixin, LayoutMixin, ReglagesTabMixin, ConnexionTabMixin, CommandesTabMixin, ControleTabMixin, WizardMixin, HistoriqueTabMixin, GifTabMixin, ctk.CTk):
        def __init__(self):
            super().__init__()
            self.config_data = load_config()
            self.bot_running = False
            self.bot_state   = "off"     # off | connecting | on | error
            self.bot_msg     = ""
            self.title("FileScreen")
            self.geometry("620x720")
            self.resizable(False, False)
            self.configure(fg_color=C_BG)
            # Lissage des polices : force le scaling DPI Windows (ClearType via GDI+)
            try:
                self.tk.call('tk', 'scaling', self.tk.call('tk', 'scaling'))
                import ctypes
                ctypes.windll.shcore.SetProcessDpiAwareness(1)
            except Exception:
                pass
            try:
                import base64 as _b64ico, io as _ioico, tempfile as _tmp, struct as _st
                from PIL import Image as _Iico
                _full_raw = _Iico.open(_ioico.BytesIO(_b64ico.b64decode(_LOGO_B64_256))).convert("RGBA")
                _icon_raw = _Iico.open(_ioico.BytesIO(_b64ico.b64decode(_LOGO_B64_48))).convert("RGBA")
                _bg = (13, 13, 13, 255)
                def _sized(src, s):
                    c = _Iico.new("RGBA", (s, s), _bg)
                    t = src.copy(); t.thumbnail((s-4, s-4), _Iico.LANCZOS)
                    c.alpha_composite(t, ((s-t.width)//2, (s-t.height)//2))
                    return c.convert("RGBA")
                _pairs = [(16,_icon_raw),(24,_icon_raw),(32,_icon_raw),(48,_icon_raw),
                          (64,_full_raw),(128,_full_raw),(256,_full_raw)]
                _imgs = [_sized(src, s) for s, src in _pairs]
                def _png(img):
                    buf = _ioico.BytesIO(); img.save(buf, "PNG"); return buf.getvalue()
                def _make_ico(images):
                    n = len(images)
                    hdr = _st.pack("<HHH", 0, 1, n)
                    off = 6 + n * 16
                    entries, blobs = [], []
                    for img in images:
                        b = _png(img)
                        entries.append((img.width, img.height, len(b), off))
                        blobs.append(b); off += len(b)
                    d = b"".join(_st.pack("<BBBBHHII",
                        0 if w>=256 else w, 0 if h>=256 else h,
                        0, 0, 1, 32, bl, of)
                        for w, h, bl, of in entries)
                    return hdr + d + b"".join(blobs)
                _ico_tmp = _tmp.NamedTemporaryFile(suffix=".ico", delete=False)
                _ico_tmp.write(_make_ico(_imgs)); _ico_tmp.close()
                self.iconbitmap(_ico_tmp.name)
                self._icon_tmp_path = _ico_tmp.name
            except Exception as _e:
                log(f"[ICON] {_e}")
            self._build_ui()
            self.protocol("WM_DELETE_WINDOW", self._hide_to_tray)
            self._tray_icon = None
            # Contrôles de l'hôte : config partagée, ne pas déranger, raccourci panique
            botstate._app_cfg = self.config_data
            load_dnd_from_config(self.config_data)
            self._panic_hotkey = PanicHotkey(self._panic_from_thread)
            self._apply_panic_hotkey()
            self._start_tray()
            self.after(1000, self._ctrl_tick)
            # Assistant de premier lancement : seulement s'il manque le token ou le salon
            # (config pré-remplie par _brand_defaults -> jamais ouvert automatiquement)
            if (not self.config_data.get("token", "").strip()
                    or not self.config_data.get("channel_id", "").strip()) and "--minimized" not in sys.argv:
                self.after(700, self._open_setup_wizard)
            # Connexion automatique si le token et le salon sont renseignés
            if (self.config_data.get("auto_connect", True)
                    and self.config_data.get("token", "").strip()
                    and self.config_data.get("channel_id", "").strip()):
                self.after(800, self._toggle_bot)
            # Lancé avec Windows (--minimized) : directement dans la zone de notification
            if "--minimized" in sys.argv and self._tray_icon is not None:
                self.after(50, self.withdraw)

        def _set_bot_state(self, state, msg=""):
            """state : "off" | "connecting" | "on" | "error" (appelable depuis n'importe quel thread)."""
            def _apply():
                self.bot_state   = state
                self.bot_msg     = msg
                self.bot_running = state in ("connecting", "on")
                self._refresh_conn_status()
            try: self.after(0, _apply)
            except Exception: pass

        def _toggle_bot(self):
            if not self.bot_running:
                token = self.config_data.get("token", "").strip()
                if not token or not self.config_data.get("channel_id", "").strip():
                    self.bot_state, self.bot_msg = "error", "Renseigne le token du bot et l'ID du salon, puis sauvegarde"
                    if self._active_tab != "Connexion":
                        self._switch_tab("Connexion")
                    self._refresh_conn_status()
                    return
                botstate.bot_config = self.config_data.copy()
                self.bot_state, self.bot_msg, self.bot_running = "connecting", "Connexion à Discord…", True
                if not start_bot(token, self.config_data.copy(), on_status=self._set_bot_state):
                    self.bot_state, self.bot_msg, self.bot_running = "off", "Déconnexion en cours, réessaie dans un instant", False
            else:
                self.bot_state, self.bot_msg, self.bot_running = "off", "", False
                threading.Thread(target=stop_bot, daemon=True).start()   # ne fige pas l'interface
            if hasattr(self, "_btn_toggle"):
                try:
                    self._btn_toggle.configure(state="disabled")
                    self.after(1500, lambda: self._btn_toggle.winfo_exists() and self._btn_toggle.configure(state="normal"))
                except Exception: pass
            self._refresh_conn_status()

        def _toggle_bot_from_tab(self):
            """Bouton de l'onglet Connexion : enregistre les champs puis (dé)connecte."""
            if not self.bot_running and not self._save_connection():
                return
            self._toggle_bot()
    return MemedropApp
