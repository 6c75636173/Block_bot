import asyncio
import random
from datetime import datetime, timedelta

import pytest

import addictive_systems
import birthday_system  # noqa: F401
import business_system
import core
import economy_extensions
import items_system
import paris
import poker_system
import progression
from conftest import TACHES, block_bot, faux_interaction, lancer, vue_de

DIAMANT = "💎 Diamant Éternel"


def clic(vue, index, par):
    i = faux_interaction(par)
    async def cliquer():
        if await vue.interaction_check(i):
            await vue.children[index].callback(i)
    asyncio.run(cliquer())
    return i


def test_nouveau_membre_peut_travailler(solde):
    lancer("travailler", par=77)
    assert solde(77) > 100


# ---------- poker ----------

def ouvrir_poker(solde, mise=100):
    solde(1, 1000), solde(2, 1000)
    adversaire = faux_interaction(2).user
    adversaire.bot = False
    i = lancer("poker", par=1, adversaire=adversaire, mise=mise)
    accepte = clic(vue_de(i), 0, 2)
    assert solde(1) == solde(2) == 1000 - mise
    return accepte.response.edit_message.call_args.kwargs["view"]


def test_poker_abandon(solde):
    vue = ouvrir_poker(solde)
    clic(vue, 2, 1)
    assert (solde(1), solde(2)) == (900, 1100)
    assert not poker_system.active_games and not core.mises._mises


def test_poker_jusqu_au_bout(solde):
    vue = ouvrir_poker(solde)
    for _ in range(4):
        clic(vue, 1, 1)
        clic(vue, 1, 1)  # un joueur seul ne peut pas avancer
        clic(vue, 1, 2)
    assert solde(1) + solde(2) == 2000
    assert vue.is_finished() and not poker_system.active_games and not core.mises._mises


def test_poker_cartes_privees(solde):
    i = clic(ouvrir_poker(solde), 0, 1)
    assert i.response.send_message.call_args.kwargs["ephemeral"] is True


def test_poker_sans_reponse(solde):
    vue = ouvrir_poker(solde)
    asyncio.run(vue.on_timeout())
    assert solde(1) == solde(2) == 1000
    vue = ouvrir_poker(solde)
    clic(vue, 1, 1)
    asyncio.run(vue.on_timeout())
    assert (solde(1), solde(2)) == (1100, 900)


def test_poker_departage_par_la_carte_haute():
    partie = poker_system.PokerGame("1", "2", 10)
    table = [(r, "♠️") for r in ("2", "4")] + [(r, "♥️") for r in ("7", "9", "J")]
    fort = partie.get_hand_rank([("A", "♦️"), ("3", "♦️")] + table)
    faible = partie.get_hand_rank([("K", "♦️"), ("3", "♣️")] + table)
    assert fort > faible


# ---------- blackjack et mises bloquées ----------

def ouvrir_blackjack(monkeypatch, par, mise):
    monkeypatch.setattr(random, "shuffle", lambda paquet: paquet.__setitem__(slice(None), ["10"] * 52))
    return vue_de(lancer("blackjack", par=par, mise=mise))


def test_blackjack_mise_bloquee_des_le_depart(solde, monkeypatch):
    solde(1, 50)
    ouvrir_blackjack(monkeypatch, 1, 50)
    assert solde(1) == 0
    refus = lancer("blackjack", par=1, mise=50)
    assert "n'avez que" in refus.response.send_message.call_args.args[0]


def test_blackjack_une_seule_resolution(solde, monkeypatch):
    solde(1, 500)
    vue = ouvrir_blackjack(monkeypatch, 1, 100)
    clic(vue, 0, 1)  # 30 : perdu
    assert solde(1) == 400 + progression.ACHIEVEMENT_LIST["first_blood"]["reward"]
    avant = solde(1)
    clic(vue, 1, 1)
    asyncio.run(vue.on_timeout())
    assert solde(1) == avant


def test_mises_rendues_apres_redemarrage(solde):
    solde(1, 500)
    assert core.mises.bloquer(1, 200)
    assert core.mises.bloquer(1, 400) is None
    assert core.mises.rembourser_tout() == 1
    assert core.mises.rembourser_tout() == 0
    assert solde(1) == 500


