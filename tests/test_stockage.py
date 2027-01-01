import json
import os
import sqlite3
from datetime import datetime

import core
from utils import helpers, load_data, save_data


def test_import_unique_de_l_ancien_json():
    chemin = f"{helpers.DATA_DIR}/essai_import.json"
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump({"1": {"pieces": 5}}, f)
    data = load_data(chemin)
    data["1"]["pieces"] = 9
    save_data(chemin, data)
    assert load_data(chemin) == {"1": {"pieces": 9}}  # la base l'emporte sur le vieux fichier


def test_ecriture_partielle_et_suppression():
    chemin = "bot_data/essai.json"
    data = {"a": 1, "b": 2}
    save_data(chemin, data)
    data.update(a=10, b=20)
    save_data(chemin, data, keys=["a"])
    assert load_data(chemin) == {"a": 10, "b": 2}
    del data["a"]
    save_data(chemin, data)
    assert load_data(chemin) == {"b": 20}


def test_mise_a_niveau_des_anciens_profils():
    save_data(core.CHALLENGES_FILE, {"1": {"completed": [{}, {}]}})
    profils = {"1": {"coins": 12.5}}
    core.database._mettre_a_niveau_profils(profils)
    assert profils["1"] == {"pieces": 12, "xp": 0, "niveau": 1, "messages": 0, "inventaire": [], "missions_terminees": 2}


def test_sauvegarde_lisible_et_rotation():
    save_data("bot_data/essai_sauvegarde.json", {"cle": "valeur"})
    os.makedirs(helpers.BACKUP_DIR, exist_ok=True)
    for jour in range(1, 11):
        open(f"{helpers.BACKUP_DIR}/block_bot-2020-01-{jour:02d}.db", "w").close()
    chemin = helpers.sauvegarder_base(garder=7)
    assert f"{datetime.now():%Y-%m-%d}" in chemin
    assert len(os.listdir(helpers.BACKUP_DIR)) == 7
    copie = sqlite3.connect(chemin)
    assert copie.execute("SELECT valeur FROM donnees WHERE espace = 'essai_sauvegarde'").fetchone() == ('"valeur"',)
    copie.close()
