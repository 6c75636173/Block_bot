"""
core/mises.py — Mises bloquées pendant une partie en cours (blackjack, poker, duel, machine à sous).

La mise quitte le solde dès le début et reste enregistrée jusqu'à la fin de la partie. Si le bot
redémarre entre-temps, rembourser_tout() la rend au joueur.
"""

from utils import load_data, save_data
from .bot import save_users
from .config import MISES_FILE
from .database import users_data

_mises = load_data(MISES_FILE)


def bloquer(user_id, montant):
    """Débite la mise et retourne son identifiant, ou None si le solde est insuffisant."""
    uid = str(user_id)
    if montant <= 0 or users_data[uid]["pieces"] < montant:
        return None
    mise_id = str(max((int(i) for i in _mises), default=0) + 1)
    _mises[mise_id] = {"joueur": uid, "montant": montant}
    save_data(MISES_FILE, _mises, keys=[mise_id])
    users_data[uid]["pieces"] -= montant
    save_users(uid)
    return mise_id


def cloturer(mise_id):
    """La partie est finie : la mise n'est plus à rendre. False si elle était déjà close."""
    if _mises.pop(mise_id, None) is None:
        return False
    save_data(MISES_FILE, _mises, keys=[mise_id])
    return True


def rembourser(mise_id):
    mise = _mises.get(mise_id)
    if mise is None or not cloturer(mise_id):
        return False
    users_data[mise["joueur"]]["pieces"] += mise["montant"]
    save_users(mise["joueur"])
    return True


def rembourser_tout():
    return sum(rembourser(mise_id) for mise_id in list(_mises))
