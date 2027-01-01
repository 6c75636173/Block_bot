"""Charge le vrai bot, sans connexion à Discord, dans un dossier de données temporaire."""

import asyncio
import os
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

MAIN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "main")
sys.path.insert(0, MAIN)
os.chdir(tempfile.mkdtemp(prefix="block_bot_tests_"))

import block_bot  # noqa: E402
import core  # noqa: E402

GUILD_ID = 1


def _charger():
    taches = []
    block_bot.bot.loop = SimpleNamespace(create_task=taches.append)
    block_bot.bot.tree.sync = AsyncMock()
    asyncio.run(block_bot.setup_hook())  # le vrai démarrage, sans l'envoi des commandes à Discord
    return taches


TACHES = _charger()


def pytest_sessionfinish():
    for tache in TACHES:
        tache.close()


def commande(*chemin):
    cmd = block_bot.bot.tree.get_command(chemin[0])
    for nom in chemin[1:]:
        cmd = cmd.get_command(nom)
    return cmd


def faux_interaction(user_id, admin=False):
    i = MagicMock()
    i.user.id = user_id
    i.user.display_name = f"joueur{user_id}"
    i.user.mention = f"<@{user_id}>"
    i.user.guild_permissions.administrator = admin
    i.guild.id = GUILD_ID
    i.response = AsyncMock()
    i.followup = AsyncMock()
    i.edit_original_response = AsyncMock()
    i.original_response = AsyncMock()
    i.message.edit = AsyncMock()
    return i


def lancer(*chemin, par, **options):
    """Exécute une commande et retourne son interaction."""
    i = par if isinstance(par, MagicMock) else faux_interaction(par)
    asyncio.run(commande(*chemin).callback(i, **options))
    return i


def vue_de(interaction):
    return interaction.response.send_message.call_args.kwargs["view"]


@pytest.fixture(autouse=True)
def remise_a_zero(monkeypatch):
    """Chaque test part d'un état vide, sans attente ni animation."""
    import business_system
    import economy_extensions
    import items_system
    import jail_system
    import paris
    import poker_system
    import progression
    import sanctions_auto
    import temp_roles_system
    from utils import helpers

    for etat in (core.users_data, core.warnings_data, core.verification_config, core.mises._mises, core.daily_data,
                 business_system.business_data, economy_extensions.gangs, items_system.items_inventory,
                 items_system.buffs_data, jail_system.jail_data, poker_system.active_games,
                 progression.marriages, progression.game_stats, progression.achievements, progression.missions_data,
                 sanctions_auto.paliers_par_serveur, temp_roles_system.temp_roles_data, temp_roles_system.roles_crees,
                 helpers._cooldowns, sys.modules["core.bot"]._dernier_gain_xp):
        etat.clear()
    paris.paris_data.update(compteur=0, actifs={})
    monkeypatch.setattr(asyncio, "sleep", AsyncMock())


@pytest.fixture
def solde():
    def definir(user_id, pieces=None):
        profil = core.get_user_data(user_id)
        if pieces is not None:
            profil["pieces"] = pieces
        return profil["pieces"]
    return definir
