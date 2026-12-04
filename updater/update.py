"""Mise à jour automatique via les releases GitHub."""

import threading
import json
import os
import re
import tempfile
from datetime import datetime

from bot.client import stop_bot
import theme
from config import APP_VERSION, log, save_config


# URL de l'API GitHub Releases
_GITHUB_API_URL = "https://api.github.com/repos/MaximeMarechal22/FileScreen/releases/latest"
# ── auto-update ───────────────────────────────────────────────────────────
_GITHUB_RELEASES_PAGE   = "https://github.com/MaximeMarechal22/FileScreen/releases/latest"
UPDATE_CHECK_INTERVAL_S = 6 * 3600     # vérification périodique : toutes les 6 h
_update_state = {
    "checking":   False,   # une vérification est en cours
    "popup_open": False,   # une pop-up de MàJ est déjà affichée
    "dismissed":  None,    # version refusée ("Plus tard") : pas de re-pop-up auto
    "last_check": None,    # datetime de la dernière vérification réussie
    "latest":     None,    # dict de la dernière release trouvée
}

def _version_tuple(v):
    """Convertit 'v2.4.0' / '2.4' / '2.4.0-beta' en tuple comparable (2, 4, 0)."""
    try:
        core = str(v).strip().lstrip("vV").split("-")[0].split("+")[0]
        parts = [int(x) for x in re.findall(r"\d+", core)][:4]
        while len(parts) < 3:
            parts.append(0)
        return tuple(parts)
    except Exception:
        return (0, 0, 0)

def _fetch_latest_release():
    """Interroge l'API GitHub. Retourne un dict décrivant la dernière release."""
    import urllib.request as _ur
    req = _ur.Request(_GITHUB_API_URL, headers={
        "User-Agent": f"FileScreen-Updater/{APP_VERSION}",
        "Accept":     "application/vnd.github+json",
    })
    with _ur.urlopen(req, timeout=10) as r:
        data = json.loads(r.read().decode("utf-8"))

    installer_url, installer_size = None, 0
    for asset in data.get("assets", []):
        if asset.get("name", "").lower().endswith(".exe"):
            installer_url  = asset.get("browser_download_url")
            installer_size = int(asset.get("size") or 0)
            break
    return {
        "version":        data.get("tag_name", "").strip().lstrip("vV"),
        "installer_url":  installer_url,
        "installer_size": installer_size,
        "notes":          (data.get("body") or "").strip(),
        "page":           data.get("html_url") or _GITHUB_RELEASES_PAGE,
    }

def check_for_update(root_window, manual=False, on_result=None):
    """Recherche une mise à jour dans un thread.

    manual=False : silencieux ; pop-up uniquement si une version plus récente
                   existe et n'a pas été refusée pendant cette session.
    manual=True  : pop-up dès qu'une MàJ existe (même refusée avant).
    on_result(status, info) est appelé sur le thread Tk avec status parmi
    "update", "uptodate", "error", "busy".
    """
    def _deliver(status, info):
        def _ui():
            if on_result:
                try: on_result(status, info)
                except Exception: pass
            if status == "update":
                ver = info.get("version")
                if manual or _update_state["dismissed"] != ver:
                    _show_update_popup(root_window, info)
        try: root_window.after(0, _ui)
        except Exception: pass

    if _update_state["checking"]:
        _deliver("busy", {})
        return
    _update_state["checking"] = True

    def _check():
        status, info = "error", {}
        try:
            info = _fetch_latest_release()
            if not info["version"]:
                raise ValueError("aucune release publiée")
            _update_state["last_check"] = datetime.now()
            _update_state["latest"]     = info
            if _version_tuple(info["version"]) > _version_tuple(APP_VERSION):
                status = "update"
                log(f"[UPDATE] Nouvelle version disponible : {info['version']}")
            else:
                status = "uptodate"
                log(f"[UPDATE] FileScreen est à jour ({APP_VERSION})")
        except Exception as e:
            info = {"error": str(e)}
            log(f"[UPDATE] Vérification échouée : {e}")
        finally:
            _update_state["checking"] = False
        _deliver(status, info)

    threading.Thread(target=_check, daemon=True).start()

