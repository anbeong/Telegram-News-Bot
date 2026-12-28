"""
Configuration module for the Telegram News Bot.
Loads environment variables and provides typed configuration dataclass.
Supports Gemini and DeepSeek LLM providers.
"""

import os
from dataclasses import dataclass, field
from typing import List
from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    """Central configuration loaded from environment variables."""

    # ── Telegram ──────────────────────────────────────────────────────────
    telegram_bot_token: str = ""
    telegram_channel_id: str = ""

    # ── LLM Provider ─────────────────────────────────────────────────────
<<<<<<< HEAD
    llm_provider: str = "clinepass"  # "gemini", "deepseek", "clinepass", "muse", "openrouter", or "custom"
=======
    llm_provider: str = "clinepass"  # "gemini", "deepseek", or "clinepass"
>>>>>>> 194b8bc39854b6e50df6d46377c676fb0bfc6915

    # ── Google Gemini ─────────────────────────────────────────────────────
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    gemini_base_url: str = ""

    # ── DeepSeek ──────────────────────────────────────────────────────────
    deepseek_api_key: str = ""
    deepseek_model: str = "deepseek-chat"
    deepseek_base_url: str = "https://api.deepseek.com"

    # ── ClinePass ─────────────────────────────────────────────────────────
    clinepass_api_key: str = ""
<<<<<<< HEAD
    clinepass_model: str = "deepseek/deepseek-chat-v3.1"
    clinepass_base_url: str = "https://api.cline.bot/api/v1"

    # ── Muse AI (Meta Model API / OpenAI-compatible) ──────────────────────
    muse_api_key: str = ""
    muse_model: str = "muse-spark-1.1"
    muse_base_url: str = "https://api.meta.ai/v1"

    # ── OpenRouter (Third-party gateway for all models) ───────────────────
    openrouter_api_key: str = ""
    openrouter_model: str = "meta/muse-spark-open"
    openrouter_base_url: str = "https://openrouter.ai/api/v1"

    # ── Custom OpenAI-compatible Gateway (LiteLLM, Groq, OneAPI, Ollama…) ─
    custom_api_key: str = ""
    custom_model: str = ""
    custom_base_url: str = ""

=======
    clinepass_model: str = "deepseek/deepseek-chat"
    clinepass_base_url: str = "https://api.cline.bot/api/v1"

