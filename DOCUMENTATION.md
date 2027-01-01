# 📖 Documentation technique — Block_bot

> Pour découvrir et installer le bot, voir [`README.md`](README.md). Pour la liste de toutes les
> commandes, voir [`COMMANDES.md`](COMMANDES.md). Ce fichier couvre l'architecture du code, la
> configuration, le fonctionnement interne et l'historique des correctifs.

---

## 🏗️ Architecture du code

Depuis la réorganisation du 20/08/2026, le code est en arborescence par dossiers façon
`cogs/` : `main/block_bot.py` ne contient plus aucune commande — c'est un pur bootstrap qui
ajoute chaque sous-dossier de `cogs/` au chemin Python, crée le bot, connecte `core/`,
charge tous les cogs, et lance.

```
Block_bot/
├── bot_data/                   ← Données (exclu de git, voir .gitignore)
│   ├── block_bot.db            ← Base SQLite : tout l'état du bot
│   └── sauvegardes/            ← Une copie par jour, 7 conservées
├── main/
│   ├── block_bot.py             ← Bootstrap : ajoute cogs/*/ au path, crée le bot, charge tout, lance
│   ├── clear_commands.py        ← À lancer une seule fois pour effacer d'anciennes commandes (voir plus bas)
│   │
│   ├── core/                    ← État partagé, utilisé par tous les cogs
│   │   ├── __init__.py           ← Ré-exporte config+database+bot (import core fonctionne comme avant)
│   │   ├── config.py             ← Noms des espaces de données, RANKS, réglage de l'XP
│   │   ├── database.py           ← Chargement des données + mise à niveau des anciens profils
│   │   ├── mises.py              ← Mises bloquées pendant une partie, rendues si le bot redémarre
│   │   └── bot.py                ← Instance bot, get_user_data, get_rank_name, get_display_user, add_xp
│   │
│   ├── utils/                   ← Fonctions génériques réutilisables partout
│   │   ├── __init__.py           ← Ré-exporte helpers+permissions
│   │   ├── helpers.py            ← Stockage SQLite, sauvegardes, SPECIAL_ITEMS, cooldowns persistants
│   │   └── permissions.py        ← is_admin, refus_hierarchie, ConfirmDangerView, ask_confirmation
│   │
│   └── cogs/                    ← Un dossier par domaine
│       ├── profil/profil.py           ← /profil, /leaderboard
│       ├── economy/
│       │   ├── boutique.py             ← /boutique, /acheter, /inventaire
│       │   ├── economie.py             ← /donner
│       │   ├── quotidien.py            ← /quotidien
│       │   ├── business_system.py      ← /entreprise
│       │   ├── items_system.py         ← /objet_*, groupe /marche
│       │   ├── progression.py          ← bonus, part du conjoint, stats, succès, compteurs de missions
│       │   ├── addictive_systems.py    ← tickets, caisses, /missions
│       │   ├── temp_roles_system.py    ← rôles temporaires (achetés via /admin → Boutique)
│       │   └── economy_extensions.py   ← mariage, gang, succès, travailler/crime/braquage, duel
│       ├── casino/
│       │   ├── casino.py               ← /pile_ou_face, /des, /roulette, /roulette_sovietique, /blackjack
│       │   ├── slots_and_time.py       ← /machine_a_sous, /periode
│       │   ├── poker_system.py         ← /poker
│       │   └── horse_race.py           ← /course
│       ├── fun/fun.py                 ← groupe /fun
│       ├── paris/paris.py             ← /creer_pari, /parier, /fermer_pari, /paris
│       ├── admin/admin.py             ← /admin (panneau à boutons complet)
│       ├── moderation/
│       │   ├── moderation.py           ← /avertir, /expulser, /bannir, /nettoyer...
│       │   ├── sanctions_auto.py       ← groupe /sanctions
│       │   └── jail_system.py          ← /emprisonner, /emprisonner_temporaire, /liberer
│       ├── verification/verification_system.py  ← groupe /verification
│       ├── logs/logs_system.py        ← groupe /journaux + événements de logs
│       ├── birthday/birthday_system.py ← groupe /anniversaire
│       └── events/events.py           ← on_ready, on_member_join, on_message, gestion d'erreur globale
│
├── tests/                      ← Tests, sans connexion à Discord (voir plus bas)
├── .env                        ← Contient DISCORD_TOKEN (jamais commité)
├── README.md                   ← Présentation et installation
├── COMMANDES.md                ← Liste complète de toutes les commandes
└── DOCUMENTATION.md            ← Ce fichier
```

