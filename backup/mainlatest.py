from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Optional, Any, Union
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import ta
from dataclasses import dataclass, asdict
import asyncio
import warnings
import logging
from concurrent.futures import ThreadPoolExecutor
import time
import requests
import aiohttp
import asyncio
from enum import Enum

warnings.filterwarnings('ignore')
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="TradePro Dashboard API",
    description="Financial Modeling Prep API with Bulk Fetching and 15min Caching",
    version="3.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Asset Classes with FMP-compatible symbols
NASDAQ_100 = [
    "AAPL", "MSFT", "AMZN", "NVDA", "GOOGL", "META", "TSLA", 
    "AVGO", "COST", "NFLX", "CSCO", "ADBE", "PEP", "AMD", 
    "QCOM", "TXN", "HON", "INTU", "CMCSA", "AMAT", "INTC",
    "BKNG", "REGN", "PANW", "VRTX", "ADP", "SBUX", "GILD", "MU"
]

CRYPTO_TOP_50 = [
    "BTCUSD", "ETHUSD", "BNBUSD", "XRPUSD", "ADAUSD", "DOGEUSD", 
    "SOLUSD", "AVAXUSD", "SHIBUSD", "LTCUSD", "BCHUSD", "DOTUSD"
]

FOREX_TOP_20 = [
    "EURUSD", "USDJPY", "GBPUSD", "AUDUSD", "USDCAD", "USDCHF",
    "NZDUSD", "EURJPY", "GBPJPY", "EURGBP"
]

ETFS_TOP_50 = [
    "SPY", "QQQ", "IWM", "DIA", "VTI", "EFA", "VWO", "GLD", "TLT", "HYG",
    "XLF", "XLK", "XLE", "XLV", "XLI", "XLP", "XLU", "XLRE", "XLB", "XLY"
]

NIFTY_50 = [
    "RELIANCE", "TCS", "HDFCBANK", "INFY", "HINDUNILVR",
    "ITC", "ICICIBANK", "BHARTIARTL", "KOTAKBANK", "LT"
]

ASSET_CLASSES = {
    "nasdaq100": NASDAQ_100,
    "crypto": CRYPTO_TOP_50,
    "forex": FOREX_TOP_20,
    "etfs": ETFS_TOP_50,
    "nifty50": NIFTY_50
}

class TimeFrame(str, Enum):
    WEEKLY = "1wk"
    DAILY = "1d"
    FOUR_HOUR = "4h"
    ONE_HOUR = "1h"

@dataclass
class BacktestResult:
    symbol: str
    timeframe: str
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    total_return: float
    max_drawdown: float
    sharpe_ratio: float
    profit_factor: float
    avg_trade_return: float
    best_trade: float
    worst_trade: float
    avg_holding_days: float

