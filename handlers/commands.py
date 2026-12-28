"""
Telegram command handlers: /start, /stop, /settings, /digest, /keywords, /help.
Includes inline keyboard menus for settings management.
"""

import logging
from typing import List

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.error import BadRequest
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
)

from database import db
from publisher.formatter import MessageFormatter

logger = logging.getLogger(__name__)
fmt = MessageFormatter()


# ── Command Handlers ──────────────────────────────────────────────────────

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start — register user and show welcome."""
    user = update.effective_user
    chat_id = update.effective_chat.id

    is_new = await db.upsert_user(chat_id, user.username)
    message = fmt.format_welcome()

    if not is_new:
        message = (
            "✅ <b>សូមស្វាគមន៍ត្រឡប់មកវិញ!</b>\n\n"
            "ការជាវរបស់អ្នកត្រូវបានដំណើរការឡើងវិញ។\n"
            "អ្នកនឹងទទួលសង្ខេបព័ត៌មានតាមកាលវិភាគម្ដងទៀត។\n\n"
            "ប្រើ /settings ដើម្បីពិនិត្យការកំណត់របស់អ្នក។"
        )

    await update.message.reply_text(message, parse_mode=ParseMode.HTML)
    logger.info("User %s (%d) started/reactivated", user.username, chat_id)


async def stop_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /stop — deactivate subscription."""
    chat_id = update.effective_chat.id
    await db.deactivate_user(chat_id)

    message = fmt.format_stop()
    await update.message.reply_text(message, parse_mode=ParseMode.HTML)
    logger.info("User %d stopped subscription", chat_id)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /help — show all available commands."""
    message = fmt.format_help()
    await update.message.reply_text(message, parse_mode=ParseMode.HTML)


async def settings_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /settings — show settings with inline keyboard."""
    chat_id = update.effective_chat.id
    user = await db.get_user(chat_id)

    if not user:
        await db.upsert_user(chat_id, update.effective_user.username)
        user = await db.get_user(chat_id)

    message = fmt.format_settings(user)
    keyboard = _build_settings_keyboard(user)

    await update.message.reply_text(
        message,
        parse_mode=ParseMode.HTML,
        reply_markup=keyboard,
    )


async def digest_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /digest — trigger an immediate news digest."""
    chat_id = update.effective_chat.id

    # Ensure user exists
    await db.upsert_user(chat_id, update.effective_user.username)

    await update.message.reply_text(
        "⏳ <b>កំពុងទាញយកព័ត៌មានថ្មីៗ...</b>\nសូមរង់ចាំមួយភ្លែត។",
        parse_mode=ParseMode.HTML,
    )

    # Trigger the news pipeline via context.bot_data
    # The actual pipeline is orchestrated in main.py
    if "trigger_digest" in context.bot_data:
        trigger_fn = context.bot_data["trigger_digest"]
        try:
            await trigger_fn(chat_id)
        except Exception as e:
            logger.error("Error triggering digest for %s: %s", chat_id, e)
            await context.bot.send_message(
                chat_id=chat_id,
                text="⚠️ សុំទោស មានបញ្ហាកើតឡើងពេលទាញយកព័ត៌មានថ្មីៗ។ សូមសាកល្បងម្ដងទៀតនៅពេលក្រោយ។",
                parse_mode=ParseMode.HTML,
            )
    else:
        # Fallback: fetch from DB cache
        articles = await db.get_recent_articles(hours=12, limit=10)
        if articles:
            message = fmt.format_digest(articles, "On-Demand")
        else:
            message = (
                "📋 <b>រកមិនឃើញអត្ថបទថ្មីៗទេ។</b>\n\n"
                "បូតអាចនឹងកំពុងប្រមូលព័ត៌មានដំបូង។\n"
                "សាកល្បងម្ដងទៀតក្នុងពេលប៉ុន្មាននាទី!"
            )
        await context.bot.send_message(
            chat_id=chat_id,
            text=message,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )


async def keywords_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /keywords — set or view keyword watchlist."""
    chat_id = update.effective_chat.id
    args = context.args

    user = await db.get_user(chat_id)
    if not user:
        await db.upsert_user(chat_id, update.effective_user.username)
        user = await db.get_user(chat_id)

    if not args:
        # Show current keywords
        current = user.get("keywords", "") or "មិនទាន់កំណត់"
        message = (
            "🏷 <b>បញ្ជីពាក្យគន្លឹះតាមដានរបស់អ្នក</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            f"\n"
            f"បច្ចុប្បន្ន: <code>{current}</code>\n"
            f"\n"
            f"<b>ដើម្បីកំណត់ពាក្យគន្លឹះ:</b>\n"
            f"<code>/keywords BTC, ETH, EUR/USD, Fed Rate</code>\n"
            f"\n"
            f"<b>ដើម្បីលុប:</b>\n"
            f"<code>/keywords clear</code>"
        )
    elif args[0].lower() == "clear":
        await db.update_user_settings(chat_id, keywords="")
        message = "🏷 ពាក្យគន្លឹះត្រូវបានលុប។ អ្នកនឹងទទួលព័ត៌មានទាំងអស់។"
    else:
        raw_text = " ".join(args)
        cleaned_list = [k.strip() for k in raw_text.split(",") if k.strip()]
        if not cleaned_list:
            cleaned_list = [k.strip() for k in args if k.strip()]
        keywords = ", ".join(cleaned_list)
        await db.update_user_settings(chat_id, keywords=keywords)
        message = f"🏷 ពាក្យគន្លឹះត្រូវបានធ្វើបច្ចុប្បន្នភាព: <code>{keywords}</code>"

    await update.message.reply_text(message, parse_mode=ParseMode.HTML)