def schedule_update_checks(app):
    """Vérifie 3 s après le démarrage, puis toutes les UPDATE_CHECK_INTERVAL_S."""
    def _tick():
        try:
            if not app.winfo_exists():
                return
        except Exception:
            return
        if getattr(app, "config_data", {}).get("auto_update_check", True):
            check_for_update(app, manual=False,
                             on_result=getattr(app, "_on_update_result", None))
        app.after(UPDATE_CHECK_INTERVAL_S * 1000, _tick)
    app.after(3000, _tick)

def _save_app_config(root):
    """Sauvegarde la config de l'app (token, salon…) avant de la fermer."""
    cfg = getattr(root, "config_data", None)
    if cfg:
        try:
            save_config(cfg)
            log("[UPDATE] Configuration sauvegardée (token et salon conservés)")
        except Exception as e:
            log(f"[UPDATE] Sauvegarde config impossible : {e}")

def _show_update_popup(root, info):
    """Pop-up customtkinter proposant la MàJ."""
    if _update_state["popup_open"]:
        return
    try:
        import customtkinter as _ctk_up
    except ImportError:
        return
    import webbrowser

    new_version = info.get("version", "?")
    notes       = info.get("notes", "")
    accent      = getattr(theme, "C_RED", "#e63333")
    accent_h    = getattr(theme, "C_RED_H", accent)

    _update_state["popup_open"] = True
    popup = _ctk_up.CTkToplevel(root)
    popup.title("Mise à jour disponible")
    popup.geometry("440x360" if notes else "440x210")
    popup.resizable(False, False)
    popup.attributes("-topmost", True)
    popup.lift()
    popup.after(150, lambda: (popup.grab_set(), popup.focus_force()) if popup.winfo_exists() else None)

    def _close(dismiss=False):
        if dismiss:
            _update_state["dismissed"] = new_version
        _update_state["popup_open"] = False
        try: popup.grab_release()
        except Exception: pass
        try: popup.destroy()
        except Exception: pass
    popup.protocol("WM_DELETE_WINDOW", lambda: _close(dismiss=True))

    _ctk_up.CTkLabel(
        popup, text=f"🎉  FileScreen {new_version} est disponible !",
        font=_ctk_up.CTkFont(size=15, weight="bold"),
    ).pack(pady=(22, 4))
    _ctk_up.CTkLabel(
        popup, text=f"Version installée : {APP_VERSION}", text_color="gray",
    ).pack()

    if notes:
        box = _ctk_up.CTkTextbox(popup, width=390, height=130, wrap="word",
                                 font=_ctk_up.CTkFont(size=11))
        box.insert("1.0", notes[:4000])
        box.configure(state="disabled")
        box.pack(pady=(10, 0))

    hint = ("L'installeur sera téléchargé puis lancé automatiquement.\n"
            "Ton token, l'ID du salon et tes réglages sont conservés.")
    if not info.get("installer_url"):
        hint = "Aucun installeur .exe dans cette release :\nla page de téléchargement va s'ouvrir."
    _ctk_up.CTkLabel(
        popup, text=hint, text_color="gray", font=_ctk_up.CTkFont(size=11),
    ).pack(pady=(8, 0))

    def do_update():
        _close()
        if info.get("installer_url"):
            _download_and_run_installer(root, info)
        else:
            webbrowser.open(info.get("page") or _GITHUB_RELEASES_PAGE)

    btn_frame = _ctk_up.CTkFrame(popup, fg_color="transparent")
    btn_frame.pack(pady=14)
    _ctk_up.CTkButton(btn_frame, text="Mettre à jour", fg_color=accent,
                      hover_color=accent_h, command=do_update).pack(side="left", padx=10)
    _ctk_up.CTkButton(btn_frame, text="Plus tard", fg_color="gray40", hover_color="gray30",
                      command=lambda: _close(dismiss=True)).pack(side="left", padx=10)


