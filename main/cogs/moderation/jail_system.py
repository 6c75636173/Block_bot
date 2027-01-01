import asyncio
from datetime import datetime, timedelta

import discord
from discord import app_commands

from utils import load_data, refus_hierarchie, save_data

JAIL_FILE = "bot_data/jail_data.json"
ROLE_PRISON = "🔒 Prison"
SALON_PRISON = "prison"
VERIFICATION_SECONDES = 30

jail_data = load_data(JAIL_FILE)  # {guild_id: {"prisoners": {user_id: {...}}}}


def save_jail():
    save_data(JAIL_FILE, jail_data)


def prisonniers(guild_id):
    return jail_data.get(str(guild_id), {}).get("prisoners", {})


def est_prisonnier(member):
    return str(member.id) in prisonniers(member.guild.id)


def est_expiree(peine, maintenant=None):
    return bool(peine["release_at"]) and (maintenant or datetime.now()) >= datetime.fromisoformat(peine["release_at"])


async def preparer_prison(guild):
    """Crée au besoin le rôle et le salon, et ferme tous les autres salons au rôle prison."""
    jail_role = discord.utils.get(guild.roles, name=ROLE_PRISON)
    if not jail_role:
        jail_role = await guild.create_role(
            name=ROLE_PRISON, color=discord.Color.dark_grey(), reason="Rôle de prison automatique")

    jail_channel = discord.utils.get(guild.text_channels, name=SALON_PRISON)
    if not jail_channel:
        jail_channel = await guild.create_text_channel(
            name=SALON_PRISON,
            overwrites={
                guild.default_role: discord.PermissionOverwrite(read_messages=False),
                jail_role: discord.PermissionOverwrite(read_messages=True, send_messages=True),
                guild.me: discord.PermissionOverwrite(read_messages=True, send_messages=True)
            },
            topic="🔒 Salon réservé aux prisonniers"
        )

    for channel in guild.channels:
        # Seuls les salons pas encore fermés sont modifiés : chaque appel à Discord est lent
        if channel != jail_channel and channel.overwrites_for(jail_role).read_messages is not False:
            await channel.set_permissions(jail_role, read_messages=False, send_messages=False)
    return jail_role, jail_channel


def roles_geres(member):
    """Rôles que Discord interdit de retirer (boost, intégrations)."""
    return [r for r in member.roles if r.managed]


async def enfermer(member, jail_role, raison):
    await member.edit(roles=roles_geres(member) + [jail_role], reason=raison)


async def rendre_roles(member, peine):
    guild = member.guild
    anciens = [guild.get_role(rid) for rid in peine["old_roles"]]
    anciens = [r for r in anciens if r and not r.managed and r.name != ROLE_PRISON and r < guild.me.top_role]
    actuels = [r for r in member.roles if r.name != ROLE_PRISON and r != guild.default_role]
    await member.edit(roles=list(dict.fromkeys(actuels + anciens)), reason="Sortie de prison")


async def emprisonner(interaction, membre, raison, duree=None):
    """Logique commune à /emprisonner et /emprisonner_temporaire (durée en minutes)."""
    refus = refus_hierarchie(interaction, membre)
    if not refus and membre.guild_permissions.administrator:
        refus = "❌ Impossible d'emprisonner un admin !"
    if refus:
        await interaction.response.send_message(refus, ephemeral=True)
        return

    await interaction.response.defer()
    guild = interaction.guild
    jail_role, jail_channel = await preparer_prison(guild)

    cellules = jail_data.setdefault(str(guild.id), {}).setdefault("prisoners", {})
    uid = str(membre.id)
    precedente = cellules.get(uid)
    fin = datetime.now() + timedelta(minutes=duree) if duree else None
    cellules[uid] = {
        # Déjà en prison : on garde les rôles d'origine, sinon ils seraient perdus
        "old_roles": precedente["old_roles"] if precedente else [
            r.id for r in membre.roles if r != guild.default_role and not r.managed],
        "jailed_at": datetime.now().isoformat(),
        "jailed_by": str(interaction.user.id),
        "reason": raison,
        "temporary": fin is not None,
        "release_at": fin.isoformat() if fin else None
    }
    save_jail()
    try:
        await enfermer(membre, jail_role, raison)
    except discord.HTTPException:
        if precedente:
            cellules[uid] = precedente
        else:
            del cellules[uid]
        save_jail()
        await interaction.followup.send("❌ Je n'ai pas pu modifier les rôles de ce membre. Vérifiez la position de mon rôle.")
        return

    if duree:
        heures, minutes = divmod(duree, 60)
        duree_texte = f"{heures}h {minutes}min" if heures else f"{minutes}min"
    embed = discord.Embed(
        title="🔒 Prison temporaire" if duree else "🔒 Membre emprisonné",
        description=f"{membre.mention} a été mis en prison.",
        color=discord.Color.orange() if duree else discord.Color.dark_red()
    )
    embed.add_field(name="👮 Par", value=interaction.user.mention, inline=True)
    embed.add_field(name="📝 Raison", value=raison[:1024], inline=False)
    embed.add_field(
        name="🕐 Libération" if duree else "⏰ Durée",
        value=f"<t:{int(fin.timestamp())}:R> ({duree_texte})" if duree else "**PERMANENT**", inline=True)
    await interaction.followup.send(embed=embed)
    await jail_channel.send(f"🔒 {membre.mention} a été emprisonné{f' pour {duree_texte}' if duree else ''}.\n**Raison :** {raison[:1500]}")


