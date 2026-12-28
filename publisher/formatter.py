"""
Telegram message formatter using HTML markup.
All user-facing text is in Khmer (ភាសាខ្មែរ) — native news style.
"""

from typing import Dict, List, Optional

from composer.sentiment import format_sentiment, SentimentAnalyzer

# Telegram HTML message limit
MAX_MESSAGE_LENGTH = 4096


class MessageFormatter:
    """Format articles and digests for Telegram HTML display in Khmer."""

    @staticmethod
    def format_single_article(article: dict) -> str:
        """
        Format a single article as a Telegram HTML message in Khmer.

        Expected article dict keys:
            title, khmer_title, summary, sentiment, sentiment_score, source, url,
            published_at (optional), key_assets (optional)
        """
        # Use Khmer title if available, otherwise original
        khmer_title = article.get("khmer_title", "")
        original_title = _escape_html(article.get("title", "គ្មានចំណងជើង"))
        title_display = _escape_html(khmer_title) if khmer_title else original_title

        summary_raw = article.get("summary", "មិនមានសេចក្ដីសង្ខេប។")
        if len(summary_raw) > 3000:
            summary_raw = summary_raw[:3000] + "..."
        summary = _escape_html(summary_raw)
        sentiment = article.get("sentiment", "Neutral")
        score = article.get("sentiment_score", 0.5)
        impact = article.get("impact", "Medium")
        source = _escape_html(article.get("source", "មិនស្គាល់"))
        url = _escape_html(article.get("url", "#"))
        key_assets = article.get("key_assets", [])

        # Build sentiment display (Khmer)
        sentiment_display = format_sentiment(sentiment, score)

        # Build impact display
        impact_display = ""
        if impact == "High":
            impact_display = "\n🔥 <b>ឥទ្ធិពល:</b> ខ្ពស់"
        elif impact == "Medium":
            impact_display = "\n⚡ <b>ឥទ្ធិពល:</b> មធ្យម"

        # Build asset tags
        asset_tags = ""
        if key_assets:
            tags = " ".join(f"#{asset.replace('/', '')}" for asset in key_assets)
            asset_tags = f"\n🏷 <b>ទ្រព្យសកម្ម:</b> {tags}"

        # Calculate age display
        age = article.get("age_display", "")
        time_info = f" | {age}" if age else ""

        # Show original title as subtitle if we have Khmer title
        subtitle = ""
        if khmer_title and original_title:
            subtitle = f"\n<i>({original_title})</i>\n"

        message = (
            f"📰 <b>{title_display}</b>{subtitle}\n"
            f"🤖 <b>សេចក្ដីសង្ខេប AI:</b>\n"
            f"<i>{summary}</i>\n"
            f"\n"
            f"📊 <b>អារម្មណ៍ទីផ្សារ:</b> {sentiment_display}"
            f"{impact_display}"
            f"{asset_tags}\n"
            f"📡 <b>ប្រភព:</b> {source}{time_info}\n"
            f"\n"
            f"🔗 <a href=\"{url}\">អានអត្ថបទពេញ →</a>"
        )

        return message

    @staticmethod
    def format_digest(articles: List[dict], digest_type: str = "Morning") -> str:
        """
        Format multiple articles as a digest message in Khmer.

        Args:
            articles: List of article dicts.
            digest_type: "Morning", "Evening", or "On-Demand".
        """
        # Khmer digest type labels
        type_khmer = {
            "Morning": "ព្រឹក",
            "Evening": "ល្ងាច",
            "On-Demand": "បន្ទាន់",
        }
        type_label = type_khmer.get(digest_type, digest_type)

        if not articles:
            return (
                f"📋 <b>សង្ខេបព័ត៌មាន{type_label}</b>\n\n"
                f"មិនមានអត្ថបទថ្មីទេ។ ទីផ្សារស្ងប់ស្ងាត់! 🤫"
            )

        # Build header with sentiment overview
        sentiments = [
            {"sentiment": a.get("sentiment", "Neutral"),
             "sentiment_score": a.get("sentiment_score", 0.5)}
            for a in articles
        ]
        overview = SentimentAnalyzer.aggregate_sentiment(sentiments)
        overview_text = SentimentAnalyzer.format_market_overview(overview)

        # Digest emoji based on type
        emoji = "🌅" if digest_type == "Morning" else "🌙" if digest_type == "Evening" else "⚡"

        header = (
            f"{emoji} <b>សង្ខេបព័ត៌មាន{type_label}</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"{overview_text}\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
        )

        footer = (
            f"\n\n━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📊 សរុប: {len(articles)} អត្ថបទត្រូវបានវិភាគ\n"
            f"💡 ផ្ញើពាក្យគន្លឹះណាមួយដើម្បីស្វែងរកព័ត៌មានបន្ថែម"
        )

        # Build article summaries
        items = []
        current_len = len(header) + len(footer)
        for i, article in enumerate(articles, 1):
            # Use Khmer title if available
            khmer_title = article.get("khmer_title", "")
            original_title = _escape_html(article.get("title", "គ្មានចំណងជើង"))
            title = _escape_html(khmer_title) if khmer_title else original_title

            sentiment = article.get("sentiment", "Neutral")
            score = article.get("sentiment_score", 0.5)
            url = _escape_html(article.get("url", "#"))
            summary = _escape_html(article.get("summary", ""))

            # Truncate summary for digest
            summary_words = summary.split()
            if len(summary_words) > 40:
                summary = " ".join(summary_words[:40]) + "..."

            sentiment_display = format_sentiment(sentiment, score)

            item = (
                f"\n<b>{i}.</b> {title}\n"
                f"   {sentiment_display}\n"
                f"   <i>{summary}</i>\n"
                f"   <a href=\"{url}\">អានបន្ថែម →</a>"
            )
            
            if current_len + len(item) + 100 > MAX_MESSAGE_LENGTH:
                items.append("\n<i>...និងអត្ថបទជាច្រើនទៀត</i>")
                break
                
            items.append(item)
            current_len += len(item)

        body = "\n".join(items)

        full_message = header + body + footer
        return full_message

    @staticmethod
    def format_search_results(keyword: str, articles: List[dict]) -> str:
        """Format search results for a keyword query in Khmer."""
        keyword_display = _escape_html(keyword)

        if not articles:
            return (
                f"🔍 <b>ស្វែងរក: \"{keyword_display}\"</b>\n\n"
                f"រកមិនឃើញអត្ថបទក្នុង ២៤ ម៉ោងចុងក្រោយ។\n"
                f"សាកល្បងពាក្យគន្លឹះផ្សេង ឬពិនិត្យឡើងវិញនៅពេលក្រោយ។"
            )

        header = (
            f"🔍 <b>ស្វែងរក: \"{keyword_display}\"</b>\n"
            f"រកឃើញ {len(articles)} អត្ថបទក្នុង ២៤ ម៉ោងចុងក្រោយ\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
        )

        items = []
        current_len = len(header)
        for i, article in enumerate(articles, 1):
            khmer_title = article.get("khmer_title", "")
            original_title = _escape_html(article.get("title", "គ្មានចំណងជើង"))
            title = _escape_html(khmer_title) if khmer_title else original_title

            sentiment = article.get("sentiment", "Neutral")
            score = article.get("sentiment_score", 0.5)
            url = _escape_html(article.get("url", "#"))
            source = _escape_html(article.get("source", "មិនស្គាល់"))

            summary = _escape_html(article.get("summary", ""))
            summary_words = summary.split()
            if len(summary_words) > 30:
                summary = " ".join(summary_words[:30]) + "..."

            sentiment_display = format_sentiment(sentiment, score)

            item = (
                f"\n<b>{i}.</b> {title}\n"
                f"   {sentiment_display} | {source}\n"
                f"   <i>{summary}</i>\n"
                f"   <a href=\"{url}\">អានបន្ថែម →</a>"
            )
            
            if current_len + len(item) + 100 > MAX_MESSAGE_LENGTH:
                items.append("\n<i>...និងលទ្ធផលជាច្រើនទៀត</i>")
                break

            items.append(item)
            current_len += len(item)

        body = "\n".join(items)
        return header + body

    @staticmethod
    def format_trading_signal(signal: dict) -> str:
        """Format a trading signal for Telegram in Khmer."""
        pair = _escape_html(signal.get("pair", "Unknown"))
        bias = signal.get("bias", "Neutral").capitalize()
        entry = _escape_html(str(signal.get("entry", "N/A")))
        sl = _escape_html(str(signal.get("stop_loss", "N/A")))
        tp = _escape_html(str(signal.get("take_profit", "N/A")))
        reasoning = _escape_html(signal.get("reasoning", ""))

        bias_map = {
            "Bullish": "🟢 កើនឡើង (Long)",
            "Bearish": "🔴 ធ្លាក់ចុះ (Short)",
            "Neutral": "⚪ អព្យាក្រឹត (Wait)"
        }
        bias_display = bias_map.get(bias, bias)

        return (
            f"🎯 <b>សញ្ញាជួញដូរ: {pair} (ICT + PAC)</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📈 <b>ទំនោរទីផ្សារ (Bias):</b> {bias_display}\n"
            f"🎯 <b>ចំណុចចូល (Entry):</b> <code>{entry}</code>\n"
            f"🛑 <b>កាត់ខាត (SL):</b> <code>{sl}</code>\n"
            f"✅ <b>យកចំណេញ (TP):</b> <code>{tp}</code>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"🧠 <b>ការវិភាគ (Analysis):</b>\n"
            f"<i>{reasoning}</i>\n"
            f"\n"
            f"⚠️ <i>ការព្រមាន: នេះជាការវិភាគរបស់ AI សូមគ្រប់គ្រងហានិភ័យរបស់អ្នក។</i>"
        )

    @staticmethod
    def format_welcome() -> str:
        """Format the welcome message in Khmer for /start command."""
        return (
            "🤖 <b>សូមស្វាគមន៍មកកាន់ បូតព័ត៌មាន Crypto &amp; Forex!</b>\n"
            "\n"
            "ខ្ញុំប្រមូលព័ត៌មានពីប្រភពល្អៗ ប្រើ AI សង្ខេប និងវិភាគអារម្មណ៍ទីផ្សារ "
            "រួចផ្ញើព័ត៌មានសម្រាប់ការសម្រេចចិត្តវិនិយោគដល់អ្នកផ្ទាល់។\n"
            "\n"
            "📰 <b>អ្វីដែលខ្ញុំធ្វើ:</b>\n"
            "  • ប្រមូលព័ត៌មានពី CoinDesk, Cointelegraph, Finnhub និងផ្សេងៗ\n"
            "  • សង្ខេបដោយ AI (១០០-១៨០ ពាក្យ ជាភាសាខ្មែរ)\n"
            "  • វិភាគអារម្មណ៍ទីផ្សារ: 🟢 កើនឡើង | 🔴 ធ្លាក់ចុះ | ⚪ អព្យាក្រឹត\n"
            "  • ច្រោះព័ត៌មានស្ទួនដោយស្វ័យប្រវត្តិ\n"
            "\n"
            "⚡ <b>ពាក្យបញ្ជា:</b>\n"
            "  /digest — ទទួលសង្ខេបព័ត៌មានភ្លាមៗ\n"
            "  /settings — គ្រប់គ្រងការកំណត់របស់អ្នក\n"
            "  /keywords — កំណត់ពាក្យគន្លឹះតាមដាន\n"
            "  /stop — ផ្អាកការជាវ\n"
            "  /help — បង្ហាញពាក្យបញ្ជាទាំងអស់\n"
            "\n"
            "💡 <b>ព័ត៌មានរហ័ស:</b> សរសេរពាក្យគន្លឹះណាមួយ "
            "(ឧ. <code>Bitcoin</code>, <code>EUR/USD</code>) "
            "ខ្ញុំនឹងស្វែងរកព័ត៌មានថ្មីៗដល់អ្នក!\n"
            "\n"
            "🔔 អ្នកបានចុះឈ្មោះទទួលសង្ខេបព័ត៌មានព្រឹក (9:00 UTC) និងល្ងាច (21:00 UTC)!"
        )

    @staticmethod
    def format_help() -> str:
        """Format the help message in Khmer."""
        return (
            "📖 <b>ពាក្យបញ្ជាដែលអាចប្រើបាន</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "\n"
            "📰 /digest — ទទួលសង្ខេបព័ត៌មានភ្លាមៗ\n"
            "⚙️ /settings — គ្រប់គ្រងប្រភេទព័ត៌មាន និងកាលវិភាគ\n"
            "🏷 /keywords — កំណត់/មើលពាក្យគន្លឹះតាមដាន\n"
            "📈 /scalp [SYMBOL] — វិភាគបច្ចេកទេស ICT+PAC\n"
            "⏹ /stop — ផ្អាកការជាវ\n"
            "▶️ /start — បន្តការជាវឡើងវិញ\n"
            "❓ /help — បង្ហាញសារជំនួយនេះ\n"
            "\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "💡 <b>ស្វែងរកបន្ទាន់:</b>\n"
            "សរសេរពាក្យគន្លឹះ ឬរូបិយប័ណ្ណដើម្បីស្វែងរកព័ត៌មាន:\n"
            "  • <code>Bitcoin</code>\n"
            "  • <code>Ethereum</code>\n"
            "  • <code>EUR/USD</code>\n"
            "  • <code>Fed Rate</code>\n"
            "\n"
            "📊 <b>អត្ថន័យសញ្ញាអារម្មណ៍:</b>\n"
            "  🟢 កើនឡើង — ផលប៉ះពាល់វិជ្ជមានលើទីផ្សារ\n"
            "  🔴 ធ្លាក់ចុះ — ផលប៉ះពាល់អវិជ្ជមានលើទីផ្សារ\n"
            "  ⚪ អព្យាក្រឹត — ព័ត៌មានទូទៅ ឬមានសញ្ញាចម្រុះ"
        )

    @staticmethod
    def format_settings(user: dict) -> str:
        """Format the current user settings display in Khmer."""
        categories = user.get("categories", "crypto,forex")
        keywords = user.get("keywords", "") or "មិនទាន់កំណត់"
        schedule = user.get("digest_schedule", "both")
        is_active = user.get("is_active", 1)

        schedule_display = {
            "both": "🌅 ព្រឹក + 🌙 ល្ងាច",
            "morning": "🌅 ព្រឹកតែមួយ",
            "evening": "🌙 ល្ងាចតែមួយ",
            "none": "❌ បិទ",
        }.get(schedule, schedule)

        status = "✅ សកម្ម" if is_active else "⏸ ផ្អាក"

        cat_emojis = []
        for cat in categories.split(","):
            cat = cat.strip()
            emoji_map = {
                "crypto": "₿ គ្រីបតូ",
                "forex": "💱 Forex",
                "merger": "🤝 M&amp;A"
            }
            cat_emojis.append(emoji_map.get(cat, cat))

        return (
            "⚙️ <b>ការកំណត់របស់អ្នក</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            f"\n"
            f"📡 <b>ស្ថានភាព:</b> {status}\n"
            f"📂 <b>ប្រភេទ:</b> {', '.join(cat_emojis)}\n"
            f"🔔 <b>កាលវិភាគសង្ខេប:</b> {schedule_display}\n"
            f"🏷 <b>ពាក្យគន្លឹះ:</b> <code>{_escape_html(keywords)}</code>\n"
            f"\n"
            f"ប្រើប៊ូតុងខាងក្រោមដើម្បីកែប្រែ:"
        )

    @staticmethod
    def format_stop() -> str:
        """Format the stop/unsubscribe message in Khmer."""
        return (
            "⏸ <b>ការជាវត្រូវបានផ្អាក</b>\n"
            "\n"
            "អ្នកនឹងមិនទទួលសង្ខេបព័ត៌មានតាមកាលវិភាគទៀតទេ។\n"
            "ការកំណត់របស់អ្នកត្រូវបានរក្សាទុក — ប្រើ /start ដើម្បីបន្តវិញ!\n"
            "\n"
            "💡 អ្នកនៅអាចស្វែងរកព័ត៌មានដោយសរសេរពាក្យគន្លឹះ។"
        )


def _escape_html(text: str) -> str:
    """Escape HTML special characters for Telegram."""
    if not text:
        return ""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )



