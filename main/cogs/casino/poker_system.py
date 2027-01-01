import discord
from discord import app_commands
import random
from collections import Counter

import core

SUITS = ["♠️", "♥️", "♦️", "♣️"]
RANKS = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"]
RANK_VALUES = {r: i for i, r in enumerate(RANKS, 2)}

active_games = {}

class PokerGame:
    def __init__(self, player1_id, player2_id, buy_in):
        self.players = {
            player1_id: {"hand": [], "bet": buy_in, "folded": False, "name": ""},
            player2_id: {"hand": [], "bet": buy_in, "folded": False, "name": ""}
        }
        self.deck = self.create_deck()
        self.community_cards = []
        self.pot = buy_in * 2
        self.current_phase = "preflop"  # preflop, flop, turn, river, showdown
        self.buy_in = buy_in
        self.mise_ids = []
        self.checks = set()  # joueurs ayant validé la phase en cours
        
    def create_deck(self):
        deck = [(rank, suit) for suit in SUITS for rank in RANKS]
        random.shuffle(deck)
        return deck
    
    def deal_hand(self):
        for pid in self.players:
            self.players[pid]["hand"] = [self.deck.pop(), self.deck.pop()]
    
    def deal_flop(self):
        self.community_cards = [self.deck.pop(), self.deck.pop(), self.deck.pop()]
        self.current_phase = "flop"
    
    def deal_turn(self):
        self.community_cards.append(self.deck.pop())
        self.current_phase = "turn"
    
    def deal_river(self):
        self.community_cards.append(self.deck.pop())
        self.current_phase = "river"
    
    def format_card(self, card):
        return f"{card[0]}{card[1]}"
    
    def get_hand_rank(self, cards):
        """Évalue une main de poker (retourne (rank, high_card))"""
        if len(cards) < 5:
            return (0, 0)
        
        from itertools import combinations
        best_hand = (0, [])
        
        for combo in combinations(cards, 5):
            rank = self.evaluate_5_cards(list(combo))
            if rank > best_hand:
                best_hand = rank
        
        return best_hand
    
    def evaluate_5_cards(self, cards):
        """Évalue exactement 5 cartes"""
        ranks = [RANK_VALUES[c[0]] for c in cards]
        suits = [c[1] for c in cards]
        
        rank_counts = Counter(ranks)
        is_flush = len(set(suits)) == 1
        sorted_ranks = sorted(ranks, reverse=True)
        
        is_straight = False
        if sorted_ranks == list(range(sorted_ranks[0], sorted_ranks[0] - 5, -1)):
            is_straight = True
        # Cas spécial : A-2-3-4-5
        elif sorted_ranks == [14, 5, 4, 3, 2]:
            is_straight = True
            sorted_ranks = [5, 4, 3, 2, 1]
        
        # Quinte flush royale
        if is_straight and is_flush and sorted_ranks[0] == 14:
            return (10, sorted_ranks)
        
        # Quinte flush
        if is_straight and is_flush:
            return (9, sorted_ranks)
        
        # Carré
        if 4 in rank_counts.values():
            quad = [r for r, c in rank_counts.items() if c == 4][0]
            kicker = [r for r in sorted_ranks if r != quad][0]
            return (8, [quad, kicker])
        
        # Full
        if 3 in rank_counts.values() and 2 in rank_counts.values():
            trip = [r for r, c in rank_counts.items() if c == 3][0]
            pair = [r for r, c in rank_counts.items() if c == 2][0]
            return (7, [trip, pair])
        
        # Couleur
        if is_flush:
            return (6, sorted_ranks)
        
        # Suite
        if is_straight:
            return (5, sorted_ranks)
        
        # Brelan
        if 3 in rank_counts.values():
            trip = [r for r, c in rank_counts.items() if c == 3][0]
            kickers = sorted([r for r in sorted_ranks if r != trip], reverse=True)
            return (4, [trip] + kickers)
        
        # Deux paires
        if list(rank_counts.values()).count(2) == 2:
            pairs = sorted([r for r, c in rank_counts.items() if c == 2], reverse=True)
            kicker = [r for r in sorted_ranks if r not in pairs][0]
            return (3, pairs + [kicker])
        
        # Paire
        if 2 in rank_counts.values():
            pair = [r for r, c in rank_counts.items() if c == 2][0]
            kickers = sorted([r for r in sorted_ranks if r != pair], reverse=True)
            return (2, [pair] + kickers)
        
        # Carte haute
        return (1, sorted_ranks)
    
    def get_hand_name(self, rank):
        names = {
            10: "Quinte Flush Royale 👑",
            9: "Quinte Flush",
            8: "Carré",
            7: "Full",
            6: "Couleur",
            5: "Suite",
            4: "Brelan",
            3: "Double Paire",
            2: "Paire",
            1: "Carte Haute"
        }
        return names.get(rank, "Main inconnue")

