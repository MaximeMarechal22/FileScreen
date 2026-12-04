"""Onglet Contrôle : panique, ne pas déranger, file, accès."""

import tkinter as tk

from bot.access import ACCESS_ALLOWLIST, ACCESS_BLOCKLIST, access_add, access_remove
from bot.host import PANIC_DND_MINUTES, clear_dnd, dnd_remaining, format_dnd_remaining, panic_all, set_dnd
from config import log, save_config
from libs import ctk
from overlay.overlay_queue import _overlay_busy, queue_clear_pending, queue_describe, queue_remove, queue_snapshot
from theme import C_BORD, C_CARD, C_CARD2, C_GREEN, C_MUTED, C_SUB, C_TEXT, _FONT
from ui.hotkey import DEFAULT_PANIC_HOTKEY
import theme


class ControleTabMixin:
    def _tab_controle(self):
        # ── Mode panique ─────────────────────────────────────────
        self._section("MODE PANIQUE")
        card = self._card()
        row = tk.Frame(card, bg=C_CARD); row.pack(fill="x", padx=16, pady=14)
        ctk.CTkButton(row, text="⛔  Tout couper", height=42, width=150,
                      fg_color="#b91c1c", hover_color="#dc2626", corner_radius=10,
                      font=(_FONT, 13, "bold"), command=self._do_panic).pack(side="left")
        tk.Label(row, text=f"Vide la file, ferme les overlays, remet les écrans droits,\n"
                           f"coupe les sons, puis « ne pas déranger » {PANIC_DND_MINUTES} min.",
                 font=(_FONT, 9), fg=C_MUTED, bg=C_CARD, justify="left").pack(side="left", padx=12)
        self._divider(card)
        hk = tk.Frame(card, bg=C_CARD); hk.pack(fill="x", padx=16, pady=(10, 2))
        tk.Label(hk, text="Raccourci global", font=(_FONT, 11), fg=C_TEXT, bg=C_CARD).pack(side="left")
        self._small_btn(hk, "Appliquer", lambda: self._apply_panic_hotkey(self._entry_hotkey.get())
                        ).pack(side="right")
        self._entry_hotkey = ctk.CTkEntry(hk, width=160, height=30, fg_color=C_CARD2,
                                          border_color=C_BORD, font=(_FONT, 11))
        self._entry_hotkey.pack(side="right", padx=8)
        self._entry_hotkey.insert(0, self.config_data.get("panic_hotkey", DEFAULT_PANIC_HOTKEY))
        self._lbl_hotkey = tk.Label(card, text=getattr(self, "_hotkey_msg", ""), font=(_FONT, 9),
                                    fg=C_SUB, bg=C_CARD, justify="left", anchor="w", wraplength=420)
        self._lbl_hotkey.pack(fill="x", padx=18, pady=(0, 10))

        # ── Ne pas déranger ──────────────────────────────────────
        self._section("NE PAS DÉRANGER")
        card2 = self._card()
        self._lbl_dnd_state = tk.Label(card2, text="", font=(_FONT, 12, "bold"), bg=C_CARD,
                                       anchor="w")
        self._lbl_dnd_state.pack(fill="x", padx=18, pady=(14, 2))
        tk.Label(card2, text="Pendant ce mode, les messages sont ignorés (pas mis en file) et le bot réagit 🔕.",
                 font=(_FONT, 9), fg=C_MUTED, bg=C_CARD, anchor="w", wraplength=440, justify="left"
                 ).pack(fill="x", padx=18)
        brow = tk.Frame(card2, bg=C_CARD); brow.pack(fill="x", padx=16, pady=12)
        for label, mins in (("15 min", 15), ("30 min", 30), ("1 h", 60), ("Jusqu'à réactivation", None)):
            self._small_btn(brow, label, lambda m=mins: self._set_dnd_ui(m)).pack(side="left", padx=(0, 6))
        self._small_btn(brow, "Désactiver", self._clear_dnd_ui).pack(side="right")

        # ── File d'attente ───────────────────────────────────────
        self._section("FILE D'ATTENTE")
        card3 = self._card()
        head = tk.Frame(card3, bg=C_CARD); head.pack(fill="x", padx=16, pady=(12, 4))
        self._lbl_queue_count = tk.Label(head, text="", font=(_FONT, 11, "bold"), fg=C_TEXT, bg=C_CARD)
        self._lbl_queue_count.pack(side="left")
        self._small_btn(head, "Vider la file", self._clear_queue_ui, danger=True).pack(side="right")
        self._queue_rows = tk.Frame(card3, bg=C_CARD)
        self._queue_rows.pack(fill="x", padx=16, pady=(0, 10))
        self._queue_sig = None
        self._refresh_queue_list(force=True)

        # ── Accès ────────────────────────────────────────────────
        self._section("QUI PEUT M'ENVOYER DES OVERLAYS ?")
        card4 = self._card()
        mode_lbls = {ACCESS_BLOCKLIST: "Tout le monde sauf les bloqués",
                     ACCESS_ALLOWLIST: "Seulement les autorisés"}
        self._access_mode_lbls = mode_lbls
        self._seg_access = ctk.CTkSegmentedButton(
            card4, values=list(mode_lbls.values()), command=self._set_access_mode,
            selected_color=theme.C_RED, selected_hover_color=theme.C_RED_H, unselected_color=C_CARD2,
            font=(_FONT, 11))
        self._seg_access.set(mode_lbls.get(self.config_data.get("access_mode", ACCESS_BLOCKLIST),
                                           mode_lbls[ACCESS_BLOCKLIST]))
        self._seg_access.pack(fill="x", padx=16, pady=(14, 4))
        tk.Label(card4, text="Les personnes sont repérées par leur ID Discord (le pseudo n'est qu'une info). "
                             "Un message refusé reçoit 🚫. Pour copier un ID : Réglages Discord › Avancés › "
                             "Mode développeur, puis clic droit sur la personne › Copier l'identifiant.",
                 font=(_FONT, 9), fg=C_MUTED, bg=C_CARD, anchor="w", wraplength=440, justify="left"
                 ).pack(fill="x", padx=18, pady=(0, 10))
        self._access_frames = {}
        for kind, title in (("blocked", "BLOQUÉS"), ("allowed", "AUTORISÉS")):
            self._section(title)
            c = self._card()
            rows = tk.Frame(c, bg=C_CARD); rows.pack(fill="x", padx=16, pady=(10, 2))
            self._access_frames[kind] = rows
            self._render_access(kind)
            addr = tk.Frame(c, bg=C_CARD); addr.pack(fill="x", padx=16, pady=(4, 12))
            e_id = ctk.CTkEntry(addr, placeholder_text="ID Discord", width=170, height=30,
                                fg_color=C_CARD2, border_color=C_BORD, font=(_FONT, 11))
            e_id.pack(side="left")
            e_nm = ctk.CTkEntry(addr, placeholder_text="Pseudo (info)", width=120, height=30,
                                fg_color=C_CARD2, border_color=C_BORD, font=(_FONT, 11))
            e_nm.pack(side="left", padx=6)
            self._small_btn(addr, "Ajouter",
                            lambda k=kind, a=e_id, b=e_nm: self._add_access(k, a, b)).pack(side="left")
        ctk.CTkFrame(self._content, fg_color="transparent", height=14).pack()
        self._refresh_dnd_label()

    # ── Panique ─────────────────────────────────────────────────────
    def _do_panic(self):
        panic_all()
        self._after_panic()

    def _after_panic(self):
        self._toast(f"Tout coupé — ne pas déranger {PANIC_DND_MINUTES} min")
        self._refresh_dnd_label()
        self._refresh_queue_list(force=True)
        self._refresh_tray_menu()

    def _panic_from_thread(self):
        """Menu de la zone de notification / raccourci : thread non-UI -> after(0)."""
        panic_all()
        try: self.after(0, self._after_panic)
        except Exception: pass

    def _apply_panic_hotkey(self, text=None):
        text = (text or self.config_data.get("panic_hotkey") or DEFAULT_PANIC_HOTKEY).strip().lower()
        ok, msg = self._panic_hotkey.start(text)
        if ok:
            self.config_data["panic_hotkey"] = text
            save_config(self.config_data)
        self._hotkey_msg = ("✓ " if ok else "✗ ") + msg
        lbl = getattr(self, "_lbl_hotkey", None)
        try:
            if lbl is not None and lbl.winfo_exists():
                lbl.configure(text=self._hotkey_msg, fg=C_GREEN if ok else theme.C_RED)
        except Exception: pass

    # ── Ne pas déranger ──────────────────────────────────────────────
    def _set_dnd_ui(self, minutes):
        set_dnd(minutes)
        self._refresh_dnd_label(); self._refresh_tray_menu()

    def _clear_dnd_ui(self):
        clear_dnd()
        self._refresh_dnd_label(); self._refresh_tray_menu()

    def _refresh_dnd_label(self):
        rem = dnd_remaining()
        txt = (f"🔕  Actif — {format_dnd_remaining(rem)}" + ("" if rem == float("inf") else " restant")
               if rem is not None else "Désactivé — les messages s'affichent normalement")
        for name, top in (("_lbl_dnd_state", False), ("_lbl_dnd_top", True)):
            w = getattr(self, name, None)
            try:
                if w is None or not w.winfo_exists(): continue
                if top:
                    w.configure(text=(f"🔕 {format_dnd_remaining(rem)}  " if rem is not None else ""))
                else:
                    w.configure(text=txt, fg=theme.C_RED if rem is not None else C_SUB)
            except Exception: pass

    def _ctrl_tick(self):
        """Chaque seconde : temps restant (barre du haut, onglet), file d'attente affichée."""
        try:
            self._refresh_dnd_label()
            if self._active_tab == "Contrôle":
                self._refresh_queue_list()
        except Exception as e:
            log(f"[UI] tick : {e}")
        self.after(1000, self._ctrl_tick)

    # ── File d'attente ───────────────────────────────────────────────
    def _refresh_queue_list(self, force=False):
        rows = getattr(self, "_queue_rows", None)
        try:
            if rows is None or not rows.winfo_exists(): return
        except Exception: return
        snap = queue_snapshot()
        sig = (tuple(it.get("id") for it in snap), _overlay_busy.is_set())
        if sig == getattr(self, "_queue_sig", None) and not force:
            return
        self._queue_sig = sig
        for w in rows.winfo_children():
            w.destroy()
        busy = "Un overlay est en cours d'affichage · " if _overlay_busy.is_set() else ""
        self._lbl_queue_count.configure(text=f"{busy}{len(snap)} en attente")
        if not snap:
            tk.Label(rows, text="Aucun élément en attente", font=(_FONT, 10), fg=C_MUTED,
                     bg=C_CARD).pack(anchor="w", pady=4)
        for it in snap[:30]:
            r = tk.Frame(rows, bg=C_CARD); r.pack(fill="x", pady=2)
            tk.Label(r, text=queue_describe(it), font=(_FONT, 10), fg=C_SUB, bg=C_CARD,
                     anchor="w").pack(side="left")
            ctk.CTkButton(r, text="✕", width=28, height=24, fg_color=C_CARD2, hover_color="#7f1d1d",
                          corner_radius=6, font=(_FONT, 11),
                          command=lambda i=it.get("id"): self._remove_queue_item(i)).pack(side="right")
        if len(snap) > 30:
            tk.Label(rows, text=f"… et {len(snap) - 30} autre(s)", font=(_FONT, 9), fg=C_MUTED,
                     bg=C_CARD).pack(anchor="w")

    def _remove_queue_item(self, item_id):
        queue_remove(item_id)
        self._refresh_queue_list(force=True)

    def _clear_queue_ui(self):
        n = queue_clear_pending()
        self._toast(f"{n} élément(s) retiré(s) de la file")
        self._refresh_queue_list(force=True)

    # ── Accès ────────────────────────────────────────────────────────
    def _set_access_mode(self, label):
        inv = {v: k for k, v in self._access_mode_lbls.items()}
        self.config_data["access_mode"] = inv.get(label, ACCESS_BLOCKLIST)
        save_config(self.config_data)

    def _render_access(self, kind):
        rows = self._access_frames[kind]
        for w in rows.winfo_children():
            w.destroy()
        entries = self.config_data.get("blocked_users" if kind == "blocked" else "allowed_users", [])
        if not entries:
            tk.Label(rows, text="Personne", font=(_FONT, 10), fg=C_MUTED, bg=C_CARD).pack(anchor="w")
        for e in entries:
            r = tk.Frame(rows, bg=C_CARD); r.pack(fill="x", pady=2)
            tk.Label(r, text=f"{e.get('name') or '(sans pseudo)'}  ·  {e.get('id')}",
                     font=(_FONT, 10), fg=C_SUB, bg=C_CARD, anchor="w").pack(side="left")
            ctk.CTkButton(r, text="Retirer", width=60, height=24, fg_color=C_CARD2, hover_color=C_BORD,
                          corner_radius=6, font=(_FONT, 10),
                          command=lambda k=kind, i=e.get("id"): self._remove_access(k, i)).pack(side="right")

    def _add_access(self, kind, e_id, e_nm):
        if not access_add(self.config_data, kind, e_id.get(), e_nm.get()):
            self._toast("ID Discord invalide (15 à 22 chiffres)", error=True)
            return
        save_config(self.config_data)
        e_id.delete(0, "end"); e_nm.delete(0, "end")
        self._render_access(kind)

    def _remove_access(self, kind, uid):
        access_remove(self.config_data, kind, uid)
        save_config(self.config_data)
        self._render_access(kind)
