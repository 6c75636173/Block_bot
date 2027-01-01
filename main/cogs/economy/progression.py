"""
progression.py — Ce qui se passe quand un joueur gagne, mise ou avance : bonus d'objets,
part du conjoint, statistiques de casino, succès et missions.

Les jeux et commandes n'ont qu'à appeler :
- regler_partie(uid, mise, retour)   une partie de casino contre le bot, mise déjà débitée
- crediter_gain(uid, gain, type)     un gain hors casino (travail, crime, braquage)
- progresser(uid, evenement, n)      une action qui compte pour les missions
"""

import random
from datetime import datetime

import core
import items_system
from utils import load_data, save_data

DATA_DIR = "bot_data"
MARRIAGES_FILE = f"{DATA_DIR}/marriages.json"
STATS_FILE = f"{DATA_DIR}/game_stats.json"
ACHIEVEMENTS_FILE = f"{DATA_DIR}/achievements.json"
MISSIONS_FILE = f"{DATA_DIR}/missions_data.json"

marriages = load_data(MARRIAGES_FILE)        # {user_id: partner_id}
game_stats = load_data(STATS_FILE)           # {user_id: {...}}, voir STATS_VIDES
achievements = load_data(ACHIEVEMENTS_FILE)  # {user_id: [achievement_ids]}
missions_data = load_data(MISSIONS_FILE)

PART_CONJOINT = 0.10

# ========== STATISTIQUES ==========

STATS_VIDES = {
    "casino_wins": 0, "casino_losses": 0, "casino_plays": 0, "current_streak": 0,
    "total_bet": 0, "total_won": 0, "total_lost": 0, "max_bet": 0,
    "work_count": 0, "crime_count": 0, "heist_count": 0,
}


def get_stats(user_id):
    stats = game_stats.setdefault(str(user_id), {})
    for cle, valeur in STATS_VIDES.items():
        stats.setdefault(cle, valeur)
    return stats


def save_stats(user_id):
    save_data(STATS_FILE, game_stats, keys=[user_id])


def update_game_stats(user_id, stat_type, amount=1):
    get_stats(user_id)[stat_type] += amount
    save_stats(user_id)


# ========== SUCCÈS ==========
# "condition" : fonction (stats, profil) -> bool. Sans condition, le succès est débloqué
# directement par l'action concernée (mariage, divorce, création de gang).

ACHIEVEMENT_LIST = {
    "first_blood": {"name": "🩸 First Blood", "description": "Perdez vos 100 premières pièces au casino", "reward": 50,
                    "condition": lambda s, p: s["total_lost"] >= 100},
    "gambler": {"name": "🎰 Gambler", "description": "Jouez 100 parties au casino", "reward": 500,
                "condition": lambda s, p: s["casino_plays"] >= 100},
    "high_roller": {"name": "💎 High Roller", "description": "Misez 10000 pièces en une seule partie", "reward": 1000,
                    "condition": lambda s, p: s["max_bet"] >= 10000},
    "lucky_streak": {"name": "🍀 Lucky Streak", "description": "Gagnez 10 parties de casino d'affilée", "reward": 2000,
                     "condition": lambda s, p: s["current_streak"] >= 10},
    "broke": {"name": "💸 Broke", "description": "Tombez à 0 pièce", "reward": 100,
              "condition": lambda s, p: p["pieces"] == 0},
    "millionaire": {"name": "💰 Millionaire", "description": "Atteignez 10000 pièces", "reward": 500,
                    "condition": lambda s, p: p["pieces"] >= 10000},
    "married": {"name": "💑 Married", "description": "Mariez-vous avec quelqu'un", "reward": 300},
    "divorced": {"name": "💔 Divorced", "description": "Divorcez (triste...)", "reward": 100},
    "gang_leader": {"name": "👑 Gang Leader", "description": "Créez un gang", "reward": 500},
    "worker": {"name": "👷 Worker", "description": "Travaillez 50 fois", "reward": 1000,
               "condition": lambda s, p: s["work_count"] >= 50},
    "criminal": {"name": "🔫 Criminal", "description": "Réussissez 20 crimes", "reward": 800,
                 "condition": lambda s, p: s["crime_count"] >= 20},
    "heist_master": {"name": "🏦 Heist Master", "description": "Réussissez 10 braquages", "reward": 1500,
                     "condition": lambda s, p: s["heist_count"] >= 10},
}


