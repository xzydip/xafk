# XZY AFK Discord Bot — 5 Normal AFK Bots (Minecraft Java 26.2)

All five slots are normal offline/cracked Minecraft bots. There is no AI/Gemini dependency or AI command.

## Features
- `/bot botnum serverip port` starts any bot 1–5.
- Bots continuously change movement direction and periodically jump while connected.
- If the server is offline, the bot keeps retrying. If kicked, disconnected, or network-dropped, it reconnects automatically.
- Reconnect retry delay is fixed at 5 seconds (maximum).
- `/leave botnum` disables reconnect for that slot; `/leaveall` stops all five.
- `/status`, `/cmds`, and Owner-only `/admin add`, `/admin remove`, `/admin list`.
- Admins persist in `admins.json`.

## Requirements
- Python 3.10+
- Node.js 22+
- Minecraft Java 26.2 server reachable from VPS and configured for offline/cracked login (`online-mode=false`).
- Use only on a server you own or are authorized to access. Whitelist each username if required. The bot does not bypass server rules, whitelist, anti-cheat or protections.

The runtime uses a community Mineflayer 26.2 build. Compatibility depends on the exact server software/plugins; test on a server you control before unattended use. Continuous movement is a simple randomized input pattern; obstacles or server plugins may prevent actual displacement.

## Install (Ubuntu/Debian)
```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip curl
apt install git -y
git clone https://github.com/xzydip/xafk.git
cd xafk
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
npm install
cp .env.example .env
nano .env
python bot.py
```

Set `DISCORD_TOKEN` and your numeric Discord user ID in `OWNER_IDS`. No Gemini key is needed. Keep `.env` private and preserve `admins.json` when updating.

## Commands
- `/bot botnum serverip port` — start a bot (1–5)
- `/leave botnum` — stop one bot and its retry loop
- `/leaveall` — stop all five
- `/status` — show current states
- `/cmds` — command help
- `/admin add user`, `/admin remove user`, `/admin list` — Owner only

**Important:** If the Minecraft server stays offline, the bot will keep attempting to connect until `/leave`/`/leaveall` is used or the Discord process is stopped. Respect your server's connection limits and rules; repeated reconnects may be rate-limited or blocked by server operators.