>>>>>>> 194b8bc39854b6e50df6d46377c676fb0bfc6915
    # ── Finnhub (optional) ────────────────────────────────────────────────
    finnhub_api_key: str = ""

    # ── RSS Feeds ─────────────────────────────────────────────────────────
    rss_feeds: List[str] = field(default_factory=list)

    # ── Scheduling ────────────────────────────────────────────────────────
    morning_digest_hour: int = 9     # UTC
    evening_digest_hour: int = 21    # UTC
    fetch_interval_minutes: int = 15
    scalp_interval_hours: int = 2
    scalp_pairs: List[str] = field(default_factory=lambda: [
        "BTCUSDT", "ETHUSDT", "BNBUSDT", "XAUUSD", "EURUSD", "GBPUSD", "SOLUSDT", "XRPUSDT",
    ])

    # ── AI Processing ─────────────────────────────────────────────────────
    min_impact_level: str = "Medium"
    similarity_threshold: float = 0.85
    summary_min_words: int = 100
    summary_max_words: int = 180

    # ── Database ──────────────────────────────────────────────────────────
    db_path: str = "news_bot.db"
    article_retention_days: int = 7

    # ── Source & Broadcast Controls ───────────────────────────────────────
    enable_sosovalue: bool = True
    sosovalue_headless: bool = True
    channel_broadcast_limit: int = 2
    channel_cooldown_minutes: int = 5

    # ── Defaults ──────────────────────────────────────────────────────────
    default_rss_feeds: List[str] = field(default_factory=lambda: [
        "https://www.coindesk.com/arc/outboundfeeds/rss/",
        "https://cointelegraph.com/rss",
        "https://bitcoinmagazine.com/feed",
        "https://cryptoslate.com/feed/",
        "https://www.theblock.co/rss.xml",
        "https://www.forexlive.com/feed/news",
        "https://www.kitco.com/news/rss",
    ])

    # ── Finnhub Categories ────────────────────────────────────────────────
    finnhub_categories: List[str] = field(default_factory=lambda: [
        "crypto", "forex", "merger",
    ])

    def __post_init__(self):
        """Load values from environment, falling back to defaults."""
        self.telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN", self.telegram_bot_token)
        self.telegram_channel_id = os.getenv("TELEGRAM_CHANNEL_ID", self.telegram_channel_id)

        # LLM Provider
        self.llm_provider = os.getenv("LLM_PROVIDER", self.llm_provider).lower()

        # Gemini
        self.gemini_api_key = os.getenv("GEMINI_API_KEY", self.gemini_api_key)
        self.gemini_model = os.getenv("GEMINI_MODEL", self.gemini_model)
        self.gemini_base_url = os.getenv("GEMINI_BASE_URL", self.gemini_base_url)

        # DeepSeek
        self.deepseek_api_key = os.getenv("DEEPSEEK_API_KEY", self.deepseek_api_key)
        self.deepseek_model = os.getenv("DEEPSEEK_MODEL", self.deepseek_model)
        self.deepseek_base_url = os.getenv("DEEPSEEK_BASE_URL", self.deepseek_base_url)

        # ClinePass
        self.clinepass_api_key = os.getenv("CLINEPASS_API_KEY", self.clinepass_api_key)
        self.clinepass_model = os.getenv("CLINEPASS_MODEL", self.clinepass_model)
        self.clinepass_base_url = os.getenv("CLINEPASS_BASE_URL", self.clinepass_base_url)

<<<<<<< HEAD
        # Muse AI
        self.muse_api_key = os.getenv("MUSE_API_KEY", self.muse_api_key)
        self.muse_model = os.getenv("MUSE_MODEL", self.muse_model)
        self.muse_base_url = os.getenv("MUSE_BASE_URL", self.muse_base_url)

        # OpenRouter
        self.openrouter_api_key = os.getenv("OPENROUTER_API_KEY", self.openrouter_api_key)
        self.openrouter_model = os.getenv("OPENROUTER_MODEL", self.openrouter_model)
        self.openrouter_base_url = os.getenv("OPENROUTER_BASE_URL", self.openrouter_base_url)

        # Custom OpenAI-compatible gateway
        self.custom_api_key = os.getenv("CUSTOM_API_KEY", self.custom_api_key)
        self.custom_model = os.getenv("CUSTOM_MODEL", self.custom_model)
        self.custom_base_url = os.getenv("CUSTOM_BASE_URL", self.custom_base_url)

