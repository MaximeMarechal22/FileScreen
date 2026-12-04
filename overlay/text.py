"""Géométrie, texte/emoji, polices et légende des overlays."""

import os
import random
from functools import lru_cache

from libs import ImageFont


# ── helpers géométrie ──────────────────────────────────────────────────────
def _compute_position(config, sw, sh, W, H):
    mg = 30
    pos = config.get("position", "haut")
    if config.get("random_position", False):
        return (random.randint(mg, max(mg, sw-W-mg)),
                random.randint(mg, max(mg, sh-H-mg)))
    px = {
        "haut gauche": (mg, mg), "haut": ((sw-W)//2, mg),
        "haut droite": (sw-W-mg, mg), "bas gauche": (mg, sh-H-mg),
        "centre": ((sw-W)//2, (sh-H)//2), "bas droite": (sw-W-mg, sh-H-mg),
    }
    return px.get(pos, ((sw-W)//2, mg))

def _is_emoji_char(char):
    """Retourne True si le caractère est un emoji ou un caractère lié aux emojis."""
    cp = ord(char)
    return (
        0x1F000 <= cp <= 0x1FFFF or   # Emoji principaux (😀🎉🔥…)
        0x2600  <= cp <= 0x27BF or    # Divers symboles (☀✈➿…)
        0x2300  <= cp <= 0x23FF or    # Symboles techniques (⌚⏿…)
        0x2B00  <= cp <= 0x2BFF or    # Flèches et autres
        0xFE00  <= cp <= 0xFE0F or    # Sélecteurs de variation VS1-VS16
        cp == 0x200D or               # Zero Width Joiner (séquences ZWJ)
        0x1F1E0 <= cp <= 0x1F1FF or   # Indicateurs régionaux (drapeaux 🇫🇷)
        0x1F900 <= cp <= 0x1F9FF or   # Emoji supplémentaires
        0x1FA00 <= cp <= 0x1FAFF      # Symboles et pictogrammes étendus
    )


def _split_text_emoji(text):
    """
    Découpe `text` en alternance de segments texte normal / emojis.
    Retourne une liste de tuples (segment: str, is_emoji: bool).
    Les modificateurs ZWJ/VS sont absorbés dans le segment emoji précédent.
    """
    if not text:
        return []
    segments = []
    cur = ""
    cur_is_emoji = None
    for ch in text:
        cp = ord(ch)
        # Absorber ZWJ et sélecteurs de variation dans le segment emoji en cours
        if cur_is_emoji and (cp == 0x200D or 0xFE00 <= cp <= 0xFE0F):
            cur += ch
            continue
        # Combining Enclosing Keycap (⃣) : rattacher au caractère précédent → emoji
        if cp == 0x20E3:
            if cur_is_emoji is False and cur:
                cur += ch
                segments.append((cur, True))
                cur = ""
                cur_is_emoji = None
            else:
                cur += ch
            continue
        flag = _is_emoji_char(ch)
        if cur_is_emoji is None:
            cur = ch
            cur_is_emoji = flag
        elif flag == cur_is_emoji:
            cur += ch
        else:
            if cur:
                segments.append((cur, cur_is_emoji))
            cur = ch
            cur_is_emoji = flag
    if cur:
        segments.append((cur, cur_is_emoji))
    return segments


def _measure_mixed_line(line, font_text, font_emoji, font_size, draw):
    """Mesure la largeur totale d'une ligne mixte texte+emojis."""
    segments = _split_text_emoji(line)
    total = 0
    for seg, is_emoji in segments:
        fnt = font_emoji if is_emoji else font_text
        try:
            total += draw.textbbox((0, 0), seg, font=fnt)[2]
        except Exception:
            total += len(seg) * int(font_size * (0.9 if is_emoji else 0.6))
    return total


def _wrap_text(text, max_w, font, draw, font_size):
    """
    Découpe le texte en lignes en tenant compte des emojis.
    Utilise la font emoji pour la mesure des segments emoji.
    """
    if not text:
        return []
    # Police emoji au même corps que la police texte
    try:
        font_emoji = _load_emoji_font(font_size)
    except Exception:
        font_emoji = font

    words = text.split()
    lines = []
    cur = ""
    for w in words:
        test = (cur + " " + w).strip()
        tw = _measure_mixed_line(test, font, font_emoji, font_size, draw)
        if tw <= max_w - 20:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _draw_caption(draw, lines, font, font_size, img_w, img_h, bar_h):
    """
    Dessine les lignes de texte (avec emojis) en bas de l'image.
    Les emojis sont rendus avec la font emoji couleur (Segoe UI Emoji).
    Chaque segment est dessiné séquentiellement sur la même ligne.
    """
    LH = font_size + 6
    total_h = len(lines) * LH
    ty = max(4, img_h - total_h - 10 - bar_h)
    stroke = max(1, font_size // 10)

    try:
        font_emoji = _load_emoji_font(font_size)
    except Exception:
        font_emoji = font

    for line in lines:
        if not line:
            continue
        # Mesure totale de la ligne pour centrage
        line_w = _measure_mixed_line(line, font, font_emoji, font_size, draw)
        tx = max(0, (img_w - line_w) // 2)
        segments = _split_text_emoji(line)
        # Passe 1 : contour noir (stroke) sur les segments texte uniquement
        # (les emojis couleur n'ont pas besoin de contour)
        x_cur = tx
        for seg, is_emoji in segments:
            fnt = font_emoji if is_emoji else font
            try:
                seg_w = draw.textbbox((0, 0), seg, font=fnt)[2]
            except Exception:
                seg_w = len(seg) * int(font_size * (0.9 if is_emoji else 0.6))
            if not is_emoji:
                for ox in range(-stroke, stroke + 1):
                    for oy in range(-stroke, stroke + 1):
                        if ox == oy == 0:
                            continue
                        draw.text((x_cur + ox, ty + oy), seg, font=fnt, fill=(0, 0, 0))
            x_cur += seg_w
        # Passe 2 : texte en blanc + emojis en couleur
        x_cur = tx
        for seg, is_emoji in segments:
            fnt = font_emoji if is_emoji else font
            try:
                seg_w = draw.textbbox((0, 0), seg, font=fnt)[2]
            except Exception:
                seg_w = len(seg) * int(font_size * (0.9 if is_emoji else 0.6))
            draw.text((x_cur, ty), seg, font=fnt, fill=(255, 255, 255))
            x_cur += seg_w
        ty += LH

def _find_font_path(candidates):
    """Helper : cherche le premier fichier de police trouvé parmi une liste de noms."""
    win_dirs = [
        os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts"),
    ]
    for fname in candidates:
        try: return ImageFont.truetype(fname, 1)  # dummy size — juste pour tester la présence
        except: pass
        for d in win_dirs:
            fp = os.path.join(d, fname)
            if os.path.exists(fp):
                return fp  # chemin absolu validé
    return None

@lru_cache(maxsize=8)
def _load_font(size):
    # Cherche Impact (style mème) puis fallbacks
    candidates = ["impact.ttf", "Impact.ttf", "arialbd.ttf", "Arial Bold.ttf",
                  "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"]
    win_dirs = [
        os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts"),
    ]
    for fname in candidates:
        try: return ImageFont.truetype(fname, size)
        except: pass
        for d in win_dirs:
            fp = os.path.join(d, fname)
            try: return ImageFont.truetype(fp, size)
            except: pass
    return ImageFont.load_default()

@lru_cache(maxsize=8)
def _load_emoji_font(size):
    """Font avec support emoji couleur (Segoe UI Emoji sur Windows)."""
    candidates = ["seguiemj.ttf", "seguisym.ttf", "NotoColorEmoji.ttf",
                  "NotoEmoji-Regular.ttf", "TwitterColorEmoji.ttf", "arialbd.ttf"]
    win_dirs = [
        os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts"),
    ]
    for fname in candidates:
        try: return ImageFont.truetype(fname, size)
        except: pass
        for d in win_dirs:
            fp = os.path.join(d, fname)
            try: return ImageFont.truetype(fp, size)
            except: pass
    return _load_font(size)