### Comment les imports fonctionnent entre dossiers

Les fichiers dans `cogs/*/` s'importent entre eux de façon "plate" (`import core`,
`import items_system`, `from utils import ...`) exactement comme avant la mise en
dossiers — **aucun import interne n'a eu besoin d'être réécrit**. `block_bot.py` ajoute
chaque sous-dossier de `cogs/` au chemin de recherche Python (`sys.path`) au tout début,
avant d'importer quoi que ce soit ; Python trouve donc chaque fichier peu importe dans
quel sous-dossier il se trouve. C'est un choix volontairement simple plutôt que des
imports relatifs de package (`from cogs.economy import items_system`), qui aurait demandé
de modifier chaque fichier déplacé.

### Le pattern `setup_xxx(bot, ...)`

Chaque cog expose une fonction `async def setup_xxx(bot, ...)` appelée depuis
`block_bot.py::setup_hook()`. Cette fonction attache ses commandes à `bot.tree` directement
— pas de système de Cogs discord.py (classes `commands.Cog`) : un choix volontaire pour
rester simple et cohérent avec le style déjà en place, plutôt qu'une réécriture complète
en classes.

### `core/` — état partagé

`core/` centralise tout ce qui est utilisé par plusieurs domaines à la fois : les données
utilisateur (`core.users_data`), la boutique (`core.shop_items`), les fonctions
`get_user_data`, `get_rank_name`, `get_display_user`, `add_xp` et les mises en cours
(`core.mises`) — réparti en 4 fichiers (`config.py`, `database.py`, `bot.py`, `mises.py`) mais ré-exporté
intégralement par `core/__init__.py`, donc `import core` puis `core.xxx` fonctionne
exactement comme avec l'ancien `core.py` monolithique (avant la mise en dossiers). `core.bot` est rempli une seule
fois par `block_bot.py` via `core.init_bot(bot)` au démarrage.

Les modules préexistants (`business_system.py`, `economy_extensions.py`, etc.) reçoivent
`core.users_data` en paramètre plutôt que de l'importer directement — c'est le même
dictionnaire (Python passe les objets mutables par référence), donc pas de risque de
désynchronisation entre `core/` et ces modules.

### `utils/` — fonctions génériques

Même principe que `core/` : `utils/` est réparti en `helpers.py` (stockage, items spéciaux,
cooldowns) et `permissions.py` (vérification admin, hiérarchie des rôles, confirmations).
`utils/__init__.py` ré-exporte tout.

### Stockage SQLite

`load_data(chemin)` et `save_data(chemin, data)` gardent la forme qu'ils avaient avec les
fichiers JSON, mais écrivent dans `bot_data/block_bot.db`. Le nom du « fichier » devient un
espace (`bot_data/users.json` → `users`) et chaque clé de premier niveau une ligne. Seules les
lignes modifiées sont écrites, en une transaction. Sur les chemins très fréquents, passez
`keys=[...]` (ou `core.save_users(uid)`) pour ne comparer que ces lignes.

Un ancien fichier JSON est importé une seule fois, au premier chargement de son espace.

### Ajouter un jeu

- Tirage immédiat : débiter la mise, puis `progression.regler_partie(uid, mise, retour)`.
- Partie avec des boutons : `core.mises.bloquer()` au début, `core.mises.cloturer()` à la fin,
  puis `regler_partie`. Si le bot redémarre entre les deux, la mise est rendue.
- Régler la partie **avant** l'animation, jamais après.
- Ajouter le rendement du jeu à `tests/test_equilibrage.py`.

### Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

Ils chargent le vrai bot dans un dossier temporaire, sans se connecter à Discord.

---

## 🗣️ Renommage complet en français

