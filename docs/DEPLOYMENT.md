# Deployment

The bot must stay connected to Discord Gateway; deploy it as a long-running worker, not a sleeping web service.

## Local / VPS
```bash
git clone https://github.com/Fire838393/discord-bot.git
cd discord-bot
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env and set DISCORD_TOKEN securely
python main.py
```

For systemd, use an absolute `WorkingDirectory`, point `ExecStart` to the virtualenv Python and keep `.env` readable only by the service user (`chmod 600 .env`). Set `Restart=always`. Never put the token in the unit file or repository.

## Hosting notes
A VPS or paid always-on worker is the dependable option. Free tiers, including free compute offers, may sleep, be reclaimed, have regional capacity limits or change terms. Verify current pricing and estimated costs before creating resources. This repository does not provision hosting automatically.
