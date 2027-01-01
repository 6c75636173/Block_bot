# 🤖 Toutes les commandes

> Toutes les commandes ci-dessous ont été extraites **directement du bot en exécution**
> (`bot.tree.get_commands()`), pas recopiées à la main — donc garanties synchrones avec le code.
> 55 commandes au premier niveau, 82 en comptant les sous-commandes. La monnaie du bot s'appelle **pièces**.
>
> Pour l'architecture du code, la configuration technique et l'historique des correctifs,
> voir `DOCUMENTATION.md`.

---

## 📊 Profil & Classements

| Commande | Description |
|---|---|
| `/profil [@membre]` | Profil complet : niveau, XP, pièces, streak, missions, objets |
| `/leaderboard [categorie]` | Classement du serveur — choix : XP, Plus riches, Plus gros joueurs, Plus gros perdants, Business |
| `/inventaire` | Inventaire complet (objets boutique + items spéciaux) |

**Rangs disponibles :**

| Niveau requis | Rang |
|---|---|
| 1 | Débutant |
| 5 | Membre Actif |
| 10 | Vétéran |
| 15 | Expert |
| 20 | Légende |
| 30 | Maître |

> Un message rapporte **15 XP**, au maximum une fois par minute. Chaque level up donne **+50 pièces**.

---

## 🛒 Boutique

| Commande | Description |
|---|---|
| `/boutique` | Menu à boutons : 🛍️ Acheter, 🏪 Marché, 🎒 Inventaire |
| `/acheter [item]` | Acheter directement un objet (autocomplétion sur les items disponibles) |

---

## 🛡️ Modération
> *Nécessite des permissions modérateur/admin*

| Commande | Description |
|---|---|
| `/avertir [@membre] [raison]` | Avertir un membre |
| `/avertissements [@membre]` | Voir les avertissements d'un membre |
| `/effacer_avertissements [@membre] [numero]` | Effacer tous les avertissements, ou un seul (admin) |
| `/expulser [@membre] [raison]` | Expulser un membre |
| `/bannir [@membre] [raison]` | Bannir un membre |
| `/debannir [utilisateur] [raison]` | Lever un bannissement (collez l'identifiant si la personne n'apparaît pas) |
| `/nettoyer [nombre] [@membre]` | Supprimer des messages (max 100) |

### Sanctions automatiques (`/sanctions ...`, Admin)

| Sous-commande | Description |
|---|---|
| `/sanctions ajouter [avertissements] [action] [minutes]` | À ce nombre d'avertissements : exclusion temporaire, expulsion ou bannissement |
| `/sanctions retirer [avertissements]` | Retirer un palier |
| `/sanctions voir` | Voir les paliers |

Aucun palier n'est actif par défaut.

---

## 🔒 Prison (Admin)

| Commande | Description |
|---|---|
| `/emprisonner [@membre] [raison]` | Emprisonne un membre de façon permanente |
| `/emprisonner_temporaire [@membre] [durée_min] [raison]` | Prison temporaire (1 min → 7 jours) |
| `/liberer [@membre]` | Libère un prisonnier manuellement |

Crée automatiquement le rôle `🔒 Prison` et le salon `#prison` si absents. Anciens rôles
restaurés à la libération. Vérification des libérations automatiques toutes les 30 secondes.
Un prisonnier qui quitte le serveur puis revient retourne en prison jusqu'à la fin de sa peine.

---

## 🎰 Casino

| Commande | Description |
|---|---|
| `/pile_ou_face [mise] [pile/face]` | Pile ou face — 50/50, gain x2 (mise min. 10) |
| `/blackjack [mise]` | Blackjack contre le bot (mise min. 50, x2.5 si blackjack naturel), mise bloquée dès le début |
| `/roulette [mise]` | Roulette russe — 1 chance sur 5 de perdre la mise, x1.2 si vous survivez (mise 10 à 100) |
| `/roulette_sovietique [mise]` | 5 chances sur 6 de mourir, x5.5 si survie (mise 50 à 1000) |
| `/machine_a_sous [mise]` | Machine à sous avec jackpot progressif (cooldown 10s après la fin du spin) |
| `/des [nombre] [faces]` | Lancer des dés (1-10 dés, 4/6/8/12/20 faces) |
| `/poker [@adversaire] [mise]` | Poker Texas Hold'em 1v1 (buy-in 10-1000), chacun voit ses cartes avec 👀 |
| `/course [cheval] [mise]` | Course de chevaux (10-1000 pièces, cooldown 2min) |

**Chevaux disponibles :**

