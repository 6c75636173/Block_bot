"""
core/config.py — Constantes de configuration : chemins des fichiers de données,
rangs de niveau, réglage de l'XP.
"""

import os

DATA_DIR = "bot_data"
os.makedirs(DATA_DIR, exist_ok=True)

USERS_FILE = f"{DATA_DIR}/users.json"
SHOP_FILE = f"{DATA_DIR}/shop.json"
WARNINGS_FILE = f"{DATA_DIR}/warnings.json"
DAILY_FILE = f"{DATA_DIR}/daily.json"
CHALLENGES_FILE = f"{DATA_DIR}/challenges.json"  # anciens défis, lus une fois pour reprendre le compteur
MISES_FILE = f"{DATA_DIR}/mises_en_cours.json"
VERIFICATION_FILE = f"{DATA_DIR}/verification.json"

RANKS = [
    {"niveau": 1, "xp_requis": 0, "nom": "Débutant"},
    {"niveau": 5, "xp_requis": 500, "nom": "Membre Actif"},
    {"niveau": 10, "xp_requis": 1500, "nom": "Vétéran"},
    {"niveau": 15, "xp_requis": 3000, "nom": "Expert"},
    {"niveau": 20, "xp_requis": 5000, "nom": "Légende"},
    {"niveau": 30, "xp_requis": 10000, "nom": "Maître"},
]

XP_PAR_MESSAGE = 15
XP_DELAI_SECONDES = 60
