"""Onglet Historique."""

import tkinter as tk
import re

from libs import ctk
from overlay.display import overlay_instance
from overlay.history import _history_entries, _history_lock
from theme import C_BG, C_BORD, C_CARD, C_CARD2, C_MUTED, C_SUB, C_TEXT, _FONT
from overlay import history as overlay_history
import theme


class HistoriqueTabMixin:
    # ══════════════════════════════════════════════════════════════════
    #  ONGLET HISTORIQUE
    # ══════════════════════════════════════════════════════════════════
    def _tab_historique(self):

        # ── Zone scrollable des cards ───────────────────────────────────
        self._hist_frame = tk.Frame(self._content, bg=C_BG)
        self._hist_frame.pack(fill="both", expand=True, padx=16, pady=(10, 4))

        # ── Pied de page : compteur + bouton effacer ───────────────────
        def _clear_history():
            with _history_lock:
                _history_entries.clear()
            _refresh_list()

        ftr = tk.Frame(self._content, bg=C_BG)
        ftr.pack(fill="x", padx=16, pady=(4, 10))

        self._hist_count_lbl = ctk.CTkLabel(
            ftr, text="0 événement", font=(_FONT, 9),
            text_color=C_MUTED)
        self._hist_count_lbl.pack(side="left")

        ctk.CTkButton(ftr, text="🗑  Effacer", width=90, height=28,
            fg_color=C_CARD2, hover_color=C_BORD, corner_radius=6,
            font=(_FONT, 10), command=_clear_history
        ).pack(side="right")

        # ── Icônes par type ─────────────────────────────────────────────
        _type_icon  = {"image": "🖼", "gif": "🎞", "video": "🎬", "text": "💬"}
        _type_label = {"image": "Image", "gif": "GIF", "video": "Vidéo", "text": "Texte"}
        _anim_icon  = {
            "fondu": "🌫", "zoom": "🔍", "chute": "⬇", "spin": "🔄",
            "glitch": "⚡", "tremble": "📳", "yeet": "🚀", "blur": "🔆",
            "bounce": "🏀", "boomerang": "🪃", "saute": "🦘", "orbite": "🪐",
        }

        def _make_card(entry):
            """Construit une card pour une entrée d'historique."""
            ts_str = entry["ts"].strftime("%H:%M:%S")
            _type  = entry.get("type", "?")
            author = entry.get("author", "")
            text   = entry.get("text", "")
            anim   = entry.get("anim", "")
            pos    = entry.get("pos", "")
            url    = entry.get("url", "")

            card = tk.Frame(self._hist_frame, bg=C_CARD,
                            highlightthickness=1, highlightbackground=C_BORD)
            card.pack(fill="x", pady=3)

            # Barre latérale colorée selon le type
            type_colors = {
                "image": "#3b82f6", "gif": "#10b981",
                "video": "#8b5cf6", "text": "#f59e0b"
            }
            bar_col = type_colors.get(_type, theme.C_RED)
            bar = tk.Frame(card, bg=bar_col, width=4)
            bar.pack(side="left", fill="y")

            body = tk.Frame(card, bg=C_CARD)
            body.pack(side="left", fill="both", expand=True, padx=(10, 10), pady=8)

            # Ligne 1 : icône type + auteur + heure
            row1 = tk.Frame(body, bg=C_CARD)
            row1.pack(fill="x")

            type_ico = _type_icon.get(_type, "❓")
            type_lbl = _type_label.get(_type, _type.capitalize())
            badge_txt = f"{type_ico}  {type_lbl}"
            badge_bg  = type_colors.get(_type, theme.C_RED)

            # Badge type
            badge = tk.Label(row1, text=badge_txt,
                             font=(_FONT, 8, "bold"), fg="white",
                             bg=badge_bg, padx=5, pady=1)
            badge.pack(side="left")

            # Auteur
            if author:
                tk.Label(row1, text=f"  {author}",
                         font=(_FONT, 11, "bold"), fg=C_TEXT,
                         bg=C_CARD).pack(side="left")

            # Heure à droite
            tk.Label(row1, text=ts_str,
                     font=(_FONT, 9), fg=C_MUTED,
                     bg=C_CARD).pack(side="right")

            # Rejouer l'overlay sur son propre écran
            _content = entry.get("content")
            if _content:
                def _replay(c=_content):
                    c = dict(c); c["mention_map"] = c.get("mention_map", {})
                    # rejouer chez soi : on ignore le ciblage @pseudo
                    c["text"] = re.sub(r'(?<!\S)@\S+', '', c.get("text", "") or "")
                    overlay_instance.show(c, self.config_data)
                    self._toast("Overlay rejoué ↻")
                ctk.CTkButton(row1, text="↻ Rejouer", width=74, height=22, corner_radius=8,
                              fg_color=C_CARD2, hover_color=C_BORD, font=(_FONT, 10),
                              command=_replay).pack(side="right", padx=(0, 8))

            # Ligne 2 : texte du message
            if text:
                txt_preview = text[:80] + ("…" if len(text) > 80 else "")
                tk.Label(body, text=txt_preview,
                         font=(_FONT, 10), fg=C_SUB,
                         bg=C_CARD, anchor="w", wraplength=400,
                         justify="left").pack(fill="x", pady=(3, 0))

            # Ligne 3 : tags animation / position / url
            tags_row = tk.Frame(body, bg=C_CARD)
            tags_row.pack(fill="x", pady=(4, 0))

            if anim:
                aico = _anim_icon.get(anim, "✨")
                tk.Label(tags_row, text=f"{aico} {anim}",
                         font=(_FONT, 8), fg=C_MUTED,
                         bg=C_CARD2, padx=4, pady=1).pack(side="left", padx=(0, 4))

            if pos:
                short_pos = {"haut gauche": "↖ H.G", "haut": "↑ Haut",
                             "haut droite": "↗ H.D", "bas gauche": "↙ B.G",
                             "centre": "● Centre", "bas droite": "↘ B.D"}.get(pos, pos)
                tk.Label(tags_row, text=short_pos,
                         font=(_FONT, 8), fg=C_MUTED,
                         bg=C_CARD2, padx=4, pady=1).pack(side="left", padx=(0, 4))

            if url:
                url_preview = url.split("/")[-1][:32]
                tk.Label(tags_row, text=f"🔗 {url_preview}",
                         font=(_FONT, 8), fg=C_MUTED,
                         bg=C_CARD2, padx=4, pady=1).pack(side="left")

        def _refresh_list():
            """Reconstruit toutes les cards depuis _history_entries."""
            for w in self._hist_frame.winfo_children():
                w.destroy()
            with _history_lock:
                entries_copy = list(_history_entries)

            count = len(entries_copy)
            try:
                self._hist_count_lbl.configure(
                    text=f"{count} événement{'s' if count > 1 else ''}")
            except Exception:
                pass

            if not entries_copy:
                empty = tk.Frame(self._hist_frame, bg=C_BG)
                empty.pack(expand=True, pady=60)
                tk.Label(empty, text="📭",
                         font=(_FONT, 36), fg=C_MUTED, bg=C_BG).pack()
                tk.Label(empty, text="Aucune diffusion pour l'instant",
                         font=(_FONT, 11), fg=C_MUTED, bg=C_BG).pack(pady=(6, 0))
                tk.Label(empty, text="Les événements apparaîtront ici dès qu'un overlay sera envoyé",
                         font=(_FONT, 9), fg=C_MUTED, bg=C_BG).pack(pady=(2, 0))
                return

            for entry in entries_copy:
                _make_card(entry)

        # Remplissage initial
        _refresh_list()

        # ── Callback temps réel (marche même fenêtre inactive) ──────────
        def _on_new_entry(entry):
            """Appelé depuis n'importe quel thread quand un nouvel overlay arrive."""
            try:
                self.after(0, _refresh_list)
            except Exception:
                pass

        overlay_history._history_callback = _on_new_entry
