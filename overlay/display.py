"""Préparation et affichage des overlays (classe Overlay)."""

import tkinter as tk
import threading
import os
import io
import queue as _queue
import subprocess
import tempfile
import time
from datetime import datetime

from commands import parse_commands
from config import log
from libs import Image, ImageDraw, ImageTk, _CV2_OK, _FFMPEG_BIN, _FFMPEG_OK, _PYGAME_OK, _get_session, _thread_pool, cv2, pygame
from overlay.animations import _anim_boomerang, _anim_bounce, _anim_chute, _anim_fondu, _anim_glitch, _anim_orbite, _anim_saute, _anim_spin, _anim_tremble, _anim_yeet, _anim_zoom, _effect_area
from overlay.audio import _play_announce_sound
from overlay.effects import _animate_bar, _apply_blur_effect, _apply_modifiers, _build_author_badge, _round_corners
from overlay.history import _push_history
from overlay.media import _GIF_BLUR_S, _GIF_GRAND_MAX_UPSCALE, _GIF_MAX_FRAMES, _GIF_MAX_LOOP_S, _GIF_PIXEL_BUDGET, _NO_WINDOW, _VIDEO_LONG_MAX_S, _VIDEO_MAX_BYTES, _VIDEO_MAX_S, _apply_frame_modifiers, _fetch_media_bytes, _gif_work_pool, _is_animated_image, _iter_image_frames, _iter_video_frames, _resize_frame
from overlay.overlay_queue import _overlay_busy, _overlay_queue, _queue_seq
from overlay.text import _compute_position, _draw_caption, _load_font, _wrap_text
import theme


def _process_overlay_queue(app_root):
    """Consomme la queue un élément à la fois.
    Un nouvel overlay ne démarre que lorsque le précédent a appelé son on_done
    (barre de progression terminée, ou yeet terminé)."""
    if not _overlay_busy.is_set():
        try:
            item = _overlay_queue.get_nowait()
            _overlay_busy.set()
            _thread_pool.submit(
                _prepare_and_show, app_root, item["content"], item["config"],
                _done_cb=lambda: app_root.after(0, _overlay_busy.clear),
                _feedback=item.get("feedback"))
        except _queue.Empty:
            pass
    app_root.after(20, _process_overlay_queue, app_root)  # [PERF] 20ms = réactif sans burn CPU

_overlay_ctx = threading.local()

def _overlay_fail(msg):
    """Note qu'un affichage a échoué (média illisible…) : l'appelant mettra ❌."""
    log(f"[OVERLAY] {msg}")
    _overlay_ctx.failed = True

# ══════════════════════════════════════════════════════════════════════════════
#  PRÉPARATION + AFFICHAGE OVERLAY
# ══════════════════════════════════════════════════════════════════════════════

def _prepare_and_show(app_root, content, config, _done_cb=None, _feedback=None):
    """Prépare et affiche un overlay, puis libère la file d'attente.
    Garantit que _done_cb est appelé exactement une fois, y compris quand le
    message est ignoré (ciblage @pseudo, média illisible…) : sinon la file
    restait bloquée et plus aucun overlay ne s'affichait."""
    state = {"done": False}
    def _done_once():
        if state["done"]: return
        state["done"] = True
        if _done_cb:
            try: _done_cb()
            except Exception: pass
    shown = False
    _overlay_ctx.failed = False
    try:
        shown = _prepare_and_show_inner(app_root, content, config, _done_once)
    finally:
        if not shown:
            _done_once()
        # Retour visuel Discord : ✅ affiché, ❌ échec, sinon (ignoré) on retire juste le ⏳
        if _feedback is not None:
            if getattr(_overlay_ctx, "failed", False):
                _feedback.failed()
            elif shown:
                _feedback.shown()
            else:
                _feedback.cancelled()

