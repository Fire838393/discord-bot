from __future__ import annotations

import asyncio
import json
import logging
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
load_dotenv(Path(__file__).with_name('.env'))

import discord
from discord import app_commands
from discord.ext import commands

from setup_core import normalize_channel_name, role_permission_flags, build_channel_overwrites, acquire_setup_lock

logging.basicConfig(level=os.getenv('LOG_LEVEL','INFO').upper(), format='%(asctime)s %(levelname)s %(name)s: %(message)s')
log=logging.getLogger('server-studio')
TOKEN=os.getenv('DISCORD_TOKEN')
if not TOKEN:
    raise RuntimeError('DISCORD_TOKEN is missing. Copy .env.example to .env and set it locally, or configure a host secret.')

intents=discord.Intents.default()
intents.guilds=True
bot=commands.Bot(command_prefix='!',intents=intents)

# Templates are deliberately data-only so they are easy to extend and test.
STYLE_LAYOUTS={
 'gaming': [('📌・START HERE',['welcome','rules','announcements']),('🎮・GAMING',['general-chat','looking-for-group','clips-and-media']),('🔊・VOICE',['Gaming Voice 1','Gaming Voice 2']),('🛡️・STAFF',['staff-chat','mod-log'])],
 'community': [('📌・WELCOME',['welcome','rules','announcements','introductions']),('💬・COMMUNITY',['general','questions','media','suggestions']),('🎉・EVENTS',['events','polls']),('🔊・VOICE',['Lounge','Community Voice']),('🛡️・STAFF',['staff-chat','mod-log'])],
 'anime': [('🌸・WELCOME',['welcome','rules','announcements']),('🍡・FANDOM',['general','anime-chat','manga-chat','fan-art']),('🎬・WATCH PARTY',['watch-party-chat','Watch Party']),('🔊・VOICE',['Chill Room']),('🛡️・STAFF',['staff-chat'])],
 'roleplay': [('📜・INFORMATION',['welcome','rules','announcements','character-info']),('🏙️・THE WORLD',['general-rp','off-topic','story-ideas']),('🎭・SCENES',['scene-planning','looking-for-roleplay']),('🔊・VOICE',['Roleplay Voice']),('🛡️・STAFF',['staff-chat'])],
 'business': [('📌・INFORMATION',['welcome','rules','announcements']),('🏢・WORKSPACE',['general','projects','resources','questions']),('📅・MEETINGS',['Meeting Room']),('🔒・TEAM',['team-chat','staff-chat'])],
 'study': [('📚・STUDY HUB',['welcome','rules','announcements','resources']),('✏️・LEARNING',['general','questions','homework-help','study-groups']),('🧠・FOCUS',['focus-room-chat','Quiet Room','Group Study']),('🛡️・STAFF',['staff-chat'])],
 'custom': [('📌・START HERE',['welcome','rules','announcements']),('💬・GENERAL',['general','chat']),('🔊・VOICE',['Lounge']),('🛡️・STAFF',['staff-chat'])],
}
STYLE_CHOICES=[('🎮 Gaming','gaming'),('🌐 Community','community'),('🌸 Anime','anime'),('🎭 Roleplay','roleplay'),('🏢 Business','business'),('📚 Study','study'),('🧩 Custom','custom')]
VOICE_NAMES={'Gaming Voice 1','Gaming Voice 2','Community Voice','Lounge','Watch Party','Chill Room','Roleplay Voice','Meeting Room','Quiet Room','Group Study'}
STAFF_NAMES={'staff-chat','mod-log','team-chat'}


def clean_names(raw:str, limit:int=15)->list[str]:
    out=[]
    for part in raw.split(','):
        name=part.strip()[:90]
        if name and name.casefold() not in {x.casefold() for x in out}: out.append(name)
    return out[:limit]


def parse_color(raw:str)->discord.Colour:
    value=raw.strip().removeprefix('#')
    if not re.fullmatch(r'[0-9a-fA-F]{6}',value): raise ValueError('Use a six-digit HEX color, e.g. #5865F2.')
    return discord.Colour(int(value,16))


def safe_channel_name(raw:str)->str:
    return normalize_channel_name(raw)

@dataclass
class SetupConfig:
    style:str='community'
    server_name:str=''
    role_names:list[str]=field(default_factory=lambda:['Admin','Moderator','Member'])
    color_hex:str='#5865F2'
    custom_channels:list[str]=field(default_factory=list)


def build_layout(config:SetupConfig):
    if config.style not in STYLE_LAYOUTS: raise ValueError('Unknown template style.')
    layout=[(cat,list(channels)) for cat,channels in STYLE_LAYOUTS[config.style]]
    if config.custom_channels:
        target=next((channels for cat,channels in layout if 'GENERAL' in cat or 'COMMUNITY' in cat or 'WORKSPACE' in cat or 'LEARNING' in cat),layout[0][1])
        for raw in config.custom_channels:
            name=safe_channel_name(raw)
            if name and name not in {x.casefold() for x in target}: target.append(name)
    return layout


