"""
Telegram message sender with broadcast and digest scheduling.
Handles delivery to individual users and bulk broadcasts.
"""

import logging
from typing import Dict, List

from telegram import Bot, LinkPreviewOptions
from telegram.constants import ParseMode
from telegram.error import BadRequest, Forbidden, RetryAfter, TimedOut

from database import db
from publisher.formatter import MessageFormatter

logger = logging.getLogger(__name__)


class Sender:
    """Send formatted messages to Telegram users."""

    def __init__(self, bot: Bot):
        self.bot = bot
        self.formatter = MessageFormatter()

    async def send_article(self, chat_id: int, article: dict) -> bool:
        """
        Send a single formatted article to a user (with thumbnail image when available).

        Returns True if sent successfully.
        """
        message = self.formatter.format_single_article(article)
        image_url = (article.get("image_url") or "").strip()
        if image_url:
            if len(message) <= 1024:
                photo_result = await self._send_photo(chat_id, image_url, message)
                if photo_result is not None:
                    return photo_result
            # Fallback or long message (>1024 chars): render thumbnail above text via LinkPreviewOptions
            return await self._send_message(chat_id, message, preview_image_url=image_url)
        return await self._send_message(chat_id, message)

    async def send_digest(self, chat_id: int, articles: List[dict],
                           digest_type: str = "Morning") -> bool:
        """
        Send a curated digest to a user.

        Returns True if sent successfully.
        """
        message = self.formatter.format_digest(articles, digest_type)
        return await self._send_message(chat_id, message)

    async def send_search_results(self, chat_id: int, keyword: str,
                                   articles: List[dict]) -> bool:
        """Send search results to a user."""
        message = self.formatter.format_search_results(keyword, articles)
        return await self._send_message(chat_id, message)

    async def broadcast_digest(self, articles: List[dict],
                                digest_type: str = "Morning"):
        """
        Send a digest to all active subscribers.
        Respects each user's category preferences, keywords, and digest schedule.
        """
        users = await db.get_active_users()
        sent_count = 0
        fail_count = 0

        for user in users:
            chat_id = user["chat_id"]
            schedule = user.get("digest_schedule", "both")

            # Check if user wants this digest type
            if schedule == "none":
                continue
            if schedule == "morning" and digest_type != "Morning":
                continue
            if schedule == "evening" and digest_type != "Evening":
                continue

            # Filter articles by user's category preferences
            user_categories = set(
                cat.strip() for cat in user.get("categories", "crypto,forex").split(",") if cat.strip()
            )
            filtered = self._filter_by_categories(articles, user_categories)

            # If user has keyword preferences, prioritize matching articles
            user_keywords_raw = user.get("keywords", "")
            if user_keywords_raw:
                keywords = [k.strip().lower() for k in user_keywords_raw.split(",") if k.strip()]
                if keywords:
                    matching = [
                        a for a in filtered
                        if any(k in (a.get("title", "") + " " + (a.get("summary") or "")).lower() for k in keywords)
                    ]
                    if matching:
                        filtered = matching

            if not filtered:
                continue

            success = await self.send_digest(chat_id, filtered, digest_type)

            if success:
                sent_count += 1
                # Record push history
                for article in filtered:
                    article_id = article.get("id")
                    if article_id:
                        await db.record_push(chat_id, article_id)
            else:
                fail_count += 1

        logger.info(
            "%s digest broadcast: %d sent, %d failed, %d total users",
            digest_type, sent_count, fail_count, len(users),
        )

    async def broadcast_breaking(self, article: dict):
        """
        Push a single breaking/important article to all active subscribers.
        Only sends if the article hasn't been pushed to the user before.
        """
        users = await db.get_active_users()
        article_id = article.get("id")

        for user in users:
            chat_id = user["chat_id"]

            # Skip if already pushed
            if article_id and await db.was_article_pushed(chat_id, article_id):
                continue

            success = await self.send_article(chat_id, article)
            if success and article_id:
                await db.record_push(chat_id, article_id)

    async def send_to_channel(self, channel_id: str, article: dict) -> bool:
        """
        Send a single formatted article directly to a Telegram Channel.
        Uses send_photo when caption <= 1024 chars, or LinkPreviewOptions above text for longer summaries.
        """
        message = self.formatter.format_single_article(article)
        image_url = (article.get("image_url") or "").strip()
        logger.info("Sending high-impact article to channel %s: %s (len=%d, has_img=%s)",
                    channel_id, article.get("title"), len(message), bool(image_url))
        if image_url:
            if len(message) <= 1024:
                photo_result = await self._send_photo(channel_id, image_url, message)
                if photo_result is not None:
                    return photo_result
            return await self._send_message(channel_id, message, preview_image_url=image_url)
        return await self._send_message(channel_id, message)

    async def _send_photo(self, chat_id: int | str, photo_url: str, caption: str) -> bool | None:
        """Send a photo with HTML caption. Returns True if sent, False if blocked, None to fall back to text."""
        try:
            await self.bot.send_photo(
                chat_id=chat_id,
                photo=photo_url,
                caption=caption,
                parse_mode=ParseMode.HTML,
            )
            return True
        except Forbidden:
            logger.info("Chat %s blocked bot, deactivating", chat_id)
            if isinstance(chat_id, int):
                await db.deactivate_user(chat_id)
            return False  # Don't fall back to send_message if blocked
        except Exception as e:
            logger.warning("Failed to send photo (%s) to %s: %s — falling back to text",
                           photo_url[:60], chat_id, e)
            return None

    async def _send_message(self, chat_id: int | str, text: str,
                             max_retries: int = 3,
                             preview_image_url: str = "") -> bool:
        """
        Send an HTML message to a chat or channel with retry logic and fallback.
        If preview_image_url is provided, shows the thumbnail above the text with no 1024-char limit.

        Returns True if sent successfully, False otherwise.
        """
        import asyncio
        import re

        preview_options = (
            LinkPreviewOptions(
                is_disabled=False,
                url=preview_image_url,
                prefer_large_media=True,
                show_above_text=True,
            )
            if preview_image_url
            else LinkPreviewOptions(is_disabled=True)
        )

        for attempt in range(max_retries):
            try:
                await self.bot.send_message(
                    chat_id=chat_id,
                    text=text,
                    parse_mode=ParseMode.HTML,
                    link_preview_options=preview_options,
                )
                return True

            except Forbidden:
                # User blocked the bot — deactivate them
                logger.info("Chat %s blocked bot, deactivating", chat_id)
                if isinstance(chat_id, int):
                    await db.deactivate_user(chat_id)
                return False

            except BadRequest as e:
                # Malformed HTML entity — retry once as plain text
                if "can't parse entities" in str(e).lower():
                    logger.warning("HTML parsing error on chat %s: %s. Falling back to plain text...", chat_id, e)
                    plain_text = re.sub(r"<[^>]+>", "", text)
                    try:
                        await self.bot.send_message(
                            chat_id=chat_id,
                            text=plain_text,
                            disable_web_page_preview=True,
                        )
                        return True
                    except Exception as ex:
                        logger.error("Fallback send failed for %s: %s", chat_id, ex)
                        return False
                logger.error("BadRequest sending to %s: %s", chat_id, e)
                return False

            except RetryAfter as e:
                # Rate limited by Telegram
                wait = e.retry_after + 1
                logger.warning("Rate limited, waiting %ds for chat %s", wait, chat_id)
                await asyncio.sleep(wait)

            except TimedOut:
                logger.warning("Timeout sending to %s (attempt %d/%d)",
                               chat_id, attempt + 1, max_retries)
                if attempt < max_retries - 1:
                    await asyncio.sleep(2 ** attempt)

            except Exception as e:
                logger.error("Failed to send to %s: %s", chat_id, e)
                return False

        return False

    @staticmethod
    def _detect_category(article: dict) -> str:
        """Infer the category of an article from source, title, and assets."""
        source = article.get("source", "").lower()
        if "(forex)" in source or "forexlive" in source:
            return "forex"
        if "(m&a)" in source or "merger" in source:
            return "merger"
        if "(crypto)" in source or any(s in source for s in ["coindesk", "cointelegraph", "cryptoslate", "bitcoin", "the block", "sosovalue"]):
            return "crypto"

        assets = [str(a).lower() for a in article.get("key_assets", [])]
        if any("/" in a or "usd" in a or "eur" in a or "jpy" in a or "gbp" in a for a in assets):
            return "forex"
        return "crypto"

    @classmethod
    def _filter_by_categories(cls, articles: List[dict],
                               user_categories: set) -> List[dict]:
        """Filter articles by user's subscribed categories."""
        if not user_categories:
            return articles

        filtered = []
        for article in articles:
            cat = cls._detect_category(article)
            if cat in user_categories:
                filtered.append(article)

        return filtered
