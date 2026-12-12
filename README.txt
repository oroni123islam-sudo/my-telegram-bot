GUILD GLORY TELEGRAM BOT

Included:
- bot.py: Telegram bot source code
- requirements.txt: Python dependency

CONFIGURATION:
1. Create a bot using @BotFather and copy its token.
2. Open bot.py and replace PASTE_YOUR_BOT_TOKEN_HERE with your token.
3. Channel invite link is already set to: https://t.me/+pV8fZmFufr1iMGM1
4. Add the bot as an administrator in the channel so it can check membership.
5. Keep ADMIN_ID and CHANNEL_ID as supplied, unless you need to change them.

INSTALL (Termux):
pkg update
pkg install python
pip install -r requirements.txt
python bot.py

RULES:
- Channel membership is required.
- A successful new referral earns 1 coin, paid once after membership verification.
- An order costs 3 coins.
- The user submits a 5-20 digit Guild UID.
- Admin receives the order and can mark it completed.
- Admin can add coins with: /addcoin USER_ID AMOUNT
- User can cancel UID entry with: /cancel

IMPORTANT:
- Never share your bot token.
- The SQLite database file guild_glory.db is created automatically beside bot.py.
- This is a starter implementation. Test with a private test channel and test accounts before accepting real orders.
