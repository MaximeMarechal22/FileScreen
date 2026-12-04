"""Assistant de premier lancement : lien d'invitation et test de connexion."""

import asyncio
import re

from bot.client import MSG_INTENT_MISSING, MSG_TOKEN_INVALID
from libs import discord


# ════════════════════════════════════════════════════════
#  ASSISTANT DE PREMIER LANCEMENT : lien d'invitation + test de connexion
#  (l'interface de l'assistant est dans la classe de l'appli : _open_setup_wizard)
# ════════════════════════════════════════════════════════
DEVPORTAL_URL = "https://discord.com/developers/applications"

# Permissions minimales du bot (jamais « Administrator »)
INVITE_PERMISSIONS = [          # (nom Discord, bit, libellé français)
    ("View Channel",         1 << 10, "Voir le salon"),
    ("Send Messages",        1 << 11, "Envoyer des messages"),
    ("Read Message History", 1 << 16, "Voir les anciens messages"),
    ("Add Reactions",        1 << 6,  "Ajouter des réactions"),
    ("Embed Links",          1 << 14, "Intégrer des liens"),
    ("Attach Files",         1 << 15, "Joindre des fichiers"),
]
INVITE_PERMISSIONS_VALUE = sum(bit for _n, bit, _l in INVITE_PERMISSIONS)   # 117824

def build_invite_url(app_id):
    """Lien OAuth2 d'invitation du bot (permissions minimales). None si l'ID est invalide."""
    app_id = re.sub(r"\s+", "", str(app_id or ""))
    if not app_id.isdigit() or not (15 <= len(app_id) <= 22):
        return None
    return (f"https://discord.com/oauth2/authorize?client_id={app_id}"
            f"&permissions={INVITE_PERMISSIONS_VALUE}&scope=bot")

def parse_channel_id(text):
    """ID de salon depuis un ID brut ou un lien (…/channels/<serveur>/<salon>). None si invalide."""
    text = re.sub(r"\s+", "", str(text or ""))
    m = re.search(r"/channels/\d+/(\d+)", text)
    if m:
        text = m.group(1)
    return text if text.isdigit() and 15 <= len(text) <= 22 else None

def test_bot_connection(token, channel_id, timeout=25):
    """Se connecte avec ce token, vérifie l'intent Message Content, l'accès au salon et les
    permissions. Bloquant (à lancer dans un thread). Retourne (ok, [(niveau, texte)]),
    niveau : 'ok' | 'warn' | 'error'."""
    lines = []
    token = (token or "").strip().strip('"')
    cid = parse_channel_id(channel_id)
    if not token:
        return False, [("error", "Aucun token saisi")]
    if cid is None:
        return False, [("error", "ID du salon invalide (que des chiffres : clic droit sur le salon "
                                 "› Copier l'identifiant)")]

    async def _go():
        intents = discord.Intents.default()
        intents.message_content = True
        client = discord.Client(intents=intents)
        ready = asyncio.Event()

        @client.event
        async def on_ready():
            ready.set()

        start_task = asyncio.ensure_future(client.start(token))
        ready_task = asyncio.ensure_future(ready.wait())
        try:
            done, _ = await asyncio.wait({start_task, ready_task}, timeout=timeout,
                                         return_when=asyncio.FIRST_COMPLETED)
            if start_task in done:
                start_task.result()              # lève LoginFailure, PrivilegedIntentsRequired…
            if ready_task not in done:
                lines.append(("error", "Délai dépassé : Discord ne répond pas (connexion internet ?)"))
                return False
            lines.append(("ok", f"Token valide — bot « {client.user} »"))
            lines.append(("ok", "Intent « Message Content » activé"))
            try:
                ch = client.get_channel(int(cid)) or await client.fetch_channel(int(cid))
            except discord.NotFound:
                lines.append(("error", "Salon introuvable : vérifie l'ID du salon"))
                return False
            except discord.Forbidden:
                lines.append(("error", "Le bot n'a pas accès à ce salon : invite-le sur le serveur "
                                       "(étape 3) et vérifie ses permissions sur le salon"))
                return False
            lines.append(("ok", f"Salon trouvé : #{getattr(ch, 'name', cid)}"))
            guild = getattr(ch, "guild", None)
            if guild is not None and guild.me is not None:
                perms = ch.permissions_for(guild.me)
                needed = [("view_channel", "Voir le salon", True), ("read_message_history", "Voir les anciens messages", True),
                          ("send_messages", "Envoyer des messages", False), ("add_reactions", "Ajouter des réactions", False),
                          ("embed_links", "Intégrer des liens", False)]
                for attr, label, vital in needed:
                    if not getattr(perms, attr, True):
                        lines.append(("error" if vital else "warn", f"Permission manquante sur ce salon : {label}"))
                if not any(lv == "error" for lv, _t in lines):
                    lines.append(("ok", "Permissions du salon suffisantes"))
            return not any(lv == "error" for lv, _t in lines)
        except discord.LoginFailure:
            lines.append(("error", MSG_TOKEN_INVALID)); return False
        except discord.PrivilegedIntentsRequired:
            lines.append(("error", MSG_INTENT_MISSING)); return False
        except Exception as e:
            lines.append(("error", f"Connexion impossible : {e}")); return False
        finally:
            for t in (start_task, ready_task):
                t.cancel()
            try: await client.close()
            except Exception: pass

    try:
        ok = asyncio.run(_go())
    except Exception as e:
        return False, lines + [("error", f"Test impossible : {e}")]
    return ok, lines
