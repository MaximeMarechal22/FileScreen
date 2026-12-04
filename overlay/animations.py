"""Animations d'entrée et effets de déplacement des overlays."""

import random
import math
import ctypes
import time

from config import log
from libs import Image, ImageTk


# ══════════════════════════════════════════════════════════════════════════════
#  ANIMATIONS D'ENTRÉE
#  Chaque fonction reçoit (win, cv, img_id, x_final, y_final, cw, ch)
#  et anime la fenêtre/canvas jusqu'à la position finale.
# ══════════════════════════════════════════════════════════════════════════════

def _anim_fondu(win, cv, img_id, x_final, y_final, cw, ch, on_done=None):
    """Apparition en fondu via transparence fenêtre."""
    alpha = [0.0]
    win.attributes("-alpha", 0.0)
    win.geometry(f"{cw}x{ch}+{x_final}+{y_final}")
    def _step():
        if not win.winfo_exists(): return
        alpha[0] = min(1.0, alpha[0] + 0.07)
        win.attributes("-alpha", alpha[0])
        if alpha[0] < 1.0:
            win.after(20, _step)
        elif on_done:
            on_done()
    win.after(20, _step)

def _anim_zoom(win, cv, img_id, x_final, y_final, cw, ch, on_done=None):
    """Zoom depuis le centre : scale 0 -> 1."""
    scale = [0.05]
    cx = x_final + cw // 2
    cy = y_final + ch // 2
    def _step():
        if not win.winfo_exists(): return
        s = scale[0]
        w_ = max(1, int(cw * s)); h_ = max(1, int(ch * s))
        x_ = cx - w_ // 2;       y_ = cy - h_ // 2
        win.geometry(f"{w_}x{h_}+{x_}+{y_}")
        scale[0] = min(1.0, scale[0] + 0.08)
        if scale[0] < 1.0:
            win.after(16, _step)
        else:
            win.geometry(f"{cw}x{ch}+{x_final}+{y_final}")
            if on_done: on_done()
    win.geometry(f"1x1+{cx}+{cy}")
    win.after(16, _step)

def _anim_chute(win, cv, img_id, x_final, y_final, cw, ch, on_done=None):
    """Tombe du haut de l'écran avec rebond."""
    y_start = -ch
    y = [float(y_start)]
    vy = [0.0]
    GRAVITY = 18.0; BOUNCE = 0.38; FLOOR = float(y_final)
    bounces = [0]; MAX_BOUNCES = 6  # garde-fou : max 6 rebonds puis on pose
    def _step():
        if not win.winfo_exists(): return
        vy[0] += GRAVITY
        y[0]  += vy[0]
        if y[0] >= FLOOR:
            y[0] = FLOOR
            vy[0] = -abs(vy[0]) * BOUNCE
            bounces[0] += 1
            if abs(vy[0]) < 4 or bounces[0] >= MAX_BOUNCES:
                win.geometry(f"{cw}x{ch}+{x_final}+{y_final}")
                if on_done: on_done()
                return
        win.geometry(f"{cw}x{ch}+{x_final}+{int(y[0])}")
        win.after(16, _step)
    win.geometry(f"{cw}x{ch}+{x_final}+{y_start}")
    win.after(16, _step)

def _anim_spin(win, cv, img_id, x_final, y_final, cw, ch, base_img, on_done=None):
    """Rotation de 0° à 360° en zoomant depuis 0. Fenêtre invisible jusqu'à la 1ère frame."""
    angle = [0.0]; scale = [0.0]
    win.attributes("-alpha", 0.0)   # invisible jusqu'à la 1ère frame rendue
    def _step():
        if not win.winfo_exists(): return
        angle[0] += 18.0; scale[0] = min(1.0, scale[0] + 0.06)
        try:
            rotated = base_img.rotate(-angle[0], expand=True, resample=Image.BICUBIC)
            s = scale[0]
            new_w = max(1, int(rotated.width * s))
            new_h = max(1, int(rotated.height * s))
            resized = rotated.resize((new_w, new_h), Image.LANCZOS)
            photo = ImageTk.PhotoImage(resized)
            cx_ = x_final + cw // 2; cy_ = y_final + ch // 2
            win.geometry(f"{new_w}x{new_h}+{cx_ - new_w//2}+{cy_ - new_h//2}")
            cv.config(width=new_w, height=new_h)
            cv.itemconfig(img_id, image=photo)
            cv._spin_photo = photo
            win.attributes("-alpha", 1.0)   # visible dès la 1ère frame
        except Exception: pass
        if angle[0] < 360.0:
            win.after(16, _step)
        else:
            win.geometry(f"{cw}x{ch}+{x_final}+{y_final}")
            cv.config(width=cw, height=ch)
            if on_done: on_done()
    win.geometry(f"1x1+{x_final + cw//2}+{y_final + ch//2}")
    win.after(16, _step)

def _anim_glitch(win, cv, img_id, x_final, y_final, cw, ch, base_img, on_done=None):
    """Distorsion RGB : décalage canal rouge/bleu aléatoire."""
    win.geometry(f"{cw}x{ch}+{x_final}+{y_final}")
    frames = [0]
    MAX_FRAMES = 14
    def _step():
        if not win.winfo_exists(): return
        intensity = max(1, int(20 * (1 - frames[0] / MAX_FRAMES)))
        try:
            r, g, b = base_img.convert("RGB").split()
            dx = random.randint(-intensity, intensity)
            dy = random.randint(-intensity, intensity)
            r2 = Image.new("L", base_img.size, 0)
            r2.paste(r, (dx, dy))
            b2 = Image.new("L", base_img.size, 0)
            b2.paste(b, (-dx, -dy))
            merged = Image.merge("RGB", (r2, g, b2))
            photo = ImageTk.PhotoImage(merged)
            cv.itemconfig(img_id, image=photo)
            cv._glitch_photo = photo
        except Exception: pass
        frames[0] += 1
        if frames[0] < MAX_FRAMES:
            win.after(40, _step)
        elif on_done:
            # restore image propre
            try:
                photo = ImageTk.PhotoImage(base_img.convert("RGB"))
                cv.itemconfig(img_id, image=photo)
                cv._glitch_photo = photo
            except Exception: pass
            on_done()
    win.after(40, _step)

def _anim_tremble(win, cv, img_id, x_final, y_final, cw, ch, on_done=None):
    """Tremblement intense pendant ~1.5s."""
    end_time = time.time() + 1.5
    def _step():
        if not win.winfo_exists(): return
        if time.time() < end_time:
            ox = random.randint(-12, 12)
            oy = random.randint(-12, 12)
            win.geometry(f"{cw}x{ch}+{x_final+ox}+{y_final+oy}")
            win.after(30, _step)
        else:
            win.geometry(f"{cw}x{ch}+{x_final}+{y_final}")
            if on_done: on_done()
    win.geometry(f"{cw}x{ch}+{x_final}+{y_final}")
    win.after(30, _step)

def _monitor_rects():
    """Rectangles (gauche, haut, droite, bas) de chaque écran, en pixels Tk."""
    rects = []
    try:
        from ctypes import wintypes
        proto = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC,
                                   ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)
        def _cb(_h, _dc, r, _lp):
            rc = r.contents
            rects.append((rc.left, rc.top, rc.right, rc.bottom))
            return True
        cb = proto(_cb)
        ctypes.windll.user32.EnumDisplayMonitors(None, None, cb, 0)
    except Exception as e:
        log(f"[ECRAN] Liste des écrans indisponible : {e}")
    return rects

def _effect_area(mods, config, sw, sh):
    """Zone (x, y, largeur, hauteur) parcourue par yeet / bounce / boomerang.
    #1ecran -> écran principal ; #2ecrans -> tous les écrans ; sinon le réglage
    « effects_all_screens » de CELUI QUI REÇOIT (activé par défaut)."""
    mods = set(mods or ())
    primary = (0, 0, sw, sh)
    if "1ecran" in mods:
        return primary
    if "2ecrans" not in mods and not (config or {}).get("effects_all_screens", True):
        return primary
    rects = _monitor_rects()
    if len(rects) < 2:
        return primary
    left  = min(r[0] for r in rects); right  = max(r[2] for r in rects)
    top   = max(r[1] for r in rects); bottom = min(r[3] for r in rects)
    if bottom - top < 300:   # écrans très décalés : bande commune trop fine
        top = min(r[1] for r in rects); bottom = max(r[3] for r in rects)
    return (left, top, right - left, bottom - top)

def _geo(win, cw, ch, x, y):
    win.geometry(f"{cw}x{ch}+{int(x)}+{int(y)}")   # x/y négatifs (écran à gauche) acceptés