Toutes les commandes ont été renommées en français, et la monnaie du bot s'appelle
**pièces** (au lieu de "coins") — aussi bien dans le code (clé `user_data["pieces"]`) que
dans tout le texte affiché. Une migration automatique s'exécute au premier démarrage du
bot pour convertir les anciens fichiers `users.json` (clé `coins` → `pieces`) sans perte
de données — un message `🔄 Migration : N profil(s) converti(s)` s'affiche dans la console
si c'est le cas.

Le nombre de commandes top-level est passé de **97 à 54** en regroupant les familles de
commandes liées sous un même préfixe (`/admin`, `/verification`, `/gang`, `/marche`,
`/journaux`, `/fun`) et en fusionnant les doublons (`/profil` = ex-`/rank`+`/stats`,
`/quotidien` = ex-`/daily`+`/streak`). Modération, Prison, Paris et Casino ont été
**renommés mais pas regroupés** (décision volontaire : commandes tapées très souvent, en
réflexe — un sous-menu ajouterait de la friction).

### `/admin` : panneau à boutons plutôt que groupe

Les groupes Discord (`app_commands.Group`, utilisés par `/verification`, `/gang`,
`/marche`, `/journaux`, `/fun`) affichent quand même **toutes leurs sous-commandes**
individuellement dans le menu `/` — Discord les déplie automatiquement pour la recherche.
Ça ne réduit donc pas le nombre de lignes visibles, juste leur organisation.

`/admin` a été converti en **commande unique** avec panneau interactif (boutons → menus
déroulants Discord → petits formulaires) pour qu'une seule ligne apparaisse dans le `/`.
Toute la logique métier (ajout/retrait de pièces, XP, stats, boutique) a été extraite en
fonctions réutilisables (`do_argent_ajouter`, `do_xp_ajouter`, etc. dans
`cogs/admin/admin.py`) appelées depuis les boutons.

---

## ⚙️ Paramètres techniques

### Cooldowns
| Commande | Cooldown | Stockage |
|---|---|---|
| `/travailler` | 1 heure | espace `cooldowns` ✅ persisté |
| `/crime` | 30 minutes | espace `cooldowns` ✅ persisté |
| `/braquage` | 2 heures | espace `cooldowns` ✅ persisté |
| `/course` | 2 minutes | espace `cooldowns` ✅ persisté |
| `/machine_a_sous` | 10 secondes | espace `cooldowns` ✅ — démarre à la fin du spin, pas à l'appel |
| `/quotidien` | 24h (reset minuit) | espace `daily` ✅ |

Persistés via `main/utils/helpers.py` (`check_cooldown`/`set_cooldown`) : survivent aux redémarrages.

### Probabilités des jeux
| Jeu | Chance de gagner | Notes |
|---|---|---|
| Pile ou face | 50% | Gain x2 |
| Blackjack | Variable | x2.5 si Blackjack naturel |
| Roulette russe | 80% | x1.2 la mise si survie, mise de 10 à 100 |
| Roulette soviétique | 16.7% | x5.5 si survie |
| Course | 10 à 30% | x3 à x9.2, même rendement pour tous les chevaux |
| Crime | 40% | Multiplicateur selon période |
| Braquage | 30% | Gains partagés entre l'équipe |
| Machine à sous | Variable | Selon symboles et poids |

### Objet garanti dans les caisses
Un objet est garanti après 4 000 pièces dépensées en caisses sans en trouver. Plus un objet a de
valeur, plus il est rare.

### Plafond des bonus d'objets
Un bonus de gains rapporte au maximum la valeur de l'objet en pièces. Sans ce plafond, « x2 gains
casino » sur pile ou face créerait des pièces à l'infini.

### Détection des soldes anormaux
`/admin` → 📊 Stats économie calcule la **médiane** des soldes (pas la moyenne, qui serait
elle-même faussée par un très gros solde isolé) et signale tout solde supérieur à 20x la
médiane.