=======
>>>>>>> 194b8bc39854b6e50df6d46377c676fb0bfc6915
        # Finnhub
        self.finnhub_api_key = os.getenv("FINNHUB_API_KEY", self.finnhub_api_key)

        # RSS feeds: from env (comma-separated) or defaults
        rss_env = os.getenv("RSS_FEEDS", "")
        if rss_env:
            self.rss_feeds = [url.strip() for url in rss_env.split(",") if url.strip()]
        else:
            self.rss_feeds = list(self.default_rss_feeds)

        # Scheduling
        self.morning_digest_hour = int(os.getenv("MORNING_DIGEST_HOUR", self.morning_digest_hour))
        self.evening_digest_hour = int(os.getenv("EVENING_DIGEST_HOUR", self.evening_digest_hour))
        self.fetch_interval_minutes = int(os.getenv("FETCH_INTERVAL_MINUTES", self.fetch_interval_minutes))
        self.scalp_interval_hours = max(1, int(os.getenv("SCALP_INTERVAL_HOURS", self.scalp_interval_hours)))
        scalp_pairs_env = os.getenv("SCALP_PAIRS", "")
        if scalp_pairs_env:
            self.scalp_pairs = [p.strip().upper() for p in scalp_pairs_env.split(",") if p.strip()]

        # AI
        self.min_impact_level = os.getenv("MIN_IMPACT_LEVEL", self.min_impact_level)
        self.similarity_threshold = float(os.getenv("SIMILARITY_THRESHOLD", self.similarity_threshold))
        self.summary_min_words = int(os.getenv("SUMMARY_MIN_WORDS", self.summary_min_words))
        self.summary_max_words = int(os.getenv("SUMMARY_MAX_WORDS", self.summary_max_words))

        # Database
        self.db_path = os.getenv("DB_PATH", self.db_path)
        self.article_retention_days = int(os.getenv("ARTICLE_RETENTION_DAYS", self.article_retention_days))

        # Source & Broadcast Controls
        self.enable_sosovalue = os.getenv("ENABLE_SOSOVALUE", str(self.enable_sosovalue)).lower() in ("true", "1", "yes")
        self.sosovalue_headless = os.getenv("SOSOVALUE_HEADLESS", str(self.sosovalue_headless)).lower() in ("true", "1", "yes")
        self.channel_broadcast_limit = int(os.getenv("CHANNEL_BROADCAST_LIMIT", self.channel_broadcast_limit))
        self.channel_cooldown_minutes = int(os.getenv("CHANNEL_COOLDOWN_MINUTES", self.channel_cooldown_minutes))

    @property
    def active_llm_key(self) -> str:
        """Get the API key for the active LLM provider."""
        if self.llm_provider == "deepseek":
            return self.deepseek_api_key
        elif self.llm_provider == "clinepass":
            return self.clinepass_api_key
<<<<<<< HEAD
        elif self.llm_provider == "muse":
            return self.muse_api_key
        elif self.llm_provider == "openrouter":
            return self.openrouter_api_key
        elif self.llm_provider == "custom":
            return self.custom_api_key
=======
>>>>>>> 194b8bc39854b6e50df6d46377c676fb0bfc6915
        return self.gemini_api_key

    def validate(self) -> List[str]:
        """Return a list of configuration errors (empty if valid)."""
        errors = []
        if not self.telegram_bot_token:
            errors.append("TELEGRAM_BOT_TOKEN is required")

        # Validate active LLM provider
        valid_providers = {"gemini", "deepseek", "clinepass", "muse", "openrouter", "custom"}
        if self.llm_provider not in valid_providers:
            errors.append(f"Invalid LLM_PROVIDER '{self.llm_provider}'. Choose one of: {', '.join(sorted(valid_providers))}")
        elif self.llm_provider == "deepseek":
            if not self.deepseek_api_key:
                errors.append("DEEPSEEK_API_KEY is required when LLM_PROVIDER=deepseek")
        elif self.llm_provider == "clinepass":
            if not self.clinepass_api_key:
                errors.append("CLINEPASS_API_KEY is required when LLM_PROVIDER=clinepass")
<<<<<<< HEAD
        elif self.llm_provider == "muse":
            if not self.muse_api_key:
                errors.append("MUSE_API_KEY is required when LLM_PROVIDER=muse")
        elif self.llm_provider == "openrouter":
            if not self.openrouter_api_key:
                errors.append("OPENROUTER_API_KEY is required when LLM_PROVIDER=openrouter")
        elif self.llm_provider == "custom":
            if not self.custom_api_key:
                errors.append("CUSTOM_API_KEY is required when LLM_PROVIDER=custom")
            if not self.custom_base_url:
                errors.append("CUSTOM_BASE_URL is required when LLM_PROVIDER=custom")
            if not self.custom_model:
                errors.append("CUSTOM_MODEL is required when LLM_PROVIDER=custom")
        elif self.llm_provider == "gemini":
=======
        else:
>>>>>>> 194b8bc39854b6e50df6d46377c676fb0bfc6915
            if not self.gemini_api_key:
                errors.append("GEMINI_API_KEY is required when LLM_PROVIDER=gemini")

        if not self.rss_feeds:
            errors.append("At least one RSS feed URL is required")
        return errors


# Singleton config instance
config = Config()
