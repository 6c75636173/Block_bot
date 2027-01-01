import discord
from discord import app_commands
import random
import math

import core
import items_system
import progression
from slots_and_time import get_time_bonus, get_time_period
from utils import SPECIAL_ITEMS, DROPPABLE_ITEMS, load_data, save_data

# Fichiers de données
SCRATCH_FILE = "bot_data/scratch_data.json"
BOXES_FILE = "bot_data/boxes_data.json"

# ========== TICKETS À GRATTER ==========

# "gains" : {symbole gagnant: (pièces, probabilité)}. Un ticket rend en moyenne 65% de son prix,
# ce qui reste sous le prix payé même avec la réduction du crépuscule (-15%) et le 5e ticket
# offert (voir tests/test_equilibrage.py).
TICKET_TYPES = {
    "triple_match": {
        "name": "💎 Triple Match",
        "price": 10,
        "description": "Grille 3x3 : trouvez 3 symboles identiques pour gagner jusqu'à 200 pièces.",
        "symbols": ["💎", "🍒", "🔔", "🍋", "⭐", "💰"],
        "grid": (3, 3),
        "gains": {"🍋": (25, 0.06), "🍒": (50, 0.03), "🔔": (75, 0.015),
                  "💎": (100, 0.01), "⭐": (150, 0.005), "💰": (200, 0.003)}
    },
    "lucky_7": {
        "name": "🍀 Lucky 7",
        "price": 25,
        "description": "Grille 2x3 : trouvez des 7 pour gagner jusqu'à 500 pièces.",
        "symbols": ["7️⃣", "🍀", "💚", "🎰", "🎲", "🃏"],
        "grid": (2, 3),
        "gains": {"1x7️⃣": (50, 0.12), "2x7️⃣": (150, 0.04), "3x7️⃣": (500, 0.008)}
    },
    "jackpot": {
        "name": "💰 Jackpot",
        "price": 50,
        "description": "Grille 3x3 : trouvez 3 montants identiques pour remporter ce montant.",
        "symbols": ["10", "25", "50", "100", "250", "500"],
        "grid": (3, 3),
        "gains": {"10": (10, 0.15), "25": (25, 0.12), "50": (50, 0.10),
                  "100": (100, 0.08), "250": (250, 0.03), "500": (500, 0.015)}
    },
    "royal": {
        "name": "👑 Royal Scratch",
        "price": 100,
        "description": "Grille 3x3 : trouvez 3 symboles royaux identiques pour gagner jusqu'à 1 000 pièces.",
        "symbols": ["👑", "💎", "💍", "🏆", "⭐", "🌟"],
        "grid": (3, 3),
        "gains": {"🌟": (300, 0.06), "⭐": (400, 0.03), "💎": (500, 0.02),
                  "🏆": (600, 0.012), "💍": (750, 0.008), "👑": (1000, 0.01)}
    },
    "mystery": {
        "name": "🎁 Mystery Box",
        "price": 5,
        "description": "Ticket 1x1 : 1 chance sur 3 de gagner entre 5 et 14 pièces.",
        "symbols": ["❌"],
        "grid": (1, 1),
        "gains": {"🎁": ((5, 14), 1 / 3)}
    }
}

def generate_ticket(ticket_type):
    """Tire d'abord le résultat, puis compose une grille qui lui correspond."""
    config = TICKET_TYPES[ticket_type]
    rows, cols = config["grid"]
    cases = rows * cols

    gagnant, prix, tirage = None, 0, random.random()
    for symbole, (gain, probabilite) in config["gains"].items():
        tirage -= probabilite
        if tirage < 0:
            gagnant = symbole
            prix = random.randint(*gain) if isinstance(gain, tuple) else gain
            break

    if ticket_type == "mystery":
        cellules = [gagnant or "❌"]
    elif ticket_type == "lucky_7":
        nombre = int(gagnant[0]) if gagnant else 0
        autres = [s for s in config["symbols"] if s != "7️⃣"]
        cellules = ["7️⃣"] * nombre + random.choices(autres, k=cases - nombre)
    else:
        # Trois symboles gagnants au plus, et jamais plus de deux exemplaires des autres
        autres = [s for s in config["symbols"] if s != gagnant] * 2
        nombre = 3 if gagnant else 0
        cellules = [gagnant] * nombre + random.sample(autres, cases - nombre)
    random.shuffle(cellules)

    return {
        "type": ticket_type,
        "grid": [cellules[r * cols:(r + 1) * cols] for r in range(rows)],
        "scratched": [[False] * cols for _ in range(rows)],
        "revealed": False,
        "prize": prix,
        "symbol": gagnant
    }

