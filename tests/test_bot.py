import unittest
import asyncio
import numpy as np
from datetime import datetime, timezone

from composer.deduplicator import normalize_title, hash_title, cosine_similarity, Deduplicator
from composer.sentiment import format_sentiment, SentimentAnalyzer
from publisher.formatter import MessageFormatter
from database import Database
from journalist.base_fetcher import Article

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

    def test_deduplicate_batch_local(self):
        art1 = Article(title="Bitcoin surges", url="https://example.com/1", source="Source", content="Content")
        art2 = Article(title="Bitcoin surges", url="https://example.com/2", source="Source", content="Content")
        art3 = Article(title="Ethereum drops", url="https://example.com/1", source="Source", content="Content")
        art4 = Article(title="Ethereum drops", url="https://example.com/3", source="Source", content="Content")
        
        batch = [art1, art2, art3, art4]
        unique = Deduplicator.deduplicate_batch_local(batch)
        # Should filter:
        # art2 has duplicate title to art1
        # art3 has duplicate URL to art1
        # Only art1 and art4 should remain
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
            "url": "https://example.com/btc",
            "key_assets": ["BTC", "ETH"]
        }
        formatted = MessageFormatter.format_single_article(article)
        self.assertIn("ប៊ីតខយកើនឡើង", formatted)
        self.assertIn("CoinDesk", formatted)
        self.assertIn("https://example.com/btc", formatted)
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
                "url": "https://example.com/btc",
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


class TestSentiment(unittest.TestCase):
    def test_format_sentiment(self):
        self.assertEqual(format_sentiment("Bullish", 0.95), "🟢 កើនឡើង (0.95)")
        self.assertEqual(format_sentiment("Bearish", 0.8), "🔴 ធ្លាក់ចុះ (0.80)")
        self.assertEqual(format_sentiment("Neutral"), "⚪ អព្យាក្រឹត")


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

if __name__ == "__main__":
    unittest.main()
