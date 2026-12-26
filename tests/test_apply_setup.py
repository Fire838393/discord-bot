import os, sys, asyncio, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('DISCORD_TOKEN','unit-test-token')
import discord
from main import apply_setup, SetupConfig

class FakeRole:
    _ids=100
    def __init__(self,name):
        FakeRole._ids+=1; self.id=FakeRole._ids; self.name=name; self.guild=None; self.deleted=False
    async def delete(self,**kwargs):
        self.deleted=True
        if self.guild and self in self.guild.roles: self.guild.roles.remove(self)

class FakeMember(FakeRole):
    def __init__(self,name='bot'):
        super().__init__(name); self.guild_permissions=discord.Permissions(manage_channels=True,manage_roles=True,manage_guild=True)

class FakeChannel:
    _ids=500
    def __init__(self,name,category=None,overwrites=None,voice=False):
        FakeChannel._ids+=1; self.id=FakeChannel._ids; self.name=name; self.category=category
        self.overwrites=dict(overwrites or {}); self.voice=voice; self.sent=[]; self.deleted=False
    async def edit(self,**kwargs):
        if 'overwrites' in kwargs: self.overwrites=dict(kwargs['overwrites'])
    async def send(self,message): self.sent.append(message)
    async def delete(self,**kwargs): self.deleted=True

class FakeCategory:
    _ids=800
    def __init__(self,name):
        FakeCategory._ids+=1; self.id=FakeCategory._ids; self.name=name; self.text_channels=[]; self.voice_channels=[]; self.deleted=False
    async def delete(self,**kwargs): self.deleted=True

class FakeGuild:
    def __init__(self):
        self.id=42; self.name='Test guild'; self.default_role=FakeRole('@everyone'); self.me=FakeMember()
        self.roles=[self.default_role]; self.categories=[]; self.text_channels=[]; self.voice_channels=[]
        self.created_role_permissions=[]; self.fail_channel_after=None; self._channel_create_count=0
    async def create_role(self,**kwargs):
        self.created_role_permissions.append(kwargs['permissions'])
        role=FakeRole(kwargs['name']); role.guild=self; self.roles.append(role); return role
    async def create_category(self,name,**kwargs):
        cat=FakeCategory(name); self.categories.append(cat); return cat
    async def create_text_channel(self,name,category=None,overwrites=None,**kwargs):
        self._channel_create_count+=1
        if self.fail_channel_after and self._channel_create_count>=self.fail_channel_after: raise RuntimeError('simulated Discord API failure')
        ch=FakeChannel(name,category,overwrites,False); category.text_channels.append(ch); self.text_channels.append(ch); return ch
    async def create_voice_channel(self,name,category=None,overwrites=None,**kwargs):
        ch=FakeChannel(name,category,overwrites,True); category.voice_channels.append(ch); self.voice_channels.append(ch); return ch
    async def edit(self,**kwargs): self.name=kwargs['name']

