"""
Telegram News Bot — Main Entry Point

Orchestrates the full pipeline:
  1. Journalist: Fetch news from RSS + Finnhub
  2. Composer: Dedup → Summarize → Sentiment
  3. Publisher: Format → Send to subscribers

Scheduling:
  - Every 15 min: Fetch + process new articles
  - 09:00 UTC: Morning digest
  - 21:00 UTC: Evening digest
"""

import asyncio
import logging
import sys
from datetime import time as dt_time
from datetime import timezone

from telegram.constants import ParseMode
from telegram.ext import ApplicationBuilder, ContextTypes

from config import config
from database import db
from composer.deduplicator import Deduplicator
from composer.summarizer import Summarizer
from journalist.rss_fetcher import RSSFetcher
from journalist.finnhub_fetcher import FinnhubFetcher
from journalist.sosovalue_fetcher import SosoValueFetcher
from journalist.market_fetcher import MarketFetcher
from publisher.formatter import MessageFormatter
from publisher.sender import Sender
from handlers.commands import register_command_handlers
from handlers.queries import register_query_handlers
from composer.technical_analyst import TechnicalAnalyst

# ── Logging Setup ─────────────────────────────────────────────────────────

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("bot.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)

# Reduce noise from HTTP libraries
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("aiohttp").setLevel(logging.WARNING)

# ── Module Instances ──────────────────────────────────────────────────────

rss_fetcher = RSSFetcher()
finnhub_fetcher = FinnhubFetcher()
sosovalue_fetcher = SosoValueFetcher()
market_fetcher = MarketFetcher()
deduplicator = Deduplicator()
summarizer = Summarizer()
technical_analyst = TechnicalAnalyst()
formatter = MessageFormatter()

_pipeline_lock = None

def _get_pipeline_lock():
    global _pipeline_lock
    if _pipeline_lock is None:
        _pipeline_lock = asyncio.Lock()
    return _pipeline_lock


# ── News Pipeline ─────────────────────────────────────────────────────────

async def run_news_pipeline(context: ContextTypes.DEFAULT_TYPE = None):
    """
    Full news pipeline: Fetch → Dedup → Summarize → Store.
    Called every 15 minutes by the job queue.
    """
    logger.info("━━━ Starting news pipeline ━━━")
    
    lock = _get_pipeline_lock()
    if lock.locked():
        logger.info("Pipeline already running. Waiting for it to finish...")
        
    async with lock:
        try:
            # ── Step 1: Fetch from all sources ──
            rss_articles = await rss_fetcher.fetch(max_age_hours=24)
            finnhub_articles = await finnhub_fetcher.fetch(max_age_hours=24)
            sosovalue_articles = await sosovalue_fetcher.fetch(max_age_hours=24)

            all_articles = rss_articles + finnhub_articles + sosovalue_articles
            logger.info("Fetched %d total articles (%d RSS, %d Finnhub, %d SosoValue)",
                         len(all_articles), len(rss_articles), len(finnhub_articles), len(sosovalue_articles))

            if not all_articles:
                logger.info("No articles fetched, pipeline complete")
                return []

            # ── Step 2: Local dedup (within batch) ──
            all_articles = Deduplicator.deduplicate_batch_local(all_articles)

            # ── Step 3: DB-level dedup (exact + semantic) ──
            novel_articles = await deduplicator.deduplicate(all_articles)

            if not novel_articles:
                logger.info("No novel articles after dedup, pipeline complete")
                return []

            # ── Step 4: AI summarization + sentiment ──
            processed_articles = []
            sem = asyncio.Semaphore(3)

            async def process_article(article, context_ref):
                async with sem:
                    try:
                        result = await summarizer.analyze(article.title, article.content)
                        impact = result.get("impact", "Medium")
                        
                        # Check config for minimum impact level
                        if impact == "Low":
                            logger.info("Skipping low-impact article: %s", article.title[:50])
                            return None

                        article.summary = result["summary"]
                        article.sentiment = result["sentiment"]
                        article.sentiment_score = result["sentiment_score"]

                        # Store in database
                        article_data = article.to_dict()
                        article_data["key_assets"] = result.get("key_assets", [])
                        article_data["khmer_title"] = result.get("khmer_title", "")
                        article_data["impact"] = impact
                        article_id = await db.insert_article(article_data)

                        if article_id:
                            article.article_id = article_id
                            article_data["id"] = article_id
                            article_data["age_display"] = article.age_display
                            
                            # Trigger channel broadcast for High impact news
                            if impact == "High" and config.telegram_channel_id and context_ref is not None:
                                sender = Sender(context_ref.bot)
                                await sender.send_to_channel(config.telegram_channel_id, article_data)

                            return article_data
                    except Exception as e:
                        logger.error("Failed to process article '%s': %s",
                                     article.title[:50], e)
                    return None

            tasks = [process_article(art, context) for art in novel_articles]
            results = await asyncio.gather(*tasks)
            
            for res in results:
                if res:
                    processed_articles.append(res)

            logger.info("━━━ Pipeline complete: %d articles processed ━━━",
                         len(processed_articles))
            return processed_articles

        except Exception as e:
            logger.error("News pipeline error: %s", e, exc_info=True)
            return []


# ── Scheduled Jobs ────────────────────────────────────────────────────────

async def periodic_fetch_job(context: ContextTypes.DEFAULT_TYPE):
    """Job: Fetch and process news every N minutes."""
    logger.info("⏰ Periodic fetch triggered")
    await run_news_pipeline(context)
    # Also clean up old articles
    await db.cleanup_old_articles()


async def morning_digest_job(context: ContextTypes.DEFAULT_TYPE):
    """Job: Send morning digest to all subscribers."""
    logger.info("🌅 Morning digest triggered")

    # Run pipeline first to ensure fresh content
    await run_news_pipeline(context)

    articles = await db.get_recent_articles(hours=12, limit=10, summarized_only=True)
    if articles:
        sender = Sender(context.bot)
        await sender.broadcast_digest(articles, "Morning")


async def evening_digest_job(context: ContextTypes.DEFAULT_TYPE):
    """Job: Send evening digest to all subscribers."""
    logger.info("🌙 Evening digest triggered")

    await run_news_pipeline(context)

    articles = await db.get_recent_articles(hours=12, limit=10, summarized_only=True)
    if articles:
        sender = Sender(context.bot)
        await sender.broadcast_digest(articles, "Evening")


async def periodic_scalping_job(context: ContextTypes.DEFAULT_TYPE):
    """Job: Analyze markets and send high-probability setups."""
    logger.info("📈 Periodic scalping job triggered")
    pairs = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "XAUUSD", "EURUSD", "GBPUSD", "SOLUSDT", "XRPUSDT"]
    
    for pair in pairs:
        try:
            csv_data = await market_fetcher.fetch_candles(pair)
            if csv_data:
                signal = await technical_analyst.analyze(pair, csv_data)
                if signal and signal.get("bias") != "Neutral" and config.telegram_channel_id:
                    message = formatter.format_trading_signal(signal)
                    await context.bot.send_message(
                        chat_id=config.telegram_channel_id,
                        text=message,
                        parse_mode=ParseMode.HTML
                    )
        except Exception as e:
            logger.error(f"Error in periodic scalping for {pair}: {e}")
        # brief pause between pairs
        await asyncio.sleep(2)


