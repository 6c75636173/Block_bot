"""
Extensions avancées pour le bot Discord
Mariage, Gangs, Succès, Travail, Crime, Braquage, Échange, Duel
"""

import discord
from discord import app_commands
import random
from datetime import datetime, timedelta

import core
from items_system import duree_cooldown
from progression import (
    ACHIEVEMENT_LIST, MARRIAGES_FILE, achievements, ajouter_notes, check_achievement, crediter_gain,
    marriages, progresser, update_game_stats, verifier_succes,
)
from utils import check_cooldown, load_data, save_data, set_cooldown

GANGS_FILE = "bot_data/gangs.json"

gangs = load_data(GANGS_FILE)  # {gang_id: {"name": str, "leader": user_id, "members": [], "bank": int}}


def gang_de(user_id):
    """Le gang dont ce joueur est membre, ou None."""
    return next((g for g in gangs.values() if user_id in g["members"] or user_id == g["leader"]), None)


def format_duree(secondes):
    minutes = round(secondes / 60)
    heures, minutes = divmod(minutes, 60)
    return " ".join(x for x in (f"{heures}h" if heures else "", f"{minutes}min" if minutes or not heures else "") if x)


# ========== SYSTÈME DE MARIAGE ==========

async def setup_marriage_commands(bot, users_data, save_users_data):
    @bot.tree.command(name="epouser", description="Demande quelqu'un en mariage")
    @app_commands.describe(personne="La personne à demander en mariage")
    async def marry(interaction: discord.Interaction, personne: discord.Member):
        user_id = str(interaction.user.id)
        partner_id = str(personne.id)
        
        if personne.bot:
            await interaction.response.send_message("❌ Vous ne pouvez pas épouser un bot !", ephemeral=True)
            return
        
        if user_id == partner_id:
            await interaction.response.send_message("❌ Vous ne pouvez pas vous épouser vous-même !", ephemeral=True)
            return
        
        if user_id in marriages:
            current_partner = await core.get_display_user(interaction, int(marriages[user_id]))
            await interaction.response.send_message(f"❌ Vous êtes déjà marié(e) avec {current_partner.mention} !", ephemeral=True)
            return
        
        if partner_id in marriages:
            await interaction.response.send_message(f"❌ {personne.mention} est déjà marié(e) !", ephemeral=True)
            return
        
        embed = discord.Embed(
            title="💍 Demande en mariage",
            description=f"{interaction.user.mention} demande {personne.mention} en mariage !\n\n💕 Acceptez-vous de partager vos gains ?",
            color=discord.Color.pink()
        )
        
        class MarriageView(discord.ui.View):
            def __init__(self):
                super().__init__(timeout=60)
            
            @discord.ui.button(label="💕 Accepter", style=discord.ButtonStyle.success)
            async def accept(self, button_interaction: discord.Interaction, button: discord.ui.Button):
                if button_interaction.user.id != personne.id:
                    await button_interaction.response.send_message("❌ Ce n'est pas votre demande !", ephemeral=True)
                    return
                
                if user_id in marriages or partner_id in marriages:
                    await button_interaction.response.edit_message(
                        content="❌ L'un de vous s'est marié entre-temps.", embed=None, view=None)
                    return

                marriages[user_id] = partner_id
                marriages[partner_id] = user_id
                save_data(MARRIAGES_FILE, marriages)
                
                unlocked1, achievement1 = check_achievement(user_id, "married")
                unlocked2, achievement2 = check_achievement(partner_id, "married")
                save_users_data()
                
                accept_embed = discord.Embed(
                    title="💑 Mariage célébré !",
                    description=f"🎉 {interaction.user.mention} et {personne.mention} sont maintenant mariés !\n\n💰 10% des gains de chacun (casino, travail, crime, braquage) vont désormais à l'autre !",
                    color=discord.Color.green()
                )
                
                if unlocked1 or unlocked2:
                    accept_embed.add_field(name="🏆 Succès débloqué !", value=f"**{ACHIEVEMENT_LIST['married']['name']}** - +{ACHIEVEMENT_LIST['married']['reward']} pièces")
                
                await button_interaction.response.edit_message(embed=accept_embed, view=None)
            
            @discord.ui.button(label="💔 Refuser", style=discord.ButtonStyle.danger)
            async def decline(self, button_interaction: discord.Interaction, button: discord.ui.Button):
                if button_interaction.user.id != personne.id:
                    await button_interaction.response.send_message("❌ Ce n'est pas votre demande !", ephemeral=True)
                    return
                
                decline_embed = discord.Embed(
                    title="💔 Demande refusée",
                    description=f"{personne.mention} a refusé la demande de {interaction.user.mention}...",
                    color=discord.Color.red()
                )
                
                await button_interaction.response.edit_message(embed=decline_embed, view=None)
        
        view = MarriageView()
        await interaction.response.send_message(embed=embed, view=view)
    
    @bot.tree.command(name="divorce", description="Divorce de votre partenaire")
    async def divorce(interaction: discord.Interaction):
        user_id = str(interaction.user.id)
        
        if user_id not in marriages:
            await interaction.response.send_message("❌ Vous n'êtes pas marié(e) !", ephemeral=True)
            return
        
        partner_id = marriages[user_id]
        partner = await core.get_display_user(interaction, int(partner_id))
        if marriages.get(user_id) != partner_id:
            await interaction.response.send_message("❌ Vous n'êtes plus marié(e) !", ephemeral=True)
            return
        
        del marriages[user_id]
        del marriages[partner_id]
        save_data(MARRIAGES_FILE, marriages)
        
        unlocked, achievement = check_achievement(user_id, "divorced")
        save_users_data()
        
        embed = discord.Embed(
            title="💔 Divorce prononcé",
            description=f"{interaction.user.mention} et {partner.mention} sont maintenant divorcés.\n\nVous ne partagez plus vos gains.",
            color=discord.Color.orange()
        )
        
        if unlocked:
            embed.add_field(name="🏆 Succès débloqué", value=f"**{achievement['name']}** - +{achievement['reward']} pièces")
        
        await interaction.response.send_message(embed=embed)
        
        try:
            await partner.send(f"💔 {interaction.user.mention} a divorcé de vous sur **{interaction.guild.name}**...")
        except:
            pass
    
    @bot.tree.command(name="partenaire", description="Voir votre partenaire")
    async def partner(interaction: discord.Interaction, membre: discord.Member = None):
        target = membre or interaction.user
        user_id = str(target.id)
        
        if user_id not in marriages:
            await interaction.response.send_message(f"💔 {target.mention} n'est pas marié(e).", ephemeral=True)
            return
        
        partner = await core.get_display_user(interaction, int(marriages[user_id]))
        
        embed = discord.Embed(
            title="💑 Partenaire",
            description=f"{target.mention} est marié(e) avec {partner.mention}",
            color=discord.Color.pink()
        )
        embed.set_thumbnail(url=partner.display_avatar.url)
        
        await interaction.response.send_message(embed=embed)