def _anim_yeet(win, cv, img_id, x_final, y_final, cw, ch, sw, sh, on_done=None, area=None):
    """Traverse la zone (un ou tous les écrans) en diagonale, de gauche à droite."""
    ax, ay, aw, ah = area or (0, 0, sw, sh)
    y_lo, y_hi = ay + 50, max(ay + 51, ay + ah - ch - 50)
    x = [float(ax - cw)]
    y = [float(random.randint(int(y_lo), int(y_hi)))]
    speed = (sw + cw) / 22.0                       # même vitesse qu'avant, par image
    total = max(22, int(-(-(aw + cw) // speed)))   # plus d'étapes s'il y a 2 écrans
    vx = (aw + cw) / total
    vy = (random.randint(int(y_lo), int(y_hi)) - y[0]) / total
    step_n = [0]
    def _step():
        if not win.winfo_exists():
            if on_done:
                try: on_done()
                except Exception: pass
            return
        x[0] += vx; y[0] += vy; step_n[0] += 1
        _geo(win, cw, ch, x[0], y[0])
        if step_n[0] < total:
            win.after(16, _step)
        else:
            try: win.destroy()
            except Exception: pass
            if on_done:
                try: on_done()
                except Exception: pass
    _geo(win, cw, ch, x[0], y[0])
    win.after(16, _step)

def _anim_bounce(win, cw, ch, x0, y0, area, sw):
    """Rebondit sur les bords de la zone (façon logo DVD) tant que l'overlay est là."""
    ax, ay, aw, ah = area
    max_x = ax + max(0, aw - cw); max_y = ay + max(0, ah - ch)
    sp = max(4.0, sw / 280.0)
    st = {"x": float(min(max(x0, ax), max_x)), "y": float(min(max(y0, ay), max_y)),
          "vx": sp * random.choice((-1, 1)), "vy": sp * 0.8 * random.choice((-1, 1))}
    def _step():
        if not win.winfo_exists(): return
        st["x"] += st["vx"]; st["y"] += st["vy"]
        if st["x"] <= ax or st["x"] >= max_x:
            st["vx"] = -st["vx"]; st["x"] = min(max(st["x"], ax), max_x)
        if st["y"] <= ay or st["y"] >= max_y:
            st["vy"] = -st["vy"]; st["y"] = min(max(st["y"], ay), max_y)
        _geo(win, cw, ch, st["x"], st["y"])
        win.after(16, _step)
    win.after(16, _step)

def _anim_saute(win, cw, ch, x0, y0):
    """Sautille sur place tant que l'overlay est là."""
    h = max(20, min(110, y0 - 10 if y0 > 30 else 60))
    t0 = time.time()
    def _step():
        if not win.winfo_exists(): return
        ph = ((time.time() - t0) / 0.55) % 1.0
        _geo(win, cw, ch, x0, y0 - h * 4 * ph * (1 - ph))   # parabole
        win.after(16, _step)
    win.after(16, _step)

def _anim_orbite(win, cw, ch, x0, y0, sw, sh):
    """Tourne en rond autour de sa position tant que l'overlay est là."""
    r = max(40, min(160, x0 + 0, sw - x0 - cw, y0, sh - y0 - ch, 160))
    t0 = time.time()
    def _step():
        if not win.winfo_exists(): return
        a = (time.time() - t0) * 2 * math.pi / 2.4
        _geo(win, cw, ch, x0 + r * math.cos(a) - r, y0 + r * math.sin(a))
        win.after(16, _step)
    win.after(16, _step)

def _anim_boomerang(win, cw, ch, x0, y0, area, on_done=None):
    """File jusqu'au bord droit de la zone puis revient à sa place."""
    ax, ay, aw, ah = area
    far = ax + aw - cw // 3
    dur = 1.1 + 0.4 * (aw / 1920.0)
    t0 = time.time()
    def _step():
        if not win.winfo_exists(): return
        t = min(1.0, (time.time() - t0) / dur)
        k = math.sin(math.pi * t)
        _geo(win, cw, ch, x0 + (far - x0) * k, y0 - 90 * math.sin(2 * math.pi * t))
        if t < 1.0:
            win.after(16, _step)
        else:
            _geo(win, cw, ch, x0, y0)
            if on_done: on_done()
    _geo(win, cw, ch, x0, y0)
    win.after(16, _step)
