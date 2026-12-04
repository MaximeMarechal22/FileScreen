"""Couleurs, accent (modifiable à chaud), polices et palettes de l'interface."""

import sys as _sys


# ── couleurs ───────────────────────────────────────────────────────────────
C_BG         = "#0b0b14"
C_CARD       = "#13131f"
C_CARD2      = "#1c1c2e"
C_TOPBAR     = "#10101a"
C_SIDEBAR    = "#0d0d18"
C_SIDEBAR_SEL= "#1a1a2e"
C_GREEN      = "#33cc66"
C_BORD       = "#252538"
C_TEXT       = "#eeeef5"
C_SUB        = "#8888aa"
C_MUTED      = "#40405a"

# Couleur d'accent (rouge par défaut, modifiable)
_ACCENT = "#e63333"

def _set_accent(hex_color: str):
    global _ACCENT, C_RED, C_RED_H
    _ACCENT = hex_color
    C_RED   = hex_color
    C_RED_H = _lighten(hex_color, 0.2)

def _lighten(hex_color: str, factor: float) -> str:
    """Éclaircit une couleur hex d'un facteur 0-1."""
    try:
        h = hex_color.lstrip("#")
        r, g, b = int(h[0:2],16), int(h[2:4],16), int(h[4:6],16)
        r = min(255, int(r + (255-r)*factor))
        g = min(255, int(g + (255-g)*factor))
        b = min(255, int(b + (255-b)*factor))
        return f"#{r:02x}{g:02x}{b:02x}"
    except Exception:
        return hex_color

def _darken(hex_color: str, factor: float) -> str:
    """Assombrit une couleur hex d'un facteur 0-1."""
    try:
        h = hex_color.lstrip("#")
        r, g, b = int(h[0:2],16), int(h[2:4],16), int(h[4:6],16)
        r = max(0, int(r * (1-factor)))
        g = max(0, int(g * (1-factor)))
        b = max(0, int(b * (1-factor)))
        return f"#{r:02x}{g:02x}{b:02x}"
    except Exception:
        return hex_color

# Initialisé avec la valeur par défaut ; sera écrasé au démarrage depuis la config
C_RED   = _ACCENT
C_RED_H = _lighten(_ACCENT, 0.2)

# ── polices UI ─────────────────────────────────────────────────────────────
# Priorité : Segoe UI (Windows) → SF Pro (macOS) → Ubuntu → Arial (fallback)

if _sys.platform == "win32":
    _FONT = "Segoe UI"
elif _sys.platform == "darwin":
    _FONT = "SF Pro Display"
else:
    _FONT = "Ubuntu"

# Familles de polices par usage
F_TITLE  = (_FONT, 20, "bold")   # Titre "FileScreen" dans le header
F_BTN    = (_FONT, 13, "bold")   # Boutons principaux
F_TAB    = (_FONT, 12, "bold")   # Onglets
F_LABEL  = (_FONT, 13)           # Labels de ligne
F_SUB    = (_FONT, 10)           # Sous-labels gris
F_SMALL  = (_FONT, 10)           # Petit texte (statut, version)
F_VAL    = (_FONT, 12, "bold")   # Valeurs numériques (50%, 8s)
F_ENTRY  = (_FONT, 12)           # Champs de saisie
F_SECT   = (_FONT, 10, "bold")   # Titres de section
F_CODE   = ("Cascadia Code" if _sys.platform == "win32" else "Courier New", 12, "bold")
F_CODE_S = ("Cascadia Code" if _sys.platform == "win32" else "Courier New", 11)
F_MONO   = ("Cascadia Code" if _sys.platform == "win32" else "Courier New", 11)
_FONT_MONO = "Cascadia Code" if _sys.platform == "win32" else "Courier New"

# Palette de couleurs prédéfinies
ACCENT_PRESETS = [
    ("#e63333", "Rouge"),
    ("#3b82f6", "Bleu"),
    ("#10b981", "Vert"),
    ("#f59e0b", "Orange"),
    ("#8b5cf6", "Violet"),
    ("#ec4899", "Rose"),
    ("#06b6d4", "Cyan"),
    ("#f97316", "Feu"),
]
