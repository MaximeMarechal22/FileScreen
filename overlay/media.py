"""GIF / vidéos : décodage des frames et résolution des liens (Tenor, Giphy, emojis, stickers)."""

import concurrent.futures
import os
import io
import re
import subprocess

from commands import parse_commands
from config import log
from libs import Image, _cache_get, _cache_put, _get_session, cv2


# ══════════════════════════════════════════════════════════════════════════════
#  GIF / IMAGES ANIMÉES
# ══════════════════════════════════════════════════════════════════════════════
_GIF_MAX_FRAMES        = 400    # au-delà, sous-échantillonnage (mémoire)
_GIF_MAX_LOOP_S        = 30     # durée max imposée par la lecture complète d'un GIF
_GIF_GRAND_MAX_UPSCALE = 3.0    # #grand peut agrandir un petit GIF jusqu'à x3
_GIF_BLUR_S            = 0.6    # durée du défloutage de !flou sur un GIF
_GIF_PIXEL_BUDGET      = 60_000_000   # frames x pixels max (~180 Mo en RGB)
_VIDEO_MAX_S           = 60     # durée max d'une vidéo (s)
_VIDEO_LONG_MAX_S      = 180    # … avec !long
_VIDEO_MAX_BYTES       = 200_000_000   # taille max téléchargée
# Lance ffmpeg sans ouvrir de fenêtre console (l'app n'a pas de console)
_NO_WINDOW             = getattr(subprocess, "CREATE_NO_WINDOW", 0)

def _fetch_media_bytes(sess, url, timeout=15):
    """Télécharge (ou lit depuis le cache LRU) le contenu d'une image / d'un GIF."""
    cached = _cache_get(url)
    if cached is not None:
        return cached
    r = sess.get(url, timeout=timeout, headers={"User-Agent": "Mozilla/5.0 (FileScreen)"})
    r.raise_for_status()
    data = r.content
    _cache_put(url, data)
    return data

def _is_animated_image(raw):
    """True si le fichier (GIF, WebP, PNG…) contient plusieurs frames."""
    try:
        with Image.open(io.BytesIO(raw)) as im:
            return bool(getattr(im, "is_animated", False)) and getattr(im, "n_frames", 1) > 1
    except Exception:
        return False

# [PERF] préparation des frames en parallèle (Pillow libère le GIL sur resize/paste)
_gif_work_pool = concurrent.futures.ThreadPoolExecutor(
    max_workers=min(6, max(2, (os.cpu_count() or 4) - 1)), thread_name_prefix="gif_fr")

def _resize_frame(frm, size):
    if frm.size == size:
        return frm
    if size[0] > frm.width:   # agrandissement : bicubique, bien plus rapide que LANCZOS
        return frm.resize(size, Image.BICUBIC)
    return frm.resize(size, Image.LANCZOS, reducing_gap=2.0)

