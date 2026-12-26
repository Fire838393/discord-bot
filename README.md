# ✨ Server Studio — Discord Server Builder

Build a clean Discord server in **three steps**: choose a style, customize the essentials, and create.

[⭐ Star this project on GitHub](https://github.com/Fire838393/discord-bot) · [Report a bug](https://github.com/Fire838393/discord-bot/issues)

## Features
- Seven starter styles: Gaming, Community, Anime, Roleplay, Business, Study and Custom.
- Customize server name, role names, HEX role color and extra text channels.
- Reuses matching categories/channels instead of blindly duplicating them.
- Staff channels are private by default; Admin and Moderator are neutral access roles (no elevated server permissions).
- Rules and announcements are read-only for @everyone; Admin/Moderator roles can publish. Existing private channels remain private.
- Best-effort rollback removes only resources created by the failed run.
- `.env` is loaded automatically; slash commands sync once at startup.

## Quick start
1. Create your Discord server (Discord bots cannot create servers).
2. Create an application/bot in the [Discord Developer Portal](https://discord.com/developers/applications).
3. Invite it with `bot` and `applications.commands` scopes. Grant **Manage Channels** and **Manage Roles**. Add **Manage Server** only if you want the bot to rename the server. Move the bot role above roles it needs to manage.
4. Use Python 3.11 or newer:
   ```bash
   python -m venv .venv
   # macOS/Linux: source .venv/bin/activate
   # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   cp .env.example .env
   ```
5. Put your bot token in `.env` as `DISCORD_TOKEN=...`. Never commit `.env`.
6. Run `python main.py`, then use `/start` in your server.

## Commands
- `/start` — three-step setup wizard. Requires Manage Server for the user.
- `/templates` — list styles.
- `/status` — connection status.

## Safety and behavior
- The bot does not create new Discord servers. A human creates the server and invites the bot.
- The bot does not delete/recreate existing channels or modify existing role permissions. Matching channels are reused. On existing staff/rules/announcement channels, it merges only the specific access flags it owns and preserves all unrelated permission overwrites. Existing private rules/announcements remain private.
- Rollback is best-effort: Discord/network failures can also prevent cleanup. Check logs and remove any leftovers manually.
- Admin and Moderator are **channel-access labels only**; they do not grant Discord server-management permissions. This avoids trying to grant privileges the bot may not possess. Manage Channels and Manage Roles are required by the bot to create channels and roles.
- Created roles are not automatically assigned to members. Assign them in Server Settings → Roles.
- Custom channels are additional text channels in the selected template's main discussion category. Unicode names, including Hebrew and Arabic, are supported.
- Role color is applied to newly created roles; existing role colors are left unchanged.
- Wizard controls expire after 14 minutes and are disabled in the message. Drafts are not persisted across restarts.

## Not included yet
A web dashboard, persistent wizard drafts, ticket system, full moderation suite, member role auto-assignment and backup/restore are not implemented in this release. Do not assume these features exist.

## Tests
Run `python -m unittest discover -s tests -v`. Tests exercise the real `apply_setup` coroutine against mocked Discord guild/channel objects, including role permission payloads, private-channel ACL preservation, staff publishing, Hebrew channel creation, repeated setup idempotency and rollback. The guild lock is tested for duplicate concurrent starts. These tests do not replace a live Discord API test server.

## License
MIT — see [LICENSE](LICENSE).

## Hosting
This is a long-running Gateway bot and must be hosted by you. See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). A free host is not a guaranteed 24/7 host.