# ========== SYSTÈME DE GANGS ==========

async def setup_gang_commands(bot, users_data, save_users_data):
    gang_group = app_commands.Group(name="gang", description="Système de gangs")
    bot.tree.add_command(gang_group)

    @gang_group.command(name="creer", description="Crée un gang")
    @app_commands.describe(nom="Nom du gang")
    async def gang_create(interaction: discord.Interaction, nom: str):
        user_id = str(interaction.user.id)
        
        for gang_id, gang_data in gangs.items():
            if user_id in gang_data["members"] or user_id == gang_data["leader"]:
                await interaction.response.send_message(f"❌ Vous êtes déjà dans le gang **{gang_data['name']}** !", ephemeral=True)
                return
        
        cost = 1000
        if users_data[user_id]["pieces"] < cost:
            await interaction.response.send_message(f"❌ Créer un gang coûte {cost} pièces !", ephemeral=True)
            return
        
        gang_id = str(max((int(i) for i in gangs), default=0) + 1)
        gangs[gang_id] = {
            "name": nom,
            "leader": user_id,
            "members": [user_id],
            "bank": 0,
            "created_at": datetime.now().isoformat()
        }
        
        users_data[user_id]["pieces"] -= cost
        save_data(GANGS_FILE, gangs)
        save_users_data()
        
        unlocked, achievement = check_achievement(user_id, "gang_leader")
        save_users_data()
        
        embed = discord.Embed(
            title="👑 Gang créé !",
            description=f"Le gang **{nom}** a été créé !\n\n{interaction.user.mention} en est le leader.",
            color=discord.Color.purple()
        )
        embed.add_field(name="Membres", value="1")
        embed.add_field(name="Banque", value="0 pièces")
        
        if unlocked:
            embed.add_field(name="🏆 Succès", value=f"**{achievement['name']}** - +{achievement['reward']} pièces", inline=False)
        
        await interaction.response.send_message(embed=embed)
    
    @gang_group.command(name="inviter", description="Invite quelqu'un dans votre gang")
    @app_commands.describe(membre="Membre à inviter")
    async def gang_invite(interaction: discord.Interaction, membre: discord.Member):
        user_id = str(interaction.user.id)
        target_id = str(membre.id)
        
        if membre.bot:
            await interaction.response.send_message("❌ Vous ne pouvez pas inviter un bot !", ephemeral=True)
            return
        
        user_gang = None
        for gang_id, gang_data in gangs.items():
            if gang_data["leader"] == user_id:
                user_gang = gang_id
                break
        
        if not user_gang:
            await interaction.response.send_message("❌ Vous n'êtes pas leader d'un gang !", ephemeral=True)
            return
        
        for gang_id, gang_data in gangs.items():
            if target_id in gang_data["members"] or target_id == gang_data["leader"]:
                await interaction.response.send_message(f"❌ {membre.mention} est déjà dans un gang !", ephemeral=True)
                return
        
        gang_data = gangs[user_gang]
        
        embed = discord.Embed(
            title="📩 Invitation au gang",
            description=f"{membre.mention}, {interaction.user.mention} vous invite à rejoindre le gang **{gang_data['name']}** !",
            color=discord.Color.purple()
        )
        
        class GangInviteView(discord.ui.View):
            def __init__(self):
                super().__init__(timeout=60)
            
            @discord.ui.button(label="✅ Accepter", style=discord.ButtonStyle.success)
            async def accept(self, button_interaction: discord.Interaction, button: discord.ui.Button):
                if button_interaction.user.id != membre.id:
                    await button_interaction.response.send_message("❌ Ce n'est pas votre invitation !", ephemeral=True)
                    return
                
                if gang_data not in gangs.values() or gang_de(target_id) is not None:
                    await button_interaction.response.edit_message(
                        content="❌ Cette invitation n'est plus valable.", embed=None, view=None)
                    return
                
                gang_data["members"].append(target_id)
                save_data(GANGS_FILE, gangs)
                
                accept_embed = discord.Embed(
                    title="✅ Invitation acceptée !",
                    description=f"{membre.mention} a rejoint le gang **{gang_data['name']}** !",
                    color=discord.Color.green()
                )
                
                await button_interaction.response.edit_message(embed=accept_embed, view=None)
            
            @discord.ui.button(label="❌ Refuser", style=discord.ButtonStyle.danger)
            async def decline(self, button_interaction: discord.Interaction, button: discord.ui.Button):
                if button_interaction.user.id != membre.id:
                    await button_interaction.response.send_message("❌ Ce n'est pas votre invitation !", ephemeral=True)
                    return
                
                decline_embed = discord.Embed(
                    title="❌ Invitation refusée",
                    description=f"{membre.mention} a refusé l'invitation.",
                    color=discord.Color.red()
                )
                
                await button_interaction.response.edit_message(embed=decline_embed, view=None)
        
        view = GangInviteView()
        await interaction.response.send_message(embed=embed, view=view)
    
    @gang_group.command(name="deposer", description="Dépose des pièces dans la banque du gang")
    @app_commands.describe(montant="Montant à déposer")
    async def gang_deposit(interaction: discord.Interaction, montant: int):
        user_id = str(interaction.user.id)
        
        user_gang = None
        for gang_id, gang_data in gangs.items():
            if user_id in gang_data["members"] or user_id == gang_data["leader"]:
                user_gang = gang_data
                break
        
        if not user_gang:
            await interaction.response.send_message("❌ Vous n'êtes pas dans un gang !", ephemeral=True)
            return
        
        if montant < 10:
            await interaction.response.send_message("❌ Montant minimum : 10 pièces !", ephemeral=True)
            return
        
        if users_data[user_id]["pieces"] < montant:
            await interaction.response.send_message(f"❌ Vous n'avez que {users_data[user_id]['pieces']} pièces !", ephemeral=True)
            return
        
        users_data[user_id]["pieces"] -= montant
        user_gang["bank"] += montant
        save_data(GANGS_FILE, gangs)
        save_users_data()
        
        embed = discord.Embed(
            title="💰 Dépôt effectué",
            description=f"{interaction.user.mention} a déposé **{montant} pièces** dans la banque du gang !",
            color=discord.Color.green()
        )
        embed.add_field(name="Banque du gang", value=f"💰 {user_gang['bank']} pièces")
        
        await interaction.response.send_message(embed=embed)
    
    @gang_group.command(name="retirer", description="Retire des pièces de la banque (leader seulement)")
    @app_commands.describe(montant="Montant à retirer")
    async def gang_withdraw(interaction: discord.Interaction, montant: int):
        user_id = str(interaction.user.id)
        
        user_gang = None
        gang_id_found = None
        for gang_id, gang_data in gangs.items():
            if gang_data["leader"] == user_id:
                user_gang = gang_data
                gang_id_found = gang_id
                break
        
        if not user_gang:
            await interaction.response.send_message("❌ Vous n'êtes pas leader d'un gang !", ephemeral=True)
            return
        
        if montant < 10:
            await interaction.response.send_message("❌ Montant minimum : 10 pièces !", ephemeral=True)
            return
        
        if user_gang["bank"] < montant:
            await interaction.response.send_message(f"❌ La banque n'a que {user_gang['bank']} pièces !", ephemeral=True)
            return
        
        user_gang["bank"] -= montant
        users_data[user_id]["pieces"] += montant
        save_data(GANGS_FILE, gangs)
        save_users_data()
        
        embed = discord.Embed(
            title="💸 Retrait effectué",
            description=f"{interaction.user.mention} a retiré **{montant} pièces** de la banque du gang !",
            color=discord.Color.orange()
        )
        embed.add_field(name="Banque du gang", value=f"💰 {user_gang['bank']} pièces")
        
        await interaction.response.send_message(embed=embed)
    
    @gang_group.command(name="info", description="Affiche les infos de votre gang")
    async def gang_info(interaction: discord.Interaction):
        user_id = str(interaction.user.id)
        
        user_gang = None
        for gang_id, gang_data in gangs.items():
            if user_id in gang_data["members"] or user_id == gang_data["leader"]:
                user_gang = gang_data
                break
        
        if not user_gang:
            await interaction.response.send_message("❌ Vous n'êtes pas dans un gang !", ephemeral=True)
            return
        
        leader = await core.get_display_user(interaction, int(user_gang["leader"]))
        
        members_list = []
        for member_id in user_gang["members"]:
            member = await core.get_display_user(interaction, int(member_id))
            members_list.append(member.mention)
        
        embed = discord.Embed(
            title=f"👑 {user_gang['name']}",
            color=discord.Color.purple()
        )
        embed.add_field(name="Leader", value=leader.mention, inline=True)
        embed.add_field(name="Membres", value=str(len(user_gang["members"])), inline=True)
        embed.add_field(name="Banque", value=f"💰 {user_gang['bank']} pièces", inline=True)
        embed.add_field(name="Liste des membres", value="\n".join(members_list)[:1024], inline=False)
        
        await interaction.response.send_message(embed=embed)
    
    @gang_group.command(name="quitter", description="Quitte votre gang")
    async def gang_leave(interaction: discord.Interaction):
        user_id = str(interaction.user.id)
        
        user_gang = None
        gang_id_found = None
        for gang_id, gang_data in gangs.items():
            if user_id in gang_data["members"]:
                user_gang = gang_data
                gang_id_found = gang_id
                break
        
        if not user_gang:
            await interaction.response.send_message("❌ Vous n'êtes pas dans un gang !", ephemeral=True)
            return
        
        if user_gang["leader"] == user_id:
            await interaction.response.send_message(
                "❌ Vous êtes le leader. Utilisez `/gang dissoudre` pour dissoudre le gang.",
                ephemeral=True
            )
            return
        
        user_gang["members"].remove(user_id)
        save_data(GANGS_FILE, gangs)
        
        await interaction.response.send_message(f"✅ Vous avez quitté le gang **{user_gang['name']}** !")
    
    @gang_group.command(name="dissoudre", description="Dissout votre gang (leader seulement)")
    async def gang_disband(interaction: discord.Interaction):
        user_id = str(interaction.user.id)
        
        user_gang = None
        gang_id_found = None
        for gang_id, gang_data in gangs.items():
            if gang_data["leader"] == user_id:
                user_gang = gang_data
                gang_id_found = gang_id
                break
        
        if not user_gang:
            await interaction.response.send_message("❌ Vous n'êtes pas leader d'un gang !", ephemeral=True)
            return
        
        # Retourner les pièces de la banque au leader
        bank_amount = user_gang["bank"]
        users_data[user_id]["pieces"] += bank_amount
        save_users_data()
        
        # Supprimer le gang
        del gangs[gang_id_found]
        save_data(GANGS_FILE, gangs)
        
        embed = discord.Embed(
            title="💔 Gang dissous",
            description=f"Le gang **{user_gang['name']}** a été dissous.",
            color=discord.Color.red()
        )
        embed.add_field(name="Banque retournée", value=f"💰 {bank_amount} pièces", inline=False)
        embed.add_field(name="Membres affectés", value=f"{len(user_gang['members'])} membre(s)", inline=False)
        
        await interaction.response.send_message(embed=embed)

