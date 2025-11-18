"""
Price Fetcher Module

Supports fetching live and historical price data using Alpha Vantage API
with fallback to yfinance for historical data.
"""

import os
import logging
from typing import Optional, Dict, Any
from datetime import datetime, timedelta

import httpx
import pandas as pd
import yfinance as yf
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

logger = logging.getLogger(__name__)


class PriceFetcher:
    """Fetches current and historical price data for trading symbols."""
    
    def __init__(self):
        """Initialize the PriceFetcher with API key from environment."""
        self.api_key = os.getenv("ALPHAVANTAGE_API_KEY")
        self.base_url = "https://www.alphavantage.co/query"
        
    def get_current_price(self, symbol: str) -> Optional[float]:
        """
        Get the current/latest price for a symbol.
        
        Args:
            symbol: Stock symbol (e.g., "AAPL")
            
        Returns:
            Current price as float, or None if unavailable
        """
        try:
            if self.api_key:
                # Try Alpha Vantage first
                price = self._get_alpha_vantage_price(symbol)
                if price:
                    logger.info(f"Fetched current price for {symbol} via Alpha Vantage: ${price}")
                    return price
            
            # Fallback to yfinance
            price = self._get_yfinance_price(symbol)
            if price:
                logger.info(f"Fetched current price for {symbol} via yfinance: ${price}")
                return price
                
            logger.warning(f"Could not fetch current price for {symbol}")
            return None
            
        except Exception as e:
            logger.error(f"Error fetching current price for {symbol}: {e}")
            return None
    
    def _get_alpha_vantage_price(self, symbol: str) -> Optional[float]:
        """Fetch current price using Alpha Vantage API."""
        try:
            params = {
                "function": "GLOBAL_QUOTE",
                "symbol": symbol,
                "apikey": self.api_key
            }
            
            with httpx.Client(timeout=10.0) as client:
                response = client.get(self.base_url, params=params)
                response.raise_for_status()
                data = response.json()
                
                if "Global Quote" in data and data["Global Quote"]:
                    quote = data["Global Quote"]
                    price_str = quote.get("05. price")
                    if price_str:
                        return float(price_str)
                        
        except Exception as e:
            logger.debug(f"Alpha Vantage price fetch failed for {symbol}: {e}")
            
        return None
    
    def _get_yfinance_price(self, symbol: str) -> Optional[float]:
        """Fetch current price using yfinance."""
        try:
            ticker = yf.Ticker(symbol)
            # Try multiple methods to get current price
            try:
                # Method 1: Try info dict (fastest)
                info = ticker.info
                if 'currentPrice' in info and info['currentPrice']:
                    return float(info['currentPrice'])
                if 'regularMarketPrice' in info and info['regularMarketPrice']:
                    return float(info['regularMarketPrice'])
            except:
                pass
            
            # Method 2: Try history with 1d period
            try:
                data = ticker.history(period="1d", interval="1m")
                if not data.empty and len(data) > 0:
                    return float(data["Close"].iloc[-1])
            except:
                pass
            
            # Method 3: Try history with 5d period and 1h interval
            try:
                data = ticker.history(period="5d", interval="1h")
                if not data.empty and len(data) > 0:
                    return float(data["Close"].iloc[-1])
            except:
                pass
            
            # Method 4: Try daily data
            try:
                data = ticker.history(period="5d")
                if not data.empty and len(data) > 0:
                    return float(data["Close"].iloc[-1])
            except:
                pass
                
        except Exception as e:
            logger.debug(f"yfinance price fetch failed for {symbol}: {e}")
            
        return None
    
    def get_ohlcv(
        self, 
        symbol: str, 
        timeframe: str, 
        lookback_days: int = 200
    ) -> Optional[pd.DataFrame]:
        """
        Get OHLCV (Open, High, Low, Close, Volume) data for a symbol.
        
        Args:
            symbol: Stock symbol (e.g., "AAPL")
            timeframe: Timeframe string ("1m", "5m", "1h", "1d")
            lookback_days: Number of days to look back
            
        Returns:
            DataFrame with OHLCV data, or None if unavailable
        """
        try:
            if self.api_key:
                # Try Alpha Vantage for historical data
                df = self._get_alpha_vantage_ohlcv(symbol, timeframe, lookback_days)
                if df is not None and not df.empty:
                    logger.info(f"Fetched OHLCV for {symbol} via Alpha Vantage: {len(df)} rows")
                    return df
            
            # Fallback to yfinance
            df = self._get_yfinance_ohlcv(symbol, timeframe, lookback_days)
            if df is not None and not df.empty:
                logger.info(f"Fetched OHLCV for {symbol} via yfinance: {len(df)} rows")
                return df
                
            logger.warning(f"Could not fetch OHLCV for {symbol}")
            return None
            
        except Exception as e:
            logger.error(f"Error fetching OHLCV for {symbol}: {e}")
            return None
    
    def _get_alpha_vantage_ohlcv(
        self, 
        symbol: str, 
        timeframe: str, 
        lookback_days: int
    ) -> Optional[pd.DataFrame]:
        """Fetch OHLCV data using Alpha Vantage API."""
        try:
            # Map timeframe to Alpha Vantage function
            timeframe_map = {
                "1d": "TIME_SERIES_DAILY",
                "1h": "TIME_SERIES_INTRADAY",
                "5m": "TIME_SERIES_INTRADAY",
                "1m": "TIME_SERIES_INTRADAY"
            }
            
            function = timeframe_map.get(timeframe, "TIME_SERIES_DAILY")
            params = {
                "function": function,
                "symbol": symbol,
                "apikey": self.api_key,
                "outputsize": "full" if lookback_days > 100 else "compact"
            }
            
            if function == "TIME_SERIES_INTRADAY":
                interval_map = {
                    "1m": "1min",
                    "5m": "5min",
                    "1h": "60min"
                }
                params["interval"] = interval_map.get(timeframe, "5min")
            
            with httpx.Client(timeout=10.0) as client:
                response = client.get(self.base_url, params=params)
                response.raise_for_status()
                data = response.json()
                
                # Parse Alpha Vantage response
                time_series_key = None
                for key in data.keys():
                    if "Time Series" in key:
                        time_series_key = key
                        break
                
                if time_series_key and data[time_series_key]:
                    df = pd.DataFrame.from_dict(data[time_series_key], orient="index")
                    df.index = pd.to_datetime(df.index)
                    df.columns = ["Open", "High", "Low", "Close", "Volume"]
                    df = df.astype(float)
                    df = df.sort_index()
                    
                    # Limit to lookback_days
                    cutoff_date = datetime.now() - timedelta(days=lookback_days)
                    df = df[df.index >= cutoff_date]
                    
                    return df
                    
        except Exception as e:
            logger.debug(f"Alpha Vantage OHLCV fetch failed for {symbol}: {e}")
            
        return None
    
    def _get_yfinance_ohlcv(
        self, 
        symbol: str, 
        timeframe: str, 
        lookback_days: int
    ) -> Optional[pd.DataFrame]:
        """Fetch OHLCV data using yfinance."""
        try:
            ticker = yf.Ticker(symbol)
            
            # Map timeframe to yfinance period and interval
            period_map = {
                "1m": "1d",
                "5m": "5d",
                "1h": "60d",
                "1d": f"{min(lookback_days, 730)}d"  # yfinance max is ~2 years
            }
            
            interval_map = {
                "1m": "1m",
                "5m": "5m",
                "1h": "1h",
                "1d": "1d"
            }
            
            period = period_map.get(timeframe, f"{min(lookback_days, 730)}d")
            interval = interval_map.get(timeframe, "1d")
            
            # Try to fetch data
            try:
                df = ticker.history(period=period, interval=interval)
            except Exception as e:
                logger.debug(f"yfinance history failed with {period}/{interval}, trying fallback: {e}")
                # Fallback to daily data
                if timeframe != "1d":
                    df = ticker.history(period=f"{min(lookback_days, 730)}d", interval="1d")
                else:
                    raise
            
            if not df.empty and len(df) > 0:
                # Ensure we have the required columns
                required_cols = ["Open", "High", "Low", "Close", "Volume"]
                if all(col in df.columns for col in required_cols):
                    df = df[required_cols].copy()
                    df.columns = ["Open", "High", "Low", "Close", "Volume"]
                    
                    # Limit to lookback_days
                    cutoff_date = datetime.now() - timedelta(days=lookback_days)
                    df = df[df.index >= cutoff_date]
                    
                    if not df.empty:
                        return df
                
        except Exception as e:
            logger.debug(f"yfinance OHLCV fetch failed for {symbol}: {e}")
            
        return None

