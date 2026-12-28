"""
Async SQLite database layer for the Telegram News Bot.
Manages users, articles, and push history with auto-cleanup.
"""

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import aiosqlite

from config import config

logger = logging.getLogger(__name__)


class Database:
    """Async SQLite database manager with connection pooling."""

    def __init__(self, db_path: str = None):
        self.db_path = db_path or config.db_path
        self._db: Optional[aiosqlite.Connection] = None
        self._lock = asyncio.Lock()

    async def connect(self):
        """Open the database connection and create tables."""
        self._db = await aiosqlite.connect(self.db_path)
        self._db.row_factory = aiosqlite.Row
        await self._db.execute("PRAGMA journal_mode=WAL")
        await self._db.execute("PRAGMA foreign_keys=ON")
        await self._create_tables()
        logger.info("Database connected: %s", self.db_path)

    async def close(self):
        """Close the database connection gracefully."""
        if self._db:
            await self._db.close()
            self._db = None
            logger.info("Database connection closed")

    async def _create_tables(self):
        """Create all required tables if they don't exist."""
        await self._db.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                chat_id INTEGER PRIMARY KEY,
                username TEXT,
                is_active INTEGER DEFAULT 1,
                categories TEXT DEFAULT 'crypto,forex',
                keywords TEXT DEFAULT '',
                digest_schedule TEXT DEFAULT 'both',
                created_at TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                url TEXT UNIQUE NOT NULL,
                source TEXT,
                content TEXT,
                summary TEXT,
                sentiment TEXT,
                sentiment_score REAL,
                impact TEXT DEFAULT 'Medium',
                title_hash TEXT,
                embedding BLOB,
                published_at TEXT,
                processed_at TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS push_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER,
                article_id INTEGER,
                sent_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (chat_id) REFERENCES users(chat_id),
                FOREIGN KEY (article_id) REFERENCES articles(id)
            );

            CREATE INDEX IF NOT EXISTS idx_articles_title_hash ON articles(title_hash);
            CREATE INDEX IF NOT EXISTS idx_articles_url ON articles(url);
            CREATE INDEX IF NOT EXISTS idx_articles_processed ON articles(processed_at);
            CREATE INDEX IF NOT EXISTS idx_push_history_chat ON push_history(chat_id, article_id);
        """)

        # Schema migration
        try:
            await self._db.execute("ALTER TABLE articles ADD COLUMN impact TEXT DEFAULT 'Medium'")
        except aiosqlite.OperationalError:
            pass
            
        try:
            await self._db.execute("ALTER TABLE articles ADD COLUMN khmer_title TEXT DEFAULT ''")
        except aiosqlite.OperationalError:
            pass
            
        try:
            await self._db.execute("ALTER TABLE articles ADD COLUMN key_assets TEXT DEFAULT ''")
        except aiosqlite.OperationalError:
            pass

        try:
            await self._db.execute("ALTER TABLE articles ADD COLUMN image_url TEXT DEFAULT ''")
        except aiosqlite.OperationalError:
            pass

        await self._db.commit()

    # ── User Operations ───────────────────────────────────────────────────

    async def upsert_user(self, chat_id: int, username: str = None) -> bool:
        """Add or reactivate a user. Returns True if newly created."""
        async with self._lock:
            cursor = await self._db.execute(
                "SELECT chat_id, is_active FROM users WHERE chat_id = ?", (chat_id,)
            )
            existing = await cursor.fetchone()

            if existing:
                if not existing["is_active"]:
                    await self._db.execute(
                        "UPDATE users SET is_active = 1, username = ? WHERE chat_id = ?",
                        (username, chat_id),
                    )
                    await self._db.commit()
                return False  # Not newly created
            else:
                await self._db.execute(
                    "INSERT INTO users (chat_id, username) VALUES (?, ?)",
                    (chat_id, username),
                )
                await self._db.commit()
                return True  # Newly created

    async def deactivate_user(self, chat_id: int):
        """Mark a user as inactive (soft delete)."""
        async with self._lock:
            await self._db.execute(
                "UPDATE users SET is_active = 0 WHERE chat_id = ?", (chat_id,)
            )
            await self._db.commit()

    async def get_active_users(self) -> List[Dict[str, Any]]:
        """Get all active subscribers."""
        cursor = await self._db.execute(
            "SELECT * FROM users WHERE is_active = 1"
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    async def get_user(self, chat_id: int) -> Optional[Dict[str, Any]]:
        """Get a single user by chat_id."""
        cursor = await self._db.execute(
            "SELECT * FROM users WHERE chat_id = ?", (chat_id,)
        )
        row = await cursor.fetchone()
        return dict(row) if row else None

    async def update_user_settings(self, chat_id: int, **kwargs):
        """Update specific user settings."""
        allowed_fields = {"categories", "keywords", "digest_schedule"}
        updates = {k: v for k, v in kwargs.items() if k in allowed_fields}
        if not updates:
            return

        set_clause = ", ".join(f"{k} = ?" for k in updates)
        values = list(updates.values()) + [chat_id]

        async with self._lock:
            await self._db.execute(
                f"UPDATE users SET {set_clause} WHERE chat_id = ?", values
            )
            await self._db.commit()

    # ── Article Operations ────────────────────────────────────────────────

    async def article_exists(self, url: str) -> bool:
        """Check if an article URL already exists in the database."""
        cursor = await self._db.execute(
            "SELECT 1 FROM articles WHERE url = ?", (url,)
        )
        return await cursor.fetchone() is not None

    async def title_hash_exists(self, title_hash: str) -> bool:
        """Check if a title hash already exists (exact dedup)."""
        cursor = await self._db.execute(
            "SELECT 1 FROM articles WHERE title_hash = ?", (title_hash,)
        )
        return await cursor.fetchone() is not None

    @staticmethod
    def _parse_article_row(row) -> Dict[str, Any]:
        """Convert a database row into an article dict with parsed key_assets."""
        d = dict(row)
        if "key_assets" in d and d["key_assets"]:
            if isinstance(d["key_assets"], str):
                d["key_assets"] = [x.strip() for x in d["key_assets"].split(",") if x.strip()]
            elif not isinstance(d["key_assets"], list):
                d["key_assets"] = []
        else:
            d["key_assets"] = []
        return d

    async def insert_article(self, article_data: Dict[str, Any]) -> Optional[int]:
        """Insert a new article. Returns the article ID or None if duplicate."""
        assets_input = article_data.get("key_assets", [])
        if isinstance(assets_input, list):
            assets_str = ",".join(str(x).strip() for x in assets_input if str(x).strip())
        elif isinstance(assets_input, str):
            assets_str = assets_input.strip()
        else:
            assets_str = ""

        async with self._lock:
            try:
                cursor = await self._db.execute(
                    """INSERT INTO articles
                       (title, url, source, content, summary, sentiment,
                        sentiment_score, impact, title_hash, embedding, published_at,
                        khmer_title, key_assets, image_url)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        article_data.get("title"),
                        article_data.get("url"),
                        article_data.get("source"),
                        article_data.get("content"),
                        article_data.get("summary"),
                        article_data.get("sentiment"),
                        article_data.get("sentiment_score"),
                        article_data.get("impact", "Medium"),
                        article_data.get("title_hash"),
                        article_data.get("embedding"),
                        article_data.get("published_at"),
                        article_data.get("khmer_title", ""),
                        assets_str,
                        article_data.get("image_url") or "",
                    ),
                )
                await self._db.commit()
                return cursor.lastrowid
            except aiosqlite.IntegrityError:
                logger.debug("Duplicate article URL: %s", article_data.get("url"))
                return None

    async def update_article_ai(self, article_id: int, summary: str,
                                 sentiment: str, sentiment_score: float, impact: str = "Medium"):
        """Update an article with AI-generated summary, sentiment, and impact."""
        async with self._lock:
            await self._db.execute(
                """UPDATE articles
                   SET summary = ?, sentiment = ?, sentiment_score = ?, impact = ?
                   WHERE id = ?""",
                (summary, sentiment, sentiment_score, impact, article_id),
            )
            await self._db.commit()

    async def get_recent_articles(self, hours: int = 24,
                                   limit: int = 50,
                                   summarized_only: bool = False) -> List[Dict[str, Any]]:
        """Get articles from the last N hours."""
        since = (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
        summary_filter = "AND summary IS NOT NULL AND khmer_title != ''" if summarized_only else ""
        cursor = await self._db.execute(
            f"""SELECT * FROM articles
               WHERE processed_at >= ?
               {summary_filter}
               ORDER BY processed_at DESC
               LIMIT ?""",
            (since, limit),
        )
        rows = await cursor.fetchall()
        return [self._parse_article_row(row) for row in rows]

    async def get_recent_embeddings(self, hours: int = 48) -> List[Tuple[int, bytes]]:
        """Get embeddings of recent articles for semantic dedup."""
        since = (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
        cursor = await self._db.execute(
            """SELECT id, embedding FROM articles
               WHERE embedding IS NOT NULL AND processed_at >= ?""",
            (since,),
        )
        rows = await cursor.fetchall()
        return [(row["id"], row["embedding"]) for row in rows]

    async def search_articles(self, keyword: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Search articles by keyword in title or content."""
        pattern = f"%{keyword}%"
        cursor = await self._db.execute(
            """SELECT * FROM articles
               WHERE (title LIKE ? OR content LIKE ?)
               AND processed_at >= datetime('now', '-24 hours')
               ORDER BY processed_at DESC
               LIMIT ?""",
            (pattern, pattern, limit),
        )
        rows = await cursor.fetchall()
        return [self._parse_article_row(row) for row in rows]

    # ── Push History ──────────────────────────────────────────────────────

    async def record_push(self, chat_id: int, article_id: int):
        """Record that an article was sent to a user."""
        async with self._lock:
            await self._db.execute(
                "INSERT INTO push_history (chat_id, article_id) VALUES (?, ?)",
                (chat_id, article_id),
            )
            await self._db.commit()

    async def was_article_pushed(self, chat_id: int, article_id: int) -> bool:
        """Check if a specific article was already pushed to a user."""
        cursor = await self._db.execute(
            "SELECT 1 FROM push_history WHERE chat_id = ? AND article_id = ?",
            (chat_id, article_id),
        )
        return await cursor.fetchone() is not None

    async def get_unpushed_articles(self, chat_id: int,
                                     limit: int = 10) -> List[Dict[str, Any]]:
        """Get articles that haven't been pushed to a specific user yet."""
        cursor = await self._db.execute(
            """SELECT a.* FROM articles a
               WHERE a.summary IS NOT NULL
               AND a.id NOT IN (
                   SELECT article_id FROM push_history WHERE chat_id = ?
               )
               ORDER BY a.processed_at DESC
               LIMIT ?""",
            (chat_id, limit),
        )
        rows = await cursor.fetchall()
        return [self._parse_article_row(row) for row in rows]

    # ── Maintenance ───────────────────────────────────────────────────────

    async def cleanup_old_articles(self):
        """Remove articles older than the retention period."""
        cutoff = (
            datetime.now(timezone.utc)
            - timedelta(days=config.article_retention_days)
        ).strftime("%Y-%m-%d %H:%M:%S")

        async with self._lock:
            # Delete push history for old articles
            await self._db.execute(
                """DELETE FROM push_history
                   WHERE article_id IN (
                       SELECT id FROM articles WHERE processed_at < ?
                   )""",
                (cutoff,),
            )
            # Delete old articles
            result = await self._db.execute(
                "DELETE FROM articles WHERE processed_at < ?", (cutoff,)
            )
            await self._db.commit()
            count = result.rowcount
            if count > 0:
                logger.info("Cleaned up %d old articles", count)


# Singleton database instance
db = Database()
