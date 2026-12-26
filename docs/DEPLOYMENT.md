# Running the bot 24/7

The bot is a long-running Discord Gateway client. It must keep an outbound WebSocket connection to Discord open. A normal website uptime check is not a substitute for a persistent worker.

## Option A — free (best-effort, not guaranteed)

### Oracle Cloud Always Free VM

Oracle documents Always Free compute resources, including eligible AMD Micro VMs and Ampere A1 resources. Availability depends on your home region and capacity. Oracle may reclaim an Always Free compute instance if it meets the provider's idle criteria over a 7-day period. This is a possible no-monthly-compute-cost route, **not an uptime guarantee**.

1. Create an Oracle Cloud account and choose your home region carefully.
2. Create an eligible Always Free Ubuntu VM. Check the console's estimated cost before creating it; do not select paid shapes or paid storage.
3. SSH into the VM.
4. Install Python, Git, and the project:
   \`\`\`bash
   sudo apt update
   sudo apt install -y git python3 python3-venv
   git clone https://github.com/Fire838393/discord-bot.git
   cd discord-bot
   python3 -m venv .venv
   . .venv/bin/activate
   pip install -r requirements.txt
   \`\`\`
5. Create a secret environment file:
   \`\`\`bash
   sudo mkdir -p /etc/discord-server-builder
   sudo nano /etc/discord-server-builder/bot.env
   \`\`\`
   Add DISCORD_TOKEN=YOUR_TOKEN and optionally LOG_LEVEL=INFO. Restrict access:
   \`\`\`bash
   sudo chmod 600 /etc/discord-server-builder/bot.env
   \`\`\`
6. Create a systemd service (replace the Linux username and absolute project path):
   \`\`\`ini
   [Unit]
   Description=Discord Server Builder Bot
   After=network-online.target
   Wants=network-online.target

   [Service]
   Type=simple
   User=ubuntu
   WorkingDirectory=/home/ubuntu/discord-bot
   EnvironmentFile=/etc/discord-server-builder/bot.env
   ExecStart=/home/ubuntu/discord-bot/.venv/bin/python /home/ubuntu/discord-bot/main.py
   Restart=always
   RestartSec=5

   [Install]
   WantedBy=multi-user.target
   \`\`\`
   Save it as /etc/systemd/system/discord-server-builder.service, then run:
   \`\`\`bash
   sudo systemctl daemon-reload
   sudo systemctl enable --now discord-server-builder
   sudo systemctl status discord-server-builder
   journalctl -u discord-server-builder -f
   \`\`\`

Oracle signup, regional capacity, account verification, and idle-reclamation policies can change. Monitor the billing page and VM state. Do not assume a free instance can never be reclaimed.

### Railway free tier

Railway's free tier is suitable for trying the deployment, but it has limited monthly usage and services may sleep when idle. A Discord bot needs a continuously running worker, so the free tier is not a dependable 24/7 solution. Railway's Hobby plan is paid (currently a $5/month minimum, credited toward usage; verify current pricing).

General deployment:
1. Create a Railway project and deploy this GitHub repository.
2. Set the start command to python main.py.
3. Add DISCORD_TOKEN in the service Variables tab.
4. Use a paid always-on plan if you need the worker to stay running continuously.

Do not use a periodic HTTP ping to evade a provider's sleep limits.

## Option B — paid (recommended for dependable operation)

Choose a small Linux VPS from a reputable provider. For this lightweight bot, a basic instance with 1 shared vCPU and 512 MB–1 GB RAM is generally a reasonable starting point; actual requirements depend on added features and number of servers. Compare current prices, region, bandwidth, backups, and support before buying.

1. Create an Ubuntu VPS and connect using SSH.
2. Follow Oracle steps 4–6 above (same Python setup, secret file, and systemd service).
3. Use the VPS provider's monitoring and backups.
4. Keep the operating system and Python dependencies updated.

A VPS is billed monthly and is not automatically risk-free: configure billing alerts, firewall/SSH access, and backups. A provider's SLA is not a promise that your bot's code will never fail.

## Option C — paid managed worker

A managed platform with an always-on worker/background service can be easier than administering a VPS. Render's Background Workers are continuously running but are not available on its free compute tier; paid compute services do not spin down. Check current prices before deployment.

## Troubleshooting

- **Bot offline:** check sudo systemctl status discord-server-builder and journalctl -u discord-server-builder -n 100.
- **Invalid token:** reset/copy the token in Discord Developer Portal and update the secret file; never paste it into GitHub or chat.
- **Slash commands missing:** wait briefly after first global sync, confirm the bot was invited with applications.commands, and check logs.
- **Missing permissions:** grant Manage Channels and Manage Roles, then move the bot role above the roles it manages.
- **VM stopped or reclaimed:** check the cloud console and provider policy; free compute is not guaranteed.
