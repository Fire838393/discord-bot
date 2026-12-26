# ✨ Server Studio — Discord Server Builder

Build a clean Discord server in **three steps**: choose a style, customize the essentials, and create.

[⭐ Star this project on GitHub](https://github.com/Fire838393/discord-bot) · [Report a bug](https://github.com/Fire838393/discord-bot/issues)

## Features
- Seven starter styles: Gaming, Community, Anime, Roleplay, Business, Study and Custom.
- Customize server name, role names, HEX role color and extra text channels.
- Reuses matching categories/channels instead of blindly duplicating them.
- Staff channels are private by default; Admin and Moderator roles are included.
- Rules and announcements are read-only for @everyone; welcome/rules/announcement starter posts are created in new channels.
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
- The bot does not delete or overwrite existing channels/roles. Matching channels are reused. Matching existing staff/rules/announcement channels have their relevant permissions normalized. Other existing channels are left unchanged.
- Rollback is best-effort: Discord/network failures can also prevent cleanup. Check logs and remove any leftovers manually.
- Admin is a role with selected management permissions, **not** Discord's all-powerful Administrator permission.
- Created roles are not automatically assigned to members. Assign them in Server Settings → Roles.
- Custom channels are additional text channels in the selected template's main discussion category.
- Role color is applied to newly created roles; existing role colors are left unchanged.
- Wizard controls expire after 14 minutes and are disabled in the message. Drafts are not persisted across restarts.

## Not included yet
A web dashboard, persistent wizard drafts, ticket system, full moderation suite, member role auto-assignment and backup/restore are not implemented in this release. Do not assume these features exist.

## Tests
Run `python -m unittest discover -s tests -v`. Tests cover configuration/layout helpers and static safety invariants; they do not replace a live Discord test server.

## License
MIT — see [LICENSE](LICENSE).

## Hosting
This is a long-running Gateway bot and must be hosted by you. See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). A free host is not a guaranteed 24/7 host.
