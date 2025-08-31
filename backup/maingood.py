from fastapi import FastAPI, HTTPException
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
    description="Advanced Trading Strategy Dashboard with Real-time Yahoo Finance Data",
    version="2.0.0"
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
# NASDAQ 100 symbols (full list)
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

# Enhanced cache with TTL
signal_cache = {}
cache_metadata = {}
cache_expiry = 300  # 5 minutes

class YahooFinanceClient:
    """Enhanced Yahoo Finance data client with robust error handling"""
    
    def __init__(self):
        self.executor = ThreadPoolExecutor(max_workers=10)
        self.retry_attempts = 3
        self.timeout = 30
    
    async def fetch_data_async(self, symbol: str, period: str = "6mo", interval: str = "1d") -> pd.DataFrame:
        """Asynchronously fetch data from Yahoo Finance"""
        loop = asyncio.get_event_loop()
        
        for attempt in range(self.retry_attempts):
            try:
                logger.info(f"Fetching {symbol} data (attempt {attempt + 1})")
                
                # Run yfinance in thread pool to avoid blocking
                df = await loop.run_in_executor(
                    self.executor, 
                    self._fetch_data_sync, 
                    symbol, period, interval
                )
                
                if not df.empty:
                    logger.info(f"Successfully fetched {len(df)} rows for {symbol}")
                    return df
                else:
                    logger.warning(f"Empty dataset for {symbol}")
                    
            except Exception as e:
                logger.error(f"Attempt {attempt + 1} failed for {symbol}: {e}")
                if attempt < self.retry_attempts - 1:
                    await asyncio.sleep(1)  # Wait before retry
                continue
                
        logger.error(f"All attempts failed for {symbol}")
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
                #timeout=self.timeout
            )
            
            if df.empty:
                logger.warning(f"No data returned for {symbol}")
                return pd.DataFrame()
            
            # Validate required columns
            required_columns = ['Open', 'High', 'Low', 'Close', 'Volume']
            if not all(col in df.columns for col in required_columns):
                logger.error(f"Missing required columns for {symbol}")
                return pd.DataFrame()
            
            # Clean data
            df = df.dropna()
            
            # Add metadata
            df.attrs['symbol'] = symbol
            df.attrs['last_updated'] = datetime.now()
            
            return df
            
        except Exception as e:
            logger.error(f"Yahoo Finance error for {symbol}: {e}")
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
            
            logger.info(f"Calculated technical indicators for {df.attrs.get('symbol', 'unknown')}")
            return df
            
        except Exception as e:
            logger.error(f"Error calculating indicators: {e}")
            return df

    @staticmethod
    def determine_trend(df: pd.DataFrame) -> str:
        """Determine trend direction with multiple confirmations"""
        if df.empty or len(df) < 200:
            return "SIDEWAYS"
            
        try:
            latest = df.iloc[-1]
            
            # Check if EMAs are available
            if pd.isna(latest.get('ema50')) or pd.isna(latest.get('ema200')):
                return "SIDEWAYS"
            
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
    """Enhanced signal generation with comprehensive analysis"""
    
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

    def calculate_confidence(self, daily: dict, four_hour: dict, volume_ratio: float) -> float:
        """Enhanced confidence calculation with multiple factors"""
        score = 0.0
        
        # Trend alignment (25%)
        if daily["trend"] == "UP":
            score += 0.125
        if four_hour["trend"] == "UP":
            score += 0.125
            
        # RSI conditions (20%)
        if 50 < daily["rsi"] < 70:  # Bullish but not overbought
            score += 0.1
        if 50 < four_hour["rsi"] < 70:
            score += 0.1
            
        # MACD conditions (20%)
        if daily["macdHist"] > 0:
            score += 0.1
        if four_hour["macdHist"] > 0:
            score += 0.1
            
        # Volume confirmation (15%)
        if volume_ratio > 1.2:
            score += 0.15
            
        # Pattern recognition (10%)
        if four_hour["bullishPattern"]:
            score += 0.1
            
        # Bollinger Bands position (5%)
        if 0.2 < four_hour["bb_position"] < 0.8:  # Not at extremes
            score += 0.05
            
        # Stochastic confirmation (5%)
        if daily["stoch_k"] > 20 and daily["stoch_k"] < 80:  # Not at extremes
            score += 0.05
            
        return min(score, 1.0)

    import math
    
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

    async def generate_signal(self, symbol: str) -> Optional[dict]:
        """Generate comprehensive trading signal with Yahoo Finance data"""
        try:
            start_time = time.time()
            
            # Fetch data from Yahoo Finance
            daily_data = await self.yf_client.fetch_data_async(symbol, "6mo", "1d")
            #print("Daily Data:", daily_data)
            four_hour_data = await self.yf_client.fetch_data_async(symbol, "1mo", "1h")  # Using 1h as proxy for 4h
            
            if daily_data.empty:
                logger.warning(f"No daily data available for {symbol}")
                return None
                
            if four_hour_data.empty:
                logger.warning(f"No 4h data for {symbol}, using daily data")
                four_hour_data = daily_data.copy()
            
            # Calculate technical indicators
            daily_data = self.analyzer.calculate_indicators(daily_data)
            four_hour_data = self.analyzer.calculate_indicators(four_hour_data)
                
            latest = daily_data.iloc[-1]
            #print("Daily Data:", daily_data)
            
            # Calculate price change
            if len(daily_data) >= 2:
                prev_close = daily_data.iloc[-2]['Close']
                change = latest['Close'] - prev_close
                change_percent = (change / prev_close) * 100
            else:
                change = 0
                change_percent = 0
                
            # Generate timeframe data
            daily_tf = self.generate_timeframe_data(daily_data)
            four_hour_tf = self.generate_timeframe_data(four_hour_data)
            
            # Enhanced volume analysis
            volume_ratio = latest.get('volume_ratio', 1.0)
            
            # Calculate confidence and signal
            confidence = self.calculate_confidence(daily_tf, four_hour_tf, volume_ratio)
            
            # Signal determination with multiple thresholds
            if confidence >= 0.8:
                signal = "BUY"
            elif confidence >= 0.6:
                signal = "WATCH"
            elif confidence <= 0.3:
                signal = "SELL"
            else:
                signal = "NONE"
                
            # Calculate support/resistance from data
            support = self._sanitize_float(latest.get('support', daily_data['Low'].tail(20).min()))
            resistance = self._sanitize_float(latest.get('resistance', daily_data['High'].tail(20).max()))
            
            # Calculate trade setup for BUY signals
            entry = stop_loss = target1 = target2 = risk_reward = swing_low = None
            
            if signal == "BUY":
                entry = self._sanitize_float(latest['Close'])
                
                # Enhanced stop loss calculation
                swing_low = self._sanitize_float(daily_data.tail(10)['Low'].min())
                atr_value = self._sanitize_float(latest.get('atr', entry * 0.02))
                
                # Stop loss options (choose the more conservative)
                atr_stop = swing_low - atr_value
                percent_stop = entry * 0.95  # 5% stop
                stop_loss = max(atr_stop, percent_stop)
                
                # Risk calculation
                risk = entry - stop_loss
                if risk > 0:
                    # Conservative targets
                    target1 = entry + (risk * 2)  # 2:1 R:R
                    target2 = entry + (risk * 3)  # 3:1 R:R
                    
                    # Adjust targets based on resistance
                    if target1 > resistance * 0.98:  # Close to resistance
                        target1 = resistance * 0.98
                    if target2 > resistance:
                        target2 = resistance
                        
                    risk_reward = f"1:{self._sanitize_float(target1 - entry) / risk:.1f}"
            
            # Sanitize all float values before returning
            result = {
                "symbol": symbol,
                "price": self._sanitize_float(latest['Close']),
                "change": self._sanitize_float(change),
                "changePercent": self._sanitize_float(change_percent),
                "daily": self._sanitize_dict(daily_tf),
                "fourHour": self._sanitize_dict(four_hour_tf),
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
                "dataSource": "Yahoo Finance"
            }
            
            processing_time = time.time() - start_time
            logger.info(f"Generated signal for {symbol} in {processing_time:.2f}s: {signal} (confidence: {confidence:.2f})")
                    
            return result
            
        except Exception as e:
            logger.error(f"Error generating signal for {symbol}: {e}")
            return None

