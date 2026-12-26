import logging
import os
import re
from dataclasses import dataclass, field

import discord
from discord import app_commands
from discord.ext import commands

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("server-builder")
TOKEN = os.getenv("DISCORD_TOKEN")
if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN is missing. Set it in your host's secret environment variables.")

intents = discord.Intents.default()
intents.guilds = True
bot = commands.Bot(command_prefix="!", intents=intents)

STYLE_LAYOUTS = {
    "gaming": [
        ("📌・START HERE", ["welcome", "rules", "announcements"]),
        ("🎮・GAMING", ["general-chat", "looking-for-group", "clips-and-media"]),
        ("🔊・VOICE", ["Gaming Voice 1", "Gaming Voice 2"]),
        ("🛡️・STAFF", ["staff-chat"]),
    ],
    "community": [
        ("📌・WELCOME", ["welcome", "rules", "announcements", "introductions"]),
        ("💬・COMMUNITY", ["general", "questions", "media", "suggestions"]),
        ("🔊・VOICE", ["Lounge", "Community Voice"]),
        ("🛡️・STAFF", ["staff-chat", "mod-log"]),
    ],
    "anime": [
        ("🌸・WELCOME", ["welcome", "rules", "announcements"]),
        ("🍡・FANDOM", ["general", "anime-chat", "manga-chat", "fan-art"]),
        ("🎧・VOICE", ["Watch Party", "Chill Room"]),
        ("🛡️・STAFF", ["staff-chat"]),
    ],
    "roleplay": [
        ("📜・INFORMATION", ["welcome", "rules", "announcements", "character-info"]),
        ("🏙️・THE WORLD", ["general-rp", "off-topic", "story-ideas"]),
        ("🎭・SCENES", ["scene-planning", "looking-for-roleplay"]),
        ("🔊・VOICE", ["Roleplay Voice"]),
        ("🛡️・STAFF", ["staff-chat"]),
    ],
    "business": [
        ("📌・INFORMATION", ["welcome", "rules", "announcements"]),
        ("🏢・WORKSPACE", ["general", "projects", "resources", "questions"]),
        ("🔊・MEETINGS", ["Meeting Room"]),
        ("🛡️・TEAM", ["team-chat", "staff-chat"]),
    ],
    "study": [
        ("📚・STUDY HUB", ["welcome", "rules", "announcements", "resources"]),
        ("✏️・LEARNING", ["general", "questions", "homework-help", "study-groups"]),
        ("🔊・STUDY ROOMS", ["Quiet Room", "Group Study"]),
        ("🛡️・STAFF", ["staff-chat"]),
    ],
    "custom": [
        ("📌・WELCOME", ["welcome", "rules", "announcements"]),
        ("💬・GENERAL", ["general", "chat", "media"]),
        ("🔊・VOICE", ["Lounge"]),
        ("🛡️・STAFF", ["staff-chat"]),
    ],
}

STYLE_CHOICES = [
    ("Gaming", "gaming"), ("Community", "community"), ("Anime", "anime"),
    ("Roleplay / RP", "roleplay"), ("Business", "business"),
    ("School / Study", "study"), ("Custom starter", "custom"),
]


def clean_role_names(raw: str) -> list[str]:
    names = []
    for item in raw.split(","):
        name = item.strip()[:90]
        if name and name.lower() not in {n.lower() for n in names}:
            names.append(name)
    return names[:15]


def parse_color(raw: str) -> discord.Colour:
    value = raw.strip().replace("#", "")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", value):
        raise ValueError("Color must be a six-digit HEX value, for example #5865F2.")
    return discord.Colour(int(value, 16))


@dataclass
class SetupConfig:
    style: str = "community"
    server_name: str = ""
    role_names: list[str] = field(default_factory=lambda: ["Admin", "Moderator", "Member"])
    color_hex: str = "#5865F2"


class ServerNameModal(discord.ui.Modal, title="Server identity"):
    server_name = discord.ui.TextInput(label="Server name", placeholder="My awesome community", max_length=100, required=True)

    def __init__(self, wizard):
        super().__init__()
        self.wizard = wizard

    async def on_submit(self, interaction: discord.Interaction):
        self.wizard.config.server_name = str(self.server_name).strip()
        await self.wizard.refresh(interaction, "Server name saved. Note: Discord does not let bots rename the server unless the bot has Manage Server permission.")