### Rôles temporaires
`/admin` → 🛍️ Boutique → Rôle temporaire : le bot crée le rôle Discord automatiquement
s'il n'existe pas, l'attribue à l'achat, le retire après la durée choisie. Racheter avant
expiration **prolonge** le temps restant (additionne, ne reset pas). Le rôle est supprimé
du serveur quand plus personne ne l'a, seulement si le bot l'avait créé. Vérification toutes les 5 minutes
(espace `temp_roles`). Le bot doit avoir la permission "Gérer les rôles", avec son propre
rôle au-dessus du rôle temporaire dans la hiérarchie — sinon l'achat est remboursé.

### Permissions par sous-commande
Discord ne règle les permissions par défaut qu'au niveau du **groupe entier** et ignore
`default_permissions` sur une sous-commande. Dans un groupe ouvert à tous, une sous-commande
réservée doit donc utiliser `@app_commands.checks.has_permissions(...)`, vérifié par le bot.

### Gestion d'erreur globale
Toute commande qui plante affiche un message clair adapté au type d'erreur (permissions
manquantes, cooldown, erreur inattendue...) au lieu du générique "L'application n'a pas
répondu". Les erreurs inattendues sont affichées en console avec la trace complète, et
envoyées automatiquement dans le salon configuré via `/journaux configurer`, si un serveur
en a un. Voir `cogs/events/events.py`.

### Redémarrage et synchronisation des commandes
Après un redémarrage, les commandes slash peuvent prendre jusqu'à **1 heure** pour se
synchroniser globalement sur Discord (souvent bien plus rapide en pratique). `block_bot.py`
appelle `bot.tree.sync()` une fois par démarrage, ce qui remplace intégralement la liste de
commandes globales par celle du code actuel — donc les anciens noms disparaissent
automatiquement avec le temps, sans action supplémentaire.

**Si d'anciennes commandes restent visibles après un renommage important :**
1. Redémarre complètement le client Discord (pas juste `Ctrl+R` — ferme et rouvre
   l'app), le client garde un cache local des commandes.
2. Si le bot a un jour été synchronisé sur un serveur spécifique (`bot.tree.sync(guild=...)`,
   pour des tests rapides), ces commandes propres au serveur ne sont **pas** effacées par
   un sync global. Utilise `main/clear_commands.py` une seule fois :
   il vide les commandes globales ET celles de chaque serveur où le bot est présent, puis
   il faut relancer `block_bot.py` normalement pour resynchroniser proprement. Supprime le
   script après usage.

Les données persistantes sont toutes dans `bot_data/` et survivent aux redémarrages,
cooldowns, paris et mises en cours compris.

---

## 🐛 Historique des correctifs

### Passe de nettoyage initiale
| Problème | Solution appliquée |
|---|---|
| Token hardcodé dans `block_bot.py` | Lu depuis `DISCORD_TOKEN` (`.env`). Le bot refuse de démarrer si absent. |
| `items_system` importé deux fois | Doublon supprimé. |
| Cooldowns perdus au redémarrage | Persistés dans `cooldowns.json`. |
| `SPECIAL_ITEMS` dupliqué dans 2 fichiers | Centralisé dans `utils/helpers.py`. |
| `business_system.py`, `horse_race.py`, `poker_system.py`, `jail_system.py` jamais branchés | Fichiers présents mais jamais importés/appelés — `/entreprise`, `/course`, `/poker`, `/emprisonner` n'existaient pas en pratique. Corrigé. |
| `/give` et `/pay` doublons stricts | Fusionnés dans `/donner` (paramètre `raison` optionnel). |
| 6 commandes de classement séparées | Fusionnées en `/leaderboard [categorie]`. |
| Docs désynchronisées (plusieurs fichiers redondants/obsolètes) | Fusionnées et régénérées depuis le code réel. |
| `/gang_disband` mentionné dans un message d'erreur alors qu'il n'a jamais existé | Message corrigé. |
| `/market_cancel` ne rendait qu'1 seul exemplaire au vendeur même si l'annonce en contenait plusieurs | Corrigé. |
| `/leaderboard` et consorts faisaient jusqu'à 10 appels API séquentiels (`bot.fetch_user`) | Nouvelle fonction `get_display_user()` : cache d'abord, API en dernier recours. |
| Détection d'anomalie économique basée sur la moyenne | Un seul très gros solde fausse la moyenne elle-même — recalculé sur la **médiane**, testé sur cas extrême et cas normal. |
| Aucune gestion d'erreur globale | Ajout de `on_app_command_error`. |
| Pas d'autocomplétion sur les noms d'items | Ajoutée sur 6 commandes. |
| Item inventaire décrit en dur une 3ᵉ fois dans `/inventaire` | Source unique désormais (`utils.SPECIAL_ITEMS` + `items_system.items_inventory`). |

### Regroupement, panneau admin & renommage FR
- **97 → 54 commandes top-level**, tout en français ; groupes `/admin`, `/verification`, `/gang`,
  `/marche`, `/journaux`, `/fun` ; fusions `/profil`, `/quotidien` ; `coins` → `pieces`
  partout avec migration automatique.
- `/admin` converti d'un groupe à sous-commandes en **panneau à boutons** (une seule
  ligne dans le `/`, tout le reste en interface) après retour utilisateur montrant que
  les groupes Discord exposent quand même toutes leurs sous-commandes dans la liste.
