import discord
from discord import app_commands
import asyncio
from datetime import datetime, timedelta

import core
from utils import load_data, save_data

BIRTHDAY_FILE = "bot_data/birthday_data.json"

MOIS_NOMS = {
    1: "Janvier", 2: "Février", 3: "Mars", 4: "Avril",
    5: "Mai", 6: "Juin", 7: "Juillet", 8: "Août",
    9: "Septembre", 10: "Octobre", 11: "Novembre", 12: "Décembre"
}

JOURS_PAR_MOIS = {
    1: 31, 2: 29, 3: 31, 4: 30, 5: 31, 6: 30,
    7: 31, 8: 31, 9: 30, 10: 31, 11: 30, 12: 31
}

CADEAU = 500


def date_anniversaire(annee, mois, jour):
    try:
        return datetime(annee, mois, jour)
    except ValueError:
        # 29 février sur année non bissextile
        return datetime(annee, 3, 1)


def get_next_birthday(day, month):
    """Retourne (timestamp, jours restants) du prochain anniversaire — 0 jour si c'est aujourd'hui"""
    aujourdhui = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    next_bday = date_anniversaire(aujourdhui.year, month, day)
    if next_bday < aujourdhui:
        next_bday = date_anniversaire(aujourdhui.year + 1, month, day)
    return int(next_bday.timestamp()), (next_bday.date() - aujourdhui.date()).days