| Cheval | Chances de gagner | Gain si victoire |
|---|---|---|
| 🎠 Carousel | 30% | x3 |
| 🐴 Spirit | 25% | x3.7 |
| 🐎 Thunder | 20% | x4.6 |
| 🏇 Lightning | 15% | x6.1 |
| 🦄 Mystique | 10% | x9.2 |

> Tous les jeux contre le bot rendent en moyenne un peu moins que la mise, sauf pile ou face (50/50).

---

## 🎮 Fun (`/fun ...`)

| Sous-commande | Description |
|---|---|
| `/fun calin [@membre]` | Câlin |
| `/fun clasher [@membre]` | Insulte gentiment quelqu'un |
| `/fun boule_magique [question]` | Boule magique |
| `/fun paff [@membre]` | Mesure le paff (déterministe par ID) |
| `/fun duel [@membre] [mise]` | Duel pierre-papier-ciseaux avec mise (min. 10 pièces) |

---

## 💑 Mariage

| Commande | Description |
|---|---|
| `/epouser [@membre]` | Demander quelqu'un en mariage |
| `/divorce` | Divorcer de son partenaire |
| `/partenaire [@membre]` | Voir le partenaire d'un membre |

> Chaque conjoint reçoit 10% des gains de l'autre au casino, au travail, aux crimes et aux braquages.

---

## 👑 Gang (`/gang ...`)

| Sous-commande | Description |
|---|---|
| `/gang creer [nom]` | Créer un gang (coût : 1000 pièces) |
| `/gang inviter [@membre]` | Inviter un membre (leader uniquement) |
| `/gang deposer [montant]` | Déposer dans la banque du gang |
| `/gang retirer [montant]` | Retirer de la banque (leader uniquement) |
| `/gang info` | Infos du gang |
| `/gang quitter` | Quitter son gang (membres uniquement) |
| `/gang dissoudre` | Dissoudre le gang (leader uniquement) — retourne la banque au leader |

---

## 💼 Travail, Crime & Entreprise

| Commande | Description | Cooldown |
|---|---|---|
| `/travailler` | Gagner des pièces | 1 heure |
| `/crime` | Crime risqué (40% de succès) | 30 minutes |
| `/braquage [@complice1] [@complice2]` | Braquage en équipe (30% de succès, gains partagés) | 2 heures |
| `/entreprise` | Boutique + gestion de votre entreprise (boutons Réclamer/Améliorer/Vendre) | — |

**Types d'entreprise (revenus passifs, max 24h en attente) :**

| Entreprise | Prix | Revenu niveau 1 | Niveau max |
|---|---|---|---|
| 🍕 Pizzeria | 5 000 pièces | 60 pièces/h | 10 |
| 🎰 Mini Casino | 15 000 pièces | 187 pièces/h | 10 |
| 🎵 Boîte de Nuit | 25 000 pièces | 325 pièces/h | 10 |
| 💻 Ferme Crypto | 50 000 pièces | 540 pièces/h | 10 |
| 🏰 Empire Commercial | 100 000 pièces | 1 120 pièces/h | 10 |

> La vente d'une entreprise rembourse 50% de l'investissement total.
> Classement disponible via `/leaderboard business`.

---

## 🎯 Missions

| Commande | Description |
|---|---|
| `/missions` | Défi du jour, missions quotidiennes et hebdomadaires, bouton 🎁 pour tout récupérer |

| Mission quotidienne | Objectif | Récompense |
|---|---|---|
| 💬 Bavard | 50 messages | 20 pièces + ticket Triple Match |
| 🎰 Chanceux | 3 parties de casino gagnées | Caisse Argent |
| 🎲 Joueur | 5 parties de casino | 100 pièces |
| 🎫 Gratteur | 5 tickets grattés | Ticket Lucky 7 |
| 📦 Collectionneur | 3 caisses ouvertes | 50 pièces |
| 💸 Dépensier | 500 pièces dépensées | 100 pièces |
| 👷 Travailleur | Travailler 3 fois | 100 pièces |
| 📈 Progresser | Monter d'un niveau | 200 pièces |

| Mission hebdomadaire | Objectif | Récompense |
|---|---|---|
| 🎲 Joueur Assidu | 50 parties de casino | Caisse Or + 100 pièces |
| 💰 Riche | 500 pièces gagnées au casino | Objet au hasard + 200 pièces |
| 🎫 Maître Gratteur | 25 tickets grattés | Caisse Légendaire |
| 📦 Grand ouvreur | 15 caisses ouvertes | 300 pièces + ticket Royal |

> **⭐ Défi du jour :** une des missions quotidiennes, tirée au sort chaque jour pour chaque joueur, rapporte
> 300 pièces de plus. Le poker et les duels ne comptent pas comme des parties de casino.