class StyleSelect(discord.ui.Select):
    def __init__(self,wizard):
        super().__init__(placeholder='1/3 · Choose a look',min_values=1,max_values=1,options=[discord.SelectOption(label=l,value=v,default=v==wizard.config.style) for l,v in STYLE_CHOICES],row=0)
        self.wizard=wizard
    async def callback(self,interaction:discord.Interaction):
        self.wizard.config.style=self.values[0]
        await self.wizard.refresh(interaction,'Style saved.')

class NameModal(discord.ui.Modal,title='Server name'):
    name=discord.ui.TextInput(label='New server name (optional)',max_length=100,required=False,placeholder='My community')
    def __init__(self,wizard): super().__init__(); self.wizard=wizard
    async def on_submit(self,interaction):
        self.wizard.config.server_name=str(self.name).strip()
        await self.wizard.refresh(interaction,'Server name saved. The bot needs Manage Server to rename it.')

class RolesModal(discord.ui.Modal,title='Roles'):
    roles=discord.ui.TextInput(label='Extra role names, comma-separated',max_length=400,required=False,placeholder='VIP, Artist, Helper')
    def __init__(self,wizard): super().__init__(); self.wizard=wizard
    async def on_submit(self,interaction):
        extras=clean_names(str(self.roles))
        reserved=['Admin','Moderator','Member']
        self.wizard.config.role_names=reserved+[x for x in extras if x.casefold() not in {r.casefold() for r in reserved}]
        await self.wizard.refresh(interaction,'Roles saved. Admin and Moderator are included for safe staff access.')

class ChannelsModal(discord.ui.Modal,title='Custom channels'):
    channels=discord.ui.TextInput(label='Extra text channels, comma-separated',max_length=400,required=False,placeholder='memes, introductions, clips')
    def __init__(self,wizard): super().__init__(); self.wizard=wizard
    async def on_submit(self,interaction):
        raw_names=clean_names(str(self.channels),limit=10)
        normalized=[safe_channel_name(x) for x in raw_names]
        accepted=[x for x in normalized if x]
        rejected=[x for x,n in zip(raw_names,normalized) if not n]
        self.wizard.config.custom_channels=list(dict.fromkeys(accepted))
        note='Extra channels saved.'
        if rejected: note += ' Could not use: '+', '.join(rejected)
        await self.wizard.refresh(interaction,note)

class ColorModal(discord.ui.Modal,title='Theme color'):
    color=discord.ui.TextInput(label='HEX color',default='#5865F2',max_length=7)
    def __init__(self,wizard): super().__init__(); self.wizard=wizard
    async def on_submit(self,interaction):
        try: parse_color(str(self.color))
        except ValueError as exc:
            await interaction.response.send_message(str(exc),ephemeral=True); return
        self.wizard.config.color_hex=str(self.color).strip()
        await self.wizard.refresh(interaction,'Theme color saved for newly created roles.')

# Prevents duplicate setup runs in this bot process; a multi-instance deployment needs a shared distributed lock.
GUILD_SETUP_LOCKS:dict[int,asyncio.Lock]={}