async def reprendre_peine(member):
    """Un prisonnier qui quitte le serveur puis revient retourne en prison. True si c'est le cas."""
    peine = prisonniers(member.guild.id).get(str(member.id))
    if peine is None or est_expiree(peine):
        return False
    jail_role, _ = await preparer_prison(member.guild)
    await enfermer(member, jail_role, "Retour sur le serveur pendant une peine de prison")
    return True


async def liberer_expires(guild):
    """Libère les prisonniers dont la peine est finie."""
    cellules = prisonniers(guild.id)
    for uid, peine in list(cellules.items()):
        if not est_expiree(peine):
            continue
        member = guild.get_member(int(uid))
        if member:
            try:
                await rendre_roles(member, peine)
            except discord.HTTPException as e:
                # La peine reste enregistrée : on réessaiera au prochain passage
                print(f"Erreur libération de {uid}: {e}")
                continue
        cellules.pop(uid, None)
        save_jail()


async def setup_jail_system(bot):

    @bot.tree.command(name="emprisonner", description="[ADMIN] Emprisonner un membre")
    @app_commands.describe(membre="Le membre à emprisonner", raison="La raison")
    @app_commands.default_permissions(administrator=True)
    async def jail(interaction: discord.Interaction, membre: discord.Member, raison: str = "Aucune raison"):
        await emprisonner(interaction, membre, raison)

    @bot.tree.command(name="emprisonner_temporaire", description="[ADMIN] Prison temporaire")
    @app_commands.describe(membre="Le membre", duree="Durée en minutes (7 jours maximum)", raison="La raison")
    @app_commands.default_permissions(administrator=True)
    async def temp_jail(interaction: discord.Interaction, membre: discord.Member,
                        duree: app_commands.Range[int, 1, 10080], raison: str = "Aucune raison"):
        await emprisonner(interaction, membre, raison, duree)

    @bot.tree.command(name="liberer", description="[ADMIN] Libérer un prisonnier")
    @app_commands.describe(membre="Le membre à libérer")
    @app_commands.default_permissions(administrator=True)
    async def unjail(interaction: discord.Interaction, membre: discord.Member):
        peine = prisonniers(interaction.guild.id).get(str(membre.id))
        if peine is None:
            await interaction.response.send_message("❌ Ce membre n'est pas en prison !", ephemeral=True)
            return

        try:
            await rendre_roles(membre, peine)
        except discord.HTTPException:
            await interaction.response.send_message(
                "❌ Je n'ai pas pu rendre ses rôles à ce membre. Vérifiez la position de mon rôle.", ephemeral=True)
            return
        prisonniers(interaction.guild.id).pop(str(membre.id), None)
        save_jail()

        embed = discord.Embed(
            title="🔓 Membre libéré",
            description=f"{membre.mention} a été libéré.",
            color=discord.Color.green()
        )
        embed.add_field(name="👮 Par", value=interaction.user.mention)
        await interaction.response.send_message(embed=embed)

    async def auto_release_task():
        await bot.wait_until_ready()
        while not bot.is_closed():
            for guild in bot.guilds:
                try:
                    await liberer_expires(guild)
                except Exception as e:
                    print(f"Erreur auto-release: {e}")
            await asyncio.sleep(VERIFICATION_SECONDES)

    bot.loop.create_task(auto_release_task())