async def scalp_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /scalp — get ICT PAC technical analysis."""
    chat_id = update.effective_chat.id
    args = context.args

    if not args:
        message = "⚠️ សូមបញ្ជាក់គូរូបិយប័ណ្ណ (ឧ. <code>/scalp BTCUSDT</code> ឬ <code>/scalp XAUUSD</code>)"
        await update.message.reply_text(message, parse_mode=ParseMode.HTML)
        return

    symbol = args[0].upper()
    await update.message.reply_text(
        f"⏳ <b>កំពុងវិភាគ {symbol} ដោយប្រើ ICT + PAC...</b>",
        parse_mode=ParseMode.HTML,
    )

    if "trigger_scalp" in context.bot_data:
        trigger_fn = context.bot_data["trigger_scalp"]
        try:
            await trigger_fn(chat_id, symbol)
        except Exception as e:
            logger.error("Error triggering scalp for %s: %s", symbol, e)
            await context.bot.send_message(
                chat_id=chat_id,
                text="⚠️ សុំទោស មានបញ្ហាកើតឡើងពេលវិភាគទិន្នន័យ។",
                parse_mode=ParseMode.HTML,
            )


# ── Callback Query Handlers (Inline Keyboard) ────────────────────────────

async def settings_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle inline keyboard button presses for settings."""
    query = update.callback_query
    await query.answer()

    chat_id = query.message.chat_id
    data = query.data

    user = await db.get_user(chat_id)
    if not user:
        return

    if data.startswith("toggle_cat_"):
        # Toggle a category
        category = data.replace("toggle_cat_", "")
        current_cats = set(
            cat.strip() for cat in user.get("categories", "").split(",") if cat.strip()
        )

        if category in current_cats:
            current_cats.discard(category)
        else:
            current_cats.add(category)

        # Ensure at least one category remains
        if not current_cats:
            current_cats.add("crypto")

        await db.update_user_settings(
            chat_id, categories=",".join(sorted(current_cats))
        )

    elif data.startswith("schedule_"):
        # Change digest schedule
        schedule = data.replace("schedule_", "")
        await db.update_user_settings(chat_id, digest_schedule=schedule)

    # Refresh the settings display
    user = await db.get_user(chat_id)
    message = fmt.format_settings(user)
    keyboard = _build_settings_keyboard(user)

    try:
        await query.edit_message_text(
            text=message,
            parse_mode=ParseMode.HTML,
            reply_markup=keyboard,
        )
    except BadRequest as e:
        if "message is not modified" not in str(e).lower():
            raise


# ── Keyboard Builder ─────────────────────────────────────────────────────

def _build_settings_keyboard(user: dict) -> InlineKeyboardMarkup:
    """Build an inline keyboard for settings management."""
    current_cats = set(
        cat.strip() for cat in user.get("categories", "").split(",") if cat.strip()
    )
    schedule = user.get("digest_schedule", "both")

    # Category toggles (Khmer labels)
    cat_buttons = []
    for cat, label in [("crypto", "₿ គ្រីបតូ"), ("forex", "💱 Forex"), ("merger", "🤝 M&A")]:
        check = "✅" if cat in current_cats else "❌"
        cat_buttons.append(
            InlineKeyboardButton(f"{check} {label}", callback_data=f"toggle_cat_{cat}")
        )

    # Schedule buttons (Khmer labels)
    schedule_buttons = []
    for sched, label in [
        ("both", "🌅🌙 ទាំងពីរ"),
        ("morning", "🌅 ព្រឹក"),
        ("evening", "🌙 ល្ងាច"),
        ("none", "❌ បិទ"),
    ]:
        marker = "◉" if sched == schedule else "○"
        schedule_buttons.append(
            InlineKeyboardButton(f"{marker} {label}", callback_data=f"schedule_{sched}")
        )

    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📂 — ប្រភេទ —", callback_data="noop")],
        cat_buttons,
        [InlineKeyboardButton("🔔 — កាលវិភាគ —", callback_data="noop")],
        schedule_buttons[:2],
        schedule_buttons[2:],
    ])


# ── Registration ──────────────────────────────────────────────────────────

async def _noop_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Silently acknowledge taps on section header buttons."""
    await update.callback_query.answer()


def register_command_handlers(app: Application):
    """Register all command handlers with the application."""
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("stop", stop_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("settings", settings_command))
    app.add_handler(CommandHandler("digest", digest_command))
    app.add_handler(CommandHandler("keywords", keywords_command))
    app.add_handler(CommandHandler("scalp", scalp_command))
    app.add_handler(CallbackQueryHandler(settings_callback, pattern=r"^(toggle_cat_|schedule_)"))
    app.add_handler(CallbackQueryHandler(_noop_callback, pattern=r"^noop$"))

    logger.info("Command handlers registered")
