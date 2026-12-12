
import os
import logging
import sqlite3
from pathlib import Path

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup
)
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters
)

# ==================================================
#                 CONFIGURATION
# ==================================================

TOKEN = os.getenv("BOT_TOKEN", "9217791718:AAHXPDlbhE8TFHiNfbeEaQykmbxjV9U-TMM
ADMIN_ID = 6489054082
ADMIN_ID = 7413794274
CHANNEL_ID = --1003421316844

CHANNEL_JOIN_URL = "https://t.me/+pV8fZmFufr1iMGM1"
SUPPORT_URL = "https://t.me/oggy_dadu71"

ORDER_COST = 3
GLORY_PER_ORDER = 4
REFERRAL_REWARD = 1

DB_PATH = Path(__file__).with_name("guild_glory.db")

# ==================================================
#                    LOGGING
# ==================================================

logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

logger = logging.getLogger(__name__)

# ==================================================
#                    DATABASE
# ==================================================

db = sqlite3.connect(
    DB_PATH,
    check_same_thread=False,
    timeout=30
)

db.row_factory = sqlite3.Row
db.execute("PRAGMA journal_mode=WAL")
db.execute("PRAGMA busy_timeout=30000")

db.executescript("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    coins INTEGER NOT NULL DEFAULT 0,
    referred_by INTEGER,
    referral_paid INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    guild_uid TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Pending',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
""")

db.commit()

# ==================================================
#                 DATABASE FUNCTIONS
# ==================================================

def get_user(user_id):
    return db.execute(
        "SELECT * FROM users WHERE user_id = ?",
        (user_id,)
    ).fetchone()


def ensure_user(user_id, referrer_id=None):

    if get_user(user_id):
        return

    if (
        not referrer_id
        or referrer_id == user_id
        or not get_user(referrer_id)
    ):
        referrer_id = None

    db.execute("""
        INSERT OR IGNORE INTO users
        (user_id, referred_by)
        VALUES (?, ?)
    """, (user_id, referrer_id))

    db.commit()


def get_balance(user_id):
    user = get_user(user_id)
    return int(user["coins"]) if user else 0


def get_stats():

    return {
        "users": db.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0],

        "coins": db.execute(
            "SELECT COALESCE(SUM(coins), 0) FROM users"
        ).fetchone()[0],

        "orders": db.execute(
            "SELECT COUNT(*) FROM orders"
        ).fetchone()[0],

        "pending": db.execute(
            "SELECT COUNT(*) FROM orders WHERE status='Pending'"
        ).fetchone()[0],

        "completed": db.execute(
            "SELECT COUNT(*) FROM orders WHERE status='Completed'"
        ).fetchone()[0]
    }


# ==================================================
#                  REFERRAL SYSTEM
# ==================================================

async def pay_referral_if_due(user_id, context):

    db.execute("BEGIN IMMEDIATE")

    try:

        user = get_user(user_id)

        if (
            not user
            or not user["referred_by"]
            or user["referral_paid"]
        ):
            db.commit()
            return

        referrer_id = user["referred_by"]

        result = db.execute("""
            UPDATE users
            SET referral_paid = 1
            WHERE user_id = ?
            AND referral_paid = 0
        """, (user_id,))

        if result.rowcount == 1:

            db.execute("""
                UPDATE users
                SET coins = coins + ?
                WHERE user_id = ?
            """, (REFERRAL_REWARD, referrer_id))

        db.commit()

        if result.rowcount == 1:
            try:
                await context.bot.send_message(
                    referrer_id,
                    f"🎉 Successful Referral!\n\n"
                    f"🎁 Reward: {REFERRAL_REWARD} Coins"
                )
            except Exception:
                logger.exception("Referral notification failed")

    except Exception:
        db.rollback()
        logger.exception("Referral payment failed")


# ==================================================
#               CHANNEL VERIFICATION
# ==================================================

async def is_channel_member(bot, user_id):

    try:

        member = await bot.get_chat_member(
            CHANNEL_ID,
            user_id
        )

        return (
            member.status in ("member", "administrator", "creator")
            or (
                member.status == "restricted"
                and member.is_member
            )
        )

    except Exception:
        logger.exception("Channel verification failed")
        return False


def join_keyboard():

    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "📢 JOIN CHANNEL",
                url=CHANNEL_JOIN_URL
            )
        ],
        [
            InlineKeyboardButton(
                "✅ VERIFY MEMBERSHIP",
                callback_data="check_join"
            )
        ]
    ])


async def require_membership(update, context):

    user_id = update.effective_user.id

    if not await is_channel_member(context.bot, user_id):

        await update.effective_message.reply_text(
            "⚠️ CHANNEL VERIFICATION REQUIRED\n\n"
            "বট ব্যবহার করতে প্রথমে আমাদের "
            "Telegram Channel Join করুন।",
            reply_markup=join_keyboard()
        )

        return False

    await pay_referral_if_due(user_id, context)

    return True


# ==================================================
#                    MAIN MENU
# ==================================================

def main_menu():

    return InlineKeyboardMarkup([

        [
            InlineKeyboardButton(
                "🛒 ORDER GLORY",
                callback_data="order"
            )
        ],

        [
            InlineKeyboardButton(
                "💰 MY WALLET",
                callback_data="account"
            ),
            InlineKeyboardButton(
                "🔗 REFER & EARN",
                callback_data="refer"
            )
        ],

        [
            InlineKeyboardButton(
                "📦 MY ORDERS",
                callback_data="orders"
            ),
            InlineKeyboardButton(
                "🏆 GLORY INFO",
                callback_data="info"
            )
        ],

        [
            InlineKeyboardButton(
                "📞 SUPPORT",
                url=SUPPORT_URL
            )
        ]

    ])


async def show_menu(update, context):

    user = update.effective_user

    await update.effective_message.reply_text(

        "━━━━━━━━━━━━━━━━━━━━━━\n"
        "       🎮 GUILD GLORY STORE\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n\n"

        f"👋 Welcome, {user.first_name}!\n\n"

        "🔥 আপনার Guild Glory বাড়ানোর "
        "সুবিধা এখন এক জায়গায়!\n\n"

        "💎 OUR SPECIAL OFFER\n"
        f"🛒 {ORDER_COST} Coins = "
        f"{GLORY_PER_ORDER} Guild Glory\n\n"

        f"💰 Your Balance: {get_balance(user.id)} Coins\n\n"

        "👇 নিচের Dashboard থেকে Service নিন।",

        reply_markup=main_menu()

    )


# ==================================================
#                    START
# ==================================================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):

    user_id = update.effective_user.id

    referrer_id = None

    if context.args:

        argument = context.args[0]

        if argument.startswith("ref_"):

            try:
                referrer_id = int(argument[4:])
            except ValueError:
                pass

    ensure_user(user_id, referrer_id)

    if not await require_membership(update, context):
        return

    await show_menu(update, context)


# ==================================================
#                    CANCEL
# ==================================================

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):

    context.user_data["waiting_guild_uid"] = False

    await update.message.reply_text(
        "❌ Order Request Cancelled."
    )


# ==================================================
#                   ADMIN DASHBOARD
# ==================================================

def admin_keyboard():

    return InlineKeyboardMarkup([

        [
            InlineKeyboardButton(
                "📊 STATISTICS",
                callback_data="admin_stats"
            )
        ],

        [
            InlineKeyboardButton(
                "⏳ PENDING ORDERS",
                callback_data="admin_pending"
            )
        ],

        [
            InlineKeyboardButton(
                "👥 TOTAL USERS",
                callback_data="admin_users"
            )
        ],

        [
            InlineKeyboardButton(
                "🔄 REFRESH",
                callback_data="admin_dashboard"
            )
        ]

    ])


async def admin_dashboard(update, context):

    if update.effective_user.id != ADMIN_ID:
        return

    stats = get_stats()

    await update.effective_message.reply_text(

        "━━━━━━━━━━━━━━━━━━━━━━\n"
        "       👑 ADMIN DASHBOARD\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n\n"

        f"👥 Total Users: {stats['users']}\n"
        f"💰 Total User Coins: {stats['coins']}\n\n"

        f"📦 Total Orders: {stats['orders']}\n"
        f"⏳ Pending Orders: {stats['pending']}\n"
        f"✅ Completed Orders: {stats['completed']}\n\n"

        "━━━━━━━━━━━━━━━━━━━━━━\n"
        "ADMIN COMMANDS\n\n"

        "/addcoin USER_ID AMOUNT\n"
        "/addallcoin AMOUNT\n"
        "/broadcast MESSAGE\n\n"

        "━━━━━━━━━━━━━━━━━━━━━━",

        reply_markup=admin_keyboard()

    )


# ==================================================
#                 ADMIN COIN SYSTEM
# ==================================================

async def addcoin(update, context):

    if update.effective_user.id != ADMIN_ID:
        return

    if len(context.args) != 2:

        await update.message.reply_text(
            "ব্যবহার:\n/addcoin USER_ID AMOUNT"
        )
        return

    try:

        target_id = int(context.args[0])
        amount = int(context.args[1])

        if amount <= 0 or not get_user(target_id):
            raise ValueError

        db.execute("""
            UPDATE users
            SET coins = coins + ?
            WHERE user_id = ?
        """, (amount, target_id))

        db.commit()

        await update.message.reply_text(
            "✅ COINS ADDED!\n\n"
            f"👤 User: {target_id}\n"
            f"💰 Added: {amount}\n"
            f"💳 New Balance: {get_balance(target_id)}"
        )

        try:
            await context.bot.send_message(
                target_id,
                f"🎉 Admin আপনার Wallet-এ "
                f"{amount} Coins যোগ করেছেন!"
            )
        except Exception:
            logger.exception("User notification failed")

    except ValueError:

        await update.message.reply_text(
            "❌ সঠিক User ID এবং Amount দিন।"
        )


async def addallcoin(update, context):

    if update.effective_user.id != ADMIN_ID:
        return

    if len(context.args) != 1:

        await update.message.reply_text(
            "ব্যবহার:\n/addallcoin AMOUNT"
        )
        return

    try:

        amount = int(context.args[0])

        if amount <= 0:
            raise ValueError

        db.execute("BEGIN IMMEDIATE")

        result = db.execute("""
            UPDATE users
            SET coins = coins + ?
        """, (amount,))

        total = result.rowcount

        db.commit()

        await update.message.reply_text(
            "🎉 BULK COIN DISTRIBUTION SUCCESS!\n\n"
            f"👥 Total Users: {total}\n"
            f"💰 Each User Received: {amount} Coins"
        )

    except ValueError:

        db.rollback()

        await update.message.reply_text(
            "❌ সঠিক Amount দিন।"
        )

    except Exception:

        db.rollback()
        logger.exception("Bulk coin distribution failed")

        await update.message.reply_text(
            "⚠️ Coin Distribution Failed."
        )


# ==================================================
#                  BROADCAST SYSTEM
# ==================================================

async def broadcast(update, context):

    if update.effective_user.id != ADMIN_ID:
        return

    message = " ".join(context.args).strip()

    if not message:

        await update.message.reply_text(
            "ব্যবহার:\n/broadcast আপনার মেসেজ"
        )
        return

    users = db.execute(
        "SELECT user_id FROM users"
    ).fetchall()

    success = 0
    failed = 0

    for user in users:

        try:

            await context.bot.send_message(
                user["user_id"],
                "📢 OFFICIAL ANNOUNCEMENT\n\n" + message
            )

            success += 1

        except Exception:

            failed += 1

    await update.message.reply_text(
        "📢 BROADCAST FINISHED\n\n"
        f"✅ Sent: {success}\n"
        f"❌ Failed: {failed}"
    )


# ==================================================
#                  BUTTON HANDLER
# ==================================================

async def buttons(update, context):

    query = update.callback_query

    await query.answer()

    user_id = query.from_user.id
    data = query.data

    # ADMIN ONLY BUTTONS

    if data.startswith("admin_") or data.startswith("complete_"):

        if user_id != ADMIN_ID:

            await query.answer(
                "Not Authorized!",
                show_alert=True
            )
            return

        if data == "admin_dashboard":
            stats = get_stats()

            await query.message.reply_text(
                "👑 ADMIN DASHBOARD\n\n"
                f"👥 Users: {stats['users']}\n"
                f"💰 Coins: {stats['coins']}\n"
                f"📦 Orders: {stats['orders']}\n"
                f"⏳ Pending: {stats['pending']}\n"
                f"✅ Completed: {stats['completed']}",
                reply_markup=admin_keyboard()
            )
            return

        if data == "admin_stats":
            await query.message.reply_text(
                f"📊 STATISTICS\n\n"
                f"Users: {get_stats()['users']}\n"
                f"Total Coins: {get_stats()['coins']}\n"
                f"Orders: {get_stats()['orders']}"
            )
            return

        if data == "admin_users":

            users = db.execute("""
                SELECT user_id, coins
                FROM users
                ORDER BY user_id DESC
                LIMIT 20
            """).fetchall()

            message = "👥 RECENT USERS\n\n"

            for user in users:
                message += (
                    f"ID: {user['user_id']}\n"
                    f"Coins: {user['coins']}\n"
                    "━━━━━━━━━━━━━━\n"
                )

            await query.message.reply_text(message)
            return

        if data == "admin_pending":

            orders = db.execute("""
                SELECT id, user_id, guild_uid
                FROM orders
                WHERE status = 'Pending'
                ORDER BY id DESC
                LIMIT 10
            """).fetchall()

            if not orders:

                await query.message.reply_text(
                    "🎉 No Pending Orders!"
                )
                return

            for order in orders:

                keyboard = InlineKeyboardMarkup([[
                    InlineKeyboardButton(
                        "✅ COMPLETE",
                        callback_data=f"complete_{order['id']}"
                    )
                ]])

                await query.message.reply_text(

                    f"📦 ORDER #{order['id']}\n\n"
                    f"👤 User: {order['user_id']}\n"
                    f"🎮 UID: {order['guild_uid']}\n"
                    f"💎 Glory: {GLORY_PER_ORDER}\n"
                    f"⏳ Status: Pending",

                    reply_markup=keyboard
                )

            return

        if data.startswith("complete_"):

            try:
                order_id = int(data.split("_", 1)[1])
            except ValueError:
                return

            db.execute("BEGIN IMMEDIATE")

            try:

                order = db.execute("""
                    SELECT user_id, status
                    FROM orders
                    WHERE id = ?
                """, (order_id,)).fetchone()

                if not order:
                    db.commit()
                    await query.message.reply_text(
                        "❌ Order Not Found."
                    )
                    return

                if order["status"] != "Pending":
                    db.commit()
                    await query.message.reply_text(
                        "⚠️ Order Already Processed."
                    )
                    return

                db.execute("""
                    UPDATE orders
                    SET status = 'Completed'
                    WHERE id = ?
                    AND status = 'Pending'
                """, (order_id,))

                db.commit()

            except Exception:

                db.rollback()
                logger.exception("Order completion failed")
                return

            try:
                await context.bot.send_message(
                    order["user_id"],
                    f"🎉 আপনার Order #{order_id} Completed!\n\n"
                    f"💎 Guild Glory: {GLORY_PER_ORDER}\n"
                    "ধন্যবাদ আমাদের Service ব্যবহার করার জন্য।"
                )
            except Exception:
                logger.exception("Order notification failed")

            await query.edit_message_text(
                f"✅ ORDER #{order_id} COMPLETED!"
            )

            return

    # NORMAL USER BUTTONS

    if data == "check_join":

        if not await is_channel_member(context.bot, user_id):

            await query.message.reply_text(
                "❌ আপনি এখনো Channel Member নন।",
                reply_markup=join_keyboard()
            )
            return

        await pay_referral_if_due(user_id, context)

        await query.message.reply_text(
            "✅ CHANNEL VERIFIED!"
        )

        await show_menu(update, context)
        return

    if not await require_membership(update, context):
        return

    if data == "account":

        await query.message.reply_text(
            "👤 MY WALLET\n\n"
            f"🆔 User ID: {user_id}\n"
            f"💰 Balance: {get_balance(user_id)} Coins\n"
            f"🛒 Order Cost: {ORDER_COST} Coins"
        )

    elif data == "info":

        await query.message.reply_text(
            "🏆 GUILD GLORY SERVICE\n\n"
            "আমাদের Store-এর মাধ্যমে Guild Glory "
            "বাড়ানোর Order করতে পারবেন।\n\n"
            f"💰 Price: {ORDER_COST} Coins\n"
            f"💎 Receive: {GLORY_PER_ORDER} Glory\n\n"
            "⏳ Order Admin দ্বারা Process করা হবে।\n\n"
            "📞 Support: @ALAMIN_OFC"
        )

    elif data == "refer":

        bot_info = await context.bot.get_me()

        link = (
            f"https://t.me/{bot_info.username}"
            f"?start=ref_{user_id}"
        )

        await query.message.reply_text(
            "🔗 REFER & EARN\n\n"
            "বন্ধুদের আপনার Referral Link পাঠান।\n\n"
            f"🎁 Reward: {REFERRAL_REWARD} Coin\n\n"
            f"🔗 Your Link:\n{link}"
        )

    elif data == "order":

        if get_balance(user_id) < ORDER_COST:

            await query.message.reply_text(
                "❌ INSUFFICIENT BALANCE!\n\n"
                f"💰 Balance: {get_balance(user_id)}\n"
                f"🛒 Required: {ORDER_COST} Coins"
            )
            return

        context.user_data["waiting_guild_uid"] = True

        await query.message.reply_text(
            "━━━━━━━━━━━━━━━━━━━━\n"
            "       🎮 NEW ORDER\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            f"💰 Cost: {ORDER_COST} Coins\n"
            f"💎 Receive: {GLORY_PER_ORDER} Guild Glory\n\n"
            "📝 আপনার Guild UID পাঠান।\n\n"
            "❌ Cancel: /cancel"
        )

    elif data == "orders":

        orders = db.execute("""
            SELECT id, guild_uid, status, created_at
            FROM orders
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT 10
        """, (user_id,)).fetchall()

        if not orders:

            await query.message.reply_text(
                "📦 আপনার কোনো Order নেই।"
            )
            return

        message = "📦 MY ORDER HISTORY\n\n"

        for order in orders:

            message += (
                f"🆔 Order: #{order['id']}\n"
                f"🎮 UID: {order['guild_uid']}\n"
                f"📌 Status: {order['status']}\n"
                f"📅 Date: {order['created_at']}\n"
                "━━━━━━━━━━━━━━━━\n"
            )

        await query.message.reply_text(message)


# ==================================================
#                RECEIVE GUILD UID
# ==================================================

async def receive_guild_uid(update, context):

    if not context.user_data.get("waiting_guild_uid"):
        return

    if not await require_membership(update, context):
        context.user_data["waiting_guild_uid"] = False
        return

    user_id = update.effective_user.id
    guild_uid = (update.message.text or "").strip()

    if not guild_uid.isdigit() or not 5 <= len(guild_uid) <= 20:

        await update.message.reply_text(
            "❌ Invalid Guild UID!\n"
            "৫ থেকে ২০ সংখ্যার সঠিক UID দিন।"
        )
        return

    try:

        db.execute("BEGIN IMMEDIATE")

        result = db.execute("""
            UPDATE users
            SET coins = coins - ?
            WHERE user_id = ?
            AND coins >= ?
        """, (ORDER_COST, user_id, ORDER_COST))

        if result.rowcount != 1:

            db.rollback()
            context.user_data["waiting_guild_uid"] = False

            await update.message.reply_text(
                "❌ আপনার পর্যাপ্ত Coins নেই।"
            )
            return

        cursor = db.execute("""
            INSERT INTO orders (user_id, guild_uid)
            VALUES (?, ?)
        """, (user_id, guild_uid))

        order_id = cursor.lastrowid

        db.commit()

    except Exception:

        db.rollback()
        logger.exception("Order creation failed")

        await update.message.reply_text(
            "⚠️ Order তৈরি হয়নি। আবার চেষ্টা করুন।"
        )
        return

    context.user_data["waiting_guild_uid"] = False

    await update.message.reply_text(

        "━━━━━━━━━━━━━━━━━━━━━━\n"
        "       ✅ ORDER SUBMITTED\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n\n"

        f"🆔 Order ID: #{order_id}\n"
        f"🎮 Guild UID: {guild_uid}\n"
        f"💎 Glory: {GLORY_PER_ORDER}\n"
        f"💰 Deducted: {ORDER_COST} Coins\n"
        f"💳 Balance: {get_balance(user_id)} Coins\n\n"

        "⏳ Status: Pending\n\n"
        "ধন্যবাদ GUILD GLORY STORE ব্যবহার করার জন্য।"

    )

    admin_keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton(
            "✅ COMPLETE ORDER",
            callback_data=f"complete_{order_id}"
        )
    ]])

    try:

        await context.bot.send_message(

            ADMIN_ID,

            "📦 NEW ORDER RECEIVED!\n\n"
            f"🆔 Order: #{order_id}\n"
            f"👤 User: {user_id}\n"
            f"🎮 UID: {guild_uid}\n"
            f"💎 Glory: {GLORY_PER_ORDER}\n"
            f"💰 Cost: {ORDER_COST} Coins",

            reply_markup=admin_keyboard
        )

    except Exception:
        logger.exception("Admin notification failed")


# ==================================================
#                     MAIN
# ==================================================

def main():

    if not TOKEN:
        raise SystemExit(
            "BOT_TOKEN Environment Variable সেট করুন!"
        )

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("cancel", cancel))

    app.add_handler(CommandHandler("admin", admin_dashboard))
    app.add_handler(CommandHandler("addcoin", addcoin))
    app.add_handler(CommandHandler("addallcoin", addallcoin))
    app.add_handler(CommandHandler("broadcast", broadcast))

    app.add_handler(CallbackQueryHandler(buttons))

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            receive_guild_uid
        )
    )

    logger.info("GUILD GLORY STORE STARTED!")

    app.run_polling()


if __name__ == "__main__":
    main()
