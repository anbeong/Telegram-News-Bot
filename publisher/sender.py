"""
Telegram message sender with broadcast and digest scheduling.
Handles delivery to individual users and bulk broadcasts.
"""

import logging
from typing import Dict, List

from telegram import Bot
from telegram.constants import ParseMode
from telegram.error import Forbidden, RetryAfter, TimedOut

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
        Send a single formatted article to a user.

        Returns True if sent successfully.
        """
        message = self.formatter.format_single_article(article)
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
        Respects each user's category preferences and digest schedule.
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
                cat.strip() for cat in user.get("categories", "crypto,forex").split(",")
            )
            filtered = self._filter_by_categories(articles, user_categories)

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
        """
        message = self.formatter.format_single_article(article)
        logger.info("Sending high-impact article to channel %s: %s", channel_id, article.get("title"))
        return await self._send_message(channel_id, message)

    async def _send_message(self, chat_id: int | str, text: str,
                             max_retries: int = 3) -> bool:
        """
        Send an HTML message to a chat or channel with retry logic.

        Returns True if sent successfully, False otherwise.
        """
        import asyncio

        for attempt in range(max_retries):
            try:
                await self.bot.send_message(
                    chat_id=chat_id,
                    text=text,
                    parse_mode=ParseMode.HTML,
                    disable_web_page_preview=True,
                )
                return True

            except Forbidden:
                # User blocked the bot — deactivate them
                logger.info("Chat %s blocked bot, deactivating", chat_id)
                if isinstance(chat_id, int):
                    await db.deactivate_user(chat_id)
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
    def _filter_by_categories(articles: List[dict],
                               user_categories: set) -> List[dict]:
        """Filter articles by user's subscribed categories."""
        if not user_categories:
            return articles

        filtered = []
        for article in articles:
            source = article.get("source", "").lower()
            # Simple heuristic: match category keywords in source
            if any(cat in source for cat in user_categories):
                filtered.append(article)
                continue
            # If source doesn't match, include crypto articles by default
            # since RSS feeds are primarily crypto
            if "crypto" in user_categories:
                filtered.append(article)

        return filtered
