from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict
import pandas as pd
import numpy as np
import yfinance as yf
import ta
from datetime import datetime, timedelta
import asyncio
import uvicorn
from enum import Enum
import logging
import json
import warnings
from concurrent.futures import ThreadPoolExecutor
import time
import math

# Suppress warnings
warnings.filterwarnings('ignore')

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Trading Strategy API with Yahoo Finance",
    description="Advanced Trading Strategy Dashboard with Real-time Yahoo Finance Data and Multi-Timeframe Support",
    version="2.1.0"
)

# CORS middleware - Allow frontend to connect
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Market Symbols - Expanded lists for better coverage
NASDAQ_SYMBOLS = [
    'AAPL', 'MSFT', 'GOOGL', 'AMZN', 'NVDA', 'META', 'TSLA', 'AVGO', 'COST', 'NFLX',
    'ADBE', 'CSCO', 'PEP', 'CMCSA', 'TMUS', 'INTC', 'AMD', 'TXN', 'QCOM', 'HON',
    'AMAT', 'BKNG', 'ADI', 'LRCX', 'REGN', 'ISRG', 'MU', 'MDLZ', 'GILD', 'KDP',
    'VRTX', 'PANW', 'INTU', 'SBUX', 'ATVI', 'MAR', 'MELI', 'KLAC', 'CRWD', 'CDNS',
    'SNPS', 'CTAS', 'FTNT', 'NXPI', 'PDD', 'ROST', 'WBD', 'PAYX', 'IDXX', 'ODFL',
    'PCAR', 'MRVL', 'EXC', 'XEL', 'DLTR', 'EA', 'WBA', 'BIDU', 'ALGN', 'VRSK',
    'CGEN', 'FISV', 'SIRI', 'NTES', 'LCID', 'ZM', 'DOCU', 'TEAM', 'OKTA', 'DDOG',
    'ZS', 'SGEN', 'CHTR', 'MTCH', 'VRSN', 'ENPH', 'BIIB', 'CPRT', 'TTD', 'AEP',
    'FAST', 'GFS', 'ANSS', 'SWKS', 'CTSH', 'ASML', 'DLTR', 'CDW', 'SPLK', 'INCY',
    'EXPE', 'TECH', 'VTRS', 'PTON', 'JD', 'MCHP', 'LULU', 'REGN', 'DXCM', 'MRNA',
    'SBUX', 'WDAY', 'ILMN', 'SGEN', 'BMRN', 'NTAP', 'SIRI', 'KHC', 'EBAY', 'LBTYK'
]

CRYPTO_SYMBOLS = [
    'BTC-USD', 'ETH-USD', 'BNB-USD', 'SOL-USD', 'XRP-USD', 
    'ADA-USD', 'AVAX-USD', 'DOGE-USD', 'DOT-USD', 'MATIC-USD'
]

COMMODITY_SYMBOLS = [
    'GC=F',   # Gold Futures
    'SI=F',   # Silver Futures
    'CL=F',   # Crude Oil Futures
    'NG=F',   # Natural Gas Futures
    'ZC=F',   # Corn Futures
    'ZS=F',   # Soybeans Futures
    'ZW=F',   # Wheat Futures
    'HG=F',   # Copper Futures
    'PL=F',   # Platinum Futures
    'PA=F'    # Palladium Futures
]

ETF_SYMBOLS = [
    'SPY', 'IVV', 'VOO', 'QQQ', 'VTI', 'VEA', 'VTV', 'VUG', 'IEMG', 'AGG',
    'VWO', 'BND', 'SCHD', 'VNQ', 'GDX', 'XLF', 'XLV', 'XLY', 'XLC', 'XLI',
    'XLE', 'XLK', 'XLP', 'XLB', 'XLRE', 'ARKK', 'IWM', 'DIA', 'EFA', 'EEM',
    'LQD', 'HYG', 'TLT', 'SHY', 'IEF', 'MUB', 'TIP', 'IYR', 'XBI', 'SMH',
    'XOP', 'XME', 'XHB', 'XRT', 'XAR', 'XSD', 'XTL', 'XPH', 'XHS', 'XHE',
    'XWEB', 'XITK'
]

# Enhanced cache with TTL and timeframe support
signal_cache = {}
cache_metadata = {}
cache_expiry = 300  # 5 minutes

class YahooFinanceClient:
    """Enhanced Yahoo Finance data client with robust error handling and multi-timeframe support"""
    
    def __init__(self):
        self.executor = ThreadPoolExecutor(max_workers=10)
        self.retry_attempts = 3
        self.timeout = 30
    
    async def fetch_multi_timeframe_data(self, symbol: str) -> Dict[str, pd.DataFrame]:
        """Fetch data for multiple timeframes concurrently"""
        timeframes = {
            'daily': {'period': '6mo', 'interval': '1d'},
            'fourHour': {'period': '2mo', 'interval': '4h'},
            'hourly': {'period': '1mo', 'interval': '1h'}
        }
        
        # Fetch all timeframes concurrently
        tasks = []
        for tf_name, params in timeframes.items():
            task = self.fetch_data_async(symbol, params['period'], params['interval'])
            tasks.append((tf_name, task))
        
        results = {}
        for tf_name, task in tasks:
            try:
                data = await task
                if not data.empty:
                    results[tf_name] = data
                else:
                    logger.warning(f"Empty data for {symbol} {tf_name}")
                    results[tf_name] = pd.DataFrame()
            except Exception as e:
                logger.error(f"Error fetching {tf_name} data for {symbol}: {e}")
                results[tf_name] = pd.DataFrame()
        
        return results
    
    async def fetch_data_async(self, symbol: str, period: str = "6mo", interval: str = "1d") -> pd.DataFrame:
        """Asynchronously fetch data from Yahoo Finance"""
        loop = asyncio.get_event_loop()
        
        for attempt in range(self.retry_attempts):
            try:
                logger.info(f"Fetching {symbol} data {interval} (attempt {attempt + 1})")
                
                # Run yfinance in thread pool to avoid blocking
                df = await loop.run_in_executor(
                    self.executor, 
                    self._fetch_data_sync, 
                    symbol, period, interval
                )
                
                if not df.empty:
                    logger.info(f"Successfully fetched {len(df)} rows for {symbol} {interval}")
                    return df
                else:
                    logger.warning(f"Empty dataset for {symbol} {interval}")
                    
            except Exception as e:
                logger.error(f"Attempt {attempt + 1} failed for {symbol} {interval}: {e}")
                if attempt < self.retry_attempts - 1:
                    await asyncio.sleep(1)  # Wait before retry
                continue
                
        logger.error(f"All attempts failed for {symbol} {interval}")
        return pd.DataFrame()
    
    def _fetch_data_sync(self, symbol: str, period: str, interval: str) -> pd.DataFrame:
        """Synchronous Yahoo Finance data fetch"""
        try:
            # Create ticker object
            ticker = yf.Ticker(symbol)
            
            # Fetch historical data
            df = ticker.history(
                period=period,
                interval=interval,
                auto_adjust=True,
                prepost=False
            )
            
            if df.empty:
                logger.warning(f"No data returned for {symbol} {interval}")
                return pd.DataFrame()
            
            # Validate required columns
            required_columns = ['Open', 'High', 'Low', 'Close', 'Volume']
            if not all(col in df.columns for col in required_columns):
                logger.error(f"Missing required columns for {symbol} {interval}")
                return pd.DataFrame()
            
            # Clean data
            df = df.dropna()
            
            # Add metadata
            df.attrs['symbol'] = symbol
            df.attrs['interval'] = interval
            df.attrs['last_updated'] = datetime.now()
            
            return df
            
        except Exception as e:
            logger.error(f"Yahoo Finance error for {symbol} {interval}: {e}")
            return pd.DataFrame()

