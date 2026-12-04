"""Onglet Réglages : apparence, accent, options, mises à jour."""

import tkinter as tk
import threading
from datetime import datetime

from config import APP_VERSION, _autostart_command, is_start_with_windows, log, save_config, set_start_with_windows
from libs import ctk
from overlay.rotation import SCREEN_ROTATION_S, rotate_screens
from theme import ACCENT_PRESETS, C_BORD, C_CARD, C_CARD2, C_GREEN, C_MUTED, C_SUB, C_TEXT, _FONT, _set_accent
from ui.widgets import _draw_smooth_circle
from updater.update import _update_state, check_for_update
from bot import state as botstate
import theme


class ReglagesTabMixin:
    # ══════════════════════════════════════════════════════════════════
    #  ONGLET RÉGLAGES
    # ══════════════════════════════════════════════════════════════════
    def _tab_reglages(self):
        # ── AUDIO ─────────────────────────────────────────────────────
        self._section("AUDIO")
        card = self._card()
        self._sl_vol   = self._slider_row(card, "Volume", 0, 100,
                                           self.config_data.get("volume", 50),
                                           lambda v: f"{v}%",
                                           on_change=self._auto_save)
        self._divider(card)
        self._sw_sound = self._switch_row(card, "Son d'annonce",
                                           self.config_data.get("announce_sound", True),
                                           "Bip à chaque nouveau média",
                                           on_change=self._auto_save)
        self._divider(card)
        self._sw_text  = self._switch_row(card, "Messages texte",
                                           self.config_data.get("show_text", True),
                                           on_change=self._auto_save)

        # ── AFFICHAGE ──────────────────────────────────────────────────
        self._section("AFFICHAGE")
        card2 = self._card()
        self._sl_dur = self._slider_row(card2, "Durée d'affichage", 1, 30,
                                         self.config_data.get("display_duration", 8),
                                         lambda v: f"{v}s",
                                         "Ne s'applique pas aux vidéos",
                                         on_change=self._auto_save)

        # ── POSITION ───────────────────────────────────────────────────
        self._section("POSITION DE L'OVERLAY")
        card3 = self._card()
        self._sw_random = self._switch_row(card3, "Position aléatoire",
                                            self.config_data.get("random_position", False),
                                            on_change=self._auto_save)
        self._divider(card3)

        # Grille de position 3×2 style moderne
        pos_wrap = tk.Frame(card3, bg=C_CARD)
        pos_wrap.pack(fill="x", padx=18, pady=(10, 14))
        tk.Label(pos_wrap, text="Position fixe", font=(_FONT, 9), fg=C_MUTED, bg=C_CARD
                 ).pack(anchor="w", pady=(0, 6))
        grid = tk.Frame(pos_wrap, bg=C_CARD)
        grid.pack(anchor="w")
        self._selected_pos = self.config_data.get("position", "haut")
        self._pos_btns = {}
        positions = [
            ["haut gauche", "haut",   "haut droite"],
            ["bas gauche",  "centre", "bas droite"],
        ]
        for ri, row_p in enumerate(positions):
            for ci, pos in enumerate(row_p):
                is_act = (pos == self._selected_pos)
                btn = tk.Canvas(grid, width=56, height=40,
                               bg=C_CARD,
                               highlightthickness=0,
                               cursor="hand2")
                btn.grid(row=ri, column=ci, padx=3, pady=3)

                def _draw_pos_btn(cv, active, p=pos):
                    cv.delete("all")
                    fill_hex = theme.C_RED  if active else C_CARD2
                    bord_hex = theme.C_RED  if active else C_BORD
                    W, H = 56, 40
                    SC = 3  # supersampling
                    try:
                        from PIL import Image as _PI, ImageDraw as _PD, ImageTk as _PT
                        def _hx(h):
                            return tuple(int(h.lstrip("#")[i:i+2],16) for i in (0,2,4))+(255,)
                        img = _PI.new("RGBA", (W*SC, H*SC), (0,0,0,0))
                        d   = _PD.Draw(img)
                        r   = 8*SC
                        # Bordure
                        d.rounded_rectangle([0,0,W*SC-1,H*SC-1], radius=r,
                                            fill=_hx(bord_hex), outline=None)
                        # Remplissage intérieur (1px inset)
                        bw = SC
                        d.rounded_rectangle([bw,bw,W*SC-1-bw,H*SC-1-bw], radius=max(1,r-bw),
                                            fill=_hx(fill_hex), outline=None)
                        img = img.resize((W, H), _PI.LANCZOS)
                        bg_c = tuple(int(C_CARD.lstrip("#")[i:i+2],16) for i in (0,2,4))+(255,)
                        bg  = _PI.new("RGBA", (W, H), bg_c)
                        bg.paste(img, mask=img.split()[3])
                        photo = _PT.PhotoImage(bg)
                        cv.create_image(0, 0, anchor="nw", image=photo)
                        cv._photo_ref = photo
                    except Exception:
                        # Fallback tkinter simple (rectangle plein)
                        cv.create_rectangle(1, 1, W-1, H-1, fill=fill_hex,
                                            outline=bord_hex, width=1)

                    short = {"haut gauche":"↖", "haut":"↑", "haut droite":"↗",
                             "bas gauche":"↙",  "centre":"●","bas droite":"↘"}
                    short2 = {"haut gauche":"H.G","haut":"Haut","haut droite":"H.D",
                              "bas gauche":"B.G","centre":"Ctr","bas droite":"B.D"}
                    cv.create_text(28, 14, text=short.get(p, p),
                                   font=(_FONT, 13), fill="white" if active else C_SUB,
                                   tags="arrow")
                    cv.create_text(28, 30, text=short2.get(p, p[:3]),
                                   font=(_FONT, 7), fill="white" if active else C_MUTED,
                                   tags="lbl")

                _draw_pos_btn(btn, is_act)
                btn._draw_fn = _draw_pos_btn
                btn.bind("<Button-1>", lambda e, p=pos: self._sel_pos(p))
                self._pos_btns[pos] = btn

        # ── COULEUR D'ACCENT ───────────────────────────────────────────
        self._section("COULEUR D'ACCENT")
        card4 = self._card()
        accent_wrap = tk.Frame(card4, bg=C_CARD)
        accent_wrap.pack(fill="x", padx=18, pady=14)
        tk.Label(accent_wrap, text="Thème de l'interface", font=(_FONT, 9),
                 fg=C_MUTED, bg=C_CARD).pack(anchor="w", pady=(0, 8))
        swatch_row = tk.Frame(accent_wrap, bg=C_CARD)
        swatch_row.pack(anchor="w")
        self._accent_var = getattr(self, "_accent_var",
                                   self.config_data.get("accent_color", "#e63333"))
        self._swatch_btns = {}
        for col_hex, col_name in ACCENT_PRESETS:
            is_active = (col_hex == self._accent_var)
            sw_cv = tk.Canvas(swatch_row, width=34, height=34,
                              bg=C_CARD, highlightthickness=0)
            sw_cv.pack(side="left", padx=3)
            _draw_smooth_circle(sw_cv, 17, 17, 14, col_hex, C_CARD,
                                outline_color="white" if is_active else None,
                                outline_width=3 if is_active else 0,
                                check=is_active, font=(_FONT, 13, "bold"))
            sw_cv.bind("<Button-1>", lambda e, h=col_hex: self._pick_accent(h))
            sw_cv.configure(cursor="hand2")
            self._swatch_btns[col_hex] = sw_cv

        # ── ROTATION DE L'ÉCRAN ────────────────────────────────────────
        self._section("ROTATION DE L'ÉCRAN")
        card_rot = self._card()
        self._sw_rotation = self._switch_row(
            card_rot, "Autoriser la rotation de mon écran",
            self.config_data.get("allow_screen_rotation", False),
            f"Les autres pourront le tourner · retour auto en {SCREEN_ROTATION_S} s",
            on_change=self._toggle_rotation_allowed)
        self._divider(card_rot)
        rot_row = self._row(card_rot, "Essayer sur mon écran", "Tourne ton écran 3 secondes")
        ctk.CTkButton(rot_row, text="↻ Tester", width=90, height=30, corner_radius=8,
                      fg_color=C_CARD2, hover_color=C_BORD, font=(_FONT, 11),
                      command=lambda: threading.Thread(target=rotate_screens, args=(90, 3),
                                                       daemon=True).start()
                      ).pack(side="right", padx=14)

        # ── EFFETS MULTI-ÉCRANS ────────────────────────────────────────
        self._section("EFFETS SUR PLUSIEURS ÉCRANS")
        card_fx = self._card()
        self._sw_fx_all = self._switch_row(
            card_fx, "Yeet, bounce et boomerang sur tous mes écrans",
            self.config_data.get("effects_all_screens", True),
            "Sinon : écran principal · #2ecrans ou #1ecran dans un message pour forcer",
            on_change=self._toggle_fx_all_screens)

        # ── DÉMARRAGE ──────────────────────────────────────────────────
        self._section("DÉMARRAGE")
        card_start = self._card()
        frozen = bool(_autostart_command())
        self._sw_winstart = self._switch_row(
            card_start, "Lancer avec Windows", is_start_with_windows(),
            "Démarre réduit dans la zone de notification" if frozen
            else "Disponible dans la version installée",
            on_change=self._toggle_start_with_windows)
        if not frozen:
            self._sw_winstart.configure(state="disabled")

        # ── MISES À JOUR ───────────────────────────────────────────────
        self._section("MISES À JOUR")
        card5 = self._card()
        ver_row = self._row(card5, "Version installée",
                            "Les mises à jour conservent ton token et l'ID du salon")
        ctk.CTkLabel(ver_row, text=f"v{APP_VERSION}", font=(_FONT, 12, "bold"),
                     text_color=C_TEXT).pack(side="right", padx=14)
        self._divider(card5)
        self._sw_autoupd = self._switch_row(card5, "Vérifier automatiquement",
                                            self.config_data.get("auto_update_check", True),
                                            "Au démarrage puis toutes les 6 h",
                                            on_change=self._auto_save)
        self._divider(card5)
        upd_row = tk.Frame(card5, bg=C_CARD)
        upd_row.pack(fill="x", padx=18, pady=12)
        self._btn_check_upd = ctk.CTkButton(
            upd_row, text="🔄  Rechercher des mises à jour", height=34,
            fg_color=theme.C_RED, hover_color=theme.C_RED_H, corner_radius=10,
            font=(_FONT, 11, "bold"), command=self._manual_update_check)
        self._btn_check_upd.pack(side="left")
        self._lbl_upd_status = tk.Label(
            upd_row, text=getattr(self, "_upd_status_text", "") or self._default_update_status(),
            font=(_FONT, 9), fg=C_MUTED, bg=C_CARD, justify="left", wraplength=200)
        self._lbl_upd_status.pack(side="left", padx=12)

        # padding bas
        ctk.CTkFrame(self._content, fg_color="transparent", height=14).pack()

    def _sel_pos(self, pos):
        self._selected_pos = pos
        self._auto_save()
        for p, btn in self._pos_btns.items():
            try:
                if not btn.winfo_exists(): continue
                is_act = (p == pos)
                if hasattr(btn, "_draw_fn"):
                    btn._draw_fn(btn, is_act)
                else:
                    btn.configure(bg=theme.C_RED if is_act else C_CARD2,
                                  highlightbackground=theme.C_RED if is_act else C_BORD)
                    btn.itemconfig("arrow", fill="white" if is_act else C_SUB)
                    btn.itemconfig("lbl",   fill="white" if is_act else C_MUTED)
            except Exception:
                pass

    # ══════════════════════════════════════════════════════════════════
    #  LOGIQUE ACCENT / RECOLOR
    # ══════════════════════════════════════════════════════════════════
    def _refresh_accent(self):
        try:
            # Header ligne accent + topbar
            if hasattr(self, "_accent_line_hdr"):
                try: self._accent_line_hdr.configure(bg=theme.C_RED)
                except Exception: pass

            # Bouton connect sidebar
            if hasattr(self, "_sidebar_connect_cv"):
                try: self._draw_connect_btn(self.bot_running)
                except Exception: pass

            # Logo sidebar — PNG statique, pas besoin de recolorer

            # Sidebar boutons onglets
            if hasattr(self, "_tab_btns"):
                for tab_id, cv in self._tab_btns.items():
                    try:
                        if not cv.winfo_exists(): continue
                        is_act = (tab_id == self._active_tab)
                        if is_act:
                            cv.itemconfig("icon", fill=theme.C_RED)
                            cv.itemconfig("lbl",  fill=theme.C_RED)
                    except Exception:
                        pass

            # Section lines
            if hasattr(self, "_section_lines"):
                for line in self._section_lines:
                    try:
                        if line.winfo_exists():
                            line.configure(bg=theme.C_RED)
                    except Exception:
                        pass

            # Recolor widgets actifs
            self._recolor_active_tab()

        except Exception as e:
            log(f"[ACCENT] refresh error: {e}")

    def _recolor_active_tab(self):
        try:
            for attr in ["_sl_vol", "_sl_dur"]:
                sl = getattr(self, attr, None)
                if sl:
                    sl.configure(button_color=theme.C_RED, button_hover_color=theme.C_RED_H,
                                 progress_color=theme.C_RED)
            for attr in ["_sw_sound", "_sw_text", "_sw_random"]:
                sw = getattr(self, attr, None)
                if sw:
                    sw.configure(button_color=theme.C_RED, button_hover_color=theme.C_RED_H,
                                 progress_color=theme.C_RED)
            # Boutons de position
            if hasattr(self, "_pos_btns"):
                for p, btn in self._pos_btns.items():
                    try:
                        if not btn.winfo_exists(): continue
                        is_act = (p == getattr(self, "_selected_pos", ""))
                        if hasattr(btn, "_draw_fn"):
                            btn._draw_fn(btn, is_act)
                        else:
                            btn.configure(bg=theme.C_RED if is_act else C_CARD2,
                                          highlightbackground=theme.C_RED if is_act else C_BORD)
                    except Exception:
                        pass
            # Swatches
            if hasattr(self, "_swatch_btns"):
                for h, sw_cv in self._swatch_btns.items():
                    try:
                        if not sw_cv.winfo_exists(): continue
                        is_act = (h == self._accent_var)
                        _draw_smooth_circle(sw_cv, 17, 17, 14, h, C_CARD,
                                            outline_color="white" if is_act else None,
                                            outline_width=2 if is_act else 0,
                                            check=is_act, font=(_FONT, 10, "bold"))
                    except Exception:
                        pass
            if hasattr(self, "_btn_toggle") and not self.bot_running:
                try: self._btn_toggle.configure(fg_color=theme.C_RED, hover_color=theme.C_RED_H)
                except Exception: pass

            # Fallback générique
            def _recolor_widget(w):
                try:
                    if not w.winfo_exists():
                        return
                except Exception:
                    return
                try:
                    if isinstance(w, ctk.CTkButton):
                        fg = w.cget("fg_color")
                        if fg not in ("#444", "#555", "#2e3440", "#3b4252",
                                      C_CARD2, C_BORD, "transparent"):
                            w.configure(fg_color=theme.C_RED, hover_color=theme.C_RED_H)
                    if isinstance(w, ctk.CTkSlider):
                        w.configure(button_color=theme.C_RED, button_hover_color=theme.C_RED_H,
                                    progress_color=theme.C_RED)
                    if isinstance(w, ctk.CTkSwitch):
                        w.configure(button_color=theme.C_RED, button_hover_color=theme.C_RED_H,
                                    progress_color=theme.C_RED)
                    if isinstance(w, ctk.CTkLabel):
                        try:
                            cur_tc = w.cget("text_color")
                            if cur_tc not in (C_TEXT, C_SUB, C_MUTED, C_GREEN,
                                              "transparent", ""):
                                w.configure(text_color=theme.C_RED)
                        except Exception:
                            pass
                except Exception:
                    pass
                try:
                    if not w.winfo_exists():
                        return
                    children = w.winfo_children()
                except Exception:
                    return
                for child in children:
                    _recolor_widget(child)
            _recolor_widget(self._content)

            _vl = getattr(self, "_value_labels", [])
            for lbl in _vl:
                try:
                    if lbl.winfo_exists():
                        lbl.configure(text_color=theme.C_RED)
                except Exception:
                    pass

            # Recolor command labels (modificateurs, sons, etc.)
            for lbl in getattr(self, "_cmd_color_labels", []):
                try:
                    if lbl.winfo_exists():
                        lbl.configure(fg=theme.C_RED)
                except Exception:
                    pass

        except Exception as e:
            log(f"[ACCENT] recolor error: {e}")

    def _pick_accent(self, hex_color):
        self._accent_var = hex_color
        _set_accent(hex_color)
        self._auto_save()
        if hasattr(self, "_swatch_btns"):
            for h, sw_cv in self._swatch_btns.items():
                try:
                    if not sw_cv.winfo_exists(): continue
                    is_act = (h == hex_color)
                    _draw_smooth_circle(sw_cv, 17, 17, 14, h, C_CARD,
                                        outline_color="white" if is_act else None,
                                        outline_width=3 if is_act else 0,
                                        check=is_act, font=(_FONT, 13, "bold"))
                except Exception:
                    pass
        self._refresh_accent()

    def _auto_save(self, *_):
        self.config_data["volume"]           = int(self._sl_vol.get())
        self.config_data["announce_sound"]   = self._sw_sound.get() == 1
        self.config_data["show_text"]        = self._sw_text.get() == 1
        self.config_data["display_duration"] = int(self._sl_dur.get())
        self.config_data["random_position"]  = self._sw_random.get() == 1
        self.config_data["position"]         = self._selected_pos
        self.config_data["accent_color"]     = getattr(self, "_accent_var", "#e63333")
        if hasattr(self, "_sw_autoupd"):
            self.config_data["auto_update_check"] = self._sw_autoupd.get() == 1
        save_config(self.config_data)
        botstate.bot_config.update(self.config_data)
        log("[CONFIG] Réglages auto-sauvegardés")

    def _toggle_rotation_allowed(self):
        allowed = self._sw_rotation.get() == 1
        self.config_data["allow_screen_rotation"] = allowed
        save_config(self.config_data)
        botstate.bot_config["allow_screen_rotation"] = allowed
        log(f"[ECRAN] Rotation autorisée : {'oui' if allowed else 'non'}")
        self._toast("Rotation de ton écran autorisée 🔄" if allowed else "Rotation de ton écran désactivée")

    def _toggle_fx_all_screens(self):
        on = self._sw_fx_all.get() == 1
        self.config_data["effects_all_screens"] = on
        save_config(self.config_data)
        botstate.bot_config["effects_all_screens"] = on
        self._toast("Effets sur tous tes écrans 🖥🖥" if on else "Effets sur l'écran principal seulement")

    def _toggle_start_with_windows(self):
        want = self._sw_winstart.get() == 1
        try:
            set_start_with_windows(want)
            self.config_data["start_with_windows"] = want
            save_config(self.config_data)
            log(f"[CONFIG] Lancement avec Windows : {'oui' if want else 'non'}")
        except Exception as e:
            log(f"[CONFIG] Lancement avec Windows impossible : {e}")
            (self._sw_winstart.deselect if want else self._sw_winstart.select)()

    # ── Mises à jour (onglet Réglages) ────────────────────────────────
    def _default_update_status(self):
        last = _update_state.get("last_check")
        if last:
            return f"Dernière vérification : {last.strftime('%H:%M')}"
        return "Jamais vérifié pendant cette session"

    def _set_update_status(self, text, color=None):
        self._upd_status_text = text
        lbl = getattr(self, "_lbl_upd_status", None)
        try:
            if lbl is not None and lbl.winfo_exists():
                lbl.configure(text=text, fg=color or C_MUTED)
        except Exception:
            pass

    def _manual_update_check(self):
        self._set_update_status("Recherche en cours…")
        btn = getattr(self, "_btn_check_upd", None)
        try:
            if btn is not None and btn.winfo_exists():
                btn.configure(state="disabled")
        except Exception:
            pass
        check_for_update(self, manual=True, on_result=self._on_update_result)

    def _on_update_result(self, status, info):
        """Appelé (thread Tk) après chaque vérification, manuelle ou automatique."""
        btn = getattr(self, "_btn_check_upd", None)
        try:
            if btn is not None and btn.winfo_exists():
                btn.configure(state="normal")
        except Exception:
            pass
        hour = datetime.now().strftime("%H:%M")
        if status == "update":
            self._set_update_status(f"Version {info.get('version')} disponible ! ({hour})", C_GREEN)
        elif status == "uptodate":
            self._set_update_status(f"FileScreen est à jour ✓ ({hour})", C_GREEN)
        elif status == "busy":
            self._set_update_status("Une vérification est déjà en cours…")
        else:
            self._set_update_status("Vérification impossible (pas de connexion ?)", theme.C_RED)

    def _save(self):
        self._auto_save()
