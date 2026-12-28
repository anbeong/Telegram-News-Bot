import unittest
import asyncio
import numpy as np
from datetime import datetime, timezone

from composer.deduplicator import normalize_title, hash_title, cosine_similarity, token_similarity, Deduplicator
from composer.sentiment import format_sentiment, SentimentAnalyzer
from composer.technical_analyst import TechnicalAnalyst
from composer.summarizer import (
    clear_provider_cooldowns,
    get_providers_to_try,
    is_unrecoverable_error,
    mark_provider_unhealthy,
)
from publisher.formatter import MessageFormatter, _escape_html
from publisher.sender import Sender
from journalist.market_fetcher import MarketFetcher
from database import Database
from journalist.base_fetcher import Article
from config import Config

class TestDeduplicator(unittest.TestCase):
    def test_normalize_title(self):
        self.assertEqual(normalize_title("BREAKING: Bitcoin hits 100k"), "bitcoin hits 100k")
        self.assertEqual(normalize_title("UPDATE: Market is green!"), "market is green!")
        self.assertEqual(normalize_title("  exclusive:   Ethereum  fees  drop  "), "ethereum fees drop")

    def test_hash_title(self):
        h1 = hash_title("Bitcoin Hits 100k")
        h2 = hash_title("breaking: bitcoin   hits 100k ")
        self.assertEqual(h1, h2)
        self.assertEqual(len(h1), 16)

    def test_cosine_similarity(self):
        v1 = np.array([1.0, 0.0, 0.0])
        v2 = np.array([1.0, 0.0, 0.0])
        v3 = np.array([0.0, 1.0, 0.0])
        self.assertAlmostEqual(cosine_similarity(v1, v2), 1.0)
        self.assertAlmostEqual(cosine_similarity(v1, v3), 0.0)

    def test_token_similarity(self):
        t1 = "Bitcoin net outflows surge to $5.8B as withdrawals resume after hack"
        t2 = "Binance net outflows surge to $5.8B as withdrawals resume after hack"
        sim = token_similarity(t1, t2)
        self.assertGreater(sim, 0.70)

        t3 = "Gold prices hold steady amid Fed rate pause"
        self.assertLess(token_similarity(t1, t3), 0.20)

    def test_deduplicate_batch_local(self):
        art1 = Article(title="Bitcoin surges", url="https://example.com/1", source="Source", content="Content")
        art2 = Article(title="Bitcoin surges", url="https://example.com/2", source="Source", content="Content")
        art3 = Article(title="Ethereum drops", url="https://example.com/1", source="Source", content="Content")
        art4 = Article(title="Ethereum drops", url="https://example.com/3", source="Source", content="Content")
        
        batch = [art1, art2, art3, art4]
        unique = Deduplicator.deduplicate_batch_local(batch)
        self.assertEqual(len(unique), 2)
        self.assertEqual(unique[0].title, "Bitcoin surges")
        self.assertEqual(unique[1].title, "Ethereum drops")


class TestMessageFormatter(unittest.TestCase):
    def test_format_single_article(self):
        article = {
            "title": "Bitcoin surges",
            "khmer_title": "ប៊ីតខយកើនឡើង",
            "summary": "ប៊ីតខយកើនឡើងខ្ពស់នៅថ្ងៃនេះ។",
            "sentiment": "Bullish",
            "sentiment_score": 0.95,
            "source": "CoinDesk",
            "url": "https://example.com/btc?utm_source=rss&utm_medium=feed",
            "key_assets": ["BTC", "ETH"]
        }
        formatted = MessageFormatter.format_single_article(article)
        self.assertIn("ប៊ីតខយកើនឡើង", formatted)
        self.assertIn("CoinDesk", formatted)
        # URL should have & escaped to &amp; for Telegram HTML compliance
        self.assertIn("utm_source=rss&amp;utm_medium=feed", formatted)
        self.assertIn("#BTC", formatted)
        self.assertIn("#ETH", formatted)

    def test_format_digest(self):
        articles = [
            {
                "title": "Bitcoin surges",
                "khmer_title": "ប៊ីតខយកើនឡើង",
                "summary": "ប៊ីតខយកើនឡើងខ្ពស់នៅថ្ងៃនេះ។",
                "sentiment": "Bullish",
                "sentiment_score": 0.95,
                "source": "CoinDesk",
                "url": "https://example.com/btc?a=1&b=2",
                "key_assets": ["BTC"]
            },
            {
                "title": "US Dollar drops",
                "khmer_title": "ដុល្លារធ្លាក់ចុះ",
                "summary": "ដុល្លារធ្លាក់ចុះទាប។",
                "sentiment": "Bearish",
                "sentiment_score": 0.85,
                "source": "Reuters",
                "url": "https://example.com/usd",
                "key_assets": ["USD"]
            }
        ]
        formatted = MessageFormatter.format_digest(articles, "Morning")
        self.assertIn("ព្រឹក", formatted)
        self.assertIn("ប៊ីតខយកើនឡើង", formatted)
        self.assertIn("ដុល្លារធ្លាក់ចុះ", formatted)
        self.assertIn("a=1&amp;b=2", formatted)