class ScratchView(discord.ui.View):
    def __init__(self, ticket, user_id, users_data, save_callback):
        super().__init__(timeout=180)
        self.ticket = ticket
        self.user_id = str(user_id)
        self.users_data = users_data
        self.save_callback = save_callback
        self.update_buttons()
    
    def update_buttons(self):
        self.clear_items()
        
        reveal_all = discord.ui.Button(
            label="🎯 Tout gratter",
            style=discord.ButtonStyle.danger,
            custom_id="reveal_all"
        )
        reveal_all.callback = self.reveal_all_callback
        self.add_item(reveal_all)
        
        rows, cols = TICKET_TYPES[self.ticket["type"]]["grid"]
        for r in range(rows):
            for c in range(cols):
                if not self.ticket["scratched"][r][c]:
                    button = discord.ui.Button(
                        label=f"Case {r*cols + c + 1}",
                        style=discord.ButtonStyle.secondary,
                        custom_id=f"scratch_{r}_{c}"
                    )
                    button.callback = self.scratch_callback
                    self.add_item(button)
    
    async def scratch_callback(self, interaction: discord.Interaction):
        if str(interaction.user.id) != self.user_id:
            await interaction.response.send_message("❌ Ce n'est pas votre ticket !", ephemeral=True)
            return
        
        custom_id = interaction.data["custom_id"]
        _, r, c = custom_id.split("_")
        r, c = int(r), int(c)
        
        self.ticket["scratched"][r][c] = True
        
        all_scratched = all(all(row) for row in self.ticket["scratched"])
        
        embed = self.create_ticket_embed()
        
        if all_scratched:
            await self.process_result(interaction)
            return
        
        self.update_buttons()
        await interaction.response.edit_message(embed=embed, view=self)
    
    async def reveal_all_callback(self, interaction: discord.Interaction):
        if str(interaction.user.id) != self.user_id:
            await interaction.response.send_message("❌ Ce n'est pas votre ticket !", ephemeral=True)
            return
        
        rows, cols = TICKET_TYPES[self.ticket["type"]]["grid"]
        for r in range(rows):
            for c in range(cols):
                self.ticket["scratched"][r][c] = True
        
        await self.process_result(interaction)
    
    async def on_timeout(self):
        # Ticket oublié : le gain éventuel est quand même versé
        if not self.ticket["revealed"]:
            self.crediter()
    
    def crediter(self):
        self.ticket["revealed"] = True
        if self.ticket["prize"]:
            self.users_data[self.user_id]["pieces"] += self.ticket["prize"]
            self.save_callback()
    
    async def process_result(self, interaction):
        """Traiter le résultat final"""
        if self.ticket["revealed"]:
            await interaction.response.defer()
            return
        self.crediter()
        self.stop()
        prize, symbol = self.ticket["prize"], self.ticket["symbol"]
        
        embed = self.create_ticket_embed(show_result=True)
        
        if prize:
            embed.color = discord.Color.gold()
            embed.add_field(
                name="🎉 GAGNANT !",
                value=f"Vous gagnez **{prize} pièces** !",
                inline=False
            )
            
            if symbol:
                embed.add_field(name="🎯 Symbole gagnant", value=symbol, inline=True)
        
        else:
            embed.color = discord.Color.red()
            embed.add_field(
                name="❌ Perdu",
                value="Pas de chance cette fois... Réessayez !",
                inline=False
            )
        
        embed.add_field(
            name="💰 Solde",
            value=f"{self.users_data[self.user_id]['pieces']} pièces",
            inline=True
        )
        
        await interaction.response.edit_message(embed=embed, view=None)
    
    def create_ticket_embed(self, show_result=False):
        config = TICKET_TYPES[self.ticket["type"]]
        
        embed = discord.Embed(
            title=f"🎫 {config['name']} 🎫",
            color=discord.Color.blue()
        )
        
        grid_display = ""
        for r, row in enumerate(self.ticket["grid"]):
            for c, cell in enumerate(row):
                if self.ticket["scratched"][r][c] or show_result:
                    grid_display += f"{cell} "
                else:
                    grid_display += "🟫 "
            grid_display += "\n"
        
        embed.description = f"```\n{grid_display}```"
        
        if not show_result:
            embed.add_field(
                name="💡 Comment jouer",
                value="Grattez les cases une par une, ou révélez tout !",
                inline=False
            )
        
        return embed

