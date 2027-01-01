import discord
from discord import app_commands
import asyncio
import random

import core
import progression

# ========== RÈGLES DES ROULETTES ==========
# Retour moyen = chances de survie x multiplicateur : toujours un peu sous 1 pour que
# la maison garde l'avantage (voir tests/test_equilibrage.py).
ROULETTE_RUSSE = {"survie": 4 / 5, "multiplicateur": 1.2}
ROULETTE_SOVIETIQUE = {"survie": 1 / 6, "multiplicateur": 5.5}


def mise_invalide(user_id, mise, minimum, maximum=None):
    """Message d'erreur si la mise est refusée, sinon None."""
    if mise < minimum:
        return f"❌ Mise minimum : {minimum} pièces !"
    if maximum is not None and mise > maximum:
        return f"❌ Mise maximum : {maximum} pièces !"
    solde = core.get_user_data(user_id)["pieces"]
    if solde < mise:
        return f"❌ Vous n'avez que {solde} pièces !"
    return None


def jouer(user_id, mise, retour):
    """Débite la mise et règle la partie d'un coup (jeux à tirage immédiat)."""
    core.get_user_data(user_id)["pieces"] -= mise
    return progression.regler_partie(user_id, mise, retour)


# ========== BLACKJACK ==========

def calculate_hand(hand):
    value = sum(10 if card in ('J', 'Q', 'K') else 11 if card == 'A' else int(card) for card in hand)
    aces = hand.count('A')
    while value > 21 and aces:
        value -= 10
        aces -= 1
    return value