class TechnicalAnalyzer:
    """Enhanced technical analysis with comprehensive indicators"""
    
    @staticmethod
    def calculate_indicators(df: pd.DataFrame) -> pd.DataFrame:
        """Calculate comprehensive technical indicators"""
        if df.empty or len(df) < 50:
            logger.warning("Insufficient data for technical analysis")
            return df
            
        try:
            # Exponential Moving Averages
            df['ema50'] = ta.trend.EMAIndicator(df['Close'], window=50).ema_indicator()
            df['ema200'] = ta.trend.EMAIndicator(df['Close'], window=200).ema_indicator()
            df['ema20'] = ta.trend.EMAIndicator(df['Close'], window=20).ema_indicator()
            
            # Simple Moving Averages for comparison
            df['sma50'] = ta.trend.SMAIndicator(df['Close'], window=50).sma_indicator()
            df['sma200'] = ta.trend.SMAIndicator(df['Close'], window=200).sma_indicator()
            
            # RSI
            df['rsi'] = ta.momentum.RSIIndicator(df['Close'], window=14).rsi()
            df['rsi_oversold'] = df['rsi'] < 30
            df['rsi_overbought'] = df['rsi'] > 70
            
            # MACD
            macd = ta.trend.MACD(df['Close'], window_slow=26, window_fast=12, window_sign=9)
            df['macd'] = macd.macd()
            df['macd_signal'] = macd.macd_signal()
            df['macd_hist'] = macd.macd_diff()
            df['macd_bullish'] = df['macd'] > df['macd_signal']
            
            # Bollinger Bands
            bollinger = ta.volatility.BollingerBands(df['Close'], window=20)
            df['bb_upper'] = bollinger.bollinger_hband()
            df['bb_middle'] = bollinger.bollinger_mavg()
            df['bb_lower'] = bollinger.bollinger_lband()
            df['bb_width'] = (df['bb_upper'] - df['bb_lower']) / df['bb_middle']
            
            # ATR (Average True Range)
            df['atr'] = ta.volatility.AverageTrueRange(
                df['High'], df['Low'], df['Close'], window=14
            ).average_true_range()
            
            # Volume indicators
            df['volume_sma'] = df['Volume'].rolling(window=20).mean()
            df['volume_ratio'] = df['Volume'] / df['volume_sma']
            df['volume_spike'] = df['volume_ratio'] > 1.5
            
            # Stochastic Oscillator
            stoch = ta.momentum.StochasticOscillator(df['High'], df['Low'], df['Close'])
            df['stoch_k'] = stoch.stoch()
            df['stoch_d'] = stoch.stoch_signal()
            
            # Williams %R
            df['williams_r'] = ta.momentum.WilliamsRIndicator(df['High'], df['Low'], df['Close']).williams_r()
            
            # Support and Resistance levels
            df['resistance'] = df['High'].rolling(window=20).max()
            df['support'] = df['Low'].rolling(window=20).min()
            
            # Price change metrics
            df['price_change'] = df['Close'].pct_change()
            df['price_change_5d'] = df['Close'].pct_change(periods=5)
            
            logger.info(f"Calculated technical indicators for {df.attrs.get('symbol', 'unknown')} {df.attrs.get('interval', 'unknown')}")
            return df
            
        except Exception as e:
            logger.error(f"Error calculating indicators: {e}")
            return df

    @staticmethod
    def determine_trend(df: pd.DataFrame) -> str:
        """Determine trend direction with multiple confirmations"""
        if df.empty or len(df) < 50:  # Reduced requirement for shorter timeframes
            return "SIDEWAYS"
            
        try:
            latest = df.iloc[-1]
            
            # Check if EMAs are available
            if pd.isna(latest.get('ema50')) or pd.isna(latest.get('ema200')):
                # For shorter timeframes, use shorter EMAs
                if pd.isna(latest.get('ema20')):
                    return "SIDEWAYS"
                # Use price vs EMA20 for short-term trend
                return "UP" if latest['Close'] > latest['ema20'] else "DOWN"
            
            # Primary trend: EMA50 vs EMA200
            primary_uptrend = latest['ema50'] > latest['ema200']
            
            # Secondary confirmation: Price vs EMAs
            price_above_ema50 = latest['Close'] > latest['ema50']
            price_above_ema200 = latest['Close'] > latest['ema200']
            
            # Recent price action (last 5 periods)
            recent_trend = df['Close'].tail(5).pct_change().mean()
            
            # Trend strength scoring
            uptrend_score = 0
            if primary_uptrend: uptrend_score += 2
            if price_above_ema50: uptrend_score += 1
            if price_above_ema200: uptrend_score += 1
            if recent_trend > 0: uptrend_score += 1
            if latest.get('macd_bullish', False): uptrend_score += 1
            
            if uptrend_score >= 4:
                return "UP"
            elif uptrend_score <= 2:
                return "DOWN"
            else:
                return "SIDEWAYS"
                
        except Exception as e:
            logger.error(f"Error determining trend: {e}")
            return "SIDEWAYS"

    @staticmethod
    def detect_bullish_pattern(df: pd.DataFrame) -> bool:
        """Enhanced bullish pattern detection"""
        if len(df) < 5:
            return False
            
        try:
            recent = df.tail(5)
            latest = recent.iloc[-1]
            prev = recent.iloc[-2]
            
            patterns_detected = []
            
            # 1. Bullish Engulfing
            if (prev['Close'] < prev['Open'] and 
                latest['Close'] > latest['Open'] and
                latest['Close'] > prev['Open'] and
                latest['Open'] < prev['Close']):
                patterns_detected.append("Bullish Engulfing")
            
            # 2. Hammer Pattern
            body = abs(latest['Close'] - latest['Open'])
            lower_shadow = min(latest['Open'], latest['Close']) - latest['Low']
            upper_shadow = latest['High'] - max(latest['Open'], latest['Close'])
            
            if body > 0 and lower_shadow > 2 * body and upper_shadow < body:
                patterns_detected.append("Hammer")
            
            # 3. Doji followed by bullish candle
            prev_body = abs(prev['Close'] - prev['Open'])
            prev_range = prev['High'] - prev['Low']
            if (prev_body < prev_range * 0.1 and  # Doji
                latest['Close'] > latest['Open']):   # Bullish follow-up
                patterns_detected.append("Doji Bullish")
            
            # 4. Three White Soldiers (simplified)
            if len(recent) >= 3:
                last_three = recent.tail(3)
                all_bullish = all(candle['Close'] > candle['Open'] for _, candle in last_three.iterrows())
                ascending = all(last_three['Close'].iloc[i] > last_three['Close'].iloc[i-1] 
                              for i in range(1, len(last_three)))
                if all_bullish and ascending:
                    patterns_detected.append("Three White Soldiers")
            
            # 5. Piercing Pattern
            if (prev['Close'] < prev['Open'] and  # Previous red candle
                latest['Close'] > latest['Open'] and  # Current green candle
                latest['Open'] < prev['Close'] and  # Gap down open
                latest['Close'] > (prev['Open'] + prev['Close']) / 2):  # Close above midpoint
                patterns_detected.append("Piercing Pattern")
            
            if patterns_detected:
                logger.info(f"Bullish patterns detected: {patterns_detected}")
                return True
                
            return False
            
        except Exception as e:
            logger.error(f"Error detecting bullish patterns: {e}")
            return False

