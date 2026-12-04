"""Client Discord : démarrage/arrêt du bot, réception des messages."""

import threading
import asyncio
import os
import re
import random

from bot.access import check_access
from bot.feedback import _Feedback, _safe_react, _safe_reply
from bot.gifs import _FS_SIGNATURE_RE
from bot.host import _host_cfg, dnd_active
from commands import _HELP_TRIGGERS, build_help_embed_data, build_help_messages, find_unknown_commands, parse_commands, strip_unknown_commands
from config import log
from libs import _get_session, commands, discord
from overlay.display import overlay_instance
from overlay.media import GIF_EXTS, IMAGE_EXTS, VIDEO_EXTS, _CUSTOM_EMOJI_RE, _DISCORD_CDN_RE, _URL_RE, _emoji_only_url, _giphy_gif_url, _is_giphy, _is_tenor, _page_gif_url, _resolve_tenor_gif, _strip_urls, _url_ext
from overlay.overlay_queue import clear_overlay, skip_to_next_overlay
from overlay.rotation import SCREEN_ROTATION_LONG_S, SCREEN_ROTATION_S, _rotation_state, parse_rotation, restore_screens, rotate_screens
from bot import state as botstate
import theme


def send_to_discord(text):
    """Poste `text` dans le salon configuré via le bot (bloquant, ≤ 10 s).
    Retourne (ok, message)."""
    b, lp = botstate.bot, botstate.bot_loop
    if b is None or lp is None or lp.is_closed() or not b.is_ready():
        return False, "Le bot n'est pas connecté"
    ch_id = str(botstate.bot_config.get("channel_id", "")).strip()
    ch = b.get_channel(int(ch_id)) if ch_id.isdigit() else None
    if ch is None:
        return False, "Salon introuvable : vérifie l'ID du salon"
    try:
        fut = asyncio.run_coroutine_threadsafe(
            ch.send(text, allowed_mentions=discord.AllowedMentions.none()), lp)
        fut.result(timeout=10)
        return True, "GIF envoyé ✓"
    except discord.Forbidden:
        return False, "Le bot n'a pas la permission « Envoyer des messages » dans ce salon"
    except Exception as e:
        return False, f"Envoi impossible : {e}"

# ── bot Discord ────────────────────────────────────────────────────────────
_bot_lock = threading.Lock()   # empêche les appels simultanés start/stop

MSG_TOKEN_INVALID = ("Token invalide : copie-le à nouveau depuis le portail "
                     "développeur Discord (Bot › Reset Token)")
MSG_INTENT_MISSING = ("Active « Message Content Intent » dans le portail développeur "
                      "Discord (onglet Bot › Privileged Gateway Intents)")

