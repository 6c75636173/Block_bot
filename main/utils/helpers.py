"""
utils/helpers.py — Fonctions et données partagées entre tous les modules du bot.

- load_data / save_data : stockage dans une base SQLite unique (bot_data/block_bot.db).
  Chaque ancien fichier JSON y est un « espace » (users, gangs, ...) ; chaque clé de premier
  niveau y est une ligne. Un ancien fichier JSON est importé une seule fois, puis ignoré.
- sauvegarder_base : copie datée de la base, avec rotation
- SPECIAL_ITEMS, cooldowns persistants
"""

import copy
import json
import os
import sqlite3
from datetime import datetime

# ========== CHEMINS ==========
DATA_DIR = "bot_data"
DB_FILE = f"{DATA_DIR}/block_bot.db"
BACKUP_DIR = f"{DATA_DIR}/sauvegardes"
COOLDOWNS_FILE = f"{DATA_DIR}/cooldowns.json"


# ========== STOCKAGE SQLITE ==========
_connexion = None
_derniers_ecrits = {}  # {espace: {clé: texte JSON}} — pour n'écrire que ce qui a changé


def _base():
    global _connexion
    if _connexion is None:
        os.makedirs(DATA_DIR, exist_ok=True)
        _connexion = sqlite3.connect(DB_FILE)
        _connexion.execute("PRAGMA journal_mode=WAL")
        with _connexion:
            _connexion.execute("CREATE TABLE IF NOT EXISTS espaces (nom TEXT PRIMARY KEY)")
            _connexion.execute(
                "CREATE TABLE IF NOT EXISTS donnees ("
                "espace TEXT NOT NULL, cle TEXT NOT NULL, valeur TEXT NOT NULL, "
                "PRIMARY KEY (espace, cle))"
            )
    return _connexion


def _espace(file_path):
    return os.path.splitext(os.path.basename(file_path))[0]


def load_data(file_path, default=None):
    """Charge un espace. Au premier appel, reprend l'ancien fichier JSON s'il existe."""
    base = _base()
    espace = _espace(file_path)
    if base.execute("SELECT 1 FROM espaces WHERE nom = ?", (espace,)).fetchone():
        lignes = base.execute(
            "SELECT cle, valeur FROM donnees WHERE espace = ? ORDER BY rowid", (espace,)
        ).fetchall()
        _derniers_ecrits[espace] = dict(lignes)
        return {cle: json.loads(valeur) for cle, valeur in lignes}

    if os.path.exists(file_path):
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        save_data(file_path, data)
        print(f"🔄 {file_path} importé dans {DB_FILE}")
        return data
    return {} if default is None else copy.deepcopy(default)


def save_data(file_path, data, keys=None):
    """Enregistre un espace en une seule transaction.

    `keys` limite l'écriture à ces clés (utile à chaque message) ; sinon tout est comparé."""
    base = _base()
    espace = _espace(file_path)
    ecrits = _derniers_ecrits.setdefault(espace, {})

    if keys is None:
        cibles = {str(cle): valeur for cle, valeur in data.items()}
        supprimees = [cle for cle in ecrits if cle not in cibles]
    else:
        keys = [str(cle) for cle in keys]
        cibles = {cle: data[cle] for cle in keys if cle in data}
        supprimees = [cle for cle in keys if cle not in data and cle in ecrits]

    textes = {cle: json.dumps(valeur, ensure_ascii=False) for cle, valeur in cibles.items()}
    modifiees = {cle: texte for cle, texte in textes.items() if ecrits.get(cle) != texte}

    with base:
        base.execute("INSERT OR IGNORE INTO espaces (nom) VALUES (?)", (espace,))
        base.executemany("DELETE FROM donnees WHERE espace = ? AND cle = ?", [(espace, cle) for cle in supprimees])
        base.executemany(
            "INSERT INTO donnees (espace, cle, valeur) VALUES (?, ?, ?) "
            "ON CONFLICT (espace, cle) DO UPDATE SET valeur = excluded.valeur",
            [(espace, cle, texte) for cle, texte in modifiees.items()]
        )
    ecrits.update(modifiees)
    for cle in supprimees:
        del ecrits[cle]


