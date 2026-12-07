"""Registre des commandes (source de vérité), suggestions, aide Discord, tableau du README et parsing des messages."""

import os
import re


# ════════════════════════════════════════════════════════
#  REGISTRE DES COMMANDES — source de vérité unique
#  Alimente : parse_commands (reconnaissance), la réponse de !aide, l'onglet
#  « Commandes » de l'appli et le tableau du README (python main.py --gen-readme).
#
#  Règle des préfixes (celle réellement appliquée par le code) :
#    !  = comportement / action : contrôle (!skip, !clear), animation d'entrée,
#         son, durée, rotation de l'écran, aide.
#    #  = style / apparence du média : taille, retournement, miroir, noir & blanc
#         (+ #1ecran / #2ecrans qui règlent la zone où voyagent les effets).
#    @  = destinataire (ciblage par pseudo).
# ════════════════════════════════════════════════════════
COMMAND_RULE = ("`!` = comportement / action (animation, son, durée, écran, contrôle) · "
                "`#` = style / apparence du média (taille, miroir, noir & blanc, zone des effets) · "
                "`@` = destinataire")

# (identifiant, titre affiché) — l'ordre est celui de l'affichage
COMMAND_CATEGORIES = [
    ("aide",          "Aide"),
    ("controle",      "Contrôle"),
    ("ciblage",       "Ciblage"),
    ("animations",    "Animations"),
    ("modificateurs", "Modificateurs"),
    ("ecrans",        "Écrans"),
    ("son",           "Son & durée"),
]

def _cmd(name, prefix, category, desc, example, aliases=(), arg=""):
    return {"name": name, "prefix": prefix, "category": category, "desc": desc,
            "example": example, "aliases": list(aliases), "arg": arg}

COMMANDS = [
    _cmd("aide",  "!", "aide",     "Affiche cette liste de commandes dans le salon", "!aide", aliases=["help"]),
    _cmd("skip",  "!", "controle", "Ferme l'affichage en cours, passe au suivant", "!skip"),
    _cmd("clear", "!", "controle", "Ferme tout, vide la file d'attente et remet l'écran droit", "!clear"),
    _cmd("pseudo", "@", "ciblage", "Envoie uniquement à ce pseudo (plusieurs @ possibles ; rien = tout le monde)",
         "@alice @bob image.png"),
    _cmd("chute",     "!", "animations", "Tombe du haut avec rebond", "!chute photo.png"),
    _cmd("spin",      "!", "animations", "Arrive en tournant sur lui-même", "!spin meme.gif"),
    _cmd("glitch",    "!", "animations", "Distorsion RGB à l'apparition", "!glitch #nb meme.jpg"),
    _cmd("tremble",   "!", "animations", "Tremble frénétiquement 1,5 s", "!tremble image.png"),
    _cmd("zoom",      "!", "animations", "Zoom brutal depuis le centre", "!zoom image.png"),
    _cmd("yeet",      "!", "animations", "Traverse l'écran (tous tes écrans) en diagonale", "!yeet #petit video.mp4"),
    _cmd("fondu",     "!", "animations", "Apparition en fondu doux", "!fondu image.png"),
    _cmd("flou",      "!", "animations", "Flou progressif avant apparition", "!flou image.png"),
    _cmd("bounce",    "!", "animations", "Rebondit sur les bords des écrans (logo DVD)", "!bounce image.png"),
    _cmd("boomerang", "!", "animations", "File jusqu'au bord et revient", "!boomerang image.png"),
    _cmd("saute",     "!", "animations", "Sautille sur place", "!saute image.png"),
    _cmd("orbite",    "!", "animations", "Tourne en rond", "!orbite image.png"),
    _cmd("grand",    "#", "modificateurs", "80 % de l'écran", "#grand image.png"),
    _cmd("petit",    "#", "modificateurs", "Miniature 180 px", "#petit image.png"),
    _cmd("retourne", "#", "modificateurs", "Image à l'envers", "!tremble #retourne image.png"),
    _cmd("miroir",   "#", "modificateurs", "Effet miroir horizontal", "#miroir image.png"),
    _cmd("nb",       "#", "modificateurs", "Noir et blanc", "#nb image.png"),
    _cmd("2ecrans",  "#", "modificateurs", "Yeet / bounce / boomerang sur tous les écrans", "!bounce #2ecrans image.png"),
    _cmd("1ecran",   "#", "modificateurs", "Yeet / bounce / boomerang sur l'écran principal seulement", "!yeet #1ecran image.png"),
    _cmd("vertical",   "!", "ecrans", "Tourne l'écran à 90° (chez ceux qui l'autorisent, retour auto)", "@alice !vertical"),
    _cmd("envers",     "!", "ecrans", "Met l'écran à l'envers", "!envers !long"),
    _cmd("horizontal", "!", "ecrans", "Remet l'écran droit", "!horizontal"),
    _cmd("rotation",   "!", "ecrans", "Angle au choix : 90, 180 ou 270", "!rotation 270", arg="270"),
    _cmd("fort",  "!", "son", "Son à fond (déjà le cas : le son est bloqué à 100 %)", "!fort meme.mp4"),
    _cmd("muet",  "!", "son", "Affiche sans son", "!muet clip.mp4"),
    _cmd("long",  "!", "son", "Reste 30 secondes (écran tourné : 30 s au lieu de 10 s)", "!long photo.png"),
    _cmd("flash", "!", "son", "Disparaît après 1 seconde", "!flash image.png"),
]

