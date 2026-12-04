"""Barre de progression, modificateurs d'image, badge auteur, flou."""

import io
import time

from libs import Image, ImageDraw, ImageTk, _get_session
from overlay.text import _load_font


# ── barre de progression ───────────────────────────────────────────────────
def _animate_bar(win, cv, bar_id, bar_y0, CW, BAR_H, duration_s, sent_timestamp=None, on_done=None):
    """Barre de progression qui se vide sur duration_s secondes puis détruit la fenêtre.
    sent_timestamp est ignoré ici : la durée démarre toujours à partir de l'appel.
    on_done est appelé après destruction de la fenêtre (pour libérer la queue)."""
    interval = 50
    # On ignore sent_timestamp pour les animations : la durée part du moment
    # où l'animation est terminée (i.e. quand _start_bar est appelé).
    remaining_s = float(max(1.0, duration_s))
    deadline = time.time() + remaining_s

    cv.coords(bar_id, 0, bar_y0, CW, bar_y0 + BAR_H)

    def tick():
        if not win.winfo_exists():
            if on_done:
                try: on_done()
                except Exception: pass
            return
        remaining = deadline - time.time()
        frac = max(0.0, remaining / remaining_s)
        cv.coords(bar_id, 0, bar_y0, int(CW * frac), bar_y0 + BAR_H)
        if remaining > 0:
            win.after(interval, tick)
        else:
            cv.coords(bar_id, 0, bar_y0, 0, bar_y0 + BAR_H)
            def _destroy_and_signal():
                if win.winfo_exists():
                    win.destroy()
                if on_done:
                    try: on_done()
                    except Exception: pass
            win.after(100, _destroy_and_signal)

    win.after(interval, tick)


# ══════════════════════════════════════════════════════════════════════════════
#  MODIFICATEURS D'IMAGE
# ══════════════════════════════════════════════════════════════════════════════

def _apply_modifiers(img, modifiers, sw, sh):
    """Applique les modificateurs visuels à un objet PIL Image. Retourne la nouvelle image."""
    if "grand" in modifiers:
        max_w = int(sw * 0.80); max_h = int(sh * 0.80)
        img.thumbnail((max_w, max_h), Image.LANCZOS)
    elif "petit" in modifiers:
        img.thumbnail((180, 180), Image.LANCZOS)
    if "retourne" in modifiers:
        img = img.transpose(Image.FLIP_TOP_BOTTOM)
    if "miroir" in modifiers:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    if "nb" in modifiers:
        img = img.convert("L").convert("RGB")
    return img


def _round_corners(img, radius=18):
    """Applique un masque RGBA avec coins arrondis sur une image PIL (RGBA ou RGB)."""
    img = img.convert("RGBA")
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(mask)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    result = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    result.paste(img, mask=mask)
    return result


def _fetch_avatar_circle(url, size=36):
    """Télécharge l'avatar Discord et retourne une image RGBA circulaire."""
    try:
        sess = _get_session()
        raw = sess.get(url, timeout=5).content
        av = Image.open(io.BytesIO(raw)).convert("RGBA").resize((size, size), Image.LANCZOS)
        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, size - 1, size - 1], fill=255)
        result = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        result.paste(av, mask=mask)
        return result
    except Exception:
        return None


def _build_author_badge(author, avatar_url, width, fs=13):
    """Crée une petite bannière RGBA discrète : avatar rond + pseudo.
    Retourne une image RGBA à coller en bas à gauche de l'overlay."""
    AV_SIZE = 28; PAD = 6; H = AV_SIZE + PAD * 2
    try:
        font_badge = _load_font(fs)
    except Exception:
        font_badge = None

    # Mesure la largeur du texte
    dummy = Image.new("RGB", (1, 1))
    dd = ImageDraw.Draw(dummy)
    try:
        tw = dd.textbbox((0, 0), author, font=font_badge)[2]
    except Exception:
        tw = len(author) * 8
    badge_w = min(width, PAD + AV_SIZE + PAD + tw + PAD)

    badge = Image.new("RGBA", (badge_w, H), (0, 0, 0, 0))
    # Fond semi-transparent arrondi
    bg = Image.new("RGBA", (badge_w, H), (0, 0, 0, 0))
    ImageDraw.Draw(bg).rounded_rectangle([0, 0, badge_w - 1, H - 1], radius=10, fill=(10, 10, 20, 175))
    badge.alpha_composite(bg)

    # Avatar
    av_img = _fetch_avatar_circle(avatar_url, AV_SIZE) if avatar_url else None
    if av_img:
        badge.alpha_composite(av_img, (PAD, PAD))

    # Texte pseudo
    bd = ImageDraw.Draw(badge)
    tx = PAD + AV_SIZE + PAD
    ty = (H - fs) // 2
    # Ombre légère
    bd.text((tx + 1, ty + 1), author, font=font_badge, fill=(0, 0, 0, 160))
    bd.text((tx, ty), author, font=font_badge, fill=(230, 230, 230, 220))
    return badge


def _apply_blur_effect(cv_widget, img_id, base_img, steps=8, interval=60):
    """Commence très flou et s'éclaircit progressivement vers l'image nette."""
    try:
        from PIL import ImageFilter
    except ImportError:
        return
    max_radius = steps * 1.5
    radius = [max_radius]
    def _step():
        if not cv_widget.winfo_exists(): return
        r = max(0.0, radius[0])
        if r > 0:
            blurred = base_img.filter(ImageFilter.GaussianBlur(radius=r))
        else:
            blurred = base_img
        photo = ImageTk.PhotoImage(blurred)
        cv_widget.itemconfig(img_id, image=photo)
        cv_widget._blur_photo = photo
        radius[0] -= 1.5
        if radius[0] > 0:
            cv_widget.after(interval, _step)
        else:
            # Image finale nette
            photo = ImageTk.PhotoImage(base_img)
            cv_widget.itemconfig(img_id, image=photo)
            cv_widget._blur_photo = photo
    # Afficher immédiatement la version floutée avant le premier tick
    try:
        first = base_img.filter(ImageFilter.GaussianBlur(radius=max_radius))
        photo = ImageTk.PhotoImage(first)
        cv_widget.itemconfig(img_id, image=photo)
        cv_widget._blur_photo = photo
    except Exception:
        pass
    cv_widget.after(interval, _step)
