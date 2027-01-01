import asyncio
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

import discord
import pytest
from discord import app_commands

import core
import jail_system
import logs_system
import sanctions_auto
import temp_roles_system
from conftest import block_bot, commande, faux_interaction, lancer


class Role:
    def __init__(self, id, position, name="role", managed=False):
        self.id, self.position, self.name, self.managed = id, position, name, managed
        self.delete = AsyncMock()

    def __lt__(self, autre): return self.position < autre.position
    def __ge__(self, autre): return self.position >= autre.position


PRISON = Role(50, 5, jail_system.ROLE_PRISON)
MEMBRE, BOOST, MODO = Role(10, 1), Role(11, 2, managed=True), Role(12, 20)


def scene(roles=(MEMBRE, BOOST)):
    """(interaction d'un modérateur, membre visé) sur un même serveur."""
    i = faux_interaction(1)
    guild = i.guild
    everyone = Role(1, 0)
    guild.default_role, guild.owner_id = everyone, 999
    guild.me.top_role = Role(99, 50)
    tous = {r.id: r for r in (everyone, PRISON, MEMBRE, BOOST, MODO)}
    guild.roles, guild.get_role = list(tous.values()), tous.get
    guild.text_channels = guild.channels = []
    guild.create_text_channel = AsyncMock()
    i.user.top_role = MODO
    membre = MagicMock(id=2, bot=False, guild=guild)
    membre.guild_permissions.administrator = False
    membre.roles = [everyone, *roles]
    membre.top_role = max(roles, key=lambda r: r.position)
    async def edit(roles, reason=None): membre.roles = [everyone, *roles]
    membre.edit = edit
    for nom in ("send", "timeout", "kick", "ban"):
        setattr(membre, nom, AsyncMock())
    guild.get_member.return_value = membre
    return i, membre


def ids(membre):
    return {r.id for r in membre.roles} - {1}


# ---------- permissions ----------

RESERVEES = [
    ("verification", "configurer"), ("verification", "desactiver"), ("verification", "verifier_membre"),
    ("anniversaire", "configurer_salon"), ("anniversaire", "configurer_role"),
]


@pytest.mark.parametrize("chemin", RESERVEES)
def test_sous_commandes_refusees_aux_membres(chemin):
    i = faux_interaction(5)
    i.permissions = discord.Permissions.none()
    with pytest.raises(app_commands.MissingPermissions):
        asyncio.run(commande(*chemin)._check_can_run(i))
    i.permissions = discord.Permissions.all()
    assert asyncio.run(commande(*chemin)._check_can_run(i))


def test_aucune_sous_commande_ne_compte_sur_default_permissions():
    """Discord ignore ce réglage sur une sous-commande : il donnerait une fausse sécurité."""
    for groupe in block_bot.bot.tree.get_commands():
        if isinstance(groupe, app_commands.Group) and groupe.default_permissions is None:
            for cmd in groupe.commands:
                assert cmd.default_permissions is None, cmd.qualified_name


def test_limites_de_discord():
    commandes = block_bot.bot.tree.get_commands()
    assert len(commandes) <= 100
    for cmd in commandes:
        cmd.to_dict(block_bot.bot.tree)


# ---------- prison ----------

def test_prison_rend_les_roles_des_la_fin_de_peine():
    i, membre = scene()
    lancer("emprisonner_temporaire", par=i, membre=membre, duree=10)
    assert ids(membre) == {PRISON.id, BOOST.id}

    asyncio.run(jail_system.liberer_expires(i.guild))
    assert ids(membre) == {PRISON.id, BOOST.id}  # pas encore

    jail_system.prisonniers(1)["2"]["release_at"] = (datetime.now() - timedelta(seconds=1)).isoformat()
    asyncio.run(jail_system.liberer_expires(i.guild))
    assert ids(membre) == {MEMBRE.id, BOOST.id}
    assert not jail_system.est_prisonnier(membre)
    assert jail_system.VERIFICATION_SECONDES <= 60


def test_deuxieme_peine_garde_les_roles_d_origine():
    i, membre = scene()
    lancer("emprisonner", par=i, membre=membre)
    lancer("emprisonner", par=i, membre=membre)
    lancer("liberer", par=i, membre=membre)
    assert ids(membre) == {MEMBRE.id, BOOST.id}