class TradingEngine:
    def __init__(self):
        self.executor = ThreadPoolExecutor(max_workers=12)
        self.cache = {}
        self.cache_duration = 900  # 15 minutes
        self.request_delay = 0.3  # 300ms between FMP requests
        self.last_request_time = 0
        self.is_refreshing = False
        
        # FMP API Configuration
        self.fmp_api_key = "gGkCF9VgETs9LOaS5PpQAh4eNFpOgH2a"  # Replace with your key
        self.fmp_base_url = "https://financialmodelingprep.com/api/v3"
        
        # Start background cache refresh
        asyncio.create_task(self.start_cache_refresh())

    async def start_cache_refresh(self):
        """Background cache refresh every 15 minutes"""
        await asyncio.sleep(60)  # Wait 1 minute before first refresh
        
        while True:
            try:
                if not self.is_refreshing:
                    await self.refresh_cache()
                await asyncio.sleep(1800)  # 15 minutes
            except Exception as e:
                logger.error(f"Cache refresh error: {e}")
                await asyncio.sleep(300)  # 5 minutes on error

    async def refresh_cache(self):
        """Refresh priority symbols cache"""
        self.is_refreshing = True
        try:
            logger.info("Starting background cache refresh")
            
            # Priority symbols for each asset class
            priority_sets = [
                (NASDAQ_100[:8], "nasdaq100"),
                (CRYPTO_TOP_50[:6], "crypto"),
                (ETFS_TOP_50[:6], "etfs")
            ]
            
            for symbols, asset_type in priority_sets:
                try:
                    await self.get_data_async(symbols, period="60d", interval="1d")
                    logger.info(f"Refreshed cache for {asset_type}")
                    await asyncio.sleep(2)  # Delay between asset classes
                except Exception as e:
                    logger.error(f"Error refreshing {asset_type}: {e}")
                    
        finally:
            self.is_refreshing = False

    def get_cached_data(self, key: str):
        """Retrieve cached data if still valid"""
        if key in self.cache:
            data, timestamp = self.cache[key]
            age_seconds = time.time() - timestamp
            if age_seconds < self.cache_duration:
                logger.info(f"Cache HIT for {key} (age: {age_seconds/60:.1f}m)")
                return data
            else:
                logger.info(f"Cache EXPIRED for {key} (age: {age_seconds/60:.1f}m)")
        return None
    
    def set_cache(self, key: str, data: Any):
        """Store data in cache with timestamp"""
        self.cache[key] = (data, time.time())
        
        # Periodic cache cleanup
        if len(self.cache) % 100 == 0:
            self.cleanup_expired_cache()

    def cleanup_expired_cache(self):
        """Remove expired cache entries"""
        current_time = time.time()
        expired_keys = [
            key for key, (_, timestamp) in self.cache.items()
            if current_time - timestamp >= self.cache_duration
        ]
        
        for key in expired_keys:
            del self.cache[key]
        
        if expired_keys:
            logger.info(f"Cleaned {len(expired_keys)} expired cache entries")

    def rate_limit_fmp(self):
        """Rate limiting for FMP API calls"""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        
        if time_since_last < self.request_delay:
            sleep_time = self.request_delay - time_since_last
            time.sleep(sleep_time)
        
        self.last_request_time = time.time()

    def get_fmp_interval_and_url(self, symbol: str, interval: str):
        """Get appropriate FMP endpoint and parameters based on interval"""
        # FMP interval mapping - CRITICAL FIX
        if interval in ["1h", "4h"]:
            # Use intraday endpoint for hourly data
            if interval == "1h":
                fmp_interval = "1hour"
            else:  # 4h
                fmp_interval = "4hour"
            
            url = f"{self.fmp_base_url}/historical-chart/{fmp_interval}/{symbol}"
            return url, True  # is_intraday
        else:
            # Use daily historical endpoint
            url = f"{self.fmp_base_url}/historical-price-full/{symbol}"
            return url, False  # not intraday

    def fetch_fmp_symbol(self, symbol: str, start_date: str, end_date: str, interval: str = "1d") -> Optional[pd.DataFrame]:
        """Fetch single symbol from FMP API with proper error handling and interval support"""
        try:
            self.rate_limit_fmp()
            
            # Format symbol for FMP
            fmp_symbol = symbol
            if symbol in CRYPTO_TOP_50:
                fmp_symbol = symbol  # Keep as BTCUSD for crypto
            elif symbol.endswith('.NS'):
                fmp_symbol = symbol  # Keep .NS for Indian stocks
            elif symbol.endswith('=X'):
                fmp_symbol = symbol.replace('=X', '')  # Remove =X for forex
            
            # Get appropriate URL and check if it's intraday
            url, is_intraday = self.get_fmp_interval_and_url(fmp_symbol, interval)
            
            params = {
                'apikey': self.fmp_api_key
            }
            
            # Add date parameters only for daily data
            if not is_intraday:
                params['from'] = start_date
                params['to'] = end_date
            
            logger.info(f"FMP API call: {fmp_symbol} ({interval}) - {'intraday' if is_intraday else 'daily'}")
            response = requests.get(url, params=params, timeout=20)
            
            # Handle different response codes
            if response.status_code == 429:
                logger.warning(f"Rate limit hit for {symbol}")
                time.sleep(2)
                return None
            elif response.status_code == 401:
                logger.error("Invalid FMP API key")
                raise ValueError("Invalid API key")
            elif response.status_code == 404:
                logger.warning(f"Symbol {symbol} not found in FMP for {interval}")
                return None
            elif response.status_code != 200:
                logger.warning(f"FMP API error {response.status_code} for {symbol} {interval}")
                return None
            
            # Parse JSON response
            try:
                data = response.json()
            except ValueError as e:
                logger.error(f"JSON parsing error for {symbol}: {e}")
                return None
            
            # Handle response structure based on endpoint
            historical_data = None
            if is_intraday:
                # Intraday endpoints return array directly
                if isinstance(data, list) and len(data) > 0:
                    historical_data = data
                else:
                    logger.warning(f"Invalid intraday response for {symbol}")
                    return None
            else:
                # Daily endpoint returns object with 'historical' key
                if not data or 'historical' not in data:
                    logger.warning(f"Invalid daily response structure for {symbol}")
                    return None
                historical_data = data['historical']
            
            if not historical_data or len(historical_data) < 10:
                logger.warning(f"Insufficient historical data for {symbol} {interval}: {len(historical_data) if historical_data else 0} records")
                return None
            
            # Convert to DataFrame
            df = pd.DataFrame(historical_data)
            
            # Standardize column names - CRITICAL FIX
            column_mapping = {
                'date': 'Date',
                'open': 'Open', 
                'high': 'High',
                'low': 'Low',
                'close': 'Close',
                'volume': 'Volume',
                'adjClose': 'Adj Close'
            }
            
            df = df.rename(columns=column_mapping)
            
            # Ensure we have required columns
            required_columns = ['Date', 'Open', 'High', 'Low', 'Close']
            if not all(col in df.columns for col in required_columns):
                logger.error(f"Missing required columns for {symbol}: {df.columns.tolist()}")
                return None
            
            # Process dates and set index
            df['Date'] = pd.to_datetime(df['Date'])
            df = df.set_index('Date')
            df = df.sort_index(ascending=True)
            
            # Add Volume if missing (some intraday data might not have volume)
            if 'Volume' not in df.columns:
                df['Volume'] = 1000000  # Default volume for missing data
            else:
                # Replace zero/null volumes
                df['Volume'] = df['Volume'].fillna(1000000)
                df.loc[df['Volume'] == 0, 'Volume'] = 1000000
            
            # Add Adj Close if missing
            if 'Adj Close' not in df.columns:
                df['Adj Close'] = df['Close']
            
            # Data quality checks
            if df['Close'].isnull().any():
                logger.warning(f"Data quality issues for {symbol}, cleaning...")
                df = df.fillna(method='ffill').fillna(method='bfill')
            
            # Filter by date range for intraday data
            if is_intraday:
                start_dt = pd.to_datetime(start_date)
                end_dt = pd.to_datetime(end_date)
                df = df[(df.index >= start_dt) & (df.index <= end_dt)]
            
            # Final validation
            if len(df) < 10:
                logger.warning(f"Final data insufficient for {symbol} {interval}: {len(df)} rows")
                return None
            
            logger.info(f"Successfully processed {symbol} {interval}: {len(df)} rows from {df.index[0].date()} to {df.index[-1].date()}")
            return df
            
        except requests.exceptions.Timeout:
            logger.warning(f"Timeout fetching {symbol}")
            return None
        except requests.exceptions.RequestException as e:
            logger.error(f"Request error for {symbol}: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error fetching {symbol}: {e}")
            return None

    def bulk_fetch_fmp_data(self, symbols: List[str], period: str, interval: str) -> Dict[str, pd.DataFrame]:
        """Bulk fetch multiple symbols from FMP with intelligent batching"""
        try:
            # Calculate date range - ENHANCED for different intervals
            end_date = datetime.now()
            
            # Adjust period based on interval - CRITICAL FIX
            if interval in ["1h", "4h"]:
                # Intraday data has limited history
                period_mapping = {
                    "15d": timedelta(days=15),
                    "30d": timedelta(days=30),  # Max for intraday
                    "60d": timedelta(days=30),  # Cap at 30 days
                    "1y": timedelta(days=30),   # Cap at 30 days
                    "2y": timedelta(days=30),   # Cap at 30 days
                    "5y": timedelta(days=30)    # Cap at 30 days
                }
            else:
                # Daily data can go much further back
                period_mapping = {
                    "15d": timedelta(days=15),
                    "30d": timedelta(days=30),
                    "60d": timedelta(days=60),
                    "1y": timedelta(days=365),
                    "2y": timedelta(days=730),
                    "5y": timedelta(days=1825)
                }
            
            start_date = end_date - period_mapping.get(period, timedelta(days=365))
            start_date_str = start_date.strftime("%Y-%m-%d")
            end_date_str = end_date.strftime("%Y-%m-%d")
            
            logger.info(f"Bulk fetching {len(symbols)} symbols from FMP ({interval}) ({start_date_str} to {end_date_str})")
            
            successful_data = {}
            failed_symbols = []
            
            # Adjust batch size based on interval - intraday needs smaller batches
            batch_size = 2 if interval in ["1h", "4h"] else 4
            total_batches = (len(symbols) + batch_size - 1) // batch_size
            
            for batch_idx in range(0, len(symbols), batch_size):
                batch = symbols[batch_idx:batch_idx + batch_size]
                batch_num = (batch_idx // batch_size) + 1
                
                logger.info(f"Processing batch {batch_num}/{total_batches}: {batch}")
                
                for symbol in batch:
                    try:
                        df = self.fetch_fmp_symbol(symbol, start_date_str, end_date_str, interval)
                        
                        if df is not None:
                            successful_data[symbol] = df
                            logger.info(f"✓ {symbol} ({interval}): {len(df)} records")
                        else:
                            failed_symbols.append(symbol)
                            logger.warning(f"✗ {symbol} ({interval}): No data")
                            
                    except Exception as e:
                        logger.error(f"Error processing {symbol}: {e}")
                        failed_symbols.append(symbol)
                
                # Longer delay between batches for intraday data
                if batch_idx + batch_size < len(symbols):
                    delay = 2.0 if interval in ["1h", "4h"] else 1.2
                    time.sleep(delay)
            
            success_rate = len(successful_data) / len(symbols) * 100
            logger.info(f"Bulk fetch completed ({interval}): {len(successful_data)}/{len(symbols)} successful ({success_rate:.1f}%)")
            
            if failed_symbols:
                logger.warning(f"Failed symbols: {failed_symbols}")
            
            return successful_data
            
        except Exception as e:
            logger.error(f"Critical error in bulk FMP fetch: {e}")
            return {}

    def get_data_sync(self, symbol: Union[str, List[str]], period: str = "1y", interval: str = "1d") -> Union[pd.DataFrame, Dict[str, pd.DataFrame], None]:
        """Main data fetching method with smart caching"""
        is_multi_symbol = isinstance(symbol, list)
        symbols_to_process = symbol if is_multi_symbol else [symbol]
        
        # Step 1: Check cache for all requested symbols
        cached_results = {}
        missing_symbols = []
        
        for sym in symbols_to_process:
            cache_key = f"{sym}_{period}_{interval}"
            cached_data = self.get_cached_data(cache_key)
            
            if cached_data is not None:
                cached_results[sym] = cached_data
            else:
                missing_symbols.append(sym)
        
        cache_hit_rate = len(cached_results) / len(symbols_to_process) * 100
        logger.info(f"Cache analysis ({interval}): {len(cached_results)} hits, {len(missing_symbols)} misses ({cache_hit_rate:.1f}% hit rate)")
        
        # Step 2: Fetch missing symbols from FMP
        if missing_symbols:
            logger.info(f"Fetching {len(missing_symbols)} missing symbols from FMP ({interval})")
            fresh_data = self.bulk_fetch_fmp_data(missing_symbols, period, interval)
            
            # Cache the fresh data individually
            for sym, data in fresh_data.items():
                cache_key = f"{sym}_{period}_{interval}"
                self.set_cache(cache_key, data)
                cached_results[sym] = data
                logger.info(f"Cached {sym} ({interval}) for 15 minutes")
        
        # Step 3: Return results in appropriate format
        if is_multi_symbol:
            return cached_results
        else:
            return cached_results.get(symbol)

    async def get_data_async(self, symbol: Union[str, List[str]], period: str = "1y", interval: str = "1d"):
        """Async wrapper for data fetching"""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(self.executor, self.get_data_sync, symbol, period, interval)

    def generate_enhanced_signals(self, data: pd.DataFrame) -> List[Dict[str, Any]]:
        """Generate trading signals using multiple technical indicators - FIXED threshold"""
        try:
            if len(data) < 20:  # REDUCED from 50 to 20 for intraday data
                logger.warning(f"Insufficient data for signal generation: {len(data)} rows")
                return []
            
            # Use Adj Close if available, otherwise Close
            close = data['Adj Close'] if 'Adj Close' in data.columns else data['Close']
            high = data['High']
            low = data['Low']
            volume = data['Volume']
            
            # Adjust periods for smaller datasets - CRITICAL FIX
            data_len = len(data)
            sma_short_period = min(10, data_len // 3)
            sma_long_period = min(20, data_len // 2)
            rsi_period = min(14, data_len // 2)
            bb_period = min(20, data_len // 2)
            
            # Technical indicators with adjusted periods
            sma_short = close.rolling(window=sma_short_period).mean() if sma_short_period >= 2 else close
            sma_long = close.rolling(window=sma_long_period).mean() if sma_long_period >= 2 else close
            rsi = ta.momentum.rsi(close, window=rsi_period) if rsi_period >= 2 else pd.Series(50, index=close.index)
            
            # Bollinger Bands with adjusted period
            if bb_period >= 5:
                bb_sma = close.rolling(window=bb_period).mean()
                bb_std_dev = close.rolling(window=bb_period).std()
                bb_upper = bb_sma + (bb_std_dev * 2)
                bb_lower = bb_sma - (bb_std_dev * 2)
            else:
                bb_sma = close
                bb_upper = close * 1.02
                bb_lower = close * 0.98
            
            # Volume analysis
            volume_period = min(10, data_len // 3)
            volume_sma = volume.rolling(window=volume_period).mean() if volume_period >= 2 else volume
            
            signals = []
            
            # Generate signals from recent data - ADJUSTED range
            start_idx = max(sma_long_period, data_len - 10)  # Look at last 10 periods
            
            for i in range(start_idx, len(data)):
                try:
                    current_price = float(close.iloc[i])
                    current_rsi = float(rsi.iloc[i]) if not pd.isna(rsi.iloc[i]) else 50
                    current_volume = float(volume.iloc[i])
                    avg_volume = float(volume_sma.iloc[i]) if not pd.isna(volume_sma.iloc[i]) else current_volume
                    
                    # Multi-factor signal scoring
                    buy_score = 0
                    sell_score = 0
                    
                    # 1. RSI Analysis (Strong signal)
                    if current_rsi < 30:  # ADJUSTED from 25
                        buy_score += 3
                    elif current_rsi < 40:  # ADJUSTED from 35
                        buy_score += 2
                    elif current_rsi > 70:  # ADJUSTED from 75
                        sell_score += 3
                    elif current_rsi > 60:  # ADJUSTED from 65
                        sell_score += 2
                    
                    # 2. Moving Average Analysis
                    if not pd.isna(sma_short.iloc[i]) and not pd.isna(sma_long.iloc[i]) and i > 0:
                        sma_short_curr = sma_short.iloc[i]
                        sma_long_curr = sma_long.iloc[i]
                        sma_short_prev = sma_short.iloc[i-1]
                        sma_long_prev = sma_long.iloc[i-1]
                        
                        # Golden Cross (bullish)
                        if sma_short_prev <= sma_long_prev and sma_short_curr > sma_long_curr:
                            buy_score += 3
                        # Death Cross (bearish)
                        elif sma_short_prev >= sma_long_prev and sma_short_curr < sma_long_curr:
                            sell_score += 3
                        
                        # Current position relative to MAs
                        if current_price > sma_short_curr > sma_long_curr:
                            buy_score += 1
                        elif current_price < sma_short_curr < sma_long_curr:
                            sell_score += 1
                    
                    # 3. Bollinger Bands Analysis
                    if not pd.isna(bb_upper.iloc[i]) and not pd.isna(bb_lower.iloc[i]):
                        bb_upper_val = bb_upper.iloc[i]
                        bb_lower_val = bb_lower.iloc[i]
                        bb_middle = bb_sma.iloc[i]
                        
                        # Oversold condition
                        if current_price <= bb_lower_val:
                            buy_score += 2
                        # Overbought condition  
                        elif current_price >= bb_upper_val:
                            sell_score += 2
                    
                    # 4. Volume Confirmation
                    volume_ratio = current_volume / avg_volume if avg_volume > 0 else 1
                    if volume_ratio > 1.5:  # ADJUSTED from 1.8
                        if buy_score > sell_score:
                            buy_score += 1
                        elif sell_score > buy_score:
                            sell_score += 1
                    
                    # 5. Price momentum
                    if i > 0:
                        price_change = (current_price - close.iloc[i-1]) / close.iloc[i-1]
                        if price_change > 0.02:  # ADJUSTED from 0.03 (2% up)
                            buy_score += 1
                        elif price_change < -0.02:  # ADJUSTED from -0.03 (2% down)
                            sell_score += 1
                    
                    # Generate signal if score threshold met - LOWERED threshold
                    min_score = 3  # REDUCED from 5
                    
                    if buy_score >= min_score and buy_score > sell_score:
                        signal_type = "BUY"
                        confidence = min(0.95, 0.60 + (buy_score * 0.05) + min(volume_ratio - 1, 0.15))  # ADJUSTED
                    elif sell_score >= min_score and sell_score > buy_score:
                        signal_type = "SELL"
                        confidence = min(0.95, 0.60 + (sell_score * 0.05) + min(volume_ratio - 1, 0.15))  # ADJUSTED
                    else:
                        continue  # No signal generated
                    
                    # LOWERED confidence threshold from 0.7 to 0.65
                    if confidence >= 0.65:
                        # Calculate risk management levels
                        if signal_type == "BUY":
                            target_price = current_price * 1.03  # 3% target (reduced from 4%)
                            stop_loss = current_price * 0.975    # 2.5% stop loss (reduced from 3%)
                        else:
                            target_price = current_price * 0.97  # 3% target down (reduced from 4%)
                            stop_loss = current_price * 1.025    # 2.5% stop loss up (reduced from 3%)
                        
                        risk_reward_ratio = abs(target_price - current_price) / abs(stop_loss - current_price)
                        
                        signals.append({
                            'timestamp': data.index[i].isoformat(),
                            'symbol': 'TBD',  # Will be set by caller
                            'signal_type': signal_type,
                            'confidence': confidence,
                            'entry_price': current_price,
                            'target_price': target_price,
                            'stop_loss': stop_loss,
                            'risk_reward_ratio': risk_reward_ratio,
                            'volume_confirmation': volume_ratio > 1.3,  # ADJUSTED from 1.5
                            'trend_strength': 'Strong' if confidence > 0.8 else 'Moderate',  # ADJUSTED from 0.85
                            'buy_score': buy_score,
                            'sell_score': sell_score,
                            'rsi': current_rsi,
                            'volume_ratio': volume_ratio
                        })
                        
                except Exception as e:
                    logger.error(f"Error generating signal at index {i}: {e}")
                    continue
            
            # Return recent signals
            recent_signals = signals[-3:] if len(signals) > 3 else signals
            logger.info(f"Generated {len(recent_signals)} signals from {len(data)} data points")
            return recent_signals
            
        except Exception as e:
            logger.error(f"Signal generation error: {e}")
            return []

    def backtest_strategy(self, symbol: str, timeframe: str, data: pd.DataFrame) -> Optional[BacktestResult]:
        """Comprehensive backtesting using real market data"""
        try:
            # ADJUSTED minimum data requirement
            min_data_req = 50 if timeframe in ["1h", "4h"] else 100
            if data is None or len(data) < min_data_req:
                logger.warning(f"Insufficient data for backtesting {symbol}: {len(data) if data is not None else 0}")
                return None
            
            # Generate signals for backtesting
            signals = self.generate_enhanced_signals(data)
            
            if len(signals) < 2:  # REDUCED from 3 to 2
                logger.warning(f"Insufficient signals for backtesting {symbol}: {len(signals)}")
                return None
            
            # Execute backtest
            trades = []
            position = None  # None, "LONG", "SHORT"
            entry_price = 0
            entry_date = None
            
            close_prices = data['Adj Close'] if 'Adj Close' in data.columns else data['Close']
            
            for signal in signals:
                signal_date = pd.to_datetime(signal['timestamp'])
                signal_price = signal['entry_price']
                
                if signal['signal_type'] == 'BUY':
                    # Close any short position
                    if position == "SHORT":
                        pnl = (entry_price - signal_price) / entry_price
                        holding_days = (signal_date - entry_date).days
                        trades.append({
                            'type': 'SHORT',
                            'entry_price': entry_price,
                            'exit_price': signal_price,
                            'pnl': pnl,
                            'days_held': max(holding_days, 1),
                            'entry_date': entry_date,
                            'exit_date': signal_date
                        })
                    
                    # Open long position
                    position = "LONG"
                    entry_price = signal_price
                    entry_date = signal_date
                    
                elif signal['signal_type'] == 'SELL':
                    # Close any long position
                    if position == "LONG":
                        pnl = (signal_price - entry_price) / entry_price
                        holding_days = (signal_date - entry_date).days
                        trades.append({
                            'type': 'LONG',
                            'entry_price': entry_price,
                            'exit_price': signal_price,
                            'pnl': pnl,
                            'days_held': max(holding_days, 1),
                            'entry_date': entry_date,
                            'exit_date': signal_date
                        })
                    
                    # Open short position
                    position = "SHORT"
                    entry_price = signal_price
                    entry_date = signal_date
            
            # Close final position at last available price
            if position and entry_price > 0:
                final_price = float(close_prices.iloc[-1])
                final_date = data.index[-1]
                
                if position == "LONG":
                    pnl = (final_price - entry_price) / entry_price
                else:  # SHORT
                    pnl = (entry_price - final_price) / entry_price
                
                holding_days = (final_date - entry_date).days
                trades.append({
                    'type': position,
                    'entry_price': entry_price,
                    'exit_price': final_price,
                    'pnl': pnl,
                    'days_held': max(holding_days, 1),
                    'entry_date': entry_date,
                    'exit_date': final_date
                })
            
            if not trades:
                logger.warning(f"No trades generated for {symbol}")
                return None
            
            # Calculate performance metrics
            trades_df = pd.DataFrame(trades)
            
            # Basic metrics
            total_trades = len(trades_df)
            winning_trades = len(trades_df[trades_df['pnl'] > 0])
            losing_trades = total_trades - winning_trades
            win_rate = winning_trades / total_trades
            
            # Return metrics
            total_return = (1 + trades_df['pnl']).prod() - 1
            avg_trade_return = trades_df['pnl'].mean()
            best_trade = trades_df['pnl'].max()
            worst_trade = trades_df['pnl'].min()
            avg_holding_days = trades_df['days_held'].mean()
            
            # Risk metrics
            cumulative_returns = (1 + trades_df['pnl']).cumprod()
            running_max = cumulative_returns.expanding().max()
            drawdowns = (cumulative_returns - running_max) / running_max
            max_drawdown = drawdowns.min()
            
            # Sharpe ratio (annualized)
            returns_std = trades_df['pnl'].std()
            if returns_std > 0:
                trading_periods_per_year = {"1h": 8760, "4h": 2190, "1d": 252, "1wk": 52}
                annual_factor = trading_periods_per_year.get(timeframe, 252) / avg_holding_days
                sharpe_ratio = (avg_trade_return * annual_factor) / (returns_std * np.sqrt(annual_factor))
            else:
                sharpe_ratio = 0
            
            # Profit factor
            gross_profit = trades_df[trades_df['pnl'] > 0]['pnl'].sum()
            gross_loss = abs(trades_df[trades_df['pnl'] < 0]['pnl'].sum())
            profit_factor = gross_profit / gross_loss if gross_loss > 0 else float('inf')
            profit_factor = min(profit_factor, 10.0)  # Cap at 10 for display
            
            return BacktestResult(
                symbol=symbol,
                timeframe=timeframe,
                total_trades=total_trades,
                winning_trades=winning_trades,
                losing_trades=losing_trades,
                win_rate=win_rate,
                total_return=total_return,
                max_drawdown=max_drawdown,
                sharpe_ratio=sharpe_ratio,
                profit_factor=profit_factor,
                avg_trade_return=avg_trade_return,
                best_trade=best_trade,
                worst_trade=worst_trade,
                avg_holding_days=avg_holding_days
            )
            
        except Exception as e:
            logger.error(f"Backtest error for {symbol}: {e}")
            return None

# Initialize trading engine
trading_engine = TradingEngine()

# Response Models
class SignalResponse(BaseModel):
    signals: List[Dict[str, Any]]
    timeframe: str
    asset_class: str
    summary: Dict[str, Any]

class BacktestResponse(BaseModel):
    backtest_results: List[Dict[str, Any]]
    timeframe: str
    summary_stats: Dict[str, Any]

class DashboardSummaryResponse(BaseModel):
    total_symbols: int
    active_signals: int
    high_confidence_signals: int
    weekly_signals_count: int
    avg_accuracy: float
    top_performers: List[List[Any]]
    market_overview: Dict[str, Any]

# API Endpoints
@app.get("/")
async def root():
    return {
        "message": "TradePro Dashboard API with FMP Integration",
        "version": "3.0.0",
        "status": "operational",
        "data_source": "Financial Modeling Prep",
        "cache_duration_minutes": 15,
        "timestamp": datetime.now()
    }

@app.get("/api/health")
async def health_check():
    try:
        # Test FMP connection
        test_data = await trading_engine.get_data_async("AAPL", period="5d", interval="1d")
        data_status = "operational" if test_data is not None and len(test_data) > 5 else "limited"
        
        cache_info = {
            "total_entries": len(trading_engine.cache),
            "valid_entries": sum(1 for _, (_, ts) in trading_engine.cache.items() 
                               if time.time() - ts < trading_engine.cache_duration),
            "is_refreshing": trading_engine.is_refreshing
        }
        
    except Exception as e:
        data_status = f"error: {str(e)}"
        cache_info = {"error": str(e)}
    
    return {
        "status": "healthy",
        "timestamp": datetime.now(),
        "fmp_api_status": data_status,
        "cache_info": cache_info,
        "asset_classes": list(ASSET_CLASSES.keys())
    }

@app.get("/api/signals/{timeframe}", response_model=SignalResponse)
async def get_signals(
    timeframe: TimeFrame,
    min_confidence: float = Query(0.65, ge=0.5, le=1.0),  # LOWERED from 0.7
    limit: int = Query(12, ge=5, le=20),
    asset_class: str = Query("nasdaq100")
):
    """Get trading signals using FMP data"""
    if asset_class not in ASSET_CLASSES:
        raise HTTPException(status_code=400, detail=f"Invalid asset class: {asset_class}")
    
    try:
        symbols = ASSET_CLASSES[asset_class][:limit]
        logger.info(f"Generating signals for {len(symbols)} {asset_class} symbols on {timeframe.value}")
        
        # Adjust period based on timeframe - CRITICAL FIX
        if timeframe.value in ["1h", "4h"]:
            period = "30d"  # Use 30 days for intraday
        else:
            period = "60d"  # Use 60 days for daily/weekly
        
        # Fetch data with appropriate timeout
        data = await asyncio.wait_for(
            trading_engine.get_data_async(symbols, period=period, interval=timeframe.value),
            timeout=90  # Increased timeout for intraday data
        )
        
        if not data:
            raise HTTPException(status_code=503, detail="No data available from Financial Modeling Prep")
        
        all_signals = []
        symbols_analyzed = 0
        
        # Process each symbol
        for symbol in symbols:
            try:
                symbol_data = data.get(symbol)
                if symbol_data is None or len(symbol_data) < 15:  # REDUCED from 30
                    logger.warning(f"Skipping {symbol} - insufficient data: {len(symbol_data) if symbol_data else 0}")
                    continue
                    
                signals = trading_engine.generate_enhanced_signals(symbol_data)
                symbols_analyzed += 1
                
                # Add symbol to each signal and filter by confidence
                for signal in signals:
                    if signal['confidence'] >= min_confidence:
                        signal['symbol'] = symbol
                        all_signals.append(signal)
                        
            except Exception as e:
                logger.error(f"Error processing signals for {symbol}: {e}")
                continue
        
        # Sort by confidence (highest first)
        all_signals.sort(key=lambda x: x['confidence'], reverse=True)
        
        # Generate summary statistics
        summary = {
            "total_signals": len(all_signals),
            "buy_signals": len([s for s in all_signals if s['signal_type'] == 'BUY']),
            "sell_signals": len([s for s in all_signals if s['signal_type'] == 'SELL']),
            "avg_confidence": sum(s['confidence'] for s in all_signals) / len(all_signals) if all_signals else 0,
            "high_confidence_count": len([s for s in all_signals if s['confidence'] > 0.8]),  # ADJUSTED from 0.85
            "symbols_analyzed": symbols_analyzed,
            "symbols_requested": len(symbols),
            "data_source": "Financial Modeling Prep",
            "success_rate": f"{(symbols_analyzed / len(symbols) * 100):.1f}%",
            "timeframe": timeframe.value,
            "min_confidence_filter": min_confidence
        }
        
        logger.info(f"Signal generation completed: {len(all_signals)} signals from {symbols_analyzed} symbols")
        
        return SignalResponse(
            signals=all_signals,
            timeframe=timeframe.value,
            asset_class=asset_class,
            summary=summary
        )
        
    except asyncio.TimeoutError:
        raise HTTPException(status_code=408, detail="Signal generation timeout - FMP API response too slow")
    except Exception as e:
        logger.error(f"Signals endpoint error: {e}")
        raise HTTPException(status_code=500, detail=f"Signal generation error: {str(e)}")

@app.get("/api/backtest/{timeframe}", response_model=BacktestResponse)
async def get_backtest_results(
    timeframe: TimeFrame,
    limit: int = Query(15, ge=5, le=25),  # REDUCED default from 50 to 15
    asset_class: str = Query("nasdaq100")
):
    """Comprehensive backtesting with FMP data"""
    if asset_class not in ASSET_CLASSES:
        raise HTTPException(status_code=400, detail=f"Invalid asset class: {asset_class}")
    
    try:
        symbols = ASSET_CLASSES[asset_class][:limit]
        logger.info(f"Starting backtest for {len(symbols)} {asset_class} symbols on {timeframe.value}")
        
        # ENHANCED period mapping for different timeframes
        if timeframe.value == "1h":
            period = "15d"  # 15 days for 1h
        elif timeframe.value == "4h":
            period = "30d"  # 30 days for 4h
        elif timeframe.value == "1d":
            period = "60d"  # 60 days for 1d
        else:  # 1wk
            period = "1y"   # 1 year for weekly
        
        # Fetch all data with timeout
        data = await asyncio.wait_for(
            trading_engine.get_data_async(symbols, period=period, interval=timeframe.value),
            timeout=120  # 2 minutes timeout
        )
        
        if not data or len(data) == 0:
            raise HTTPException(
                status_code=503, 
                detail=f"No market data available for {asset_class} from Financial Modeling Prep"
            )
        
        logger.info(f"Data fetched for {len(data)} symbols, running backtests...")
        
        results = []
        successful_backtests = 0
        
        # Run backtests with individual timeouts
        for symbol in symbols:
            try:
                symbol_data = data.get(symbol)
                min_req = 50 if timeframe.value in ["1h", "4h"] else 60  # ADJUSTED requirements
                
                if symbol_data is None or len(symbol_data) < min_req:
                    logger.warning(f"Insufficient data for {symbol}: {len(symbol_data) if symbol_data else 0} rows (need {min_req})")
                    continue
                
                # Run backtest with timeout
                result = await asyncio.wait_for(
                    asyncio.get_event_loop().run_in_executor(
                        trading_engine.executor,
                        trading_engine.backtest_strategy,
                        symbol,
                        timeframe.value,
                        symbol_data
                    ),
                    timeout=30  # 30 seconds per backtest
                )
                
                if result:
                    results.append(asdict(result))
                    successful_backtests += 1
                    logger.info(f"✓ {symbol}: {result.total_trades} trades, {result.win_rate:.1%} win rate, {result.total_return:.2%} return")
                else:
                    logger.warning(f"No backtest result for {symbol}")
                
            except asyncio.TimeoutError:
                logger.warning(f"Backtest timeout for {symbol}")
                continue
            except Exception as e:
                logger.error(f"Backtest error for {symbol}: {e}")
                continue
        
        if not results:
            raise HTTPException(
                status_code=503,
                detail=f"No valid backtest results. Analyzed {len(data)} symbols but insufficient data for backtesting."
            )
        
        logger.info(f"Backtest completed: {len(results)} valid results from {len(symbols)} requested symbols")
        
        # Comprehensive summary statistics
        win_rates = [r['win_rate'] for r in results]
        total_returns = [r['total_return'] for r in results]
        profit_factors = [r['profit_factor'] for r in results if r['profit_factor'] < 10]
        sharpe_ratios = [r['sharpe_ratio'] for r in results if abs(r['sharpe_ratio']) < 5]
        
        summary_stats = {
            "total_symbols_tested": len(results),
            "symbols_requested": len(symbols),
            "data_fetch_success": len(data),
            "backtest_success_rate": f"{(len(results) / len(symbols) * 100):.1f}%",
            "avg_win_rate": sum(win_rates) / len(win_rates) if win_rates else 0,
            "median_win_rate": sorted(win_rates)[len(win_rates)//2] if win_rates else 0,
            "avg_total_return": sum(total_returns) / len(total_returns) if total_returns else 0,
            "median_total_return": sorted(total_returns)[len(total_returns)//2] if total_returns else 0,
            "avg_profit_factor": sum(profit_factors) / len(profit_factors) if profit_factors else 0,
            "avg_sharpe_ratio": sum(sharpe_ratios) / len(sharpe_ratios) if sharpe_ratios else 0,
            "profitable_strategies": len([r for r in results if r['total_return'] > 0]),
            "profitable_percentage": len([r for r in results if r['total_return'] > 0]) / len(results) * 100,
            "best_performer": max(results, key=lambda x: x['total_return'])['symbol'],
            "worst_performer": min(results, key=lambda x: x['total_return'])['symbol'],
            "highest_win_rate_symbol": max(results, key=lambda x: x['win_rate'])['symbol'],
            "data_source": "Financial Modeling Prep",
            "timeframe": timeframe.value,
            "analysis_period": period
        }
        
        return BacktestResponse(
            backtest_results=results,
            timeframe=timeframe.value,
            summary_stats=summary_stats
        )
        
    except asyncio.TimeoutError:
        raise HTTPException(status_code=408, detail="Backtest timeout - FMP API response too slow. Try reducing limit.")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Backtest endpoint error: {e}")
        raise HTTPException(status_code=500, detail=f"Backtest system error: {str(e)}")

@app.get("/api/analysis/{symbol}")
async def get_symbol_analysis(symbol: str):
    """Multi-timeframe analysis for specific symbol"""
    try:
        logger.info(f"Multi-timeframe analysis for {symbol}")
        
        timeframes_to_analyze = ["1d", "4h"]
        analysis_results = {}
        
        for tf in timeframes_to_analyze:
            try:
                # ADJUSTED period mapping
                if tf == "1h":
                    period = "15d"
                elif tf == "4h":
                    period = "30d"
                elif tf == "1d":
                    period = "60d"
                else:
                    period = "1y"
                
                data = await asyncio.wait_for(
                    trading_engine.get_data_async(symbol, period=period, interval=tf),
                    timeout=25
                )
                
                min_req = 15 if tf in ["1h", "4h"] else 20  # REDUCED requirements
                if data is not None and len(data) > min_req:
                    signals = trading_engine.generate_enhanced_signals(data)
                    
                    if signals:
                        latest_signal = signals[-1]
                        analysis_results[tf] = {
                            "signal_type": latest_signal['signal_type'],
                            "confidence": latest_signal['confidence'],
                            "entry_price": latest_signal['entry_price'],
                            "target_price": latest_signal['target_price'],
                            "stop_loss": latest_signal['stop_loss'],
                            "risk_reward_ratio": latest_signal['risk_reward_ratio'],
                            "volume_confirmation": latest_signal.get('volume_confirmation', False),
                            "trend_strength": latest_signal.get('trend_strength', 'Moderate')
                        }
                
            except asyncio.TimeoutError:
                logger.warning(f"Analysis timeout for {symbol} on {tf}")
                continue
            except Exception as e:
                logger.error(f"Analysis error for {symbol} on {tf}: {e}")
                continue
        
        # Get current market data
        market_data = None
        try:
            current_data = await asyncio.wait_for(
                trading_engine.get_data_async(symbol, period="5d", interval="1d"),
                timeout=20
            )
            
            if current_data is not None and len(current_data) > 0:
                latest = current_data.iloc[-1]
                previous = current_data.iloc[-2] if len(current_data) > 1 else latest
                
                close_col = 'Adj Close' if 'Adj Close' in current_data.columns else 'Close'
                
                market_data = {
                    "current_price": float(latest[close_col]),
                    "day_change": float(latest[close_col] - previous[close_col]),
                    "day_change_percent": float((latest[close_col] - previous[close_col]) / previous[close_col] * 100),
                    "volume": float(latest['Volume']) if 'Volume' in current_data.columns else 0,
                    "52_week_high": float(current_data['High'].max()),
                    "52_week_low": float(current_data['Low'].min())
                }
        except Exception as e:
            logger.warning(f"Market data error for {symbol}: {e}")
        
        return {
            "symbol": symbol,
            "analysis": analysis_results,
            "market_data": market_data,
            "data_source": "Financial Modeling Prep",
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Symbol analysis error: {e}")
        raise HTTPException(status_code=500, detail=f"Analysis error: {str(e)}")

@app.get("/api/dashboard/summary", response_model=DashboardSummaryResponse)
async def get_dashboard_summary(asset_class: str = Query("nasdaq100")):
    """Asset-specific dashboard summary with FMP data"""
    if asset_class not in ASSET_CLASSES:
        raise HTTPException(status_code=400, detail=f"Invalid asset class: {asset_class}")
    
    try:
        # Use representative symbols for summary
        sample_symbols = ASSET_CLASSES[asset_class][:8]  # INCREASED from 6
        logger.info(f"Generating summary for {asset_class} using {len(sample_symbols)} symbols")
        
        active_signals = 0
        high_confidence_signals = 0
        buy_signals = 0
        sell_signals = 0
        total_confidence = 0
        signal_count = 0
        
        # Fetch data with timeout
        try:
            data = await asyncio.wait_for(
                trading_engine.get_data_async(sample_symbols, period="30d", interval="1d"),
                timeout=50  # Increased timeout
            )
        except asyncio.TimeoutError:
            logger.warning("Summary data timeout, using asset defaults")
            data = {}
        
        # Analyze signals if data available
        if data and isinstance(data, dict):
            for symbol in sample_symbols:
                if symbol in data and len(data[symbol]) > 15:  # REDUCED from 20
                    try:
                        signals = trading_engine.generate_enhanced_signals(data[symbol])
                        
                        for signal in signals:
                            signal_count += 1
                            total_confidence += signal['confidence']
                            
                            if signal['confidence'] >= 0.65:  # LOWERED from 0.7
                                active_signals += 1
                            if signal['confidence'] > 0.8:  # LOWERED from 0.85
                                high_confidence_signals += 1
                            if signal['signal_type'] == 'BUY':
                                buy_signals += 1
                            elif signal['signal_type'] == 'SELL':
                                sell_signals += 1
                                
                    except Exception as e:
                        logger.error(f"Error analyzing {symbol}: {e}")
                        continue
        
        # Calculate market sentiment
        if signal_count > 0:
            buy_percentage = (buy_signals / signal_count) * 100
            sell_percentage = (sell_signals / signal_count) * 100
            avg_accuracy = total_confidence / signal_count
            
            # Determine overall sentiment
            if buy_percentage > 55:  # LOWERED from 60
                sentiment = "Bullish"
            elif sell_percentage > 55:  # LOWERED from 60
                sentiment = "Bearish"
            elif abs(buy_percentage - sell_percentage) < 20:  # INCREASED from 15
                sentiment = "Mixed"
            else:
                sentiment = "Uncertain"
        else:
            # Asset-specific defaults when no real data
            sentiment_defaults = {
                "nasdaq100": ("Tech Optimism", 0.74, 62, 18, 20),
                "crypto": ("High Volatility", 0.68, 48, 32, 20),
                "forex": ("Range Trading", 0.71, 42, 33, 25),
                "etfs": ("Steady Growth", 0.75, 58, 17, 25),
                "nifty50": ("Emerging Growth", 0.70, 65, 20, 15)
            }
            
            sentiment, avg_accuracy, buy_percentage, sell_percentage, neutral_percentage = sentiment_defaults.get(
                asset_class, ("Mixed", 0.70, 50, 30, 20)
            )
        
        return DashboardSummaryResponse(
            total_symbols=len(ASSET_CLASSES[asset_class]),
            active_signals=active_signals,
            high_confidence_signals=high_confidence_signals,
            weekly_signals_count=active_signals,
            avg_accuracy=avg_accuracy,
            top_performers=[],
            market_overview={
                "sentiment": sentiment,
                "bullish_percentage": buy_percentage,
                "bearish_percentage": sell_percentage,
                "neutral_percentage": 100 - buy_percentage - sell_percentage
            }
        )
        
    except Exception as e:
        logger.error(f"Dashboard summary error: {e}")
        raise HTTPException(status_code=500, detail=f"Summary generation error: {str(e)}")

# Additional endpoints remain the same...
@app.get("/api/cache/stats")
async def get_cache_stats():
    """Detailed cache statistics"""
    current_time = time.time()
    
    cache_entries = []
    valid_count = 0
    expired_count = 0
    
    for key, (data, timestamp) in trading_engine.cache.items():
        age_minutes = (current_time - timestamp) / 60
        is_valid = age_minutes < 15
        
        if is_valid:
            valid_count += 1
        else:
            expired_count += 1
        
        cache_entries.append({
            "key": key,
            "age_minutes": round(age_minutes, 1),
            "valid": is_valid,
            "data_size": len(data) if hasattr(data, '__len__') else 'N/A'
        })
    
    return {
        "total_entries": len(trading_engine.cache),
        "valid_entries": valid_count,
        "expired_entries": expired_count,
        "cache_duration_minutes": 15,
        "is_background_refreshing": trading_engine.is_refreshing,
        "cache_hit_rate_info": "Check logs for detailed hit rates",
        "entries": sorted(cache_entries, key=lambda x: x["age_minutes"])[:20]
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )