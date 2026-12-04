"""Écran de démarrage (splash) puis lancement de l'application une fois les bibliothèques lourdes chargées."""

import tkinter as tk
import sys as _sys

import libs
import theme
from overlay import overlay_queue
from ui.logo import _LOGO_SPLASH_B64


def run_splash(cfg_early):
    # ── Splash redesigné dans la même DA que l'app ─────────────────────────
    _SW_W, _SW_H = 360, 200
    _TRANS_COL = "#010101"   # couleur utilisée comme transparente pour les coins
    splash = tk.Tk()
    splash.title("FileScreen_Splash")
    splash.resizable(False, False)
    splash.overrideredirect(True)
    splash.configure(bg=_TRANS_COL)
    _scr_w = splash.winfo_screenwidth(); _scr_h = splash.winfo_screenheight()
    splash.geometry(f"{_SW_W}x{_SW_H}+{(_scr_w-_SW_W)//2}+{(_scr_h-_SW_H)//2}")
    # Coins transparents via la couleur magique (Windows & macOS)
    try:
        splash.wm_attributes("-transparentcolor", _TRANS_COL)
    except Exception:
        pass

    # Canvas principal — fond = couleur transparente pour que les coins disparaissent
    _sp_cv = tk.Canvas(splash, width=_SW_W, height=_SW_H,
                       bg=_TRANS_COL, highlightthickness=0)
    _sp_cv.place(x=0, y=0)

    def _splash_rrect(cv, x0, y0, x1, y1, r, fill="", outline=""):
        """Dessine un rectangle arrondi sur le canvas."""
        arc_kw  = dict(fill=fill, outline=outline, style="pieslice")
        rect_kw = dict(fill=fill, outline="")
        cv.create_arc(x0,      y0,      x0+2*r, y0+2*r, start=90,  extent=90, **arc_kw)
        cv.create_arc(x1-2*r,  y0,      x1,     y0+2*r, start=0,   extent=90, **arc_kw)
        cv.create_arc(x0,      y1-2*r,  x0+2*r, y1,     start=180, extent=90, **arc_kw)
        cv.create_arc(x1-2*r,  y1-2*r,  x1,     y1,     start=270, extent=90, **arc_kw)
        cv.create_rectangle(x0+r, y0,   x1-r, y1,   **rect_kw)
        cv.create_rectangle(x0,   y0+r, x1,   y1-r, **rect_kw)

    # Fond
    _sp_cv.delete("all")
    _splash_rrect(_sp_cv, 0, 0, _SW_W, _SW_H, 16, fill="#0f0f1a", outline="")

    # Layout vertical centré : logo / titre / dots
    import base64 as _splash_b64
    _sp_font = "Segoe UI" if _sys.platform == "win32" else ("SF Pro Display" if _sys.platform == "darwin" else "Ubuntu")

    _LOGO_H  = 56
    _GAP_LT  = 14   # logo → titre
    _TITLE_H = 28
    _GAP_TD  = 16   # titre → dots
    _DOT_H   = 8
    _BLOCK_H = _LOGO_H + _GAP_LT + _TITLE_H + _GAP_TD + _DOT_H
    _TOP     = (_SW_H - _BLOCK_H) // 2

    try:
        _logo_data = _splash_b64.b64decode(_LOGO_SPLASH_B64)
        _logo_pil  = tk.PhotoImage(data=_splash_b64.b64encode(_logo_data).decode())
        _lw = _logo_pil.width(); _lh = _logo_pil.height()
        _scale = max(1, _lw // 56)
        if _scale > 1:
            _logo_pil = _logo_pil.subsample(_scale, _scale)
        _lw2 = _logo_pil.width(); _lh2 = _logo_pil.height()
        _LOGO_H  = _lh2
        _BLOCK_H = _LOGO_H + _GAP_LT + _TITLE_H + _GAP_TD + _DOT_H
        _TOP     = (_SW_H - _BLOCK_H) // 2
        # Logo centré horizontalement
        _sp_cv.create_image(_SW_W//2, _TOP + _lh2//2, anchor="center", image=_logo_pil)
        _sp_cv._logo_ref = _logo_pil
    except Exception:
        _logo_pil = None

    # Titre centré sous le logo
    _title_y = _TOP + _LOGO_H + _GAP_LT + _TITLE_H//2
    _sp_cv.create_text(_SW_W//2, _title_y,
                       text="FileScreen",
                       font=(_sp_font, 22, "bold"),
                       fill="#eeeef5",
                       anchor="center")

    # Dots centrés en bas du bloc — rendus en PIL pour antialiasing
    _DOT_R   = 5       # rayon dot
    _DOT_GAP = 14      # espacement centre à centre
    _DOT_Y   = _TOP + _BLOCK_H - _DOT_H//2   # centre Y des dots
    _DOT_BG  = "#0f0f1a"

    def _make_dot(color_hex):
        from PIL import Image as _PI, ImageDraw as _PD, ImageTk as _PT
        SC   = 6
        S    = (_DOT_R * 2 + 2) * SC
        img  = _PI.new("RGBA", (S, S), (0, 0, 0, 0))
        d    = _PD.Draw(img)
        pad  = SC
        d.ellipse([pad, pad, S-pad, S-pad], fill=color_hex)
        img  = img.resize((_DOT_R*2+2, _DOT_R*2+2), _PI.LANCZOS)
        bg_c = tuple(int(_DOT_BG.lstrip("#")[i:i+2], 16) for i in (0,2,4)) + (255,)
        bg   = _PI.new("RGBA", (_DOT_R*2+2, _DOT_R*2+2), bg_c)
        bg.paste(img, mask=img.split()[3])
        return _PT.PhotoImage(bg)

    try:
        _dot_img_on  = _make_dot(theme.C_RED)
        _dot_img_off = _make_dot("#252538")
        _dot_ids = []
        for _di in range(3):
            _cx = _SW_W//2 - _DOT_GAP + _di * _DOT_GAP
            _did = _sp_cv.create_image(_cx, _DOT_Y, anchor="center",
                                       image=_dot_img_off, tags=f"dot{_di}")
            _dot_ids.append(_did)
        _sp_cv._dot_refs = [_dot_img_on, _dot_img_off]
        _use_pil_dots = True
    except Exception:
        _use_pil_dots = False
        _dot_ids = []
        for _di in range(3):
            _dot_ids.append(_sp_cv.create_oval(
                _SW_W//2 - 14 + _di*14, _DOT_Y - _DOT_R,
                _SW_W//2 - 6  + _di*14, _DOT_Y + _DOT_R,
                fill="#252538", outline="", tags=f"dot{_di}"))

    _dot_phase = [0]
    _splash_alive = [True]
    _after_id = [None]

    def _animate_splash():
        if not _splash_alive[0]: return
        try:
            if not splash.winfo_exists(): return
        except Exception:
            return
        _dot_phase[0] = (_dot_phase[0] + 1) % 36
        for _di, _did in enumerate(_dot_ids):
            _active = ((_dot_phase[0] // 12) == _di)
            if _use_pil_dots:
                _sp_cv.itemconfig(_did, image=_dot_img_on if _active else _dot_img_off)
            else:
                _sp_cv.itemconfig(_did, fill=theme.C_RED if _active else "#252538")
        _after_id[0] = splash.after(50, _animate_splash)

    _after_id[0] = splash.after(50, _animate_splash)

    def _check_libs_ready():
        if not libs._LIBS_READY:
            splash.after(30, _check_libs_ready)
            return
        _splash_alive[0] = False
        if _after_id[0] is not None:
            splash.after_cancel(_after_id[0])
        splash.destroy()
        libs.ctk.set_appearance_mode("dark")
        libs.ctk.set_default_color_theme("dark-blue")
        # Accent déjà chargé avant le splash — on le reconfirme pour ctk
        theme._set_accent(cfg_early.get("accent_color", "#e63333"))
        # Les modules qui dépendent des bibliothèques lourdes ne sont importés qu'ici,
        # une fois leur chargement terminé (voir libs.py).
        from ui.app import _build_memedrop_app_class
        from overlay.display import _process_overlay_queue
        from updater.update import schedule_update_checks
        MemedropApp = _build_memedrop_app_class()
        app = MemedropApp()
        overlay_queue._app_root = app
        app.after(200, _process_overlay_queue, app)
        schedule_update_checks(app)  # vérif MàJ 3 s après le démarrage puis toutes les 6 h
        app.mainloop()

    splash.after(30, _check_libs_ready)
    splash.mainloop()