def test_quitter_le_serveur_n_annule_pas_la_peine():
    i, membre = scene()
    lancer("emprisonner", par=i, membre=membre)
    membre.roles = [i.guild.default_role]
    assert asyncio.run(jail_system.reprendre_peine(membre))
    assert ids(membre) == {PRISON.id}


@pytest.mark.parametrize("nom", ["emprisonner", "expulser", "bannir", "avertir"])
def test_hierarchie(nom):
    i, membre = scene(roles=(MODO,))
    lancer(nom, par=i, membre=membre, raison="r")
    assert "égal ou supérieur" in i.response.send_message.call_args.args[0]
    membre.kick.assert_not_called(), membre.ban.assert_not_called()


# ---------- avertissements ----------

def test_sanction_automatique_au_palier():
    i, membre = scene()
    lancer("sanctions", "ajouter", par=i, avertissements=2, action="exclure", minutes=30)
    lancer("avertir", par=i, membre=membre, raison="un")
    membre.timeout.assert_not_called()
    lancer("avertir", par=i, membre=membre, raison="deux")
    assert membre.timeout.call_args.args[0] == timedelta(minutes=30)


def test_avertissements_separes_par_serveur():
    i, membre = scene()
    core.warnings_data["2"] = [{"raison": "ailleurs", "date": datetime.now().isoformat(), "moderateur": "1", "serveur": 777}]
    lancer("avertir", par=i, membre=membre, raison="ici")
    lancer("effacer_avertissements", par=i, membre=membre)
    assert [a["raison"] for a in core.warnings_data["2"]] == ["ailleurs"]


def test_debannir():
    i, _ = scene()
    i.guild.unban = AsyncMock()
    utilisateur = MagicMock(id=3)
    lancer("debannir", par=i, utilisateur=utilisateur)
    assert i.guild.unban.call_args.args[0] is utilisateur


# ---------- rôles temporaires ----------

def expirer(monkeypatch, guild):
    monkeypatch.setattr(type(block_bot.bot), "guilds", property(lambda s: [guild]))
    monkeypatch.setattr(block_bot.bot, "get_guild", lambda _: guild)
    monkeypatch.setattr(block_bot.bot, "wait_until_ready", AsyncMock())
    monkeypatch.setattr(block_bot.bot, "is_closed", MagicMock(side_effect=[False, True]))
    taches = []
    monkeypatch.setattr(block_bot.bot, "loop", MagicMock(create_task=taches.append))
    asyncio.run(temp_roles_system.setup_temp_roles_system(block_bot.bot))
    for par_role in temp_roles_system.temp_roles_data["1"].values():
        par_role["2"] = (datetime.now() - timedelta(hours=1)).isoformat()
    asyncio.run(taches[0])


@pytest.mark.parametrize("cree_par_le_bot", [True, False])
def test_seuls_les_roles_crees_par_le_bot_sont_supprimes(monkeypatch, cree_par_le_bot):
    i, membre = scene()
    vip = Role(70, 3, "VIP")
    i.guild.create_role = AsyncMock(return_value=vip)
    if not cree_par_le_bot:
        i.guild.roles.append(vip)
    membre.add_roles, membre.remove_roles = AsyncMock(), AsyncMock()
    asyncio.run(temp_roles_system.grant_temp_role(i.guild, membre, "VIP", 1))
    if cree_par_le_bot:
        i.guild.roles.append(vip)
    expirer(monkeypatch, i.guild)
    assert vip.delete.called is cree_par_le_bot
    assert not temp_roles_system.temp_roles_data


# ---------- journal ----------

def test_une_expulsion_est_reconnue(monkeypatch):
    envois = []
    async def noter(guild, evenement, embed): envois.append(evenement)
    monkeypatch.setattr(logs_system, "send_log", noter)
    membre = MagicMock(id=2)
    membre.display_avatar.url = "https://exemple.fr/a.png"
    entree = MagicMock(created_at=datetime.now(timezone.utc), reason="r")
    entree.target.id = 2
    async def audit(**_):
        yield entree
    membre.guild.audit_logs = audit
    asyncio.run(block_bot.bot.on_member_remove(membre))
    assert envois == ["member_kick"]
