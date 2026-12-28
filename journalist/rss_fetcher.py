"""
RSS feed aggregator using feedparser and aiohttp.
Fetches from multiple crypto/finance RSS sources with retry logic.
"""

import asyncio
import logging
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from typing import List, Optional

import aiohttp
import feedparser

from config import config
from journalist.base_fetcher import Article, BaseFetcher

logger = logging.getLogger(__name__)

# Strip HTML tags from content
HTML_TAG_RE = re.compile(r"<[^>]+>")
IMG_SRC_RE = re.compile(r"""<img[^>]+src=["'](https?://[^"']+)["']""", re.IGNORECASE)


def _clean_html(text: str) -> str:
    """Remove HTML tags and unescape entities."""
    if not text:
        return ""
    text = HTML_TAG_RE.sub("", text)
    text = unescape(text)
    return text.strip()


def _parse_date(entry: dict) -> Optional[datetime]:
    """Extract and parse the published date from a feed entry."""
    # Try structured date first
    if hasattr(entry, "published_parsed") and entry.published_parsed:
        try:
            from time import mktime
            dt = datetime.fromtimestamp(mktime(entry.published_parsed), tz=timezone.utc)
            return dt
        except Exception:
            pass

    # Try raw date string
    for date_field in ("published", "updated", "created"):
        raw = getattr(entry, date_field, None)
        if raw:
            try:
                return parsedate_to_datetime(raw).astimezone(timezone.utc)
            except Exception:
                pass

    return None


class RSSFetcher(BaseFetcher):
    """Fetch and parse RSS feeds from crypto/finance news outlets."""

    def __init__(self, feed_urls: List[str] = None,
                 timeout: int = 30, max_retries: int = 3):
        self.feed_urls = feed_urls or config.rss_feeds
        self.timeout = aiohttp.ClientTimeout(total=timeout)
        self.max_retries = max_retries

    async def fetch(self, keywords: List[str] = None,
                    max_age_hours: int = 24) -> List[Article]:
        """Fetch articles from all configured RSS feeds."""
        all_articles = []

        async with aiohttp.ClientSession(timeout=self.timeout) as session:
            tasks = [
                self._fetch_single_feed(session, url, keywords, max_age_hours)
                for url in self.feed_urls
            ]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            for url, result in zip(self.feed_urls, results):
                if isinstance(result, Exception):
                    logger.error("Failed to fetch RSS feed %s: %s", url, result)
                else:
                    all_articles.extend(result)

        logger.info("RSS fetcher returned %d articles from %d feeds",
                     len(all_articles), len(self.feed_urls))
        return all_articles

    async def _fetch_single_feed(self, session: aiohttp.ClientSession,
                                  url: str, keywords: List[str] = None,
                                  max_age_hours: int = 24) -> List[Article]:
        """Fetch and parse a single RSS feed with retry logic."""
        xml_content = await self._fetch_with_retry(session, url)
        if not xml_content:
            return []

        feed = feedparser.parse(xml_content)
        source_name = feed.feed.get("title", url)[:50]
        articles = []

        for entry in feed.entries:
            try:
                article = self._parse_entry(entry, source_name)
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
                logger.warning("Failed to parse RSS entry from %s: %s", url, e)

        return articles

    async def _fetch_with_retry(self, session: aiohttp.ClientSession,
                                 url: str) -> Optional[str]:
        """Fetch URL content with exponential backoff retry."""
        for attempt in range(self.max_retries):
            try:
                headers = {
                    "User-Agent": "TelegramNewsBot/1.0 (+https://github.com/newsbot)",
                    "Accept": "application/rss+xml, application/xml, text/xml",
                }
                async with session.get(url, headers=headers) as response:
                    if response.status == 200:
                        return await response.text()
                    elif response.status == 429:
                        # Rate limited — wait longer
                        wait = 2 ** (attempt + 2)
                        logger.warning("Rate limited on %s, waiting %ds", url, wait)
                        await asyncio.sleep(wait)
                    else:
                        logger.warning("HTTP %d from %s", response.status, url)
                        return None
            except asyncio.TimeoutError:
                logger.warning("Timeout fetching %s (attempt %d/%d)",
                               url, attempt + 1, self.max_retries)
            except aiohttp.ClientError as e:
                logger.warning("Client error fetching %s: %s (attempt %d/%d)",
                               url, e, attempt + 1, self.max_retries)

            # Exponential backoff
            if attempt < self.max_retries - 1:
                wait = 2 ** attempt
                await asyncio.sleep(wait)

        logger.error("Failed to fetch %s after %d attempts", url, self.max_retries)
        return None

    @staticmethod
    def _extract_image_url(entry: dict, raw_html: str = "") -> Optional[str]:
        """Extract thumbnail/image URL from an RSS feed entry."""
        # 1. media:content
        for media in getattr(entry, "media_content", None) or []:
            url = (media.get("url") or "").strip()
            media_type = (media.get("type") or "").lower()
            medium = (media.get("medium") or "").lower()
            if url.startswith(("http://", "https://")) and (
                medium == "image" or media_type.startswith("image/") or not media_type
            ):
                return url

        # 2. media:thumbnail
        for thumb in getattr(entry, "media_thumbnail", None) or []:
            url = (thumb.get("url") or "").strip()
            if url.startswith(("http://", "https://")):
                return url

        # 3. RSS enclosures
        for enc in getattr(entry, "enclosures", None) or []:
            url = (enc.get("href") or enc.get("url") or "").strip()
            enc_type = (enc.get("type") or "").lower()
            if url.startswith(("http://", "https://")) and enc_type.startswith("image/"):
                return url

        # 4. Fallback: first <img> inside raw HTML description/content
        if raw_html:
            match = IMG_SRC_RE.search(raw_html)
            if match:
                return unescape(match.group(1)).strip()

        return None

    @staticmethod
    def _parse_entry(entry: dict, source_name: str) -> Optional[Article]:
        """Parse a feedparser entry into an Article."""
        title = entry.get("title", "").strip()
        link = entry.get("link", "").strip()

        if not title or not link:
            return None

        # Extract content — try multiple fields
        raw_content = ""
        if hasattr(entry, "content") and entry.content:
            raw_content = entry.content[0].get("value", "")
        elif hasattr(entry, "summary"):
            raw_content = entry.get("summary", "")
        elif hasattr(entry, "description"):
            raw_content = entry.get("description", "")

        image_url = RSSFetcher._extract_image_url(entry, raw_content)
        content = _clean_html(raw_content)
        title = _clean_html(title)

        published = _parse_date(entry)

        return Article(
            title=title,
            url=link,
            source=source_name,
            published_at=published,
            content=content[:3000],  # Cap content length
            raw_text=content[:5000],
            image_url=image_url,
        )