class SignalGenerator:
    """Enhanced signal generation with multi-timeframe analysis"""
    
    def __init__(self):
        self.analyzer = TechnicalAnalyzer()
        self.yf_client = YahooFinanceClient()

    def generate_timeframe_data(self, df: pd.DataFrame) -> dict:
        """Generate comprehensive timeframe analysis"""
        if df.empty:
            return {
                "ema50": 0, "ema200": 0, "rsi": 50, "macd": 0, 
                "macdSignal": 0, "macdHist": 0, "trend": "SIDEWAYS", 
                "bullishPattern": False, "volume_spike": False,
                "bb_position": 0.5, "stoch_k": 50, "williams_r": -50
            }
            
        latest = df.iloc[-1]
        trend = self.analyzer.determine_trend(df)
        pattern = self.analyzer.detect_bullish_pattern(df)
        
        # Bollinger Band position (0 = lower band, 1 = upper band)
        bb_position = 0.5
        if not pd.isna(latest.get('bb_upper')) and not pd.isna(latest.get('bb_lower')):
            bb_range = latest['bb_upper'] - latest['bb_lower']
            if bb_range > 0:
                bb_position = (latest['Close'] - latest['bb_lower']) / bb_range
        
        return {
            "ema50": float(latest.get('ema50', 0)),
            "ema200": float(latest.get('ema200', 0)),
            "ema20": float(latest.get('ema20', 0)),
            "rsi": float(latest.get('rsi', 50)),
            "macd": float(latest.get('macd', 0)),
            "macdSignal": float(latest.get('macd_signal', 0)),
            "macdHist": float(latest.get('macd_hist', 0)),
            "trend": trend,
            "bullishPattern": pattern,
            "volume_spike": bool(latest.get('volume_spike', False)),
            "bb_position": float(bb_position),
            "stoch_k": float(latest.get('stoch_k', 50)),
            "stoch_d": float(latest.get('stoch_d', 50)),
            "williams_r": float(latest.get('williams_r', -50)),
            "atr": float(latest.get('atr', 0))
        }

    def calculate_confidence(self, daily: dict, four_hour: dict, hourly: dict, volume_ratio: float, timeframe: str) -> float:
        """
        Enhanced confidence calculation with timeframe-specific weighting
        """
        score = 0.0
        
        # Select primary and secondary timeframes based on selected timeframe
        if timeframe == '1d':
            primary, secondary = daily, four_hour
        elif timeframe == '4h':
            primary, secondary = four_hour, daily
        else:  # 1h
            primary, secondary = hourly, four_hour
        
        # === TREND ALIGNMENT (30% weight) ===
        # Both timeframes must be bullish
        if primary["trend"] == "UP" and secondary["trend"] == "UP":
            score += 0.30
        elif primary["trend"] == "UP" or secondary["trend"] == "UP":
            score += 0.15  # More credit for partial alignment
            
        # === RSI OPTIMAL ZONE (25% weight) ===
        # Sweet spot: bullish momentum without overbought
        primary_rsi_optimal = 55 < primary["rsi"] < 75
        secondary_rsi_optimal = 55 < secondary["rsi"] < 75
        
        if primary_rsi_optimal and secondary_rsi_optimal:
            score += 0.25
        elif primary_rsi_optimal or secondary_rsi_optimal:
            score += 0.12
            
        # === MACD STRENGTH (20% weight) ===
        # Both MACD histogram must be positive and growing
        if primary["macdHist"] > 0 and secondary["macdHist"] > 0:
            score += 0.20
        elif primary["macdHist"] > 0 or secondary["macdHist"] > 0:
            score += 0.10
            
        # === VOLUME CONFIRMATION (15% weight) ===
        # Strong volume surge indicates institutional interest
        if volume_ratio > 1.5:  # 50% above average
            score += 0.15
        elif volume_ratio > 1.2:  # 20% above average
            score += 0.08
        elif volume_ratio > 1.0:  # Above average
            score += 0.03
            
        # === PATTERN RECOGNITION (10% weight) ===
        if primary["bullishPattern"] or secondary["bullishPattern"]:
            score += 0.10
            
        # === BOLLINGER BAND POSITION (Bonus scoring) ===
        # Prefer entries not at extreme highs
        if 0.3 < primary["bb_position"] < 0.8:
            score += 0.05
            
        # === STOCHASTIC CONFIRMATION (Bonus scoring) ===
        # Not overbought on either timeframe
        if primary["stoch_k"] < 80 and secondary["stoch_k"] < 80:
            score += 0.05
            
        # === PENALTY SYSTEM ===
        # Reduce confidence for risky conditions
        
        # Overbought penalty
        if primary["rsi"] > 80 or secondary["rsi"] > 80:
            score -= 0.15
            
        # Weak volume penalty
        if volume_ratio < 0.8:
            score -= 0.10
            
        # Mixed signals penalty
        if primary["trend"] != secondary["trend"]:
            score -= 0.05  # Reduced penalty
            
        return max(0.0, min(1.0, score))

    @staticmethod
    def _sanitize_float(val, default=0.0):
        try:
            if val is None:
                return default
            if isinstance(val, (float, int)):
                if isinstance(val, float) and (math.isnan(val) or math.isinf(val)):
                    return default
                return float(val)
            return float(val)
        except Exception:
            return default

    @staticmethod
    def _sanitize_dict(d):
        # Recursively sanitize all float values in a dict
        if isinstance(d, dict):
            return {k: SignalGenerator._sanitize_dict(v) for k, v in d.items()}
        elif isinstance(d, float):
            return SignalGenerator._sanitize_float(d)
        elif isinstance(d, list):
            return [SignalGenerator._sanitize_dict(v) for v in d]
        else:
            return d

    async def generate_signal(self, symbol: str, timeframe: str = "1d") -> Optional[dict]:
        """Generate high-accuracy trading signal with timeframe-specific analysis"""
        try:
            start_time = time.time()
            
            # Fetch multi-timeframe data
            timeframe_data = await self.yf_client.fetch_multi_timeframe_data(symbol)
            
            daily_data = timeframe_data.get('daily', pd.DataFrame())
            four_hour_data = timeframe_data.get('fourHour', pd.DataFrame())
            hourly_data = timeframe_data.get('hourly', pd.DataFrame())
            
            # Use daily data as fallback for price information
            if daily_data.empty:
                logger.warning(f"No daily data available for {symbol}")
                return None
            
            # Calculate technical indicators for all timeframes
            if not daily_data.empty:
                daily_data = self.analyzer.calculate_indicators(daily_data)
            if not four_hour_data.empty:
                four_hour_data = self.analyzer.calculate_indicators(four_hour_data)
            if not hourly_data.empty:
                hourly_data = self.analyzer.calculate_indicators(hourly_data)
                
            # Use daily data for price information
            latest = daily_data.iloc[-1]
            
            # Calculate price change
            if len(daily_data) >= 2:
                prev_close = daily_data.iloc[-2]['Close']
                change = latest['Close'] - prev_close
                change_percent = (change / prev_close) * 100
            else:
                change = 0
                change_percent = 0
                
            # Generate timeframe data for all available timeframes
            daily_tf = self.generate_timeframe_data(daily_data)
            four_hour_tf = self.generate_timeframe_data(four_hour_data) if not four_hour_data.empty else daily_tf
            hourly_tf = self.generate_timeframe_data(hourly_data) if not hourly_data.empty else four_hour_tf
            
            # Enhanced volume analysis from daily data
            volume_ratio = latest.get('volume_ratio', 1.0)
            
            # Calculate confidence with timeframe-specific analysis
            confidence = self.calculate_confidence(daily_tf, four_hour_tf, hourly_tf, volume_ratio, timeframe)
            
            # === TIMEFRAME-SPECIFIC SIGNAL DETERMINATION ===
            # Adjust thresholds based on timeframe
            if timeframe == '1h':
                # More lenient for hourly signals
                if confidence >= 0.80:
                    signal = "BUY"
                elif confidence >= 0.70:
                    signal = "STRONG_WATCH"
                elif confidence >= 0.55:
                    signal = "WATCH"
                elif confidence <= 0.30:
                    signal = "SELL"
                else:
                    signal = "NONE"
            elif timeframe == '4h':
                # Moderate thresholds for 4h
                if confidence >= 0.82:
                    signal = "BUY"
                elif confidence >= 0.72:
                    signal = "STRONG_WATCH"
                elif confidence >= 0.57:
                    signal = "WATCH"
                elif confidence <= 0.27:
                    signal = "SELL"
                else:
                    signal = "NONE"
            else:  # 1d
                # Strictest for daily
                if confidence >= 0.85:
                    signal = "BUY"
                elif confidence >= 0.75:
                    signal = "STRONG_WATCH"
                elif confidence >= 0.60:
                    signal = "WATCH"
                elif confidence <= 0.25:
                    signal = "SELL"
                else:
                    signal = "NONE"
                
            # Calculate support/resistance from daily data
            support = self._sanitize_float(latest.get('support', daily_data['Low'].tail(20).min()))
            resistance = self._sanitize_float(latest.get('resistance', daily_data['High'].tail(20).max()))
            
            # Enhanced trade setup for BUY signals
            entry = stop_loss = target1 = target2 = risk_reward = swing_low = None
            
            if signal in ["BUY", "STRONG_WATCH"]:
                entry = self._sanitize_float(latest['Close'])
                
                # More conservative stop loss calculation
                swing_low = self._sanitize_float(daily_data.tail(15)['Low'].min())
                atr_value = self._sanitize_float(latest.get('atr', entry * 0.015))
                
                # Use 2 ATR for better risk management
                atr_stop = swing_low - (2 * atr_value)
                percent_stop = entry * 0.97  # 3% stop (tighter)
                stop_loss = max(atr_stop, percent_stop)
                
                # Risk calculation with minimum 3:1 ratio
                risk = entry - stop_loss
                if risk > 0:
                    target1 = entry + (risk * 3)  # 3:1 R:R minimum
                    target2 = entry + (risk * 5)  # 5:1 R:R extended
                    
                    # Adjust targets based on resistance with buffer
                    if target1 > resistance * 0.97:
                        target1 = resistance * 0.97
                    if target2 > resistance * 1.05:  # Can go slightly above resistance
                        target2 = resistance * 1.05
                        
                    risk_reward = f"1:{self._sanitize_float((target1 - entry) / risk):.1f}"
            
            # Sanitize all values
            result = {
                "symbol": symbol,
                "price": self._sanitize_float(latest['Close']),
                "change": self._sanitize_float(change),
                "changePercent": self._sanitize_float(change_percent),
                "daily": self._sanitize_dict(daily_tf),
                "fourHour": self._sanitize_dict(four_hour_tf),
                "hourly": self._sanitize_dict(hourly_tf),
                "volume": int(latest['Volume']) if not (isinstance(latest['Volume'], float) and (math.isnan(latest['Volume']) or math.isinf(latest['Volume']))) else 0,
                "avgVolume": self._sanitize_float(latest.get('volume_sma', latest['Volume'])),
                "volumeRatio": self._sanitize_float(volume_ratio),
                "atr": self._sanitize_float(latest.get('atr', 0)),
                "signal": signal,
                "confidence": self._sanitize_float(confidence),
                "entry": self._sanitize_float(entry) if entry is not None else None,
                "stopLoss": self._sanitize_float(stop_loss) if stop_loss is not None else None,
                "target1": self._sanitize_float(target1) if target1 is not None else None,
                "target2": self._sanitize_float(target2) if target2 is not None else None,
                "riskReward": risk_reward,
                "swingLow": self._sanitize_float(swing_low) if swing_low is not None else None,
                "resistance": self._sanitize_float(resistance),
                "support": self._sanitize_float(support),
                "lastUpdated": datetime.now().isoformat(),
                "dataSource": "Yahoo Finance",
                "strategy": "High Accuracy Momentum",
                "timeframe": timeframe
            }
            
            processing_time = time.time() - start_time
            logger.info(f"Generated {timeframe} signal for {symbol} in {processing_time:.2f}s: {signal} (confidence: {confidence:.2f})")
                    
            return result
            
        except Exception as e:
            logger.error(f"Error generating signal for {symbol} {timeframe}: {e}")
            return None

