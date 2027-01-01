"""
sanctions_auto.py — Sanctions appliquées automatiquement quand un membre atteint un certain
nombre d'avertissements. Rien n'est actif tant qu'un admin n'a pas ajouté de palier.
"""

from datetime import timedelta

import discord
from discord import app_commands

from utils import load_data, save_data

SANCTIONS_FILE = "bot_data/sanctions_auto.json"
ACTIONS = {"exclure": "⏱️ Exclusion temporaire", "expulser": "👢 Expulsion", "bannir": "🔨 Bannissement"}

paliers_par_serveur = load_data(SANCTIONS_FILE)  # {guild_id: {"3": {"action": ..., "minutes": ...}}}


def decrire(palier):
    texte = ACTIONS[palier["action"]]
    return f"{texte} ({palier['minutes']} min)" if palier["action"] == "exclure" else texte


async def appliquer(membre, nombre):
    """Applique le palier correspondant exactement à ce nombre d'avertissements.

    Retourne un message à afficher, ou None si aucun palier ne correspond."""
    palier = paliers_par_serveur.get(str(membre.guild.id), {}).get(str(nombre))
    if palier is None:
        return None
    raison = f"Sanction automatique : {nombre} avertissement(s)"
    try:
        if palier["action"] == "exclure":
            await membre.timeout(timedelta(minutes=palier["minutes"]), reason=raison)
        elif palier["action"] == "expulser":
            await membre.kick(reason=raison)
        else:
            await membre.ban(reason=raison)
    except discord.HTTPException:
        return f"❌ {decrire(palier)} prévue, mais je n'ai pas pu l'appliquer (permissions ou position de mon rôle)."
    return f"{decrire(palier)} appliquée automatiquement."


async def setup_sanctions_auto(bot):
    groupe = app_commands.Group(
        name="sanctions", description="[ADMIN] Sanctions automatiques après plusieurs avertissements",
        default_permissions=discord.Permissions(administrator=True))
    bot.tree.add_command(groupe)

    @groupe.command(name="ajouter", description="Ajouter ou remplacer un palier")
    @app_commands.describe(
        avertissements="Nombre d'avertissements qui déclenche la sanction",
        action="La sanction à appliquer",
        minutes="Durée de l'exclusion temporaire (défaut : 60, maximum 28 jours)")
    @app_commands.choices(action=[app_commands.Choice(name=nom, value=cle) for cle, nom in ACTIONS.items()])
    async def ajouter(interaction: discord.Interaction, avertissements: app_commands.Range[int, 1, 50],
                      action: str, minutes: app_commands.Range[int, 1, 40320] = 60):
        paliers = paliers_par_serveur.setdefault(str(interaction.guild.id), {})
        paliers[str(avertissements)] = {"action": action, "minutes": minutes}
        save_data(SANCTIONS_FILE, paliers_par_serveur)
        await interaction.response.send_message(
            f"✅ À **{avertissements} avertissement(s)** : {decrire(paliers[str(avertissements)])}.")

    @groupe.command(name="retirer", description="Retirer un palier")
    @app_commands.describe(avertissements="Le palier à retirer")
    async def retirer(interaction: discord.Interaction, avertissements: int):
        paliers = paliers_par_serveur.get(str(interaction.guild.id), {})
        if paliers.pop(str(avertissements), None) is None:
            await interaction.response.send_message("❌ Ce palier n'existe pas.", ephemeral=True)
            return
        save_data(SANCTIONS_FILE, paliers_par_serveur)
        await interaction.response.send_message(f"✅ Palier de {avertissements} avertissement(s) retiré.")

    @groupe.command(name="voir", description="Voir les paliers configurés")
    async def voir(interaction: discord.Interaction):
        paliers = paliers_par_serveur.get(str(interaction.guild.id), {})
        lignes = [f"**{n}** avertissement(s) → {decrire(paliers[n])}" for n in sorted(paliers, key=int)]
        embed = discord.Embed(
            title="⚖️ Sanctions automatiques",
            description="\n".join(lignes) or "Aucun palier. Ajoutez-en un avec `/sanctions ajouter`.",
            color=discord.Color.orange())
        await interaction.response.send_message(embed=embed, ephemeral=True)