def check_achievement(user_id, achievement_id):
    """Débloque un succès et verse sa récompense. Retourne (nouveau: bool, succès)."""
    uid = str(user_id)
    obtenus = achievements.setdefault(uid, [])
    if achievement_id in obtenus:
        return False, None
    obtenus.append(achievement_id)
    save_data(ACHIEVEMENTS_FILE, achievements, keys=[uid])
    succes = ACHIEVEMENT_LIST[achievement_id]
    core.users_data[uid]["pieces"] += succes["reward"]
    core.save_users(uid)
    return True, succes


def verifier_succes(user_id):
    """Débloque tous les succès dont la condition est remplie. Retourne les messages à afficher."""
    uid = str(user_id)
    stats, profil = get_stats(uid), core.users_data[uid]
    remplis = [
        cle for cle, succes in ACHIEVEMENT_LIST.items()
        if "condition" in succes and cle not in achievements.get(uid, []) and succes["condition"](stats, profil)
    ]
    notes = []
    for cle in remplis:
        _, succes = check_achievement(uid, cle)
        notes.append(f"🏆 Succès débloqué : **{succes['name']}** (+{succes['reward']} pièces)")
    return notes


# ========== MISSIONS ==========

DAILY_MISSIONS = [
    {"id": "send_messages", "event": "messages", "name": "💬 Bavard", "description": "Envoyez 50 messages",
     "target": 50, "reward": {"pieces": 20, "ticket": "triple_match"}},
    {"id": "win_casino", "event": "victoires_casino", "name": "🎰 Chanceux", "description": "Gagnez 3 parties au casino",
     "target": 3, "reward": {"box": "silver"}},
    {"id": "play_casino", "event": "parties_casino", "name": "🎲 Joueur", "description": "Jouez 5 parties au casino",
     "target": 5, "reward": {"pieces": 100}},
    {"id": "scratch_tickets", "event": "tickets", "name": "🎫 Gratteur", "description": "Grattez 5 tickets",
     "target": 5, "reward": {"ticket": "lucky_7"}},
    {"id": "open_boxes", "event": "caisses", "name": "📦 Collectionneur", "description": "Ouvrez 3 caisses",
     "target": 3, "reward": {"pieces": 50}},
    {"id": "spend_coins", "event": "depenses", "name": "💸 Dépensier", "description": "Dépensez 500 pièces",
     "target": 500, "reward": {"pieces": 100}},
    {"id": "work", "event": "travail", "name": "👷 Travailleur", "description": "Travaillez 3 fois",
     "target": 3, "reward": {"pieces": 100}},
    {"id": "level_up", "event": "niveaux", "name": "📈 Progresser", "description": "Montez d'un niveau",
     "target": 1, "reward": {"pieces": 200}},
]

WEEKLY_MISSIONS = [
    {"id": "casino_games", "event": "parties_casino", "name": "🎲 Joueur Assidu", "description": "Jouez 50 parties au casino",
     "target": 50, "reward": {"box": "gold", "pieces": 100}},
    {"id": "earn_coins", "event": "gains_casino", "name": "💰 Riche", "description": "Gagnez 500 pièces au casino (total)",
     "target": 500, "reward": {"item": "random", "pieces": 200}},
    {"id": "scratch_master", "event": "tickets", "name": "🎫 Maître Gratteur", "description": "Grattez 25 tickets",
     "target": 25, "reward": {"box": "legendary"}},
    {"id": "box_opener", "event": "caisses", "name": "📦 Grand ouvreur", "description": "Ouvrez 15 caisses",
     "target": 15, "reward": {"pieces": 300, "ticket": "royal"}},
]

MISSIONS = {"daily": DAILY_MISSIONS, "weekly": WEEKLY_MISSIONS}
BONUS_DEFI_DU_JOUR = 300


