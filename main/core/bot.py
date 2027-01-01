"""
core/bot.py — Référence partagée vers l'instance du bot (remplie par block_bot.py au
démarrage), et fonctions utilitaires qui en dépendent : profil utilisateur, XP.
"""

import time

import discord

from utils import save_data
from .config import USERS_FILE, RANKS, XP_PAR_MESSAGE, XP_DELAI_SECONDES
from .database import users_data

bot = None
_dernier_gain_xp = {}  # {user_id: instant du dernier message qui a rapporté de l'XP}


def init_bot(bot_instance):
    global bot
    bot = bot_instance


def get_user_data(user_id):
    return users_data[str(user_id)]


def save_users(*user_ids):
    """Enregistre les profils donnés (tous si aucun n'est précisé)."""
    save_data(USERS_FILE, users_data, keys=user_ids or None)


def get_rank_name(niveau):
    rank_name = "Débutant"
    for rank in RANKS:
        if niveau >= rank["niveau"]:
            rank_name = rank["nom"]
    return rank_name


async def get_display_user(interaction: discord.Interaction, user_id_int: int):
    """Cache (membre du serveur, puis cache global) avant fetch_user (appel API)."""
    if interaction.guild:
        member = interaction.guild.get_member(user_id_int)
        if member:
            return member
    cached = bot.get_user(user_id_int)
    if cached:
        return cached
    return await bot.fetch_user(user_id_int)


def add_xp(user_id):
    """Compte un message. L'XP n'est donnée qu'une fois par délai, pour ne pas payer le spam."""
    uid = str(user_id)
    user_data = users_data[uid]
    user_data["messages"] += 1

    leveled_up = False
    maintenant = time.monotonic()
    dernier = _dernier_gain_xp.get(uid)
    if dernier is None or maintenant - dernier >= XP_DELAI_SECONDES:
        _dernier_gain_xp[uid] = maintenant
        user_data["xp"] += XP_PAR_MESSAGE
        if user_data["xp"] >= user_data["niveau"] * 100:
            user_data["niveau"] += 1
            user_data["pieces"] += 50
            leveled_up = True

    save_users(uid)
    return leveled_up, user_data["niveau"]
