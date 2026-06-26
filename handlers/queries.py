"""
Free-text query handler — interprets non-command messages as keyword searches.
Users can type any ticker or keyword to get relevant news instantly.
"""

import logging

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import Application, ContextTypes, MessageHandler, filters

from database import db
from publisher.formatter import MessageFormatter

logger = logging.getLogger(__name__)
fmt = MessageFormatter()

# Minimum query length to avoid accidental triggers
MIN_QUERY_LENGTH = 2

# Maximum results to return
MAX_RESULTS = 5


async def handle_text_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Handle free-text messages as keyword searches.

    Users can type any keyword, ticker, or phrase (e.g., "Ethereum", "EUR/USD",
    "Fed Rate") and receive the latest relevant articles.
    """
    message = update.message
    if not message or not message.text:
        return

    query = message.text.strip()

    # Ignore very short queries
    if len(query) < MIN_QUERY_LENGTH:
        return

    # Ignore messages that look like other bot commands
    if query.startswith("/"):
        return

    logger.info("Text query from %d: '%s'", update.effective_chat.id, query)

    # Show typing indicator
    await message.chat.send_action("typing")

    # Search in database cache
    articles = await db.search_articles(query, limit=MAX_RESULTS)

    # If no cached results, try to trigger a fresh fetch
    if not articles and "trigger_search" in context.bot_data:
        trigger_fn = context.bot_data["trigger_search"]
        try:
            articles = await trigger_fn(query)
        except Exception as e:
            logger.error("Error in keyword search for '%s': %s", query, e)
            articles = []

    # Format and send results
    response = fmt.format_search_results(query, articles)
    await message.reply_text(
        response,
        parse_mode=ParseMode.HTML,
        disable_web_page_preview=True,
    )


def register_query_handlers(app: Application):
    """Register the free-text query handler."""
    # This handler catches all text messages that are NOT commands
    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            handle_text_query,
        )
    )
    logger.info("Query handlers registered")
