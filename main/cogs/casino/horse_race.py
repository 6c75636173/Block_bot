import discord
from discord import app_commands
import random
import asyncio
from datetime import datetime, timedelta

import items_system
import progression
from utils import check_cooldown, set_cooldown

# Chances de victoire x gain = 0,92 environ pour chaque cheval : du plus sûr au plus risqué,
# aucun n'est un meilleur pari que les autres.
HORSES = {
    "🎠": {"name": "Carousel", "chance": 0.30, "gain": 3.0},
    "🐴": {"name": "Spirit", "chance": 0.25, "gain": 3.7},
    "🐎": {"name": "Thunder", "chance": 0.20, "gain": 4.6},
    "🏇": {"name": "Lightning", "chance": 0.15, "gain": 6.1},
    "🦄": {"name": "Mystique", "chance": 0.10, "gain": 9.2},
}

TRACK_LENGTH = 20


def tirer_gagnant():
    return random.choices(list(HORSES), weights=[h["chance"] for h in HORSES.values()])[0]


def derouler_course(gagnant):
    """Positions à chaque tour d'une course que `gagnant` remporte, seul à franchir la ligne en tête."""
    while True:
        positions = dict.fromkeys(HORSES, 0)
        tours = []
        while max(positions.values()) < TRACK_LENGTH:
            positions = {emoji: pos + random.randint(1, 3) for emoji, pos in positions.items()}
            tours.append(positions)
        if all(positions[gagnant] > pos for emoji, pos in positions.items() if emoji != gagnant):
            return tours


async def setup_horse_race(bot, users_data, save_users_callback):
    
    @bot.tree.command(name="course", description="Course de chevaux — Parie sur un cheval !")
    @app_commands.describe(
        cheval="Choisis votre cheval",
        mise="Combien vous pariez (10-1000 pièces)"
    )
    @app_commands.choices(cheval=[
        app_commands.Choice(name=f"{emoji} {h['name']} ({h['chance']:.0%} de chances, x{h['gain']})", value=emoji)
        for emoji, h in HORSES.items()
    ])
    async def race(interaction: discord.Interaction, cheval: str, mise: int):
        user_id = str(interaction.user.id)
        now = datetime.now()
        
        # Cooldown 2 minutes
        dispo, time_left_s = check_cooldown(user_id, "race")
        if not dispo:
            seconds = int(time_left_s)
            await interaction.response.send_message(
                f"⏰ Attends {seconds}s avant la prochaine course !",
                ephemeral=True
            )
            return
        
        if mise < 10 or mise > 1000:
            await interaction.response.send_message(
                "❌ La mise doit être entre 10 et 1000 pièces !",
                ephemeral=True
            )
            return
        
        if users_data[user_id]["pieces"] < mise:
            await interaction.response.send_message(
                f"❌ Pas assez de pièces ! Vous avez {users_data[user_id]['pieces']} pièces.",
                ephemeral=True
            )
            return
        
        # Réglée avant l'animation : une coupure pendant la course ne fait rien perdre
        users_data[user_id]["pieces"] -= mise
        winner = tirer_gagnant()
        gain = int(mise * HORSES[cheval]["gain"]) if winner == cheval else 0
        notes = progression.regler_partie(user_id, mise, gain)
        solde = users_data[user_id]["pieces"]
        set_cooldown(user_id, "race", now + items_system.duree_cooldown(user_id, timedelta(minutes=2)))

        positions = dict.fromkeys(HORSES, 0)
        embed = discord.Embed(
            title="🏁 COURSE DE CHEVAUX 🏁",
            description=f"**{interaction.user.display_name}** parie **{mise} pièces** sur **{cheval} {HORSES[cheval]['name']}** !",
            color=discord.Color.blue()
        )
        embed.add_field(name="🏇 La course commence...", value=create_track_visual(positions, cheval), inline=False)
        await interaction.response.send_message(embed=embed)

        for round_num, positions in enumerate(derouler_course(winner), 1):
            await asyncio.sleep(1.5)
            embed = discord.Embed(
                title="🏁 COURSE DE CHEVAUX 🏁",
                description=f"**Tour {round_num}** — La course continue...",
                color=discord.Color.blue()
            )
            embed.add_field(name="🏇 Positions", value=create_track_visual(positions, cheval), inline=False)
            await interaction.edit_original_response(embed=embed)

        await asyncio.sleep(1)

        if winner == cheval:
            embed = discord.Embed(
                title="🎉 VICTOIRE ! 🎉",
                description=f"**{cheval} {HORSES[cheval]['name']}** remporte la course !",
                color=discord.Color.green()
            )
            resultat = ("💰 Vous repartez avec", f"**{gain} pièces** (x{HORSES[cheval]['gain']})")
        else:
            embed = discord.Embed(
                title="❌ Défaite !",
                description=f"**{winner} {HORSES[winner]['name']}** remporte la course...",
                color=discord.Color.red()
            )
            resultat = ("💸 Vous perdez", f"-{mise} pièces")
        embed.add_field(name="🏆 Résultat final", value=create_track_visual(positions, cheval), inline=False)
        embed.add_field(name=resultat[0], value=resultat[1], inline=True)
        progression.ajouter_notes(embed, notes)
        embed.add_field(name="💵 Nouveau solde", value=f"{solde} pièces", inline=True)
        await interaction.edit_original_response(embed=embed)

def create_track_visual(positions, bet_on):
    """Crée la piste visuelle de la course"""
    track = ""
    
    sorted_horses = sorted(positions.items(), key=lambda x: x[1], reverse=True)
    
    for emoji, pos in sorted_horses:
        pos = min(pos, TRACK_LENGTH)
        
        progress = "▬" * pos
        remaining = "▬" * (TRACK_LENGTH - pos)
        
        # Marquer le cheval sur lequel on a parié
        marker = "⭐" if emoji == bet_on else ""
        
        track += f"{marker}{emoji} {progress}🏁{remaining} ({pos}/{TRACK_LENGTH})\n"
    
    return track