def _names_in(category):
    return {c["name"] for c in COMMANDS if c["category"] == category}

# Index « mot tapé avec son préfixe » -> entrée (alias compris). Le ciblage « @ » n'y figure pas
# (il est libre : n'importe quel pseudo).
COMMAND_INDEX = {}
for _c in COMMANDS:
    if _c["prefix"] == "@":
        continue
    for _n in [_c["name"]] + _c["aliases"]:
        COMMAND_INDEX[_c["prefix"] + _n] = _c
# Noms nus (sans préfixe) -> forme canonique avec le bon préfixe (pour les suggestions)
_COMMAND_NAMES = {}
for _c in COMMANDS:
    if _c["prefix"] != "@":
        for _n in [_c["name"]] + _c["aliases"]:
            _COMMAND_NAMES[_n] = _c["prefix"] + _n

# Messages qui déclenchent la réponse d'aide : !aide, !help…
_HELP_TRIGGERS = {c["prefix"] + n for c in COMMANDS if c["category"] == "aide"
                  for n in [c["name"]] + c["aliases"]}

def command_label(c):
    """Libellé affiché d'une commande : « !rotation 270 », « @pseudo »…"""
    return f"{c['prefix']}{c['name']}" + (f" {c['arg']}" if c.get("arg") else "")

def commands_by_category():
    """[(titre, [entrées])] dans l'ordre d'affichage."""
    return [(title, [c for c in COMMANDS if c["category"] == cat])
            for cat, title in COMMAND_CATEGORIES]

# ── Suggestions pour les commandes mal tapées ─────────────────────────────
_CMD_TOKEN_RE = re.compile(r'(?<!\S)([!#])(\w{3,})')   # mot entier commençant par ! ou #
_SUGGEST_CUTOFF = 0.75   # en dessous : on considère que c'est du texte / un hashtag volontaire

def find_unknown_commands(text):
    """Mots en !xxx / #xxx qui ressemblent à une commande, mais pas à une commande valide.
    Retourne [{"token": "!chtue", "suggestion": "!chute"}, ...] (sans doublon).
    Un mot éloigné de toute commande (« !important », « #soirée ») est ignoré."""
    import difflib
    out, seen = [], set()
    for m in _CMD_TOKEN_RE.finditer(text or ""):
        prefix, word = m.group(1), m.group(2).lower()
        token = prefix + word
        if token in COMMAND_INDEX or token in seen:
            continue
        seen.add(token)
        if word in _COMMAND_NAMES:                       # bon mot, mauvais préfixe (#chute)
            out.append({"token": m.group(0), "suggestion": _COMMAND_NAMES[word]})
            continue
        close = difflib.get_close_matches(word, list(_COMMAND_NAMES), n=1, cutoff=_SUGGEST_CUTOFF)
        if close:
            out.append({"token": m.group(0), "suggestion": _COMMAND_NAMES[close[0]]})
    return out