# ========== CLASSEMENTS ==========
# /richest, /gambler, /loser et /business_leaderboard ont été fusionnés dans
# une seule commande /leaderboard [categorie] (voir profil.py), qui lit
# directement `game_stats` de ce module et `business_data` de business_system.py.

# ========== ACHIEVEMENTS ==========

async def setup_achievement_commands(bot):
    @bot.tree.command(name="succes", description="Affiche vos succès")
    async def achievements_cmd(interaction: discord.Interaction, membre: discord.Member = None):
        target = membre or interaction.user
        user_id = str(target.id)
        verifier_succes(user_id)
        
        user_achievements = achievements.get(user_id, [])
        
        embed = discord.Embed(
            title=f"🏆 Succès de {target.display_name}",
            description=f"**{len(user_achievements)}/{len(ACHIEVEMENT_LIST)}** débloqués",
            color=discord.Color.gold()
        )
        
        for achievement_id, achievement_data in ACHIEVEMENT_LIST.items():
            unlocked = achievement_id in user_achievements
            status = "✅" if unlocked else "🔒"
            embed.add_field(
                name=f"{status} {achievement_data['name']}",
                value=f"{achievement_data['description']}\n💰 Récompense : {achievement_data['reward']} pièces",
                inline=False
            )
        
        await interaction.response.send_message(embed=embed)