def _download_and_run_installer(root, info):
    """Télécharge l'installeur avec une barre de progression, le lance, puis ferme l'app.
    La config (token, salon…) est sauvegardée AVANT le lancement de l'installeur."""
    try:
        import customtkinter as _ctk_dl
    except ImportError:
        return
    import webbrowser

    url      = info["installer_url"]
    version  = info.get("version", "")
    expected = int(info.get("installer_size") or 0)
    accent   = getattr(theme, "C_RED", "#e63333")

    prog_win = _ctk_dl.CTkToplevel(root)
    prog_win.title("Mise à jour de FileScreen")
    prog_win.geometry("400x170")
    prog_win.resizable(False, False)
    prog_win.attributes("-topmost", True)
    prog_win.lift()

    lbl = _ctk_dl.CTkLabel(prog_win, text=f"Téléchargement de FileScreen {version}…",
                           font=_ctk_dl.CTkFont(size=13))
    lbl.pack(pady=(22, 8))
    bar = _ctk_dl.CTkProgressBar(prog_win, width=330, progress_color=accent)
    bar.set(0)
    bar.pack()
    pct = _ctk_dl.CTkLabel(prog_win, text="0 %", text_color="gray",
                           font=_ctk_dl.CTkFont(size=11))
    pct.pack(pady=(4, 0))
    btn_row = _ctk_dl.CTkFrame(prog_win, fg_color="transparent")
    btn_row.pack(pady=8)

    def _ui(fn, *a):
        try: prog_win.after(0, fn, *a)
        except Exception: pass

    def _progress(frac):
        try:
            bar.set(frac); pct.configure(text=f"{int(frac * 100)} %")
        except Exception: pass

    def _fail(msg):
        try:
            lbl.configure(text=msg)
            pct.configure(text="Tu peux aussi la télécharger à la main.")
            _ctk_dl.CTkButton(btn_row, text="Ouvrir la page", width=130, fg_color=accent,
                              command=lambda: webbrowser.open(info.get("page") or _GITHUB_RELEASES_PAGE)
                              ).pack(side="left", padx=6)
            _ctk_dl.CTkButton(btn_row, text="Fermer", width=100, fg_color="gray40",
                              hover_color="gray30", command=prog_win.destroy
                              ).pack(side="left", padx=6)
        except Exception: pass

    def _dl():
        dest = os.path.join(tempfile.gettempdir(), f"FileScreen_Setup_{version}.exe")
        part = dest + ".part"
        try:
            import urllib.request as _ur
            req = _ur.Request(url, headers={"User-Agent": f"FileScreen-Updater/{APP_VERSION}"})
            with _ur.urlopen(req, timeout=30) as resp:
                total = int(resp.headers.get("Content-Length") or 0) or expected
                downloaded = 0
                with open(part, "wb") as f:
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        f.write(chunk)
                        downloaded += len(chunk)
                        if total:
                            _ui(_progress, min(1.0, downloaded / total))
            if expected and downloaded != expected:
                raise IOError(f"taille inattendue ({downloaded} / {expected} octets)")
            os.replace(part, dest)
            _ui(_launch, dest)
        except Exception as e:
            log(f"[UPDATE] Échec téléchargement : {e}")
            try: os.remove(part)
            except Exception: pass
            _ui(_fail, "Erreur lors du téléchargement de la mise à jour.")

    def _launch(installer_path):
        # 1) Sauvegarde de la config (token + ID salon) AVANT de lancer l'installeur
        _save_app_config(root)
        # 2) Lancement via ShellExecute : gère l'élévation UAC si l'installeur la demande
        try:
            os.startfile(installer_path)
        except Exception as e:
            log(f"[UPDATE] Lancement installeur impossible : {e}")
            _fail("Impossible de lancer l'installeur.")
            return
        try: prog_win.destroy()
        except Exception: pass
        # 3) Fermeture propre de FileScreen pour libérer les fichiers à remplacer
        try: stop_bot()
        except Exception: pass
        quit_fn = getattr(root, "_quit_app", None)
        root.after(600, quit_fn if callable(quit_fn) else root.destroy)

    threading.Thread(target=_dl, daemon=True).start()
