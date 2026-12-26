import logging
import os
from typing import Iterable

import discord
from discord import app_commands
from discord.ext import commands

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper(), format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("server-builder")
TOKEN = os.getenv("DISCORD_TOKEN")
if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN is missing. Set it in your host's secret environment variables.")

intents = discord.Intents.default()
intents.guilds = True
bot = commands.Bot(command_prefix="!", intents=intents)

TEMPLATES = {
    "community": {
        "categories": [
            ("WELCOME", [("welcome", "text"), ("rules", "text"), ("announcements", "text")]),
            ("COMMUNITY", [("general", "text"), ("introductions", "text"), ("media", "text"), ("Community Voice", "voice")]),
            ("STAFF", [("staff-chat", "text")]),
        ],
        "roles": ["Admin", "Moderator", "Member"],
    },
    "gaming": {
        "categories": [
            ("START HERE", [("welcome", "text"), ("rules", "text"), ("announcements", "text")]),
            ("GAMING", [("general-chat", "text"), ("looking-for-group", "text"), ("clips-and-screenshots", "text"), ("Gaming Voice 1", "voice"), ("Gaming Voice 2", "voice")]),
            ("STAFF", [("staff-chat", "text")]),
        ],
        "roles": ["Admin", "Moderator", "Gamer", "Member"],
    },
    "study": {
        "categories": [
            ("INFORMATION", [("welcome", "text"), ("rules", "text"), ("announcements", "text")]),
            ("STUDY ROOMS", [("general", "text"), ("questions", "text"), ("resources", "text"), ("Study Voice", "voice")]),
            ("STAFF", [("staff-chat", "text")]),
        ],
        "roles": ["Admin", "Moderator", "Student"],
    },
}

ROLE_PERMISSIONS = {
    "Admin": discord.Permissions(manage_guild=True, manage_channels=True, manage_roles=True, manage_messages=True, moderate_members=True, view_audit_log=True),
    "Moderator": discord.Permissions(manage_messages=True, moderate_members=True, kick_members=True, mute_members=True),
}

async def ensure_roles(guild: discord.Guild, role_names: Iterable[str]) -> dict[str, discord.Role]:
    existing = {role.name: role for role in guild.roles}
    result = {}
    for name in role_names:
        role = existing.get(name)
        if role is None:
            role = await guild.create_role(name=name, permissions=ROLE_PERMISSIONS.get(name, discord.Permissions.none()), reason="Server Builder setup")
        result[name] = role
    return result

async def build_template(guild: discord.Guild, template_name: str) -> tuple[int, int]:
    template = TEMPLATES[template_name]
    roles = await ensure_roles(guild, template["roles"])
    everyone = guild.default_role
    created_channels = 0
    created_categories = 0
    for category_name, channels in template["categories"]:
        category = discord.utils.get(guild.categories, name=category_name)
        if category is None:
            category = await guild.create_category(category_name, reason=f"Server Builder: {template_name} template")
            created_categories += 1
        staff_overwrites = {everyone: discord.PermissionOverwrite(view_channel=False)}
        if "Admin" in roles:
            staff_overwrites[roles["Admin"]] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_messages=True, manage_channels=True)
        if "Moderator" in roles:
            staff_overwrites[roles["Moderator"]] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_messages=True)
        for channel_name, channel_type in channels:
            if channel_type == "text":
                if discord.utils.get(category.text_channels, name=channel_name) is None:
                    await guild.create_text_channel(channel_name, category=category, overwrites=staff_overwrites if channel_name == "staff-chat" else None, reason=f"Server Builder: {template_name} template")
                    created_channels += 1
            elif discord.utils.get(category.voice_channels, name=channel_name) is None:
                await guild.create_voice_channel(channel_name, category=category, reason=f"Server Builder: {template_name} template")
                created_channels += 1
    return created_categories, created_channels

@bot.event
async def on_ready():
    try:
        synced = await bot.tree.sync()
        log.info("Logged in as %s; synced %d application commands.", bot.user, len(synced))
    except discord.HTTPException:
        log.exception("Could not sync application commands.")

@bot.tree.command(name="setup", description="Create a starter server layout from a template.")
@app_commands.describe(template="Choose the layout to create")
@app_commands.choices(template=[
    app_commands.Choice(name="Community", value="community"),
    app_commands.Choice(name="Gaming", value="gaming"),
    app_commands.Choice(name="Study", value="study"),
])
@app_commands.checks.has_permissions(manage_guild=True)
@app_commands.checks.bot_has_permissions(manage_channels=True, manage_roles=True)
async def setup(interaction: discord.Interaction, template: app_commands.Choice[str]):
    if interaction.guild is None:
        await interaction.response.send_message("This command only works inside a server.", ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True, thinking=True)
    try:
        categories, channels = await build_template(interaction.guild, template.value)
        await interaction.followup.send(f"**{template.name} layout complete.** Created {categories} categories and {channels} channels. Existing matching categories/channels were kept.", ephemeral=True)
    except discord.Forbidden:
        await interaction.followup.send("Discord denied a change. Move my bot role above the roles it needs to manage and grant Manage Channels and Manage Roles.", ephemeral=True)
    except discord.HTTPException:
        log.exception("Discord API error while setting up %s", interaction.guild.id)
        await interaction.followup.send("Discord returned an API error. Check the bot permissions and try again.", ephemeral=True)

@bot.tree.command(name="status", description="Check whether the bot is online.")
async def status(interaction: discord.Interaction):
    await interaction.response.send_message(f"Online. Gateway latency: {round(bot.latency * 1000)} ms.", ephemeral=True)

@bot.tree.command(name="templates", description="Show the available server setup templates.")
async def templates(interaction: discord.Interaction):
    await interaction.response.send_message("**Available templates**\n• community — welcome, rules, announcements, general chat and staff area\n• gaming — gaming chat, LFG, media and voice rooms\n• study — questions, resources and study voice room\n\nA server manager can run /setup to create one.", ephemeral=True)

@setup.error
async def setup_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    if isinstance(error, app_commands.MissingPermissions):
        message = "You need the Manage Server permission to use /setup."
    elif isinstance(error, app_commands.BotMissingPermissions):
        message = "I need Manage Channels and Manage Roles permissions."
    else:
        log.error("Unhandled /setup error: %s", error, exc_info=error)
        message = "The setup command failed. Check the bot logs."
    if interaction.response.is_done():
        await interaction.followup.send(message, ephemeral=True)
    else:
        await interaction.response.send_message(message, ephemeral=True)

if __name__ == "__main__":
    bot.run(TOKEN, log_handler=None)