async def setup_poker(bot, users_data, save_users_callback):
    
    @bot.tree.command(name="poker", description="Défie quelqu'un au poker Texas Hold'em")
    @app_commands.describe(
        adversaire="Le joueur à défier",
        mise="Buy-in (10-1000 pièces)"
    )
    async def poker(interaction: discord.Interaction, adversaire: discord.Member, mise: int):
        user_id = str(interaction.user.id)
        opponent_id = str(adversaire.id)
        
        if adversaire.id == interaction.user.id:
            await interaction.response.send_message("❌ Vous ne pouvez pas jouer contre vous-même !", ephemeral=True)
            return
        
        if adversaire.bot:
            await interaction.response.send_message("❌ Vous ne pouvez pas jouer contre un bot !", ephemeral=True)
            return
        
        if mise < 10 or mise > 1000:
            await interaction.response.send_message("❌ La mise doit être entre 10 et 1000 pièces !", ephemeral=True)
            return
        
        if users_data[user_id]["pieces"] < mise:
            await interaction.response.send_message(
                f"❌ Pas assez de pièces ! Vous avez {users_data[user_id]['pieces']} pièces.",
                ephemeral=True
            )
            return
        
        if users_data[opponent_id]["pieces"] < mise:
            await interaction.response.send_message(
                f"❌ {adversaire.display_name} n'a pas assez de pièces !",
                ephemeral=True
            )
            return
        
        if user_id in active_games or opponent_id in active_games:
            await interaction.response.send_message("❌ L'un de vous est déjà en partie !", ephemeral=True)
            return
        
        game = PokerGame(user_id, opponent_id, mise)
        game.players[user_id]["name"] = interaction.user.display_name
        game.players[opponent_id]["name"] = adversaire.display_name
        
        class AcceptView(discord.ui.View):
            def __init__(self):
                super().__init__(timeout=60)
            
            @discord.ui.button(label="✅ Accepter", style=discord.ButtonStyle.success)
            async def accept(self, btn_interaction: discord.Interaction, button: discord.ui.Button):
                if btn_interaction.user.id != adversaire.id:
                    await btn_interaction.response.send_message("❌ Ce défi ne vous concerne pas !", ephemeral=True)
                    return
                
                if user_id in active_games or opponent_id in active_games:
                    await btn_interaction.response.send_message("❌ L'un de vous est déjà en partie !", ephemeral=True)
                    return

                # Les soldes ont pu changer depuis le défi
                for joueur in (user_id, opponent_id):
                    mise_id = core.mises.bloquer(joueur, mise)
                    if mise_id is None:
                        for deja_bloquee in game.mise_ids:
                            core.mises.rembourser(deja_bloquee)
                        self.stop()
                        await btn_interaction.response.edit_message(
                            content=f"❌ Partie annulée : {game.players[joueur]['name']} n'a plus assez de pièces.",
                            embed=None, view=None)
                        return
                    game.mise_ids.append(mise_id)

                self.stop()
                game.deal_hand()
                active_games[user_id] = game
                active_games[opponent_id] = game
                view = PokerView(interaction, game, user_id, opponent_id)
                await btn_interaction.response.edit_message(
                    content=None, embed=create_poker_embed(game, user_id, opponent_id), view=view)

            @discord.ui.button(label="❌ Refuser", style=discord.ButtonStyle.danger)
            async def refuse(self, btn_interaction: discord.Interaction, button: discord.ui.Button):
                if btn_interaction.user.id != adversaire.id:
                    await btn_interaction.response.send_message("❌ Ce défi ne vous concerne pas !", ephemeral=True)
                    return
                
                self.stop()
                await btn_interaction.response.edit_message(
                    content=f"❌ {adversaire.mention} a refusé le défi !",
                    embed=None,
                    view=None
                )
        
        embed = discord.Embed(
            title="🃏 Défi Poker Texas Hold'em",
            description=f"**{interaction.user.mention}** défie **{adversaire.mention}** au poker !",
            color=discord.Color.blue()
        )
        embed.add_field(name="💰 Buy-in", value=f"{mise} pièces chacun", inline=True)
        embed.add_field(name="🏆 Pot total", value=f"{mise * 2} pièces", inline=True)
        
        await interaction.response.send_message(content=adversaire.mention, embed=embed, view=AcceptView())

