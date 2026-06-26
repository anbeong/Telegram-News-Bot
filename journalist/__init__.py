"""Journalist module — multi-source news fetching."""

from journalist.base_fetcher import Article, BaseFetcher
from journalist.rss_fetcher import RSSFetcher
from journalist.finnhub_fetcher import FinnhubFetcher

__all__ = ["Article", "BaseFetcher", "RSSFetcher", "FinnhubFetcher"]
