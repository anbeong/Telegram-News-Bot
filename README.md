# 🤖 Telegram Crypto & Forex News Bot

An AI-powered Telegram bot that aggregates cryptocurrency, forex, and market intelligence from multiple sources, performs intelligent deduplication, generates executive summaries, classifies sentiment, and delivers actionable market insights—all fully localized in **Khmer (ភាសាខ្មែរ)**. It also integrates automated technical analysis using Price Action Concepts (PAC) and Inner Circle Trader (ICT) strategies.

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| 📰 **Multi-Source Aggregation** | RSS feeds (CoinDesk, Cointelegraph, etc.) + Finnhub API (crypto, forex, M&A) + **SoSoValue Research** (fetched via Playwright Stealth to bypass Cloudflare). |
| 🧠 **Dual-Provider AI Summarization** | 100-180 word summaries in native Khmer (ភាសាខ្មែរ) using **Google Gemini** (default: `gemini-2.0-flash`) or **DeepSeek** (default: `deepseek-chat`) with automatic failover support. |
| 📊 **Sentiment & Impact Filtering** | Classifies market sentiment (Bullish 🟢 / Bearish 🔴 / Neutral ⚪) and market impact (High / Medium / Low). High-impact articles are automatically broadcast to the Telegram channel. |
| 📈 **Automated Market Analysis (ICT + PAC)** | Hourly analysis of top crypto/forex/commodity pairs using **yfinance** candlestick data. Identifies BOS, CHoCH, Order Blocks, FVGs, and Liquidity Sweeps to publish high-probability trade setups with exact Entries, Stop Losses, Take Profits, and Khmer reasoning. |
| 🔍 **Smart Deduplication** | Exact title hash filtering combined with semantic similarity embedding matching (`sentence-transformers`) to prevent redundant news pushes. |
| ⏰ **Scheduled Digests** | Automated Morning (09:00 UTC) and Evening (21:00 UTC) digest pushes to all active subscribers. |
| 🔎 **On-Demand Search** | Send any free-text query (e.g., `Bitcoin`, `EUR/USD`) to instantly search the database or trigger a live fetch. |
| ⚙️ **User Preferences** | Category toggles, keyword watchlists, and digest schedule configuration managed dynamically via Telegram inline keyboard menus. |

---

## 🏗️ Architecture

```
 Journalist (Fetchers)        →       Composer (AI Processing)      →       Publisher (Telegram)
   ├─ RSS Feeds                         ├─ Deduplication                      ├─ HTML Formatter (Khmer)
   ├─ Finnhub API                       ├─ Summarizer (Gemini / DeepSeek)     ├─ Sender (Direct & Broadcast)
   ├─ SoSoValue (Playwright)            ├─ Sentiment / Impact Analysis        ├─ Scheduler
   └─ yfinance (Candlesticks)           └─ Technical Analyst (ICT / PAC)      └─ Channel Delivery
```

---

## 🚀 Quick Start

### 1. Prerequisites

- Python 3.10+
- Telegram Bot Token (from [@BotFather](https://t.me/BotFather))
- Telegram Channel ID (optional, e.g., `@kryptokhchanel` for broadcasts and trading signals)
- Google Gemini API Key (from [Google AI Studio](https://aistudio.google.com/)) OR DeepSeek API Key (from [DeepSeek Platform](https://platform.deepseek.com/))
- Finnhub API Key *(optional)* (from [finnhub.io](https://finnhub.io/))

### 2. Installation

```bash
# Navigate to project directory
cd "e:\Forex\Telegram News Bot"

# Create virtual environment
python -m venv venv
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Install Playwright browsers (required for SoSoValue Research fetcher)
playwright install chromium
```

### 3. Configuration

Copy the template and configure your environment variables:

```bash
copy .env.example .env
```

Required `.env` values (see [Configuration Variables](#-configuration-variables) for more details):
```env
TELEGRAM_BOT_TOKEN=your_bot_token
GEMINI_API_KEY=your_gemini_key
```

### 4. Run the Bot

```bash
python main.py
```

---

## 📋 Bot Commands

| Command | Description |
|---------|-------------|
| `/start` | Register and activate subscription |
| `/stop` | Pause subscription (saves your preferences) |
| `/digest` | Get a fresh news digest immediately |
| `/settings` | Manage categories & push schedules using inline keyboard buttons |
| `/keywords BTC, ETH` | Add specific keywords to your watchlist filter |
| `/keywords clear` | Clear keyword filters to receive all articles |
| `/scalp [SYMBOL]` | Get an on-demand ICT + PAC technical analysis for a pair (e.g., `BTCUSDT`, `XAUUSD`, `EURUSD`) |
| `/help` | Show list of available commands and formatting legend |

**Free-Text Search:** Users can send any text message directly to search the database cache or run an on-demand live fetch for news related to the keyword/ticker (e.g., `Fed Rate`, `Ethereum`).

---

## 📁 Project Structure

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

---

## ⚙️ Configuration Variables

The following variables can be configured in your `.env` file:

| Variable | Default | Description |
|----------|---------|-------------|
| `TELEGRAM_BOT_TOKEN` | *Required* | API token from BotFather |
| `TELEGRAM_CHANNEL_ID` | *Optional* | Broadcast channel username/ID (e.g., `@kryptokhchanel`) |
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

---

## 📜 License

MIT
