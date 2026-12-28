"""
Finnhub API client for crypto, forex, and merger news.
Uses aiohttp for async requests with rate limiting.
"""

import asyncio
import logging
from datetime import datetime, timezone
from typing import List, Optional

import aiohttp

from config import config
from journalist.base_fetcher import Article, BaseFetcher

logger = logging.getLogger(__name__)

FINNHUB_BASE_URL = "https://finnhub.io/api/v1"


class FinnhubFetcher(BaseFetcher):
    """Fetch financial news from Finnhub API."""

    def __init__(self, api_key: str = None, categories: List[str] = None,
                 timeout: int = 30, max_retries: int = 3):
        self.api_key = api_key or config.finnhub_api_key
        self.categories = categories or config.finnhub_categories
        self.timeout = aiohttp.ClientTimeout(total=timeout)
        self.max_retries = max_retries
        self._rate_semaphore = asyncio.Semaphore(10)  # Max concurrent requests

    @property
    def is_configured(self) -> bool:
        """Check if Finnhub API key is available."""
        return bool(self.api_key)

    async def fetch(self, keywords: List[str] = None,
                    max_age_hours: int = 24) -> List[Article]:
        """Fetch news from all configured Finnhub categories."""
        if not self.is_configured:
            logger.info("Finnhub API key not configured, skipping")
            return []

        all_articles = []

        async with aiohttp.ClientSession(timeout=self.timeout) as session:
            tasks = [
                self._fetch_category(session, category, keywords, max_age_hours)
                for category in self.categories
            ]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            for category, result in zip(self.categories, results):
                if isinstance(result, Exception):
                    logger.error("Failed to fetch Finnhub %s: %s", category, result)
                else:
                    all_articles.extend(result)

        logger.info("Finnhub fetcher returned %d articles from %d categories",
                     len(all_articles), len(self.categories))
        return all_articles

    async def _fetch_category(self, session: aiohttp.ClientSession,
                               category: str, keywords: List[str] = None,
                               max_age_hours: int = 24) -> List[Article]:
        """Fetch news for a specific Finnhub category."""
        data = await self._api_request(session, "/news", {"category": category})
        if not data:
            return []

        articles = []
        for item in data:
            try:
                article = self._parse_item(item, category)
                if article is None:
                    continue

                # Filter by age
                if article.published_at and article.age_hours > max_age_hours:
                    continue

                # Filter by keywords
                search_text = f"{article.title} {article.content}"
                if not self.keyword_match(search_text, keywords):
                    continue

                articles.append(article)
            except Exception as e:
                logger.warning("Failed to parse Finnhub item: %s", e)

        return articles

    async def _api_request(self, session: aiohttp.ClientSession,
                            endpoint: str, params: dict = None) -> Optional[list]:
        """Make an authenticated Finnhub API request with retry."""
        url = f"{FINNHUB_BASE_URL}{endpoint}"
        params = params or {}
        params["token"] = self.api_key

        for attempt in range(self.max_retries):
            try:
                async with self._rate_semaphore:
                    async with session.get(url, params=params) as response:
                        if response.status == 200:
                            return await response.json()
                        elif response.status == 429:
                            wait = 2 ** (attempt + 2)
                            logger.warning("Finnhub rate limited, waiting %ds", wait)
                            await asyncio.sleep(wait)
                        elif response.status == 401:
                            logger.error("Finnhub API key invalid")
                            return None
                        else:
                            logger.warning("Finnhub HTTP %d for %s",
                                           response.status, endpoint)
                            return None
            except asyncio.TimeoutError:
                logger.warning("Finnhub timeout (attempt %d/%d)",
                               attempt + 1, self.max_retries)
            except aiohttp.ClientError as e:
                logger.warning("Finnhub client error: %s (attempt %d/%d)",
                               e, attempt + 1, self.max_retries)

            if attempt < self.max_retries - 1:
                await asyncio.sleep(2 ** attempt)

        logger.error("Finnhub request failed after %d attempts", self.max_retries)
        return None

    @staticmethod
    def _parse_item(item: dict, category: str) -> Optional[Article]:
        """Parse a Finnhub news item into an Article."""
        title = item.get("headline", "").strip()
        url = item.get("url", "").strip()

        if not title or not url:
            return None

        # Parse Unix timestamp
        published = None
        timestamp = item.get("datetime")
        if timestamp:
            try:
                published = datetime.fromtimestamp(timestamp, tz=timezone.utc)
            except (ValueError, OSError):
                pass

        source = item.get("source", f"Finnhub/{category}")
        summary = item.get("summary", "")
        raw_image = (item.get("image") or "").strip()
        image_url = raw_image if raw_image.startswith(("http://", "https://")) else None

        # Map category to display name
        category_map = {
            "crypto": "Crypto",
            "forex": "Forex",
            "merger": "M&A",
            "general": "General",
        }
        source_label = f"{source} ({category_map.get(category, category)})"

        return Article(
            title=title,
            url=url,
            source=source_label,
            published_at=published,
            content=summary[:3000],
            raw_text=summary[:5000],
            image_url=image_url,
        )
