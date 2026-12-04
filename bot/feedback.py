"""Retours visuels Discord (réactions, réponses)."""

import asyncio

from config import log
from libs import discord


# ── Réactions Discord : ⏳ en file, ✅ affiché, ❌ échec, ❓ commande inconnue,
#    🔕 ne pas déranger, 🚫 refusé. Une erreur (permission manquante…) est loggée, jamais fatale.
async def _safe_react(message, emoji):
    try:
        await message.add_reaction(emoji)
    except Exception as e:
        log(f"[REACTION] {emoji} impossible (permission « Ajouter des réactions » ?) : {e}")

async def _safe_reply(message, text):
    try:
        await message.reply(text, mention_author=False,
                            allowed_mentions=discord.AllowedMentions.none())
    except Exception as e:
        log(f"[BOT] Réponse impossible : {e}")

def _log_react_result(fut):
    try:
        exc = fut.exception()
    except BaseException:
        return
    if exc is not None:
        log(f"[REACTION] Échec : {exc}")

class _Feedback:
    """Retour visuel sur le message Discord d'origine, déclenché depuis n'importe quel thread."""
    def __init__(self, message, loop, own_user):
        self.message, self.loop, self.own_user = message, loop, own_user
        self._pending = False            # ⏳ posé

    def _run(self, coro):
        lp = self.loop
        try:
            if lp is None or lp.is_closed():
                coro.close(); return
            asyncio.run_coroutine_threadsafe(coro, lp).add_done_callback(_log_react_result)
        except Exception as e:
            log(f"[REACTION] Impossible de planifier : {e}")

    def _add(self, emoji):
        self._run(self.message.add_reaction(emoji))

    def _remove_pending(self):
        if self._pending:
            self._pending = False
            self._run(self.message.remove_reaction("⏳", self.own_user))

    def queued(self):                    # ⏳ un autre overlay est en cours
        self._pending = True
        self._add("⏳")
    def shown(self):                     # ✅ affiché (⏳ retiré)
        self._remove_pending(); self._add("✅")
    def failed(self):                    # ❌ média illisible…
        self._remove_pending(); self._add("❌")
    def cancelled(self):                 # retiré de la file / ignoré : on enlève juste le ⏳
        self._remove_pending()
