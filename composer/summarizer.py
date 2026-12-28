"""
LLM-powered news summarization with multi-provider support.
Supports Google Gemini and DeepSeek APIs.
All output is in Khmer language (ភាសាខ្មែរ) — native Khmer news style.
"""

import asyncio
import json
import logging
import re
from typing import Optional

from config import config

logger = logging.getLogger(__name__)

# ── Lazy-loaded clients ──────────────────────────────────────────────────

_gemini_client = None
_deepseek_client = None
_clinepass_client = None


def _get_gemini_client():
    """Lazy-load the Google GenAI client."""
    global _gemini_client
    if _gemini_client is None:
        try:
            from google import genai
            _gemini_client = genai.Client(api_key=config.gemini_api_key)
            logger.info("Gemini client initialized")
        except ImportError:
            logger.error("google-genai not installed. Install: pip install google-genai")
        except Exception as e:
            logger.error("Failed to initialize Gemini client: %s", e)
    return _gemini_client


def _get_deepseek_client():
    """Lazy-load the DeepSeek (OpenAI-compatible) async client."""
    global _deepseek_client
    if _deepseek_client is None:
        try:
            from openai import AsyncOpenAI
            _deepseek_client = AsyncOpenAI(
                api_key=config.deepseek_api_key,
                base_url=config.deepseek_base_url,
            )
            logger.info("DeepSeek async client initialized (base_url=%s)", config.deepseek_base_url)
        except ImportError:
            logger.error("openai not installed. Install: pip install openai")
        except Exception as e:
            logger.error("Failed to initialize DeepSeek client: %s", e)
    return _deepseek_client


def _get_clinepass_client():
    """Lazy-load the ClinePass (OpenAI-compatible) async client."""
    global _clinepass_client
    if _clinepass_client is None:
        try:
            from openai import AsyncOpenAI
            _clinepass_client = AsyncOpenAI(
                api_key=config.clinepass_api_key,
                base_url=config.clinepass_base_url,
            )
            logger.info("ClinePass async client initialized (base_url=%s)", config.clinepass_base_url)
        except ImportError:
            logger.error("openai not installed. Install: pip install openai")
        except Exception as e:
            logger.error("Failed to initialize ClinePass client: %s", e)
    return _clinepass_client


# ── Analysis prompt (Khmer output) ───────────────────────────────────────

ANALYSIS_PROMPT = """You are a professional Cambodian financial news journalist (អ្នកសារព័ត៌មានហិរញ្ញវត្ថុ) writing for cryptocurrency and forex traders in Cambodia.

Analyze the following English news article and produce a JSON response with ALL text in KHMER language (ភាសាខ្មែរ).
Pay special attention to news impacting Crypto, Forex, Gold, and CFDs. Filter out low-quality or irrelevant news.

CRITICAL INSTRUCTIONS:
- Write the "summary" ENTIRELY in Khmer (ភាសាខ្មែរ). It must read like a native Khmer news article — natural, fluent, professional Cambodian news writing style.
- Use proper Khmer financial terminology (e.g., ទីផ្សារ for market, កាក់គ្រីបតូ for crypto, អត្រាប្តូរប្រាក់ for exchange rate).
- Keep technical terms, ticker symbols, and proper nouns in English (e.g., Bitcoin, ETH, Federal Reserve).
- The "khmer_title" must be a Khmer translation of the headline.

Return a JSON object with these fields:

1. "khmer_title": Khmer translation of the headline, written like a native Khmer news headline
2. "summary": A concise executive summary between {min_words} and {max_words} words in KHMER
   - Focus on market-moving facts: what happened, who's involved, what's the impact
   - Include specific numbers, percentages, and dates when available
3. "sentiment": Classify as exactly one of: "Bullish", "Bearish", or "Neutral"
4. "sentiment_score": Confidence score from 0.0 to 1.0
5. "impact": Classify as exactly one of: "High", "Medium", or "Low"
   - High: Major market moving events, breaking crypto/forex/gold/cfd news, massive adoption.
   - Medium: General market updates, minor partnerships.
   - Low: Irrelevant to crypto/forex/gold/cfds, opinion pieces, spam, low quality news.
6. "key_assets": List of up to 5 mentioned asset tickers (e.g., ["BTC", "XAU", "EUR/USD"])

Return ONLY valid JSON, no markdown formatting.

---

HEADLINE: {title}

CONTENT:
{content}
"""


