import ast
import unittest
from pathlib import Path

SOURCE=Path(__file__).parents[1]/'main.py'
TREE=ast.parse(SOURCE.read_text())

class SourceSafetyTests(unittest.TestCase):
    def test_source_compiles(self):
        compile(SOURCE.read_text(),str(SOURCE),'exec')
    def test_dotenv_is_loaded_before_token_read(self):
        text=SOURCE.read_text()
        self.assertLess(text.index('load_dotenv('),text.index("TOKEN=os.getenv('DISCORD_TOKEN')"))
    def test_ephemeral_wizard_expires_before_token_limit(self):
        self.assertIn('super().__init__(timeout=840)',SOURCE.read_text())
    def test_slash_sync_is_not_in_on_ready(self):
        ready=next(n for n in TREE.body if isinstance(n,ast.AsyncFunctionDef) and n.name=='on_ready')
        self.assertFalse(any(isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='sync' for n in ast.walk(ready)))
    def test_staff_default_deny_present(self):
        self.assertIn('PermissionOverwrite(view_channel=False)',SOURCE.read_text())
    def test_bot_can_post_in_locked_channels(self):
        text=SOURCE.read_text()
        self.assertIn('overwrites[guild.me]=discord.PermissionOverwrite(view_channel=True,send_messages=True,read_message_history=True)',text)
    def test_channel_deduplication_is_guild_wide(self):
        self.assertIn('all_matching=(guild.voice_channels if voice else guild.text_channels)',SOURCE.read_text())
    def test_existing_sensitive_channels_are_hardened(self):
        text=SOURCE.read_text()
        self.assertIn('await matched.edit(overwrites=overwrites',text)
        self.assertIn('old_overwrites.append((matched,dict(matched.overwrites)))',text)
    def test_transaction_cleanup_present(self):
        text=SOURCE.read_text()
        self.assertIn('Server Studio rollback after failed setup',text)
        self.assertIn('for channel in reversed(made_channels)',text)

if __name__=='__main__': unittest.main()