# ========== WORK, CRIME, HEIST ==========
# Cooldowns persistés dans bot_data/cooldowns.json via utils.py — ils survivent
# désormais aux redémarrages du bot (avant : dicts en mémoire, remis à zéro à chaque restart).

async def setup_economy_commands(bot, users_data, save_users_data):
    @bot.tree.command(name="travailler", description="Travaille pour gagner des pièces")
    async def work(interaction: discord.Interaction):
        user_id = str(interaction.user.id)
        now = datetime.now()
        
        dispo, time_left_s = check_cooldown(user_id, "work")
        if not dispo:
            minutes = int(time_left_s / 60)
            seconds = int(time_left_s % 60)
            await interaction.response.send_message(
                f"⏰ Vous êtes fatigué ! Attends encore {minutes}m {seconds}s avant de retravailler.",
                ephemeral=True
            )
            return
        
        from slots_and_time import get_time_period, get_time_bonus
        period, emoji = get_time_period()
        bonus_data = get_time_bonus(period)
        work_multiplier = bonus_data["work_bonus"]
        
        jobs = [
            {"name": "🍕 Livreur de pizza", "min": 50, "max": 150},
            {"name": "💻 Développeur freelance", "min": 100, "max": 300},
            {"name": "🎨 Graphiste", "min": 80, "max": 200},
            {"name": "🎵 Streamer", "min": 30, "max": 500},
            {"name": "📝 Rédacteur", "min": 60, "max": 180},
            {"name": "🚗 Chauffeur Uber", "min": 70, "max": 150},
        ]
        
        job = random.choice(jobs)
        base_earnings = random.randint(job["min"], job["max"])
        earnings = int(base_earnings * work_multiplier)
        
        attente = duree_cooldown(user_id, timedelta(hours=1))
        set_cooldown(user_id, "work", now + attente)
        _, notes = crediter_gain(user_id, earnings, "work_multiplier")
        update_game_stats(user_id, "work_count")
        progresser(user_id, "travail")
        notes += verifier_succes(user_id)
        
        embed = discord.Embed(
            title=job["name"],
            description=f"Vous avez travaillé dur et gagné **{earnings} pièces** !",
            color=discord.Color.green()
        )
        
        if work_multiplier != 1.0:
            bonus_amount = earnings - base_earnings
            embed.add_field(
                name=f"{emoji} Bonus {bonus_data['name']}",
                value=f"{bonus_amount:+d} pièces (x{work_multiplier})",
                inline=False
            )
        
        ajouter_notes(embed, notes)
        embed.add_field(name="Nouveau solde", value=f"💰 {users_data[user_id]['pieces']} pièces")
        embed.set_footer(text=f"Vous pourrez retravailler dans {format_duree(attente.total_seconds())}")
        
        await interaction.response.send_message(embed=embed)
    
    @bot.tree.command(name="crime", description="Commets un crime (risqué)")
    async def crime(interaction: discord.Interaction):
        user_id = str(interaction.user.id)
        now = datetime.now()
        
        dispo, time_left_s = check_cooldown(user_id, "crime")
        if not dispo:
            minutes = int(time_left_s / 60)
            seconds = int(time_left_s % 60)
            await interaction.response.send_message(
                f"🚔 La police vous surveille ! Attends {minutes}m {seconds}s.",
                ephemeral=True
            )
            return
        
        from slots_and_time import get_time_period, get_time_bonus
        period, emoji = get_time_period()
        bonus_data = get_time_bonus(period)
        crime_multiplier = bonus_data["crime_bonus"]
        
        attente = duree_cooldown(user_id, timedelta(minutes=30))
        set_cooldown(user_id, "crime", now + attente)
        success = random.randint(1, 100) <= 40
        
        crimes = [
            {"name": "🏪 Braquage de magasin", "reward": (200, 500), "penalty": (100, 300)},
            {"name": "💻 Hack de compte", "reward": (300, 600), "penalty": (150, 400)},
            {"name": "🚗 Vol de voiture", "reward": (400, 800), "penalty": (200, 500)},
            {"name": "💎 Vol de bijoux", "reward": (500, 1000), "penalty": (250, 600)},
        ]
        
        crime_chosen = random.choice(crimes)
        
        if success:
            base_earnings = random.randint(*crime_chosen["reward"])
            earnings = int(base_earnings * crime_multiplier)
            _, notes = crediter_gain(user_id, earnings, "crime_multiplier")
            update_game_stats(user_id, "crime_count")
            notes += verifier_succes(user_id)
            
            embed = discord.Embed(
                title=f"✅ {crime_chosen['name']} réussi !",
                description=f"Vous avez gagné **{earnings} pièces** !",
                color=discord.Color.green()
            )
            
            if crime_multiplier != 1.0:
                bonus_amount = earnings - base_earnings
                embed.add_field(
                    name=f"{emoji} Bonus {bonus_data['name']}",
                    value=f"{bonus_amount:+d} pièces (x{crime_multiplier})",
                    inline=False
                )
            
            ajouter_notes(embed, notes)
            embed.add_field(name="Nouveau solde", value=f"💰 {users_data[user_id]['pieces']} pièces")
        else:
            penalty = min(random.randint(*crime_chosen["penalty"]), users_data[user_id]["pieces"])
            users_data[user_id]["pieces"] -= penalty
            save_users_data()
            
            embed = discord.Embed(
                title=f"🚔 {crime_chosen['name']} raté !",
                description=f"Vous vous êtes fait prendre ! **-{penalty} pièces**",
                color=discord.Color.red()
            )
            embed.add_field(name="Nouveau solde", value=f"💰 {users_data[user_id]['pieces']} pièces")
        
        embed.set_footer(text=f"Prochain crime dans {format_duree(attente.total_seconds())}")
        
        await interaction.response.send_message(embed=embed)
    
    @bot.tree.command(name="braquage", description="Organise un braquage avec des potes")
    @app_commands.describe(complice1="Premier complice", complice2="Deuxième complice (optionnel)")
    async def heist(interaction: discord.Interaction, complice1: discord.Member, complice2: discord.Member = None):
        user_id = str(interaction.user.id)
        now = datetime.now()
        
        dispo, time_left_s = check_cooldown(user_id, "heist")
        if not dispo:
            hours = int(time_left_s / 3600)
            minutes = int((time_left_s % 3600) / 60)
            await interaction.response.send_message(
                f"🏦 Trop risqué ! Attends {hours}h {minutes}m avant un autre braquage.",
                ephemeral=True
            )
            return
        
        complices = [complice1]
        if complice2:
            complices.append(complice2)
        
        for complice in complices:
            if complice.bot:
                await interaction.response.send_message("❌ Les bots ne peuvent pas participer !", ephemeral=True)
                return
            if complice.id == interaction.user.id:
                await interaction.response.send_message("❌ Vous n'avez pas besoin de vous rajouter vous-même !", ephemeral=True)
                return
        
        # Dédupliquer si même personne mentionnée deux fois
        seen = set()
        complices_uniques = []
        for c in complices:
            if c.id not in seen:
                seen.add(c.id)
                complices_uniques.append(c)
        complices = complices_uniques

        pending = {str(c.id): None for c in complices}  # None = en attente, True = accepté, False = refusé

        complices_mentions = " | ".join([c.mention for c in complices])

        embed = discord.Embed(
            title="🏦 Invitation de braquage",
            description=f"{interaction.user.mention} organise un braquage !\n\nLes complices doivent accepter avant de lancer.",
            color=discord.Color.orange()
        )
        embed.add_field(name="🔍 Complices invités", value=complices_mentions, inline=False)
        embed.add_field(name="⏱️ Délai", value="Vous avez 60 secondes pour accepter", inline=False)

        class HeistInviteView(discord.ui.View):
            def __init__(self):
                super().__init__(timeout=60)

            def get_status_text(self):
                lines = []
                for c in complices:
                    state = pending[str(c.id)]
                    if state is None:
                        lines.append(f"⏳ {c.mention} — en attente")
                    elif state is True:
                        lines.append(f"✅ {c.mention} — accepté")
                    else:
                        lines.append(f"❌ {c.mention} — refusé")
                return "\n".join(lines)

            def all_decided(self):
                return all(v is not None for v in pending.values())

            def all_accepted(self):
                return all(v is True for v in pending.values())

            @discord.ui.button(label="✅ Accepter", style=discord.ButtonStyle.success)
            async def accept(self, button_interaction: discord.Interaction, button: discord.ui.Button):
                cid = str(button_interaction.user.id)
                if cid not in pending:
                    await button_interaction.response.send_message("❌ Vous n'êtes pas invité dans ce braquage !", ephemeral=True)
                    return
                if pending[cid] is not None:
                    await button_interaction.response.send_message("❌ Vous avez déjà répondu !", ephemeral=True)
                    return

                pending[cid] = True

                new_embed = discord.Embed(
                    title="🏦 Invitation de braquage",
                    description=f"{interaction.user.mention} organise un braquage !",
                    color=discord.Color.orange()
                )
                new_embed.add_field(name="📋 Statut", value=self.get_status_text(), inline=False)

                if self.all_decided():
                    if self.all_accepted():
                        if not check_cooldown(user_id, "heist")[0]:
                            # Plusieurs invitations pouvaient être ouvertes en même temps
                            await button_interaction.response.edit_message(
                                content="❌ Un braquage vient déjà d'avoir lieu.", embed=None, view=None)
                            return
                        attente = duree_cooldown(user_id, timedelta(hours=2))
                        set_cooldown(user_id, "heist", datetime.now() + attente)
                        self.stop()
                        new_embed.add_field(name="✅ Tout le monde a accepté !", value="Le braquage se lance...", inline=False)
                        await button_interaction.response.edit_message(embed=new_embed, view=None)
                        await run_heist(interaction, complices, attente)
                    else:
                        new_embed.color = discord.Color.red()
                        new_embed.add_field(name="❌ Braquage annulé", value="Pas tous les complices ont accepté.", inline=False)
                        await button_interaction.response.edit_message(embed=new_embed, view=None)
                else:
                    await button_interaction.response.edit_message(embed=new_embed, view=self)

            @discord.ui.button(label="❌ Refuser", style=discord.ButtonStyle.danger)
            async def refuse(self, button_interaction: discord.Interaction, button: discord.ui.Button):
                cid = str(button_interaction.user.id)
                if cid not in pending:
                    await button_interaction.response.send_message("❌ Vous n'êtes pas invité dans ce braquage !", ephemeral=True)
                    return
                if pending[cid] is not None:
                    await button_interaction.response.send_message("❌ Vous avez déjà répondu !", ephemeral=True)
                    return

                pending[cid] = False

                new_embed = discord.Embed(
                    title="🏦 Invitation de braquage",
                    description=f"{interaction.user.mention} organise un braquage !",
                    color=discord.Color.red()
                )
                new_embed.add_field(name="📋 Statut", value=self.get_status_text(), inline=False)
                new_embed.add_field(name="❌ Braquage annulé", value=f"{button_interaction.user.mention} a refusé. Le braquage est annulé.", inline=False)
                await button_interaction.response.edit_message(embed=new_embed, view=None)

            async def on_timeout(self):
                if self.all_accepted():
                    return
                timeout_embed = discord.Embed(
                    title="🏦 Invitation de braquage",
                    description=f"{interaction.user.mention} organise un braquage !",
                    color=discord.Color.red()
                )
                timeout_embed.add_field(name="📋 Statut final", value=self.get_status_text(), inline=False)
                timeout_embed.add_field(name="⏰ Temps écoulé", value="Le délai est dépassé. Le braquage est annulé.", inline=False)
                try:
                    await interaction.edit_original_response(embed=timeout_embed, view=None)
                except:
                    pass

        view = HeistInviteView()
        await interaction.response.send_message(embed=embed, view=view)

    async def run_heist(interaction, complices, attente):
        """Lance le braquage une fois tous les complices confirmés"""
        user_id = str(interaction.user.id)
        equipe = [user_id] + [str(c.id) for c in complices]

        success = random.randint(1, 100) <= 30
        total_reward = random.randint(2000, 5000)
        total_penalty = random.randint(500, 1500)

        if success:
            share = total_reward // (len(complices) + 1)

            notes = []
            for uid in equipe:
                _, notes_membre = crediter_gain(uid, share, "crime_multiplier")
                notes += [f"<@{uid}> — {note}" for note in notes_membre]
            update_game_stats(user_id, "heist_count")
            notes += verifier_succes(user_id)

            embed = discord.Embed(
                title="🏦 BRAQUAGE RÉUSSI !",
                description=f"Vous avez braqué la banque et volé **{total_reward} pièces** !",
                color=discord.Color.gold()
            )
            embed.add_field(name="💰 Part de chacun", value=f"{share} pièces", inline=True)
            participants = [interaction.user.mention] + [c.mention for c in complices]
            embed.add_field(name="👥 Participants", value="\n".join(participants), inline=False)
            ajouter_notes(embed, notes)
        else:
            for uid in equipe:
                users_data[uid]["pieces"] = max(0, users_data[uid]["pieces"] - total_penalty)

            save_users_data()

            embed = discord.Embed(
                title="🚔 BRAQUAGE RATÉ !",
                description=f"Vous vous êtes fait prendre ! Chacun perd **{total_penalty} pièces** !",
                color=discord.Color.dark_red()
            )
            participants = [interaction.user.mention] + [c.mention for c in complices]
            embed.add_field(name="👥 Participants", value="\n".join(participants), inline=False)

        embed.set_footer(text=f"Prochain braquage dans {format_duree(attente.total_seconds())}")

        await interaction.followup.send(embed=embed)