# ── On-Demand Triggers ────────────────────────────────────────────────────

async def trigger_digest_for_user(chat_id: int, bot=None):
    """Trigger an on-demand digest for a single user."""
    # Run pipeline for fresh content
    await run_news_pipeline()

    articles = await db.get_recent_articles(hours=12, limit=10, summarized_only=True)
    if articles:
        message = formatter.format_digest(articles, "On-Demand")
    else:
        message = (
            "📋 <b>រកមិនឃើញអត្ថបទថ្មីៗទេ។</b>\n\n"
            "បូតកំពុងប្រមូលព័ត៌មានដំបូង។\n"
            "សាកល្បងម្ដងទៀតក្នុងពេលប៉ុន្មាននាទី!"
        )

    if bot:
        await bot.send_message(
            chat_id=chat_id,
            text=message,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )


async def trigger_search(keyword: str):
    """Search for articles by keyword, fetching fresh if needed."""
    # First check DB cache
    articles = await db.search_articles(keyword, limit=5)

    if not articles:
        # Fetch fresh with keyword filter
        rss_articles = await rss_fetcher.fetch(keywords=[keyword], max_age_hours=24)
        finnhub_articles = await finnhub_fetcher.fetch(keywords=[keyword], max_age_hours=24)
        sosovalue_articles = await sosovalue_fetcher.fetch(keywords=[keyword], max_age_hours=24)
        all_articles = rss_articles + finnhub_articles + sosovalue_articles

        # Process the matching articles
        for article in all_articles[:5]:
            try:
                result = await summarizer.analyze(article.title, article.content)
                article.summary = result["summary"]
                article.sentiment = result["sentiment"]
                article.sentiment_score = result["sentiment_score"]

                article_data = article.to_dict()
                article_data["impact"] = result.get("impact", "Medium")
                article_data["khmer_title"] = result.get("khmer_title", "")
                article_data["key_assets"] = result.get("key_assets", [])
                article_id = await db.insert_article(article_data)
                if article_id:
                    article_data["id"] = article_id
            except Exception as e:
                logger.error("Search processing error: %s", e)

        # Re-query DB
        articles = await db.search_articles(keyword, limit=5)

    return articles


async def trigger_scalp_for_user(chat_id: int, symbol: str, bot=None):
    """Trigger an on-demand ICT/PAC scalping analysis for a user."""
    if bot:
        await bot.send_chat_action(chat_id=chat_id, action="typing")
        
    csv_data = await market_fetcher.fetch_candles(symbol)
    if not csv_data:
        if bot:
            await bot.send_message(chat_id=chat_id, text=f"⚠️ រកមិនឃើញទិន្នន័យទីផ្សារសម្រាប់ {symbol} ទេ។", parse_mode=ParseMode.HTML)
        return
        
    signal = await technical_analyst.analyze(symbol, csv_data)
    if not signal:
        if bot:
            await bot.send_message(chat_id=chat_id, text=f"⚠️ ការវិភាគសម្រាប់ {symbol} បានបរាជ័យ។ ទីផ្សារអាចនឹងមិនច្បាស់លាស់។", parse_mode=ParseMode.HTML)
        return
        
    message = formatter.format_trading_signal(signal)
    if bot:
        await bot.send_message(chat_id=chat_id, text=message, parse_mode=ParseMode.HTML)


# ── Error Handler ─────────────────────────────────────────────────────────

async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    """Global error handler for the bot."""
    logger.error("Unhandled exception: %s", context.error, exc_info=context.error)

    # Try to notify the user
    if update and hasattr(update, "effective_chat"):
        try:
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text="⚠️ មានបញ្ហាកើតឡើងពេលដំណើរការសំណើរបស់អ្នក។ សូមព្យាយាមម្ដងទៀត។",
                parse_mode=ParseMode.HTML,
            )
        except Exception:
            pass


# ── Application Lifecycle ─────────────────────────────────────────────────

async def post_init(application):
    """Called after the application is initialized."""
    await db.connect()

    # Store trigger functions in bot_data for handlers to access
    application.bot_data["trigger_digest"] = lambda chat_id: trigger_digest_for_user(
        chat_id, application.bot
    )
    application.bot_data["trigger_search"] = trigger_search
    application.bot_data["trigger_scalp"] = lambda chat_id, sym: trigger_scalp_for_user(
        chat_id, sym, application.bot
    )

    logger.info("Bot initialized and database connected")


async def post_shutdown(application):
    """Called when the application shuts down."""
    await db.close()
    logger.info("Bot shut down gracefully")


# ── Main ──────────────────────────────────────────────────────────────────

def main():
    """Build and run the Telegram bot application."""
    # Ensure there is an event loop in the main thread (required for Python 3.14+)
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

    # Validate configuration
    errors = config.validate()
    if errors:
        for err in errors:
            logger.error("Config error: %s", err)
        logger.error("Fix the above errors in your .env file and restart.")
        sys.exit(1)

    logger.info("Starting Telegram News Bot...")
    logger.info("LLM Provider: %s", config.llm_provider)
    logger.info("RSS Feeds: %d configured", len(config.rss_feeds))
    logger.info("Finnhub: %s", "enabled" if config.finnhub_api_key else "disabled")
    logger.info("Fetch interval: %d minutes", config.fetch_interval_minutes)
    logger.info("Digest times: %02d:00 UTC (morning), %02d:00 UTC (evening)",
                config.morning_digest_hour, config.evening_digest_hour)

    # Build application
    app = (
        ApplicationBuilder()
        .token(config.telegram_bot_token)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )

    # Register handlers
    register_command_handlers(app)
    register_query_handlers(app)

    # Register error handler
    app.add_error_handler(error_handler)

    # Schedule periodic jobs
    job_queue = app.job_queue

    # Periodic news fetch (every N minutes)
    job_queue.run_repeating(
        periodic_fetch_job,
        interval=config.fetch_interval_minutes * 60,
        first=30,  # Start 30 seconds after boot
        name="periodic_fetch",
    )

    # Morning digest
    job_queue.run_daily(
        morning_digest_job,
        time=dt_time(hour=config.morning_digest_hour, minute=0, tzinfo=timezone.utc),
        name="morning_digest",
    )

    # Evening digest
    job_queue.run_daily(
        evening_digest_job,
        time=dt_time(hour=config.evening_digest_hour, minute=0, tzinfo=timezone.utc),
        name="evening_digest",
    )

    # Periodic scalping signal (every 1 hour)
    job_queue.run_repeating(
        periodic_scalping_job,
        interval=3600,
        first=60, # Start 1 minute after boot
        name="periodic_scalping",
    )

    logger.info("All jobs scheduled. Starting polling...")

    # Run the bot
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
