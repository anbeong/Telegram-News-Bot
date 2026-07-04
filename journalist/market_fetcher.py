"""
Market data fetcher using yfinance to pull OHLCV candlestick data.
Used for technical analysis (ICT + PAC).
"""

import asyncio
import logging
import yfinance as yf

logger = logging.getLogger(__name__)

class MarketFetcher:
    """Fetch OHLCV market data using yfinance."""
    
    # Map from user-friendly symbols to yfinance symbols
    SYMBOL_MAP = {
        "XAUUSD": "GC=F", # Gold Futures
        "BTCUSDT": "BTC-USD",
        "ETHUSDT": "ETH-USD",
        "BNBUSDT": "BNB-USD",
        "EURUSD": "EURUSD=X",
        "GBPUSD": "GBPUSD=X",
        "SOLUSDT": "SOL-USD",
        "XRPUSDT": "XRP-USD"
    }

    async def fetch_candles(self, symbol: str, interval: str = "15m", period: str = "5d") -> str:
        """
        Fetch recent OHLCV data for a given symbol.
        Returns a formatted CSV string of the data for LLM analysis.
        """
        yf_symbol = self.SYMBOL_MAP.get(symbol.upper(), symbol.upper())
        logger.info(f"Fetching market data for {symbol} ({yf_symbol}) - {interval}")
        
        try:
            # yfinance is synchronous, so run it in a thread
            df = await asyncio.to_thread(
                yf.download,
                tickers=yf_symbol,
                period=period,
                interval=interval,
                progress=False
            )
            
            if df.empty:
                logger.warning(f"No market data found for {symbol} ({yf_symbol})")
                return ""
            
            # Handle MultiIndex columns in newer yfinance versions if present
            if hasattr(df.columns, "nlevels") and df.columns.nlevels > 1:
                df.columns = df.columns.droplevel(1)

            # Keep only standard OHLCV
            cols_to_keep = [col for col in ['Open', 'High', 'Low', 'Close', 'Volume'] if col in df.columns]
            df = df[cols_to_keep]
            
            # Keep last 150 candles to provide enough context for ICT analysis without exceeding token limits
            df = df.tail(150)
            
            csv_data = df.to_csv()
            return csv_data
            
        except Exception as e:
            logger.error(f"Failed to fetch market data for {symbol}: {e}")
            return ""