def _iter_image_frames(pil_img):
    """Frames d'un GIF / WebP animé / APNG : yield (frame RGBA ou None, délai ms).

    Pillow compose lui-même les frames partielles (offset + disposal) : chaque
    seek() donne l'image COMPLÈTE. Les très longs GIF sont sous-échantillonnés :
    une frame sautée est renvoyée à None et son délai s'ajoute à la précédente,
    pour que la durée totale de lecture reste exacte."""
    n = max(1, getattr(pil_img, "n_frames", 1))
    step = max(1, -(-n // _GIF_MAX_FRAMES))   # ceil(n / max)
    for i in range(n):
        try:
            pil_img.seek(i)
        except EOFError:
            break
        try:
            d = int(pil_img.info.get("duration") or 0)
        except Exception:
            d = 0
        if d <= 10:
            d = 100          # même règle que les navigateurs pour les délais nuls
        yield (pil_img.convert("RGBA") if i % step == 0 else None), d

def _iter_video_frames(cap, fps, n_max, size):
    """Frames d'une vidéo « GIF » (gifv mp4 de Discord/Imgur/Tenor…) via OpenCV,
    déjà redimensionnées : yield (frame RGBA ou None, délai ms)."""
    step = max(1, -(-n_max // _GIF_MAX_FRAMES))
    d = 1000.0 / fps
    for i in range(n_max):
        if i % step:
            if not cap.grab():
                break
            yield None, d
            continue
        ok, bgr = cap.read()
        if not ok or bgr is None:
            break
        if (bgr.shape[1], bgr.shape[0]) != size:
            interp = cv2.INTER_AREA if size[0] < bgr.shape[1] else cv2.INTER_CUBIC
            bgr = cv2.resize(bgr, size, interpolation=interp)
        yield Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)).convert("RGBA"), d

def _apply_frame_modifiers(frame, modifiers):
    """#retourne / #miroir / #nb sur une frame RGBA (la transparence est conservée)."""
    if "retourne" in modifiers:
        frame = frame.transpose(Image.FLIP_TOP_BOTTOM)
    if "miroir" in modifiers:
        frame = frame.transpose(Image.FLIP_LEFT_RIGHT)
    if "nb" in modifiers:
        alpha = frame.getchannel("A")
        frame = frame.convert("L").convert("RGBA")
        frame.putalpha(alpha)
    return frame


GIF_EXTS   = {".gif"}
_DISCORD_CDN_RE = re.compile(r'https?://(?:cdn|media)\.discordapp\.(?:com|net)/(?:ephemeral-)?attachments/', re.I)
IMAGE_EXTS = {".png",".jpg",".jpeg",".gif",".webp",".jfif",".bmp",".tiff",".tif",".avif",".heic",".ico",".ppm",".pgm"}
VIDEO_EXTS = {".mp4",".mov",".webm",".mkv",".avi"}

# ── Résolution des GIF Discord : Tenor, Giphy, pages web, emojis, stickers ──
_URL_RE          = re.compile(r'https?://[^\s<>]+')
_CUSTOM_EMOJI_RE = re.compile(r'<(a?):(\w+):(\d+)>')

def _strip_urls(text):
    """Retire les liens du message : il ne reste que le texte et les commandes
    (@pseudo, !anim, #modif, !long…) qui s'appliquent au média."""
    return re.sub(r'\s{2,}', ' ', _URL_RE.sub('', text or '')).strip()

def _url_ext(url):
    return os.path.splitext((url or "").lower().split("?")[0].split("#")[0])[1]

def _is_tenor(url):
    return bool(re.search(r'(^|[/.])tenor\.com/', url or "", re.I))

def _is_giphy(url):
    return bool(re.search(r'(^|[/.])giphy\.com/', url or "", re.I))

def _page_gif_url(url, allow_video=False):
    """Lit une page web (Tenor, Klipy, Imgur…) et renvoie son média GIF annoncé
    dans les balises og:* : ("gif", url) ou, si allow_video, ("gifv", url_mp4).
    Bloquant : à lancer dans un executor."""
    try:
        r = _get_session().get(url, timeout=8, headers={"User-Agent": "Mozilla/5.0"})
        if "html" not in r.headers.get("Content-Type", "").lower():
            return None
        meta = {}
        for tag in re.findall(r'<meta[^>]+>', r.text[:400_000]):
            k = re.search(r'(?:property|name)=["\']([^"\']+)["\']', tag)
            v = re.search(r'content=["\']([^"\']+)["\']', tag)
            if k and v:
                meta.setdefault(k.group(1).lower(), v.group(1).replace("&amp;", "&"))
        img = meta.get("og:image") or meta.get("og:image:url") or meta.get("twitter:image") or ""
        if img and (_url_ext(img) == ".gif" or meta.get("og:image:type", "").lower() == "image/gif"):
            return ("gif", img)
        vid = meta.get("og:video:secure_url") or meta.get("og:video") or meta.get("og:video:url") or ""
        if allow_video and _url_ext(vid) in (".mp4", ".webm"):
            return ("gifv", vid)
    except Exception as e:
        log(f"[GIF] Page illisible ({url}) : {e}")
    return None

def _resolve_tenor_gif(url):
    """Lien Tenor (tenor.com/view/…, tenor.com/xxxx.gif…) -> URL directe du .gif.

    La clé API Tenor d'origine n'est plus valide : on lit la page Tenor et on
    prend sa balise og:image, qui pointe sur le .gif du lien (et pas sur un GIF
    « suggéré » de la même page)."""
    if "media" in url.lower() and _url_ext(url) == ".gif":
        return url
    res = _page_gif_url(url)
    if res and res[0] == "gif":
        return res[1]
    log(f"[TENOR] Aucun GIF trouvé pour : {url}")
    return None

def _giphy_gif_url(url):
    """Lien giphy.com/gifs/... (ou media.giphy.com) -> URL directe du .gif."""
    m = (re.search(r'giphy\.com/media/(?:v1\.[^/]+/)?([A-Za-z0-9]+)/', url)
         or re.search(r'i\.giphy\.com/(?:media/)?([A-Za-z0-9]+)(?:\.gif|/)', url)
         or re.search(r'giphy\.com/(?:gifs|stickers|embed)/(?:[^/?#]*-)?([A-Za-z0-9]+)/?(?:[?#]|$)', url))
    return f"https://media.giphy.com/media/{m.group(1)}/giphy.gif" if m else None

def _emoji_only_url(text):
    """Message composé uniquement d'emoji(s) personnalisé(s) (+ commandes) :
    URL de l'image du premier emoji (.gif s'il est animé), sinon None."""
    clean = parse_commands(text or "")[5]
    m = _CUSTOM_EMOJI_RE.search(clean)
    if not m or _CUSTOM_EMOJI_RE.sub('', clean).strip():
        return None
    ext = "gif" if m.group(1) == "a" else "png"
    return f"https://cdn.discordapp.com/emojis/{m.group(3)}.{ext}?size=256&quality=lossless"