class TestSentiment(unittest.TestCase):
    def test_format_sentiment(self):
        self.assertEqual(format_sentiment("Bullish", 0.95), "🟢 កើនឡើង (0.95)")
        self.assertEqual(format_sentiment("Bearish", 0.8), "🔴 ធ្លាក់ចុះ (0.80)")
        self.assertEqual(format_sentiment("Neutral"), "⚪ អព្យាក្រឹត")


class TestTechnicalAnalyst(unittest.TestCase):
    def test_parse_response_bias_normalization(self):
        raw_json_bullish = '{"pair": "BTCUSDT", "bias": "bullish (Long)", "entry": "90000", "stop_loss": "89000", "take_profit": "92000"}'
        parsed = TechnicalAnalyst._parse_response(raw_json_bullish)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed["bias"], "Bullish")

        raw_json_neutral = '{"pair": "ETHUSDT", "bias": "neutral wait and see", "entry": "N/A", "stop_loss": "N/A", "take_profit": "N/A"}'
        parsed = TechnicalAnalyst._parse_response(raw_json_neutral)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed["bias"], "Neutral")

        raw_json_bearish = '{"pair": "XAUUSD", "bias": "SHORT", "entry": "2600", "stop_loss": "2620", "take_profit": "2550"}'
        parsed = TechnicalAnalyst._parse_response(raw_json_bearish)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed["bias"], "Bearish")


class TestMarketFetcher(unittest.TestCase):
    def test_symbol_normalization(self):
        fetcher = MarketFetcher()
        self.assertEqual(fetcher.SYMBOL_MAP.get("BTC"), "BTC-USD")
        self.assertEqual(fetcher.SYMBOL_MAP.get("BTCUSDT"), "BTC-USD")
        self.assertEqual(fetcher.SYMBOL_MAP.get("GOLD"), "GC=F")
        self.assertEqual(fetcher.SYMBOL_MAP.get("XAUUSD"), "GC=F")
        self.assertEqual(fetcher.SYMBOL_MAP.get("EURUSD"), "EURUSD=X")


class TestCategoryDetection(unittest.TestCase):
    def test_detect_category(self):
        art_crypto = {"source": "CoinDesk", "title": "Bitcoin surges"}
        self.assertEqual(Sender._detect_category(art_crypto), "crypto")

        art_forex = {"source": "Finnhub/forex (Forex)", "title": "EUR/USD jumps"}
        self.assertEqual(Sender._detect_category(art_forex), "forex")

        art_merger = {"source": "Finnhub/merger (M&A)", "title": "Company A acquires Company B"}
        self.assertEqual(Sender._detect_category(art_merger), "merger")

    def test_filter_by_categories(self):
        articles = [
            {"source": "CoinDesk", "title": "Crypto 1"},
            {"source": "Finnhub/forex (Forex)", "title": "Forex 1"},
            {"source": "Finnhub/merger (M&A)", "title": "Merger 1"}
        ]
        # User wants only crypto
        crypto_only = Sender._filter_by_categories(articles, {"crypto"})
        self.assertEqual(len(crypto_only), 1)
        self.assertEqual(crypto_only[0]["title"], "Crypto 1")

        # User wants forex and merger
        forex_and_merger = Sender._filter_by_categories(articles, {"forex", "merger"})
        self.assertEqual(len(forex_and_merger), 2)