class RolesModal(discord.ui.Modal, title="Custom roles"):
    roles = discord.ui.TextInput(
        label="Role names, separated by commas",
        placeholder="Admin, Moderator, VIP, Member, Artist",
        default="Admin, Moderator, Member",
        max_length=400,
        required=True,
    )

    def __init__(self, wizard):
        super().__init__()
        self.wizard = wizard

    async def on_submit(self, interaction: discord.Interaction):
        names = clean_role_names(str(self.roles))
        if not names:
            await interaction.response.send_message("Enter at least one role name.", ephemeral=True)
            return
        self.wizard.config.role_names = names
        await self.wizard.refresh(interaction, "Your role list has been saved.")


class ColorModal(discord.ui.Modal, title="Theme color"):
    color = discord.ui.TextInput(label="HEX color", placeholder="#5865F2", default="#5865F2", max_length=7, required=True)

    def __init__(self, wizard):
        super().__init__()
        self.wizard = wizard

    async def on_submit(self, interaction: discord.Interaction):
        try:
            parse_color(str(self.color))
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
            return
        self.wizard.config.color_hex = str(self.color).strip()
        await self.wizard.refresh(interaction, "Theme color saved.")


class StyleSelect(discord.ui.Select):
    def __init__(self, wizard):
        options = [discord.SelectOption(label=label, value=value, default=value == wizard.config.style) for label, value in STYLE_CHOICES]
        super().__init__(placeholder="Choose your server style", min_values=1, max_values=1, options=options, row=0)
        self.wizard = wizard

    async def callback(self, interaction: discord.Interaction):
        self.wizard.config.style = self.values[0]
        await self.wizard.refresh(interaction, "Style selected.")


class SetupWizard(discord.ui.View):
    def __init__(self, owner_id: int, guild_id: int):
        super().__init__(timeout=600)
        self.owner_id = owner_id
        self.guild_id = guild_id
        self.config = SetupConfig()
        self.add_item(StyleSelect(self))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("This setup belongs to the person who started it. Run /start to create your own.", ephemeral=True)
            return False
        if interaction.guild_id != self.guild_id:
            await interaction.response.send_message("This setup can only be used in its original server.", ephemeral=True)
            return False
        return True

    def summary(self) -> str:
        name = self.config.server_name or "(not set — server name stays unchanged)"
        roles = ", ".join(self.config.role_names)
        return (
            "**Your server setup**\\n"
            f"• Style: **{self.config.style.title()}**\\n"
            f"• Server name: **{discord.utils.escape_markdown(name)}**\\n"
            f"• Roles: {discord.utils.escape_markdown(roles)}\\n"
            f"• Theme color: **{self.config.color_hex}**\\n\\n"
            "Choose a style, edit the name, roles and color, then press **Build server**. "
            "The bot creates missing categories, channels and roles; it does not delete existing content."
        )

    async def refresh(self, interaction: discord.Interaction, note: str = ""):
        await interaction.response.edit_message(content=(note + "\\n\\n" if note else "") + self.summary(), view=self)

    @discord.ui.button(label="Set server name", style=discord.ButtonStyle.secondary, emoji="✏️", row=1)
    async def name_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(ServerNameModal(self))

    @discord.ui.button(label="Customize roles", style=discord.ButtonStyle.secondary, emoji="🎭", row=1)
    async def roles_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(RolesModal(self))

    @discord.ui.button(label="Theme color", style=discord.ButtonStyle.secondary, emoji="🎨", row=1)
    async def color_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(ColorModal(self))

    @discord.ui.button(label="Build server", style=discord.ButtonStyle.success, emoji="🚀", row=2)
    async def build_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        if guild is None or guild.id != self.guild_id:
            await interaction.response.send_message("This setup is no longer in its original server.", ephemeral=True)
            return
        if not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message("You need Manage Server permission to build the layout.", ephemeral=True)
            return
        me = guild.me
        if me is None or not me.guild_permissions.manage_channels or not me.guild_permissions.manage_roles:
            await interaction.response.send_message("I need Manage Channels and Manage Roles permissions. Check my role position too.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            result = await apply_setup(guild, self.config)
            self.stop()
            for child in self.children:
                child.disabled = True
            await interaction.edit_original_response(content="Setup complete.\\n" + result, view=self)
        except discord.Forbidden:
            await interaction.followup.send("Discord denied a change. Check Manage Channels / Manage Roles and move my bot role above roles it must manage.", ephemeral=True)
        except discord.HTTPException:
            log.exception("Discord API error during setup in guild %s", guild.id)
            await interaction.followup.send("Discord returned an API error. Check the bot logs and try again.", ephemeral=True)

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.danger, emoji="✖️", row=2)
    async def cancel_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.stop()
        await interaction.response.edit_message(content="Setup cancelled. Nothing was changed.", view=None)


