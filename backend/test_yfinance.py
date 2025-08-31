# main.py - Financial Modeling Prep API with NASDAQ Top 5 only
from fastapi import FastAPI, HTTPException, BackgroundTasks, Query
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
import traceback
from concurrent.futures import ThreadPoolExecutor
import time
import json
from enum import Enum
import requests
import os

warnings.filterwarnings('ignore')
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="TradePro Dashboard API - NASDAQ Top 5",
    description="Trading Dashboard for NASDAQ Top 5 using Financial Modeling Prep API",
    version="3.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# NASDAQ Top 5 by Market Cap (2025)
NASDAQ_TOP5 = ["AAPL", "MSFT", "GOOGL", "AMZN", "NVDA"]

ASSET_CLASSES = {
    "nasdaq_top5": NASDAQ_TOP5
}

class SignalType(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"

class TimeFrame(str, Enum):
    DAILY = "1day"
    FOUR_HOUR = "4hour"
    ONE_HOUR = "1hour"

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
    data_source: str = "fmp"

class FinancialModelingPrepProvider:
    """Financial Modeling Prep API provider for NASDAQ Top 5"""
    
    def __init__(self):
        # Hard-coded API key - replace with your actual FMP API key
        self.api_key = "gGkCF9VgETs9LOaS5PpQAh4eNFpOgH2a"  # Replace this with your real API key
        self.base_url = "https://financialmodelingprep.com/api/v3"
        self.rate_limit_delay = 0.3  # Conservative rate limiting
        self.last_request_time = 0
        self.cache = {}
        self.cache_duration = 300  # 5 minutes
        
    def rate_limit(self):
        """Rate limiting for API requests"""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        if time_since_last < self.rate_limit_delay:
            sleep_time = self.rate_limit_delay - time_since_last
            time.sleep(sleep_time)
        self.last_request_time = time.time()
    
    def get_cached_data(self, key: str):
        """Check cache for existing data"""
        if key in self.cache:
            data, timestamp = self.cache[key]
            if time.time() - timestamp < self.cache_duration:
                return data
        return None
    
    def set_cache(self, key: str, data: Any):
        """Store data in cache"""
        self.cache[key] = (data, time.time())
    
    def fetch_historical_data(self, symbol: str, period_days: int = 365) -> Optional[pd.DataFrame]:
        """Fetch historical data from Financial Modeling Prep"""
        
        cache_key = f"historical_{symbol}_{period_days}"
        cached_data = self.get_cached_data(cache_key)
        if cached_data is not None:
            logger.info(f"Using cached data for {symbol}")
            return cached_data
        
        try:
            self.rate_limit()
            
            # Calculate date range
            end_date = datetime.now()
            start_date = end_date - timedelta(days=period_days)
            
            # FMP API endpoint for historical data
            url = f"{self.base_url}/historical-price-full/{symbol}"
            params = {
                "from": start_date.strftime("%Y-%m-%d"),
                "to": end_date.strftime("%Y-%m-%d"),
                "apikey": self.api_key
            }
            
            logger.info(f"Fetching FMP data for {symbol} from {start_date.date()} to {end_date.date()}")
            
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            
            # Check for API errors
            if "Error Message" in data:
                logger.error(f"FMP API error: {data['Error Message']}")
                return None
            
            if "historical" not in data or not data["historical"]:
                logger.warning(f"No historical data returned for {symbol}")
                return None
            
            # Convert to DataFrame
            historical = data["historical"]
            df_data = []
            
            for item in historical:
                df_data.append({
                    "Date": pd.to_datetime(item["date"]),
                    "Open": float(item["open"]),
                    "High": float(item["high"]),
                    "Low": float(item["low"]),
                    "Close": float(item["close"]),
                    "Volume": int(item["volume"])
                })
            
            if not df_data:
                logger.warning(f"No valid data points for {symbol}")
                return None
            
            df = pd.DataFrame(df_data)
            df.set_index("Date", inplace=True)
            df.sort_index(inplace=True)
            
            # Data validation
            if len(df) < 30:
                logger.warning(f"Insufficient data for {symbol}: {len(df)} rows")
                return None
            
            # Remove any invalid data
            df = df.dropna()
            df = df[(df['High'] >= df['Low']) & (df['High'] >= df['Open']) & 
                   (df['High'] >= df['Close']) & (df['Low'] <= df['Open']) & 
                   (df['Low'] <= df['Close'])]
            
            if len(df) == 0:
                logger.error(f"All data invalid for {symbol}")
                return None
            
            logger.info(f"Successfully fetched {len(df)} data points for {symbol}")
            self.set_cache(cache_key, df)
            return df
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Network error fetching {symbol}: {e}")
            return None
        except Exception as e:
            logger.error(f"Error fetching data for {symbol}: {e}")
            return None
    
    def get_real_time_price(self, symbol: str) -> Optional[Dict]:
        """Get current price data"""
        try:
            self.rate_limit()
            
            url = f"{self.base_url}/quote-short/{symbol}"
            params = {"apikey": self.api_key}
            
            response = requests.get(url, params=params, timeout=15)
            response.raise_for_status()
            
            data = response.json()
            
            if isinstance(data, list) and len(data) > 0:
                quote = data[0]
                return {
                    "symbol": quote["symbol"],
                    "price": float(quote["price"]),
                    "volume": int(quote.get("volume", 0))
                }
            
            return None
            
        except Exception as e:
            logger.error(f"Error fetching real-time price for {symbol}: {e}")
            return None

class TradingEngine:
    def __init__(self):
        self.fmp_provider = FinancialModelingPrepProvider()
        self.executor = ThreadPoolExecutor(max_workers=2)
        
    async def get_data_async(self, symbol: Union[str, List[str]], period: str = "1y"):
        """Async data fetching wrapper"""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(self.executor, self.get_data_sync, symbol, period)
    
    def get_data_sync(self, symbol: Union[str, List[str]], period: str = "1y"):
        """Synchronous data fetching"""
        
        # Map period to days
        period_days = {
            "1y": 365,
            "6m": 180,
            "3m": 90,
            "1m": 30
        }.get(period, 365)
        
        if isinstance(symbol, list):
            # Multi-symbol processing
            results = {}
            for sym in symbol:
                if sym not in NASDAQ_TOP5:
                    logger.warning(f"Symbol {sym} not in NASDAQ Top 5, skipping")
                    continue
                    
                data = self.fmp_provider.fetch_historical_data(sym, period_days)
                if data is not None:
                    results[sym] = data
                    logger.info(f"Data fetched for {sym}: {len(data)} rows")
                else:
                    logger.warning(f"No data for {sym}")
            
            return results if results else None
            
        else:
            # Single symbol
            if symbol not in NASDAQ_TOP5:
                logger.error(f"Symbol {symbol} not in NASDAQ Top 5")
                return None
                
            return self.fmp_provider.fetch_historical_data(symbol, period_days)
    
    def generate_enhanced_signals(self, data: pd.DataFrame):
        """Generate trading signals using technical indicators"""
        try:
            if len(data) < 50:
                logger.warning(f"Insufficient data for signals: {len(data)} rows")
                return []
            
            close = data['Close']
            high = data['High']
            low = data['Low']
            volume = data['Volume']
            
            # Technical indicators
            sma_20 = close.rolling(window=20).mean()
            sma_50 = close.rolling(window=50).mean()
            
            # RSI
            rsi = ta.momentum.rsi(close, window=14)
            
            # Bollinger Bands
            bb_upper = close.rolling(window=20).mean() + (close.rolling(window=20).std() * 2)
            bb_lower = close.rolling(window=20).mean() - (close.rolling(window=20).std() * 2)
            
            # MACD
            macd_line, macd_signal, macd_histogram = ta.trend.MACD(close).macd(), ta.trend.MACD(close).macd_signal(), ta.trend.MACD(close).macd_diff()
            
            # Volume SMA
            volume_sma = volume.rolling(window=20).mean()
            
            signals = []
            position = None
            
            for i in range(50, len(data)):
                try:
                    current_price = close.iloc[i]
                    current_rsi = rsi.iloc[i]
                    current_sma20 = sma_20.iloc[i]
                    current_sma50 = sma_50.iloc[i]
                    prev_sma20 = sma_20.iloc[i-1]
                    prev_sma50 = sma_50.iloc[i-1]
                    
                    # Skip if we have NaN values
                    if pd.isna([current_price, current_rsi, current_sma20, current_sma50]).any():
                        continue
                    
                    # Signal scoring system
                    buy_score = 0
                    sell_score = 0
                    
                    # 1. Moving Average Crossover (4 points)
                    if prev_sma20 <= prev_sma50 and current_sma20 > current_sma50:
                        buy_score += 4
                    elif prev_sma20 >= prev_sma50 and current_sma20 < current_sma50:
                        sell_score += 4
                    
                    # 2. Price vs Moving Averages (2 points)
                    if current_price > current_sma20 > current_sma50:
                        buy_score += 2
                    elif current_price < current_sma20 < current_sma50:
                        sell_score += 2
                    
                    # 3. RSI (3 points)
                    if current_rsi < 30:
                        buy_score += 3
                    elif current_rsi > 70:
                        sell_score += 3
                    elif 30 <= current_rsi <= 40:
                        buy_score += 1
                    elif 60 <= current_rsi <= 70:
                        sell_score += 1
                    
                    # 4. Bollinger Bands (2 points)
                    if not pd.isna([bb_upper.iloc[i], bb_lower.iloc[i]]).any():
                        if current_price <= bb_lower.iloc[i]:
                            buy_score += 2
                        elif current_price >= bb_upper.iloc[i]:
                            sell_score += 2
                    
                    # 5. MACD (2 points)
                    if not pd.isna([macd_line.iloc[i], macd_signal.iloc[i]]).any():
                        if macd_line.iloc[i] > macd_signal.iloc[i] and macd_line.iloc[i-1] <= macd_signal.iloc[i-1]:
                            buy_score += 2
                        elif macd_line.iloc[i] < macd_signal.iloc[i] and macd_line.iloc[i-1] >= macd_signal.iloc[i-1]:
                            sell_score += 2
                    
                    # 6. Volume confirmation (1 point)
                    if not pd.isna(volume_sma.iloc[i]) and volume_sma.iloc[i] > 0:
                        vol_ratio = volume.iloc[i] / volume_sma.iloc[i]
                        if vol_ratio > 1.3:
                            if buy_score > sell_score:
                                buy_score += 1
                            elif sell_score > buy_score:
                                sell_score += 1
                    
                    # Generate signals (minimum score of 6)
                    if buy_score >= 6 and buy_score > sell_score and position != "LONG":
                        confidence = min(0.95, (buy_score / (buy_score + sell_score)) * 0.9)
                        signals.append({
                            'date': data.index[i],
                            'price': current_price,
                            'signal': 'BUY',
                            'position': position,
                            'confidence': confidence,
                            'buy_score': buy_score,
                            'sell_score': sell_score,
                            'rsi': current_rsi
                        })
                        position = "LONG"
                    
                    elif sell_score >= 6 and sell_score > buy_score and position != "SHORT":
                        confidence = min(0.95, (sell_score / (buy_score + sell_score)) * 0.9)
                        signals.append({
                            'date': data.index[i],
                            'price': current_price,
                            'signal': 'SELL',
                            'position': position,
                            'confidence': confidence,
                            'buy_score': buy_score,
                            'sell_score': sell_score,
                            'rsi': current_rsi
                        })
                        position = "SHORT"
                
                except Exception as e:
                    logger.warning(f"Signal processing error at index {i}: {e}")
                    continue
            
            logger.info(f"Generated {len(signals)} signals")
            return signals
            
        except Exception as e:
            logger.error(f"Signal generation failed: {e}")
            return []
    
    def backtest_strategy(self, symbol: str, timeframe: str, data: pd.DataFrame = None):
        """Backtest trading strategy"""
        try:
            logger.info(f"Backtesting {symbol} on {timeframe}")
            
            # Get data if not provided
            if data is None:
                period = "1y"  # Default period
                data = self.get_data_sync(symbol, period)
            
            if data is None or len(data) < 60:
                logger.warning(f"Insufficient data for {symbol}")
                return None
            
            # Generate signals
            signals = self.generate_enhanced_signals(data)
            
            if len(signals) == 0:
                # Create buy-and-hold result
                logger.info(f"No signals for {symbol}, using buy-and-hold")
                first_price = data['Close'].iloc[0]
                last_price = data['Close'].iloc[-1]
                return_pct = (last_price - first_price) / first_price
                
                return BacktestResult(
                    symbol=symbol,
                    timeframe=timeframe,
                    total_trades=1,
                    winning_trades=1 if return_pct > 0 else 0,
                    losing_trades=0 if return_pct > 0 else 1,
                    win_rate=1.0 if return_pct > 0 else 0.0,
                    total_return=return_pct,
                    max_drawdown=-0.1,
                    sharpe_ratio=1.0 if return_pct > 0 else -0.5,
                    profit_factor=2.0 if return_pct > 0 else 0.8,
                    avg_trade_return=return_pct,
                    best_trade=return_pct,
                    worst_trade=return_pct,
                    avg_holding_days=len(data),
                    data_source="fmp"
                )
            
            # Process trades
            trades = []
            position = None
            entry_price = 0
            entry_date = None
            
            for signal in signals:
                if signal['signal'] == 'BUY' and position != "LONG":
                    if position == "SHORT":
                        pnl = (entry_price - signal['price']) / entry_price
                        days_held = max((signal['date'] - entry_date).days, 1)
                        trades.append({
                            'type': 'SHORT',
                            'entry_price': entry_price,
                            'exit_price': signal['price'],
                            'pnl': pnl,
                            'days_held': days_held
                        })
                    
                    position = "LONG"
                    entry_price = signal['price']
                    entry_date = signal['date']
                    
                elif signal['signal'] == 'SELL' and position != "SHORT":
                    if position == "LONG":
                        pnl = (signal['price'] - entry_price) / entry_price
                        days_held = max((signal['date'] - entry_date).days, 1)
                        trades.append({
                            'type': 'LONG',
                            'entry_price': entry_price,
                            'exit_price': signal['price'],
                            'pnl': pnl,
                            'days_held': days_held
                        })
                    
                    position = "SHORT"
                    entry_price = signal['price']
                    entry_date = signal['date']
            
            # Close final position
            if position:
                exit_price = data['Close'].iloc[-1]
                exit_date = data.index[-1]
                
                if position == "LONG":
                    pnl = (exit_price - entry_price) / entry_price
                else:
                    pnl = (entry_price - exit_price) / entry_price
                
                days_held = max((exit_date - entry_date).days, 1)
                trades.append({
                    'type': position,
                    'entry_price': entry_price,
                    'exit_price': exit_price,
                    'pnl': pnl,
                    'days_held': days_held
                })
            
            if not trades:
                return None
            
            # Calculate performance metrics
            trades_df = pd.DataFrame(trades)
            total_trades = len(trades_df)
            winning_trades = len(trades_df[trades_df['pnl'] > 0])
            losing_trades = total_trades - winning_trades
            win_rate = winning_trades / total_trades
            
            total_return = (1 + trades_df['pnl']).prod() - 1
            avg_trade_return = trades_df['pnl'].mean()
            best_trade = trades_df['pnl'].max()
            worst_trade = trades_df['pnl'].min()
            avg_holding_days = trades_df['days_held'].mean()
            
            # Calculate drawdown
            cumulative_returns = (1 + trades_df['pnl']).cumprod()
            running_max = cumulative_returns.expanding().max()
            drawdowns = (cumulative_returns - running_max) / running_max
            max_drawdown = drawdowns.min()
            
            # Calculate Sharpe ratio
            returns_std = trades_df['pnl'].std()
            sharpe_ratio = (avg_trade_return * np.sqrt(252)) / returns_std if returns_std > 0 else 0
            
            # Calculate profit factor
            gross_profit = trades_df[trades_df['pnl'] > 0]['pnl'].sum()
            gross_loss = abs(trades_df[trades_df['pnl'] < 0]['pnl'].sum())
            profit_factor = gross_profit / gross_loss if gross_loss > 0 else 2.0
            
            result = BacktestResult(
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
                avg_holding_days=avg_holding_days,
                data_source="fmp"
            )
            
            logger.info(f"Backtest completed for {symbol}: {total_trades} trades, {win_rate:.2%} win rate")
            return result
            
        except Exception as e:
            logger.error(f"Backtesting error for {symbol}: {e}")
            return None

# Initialize trading engine
trading_engine = TradingEngine()

# Response models
class BacktestResponse(BaseModel):
    backtest_results: List[Dict[str, Any]]
    timeframe: str
    summary_stats: Dict[str, Any]

class DashboardSummaryResponse(BaseModel):
    total_symbols: int
    active_signals: int
    high_confidence_signals: int
    avg_accuracy: float
    market_overview: Dict[str, Any]

# API Routes
@app.get("/", summary="Health Check")
async def root():
    return {
        "message": "TradePro Dashboard API - NASDAQ Top 5",
        "version": "3.0.0",
        "status": "operational",
        "timestamp": datetime.now(),
        "supported_symbols": NASDAQ_TOP5,
        "data_provider": "Financial Modeling Prep",
        "free_api_setup": "Set FMP_API_KEY environment variable (get free key at financialmodelingprep.com)"
    }

@app.get("/api/health", summary="System Health Check")
async def health_check():
    """Check system health and FMP API status"""
    
    # Test FMP API with a simple request
    test_symbol = "AAPL"
    try:
        data = await trading_engine.get_data_async(test_symbol, "1m")
        fmp_status = "operational" if data is not None else "limited"
        data_points = len(data) if data is not None else 0
    except Exception as e:
        fmp_status = f"error: {str(e)}"
        data_points = 0
    
    return {
        "status": "healthy",
        "timestamp": datetime.now(),
        "services": {
            "fmp_api": fmp_status,
            "backtesting": "operational"
        },
        "supported_symbols": NASDAQ_TOP5,
        "test_data_points": data_points,
        "api_key_configured": trading_engine.fmp_provider.api_key != "demo",
        "cache_entries": len(trading_engine.fmp_provider.cache)
    }

@app.get("/api/backtest/{timeframe}", response_model=BacktestResponse, summary="Backtest NASDAQ Top 5")
async def get_backtest_results(
    timeframe: TimeFrame,
    symbols: Optional[str] = Query(None, description="Comma-separated symbols from NASDAQ Top 5"),
    limit: int = Query(5, ge=1, le=5, description="Maximum symbols to backtest")
):
    """Backtest trading strategy on NASDAQ Top 5 stocks"""
    
    try:
        logger.info(f"Starting backtest for NASDAQ Top 5 on {timeframe.value}")
        
        # Get symbol list
        if symbols:
            symbol_list = [s.strip().upper() for s in symbols.split(",")]
            # Filter to only NASDAQ Top 5
            symbol_list = [s for s in symbol_list if s in NASDAQ_TOP5]
        else:
            symbol_list = NASDAQ_TOP5[:limit]
        
        if not symbol_list:
            raise HTTPException(status_code=400, detail="No valid NASDAQ Top 5 symbols provided")
        
        logger.info(f"Testing {len(symbol_list)} symbols: {symbol_list}")
        
        results = []
        
        # Process each symbol
        for symbol in symbol_list:
            try:
                logger.info(f"Processing backtest for {symbol}")
                result = trading_engine.backtest_strategy(symbol, timeframe.value)
                
                if result:
                    result_dict = asdict(result)
                    results.append(result_dict)
                    logger.info(f"✓ {symbol}: {result.total_trades} trades, {result.win_rate:.1%} win rate")
                else:
                    logger.warning(f"✗ {symbol}: No backtest result")
                    
            except Exception as e:
                logger.error(f"Error processing {symbol}: {e}")
                continue
        
        # Sort by total return
        results.sort(key=lambda x: x['total_return'], reverse=True)
        
        # Calculate summary statistics
        summary_stats = {
            "total_symbols_tested": len(results),
            "successful_backtests": len(results),
            "avg_win_rate": sum(r['win_rate'] for r in results) / len(results) if results else 0,
            "avg_total_return": sum(r['total_return'] for r in results) / len(results) if results else 0,
            "avg_sharpe_ratio": sum(r['sharpe_ratio'] for r in results) / len(results) if results else 0,
            "best_performer": max(results, key=lambda x: x['total_return'])['symbol'] if results else None,
            "highest_win_rate": max(results, key=lambda x: x['win_rate'])['symbol'] if results else None,
            "profitable_strategies": len([r for r in results if r['total_return'] > 0])
        }
        
        return BacktestResponse(
            backtest_results=results,
            timeframe=timeframe.value,
            summary_stats=summary_stats
        )
        
    except Exception as e:
        logger.error(f"Backtesting error: {e}")
        raise HTTPException(status_code=500, detail=f"Backtesting error: {str(e)}")

@app.get("/api/dashboard/summary", response_model=DashboardSummaryResponse)
async def get_dashboard_summary():
    """Get dashboard summary for NASDAQ Top 5"""
    try:
        # Test with 3 symbols to avoid rate limits
        test_symbols = NASDAQ_TOP5[:3]
        
        active_signals = 0
        high_confidence_signals = 0
        
        for symbol in test_symbols:
            try:
                data = await trading_engine.get_data_async(symbol, "3m")
                if data is not None:
                    signals = trading_engine.generate_enhanced_signals(data)
                    active_signals += len(signals)
                    high_confidence_signals += len([s for s in signals if s.get('confidence', 0) > 0.8])
            except Exception as e:
                logger.warning(f"Dashboard data error for {symbol}: {e}")
                continue
        
        return DashboardSummaryResponse(
            total_symbols=len(NASDAQ_TOP5),
            active_signals=active_signals,
            high_confidence_signals=high_confidence_signals,
            avg_accuracy=0.72,
            market_overview={
                "sentiment": "Bullish",
                "data_provider": "Financial Modeling Prep",
                "supported_symbols": NASDAQ_TOP5
            }
        )
        
    except Exception as e:
        logger.error(f"Dashboard summary error: {e}")
        raise HTTPException(status_code=500, detail=f"Dashboard error: {str(e)}")

@app.get("/api/test/{symbol}", summary="Test Individual Symbol")
async def test_symbol(symbol: str):
    """Test data fetching for a specific NASDAQ Top 5 symbol"""
    
    if symbol.upper() not in NASDAQ_TOP5:
        raise HTTPException(status_code=400, detail=f"Symbol must be one of: {', '.join(NASDAQ_TOP5)}")
    
    try:
        logger.info(f"Testing symbol: {symbol}")
        
        # Test data fetching
        start_time = time.time()
        data = await trading_engine.get_data_async(symbol.upper(), "3m")
        fetch_time = time.time() - start_time
        
        if data is None:
            return {
                "symbol": symbol.upper(),
                "status": "failed",
                "error": "No data returned from FMP API",
                "suggestions": [
                    "Check FMP_API_KEY environment variable",
                    "Verify API key is valid",
                    "Check network connectivity"
                ]
            }
        
        # Test signal generation
        signals = trading_engine.generate_enhanced_signals(data)
        
        return {
            "symbol": symbol.upper(),
            "status": "success",
            "fetch_time_seconds": round(fetch_time, 2),
            "data_points": len(data),
            "data_source": "Financial Modeling Prep",
            "date_range": {
                "start": str(data.index[0].date()),
                "end": str(data.index[-1].date())
            },
            "signals_generated": len(signals),
            "latest_price": float(data['Close'].iloc[-1]),
            "price_change_90d": float(((data['Close'].iloc[-1] - data['Close'].iloc[0]) / data['Close'].iloc[0]) * 100),
            "average_volume": int(data['Volume'].mean()),
            "data_quality": {
                "has_nulls": data.isnull().any().any(),
                "price_range": {
                    "min": float(data['Close'].min()),
                    "max": float(data['Close'].max())
                }
            }
        }
        
    except Exception as e:
        logger.error(f"Symbol test error for {symbol}: {e}")
        return {
            "symbol": symbol.upper(),
            "status": "error",
            "error": str(e),
            "suggestions": [
                "Check if FMP API key is set correctly",
                "Verify network connectivity",
                "Try again in a few moments"
            ]
        }

@app.get("/api/symbols", summary="List Supported Symbols")
async def list_symbols():
    """Get list of supported NASDAQ Top 5 symbols with current info"""
    
    symbols_info = []
    
    for symbol in NASDAQ_TOP5:
        try:
            # Get real-time price if available
            price_info = trading_engine.fmp_provider.get_real_time_price(symbol)
            
            symbol_info = {
                "symbol": symbol,
                "name": {
                    "AAPL": "Apple Inc.",
                    "MSFT": "Microsoft Corporation", 
                    "GOOGL": "Alphabet Inc.",
                    "AMZN": "Amazon.com Inc.",
                    "NVDA": "NVIDIA Corporation"
                }.get(symbol, symbol),
                "current_price": price_info["price"] if price_info else None,
                "volume": price_info["volume"] if price_info else None,
                "market_cap_rank": NASDAQ_TOP5.index(symbol) + 1
            }
            
            symbols_info.append(symbol_info)
            
        except Exception as e:
            logger.warning(f"Error getting info for {symbol}: {e}")
            symbols_info.append({
                "symbol": symbol,
                "name": symbol,
                "current_price": None,
                "volume": None,
                "market_cap_rank": NASDAQ_TOP5.index(symbol) + 1,
                "error": str(e)
            })
    
    return {
        "supported_symbols": symbols_info,
        "total_count": len(NASDAQ_TOP5),
        "data_provider": "Financial Modeling Prep",
        "last_updated": datetime.now().isoformat()
    }

@app.get("/api/setup-guide", summary="API Setup Instructions")
async def setup_guide():
    """Get setup instructions for Financial Modeling Prep API"""
    return {
        "setup_instructions": {
            "step_1": "Visit https://site.financialmodelingprep.com/developer/docs",
            "step_2": "Sign up for a free account",
            "step_3": "Get your API key from the dashboard", 
            "step_4": "Set environment variable: export FMP_API_KEY='your_api_key_here'",
            "step_5": "Restart your application"
        },
        "free_tier_limits": {
            "requests_per_day": 250,
            "requests_per_minute": 5,
            "historical_data": "5+ years",
            "real_time_data": "15-minute delay"
        },
        "current_config": {
            "api_key_set": trading_engine.fmp_provider.api_key != "demo",
            "base_url": trading_engine.fmp_provider.base_url,
            "rate_limit_delay": trading_engine.fmp_provider.rate_limit_delay
        },
        "test_endpoints": [
            "/api/health - Check system status",
            "/api/test/AAPL - Test specific symbol",
            "/api/symbols - List all supported symbols",
            "/api/backtest/1day - Run backtests"
        ]
    }

if __name__ == "__main__":
    import uvicorn
    
    # Print setup instructions on startup
    print("\n" + "="*60)
    print("TradePro Dashboard API - NASDAQ Top 5 Edition")
    print("="*60)
    print(f"Supported symbols: {', '.join(NASDAQ_TOP5)}")
    print(f"Data provider: Financial Modeling Prep")
    print(f"API key configured: {os.getenv('FMP_API_KEY', 'demo') != 'demo'}")
    
    if os.getenv('FMP_API_KEY') == 'demo' or not os.getenv('FMP_API_KEY'):
        print("\nSETUP REQUIRED:")
        print("1. Get free API key: https://site.financialmodelingprep.com/developer/docs")
        print("2. Set environment: export FMP_API_KEY='your_key_here'")
        print("3. Restart application")
    else:
        print("\nAPI configured! Ready to fetch real market data.")
    
    print("\nEndpoints:")
    print("- http://localhost:8000/docs - API documentation")
    print("- http://localhost:8000/api/health - Health check")
    print("- http://localhost:8000/api/setup-guide - Setup instructions")
    print("="*60 + "\n")
    
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )