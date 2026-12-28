# 🤖 Telegram Crypto & Forex News Bot (ភាសាខ្មែរ)

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![Telegram Bot API](https://img.shields.io/badge/Telegram%20Bot%20API-v21.5-blue)](https://python-telegram-bot.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

An advanced, AI-powered Telegram Bot that aggregates real-time cryptocurrency, forex, macroeconomic, and M&A intelligence from multiple global sources. It performs intelligent deduplication, generates executive summaries in **native Khmer (ភាសាខ្មែរ)**, classifies market sentiment, and broadcasts high-impact market updates and automated technical analysis signals.

---

## ✨ Key Features

| Feature | Description |
|---------|-------------|
| 📰 **Multi-Source Aggregation** | Collects news from top RSS feeds (CoinDesk, Cointelegraph, Bitcoin Magazine, CryptoSlate, The Block, ForexLive, Kitco), Finnhub API (Crypto, Forex, M&A, Macro), and **SoSoValue Research** (fetched via Playwright Stealth to bypass Cloudflare protection). |
| 🧠 **Multi-Provider AI Summarization** | Translates and summarizes news into 100–180 word executive digests in **native Khmer (ភាសាខ្មែរ)**. Supports **Google Gemini** (`gemini-2.0-flash`), **DeepSeek** (`deepseek-chat`), and **ClinePass API** (`deepseek/deepseek-chat` proxy) with automatic provider fallback. |
| 📊 **Sentiment & Impact Rating** | Automatically classifies article market sentiment (Bullish 🟢 / Bearish 🔴 / Neutral ⚪) and assigns impact ratings (High / Medium / Low). High-impact updates are automatically broadcast to your Telegram Channel. |
| 📈 **Automated Technical Analysis (ICT + PAC)** | Hourly automated analysis of crypto/forex/commodity pairs using **yfinance** candlestick data (OHLCV). Evaluates Market Structure Shifts (BOS, CHoCH), Order Blocks (OB), Fair Value Gaps (FVG), and Liquidity Sweeps to deliver actionable trading setups with Entry, Stop Loss, Take Profit targets, and Khmer reasoning. |
| 🔍 **Smart Semantic Deduplication** | Hybrid deduplication pipeline using title hash matching combined with local vector similarity embeddings (`sentence-transformers`) to eliminate duplicate stories across sources. |
| ⏰ **Scheduled Digests** | Automated Morning (09:00 UTC) and Evening (21:00 UTC) digests pushed directly to active subscribers. |
| ⚙️ **Interactive User Settings** | Dynamic Telegram inline keyboard menus allowing users to toggle news categories (Crypto ₿, Forex 💱, M&A 🤝) and push schedules (Both, Morning, Evening, Off). |
| 🏷️ **Custom Keyword Watchlist** | Add personalized watchlists (e.g. `/keywords BTC, ETH, EUR/USD, Fed Rate`) to filter delivered articles. |
| 🔎 **On-Demand Search & Scalp** | Send any free-text query (e.g., `Bitcoin`, `Fed Rate`) for instant cache search and live fetch, or run on-demand technical analysis with `/scalp BTCUSDT`. |

---

## 🏗️ System Architecture

```
                       ┌──────────────────────────────────────────────────┐
                       │               JOURNALIST (FETCHERS)               │
                       ├──────────────┬──────────────────┬────────────────┤
                       │  RSS Feeds   │   Finnhub API    │   SoSoValue    │
                       │ (CoinDesk,   │ (Crypto, Forex,  │  (Playwright   │
                       │ Cointelegraph│    Macro, M&A)   │    Stealth)    │
                       └──────┬───────┴────────┬─────────┴────────┬───────┘
                              │                │                  │
                              └────────────────┼──────────────────┘
                                               ▼
                       ┌──────────────────────────────────────────────────┐
                       │               COMPOSER (AI ENGINES)              │
                       ├──────────────────────────────────────────────────┤
                       │  • Deduplicator (Title Hash + SentenceEmbeddings)│
                       │  • Summarizer (Gemini / DeepSeek / ClinePass)    │
                       │  • Sentiment & Impact Analyzer                   │
                       │  • Technical Analyst (yfinance + ICT/PAC Engine)  │
                       └───────────────────────┬──────────────────────────┘
                                               │
                                               ▼
                       ┌──────────────────────────────────────────────────┐
                       │               PUBLISHER & HANDLERS               │
                       ├───────────────────────┬──────────────────────────┤
                       │  Telegram Bot API     │   Broadcast Channel      │
                       │  • Commands & Queries │   • High-Impact News     │
                       │  • Dynamic Keyboards  │   • ICT Trade Signals    │
                       └───────────────────────┴──────────────────────────┘
```

---

## 🚀 Quick Start

### 1. Prerequisites

- **Python 3.10+**
- **Telegram Bot Token** (from [@BotFather](https://t.me/BotFather))
- **Telegram Channel ID** *(optional)* (e.g., `@kryptokhchanel` for broadcasts and trading signals)
- **AI Provider API Key** (At least one of the following):
  - Google Gemini API Key (from [Google AI Studio](https://aistudio.google.com/))
  - DeepSeek API Key (from [DeepSeek Platform](https://platform.deepseek.com/))
  - ClinePass API Key (from [Cline Pass](https://cline.bot/))
- **Finnhub API Key** *(optional)* (from [finnhub.io](https://finnhub.io/))

### 2. Installation

```bash
<<<<<<< HEAD
# Navigate to project directory
cd "e:\Forex\Telegram News Bot"
=======
# Clone or navigate to the project directory
cd "d:\Telegram News Bot"
>>>>>>> 194b8bc39854b6e50df6d46377c676fb0bfc6915

# Create and activate a Python virtual environment
python -m venv venv
venv\Scripts\activate      # Windows
# source venv/bin/activate # Linux/macOS

# Install required Python dependencies
pip install -r requirements.txt

# Install Playwright browser binaries (required for SoSoValue stealth scraper)
playwright install chromium
```

### 3. Configuration

Copy the template environment file:

```bash
copy .env.example .env
```

Edit `.env` and fill in your credentials:

```env
TELEGRAM_BOT_TOKEN=your_telegram_bot_token_here
LLM_PROVIDER=clinepass # Options: gemini, deepseek, clinepass

# Set key corresponding to selected LLM_PROVIDER
CLINEPASS_API_KEY=your_clinepass_key_here
# GEMINI_API_KEY=your_gemini_key_here
# DEEPSEEK_API_KEY=your_deepseek_key_here
```

### 4. Run the Bot

```bash
python main.py
```

---

## 📋 Bot Commands Reference

| Command | Description |
|---------|-------------|
| `/start` | Register as a subscriber and activate daily news digest pushes. |
| `/stop` | Pause your news subscription (saves your custom preferences). |
| `/digest` | Trigger an immediate live news digest push. |
| `/settings` | Open interactive inline keyboard menu to customize categories and push schedules. |
| `/keywords BTC, ETH` | Set a custom keyword watchlist to filter your news digest. |
| `/keywords clear` | Reset keyword watchlist and receive all news categories. |
| `/scalp [SYMBOL]` | Generate on-demand ICT + PAC technical analysis for a pair (e.g., `/scalp BTCUSDT`, `/scalp XAUUSD`, `/scalp EURUSD`). |
| `/help` | View help documentation, available commands, and sentiment indicator legends. |

💡 **Free-Text Search:** Users can send any text message directly (e.g., `Ethereum`, `Fed Rate`, `Gold`) to search the cached news database or trigger a live search.

---

## 📁 Project Structure

<<<<<<< HEAD
- [main.py](file:///e:/Forex/Telegram%20News%20Bot/main.py) - Entry point & pipeline orchestrator. Sets up the Telegram bot, schedules recurring fetch jobs, digest pushes, and the hourly market analysis.
- [config.py](file:///e:/Forex/Telegram%20News%20Bot/config.py) - Configuration dataclass that loads and validates environment variables.
- [database.py](file:///e:/Forex/Telegram%20News%20Bot/database.py) - Async SQLite database layer managing users, articles, and push history with automated data retention cleanup.
- **`journalist/`** - News & market data fetching modules:
  - [base_fetcher.py](file:///e:/Forex/Telegram%20News%20Bot/journalist/base_fetcher.py) - Base abstract class and article dataclass definition.
  - [rss_fetcher.py](file:///e:/Forex/Telegram%20News%20Bot/journalist/rss_fetcher.py) - RSS feed aggregator.
  - [finnhub_fetcher.py](file:///e:/Forex/Telegram%20News%20Bot/journalist/finnhub_fetcher.py) - Finnhub API client for forex, mergers, and macro news.
  - [sosovalue_fetcher.py](file:///e:/Forex/Telegram%20News%20Bot/journalist/sosovalue_fetcher.py) - Playwright Stealth fetcher parsing latest crypto research from SoSoValue.
  - [market_fetcher.py](file:///e:/Forex/Telegram%20News%20Bot/journalist/market_fetcher.py) - Downloads OHLCV candlestick data from Yahoo Finance.
- **`composer/`** - AI processing & analysis engines:
  - [deduplicator.py](file:///e:/Forex/Telegram%20News%20Bot/composer/deduplicator.py) - Performs exact title hash checks and semantic similarity embedding checks.
  - [summarizer.py](file:///e:/Forex/Telegram%20News%20Bot/composer/summarizer.py) - Orchestrates Google Gemini and DeepSeek API calls to output Khmer news translations, summaries, and sentiments.
  - [sentiment.py](file:///e:/Forex/Telegram%20News%20Bot/composer/sentiment.py) - Sentiment categorization formatting utilities.
  - [technical_analyst.py](file:///e:/Forex/Telegram%20News%20Bot/composer/technical_analyst.py) - Performs ICT & PAC analysis on market data using LLMs to generate trading signals in Khmer.
- **`publisher/`** - Formatting and message transmission logic:
  - [formatter.py](file:///e:/Forex/Telegram%20News%20Bot/publisher/formatter.py) - Formats HTML output templates in native Khmer (welcome messages, news digests, search results, and trading signals).
  - [sender.py](file:///e:/Forex/Telegram%20News%20Bot/publisher/sender.py) - Direct message sender and channel broadcaster wrapper.
- **`handlers/`** - Telegram update handlers:
  - [commands.py](file:///e:/Forex/Telegram%20News%20Bot/handlers/commands.py) - Handles bot commands (`/start`, `/stop`, `/settings`, `/keywords`, `/digest`, `/scalp`, and button interactions).
  - [queries.py](file:///e:/Forex/Telegram%20News%20Bot/handlers/queries.py) - Catch-all handler for free-text search queries.
=======
```
d:/Telegram News Bot/
├── main.py                    # Entry point & asyncio pipeline orchestrator
├── config.py                  # Dataclass configuration manager loading .env
├── database.py                # Async SQLite database layer (aiosqlite)
├── requirements.txt           # Python dependency requirements
├── .env.example               # Environment variables template
├── journalist/                # Data collection & scraping modules
│   ├── base_fetcher.py        # Base fetcher abstract class & Article model
│   ├── rss_fetcher.py         # Multi-feed RSS aggregator
│   ├── finnhub_fetcher.py     # Finnhub API market & macro fetcher
│   ├── sosovalue_fetcher.py   # Playwright Stealth scraper for SoSoValue Research
│   └── market_fetcher.py      # yfinance OHLCV candlestick data fetcher
├── composer/                  # AI processing & analysis engines
│   ├── deduplicator.py        # Exact hash & sentence-transformers semantic dedup
│   ├── summarizer.py          # Multi-LLM provider client (Gemini / DeepSeek / ClinePass)
│   ├── sentiment.py           # Sentiment categorization & formatting utilities
│   └── technical_analyst.py   # ICT & PAC strategy engine for trade setups
├── publisher/                 # Formatting & delivery layer
│   ├── formatter.py           # Native Khmer HTML message template builder
│   └── sender.py              # Telegram direct messaging & channel broadcaster
└── handlers/                  # Telegram bot event handlers
    ├── commands.py            # Command handlers & inline keyboard callbacks
    └── queries.py             # Free-text search query handler
```
>>>>>>> 194b8bc39854b6e50df6d46377c676fb0bfc6915

---

## ⚙️ Configuration Variables Matrix

| Variable | Default | Description |
|----------|---------|-------------|
| `TELEGRAM_BOT_TOKEN` | *Required* | Telegram API token from @BotFather |
| `TELEGRAM_CHANNEL_ID` | *Optional* | Broadcast channel username/ID (e.g., `@kryptokhchanel`) |
<<<<<<< HEAD
| `LLM_PROVIDER` | `clinepass` | Primary LLM provider (`gemini`, `deepseek`, `clinepass`, `muse`, `openrouter`, or `custom`) |
| `GEMINI_API_KEY` | *Required if provider=gemini* | Google Gemini API key |
| `GEMINI_MODEL` | `gemini-2.0-flash` | Gemini model name |
| `GEMINI_BASE_URL` | *(empty)* | Optional custom Gemini gateway/proxy base URL |
| `DEEPSEEK_API_KEY` | *Required if provider=deepseek* | DeepSeek API key |
| `DEEPSEEK_MODEL` | `deepseek-chat` | DeepSeek model name |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | DeepSeek API base URL |
| `CLINEPASS_API_KEY` | *Required if provider=clinepass* | ClinePass API key |
| `CLINEPASS_MODEL` | `deepseek/deepseek-chat-v3.1` | ClinePass model name |
| `CLINEPASS_BASE_URL` | `https://api.cline.bot/api/v1` | ClinePass API base URL |
| `MUSE_API_KEY` | *Required if provider=muse* | Muse AI (Meta Model API) key |
| `MUSE_MODEL` | `muse-spark-1.1` | Muse AI model name |
| `MUSE_BASE_URL` | `https://api.meta.ai/v1` | Muse AI OpenAI-compatible base URL |
| `OPENROUTER_API_KEY` | *Required if provider=openrouter* | OpenRouter API key (third-party gateway) |
| `OPENROUTER_MODEL` | `meta/muse-spark-open` | OpenRouter model ID |
| `OPENROUTER_BASE_URL` | `https://openrouter.ai/api/v1` | OpenRouter base URL |
| `CUSTOM_API_KEY` | *Required if provider=custom* | API key for any OpenAI-compatible gateway |
| `CUSTOM_MODEL` | *Required if provider=custom* | Model ID for the custom gateway |
| `CUSTOM_BASE_URL` | *Required if provider=custom* | Base URL for any OpenAI-compatible gateway (LiteLLM, OneAPI, Groq, Together, Ollama, etc.) |
| `FINNHUB_API_KEY` | *Optional* | Finnhub API token |
| `ENABLE_SOSOVALUE` | `true` | Enable/disable Playwright scraper for SoSoValue |
| `SOSOVALUE_HEADLESS` | `true` | Run SoSoValue Playwright scraper in headless mode |
| `CHANNEL_BROADCAST_LIMIT` | `2` | Max high-impact articles broadcasted to channel per run |
| `CHANNEL_COOLDOWN_MINUTES` | `5` | Minimum cooldown minutes between channel broadcasts |
| `RSS_FEEDS` | *(7 Default Feeds)* | Comma-separated list of RSS feed URLs |
| `MORNING_DIGEST_HOUR` | `9` | Morning digest trigger hour (UTC) |
| `EVENING_DIGEST_HOUR` | `21` | Evening digest trigger hour (UTC) |
| `FETCH_INTERVAL_MINUTES` | `15` | Cron interval for checking new articles |
| `MIN_IMPACT_LEVEL` | `Medium` | Skip articles categorized lower than this impact (`High`, `Medium`, `Low`) |
| `SIMILARITY_THRESHOLD` | `0.85` | Semantic threshold limit for article deduplication |
| `SUMMARY_MIN_WORDS` | `100` | Minimum word count for the Khmer summary |
| `SUMMARY_MAX_WORDS` | `180` | Maximum word count for the Khmer summary |
| `DB_PATH` | `news_bot.db` | Path to SQLite database file |
| `ARTICLE_RETENTION_DAYS` | `7` | Retention window before automated article cleanup |
=======
| `LLM_PROVIDER` | `clinepass` | Active AI provider (`gemini`, `deepseek`, or `clinepass`) |
| `GEMINI_API_KEY` | *Required if provider=gemini* | Google Gemini API key |
| `GEMINI_MODEL` | `gemini-2.0-flash` | Gemini model ID |
| `DEEPSEEK_API_KEY` | *Required if provider=deepseek* | DeepSeek API key |
| `DEEPSEEK_MODEL` | `deepseek-chat` | DeepSeek model ID |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | DeepSeek API endpoint |
| `CLINEPASS_API_KEY` | *Required if provider=clinepass* | ClinePass API key |
| `CLINEPASS_MODEL` | `deepseek/deepseek-chat` | Model routed through ClinePass proxy |
| `CLINEPASS_BASE_URL` | `https://api.cline.bot/api/v1` | ClinePass API base endpoint |
| `FINNHUB_API_KEY` | *Optional* | Finnhub financial market API key |
| `RSS_FEEDS` | *(7 Default Feeds)* | Comma-separated list of custom RSS feeds |
| `MORNING_DIGEST_HOUR` | `9` | Morning digest trigger time (UTC hour) |
| `EVENING_DIGEST_HOUR` | `21` | Evening digest trigger time (UTC hour) |
| `FETCH_INTERVAL_MINUTES` | `15` | Polling frequency for fetching new articles |
| `MIN_IMPACT_LEVEL` | `Medium` | Minimum impact rating to push (`High`, `Medium`, `Low`) |
| `SIMILARITY_THRESHOLD` | `0.85` | Cosine similarity threshold for deduplication |
| `SUMMARY_MIN_WORDS` | `100` | Target minimum word count for Khmer summary |
| `SUMMARY_MAX_WORDS` | `180` | Target maximum word count for Khmer summary |
| `DB_PATH` | `news_bot.db` | SQLite database file location |
| `ARTICLE_RETENTION_DAYS` | `7` | Retention period before automatic cleanup |
>>>>>>> 194b8bc39854b6e50df6d46377c676fb0bfc6915

---

## 📜 License

Distributed under the MIT License. See `LICENSE` for details.
