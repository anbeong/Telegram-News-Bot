"""
Deduplication engine — exact title hash + semantic embedding similarity.
Prevents duplicate/near-duplicate news from being processed and pushed.
"""

import hashlib
import logging
from typing import List, Optional, Tuple

import numpy as np

from config import config
from database import db
from journalist.base_fetcher import Article

logger = logging.getLogger(__name__)

# Lazy-loaded sentence transformer model
_model = None


def _get_model():
    """Lazy-load the sentence-transformers model."""
    global _model
    if _model is None:
        try:
            from sentence_transformers import SentenceTransformer
            logger.info("Loading sentence-transformers model (first run may download ~80MB)...")
            _model = SentenceTransformer("all-MiniLM-L6-v2")
            logger.info("Sentence-transformers model loaded successfully")
        except ImportError:
            logger.warning(
                "sentence-transformers not installed. "
                "Semantic dedup disabled. Install with: pip install sentence-transformers"
            )
        except Exception as e:
            logger.error("Failed to load sentence-transformers model: %s", e)
    return _model


def normalize_title(title: str) -> str:
    """Normalize a title for exact matching."""
    title = title.lower().strip()
    # Remove common prefixes like "BREAKING:", "UPDATED:", etc.
    for prefix in ("breaking:", "update:", "updated:", "exclusive:", "just in:"):
        if title.startswith(prefix):
            title = title[len(prefix):].strip()
    # Remove extra whitespace
    import re
    title = re.sub(r"\s+", " ", title)
    return title


def hash_title(title: str) -> str:
    """Generate a hash of the normalized title."""
    normalized = normalize_title(title)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Calculate cosine similarity between two vectors."""
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return float(np.dot(a, b) / (norm_a * norm_b))


class Deduplicator:
    """Two-stage deduplication: exact title hash + semantic similarity."""

    def __init__(self, similarity_threshold: float = None):
        self.threshold = similarity_threshold or config.similarity_threshold

    async def deduplicate(self, articles: List[Article]) -> List[Article]:
        """
        Filter out duplicate articles using:
        1. URL uniqueness check
        2. Exact title hash matching
        3. Semantic embedding similarity

        Returns only novel (non-duplicate) articles.
        """
        novel_articles = []

        for article in articles:
            # Stage 0: URL check
            if await db.article_exists(article.url):
                logger.debug("URL duplicate: %s", article.url[:80])
                continue

            # Stage 1: Exact title hash
            article.title_hash = hash_title(article.title)
            if await db.title_hash_exists(article.title_hash):
                logger.debug("Title hash duplicate: %s", article.title[:60])
                continue

            # Stage 2: Semantic similarity
            is_semantic_dup = await self._check_semantic_duplicate(article)
            if is_semantic_dup:
                logger.debug("Semantic duplicate: %s", article.title[:60])
                continue

            novel_articles.append(article)

        logger.info(
            "Dedup: %d articles in → %d novel (filtered %d duplicates)",
            len(articles), len(novel_articles), len(articles) - len(novel_articles),
        )
        return novel_articles

    async def _check_semantic_duplicate(self, article: Article) -> bool:
        """Check if an article is semantically similar to recent articles."""
        model = _get_model()
        if model is None:
            # Semantic dedup unavailable — skip this stage
            return False

        try:
            # Encode the new article title
            new_embedding = model.encode(article.title, convert_to_numpy=True)
            article.embedding = new_embedding.tobytes()

            # Get recent embeddings from DB
            recent = await db.get_recent_embeddings(hours=48)
            if not recent:
                return False

            # Compare against each recent article
            for _, emb_bytes in recent:
                existing_emb = np.frombuffer(emb_bytes, dtype=np.float32)
                similarity = cosine_similarity(new_embedding, existing_emb)
                if similarity >= self.threshold:
                    return True

            return False

        except Exception as e:
            logger.error("Semantic dedup error: %s", e)
            return False

    @staticmethod
    def deduplicate_batch_local(articles: List[Article]) -> List[Article]:
        """
        Quick local dedup within a single batch (before DB check).
        Removes exact title duplicates within the batch itself.
        """
        seen_titles = set()
        seen_urls = set()
        unique = []

        for article in articles:
            normalized = normalize_title(article.title)
            if normalized in seen_titles or article.url in seen_urls:
                continue
            seen_titles.add(normalized)
            seen_urls.add(article.url)
            unique.append(article)

        return unique
