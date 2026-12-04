"""Assistant de configuration (premier lancement)."""

import tkinter as tk
import threading

from bot.setup import DEVPORTAL_URL, INVITE_PERMISSIONS, build_invite_url, parse_channel_id, test_bot_connection
from config import _BRAND_TOKEN, log, save_config
from libs import ctk
from theme import C_BG, C_BORD, C_CARD2, C_GREEN, C_MUTED, C_SUB, C_TEXT, C_TOPBAR, _FONT
from bot import state as botstate
import theme


class WizardMixin:
    # ═════════════════════════════════════════════════════
    #  ASSISTANT DE CONFIGURATION (bot perso) — pas à pas
    #  S'ouvre seul si aucun token / salon n'est configuré ; accessible
    #  ensuite depuis l'onglet Connexion.
    # ═════════════════════════════════════════════════════
    def _open_setup_wizard(self):
        import webbrowser
        old = getattr(self, "_wz_win", None)
        try:
            if old is not None and old.winfo_exists():
                old.lift(); old.focus_force(); return
        except Exception: pass
        win = ctk.CTkToplevel(self)
        win.title("Assistant de configuration — FileScreen")
        win.geometry("580x640")
        win.resizable(False, False)
        win.configure(fg_color=C_BG)
        win.transient(self)
        self._wz_win = win
        v = {"app_id": tk.StringVar(), "token": tk.StringVar(value=""),
             "channel": tk.StringVar(value=self.config_data.get("channel_id", "")), "tested": False}
        if self.config_data.get("token", "") and self.config_data.get("token", "") != _BRAND_TOKEN:
            v["token"].set(self.config_data.get("token", ""))
        steps = ["Créer le bot", "Message Content", "Inviter le bot", "Token", "Salon", "Tester"]
        state = {"i": 0}

        head = tk.Frame(win, bg=C_TOPBAR); head.pack(fill="x")
        lbl_title = tk.Label(head, text="", font=(_FONT, 15, "bold"), fg=C_TEXT, bg=C_TOPBAR, anchor="w")
        lbl_title.pack(fill="x", padx=20, pady=(14, 0))
        lbl_step = tk.Label(head, text="", font=(_FONT, 9), fg=C_MUTED, bg=C_TOPBAR, anchor="w")
        lbl_step.pack(fill="x", padx=20, pady=(0, 12))
        body = tk.Frame(win, bg=C_BG); body.pack(fill="both", expand=True, padx=22, pady=14)
        foot = tk.Frame(win, bg=C_BG); foot.pack(fill="x", padx=22, pady=(0, 16))
        btn_prev = ctk.CTkButton(foot, text="◀  Précédent", width=120, height=36, fg_color=C_CARD2,
                                 hover_color=C_BORD, corner_radius=10, font=(_FONT, 12))
        btn_prev.pack(side="left")
        btn_next = ctk.CTkButton(foot, text="Suivant  ▶", width=140, height=36, fg_color=theme.C_RED,
                                 hover_color=theme.C_RED_H, corner_radius=10, font=(_FONT, 12, "bold"))
        btn_next.pack(side="right")

        def _text(txt, color=None, bold=False, pady=(0, 8)):
            tk.Label(body, text=txt, font=(_FONT, 11, "bold" if bold else "normal"), fg=color or C_SUB,
                     bg=C_BG, anchor="w", justify="left", wraplength=520).pack(fill="x", pady=pady)

        def _link(url, label=None):
            l = tk.Label(body, text=label or url, font=(_FONT, 11, "underline"), fg="#5b9bff", bg=C_BG,
                         cursor="hand2", anchor="w", wraplength=520, justify="left")
            l.pack(fill="x", pady=(0, 8))
            l.bind("<Button-1>", lambda e, u=url: webbrowser.open(u))
            return l

        def _entry(var, placeholder, show=None):
            e = ctk.CTkEntry(body, textvariable=var, placeholder_text=placeholder, height=40,
                             fg_color=C_CARD2, border_color=C_BORD, font=(_FONT, 12), show=show or "")
            e.pack(fill="x", pady=(0, 8)); return e

        def _render():
            i = state["i"]
            for w in body.winfo_children():
                w.destroy()
            lbl_title.configure(text=steps[i])
            lbl_step.configure(text=f"Étape {i + 1} sur {len(steps)}")
            btn_prev.configure(state="normal" if i else "disabled")
            btn_next.configure(text="Enregistrer et fermer" if i == len(steps) - 1 else "Suivant  ▶")
            if i == 0:
                _text("1) Crée une application et un bot sur le portail développeur Discord.", bold=True, color=C_TEXT)
                _link(DEVPORTAL_URL)
                _text("• Clique sur « New Application », donne-lui un nom (ex : FileScreen).\n"
                      "• Dans le menu de gauche, ouvre l'onglet « Bot » : le bot existe déjà "
                      "(sinon « Add Bot »).")
            elif i == 1:
                _text("2) Active l'intent « Message Content ».", bold=True, color=C_TEXT)
                _text("Sans lui, le bot ne peut pas lire le texte ni les liens des messages.\n\n"
                      "• Onglet « Bot » › section « Privileged Gateway Intents ».\n"
                      "• Active « MESSAGE CONTENT INTENT ».\n"
                      "• Clique sur « Save Changes » (en bas de la page).")
                _link(DEVPORTAL_URL, "Ouvrir le portail développeur")
            elif i == 2:
                _text("3) Invite le bot sur ton serveur.", bold=True, color=C_TEXT)
                _text("Colle l'identifiant de l'application (onglet « General Information » › Application ID) :")
                e = _entry(v["app_id"], "Ex : 123456789012345678")
                out = tk.Frame(body, bg=C_BG); out.pack(fill="x")
                def _upd(*_):
                    if not out.winfo_exists(): return
                    for w in out.winfo_children(): w.destroy()
                    url = build_invite_url(v["app_id"].get())
                    if not url:
                        tk.Label(out, text="Saisis l'ID de l'application pour générer le lien.",
                                 font=(_FONT, 10), fg=C_MUTED, bg=C_BG).pack(anchor="w"); return
                    l = tk.Label(out, text="➜ Ouvrir le lien d'invitation", font=(_FONT, 11, "underline"),
                                 fg="#5b9bff", bg=C_BG, cursor="hand2", anchor="w")
                    l.pack(fill="x", pady=(0, 4))
                    l.bind("<Button-1>", lambda ev, u=url: webbrowser.open(u))
                    def _copy(u=url):
                        self.clipboard_clear(); self.clipboard_append(u); self._toast("Lien copié")
                    ctk.CTkButton(out, text="Copier le lien", width=120, height=28, fg_color=C_CARD2,
                                  hover_color=C_BORD, corner_radius=8, font=(_FONT, 11),
                                  command=_copy).pack(anchor="w", pady=(0, 8))
                v["app_id"].trace_add("write", _upd); _upd()
                perms = "\n".join(f"  ✓ {lab}  ({name})" for name, _b, lab in INVITE_PERMISSIONS)
                _text("Permissions demandées (le strict minimum, jamais « Administrator ») :\n" + perms,
                      pady=(8, 0))
            elif i == 3:
                _text("4) Colle le token du bot.", bold=True, color=C_TEXT)
                _text("Portail développeur › onglet « Bot » › « Reset Token » › « Copy ».\n"
                      "Ne le partage jamais : il donne le contrôle du bot. FileScreen le range dans "
                      "le Gestionnaire d'identifiants Windows.")
                _entry(v["token"], "Colle ton token ici…", show="*")
            elif i == 4:
                _text("5) Colle l'ID du salon à écouter.", bold=True, color=C_TEXT)
                _text("• Discord › Paramètres utilisateur › Avancés › active le « Mode développeur ».\n"
                      "• Clic droit sur le salon › « Copier l'identifiant du salon ».\n"
                      "(Un lien de salon collé en entier fonctionne aussi.)")
                _entry(v["channel"], "Ex : 1234567890123456789")
            else:
                _text("6) Teste la connexion.", bold=True, color=C_TEXT)
                _text("Le test se connecte au bot, vérifie l'intent Message Content, l'accès au salon et "
                      "les permissions.")
                res = tk.Frame(body, bg=C_BG); res.pack(fill="x", pady=(6, 0))
                def _show(ok, lines):
                    for w in res.winfo_children(): w.destroy()
                    v["tested"] = ok
                    col = {"ok": C_GREEN, "warn": "#f59e0b", "error": theme.C_RED}
                    ico = {"ok": "✓", "warn": "⚠", "error": "✗"}
                    for lv, t in lines:
                        tk.Label(res, text=f"{ico[lv]}  {t}", font=(_FONT, 11), fg=col[lv], bg=C_BG,
                                 anchor="w", justify="left", wraplength=520).pack(fill="x", pady=2)
                    tk.Label(res, text="Tout est bon : tu peux enregistrer." if ok else
                             "Corrige le point signalé (bouton « Précédent »), puis reteste.",
                             font=(_FONT, 11, "bold"), fg=C_GREEN if ok else theme.C_RED, bg=C_BG,
                             anchor="w").pack(fill="x", pady=(8, 0))
                def _run_test():
                    for w in res.winfo_children(): w.destroy()
                    tk.Label(res, text="Connexion en cours…", font=(_FONT, 11), fg=C_SUB,
                             bg=C_BG).pack(anchor="w")
                    tok, ch = v["token"].get(), v["channel"].get()
                    def _work():
                        ok, lines = test_bot_connection(tok, ch)
                        try: self.after(0, lambda: res.winfo_exists() and _show(ok, lines))
                        except Exception: pass
                    threading.Thread(target=_work, daemon=True).start()
                ctk.CTkButton(body, text="🔌  Tester la connexion", height=40, fg_color=theme.C_RED,
                              hover_color=theme.C_RED_H, corner_radius=10, font=(_FONT, 12, "bold"),
                              command=_run_test).pack(fill="x", pady=(4, 0))
                res.lift()

        def _prev():
            if state["i"] > 0:
                state["i"] -= 1; _render()

        def _next():
            if state["i"] < len(steps) - 1:
                state["i"] += 1; _render(); return
            token = v["token"].get().strip().strip('"')
            channel = parse_channel_id(v["channel"].get()) or ""
            if not token or not channel:
                self._toast("Token et ID du salon requis (étapes 4 et 5)", error=True); return
            self.config_data["token"] = token
            self.config_data["channel_id"] = channel
            save_config(self.config_data)
            botstate.bot_config.update(self.config_data)
            log("[CONFIG] Configuration enregistrée par l'assistant")
            win.destroy()
            if self._active_tab == "Connexion":
                self._switch_tab("Connexion")
            if not self.bot_running:
                self._toggle_bot()
            else:
                self._toast("Configuration enregistrée — reconnecte le bot pour l'appliquer")

        btn_prev.configure(command=_prev)
        btn_next.configure(command=_next)
        _render()
        win.after(150, lambda: (win.lift(), win.focus_force()))
