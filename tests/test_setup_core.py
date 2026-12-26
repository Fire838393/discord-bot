import unittest
import asyncio
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dataclasses import dataclass
from setup_core import (normalize_channel_name, role_permission_flags, build_channel_overwrites, acquire_setup_lock)

@dataclass
class FakeOverwrite:
    view_channel: object = None
    send_messages: object = None
    read_message_history: object = None
    manage_messages: object = None

class SetupCoreBehaviorTests(unittest.TestCase):
    def setUp(self):
        self.everyone=object(); self.admin=object(); self.moderator=object(); self.bot=object(); self.member=object()
    def test_hebrew_names_are_preserved_and_normalized(self):
        self.assertEqual(normalize_channel_name('כללי בעברית'), 'כללי-בעברית')
        self.assertEqual(normalize_channel_name('مرحبا 123'), 'مرحبا-123')
    def test_unsupported_symbols_do_not_create_empty_hidden_name(self):
        self.assertEqual(normalize_channel_name('🔥✨'), '')
    def test_setup_roles_have_no_privileged_guild_permissions(self):
        self.assertEqual(role_permission_flags('Admin'), frozenset())
        self.assertEqual(role_permission_flags('Moderator'), frozenset())
    def test_private_existing_announcement_stays_private_and_keeps_custom_acl(self):
        custom=object()
        old={self.everyone:FakeOverwrite(view_channel=False,send_messages=True),custom:FakeOverwrite(manage_messages=True)}
        new=build_channel_overwrites(old,self.everyone,[self.admin,self.moderator],self.bot,'announcements',FakeOverwrite)
        self.assertFalse(new[self.everyone].view_channel)
        self.assertFalse(new[self.everyone].send_messages)
        self.assertTrue(new[self.admin].view_channel); self.assertTrue(new[self.admin].send_messages)
        self.assertTrue(new[self.moderator].send_messages)
        self.assertTrue(new[self.bot].send_messages)
        self.assertTrue(new[custom].manage_messages)
    def test_public_announcement_does_not_get_forced_private_or_public(self):
        new=build_channel_overwrites({},self.everyone,[self.admin,self.moderator],self.bot,'rules',FakeOverwrite)
        self.assertIsNone(new[self.everyone].view_channel)
        self.assertFalse(new[self.everyone].send_messages)
        self.assertTrue(new[self.admin].send_messages)
    def test_staff_channel_is_default_deny_and_staff_can_read(self):
        custom=object(); old={custom:FakeOverwrite(manage_messages=True)}
        new=build_channel_overwrites(old,self.everyone,[self.admin,self.moderator],self.bot,'staff-chat',FakeOverwrite)
        self.assertFalse(new[self.everyone].view_channel)
        for role in (self.admin,self.moderator,self.bot):
            self.assertTrue(new[role].view_channel); self.assertTrue(new[role].send_messages)
        self.assertTrue(new[custom].manage_messages)
    def test_second_setup_for_same_guild_is_rejected_while_first_runs(self):
        async def scenario():
            locks={}
            first=await acquire_setup_lock(locks,123)
            second=await acquire_setup_lock(locks,123)
            self.assertIsNotNone(first)
            self.assertIsNone(second)
            first.release()
            third=await acquire_setup_lock(locks,123)
            self.assertIsNotNone(third)
            third.release()
        asyncio.run(scenario())
    def test_existing_overwrites_are_not_mutated_in_place(self):
        original=FakeOverwrite(view_channel=False,send_messages=True)
        new=build_channel_overwrites({self.everyone:original},self.everyone,[self.admin],self.bot,'rules',FakeOverwrite)
        self.assertTrue(original.send_messages)
        self.assertFalse(new[self.everyone].send_messages)

if __name__=='__main__': unittest.main()
