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
_model_failed = False


def _get_model():
    """Lazy-load the sentence-transformers model once."""
    global _model, _model_failed
    if _model is None and not _model_failed:
        try:
            from sentence_transformers import SentenceTransformer
            logger.info("Loading sentence-transformers model (first run may download ~80MB)...")
            _model = SentenceTransformer("all-MiniLM-L6-v2")
            logger.info("Sentence-transformers model loaded successfully")
        except ImportError:
            _model_failed = True
            logger.warning(
                "sentence-transformers not installed. "
                "Falling back to token similarity dedup."
            )
        except Exception as e:
            _model_failed = True
            logger.error("Failed to load sentence-transformers model: %s. Using token fallback.", e)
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


def token_similarity(title_a: str, title_b: str) -> float:
    """Calculate token overlap (Jaccard similarity) between two titles."""
    import re
    stopwords = {"a", "an", "the", "in", "on", "at", "to", "for", "of", "and", "or", "is", "are", "as", "by", "with", "from", "after", "its", "it"}
    tokens_a = {w for w in re.findall(r"\w+", title_a.lower()) if w not in stopwords and len(w) > 1}
    tokens_b = {w for w in re.findall(r"\w+", title_b.lower()) if w not in stopwords and len(w) > 1}
    if not tokens_a or not tokens_b:
        return 0.0
    intersection = tokens_a & tokens_b
    union = tokens_a | tokens_b
    return len(intersection) / len(union)


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Calculate cosine similarity between two vectors."""
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return float(np.dot(a, b) / (norm_a * norm_b))


class Deduplicator:
    """Two-stage deduplication: exact title hash + semantic/token similarity."""

    def __init__(self, similarity_threshold: float = None):
        self.threshold = similarity_threshold or config.similarity_threshold

    async def deduplicate(self, articles: List[Article]) -> List[Article]:
        """
        Filter out duplicate articles using:
        1. URL uniqueness check
        2. Exact title hash matching
        3. Semantic embedding or token similarity (both DB-level and in-batch)

        Returns only novel (non-duplicate) articles.
        """
        import asyncio

        novel_articles = []
        model = _get_model()

        # Load recent embeddings once per batch to avoid repeated DB queries
        recent_embeddings_raw = await db.get_recent_embeddings(hours=48)
        known_embeddings = []
        for _, emb_bytes in recent_embeddings_raw:
            try:
                known_embeddings.append(np.frombuffer(emb_bytes, dtype=np.float32))
            except Exception:
                pass

        # Load recent titles once for token-similarity fallback
        recent_articles = await db.get_recent_articles(hours=48, limit=100)
        known_titles = [a.get("title", "") for a in recent_articles if a.get("title")]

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

            # Stage 2: Semantic embedding or token similarity
            is_dup = False
            if model is not None:
                try:
                    # Run embedding computation off the event loop
                    new_embedding = await asyncio.to_thread(
                        model.encode, article.title, convert_to_numpy=True
                    )
                    article.embedding = new_embedding.tobytes()

                    for existing_emb in known_embeddings:
                        if cosine_similarity(new_embedding, existing_emb) >= self.threshold:
                            is_dup = True
                            break

                    if not is_dup:
                        known_embeddings.append(new_embedding)

                except Exception as e:
                    logger.error("Embedding dedup error: %s", e)
            else:
                # Token-based similarity fallback
                for past_title in known_titles:
                    if token_similarity(article.title, past_title) >= 0.70:
                        is_dup = True
                        break

                if not is_dup:
                    known_titles.append(article.title)

            if is_dup:
                logger.debug("Similarity duplicate: %s", article.title[:60])
                continue

            novel_articles.append(article)

        logger.info(
            "Dedup: %d articles in → %d novel (filtered %d duplicates)",
            len(articles), len(novel_articles), len(articles) - len(novel_articles),
        )
        return novel_articles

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