def _prepare_and_show_inner(app_root, content, config, _done_cb=None):
    """Retourne True quand un overlay a été programmé (il signalera sa fin lui-même).
    Prépare et affiche un overlay. _done_cb est appelé quand l'overlay
    est terminé (barre vide ou yeet fini), pour débloquer la queue."""
    def _signal_done():
        if _done_cb:
            try: _done_cb()
            except Exception: pass

    try:
        msg_type       = content.get("type", "text")
        img_url        = content.get("image_url", "")
        vid_url        = content.get("video_url", "")
        raw_text       = content.get("text", "")
        sent_timestamp = content.get("sent_timestamp", None)
        author         = content.get("author", "")
        mention_map    = content.get("mention_map", {})
        username_local = config.get("username", "").strip().lower()

        # ── Parse les commandes dans le texte ─────────────────────────────
        targets, animation, modifiers, vol_override, dur_override, clean_text = parse_commands(raw_text, mention_map)

        # ── Ciblage : si des @pseudo sont présents, vérifier si on est concerné
        if targets:
            if username_local not in targets:
                log(f"[BOT] Message ignore (cible: {targets}, moi: {username_local})")
                return

        duration = dur_override if dur_override is not None else int(config.get("display_duration", 8))
        volume   = config.get("volume", 50)
        if vol_override is not None:
            volume = int(vol_override * 100)

        BAR_H = 10
        # sw/sh doivent être lus dans le thread tkinter principal ; on les lit ici
        # depuis _prepare_and_show qui est déjà appelé via _thread_pool (non-tkinter),
        # mais app_root.winfo_screenwidth() est thread-safe en lecture sur Windows.
        sw = app_root.winfo_screenwidth()
        sh = app_root.winfo_screenheight()
        # Sécurité : si winfo renvoie 1 (pas encore mappé), utiliser valeurs par défaut
        if sw <= 1: sw = 1920
        if sh <= 1: sh = 1080

        if config.get("announce_sound", True) and volume > 0:
            threading.Thread(target=_play_announce_sound, args=(volume,), daemon=True).start()

        sess = _get_session()

        # ── Image ou GIF ? On décide d'après le contenu réel du fichier :
        # un .gif peut être statique, une « image » peut être animée (WebP/PNG animé).
        raw = None
        if msg_type in ("image", "gif") and img_url:
            raw = _fetch_media_bytes(sess, img_url)
            animated = _is_animated_image(raw)
            if animated and msg_type == "image":
                log("[OVERLAY] Image animée détectée -> lecture comme GIF")
            elif not animated and msg_type == "gif":
                log("[OVERLAY] GIF statique détecté -> affichage comme image")
            msg_type = "gif" if animated else "image"

        # ── IMAGE ──────────────────────────────────────────────────────────
        if msg_type == "image" and img_url:

            src = Image.open(io.BytesIO(raw)).convert("RGB")

            # Taille de base selon #grand / #petit — appliquée UNE SEULE FOIS ici
            if "grand" in modifiers:
                src.thumbnail((int(sw*0.80), int(sh*0.80)), Image.LANCZOS)
            elif "petit" in modifiers:
                src.thumbnail((180, 180), Image.LANCZOS)
            else:
                src.thumbnail((600, 500), Image.LANCZOS)

            # _apply_modifiers sans grand/petit (déjà traités)
            src = _apply_modifiers(src, modifiers - {"grand", "petit"}, sw, sh)

            iw, ih = src.size
            # Police adaptée à la taille de l'image (#petit → fonte réduite)
            fs = max(16, iw // 13); font = _load_font(fs)
            CW = iw; CH = ih + BAR_H

            # Coins arrondis sur l'image source
            src_rounded = _round_corners(src.convert("RGBA"), radius=16)

            canvas_img = Image.new("RGBA", (CW, CH), (255, 0, 255, 255))
            canvas_img.alpha_composite(src_rounded, (0, 0))
            d = ImageDraw.Draw(canvas_img)
            if clean_text:
                lines = _wrap_text(clean_text, iw, font, d, fs)
                _draw_caption(d, lines, font, fs, iw, ih, BAR_H)

            _av_url = content.get("avatar_url", "")
            _author_name = author
            if _author_name:
                try:
                    badge = _build_author_badge(_author_name, _av_url, CW)
                    bx = 8; by = 8
                    canvas_img.alpha_composite(badge, (bx, by))
                except Exception as _be:
                    log(f"[BADGE] {_be}")

            # [PERF] split alpha une seule fois
            _ci_r, _ci_g, _ci_b, _ci_a = canvas_img.split()
            final_img = Image.new("RGB", (CW, CH), (255, 0, 255))
            final_img.paste(Image.merge("RGB", (_ci_r, _ci_g, _ci_b)), mask=_ci_a)

            def _show_image(ci=final_img, cw=CW, ch=CH, i_h=ih, bh=BAR_H,
                            anim=animation, mods=modifiers, dur=duration, ts=sent_timestamp):
                try:
                    x, y  = _compute_position(config, sw, sh, cw, ch)
                    # Clamp pour que la fenêtre reste entièrement dans l'écran
                    x = max(0, min(x, sw - cw))
                    y = max(0, min(y, sh - ch))
                    win   = tk.Toplevel(app_root)
                    win.overrideredirect(True)
                    win.attributes("-topmost", True)
                    win.configure(bg="#FF00FF")
                    win.attributes("-transparentcolor", "#FF00FF")
                    win.geometry(f"{cw}x{ch}+{x}+{y}")

                    # yeet: on gère taille différemment
                    if anim == "yeet":
                        win.attributes("-alpha", 1.0)
                    
                    cv_w = tk.Canvas(win, width=cw, height=ch, bg="#FF00FF", highlightthickness=0)
                    cv_w.pack()
                    photo = ImageTk.PhotoImage(ci)
                    img_id = cv_w.create_image(0, 0, anchor="nw", image=photo)
                    bar_id = cv_w.create_rectangle(0, i_h, cw, i_h + bh, fill=theme.C_RED, outline="")
                    win._photo = photo

                    def _start_bar():
                        _animate_bar(win, cv_w, bar_id, i_h, cw, bh, dur, ts, on_done=_signal_done)
                        if anim == "flou":
                            _apply_blur_effect(cv_w, img_id, ci.crop((0,0,cw,i_h)))

                    if anim == "fondu":
                        _anim_fondu(win, cv_w, img_id, x, y, cw, ch, on_done=_start_bar)
                    elif anim == "zoom":
                        _anim_zoom(win, cv_w, img_id, x, y, cw, ch, on_done=_start_bar)
                    elif anim == "chute":
                        _anim_chute(win, cv_w, img_id, x, y, cw, ch, on_done=_start_bar)
                    elif anim == "spin":
                        base = ci.crop((0, 0, cw, i_h))
                        _anim_spin(win, cv_w, img_id, x, y, cw, ch, base, on_done=_start_bar)
                    elif anim == "glitch":
                        base = ci.crop((0, 0, cw, i_h))
                        _anim_glitch(win, cv_w, img_id, x, y, cw, ch, base, on_done=_start_bar)
                    elif anim == "tremble":
                        _anim_tremble(win, cv_w, img_id, x, y, cw, ch, on_done=_start_bar)
                    elif anim == "bounce":
                        _start_bar()
                        _anim_bounce(win, cw, ch, x, y, _effect_area(mods, config, sw, sh), sw)
                    elif anim == "saute":
                        _start_bar()
                        _anim_saute(win, cw, ch, x, y)
                    elif anim == "orbite":
                        _start_bar()
                        _anim_orbite(win, cw, ch, x, y, sw, sh)
                    elif anim == "boomerang":
                        _anim_boomerang(win, cw, ch, x, y, _effect_area(mods, config, sw, sh), on_done=_start_bar)
                    elif anim == "yeet":
                        _anim_yeet(win, cv_w, img_id, x, y, cw, ch, sw, sh, on_done=_signal_done,
                                   area=_effect_area(mods, config, sw, sh))
                        return  # yeet auto-détruit la fenêtre
                    else:
                        _start_bar()

                    log(f"[OVERLAY] Image {cw}x{ch} anim={anim} mods={mods}")
                except Exception as e:
                    log(f"[OVERLAY] Image UI error: {e}")
                    _signal_done()
            app_root.after(0, _show_image)
            return True

        # ── GIF / IMAGE ANIMÉE (GIF, WebP, APNG) ou VIDÉO-GIF (gifv .mp4) ──
        elif msg_type in ("gif", "gifv") and (img_url or vid_url):
            cap = None; tmp_vid = None
            try:
                if msg_type == "gif":
                    try:
                        gif_pil = Image.open(io.BytesIO(raw))
                    except Exception as e:
                        _overlay_fail(f"GIF ouverture impossible: {e}"); return
                    gw, gh = gif_pil.size
                    n_src = max(1, getattr(gif_pil, "n_frames", 1))
                else:
                    if not _CV2_OK:
                        _overlay_fail("GIF vidéo : opencv indisponible"); return
                    raw_v = _fetch_media_bytes(sess, vid_url, timeout=25)
                    fd, tmp_vid = tempfile.mkstemp(suffix=".mp4")
                    with os.fdopen(fd, "wb") as fv:
                        fv.write(raw_v)
                    cap = cv2.VideoCapture(tmp_vid)
                    if not cap.isOpened():
                        _overlay_fail("GIF vidéo illisible"); return
                    gw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                    gh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0)
                    if not (1 <= fps <= 120):
                        fps = 25.0
                    n_src = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0) or int(fps * 10)
                    n_src = max(1, min(n_src, int(fps * _GIF_MAX_LOOP_S)))
                    if gw <= 0 or gh <= 0:
                        _overlay_fail("GIF vidéo sans dimensions"); return

                # Taille cible (#grand autorise l'agrandissement des petits GIF Tenor/Giphy)
                if "grand" in modifiers:
                    max_w, max_h, up = int(sw * 0.80), int(sh * 0.80), _GIF_GRAND_MAX_UPSCALE
                elif "petit" in modifiers:
                    max_w, max_h, up = 180, 180, 1.0
                else:
                    max_w, max_h, up = 600, 500, 1.0
                scale = min(max_w / max(gw, 1), max_h / max(gh, 1), up)
                # Budget mémoire : nb_frames x largeur x hauteur plafonné (les longs GIF
                # agrandis avec #grand pouvaient dépasser 500 Mo de RAM)
                n_est = min(n_src, _GIF_MAX_FRAMES)
                budget_scale = (_GIF_PIXEL_BUDGET / max(1, n_est * gw * gh)) ** 0.5
                scale = min(scale, max(budget_scale, min(scale, 1.0) * 0.5))
                new_w = max(1, int(gw * scale)); new_h = max(1, int(gh * scale))

                # Calque commun à toutes les frames : légende + badge auteur
                CW_G = new_w; CH_G = new_h + BAR_H
                layer = Image.new("RGBA", (CW_G, CH_G), (0, 0, 0, 0))
                if clean_text:
                    fs_g = max(16, new_w // 13); font_g = _load_font(fs_g)
                    d_l = ImageDraw.Draw(layer)
                    lines_g = _wrap_text(clean_text, new_w, font_g, d_l, fs_g)
                    _draw_caption(d_l, lines_g, font_g, fs_g, new_w, new_h, BAR_H)
                if author:
                    try:
                        badge_gif = _build_author_badge(author, content.get("avatar_url", ""), new_w)
                        layer.alpha_composite(badge_gif, (8, 8))
                    except Exception as _be:
                        log(f"[BADGE] {_be}")
                has_layer = layer.getbbox() is not None
                layer_rgb = layer.convert("RGB"); layer_a = layer.getchannel("A")

                # [PERF] masque des coins arrondis calculé une seule fois ;
                # chaque frame = un seul collage masqué sur le fond chroma (magenta)
                from PIL import ImageChops
                corner_mask = Image.new("L", (new_w, new_h), 0)
                ImageDraw.Draw(corner_mask).rounded_rectangle(
                    [0, 0, new_w - 1, new_h - 1], radius=16, fill=255)

                def _proc(frm, size=(new_w, new_h)):
                    f = _apply_frame_modifiers(_resize_frame(frm, size), modifiers)
                    alpha = ImageChops.multiply(f.getchannel("A"), corner_mask)
                    out = Image.new("RGB", (CW_G, CH_G), (255, 0, 255))
                    out.paste(f.convert("RGB"), (0, 0), alpha)
                    if has_layer:
                        out.paste(layer_rgb, (0, 0), layer_a)
                    return out

                t_prep = time.time()
                src_iter = (_iter_image_frames(gif_pil) if msg_type == "gif"
                            else _iter_video_frames(cap, fps, n_src, (new_w, new_h)))
                processed_frames, gif_delays, pending = [], [], []
                for frm, d in src_iter:
                    if frm is None:              # frame sautée (sous-échantillonnage)
                        if gif_delays: gif_delays[-1] += d
                        continue
                    pending.append(_gif_work_pool.submit(_proc, frm))
                    gif_delays.append(d)
                    if len(pending) >= 32:       # mémoire bornée pendant le traitement
                        processed_frames.extend(fu.result() for fu in pending[:16])
                        del pending[:16]
                processed_frames.extend(fu.result() for fu in pending)
                gif_delays = [max(10, int(round(x))) for x in gif_delays]
            finally:
                if cap is not None:
                    try: cap.release()
                    except Exception: pass
                if tmp_vid:
                    try: os.remove(tmp_vid)
                    except Exception: pass

            if not processed_frames:
                _overlay_fail("GIF sans frame lisible"); return
            loop_s = sum(gif_delays) / 1000.0
            log(f"[OVERLAY] GIF préparé en {time.time() - t_prep:.1f}s")

            # Durée : le GIF est joué au moins une fois en entier (sauf !flash / !long)
            if dur_override is None and loop_s > duration:
                duration = min(loop_s, _GIF_MAX_LOOP_S)

            def _show_gif(frames=processed_frames, delays=gif_delays,
                          cw=CW_G, ch=CH_G, i_h=new_h, bh=BAR_H,
                          anim=animation, dur=duration, mods=modifiers):
                win = None
                try:
                    x, y = _compute_position(config, sw, sh, cw, ch)
                    x = max(0, min(x, sw - cw))
                    y = max(0, min(y, sh - ch))
                    win = tk.Toplevel(app_root)
                    win.overrideredirect(True)
                    win.attributes("-topmost", True)
                    win.configure(bg="#FF00FF")
                    win.attributes("-transparentcolor", "#FF00FF")
                    win.geometry(f"{cw}x{ch}+{x}+{y}")
                    cv_w = tk.Canvas(win, width=cw, height=ch, bg="#FF00FF", highlightthickness=0)
                    cv_w.pack()

                    # [PERF] Créer les PhotoImage par batch pour éviter freeze sur GIFs longs
                    BATCH = 8
                    photos = [None] * len(frames)
                    for i, f in enumerate(frames[:BATCH]):
                        photos[i] = ImageTk.PhotoImage(f)
                    def _fill_photos(start=BATCH, ph=photos, fr=frames):
                        if not win.winfo_exists(): return
                        for i in range(start, min(start + BATCH, len(fr))):
                            ph[i] = ImageTk.PhotoImage(fr[i])
                        if start + BATCH < len(fr):
                            win.after(1, _fill_photos, start + BATCH)
                    if len(frames) > BATCH:
                        win.after(1, _fill_photos)
                    img_id = cv_w.create_image(0, 0, anchor="nw", image=photos[0])
                    bar_id = cv_w.create_rectangle(0, i_h, cw, i_h + bh, fill=theme.C_RED, outline="")

                    # Stocker TOUT sur win pour éviter tout GC
                    win._gif_photos   = photos
                    win._gif_frames   = frames
                    win._gif_delays   = delays
                    win._gif_idx      = 0
                    win._gif_dur      = float(max(1.0, dur))
                    win._gif_deadline = None   # fixé quand l'animation d'entrée est finie
                    win._gif_frozen   = anim in ("spin", "glitch")  # l'anim pilote l'image
                    win._gif_blur_end = None

                    # Garde-fou : _signal_done ne doit être appelée qu'une seule fois
                    _gif_done_sent = [False]
                    def _gif_signal_done():
                        if not _gif_done_sent[0]:
                            _gif_done_sent[0] = True
                            _signal_done()

                    def _tick(w=win):
                        try:
                            if not w.winfo_exists():
                                _gif_signal_done(); return
                        except Exception:
                            _gif_signal_done(); return
                        now = time.time()
                        if w._gif_deadline is not None and now >= w._gif_deadline:
                            try: w.destroy()
                            except Exception: pass
                            _gif_signal_done()
                            return
                        n = len(w._gif_photos)
                        idx = w._gif_idx % n
                        if not w._gif_frozen:
                            ph = w._gif_photos[idx]
                            if w._gif_blur_end is not None and now < w._gif_blur_end:
                                # !flou : la frame courante se défloute progressivement
                                try:
                                    from PIL import ImageFilter
                                    r = 12.0 * (w._gif_blur_end - now) / _GIF_BLUR_S
                                    ph = ImageTk.PhotoImage(
                                        w._gif_frames[idx].filter(ImageFilter.GaussianBlur(radius=r)))
                                    w._gif_blur_photo = ph
                                except Exception:
                                    pass
                            if ph is not None:   # None = batch pas encore chargé
                                cv_w.itemconfig(img_id, image=ph)
                            w._gif_idx += 1
                        # Barre : pleine pendant l'anim d'entrée, puis se vide
                        if w._gif_deadline is None:
                            frac = 1.0
                        else:
                            frac = max(0.0, (w._gif_deadline - now) / w._gif_dur)
                        cv_w.coords(bar_id, 0, i_h, int(cw * frac), i_h + bh)
                        delay_ms = w._gif_delays[idx % len(w._gif_delays)] if not w._gif_frozen else 40
                        w.after(delay_ms, w._gif_tick)

                    def _start_countdown(w=win):
                        if not w.winfo_exists(): return
                        w._gif_frozen   = False
                        w._gif_deadline = time.time() + w._gif_dur
                        if anim == "flou":
                            w._gif_blur_end = time.time() + _GIF_BLUR_S

                    win._gif_tick = _tick   # protégé du GC
                    _tick()                 # la lecture démarre tout de suite

                    if anim == "fondu":
                        _anim_fondu(win, cv_w, img_id, x, y, cw, ch, on_done=_start_countdown)
                    elif anim == "zoom":
                        _anim_zoom(win, cv_w, img_id, x, y, cw, ch, on_done=_start_countdown)
                    elif anim == "chute":
                        _anim_chute(win, cv_w, img_id, x, y, cw, ch, on_done=_start_countdown)
                    elif anim == "spin":
                        _anim_spin(win, cv_w, img_id, x, y, cw, ch,
                                   frames[0].crop((0, 0, cw, i_h)), on_done=_start_countdown)
                    elif anim == "glitch":
                        _anim_glitch(win, cv_w, img_id, x, y, cw, ch,
                                     frames[0].crop((0, 0, cw, i_h)), on_done=_start_countdown)
                    elif anim == "tremble":
                        _anim_tremble(win, cv_w, img_id, x, y, cw, ch, on_done=_start_countdown)
                    elif anim == "bounce":
                        _start_countdown()
                        _anim_bounce(win, cw, ch, x, y, _effect_area(mods, config, sw, sh), sw)
                    elif anim == "saute":
                        _start_countdown()
                        _anim_saute(win, cw, ch, x, y)
                    elif anim == "orbite":
                        _start_countdown()
                        _anim_orbite(win, cw, ch, x, y, sw, sh)
                    elif anim == "boomerang":
                        _anim_boomerang(win, cw, ch, x, y, _effect_area(mods, config, sw, sh), on_done=_start_countdown)
                    elif anim == "yeet":
                        # le GIF continue de s'animer pendant qu'il traverse l'écran
                        _anim_yeet(win, cv_w, img_id, x, y, cw, ch, sw, sh, on_done=_gif_signal_done,
                                   area=_effect_area(mods, config, sw, sh))
                    else:
                        _start_countdown()

                    log(f"[OVERLAY] GIF {cw}x{ch} {len(frames)} frames "
                        f"{sum(delays)/1000:.1f}s/boucle dur={dur:.1f}s anim={anim} mods={mods}")
                except Exception as e:
                    log(f"[OVERLAY] GIF UI error: {e}")
                    import traceback; log(traceback.format_exc())
                    try:
                        if win is not None: win.destroy()
                    except Exception: pass
                    _signal_done()
            app_root.after(0, _show_gif)
            return True


        elif msg_type == "video" and vid_url:
            if not _CV2_OK:
                _overlay_fail("cv2 non disponible"); return

            # ── Téléchargement (taille plafonnée) ─────────────────────────
            fd, tmp_path = tempfile.mkstemp(suffix=".mp4")
            log("[OVERLAY] Téléchargement vidéo…")
            try:
                got = 0
                with os.fdopen(fd, "wb") as fo, sess.get(vid_url, timeout=30, stream=True) as r:
                    r.raise_for_status()
                    for chunk in r.iter_content(chunk_size=65536):
                        got += len(chunk)
                        if got > _VIDEO_MAX_BYTES:
                            raise IOError(f"vidéo trop lourde (> {_VIDEO_MAX_BYTES // 1_000_000} Mo)")
                        fo.write(chunk)
            except Exception as e:
                _overlay_fail(f"Vidéo ignorée : {e}")
                try: os.unlink(tmp_path)
                except Exception: pass
                return

            cap = cv2.VideoCapture(tmp_path)
            raw_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
            raw_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
            ok_first, first_bgr = cap.read() if cap.isOpened() else (False, None)
            if not ok_first or raw_w <= 0 or raw_h <= 0:
                _overlay_fail("Impossible d'ouvrir la vidéo")
                cap.release()
                try: os.unlink(tmp_path)
                except Exception: pass
                return
            fps = float(cap.get(cv2.CAP_PROP_FPS) or 0)
            if not (1 <= fps <= 240):
                fps = 25.0
            total_f = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)

            # Durée : vidéo jouée en entier, plafonnée (60 s ; 3 min avec !long ; !flash = 1 s)
            if dur_override is None:
                max_s = _VIDEO_MAX_S
            elif dur_override >= 30:
                max_s = _VIDEO_LONG_MAX_S
            else:
                max_s = float(dur_override)
            total_s = total_f / fps if total_f > 0 else max_s
            play_s  = max(0.5, min(total_s, max_s))

            if "grand" in modifiers:
                scale = min(int(sw * 0.80) / raw_w, int(sh * 0.80) / raw_h, 1.0)
            elif "petit" in modifiers:
                scale = min(180 / raw_w, 180 / raw_h, 1.0)
            else:
                scale = min(600 / raw_w, 500 / raw_h, 1.0)
            VW = max(2, int(raw_w * scale)); VH = max(2, int(raw_h * scale))
            CW = VW; CH = VH + BAR_H

            # Calque commun : légende + badge auteur ; masque des coins arrondis
            layer = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
            if clean_text:
                fs_v = max(16, VW // 13); font_v = _load_font(fs_v)
                d_v = ImageDraw.Draw(layer)
                _draw_caption(d_v, _wrap_text(clean_text, VW, font_v, d_v, fs_v),
                              font_v, fs_v, VW, VH, BAR_H)
            if author:
                try:
                    layer.alpha_composite(
                        _build_author_badge(author, content.get("avatar_url", ""), VW), (8, 8))
                except Exception as _be:
                    log(f"[BADGE] {_be}")
            has_layer = layer.getbbox() is not None
            layer_rgb, layer_a = layer.convert("RGB"), layer.getchannel("A")
            corner_mask = Image.new("L", (VW, VH), 0)
            ImageDraw.Draw(corner_mask).rounded_rectangle([0, 0, VW - 1, VH - 1], radius=16, fill=255)
            interp = cv2.INTER_AREA if VW < raw_w else cv2.INTER_LINEAR
            flip = (-1 if ("retourne" in modifiers and "miroir" in modifiers)
                    else 0 if "retourne" in modifiers else 1 if "miroir" in modifiers else None)
            grey = "nb" in modifiers

            def _compose(bgr):
                if (bgr.shape[1], bgr.shape[0]) != (VW, VH):
                    bgr = cv2.resize(bgr, (VW, VH), interpolation=interp)
                if flip is not None:
                    bgr = cv2.flip(bgr, flip)
                rgb = (cv2.cvtColor(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2RGB)
                       if grey else cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
                out = Image.new("RGB", (CW, CH), (255, 0, 255))
                out.paste(Image.fromarray(rgb), (0, 0), corner_mask)
                if has_layer:
                    out.paste(layer_rgb, (0, 0), layer_a)
                return out

            first_img = _compose(first_bgr)

            # Son : extrait par ffmpeg (sans fenêtre console), limité à la durée jouée
            audio_path = None
            if _PYGAME_OK and _FFMPEG_OK and volume > 0:
                try:
                    audio_path = tmp_path[:-4] + "_audio.wav"
                    subprocess.run(
                        [_FFMPEG_BIN, "-y", "-i", tmp_path, "-t", f"{play_s:.2f}", "-vn",
                         "-acodec", "pcm_s16le", "-ar", "44100", "-ac", "2", audio_path],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                        timeout=60, creationflags=_NO_WINDOW)
                    if not (os.path.exists(audio_path) and os.path.getsize(audio_path) > 0):
                        audio_path = None
                except Exception as e:
                    log(f"[SON] Erreur extraction audio: {e}"); audio_path = None

            def _show_video(anim=animation, vol=volume, mods=modifiers):
                st = {"win": None, "t0": None, "idx": 0, "done": False, "snd": None,
                      "snd_ready": False, "wait_from": None, "blur_end": None}

                def _cleanup():
                    try: cap.release()
                    except Exception: pass
                    if st["snd"] is not None:
                        try: st["snd"].stop()
                        except Exception: pass
                    for p in (tmp_path, audio_path):
                        if p:
                            try: os.unlink(p)
                            except Exception: pass

                def _finish():
                    if st["done"]: return
                    st["done"] = True
                    _cleanup()
                    try:
                        if st["win"] is not None and st["win"].winfo_exists():
                            st["win"].destroy()
                    except Exception: pass
                    _signal_done()

                try:
                    x, y = _compute_position(config, sw, sh, CW, CH)
                    x = max(0, min(x, sw - CW)); y = max(0, min(y, sh - CH))
                    win = tk.Toplevel(app_root); st["win"] = win
                    win.overrideredirect(True)
                    win.attributes("-topmost", True)
                    win.configure(bg="#FF00FF")
                    win.attributes("-transparentcolor", "#FF00FF")
                    win.geometry(f"{CW}x{CH}+{x}+{y}")
                    cv_w = tk.Canvas(win, width=CW, height=CH, bg="#FF00FF", highlightthickness=0)
                    cv_w.pack()
                    win._photo = ImageTk.PhotoImage(first_img)
                    img_id = cv_w.create_image(0, 0, anchor="nw", image=win._photo)
                    bar_id = cv_w.create_rectangle(0, VH, CW, CH, fill=theme.C_RED, outline="")

                    def _preload_sound():
                        if audio_path:
                            try:
                                snd = pygame.mixer.Sound(audio_path)
                                snd.set_volume(max(0.0, min(1.0, vol / 100)))
                                st["snd"] = snd
                            except Exception as e:
                                log(f"[SON] preload error: {e}")
                        st["snd_ready"] = True
                    threading.Thread(target=_preload_sound, daemon=True).start()

                    def _tick():
                        if st["done"]: return
                        if not win.winfo_exists():
                            _finish(); return
                        now = time.time()
                        if st["t0"] is None:
                            # attend le son (max 3 s) pour démarrer image et son ensemble
                            if not st["snd_ready"] and now - st["wait_from"] < 3:
                                win.after(15, _tick); return
                            st["t0"] = now
                            if st["snd"] is not None:
                                st["snd"].play()
                        elapsed = now - st["t0"]
                        if elapsed >= play_s:
                            _finish(); return
                        target = int(elapsed * fps)
                        if target > st["idx"]:
                            # en retard : on saute les frames intermédiaires (pas de seek coûteux)
                            while st["idx"] < target - 1:
                                if not cap.grab():
                                    _finish(); return
                                st["idx"] += 1
                            ok, bgr = cap.read()
                            if not ok:
                                _finish(); return
                            st["idx"] += 1
                            img = _compose(bgr)
                            if st["blur_end"] and now < st["blur_end"]:
                                from PIL import ImageFilter
                                img = img.filter(ImageFilter.GaussianBlur(
                                    radius=12.0 * (st["blur_end"] - now) / _GIF_BLUR_S))
                            win._photo = ImageTk.PhotoImage(img)
                            cv_w.itemconfig(img_id, image=win._photo)
                        cv_w.coords(bar_id, 0, VH, int(CW * max(0.0, 1.0 - elapsed / play_s)), CH)
                        next_in = (st["idx"] + 1) / fps - (time.time() - st["t0"])
                        win.after(max(1, int(next_in * 1000)), _tick)

                    def _start_play():
                        if st["done"] or not win.winfo_exists(): return
                        st["wait_from"] = time.time()
                        if anim == "flou":
                            st["blur_end"] = time.time() + _GIF_BLUR_S
                        _tick()

                    base = first_img.crop((0, 0, CW, VH))
                    if anim == "fondu":
                        _anim_fondu(win, cv_w, img_id, x, y, CW, CH, on_done=_start_play)
                    elif anim == "zoom":
                        _anim_zoom(win, cv_w, img_id, x, y, CW, CH, on_done=_start_play)
                    elif anim == "chute":
                        _anim_chute(win, cv_w, img_id, x, y, CW, CH, on_done=_start_play)
                    elif anim == "spin":
                        _anim_spin(win, cv_w, img_id, x, y, CW, CH, base, on_done=_start_play)
                    elif anim == "glitch":
                        _anim_glitch(win, cv_w, img_id, x, y, CW, CH, base, on_done=_start_play)
                    elif anim == "tremble":
                        _start_play()
                        _anim_tremble(win, cv_w, img_id, x, y, CW, CH)
                    elif anim == "bounce":
                        _start_play()
                        _anim_bounce(win, CW, CH, x, y, _effect_area(mods, config, sw, sh), sw)
                    elif anim == "saute":
                        _start_play()
                        _anim_saute(win, CW, CH, x, y)
                    elif anim == "orbite":
                        _start_play()
                        _anim_orbite(win, CW, CH, x, y, sw, sh)
                    elif anim == "boomerang":
                        _anim_boomerang(win, CW, CH, x, y, _effect_area(mods, config, sw, sh), on_done=_start_play)
                    elif anim == "yeet":
                        _start_play()
                        _anim_yeet(win, cv_w, img_id, x, y, CW, CH, sw, sh, on_done=_finish,
                                   area=_effect_area(mods, config, sw, sh))
                    else:
                        _start_play()
                    log(f"[OVERLAY] Vidéo {CW}x{CH} {fps:.0f} fps, {play_s:.1f}s "
                        f"son={'oui' if audio_path else 'non'} anim={anim} mods={mods}")
                except Exception as e:
                    log(f"[OVERLAY] Video UI error: {e}")
                    import traceback; log(traceback.format_exc())
                    _finish()

            app_root.after(0, _show_video)
            return True

        # ── TEXTE ──────────────────────────────────────────────────────────
        else:
            if not clean_text:
                _signal_done()  # libérer la queue même si rien à afficher (ex: message "!")
                return
            W = 520; fs = 28; LH = fs + 8; PAD = 16; BH = 10
            font = _load_font(fs)
            dummy = Image.new("RGB", (W, 10)); dd = ImageDraw.Draw(dummy)
            lines = _wrap_text(clean_text, W, font, dd, fs) or [clean_text]
            H = PAD + len(lines) * LH + PAD + BH
            img = Image.new("RGB", (W, H), (18, 18, 28))
            d   = ImageDraw.Draw(img)
            # Dessiner le texte (avec support emoji) via _draw_caption
            _draw_caption(d, lines, font, fs, W, H - BH, BH)
            d.rectangle([0, H - BH, W, H], fill=(18, 18, 28))

            img_rgba = _round_corners(img.convert("RGBA"), radius=14)
            _av_url_txt = content.get("avatar_url", "")
            if author:
                try:
                    badge_txt = _build_author_badge(author, _av_url_txt, W)
                    bx_t = 8; by_t = 8
                    img_rgba.alpha_composite(badge_txt, (bx_t, by_t))
                except Exception: pass
            # [PERF] split alpha une seule fois
            _tr, _tg, _tb, _ta = img_rgba.split()
            txt_final = Image.new("RGB", (W, H), (255, 0, 255))
            txt_final.paste(Image.merge("RGB", (_tr, _tg, _tb)), mask=_ta)

            def _show_text(si=txt_final, sw_=W, sh_=H, bh=BH, anim=animation, dur=duration, ts=sent_timestamp):
                try:
                    photo = ImageTk.PhotoImage(si)
                    x, y  = _compute_position(config, sw, sh, sw_, sh_)
                    x = max(0, min(x, sw - sw_)); y = max(0, min(y, sh - sh_))
                    win   = tk.Toplevel(app_root)
                    win.overrideredirect(True)
                    win.attributes("-topmost", True)
                    win.geometry(f"{sw_}x{sh_}+{x}+{y}")
                    win.configure(bg="#FF00FF")
                    win.attributes("-transparentcolor", "#FF00FF")
                    cv_w = tk.Canvas(win, width=sw_, height=sh_, bg="#FF00FF", highlightthickness=0)
                    cv_w.pack()
                    img_id = cv_w.create_image(0, 0, anchor="nw", image=photo)
                    by0    = sh_ - bh
                    bar_id = cv_w.create_rectangle(0, by0, sw_, sh_, fill=theme.C_RED, outline="")
                    win._photo = photo

                    def _start_bar():
                        _animate_bar(win, cv_w, bar_id, by0, sw_, bh, dur, ts, on_done=_signal_done)
                        if anim == "flou":
                            _apply_blur_effect(cv_w, img_id, si.crop((0, 0, sw_, by0)))

                    if anim == "fondu":
                        _anim_fondu(win, cv_w, img_id, x, y, sw_, sh_, on_done=_start_bar)
                    elif anim == "zoom":
                        _anim_zoom(win, cv_w, img_id, x, y, sw_, sh_, on_done=_start_bar)
                    elif anim == "chute":
                        _anim_chute(win, cv_w, img_id, x, y, sw_, sh_, on_done=_start_bar)
                    elif anim == "spin":
                        _anim_spin(win, cv_w, img_id, x, y, sw_, sh_,
                                   si.crop((0, 0, sw_, by0)), on_done=_start_bar)
                    elif anim == "glitch":
                        _anim_glitch(win, cv_w, img_id, x, y, sw_, sh_,
                                     si.crop((0, 0, sw_, by0)), on_done=_start_bar)
                    elif anim == "tremble":
                        _anim_tremble(win, cv_w, img_id, x, y, sw_, sh_, on_done=_start_bar)
                    elif anim == "bounce":
                        _start_bar()
                        _anim_bounce(win, sw_, sh_, x, y, _effect_area(modifiers, config, sw, sh), sw)
                    elif anim == "saute":
                        _start_bar()
                        _anim_saute(win, sw_, sh_, x, y)
                    elif anim == "orbite":
                        _start_bar()
                        _anim_orbite(win, sw_, sh_, x, y, sw, sh)
                    elif anim == "boomerang":
                        _anim_boomerang(win, sw_, sh_, x, y, _effect_area(modifiers, config, sw, sh), on_done=_start_bar)
                    elif anim == "yeet":
                        _anim_yeet(win, cv_w, img_id, x, y, sw_, sh_, sw, sh, on_done=_signal_done,
                                   area=_effect_area(modifiers, config, sw, sh))
                        return
                    else:
                        _start_bar()
                except Exception as e:
                    log(f"[OVERLAY] Texte UI error: {e}")
                    _signal_done()
            app_root.after(0, _show_text)
            return True

    except Exception as e:
        _overlay_fail(f"Error: {e}")
        import traceback; log(traceback.format_exc())
        _signal_done()   # libérer la queue même en cas d'erreur


# ── overlay class ──────────────────────────────────────────────────────────
class Overlay:
    def show(self, content, config, feedback=None):
        log(f"[OVERLAY] Queue: {content.get('type')}")
        # Retour visuel : seulement si le message me concerne (sinon un autre hôte réagirait à ma place)
        if feedback is not None:
            targets = parse_commands(content.get("text", "") or "", content.get("mention_map"))[0]
            if targets and config.get("username", "").strip().lower() not in targets:
                feedback = None
        waiting = _overlay_busy.is_set() or not _overlay_queue.empty()
        _overlay_queue.put({"id": next(_queue_seq), "content": content, "config": config,
                            "feedback": feedback, "ts": time.time()})
        if feedback is not None and waiting:
            feedback.queued()                     # ⏳ un autre overlay est en cours
        # ── Historique ────────────────────────────────────────────────────
        _push_history({
            "ts":     datetime.now(),
            "type":   "gif" if content.get("type") == "gifv" else content.get("type", "?"),
            "author": content.get("author", ""),
            "avatar": content.get("avatar_url", ""),
            "text":   content.get("text", ""),
            "url":    content.get("image_url", content.get("video_url", "")),
            # animation réellement demandée (!chute…) — avant : toujours vide
            "anim":   (parse_commands(content.get("text", "") or "")[1] or ""),
            "pos":    config.get("position", ""),
            "content": {k: v for k, v in content.items() if k != "sent_timestamp"},
        })

overlay_instance = Overlay()
