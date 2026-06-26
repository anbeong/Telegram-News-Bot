# 🤖 Telegram Crypto & Forex News Bot

An AI-powered Telegram bot that aggregates cryptocurrency and forex news from multiple sources, performs intelligent deduplication, generates executive summaries, classifies sentiment, and delivers actionable market intelligence.

## ✨ Features

| Feature | Description |
|---------|-------------|
| 📰 **Multi-Source Aggregation** | RSS feeds (CoinDesk, Cointelegraph, etc.) + Finnhub API (crypto, forex, M&A) |
| 🧠 **AI Summarization** | 100-180 word executive summaries via Google Gemini |
| 📊 **Sentiment Analysis** | Bullish 🟢 / Bearish 🔴 / Neutral ⚪ with confidence scores |
| 🔍 **Smart Deduplication** | Exact title hash + semantic similarity (sentence-transformers) |
| ⏰ **Scheduled Digests** | Morning (09:00 UTC) + Evening (21:00 UTC) automated pushes |
| 🔎 **On-Demand Search** | Type any ticker/keyword to get instant results |
| ⚙️ **User Preferences** | Category filters, keyword watchlists, digest schedules |

## 🏗️ Architecture

```
Journalist (Fetchers)  →  Composer (AI Processing)  →  Publisher (Telegram)
   ├─ RSS Feeds              ├─ Deduplication              ├─ HTML Formatter
   └─ Finnhub API            ├─ Summarization              ├─ Sender
                              └─ Sentiment Analysis         └─ Scheduler
```

## 🚀 Quick Start

### 1. Prerequisites

- Python 3.10+
- Telegram Bot Token (from [@BotFather](https://t.me/BotFather))
- Google Gemini API Key (from [Google AI Studio](https://aistudio.google.com/))
- Finnhub API Key *(optional)* (from [finnhub.io](https://finnhub.io/))

### 2. Install

```bash
# Clone and navigate
cd "d:\Telegram News Bot"

# Create virtual environment
python -m venv venv
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Configure

```bash
# Copy the template
copy .env.example .env

# Edit .env with your API keys
notepad .env
```

Required `.env` values:
```env
TELEGRAM_BOT_TOKEN=your_bot_token
GEMINI_API_KEY=your_gemini_key
```

### 4. Run

```bash
python main.py
```

## 📋 Bot Commands

| Command | Description |
|---------|-------------|
| `/start` | Register and activate subscription |
| `/stop` | Pause subscription (keeps settings) |
| `/digest` | Get a fresh news digest now |
| `/settings` | Manage categories & schedule |
| `/keywords BTC, ETH` | Set keyword watchlist |
| `/keywords clear` | Clear keyword filters |
| `/help` | Show all commands |

**Free-text search:** Just type any keyword (e.g., `Bitcoin`, `EUR/USD`) for instant results.

## 📁 Project Structure

```
├── main.py                    # Entry point & pipeline orchestrator
├── config.py                  # Configuration & env loading
├── database.py                # Async SQLite layer
├── journalist/                # News fetching
│   ├── base_fetcher.py        # Article model & base class
│   ├── rss_fetcher.py         # RSS feed aggregator
│   └── finnhub_fetcher.py     # Finnhub API client
├── composer/                  # AI processing
│   ├── deduplicator.py        # Exact + semantic dedup
│   ├── summarizer.py          # Gemini LLM summarization
│   └── sentiment.py           # Sentiment utilities
├── publisher/                 # Telegram delivery
│   ├── formatter.py           # HTML message templates
│   └── sender.py              # Send & broadcast logic
└── handlers/                  # Command handlers
    ├── commands.py             # /start, /stop, /settings, etc.
    └── queries.py              # Free-text keyword search
```

## ⚙️ Configuration

All settings can be customized via `.env`:

| Variable | Default | Description |
|----------|---------|-------------|
| `TELEGRAM_BOT_TOKEN` | *required* | Bot token from BotFather |
| `GEMINI_API_KEY` | *required* | Google Gemini API key |
| `FINNHUB_API_KEY` | *optional* | Finnhub API key |
| `FETCH_INTERVAL_MINUTES` | `15` | News fetch interval |
| `MORNING_DIGEST_HOUR` | `9` | Morning digest hour (UTC) |
| `EVENING_DIGEST_HOUR` | `21` | Evening digest hour (UTC) |
| `SIMILARITY_THRESHOLD` | `0.85` | Semantic dedup threshold |
| `ARTICLE_RETENTION_DAYS` | `7` | DB cleanup retention |

## 📜 License

MIT
"# Telegram-News-Bot" 
