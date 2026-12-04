"""Onglet Connexion : bot, salon, statut."""

import tkinter as tk
import re

from config import _open_log_file, keyring_set_token, log, save_config
from libs import _FFMPEG_BIN, _FFMPEG_OK, ctk
from theme import C_BORD, C_CARD, C_CARD2, C_GREEN, C_MUTED, C_SUB, C_TEXT, C_TOPBAR, _FONT
from ui.widgets import _draw_smooth_circle
from bot import state as botstate
import theme


class ConnexionTabMixin:
    # ══════════════════════════════════════════════════════════════════
    #  ONGLET CONNEXION
    # ══════════════════════════════════════════════════════════════════
    def _tab_connexion(self):
        self._section("BOT DISCORD")
        card = self._card()

        tk.Label(card, text="Token du bot", font=(_FONT, 9), fg=C_MUTED, bg=C_CARD
                 ).pack(anchor="w", padx=18, pady=(14, 2))
        self._entry_token = ctk.CTkEntry(
            card, placeholder_text="Colle ton token ici…", height=40,
            fg_color=C_CARD2, border_color=C_BORD, show="*", font=(_FONT, 12))
        self._entry_token.pack(fill="x", padx=16, pady=(0, 4))
        self._entry_token.insert(0, self.config_data.get("token", ""))

        def _toggle_show():
            cur = self._entry_token.cget("show")
            self._entry_token.configure(show="" if cur else "*")

        def _make_eye_btn(parent):
            """Icône œil seule pour afficher/masquer le token."""
            SZ = 28
            SC = 6
            from PIL import Image as _PI, ImageDraw as _PD, ImageTk as _PT

            def _draw_eye(visible=True):
                img = _PI.new("RGBA", (SZ * SC, SZ * SC), (0, 0, 0, 0))
                d = _PD.Draw(img)
                cx, cy = SZ * SC // 2, SZ * SC // 2
                ew, eh = int(SZ * SC * 0.85), int(SZ * SC * 0.45)
                # Contour œil
                d.ellipse([cx - ew//2, cy - eh//2, cx + ew//2, cy + eh//2],
                          outline=(190, 190, 210, 255), width=SC + 1)
                # Pupille
                pr = int(SZ * SC * 0.12)
                d.ellipse([cx - pr, cy - pr, cx + pr, cy + pr],
                          fill=(190, 190, 210, 255))
                if not visible:
                    # Barre diagonale rouge
                    pad = int(SZ * SC * 0.08)
                    d.line([(pad, pad), (SZ * SC - pad, SZ * SC - pad)],
                           fill=(220, 70, 70, 255), width=SC + 2)
                img = img.resize((SZ, SZ), _PI.LANCZOS)
                bg_c = tuple(int(C_CARD.lstrip("#")[i:i+2], 16) for i in (0,2,4)) + (255,)
                bg = _PI.new("RGBA", (SZ, SZ), bg_c)
                bg.paste(img, mask=img.split()[3])
                return _PT.PhotoImage(bg.convert("RGB"))

            try:
                _img_visible = _draw_eye(visible=True)
                _img_hidden  = _draw_eye(visible=False)
                _state = [True]   # True = token masqué (show="*")

                eye_cv = tk.Canvas(parent, width=SZ, height=SZ,
                                   bg=C_CARD, highlightthickness=0, cursor="hand2")
                eye_cv.pack(anchor="e", padx=16, pady=(0, 10))
                eye_cv.create_image(SZ//2, SZ//2, anchor="center", image=_img_hidden)
                eye_cv._refs = [_img_visible, _img_hidden]

                def _on_click(e=None):
                    _state[0] = not _state[0]
                    img = _img_hidden if _state[0] else _img_visible
                    eye_cv.delete("all")
                    eye_cv.create_image(SZ//2, SZ//2, anchor="center", image=img)
                    _toggle_show()

                eye_cv.bind("<Button-1>", _on_click)
            except Exception:
                ctk.CTkButton(parent, text="●", width=32, height=28,
                    fg_color=C_CARD2, hover_color=C_BORD, corner_radius=6,
                    font=(_FONT, 14), command=_toggle_show).pack(anchor="e", padx=16, pady=(0,10))

        _make_eye_btn(card)

        self._divider(card)

        tk.Label(card, text="ID du salon", font=(_FONT, 9), fg=C_MUTED, bg=C_CARD
                 ).pack(anchor="w", padx=18, pady=(10, 2))
        self._entry_channel = ctk.CTkEntry(
            card, placeholder_text="Ex : 1234567890123456789",
            height=40, fg_color=C_CARD2, border_color=C_BORD, font=(_FONT, 12))
        self._entry_channel.pack(fill="x", padx=16, pady=(0, 14))
        self._entry_channel.insert(0, self.config_data.get("channel_id", ""))

        self._section("PROFIL")
        card2 = self._card()
        tk.Label(card2, text="Ton pseudo (pour le ciblage @pseudo)", font=(_FONT, 9),
                 fg=C_MUTED, bg=C_CARD).pack(anchor="w", padx=18, pady=(14, 2))
        self._entry_username = ctk.CTkEntry(
            card2, placeholder_text="Ton pseudo Discord",
            height=40, fg_color=C_CARD2, border_color=C_BORD, font=(_FONT, 12))
        self._entry_username.pack(fill="x", padx=16, pady=(0, 14))
        self._entry_username.insert(0, self.config_data.get("username", ""))

        ctk.CTkFrame(self._content, fg_color="transparent", height=4).pack()
        ctk.CTkButton(self._content, text="Sauvegarder la configuration",
            height=46, fg_color=theme.C_RED, hover_color=theme.C_RED_H, corner_radius=12,
            font=(_FONT, 13, "bold"), command=self._save_connection
        ).pack(fill="x", padx=16, pady=(2, 4))
        ctk.CTkButton(self._content, text="🧭  Assistant de configuration pas à pas",
            height=38, fg_color=C_CARD2, hover_color=C_BORD, corner_radius=12,
            font=(_FONT, 12), command=self._open_setup_wizard
        ).pack(fill="x", padx=16, pady=(2, 4))

        # ── Statut ────────────────────────────────────────────────────
        self._section("STATUT DE CONNEXION")
        card3 = self._card()
        status_row = tk.Frame(card3, bg=C_CARD)
        status_row.pack(fill="x", padx=18, pady=14)

        dot_cv = tk.Canvas(status_row, width=10, height=10, bg=C_CARD,
                           highlightthickness=0)
        dot_cv.pack(side="left", pady=4)
        dot_col = C_GREEN if self.bot_running else C_MUTED
        _draw_smooth_circle(dot_cv, 5, 5, 4, dot_col, C_CARD)
        self._conn_dot_cv = dot_cv

        self._lbl_conn = ctk.CTkLabel(
            status_row,
            text="  Connecté" if self.bot_running else "  Déconnecté",
            font=(_FONT, 13, "bold"),
            text_color=C_GREEN if self.bot_running else C_MUTED)
        self._lbl_conn.pack(side="left")

        self._btn_toggle = ctk.CTkButton(
            status_row,
            text="⏹  Déconnecter" if self.bot_running else "▶  Se connecter",
            width=150, height=36,
            fg_color="#2e3440" if self.bot_running else theme.C_RED,
            hover_color="#3b4252" if self.bot_running else theme.C_RED_H,
            corner_radius=10, font=(_FONT, 12, "bold"),
            command=self._toggle_bot_from_tab)
        self._btn_toggle.pack(side="right")

        self._lbl_conn_detail = tk.Label(
            card3, text="", font=(_FONT, 9), fg=C_SUB, bg=C_CARD,
            justify="left", anchor="w", wraplength=400)
        self._lbl_conn_detail.pack(fill="x", padx=18, pady=(0, 10))
        self._divider(card3)
        self._sw_autoconnect = self._switch_row(
            card3, "Se connecter au démarrage",
            self.config_data.get("auto_connect", True),
            "Connexion automatique au lancement de FileScreen",
            on_change=self._save_conn_options)
        self._refresh_conn_status()

        # ── Dépendances ───────────────────────────────────────────────
        self._section("DÉPENDANCES")
        card4 = self._card()
        if _FFMPEG_OK:
            src = "static-ffmpeg" if "static" in str(_FFMPEG_BIN).lower() else "système"
            self._dep_row(card4, "ffmpeg", f"OK  ({src})", True)
        else:
            self._dep_row(card4, "ffmpeg", "Absent — son vidéo désactivé", False)
            tk.Label(card4, text="→  pip install static-ffmpeg",
                     font=(_FONT, 9), fg=C_MUTED, bg=C_CARD
                     ).pack(anchor="w", padx=18, pady=(0, 10))
        self._divider(card4)
        log_row = self._row(card4, "Journal", "En cas de problème, il indique ce qui s'est passé")
        ctk.CTkButton(log_row, text="Ouvrir le journal", width=130, height=30,
                      fg_color=C_CARD2, hover_color=C_BORD, corner_radius=8,
                      font=(_FONT, 11), command=_open_log_file).pack(side="right", padx=14)
        ctk.CTkFrame(self._content, fg_color="transparent", height=14).pack()

    def _dep_row(self, parent, name, status, ok):
        row = tk.Frame(parent, bg=C_CARD)
        row.pack(fill="x", padx=18, pady=8)
        dot = tk.Canvas(row, width=8, height=8, bg=C_CARD, highlightthickness=0)
        dot.pack(side="left", pady=5)
        _draw_smooth_circle(dot, 4, 4, 3, C_GREEN if ok else theme.C_RED, C_CARD)
        tk.Label(row, text=f"  {name}", font=(_FONT, 11, "bold"),
                 fg=C_TEXT, bg=C_CARD).pack(side="left")
        tk.Label(row, text=f"  {status}", font=(_FONT, 10),
                 fg=C_GREEN if ok else theme.C_RED, bg=C_CARD).pack(side="left")

    def _save_connection(self):
        """Enregistre token / salon / pseudo. Retourne False si l'ID du salon est invalide."""
        token   = self._entry_token.get().strip().strip('"')
        channel = re.sub(r"\s+", "", self._entry_channel.get())
        # accepte un lien de salon collé (…/channels/<serveur>/<salon>)
        m = re.search(r"/channels/\d+/(\d+)", channel)
        if m:
            channel = m.group(1)
        if channel and not channel.isdigit():
            self._set_conn_detail("L'ID du salon ne doit contenir que des chiffres "
                                  "(clic droit sur le salon › Copier l'identifiant)", theme.C_RED)
            return False
        if not token:
            keyring_set_token("")        # champ vidé volontairement : on efface aussi le coffre
        self.config_data["token"]      = token
        self.config_data["channel_id"] = channel
        self.config_data["username"]   = self._entry_username.get().strip().lstrip("@")
        save_config(self.config_data)
        botstate.bot_config.update(self.config_data)
        log("[CONFIG] Connexion sauvegardée")
        if self.bot_state not in ("on", "connecting"):
            self._set_conn_detail("Configuration sauvegardée ✓", C_GREEN)
        return True

    def _save_conn_options(self):
        if hasattr(self, "_sw_autoconnect"):
            self.config_data["auto_connect"] = self._sw_autoconnect.get() == 1
        save_config(self.config_data)

    def _set_conn_detail(self, text, color=None):
        lbl = getattr(self, "_lbl_conn_detail", None)
        try:
            if lbl is not None and lbl.winfo_exists():
                lbl.configure(text=text, fg=color or C_SUB)
        except Exception:
            pass

    def _refresh_conn_status(self):
        """Met à jour tous les widgets liés au statut de connexion."""
        self._gif_update_hint()
        state     = getattr(self, "bot_state", "off")
        connected = state in ("on", "connecting")   # bouton = « Déconnecter »
        col, label = {
            "on":         (C_GREEN,   "Connecté"),
            "connecting": ("#f59e0b", "Connexion…"),
            "error":      (theme.C_RED,     "Erreur"),
        }.get(state, (C_MUTED, "Déconnecté"))
        # Topbar label
        if hasattr(self, "_lbl_status_top"):
            try: self._lbl_status_top.configure(text=f"  {label}", text_color=col)
            except Exception: pass
        # Détail (onglet Connexion)
        lbl = getattr(self, "_lbl_conn_detail", None)
        try:
            if lbl is not None and lbl.winfo_exists():
                msg = getattr(self, "bot_msg", "")
                if not msg:
                    ch = self.config_data.get("channel_id", "") or "non configuré"
                    msg = f"Salon : {ch}"
                lbl.configure(text=msg, fg=theme.C_RED if state == "error" else C_SUB)
        except Exception: pass
        # Topbar dot — redraw smooth
        if hasattr(self, "_status_dot"):
            try:
                if self._status_dot.winfo_exists():
                    _draw_smooth_circle(self._status_dot, 4, 4, 3, col, C_TOPBAR)
            except Exception: pass
        # Bouton sidebar
        if hasattr(self, "_sidebar_connect_cv"):
            try: self._draw_connect_btn(connected)
            except Exception: pass
        # Onglet Connexion — label
        if hasattr(self, "_lbl_conn"):
            try: self._lbl_conn.configure(text=f"  {label}", text_color=col)
            except Exception: pass
        # Onglet Connexion — dot
        if hasattr(self, "_conn_dot_cv"):
            try:
                if self._conn_dot_cv.winfo_exists():
                    _draw_smooth_circle(self._conn_dot_cv, 5, 5, 4, col, C_CARD)
            except Exception: pass
        # Bouton toggle
        if hasattr(self, "_btn_toggle"):
            try: self._btn_toggle.configure(
                text="⏹  Déconnecter" if connected else "▶  Se connecter",
                fg_color="#2e3440" if connected else theme.C_RED,
                hover_color="#3b4252" if connected else theme.C_RED_H)
            except Exception: pass
