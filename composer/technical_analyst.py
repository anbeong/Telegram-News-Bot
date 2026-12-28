"""
Technical analyst module using LLM for ICT + PAC analysis.
"""

import asyncio
import json
import logging
import re
from typing import Optional

from config import config
<<<<<<< HEAD
from composer.summarizer import (
    _get_gemini_client,
    call_openai_compatible,
    get_providers_to_try,
    is_unrecoverable_error,
    mark_provider_unhealthy,
)
=======
from composer.summarizer import _get_gemini_client, _get_deepseek_client, _get_clinepass_client
>>>>>>> 194b8bc39854b6e50df6d46377c676fb0bfc6915

logger = logging.getLogger(__name__)

SCALP_PROMPT = """You are a master ICT (Inner Circle Trader) and PAC (Price Action Concepts) technical analyst known for the absolute highest win rate and extreme precision.
You are analyzing a 15-minute timeframe chart for {symbol}.
Below is the most recent OHLCV candlestick data.

Analyze the data to identify:
1. Market Structure (BOS, CHoCH, internal/external liquidity)
2. Fair Value Gaps (FVG) and Order Blocks (OB)
3. Liquidity Sweeps (Buy Side/Sell Side Liquidity)
4. Premium vs Discount zones

CRITICAL INSTRUCTIONS FOR HIGH WIN RATE:
- You must ONLY provide a Bullish or Bearish bias if there is a HIGH CONFLUENCE setup (e.g., Liquidity Sweep + CHoCH + FVG/OB alignment). 
- If the market is choppy, consolidating, or lacks clear ICT/PAC confluence, you MUST return "Neutral". Do not force a trade.
- If providing a signal, your Risk-to-Reward Ratio (RRR) must be at least 1:2. Keep Stop Losses tight and exact (e.g., just below the OB or sweep wick).
- The "reasoning" MUST be written ENTIRELY in native Khmer language (ភាសាខ្មែរ), explaining the ICT setup clearly and justifying why it has a high probability of success.
- Ensure the JSON fields precisely match the requested format.

Return ONLY a JSON object with these exact fields:
{{
  "pair": "{symbol}",
  "bias": "Bullish" or "Bearish" or "Neutral",
  "entry": "Specific price or narrow range",
  "stop_loss": "Specific price",
  "take_profit": "Specific price or targets",
  "reasoning": "Concise ICT/PAC explanation written ENTIRELY in Khmer (ភាសាខ្មែរ)."
}}

DATA (Rows are timestamps, Columns are Open,High,Low,Close,Volume):
{csv_data}
"""

class TechnicalAnalyst:
    """Uses LLM to perform technical analysis on market data."""

    def __init__(self):
        self.provider = config.llm_provider
        self.max_retries = 3

    async def analyze(self, symbol: str, csv_data: str) -> Optional[dict]:
        """Analyze market data and return a trading signal dict."""
        prompt = SCALP_PROMPT.format(symbol=symbol, csv_data=csv_data[-3000:])  # ~60 recent candles

<<<<<<< HEAD
        providers_to_try = get_providers_to_try(self.provider)
        system_prompt = "You are an expert ICT technical analyst. Return valid JSON only."
=======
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
>>>>>>> 194b8bc39854b6e50df6d46377c676fb0bfc6915

        for current_provider in providers_to_try:
            for attempt in range(self.max_retries):
                try:
<<<<<<< HEAD
                    if current_provider == "gemini":
=======
                    if current_provider == "clinepass":
                        raw_text = await self._call_clinepass(prompt)
                    elif current_provider == "deepseek":
                        raw_text = await self._call_deepseek(prompt)
                    else:
>>>>>>> 194b8bc39854b6e50df6d46377c676fb0bfc6915
                        raw_text = await self._call_gemini(prompt)
                    else:
                        raw_text = await call_openai_compatible(
                            current_provider,
                            system_prompt=system_prompt,
                            user_prompt=prompt,
                            temperature=0.2,
                            max_tokens=600,
                            json_mode=(current_provider == "deepseek"),
                        )

                    if raw_text:
                        result = self._parse_response(raw_text)
                        if result:
                            return result

                    logger.warning("Failed to parse Technical Analyst response (attempt %d, provider=%s)",
                                   attempt + 1, current_provider)
                except Exception as e:
                    error_msg = str(e).lower()
                    logger.error("TA API error %s (attempt %d): %s", current_provider, attempt + 1, e)
                    
<<<<<<< HEAD
                    if is_unrecoverable_error(error_msg):
                        logger.warning("Unrecoverable error detected, skipping retries for %s", current_provider)
                        mark_provider_unhealthy(current_provider)
=======
                    if any(code in error_msg for code in ["400", "401", "403", "404", "invalid_request", "authentication"]):
                        logger.warning("Unrecoverable error detected, skipping retries for %s", current_provider)
>>>>>>> 194b8bc39854b6e50df6d46377c676fb0bfc6915
                        break

                if attempt < self.max_retries - 1:
                    await asyncio.sleep(2 ** attempt)

            if len(providers_to_try) > 1 and current_provider == providers_to_try[0]:
                logger.warning("TA Provider %s failed, auto-switching to %s", 
                               current_provider, providers_to_try[1])
                # Fallback to the next provider is handled by the providers_to_try loop;
                # keep self.provider unchanged so transient failures don't persist.

        return None

    async def _call_gemini(self, prompt: str) -> Optional[str]:
        client = _get_gemini_client()
        if client is None:
            return None
        response = await client.aio.models.generate_content(
            model=config.gemini_model,
            contents=prompt,
        )
        return response.text

<<<<<<< HEAD
=======
    async def _call_deepseek(self, prompt: str) -> Optional[str]:
        client = _get_deepseek_client()
        if client is None:
            return None
        response = await client.chat.completions.create(
            model=config.deepseek_model,
            messages=[
                {"role": "system", "content": "You are an expert ICT technical analyst. Return valid JSON only."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.2,
            response_format={"type": "json_object"},
        )
        return response.choices[0].message.content

    async def _call_clinepass(self, prompt: str) -> Optional[str]:
        client = _get_clinepass_client()
        if client is None:
            return None
        response = await client.chat.completions.create(
            model=config.clinepass_model,
            messages=[
                {"role": "system", "content": "You are an expert ICT technical analyst. Return valid JSON only."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.2,
        )
        return response.choices[0].message.content

>>>>>>> 194b8bc39854b6e50df6d46377c676fb0bfc6915
    @staticmethod
    def _parse_response(text: str) -> Optional[dict]:
        if not text:
            return None
        text = text.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])

        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", text, re.DOTALL)
            if match:
                try:
                    data = json.loads(match.group())
                except:
                    return None
            else:
                return None
        
        # Ensure minimum fields exist
        if "bias" in data and "pair" in data:
            raw_bias = str(data.get("bias", "Neutral")).strip().lower()
            if "bull" in raw_bias or "long" in raw_bias:
                data["bias"] = "Bullish"
            elif "bear" in raw_bias or "short" in raw_bias:
                data["bias"] = "Bearish"
            else:
                data["bias"] = "Neutral"
            return data
        return None
