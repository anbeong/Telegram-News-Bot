"""
Sentiment analysis utilities and emoji mapping.
Display labels in Khmer (ភាសាខ្មែរ).
The actual sentiment classification is done inside summarizer.py via LLM.
"""

from typing import Tuple


# Sentiment → emoji mapping
SENTIMENT_EMOJIS = {
    "Bullish": "🟢",
    "Bearish": "🔴",
    "Neutral": "⚪",
}

# Sentiment → Khmer label
SENTIMENT_KHMER = {
    "Bullish": "កើនឡើង",   # Bullish / Rising
    "Bearish": "ធ្លាក់ចុះ",   # Bearish / Falling
    "Neutral": "អព្យាក្រឹត",   # Neutral
}

# Sentiment → color for potential future UI
SENTIMENT_COLORS = {
    "Bullish": "#00C853",
    "Bearish": "#FF1744",
    "Neutral": "#9E9E9E",
}


def format_sentiment(sentiment: str, score: float = None) -> str:
    """
    Format sentiment with emoji and Khmer label for Telegram display.

    Examples:
        "🟢 កើនឡើង (0.87)"
        "🔴 ធ្លាក់ចុះ (0.92)"
        "⚪ អព្យាក្រឹត (0.55)"
    """
    emoji = SENTIMENT_EMOJIS.get(sentiment, "⚪")
    khmer = SENTIMENT_KHMER.get(sentiment, "អព្យាក្រឹត")
    if score is not None:
        return f"{emoji} {khmer} ({score:.2f})"
    return f"{emoji} {khmer}"


def sentiment_to_emoji(sentiment: str) -> str:
    """Get just the emoji for a sentiment label."""
    return SENTIMENT_EMOJIS.get(sentiment, "⚪")


def parse_sentiment_tag(sentiment: str) -> Tuple[str, str]:
    """
    Parse a sentiment label into (emoji, khmer_label) tuple.

    Returns:
        Tuple of (emoji, khmer_label) e.g., ("🟢", "កើនឡើង")
    """
    clean = sentiment.strip().title()
    emoji = SENTIMENT_EMOJIS.get(clean, "⚪")
    khmer = SENTIMENT_KHMER.get(clean, "អព្យាក្រឹត")
    if clean not in SENTIMENT_EMOJIS:
        khmer = "អព្យាក្រឹត"
    return emoji, khmer


class SentimentAnalyzer:
    """
    Sentiment analysis orchestrator.

    Note: The actual LLM-based analysis happens in Summarizer.analyze().
    This class provides utility methods for sentiment display and aggregation.
    """

    @staticmethod
    def aggregate_sentiment(sentiments: list) -> dict:
        """
        Aggregate sentiment from multiple articles into a market overview.

        Args:
            sentiments: List of dicts with 'sentiment' and 'sentiment_score' keys.

        Returns:
            Dict with counts and overall market bias.
        """
        counts = {"Bullish": 0, "Bearish": 0, "Neutral": 0}
        total_score = 0.0

        for item in sentiments:
            label = item.get("sentiment", "Neutral")
            score = item.get("sentiment_score", 0.5)

            if label in counts:
                counts[label] += 1

            # Convert to directional score: bullish=positive, bearish=negative
            if label == "Bullish":
                total_score += score
            elif label == "Bearish":
                total_score -= score

        total = len(sentiments) or 1

        # Determine overall bias
        if total_score / total > 0.2:
            overall = "Bullish"
        elif total_score / total < -0.2:
            overall = "Bearish"
        else:
            overall = "Neutral"

        return {
            "counts": counts,
            "total": total,
            "overall": overall,
            "overall_khmer": SENTIMENT_KHMER.get(overall, "អព្យាក្រឹត"),
            "overall_emoji": SENTIMENT_EMOJIS.get(overall, "⚪"),
            "score": round(total_score / total, 2),
        }

    @staticmethod
    def format_market_overview(aggregated: dict) -> str:
        """Format aggregated sentiment as a Khmer market overview string."""
        c = aggregated["counts"]
        khmer_overall = aggregated.get("overall_khmer", "អព្យាក្រឹត")
        return (
            f"{aggregated['overall_emoji']} អារម្មណ៍ទីផ្សារ: {khmer_overall}\n"
            f"   🟢 កើនឡើង: {c['Bullish']}  |  "
            f"🔴 ធ្លាក់ចុះ: {c['Bearish']}  |  "
            f"⚪ អព្យាក្រឹត: {c['Neutral']}"
        )