---

## 🎟️ Tickets, Caisses, Objets & Craft

| Commande | Description |
|---|---|
| `/tickets acheter [type]` | Voir la description puis acheter et gratter un ticket |
| `/tickets voir` | Voir les tickets disponibles, leurs prix et leurs descriptions |
| `/caisses acheter [type]` | Voir le contenu possible puis acheter et ouvrir une caisse |
| `/caisses voir` | Voir les caisses disponibles, leurs prix et leurs contenus |
| `/objet_vendre [item]` | Vendre un objet (80% de sa valeur, autocomplétion) |
| `/objet_utiliser [item]` | Activer le bonus d'un objet (autocomplétion) |
| `/objet_fusionner [item1] [item2]` | Fusionner deux objets (autocomplétion sur les deux) |
| `/bonus` | Voir ses bonus actifs |
| `/fabriquer` | Voir les recettes de craft |

**Types de tickets :**

| Ticket | Prix | Description |
|---|---|---|
| 💎 Triple Match | 10 pièces | Grille 3x3, trouve 3 symboles identiques |
| 🍀 Lucky 7 | 25 pièces | Grille 2x3, trouve des 7 |
| 💰 Jackpot | 50 pièces | Grille 3x3, aligne des montants |
| 👑 Royal Scratch | 100 pièces | Grille 3x3, symboles royaux |
| 🎁 Mystery Box | 5 pièces | Ticket 1x1, 1 chance sur 3 de gagner entre 5 et 14 pièces |

> Un ticket sur cinq du même type est offert. Les tickets gratuits (caisses, missions) sont utilisés en premier.
> Un objet est garanti après 4 000 pièces dépensées en caisses sans en trouver.
> Chaque bonus d'objet rapporte au maximum la valeur de l'objet, en pièces.

**Recettes de craft :**

| Résultat | Ingrédients | Effet |
|---|---|---|
| 🌈 Épée Diamantée | 💎 Diamant Éternel + ⚔️ Épée Légendaire | +25% tous gains (2h) |
| 🔥 Orbe Enflammé | 🔮 Orbe de Cristal + 🌟 Étoile Filante | x2 gains casino (1h) |
| 🎭👑 Masque Royal | 🎭 Masque Mystérieux + 👑 Couronne Dorée | +35% tous gains (1h30) |

---

## 🏪 Marché entre joueurs

| Sous-commande | Description |
|---|---|
| `/marche voir` | Voir tous les items en vente sur le marché |
| `/marche vendre [item] [prix] [quantite]` | Mettre en vente (prix par unité, autocomplétion, quantité par défaut : 1) |
| `/marche acheter [listing_id] [quantite]` | Acheter (total ou partiel) |
| `/marche annuler [listing_id]` | Retirer son annonce (rend toute la quantité restante) |

> **Limite :** Une seule annonce par item par vendeur, maximum **3 types d'items différents** en vente simultanément par joueur.
> Accessible aussi via `/boutique` → bouton 🏪, avec des formulaires à remplir.

---

## 🎲 Paris