def create_poker_embed(game, p1_id, p2_id):
    """Crée l'embed du poker"""
    p1 = game.players[p1_id]
    p2 = game.players[p2_id]
    
    phase_names = {
        "preflop": "🎴 PRE-FLOP",
        "flop": "🃏 FLOP",
        "turn": "🎰 TURN",
        "river": "🌊 RIVER",
        "showdown": "🏆 SHOWDOWN"
    }
    
    embed = discord.Embed(
        title="🃏 POKER TEXAS HOLD'EM",
        description=phase_names[game.current_phase],
        color=discord.Color.gold()
    )
    
    if game.community_cards:
        cards_display = " ".join([game.format_card(c) for c in game.community_cards])
        embed.add_field(name="🎴 Table", value=cards_display, inline=False)
    
    embed.add_field(name="💰 Pot", value=f"{game.pot} pièces", inline=True)
    
    # Joueurs (sans montrer les cartes avant showdown)
    if game.current_phase != "showdown":
        status1 = "✅" if p1_id in game.checks else "⏳"
        status2 = "✅" if p2_id in game.checks else "⏳"
        embed.add_field(name=f"{status1} {p1['name']}", value="🎴 🎴", inline=True)
        embed.add_field(name=f"{status2} {p2['name']}", value="🎴 🎴", inline=True)
    
        embed.set_footer(text="Regardez vos cartes, puis faites chacun Check pour continuer")
    
    return embed

