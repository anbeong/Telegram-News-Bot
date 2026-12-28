"""
Base fetcher interface and Article data model.
All news source fetchers inherit from BaseFetcher.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Optional


@dataclass
class Article:
    """Unified article representation across all news sources."""

    title: str
    url: str
    source: str
    published_at: Optional[datetime] = None
    content: str = ""
    raw_text: str = ""
    image_url: Optional[str] = None

    # Populated after AI processing
    summary: Optional[str] = None
    sentiment: Optional[str] = None
    sentiment_score: Optional[float] = None

    # Internal tracking
    title_hash: Optional[str] = None
    embedding: Optional[bytes] = None
    article_id: Optional[int] = None

    def __post_init__(self):
        """Ensure published_at is timezone-aware."""
        if self.published_at and self.published_at.tzinfo is None:
            self.published_at = self.published_at.replace(tzinfo=timezone.utc)

    @property
    def age_hours(self) -> float:
        """Calculate article age in hours from now."""
        if not self.published_at:
            return 0.0
        delta = datetime.now(timezone.utc) - self.published_at
        return delta.total_seconds() / 3600

    @property
    def age_display(self) -> str:
        """Human-readable age string in Khmer (e.g., '២ម៉ោង មុន', '១ថ្ងៃ មុន')."""
        hours = self.age_hours
        if hours < 1:
            minutes = int(hours * 60)
            return f"{max(1, minutes)}នាទី មុន"
        elif hours < 24:
            return f"{int(hours)}ម៉ោង មុន"
        else:
            days = int(hours / 24)
            return f"{days}ថ្ងៃ មុន"

    def to_dict(self) -> dict:
        """Convert to dictionary for database storage."""
        return {
            "title": self.title,
            "url": self.url,
            "source": self.source,
            "content": self.content or self.raw_text,
            "image_url": self.image_url or "",
            "summary": self.summary,
            "sentiment": self.sentiment,
            "sentiment_score": self.sentiment_score,
            "title_hash": self.title_hash,
            "embedding": self.embedding,
            "published_at": self.published_at.isoformat() if self.published_at else None,
        }


class BaseFetcher(ABC):
    """Abstract base class for all news fetchers."""

    @abstractmethod
    async def fetch(self, keywords: List[str] = None,
                    max_age_hours: int = 24) -> List[Article]:
        """
        Fetch news articles from the source.

        Args:
            keywords: Optional list of keywords to filter by.
            max_age_hours: Maximum article age in hours.

        Returns:
            List of Article objects.
        """
        ...

    @staticmethod
    def keyword_match(text: str, keywords: List[str]) -> bool:
        """Check if any keyword appears in the text (case-insensitive)."""
        if not keywords:
            return True  # No filter = accept all
        text_lower = text.lower()
        return any(kw.lower() in text_lower for kw in keywords)