def strip_unknown_commands(text, unknown):
    """Retire du texte les mots de commande mal tapés (pour ne pas les afficher à l'écran)."""
    for u in unknown:
        text = re.sub(r'(?<!\S)' + re.escape(u["token"]) + r'(?!\w)', '', text)
    return re.sub(r'\s{2,}', ' ', text).strip()

# ── Génération : !aide, README ────────────────────────────────────────────
def build_help_embed_data():
    """Contenu de la réponse à !aide : {"title", "description", "fields": [(nom, texte)]}.
    Respecte les limites d'un embed Discord (description 4096, champ 1024, total 6000)."""
    fields = []
    for title, items in commands_by_category():
        lines = []
        for c in items:
            alias = (" (" + ", ".join(c["prefix"] + a for a in c["aliases"]) + ")") if c["aliases"] else ""
            lines.append(f"`{command_label(c)}`{alias} — {c['desc']}")
        value = "\n".join(lines)
        if len(value) > 1024:
            value = value[:1020].rsplit("\n", 1)[0] + "\n…"
        fields.append((title, value))
    return {"title": "Commandes FileScreen", "description": COMMAND_RULE[:4096], "fields": fields}

def build_help_messages(limit=2000):
    """La même aide en texte brut, découpée en messages de ≤ `limit` caractères
    (repli quand le bot n'a pas la permission d'envoyer des embeds)."""
    data = build_help_embed_data()
    blocks = ["**" + data["title"] + "**\n" + data["description"]]
    blocks += [f"**{n}**\n{v}" for n, v in data["fields"]]
    msgs, cur = [], ""
    for b in blocks:
        b = b[:limit]
        if cur and len(cur) + 2 + len(b) > limit:
            msgs.append(cur); cur = b
        else:
            cur = f"{cur}\n\n{b}" if cur else b
    if cur: msgs.append(cur)
    return msgs

README_MARK_BEGIN = "<!-- COMMANDES:DEBUT -->"
README_MARK_END   = "<!-- COMMANDES:FIN -->"

def build_readme_table():
    """Tableau Markdown des commandes (généré depuis le registre)."""
    rows = ["| Catégorie | Commande | Effet | Exemple |", "|---|---|---|---|"]
    for title, items in commands_by_category():
        for c in items:
            alias = (" (alias " + ", ".join(f"`{c['prefix']}{a}`" for a in c["aliases"]) + ")") if c["aliases"] else ""
            rows.append(f"| {title} | `{command_label(c)}`{alias} | {c['desc']} | `{c['example']}` |")
    return "\n".join(rows)

def update_readme_table(path=None):
    """Réécrit le tableau entre les marqueurs du README. Retourne True si le fichier a changé."""
    path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "README.md")
    with open(path, "r", encoding="utf-8", newline="") as f:
        raw = f.read()
    crlf = "\r\n" in raw                 # on respecte les fins de ligne du fichier
    src = raw.replace("\r\n", "\n")
    pat = re.compile(re.escape(README_MARK_BEGIN) + r".*?" + re.escape(README_MARK_END), re.S)
    if not pat.search(src):
        raise ValueError(f"marqueurs {README_MARK_BEGIN} / {README_MARK_END} absents de {path}")
    block = f"{README_MARK_BEGIN}\n{build_readme_table()}\n{README_MARK_END}"
    new = pat.sub(lambda _m: block, src)
    if new != src:
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(new.replace("\n", "\r\n") if crlf else new)
    return new != src

