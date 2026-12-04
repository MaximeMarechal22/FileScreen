"""Squelette de l'interface : barre latérale, barre du haut, contenu, onglets, widgets de ligne, toast."""

import tkinter as tk

from config import log
from libs import Image, ImageDraw, ImageTk, ctk
from theme import C_BG, C_BORD, C_CARD, C_CARD2, C_MUTED, C_SIDEBAR, C_SIDEBAR_SEL, C_SUB, C_TEXT, C_TOPBAR, _FONT
from ui.logo import _LOGO_SPLASH_B64
from ui.widgets import _draw_smooth_circle
import theme


class LayoutMixin:
    # ══════════════════════════════════════════════════════════════════
    #  BUILD UI — layout : sidebar gauche + zone contenu droite
    # ══════════════════════════════════════════════════════════════════
    def _build_ui(self):
        self._value_labels   = []
        self._section_lines  = []
        self._active_tab     = "GIF" if self.config_data.get("token", "").strip() else "Connexion"

        # Racine : deux colonnes
        root_frame = tk.Frame(self, bg=C_BG)
        root_frame.pack(fill="both", expand=True)

        # ── Sidebar ──────────────────────────────────────────────────
        self._sidebar = tk.Frame(root_frame, bg=C_SIDEBAR, width=76)
        self._sidebar.pack(side="left", fill="y")
        self._sidebar.pack_propagate(False)

        # ── Zone droite ───────────────────────────────────────────────
        right = tk.Frame(root_frame, bg=C_BG)
        right.pack(side="left", fill="both", expand=True)
        self._right_area = right

        self._build_sidebar()
        self._build_topbar(right)
        self._build_content(right)
        self.after(0, self._refresh_accent)

    def _build_sidebar(self):
        """Sidebar avec icônes d'onglets + bouton connect en bas."""
        import math, base64 as _b64s, io as _ios
        from PIL import Image as _PILs, ImageTk as _ITks

        # Logo PNG sans fond, affiché dans un tk.Label
        logo_frame = tk.Frame(self._sidebar, bg=C_SIDEBAR, width=76, height=72)
        logo_frame.pack(pady=(8, 4))
        logo_frame.pack_propagate(False)

        def _load_sidebar_logo():
            try:
                raw = _PILs.open(_ios.BytesIO(_b64s.b64decode(_LOGO_SPLASH_B64))).convert("RGBA")
                # Redimensionner pour tenir dans 52x52 max (sidebar 68px wide)
                raw.thumbnail((52, 52), _PILs.LANCZOS)
                # Coller sur fond C_SIDEBAR pour éviter transparence grise tkinter
                h_col = C_SIDEBAR.lstrip("#")
                bg_r, bg_g, bg_b = int(h_col[0:2],16), int(h_col[2:4],16), int(h_col[4:6],16)
                bg = _PILs.new("RGBA", raw.size, (bg_r, bg_g, bg_b, 255))
                bg.paste(raw, mask=raw.split()[3])
                photo = _ITks.PhotoImage(bg.convert("RGB"))
                lbl = tk.Label(logo_frame, image=photo, bg=C_SIDEBAR, bd=0)
                lbl.image = photo  # garder ref
                lbl.place(relx=0.5, rely=0.5, anchor="center")
                self._logo_cv_sidebar = lbl
                self._logo_sidebar_photo = photo
            except Exception as e:
                log(f"[LOGO SIDEBAR] {e}")

        logo_frame.after(10, _load_sidebar_logo)

        # Séparateur
        tk.Frame(self._sidebar, bg=C_BORD, height=1).pack(fill="x", padx=10, pady=(0,6))

        # Icônes des onglets
        _tabs = [
            ("GIF",        "🎞", "GIF"),
            ("Réglages",   "⚙",  "Réglages"),
            ("Connexion",  "🔗", "Connexion"),
            ("Contrôle",   "🛡",  "Contrôle"),
            ("Commandes",  "📋", "Commandes"),
            ("Historique", "📜", "Historique"),
        ]
        self._tab_btns       = {}
        self._tab_icon_cvs   = {}

        for tab_id, icon, label in _tabs:
            self._make_sidebar_btn(tab_id, icon, label)

        # Spacer
        tk.Frame(self._sidebar, bg=C_SIDEBAR).pack(fill="y", expand=True)

        # Bouton connect en bas de la sidebar
        self._sidebar_connect_cv = tk.Canvas(
            self._sidebar, width=44, height=44,
            bg=C_SIDEBAR, highlightthickness=0, cursor="hand2")
        self._sidebar_connect_cv.pack(pady=(0, 14))
        self._draw_connect_btn(connected=False)
        self._sidebar_connect_cv.bind("<Button-1>", lambda e: self._toggle_bot())

    def _make_sidebar_btn(self, tab_id, icon, label):
        cv = tk.Canvas(self._sidebar, width=64, height=54,
                       bg=C_SIDEBAR, highlightthickness=0, cursor="hand2")
        cv.pack(pady=2)
        is_active = (tab_id == self._active_tab)
        bg_col = C_SIDEBAR_SEL if is_active else C_SIDEBAR
        # Fond arrondi
        cv.create_rectangle(3, 3, 61, 51, fill=bg_col, outline="", tags="bg")
        # Icône
        cv.create_text(32, 20, text=icon, font=(_FONT, 16), fill=theme.C_RED if is_active else C_SUB,
                       tags="icon")
        # Libellé complet (au lieu de « RÉG », « CON »…)
        cv.create_text(32, 43, text=label, font=(_FONT, 7, "bold"),
                       fill=theme.C_RED if is_active else C_MUTED, tags="lbl")
        cv.bind("<Button-1>", lambda e, t=tab_id: self._switch_tab(t))
        cv.bind("<Enter>", lambda e, c=cv, t=tab_id: self._sidebar_hover(c, t, True))
        cv.bind("<Leave>", lambda e, c=cv, t=tab_id: self._sidebar_hover(c, t, False))
        self._tab_btns[tab_id] = cv
        self._tab_icon_cvs[tab_id] = (icon, label)

    def _sidebar_hover(self, cv, tab_id, entering):
        if tab_id == self._active_tab:
            return
        col = C_SIDEBAR_SEL if entering else C_SIDEBAR
        try:
            cv.itemconfig("bg", fill=col)
        except Exception:
            pass

    def _draw_connect_btn(self, connected):
        cv = self._sidebar_connect_cv
        col = "#2a6644" if connected else theme.C_RED
        # Cercle PIL lissé
        _draw_smooth_circle(cv, 22, 22, 20, col, C_SIDEBAR)
        # Icône vectorielle PIL centrée optiquement
        try:
            SC  = 6
            SZ  = 44 * SC
            img = Image.new("RGBA", (SZ, SZ), (0, 0, 0, 0))
            d   = ImageDraw.Draw(img)
            cx, cy = SZ // 2, SZ // 2
            if connected:
                # Carré stop centré
                hs = int(SZ * 0.18)
                d.rectangle([cx-hs, cy-hs, cx+hs, cy+hs], fill=(255,255,255,255))
            else:
                # Triangle play centré optiquement (légèrement décalé à droite visuellement)
                r = int(SZ * 0.22)
                pts = [
                    (cx - int(r*0.6), cy - r),
                    (cx - int(r*0.6), cy + r),
                    (cx + int(r*0.95), cy),
                ]
                d.polygon(pts, fill=(255,255,255,255))
            img = img.resize((44, 44), Image.LANCZOS)
            bg_c = tuple(int(C_SIDEBAR.lstrip("#")[i:i+2],16) for i in (0,2,4))+(255,)
            bg  = Image.new("RGBA", (44, 44), bg_c)
            bg.paste(img, mask=img.split()[3])
            photo = ImageTk.PhotoImage(bg)
            cv.create_image(22, 22, anchor="center", image=photo)
            cv._icon_ref = photo
        except Exception:
            icon = "⏹" if connected else "▶"
            cv.create_text(22, 22, text=icon, font=(_FONT, 14, "bold"), fill="white")

    def _build_topbar(self, parent):
        """Barre du haut : titre + statut — CTkLabel pour le lissage."""
        bar = tk.Frame(parent, bg=C_TOPBAR)
        bar.pack(fill="x")

        # Colonne gauche : titre + breadcrumb
        left = tk.Frame(bar, bg=C_TOPBAR)
        left.pack(side="left", fill="y", padx=(18, 0), pady=10)

        self._lbl_page_title = ctk.CTkLabel(
            left, text="Réglages",
            font=(_FONT, 16, "bold"), text_color=C_TEXT, anchor="w")
        self._lbl_page_title.pack(anchor="w")

        self._lbl_page_sub = ctk.CTkLabel(
            left, text="FileScreen  ›  Réglages",
            font=(_FONT, 9), text_color=C_MUTED, anchor="w")
        self._lbl_page_sub.pack(anchor="w", pady=(1, 0))

        # Colonne droite : pastille + statut
        right = tk.Frame(bar, bg=C_TOPBAR)
        right.pack(side="right", padx=18, pady=0)

        dot_row = tk.Frame(right, bg=C_TOPBAR)
        dot_row.pack(anchor="e", expand=True, pady=18)

        self._status_dot = tk.Canvas(dot_row, width=8, height=8,
                                      bg=C_TOPBAR, highlightthickness=0)
        self._status_dot.pack(side="left", pady=2)
        _draw_smooth_circle(self._status_dot, 4, 4, 3, C_MUTED, C_TOPBAR)

        self._lbl_status_top = ctk.CTkLabel(
            dot_row, text="  Déconnecté",
            font=(_FONT, 10), text_color=C_MUTED)
        self._lbl_status_top.pack(side="left")

        # Ne pas déranger (temps restant) + bouton panique, toujours visibles
        ctk.CTkButton(right, text="⛔", width=34, height=28, fg_color="#7f1d1d", hover_color="#b91c1c",
                      corner_radius=8, font=(_FONT, 12), command=self._do_panic
                      ).pack(side="right", padx=(10, 0))
        self._lbl_dnd_top = ctk.CTkLabel(right, text="", font=(_FONT, 10, "bold"), text_color=theme.C_RED)
        self._lbl_dnd_top.pack(side="right", padx=(8, 0))

        # Ligne de séparation bas
        tk.Frame(parent, bg=C_BORD, height=1).pack(fill="x")

    def _build_content(self, parent):
        self._content = ctk.CTkScrollableFrame(
            parent, fg_color=C_BG, border_width=0,
            scrollbar_button_color=C_BORD,
            scrollbar_button_hover_color=C_SUB)
        self._content.pack(fill="both", expand=True)

        def _on_mousewheel(event):
            canvas = getattr(self._content, "_parent_canvas", None)
            if canvas is None:
                for child in self._content.winfo_children():
                    if isinstance(child, tk.Canvas):
                        canvas = child; break
            if canvas:
                canvas.yview_scroll(int(-1*(event.delta/120)) * 16, "units")   # x2 (v2.7.1)
        self.bind_all("<MouseWheel>", _on_mousewheel)
        # Premier lancement (pas de token) : onglet Connexion ; sinon les GIF
        self._switch_tab("GIF" if self.config_data.get("token", "").strip() else "Connexion")

    # ── Navigation ────────────────────────────────────────────────────
    def _switch_tab(self, name):
        self._active_tab = name
        self._section_lines = []
        if not hasattr(self, "_value_labels"):
            self._value_labels = []
        else:
            self._value_labels.clear()

        # Mettre à jour la sidebar
        if hasattr(self, "_tab_btns"):
            for tab_id, cv in self._tab_btns.items():
                try:
                    if not cv.winfo_exists(): continue
                    is_act = (tab_id == name)
                    cv.itemconfig("bg",   fill=C_SIDEBAR_SEL if is_act else C_SIDEBAR)
                    cv.itemconfig("icon", fill=theme.C_RED if is_act else C_SUB)
                    cv.itemconfig("lbl",  fill=theme.C_RED if is_act else C_MUTED)
                except Exception:
                    pass

        # Topbar
        if hasattr(self, "_lbl_page_title"):
            try:
                self._lbl_page_title.configure(text=name)
                self._lbl_page_sub.configure(text=f"FileScreen  ›  {name}")
            except Exception:
                pass

        for w in self._content.winfo_children():
            w.destroy()
        {"GIF":        self._tab_gif,
         "Réglages":   self._tab_reglages,
         "Connexion":  self._tab_connexion,
         "Contrôle":   self._tab_controle,
         "Commandes":  self._tab_commandes,
         "Historique": self._tab_historique}[name]()

    # ── Composants de base ────────────────────────────────────────────
    def _section(self, label):
        row = tk.Frame(self._content, bg=C_BG)
        row.pack(fill="x", padx=20, pady=(18, 5))
        line = tk.Frame(row, bg=theme.C_RED, width=3, height=13)
        line.pack(side="left", padx=(0, 8))
        if not hasattr(self, "_section_lines"):
            self._section_lines = []
        self._section_lines.append(line)
        tk.Label(row, text=label, font=(_FONT, 9, "bold"),
                 fg=C_SUB, bg=C_BG).pack(side="left", anchor="w")

    def _card(self, parent=None, pady=4):
        p = parent or self._content
        f = ctk.CTkFrame(p, fg_color=C_CARD, corner_radius=14,
                         border_width=1, border_color=C_BORD)
        f.pack(fill="x", padx=16, pady=pady)
        return f

    def _divider(self, parent):
        tk.Frame(parent, bg=C_BORD, height=1).pack(fill="x", padx=16)

    def _row(self, parent, label, sublabel=None):
        row = tk.Frame(parent, bg=C_CARD)
        row.pack(fill="x", padx=18, pady=(12, 2 if sublabel else 12))
        lf = tk.Frame(row, bg=C_CARD)
        lf.pack(side="left")
        tk.Label(lf, text=label, font=(_FONT, 12), fg=C_TEXT, bg=C_CARD).pack(anchor="w")
        if sublabel:
            tk.Label(lf, text=sublabel, font=(_FONT, 9), fg=C_MUTED, bg=C_CARD).pack(anchor="w", pady=(1, 6))
        return row

    def _slider_row(self, parent, label, from_, to, initial, fmt, sublabel=None, on_change=None):
        row = self._row(parent, label, sublabel)
        lbl = ctk.CTkLabel(row, text=fmt(initial), font=(_FONT, 12, "bold"),
                           text_color=theme.C_RED, width=42)
        lbl.pack(side="right", padx=(0, 4))
        def _sl_cmd(v, l=lbl, f=fmt):
            l.configure(text=f(int(v)))
            if on_change: on_change()
        sl = ctk.CTkSlider(row, from_=from_, to=to, width=130,
                           button_color=theme.C_RED, button_hover_color=theme.C_RED_H,
                           progress_color=theme.C_RED, command=_sl_cmd)
        sl.set(initial)
        sl.pack(side="right", padx=8)
        if not hasattr(self, "_value_labels") or self._value_labels is None:
            self._value_labels = []
        self._value_labels.append(lbl)
        return sl

    def _switch_row(self, parent, label, initial, sublabel=None, on_change=None):
        row = self._row(parent, label, sublabel)
        sw = ctk.CTkSwitch(row, text="", width=46,
                           button_color=theme.C_RED, button_hover_color=theme.C_RED_H,
                           progress_color=theme.C_RED,
                           command=on_change if on_change else lambda: None)
        if initial:
            sw.select()
        sw.pack(side="right", padx=14)
        return sw

    # ═════════════════════════════════════════════════════
    #  ONGLET CONTRÔLE : panique, ne pas déranger, file d'attente, accès
    # ═════════════════════════════════════════════════════
    def _small_btn(self, parent, text, cmd, width=None, danger=False):
        return ctk.CTkButton(parent, text=text, command=cmd, height=30,
                             width=width or max(60, 9 * len(text) + 20),
                             fg_color="#7f1d1d" if danger else C_CARD2,
                             hover_color="#991b1b" if danger else C_BORD,
                             corner_radius=8, font=(_FONT, 11))

    # ── Notifications « toast » ───────────────────────────────────────
    def _toast(self, text, error=False, ms=2600):
        try:
            old = getattr(self, "_toast_w", None)
            if old is not None and old.winfo_exists():
                old.destroy()
            parent = getattr(self, "_right_area", self)
            t = ctk.CTkLabel(parent, text=f"  {text}  ", height=36, corner_radius=12,
                             fg_color="#7f1d1d" if error else C_CARD2,
                             text_color="white" if error else C_TEXT,
                             font=(_FONT, 12, "bold"))
            t.place(relx=0.5, rely=1.0, y=-18, anchor="s")
            t.lift()
            self._toast_w = t
            self.after(ms, lambda: t.winfo_exists() and t.destroy())
        except Exception as e:
            log(f"[TOAST] {e}")