class Summarizer:
    """Generate AI summaries and sentiment using Gemini or DeepSeek. Output in Khmer."""

    def __init__(self):
        self.provider = config.llm_provider
        self.max_retries = 3

    async def analyze(self, title: str, content: str) -> dict:
        """
        Perform combined summarization and sentiment analysis.
        Output summary and title are in Khmer language.

        Returns dict with keys: summary, khmer_title, sentiment, sentiment_score, key_assets
        Falls back to original content if API fails.
        """
        prompt = ANALYSIS_PROMPT.format(
            min_words=config.summary_min_words,
            max_words=config.summary_max_words,
            title=title,
            content=content[:4000],
        )

        # Determine which providers to try based on available keys
        providers_to_try = [self.provider]
        
        if self.provider == "clinepass":
            fallback_order = ["deepseek", "gemini"]
        elif self.provider == "deepseek":
            fallback_order = ["clinepass", "gemini"]
        else:
            fallback_order = ["deepseek", "clinepass"]
            
        for p in fallback_order:
            if p == "gemini" and config.gemini_api_key:
                providers_to_try.append(p)
            elif p == "deepseek" and config.deepseek_api_key:
                providers_to_try.append(p)
            elif p == "clinepass" and config.clinepass_api_key:
                providers_to_try.append(p)

        for current_provider in providers_to_try:
            for attempt in range(self.max_retries):
                try:
                    if current_provider == "clinepass":
                        raw_text = await self._call_clinepass(prompt)
                    elif current_provider == "deepseek":
                        raw_text = await self._call_deepseek(prompt)
                    else:
                        raw_text = await self._call_gemini(prompt)

                    if raw_text:
                        result = self._parse_response(raw_text)
                        if result:
                            return result

                    logger.warning("Failed to parse LLM response (attempt %d, provider=%s)",
                                   attempt + 1, current_provider)

                except Exception as e:
                    error_msg = str(e).lower()
                    logger.error("%s API error (attempt %d/%d): %s",
                                 current_provider.title(), attempt + 1, self.max_retries, e)
                    
                    # Fast-fail for unrecoverable errors to avoid unnecessary delays
                    if any(code in error_msg for code in ["400", "401", "403", "404", "invalid_request", "authentication"]):
                        logger.warning("Unrecoverable error detected, skipping retries for %s", current_provider)
                        break

                if attempt < self.max_retries - 1:
                    wait = 2 ** (attempt + 1)
                    await asyncio.sleep(wait)
            
            # If we exhausted retries on the primary provider and have a secondary one
            if len(providers_to_try) > 1 and current_provider == providers_to_try[0]:
                logger.warning("Provider %s failed, auto-switching to %s", 
                               current_provider, providers_to_try[1])
                # Fallback to the next provider is handled by the providers_to_try loop;
                # keep self.provider unchanged so transient failures don't persist.

        logger.warning("LLM analysis failed for all providers, using fallback for: %s", title[:60])
        return self._fallback_analysis(title, content)

    # ── Provider-specific calls ───────────────────────────────────────────

    async def _call_gemini(self, prompt: str) -> Optional[str]:
        """Call Google Gemini API."""
        client = _get_gemini_client()
        if client is None:
            return None

        response = await client.aio.models.generate_content(
            model=config.gemini_model,
            contents=prompt,
        )
        return response.text

    async def _call_deepseek(self, prompt: str) -> Optional[str]:
        """Call DeepSeek API (OpenAI-compatible) asynchronously."""
        client = _get_deepseek_client()
        if client is None:
            return None

        response = await client.chat.completions.create(
            model=config.deepseek_model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a professional Cambodian financial journalist. "
                        "Always write summaries and titles in native Khmer language (ភាសាខ្មែរ). "
                        "Return only valid JSON."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=2000,
            response_format={"type": "json_object"},
        )
        return response.choices[0].message.content

    async def _call_clinepass(self, prompt: str) -> Optional[str]:
        """Call ClinePass API (OpenAI-compatible) asynchronously."""
        client = _get_clinepass_client()
        if client is None:
            return None

        response = await client.chat.completions.create(
            model=config.clinepass_model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a professional Cambodian financial journalist. "
                        "Always write summaries and titles in native Khmer language (ភាសាខ្មែរ). "
                        "Return only valid JSON."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=2000,
        )
        return response.choices[0].message.content

    # ── Response parsing ──────────────────────────────────────────────────

    @staticmethod
    def _parse_response(text: str) -> Optional[dict]:
        """Parse the LLM JSON response into a structured dict."""
        if not text:
            return None

        # Strip markdown code fences if present
        text = text.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])

        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            # Try to find JSON object in the response
            json_match = re.search(r"\{.*\}", text, re.DOTALL)
            if json_match:
                try:
                    data = json.loads(json_match.group())
                except json.JSONDecodeError:
                    return None
            else:
                return None

        # Extract and validate fields
        summary = data.get("summary", "")
        khmer_title = data.get("khmer_title", "")
        sentiment = data.get("sentiment", "Neutral")
        score = data.get("sentiment_score", 0.5)
        impact = data.get("impact", "Medium")
        assets = data.get("key_assets", [])

        if not summary:
            return None

        # Normalize sentiment
        sentiment_map = {
            "bullish": "Bullish",
            "bearish": "Bearish",
            "neutral": "Neutral",
        }
        sentiment = sentiment_map.get(sentiment.lower(), "Neutral")

        # Clamp score
        try:
            score = max(0.0, min(1.0, float(score)))
        except (ValueError, TypeError):
            score = 0.5

        impact_map = {
            "high": "High",
            "medium": "Medium",
            "low": "Low",
        }
        impact = impact_map.get(impact.lower(), "Medium")

        return {
            "summary": summary,
            "khmer_title": khmer_title,
            "sentiment": sentiment,
            "sentiment_score": score,
            "impact": impact,
            "key_assets": assets[:5] if isinstance(assets, list) else [],
        }

    @staticmethod
    def _fallback_analysis(title: str, content: str) -> dict:
        """Generate a basic fallback when AI is unavailable."""
        words = content.split() if content else title.split()
        summary = " ".join(words[:150])
        if len(words) > 150:
            summary += "..."

        return {
            "summary": summary or title,
            "khmer_title": "",
            "sentiment": "Neutral",
            "sentiment_score": 0.5,
            "impact": "Low",
            "key_assets": [],
        }
