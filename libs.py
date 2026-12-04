"""Bibliothèques lourdes chargées en tâche de fond (ctk, requests, PIL, discord, pygame, cv2, ffmpeg) + cache et session HTTP.

Les modules qui en dépendent (ui, bot, overlay) ne doivent être importés qu'APRÈS le chargement
(libs._LIBS_READY) : ils lient ces noms à l'import (`from libs import ctk, Image, ...`)."""

import threading
import concurrent.futures
import os
import shutil
from collections import OrderedDict

from config import log


# ── flags ──────────────────────────────────────────────────────────────────
_PYGAME_OK  = False
_CV2_OK     = False
_FFMPEG_OK  = False
_FFMPEG_BIN = None
_FFMPEG     = None
_LIBS_READY = False

# ── lazy modules ───────────────────────────────────────────────────────────
ctk        = None
requests   = None
Image      = None
ImageTk    = None
ImageDraw  = None
ImageFont  = None
discord    = None
commands   = None
pygame     = None
cv2        = None

# ── LRU image cache ────────────────────────────────────────────────────────
_IMAGE_CACHE = OrderedDict()
_IMAGE_CACHE_MAX = 100

def _cache_get(url):
    if url in _IMAGE_CACHE:
        _IMAGE_CACHE.move_to_end(url)
        return _IMAGE_CACHE[url]
    return None

def _cache_put(url, data):
    _IMAGE_CACHE[url] = data
    _IMAGE_CACHE.move_to_end(url)
    if len(_IMAGE_CACHE) > _IMAGE_CACHE_MAX:
        _IMAGE_CACHE.popitem(last=False)

# ── session HTTP persistante ───────────────────────────────────────────────
_http_session = None

_session_lock = threading.Lock()  # [PERF] thread-safe session init

def _get_session():
    global _http_session
    if _http_session is None:
        with _session_lock:
            if _http_session is None and requests is not None:
                _http_session = requests.Session()
                adapter = requests.adapters.HTTPAdapter(
                    pool_connections=4, pool_maxsize=8,  # [PERF] pool réduit
                    max_retries=requests.adapters.Retry(total=2, backoff_factor=0.3)
                )
                _http_session.mount("https://", adapter)
                _http_session.mount("http://",  adapter)
    return _http_session

# ── pool de threads ────────────────────────────────────────────────────────
# [PERF] I/O-bound tasks : 4 workers suffisent, évite context-switch excessif
_thread_pool = concurrent.futures.ThreadPoolExecutor(max_workers=4, thread_name_prefix="md_dl")

def _load_heavy_libs():
    global ctk, requests, Image, ImageTk, ImageDraw, ImageFont
    global discord, commands, pygame, cv2
    global _PYGAME_OK, _CV2_OK, _FFMPEG_OK, _FFMPEG_BIN, _FFMPEG, _LIBS_READY

    import customtkinter as _ctk;          ctk = _ctk
    import requests as _req;               requests = _req
    from PIL import (Image as _Img, ImageTk as _ITk,
                     ImageDraw as _IDr, ImageFont as _IFo)
    Image = _Img; ImageTk = _ITk; ImageDraw = _IDr; ImageFont = _IFo

    import discord as _discord;            discord = _discord
    from discord.ext import commands as _commands; commands = _commands

    try:
        import pygame as _pygame
        _pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=256)
        pygame = _pygame
        _PYGAME_OK = True
    except Exception:
        pass

    try:
        import cv2 as _cv2
        cv2 = _cv2
        _CV2_OK = True
    except Exception:
        pass

    _FFMPEG_BIN = None
    try:
        import static_ffmpeg
        static_ffmpeg.add_paths()
        try:
            from static_ffmpeg import run as _sfrun
            _FFMPEG_BIN, _ = _sfrun.get_or_fetch_platform_executables_else_raise()
        except Exception:
            _FFMPEG_BIN = shutil.which("ffmpeg")
        log(f"[INIT] ffmpeg static_ffmpeg: {_FFMPEG_BIN}")
    except Exception as e:
        log(f"[INIT] static_ffmpeg indisponible: {e}")

    if not _FFMPEG_BIN:
        _appdata_ffmpeg = os.path.join(
            os.environ.get("APPDATA", os.path.expanduser("~")), "FileScreen", "ffmpeg.exe")
        if os.path.exists(_appdata_ffmpeg):
            _FFMPEG_BIN = _appdata_ffmpeg

    if not _FFMPEG_BIN:
        _FFMPEG_BIN = shutil.which("ffmpeg")

    if not _FFMPEG_BIN:
        try:
            import urllib.request, zipfile
            _dest_dir = os.path.join(
                os.environ.get("APPDATA", os.path.expanduser("~")), "FileScreen")
            os.makedirs(_dest_dir, exist_ok=True)
            _dest_exe = os.path.join(_dest_dir, "ffmpeg.exe")
            log("[INIT] Telechargement ffmpeg en cours...")
            _ffmpeg_url = "https://github.com/yt-dlp/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip"
            _zip_path   = os.path.join(_dest_dir, "ffmpeg.zip")
            urllib.request.urlretrieve(_ffmpeg_url, _zip_path)
            with zipfile.ZipFile(_zip_path, "r") as z:
                for name in z.namelist():
                    if name.endswith("bin/ffmpeg.exe"):
                        with z.open(name) as src, open(_dest_exe, "wb") as dst:
                            dst.write(src.read())
                        break
            os.remove(_zip_path)
            if os.path.exists(_dest_exe):
                _FFMPEG_BIN = _dest_exe
                log(f"[INIT] ffmpeg telecharge: {_FFMPEG_BIN}")
        except Exception as e:
            log(f"[INIT] Echec telechargement ffmpeg: {e}")

    _FFMPEG_OK = bool(_FFMPEG_BIN)
    _FFMPEG    = _FFMPEG_BIN
    if not _FFMPEG_OK:
        log("[INIT] ffmpeg introuvable - son video desactive")

    _LIBS_READY = True
    log("[INIT] FileScreen pret")