# ========== TRADE & DUEL ==========

async def setup_misc_commands(bot, users_data, save_users_data, fun_group):
    @bot.tree.command(name="echanger", description="Échange un objet avec quelqu'un")
    @app_commands.describe(membre="Avec qui échanger", objet="Objet à échanger")
    async def trade(interaction: discord.Interaction, membre: discord.Member, objet: str):
        user_id = str(interaction.user.id)
        target_id = str(membre.id)
        
        if membre.bot:
            await interaction.response.send_message("❌ Vous ne pouvez pas trader avec un bot !", ephemeral=True)
            return
        
        if user_id == target_id:
            await interaction.response.send_message("❌ Vous ne pouvez pas trader avec vous-même !", ephemeral=True)
            return
        
        if objet not in users_data[user_id].get("inventaire", []):
            await interaction.response.send_message(f"❌ Vous n'avez pas **{objet}** dans votre inventaire !", ephemeral=True)
            return
        
        embed = discord.Embed(
            title="🔄 Proposition d'échange",
            description=f"{interaction.user.mention} propose d'échanger **{objet}** avec {membre.mention}",
            color=discord.Color.blue()
        )
        
        class TradeView(discord.ui.View):
            def __init__(self):
                super().__init__(timeout=60)
            
            @discord.ui.button(label="✅ Accepter", style=discord.ButtonStyle.success)
            async def accept(self, button_interaction: discord.Interaction, button: discord.ui.Button):
                if button_interaction.user.id != membre.id:
                    await button_interaction.response.send_message("❌ Ce n'est pas votre échange !", ephemeral=True)
                    return
                
                if objet not in users_data[user_id]["inventaire"]:
                    await button_interaction.response.edit_message(
                        content="❌ Cet objet n'est plus disponible.", embed=None, view=None)
                    return
                
                users_data[user_id]["inventaire"].remove(objet)
                users_data[target_id]["inventaire"].append(objet)
                save_users_data()
                
                accept_embed = discord.Embed(
                    title="✅ Échange réussi !",
                    description=f"{membre.mention} a reçu **{objet}** de {interaction.user.mention}",
                    color=discord.Color.green()
                )
                
                await button_interaction.response.edit_message(embed=accept_embed, view=None)
            
            @discord.ui.button(label="❌ Refuser", style=discord.ButtonStyle.danger)
            async def decline(self, button_interaction: discord.Interaction, button: discord.ui.Button):
                if button_interaction.user.id != membre.id:
                    await button_interaction.response.send_message("❌ Ce n'est pas votre échange !", ephemeral=True)
                    return
                
                decline_embed = discord.Embed(
                    title="❌ Échange refusé",
                    description=f"{membre.mention} a refusé l'échange.",
                    color=discord.Color.red()
                )
                
                await button_interaction.response.edit_message(embed=decline_embed, view=None)
        
        view = TradeView()
        await interaction.response.send_message(embed=embed, view=view)
    
    @fun_group.command(name="duel", description="Défie quelqu'un en duel (pierre-papier-ciseaux)")
    @app_commands.describe(adversaire="Qui défier", mise="Coins à miser")
    async def duel(interaction: discord.Interaction, adversaire: discord.Member, mise: int):
        user_id = str(interaction.user.id)
        opponent_id = str(adversaire.id)
        
        if adversaire.bot:
            await interaction.response.send_message("❌ Vous ne pouvez pas défier un bot !", ephemeral=True)
            return
        
        if user_id == opponent_id:
            await interaction.response.send_message("❌ Vous ne pouvez pas vous défier vous-même !", ephemeral=True)
            return
        
        if mise < 10:
            await interaction.response.send_message("❌ Mise minimum : 10 pièces !", ephemeral=True)
            return
        
        if users_data[user_id]["pieces"] < mise:
            await interaction.response.send_message(f"❌ Vous n'avez que {users_data[user_id]['pieces']} pièces !", ephemeral=True)
            return
        
        if users_data[opponent_id]["pieces"] < mise:
            await interaction.response.send_message(f"❌ {adversaire.mention} n'a que {users_data[opponent_id]['pieces']} pièces !", ephemeral=True)
            return
        
        embed = discord.Embed(
            title="⚔️ Défi en duel !",
            description=f"{interaction.user.mention} défie {adversaire.mention} !\n\nMise : **{mise} pièces**\nMode : Pierre-Papier-Ciseaux",
            color=discord.Color.red()
        )
        
        noms = {"🪨": "pierre", "📄": "papier", "✂️": "ciseaux"}
        bat = {"🪨": "✂️", "📄": "🪨", "✂️": "📄"}
        joueurs = {user_id: interaction.user, opponent_id: adversaire}
        choix = {}      # {uid: emoji}
        mise_ids = {}   # {uid: mise bloquée au moment du choix}

        class DuelView(discord.ui.View):
            def __init__(self):
                super().__init__(timeout=60)
                for emoji in noms:
                    bouton = discord.ui.Button(emoji=emoji, style=discord.ButtonStyle.secondary)
                    bouton.callback = self.creer_callback(emoji)
                    self.add_item(bouton)

            def creer_callback(self, emoji):
                async def callback(button_interaction: discord.Interaction):
                    uid = str(button_interaction.user.id)
                    if uid not in joueurs:
                        await button_interaction.response.send_message("❌ Ce n'est pas votre duel !", ephemeral=True)
                        return
                    if uid in choix:
                        await button_interaction.response.send_message("❌ Vous avez déjà choisi !", ephemeral=True)
                        return
                    mise_id = core.mises.bloquer(uid, mise)
                    if mise_id is None:
                        await button_interaction.response.send_message("❌ Vous n'avez plus assez de pièces !", ephemeral=True)
                        return
                    mise_ids[uid] = mise_id
                    choix[uid] = emoji
                    fin = self.terminer() if len(choix) == 2 else None
                    await button_interaction.response.send_message(f"✅ Vous avez choisi {noms[emoji]} !", ephemeral=True)
                    if fin:
                        await button_interaction.followup.send(embed=fin)
                        await interaction.edit_original_response(view=None)
                return callback

            def terminer(self):
                self.stop()
                for mise_id in mise_ids.values():
                    core.mises.cloturer(mise_id)
                c1, c2 = choix[user_id], choix[opponent_id]
                if c1 == c2:
                    for uid in joueurs:
                        users_data[uid]["pieces"] += mise
                    result, color = "Égalité ! Personne ne perd de pièces.", discord.Color.gold()
                else:
                    gagnant = user_id if bat[c1] == c2 else opponent_id
                    users_data[gagnant]["pieces"] += mise * 2
                    result = f"{joueurs[gagnant].mention} gagne ! +{mise} pièces"
                    color = discord.Color.green()
                core.save_users(user_id, opponent_id)
                return discord.Embed(
                    title="⚔️ Résultat du duel",
                    description=f"{interaction.user.mention} : {c1}\n{adversaire.mention} : {c2}\n\n{result}",
                    color=color
                )

            async def on_timeout(self):
                for mise_id in mise_ids.values():
                    core.mises.rembourser(mise_id)
                try:
                    await interaction.edit_original_response(
                        content="⌛ Duel annulé : pas de réponse à temps, les mises ont été rendues.", embed=None, view=None)
                except discord.HTTPException:
                    pass

        view = DuelView()
        await interaction.response.send_message(embed=embed, view=view)