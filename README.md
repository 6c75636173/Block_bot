<div align="center">

# Block_bot

**Un bot Discord en français pour faire vivre un serveur : économie, casino, gangs, modération.**

![55 commandes](https://img.shields.io/badge/commandes-55-5B63E6)
![Python 3.11 ou plus récent](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![discord.py 2.7](https://img.shields.io/badge/discord.py-2.7-5865F2?logo=discord&logoColor=white)
![Données en SQLite](https://img.shields.io/badge/donn%C3%A9es-SQLite-F97316)

[Fonctions](#fonctions) · [Installation](#installation) · [Premiers réglages](#premiers-réglages) · [Toutes les commandes](COMMANDES.md) · [Documentation technique](DOCUMENTATION.md)

<img src="docs/apercu.webp" alt="Cinq réponses du bot : un profil, une partie de blackjack, le travail, la boutique et les caisses" width="860">

</div>

<sub>Aperçu reproduit à partir des vraies réponses du bot, avec un membre inventé.</sub>

## Fonctions

| Thème | Ce qu'il propose |
|---|---|
| 💰 **Économie** | Niveaux et XP, récompense quotidienne, travail, entreprises, boutique, marché entre joueurs |
| 🎰 **Casino** | Blackjack, poker à deux, machine à sous, roulettes, course de chevaux, pile ou face |
| 🎁 **Objets** | Tickets à gratter, caisses, bonus temporaires, fabrication et fusion |
| 👥 **Vie du serveur** | Gangs avec banque commune, mariages, paris, duels, anniversaires, succès |
| 🛡️ **Modération** | Avertissements, prison temporaire, sanctions automatiques, captcha à l'arrivée, journal des événements |
| ⚙️ **Administration** | Un seul panneau à boutons, `/admin`, pour gérer les pièces, l'XP et la boutique |

Tout passe par des commandes `/`, avec des boutons et des menus. Les pièces sont une **monnaie fictive** : aucun argent réel n'est en jeu.

## Installation

**Il vous faut** Python 3.11 ou plus récent, et un serveur Discord que vous administrez.

### 1. Créer le bot sur Discord

1. Dans le [portail développeur](https://discord.com/developers/applications), choisissez **New Application**, puis l'onglet **Bot**.
2. Activez **Server Members Intent** et **Message Content Intent** : sans eux, le bot ne démarre pas.
3. Copiez le jeton (**Reset Token**). Il donne le contrôle du bot, ne le partagez jamais.
4. Dans **OAuth2 > URL Generator**, cochez `bot` et `applications.commands`, puis les permissions ci-dessous. Ouvrez l'adresse obtenue pour inviter le bot.

<details>
<summary>Permissions nécessaires</summary>
<br>

| Permission | Pour |
|---|---|
| Voir les salons, envoyer des messages, intégrer des liens, joindre des fichiers | Répondre et afficher le captcha |
| Gérer les rôles | Prison, vérification, rôles temporaires de la boutique, anniversaires |
| Gérer les salons | Créer le salon `#prison` |
| Gérer les messages | `/nettoyer` |
| Expulser et bannir des membres | `/expulser`, `/bannir`, `/debannir` |
| Exclure temporairement des membres | Sanctions automatiques |
| Voir les logs du serveur | Indiquer l'auteur d'une action dans le journal |

Placez le rôle du bot **au-dessus** des rôles qu'il doit donner ou retirer.

</details>

### 2. Lancer le bot

```bash
git clone https://github.com/6c75636173/Block_bot.git
cd Block_bot
pip install -r requirements.txt
```

Copiez `.env.example` en `.env`, collez-y votre jeton, puis :

```bash
python main/block_bot.py
```

Les commandes apparaissent dans Discord après quelques minutes, parfois jusqu'à une heure la première fois.

## Premiers réglages

| Commande | Effet |
|---|---|
| `/admin` | Ouvre le panneau d'administration |
| `/journaux configurer` | Choisit le salon du journal, qui reçoit aussi les erreurs du bot |
| `/verification configurer` | Met en place le captcha à l'arrivée |
| `/sanctions ajouter` | Sanctionne automatiquement après un certain nombre d'avertissements |
| `/anniversaire configurer_salon` | Choisit le salon des anniversaires |

Pour limiter une commande à certains membres : **Paramètres du serveur > Intégrations**.

## Données

Tout est enregistré dans la base `bot_data/block_bot.db`, créée au premier lancement : profils, pièces, gangs, réglages. Le dossier `bot_data/` n'est jamais envoyé sur Git, comme le fichier `.env`.

Le bot en fait une copie à chaque démarrage puis toutes les 24 heures dans `bot_data/sauvegardes/`, et garde les 7 derniers jours. **Pour restaurer une copie** : arrêtez le bot, supprimez `block_bot.db`, `block_bot.db-wal` et `block_bot.db-shm`, puis renommez la copie en `block_bot.db`.

**Vous veniez d'une version avec des fichiers JSON ?** Ils sont importés tout seuls au premier démarrage, puis ne servent plus. Ils restent en place : gardez-les le temps de vérifier que tout va bien.

## Aller plus loin

- [**COMMANDES.md**](COMMANDES.md) : les 55 commandes, avec les prix, les gains et les délais
- [**DOCUMENTATION.md**](DOCUMENTATION.md) : l'organisation du code, le fonctionnement interne et l'historique des correctifs