class SetupWizard(discord.ui.View):
    def __init__(self,owner_id:int,guild_id:int):
        super().__init__(timeout=840)
        self.owner_id=owner_id; self.guild_id=guild_id; self.config=SetupConfig(); self.message=None; self.building=False
        self.add_item(StyleSelect(self))
    async def interaction_check(self,interaction):
        if interaction.user.id!=self.owner_id:
            await interaction.response.send_message('This private setup belongs to another member.',ephemeral=True); return False
        if interaction.guild_id!=self.guild_id:
            await interaction.response.send_message('This setup belongs to another server.',ephemeral=True); return False
        return True
    def summary(self):
        roles=', '.join(self.config.role_names)
        channels=', '.join(self.config.custom_channels) or 'None'
        name=discord.utils.escape_markdown(self.config.server_name or '(keep current name)')
        return (f'## ✨ Server Studio · 3 steps\n**1. Style:** {self.config.style.title()}\n'
                f'**2. Customize:** name `{name}` · roles `{discord.utils.escape_markdown(roles)}` · color `{self.config.color_hex}`\n'
                f'**Extra channels:** `{discord.utils.escape_markdown(channels)}`\n'
                '**3. Create:** review, then press **Build server**. Existing channels are reused; existing content is never deleted.')
    async def refresh(self,interaction,note=''):
        await interaction.response.edit_message(content=((note+'\n\n') if note else '')+self.summary(),view=self)
    async def on_timeout(self):
        for child in self.children: child.disabled=True
        if self.message:
            try: await self.message.edit(content='⌛ Setup expired. Run `/start` to begin again.',view=self)
            except (discord.NotFound,discord.Forbidden,discord.HTTPException): pass
    @discord.ui.button(label='Name',emoji='✏️',style=discord.ButtonStyle.secondary,row=1)
    async def name_btn(self,interaction,button): await interaction.response.send_modal(NameModal(self))
    @discord.ui.button(label='Roles',emoji='🎭',style=discord.ButtonStyle.secondary,row=1)
    async def roles_btn(self,interaction,button): await interaction.response.send_modal(RolesModal(self))
    @discord.ui.button(label='Channels',emoji='🧩',style=discord.ButtonStyle.secondary,row=1)
    async def channels_btn(self,interaction,button): await interaction.response.send_modal(ChannelsModal(self))
    @discord.ui.button(label='Color',emoji='🎨',style=discord.ButtonStyle.secondary,row=1)
    async def color_btn(self,interaction,button): await interaction.response.send_modal(ColorModal(self))
    @discord.ui.button(label='Build server',emoji='🚀',style=discord.ButtonStyle.success,row=2)
    async def build_btn(self,interaction,button):
        if self.building:
            await interaction.response.send_message('Setup is already running. Please wait.',ephemeral=True); return
        self.building=True
        button.disabled=True
        guild=interaction.guild
        if guild is None or guild.id!=self.guild_id:
            self.building=False; button.disabled=False
            await interaction.response.send_message('Wrong server.',ephemeral=True); return
        if not interaction.user.guild_permissions.manage_guild:
            self.building=False; button.disabled=False
            await interaction.response.send_message('You need Manage Server to run setup.',ephemeral=True); return
        me=guild.me
        if me is None or not me.guild_permissions.manage_channels or not me.guild_permissions.manage_roles:
            self.building=False; button.disabled=False
            await interaction.response.send_message('Bot needs Manage Channels and Manage Roles. Move its role above roles it must manage.',ephemeral=True); return
        if self.config.server_name and self.config.server_name!=guild.name and not me.guild_permissions.manage_guild:
            self.building=False; button.disabled=False
            await interaction.response.send_message('To rename the server, grant the bot Manage Server, or clear the name field.',ephemeral=True); return
        lock=await acquire_setup_lock(GUILD_SETUP_LOCKS,guild.id)
        if lock is None:
            self.building=False; button.disabled=False
            await interaction.response.send_message('Another setup is already running in this server.',ephemeral=True); return
        try:
            await interaction.response.defer(ephemeral=True,thinking=True)
            result=await apply_setup(guild,self.config)
            self.stop()
            for child in self.children: child.disabled=True
            await interaction.edit_original_response(content='🎉 **Server setup complete!**\n'+result,view=self)
        except Exception as exc:
            self.building=False
            button.disabled=False
            log.exception('Setup failed for guild %s',guild.id)
            if interaction.response.is_done():
                await interaction.followup.send(f'⚠️ Setup failed and rollback was attempted. Check bot logs. `{type(exc).__name__}`',ephemeral=True)
            else:
                await interaction.response.send_message(f'⚠️ Setup failed. `{type(exc).__name__}`',ephemeral=True)
        finally:
            lock.release()
    @discord.ui.button(label='Cancel',emoji='✖️',style=discord.ButtonStyle.danger,row=2)
    async def cancel_btn(self,interaction,button):
        self.stop(); await interaction.response.edit_message(content='Setup cancelled. No changes were made.',view=None)