def defi_du_jour(user_id):
    """La mission quotidienne mise en avant aujourd'hui pour ce joueur (stable toute la journée)."""
    return random.Random(f"{user_id}-{datetime.now().date().isoformat()}").choice(DAILY_MISSIONS)


def get_missions(user_id):
    """Progression du joueur, remise à zéro si le jour ou la semaine a changé."""
    donnees = missions_data.setdefault(str(user_id), {})
    annee, semaine, _ = datetime.now().isocalendar()
    periodes = {"daily": datetime.now().date().isoformat(), "weekly": f"{annee}-S{semaine:02d}"}
    for portee, periode in periodes.items():
        if donnees.get(f"last_{portee}_reset") != periode:
            donnees[portee] = {}
            donnees[f"{portee}_claimed"] = []
            donnees[f"last_{portee}_reset"] = periode
    return donnees


def save_missions(user_id):
    save_data(MISSIONS_FILE, missions_data, keys=[user_id])


def _compter(user_id, evenement, nombre):
    donnees = get_missions(user_id)
    for portee, missions in MISSIONS.items():
        for mission in missions:
            if mission["event"] == evenement:
                donnees[portee][mission["id"]] = donnees[portee].get(mission["id"], 0) + nombre


def progresser(user_id, evenement, nombre=1):
    _compter(user_id, evenement, nombre)
    save_missions(user_id)


def missions_a_recuperer(user_id):
    """Liste de (portée, mission) terminées et pas encore réclamées."""
    donnees = get_missions(user_id)
    return [
        (portee, mission) for portee, missions in MISSIONS.items() for mission in missions
        if donnees[portee].get(mission["id"], 0) >= mission["target"]
        and mission["id"] not in donnees[f"{portee}_claimed"]
    ]


# ========== GAINS ==========

def crediter_gain(user_id, gain, type_bonus):
    """Verse un gain en y ajoutant les bonus d'objets, puis en donnant sa part au conjoint.

    Retourne (reçu par le joueur, messages à afficher)."""
    uid = str(user_id)
    notes = []
    bonus = items_system.consommer_bonus(uid, type_bonus, gain)
    if bonus:
        notes.append(f"⚡ Bonus d'objet : **+{bonus} pièces**")
    recu = gain + bonus

    conjoint = marriages.get(uid)
    part = int(recu * PART_CONJOINT)
    if conjoint and part > 0:
        recu -= part
        core.users_data[conjoint]["pieces"] += part
        notes.append(f"💍 Part de <@{conjoint}> : **{part} pièces**")

    core.users_data[uid]["pieces"] += recu
    core.save_users(uid, *([conjoint] if conjoint else []))
    return recu, notes


def regler_partie(user_id, mise, retour, type_bonus="casino_multiplier"):
    """Termine une partie contre le bot, dont la mise a déjà été débitée.

    `retour` est ce que le jeu rend, mise comprise (0 = perdu). Retourne les messages à afficher."""
    uid = str(user_id)
    net = retour - mise
    stats = get_stats(uid)
    stats["casino_plays"] += 1
    stats["total_bet"] += mise
    stats["max_bet"] = max(stats["max_bet"], mise)
    _compter(uid, "parties_casino", 1)

    notes = []
    if net > 0:
        core.users_data[uid]["pieces"] += mise
        recu, notes = crediter_gain(uid, net, type_bonus)
        stats["casino_wins"] += 1
        stats["total_won"] += recu
        stats["current_streak"] += 1
        _compter(uid, "victoires_casino", 1)
        _compter(uid, "gains_casino", net)
    else:
        core.users_data[uid]["pieces"] += retour
        core.save_users(uid)
        if net < 0:
            stats["casino_losses"] += 1
            stats["total_lost"] -= net
            stats["current_streak"] = 0
            _compter(uid, "depenses", -net)

    save_stats(uid)
    save_missions(uid)
    return notes + verifier_succes(uid)


def ajouter_notes(embed, notes):
    if notes:
        embed.add_field(name="✨ En plus", value="\n".join(notes)[:1024], inline=False)