class TestDatabaseOperations(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.test_db = Database(":memory:")
        await self.test_db.connect()

    async def asyncTearDown(self):
        await self.test_db.close()

    async def test_upsert_user(self):
        # Insert user
        is_new = await self.test_db.upsert_user(12345, "testuser")
        self.assertTrue(is_new)

        # Re-upsert user
        is_new_again = await self.test_db.upsert_user(12345, "testuser")
        self.assertFalse(is_new_again)

        # Verify active users
        users = await self.test_db.get_active_users()
        self.assertEqual(len(users), 1)
        self.assertEqual(users[0]["chat_id"], 12345)
        self.assertEqual(users[0]["username"], "testuser")

    async def test_article_insert_and_retrieval(self):
        article_data = {
            "title": "Crypto regulation",
            "url": "https://example.com/crypto-reg",
            "source": "Reuters",
            "content": "Regulatory news",
            "summary": "AI summary details",
            "sentiment": "Neutral",
            "sentiment_score": 0.5,
            "title_hash": "hash123",
            "key_assets": ["BTC", "ETH"],
            "published_at": datetime.now(timezone.utc).isoformat()
        }
        art_id = await self.test_db.insert_article(article_data)
        self.assertIsNotNone(art_id)

        # Check existence
        self.assertTrue(await self.test_db.article_exists(article_data["url"]))
        self.assertTrue(await self.test_db.title_hash_exists(article_data["title_hash"]))

        # Retrieve recent
        recent = await self.test_db.get_recent_articles(hours=1, limit=5)
        self.assertEqual(len(recent), 1)
        self.assertEqual(recent[0]["title"], "Crypto regulation")
        self.assertEqual(recent[0]["key_assets"], ["BTC", "ETH"])

    async def test_low_impact_skipped_article_excluded_from_digest(self):
        skipped_article = {
            "title": "Low impact PR",
            "url": "https://example.com/low-impact",
            "source": "Finnhub/merger",
            "content": "Irrelevant deal",
            "summary": None,
            "khmer_title": "",
            "sentiment": "Neutral",
            "sentiment_score": 0.5,
            "impact": "Low",
            "title_hash": "lowhash",
            "key_assets": [],
            "published_at": datetime.now(timezone.utc).isoformat(),
        }
        await self.test_db.insert_article(skipped_article)
        # Dedup still detects it so it won't be re-sent to the LLM
        self.assertTrue(await self.test_db.article_exists(skipped_article["url"]))
        # Summarized digests exclude it
        summarized = await self.test_db.get_recent_articles(hours=1, limit=5, summarized_only=True)
        self.assertEqual(len(summarized), 0)

class TestConfig(unittest.TestCase):
    def test_muse_provider_validation(self):
        cfg = Config()
        cfg.telegram_bot_token = "dummy_token"
        cfg.llm_provider = "muse"
        cfg.muse_api_key = ""
        errors = cfg.validate()
        self.assertTrue(any("MUSE_API_KEY" in e for e in errors))

        cfg.muse_api_key = "test_muse_key"
        self.assertEqual(cfg.active_llm_key, "test_muse_key")
        self.assertEqual(cfg.validate(), [])

    def test_openrouter_provider_validation(self):
        cfg = Config()
        cfg.telegram_bot_token = "dummy_token"
        cfg.llm_provider = "openrouter"
        cfg.openrouter_api_key = ""
        self.assertTrue(any("OPENROUTER_API_KEY" in e for e in cfg.validate()))

        cfg.openrouter_api_key = "test_or_key"
        self.assertEqual(cfg.active_llm_key, "test_or_key")
        self.assertEqual(cfg.validate(), [])

    def test_custom_gateway_validation(self):
        cfg = Config()
        cfg.telegram_bot_token = "dummy_token"
        cfg.llm_provider = "custom"
        cfg.custom_api_key = ""
        cfg.custom_base_url = ""
        cfg.custom_model = ""
        errors = cfg.validate()
        self.assertTrue(any("CUSTOM_API_KEY" in e for e in errors))
        self.assertTrue(any("CUSTOM_BASE_URL" in e for e in errors))
        self.assertTrue(any("CUSTOM_MODEL" in e for e in errors))

        cfg.custom_api_key = "test_key"
        cfg.custom_base_url = "https://gateway.example.com/v1"
        cfg.custom_model = "gpt-4o-mini"
        self.assertEqual(cfg.active_llm_key, "test_key")
        self.assertEqual(cfg.validate(), [])


class TestProviderCircuitBreaker(unittest.TestCase):
    def tearDown(self):
        clear_provider_cooldowns()

    def test_unrecoverable_error_detection(self):
        self.assertTrue(is_unrecoverable_error("Error code: 402 - insufficient_balance_error"))
        self.assertTrue(is_unrecoverable_error("Error code: 401 - invalid api key"))
        self.assertFalse(is_unrecoverable_error("Error code: 500 - internal server error"))

    def test_cooldown_skips_unhealthy_provider(self):
        clear_provider_cooldowns()
        providers_before = get_providers_to_try("deepseek")
        self.assertEqual(providers_before[0], "deepseek")

        mark_provider_unhealthy("deepseek", cooldown_seconds=60)
        providers_after = get_providers_to_try("deepseek")
        if len(providers_before) > 1:
            self.assertNotIn("deepseek", providers_after)


class TestTokenSavingsPreFilter(unittest.TestCase):
    def test_relevant_vs_irrelevant_news(self):
        from main import _is_relevant_market_news
        self.assertFalse(_is_relevant_market_news(
            "Talon Precision Enters the Pacific Northwest",
            "Manufacturing acquisition deal announced.",
            "Finnhub/merger (M&A)",
        ))
        self.assertTrue(_is_relevant_market_news(
            "Barclays boosts BlackRock Bitcoin ETF stake 48%",
            "Major bank expands holdings.",
            "Finnhub/merger (M&A)",
        ))
        self.assertTrue(_is_relevant_market_news(
            "Any headline from CoinDesk",
            "Short text",
            "CoinDesk",
        ))


class TestThumbnailExtraction(unittest.TestCase):
    def test_finnhub_image_extraction(self):
        from journalist.finnhub_fetcher import FinnhubFetcher
        item = {
            "headline": "BTC hits new high",
            "url": "https://example.com/btc",
            "source": "CoinDesk",
            "summary": "Bitcoin rallied strongly.",
            "image": "https://cdn.example.com/btc.jpg",
        }
        art = FinnhubFetcher._parse_item(item, "crypto")
        self.assertIsNotNone(art)
        self.assertEqual(art.image_url, "https://cdn.example.com/btc.jpg")

    def test_rss_image_extraction_from_html_fallback(self):
        from types import SimpleNamespace
        from journalist.rss_fetcher import RSSFetcher
        entry = SimpleNamespace(media_content=[], media_thumbnail=[], enclosures=[])
        raw_html = '<p><img src="https://cdn.example.com/thumb.png" alt="news"> Summary text</p>'
        self.assertEqual(
            RSSFetcher._extract_image_url(entry, raw_html),
            "https://cdn.example.com/thumb.png",
        )

    def test_rss_image_extraction_from_media_content(self):
        from types import SimpleNamespace
        from journalist.rss_fetcher import RSSFetcher
        entry = SimpleNamespace(
            media_content=[{"url": "https://cdn.example.com/media.jpg", "medium": "image"}],
            media_thumbnail=[],
            enclosures=[],
        )
        self.assertEqual(
            RSSFetcher._extract_image_url(entry, ""),
            "https://cdn.example.com/media.jpg",
        )

    def test_sender_uses_link_preview_for_long_caption_with_image(self):
        from unittest.mock import AsyncMock, MagicMock
        bot = MagicMock()
        bot.send_photo = AsyncMock()
        bot.send_message = AsyncMock()
        sender = Sender(bot)
        article = {
            "title": "Long news article",
            "khmer_title": "ព័ត៌មានវែង",
            "summary": "ក " * 600,  # Forces > 1024 chars
            "sentiment": "Bullish",
            "sentiment_score": 0.9,
            "source": "CoinDesk",
            "url": "https://example.com/news",
            "image_url": "https://cdn.example.com/thumb.jpg",
        }
        result = asyncio.run(sender.send_to_channel("@testchan", article))
        self.assertTrue(result)
        bot.send_photo.assert_not_awaited()
        bot.send_message.assert_awaited_once()
        kwargs = bot.send_message.call_args.kwargs
        self.assertEqual(kwargs["link_preview_options"].url, "https://cdn.example.com/thumb.jpg")
        self.assertTrue(kwargs["link_preview_options"].show_above_text)
        self.assertTrue(kwargs["link_preview_options"].prefer_large_media)


if __name__ == "__main__":
    unittest.main()