class ApplySetupIntegrationTests(unittest.TestCase):
    def run_async(self,coro): return asyncio.run(coro)
    def test_roles_are_created_without_ungranted_privileges(self):
        guild=FakeGuild()
        self.run_async(apply_setup(guild,SetupConfig(style='custom')))
        self.assertEqual(len(guild.created_role_permissions),3)
        self.assertTrue(all(perms.value==0 for perms in guild.created_role_permissions))
    def test_permission_merge_does_not_mutate_discord_py_overwrite_object(self):
        guild=FakeGuild(); cat=FakeCategory('📌・START HERE'); guild.categories.append(cat)
        original=discord.PermissionOverwrite(view_channel=False,send_messages=True)
        rules=FakeChannel('rules',cat,{guild.default_role:original})
        cat.text_channels.append(rules); guild.text_channels.append(rules)
        self.run_async(apply_setup(guild,SetupConfig(style='custom')))
        self.assertTrue(original.send_messages)
        self.assertFalse(rules.overwrites[guild.default_role].send_messages)
    def test_private_existing_rules_and_announcement_stay_private_and_staff_can_post(self):
        guild=FakeGuild(); cat=FakeCategory('📌・WELCOME'); guild.categories.append(cat)
        old_custom=FakeRole('special-reader')
        old_rules={guild.default_role:discord.PermissionOverwrite(view_channel=False,send_messages=True),old_custom:discord.PermissionOverwrite(manage_messages=True)}
        old_ann={guild.default_role:discord.PermissionOverwrite(view_channel=False,send_messages=True)}
        rules=FakeChannel('rules',cat,old_rules); announcements=FakeChannel('announcements',cat,old_ann)
        cat.text_channels.extend([rules,announcements]); guild.text_channels.extend([rules,announcements])
        self.run_async(apply_setup(guild,SetupConfig(style='community')))
        self.assertFalse(rules.overwrites[guild.default_role].view_channel)
        self.assertFalse(announcements.overwrites[guild.default_role].view_channel)
        self.assertFalse(rules.overwrites[guild.default_role].send_messages)
        self.assertFalse(announcements.overwrites[guild.default_role].send_messages)
        self.assertTrue(rules.overwrites[old_custom].manage_messages)
        staff=[r for r in guild.roles if r.name in {'Admin','Moderator'}]
        for channel in (rules,announcements):
            for role in staff:
                self.assertTrue(channel.overwrites[role].view_channel)
                self.assertTrue(channel.overwrites[role].send_messages)
            self.assertTrue(channel.overwrites[guild.me].send_messages)
    def test_existing_staff_channel_acl_is_merged_not_replaced(self):
        guild=FakeGuild(); cat=FakeCategory('🛡️・STAFF'); guild.categories.append(cat)
        special=FakeRole('auditor'); channel=FakeChannel('staff-chat',cat,{special:discord.PermissionOverwrite(manage_messages=True)})
        cat.text_channels.append(channel); guild.text_channels.append(channel)
        self.run_async(apply_setup(guild,SetupConfig(style='community')))
        self.assertFalse(channel.overwrites[guild.default_role].view_channel)
        self.assertTrue(channel.overwrites[special].manage_messages)
        self.assertTrue(channel.overwrites[guild.me].view_channel)
    def test_hebrew_custom_channel_is_created(self):
        guild=FakeGuild()
        self.run_async(apply_setup(guild,SetupConfig(style='community',custom_channels=['עברית'])) )
        self.assertTrue(any(c.name=='עברית' for c in guild.text_channels))
    def test_running_setup_twice_does_not_duplicate_channels_or_categories(self):
        guild=FakeGuild(); config=SetupConfig(style='custom')
        self.run_async(apply_setup(guild,config)); counts=(len(guild.categories),len(guild.text_channels),len(guild.voice_channels),len(guild.roles))
        self.run_async(apply_setup(guild,config)); after=(len(guild.categories),len(guild.text_channels),len(guild.voice_channels),len(guild.roles))
        self.assertEqual(counts,after)
    def test_failed_build_restores_existing_channel_permissions(self):
        guild=FakeGuild(); cat=FakeCategory('📌・START HERE'); guild.categories.append(cat)
        original=discord.PermissionOverwrite(view_channel=False,send_messages=True)
        rules=FakeChannel('rules',cat,{guild.default_role:original})
        cat.text_channels.append(rules); guild.text_channels.append(rules)
        guild.fail_channel_after=2
        with self.assertRaises(RuntimeError): self.run_async(apply_setup(guild,SetupConfig(style='custom')))
        self.assertFalse(rules.overwrites[guild.default_role].view_channel)
        self.assertTrue(rules.overwrites[guild.default_role].send_messages)
    def test_failed_build_rolls_back_resources_created_in_that_run(self):
        guild=FakeGuild(); guild.fail_channel_after=2
        with self.assertRaises(RuntimeError): self.run_async(apply_setup(guild,SetupConfig(style='custom')))
        self.assertTrue(all(c.deleted for c in guild.text_channels))
        self.assertTrue(all(cat.deleted for cat in guild.categories))
        self.assertEqual(guild.roles,[guild.default_role])

if __name__=='__main__': unittest.main()