async def setup_birthday_system(bot, users_data, save_users_callback):
    birthday_data = load_data(BIRTHDAY_FILE, {"config": {}, "birthdays": {}})

    def save_birthday():
        save_data(BIRTHDAY_FILE, birthday_data)

    # ========== GROUPE /anniversaire ==========

    birthday_group = app_commands.Group(name="anniversaire", description="Système d'anniversaire 🎂")

    # ========== /anniversaire definir ==========

    @birthday_group.command(name="definir", description="Enregistre votre anniversaire")
    @app_commands.describe(jour="Jour de votre anniversaire (1-31)", mois="Mois de votre anniversaire (1-12)")
    async def birthday_set(interaction: discord.Interaction, jour: int, mois: int):
        user_id = str(interaction.user.id)

        if mois < 1 or mois > 12:
            await interaction.response.send_message("❌ Le mois doit être entre 1 et 12 !", ephemeral=True)
            return

        if jour < 1 or jour > JOURS_PAR_MOIS[mois]:
            await interaction.response.send_message(
                f"❌ Le jour doit être entre 1 et {JOURS_PAR_MOIS[mois]} pour {MOIS_NOMS[mois]} !",
                ephemeral=True
            )
            return

        if "birthdays" not in birthday_data:
            birthday_data["birthdays"] = {}

        already_set = user_id in birthday_data["birthdays"]

        # Les annonces déjà faites sont gardées : changer de date ne doit pas en relancer une
        annonces = birthday_data["birthdays"].get(user_id, {}).get("annonces", {})
        birthday_data["birthdays"][user_id] = {
            "annonces": annonces,
            "day": jour,
            "month": mois,
            "set_at": datetime.now().isoformat()
        }
        save_birthday()

        timestamp, days_left = get_next_birthday(jour, mois)

        embed = discord.Embed(
            title="🎂 Anniversaire enregistré !",
            color=discord.Color.pink()
        )

        if already_set:
            embed.description = "Votre anniversaire a été **mis à jour** !"
        else:
            embed.description = "Votre anniversaire a été **enregistré** !"

        embed.add_field(
            name="📅 Date",
            value=f"**{jour} {MOIS_NOMS[mois]}**",
            inline=True
        )
        embed.add_field(
            name="⏳ Prochain anniversaire",
            value=f"<t:{timestamp}:R>" if days_left > 0 else "🎉 C'est aujourd'hui !",
            inline=True
        )
        embed.set_thumbnail(url=interaction.user.display_avatar.url)
        embed.set_footer(text="Utilise /anniversaire supprimer pour supprimer votre anniversaire")

        await interaction.response.send_message(embed=embed, ephemeral=True)

    # ========== /anniversaire supprimer ==========

    @birthday_group.command(name="supprimer", description="Supprime votre anniversaire enregistré")
    async def birthday_remove(interaction: discord.Interaction):
        user_id = str(interaction.user.id)

        if user_id not in birthday_data.get("birthdays", {}):
            await interaction.response.send_message(
                "❌ Vous n'avez pas d'anniversaire enregistré !",
                ephemeral=True
            )
            return

        del birthday_data["birthdays"][user_id]
        save_birthday()

        embed = discord.Embed(
            title="🗑️ Anniversaire supprimé",
            description="Votre anniversaire a été retiré de la base de données.",
            color=discord.Color.red()
        )
        embed.set_footer(text="Vous pouvez en enregistrer un nouveau avec /anniversaire definir")

        await interaction.response.send_message(embed=embed, ephemeral=True)

    # ========== /anniversaire voir ==========

    @birthday_group.command(name="voir", description="Voir l'anniversaire d'un membre")
    @app_commands.describe(membre="Le membre dont vous voulez voir l'anniversaire")
    async def birthday_check(interaction: discord.Interaction, membre: discord.Member = None):
        target = membre or interaction.user
        user_id = str(target.id)

        if user_id not in birthday_data.get("birthdays", {}):
            msg = "Vous n'avez pas enregistré votre anniversaire !" if not membre else f"{target.display_name} n'a pas enregistré son anniversaire !"
            await interaction.response.send_message(f"❌ {msg}", ephemeral=True)
            return

        bday = birthday_data["birthdays"][user_id]
        jour, mois = bday["day"], bday["month"]
        timestamp, days_left = get_next_birthday(jour, mois)

        embed = discord.Embed(
            title=f"🎂 Anniversaire de {target.display_name}",
            color=discord.Color.pink()
        )
        embed.set_thumbnail(url=target.display_avatar.url)
        embed.add_field(name="📅 Date", value=f"**{jour} {MOIS_NOMS[mois]}**", inline=True)

        if days_left == 0:
            embed.add_field(name="🎉 C'est aujourd'hui !", value="Bon anniversaire ! 🥳", inline=True)
        else:
            embed.add_field(name="⏳ Dans", value=f"<t:{timestamp}:R>", inline=True)

        await interaction.response.send_message(embed=embed)

    # ========== /anniversaire liste ==========

    @birthday_group.command(name="liste", description="Voir les prochains anniversaires du serveur")
    async def birthday_list(interaction: discord.Interaction):
        await interaction.response.defer()

        birthdays = birthday_data.get("birthdays", {})

        if not birthdays:
            await interaction.followup.send("❌ Aucun anniversaire enregistré sur ce serveur !", ephemeral=True)
            return

        guild_member_ids = {str(m.id) for m in interaction.guild.members}
        server_birthdays = {uid: data for uid, data in birthdays.items() if uid in guild_member_ids}

        if not server_birthdays:
            await interaction.followup.send("❌ Aucun membre de ce serveur n'a enregistré son anniversaire !", ephemeral=True)
            return

        sorted_bdays = []
        for user_id, bday in server_birthdays.items():
            timestamp, days_left = get_next_birthday(bday["day"], bday["month"])
            sorted_bdays.append((user_id, bday, timestamp, days_left))

        sorted_bdays.sort(key=lambda x: x[2])

        embed = discord.Embed(
            title="🎂 Prochains anniversaires",
            description=f"**{len(sorted_bdays)}** anniversaire(s) enregistré(s) sur ce serveur",
            color=discord.Color.pink()
        )

        today_bdays = []
        upcoming_bdays = []

        for user_id, bday, timestamp, days_left in sorted_bdays[:15]:
            member = interaction.guild.get_member(int(user_id))
            if not member:
                continue

            jour, mois = bday["day"], bday["month"]
            date_str = f"**{jour} {MOIS_NOMS[mois]}**"

            if days_left == 0:
                today_bdays.append(f"🎉 {member.mention} — {date_str} *(c'est aujourd'hui !)*")
            else:
                upcoming_bdays.append(f"• {member.mention} — {date_str} *(dans {days_left} jour(s))*")

        if today_bdays:
            embed.add_field(
                name="🥳 Anniversaires aujourd'hui !",
                value="\n".join(today_bdays),
                inline=False
            )

        if upcoming_bdays:
            embed.add_field(
                name="📅 À venir",
                value="\n".join(upcoming_bdays),
                inline=False
            )

        embed.set_footer(text="Enregistre le vôtre avec /anniversaire definir !")

        await interaction.followup.send(embed=embed)

    # ========== /anniversaire configurer_salon (ADMIN) ==========

    @birthday_group.command(name="configurer_salon", description="[ADMIN] Configurer le salon d'annonces d'anniversaire")
    @app_commands.describe(salon="Le salon où annoncer les anniversaires")
    @app_commands.checks.has_permissions(administrator=True)
    async def birthday_setup(interaction: discord.Interaction, salon: discord.TextChannel):
        guild_id = str(interaction.guild.id)

        if "config" not in birthday_data:
            birthday_data["config"] = {}

        if guild_id not in birthday_data["config"]:
            birthday_data["config"][guild_id] = {}

        birthday_data["config"][guild_id]["channel_id"] = salon.id
        save_birthday()

        embed = discord.Embed(
            title="✅ Salon d'anniversaire configuré !",
            description=f"Les anniversaires seront annoncés dans {salon.mention} 🎂",
            color=discord.Color.green()
        )
        embed.add_field(
            name="📋 Fonctionnement",
            value="• **Toutes les heures**, le bot vérifie les anniversaires\n"
                  "• Un message est envoyé automatiquement le jour J\n"
                  "• Le membre reçoit **500 pièces** en cadeau 🎁",
            inline=False
        )
        embed.set_footer(text="Configure aussi un rôle avec /anniversaire configurer_role")

        await interaction.response.send_message(embed=embed)

    # ========== /anniversaire configurer_role (ADMIN) ==========

    @birthday_group.command(name="configurer_role", description="[ADMIN] Configurer le rôle d'anniversaire temporaire")
    @app_commands.describe(role="Le rôle à donner le jour de l'anniversaire (retiré après 24h)")
    @app_commands.checks.has_permissions(administrator=True)
    async def birthday_setup_role(interaction: discord.Interaction, role: discord.Role):
        guild_id = str(interaction.guild.id)

        if "config" not in birthday_data:
            birthday_data["config"] = {}

        if guild_id not in birthday_data["config"]:
            birthday_data["config"][guild_id] = {}

        if role >= interaction.guild.me.top_role:
            await interaction.response.send_message(
                f"❌ Je ne peux pas gérer le rôle {role.mention} car il est au-dessus de mon rôle !",
                ephemeral=True
            )
            return

        birthday_data["config"][guild_id]["role_id"] = role.id
        save_birthday()

        embed = discord.Embed(
            title="✅ Rôle d'anniversaire configuré !",
            color=discord.Color.green()
        )
        embed.add_field(name="🎭 Rôle", value=role.mention, inline=True)
        embed.add_field(name="⏰ Durée", value="**24 heures**", inline=True)
        embed.add_field(
            name="📋 Fonctionnement",
            value=f"Le rôle {role.mention} sera donné automatiquement le jour de l'anniversaire, puis retiré après 24h.",
            inline=False
        )

        await interaction.response.send_message(embed=embed)

    # ========== TÂCHE AUTOMATIQUE ==========

    async def retirer_roles_expires():
        """Retire les rôles d'anniversaire après 24h. Enregistré : un redémarrage ne les oublie pas."""
        restants = []
        for donne in birthday_data.get("roles", []):
            if datetime.now() < datetime.fromisoformat(donne["fin"]):
                restants.append(donne)
                continue
            guild = bot.get_guild(donne["serveur"])
            member = guild.get_member(donne["membre"]) if guild else None
            role = guild.get_role(donne["role"]) if guild else None
            if member and role:
                try:
                    await member.remove_roles(role, reason="Fin d'anniversaire")
                except discord.HTTPException as e:
                    print(f"[Birthday] Rôle non retiré à {member}: {e}")
        if restants != birthday_data.get("roles", []):
            birthday_data["roles"] = restants
            save_birthday()

    async def feter(guild, config, member, bday):
        """Cadeau, rôle et annonce pour un membre dont c'est l'anniversaire."""
        aujourdhui = datetime.now().date()
        uid = str(member.id)

        # Un seul cadeau par an, même si la date est modifiée ou supprimée puis remise
        cadeaux = birthday_data.setdefault("cadeaux", {})
        dernier = cadeaux.get(uid)
        cadeau = dernier is None or (aujourdhui - datetime.fromisoformat(dernier).date()).days >= 360
        if cadeau:
            cadeaux[uid] = aujourdhui.isoformat()
            users_data[uid]["pieces"] += CADEAU
            core.save_users(uid)
        bday.setdefault("annonces", {})[str(guild.id)] = aujourdhui.isoformat()
        save_birthday()

        role = guild.get_role(config["role_id"]) if config.get("role_id") else None
        if role and role < guild.me.top_role and role not in member.roles:
            try:
                await member.add_roles(role, reason="Anniversaire 🎂")
                birthday_data.setdefault("roles", []).append({
                    "serveur": guild.id, "membre": member.id, "role": role.id,
                    "fin": (datetime.now() + timedelta(hours=24)).isoformat()
                })
                save_birthday()
            except discord.HTTPException as e:
                print(f"[Birthday] Rôle non donné à {member}: {e}")

        embed = discord.Embed(
            title="🎂 Bon Anniversaire !",
            description=f"Toute la communauté souhaite un **joyeux anniversaire** à {member.mention} ! 🥳🎉",
            color=discord.Color.pink()
        )
        if cadeau:
            embed.add_field(name="🎁 Cadeau", value=f"**+{CADEAU} pièces** offertes !", inline=True)
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.set_footer(text=f"🎈 {bday['day']} {MOIS_NOMS[bday['month']]}")
        await guild.get_channel(config["channel_id"]).send(content=member.mention, embed=embed)

    async def verifier_anniversaires():
        await retirer_roles_expires()
        aujourdhui = datetime.now().date()
        for guild in bot.guilds:
            config = birthday_data.get("config", {}).get(str(guild.id), {})
            if not config.get("channel_id") or not guild.get_channel(config["channel_id"]):
                continue
            for user_id, bday in list(birthday_data.get("birthdays", {}).items()):
                if date_anniversaire(aujourdhui.year, bday["month"], bday["day"]).date() != aujourdhui:
                    continue
                if bday.get("annonces", {}).get(str(guild.id)) == aujourdhui.isoformat():
                    continue
                member = guild.get_member(int(user_id))
                if not member:
                    continue
                try:
                    await feter(guild, config, member, bday)
                except discord.HTTPException as e:
                    print(f"[Birthday] Annonce impossible pour {member}: {e}")

    async def birthday_check_task():
        await bot.wait_until_ready()
        while not bot.is_closed():
            try:
                await verifier_anniversaires()
            except Exception as e:
                print(f"[Birthday] Erreur tâche auto: {e}")
            await asyncio.sleep(3600)

    bot.loop.create_task(birthday_check_task())
    bot.tree.add_command(birthday_group)
