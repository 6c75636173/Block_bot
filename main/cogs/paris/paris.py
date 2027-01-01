import discord
from discord import app_commands

import core
import progression
from utils import is_admin, load_data, save_data

PARIS_FILE = "bot_data/paris.json"

# Enregistrés : un redémarrage du bot ne fait perdre ni les paris ni les mises.
# {"compteur": int, "actifs": {bet_id: {"guild", "creator", "description", "choices", "participants"}}}
paris_data = load_data(PARIS_FILE, {"compteur": 0, "actifs": {}})


def save_paris():
    save_data(PARIS_FILE, paris_data)


def paris_du_serveur(guild_id):
    return {bet_id: bet for bet_id, bet in paris_data["actifs"].items() if bet["guild"] == guild_id}


def repartir(participants, gagnant):
    """Pièces à verser à chacun. Si personne n'a trouvé, tout le monde est remboursé."""
    gagnants = {uid: p["amount"] for uid, p in participants.items() if p["choice"] == gagnant}
    if not gagnants:
        return {uid: p["amount"] for uid, p in participants.items()}, False
    pot = sum(p["amount"] for p in participants.values())
    total = sum(gagnants.values())
    return {uid: pot * montant // total for uid, montant in gagnants.items()}, True


async def setup_paris(bot):

    @bot.tree.command(name="creer_pari", description="Créer un pari")
    @app_commands.describe(description="Description du pari", option1="Première option", option2="Deuxième option")
    async def createbet(interaction: discord.Interaction, description: app_commands.Range[str, 1, 300],
                        option1: app_commands.Range[str, 1, 100], option2: app_commands.Range[str, 1, 100]):
        paris_data["compteur"] += 1
        bet_id = str(paris_data["compteur"])
        paris_data["actifs"][bet_id] = {
            "guild": interaction.guild.id,
            "creator": interaction.user.id,
            "description": description,
            "participants": {},
            "choices": [option1, option2]
        }
        save_paris()

        embed = discord.Embed(title="🎲 Nouveau Pari !", description=f"**{description}**", color=discord.Color.blue())
        embed.add_field(name="Option 1", value=f"✅ {option1}", inline=True)
        embed.add_field(name="Option 2", value=f"❌ {option2}", inline=True)
        embed.add_field(name="ID du pari", value=f"`{bet_id}`", inline=False)
        embed.set_footer(text=f"Utilisez /parier {bet_id} [option] [montant] pour parier")
        await interaction.response.send_message(embed=embed)

    @bot.tree.command(name="parier", description="Parier sur un résultat")
    @app_commands.describe(bet_id="ID du pari", choix="1 ou 2", montant="Montant à parier (s'ajoute à votre mise si vous avez déjà parié)")
    async def placebet(interaction: discord.Interaction, bet_id: int, choix: app_commands.Range[int, 1, 2], montant: int):
        bet = paris_du_serveur(interaction.guild.id).get(str(bet_id))
        uid = str(interaction.user.id)
        solde = core.users_data[uid]["pieces"]
        precedent = bet["participants"].get(uid) if bet else None

        erreur = None
        if bet is None:
            erreur = "❌ Ce pari n'existe pas ou est terminé !"
        elif bet["creator"] == interaction.user.id:
            erreur = "❌ Vous désignez le gagnant de ce pari, vous ne pouvez pas y participer !"
        elif precedent and precedent["choice"] != choix:
            erreur = f"❌ Vous avez déjà parié sur **{bet['choices'][precedent['choice'] - 1]}**, vous ne pouvez pas changer de camp !"
        elif montant < 10:
            erreur = "❌ Mise minimum : 10 pièces !"
        elif solde < montant:
            erreur = f"❌ Vous n'avez que {solde} pièces !"
        if erreur:
            await interaction.response.send_message(erreur, ephemeral=True)
            return

        total = montant + (precedent["amount"] if precedent else 0)
        bet["participants"][uid] = {"choice": choix, "amount": total}
        core.users_data[uid]["pieces"] -= montant
        save_paris()
        core.save_users(uid)
        progression.progresser(uid, "depenses", montant)

        embed = discord.Embed(
            title="✅ Pari placé !",
            description=f"Vous avez parié **{montant} pièces** sur :\n**{bet['choices'][choix - 1]}**",
            color=discord.Color.green()
        )
        if precedent:
            embed.add_field(name="Mise totale", value=f"💰 {total} pièces")
        embed.add_field(name="Solde restant", value=f"💰 {core.users_data[uid]['pieces']} pièces")
        await interaction.response.send_message(embed=embed)

    @bot.tree.command(name="fermer_pari", description="Fermer un pari et désigner le gagnant")
    @app_commands.describe(bet_id="ID du pari", gagnant="1 ou 2")
    async def closebet(interaction: discord.Interaction, bet_id: int, gagnant: app_commands.Range[int, 1, 2]):
        bet = paris_du_serveur(interaction.guild.id).get(str(bet_id))
        if bet is None:
            await interaction.response.send_message("❌ Ce pari n'existe pas ou est terminé !", ephemeral=True)
            return
        if bet["creator"] != interaction.user.id and not is_admin(interaction):
            await interaction.response.send_message("❌ Seul le créateur ou un admin peut fermer le pari !", ephemeral=True)
            return
        if str(interaction.user.id) in bet["participants"]:
            await interaction.response.send_message("❌ Vous avez parié : un autre admin doit désigner le gagnant.", ephemeral=True)
            return

        gains, avec_gagnants = repartir(bet["participants"], gagnant)
        del paris_data["actifs"][str(bet_id)]
        for uid, montant in gains.items():
            core.users_data[uid]["pieces"] += montant
        save_paris()
        core.save_users(*gains)

        if not avec_gagnants:
            await interaction.response.send_message(
                f"🤷 **{bet['description']}** : personne n'avait parié sur **{bet['choices'][gagnant - 1]}**. Les mises sont remboursées.")
            return

        embed = discord.Embed(
            title="🏆 Pari terminé !",
            description=f"**{bet['description']}**\n\nRésultat : **{bet['choices'][gagnant - 1]}**",
            color=discord.Color.gold()
        )
        embed.add_field(name="Pot total", value=f"💰 {sum(p['amount'] for p in bet['participants'].values())} pièces", inline=False)
        lignes = [f"• <@{uid}> : +**{montant}** pièces" for uid, montant in gains.items()]
        embed.add_field(name="Gagnants", value="\n".join(lignes[:20]), inline=False)
        await interaction.response.send_message(embed=embed)

    @bot.tree.command(name="paris", description="Voir les paris actifs")
    async def bets(interaction: discord.Interaction):
        actifs = paris_du_serveur(interaction.guild.id)
        if not actifs:
            await interaction.response.send_message("📭 Aucun pari actif pour le moment !")
            return

        embed = discord.Embed(title="🎲 Paris actifs", color=discord.Color.blue())
        for bet_id, bet in list(actifs.items())[-10:]:
            total_pot = sum(p["amount"] for p in bet["participants"].values())
            embed.add_field(
                name=f"ID: {bet_id}",
                value=f"**{bet['description']}**\n✅ {bet['choices'][0]} | ❌ {bet['choices'][1]}\n👥 {len(bet['participants'])} participants • 💰 {total_pot} pièces",
                inline=False
            )
        await interaction.response.send_message(embed=embed)
