"""Onglet GIF : tendances, recherche, favoris, fenêtre d'envoi."""

import tkinter as tk
import threading

from bot.client import send_to_discord
from bot.gifs import GIF_FAVORITES_MAX, GIF_QUICK_TAGS, GIF_RECENTS_MAX, _contain, _decode_frames, _thumb_bytes, _thumb_pool, build_gif_message, gif_catalog
from config import log, save_config
from libs import ImageTk, ctk
from overlay.display import overlay_instance
from overlay.rotation import SCREEN_ROTATION_LONG_S, build_rotation_message
from theme import C_BG, C_BORD, C_CARD, C_CARD2, C_MUTED, C_SUB, C_TEXT, _FONT, _FONT_MONO
import theme


class GifTabMixin:
    # ══════════════════════════════════════════════════════════════════
    #  ONGLET GIF : tendances, recherche, favoris, récents + envoi
    # ══════════════════════════════════════════════════════════════════
    _GIF_COLS = 3

    _GIF_TILE = (160, 120)

    def _tab_gif(self):
        self._gif_gen = getattr(self, "_gif_gen", 0) + 1   # invalide les chargements en cours
        gen = self._gif_gen

        # ── Recherche ──────────────────────────────────────────────────
        card = self._card(pady=(14, 4))
        row = tk.Frame(card, bg=C_CARD)
        row.pack(fill="x", padx=14, pady=(14, 10))
        self._gif_entry = ctk.CTkEntry(
            row, placeholder_text="Rechercher un GIF…   (ex : bravo, chat, lol)",
            height=40, fg_color=C_CARD2, border_color=C_BORD, font=(_FONT, 12))
        self._gif_entry.pack(side="left", fill="x", expand=True)
        if getattr(self, "_gif_mode", ("trending", ""))[0] == "search":
            self._gif_entry.insert(0, self._gif_mode[1])
        self._gif_entry.bind("<Return>", lambda e: self._gif_search())
        ctk.CTkButton(row, text="Rechercher", width=104, height=40, corner_radius=10,
                      fg_color=theme.C_RED, hover_color=theme.C_RED_H, font=(_FONT, 12, "bold"),
                      command=self._gif_search).pack(side="left", padx=(8, 0))
        self._gif_chips = tk.Frame(card, bg=C_CARD)
        self._gif_chips.pack(fill="x", padx=14, pady=(0, 12))

        # ── Bandeau d'état du bot ──────────────────────────────────────
        self._gif_hint = tk.Label(self._content, text="", font=(_FONT, 9), bg=C_BG,
                                  fg=C_SUB, anchor="w", justify="left", wraplength=500)
        self._gif_hint.pack(fill="x", padx=22, pady=(4, 0))
        self._gif_update_hint()

        # ── Tourner les écrans des autres ──────────────────────────────
        rc = self._card(pady=(8, 2))
        rr = tk.Frame(rc, bg=C_CARD); rr.pack(fill="x", padx=14, pady=(10, 4))
        tk.Label(rr, text="🔄  Tourner les écrans", font=(_FONT, 11, "bold"),
                 fg=C_TEXT, bg=C_CARD).pack(side="left")
        self._rot_long = ctk.CTkCheckBox(rr, text=f"{SCREEN_ROTATION_LONG_S} s", width=10,
                                         font=(_FONT, 10), fg_color=theme.C_RED, hover_color=theme.C_RED_H,
                                         border_color=C_BORD, checkbox_width=16, checkbox_height=16)
        self._rot_long.pack(side="right")
        self._rot_target = ctk.CTkEntry(rr, placeholder_text="Tout le monde (ou @pseudo)", width=170,
                                        height=28, fg_color=C_CARD2, border_color=C_BORD, font=(_FONT, 10))
        self._rot_target.pack(side="right", padx=(0, 10))
        rb = tk.Frame(rc, bg=C_CARD); rb.pack(fill="x", padx=14, pady=(2, 10))
        for txt, ang in (("↻  Vertical", 90), ("⇅  À l'envers", 180), ("⇆  Rétablir", 0)):
            ctk.CTkButton(rb, text=txt, height=32, corner_radius=10,
                          fg_color=C_CARD2 if ang == 0 else theme.C_RED,
                          hover_color=C_BORD if ang == 0 else theme.C_RED_H, font=(_FONT, 11, "bold"),
                          command=lambda a=ang: self._send_rotation(a)
                          ).pack(side="left", fill="x", expand=True, padx=(0 if ang == 90 else 6, 0))
        tk.Label(rc, text="Seulement chez ceux qui l'ont autorisé (Réglages) · retour automatique",
                 font=(_FONT, 8), fg=C_MUTED, bg=C_CARD, anchor="w").pack(fill="x", padx=14, pady=(0, 8))

        # ── Titre + grille ─────────────────────────────────────────────
        self._gif_title = tk.Label(self._content, text="", font=(_FONT, 10, "bold"),
                                   bg=C_BG, fg=C_SUB, anchor="w")
        self._gif_title.pack(fill="x", padx=22, pady=(8, 4))
        self._gif_grid = tk.Frame(self._content, bg=C_BG)
        self._gif_grid.pack(fill="x", padx=16, pady=(0, 16))
        mode = getattr(self, "_gif_mode", ("trending", ""))
        self._gif_show(*mode, gen=gen)

    def _send_rotation(self, angle):
        if getattr(self, "bot_state", "off") != "on":
            self._toast("Connecte le bot pour tourner les écrans", error=True); return
        msg = build_rotation_message(angle, self._rot_target.get(), self._rot_long.get() == 1,
                                     self.config_data.get("username", ""))
        def _work():
            ok, info = send_to_discord(msg)
            txt = ("Écrans rétablis ⇆" if angle == 0 else "Écrans tournés 🔄") if ok else info
            try: self.after(0, lambda: self._toast(txt, error=not ok))
            except Exception: pass
        threading.Thread(target=_work, daemon=True).start()

    def _gif_search(self):
        q = self._gif_entry.get().strip()
        self._gif_show("search" if q else "trending", q)

    def _gif_chip(self, parent, text, cmd, active=False):
        b = ctk.CTkButton(parent, text=text, height=28, corner_radius=14,
                          width=max(40, 9 * len(text) + 18),
                          fg_color=theme.C_RED if active else C_CARD2,
                          hover_color=theme.C_RED_H if active else C_BORD,
                          text_color="white" if active else C_TEXT,
                          font=(_FONT, 11, "bold" if active else "normal"), command=cmd)
        return b

    def _gif_render_chips(self, tags):
        box = getattr(self, "_gif_chips", None)
        if box is None or not box.winfo_exists():
            return
        for w in box.winfo_children():
            w.destroy()
        mode = self._gif_mode[0]
        fixed = [("🔥 Tendances", "trending", ""), ("⭐ Favoris", "favorites", ""),
                 ("🕘 Récents", "recents", "")]
        chips = [(t, m, q, m == mode) for t, m, q in fixed]
        chips += [(f"#{t}", "search", t, mode == "search" and self._gif_mode[1] == t)
                  for t in GIF_QUICK_TAGS]
        line, used, MAX_W = None, 0, 470
        for text, m, q, active in chips:
            w = max(40, 9 * len(text) + 18) + 6
            if line is None or used + w > MAX_W:
                line = tk.Frame(box, bg=C_CARD); line.pack(fill="x", pady=2); used = 0
            self._gif_chip(line, text, lambda m=m, q=q: self._gif_show(m, q),
                           active).pack(side="left", padx=(0, 6))
            used += w

    def _gif_update_hint(self):
        lbl = getattr(self, "_gif_hint", None)
        try:
            if lbl is None or not lbl.winfo_exists():
                return
            if getattr(self, "bot_state", "off") == "on":
                lbl.configure(text="Clique sur un GIF pour l'envoyer dans le salon Discord "
                                   "(tout le monde le verra en overlay).", fg=C_SUB)
            else:
                lbl.configure(text="⚠  Bot déconnecté : tu peux tester les GIF sur ton écran, "
                                   "connecte-toi pour les envoyer.", fg="#f59e0b")
        except Exception:
            pass

    def _gif_show(self, mode, query="", gen=None):
        """mode : trending | search | favorites | recents"""
        self._gif_mode = (mode, query)
        gen = gen or getattr(self, "_gif_gen", 0)
        titles = {"trending": "🔥  GIF TENDANCE", "favorites": "⭐  TES FAVORIS",
                  "recents": "🕘  ENVOYÉS RÉCEMMENT"}
        title = titles.get(mode, f"🔍  RÉSULTATS POUR « {query.upper()} »")
        try:
            self._gif_title.configure(text=title)
        except Exception:
            return
        self._gif_render_chips(getattr(self, "_gif_tags", []))
        if mode == "favorites":
            self._gif_render_grid(list(self.config_data.get("gif_favorites", [])), gen,
                                  empty="Aucun favori pour l'instant : ouvre un GIF et clique sur ☆.")
            return
        if mode == "recents":
            self._gif_render_grid(list(self.config_data.get("gif_recents", [])), gen,
                                  empty="Les GIF que tu envoies apparaîtront ici.")
            return
        self._gif_render_message("Chargement des GIF…")

        def _load():
            try:
                items, tags = gif_catalog(query if mode == "search" else "")
                err = None
            except Exception as e:
                items, tags, err = [], [], str(e)
                log(f"[GIF] Catalogue indisponible : {e}")
            def _ui():
                if gen != getattr(self, "_gif_gen", 0) or self._gif_mode != (mode, query):
                    return
                if tags:
                    self._gif_tags = tags
                    self._gif_render_chips(tags)
                if err:
                    self._gif_render_message("Impossible de charger les GIF (pas de connexion ?)", retry=True)
                else:
                    self._gif_render_grid(items, gen, empty="Aucun GIF trouvé. Essaie un autre mot.")
            try: self.after(0, _ui)
            except Exception: pass
        threading.Thread(target=_load, daemon=True).start()

    def _gif_render_message(self, text, retry=False):
        grid = getattr(self, "_gif_grid", None)
        if grid is None or not grid.winfo_exists():
            return
        for w in grid.winfo_children():
            w.destroy()
        box = tk.Frame(grid, bg=C_BG); box.pack(fill="x", pady=40)
        tk.Label(box, text=text, font=(_FONT, 11), fg=C_SUB, bg=C_BG).pack()
        if retry:
            ctk.CTkButton(box, text="Réessayer", width=110, height=32, corner_radius=10,
                          fg_color=C_CARD2, hover_color=C_BORD,
                          command=lambda: self._gif_show(*self._gif_mode)).pack(pady=10)

    def _gif_render_grid(self, items, gen, empty=""):
        grid = getattr(self, "_gif_grid", None)
        if grid is None or not grid.winfo_exists():
            return
        if not items:
            self._gif_render_message(empty)
            return
        for w in grid.winfo_children():
            w.destroy()
        for c in range(self._GIF_COLS):
            grid.grid_columnconfigure(c, weight=1)
        for i, item in enumerate(items):
            self._gif_make_tile(grid, item, i // self._GIF_COLS, i % self._GIF_COLS, gen)

    def _gif_make_tile(self, grid, item, r, c, gen):
        TW, TH = self._GIF_TILE
        cv = tk.Canvas(grid, width=TW, height=TH, bg=C_CARD2, highlightthickness=2,
                       highlightbackground=C_BG, cursor="hand2")
        cv.grid(row=r, column=c, padx=4, pady=4)
        cv.create_text(TW // 2, TH // 2, text="…", fill=C_MUTED, font=(_FONT, 14), tags="ph")
        cv._item, cv._frames, cv._delays, cv._anim, cv._idx = item, None, None, False, 0

        def _loaded(frames, delays):
            if gen != getattr(self, "_gif_gen", 0) or not cv.winfo_exists() or not frames:
                return
            cv._frames = [ImageTk.PhotoImage(f) for f in frames]
            cv._delays = delays
            cv.delete("ph")
            cv.create_image(0, 0, anchor="nw", image=cv._frames[0], tags="img")
            if cv._anim:
                _play()

        def _work():
            try:
                frames, delays = _decode_frames(_thumb_bytes(item["thumb_url"]), (TW, TH),
                                                max_frames=40, bg=(28, 28, 46))
            except Exception as e:
                log(f"[GIF] Aperçu indisponible : {e}")
                return
            try: self.after(0, _loaded, frames, delays)
            except Exception: pass
        _thumb_pool.submit(_work)

        def _play():
            if not cv._anim or not cv.winfo_exists() or not cv._frames:
                return
            cv._idx = (cv._idx + 1) % len(cv._frames)
            cv.itemconfig("img", image=cv._frames[cv._idx])
            cv.after(max(20, cv._delays[cv._idx % len(cv._delays)]), _play)

        def _enter(_e=None):
            cv.configure(highlightbackground=theme.C_RED)
            if not cv._anim:
                cv._anim = True
                _play()

        def _leave(_e=None):
            cv.configure(highlightbackground=C_BG)
            cv._anim = False

        cv.bind("<Enter>", _enter)
        cv.bind("<Leave>", _leave)
        cv.bind("<Button-1>", lambda e: self._gif_open_composer(item))

    # ── Favoris / récents ─────────────────────────────────────────────
    def _gif_is_fav(self, item):
        return any(f.get("send_url") == item["send_url"]
                   for f in self.config_data.get("gif_favorites", []))

    def _gif_toggle_fav(self, item):
        favs = [f for f in self.config_data.get("gif_favorites", [])
                if f.get("send_url") != item["send_url"]]
        added = len(favs) == len(self.config_data.get("gif_favorites", []))
        if added:
            favs.insert(0, dict(item))
        self.config_data["gif_favorites"] = favs[:GIF_FAVORITES_MAX]
        save_config(self.config_data)
        self._toast("Ajouté aux favoris ⭐" if added else "Retiré des favoris")
        if not added and self._active_tab == "GIF" and self._gif_mode[0] == "favorites":
            self._gif_show("favorites")
        return added

    def _gif_add_recent(self, item):
        rec = [r for r in self.config_data.get("gif_recents", [])
               if r.get("send_url") != item["send_url"]]
        rec.insert(0, dict(item))
        self.config_data["gif_recents"] = rec[:GIF_RECENTS_MAX]
        save_config(self.config_data)

    # ── Fenêtre d'envoi ───────────────────────────────────────────────
    def _gif_open_composer(self, item):
        old = getattr(self, "_gif_dialog", None)
        try:
            if old is not None and old.winfo_exists():
                old.destroy()
        except Exception:
            pass
        dlg = ctk.CTkToplevel(self)
        self._gif_dialog = dlg
        dlg.title("Envoyer un GIF")
        dlg.configure(fg_color=C_BG)
        dlg.resizable(False, False)
        W, H = 460, 744
        try:
            x = self.winfo_rootx() + (self.winfo_width() - W) // 2
            y = max(0, self.winfo_rooty() + (self.winfo_height() - H) // 2 - 20)
            dlg.geometry(f"{W}x{H}+{x}+{y}")
        except Exception:
            dlg.geometry(f"{W}x{H}")
        dlg.transient(self)
        dlg.after(120, lambda: dlg.winfo_exists() and (dlg.grab_set(), dlg.focus_force()))

        # Aperçu animé
        PW, PH = 420, 200
        pv = tk.Canvas(dlg, width=PW, height=PH, bg=C_CARD, highlightthickness=0)
        pv.pack(padx=20, pady=(16, 4))
        pv.create_text(PW // 2, PH // 2, text="Chargement…", fill=C_MUTED, font=(_FONT, 11), tags="ph")
        pv._frames, pv._delays, pv._idx = None, None, 0

        def _pv_loaded(frames, delays):
            if not pv.winfo_exists() or not frames:
                return
            pv._frames = [ImageTk.PhotoImage(f) for f in frames]
            pv._delays = delays
            pv.delete("ph")
            pv.create_image(PW // 2, PH // 2, anchor="center", image=pv._frames[0], tags="img")
            _pv_play()

        def _pv_play():
            if not pv.winfo_exists() or not pv._frames:
                return
            pv._idx = (pv._idx + 1) % len(pv._frames)
            pv.itemconfig("img", image=pv._frames[pv._idx])
            pv.after(max(20, pv._delays[pv._idx % len(pv._delays)]), _pv_play)

        def _pv_work():
            try:
                raw = _thumb_bytes(item.get("preview_url") or item["send_url"])
                frames, delays = _decode_frames(raw, (PW, PH), fit=_contain,
                                                max_frames=150, bg=(19, 19, 31))
            except Exception as e:
                log(f"[GIF] Aperçu indisponible : {e}")
                return
            try: self.after(0, _pv_loaded, frames, delays)
            except Exception: pass
        _thumb_pool.submit(_pv_work)

        if item.get("title"):
            tk.Label(dlg, text=item["title"][:70], font=(_FONT, 9), fg=C_MUTED,
                     bg=C_BG).pack(padx=20, anchor="w")

        # Formulaire
        form = ctk.CTkFrame(dlg, fg_color=C_CARD, corner_radius=14,
                            border_width=1, border_color=C_BORD)
        form.pack(fill="x", padx=20, pady=(8, 6))

        def _line(label):
            r = tk.Frame(form, bg=C_CARD); r.pack(fill="x", padx=14, pady=5)
            tk.Label(r, text=label, width=10, anchor="w", font=(_FONT, 10),
                     fg=C_SUB, bg=C_CARD).pack(side="left")
            return r

        r = _line("Pour")
        e_target = ctk.CTkEntry(r, placeholder_text="Tout le monde   (ou @pseudo)",
                                height=32, fg_color=C_CARD2, border_color=C_BORD, font=(_FONT, 11))
        e_target.pack(side="left", fill="x", expand=True)
        tk.Frame(form, bg=C_CARD, height=4).pack()

        anim_labels = ["Aucune", "Chute", "Spin", "Glitch", "Tremble", "Zoom", "Yeet", "Fondu", "Flou",
                       "Bounce", "Boomerang", "Saute", "Orbite"]
        r = _line("Animation")
        m_anim = ctk.CTkOptionMenu(r, values=anim_labels, height=30, width=160,
                                   fg_color=C_CARD2, button_color=theme.C_RED, button_hover_color=theme.C_RED_H,
                                   dropdown_fg_color=C_CARD2, font=(_FONT, 11))
        m_anim.set("Aucune"); m_anim.pack(side="left")

        seg_kw = dict(height=30, font=(_FONT, 11), fg_color=C_CARD2,
                      selected_color=theme.C_RED, selected_hover_color=theme.C_RED_H,
                      unselected_color=C_CARD2, unselected_hover_color=C_BORD)
        r = _line("Taille")
        s_size = ctk.CTkSegmentedButton(r, values=["Petit", "Normal", "Grand"], **seg_kw)
        s_size.set("Normal"); s_size.pack(side="left")
        r = _line("Durée")
        s_dur = ctk.CTkSegmentedButton(r, values=["Flash", "Normale", "Longue"], **seg_kw)
        s_dur.set("Normale"); s_dur.pack(side="left")
        r = _line("Écrans")
        s_scr = ctk.CTkSegmentedButton(r, values=["Auto", "Tous", "Principal"], **seg_kw)
        s_scr.set("Auto"); s_scr.pack(side="left")

        r = _line("Effets")
        cb_kw = dict(font=(_FONT, 11), fg_color=theme.C_RED, hover_color=theme.C_RED_H,
                     border_color=C_BORD, checkbox_width=18, checkbox_height=18, width=10)
        cb_mir = ctk.CTkCheckBox(r, text="Miroir", **cb_kw);   cb_mir.pack(side="left", padx=(0, 10))
        cb_ret = ctk.CTkCheckBox(r, text="Retourné", **cb_kw); cb_ret.pack(side="left", padx=(0, 10))
        cb_nb  = ctk.CTkCheckBox(r, text="N&B", **cb_kw);      cb_nb.pack(side="left")

        r = _line("Légende")
        e_cap = ctk.CTkEntry(r, placeholder_text="Texte affiché sur le GIF (facultatif)",
                             height=32, fg_color=C_CARD2, border_color=C_BORD, font=(_FONT, 11))
        e_cap.pack(side="left", fill="x", expand=True)

        cmd_lbl = tk.Label(form, text="", font=(_FONT_MONO, 10), fg=theme.C_RED, bg=C_CARD,
                           anchor="w", justify="left", wraplength=390)
        cmd_lbl.pack(fill="x", padx=14, pady=(6, 12))

        def _params():
            anim = m_anim.get().lower()
            mods = []
            if s_size.get() == "Grand": mods.append("grand")
            if s_size.get() == "Petit": mods.append("petit")
            if cb_mir.get(): mods.append("miroir")
            if cb_ret.get(): mods.append("retourne")
            if cb_nb.get():  mods.append("nb")
            scr = {"Tous": "2ecrans", "Principal": "1ecran"}.get(s_scr.get())
            if scr: mods.append(scr)
            dur = {"Flash": "flash", "Longue": "long"}.get(s_dur.get(), "")
            return dict(target=e_target.get(), anim="" if anim == "aucune" else anim,
                        mods=mods, duration=dur, caption=e_cap.get())

        def _refresh_cmd(*_):
            try:
                command, _msg = build_gif_message("", **_params())
                cmd_lbl.configure(
                    text=("Commande :  " + command) if command
                    else "Commande :  aucune — GIF simple, pour tout le monde",
                    fg=theme.C_RED if command else C_MUTED)
            except Exception:
                pass
        for w in (e_target, e_cap):
            w.bind("<KeyRelease>", _refresh_cmd)
        for w in (m_anim, s_size, s_dur, s_scr, cb_mir, cb_ret, cb_nb):
            w.configure(command=_refresh_cmd)
        _refresh_cmd()

        # Boutons
        btns = tk.Frame(dlg, bg=C_BG); btns.pack(fill="x", padx=20, pady=(6, 4))
        connected = getattr(self, "bot_state", "off") == "on"
        b_send = ctk.CTkButton(btns, text="🚀  Envoyer sur Discord", height=44, corner_radius=12,
                               fg_color=theme.C_RED if connected else C_CARD2,
                               hover_color=theme.C_RED_H, font=(_FONT, 13, "bold"),
                               text_color_disabled=C_MUTED,
                               state="normal" if connected else "disabled")
        b_send.pack(fill="x")
        row2 = tk.Frame(btns, bg=C_BG); row2.pack(fill="x", pady=(8, 0))
        b_test = ctk.CTkButton(row2, text="👁  Tester sur mon écran", height=36, corner_radius=10,
                               fg_color=C_CARD2, hover_color=C_BORD, font=(_FONT, 12))
        b_test.pack(side="left", fill="x", expand=True)
        b_fav = ctk.CTkButton(row2, text="★" if self._gif_is_fav(item) else "☆", width=44, height=36,
                              corner_radius=10, fg_color=C_CARD2, hover_color=C_BORD,
                              text_color="#f59e0b", font=(_FONT, 16))
        b_fav.pack(side="left", padx=(8, 0))
        if not connected:
            tk.Label(dlg, text="Connecte le bot (onglet Connexion) pour envoyer sur Discord.",
                     font=(_FONT, 9), fg="#f59e0b", bg=C_BG).pack(pady=(6, 0))

        def _do_fav():
            b_fav.configure(text="★" if self._gif_toggle_fav(item) else "☆")
        b_fav.configure(command=_do_fav)

        def _do_test():
            command, _m = build_gif_message("", **dict(_params(), target=""))
            me = self.config_data.get("username", "").strip() or "Moi"
            overlay_instance.show({"type": "gif", "image_url": item["send_url"], "author": me,
                                   "text": command, "mention_map": {}}, self.config_data)
            self._toast("Aperçu lancé sur ton écran 👁")
        b_test.configure(command=_do_test)

        def _do_send():
            b_send.configure(state="disabled", text="Envoi…")
            me = self.config_data.get("username", "").strip()
            _cmd, msg = build_gif_message(item["send_url"], sender=me, **_params())
            def _work():
                ok, info = send_to_discord(msg)
                def _ui():
                    if ok:
                        self._gif_add_recent(item)
                        self._toast(info)
                        try: dlg.destroy()
                        except Exception: pass
                    else:
                        self._toast(info, error=True)
                        try:
                            if b_send.winfo_exists():
                                b_send.configure(state="normal", text="🚀  Envoyer sur Discord")
                        except Exception: pass
                try: self.after(0, _ui)
                except Exception: pass
            threading.Thread(target=_work, daemon=True).start()
        b_send.configure(command=_do_send)
