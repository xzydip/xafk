import os, re, asyncio, json
import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv
from minecraft_adapter import MinecraftAdapter

load_dotenv()
TOKEN=os.getenv("DISCORD_TOKEN","").strip()
OWNER_IDS={int(x.strip()) for x in os.getenv("OWNER_IDS","").split(",") if x.strip()}
ADMIN_FILE="admins.json"
with open("config.json",encoding="utf-8") as f: CONFIG=json.load(f)

def load_admins():
    try:
        with open(ADMIN_FILE,encoding="utf-8") as f: return {int(x) for x in json.load(f).get("admin_ids",[])}
    except (FileNotFoundError,json.JSONDecodeError,TypeError,ValueError): return set()
ADMIN_IDS=load_admins()|OWNER_IDS

def save_admins():
    with open(ADMIN_FILE,"w",encoding="utf-8") as f: json.dump({"admin_ids":sorted(ADMIN_IDS-OWNER_IDS)},f,indent=2)
def is_admin(i): return i.user.id in ADMIN_IDS or i.user.id in OWNER_IDS
def is_owner(i): return i.user.id in OWNER_IDS
async def require_admin(i):
    if not is_admin(i):
        await i.response.send_message("Only bot admins can use commands.",ephemeral=True); return False
    return True
async def require_owner(i):
    if not is_owner(i):
        await i.response.send_message("Only the configured Owner can manage admins.",ephemeral=True); return False
    return True

intents=discord.Intents.default()
bot=commands.Bot(command_prefix="!",intents=intents)
mc=MinecraftAdapter(CONFIG["bot_names"])

async def start_slot(interaction,number,host,port):
    if not await require_admin(interaction): return
    if not re.fullmatch(r"[A-Za-z0-9.-]{1,253}",host):
        await interaction.response.send_message("Enter a valid server hostname/IP.",ephemeral=True); return
    if not 1<=port<=65535:
        await interaction.response.send_message("Port must be between 1 and 65535.",ephemeral=True); return
    slot=await mc.join(number,host,port)
    await interaction.response.send_message(
        f"**{slot.name}**: {slot.state}\n{slot.detail}\n"
        "The bot will keep retrying if the server is offline or disconnects. Use `/leave` to stop it.",ephemeral=True)

@bot.event
async def on_ready():
    try:
        await mc.start(); print("Minecraft reconnect runtime started")
    except Exception as e: print("Minecraft runtime warning:",e)
    try:
        synced=await bot.tree.sync(); print(f"Logged in as {bot.user}; synced {len(synced)} commands")
    except Exception as e: print("Slash command sync failed:",e)

@bot.tree.command(name="bot",description="Start one of five normal AFK bots; reconnects automatically")
@app_commands.describe(botnum="Choose bot 1 to 5",serverip="Minecraft server IP/domain",port="Server port")
@app_commands.choices(botnum=[app_commands.Choice(name=f"Bot {n}",value=n) for n in (1,2,3,4,5)])
async def normal_bot(interaction:discord.Interaction,botnum:app_commands.Choice[int],serverip:str,port:int=25565):
    await start_slot(interaction,botnum.value,serverip,port)

@bot.tree.command(name="leave",description="Stop a bot and disable its auto-reconnect")
@app_commands.choices(botnum=[app_commands.Choice(name=f"Bot {n}",value=n) for n in (1,2,3,4,5)])
async def leave(interaction:discord.Interaction,botnum:app_commands.Choice[int]):
    if not await require_admin(interaction): return
    slot=await mc.leave(botnum.value)
    await interaction.response.send_message(f"**{slot.name}**: {slot.state}\n{slot.detail}",ephemeral=True)

@bot.tree.command(name="status",description="Show live status of all five AFK bots")
async def status(interaction:discord.Interaction):
    if not await require_admin(interaction): return
    await mc.refresh_status()
    lines=[f"**{s.name}** — {s.state}\n{s.detail}" for s in mc.status()]
    await interaction.response.send_message("\n\n".join(lines),ephemeral=True)

@bot.tree.command(name="leaveall",description="Stop all five bots and disable reconnect")
async def leaveall(interaction:discord.Interaction):
    if not await require_admin(interaction): return
    await mc.leave_all()
    await interaction.response.send_message("All five bots stopped; auto-reconnect disabled.",ephemeral=True)

@bot.tree.command(name="cmds",description="Show available bot commands")
async def cmds(interaction:discord.Interaction):
    if not await require_admin(interaction): return
    await interaction.response.send_message(
        "**XZY AFK commands (Admin only)**\n"
        "`/bot botnum serverip port` — start any normal AFK bot 1–5\n"
        "`/leave botnum` — stop a bot and its reconnect loop\n"
        "`/leaveall` — stop all five bots\n"
        "`/status` — show all bot states\n"
        "`/cmds` — this help\n"
        "`/admin add user`, `/admin remove user`, `/admin list` — Owner-only admin management\n\n"
        "Bots move continuously and automatically retry connection after server downtime, kicks or network drops.",ephemeral=True)

admin_group=app_commands.Group(name="admin",description="Manage bot admins (Owner only)")
@admin_group.command(name="add",description="Add a user as bot admin")
async def admin_add(interaction:discord.Interaction,user:discord.User):
    if not await require_owner(interaction): return
    if user.bot:
        await interaction.response.send_message("Bots cannot be admins.",ephemeral=True); return
    if user.id in ADMIN_IDS:
        await interaction.response.send_message(f"{user.mention} is already an admin.",ephemeral=True); return
    ADMIN_IDS.add(user.id); save_admins()
    await interaction.response.send_message(f"Added {user.mention} as admin.",ephemeral=True)
@admin_group.command(name="remove",description="Remove a bot admin")
async def admin_remove(interaction:discord.Interaction,user:discord.User):
    if not await require_owner(interaction): return
    if user.id in OWNER_IDS:
        await interaction.response.send_message("Configured Owner cannot be removed.",ephemeral=True); return
    if user.id not in ADMIN_IDS:
        await interaction.response.send_message(f"{user.mention} is not an admin.",ephemeral=True); return
    ADMIN_IDS.discard(user.id); save_admins()
    await interaction.response.send_message(f"Removed {user.mention} from admins.",ephemeral=True)
@admin_group.command(name="list",description="List all bot admins")
async def admin_list(interaction:discord.Interaction):
    if not await require_owner(interaction): return
    entries=[f"<@{uid}>"+(" (Owner)" if uid in OWNER_IDS else "") for uid in sorted(ADMIN_IDS)]
    await interaction.response.send_message("**Bot Admins**\n"+("\n".join(entries) if entries else "No admins configured."),ephemeral=True)
bot.tree.add_command(admin_group)

if __name__=="__main__":
    if not TOKEN or not OWNER_IDS: raise SystemExit("Set DISCORD_TOKEN and OWNER_IDS in .env first.")
    bot.run(TOKEN)
