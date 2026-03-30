Discord Badge Bot Setup for Mac

1. Copy .env.example and rename the copy to .env
2. Open .env and paste your bot token after DISCORD_TOKEN=
3. Open Terminal in this folder
4. Run:
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   python3 discord_badge_bot.py

Before starting the bot in Discord Developer Portal, make sure:
- Message Content Intent is enabled
- Server Members Intent is enabled
- The bot has permission to View Channels, Send Messages, Embed Links, Read Message History, and Use Application Commands

This package already has your badge and log channel IDs filled in.