- Nouvelles fonctionnalités : autocomplétion sur 6 commandes, `/admin` → Stats économie,
  confirmations par bouton sur les actions destructives, optimisation réseau du
  leaderboard.

### Tentative de système multilingue (annulée)
Un système `/config` + package `i18n/` (français/anglais, un domaine traduit comme preuve
de concept) a été construit puis retiré à la demande explicite : retour à un bot
uniquement en français.

### Réorganisation en dossiers `cogs/`
- Passage d'une arborescence à plat (26 fichiers `.py` directement dans `main/`) à des
  dossiers par domaine (`cogs/economy/`, `cogs/casino/`, `cogs/moderation/`, etc.), plus
  `core/` et `utils/` éclatés en packages (`config.py`/`database.py`/`bot.py` et
  `helpers.py`/`permissions.py`/`embeds.py` respectivement).
- Compatibilité totale préservée : `core/__init__.py` et `utils/__init__.py`
  ré-exportent tout leur contenu, donc `import core` / `core.xxx` et
  `from utils import xxx` continuent de fonctionner sans qu'aucun fichier existant
  n'ait eu besoin d'être modifié pour ça.
- `block_bot.py` ajoute chaque sous-dossier de `cogs/` au chemin Python (`sys.path`) au
  démarrage, donc les imports "plats" internes à chaque fichier (`import core`,
  `import items_system`...) fonctionnent sans réécriture — seuls les noms de fichiers
  déplacés (ex: `addon_admin.py` → `cogs/admin/admin.py`) et leur import dans
  `block_bot.py` ont changé.
- `is_admin()`, `ConfirmDangerView` et `ask_confirmation()` (auparavant définis dans
  `addon_admin.py`) ont été généralisés et déplacés dans `utils/permissions.py`,
  réutilisables par n'importe quel autre cog à l'avenir.

### Refonte architecturale — addons par domaine
- `block_bot.py` réduit de **2588 à 97 lignes** : ne contient plus que le bootstrap (création
  du bot, chargement des addons, lancement).
- Tout le reste réparti en cogs par domaine sous `cogs/` plus `core/` pour l'état
  partagé (voir la section Architecture plus haut pour le détail complet).
- `/verification` était coupé en deux (une partie dans `block_bot.py`, une partie dans
  `verification_system.py`) — entièrement consolidé dans `verification_system.py`.
- Nettoyage des commentaires superflus dans tous les fichiers (ceux qui ne faisaient que
  répéter ce que la ligne suivante fait déjà) — gardés uniquement ceux expliquant une
  raison, un cas limite, ou un choix d'architecture non-évident.
- Toute la documentation `.md` fusionnée en 2 fichiers : `COMMANDES.md` (liste complète
  des commandes) et ce fichier (`DOCUMENTATION.md`).
- Un incident d'extraction (perte accidentelle d'un bloc de code lors d'un remplacement
  trop large) a été détecté immédiatement grâce aux tests systématiques après chaque
  étape, et corrigé par récupération depuis une sauvegarde intermédiaire — depuis, chaque
  extraction est suivie d'un test complet et d'un checkpoint avant de continuer.

