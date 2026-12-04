"""Catalogue GIF (Tenor sans clé API) et envoi de GIF sur Discord."""

import threading
import concurrent.futures
import json
import io
import re
import time
from collections import OrderedDict

from libs import Image, _get_session
from overlay.media import _iter_image_frames


# ══════════════════════════════════════════════════════════════════════════════
#  CATALOGUE GIF (onglet « GIF ») : tendances + recherche Tenor, sans clé API
# ══════════════════════════════════════════════════════════════════════════════
_GIF_CATALOG_TTL   = 600          # cache des résultats (s)
_gif_catalog_cache = {}           # requête -> (horodatage, (items, tags))
_thumb_cache       = OrderedDict()
_THUMB_CACHE_MAX   = 400
_thumb_lock        = threading.Lock()
_thumb_pool        = concurrent.futures.ThreadPoolExecutor(max_workers=6, thread_name_prefix="gif_thumb")
_TENOR_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/130.0 Safari/537.36"),
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.6",
}
# Suggestions rapides (Tenor ne fournit ses tags tendance qu'en anglais)
GIF_QUICK_TAGS    = ["bravo", "mdr", "gg", "wow", "merci", "danse", "triste", "chat", "non", "applaudir"]
GIF_FAVORITES_MAX = 60
GIF_RECENTS_MAX   = 30

# Signature ajoutée aux GIF envoyés depuis l'app : permet d'afficher le vrai
# expéditeur et de traiter le message même s'il est posté par le bot lui-même.
_FS_SIGNATURE_RE = re.compile(r'^-# 🎞 (.{1,64}?) via FileScreen[ \t]*$', re.M)

def _tenor_store(url):
    """Données intégrées aux pages tenor.com (JSON « store-cache »)."""
    html = _get_session().get(url, headers=_TENOR_HEADERS, timeout=10).text
    m = re.search(r'<script[^>]*id="store-cache"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        raise ValueError("format de page Tenor inattendu")
    return json.loads(m.group(1))

def _tenor_item(r):
    mf = r.get("media_formats") or {}
    def _u(k):
        return (mf.get(k) or {}).get("url")
    send  = _u("gif") or _u("mediumgif") or _u("tinygif")
    thumb = _u("tinywebp") or _u("tinygif") or _u("gifpreview")
    if not send or not thumb:
        return None
    dims = (mf.get("gif") or mf.get("mediumgif") or mf.get("tinygif") or {}).get("dims") or [1, 1]
    return {
        "id":          str(r.get("id", "")),
        "send_url":    send,                                    # GIF complet envoyé sur Discord
        "thumb_url":   thumb,                                   # mini aperçu animé (~10 Ko)
        "preview_url": _u("webp") or _u("mediumgif") or send,   # aperçu grand format, léger
        "title":       (r.get("content_description") or r.get("title") or "").strip(),
        "w": int(dims[0] or 1), "h": int(dims[1] or 1),
    }

def gif_catalog(query=""):
    """Retourne (items, tags_tendance). query vide = GIF tendance."""
    key = (query or "").strip().lower()
    hit = _gif_catalog_cache.get(key)
    if hit and time.time() - hit[0] < _GIF_CATALOG_TTL:
        return hit[1]
    tags = []
    if key:
        from urllib.parse import quote
        slug = re.sub(r"[^\w]+", "-", key).strip("-") or "gif"
        store = _tenor_store(f"https://tenor.com/search/{quote(slug)}-gifs")
        results = []
        for v in ((store.get("universal") or {}).get("search") or {}).values():
            results = (v or {}).get("results") or []
            if results:
                break
    else:
        store = _tenor_store("https://tenor.com/")
        results = ((store.get("gifs") or {}).get("featured") or {}).get("results") or []
        tags = [t.get("searchterm") for t in
                ((store.get("tags") or {}).get("trending") or {}).get("tags", []) if t.get("searchterm")]
    items, seen = [], set()
    for r in results:
        it = _tenor_item(r)
        if it and it["send_url"] not in seen:
            seen.add(it["send_url"]); items.append(it)
    data = (items, tags[:10])
    _gif_catalog_cache[key] = (time.time(), data)
    return data

def _thumb_bytes(url):
    """Mini-aperçus : cache séparé pour ne pas évincer les médias des overlays."""
    with _thumb_lock:
        if url in _thumb_cache:
            _thumb_cache.move_to_end(url)
            return _thumb_cache[url]
    r = _get_session().get(url, timeout=10, headers=_TENOR_HEADERS)
    r.raise_for_status()
    data = r.content
    with _thumb_lock:
        _thumb_cache[url] = data
        if len(_thumb_cache) > _THUMB_CACHE_MAX:
            _thumb_cache.popitem(last=False)
    return data

def _cover(img, size):
    """Redimensionne en remplissant `size` (recadrage centré)."""
    w, h = img.size
    s = max(size[0] / max(w, 1), size[1] / max(h, 1))
    img = img.resize((max(size[0], int(w * s)), max(size[1], int(h * s))), Image.LANCZOS)
    l = (img.width - size[0]) // 2; t = (img.height - size[1]) // 2
    return img.crop((l, t, l + size[0], t + size[1]))

def _contain(img, size):
    """Redimensionne pour tenir dans `size` (sans recadrage)."""
    img = img.copy(); img.thumbnail(size, Image.LANCZOS)
    return img

def _decode_frames(raw, size, fit=_cover, max_frames=60, bg=(19, 19, 31)):
    """Décode un GIF/WebP en frames RGB ajustées (aperçus de l'onglet GIF)."""
    im = Image.open(io.BytesIO(raw))
    frames, delays = [], []
    for frm, d in _iter_image_frames(im):
        if frm is None:
            if delays: delays[-1] += d
            continue
        f = fit(frm, size)
        canvas = Image.new("RGB", f.size, bg)
        canvas.paste(f, (0, 0), f.getchannel("A"))
        frames.append(canvas); delays.append(d)
        if len(frames) >= max_frames:
            break
    return frames, delays

def build_gif_message(url, target="", anim="", mods=(), duration="", caption="", sender=""):
    """Message Discord pour un GIF choisi dans l'app (commandes + lien + signature)."""
    parts = []
    for t in re.split(r"[\s,;]+", target or ""):
        t = t.strip().lstrip("@")
        if t:
            parts.append("@" + t)
    if anim:
        parts.append("!" + anim)
    parts += ["#" + m for m in mods]
    if duration:
        parts.append("!" + duration)
    if caption.strip():
        parts.append(caption.strip())
    command = " ".join(parts)
    msg = (command + " " if command else "") + url
    return command, f"{msg}\n-# 🎞 {(sender or 'Quelqu’un').strip()[:40]} via FileScreen"