def test_duel(solde):
    solde(1, 100), solde(2, 100)
    adversaire = faux_interaction(2).user
    adversaire.bot = False
    vue = vue_de(lancer("fun", "duel", par=1, adversaire=adversaire, mise=100))
    clic(vue, 0, 1)
    assert solde(1) == 0
    clic(vue, 2, 2)  # pierre bat ciseaux
    assert (solde(1), solde(2)) == (200, 0)


# ---------- objets, caisses, tickets ----------

def test_un_objet_ne_se_vend_qu_une_fois(solde):
    solde(1, 0)
    items_system.items_inventory["1"] = [DIAMANT]
    vues = [vue_de(lancer("objet_vendre", par=1, item=DIAMANT)) for _ in range(3)]
    for vue in vues:
        clic(vue, 0, 1)
    assert solde(1) == 800


def test_caisse_verse_tout(solde, monkeypatch):
    solde(1, 250)
    contenu = [("pieces", 120), ("ticket", "royal"), ("item", DIAMANT)]
    monkeypatch.setattr(addictive_systems, "open_box", lambda *a: contenu)
    lancer("caisses", "acheter", par=1, type="legendary")
    assert solde(1) == 120
    assert items_system.items_inventory["1"] == [DIAMANT]
    assert core.get_user_data(1)["free_tickets"] == ["royal"]

    lancer("tickets", "acheter", par=1, type="royal")  # le ticket gratuit est utilisé
    assert solde(1) == 120 and core.get_user_data(1)["free_tickets"] == []


def test_garantie_d_objet(monkeypatch):
    monkeypatch.setattr(addictive_systems.random, "random", lambda: 0.999)
    donnees = {"jackpot": 0}
    ouvertures = [addictive_systems.open_box("legendary", 1, donnees) for _ in range(16)]
    assert [any(r[0] == "item" for r in o) for o in ouvertures] == [False] * 15 + [True]


def test_ticket_paye_une_seule_fois(solde):
    solde(1, 0)
    ticket = addictive_systems.generate_ticket("royal")
    ticket.update(prize=500, symbol="💎")
    vue = addictive_systems.ScratchView(ticket, 1, core.users_data, core.save_users)
    for _ in range(2):
        asyncio.run(vue.reveal_all_callback(faux_interaction(1)))
    asyncio.run(vue.on_timeout())
    assert solde(1) == 500


def test_bonus_d_objet_plafonne(solde):
    solde(1, 0)
    items_system.items_inventory["1"] = ["🔥 Orbe Enflammé"]  # x2 casino, valeur 1200
    lancer("objet_utiliser", par=1, item="🔥 Orbe Enflammé")
    assert progression.crediter_gain(1, 1000, "casino_multiplier")[0] == 2000
    assert progression.crediter_gain(1, 1000, "casino_multiplier")[0] == 1200
    assert progression.crediter_gain(1, 1000, "casino_multiplier")[0] == 1000


def test_reduction_de_cooldown():
    items_system.items_inventory["1"] = ["👑 Couronne Dorée"]
    lancer("objet_utiliser", par=1, item="👑 Couronne Dorée")
    assert items_system.duree_cooldown(1, timedelta(hours=1)) == timedelta(minutes=30)
    assert items_system.duree_cooldown(2, timedelta(hours=1)) == timedelta(hours=1)


# ---------- gangs, mariage, entreprise, paris ----------

def test_un_nouveau_gang_n_en_ecrase_pas_un_autre(solde):
    for uid in (1, 2, 3):
        solde(uid, 5000)
    lancer("gang", "creer", par=1, nom="A")
    lancer("gang", "creer", par=2, nom="B")
    economy_extensions.gangs["2"]["bank"] = 9999
    lancer("gang", "dissoudre", par=1)
    lancer("gang", "creer", par=3, nom="C")
    assert {g["name"]: g["bank"] for g in economy_extensions.gangs.values()} == {"B": 9999, "C": 0}


def test_part_du_conjoint(solde):
    solde(1, 0), solde(2, 0)
    progression.marriages.update({"1": "2", "2": "1"})
    progression.crediter_gain(1, 200, "work_multiplier")
    assert (solde(1), solde(2)) == (180, 20)


def test_vente_d_entreprise(solde):
    solde(1, 0)
    business_system.business_data["1"] = {"type": "restaurant", "level": 1, "last_claim": datetime.now().isoformat()}
    vue = vue_de(lancer("entreprise", par=1))
    confirmation = vue_de(clic(vue, 2, 1))
    clic(confirmation, 0, 1)
    clic(confirmation, 0, 1)
    assert solde(1) == 2500 and not business_system.business_data


