# Discord Server Builder

An interactive Discord server setup bot written in Python with discord.py.

## Start here

1. Create your Discord server yourself (Discord bots cannot create brand-new servers).
2. Create a bot in the Discord Developer Portal and invite it with the \`bot\` and \`applications.commands\` scopes.
3. Grant **Manage Channels** and **Manage Roles**. The person running setup needs **Manage Server**. Put the bot role above the roles it must manage.
4. Install Python 3.11+, then run:
   \`\`\`bash
   python -m venv .venv
   # Windows: .venv\\Scripts\\activate
   # macOS/Linux: source .venv/bin/activate
   pip install -r requirements.txt
   \`\`\`
5. Set \`DISCORD_TOKEN\` as an environment variable (or copy \`.env.example\` to \`.env\` and load it with your preferred environment loader).
6. Start with \`python main.py\`.
7. In your server, run \`/start\`, choose a style, customize name/roles/color, then press **Build server**.

## Interactive setup

- \`/start\` opens a private wizard for the member who launched it.
- Styles: Gaming, Community, Anime, Roleplay, Business, Study, Custom starter.
- Customize server name, role names and a HEX theme color.
- Review the summary before building.
- Creates missing categories, channels and roles. Matching existing names are preserved.
- The bot never deletes existing channels or roles.

## Commands

- \`/start\` — open the interactive setup wizard.
- \`/templates\` — show available styles.
- \`/status\` — check bot connectivity.

## Important limitations

This is an initial interactive builder, not the complete "everything" platform yet. The wizard session is held in memory and expires after 10 minutes; restarting the bot ends active setup sessions. It does not yet include persistent drafts, per-channel permission editor, arbitrary channel builder, web dashboard, ticket system, onboarding automation, backup/restore, or moderation suite.

The bot can rename the server only if it has Manage Server. It cannot create a new Discord server. It can only build inside a server where a human invited it.

## Security

Never publish your bot token or commit \`.env\`. If exposed, reset it immediately in the Developer Portal. Grant only the permissions needed. Test in a private server first.

## Hosting

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for free best-effort and paid always-on hosting options.
