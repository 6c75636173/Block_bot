import asyncio
import discord
from discord import app_commands
from discord.ext import commands
import os
import sys
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
COGS_DIR = os.path.join(BASE_DIR, "cogs")
for entry in sorted(os.listdir(COGS_DIR)):
    full_path = os.path.join(COGS_DIR, entry)
    if os.path.isdir(full_path):
        sys.path.insert(0, full_path)

import core
from utils import sauvegarder_base

# Cogs — un dossier par domaine sous cogs/, chacun avec sa fonction setup_xxx(bot, ...)
import verification_system
import economy_extensions
import logs_system
import addictive_systems
import slots_and_time
import items_system
import birthday_system
import business_system
import horse_race
import poker_system
import jail_system
import sanctions_auto
import temp_roles_system

import profil
import boutique
import moderation
import casino
import fun
import paris
import quotidien
import economie
import admin
import events


intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True

# Toutes les commandes ont besoin d'un serveur : elles n'apparaissent pas en message privé
bot = commands.Bot(
    command_prefix="!", intents=intents,
    allowed_contexts=app_commands.AppCommandContext(guild=True, dm_channel=False, private_channel=False))
core.init_bot(bot)


async def tache_sauvegarde():
    """Une copie de la base au démarrage puis toutes les 24h (voir utils/helpers.py)."""
    while not bot.is_closed():
        try:
            print(f"💾 Sauvegarde : {sauvegarder_base()}")
        except Exception as e:
            print(f"❌ Sauvegarde impossible : {e}")
        await asyncio.sleep(24 * 3600)


async def charger_commandes():
    await profil.setup_profil(bot)
    await boutique.setup_boutique(bot)
    await moderation.setup_moderation(bot)
    await casino.setup_casino(bot)
    fun_group = await fun.setup_fun(bot)
    await paris.setup_paris(bot)
    await quotidien.setup_quotidien(bot)
    await economie.setup_economie(bot)
    await admin.setup_admin(bot)

    await economy_extensions.setup_marriage_commands(bot, core.users_data, core.save_users)
    await economy_extensions.setup_gang_commands(bot, core.users_data, core.save_users)
    await economy_extensions.setup_achievement_commands(bot)
    await economy_extensions.setup_economy_commands(bot, core.users_data, core.save_users)
    await economy_extensions.setup_misc_commands(bot, core.users_data, core.save_users, fun_group)

    await logs_system.setup_logs_events(bot)
    await logs_system.setup_logs_commands(bot)

    await addictive_systems.setup_addictive_systems(bot, core.users_data, core.save_users)
    await slots_and_time.setup_slots_and_time(bot, core.users_data, core.save_users)
    await items_system.setup_items_system(bot, core.users_data, core.save_users)
    await birthday_system.setup_birthday_system(bot, core.users_data, core.save_users)
    verification_system.setup_verification_commands(bot, core.verification_config, lambda: core.save_data(core.VERIFICATION_FILE, core.verification_config))
    await business_system.setup_business_system(bot, core.users_data, core.save_users)
    await horse_race.setup_horse_race(bot, core.users_data, core.save_users)
    await poker_system.setup_poker(bot, core.users_data, core.save_users)
    await jail_system.setup_jail_system(bot)
    await sanctions_auto.setup_sanctions_auto(bot)
    await temp_roles_system.setup_temp_roles_system(bot)

    events.setup_events(bot)


async def setup_hook():
    """Appelé automatiquement par discord.py, une fois par démarrage."""
    bot.loop.create_task(tache_sauvegarde())
    rendues = core.mises.rembourser_tout()
    if rendues:
        print(f"↩️ {rendues} mise(s) rendue(s) après une partie interrompue")
    await charger_commandes()
    await bot.tree.sync()
    print("✅ Commandes slash synchronisées")


bot.setup_hook = setup_hook

if __name__ == "__main__":
    TOKEN = os.getenv("DISCORD_TOKEN")
    if not TOKEN:
        raise RuntimeError(
            "❌ DISCORD_TOKEN introuvable. Crée un fichier .env à la racine du projet "
            "avec la ligne : DISCORD_TOKEN=ton_token_ici (voir .env.example)."
        )
    bot.run(TOKEN)
