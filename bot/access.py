"""Personnes autorisées / bloquées."""

import re


# ── Personnes autorisées / bloquées (par ID Discord ; le pseudo n'est qu'une info) ──
ACCESS_BLOCKLIST = "blocklist"       # défaut : tout le monde sauf les bloqués
ACCESS_ALLOWLIST = "allowlist"       # seulement les personnes autorisées

def check_access(user_id, name, cfg):
    """(autorisé ?, raison). `user_id` est None pour un GIF envoyé via l'appli (signé par un
    pseudo, posté par le bot) : on compare alors le pseudo."""
    def _match(entries):
        for e in entries or []:
            if user_id is not None:
                if str(e.get("id", "")).strip() == str(user_id):
                    return True
            elif name and str(e.get("name", "")).strip().lower() == name.strip().lower():
                return True
        return False
    if _match(cfg.get("blocked_users")):
        return False, "bloqué"
    if cfg.get("access_mode", ACCESS_BLOCKLIST) == ACCESS_ALLOWLIST:
        me = str(cfg.get("username", "")).strip().lower()
        if user_id is None and name and me and name.strip().lower() == me:
            return True, ""          # mes propres GIF envoyés depuis l'appli
        if not _match(cfg.get("allowed_users")):
            return False, "non autorisé"
    return True, ""

def access_add(cfg, kind, user_id, name=""):
    """Ajoute (ou met à jour le pseudo de) une personne. kind : 'blocked' | 'allowed'.
    Retourne False si l'ID n'est pas un identifiant Discord valide."""
    uid = re.sub(r"\D", "", str(user_id or ""))
    if not (15 <= len(uid) <= 22):
        return False
    key = "blocked_users" if kind == "blocked" else "allowed_users"
    lst = [e for e in cfg.get(key, []) if str(e.get("id")) != uid]
    lst.append({"id": uid, "name": (name or "").strip()})
    cfg[key] = lst
    return True

def access_remove(cfg, kind, user_id):
    key = "blocked_users" if kind == "blocked" else "allowed_users"
    cfg[key] = [e for e in cfg.get(key, []) if str(e.get("id")) != str(user_id)]
