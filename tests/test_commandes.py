"""Chaque commande courante s'exécute sans planter, même pour un membre inconnu du bot."""

import asyncio
import random
from unittest.mock import AsyncMock, MagicMock

import discord
import pytest

import core
import items_system
import progression
import verification_system
from conftest import block_bot, faux_interaction, lancer, vue_de


def autre(uid=2):
    user = faux_interaction(uid).user
    user.bot = False
    user.display_avatar.url = "https://exemple.fr/a.png"
    return user


@pytest.mark.parametrize("chemin, options", [
    (("profil",), {}), (("inventaire",), {}), (("boutique",), {}), (("quotidien",), {}), (("missions",), {}),
    (("succes",), {}), (("bonus",), {}), (("fabriquer",), {}), (("periode",), {}), (("paris",), {}),
    (("travailler",), {}), (("crime",), {}), (("entreprise",), {}), (("partenaire",), {}), (("divorce",), {}),
    (("gang", "info"), {}), (("tickets", "voir"), {}), (("caisses", "voir"), {}), (("marche", "voir"), {}),
    (("pile_ou_face",), {"mise": 10, "choix": "pile"}), (("roulette",), {"mise": 10}),
    (("roulette_sovietique",), {"mise": 50}), (("course",), {"cheval": "🎠", "mise": 10}), (("des",), {}),
    (("blackjack",), {"mise": 50}), (("machine_a_sous",), {"mise": 10}),
    (("tickets", "acheter"), {"type": "royal"}), (("caisses", "acheter"), {"type": "bronze"}),
    (("donner",), {"membre": autre(), "montant": 10}), (("journaux", "evenements"), {}),
    (("epouser",), {"personne": autre()}), (("braquage",), {"complice1": autre()}),
    (("sanctions", "voir"), {}), (("anniversaire", "liste"), {}),
], ids=str)
def test_commande_pour_un_nouveau_membre(chemin, options):
    i = faux_interaction(1)
    i.user.display_avatar.url = "https://exemple.fr/a.png"
    lancer(*chemin, par=i, **options)
    assert i.response.send_message.called or i.response.defer.called


@pytest.mark.parametrize("categorie", ["xp", "richest", "gambler", "loser", "business"])
def test_leaderboard(categorie):
    core.get_user_data(1)["pieces"] -= 10
    progression.regler_partie(1, 10, 0)
    i = lancer("leaderboard", par=1, categorie=categorie)
    assert i.followup.send.called


def test_machine_a_sous_complete(solde, monkeypatch):
    solde(1, 100)
    monkeypatch.setattr("slots_and_time.get_weighted_symbol", lambda: "💎")
    monkeypatch.setattr("slots_and_time.check_multiplier", lambda: (None, 1))
    monkeypatch.setattr("slots_and_time.get_time_period", lambda: ("jour", "☀️"))
    vue = vue_de(lancer("machine_a_sous", par=1, mise=100))
    asyncio.run(vue.spin_button.callback(faux_interaction(1)))
    assert solde(1) == 1000
    asyncio.run(vue.spin_button.callback(faux_interaction(1)))
    asyncio.run(vue.on_timeout())
    assert solde(1) == 1000


def test_machine_a_sous_abandonnee(solde):
    solde(1, 100)
    vue = vue_de(lancer("machine_a_sous", par=1, mise=100))
    assert solde(1) == 0
    asyncio.run(vue.on_timeout())
    assert solde(1) == 100


@pytest.mark.parametrize("tirage", [1, 100])
def test_braquage_complet(solde, monkeypatch, tirage):
    solde(1, 5000), solde(2, 5000)
    vue = vue_de(lancer("braquage", par=1, complice1=autre()))
    monkeypatch.setattr(random, "randint", lambda a, b: tirage if (a, b) == (1, 100) else a)
    asyncio.run(vue.children[0].callback(faux_interaction(2)))
    assert solde(1) == solde(2) == (6000 if tirage == 1 else 4500)


def test_mariage(solde):
    vue = vue_de(lancer("epouser", par=1, personne=autre()))
    asyncio.run(vue.children[0].callback(faux_interaction(2)))
    assert progression.marriages == {"1": "2", "2": "1"}
    assert solde(1) == solde(2) == 400


def test_marche(solde):
    solde(1, 0), solde(2, 1000)
    items_system.market_data["listings"] = []
    items_system.items_inventory["1"] = ["🎪 Ticket VIP"] * 2
    lancer("marche", "vendre", par=1, item="🎪 Ticket VIP", prix=100, quantite=2)
    lancer("marche", "acheter", par=2, listing_id=1, quantite=1)
    lancer("marche", "annuler", par=1, listing_id=1)
    assert (solde(1), solde(2)) == (95, 900)
    assert items_system.items_inventory == {"1": ["🎪 Ticket VIP"], "2": ["🎪 Ticket VIP"]}


def test_message():
    message = MagicMock()
    message.author.id, message.author.bot = 1, False
    message.channel.send = AsyncMock()
    core.get_user_data(1)["xp"] = 90
    asyncio.run(block_bot.bot.on_message(message))
    assert core.get_user_data(1)["niveau"] == 2
    assert progression.get_missions(1)["daily"] == {"send_messages": 1, "level_up": 1}


def test_captcha():
    salon = MagicMock(id=9)
    salon.send = AsyncMock()
    role = MagicMock(id=42)
    lancer("verification", "configurer", par=1, salon_verification=salon, role_verifie=role)
    membre = MagicMock(id=5)
    membre.guild.id = 1
    asyncio.run(verification_system.send_verification_message(salon, membre, core.verification_config))
    assert isinstance(salon.send.call_args.kwargs["file"], discord.File)
    code = verification_system.pending_verifications["1"]["5"]["code"]
    i = faux_interaction(5)
    i.user.add_roles = AsyncMock()
    lancer("verification", "verifier", par=i, code=code.lower())
    assert i.user.add_roles.called
