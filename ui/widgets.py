"""Widgets de dessin partagés par l'interface."""


# ── Cercle lissé (antialiasing via PIL ou multi-passes tkinter) ────────────
def _draw_smooth_circle(cv, x, y, r, fill, bg, outline_color=None, outline_width=0,
                        check=False, font=None):
    """
    Dessine un cercle lissé sur un tk.Canvas.
    Utilise PIL/ImageTk si disponible pour un vrai antialiasing,
    sinon fallback multi-passes tkinter.
    cv     : tk.Canvas cible
    x, y   : centre du cercle
    r      : rayon
    fill   : couleur de remplissage (#rrggbb)
    bg     : couleur de fond du canvas (#rrggbb)
    outline_color : couleur du bord sélection (None = pas de bord)
    outline_width : épaisseur du bord
    check  : afficher un ✓ au centre
    font   : tuple de police pour le ✓
    """
    cv.delete("all")
    # ── Tentative PIL (meilleur résultat) ───────────────────────────────────
    try:
        from PIL import Image as _PILImage, ImageDraw as _PILDraw, ImageTk as _PILTk
        size   = r * 2 + 4          # petit padding pour le bord
        scale  = 4                  # supersampling ×4
        img    = _PILImage.new("RGBA", (size * scale, size * scale), (0, 0, 0, 0))
        draw   = _PILDraw.Draw(img)
        pad    = 2 * scale
        if outline_color and outline_width:
            ow = outline_width * scale
            draw.ellipse([pad - ow, pad - ow,
                          size * scale - pad + ow, size * scale - pad + ow],
                         fill=outline_color, outline=None)
        draw.ellipse([pad, pad, size * scale - pad, size * scale - pad],
                     fill=fill, outline=None)
        img = img.resize((size, size), _PILImage.LANCZOS)
        # Composer sur fond bg
        bg_img = _PILImage.new("RGBA", (size, size),
                               tuple(int(bg.lstrip("#")[i:i+2], 16) for i in (0, 2, 4)) + (255,))
        bg_img.paste(img, mask=img.split()[3])
        photo = _PILTk.PhotoImage(bg_img)
        cv.create_image(size // 2, size // 2, image=photo, anchor="center")
        cv._photo_ref = photo   # éviter le garbage collect
        if check:
            # Coche vectorielle PIL antialiasée
            sc = scale * 2  # supersampling supplémentaire pour la coche
            ck = _PILImage.new("RGBA", (size * sc, size * sc), (0, 0, 0, 0))
            ckd = _PILDraw.Draw(ck)
            cx, cy = size * sc // 2, size * sc // 2
            t = max(2, int(r * sc * 0.13))  # épaisseur trait
            # Points de la coche (relatifs au centre, échelle sc)
            s = int(r * sc * 0.45)
            p1 = (cx - s,        cy)
            p2 = (cx - s//4,     cy + s*2//3)
            p3 = (cx + s,        cy - s*2//3)
            ckd.line([p1, p2], fill=(255,255,255,255), width=t)
            ckd.line([p2, p3], fill=(255,255,255,255), width=t)
            ck = ck.resize((size, size), _PILImage.LANCZOS)
            bg_img.paste(ck, mask=ck.split()[3])
            photo = _PILTk.PhotoImage(bg_img)
            cv.create_image(size // 2, size // 2, image=photo, anchor="center")
            cv._photo_ref = photo
        return
    except Exception:
        pass
    # ── Fallback : multi-passes tkinter ─────────────────────────────────────
    def _hex_lerp(c1, c2, t):
        r1,g1,b1 = int(c1[1:3],16), int(c1[3:5],16), int(c1[5:7],16)
        r2,g2,b2 = int(c2[1:3],16), int(c2[3:5],16), int(c2[5:7],16)
        return "#{:02x}{:02x}{:02x}".format(
            int(r1+(r2-r1)*t), int(g1+(g2-g1)*t), int(b1+(b2-b1)*t))
    if outline_color and outline_width:
        cv.create_oval(x-r-outline_width, y-r-outline_width,
                       x+r+outline_width, y+r+outline_width,
                       fill=outline_color, outline="")
    # Cercle principal avec bord fondu sur 2 px
    cv.create_oval(x-r,   y-r,   x+r,   y+r,   fill=fill, outline="")
    cv.create_oval(x-r+1, y-r+1, x+r-1, y+r-1, fill=fill, outline="")
    # Anneau de fondu bord extérieur (1 px)
    fade = _hex_lerp(fill, bg, 0.5)
    cv.create_oval(x-r, y-r, x+r, y+r, fill="", outline=fade, width=1)
    if check:
        # Fallback : coche tkinter (moins belle mais acceptable)
        cv.create_line(x-r//3, y, x-r//8, y+r//3, fill="white", width=2, capstyle="round")
        cv.create_line(x-r//8, y+r//3, x+r//2, y-r//3, fill="white", width=2, capstyle="round")