async def apply_setup(guild:discord.Guild,config:SetupConfig)->str:
    """Create only missing resources; on failure delete only resources made in this run."""
    color=parse_color(config.color_hex)
    made_roles=[]; made_categories=[]; made_channels=[]; old_overwrites=[]
    old_guild_name=guild.name; renamed=False
    try:
        existing_roles={r.name.casefold():r for r in guild.roles}
        role_map={}
        names=list(dict.fromkeys(['Admin','Moderator','Member']+config.role_names))
        for name in names:
            role=existing_roles.get(name.casefold())
            if role is None:
                # These are channel-access labels, not privileged Discord permission roles.
                # This avoids attempting to grant permissions the bot itself may not hold.
                role=await guild.create_role(name=name,colour=color,permissions=discord.Permissions(**{flag: True for flag in role_permission_flags(name)}),reason='Server Studio setup')
                made_roles.append(role)
            role_map[name.casefold()]=role
        staff_roles=[role_map[k] for k in ('admin','moderator') if k in role_map]
        everyone=guild.default_role
        layout=build_layout(config)
        existing_categories={c.name.casefold():c for c in guild.categories}
        for category_name,channel_names in layout:
            category=existing_categories.get(category_name.casefold())
            if category is None:
                category=await guild.create_category(category_name,reason='Server Studio setup')
                made_categories.append(category); existing_categories[category_name.casefold()]=category
            for raw_name in channel_names:
                voice=raw_name in VOICE_NAMES
                name=raw_name if voice else safe_channel_name(raw_name)
                if not name: continue
                all_matching=(guild.voice_channels if voice else guild.text_channels)
                matched=next((c for c in all_matching if c.name.casefold()==name.casefold()),None)
                overwrites=build_channel_overwrites(
                    matched.overwrites if matched is not None else {},
                    everyone, staff_roles, guild.me, name, discord.PermissionOverwrite
                ) if name.casefold() in STAFF_NAMES or name.casefold() in {'rules','announcements'} else None
                if matched is not None:
                    # Merge only builder-owned ACL flags; all unrelated overwrites survive.
                    if overwrites is not None and overwrites != matched.overwrites:
                        old_overwrites.append((matched,dict(matched.overwrites)))
                        await matched.edit(overwrites=overwrites,reason='Server Studio safe permission merge')
                    continue
                if voice:
                    channel=await guild.create_voice_channel(name,category=category,overwrites=overwrites,reason='Server Studio setup')
                else:
                    channel=await guild.create_text_channel(name,category=category,overwrites=overwrites,reason='Server Studio setup')
                made_channels.append(channel)
                if not voice and name.casefold()=='welcome':
                    await channel.send(f'👋 Welcome to **{guild.name}**!\nPlease read #rules and introduce yourself.')
                elif not voice and name.casefold()=='rules':
                    await channel.send('📜 **Server rules**\n1. Be respectful.\n2. No spam or harassment.\n3. Keep content in the right channels.\n4. Follow Discord’s Terms and Community Guidelines.\n5. Listen to the moderation team.')
                elif not voice and name.casefold()=='announcements':
                    await channel.send('📢 **Announcements**\nImportant server updates will be posted here.')
        if config.server_name and config.server_name!=guild.name:
            await guild.edit(name=config.server_name,reason='Server Studio setup'); renamed=True
        return (f'Created **{len(made_categories)}** categories, **{len(made_channels)}** channels and **{len(made_roles)}** roles.\n'
                f'Server renamed: **{"Yes" if renamed else "No"}**. Existing matching resources were reused.')
    except Exception:
        # Restore permission changes on pre-existing channels before removing new resources.
        for channel,previous in reversed(old_overwrites):
            try: await channel.edit(overwrites=previous,reason='Server Studio rollback')
            except discord.HTTPException: log.exception('Rollback could not restore channel permissions for %s',channel.id)
        # Reverse dependency order; never delete pre-existing resources.
        for channel in reversed(made_channels):
            try: await channel.delete(reason='Server Studio rollback after failed setup')
            except discord.HTTPException: log.exception('Rollback could not delete channel %s',channel.id)
        for category in reversed(made_categories):
            try: await category.delete(reason='Server Studio rollback after failed setup')
            except discord.HTTPException: log.exception('Rollback could not delete category %s',category.id)
        for role in reversed(made_roles):
            try: await role.delete(reason='Server Studio rollback after failed setup')
            except discord.HTTPException: log.exception('Rollback could not delete role %s',role.id)
        if renamed:
            try: await guild.edit(name=old_guild_name,reason='Server Studio rollback')
            except discord.HTTPException: log.exception('Rollback could not restore guild name')
        raise

@bot.event
async def setup_hook():
    # Sync once at startup, not on every gateway reconnect.
    await bot.tree.sync()

@bot.event
async def on_ready(): log.info('Connected as %s',bot.user)

@bot.tree.command(name='start',description='Build your server in three simple steps.')
@app_commands.checks.has_permissions(manage_guild=True)
async def start(interaction:discord.Interaction):
    if interaction.guild is None:
        await interaction.response.send_message('Run /start inside your server.',ephemeral=True); return
    view=SetupWizard(interaction.user.id,interaction.guild.id)
    await interaction.response.send_message(view.summary(),view=view,ephemeral=True)
    view.message=await interaction.original_response()

@bot.tree.command(name='status',description='Check bot status.')
async def status(interaction): await interaction.response.send_message(f'Online · {round(bot.latency*1000)} ms',ephemeral=True)

@bot.tree.command(name='templates',description='List available server templates.')
async def templates(interaction): await interaction.response.send_message('Gaming · Community · Anime · Roleplay · Business · Study · Custom',ephemeral=True)

@start.error
async def start_error(interaction,error):
    msg='You need Manage Server to use /start.' if isinstance(error,app_commands.MissingPermissions) else 'Could not start setup. Check bot logs.'
    if interaction.response.is_done(): await interaction.followup.send(msg,ephemeral=True)
    else: await interaction.response.send_message(msg,ephemeral=True)

if __name__=='__main__': bot.run(TOKEN,log_handler=None)
