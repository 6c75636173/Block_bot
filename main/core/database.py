"""
core/database.py — Chargement des données persistantes au démarrage (base SQLite, voir
utils/helpers.py), et mise à niveau des anciens profils.
"""

from utils import load_data, save_data
from .config import USERS_FILE, SHOP_FILE, WARNINGS_FILE, DAILY_FILE, CHALLENGES_FILE, VERIFICATION_FILE


def nouveau_profil():
    return {"xp": 0, "niveau": 1, "pieces": 100, "messages": 0, "inventaire": [], "missions_terminees": 0}


class Profils(dict):
    """Profils des joueurs : lire un profil absent le crée.

    Un membre qui n'a encore jamais écrit peut ainsi utiliser n'importe quelle commande."""

    def __missing__(self, user_id):
        self[user_id] = nouveau_profil()
        return self[user_id]


users_data = Profils(load_data(USERS_FILE))


def _mettre_a_niveau_profils(data):
    defis = None
    for uid, profil in data.items():
        if "coins" in profil:
            profil["pieces"] = profil.pop("coins")
        if "missions_terminees" not in profil:
            # Les anciens défis quotidiens ont fusionné avec les missions : on garde leur compteur
            if defis is None:
                defis = load_data(CHALLENGES_FILE)
            profil["missions_terminees"] = len(defis.get(uid, {}).get("completed", []))
        for cle, valeur in nouveau_profil().items():
            profil.setdefault(cle, valeur)
        # La machine à sous a pu laisser des soldes à virgule
        profil["pieces"] = int(profil["pieces"])
    if data:
        save_data(USERS_FILE, data)


_mettre_a_niveau_profils(users_data)

shop_items = load_data(SHOP_FILE, {
    "Rôle VIP": {"prix": 1000, "description": "Accède au salon VIP", "type": "role"},
    "Changement de pseudo": {"prix": 500, "description": "Change votre pseudo une fois", "type": "service"},
    "Badge Légende": {"prix": 2000, "description": "Un badge exclusif", "type": "badge"}
})
save_data(SHOP_FILE, shop_items)

warnings_data = load_data(WARNINGS_FILE)
daily_data = load_data(DAILY_FILE)
verification_config = load_data(VERIFICATION_FILE)  # {guild_id: {"channel_id", "verified_role_id", "unverified_role_id", "log_channel_id"}}