def start_bot(token, cfg, on_status=None):
    """Démarre le bot dans un thread. Retourne False si une (dé)connexion est déjà en cours.

    on_status(state, message) est appelé (depuis le thread du bot) avec state parmi
    "on" (connecté), "error" (échec, message explicatif) et "off" (arrêté)."""

    if not _bot_lock.acquire(blocking=False):
        log("[BOT] Déjà en cours de connexion/déconnexion, ignoré.")
        return False

    botstate.bot_config = cfg

    def _status(state, msg=""):
        if on_status:
            try: on_status(state, msg)
            except Exception: pass

    class MemedropBot(commands.Bot):
        def __init__(self):
            # Seul intent privilégié nécessaire : le contenu des messages.
            # (Intents.all() exigeait aussi « Server Members » et « Presence »
            #  et la connexion échouait si l'un d'eux n'était pas activé.)
            intents = discord.Intents.default()
            intents.message_content = True
            super().__init__(command_prefix="§§", intents=intents)

        async def on_ready(self):
            log(f"[BOT] Connecte: {self.user}")
            ch_id = botstate.bot_config.get("channel_id", "").strip()
            log(f"[BOT] Channel: {ch_id or '???'}")
            ch = self.get_channel(int(ch_id)) if ch_id.isdigit() else None
            if ch is None:
                _status("on", f"Connecté ({self.user}) — salon {ch_id or '?'} introuvable : "
                              "vérifie l'ID et que le bot a accès au salon")
            else:
                _status("on", f"Connecté en tant que {self.user} — #{getattr(ch, 'name', ch_id)}")

        async def _refresh_cdn_url(self, url):
            """Les liens de pièces jointes Discord expirent (404 sans ex=/is=/hm=) :
            on demande à Discord une URL signée fraîche pour le même fichier."""
            try:
                data = await self.http.request(
                    discord.http.Route("POST", "/attachments/refresh-urls"),
                    json={"attachment_urls": [url]})
                fresh = ((data or {}).get("refreshed_urls") or [{}])[0].get("refreshed")
                if fresh:
                    log("[BOT] Lien de pièce jointe Discord rafraîchi")
                    return fresh
            except Exception as e:
                log(f"[BOT] Rafraîchissement du lien impossible : {e}")
            return url

        async def _already_answered(self, message):
            """Plusieurs FileScreen peuvent partager le même bot : un court délai aléatoire puis un
            coup d'œil à l'historique évitent que chacun réponde (aide, commande inconnue)."""
            await asyncio.sleep(random.uniform(0.1, 1.2))
            try:
                async for m in message.channel.history(limit=15, after=message):
                    if m.author == self.user and m.reference and m.reference.message_id == message.id:
                        return True
            except Exception as e:
                log(f"[BOT] Lecture de l'historique impossible : {e}")
            return False

        async def _send_help(self, message):
            if await self._already_answered(message):
                return
            data = build_help_embed_data()
            try:
                emb = discord.Embed(title=data["title"], description=data["description"],
                                    color=int(theme._ACCENT.lstrip("#"), 16))
                for name, value in data["fields"]:
                    emb.add_field(name=name, value=value, inline=False)
                await message.reply(embed=emb, mention_author=False,
                                    allowed_mentions=discord.AllowedMentions.none())
                return
            except discord.Forbidden:
                log("[BOT] !aide : pas la permission « Intégrer des liens » -> réponse en texte")
            except Exception as e:
                log(f"[BOT] !aide (embed) impossible : {e}")
            for part in build_help_messages():                     # repli : texte brut ≤ 2000 car.
                await _safe_reply(message, part)

        async def on_message(self, message):
            ch_id = botstate.bot_config.get("channel_id", "").strip()
            if not ch_id or str(message.channel.id) != ch_id:
                return
            cfg = _host_cfg()
            sig = _FS_SIGNATURE_RE.search(message.content or "")
            own_unsigned = (message.author == self.user and not sig)
            author = sig.group(1).strip() if sig else message.author.display_name

            # ── 0. Accès : personnes bloquées / non autorisées -> 🚫, rien d'autre ──
            if not own_unsigned:
                allowed, why = check_access(None if sig else message.author.id, author, cfg)
                if not allowed:
                    log(f"[BOT] Message de {author} refusé ({why})")
                    await _safe_react(message, "🚫")
                    return

            # ── 1. Commandes de contrôle (pas des overlays : actives même en « ne pas déranger ») ──
            cmd = message.content.strip().lower()
            if cmd == "!skip":
                skip_to_next_overlay()
                log("[BOT] Skip : passage au suivant")
                return
            if cmd == "!clear":
                clear_overlay()
                if _rotation_state["orig"]:
                    threading.Thread(target=restore_screens, daemon=True).start()
                log("[BOT] Clear : queue videe")
                return
            if cmd in _HELP_TRIGGERS:
                if not own_unsigned:
                    await self._send_help(message)
                return

            # GIF envoyés depuis l'onglet GIF : signés « -# 🎞 <pseudo> via FileScreen »,
            # postés par le bot -> on les affiche aussi, au nom du vrai expéditeur.
            if own_unsigned: return

            # ── 2. Ne pas déranger : ignoré (pas de mise en file) ──
            if dnd_active():
                log(f"[BOT] Message de {author} ignoré (ne pas déranger)")
                await _safe_react(message, "🔕")
                return

            avatar_url = "" if sig else (str(message.author.display_avatar.url) if message.author.display_avatar else "")
            msg_text   = _FS_SIGNATURE_RE.sub("", message.content or "").strip()
            sent_ts    = message.created_at.timestamp()
            log(f"[BOT] {author}: {msg_text[:60]}")

            # ── Commande mal tapée (!chtue -> « tu voulais dire !chute ? ») ──
            unknown = find_unknown_commands(msg_text)
            if unknown:
                await _safe_react(message, "❓")
                tips = " ; ".join(f"{u['token']} — tu voulais dire {u['suggestion']} ?" for u in unknown[:3])
                if not await self._already_answered(message):
                    await _safe_reply(message, f"Commande inconnue : {tips}")
                msg_text = strip_unknown_commands(msg_text, unknown)
                has_media = bool(message.attachments or getattr(message, "stickers", None)
                                 or message.embeds or _URL_RE.search(msg_text)
                                 or _CUSTOM_EMOJI_RE.search(msg_text))
                if not has_media and not parse_commands(msg_text, {str(u.id): u.display_name.lower()
                                                                  for u in message.mentions})[5]:
                    return                      # que des commandes inconnues : pas d'overlay vide

            fb = _Feedback(message, asyncio.get_running_loop(), self.user)   # ⏳ / ✅ / ❌

            # Les <@id> du message sont toujours présents dans message.mentions
            mention_map = {str(u.id): u.display_name.lower() for u in message.mentions}

            # ── Rotation des écrans (!vertical / !envers / !horizontal) ────
            angle = parse_rotation(msg_text)
            if angle is not None:
                targets = parse_commands(msg_text, mention_map)[0]
                me = botstate.bot_config.get("username", "").strip().lower()
                if targets and me not in targets:
                    log(f"[ECRAN] Rotation ignorée (cible : {targets})"); return
                if angle == 0:
                    threading.Thread(target=restore_screens, daemon=True).start(); return
                if not botstate.bot_config.get("allow_screen_rotation", False):
                    log(f"[ECRAN] Rotation demandée par {author} refusée : option désactivée"); return
                secs = SCREEN_ROTATION_LONG_S if re.search(r'!long\b', msg_text) else SCREEN_ROTATION_S
                threading.Thread(target=rotate_screens, args=(angle, secs), daemon=True).start()
                overlay_instance.show({"type": "text", "author": author, "avatar_url": avatar_url,
                                       "text": f"🔄 Écran tourné ! Retour automatique dans {secs} s",
                                       "sent_timestamp": sent_ts, "mention_map": {}}, botstate.bot_config,
                                      feedback=fb)
                return

            def _push(payload):
                payload["sent_timestamp"] = sent_ts
                payload["mention_map"]    = mention_map
                overlay_instance.show(payload, botstate.bot_config, feedback=fb)

            # Texte transmis avec le média : sans les liens, mais avec toutes les
            # commandes (@pseudo, !anim, #modif, !long, !muet…) pour qu'elles s'appliquent
            # aussi aux GIF Tenor / Giphy / liens directs (avant elles étaient perdues).
            media_text = _strip_urls(msg_text)
            loop = asyncio.get_running_loop()

            def _push_media(kind, url, text=None):
                key = "video_url" if kind in ("video", "gifv") else "image_url"
                _push({"type": kind, "author": author, key: url, "avatar_url": avatar_url,
                       "text": media_text if text is None else text})
                log(f"[BOT] Média {kind} : {url[:90]}")

            # NB : un « image » animé (WebP/PNG/APNG) est détecté au téléchargement
            # et joué comme un GIF ; un « gif » d'une seule frame s'affiche en image.

            # ── 1. Pièces jointes ──────────────────────────────────────────
            for att in message.attachments:
                ext   = os.path.splitext(att.filename.lower())[1]
                ctype = (att.content_type or "").lower()
                if ext in GIF_EXTS or ctype.startswith("image/gif"):
                    _push_media("gif", att.url); return
                if ext in IMAGE_EXTS or ctype.startswith("image/"):
                    _push_media("image", att.url); return
                if ext in VIDEO_EXTS or ctype.startswith("video/"):
                    _push_media("video", att.url); return

            # ── 2. Stickers (GIF / APNG animés, PNG) ───────────────────────
            for st in getattr(message, "stickers", []) or []:
                fmt = str(getattr(st, "format", "")).lower()
                if "lottie" in fmt:
                    continue           # format vectoriel non affichable
                st_url = str(getattr(st, "url", "") or "")
                if st_url:
                    _push_media("gif" if "gif" in fmt else "image", st_url); return

            # ── 3. Embeds Discord (gifv = GIF du sélecteur, Tenor, Giphy, Klipy, Imgur…) ─
            async def _from_embeds(embeds):
                for emb in embeds:
                    emb_type = (emb.type or "").lower()
                    emb_url  = str(emb.url or "")
                    vid_url  = ""
                    if emb.video:
                        vid_url = str(emb.video.proxy_url or emb.video.url or "")
                    thumb = str(emb.thumbnail.url) if (emb.thumbnail and emb.thumbnail.url) else ""
                    if emb_type == "gifv":
                        gif_url = None
                        if _url_ext(emb_url) == ".gif":
                            gif_url = emb_url
                        elif _is_tenor(emb_url):
                            gif_url = await loop.run_in_executor(None, _resolve_tenor_gif, emb_url)
                        elif _is_giphy(emb_url):
                            gif_url = _giphy_gif_url(emb_url)
                        if not gif_url and _url_ext(thumb) == ".gif":
                            gif_url = thumb
                        if gif_url:
                            _push_media("gif", gif_url); return True
                        if vid_url:        # GIF au format vidéo : joué en boucle, sans son
                            _push_media("gifv", vid_url); return True
                        if thumb or emb_url:
                            _push_media("image", thumb or emb_url); return True
                    elif emb_type == "image":
                        img_u = thumb or (str(emb.image.url) if (emb.image and emb.image.url) else "")
                        if img_u:
                            _push_media("gif" if _url_ext(img_u) in GIF_EXTS else "image", img_u); return True
                return False

            if await _from_embeds(message.embeds):
                return

            # ── 4. Liens dans le texte ─────────────────────────────────────
            # (Discord ajoute souvent l'embed Tenor/Giphy APRÈS l'envoi du message :
            #  on résout donc aussi les liens directement.)
            for url in _URL_RE.findall(msg_text):
                url = url.rstrip(".,!?)>")
                if _DISCORD_CDN_RE.search(url) and "ex=" not in url:
                    url = await self._refresh_cdn_url(url)
                ext = _url_ext(url)
                gif_site = _is_tenor(url) or _is_giphy(url)
                if ext in GIF_EXTS:
                    _push_media("gif", url); return
                if ext in VIDEO_EXTS and gif_site:
                    _push_media("gifv", url); return
                if ext in IMAGE_EXTS:
                    _push_media("image", url); return
                if ext in VIDEO_EXTS:
                    _push_media("video", url); return
                if _is_tenor(url):
                    gif_url = await loop.run_in_executor(None, _resolve_tenor_gif, url)
                    if gif_url:
                        _push_media("gif", gif_url); return
                    continue
                if _is_giphy(url):
                    gif_url = _giphy_gif_url(url)
                    if gif_url:
                        _push_media("gif", gif_url); return
                    continue
                try:
                    def _do_head(u=url):
                        s = _get_session()
                        return s.head(u, timeout=5, allow_redirects=True).headers.get("Content-Type","").lower()
                    ctype = await loop.run_in_executor(None, _do_head)
                    if ctype.startswith("image/gif"):
                        _push_media("gif", url); return
                    if ctype.startswith("image/"):
                        _push_media("image", url); return
                    if ctype.startswith("video/"):
                        _push_media("video", url); return
                    if "html" in ctype or not ctype:
                        # page d'un site de GIF (Klipy, Imgur…) : son aperçu og:image .gif
                        res = await loop.run_in_executor(None, _page_gif_url, url)
                        if res:
                            _push_media(res[0], res[1]); return
                except Exception: pass

            # ── 4 bis. Lien non résolu : Discord ajoute l'embed (Klipy, Tenor…) quelques
            # secondes APRÈS le message, et Klipy refuse la lecture directe de ses pages
            # (403). On relit le message jusqu'à ce que l'embed apparaisse.
            if _URL_RE.search(msg_text) and not message.attachments:
                for delay in (1.0, 1.5, 2.0, 2.5):
                    await asyncio.sleep(delay)
                    try:
                        fresh = await message.channel.fetch_message(message.id)
                    except Exception as e:
                        log(f"[BOT] Relecture du message impossible : {e}"); break
                    if fresh.embeds:
                        if await _from_embeds(fresh.embeds):
                            log("[BOT] Média trouvé dans l'embed ajouté après coup")
                            return
                        break          # embed présent mais sans média (site, vidéo…)

            # ── 5. Emoji personnalisé (animé ou non) envoyé seul ───────────
            emoji_url = _emoji_only_url(msg_text)
            if emoji_url:
                _push_media("gif" if ".gif" in emoji_url else "image", emoji_url,
                            text=_CUSTOM_EMOJI_RE.sub('', media_text).strip()); return

            if msg_text and botstate.bot_config.get("show_text", True):
                _push({"type":"text","author":author,"text":msg_text,"avatar_url":avatar_url})

            await self.process_commands(message)

    def run():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        botstate.bot_loop = loop
        failed = False
        try:
            botstate.bot = MemedropBot()
            loop.run_until_complete(botstate.bot.start(token))
        except asyncio.CancelledError:
            pass
        except discord.LoginFailure:
            failed = True
            log("[BOT] Token refusé par Discord")
            _status("error", MSG_TOKEN_INVALID)
        except discord.PrivilegedIntentsRequired:
            failed = True
            log("[BOT] Intent « Message Content » non activé")
            _status("error", MSG_INTENT_MISSING)
        except Exception as e:
            failed = True
            log(f"[BOT] Erreur run: {e}")
            _status("error", f"Connexion impossible : {e}")
        finally:
            try:
                pending = asyncio.all_tasks(loop)
                for task in pending:
                    task.cancel()
                if pending:
                    loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
            except Exception:
                pass
            try:
                loop.close()
            except Exception:
                pass
            log("[BOT] Loop ferme proprement.")
            _bot_lock.release()   # ← libéré ici, une fois tout arrêté
            if not failed:
                _status("off", "")

    threading.Thread(target=run, daemon=True).start()
    return True

def stop_bot():
    if botstate.bot and botstate.bot_loop and not botstate.bot_loop.is_closed():
        future = asyncio.run_coroutine_threadsafe(botstate.bot.close(), botstate.bot_loop)
        try:
            future.result(timeout=5)
        except Exception:
            pass