async def apply_setup(guild: discord.Guild, config: SetupConfig) -> str:
    color = parse_color(config.color_hex)
    existing_roles = {role.name.lower(): role for role in guild.roles}
    made_roles = 0
    role_map = {}
    for name in config.role_names:
        role = existing_roles.get(name.lower())
        if role is None:
            permissions = discord.Permissions.none()
            if name.lower() == "admin":
                permissions = discord.Permissions(manage_guild=True, manage_channels=True, manage_roles=True, manage_messages=True, moderate_members=True, view_audit_log=True)
            elif name.lower() in {"moderator", "mod"}:
                permissions = discord.Permissions(manage_messages=True, moderate_members=True)
            role = await guild.create_role(name=name, colour=color, permissions=permissions, reason="Interactive Server Builder setup")
            made_roles += 1
        role_map[name.lower()] = role

    made_categories = 0
    made_channels = 0
    everyone = guild.default_role
    staff_role = role_map.get("admin") or role_map.get("moderator") or role_map.get("mod")
    for category_name, channel_names in STYLE_LAYOUTS[config.style]:
        category = discord.utils.get(guild.categories, name=category_name)
        if category is None:
            category = await guild.create_category(category_name, reason=f"Server Builder style: {config.style}")
            made_categories += 1
        for channel_name in channel_names:
            is_voice = channel_name in {"Gaming Voice 1", "Gaming Voice 2", "Community Voice", "Lounge", "Watch Party", "Chill Room", "Roleplay Voice", "Meeting Room", "Quiet Room", "Group Study"}
            if is_voice:
                exists = discord.utils.get(category.voice_channels, name=channel_name)
            else:
                exists = discord.utils.get(category.text_channels, name=channel_name)
            if exists is not None:
                continue
            overwrites = None
            if channel_name in {"staff-chat", "mod-log", "team-chat"} and staff_role is not None:
                overwrites = {
                    everyone: discord.PermissionOverwrite(view_channel=False),
                    staff_role: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
                }
            if is_voice:
                await guild.create_voice_channel(channel_name, category=category, reason="Interactive Server Builder setup")
            else:
                await guild.create_text_channel(channel_name, category=category, overwrites=overwrites, reason="Interactive Server Builder setup")
            made_channels += 1

    renamed = False
    if config.server_name and config.server_name != guild.name and guild.me and guild.me.guild_permissions.manage_guild:
        await guild.edit(name=config.server_name, reason="Interactive Server Builder setup")
        renamed = True

    return (
        f"Style: **{config.style.title()}**\\n"
        f"Created **{made_categories}** categories, **{made_channels}** channels and **{made_roles}** roles.\\n"
        f"Server renamed: **{'Yes' if renamed else 'No'}**. "
        "Existing matching channels and roles were kept. No existing channels or roles were deleted."
    )


@bot.event
async def on_ready():
    try:
        synced = await bot.tree.sync()
        log.info("Logged in as %s; synced %d application commands.", bot.user, len(synced))
    except discord.HTTPException:
        log.exception("Could not sync application commands.")


@bot.tree.command(name="start", description="Start your interactive custom server setup.")
@app_commands.checks.has_permissions(manage_guild=True)
async def start(interaction: discord.Interaction):
    if interaction.guild is None:
        await interaction.response.send_message("Run /start inside the server you want to customize.", ephemeral=True)
        return
    view = SetupWizard(interaction.user.id, interaction.guild.id)
    await interaction.response.send_message(
        "Welcome to Server Builder! Customize your server below. You have 10 minutes to complete this wizard.\\n\\n" + view.summary(),
        view=view,
        ephemeral=True,
    )


@bot.tree.command(name="status", description="Check whether the bot is online.")
async def status(interaction: discord.Interaction):
    await interaction.response.send_message(f"Online. Gateway latency: {round(bot.latency * 1000)} ms.", ephemeral=True)


@bot.tree.command(name="templates", description="Show available server styles.")
async def templates(interaction: discord.Interaction):
    await interaction.response.send_message("Available styles: Gaming, Community, Anime, Roleplay, Business, School/Study, and Custom starter. Run /start to customize one.", ephemeral=True)


@start.error
async def start_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    if isinstance(error, app_commands.MissingPermissions):
        message = "You need the Manage Server permission to use /start."
    else:
        log.error("Unhandled /start error: %s", error, exc_info=error)
        message = "The setup wizard could not start. Check the bot logs."
    if interaction.response.is_done():
        await interaction.followup.send(message, ephemeral=True)
    else:
        await interaction.response.send_message(message, ephemeral=True)


if __name__ == "__main__":
    bot.run(TOKEN, log_handler=None)
