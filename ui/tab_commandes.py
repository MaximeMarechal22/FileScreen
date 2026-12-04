"""Onglet Commandes."""

import tkinter as tk

from commands import command_label, commands_by_category
from libs import ctk
from overlay.rotation import SCREEN_ROTATION_LONG_S, SCREEN_ROTATION_S
from theme import C_BG, C_BORD, C_CARD, C_MUTED, C_SUB, _FONT, _FONT_MONO
import theme


class CommandesTabMixin:
    # ══════════════════════════════════════════════════════════════════
    #  ONGLET COMMANDES
    # ══════════════════════════════════════════════════════════════════
    def _tab_commandes(self):
        """Généré depuis le registre COMMANDS : une seule source de vérité."""
        if not hasattr(self, "_cmd_color_labels"):
            self._cmd_color_labels = []
        def _cmd_card(items):
            card = self._card(pady=3)
            for i, c in enumerate(items):
                row = tk.Frame(card, bg=C_CARD)
                row.pack(fill="x", padx=16, pady=6)
                lbl = tk.Label(row, text=command_label(c), font=(_FONT_MONO, 11, "bold"),
                         fg=theme.C_RED, bg=C_CARD, width=14, anchor="w")
                lbl.pack(side="left")
                self._cmd_color_labels.append(lbl)
                alias = ("  (alias " + ", ".join(c["prefix"] + a for a in c["aliases"]) + ")") if c["aliases"] else ""
                tk.Label(row, text=c["desc"] + alias, font=(_FONT, 10),
                         fg=C_SUB, bg=C_CARD, anchor="w", justify="left", wraplength=330
                         ).pack(side="left", padx=8)
                if i < len(items) - 1:
                    tk.Frame(card, bg=C_BORD, height=1).pack(fill="x", padx=12)

        self._section("LA RÈGLE")
        card0 = self._card()
        for sym, txt in (("!", "comportement / action : animation, son, durée, écran, contrôle"),
                         ("#", "style / apparence du média : taille, miroir, noir & blanc, zone des effets"),
                         ("@", "destinataire : cible un pseudo précis")):
            r = tk.Frame(card0, bg=C_CARD); r.pack(fill="x", padx=16, pady=5)
            tk.Label(r, text=sym, font=(_FONT_MONO, 13, "bold"), fg=theme.C_RED, bg=C_CARD, width=3,
                     anchor="w").pack(side="left")
            tk.Label(r, text=txt, font=(_FONT, 10), fg=C_SUB, bg=C_CARD, anchor="w", justify="left",
                     wraplength=380).pack(side="left")

        for title, items in commands_by_category():
            if title == "Aide":
                self._section("AIDE   (dans le salon Discord)")
            else:
                self._section(title.upper())
            _cmd_card(items)
            if title == "Écrans":
                tk.Label(self._content, text=f"   Uniquement chez ceux qui l'autorisent (Réglages) · retour auto "
                                             f"après {SCREEN_ROTATION_S} s ({SCREEN_ROTATION_LONG_S} s avec !long)",
                         font=(_FONT, 9), fg=C_MUTED, bg=C_BG, anchor="w").pack(fill="x", padx=18)

        self._section("EXEMPLES")
        card5 = self._card()
        examples = [
            "@kevin !spin #grand image.gif",
            "!glitch #nb !fort meme.jpg",
            "@alice @bob !chute !long photo.png",
            "!yeet #petit video.mp4",
            "!tremble #retourne #miroir image.png",
        ]
        for ex in examples:
            tk.Label(card5, text=ex, font=(_FONT_MONO, 10),
                     fg=C_SUB, bg=C_CARD, anchor="w"
                     ).pack(anchor="w", padx=16, pady=4)
        ctk.CTkFrame(card5, fg_color="transparent", height=4).pack()