# Initialize services
signal_generator = SignalGenerator()

def is_cache_valid(market: str) -> bool:
    """Check if cached data is still valid"""
    if market not in signal_cache or market not in cache_metadata:
        return False
    
    cache_time = cache_metadata[market]
    return (datetime.now() - cache_time).seconds < cache_expiry

# API Routes
@app.get("/")
async def root():
    return {
        "message": "Advanced Trading Strategy API with Yahoo Finance",
        "version": "2.0.0",
        "status": "running",
        "data_source": "Yahoo Finance",
        "features": [
            "Real-time market data",
            "Multi-timeframe analysis", 
            "Advanced technical indicators",
            "Risk management calculations",
            "Pattern recognition"
        ],
        "endpoints": {
            "signals": "/signals/{market}",
            "health": "/health",
            "cache": "/cache/status",
            "docs": "/docs"
        }
    }

@app.get("/signals/{market}")
async def get_market_signals(market: str):
    """Get real-time signals for specific market using Yahoo Finance data"""
    market = market.lower()
    if market not in ["nasdaq", "crypto", "commodities", "etfs"]:
        raise HTTPException(
            status_code=400, 
            detail="Invalid market. Use: nasdaq, crypto, commodities, or etfs"
        )
        
    # Check cache validity
    if is_cache_valid(market):
        logger.info(f"Returning cached data for {market}")
        return signal_cache[market]
            
    # Get symbols for the market
    symbols = {
        "nasdaq": NASDAQ_SYMBOLS[:100],  # Increased from 5 to 8
        "crypto": CRYPTO_SYMBOLS[:10],
        "commodities": COMMODITY_SYMBOLS[:10],
        "etfs": ETF_SYMBOLS[:50]
    }[market]
    
    logger.info(f"Fetching fresh Yahoo Finance data for {market} market ({len(symbols)} symbols)")
    start_time = time.time()
    
    # Generate signals concurrently
    tasks = [signal_generator.generate_signal(symbol) for symbol in symbols]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # Process results
    signals = []
    for symbol, result in zip(symbols, results):
        if isinstance(result, Exception):
            logger.error(f"Exception for {symbol}: {result}")
            continue
        if result is not None:
            signals.append(result)
            
    # Cache results
    signal_cache[market] = signals
    cache_metadata[market] = datetime.now()
    
    processing_time = time.time() - start_time
    logger.info(f"Generated {len(signals)} signals for {market} in {processing_time:.2f}s")
    
    return signals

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
        "supported_markets": ["nasdaq", "crypto", "commodities"],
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
    """Get cache status and statistics"""
    cache_info = {}
    for market in ["nasdaq", "crypto", "commodities", "etfs"]:
        if market in cache_metadata:
            age_seconds = (datetime.now() - cache_metadata[market]).seconds
            cache_info[market] = {
                "cached": True,
                "age_seconds": age_seconds,
                "valid": age_seconds < cache_expiry,
                "signals_count": len(signal_cache.get(market, []))
            }
        else:
            cache_info[market] = {"cached": False}
    
    return {
        "cache_expiry_seconds": cache_expiry,
        "markets": cache_info,
        "total_cached_signals": sum(len(signals) for signals in signal_cache.values())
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
        strategy: Optional[str] = "ema_rsi"  # For extensibility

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

def simple_ema_rsi_backtest(df: pd.DataFrame) -> dict:
        # Basic EMA50/EMA200 + RSI backtest logic
        df = TechnicalAnalyzer.calculate_indicators(df)
        trades = []
        position = None
        entry_price = 0
        equity = 10000
        equity_curve = [equity]
        max_equity = equity
        max_drawdown = 0

        for i in range(200, len(df)):
            row = df.iloc[i]
            prev_row = df.iloc[i-1]
            # Buy signal: EMA50 > EMA200 and RSI > 50 and MACD > 0
            buy_cond = row['ema50'] > row['ema200'] and row['rsi'] > 50 and row['macd_hist'] > 0
            # Sell signal: EMA50 < EMA200 or RSI < 40 or MACD < 0
            sell_cond = row['ema50'] < row['ema200'] or row['rsi'] < 40 or row['macd_hist'] < 0

            if position is None and buy_cond:
                position = "long"
                entry_price = row['Close']
                trades.append({"type": "buy", "date": row.name.isoformat(), "price": entry_price})
            elif position == "long" and sell_cond:
                exit_price = row['Close']
                pnl = exit_price - entry_price
                equity += pnl
                trades.append({"type": "sell", "date": row.name.isoformat(), "price": exit_price, "pnl": pnl})
                position = None
                entry_price = 0
            equity_curve.append(equity)
            if equity > max_equity:
                max_equity = equity
            drawdown = (max_equity - equity) / max_equity
            if drawdown > max_drawdown:
                max_drawdown = drawdown

        # Final stats
        trade_log = [t for t in trades if t["type"] == "sell"]
        wins = sum(1 for t in trade_log if t["pnl"] > 0)
        losses = sum(1 for t in trade_log if t["pnl"] <= 0)
        win_rate = (wins / len(trade_log)) * 100 if trade_log else 0
        total_return = equity - 10000

        return {
            "trades": len(trade_log),
            "wins": wins,
            "losses": losses,
            "win_rate": win_rate,
            "total_return": total_return,
            "max_drawdown": max_drawdown,
            "equity_curve": equity_curve,
            "trade_log": trade_log
        }

@app.post("/backtest", response_model=BacktestResult)
async def backtest_strategy(request: BacktestRequest):
        """Run a simple EMA/RSI strategy backtest on historical Yahoo Finance data"""
        df = await signal_generator.yf_client.fetch_data_async(
            request.symbol, request.period, request.interval
        )
        if df.empty or len(df) < 250:
            raise HTTPException(status_code=400, detail="Not enough data for backtest")
        result = simple_ema_rsi_backtest(df)
        return BacktestResult(symbol=request.symbol, **result)

if __name__ == "__main__":
    print("🚀 Starting Advanced Trading Strategy API with Yahoo Finance...")
    print("📊 Markets: NASDAQ, Crypto, Commodities") 
    print("💹 Data Source: Yahoo Finance (yfinance)")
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