def test_entreprise_reservee_a_son_proprietaire():
    business_system.business_data["1"] = {"type": "restaurant", "level": 1, "last_claim": datetime.now().isoformat()}
    i = clic(vue_de(lancer("entreprise", par=1)), 0, 2)
    assert "pas votre entreprise" in i.response.send_message.call_args.args[0]


def test_paris_cumul_et_repartition(solde):
    for uid in (1, 2, 3):
        solde(uid, 1000)
    lancer("creer_pari", par=3, description="d", option1="a", option2="b")
    lancer("parier", par=1, bet_id=1, choix=1, montant=300)
    lancer("parier", par=1, bet_id=1, choix=1, montant=100)
    lancer("parier", par=1, bet_id=1, choix=2, montant=100)  # refusé : autre camp
    lancer("parier", par=3, bet_id=1, choix=1, montant=100)  # refusé : créateur
    lancer("parier", par=2, bet_id=1, choix=2, montant=200)
    assert (solde(1), solde(2), solde(3)) == (600, 800, 1000)
    lancer("fermer_pari", par=3, bet_id=1, gagnant=1)
    assert (solde(1), solde(2)) == (1200, 800)
    assert not paris.paris_data["actifs"]


def test_paris_rembourses_sans_gagnant():
    assert paris.repartir({"1": {"choice": 1, "amount": 50}}, 2) == ({"1": 50}, False)


# ---------- XP, missions, succès ----------

def test_xp_limitee_par_minute():
    for _ in range(20):
        core.add_xp(1)
    profil = core.get_user_data(1)
    assert (profil["xp"], profil["messages"]) == (15, 20)


@pytest.mark.parametrize("mission", progression.DAILY_MISSIONS + progression.WEEKLY_MISSIONS, ids=lambda m: m["id"])
def test_chaque_mission_peut_avancer(mission):
    """Chaque événement attendu par une mission est bien émis quelque part dans le bot."""
    import pathlib
    source = "".join(f.read_text() for f in pathlib.Path(block_bot.BASE_DIR).rglob("*.py"))
    assert source.count(f'"{mission["event"]}"') > sum(
        m["event"] == mission["event"] for m in progression.DAILY_MISSIONS + progression.WEEKLY_MISSIONS)


def test_recuperer_les_missions_une_seule_fois(solde, monkeypatch):
    solde(1, 0)
    monkeypatch.setattr(progression, "defi_du_jour", lambda uid: progression.DAILY_MISSIONS[6])
    progression.progresser(1, "travail", 3)
    vue = vue_de(lancer("missions", par=1))
    clic(vue, 0, 1)
    clic(vue, 0, 1)
    assert solde(1) == 100 + progression.BONUS_DEFI_DU_JOUR
    assert core.get_user_data(1)["missions_terminees"] == 1


def test_succes_casino(solde):
    solde(1, 100000)
    for _ in range(10):
        core.users_data["1"]["pieces"] -= 10000
        progression.regler_partie(1, 10000, 20000)
    assert {"high_roller", "lucky_streak", "millionaire"} <= set(progression.achievements["1"])


# ---------- anniversaire ----------

def test_anniversaire_ajoute_500_une_seule_fois(solde, monkeypatch):
    from unittest.mock import AsyncMock, MagicMock
    solde(1, 8000)
    jour = datetime.now()
    lancer("anniversaire", "definir", par=1, jour=jour.day, mois=jour.month)
    salon = MagicMock(id=9)
    salon.send = AsyncMock()
    lancer("anniversaire", "configurer_salon", par=1, salon=salon)

    guild, membre = MagicMock(id=1), MagicMock(id=1)
    guild.get_channel.return_value = salon
    guild.get_member.return_value = membre
    monkeypatch.setattr(type(block_bot.bot), "guilds", property(lambda s: [guild]))

    tache = next(t for t in TACHES if "birthday" in t.__qualname__)
    fonctions = tache.cr_frame.f_locals
    verifier = fonctions["verifier_anniversaires"]
    asyncio.run(verifier())
    asyncio.run(verifier())
    lancer("anniversaire", "supprimer", par=1)
    lancer("anniversaire", "definir", par=1, jour=jour.day, mois=jour.month)
    asyncio.run(verifier())
    assert solde(1) == 8500