### Améliorations v8 — Rééquilibrage et stabilité

| Problème | Solution appliquée |
|---|---|
| Défis quotidiens impossibles à completer | Type "commands" jamais incrémenté — changé en "work_count" pour "Travailleur" (tracké dans `/travailler`). |
| Cooldown slots de 5s insuffisant | Augmenté à 10s pour réduire le spam. |
| Leaders de gang bloqués | Ajout de `/gang dissoudre` qui retourne la banque au leader et efface le gang. |
| Marché trop profond | La liste des annonces s'ouvre avec `/marche voir`, ou avec le bouton 🏪 de `/boutique`. |
| Spam d'items en vente | Limite: max 3 types d'items différents simultanément par vendeur (quantités illimitées pour chacun). |
| Messages `/gang quitter` dépassés | Mis à jour pour pointer vers `/gang dissoudre`. |

### Correctifs du 31/12/2026

| Problème | Solution appliquée |
|---|---|
| `/roulette_sovietique` plantait juste après son premier message | Module `asyncio` jamais importé dans `casino.py` — import ajouté. |
| Le captcha demandait de taper `/verify`, une commande disparue | Le message indique `/verification verifier [code]`. |
| Quatre autres messages citaient d'anciens noms (`/work`, `/claim_mission`, `/item_fuse`, `/placebet`) | Remplacés par `/travailler`, `/recuperer_mission`, `/objet_fusionner` et `/parier`. |
| Fautes laissées par le passage du « tu » au « vous » | Accords et majuscules corrigés. |
| `main/Ulysse.py`, copie de `block_bot.py` sous l'ancien nom du bot | Supprimé. |

### Correctifs du 02/01/2027

| Problème | Solution appliquée |
|---|---|
| N'importe qui pouvait configurer la vérification ou le rôle d'anniversaire, et s'attribuer un rôle | Permissions vérifiées par le bot. |
| L'anniversaire remplaçait le solde par 500 pièces | 500 pièces ajoutées, un seul cadeau par an. |
| Le poker plantait à chaque fin de partie, et personne ne voyait ses cartes | Fin de partie réécrite, bouton 👀, les deux joueurs valident chaque phase. |
| Les caisses ne versaient pas les pièces, et leurs objets disparaissaient | Versement corrigé, un seul inventaire partagé. |
| Un objet pouvait être vendu plusieurs fois | Possession revérifiée au moment de confirmer. |
| Un nouveau gang pouvait en écraser un autre | Identifiants jamais réutilisés par un gang existant. |
| Les peines de prison n'étaient levées qu'à midi | Vérification toutes les 30 secondes. Une deuxième peine ne fait plus perdre les rôles. |
| Un rôle existant vendu en boutique était supprimé du serveur à l'expiration | Seuls les rôles créés par le bot sont supprimés. |
| Vendre son entreprise plantait | Corrigé. |
| Le journal ne reconnaissait pas les expulsions ni les auteurs | Dates comparées dans le même fuseau. |
| Les commandes plantaient pour un membre n'ayant jamais écrit | Profil créé à la première utilisation. |
| Parier deux fois effaçait la première mise, un redémarrage effaçait tout | Mises cumulées et enregistrées. |
| Abandonner une main de blackjack évitait de perdre | Mise bloquée dès le début. |
| Presque tous les jeux rapportaient plus que la mise | Gains rééquilibrés et testés. |
| Bonus d'objets, tickets gratuits, part du conjoint, 6 succès et plusieurs missions sans effet | Branchés dans `progression.py`. |
| Défis quotidiens et missions faisaient doublon | Fusionnés dans `/missions`, `/recuperer_mission` devient un bouton. |

**Encore ouvert (décision produit, pas du nettoyage) :**

| Sujet | Pourquoi ce n'est pas fait |
|---|---|
| Tickets et caisses sont deux systèmes séparés | Les mécaniques restent distinctes, mais leurs commandes sont regroupées sous `/tickets` et `/caisses`. |