# ════════════════════════════════════════════════════════
#  PARSING DES COMMANDES
#  Syntaxe supportée dans le message Discord (voir le registre ci-dessus) :
#    @pseudo          → ciblage (tout le monde si absent)
#    !anim            → animation d'entrée (chute, spin, glitch…)
#    #modif           → style : grand, petit, retourne, miroir, nb, 2ecrans, 1ecran
#    !fort  !muet     → volume override
#    !long  !flash    → durée override
# ════════════════════════════════════════════════════════

ANIMATIONS = _names_in("animations")
MODIFIERS  = _names_in("modificateurs")
_SOUND_CMDS = _names_in("son")      # fort / muet / long / flash (leur effet est codé dans parse_commands)

def parse_commands(raw_text, mention_map=None):
    """
    Retourne (targets, animation, modifiers, volume_override, duration_override, clean_text)
    - targets          : liste de pseudos en minuscules ([] = tout le monde)
    - animation        : str ou None
    - modifiers        : set de str
    - volume_override  : float ou None (0.0-1.0)
    - duration_override: int ou None (secondes)
    - clean_text       : texte sans les tokens de commande
    mention_map        : dict {user_id_str: display_name} pour résoudre <@ID>
    """
    targets           = []
    animation         = None
    modifiers         = set()
    volume_override   = None
    duration_override = None

    # Résoudre les mentions Discord <@123456> ou <@!123456> en pseudo
    text = raw_text
    if mention_map:
        def _resolve(m):
            uid = m.group(1).lstrip("!")
            name = mention_map.get(uid, "")
            return f"@{name}" if name else ""
        text = re.sub(r'<@!?(\d+)>', _resolve, text)

    # tokens @pseudo — uniquement si @ est en début de mot (pas dans une adresse email)
    for m in re.finditer(r'(?<!\S)@(\S+)', text):
        val = m.group(1).lower().strip(".,!?")
        # Ignorer si ça ressemble à un domaine email (contient un point sans sous-@)
        if val and '.' not in val:
            targets.append(val)

    # token !anim  (ex: !chute  !spin  !glitch ...)
    # On cherche !mot où mot est une animation connue
    # Doit être précédé d'un espace ou début de chaîne pour éviter !fort etc.
    for _am in re.finditer(r'(?<![^\s])!(\w+)', text):
        if _am.group(1).lower() in ANIMATIONS:
            animation = _am.group(1).lower()
            break

    # tokens #modif
    for m in re.finditer(r'#(\w+)', text):
        if m.group(1).lower() in MODIFIERS:
            modifiers.add(m.group(1).lower())

    # !fort / !muet / !long / !flash  (indépendants du command_prefix)
    # (noms du registre : _SOUND_CMDS = fort, muet, long, flash)
    if re.search(r'!fort\b',  text): volume_override   = 1.0
    if re.search(r'!muet\b',  text): volume_override   = 0.0
    if re.search(r'!long\b',  text): duration_override = 30
    if re.search(r'!flash\b', text): duration_override = 1

    # nettoyage du texte affiché
    clean = text
    clean = re.sub(r'<@!?\d+>', '', clean)        # mentions user brutes
    clean = re.sub(r'<#\d+>', '', clean)              # mentions salon brutes
    clean = re.sub(r'(?<!\S)@\S+', '', clean)  # retire @pseudo mais pas les emails
    clean = re.sub(r'\$\[\w+\]', '', clean)   # compat ancienne syntaxe
    # retire !anim connus du texte affiché
    anim_pattern = '|'.join(ANIMATIONS)
    clean = re.sub(rf'(?<![^\s])!({anim_pattern})\b', '', clean)
    # retire uniquement les #modificateurs connus (pas les hashtags libres)
    modif_pattern = '|'.join(MODIFIERS)
    clean = re.sub(rf'#({modif_pattern})\b', '', clean)
    clean = re.sub(rf'!({"|".join(sorted(_SOUND_CMDS))})\b', '', clean)
    clean = re.sub(r'\s{2,}', ' ', clean).strip()

    return targets, animation, modifiers, volume_override, duration_override, clean