# ========== LOOT BOXES ==========

# Une caisse rend en moyenne un peu moins que son prix, objets, tickets et jackpot compris
# (voir tests/test_equilibrage.py).
BOX_TYPES = {
    "bronze": {"name": "📦 Caisse Bronze", "price": 20,
               "contents": {"pieces": (4, 14), "ticket_chance": 0.04, "item_chance": 0.01, "jackpot_contrib": 1}},
    "silver": {"name": "🎁 Caisse Argent", "price": 50,
               "contents": {"pieces": (10, 45), "ticket_chance": 0.10, "item_chance": 0.02, "jackpot_contrib": 2}},
    "gold": {"name": "💎 Caisse Or", "price": 100,
             "contents": {"pieces": (20, 90), "ticket_chance": 0.20, "item_chance": 0.04, "jackpot_contrib": 5}},
    "legendary": {"name": "👑 Caisse Légendaire", "price": 250,
                  "contents": {"pieces": (50, 225), "ticket_chance": 0.50, "item_chance": 0.10, "jackpot_contrib": 12}},
}

# Objet garanti après ce montant dépensé en caisses sans en trouver
GARANTIE_OBJET = 4000


def tirer_objet():
    """Plus un objet a de valeur, plus il est rare."""
    return random.choices(DROPPABLE_ITEMS, weights=[1 / SPECIAL_ITEMS[o]["value"] for o in DROPPABLE_ITEMS])[0]


def open_box(box_type, user_id, boxes_data):
    """Ouvre une caisse et retourne le contenu"""
    config = BOX_TYPES[box_type]
    rewards = []
    
    pieces = random.randint(*config["contents"]["pieces"])
    rewards.append(("pieces", pieces))
    
    if random.random() < config["contents"]["ticket_chance"]:
        ticket_type = random.choice(list(TICKET_TYPES.keys()))
        rewards.append(("ticket", ticket_type))
    
    if random.random() < config["contents"]["item_chance"]:
        rewards.append(("item", tirer_objet()))
    
    if random.random() < 0.01:
        jackpot = boxes_data.get("jackpot", 0)
        rewards.append(("jackpot", jackpot))
        boxes_data["jackpot"] = 0  # Reset
    else:
        boxes_data["jackpot"] = boxes_data.get("jackpot", 0) + config["contents"]["jackpot_contrib"]
    
    # Garantie : compte les pièces dépensées depuis le dernier objet trouvé
    suivi = boxes_data.setdefault(str(user_id), {"boxes_opened": 0})
    suivi["boxes_opened"] += 1
    suivi["sans_objet"] = suivi.get("sans_objet", 0) + config["price"]
    trouve = any(r[0] == "item" for r in rewards)
    if not trouve and suivi["sans_objet"] >= GARANTIE_OBJET:
        rewards.append(("item", tirer_objet()))
        trouve = True
    if trouve:
        suivi["sans_objet"] = 0
    
    return rewards

class BoxOpenView(discord.ui.View):
    def __init__(self, box_type, rewards, user_id):
        super().__init__(timeout=60)
        self.box_type = box_type
        self.rewards = rewards
        self.user_id = str(user_id)
        self.revealed = False
    
    @discord.ui.button(label="🎁 Ouvrir la caisse", style=discord.ButtonStyle.success)
    async def open_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if str(interaction.user.id) != self.user_id:
            await interaction.response.send_message("❌ Ce n'est pas votre caisse !", ephemeral=True)
            return
        
        if self.revealed:
            await interaction.response.send_message("❌ Caisse déjà ouverte !", ephemeral=True)
            return
        
        self.revealed = True
        
        config = BOX_TYPES[self.box_type]
        
        embed = discord.Embed(
            title=f"🎉 {config['name']} - Ouverte !",
            description="**Récompenses obtenues :**",
            color=discord.Color.gold()
        )
        
        for reward_type, value in self.rewards:
            if reward_type == "pieces":
                embed.add_field(name="💰 Pièces", value=f"+{value} pièces", inline=False)
            elif reward_type == "ticket":
                ticket_name = TICKET_TYPES[value]["name"]
                embed.add_field(name="🎫 Ticket Gratuit", value=ticket_name, inline=False)
            elif reward_type == "item":
                item_info = SPECIAL_ITEMS[value]
                embed.add_field(name="✨ Item Spécial", value=f"{value}\n*{item_info['description']}*", inline=False)
            elif reward_type == "jackpot":
                embed.add_field(name="💥 JACKPOT !!!", value=f"🎰 **{value} PIÈCES** 🎰", inline=False)
        
        button.disabled = True
        await interaction.response.edit_message(embed=embed, view=self)