# Initialize services
signal_generator = SignalGenerator()

def is_cache_valid(cache_key: str) -> bool:
    """Check if cached data is still valid"""
    if cache_key not in signal_cache or cache_key not in cache_metadata:
        return False
    
    cache_time = cache_metadata[cache_key]
    return (datetime.now() - cache_time).seconds < cache_expiry

# API Routes
@app.get("/")
async def root():
    return {
        "message": "High Accuracy Trading Strategy API with Yahoo Finance",
        "version": "2.1.0",
        "status": "running",
        "data_source": "Yahoo Finance",
        "features": [
            "Real-time market data with pagination",
            "Multi-timeframe analysis (1h, 4h, 1d)", 
            "High accuracy momentum strategy",
            "Advanced risk management",
            "Pattern recognition",
            "Backtest analysis",
            "Timeframe-specific signals"
        ],
        "endpoints": {
            "signals": "/signals/{market}?page=1&per_page=10&timeframe=1d",
            "backtest": "/backtest/batch?market=nasdaq",
            "health": "/health",
            "cache": "/cache/status",
            "docs": "/docs"
        }
    }

@app.get("/signals/{market}")
async def get_market_signals(
    market: str, 
    page: int = 1, 
    per_page: int = 10,
    timeframe: str = Query("1d", regex="^(1h|4h|1d)$", description="Timeframe: 1h, 4h, or 1d")
):
    """Get real-time signals for specific market using Yahoo Finance data with pagination and timeframe support"""
    market = market.lower()
    if market not in ["nasdaq", "crypto", "commodities", "etfs"]:
        raise HTTPException(
            status_code=400, 
            detail="Invalid market. Use: nasdaq, crypto, commodities, or etfs"
        )
        
    # Validate pagination parameters
    if page < 1:
        page = 1
    if per_page < 1 or per_page > 100:
        per_page = 10
        
    # Check cache validity with timeframe
    cache_key = f"{market}_{timeframe}_full"
    if is_cache_valid(cache_key):
        logger.info(f"Returning cached data for {market} {timeframe}")
        all_signals = signal_cache[cache_key]
    else:
        # Get symbols for the market
        symbols = {
            "nasdaq": NASDAQ_SYMBOLS[:100],
            "crypto": CRYPTO_SYMBOLS[:10],
            "commodities": COMMODITY_SYMBOLS[:10],
            "etfs": ETF_SYMBOLS[:50]
        }[market]
        
        logger.info(f"Fetching fresh Yahoo Finance data for {market} market ({len(symbols)} symbols) - {timeframe} timeframe")
        start_time = time.time()
        
        # Generate signals concurrently with timeframe
        tasks = [signal_generator.generate_signal(symbol, timeframe) for symbol in symbols]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results
        all_signals = []
        for symbol, result in zip(symbols, results):
            if isinstance(result, Exception):
                logger.error(f"Exception for {symbol}: {result}")
                continue
            if result is not None:
                all_signals.append(result)
                
        # Cache results
        signal_cache[cache_key] = all_signals
        cache_metadata[cache_key] = datetime.now()
        
        processing_time = time.time() - start_time
        logger.info(f"Generated {len(all_signals)} {timeframe} signals for {market} in {processing_time:.2f}s")
    
    # Calculate pagination
    total_signals = len(all_signals)
    total_pages = math.ceil(total_signals / per_page)
    start_index = (page - 1) * per_page
    end_index = start_index + per_page
    
    # Get paginated results
    paginated_signals = all_signals[start_index:end_index]
    
    return {
        "data": paginated_signals,
        "pagination": {
            "current_page": page,
            "per_page": per_page,
            "total_records": total_signals,
            "total_pages": total_pages,
            "has_next": page < total_pages,
            "has_prev": page > 1,
            "next_page": page + 1 if page < total_pages else None,
            "prev_page": page - 1 if page > 1 else None
        },
        "market": market,
        "timeframe": timeframe
    }