class BlackjackView(discord.ui.View):
    """La mise est bloquée dès le début ; sans réponse, le joueur « reste » avec sa main."""

    def __init__(self, interaction, mise, mise_id, deck, player_hand, dealer_hand):
        super().__init__(timeout=60)
        self.interaction = interaction
        self.mise = mise
        self.mise_id = mise_id
        self.deck = deck
        self.player_hand = player_hand
        self.dealer_hand = dealer_hand

    async def interaction_check(self, interaction: discord.Interaction):
        if interaction.user.id != self.interaction.user.id:
            await interaction.response.send_message("❌ Ce n'est pas votre jeu !", ephemeral=True)
            return False
        return True

    def en_cours(self):
        embed = discord.Embed(title="🃏 Blackjack", color=discord.Color.blue())
        embed.add_field(name="Votre main", value=f"{' '.join(self.player_hand)} = **{calculate_hand(self.player_hand)}**", inline=False)
        embed.add_field(name="Main du croupier", value=f"{self.dealer_hand[0]} 🎴", inline=False)
        embed.set_footer(text="Sans réponse pendant 60 secondes, vous restez avec votre main")
        return embed

    def terminer(self):
        """Joue la main du croupier et règle la partie. None si elle est déjà réglée."""
        if not core.mises.cloturer(self.mise_id):
            return None
        self.stop()
        mise = self.mise
        player_value = calculate_hand(self.player_hand)
        if player_value <= 21:
            while calculate_hand(self.dealer_hand) < 17:
                self.dealer_hand.append(self.deck.pop())
        dealer_value = calculate_hand(self.dealer_hand)

        if player_value > 21:
            retour, titre, texte, color = 0, "💥 BUST !", f"Vous perdez {mise} pièces", discord.Color.red()
        elif dealer_value > 21 or player_value > dealer_value:
            retour, titre, texte, color = mise * 2, "✅ Victoire !", f"Vous gagnez {mise * 2} pièces !", discord.Color.green()
        elif player_value == dealer_value:
            retour, titre, texte, color = mise, "🤝 Égalité", "Vous récupérez votre mise", discord.Color.gold()
        else:
            retour, titre, texte, color = 0, "❌ Défaite", f"Vous perdez {mise} pièces", discord.Color.red()

        notes = progression.regler_partie(self.interaction.user.id, mise, retour)
        embed = discord.Embed(title="🃏 Blackjack - Résultat", color=color)
        embed.add_field(name="Votre main", value=f"{' '.join(self.player_hand)} = **{player_value}**", inline=False)
        embed.add_field(name="Main du croupier", value=f"{' '.join(self.dealer_hand)} = **{dealer_value}**", inline=False)
        embed.add_field(name=titre, value=texte, inline=False)
        progression.ajouter_notes(embed, notes)
        embed.add_field(name="Solde", value=f"💰 {core.get_user_data(self.interaction.user.id)['pieces']} pièces")
        return embed

    @discord.ui.button(label="Tirer (Hit)", style=discord.ButtonStyle.primary)
    async def hit(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.is_finished():
            await interaction.response.defer()
            return
        self.player_hand.append(self.deck.pop())
        if calculate_hand(self.player_hand) > 21:
            await interaction.response.edit_message(embed=self.terminer(), view=None)
        else:
            await interaction.response.edit_message(embed=self.en_cours())

    @discord.ui.button(label="Rester (Stand)", style=discord.ButtonStyle.success)
    async def stand(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = self.terminer()
        if embed is None:
            await interaction.response.defer()
            return
        await interaction.response.edit_message(embed=embed, view=None)

    async def on_timeout(self):
        embed = self.terminer()
        if embed is not None:
            try:
                await self.interaction.edit_original_response(embed=embed, view=None)
            except discord.HTTPException:
                pass


async def setup_casino(bot):

    # ========== COMMANDES MINI-JEUX ==========
    @bot.tree.command(name="pile_ou_face", description="Pile ou face - Pariez vos pièces !")
    @app_commands.describe(mise="Nombre de pièces à miser", choix="pile ou face")
    @app_commands.choices(choix=[
        app_commands.Choice(name="Pile", value="pile"),
        app_commands.Choice(name="Face", value="face"),
    ])
    async def coinflip(interaction: discord.Interaction, mise: int, choix: str):
        erreur = mise_invalide(interaction.user.id, mise, 10)
        if erreur:
            await interaction.response.send_message(erreur, ephemeral=True)
            return

        result = random.choice(["pile", "face"])
        won = (result == choix)
        notes = jouer(interaction.user.id, mise, mise * 2 if won else 0)

        embed = discord.Embed(
            title=f"{'🎉' if won else '😢'} Pile ou Face",
            description=f"Vous avez choisi : **{choix}**\nC'est **{result}** ! Vous {'gagnez' if won else 'perdez'} **{mise} pièces**{' !' if won else '...'}",
            color=discord.Color.green() if won else discord.Color.red()
        )
        progression.ajouter_notes(embed, notes)
        embed.add_field(name="Solde", value=f"💰 {core.get_user_data(interaction.user.id)['pieces']} pièces")
        await interaction.response.send_message(embed=embed)

    @bot.tree.command(name="des", description="Lance un ou plusieurs dés")
    @app_commands.describe(nombre="Nombre de dés (1-10)", faces="Nombre de faces (4, 6, 8, 12, 20)")
    async def dice(interaction: discord.Interaction, nombre: int = 1, faces: int = 6):
        if nombre < 1 or nombre > 10:
            await interaction.response.send_message("❌ Vous pouvez lancer entre 1 et 10 dés !", ephemeral=True)
            return
    
        if faces not in [4, 6, 8, 12, 20]:
            await interaction.response.send_message("❌ Choisis 4, 6, 8, 12 ou 20 faces !", ephemeral=True)
            return
    
        results = [random.randint(1, faces) for _ in range(nombre)]
        total = sum(results)
    
        dice_emoji = "🎲"
        results_str = " + ".join([f"**{r}**" for r in results])
    
        embed = discord.Embed(
            title=f"{dice_emoji} Lancé de dés",
            description=f"{nombre}d{faces}",
            color=discord.Color.blue()
        )
        embed.add_field(name="Résultats", value=results_str, inline=False)
        embed.add_field(name="Total", value=f"🎯 **{total}**", inline=False)
    
        await interaction.response.send_message(embed=embed)

    @bot.tree.command(name="roulette", description="Roulette russe - 1 chance sur 5 de mourir, x1.2 la mise si vous survivez")
    @app_commands.describe(mise="Pièces à miser (10 à 100)")
    async def roulette(interaction: discord.Interaction, mise: int):
        erreur = mise_invalide(interaction.user.id, mise, 10, 100)
        if erreur:
            await interaction.response.send_message(erreur, ephemeral=True)
            return

        survived = random.random() < ROULETTE_RUSSE["survie"]
        retour = int(mise * ROULETTE_RUSSE["multiplicateur"]) if survived else 0
        notes = jouer(interaction.user.id, mise, retour)

        if survived:
            embed = discord.Embed(
                title="🎉 *CLICK* Vous survivez !",
                description=f"Le barillet était vide.\n\nVous repartez avec **{retour} pièces** (x1.2) !",
                color=discord.Color.gold()
            )
        else:
            embed = discord.Embed(
                title="💀 *BANG !*",
                description=f"Le coup est parti !\n\nVous perdez votre mise : **-{mise} pièces**",
                color=discord.Color.dark_red()
            )
        progression.ajouter_notes(embed, notes)
        embed.add_field(name="💰 Solde", value=f"{core.get_user_data(interaction.user.id)['pieces']} pièces")
        embed.add_field(
            name="📜 Règles",
            value="1 chance sur 5 de perdre toute la mise • x1.2 la mise si vous survivez",
            inline=False
        )
        await interaction.response.send_message(embed=embed)

    # ========== ROULETTE SOVIÉTIQUE ==========

    @bot.tree.command(name="roulette_sovietique", description="Roulette soviétique - 5 chances sur 6 de mourir, x5.5 si survie !")
    @app_commands.describe(mise="Pièces à miser (50 à 1000)")
    async def soviet_roulette(interaction: discord.Interaction, mise: int):
        erreur = mise_invalide(interaction.user.id, mise, 50, 1000)
        if erreur:
            await interaction.response.send_message(erreur, ephemeral=True)
            return

        # Réglée avant l'animation : on ne peut pas dépenser la mise pendant qu'elle tourne
        survived = random.random() < ROULETTE_SOVIETIQUE["survie"]
        retour = int(mise * ROULETTE_SOVIETIQUE["multiplicateur"]) if survived else 0
        notes = jouer(interaction.user.id, mise, retour)
        solde = core.get_user_data(interaction.user.id)["pieces"]

        await interaction.response.send_message("☭ *Le barillet soviétique tourne... 5 balles sur 6...*")
        await asyncio.sleep(2)

        if survived:
            embed = discord.Embed(
                title="☭ *CLICK* MIRACLE SOVIÉTIQUE !",
                description=f"Vous avez survécu contre toute attente !\n\nVous repartez avec **{retour} pièces** (x5.5) !",
                color=discord.Color.gold()
            )
            embed.set_footer(text="☭ La chance du prolétariat !")
        else:
            embed = discord.Embed(
                title="💀 *BANG !*",
                description=f"Le Goulag vous attend !\n\nVous perdez **{mise} pièces** !",
                color=discord.Color.dark_red()
            )
            embed.set_footer(text="☭ Pour Staline !")
        progression.ajouter_notes(embed, notes)
        embed.add_field(name="💰 Solde", value=f"{solde} pièces")
        await interaction.edit_original_response(content=None, embed=embed)

    @bot.tree.command(name="blackjack", description="Jouez au blackjack contre le bot")
    @app_commands.describe(mise="Pièces à miser (minimum 50)")
    async def blackjack(interaction: discord.Interaction, mise: int):
        erreur = mise_invalide(interaction.user.id, mise, 50)
        if erreur:
            await interaction.response.send_message(erreur, ephemeral=True)
            return

        deck = ['A', '2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K'] * 4
        random.shuffle(deck)
        player_hand = [deck.pop(), deck.pop()]
        dealer_hand = [deck.pop(), deck.pop()]

        if calculate_hand(player_hand) == 21:
            retour = int(mise * 2.5)
            notes = jouer(interaction.user.id, mise, retour)
            embed = discord.Embed(title="🃏 Blackjack", color=discord.Color.gold())
            embed.add_field(name="Votre main", value=f"{' '.join(player_hand)} = **21**", inline=False)
            embed.add_field(name="🎉 BLACKJACK !", value=f"Vous gagnez {retour} pièces !", inline=False)
            progression.ajouter_notes(embed, notes)
            embed.add_field(name="Solde", value=f"💰 {core.get_user_data(interaction.user.id)['pieces']} pièces")
            await interaction.response.send_message(embed=embed)
            return

        mise_id = core.mises.bloquer(interaction.user.id, mise)
        view = BlackjackView(interaction, mise, mise_id, deck, player_hand, dealer_hand)
        await interaction.response.send_message(embed=view.en_cours(), view=view)