# ========== COMMANDES ==========

async def setup_addictive_systems(bot, users_data, save_users_callback):
    
    scratch_data = load_data(SCRATCH_FILE, {"streak": {}})
    boxes_data = load_data(BOXES_FILE, {"jackpot": 0})
    
    def save_scratch():
        save_data(SCRATCH_FILE, scratch_data)
    
    def save_boxes():
        save_data(BOXES_FILE, boxes_data)
    
    def verser(user_id, rewards):
        """Verse le contenu d'une caisse et retourne la liste des lignes à afficher."""
        lignes = []
        for reward_type, value in rewards:
            if reward_type in ("pieces", "jackpot"):
                users_data[user_id]["pieces"] += value
                lignes.append(f"{'💰' if reward_type == 'pieces' else '💥 Jackpot :'} {value} pièces")
            elif reward_type == "ticket":
                users_data[user_id].setdefault("free_tickets", []).append(value)
                lignes.append(f"🎫 Ticket gratuit {TICKET_TYPES[value]['name']}")
            elif reward_type == "item":
                items_system.add_item(items_system.items_inventory, user_id, value)
                items_system.save_items()
                lignes.append(f"✨ {value}")
        core.save_users(user_id)
        return lignes
    
    # ========== TICKETS ==========
    
    tickets_group = app_commands.Group(name="tickets", description="Tickets à gratter")
    bot.tree.add_command(tickets_group)

    @tickets_group.command(name="acheter", description="Acheter un ticket à gratter (vos tickets gratuits sont utilisés en premier)")
    @app_commands.describe(type="Type de ticket")
    @app_commands.choices(type=[
        app_commands.Choice(name="💎 Triple Match (10 pièces)", value="triple_match"),
        app_commands.Choice(name="🍀 Lucky 7 (25 pièces)", value="lucky_7"),
        app_commands.Choice(name="💰 Jackpot (50 pièces)", value="jackpot"),
        app_commands.Choice(name="👑 Royal Scratch (100 pièces)", value="royal"),
        app_commands.Choice(name="🎁 Mystery Box (5 pièces)", value="mystery")
    ])
    async def ticket_buy(interaction: discord.Interaction, type: str):
        user_id = str(interaction.user.id)
        config = TICKET_TYPES[type]
        
        reduction = get_time_bonus(get_time_period()[0])["ticket_discount"]
        prix = math.ceil(config["price"] * reduction)
        gratuits = users_data[user_id].get("free_tickets", [])
        cadeau = type in gratuits
        
        if not cadeau and users_data[user_id]["pieces"] < prix:
            await interaction.response.send_message(
                f"❌ Vous n'avez pas assez de pièces ! Il vous faut {prix} pièces.",
                ephemeral=True
            )
            return
        
        # Le compteur est propre à chaque type : sinon 4 tickets à 5 pièces offriraient un Royal
        offert = False
        if cadeau:
            gratuits.remove(type)
        else:
            serie = scratch_data.setdefault("series", {}).setdefault(user_id, {})
            serie[type] = serie.get(type, 0) + 1
            offert = serie[type] >= 5
            if offert:
                serie[type] = 0
            else:
                users_data[user_id]["pieces"] -= prix
                progression.progresser(user_id, "depenses", prix)
            save_scratch()
        core.save_users(user_id)
        
        ticket = generate_ticket(type)
        progression.progresser(user_id, "tickets")
        
        view = ScratchView(ticket, interaction.user.id, users_data, save_users_callback)
        embed = view.create_ticket_embed()
        embed.add_field(name="Description", value=config["description"], inline=False)
        
        if cadeau:
            embed.add_field(name="🎁 Ticket gratuit", value=f"Il vous en reste {gratuits.count(type)} de ce type.", inline=False)
        elif offert:
            embed.add_field(name="🎉 5e ticket offert !", value="Un ticket sur cinq du même type est **gratuit**.", inline=False)
        elif reduction < 1:
            embed.add_field(name="🏷️ Réduction", value=f"Payé {prix} pièces au lieu de {config['price']}.", inline=False)
        
        await interaction.response.send_message(embed=embed, view=view)
    
    @tickets_group.command(name="voir", description="Voir les tickets disponibles et leurs descriptions")
    async def tickets_list(interaction: discord.Interaction):
        embed = discord.Embed(
            title="🎫 Tickets à gratter disponibles",
            description="Choisissez un ticket avec `/tickets acheter`.",
            color=discord.Color.blue()
        )
        
        for ticket_id, config in TICKET_TYPES.items():
            embed.add_field(
                name=f"{config['name']} - {config['price']} pièces",
                value=f"{config['description']}\nGrille {config['grid'][0]}x{config['grid'][1]}",
                inline=False
            )
        
        embed.add_field(
            name="🔥 Série",
            value="Un ticket sur cinq du même type est **gratuit** !",
            inline=False
        )
        gratuits = users_data[str(interaction.user.id)].get("free_tickets", [])
        if gratuits:
            embed.add_field(
                name="🎁 Vos tickets gratuits",
                value="\n".join(f"{TICKET_TYPES[t]['name']} x{gratuits.count(t)}" for t in sorted(set(gratuits))),
                inline=False
            )
        
        await interaction.response.send_message(embed=embed)
    
    # ========== LOOT BOXES ==========
    
    caisses_group = app_commands.Group(name="caisses", description="Caisses et récompenses")
    bot.tree.add_command(caisses_group)

    @caisses_group.command(name="acheter", description="Acheter une caisse")
    @app_commands.describe(type="Type de caisse")
    @app_commands.choices(type=[
        app_commands.Choice(name="📦 Caisse Bronze (20 pièces)", value="bronze"),
        app_commands.Choice(name="🎁 Caisse Argent (50 pièces)", value="silver"),
        app_commands.Choice(name="💎 Caisse Or (100 pièces)", value="gold"),
        app_commands.Choice(name="👑 Caisse Légendaire (250 pièces)", value="legendary")
    ])
    async def box_buy(interaction: discord.Interaction, type: str):
        user_id = str(interaction.user.id)
        config = BOX_TYPES[type]
        
        if users_data[user_id]["pieces"] < config["price"]:
            await interaction.response.send_message(
                f"❌ Vous n'avez pas assez de pièces ! Il vous faut {config['price']} pièces.",
                ephemeral=True
            )
            return
        
        users_data[user_id]["pieces"] -= config["price"]
        save_users_callback()
        
        rewards = open_box(type, interaction.user.id, boxes_data)
        save_boxes()
        
        verser(user_id, rewards)
        progression.progresser(user_id, "caisses")
        progression.progresser(user_id, "depenses", config["price"])
        
        view = BoxOpenView(type, rewards, interaction.user.id)
        
        embed = discord.Embed(
            title=f"🎁 {config['name']}",
            description=(
                f"Prix : **{config['price']} pièces**\n"
                "Clique sur le bouton pour ouvrir votre caisse !"
            ),
            color=discord.Color.blue()
        )
        embed.add_field(
            name="Contenu possible",
            value=(
                f"💰 {config['contents']['pieces'][0]}-{config['contents']['pieces'][1]} pièces\n"
                f"🎫 {int(config['contents']['ticket_chance'] * 100)}% ticket\n"
                f"✨ {int(config['contents']['item_chance'] * 100)}% item\n"
                "🎰 1% jackpot"
            ),
            inline=False
        )
        
        await interaction.response.send_message(embed=embed, view=view)
    
    @caisses_group.command(name="voir", description="Voir les caisses disponibles et leurs contenus")
    async def boxes_list(interaction: discord.Interaction):
        embed = discord.Embed(
            title="📦 Caisses disponibles",
            description="Choisis une caisse avec `/caisses acheter`.\n\n**Contenu possible :** pièces, tickets gratuits, objets spéciaux et jackpot progressif.",
            color=discord.Color.purple()
        )
        
        for box_id, config in BOX_TYPES.items():
            coins_range = config["contents"]["pieces"]
            embed.add_field(
                name=f"{config['name']} - {config['price']} pièces",
                value=f"💰 {coins_range[0]}-{coins_range[1]} pièces\n🎫 {int(config['contents']['ticket_chance']*100)}% ticket\n✨ {int(config['contents']['item_chance']*100)}% item",
                inline=True
            )
        
        jackpot = boxes_data.get("jackpot", 0)
        embed.add_field(
            name="🎰 Jackpot Progressif",
            value=f"**{jackpot} pièces** (1% chance de gagner)",
            inline=False
        )
        
        user_id_str = str(interaction.user.id)
        if user_id_str in boxes_data:
            sans_objet = boxes_data[user_id_str].get("sans_objet", 0)
            embed.add_field(
                name="🍀 Objet garanti",
                value=f"{sans_objet}/{GARANTIE_OBJET} pièces dépensées sans trouver d'objet",
                inline=False
            )
        
        await interaction.response.send_message(embed=embed)
    
    # ========== MISSIONS ==========
    
    def reclamer(user_id, portee, mission):
        """Verse la récompense d'une mission terminée et retourne les lignes à afficher."""
        donnees = progression.get_missions(user_id)
        donnees[f"{portee}_claimed"].append(mission["id"])
        progression.save_missions(user_id)
        
        reward = mission["reward"]
        rewards = []
        if "pieces" in reward:
            rewards.append(("pieces", reward["pieces"]))
        if "ticket" in reward:
            rewards.append(("ticket", reward["ticket"]))
        if "item" in reward:
            rewards.append(("item", tirer_objet() if reward["item"] == "random" else reward["item"]))
        if "box" in reward:
            rewards += open_box(reward["box"], user_id, boxes_data)
            save_boxes()
        if portee == "daily" and mission["id"] == progression.defi_du_jour(user_id)["id"]:
            rewards.append(("pieces", progression.BONUS_DEFI_DU_JOUR))
        
        users_data[user_id]["missions_terminees"] += 1
        return [f"**{mission['name']}**"] + verser(user_id, rewards)
    
    def texte_missions(user_id, portee):
        donnees = progression.get_missions(user_id)
        lignes = []
        for mission in progression.MISSIONS[portee]:
            progress = donnees[portee].get(mission["id"], 0)
            if mission["id"] in donnees[f"{portee}_claimed"]:
                status = "✅"
            elif progress >= mission["target"]:
                status = "🎁"
            else:
                status = f"`{progress}/{mission['target']}`"
            lignes.append(f"{status} **{mission['name']}** — {mission['description']}")
        return "\n".join(lignes)
    
    def embed_missions(user_id):
        embed = discord.Embed(title="📋 Missions", color=discord.Color.green())
        defi = progression.defi_du_jour(user_id)
        embed.add_field(
            name="⭐ Défi du jour",
            value=f"**{defi['name']}** — {defi['description']}\n+{progression.BONUS_DEFI_DU_JOUR} pièces en plus de la récompense normale",
            inline=False
        )
        embed.add_field(name="🌅 Quotidiennes (remises à zéro à minuit)", value=texte_missions(user_id, "daily"), inline=False)
        embed.add_field(name="📅 Hebdomadaires (remises à zéro le lundi)", value=texte_missions(user_id, "weekly"), inline=False)
        return embed
    
    class MissionsView(discord.ui.View):
        def __init__(self, user_id):
            super().__init__(timeout=180)
            self.user_id = user_id
            self.recuperer.disabled = not progression.missions_a_recuperer(user_id)
        
        @discord.ui.button(label="Tout récupérer", style=discord.ButtonStyle.success, emoji="🎁")
        async def recuperer(self, interaction: discord.Interaction, button: discord.ui.Button):
            if str(interaction.user.id) != self.user_id:
                await interaction.response.send_message("❌ Ce ne sont pas vos missions ! Utilisez `/missions`.", ephemeral=True)
                return
            lignes = []
            for portee, mission in progression.missions_a_recuperer(self.user_id):
                lignes += reclamer(self.user_id, portee, mission)
            embed = embed_missions(self.user_id)
            if lignes:
                embed.add_field(name="🎉 Récompenses obtenues", value="\n".join(lignes)[:1024], inline=False)
            button.disabled = True
            await interaction.response.edit_message(embed=embed, view=self)
    
    @bot.tree.command(name="missions", description="Voir votre défi du jour et vos missions, et récupérer les récompenses")
    async def missions_cmd(interaction: discord.Interaction):
        user_id = str(interaction.user.id)
        await interaction.response.send_message(embed=embed_missions(user_id), view=MissionsView(user_id))