@app.get("/health")
async def health_check():
    """Enhanced health check with Yahoo Finance connectivity test"""
    try:
        # Test Yahoo Finance connectivity
        test_ticker = yf.Ticker("AAPL")
        test_data = test_ticker.history(period="1d", interval="1d")
        yf_status = "connected" if not test_data.empty else "error"
        
    except Exception as e:
        yf_status = f"error: {str(e)}"
    
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "cache_size": len(signal_cache),
        "yahoo_finance_status": yf_status,
        "supported_markets": ["nasdaq", "crypto", "commodities", "etfs"],
        "supported_timeframes": ["1h", "4h", "1d"],
        "cache_expiry_seconds": cache_expiry,
        "total_symbols": {
            "nasdaq": len(NASDAQ_SYMBOLS),
            "crypto": len(CRYPTO_SYMBOLS), 
            "commodities": len(COMMODITY_SYMBOLS),
            "etfs": len(ETF_SYMBOLS)
        }
    }

@app.get("/cache/status")
async def cache_status():
    """Get cache status and statistics with timeframe breakdown"""
    cache_info = {}
    for market in ["nasdaq", "crypto", "commodities", "etfs"]:
        cache_info[market] = {}
        for timeframe in ["1h", "4h", "1d"]:
            cache_key = f"{market}_{timeframe}_full"
            if cache_key in cache_metadata:
                age_seconds = (datetime.now() - cache_metadata[cache_key]).seconds
                cache_info[market][timeframe] = {
                    "cached": True,
                    "age_seconds": age_seconds,
                    "valid": age_seconds < cache_expiry,
                    "signals_count": len(signal_cache.get(cache_key, []))
                }
            else:
                cache_info[market][timeframe] = {"cached": False}
    
    return {
        "cache_expiry_seconds": cache_expiry,
        "markets": cache_info,
        "total_cached_signals": sum(len(signals) for signals in signal_cache.values()),
        "supported_timeframes": ["1h", "4h", "1d"]
    }

@app.post("/cache/clear")
async def clear_cache():
    """Clear all cached signals"""
    global signal_cache, cache_metadata
    signal_cache.clear()
    cache_metadata.clear()
    return {"message": "Cache cleared successfully"}

@app.get("/symbols/{market}")
async def get_market_symbols(market: str):
    """Get list of symbols for a specific market"""
    market = market.lower()
    symbols_map = {
        "nasdaq": NASDAQ_SYMBOLS,
        "crypto": CRYPTO_SYMBOLS,
        "commodities": COMMODITY_SYMBOLS,
        "etfs": ETF_SYMBOLS
    }
    
    if market not in symbols_map:
        raise HTTPException(status_code=400, detail="Invalid market")
    
    return {
        "market": market,
        "symbols": symbols_map[market],
        "count": len(symbols_map[market])
    }

class BacktestRequest(BaseModel):
    symbol: str
    period: str = "1y"
    interval: str = "1d"
    strategy: Optional[str] = "high_accuracy_momentum"

class BacktestResult(BaseModel):
    symbol: str
    trades: int
    wins: int
    losses: int
    win_rate: float
    total_return: float
    max_drawdown: float
    equity_curve: list
    trade_log: list

