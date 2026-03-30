import os
import json
import logging
import re
from datetime import datetime, timezone

import discord
from discord.ext import commands
from dotenv import load_dotenv

# ================= CONFIG =================
load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")

BADGE_CHANNEL_ID = 1487216320658407444
LOG_CHANNEL_ID = 1487216516834398419
START_BADGE_NUMBER = 1100
DATA_FILE = "badge_tracker_data.json"
REMOVE_ALL_ROLE_ID = 1030862622377115729

logging.basicConfig(level=logging.INFO)

# ================= BOT SETUP =================
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True

bot = commands.Bot(command_prefix="!", intents=intents)

# ================= DATA =================
def load_data():
    if not os.path.exists(DATA_FILE):
        return {"next_badge": START_BADGE_NUMBER, "tracker_message_id": None, "assignments": {}}
    with open(DATA_FILE, "r") as f:
        return json.load(f)

def save_data():
    with open(DATA_FILE, "w") as f:
        json.dump(badge_data, f, indent=2)

badge_data = load_data()

# ================= HELPERS =================
def now():
    return datetime.now(timezone.utc).isoformat()

def normalize(name):
    return re.sub(r"\s+", " ", name).strip()

def get_next_available_badge():
    assigned = {int(b) for b in badge_data["assignments"].keys()}
    badge = START_BADGE_NUMBER
    while badge in assigned:
        badge += 1
    return badge

def has_remove_all_role(member):
    return any(role.id == REMOVE_ALL_ROLE_ID for role in member.roles)

async def get_channel(cid):
    ch = bot.get_channel(cid)
    if not ch:
        try:
            ch = await bot.fetch_channel(cid)
        except:
            return None
    return ch

# ================= LOGS =================
async def send_log(title, color, fields):
    log = await get_channel(LOG_CHANNEL_ID)
    if not log:
        return

    embed = discord.Embed(
        title=title,
        color=color,
        timestamp=datetime.now(timezone.utc)
    )

    for name, value in fields:
        embed.add_field(name=name, value=value, inline=True)

    embed.set_footer(text="Badge Tracker System")
    await log.send(embed=embed)

# ================= CORE =================
async def update_tracker():
    channel = await get_channel(BADGE_CHANNEL_ID)
    if not channel:
        return

    badge_data["next_badge"] = get_next_available_badge()
    save_data()

    if badge_data["tracker_message_id"]:
        try:
            old = await channel.fetch_message(badge_data["tracker_message_id"])
            await old.delete()
        except:
            pass

    embed = discord.Embed(title="Badge Tracker")
    embed.description = f"Next available badge: **#{badge_data['next_badge']}**"

    assigned = sorted((int(b), v["name"]) for b, v in badge_data["assignments"].items())

    if assigned:
        text = "\n".join([f"**#{b}** — {n}" for b, n in assigned[:40]])
    else:
        text = "No badges assigned."

    embed.add_field(name="Assigned Badges", value=text, inline=False)

    msg = await channel.send(embed=embed, view=TrackerView())
    badge_data["tracker_message_id"] = msg.id
    save_data()

async def assign_badge(interaction, name):
    badge = get_next_available_badge()

    badge_data["assignments"][str(badge)] = {
        "name": name,
        "by": interaction.user.name,
        "time": now()
    }

    save_data()
    await update_tracker()

    await interaction.response.send_message(f"Assigned #{badge} to {name}", ephemeral=True)

    await send_log(
        "Badge Assigned",
        discord.Color.green(),
        [
            ("Badge", f"#{badge}"),
            ("Assigned To", name),
            ("By", interaction.user.mention)
        ]
    )

async def remove_badge(interaction, badge_number):
    key = str(badge_number)

    if key not in badge_data["assignments"]:
        await interaction.response.send_message("Not assigned.", ephemeral=True)
        return

    name = badge_data["assignments"][key]["name"]
    del badge_data["assignments"][key]

    save_data()
    await update_tracker()

    await interaction.response.send_message(f"Removed #{badge_number}", ephemeral=True)

    await send_log(
        "Badge Removed",
        discord.Color.red(),
        [
            ("Badge", f"#{badge_number}"),
            ("Name", name),
            ("By", interaction.user.mention)
        ]
    )

async def edit_badge(interaction, badge_number, new_name):
    key = str(badge_number)

    if key not in badge_data["assignments"]:
        await interaction.response.send_message("Not assigned.", ephemeral=True)
        return

    old = badge_data["assignments"][key]["name"]
    badge_data["assignments"][key]["name"] = new_name

    save_data()
    await update_tracker()

    await interaction.response.send_message("Updated.", ephemeral=True)

    await send_log(
        "Badge Updated",
        discord.Color.blue(),
        [
            ("Badge", f"#{badge_number}"),
            ("Old", old),
            ("New", new_name),
            ("By", interaction.user.mention)
        ]
    )

async def remove_all(interaction):
    count = len(badge_data["assignments"])
    badge_data["assignments"] = {}
    save_data()

    await update_tracker()

    await interaction.response.send_message("All cleared.", ephemeral=True)

    await send_log(
        "All Badges Cleared",
        discord.Color.dark_red(),
        [
            ("Count", str(count)),
            ("By", interaction.user.mention)
        ]
    )

# ================= MODALS =================
class AssignModal(discord.ui.Modal, title="Assign Badge"):
    name = discord.ui.TextInput(label="Name")

    async def on_submit(self, interaction):
        await assign_badge(interaction, self.name.value)

class RemoveModal(discord.ui.Modal, title="Remove Badge"):
    badge = discord.ui.TextInput(label="Badge Number")

    async def on_submit(self, interaction):
        await remove_badge(interaction, int(self.badge.value))

class EditModal(discord.ui.Modal, title="Edit Name"):
    badge = discord.ui.TextInput(label="Badge Number")
    name = discord.ui.TextInput(label="New Name")

    async def on_submit(self, interaction):
        await edit_badge(interaction, int(self.badge.value), self.name.value)

class ConfirmModal(discord.ui.Modal, title="Confirm Remove All"):
    confirm = discord.ui.TextInput(label="Type CONFIRM")

    async def on_submit(self, interaction):
        if self.confirm.value != "CONFIRM":
            await interaction.response.send_message("Failed.", ephemeral=True)
            return
        await remove_all(interaction)

# ================= VIEW =================
class TrackerView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Assign Next Badge", style=discord.ButtonStyle.success)
    async def assign(self, interaction, button):
        await interaction.response.send_modal(AssignModal())

    @discord.ui.button(label="Remove Badge", style=discord.ButtonStyle.danger)
    async def remove(self, interaction, button):
        await interaction.response.send_modal(RemoveModal())

    @discord.ui.button(label="Edit Assigned Name", style=discord.ButtonStyle.primary)
    async def edit(self, interaction, button):
        await interaction.response.send_modal(EditModal())

    @discord.ui.button(label="Remove All Badges", style=discord.ButtonStyle.danger)
    async def remove_all_btn(self, interaction, button):
        if not has_remove_all_role(interaction.user):
            await interaction.response.send_message("No permission.", ephemeral=True)
            return
        await interaction.response.send_modal(ConfirmModal())

# ================= EVENTS =================
@bot.event
async def on_ready():
    await update_tracker()
    print(f"Logged in as {bot.user}")

# ================= RUN =================
if not TOKEN:
    raise ValueError("Missing DISCORD_TOKEN")

bot.run(TOKEN)