| Commande | Description |
|---|---|
| `/creer_pari [question] [option1] [option2]` | Créer un pari |
| `/parier [id] [option] [montant]` | Parier sur un résultat ; parier à nouveau sur la même option augmente la mise |
| `/fermer_pari [id] [gagnant]` | Fermer le pari et distribuer les gains (créateur ou admin n'ayant pas parié) |
| `/paris` | Voir les paris actifs |

---

## 💰 Économie de base

| Commande | Description |
|---|---|
| `/donner [@membre] [montant] [raison]` | Donner des pièces (min. 10, raison optionnelle) |
| `/echanger [@membre] [objet]` | Proposer un échange d'objet |

---

## ⏰ Quotidien & Cycle jour/nuit

| Commande | Description |
|---|---|
| `/quotidien [@membre]` | Réclame la récompense du jour, ou consulte le streak (le vôtre ou celui d'un membre si déjà réclamé / si @membre précisé) |
| `/periode` | Période actuelle et bonus en cours |

**Récompense quotidienne :** base 100 pièces + bonus streak (+50/jour, max +500) + bonus
semaine tous les 7 jours (+1000 pièces).

| Période | Horaires | Bonus |
|---|---|---|
| 🌅 Aube | 6h–8h | Travail +15%, Machine à sous +10%, Tickets -10% |
| ☀️ Jour | 8h–18h | Travail +30%, Crime -20% |
| 🌆 Crépuscule | 18h–20h | Crime +20%, Machine à sous +20%, Tickets -15% |
| 🌙 Nuit | 20h–6h | Machine à sous +5%, Crime +50%, Travail -30% |

---

## 🏆 Succès

| Commande | Description |
|---|---|
| `/succes [@membre]` | Voir les succès débloqués (12 au total) |

| Succès | Condition | Récompense |
|---|---|---|
| 🩸 First Blood | Perds vos premiers 100 pièces au casino | 50 pièces |
| 🎰 Gambler | Joue 100 parties au casino | 500 pièces |
| 💎 High Roller | Mise 10 000 pièces en une partie | 1 000 pièces |
| 🍀 Lucky Streak | Gagne 10 parties d'affilée | 2 000 pièces |
| 💸 Broke | Tombe à 0 pièce | 100 pièces |
| 💰 Millionaire | Atteins 10 000 pièces | 500 pièces |
| 💑 Married | Marie-vous avec quelqu'un | 300 pièces |
| 💔 Divorced | Divorce | 100 pièces |
| 👑 Gang Leader | Crée un gang | 500 pièces |
| 👷 Worker | Travaille 50 fois | 1 000 pièces |
| 🔫 Criminal | Réussis 20 crimes | 800 pièces |
| 🏦 Heist Master | Réussis 10 braquages | 1 500 pièces |

---

## 🛡️ Vérification anti-raid (`/verification ...`)

| Sous-commande | Description | Permissions |
|---|---|---|
| `/verification configurer` | Configurer le système | Admin |
| `/verification desactiver` | Désactiver | Admin |
| `/verification verifier [code]` | Se vérifier avec le code du captcha | Tous |
| `/verification nouveau_captcha` | Demander un nouveau captcha | Tous |
| `/verification verifier_membre [@membre]` | Vérifier manuellement | Modérateur |

Captcha visuel dans le salon configuré, expire après 10 minutes.

> Le bot vérifie lui-même ces permissions, car Discord ne sait pas les régler par sous-commande.

---

## 📋 Logs (`/journaux ...`, Admin)

| Sous-commande | Description |
|---|---|
| `/journaux configurer [#salon]` | Choisir le salon de logs |
| `/journaux evenements` | Activer/désactiver les événements loggés (menu à boutons) |

Un salon de logs configuré reçoit aussi automatiquement les erreurs de commandes inattendues.

---

## 🎂 Anniversaires (`/anniversaire ...`)

| Sous-commande | Description |
|---|---|
| `/anniversaire definir [jour] [mois]` | Enregistrer son anniversaire |
| `/anniversaire supprimer` | Supprimer son anniversaire |
| `/anniversaire voir [@membre]` | Voir l'anniversaire d'un membre |
| `/anniversaire liste` | Prochains anniversaires du serveur |
| `/anniversaire configurer_salon [#salon]` | (Admin) Salon d'annonces |
| `/anniversaire configurer_role [@role]` | (Admin) Rôle temporaire du jour J |

Le jour J : +500 pièces automatiques + annonce dans le salon configuré (un seul cadeau par an).

---

## ⚙️ Administration — `/admin` (panneau à boutons)

`/admin` est une **commande unique** (pas un groupe) : tape `/admin`, un panneau interactif
s'ouvre avec 5 boutons. Aucune sous-commande n'apparaît dans le `/` — tout se passe via
menus déroulants Discord et petits formulaires.

| Bouton du panneau | Ce qu'il ouvre |
|---|---|
| 💰 **Pièces** | Sous-menu : Ajouter / Retirer / Définir / Réinitialiser → choix du membre (menu déroulant) puis montant (formulaire) |
| ⭐ **XP** | Choix du membre puis montant d'XP à ajouter |
| 🔍 **Voir un membre** | Choix du membre → affiche solde, XP, niveau, inventaire |
| 📊 **Stats économie** | Vue d'ensemble : total en circulation, moyenne, top 5, détection de soldes anormaux (basée sur la médiane) |
| 🛍️ **Boutique** | Sous-menu : Rôle temporaire / Stock limité / Retirer un item → formulaires dédiés |

**Confirmations** : Retirer des pièces, Définir un solde, Réinitialiser, et Retirer un item
de boutique affichent un message ✅/❌ avant d'agir (30s, seul l'auteur peut confirmer).

**Rôles temporaires** (bouton 🛍️ Boutique → Rôle temporaire) : le bot crée le rôle Discord
automatiquement s'il n'existe pas, l'attribue à l'achat, et le retire après la durée
choisie. Racheter avant expiration **prolonge** le temps restant (additionne, ne reset
pas). Quand plus personne ne l'a, le rôle est supprimé du serveur s'il avait été créé par le bot.

---

*Liste comparée aux commandes réellement chargées par le bot le 02/01/2027.*