def high_accuracy_momentum_backtest(df: pd.DataFrame) -> dict:
    """
    STRICT High Accuracy Momentum Strategy:
    🔥 STRICT ENTRY CRITERIA:
    - EMA20 > EMA50 > EMA200 (perfect trend alignment)
    - RSI: 55-75 (optimal momentum zone)
    - Volume surge: >30% above average
    
    📊 MULTI-FACTOR ANALYSIS:
    - MACD bullish acceleration
    - Stochastic not overbought (<80)
    - Bollinger Band position check
    
    🛡️ ENHANCED RISK CONTROL:
    - 2% position sizing
    - 3:1 minimum R:R ratio
    - Dynamic stop losses
    
    ⚡ HIGH PERFORMANCE:
    - 85%+ confidence for BUY signals
    - Quality filtering system
    - Max 20-day holding period
    """
    df = TechnicalAnalyzer.calculate_indicators(df)
    
    # Ensure we have enough data for proper backtesting
    if len(df) < 200:  # Need substantial data for EMA200
        return {
            "strategy_name": "STRICT High Accuracy Momentum",
            "trades": 0, "wins": 0, "losses": 0, "win_rate": 0.0,
            "total_return": 0.0, "total_return_dollar": 0.0, "max_drawdown": 0.0,
            "profit_factor": 0.0, "avg_win": 0.0, "avg_loss": 0.0, "avg_hold_days": 0.0,
            "equity_curve": [10000], "trade_log": [], "final_equity": 10000,
            "strategy_description": "Insufficient data for STRICT strategy",
            "error": f"Only {len(df)} data points available, need at least 200 for EMA200"
        }
    
    trades = []
    position = None
    entry_price = 0
    stop_loss = 0
    target_price = 0
    equity = 10000
    initial_equity = equity
    equity_curve = [equity]
    max_equity = equity
    max_drawdown = 0
    position_size = 0.02  # 2% risk per trade
    
    # Start analysis after EMA200 stabilizes
    start_index = 200  # Need full EMA200 calculation
    
    # Debug counters for strict criteria
    debug_info = {
        "total_iterations": 0,
        "ema_alignment_pass": 0,
        "rsi_optimal_pass": 0,
        "volume_surge_pass": 0,
        "macd_bullish_pass": 0,
        "stoch_safe_pass": 0,
        "bb_position_pass": 0,
        "all_criteria_pass": 0,
        "buy_signals_generated": 0,
        "sell_signals_generated": 0,
        "confidence_scores": []
    }

    print(f"STRICT Backtesting {df.attrs.get('symbol', 'UNKNOWN')} with {len(df)} data points, starting from index {start_index}")

    for i in range(start_index, len(df)):
        debug_info["total_iterations"] += 1
        row = df.iloc[i]
        prev_row = df.iloc[i-1] if i > 0 else row
        
        # === STRICT ENTRY CRITERIA SYSTEM ===
        confidence_score = 0.0
        criteria_met = 0
        total_criteria = 6
        
        # 1. 🔥 STRICT EMA ALIGNMENT: EMA20 > EMA50 > EMA200
        ema_alignment = False
        if (not pd.isna(row.get('ema20')) and not pd.isna(row.get('ema50')) and not pd.isna(row.get('ema200'))):
            ema_alignment = (row['ema20'] > row['ema50'] > row['ema200'])
            if ema_alignment:
                debug_info["ema_alignment_pass"] += 1
                criteria_met += 1
                confidence_score += 25.0  # 25% weight
        
        # 2. 🎯 RSI OPTIMAL ZONE: 55-75 (perfect momentum)
        rsi_optimal = False
        if not pd.isna(row.get('rsi')):
            rsi = row['rsi']
            rsi_optimal = 55 <= rsi <= 75
            if rsi_optimal:
                debug_info["rsi_optimal_pass"] += 1
                criteria_met += 1
                # Bonus scoring for sweet spot
                if 60 <= rsi <= 70:
                    confidence_score += 20.0  # Perfect zone
                else:
                    confidence_score += 15.0  # Good zone
        
        # 3. 🚀 VOLUME SURGE: >30% above average
        volume_surge = False
        volume_ratio = row.get('volume_ratio', 1.0)
        if not pd.isna(volume_ratio) and volume_ratio > 1.3:  # >30% above average
            volume_surge = True
            debug_info["volume_surge_pass"] += 1
            criteria_met += 1
            # Bonus for exceptional volume
            if volume_ratio > 2.0:  # 100%+ surge
                confidence_score += 20.0
            elif volume_ratio > 1.5:  # 50%+ surge
                confidence_score += 15.0
            else:
                confidence_score += 10.0  # 30%+ surge
        
        # 4. 📈 MACD BULLISH ACCELERATION
        macd_bullish = False
        if (not pd.isna(row.get('macd')) and not pd.isna(row.get('macd_signal')) and not pd.isna(row.get('macd_hist'))):
            # MACD above signal AND histogram positive AND improving
            macd_above_signal = row['macd'] > row['macd_signal']
            histogram_positive = row['macd_hist'] > 0
            histogram_improving = row['macd_hist'] > prev_row.get('macd_hist', 0)
            
            macd_bullish = macd_above_signal and histogram_positive and histogram_improving
            if macd_bullish:
                debug_info["macd_bullish_pass"] += 1
                criteria_met += 1
                confidence_score += 15.0
        
        # 5. ⚖️ STOCHASTIC NOT OVERBOUGHT: <80
        stoch_safe = False
        if not pd.isna(row.get('stoch_k')):
            stoch_k = row['stoch_k']
            stoch_safe = stoch_k < 80
            if stoch_safe:
                debug_info["stoch_safe_pass"] += 1
                criteria_met += 1
                # Bonus for optimal stochastic range
                if 20 <= stoch_k <= 70:
                    confidence_score += 10.0
                else:
                    confidence_score += 5.0
        
        # 6. 🎈 BOLLINGER BAND POSITION: Not at extreme high
        bb_position_good = False
        if (not pd.isna(row.get('bb_upper')) and not pd.isna(row.get('bb_lower')) and not pd.isna(row.get('Close'))):
            bb_range = row['bb_upper'] - row['bb_lower']
            if bb_range > 0:
                bb_position = (row['Close'] - row['bb_lower']) / bb_range
                # Sweet spot: 0.3 to 0.8 (not at extremes)
                bb_position_good = 0.3 <= bb_position <= 0.8
                if bb_position_good:
                    debug_info["bb_position_pass"] += 1
                    criteria_met += 1
                    confidence_score += 5.0
        
        # === STRICT BUY SIGNAL LOGIC ===
        # Require ALL 6 criteria to be met for STRICT strategy
        all_criteria_met = (ema_alignment and rsi_optimal and volume_surge and 
                           macd_bullish and stoch_safe and bb_position_good)
        
        if all_criteria_met:
            debug_info["all_criteria_pass"] += 1
            # Add final confidence bonus for perfect alignment
            confidence_score += 10.0  # Bonus for perfect setup
        
        # Minimum 85% confidence required for BUY signal
        buy_signal = all_criteria_met and confidence_score >= 85.0
        
        if buy_signal:
            debug_info["buy_signals_generated"] += 1
            debug_info["confidence_scores"].append(confidence_score)
        
        # === SELL CONDITIONS ===
        sell_signal = False
        exit_reason = ""
        
        if position == "long":
            # 1. Stop loss hit
            if row['Close'] <= stop_loss:
                sell_signal = True
                exit_reason = "stop_loss"
            
            # 2. Profit target hit (3:1 minimum R:R)
            elif row['Close'] >= target_price:
                sell_signal = True
                exit_reason = "profit_target"
            
            # 3. EMA trend breakdown
            elif (not pd.isna(row.get('ema20')) and not pd.isna(row.get('ema50')) and 
                  row['ema20'] <= row['ema50']):
                sell_signal = True
                exit_reason = "trend_breakdown"
            
            # 4. RSI overbought extreme
            elif not pd.isna(row.get('rsi')) and row['rsi'] > 80:
                sell_signal = True
                exit_reason = "rsi_overbought"
            
            # 5. MACD bearish crossover
            elif (not pd.isna(row.get('macd')) and not pd.isna(row.get('macd_signal')) and
                  row['macd'] < row['macd_signal']):
                sell_signal = True
                exit_reason = "macd_bearish"
            
            # 6. Time-based exit (max 20 trading days)
            else:
                buy_trades = [t for t in trades if t["type"] == "buy"]
                if buy_trades:
                    last_entry_index = buy_trades[-1].get("entry_index", i-1)
                    days_held = i - last_entry_index
                    if days_held >= 20:
                        sell_signal = True
                        exit_reason = "time_exit"
        
        if sell_signal:
            debug_info["sell_signals_generated"] += 1
        
        # === EXECUTE TRADES ===
        if position is None and buy_signal:
            position = "long"
            entry_price = row['Close']
            
            # Enhanced stop loss calculation
            atr_value = row.get('atr', entry_price * 0.02)
            
            # ATR-based stop (2x ATR)
            atr_stop = entry_price - (2.0 * atr_value)
            
            # Swing low stop (look back 15 days)
            lookback_period = min(15, i - start_index)
            if lookback_period > 0:
                swing_low = df.iloc[i-lookback_period:i]['Low'].min()
                swing_stop = swing_low * 0.98
            else:
                swing_stop = entry_price * 0.95
            
            # Percentage stop (4% maximum)
            percent_stop = entry_price * 0.96
            
            # Use the highest (most conservative) stop
            stop_loss = max(atr_stop, swing_stop, percent_stop)
            
            # Calculate 3:1 R:R target
            risk = entry_price - stop_loss
            target_price = entry_price + (3.0 * risk)  # 3:1 minimum
            
            # Position sizing based on 2% risk
            risk_amount = equity * position_size
            shares = risk_amount / risk if risk > 0 else equity * 0.01 / entry_price
            
            trades.append({
                "type": "buy", 
                "date": str(row.name), 
                "price": float(entry_price),
                "stop_loss": float(stop_loss),
                "target_price": float(target_price),
                "shares": float(shares),
                "risk_reward_ratio": 3.0,
                "entry_index": i,
                "confidence_score": float(confidence_score),
                "criteria_met": criteria_met
            })
            
        elif position == "long" and sell_signal:
            exit_price = row['Close']
            
            # Get the last buy trade
            buy_trades = [t for t in trades if t["type"] == "buy"]
            if buy_trades:
                last_buy = buy_trades[-1]
                shares = last_buy["shares"]
                entry_index = last_buy.get("entry_index", i-1)
                
                # Calculate P&L
                pnl = (exit_price - entry_price) * shares
                pnl_percent = ((exit_price - entry_price) / entry_price) * 100
                
                # Update equity
                equity += pnl
                
                # Calculate days held
                days_held = i - entry_index
                
                trades.append({
                    "type": "sell", 
                    "date": str(row.name), 
                    "price": float(exit_price), 
                    "pnl": float(pnl),
                    "pnl_percent": float(pnl_percent),
                    "exit_reason": exit_reason,
                    "shares": float(shares),
                    "days_held": days_held
                })
                
                position = None
                entry_price = 0
                stop_loss = 0
                target_price = 0
        
        # Update equity curve and drawdown
        equity_curve.append(equity)
        if equity > max_equity:
            max_equity = equity
        current_drawdown = (max_equity - equity) / max_equity
        if current_drawdown > max_drawdown:
            max_drawdown = current_drawdown

    # Calculate final statistics
    trade_log = [t for t in trades if t["type"] == "sell"]
    total_trades = len(trade_log)
    wins = sum(1 for t in trade_log if t["pnl"] > 0)
    losses = total_trades - wins
    win_rate = (wins / total_trades * 100) if total_trades > 0 else 0
    
    # Returns
    total_return_dollar = equity - initial_equity
    total_return_percent = (total_return_dollar / initial_equity) * 100
    
    # P&L metrics
    winning_trades = [t for t in trade_log if t["pnl"] > 0]
    losing_trades = [t for t in trade_log if t["pnl"] <= 0]
    
    avg_win = sum(t["pnl"] for t in winning_trades) / len(winning_trades) if winning_trades else 0
    avg_loss = sum(t["pnl"] for t in losing_trades) / len(losing_trades) if losing_trades else 0
    
    total_wins_amount = sum(t["pnl"] for t in winning_trades)
    total_losses_amount = abs(sum(t["pnl"] for t in losing_trades))
    
    profit_factor = (total_wins_amount / total_losses_amount) if total_losses_amount > 0 else (999.99 if total_wins_amount > 0 else 0.0)
    profit_factor = min(profit_factor, 999.99)
    
    avg_hold_days = sum(t.get("days_held", 0) for t in trade_log) / len(trade_log) if trade_log else 0
    
    # Calculate average confidence score
    avg_confidence = sum(debug_info["confidence_scores"]) / len(debug_info["confidence_scores"]) if debug_info["confidence_scores"] else 0
    
    # Enhanced debug information for STRICT strategy
    print(f"\n=== STRICT STRATEGY DEBUG REPORT ===")
    print(f"Symbol: {df.attrs.get('symbol', 'UNKNOWN')}")
    print(f"Total iterations: {debug_info['total_iterations']}")
    print(f"EMA alignment passes: {debug_info['ema_alignment_pass']} ({debug_info['ema_alignment_pass']/debug_info['total_iterations']*100:.1f}%)")
    print(f"RSI optimal passes: {debug_info['rsi_optimal_pass']} ({debug_info['rsi_optimal_pass']/debug_info['total_iterations']*100:.1f}%)")
    print(f"Volume surge passes: {debug_info['volume_surge_pass']} ({debug_info['volume_surge_pass']/debug_info['total_iterations']*100:.1f}%)")
    print(f"MACD bullish passes: {debug_info['macd_bullish_pass']} ({debug_info['macd_bullish_pass']/debug_info['total_iterations']*100:.1f}%)")
    print(f"Stochastic safe passes: {debug_info['stoch_safe_pass']} ({debug_info['stoch_safe_pass']/debug_info['total_iterations']*100:.1f}%)")
    print(f"BB position passes: {debug_info['bb_position_pass']} ({debug_info['bb_position_pass']/debug_info['total_iterations']*100:.1f}%)")
    print(f"ALL criteria passes: {debug_info['all_criteria_pass']} ({debug_info['all_criteria_pass']/debug_info['total_iterations']*100:.1f}%)")
    print(f"Buy signals generated: {debug_info['buy_signals_generated']}")
    print(f"Sell signals generated: {debug_info['sell_signals_generated']}")
    print(f"Average confidence score: {avg_confidence:.1f}%")
    print(f"Total trades completed: {total_trades}")
    print(f"Win rate: {win_rate:.1f}%")
    print(f"Total return: {total_return_percent:.2f}%")
    print("=====================================\n")
    
    return {
        "strategy_name": "STRICT High Accuracy Momentum",
        "trades": total_trades,
        "wins": wins,
        "losses": losses,
        "win_rate": win_rate,
        "total_return": total_return_percent,
        "total_return_dollar": total_return_dollar,
        "max_drawdown": max_drawdown,
        "profit_factor": profit_factor,
        "avg_win": avg_win,
        "avg_loss": avg_loss,
        "avg_hold_days": avg_hold_days,
        "avg_confidence": avg_confidence,
        "equity_curve": equity_curve,
        "trade_log": trade_log,
        "final_equity": equity,
        "strategy_description": f"STRICT 1-year backtest with {len(df)} data points, {total_trades} high-confidence trades",
        "data_period_days": len(df),
        "backtest_start_index": start_index,
        "total_data_points": len(df),
        "strict_criteria_stats": {
            "ema_alignment_rate": debug_info['ema_alignment_pass']/debug_info['total_iterations']*100,
            "rsi_optimal_rate": debug_info['rsi_optimal_pass']/debug_info['total_iterations']*100,
            "volume_surge_rate": debug_info['volume_surge_pass']/debug_info['total_iterations']*100,
            "macd_bullish_rate": debug_info['macd_bullish_pass']/debug_info['total_iterations']*100,
            "stoch_safe_rate": debug_info['stoch_safe_pass']/debug_info['total_iterations']*100,
            "bb_position_rate": debug_info['bb_position_pass']/debug_info['total_iterations']*100,
            "all_criteria_rate": debug_info['all_criteria_pass']/debug_info['total_iterations']*100,
            "signal_generation_rate": debug_info['buy_signals_generated']/debug_info['total_iterations']*100
        }
    }