def sauvegarder_base(garder=7):
    """Copie la base dans bot_data/sauvegardes/ (une par jour) et garde les `garder` dernières."""
    os.makedirs(BACKUP_DIR, exist_ok=True)
    chemin = f"{BACKUP_DIR}/block_bot-{datetime.now():%Y-%m-%d}.db"
    temporaire = f"{chemin}.tmp"
    if os.path.exists(temporaire):
        os.remove(temporaire)
    copie = sqlite3.connect(temporaire)
    try:
        _base().backup(copie)
    finally:
        copie.close()
    os.replace(temporaire, chemin)
    anciennes = sorted(f for f in os.listdir(BACKUP_DIR) if f.startswith("block_bot-") and f.endswith(".db"))
    for nom in anciennes[:-garder]:
        os.remove(f"{BACKUP_DIR}/{nom}")
    return chemin


# ========== ITEMS SPÉCIAUX (source unique) ==========
# Anciennement dupliqué à l'identique dans items_system.py ET addictive_systems.py
# (avec un léger risque de désync : addictive_systems.py n'avait pas les 3 items craftés).
# Toute modification d'un item (valeur, description...) ne se fait plus qu'ici.
SPECIAL_ITEMS = {
    "🎭 Masque Mystérieux":   {"description": "Un masque rare et élégant",         "value": 150},
    "👑 Couronne Dorée":      {"description": "Une couronne digne d'un roi",        "value": 500},
    "💎 Diamant Éternel":     {"description": "Un diamant d'une pureté incroyable", "value": 1000},
    "🏆 Trophée du Champion": {"description": "Le trophée ultime",                 "value": 750},
    "🎨 Tableau Ancien":      {"description": "Une œuvre d'art précieuse",          "value": 300},
    "🔮 Orbe de Cristal":     {"description": "Un orbe mystique",                   "value": 400},
    "⚔️ Épée Légendaire":     {"description": "Une arme légendaire",                "value": 600},
    "🎪 Ticket VIP":          {"description": "Accès VIP illimité",                 "value": 200},
    "🌟 Étoile Filante":      {"description": "Une étoile capturée",                "value": 350},
    "🎁 Boîte Cadeau Géante": {"description": "Une énorme boîte cadeau",            "value": 250},
    # Items craftés (uniquement obtenables via /craft)
    "🌈 Épée Diamantée":      {"description": "Une épée forgée avec un diamant",    "value": 2000},
    "🔥 Orbe Enflammé":       {"description": "Un orbe d'une puissance incroyable", "value": 1200},
    "🎭👑 Masque Royal":      {"description": "Un masque de royauté absolue",       "value": 800},
}

# Items obtenables uniquement via /craft — ne doivent jamais tomber en loot
# (caisses, missions, tickets...). Séparé explicitement pour ne pas changer
# l'équilibrage du jeu en centralisant SPECIAL_ITEMS.
CRAFTED_ITEMS = {"🌈 Épée Diamantée", "🔥 Orbe Enflammé", "🎭👑 Masque Royal"}
DROPPABLE_ITEMS = [item for item in SPECIAL_ITEMS if item not in CRAFTED_ITEMS]


# ========== COOLDOWNS PERSISTANTS ==========
# Remplace les dicts en mémoire (work_cooldown = {}, crime_cooldown = {}, race_cooldowns = {}, etc.)
# qui étaient perdus à chaque redémarrage du bot. Stocké dans l'espace « cooldowns »
# sous la forme {user_id: {cle_cooldown: "2026-08-13T12:00:00.000000"}}.
_cooldowns = load_data(COOLDOWNS_FILE)


def set_cooldown(user_id, key, end_time: datetime):
    """Enregistre la fin de cooldown `key` pour un utilisateur (ex: 'work', 'crime', 'race')."""
    uid = str(user_id)
    _cooldowns.setdefault(uid, {})[key] = end_time.isoformat()
    save_data(COOLDOWNS_FILE, _cooldowns, keys=[uid])


def check_cooldown(user_id, key):
    """
    Vérifie si le cooldown `key` est terminé pour un utilisateur.
    Retourne (dispo: bool, secondes_restantes: float).
    """
    uid = str(user_id)
    ts = _cooldowns.get(uid, {}).get(key)
    if ts is None:
        return True, 0.0

    end_time = datetime.fromisoformat(ts)
    remaining = (end_time - datetime.now()).total_seconds()
    if remaining <= 0:
        return True, 0.0
    return False, remaining
