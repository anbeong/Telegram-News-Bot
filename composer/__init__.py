"""Composer module — AI-driven news processing."""

from composer.deduplicator import Deduplicator
from composer.summarizer import Summarizer
from composer.sentiment import SentimentAnalyzer

__all__ = ["Deduplicator", "Summarizer", "SentimentAnalyzer"]