class PokerView(discord.ui.View):
    """Une seule vue pour toute la partie. Après 3 minutes sans action, elle s'arrête."""

    def __init__(self, interaction, game, p1_id, p2_id):
        super().__init__(timeout=180)
        self.interaction = interaction
        self.message = None
        self.game = game
        self.p1_id = p1_id
        self.p2_id = p2_id

    async def interaction_check(self, interaction: discord.Interaction):
        self.message = interaction.message
        if str(interaction.user.id) not in (self.p1_id, self.p2_id):
            await interaction.response.send_message("❌ Vous n'êtes pas dans cette partie !", ephemeral=True)
            return False
        if self.is_finished():
            await interaction.response.send_message("❌ La partie est terminée !", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Voir mes cartes", style=discord.ButtonStyle.primary, emoji="👀")
    async def cards_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        main = self.game.players[str(interaction.user.id)]["hand"]
        cartes = " ".join(self.game.format_card(c) for c in main)
        texte = f"🎴 Votre main : **{cartes}**"
        if self.game.community_cards:
            rang = self.game.get_hand_rank(main + self.game.community_cards)
            texte += f"\nPour l'instant : **{self.game.get_hand_name(rang[0])}**"
        await interaction.response.send_message(texte, ephemeral=True)

    @discord.ui.button(label="✅ Check", style=discord.ButtonStyle.success)
    async def check_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        game = self.game
        uid = str(interaction.user.id)
        if uid in game.checks:
            await interaction.response.send_message("⏳ C'est à votre adversaire de jouer.", ephemeral=True)
            return
        game.checks.add(uid)

        if len(game.checks) == 2:
            game.checks.clear()
            if game.current_phase == "preflop":
                game.deal_flop()
            elif game.current_phase == "flop":
                game.deal_turn()
            elif game.current_phase == "turn":
                game.deal_river()
            else:
                self.stop()
                game.current_phase = "showdown"
                await interaction.response.edit_message(embed=showdown(game, self.p1_id, self.p2_id), view=None)
                return
        await interaction.response.edit_message(embed=create_poker_embed(game, self.p1_id, self.p2_id), view=self)

    @discord.ui.button(label="❌ Fold", style=discord.ButtonStyle.danger)
    async def fold_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.stop()
        uid = str(interaction.user.id)
        self.game.players[uid]["folded"] = True
        winner_id = self.p2_id if uid == self.p1_id else self.p1_id
        embed = end_game(self.game, winner_id, self.p1_id, self.p2_id, fold=True)
        await interaction.response.edit_message(embed=embed, view=None)

    async def on_timeout(self):
        if len(self.game.checks) == 1:
            # Un seul joueur attend l'autre : l'absent perd, sinon il suffirait de ne plus
            # répondre pour récupérer sa mise avec une mauvaise main
            winner_id = next(iter(self.game.checks))
            embed = end_game(self.game, winner_id, self.p1_id, self.p2_id, fold=True)
            texte = "⌛ Temps écoulé."
        else:
            for uid in (self.p1_id, self.p2_id):
                active_games.pop(uid, None)
            for mise_id in self.game.mise_ids:
                core.mises.rembourser(mise_id)
            embed = None
            texte = "⌛ Partie abandonnée : les mises ont été rendues."
        try:
            if self.message:
                await self.message.edit(content=texte, embed=embed, view=None)
            else:
                await self.interaction.edit_original_response(content=texte, embed=embed, view=None)
        except discord.HTTPException:
            pass


def showdown(game, p1_id, p2_id):
    """Compare les mains, règle la partie et retourne l'embed de fin"""
    p1_rank = game.get_hand_rank(game.players[p1_id]["hand"] + game.community_cards)
    p2_rank = game.get_hand_rank(game.players[p2_id]["hand"] + game.community_cards)
    if p1_rank == p2_rank:
        winner_id = None
    else:
        winner_id = p1_id if p1_rank > p2_rank else p2_id
    return end_game(game, winner_id, p1_id, p2_id, p1_rank, p2_rank)


def end_game(game, winner_id, p1_id, p2_id, p1_rank=None, p2_rank=None, fold=False):
    """Verse le pot, libère les joueurs et retourne l'embed de fin"""
    active_games.pop(p1_id, None)
    active_games.pop(p2_id, None)
    for mise_id in game.mise_ids:
        core.mises.cloturer(mise_id)
    if winner_id:
        core.users_data[winner_id]["pieces"] += game.pot
    else:
        for uid in (p1_id, p2_id):
            core.users_data[uid]["pieces"] += game.pot // 2
    core.save_users(p1_id, p2_id)

    embed = discord.Embed(title="🏆 FIN DE PARTIE", color=discord.Color.gold())
    if game.community_cards:
        embed.add_field(name="🎴 Table", value=" ".join(game.format_card(c) for c in game.community_cards), inline=False)

    if fold:
        perdant = p2_id if winner_id == p1_id else p1_id
        embed.description = f"❌ **{game.players[perdant]['name']}** a abandonné !\n🎉 **{game.players[winner_id]['name']}** remporte {game.pot} pièces !"
    elif winner_id:
        rang = p1_rank if winner_id == p1_id else p2_rank
        embed.description = f"🎉 **{game.players[winner_id]['name']}** remporte {game.pot} pièces avec **{game.get_hand_name(rang[0])}** !"
    else:
        embed.description = "🤝 Égalité ! Le pot est partagé."

    for uid, rang in ((p1_id, p1_rank), (p2_id, p2_rank)):
        main = " ".join(game.format_card(c) for c in game.players[uid]["hand"])
        if rang:
            main += f"\n{game.get_hand_name(rang[0])}"
        embed.add_field(name=f"🎴 {game.players[uid]['name']}", value=main, inline=True)
    return embed
