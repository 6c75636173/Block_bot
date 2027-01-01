import discord
from discord import app_commands
from datetime import datetime, timedelta

import core
import sanctions_auto
from utils import refus_hierarchie


def avertissements_de(guild_id, user_id):
    """Avertissements reçus sur ce serveur (les anciens, sans serveur enregistré, comptent partout)."""
    return [a for a in core.warnings_data.get(str(user_id), []) if a.get("serveur", guild_id) == guild_id]


async def prevenir(membre, texte):
    """Message privé au membre ; ignoré s'il les a désactivés."""
    try:
        await membre.send(texte)
    except discord.HTTPException:
        pass


async def setup_moderation(bot):

    @bot.tree.command(name="avertir", description="Avertir un membre")
    @app_commands.describe(membre="Le membre à avertir", raison="La raison de l'avertissement")
    @app_commands.default_permissions(moderate_members=True)
    async def warn(interaction: discord.Interaction, membre: discord.Member, raison: str):
        if membre.bot:
            await interaction.response.send_message("❌ Je ne peux pas avertir un bot !", ephemeral=True)
            return

        if refus := refus_hierarchie(interaction, membre):
            await interaction.response.send_message(refus, ephemeral=True)
            return

        await interaction.response.defer()
        core.warnings_data.setdefault(str(membre.id), []).append({
            "raison": raison, "date": datetime.now().isoformat(),
            "moderateur": str(interaction.user.id), "serveur": interaction.guild.id
        })
        core.save_data(core.WARNINGS_FILE, core.warnings_data)
        total = len(avertissements_de(interaction.guild.id, membre.id))

        # Avant une éventuelle expulsion : ensuite, le bot ne pourrait plus écrire au membre
        await prevenir(membre, f"⚠️ Vous avez reçu un avertissement sur **{interaction.guild.name}**\n**Raison :** {raison[:1500]}")
        sanction = await sanctions_auto.appliquer(membre, total)

        embed = discord.Embed(title="⚠️ Avertissement", description=f"{membre.mention} a reçu un avertissement", color=discord.Color.orange())
        embed.add_field(name="Raison", value=raison[:1024])
        embed.add_field(name="Modérateur", value=interaction.user.mention)
        embed.add_field(name="Total d'avertissements", value=f"{total}")
        if sanction:
            embed.add_field(name="⚖️ Sanction automatique", value=sanction, inline=False)
        await interaction.followup.send(embed=embed)

    @bot.tree.command(name="avertissements", description="Affiche les avertissements d'un membre")
    @app_commands.describe(membre="Le membre à vérifier")
    async def warnings(interaction: discord.Interaction, membre: discord.Member):
        all_warns = avertissements_de(interaction.guild.id, membre.id)
        if not all_warns:
            await interaction.response.send_message(f"✅ {membre.mention} n'a aucun avertissement !", ephemeral=True)
            return

        embed = discord.Embed(
            title=f"⚠️ Avertissements de {membre.display_name}",
            description=f"Total : {len(all_warns)} avertissement(s)",
            color=discord.Color.orange()
        )
        # Numéros stables (pas relatifs à l'affichage) pour pouvoir cibler /effacer_avertissements [numero]
        start_index = max(0, len(all_warns) - 10)
        for i, warn_entry in enumerate(all_warns[start_index:], start=start_index + 1):
            mod = await core.get_display_user(interaction, int(warn_entry["moderateur"]))
            date = datetime.fromisoformat(warn_entry["date"]).strftime("%d/%m/%Y")
            embed.add_field(name=f"Avertissement #{i}", value=f"**Raison :** {warn_entry['raison'][:800]}\n**Par :** {mod.mention}\n**Date :** {date}", inline=False)
        if start_index > 0:
            embed.set_footer(text=f"{start_index} avertissement(s) plus ancien(s) non affiché(s)")

        await interaction.response.send_message(embed=embed)

    @bot.tree.command(name="effacer_avertissements", description="Efface les avertissements d'un membre (tous, ou un seul par son numéro)")
    @app_commands.describe(membre="Le membre concerné", numero="Numéro de l'avertissement à effacer (voir /avertissements) — laisse vide pour tout effacer")
    @app_commands.default_permissions(administrator=True)
    async def clearwarns(interaction: discord.Interaction, membre: discord.Member, numero: int = None):
        all_warns = avertissements_de(interaction.guild.id, membre.id)
        if not all_warns:
            await interaction.response.send_message(f"✅ {membre.mention} n'a aucun avertissement !", ephemeral=True)
            return

        if numero is not None and not 1 <= numero <= len(all_warns):
            await interaction.response.send_message(
                f"❌ Numéro invalide. {membre.mention} a {len(all_warns)} avertissement(s) (utilisez /avertissements pour voir les numéros).",
                ephemeral=True
            )
            return

        a_effacer = all_warns if numero is None else [all_warns[numero - 1]]
        uid = str(membre.id)
        core.warnings_data[uid] = [a for a in core.warnings_data[uid] if not any(a is e for e in a_effacer)]
        core.save_data(core.WARNINGS_FILE, core.warnings_data)
        if numero is None:
            await interaction.response.send_message(f"✅ Tous les avertissements de {membre.mention} ont été effacés !")
        else:
            await interaction.response.send_message(f"✅ Avertissement #{numero} de {membre.mention} effacé (raison : {a_effacer[0]['raison'][:1500]}).")

    @bot.tree.command(name="expulser", description="Expulse un membre")
    @app_commands.describe(membre="Le membre à expulser", raison="La raison de l'expulsion")
    @app_commands.default_permissions(kick_members=True)
    @app_commands.checks.bot_has_permissions(kick_members=True)
    async def kick(interaction: discord.Interaction, membre: discord.Member, raison: str = "Aucune raison"):
        if refus := refus_hierarchie(interaction, membre):
            await interaction.response.send_message(refus, ephemeral=True)
            return
        raison = raison[:500]
        await interaction.response.defer()
        await prevenir(membre, f"👢 Vous avez été expulsé de **{interaction.guild.name}**\n**Raison :** {raison}")
        await membre.kick(reason=raison)

        embed = discord.Embed(title="👢 Membre expulsé", description=f"{membre.mention} a été expulsé", color=discord.Color.red())
        embed.add_field(name="Raison", value=raison)
        embed.add_field(name="Modérateur", value=interaction.user.mention)
        await interaction.followup.send(embed=embed)

    @bot.tree.command(name="bannir", description="Bannit un membre")
    @app_commands.describe(membre="Le membre à bannir", raison="La raison du bannissement")
    @app_commands.default_permissions(ban_members=True)
    @app_commands.checks.bot_has_permissions(ban_members=True)
    async def ban(interaction: discord.Interaction, membre: discord.Member, raison: str = "Aucune raison"):
        if refus := refus_hierarchie(interaction, membre):
            await interaction.response.send_message(refus, ephemeral=True)
            return
        raison = raison[:500]
        await interaction.response.defer()
        await prevenir(membre, f"🔨 Vous avez été banni de **{interaction.guild.name}**\n**Raison :** {raison}")
        await membre.ban(reason=raison)

        embed = discord.Embed(title="🔨 Membre banni", description=f"{membre.mention} a été banni", color=discord.Color.dark_red())
        embed.add_field(name="Raison", value=raison)
        embed.add_field(name="Modérateur", value=interaction.user.mention)
        await interaction.followup.send(embed=embed)

    @bot.tree.command(name="debannir", description="Lève le bannissement d'un utilisateur")
    @app_commands.describe(utilisateur="L'utilisateur à débannir (collez son identifiant s'il n'apparaît pas)", raison="La raison")
    @app_commands.default_permissions(ban_members=True)
    @app_commands.checks.bot_has_permissions(ban_members=True)
    async def unban(interaction: discord.Interaction, utilisateur: discord.User, raison: str = "Aucune raison"):
        raison = raison[:500]
        try:
            await interaction.guild.unban(utilisateur, reason=raison)
        except discord.NotFound:
            await interaction.response.send_message(f"❌ {utilisateur.mention} n'est pas banni.", ephemeral=True)
            return
        embed = discord.Embed(title="✅ Membre débanni", description=f"{utilisateur.mention} peut de nouveau rejoindre le serveur", color=discord.Color.green())
        embed.add_field(name="Raison", value=raison)
        embed.add_field(name="Modérateur", value=interaction.user.mention)
        await interaction.response.send_message(embed=embed)

    @bot.tree.command(name="nettoyer", description="Supprime des messages (de tout le monde, ou d'un membre précis)")
    @app_commands.describe(nombre="Nombre de messages à supprimer (max 100)", membre="Ne supprimer que les messages de ce membre (optionnel)")
    @app_commands.default_permissions(manage_messages=True)
    @app_commands.checks.bot_has_permissions(manage_messages=True)
    async def clear(interaction: discord.Interaction, nombre: int, membre: discord.Member = None):
        if nombre < 1 or nombre > 100:
            await interaction.response.send_message("❌ Le nombre doit être entre 1 et 100 !", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)

        if membre is not None:
            # purge() avec un check ne s'arrête pas après N suppressions — il supprime TOUS les
            # messages correspondants trouvés dans la limite de scan. On collecte donc nous-mêmes
            # exactement "nombre" messages du membre avant de les supprimer, pour ne jamais en
            # supprimer plus que demandé.
            messages_a_supprimer = []
            # Discord refuse la suppression groupée au-delà de 14 jours
            limite = discord.utils.utcnow() - timedelta(days=14) + timedelta(minutes=5)
            async for msg in interaction.channel.history(limit=1000):
                if msg.created_at < limite:
                    break
                if msg.author.id == membre.id:
                    messages_a_supprimer.append(msg)
                    if len(messages_a_supprimer) >= nombre:
                        break
            if messages_a_supprimer:
                await interaction.channel.delete_messages(messages_a_supprimer)
            await interaction.followup.send(f"✅ {len(messages_a_supprimer)} message(s) de {membre.mention} supprimé(s) !", ephemeral=True)
        else:
            deleted = await interaction.channel.purge(limit=nombre)
            await interaction.followup.send(f"✅ {len(deleted)} message(s) supprimé(s) !", ephemeral=True)
