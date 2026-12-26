# Discord Server Builder

A Python Discord bot that creates a starter layout **inside a server where it has been invited**. This is an initial working version, not a full autonomous server-hosting product.

## Features

- /setup — create a Community, Gaming, or Study layout.
- /templates — list the available layouts.
- /status — check bot availability and gateway latency.
- Creates starter categories, text/voice channels, and basic roles.
- Keeps matching existing categories and channels instead of recreating them.
- Restricts /setup to members with Manage Server permission.
- Does not grant Administrator permission to generated roles.

> **Discord limitation:** a bot cannot create a brand-new Discord server on behalf of a user. A human creates the server, invites the bot, and then runs /setup.

## Quick start

Requirements: Python 3.11 or newer and a Discord application/bot.

1. Clone this repository.
2. Create a virtual environment: python -m venv .venv
3. Activate it (Windows: .venv\Scripts\activate; macOS/Linux: source .venv/bin/activate).
4. Install packages: pip install -r requirements.txt
5. Copy .env.example to .env and set DISCORD_TOKEN.
6. Enable the bot's applications.commands scope and invite it with the permissions below.
7. Start it: python main.py
8. In Discord, run /templates, then /setup.

Never commit .env or share your bot token. If a token is exposed, reset it in the Discord Developer Portal immediately.

## Required Discord permissions

The bot needs Manage Channels and Manage Roles. The person running /setup needs Manage Server. Place the bot's highest role above the roles it must manage. Do not grant Administrator unless separately justified.

## Hosting

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for free and paid 24/7 options, exact run commands, environment variables, and operational trade-offs.

## Configuration

- DISCORD_TOKEN — required bot token, stored as a secret in your host.
- LOG_LEVEL — optional logging level; defaults to INFO.

## Current scope and limitations

This initial implementation creates starter layouts only. It does not yet provide a web dashboard, custom user-defined templates, ticketing, moderation automations, backups, or arbitrary role/member management. Discord API rate limits and the bot's role hierarchy still apply.

## Contributing

Issues and pull requests are welcome. Please test changes in a private test server before using them in a community server.