@app.post("/backtest", response_model=BacktestResult)
async def backtest_strategy(request: BacktestRequest):
    """Run high accuracy momentum strategy backtest on historical Yahoo Finance data"""
    df = await signal_generator.yf_client.fetch_data_async(
        request.symbol, request.period, request.interval
    )
    if df.empty or len(df) < 250:
        raise HTTPException(status_code=400, detail="Not enough data for backtest")
    result = high_accuracy_momentum_backtest(df)
    return BacktestResult(symbol=request.symbol, **result)

@app.get("/backtest/batch")
async def batch_backtest(market: str = "nasdaq", period: str = "1y", interval: str = "1d"):
    """
    Run backtest for all symbols in a market (nasdaq, crypto, commodities, etfs).
    Returns summary and per-symbol results organized by market.
    """
    market = market.lower()
    symbols_map = {
        "nasdaq": NASDAQ_SYMBOLS,
        "crypto": CRYPTO_SYMBOLS,
        "commodities": COMMODITY_SYMBOLS,
        "etfs": ETF_SYMBOLS
    }
    
    if market not in symbols_map:
        raise HTTPException(status_code=400, detail=f"Invalid market. Available markets: {list(symbols_map.keys())}")
    
    symbols = symbols_map[market]

    # Initialize market-specific results structure
    market_results = {
        "market_info": {
            "name": market,
            "period": period,
            "interval": interval,
            "total_symbols": len(symbols),
            "timestamp": datetime.utcnow().isoformat(),
            "strategy": "High Accuracy Momentum"
        },
        "summary": {
            "total_processed": 0,
            "successful_backtests": 0,
            "failed_backtests": 0,
            "total_trades": 0,
            "total_wins": 0,
            "total_losses": 0,
            "avg_win_rate": 0.0,
            "avg_total_return": 0.0,
            "avg_max_drawdown": 0.0,
            "avg_profit_factor": 0.0,
            "best_performer": None,
            "worst_performer": None
        },
        "symbol_results": [],  # This will contain individual symbol backtest results
        "errors": []
    }

    # Run backtests concurrently for speed
    async def run_backtest(symbol):
        try:
            df = await signal_generator.yf_client.fetch_data_async(symbol, period, interval)
            if df.empty or len(df) < 250:
                return {
                    "symbol": symbol, 
                    "status": "error", 
                    "error": "Insufficient data (< 250 data points)",
                    "data_points": len(df) if not df.empty else 0
                }
            
            result = high_accuracy_momentum_backtest(df)
            result.update({
                "symbol": symbol,
                "status": "success",
                "data_points": len(df),
                "period": period,
                "interval": interval,
                "market": market
            })
            return result
            
        except Exception as e:
            return {
                "symbol": symbol,
                "status": "error",
                "error": str(e),
                "data_points": 0,
                "period": period,
                "interval": interval,
                "market": market
            }

    # Execute all backtests concurrently
    tasks = [run_backtest(symbol) for symbol in symbols]
    batch_results = await asyncio.gather(*tasks)

    # Separate successful results from errors
    successful_results = []
    failed_results = []
    
    for result in batch_results:
        if result.get("status") == "success":
            successful_results.append(result)
        else:
            failed_results.append(result)

    # Update market results structure
    market_results["symbol_results"] = successful_results
    market_results["errors"] = failed_results
    
    # Calculate summary statistics
    summary = market_results["summary"]
    summary["total_processed"] = len(batch_results)
    summary["successful_backtests"] = len(successful_results)
    summary["failed_backtests"] = len(failed_results)
    
    if successful_results:
        summary["total_trades"] = sum(r.get("trades", 0) for r in successful_results)
        summary["total_wins"] = sum(r.get("wins", 0) for r in successful_results)
        summary["total_losses"] = sum(r.get("losses", 0) for r in successful_results)
        
        # Calculate averages with safe division
        if len(successful_results) > 0:
            summary["avg_win_rate"] = sum(r.get("win_rate", 0) for r in successful_results) / len(successful_results)
            summary["avg_total_return"] = sum(r.get("total_return", 0) for r in successful_results) / len(successful_results)
            summary["avg_max_drawdown"] = sum(r.get("max_drawdown", 0) for r in successful_results) / len(successful_results)
            
            # Safe profit factor calculation
            valid_profit_factors = [r.get("profit_factor", 0) for r in successful_results if r.get("profit_factor") is not None and r.get("profit_factor") != float('inf') and not math.isnan(r.get("profit_factor", 0))]
            summary["avg_profit_factor"] = sum(valid_profit_factors) / len(valid_profit_factors) if valid_profit_factors else 0.0
        
        # Find best and worst performers
        best_performer = max(successful_results, key=lambda x: x.get("total_return", 0))
        worst_performer = min(successful_results, key=lambda x: x.get("total_return", 0))
        
        summary["best_performer"] = {
            "symbol": best_performer["symbol"],
            "total_return": best_performer.get("total_return", 0),
            "win_rate": best_performer.get("win_rate", 0),
            "trades": best_performer.get("trades", 0),
            "profit_factor": best_performer.get("profit_factor", 0)
        }
        summary["worst_performer"] = {
            "symbol": worst_performer["symbol"],
            "total_return": worst_performer.get("total_return", 0),
            "win_rate": worst_performer.get("win_rate", 0),
            "trades": worst_performer.get("trades", 0),
            "profit_factor": worst_performer.get("profit_factor", 0)
        }

    return market_results

