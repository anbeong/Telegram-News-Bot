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
from datetime import datetime, timedelta, timezone, time as dt_time
from logging.handlers import RotatingFileHandler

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
        RotatingFileHandler("bot.log", maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8"),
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
_last_channel_broadcast_time = None


# Impact level ordering (used to enforce config.min_impact_level)
IMPACT_LEVELS = {"Low": 0, "Medium": 1, "High": 2}


def _impact_below_minimum(impact: str) -> bool:
    """Return True if the impact level is below the configured minimum."""
    impact_value = IMPACT_LEVELS.get(impact, IMPACT_LEVELS["Medium"])
    min_value = IMPACT_LEVELS.get(config.min_impact_level, IMPACT_LEVELS["Medium"])
    return impact_value < min_value


_MARKET_KEYWORDS = (
    "bitcoin", "btc", "ethereum", "eth", "crypto", "solana", "sol", "xrp", "bnb",
    "stablecoin", "usdt", "usdc", "defi", "blockchain", "binance", "coinbase", "etf",
    "sec", "cftc", "token", "altcoin", "mining", "wallet", "hack", "exploit",
    "forex", "usd", "eur", "gbp", "jpy", "aud", "cad", "chf", "dollar", "euro", "yen",
    "gold", "xau", "silver", "xag", "oil", "wti", "brent", "commodity",
    "fed", "federal reserve", "fomc", "ecb", "boj", "boe", "interest rate", "rate cut",
    "rate hike", "inflation", "cpi", "ppi", "nfp", "payroll", "gdp", "treasury",
    "yield", "tariff", "sanction", "recession", "central bank", "bank of", "macro",
    "nasdaq", "s&p", "sp500", "dow", "stock", "nyse",
)


def _is_relevant_market_news(title: str, content: str, source: str = "") -> bool:
    """Fast local pre-filter to skip clearly irrelevant articles before spending LLM tokens."""
    src = (source or "").lower()
    # Dedicated crypto/forex RSS feeds are always relevant
    if any(s in src for s in ("coindesk", "cointelegraph", "cryptoslate", "bitcoin", "the block", "forexlive", "kitco", "sosovalue", "forex", "crypto")):
        return True
    text = f"{title} {content}".lower()
    return any(kw in text for kw in _MARKET_KEYWORDS)


def _get_pipeline_lock():
    global _pipeline_lock
    if _pipeline_lock is None:
        _pipeline_lock = asyncio.Lock()
    return _pipeline_lock


async def _broadcast_high_impact_to_channel(bot, high_impact_articles: list):
    """Broadcast up to channel_broadcast_limit high-impact articles with cooldown."""
    global _last_channel_broadcast_time
    now = datetime.now(timezone.utc)

    if _last_channel_broadcast_time:
        elapsed = now - _last_channel_broadcast_time
        if elapsed < timedelta(minutes=config.channel_cooldown_minutes):
            logger.info(
                "Skipping channel broadcast: cooldown active (%d min setting, elapsed %.1f min)",
                config.channel_cooldown_minutes,
                elapsed.total_seconds() / 60,
            )
            return

    # Sort by sentiment score descending, pick the top articles up to limit
    sorted_articles = sorted(
        high_impact_articles,
        key=lambda a: a.get("sentiment_score", 0.5),
        reverse=True,
    )
    to_send = sorted_articles[: config.channel_broadcast_limit]

    sender = Sender(bot)
    sent = 0
    for article_data in to_send:
        success = await sender.send_to_channel(config.telegram_channel_id, article_data)
        if success:
            sent += 1
            await asyncio.sleep(2)  # Short pause between posts

    if sent > 0:
        _last_channel_broadcast_time = now
        logger.info("Broadcasted %d high-impact article(s) to channel %s", sent, config.telegram_channel_id)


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
            # ── Step 1: Fetch from all sources concurrently ──
            fetch_tasks = [
                rss_fetcher.fetch(max_age_hours=24),
                finnhub_fetcher.fetch(max_age_hours=24),
            ]
            if config.enable_sosovalue:
                fetch_tasks.append(sosovalue_fetcher.fetch(max_age_hours=24))

            fetch_results = await asyncio.gather(*fetch_tasks, return_exceptions=True)

            rss_articles = fetch_results[0] if isinstance(fetch_results[0], list) else []
            finnhub_articles = fetch_results[1] if isinstance(fetch_results[1], list) else []
            sosovalue_articles = (
                fetch_results[2] if len(fetch_results) > 2 and isinstance(fetch_results[2], list) else []
            )

            all_articles = rss_articles + finnhub_articles + sosovalue_articles
            logger.info(
                "Fetched %d total articles (%d RSS, %d Finnhub, %d SosoValue)",
                len(all_articles), len(rss_articles), len(finnhub_articles), len(sosovalue_articles),
            )

            if not all_articles:
                logger.info("No articles fetched, pipeline complete")
                return []

            # ── Step 2: Local dedup (within batch) ──
            all_articles = Deduplicator.deduplicate_batch_local(all_articles)

            # ── Step 3: DB-level dedup (exact + semantic/token) ──
            novel_articles = await deduplicator.deduplicate(all_articles)

            if not novel_articles:
                logger.info("No novel articles after dedup, pipeline complete")
                return []

            # ── Step 4: AI summarization + sentiment ──
            processed_articles = []
            sem = asyncio.Semaphore(3)

            async def process_article(article):
                async with sem:
                    try:
                        # Free local pre-filter: skip irrelevant M&A/PR news before calling LLM
                        if not _is_relevant_market_news(article.title, article.content, article.source):
                            logger.info("Pre-filtered irrelevant article (0 tokens): %s", article.title[:50])
                            skipped_data = article.to_dict()
                            skipped_data["summary"] = None
                            skipped_data["khmer_title"] = ""
                            skipped_data["sentiment"] = "Neutral"
                            skipped_data["sentiment_score"] = 0.5
                            skipped_data["impact"] = "Low"
                            skipped_data["key_assets"] = []
                            await db.insert_article(skipped_data)
                            return None

                        result = await summarizer.analyze(article.title, article.content)
                        impact = result.get("impact", "Medium")
                        
                        if _impact_below_minimum(impact):
                            logger.info("Skipping %s-impact article: %s", impact, article.title[:50])
                            # Record the article as processed (without summary) so future runs
                            # skip it at dedup instead of paying LLM tokens to re-classify it.
                            skipped_data = article.to_dict()
                            skipped_data["summary"] = None
                            skipped_data["khmer_title"] = ""
                            skipped_data["sentiment"] = result.get("sentiment", "Neutral")
                            skipped_data["sentiment_score"] = result.get("sentiment_score", 0.5)
                            skipped_data["impact"] = impact
                            skipped_data["key_assets"] = result.get("key_assets", [])
                            await db.insert_article(skipped_data)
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
                            return article_data
                    except Exception as e:
                        logger.error("Failed to process article '%s': %s",
                                     article.title[:50], e)
                    return None

            tasks = [process_article(art) for art in novel_articles]
            results = await asyncio.gather(*tasks)
            
            for res in results:
                if res:
                    processed_articles.append(res)

            # ── Step 5: Throttled channel broadcast for High impact news ──
            if config.telegram_channel_id and context is not None:
                high_impact = [a for a in processed_articles if a.get("impact") == "High"]
                if high_impact:
                    await _broadcast_high_impact_to_channel(context.bot, high_impact)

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


_last_scalp_signals = {}  # symbol -> (bias, timestamp)


async def periodic_scalping_job(context: ContextTypes.DEFAULT_TYPE):
    """Job: Analyze markets and send high-probability setups."""
    global _last_scalp_signals
    if not config.telegram_channel_id:
        logger.info("Skipping periodic scalping: TELEGRAM_CHANNEL_ID not configured")
        return

    logger.info("📈 Periodic scalping job triggered (%d pairs)", len(config.scalp_pairs))
    now = datetime.now(timezone.utc)
    
    for pair in config.scalp_pairs:
        try:
            csv_data = await market_fetcher.fetch_candles(pair)
            if csv_data:
                signal = await technical_analyst.analyze(pair, csv_data)
                bias = signal.get("bias", "Neutral") if signal else "Neutral"
                
                # Only broadcast non-neutral signals
                if signal and bias in ("Bullish", "Bearish") and config.telegram_channel_id:
                    # Suppress repeating the same signal within 3 hours
                    last_bias, last_time = _last_scalp_signals.get(pair, (None, None))
                    if last_bias == bias and last_time and (now - last_time) < timedelta(hours=3):
                        logger.info("Skipping repeating %s signal for %s (already sent recently)", bias, pair)
                        continue

                    message = formatter.format_trading_signal(signal)
                    await context.bot.send_message(
                        chat_id=config.telegram_channel_id,
                        text=message,
                        parse_mode=ParseMode.HTML,
                    )
                    _last_scalp_signals[pair] = (bias, now)
        except Exception as e:
            logger.error("Error in periodic scalping for %s: %s", pair, e)
        # brief pause between pairs
        await asyncio.sleep(2)


# ── On-Demand Triggers ────────────────────────────────────────────────────

async def trigger_digest_for_user(chat_id: int, bot=None):
    """Trigger an on-demand digest for a single user."""
    # Check DB cache first for immediate response
    articles = await db.get_recent_articles(hours=12, limit=10, summarized_only=True)
    if not articles:
        # Fall back to live pipeline fetch if DB cache is empty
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

    # Periodic scalping signal (configurable hours, default 2h to save tokens)
    job_queue.run_repeating(
        periodic_scalping_job,
        interval=config.scalp_interval_hours * 3600,
        first=60, # Start 1 minute after boot
        name="periodic_scalping",
    )

    logger.info("All jobs scheduled. Starting polling...")

    # Run the bot
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
