"""Aucun jeu contre le bot ne doit rapporter plus que la mise en moyenne."""

import itertools

import pytest

import addictive_systems as tickets
import casino
import horse_race
import slots_and_time as slots
from utils import DROPPABLE_ITEMS, SPECIAL_ITEMS

PERIODES = ["aube", "jour", "crepuscule", "nuit"]


def retour_slots(multiplicateur_periode, mise=1000):
    """Calcul exact sur toutes les combinaisons de rouleaux et de multiplicateurs."""
    total_poids = sum(s["weight"] for s in slots.SLOT_SYMBOLS.values())
    multiplicateurs, reste = [], 1.0
    for m in slots.MULTIPLIERS:
        multiplicateurs.append((m["value"], reste * m["chance"]))
        reste *= 1 - m["chance"]
    multiplicateurs.append((1, reste))

    retour = 0
    for rouleaux in itertools.product(slots.SLOT_SYMBOLS, repeat=3):
        proba = 1
        for s in rouleaux:
            proba *= slots.SLOT_SYMBOLS[s]["weight"] / total_poids
        for valeur, p in multiplicateurs:
            retour += proba * p * slots.calculate_win(rouleaux, mise, valeur * multiplicateur_periode)[0]
    return retour / mise + 0.05  # part de chaque mise versée au jackpot, rendue tôt ou tard


@pytest.mark.parametrize("periode", PERIODES)
def test_machine_a_sous(periode):
    assert 0.7 < retour_slots(slots.get_time_bonus(periode)["slots_multiplier"]) < 1


def test_gains_de_slots_entiers():
    assert isinstance(slots.calculate_win(["🍒"] * 3, 7, 1.1)[0], int)


def retour_ticket(config):
    return sum((sum(g) / 2 if isinstance(g, tuple) else g) * p for g, p in config["gains"].values())


@pytest.mark.parametrize("nom", tickets.TICKET_TYPES)
def test_tickets(nom):
    config = tickets.TICKET_TYPES[nom]
    reduction = min(slots.get_time_bonus(p)["ticket_discount"] for p in PERIODES)
    prix_le_plus_bas = config["price"] * reduction * 4 / 5  # un ticket sur cinq est offert
    assert retour_ticket(config) < prix_le_plus_bas


@pytest.mark.parametrize("nom", tickets.TICKET_TYPES)
def test_grille_conforme_au_resultat(nom):
    config = tickets.TICKET_TYPES[nom]
    for _ in range(300):
        t = tickets.generate_ticket(nom)
        cases = [c for ligne in t["grid"] for c in ligne]
        assert len(cases) == config["grid"][0] * config["grid"][1]
        assert bool(t["prize"]) == (t["symbol"] is not None)
        if nom == "lucky_7":
            assert cases.count("7️⃣") == (int(t["symbol"][0]) if t["symbol"] else 0)
        elif nom != "mystery":
            triples = [s for s in config["symbols"] if cases.count(s) >= 3]
            assert triples == ([t["symbol"]] if t["symbol"] else [])


@pytest.mark.parametrize("nom", tickets.BOX_TYPES)
def test_caisses(nom):
    config = tickets.BOX_TYPES[nom]
    c = config["contents"]
    # Un objet vaut au mieux 1,6 fois sa valeur (fusionné puis utilisé jusqu'au plafond)
    poids = [1 / SPECIAL_ITEMS[o]["value"] for o in DROPPABLE_ITEMS]
    valeur_objet = 1.6 * len(poids) / sum(poids)
    valeur_ticket = sum(map(retour_ticket, tickets.TICKET_TYPES.values())) / len(tickets.TICKET_TYPES)
    retour = (
        sum(c["pieces"]) / 2 + c["ticket_chance"] * valeur_ticket + c["jackpot_contrib"]
        + (c["item_chance"] + config["price"] / tickets.GARANTIE_OBJET) * valeur_objet
    )
    assert 0.5 < retour / config["price"] < 1


def test_course():
    assert sum(h["chance"] for h in horse_race.HORSES.values()) == pytest.approx(1)
    for cheval in horse_race.HORSES.values():
        assert 0.85 < cheval["chance"] * cheval["gain"] < 1


@pytest.mark.parametrize("gagnant", horse_race.HORSES)
def test_course_affichee_conforme_au_gagnant(gagnant):
    arrivee = horse_race.derouler_course(gagnant)[-1]
    assert max(arrivee, key=arrivee.get) == gagnant


@pytest.mark.parametrize("regles", [casino.ROULETTE_RUSSE, casino.ROULETTE_SOVIETIQUE])
def test_roulettes(regles):
    assert 0.85 < regles["survie"] * regles["multiplicateur"] < 1