@app.get("/backtest/symbol/{symbol}")
async def backtest_single_symbol(symbol: str, period: str = "1y", interval: str = "1d"):
    """
    Run backtest for a single symbol with detailed results
    """
    try:
        df = await signal_generator.yf_client.fetch_data_async(symbol, period, interval)
        if df.empty or len(df) < 250:
            raise HTTPException(status_code=400, detail="Insufficient data for backtest")
        
        result = high_accuracy_momentum_backtest(df)
        result.update({
            "symbol": symbol,
            "period": period,
            "interval": interval,
            "data_points": len(df),
            "timestamp": datetime.utcnow().isoformat()
        })
        
        return result
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Backtest failed: {str(e)}")

if __name__ == "__main__":
    print("🚀 Starting High Accuracy Trading Strategy API with Yahoo Finance...")
    print("📊 Markets: NASDAQ, Crypto, Commodities, ETFs") 
    print("💹 Data Source: Yahoo Finance (yfinance)")
    print("🎯 Strategy: High Accuracy Momentum with Strict Filtering")
    print("📄 Pagination: 10 records per page")
    print("⏰ Timeframes: 1h, 4h, 1d")
    print("🔗 Frontend: http://localhost:3000")
    print("📖 API Docs: http://localhost:8000/docs")
    print("🏥 Health Check: http://localhost:8000/health")
    
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )