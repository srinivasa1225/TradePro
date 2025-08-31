import React, { useState, useEffect } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, BarChart, Bar } from 'recharts';
import { TrendingUp, TrendingDown, AlertCircle, Target, Shield, Activity, Clock } from 'lucide-react';

const TradingStrategyDashboard = () => {
  const [selectedMarket, setSelectedMarket] = useState('nasdaq');
  const [selectedTimeframe, setSelectedTimeframe] = useState('1d');
  const [signals, setSignals] = useState([]);
  const [loading, setLoading] = useState(false);
  const [lastUpdate, setLastUpdate] = useState(new Date());
  const [apiConnected, setApiConnected] = useState(false);
  const [error, setError] = useState(null);

  // API Configuration
  const API_BASE_URL = 'http://localhost:8000';

  // API integration function
  const fetchMarketData = async (market) => {
    try {
      setLoading(true);
      setError(null);
      
      const response = await fetch(`${API_BASE_URL}/signals/${market}`);
      
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      
      const data = await response.json();
      setApiConnected(true);
      return data;
      
    } catch (error) {
      console.error('API Error:', error);
      setApiConnected(false);
      setError(`Failed to connect to API: ${error.message}`);
      
      // Fallback to mock data when API is not available
      return getMockData(market);
    } finally {
      setLoading(false);
    }
  };

  // Mock data fallback
  const getMockData = (market) => {
    const mockData = {
      nasdaq: [
        {
          symbol: 'AAPL',
          price: 185.50,
          change: 2.35,
          changePercent: 1.28,
          daily: {
            ema50: 182.30,
            ema200: 178.90,
            rsi: 58.2,
            macd: 1.25,
            macdSignal: 0.85,
            macdHist: 0.40,
            trend: 'UP'
          },
          fourHour: {
            ema50: 184.80,
            ema200: 181.20,
            rsi: 62.1,
            macd: 0.95,
            macdSignal: 0.75,
            macdHist: 0.20,
            trend: 'UP',
            bullishPattern: true
          },
          volume: 65000000,
          avgVolume: 55000000,
          volumeRatio: 1.18,
          atr: 3.45,
          signal: 'BUY',
          confidence: 0.85,
          entry: 185.50,
          stopLoss: 182.05,
          target1: 191.40,
          target2: 194.85,
          riskReward: '1:2.1',
          swingLow: 181.20,
          resistance: 188.50,
          support: 182.30
        },
        {
          symbol: 'MSFT',
          price: 412.80,
          change: 5.60,
          changePercent: 1.37,
          daily: {
            ema50: 408.60,
            ema200: 395.20,
            rsi: 62.4,
            macd: 2.85,
            macdSignal: 2.10,
            macdHist: 0.75,
            trend: 'UP'
          },
          fourHour: {
            ema50: 410.20,
            ema200: 405.80,
            rsi: 65.8,
            macd: 1.95,
            macdSignal: 1.65,
            macdHist: 0.30,
            trend: 'UP',
            bullishPattern: true
          },
          volume: 28000000,
          avgVolume: 25000000,
          volumeRatio: 1.12,
          atr: 8.90,
          signal: 'BUY',
          confidence: 0.92,
          entry: 412.80,
          stopLoss: 403.90,
          target1: 430.58,
          target2: 439.48,
          riskReward: '1:2.5',
          swingLow: 402.15,
          resistance: 418.50,
          support: 408.60
        },
        {
          symbol: 'GOOGL',
          price: 168.25,
          change: -0.85,
          changePercent: -0.50,
          daily: {
            ema50: 165.80,
            ema200: 158.40,
            rsi: 55.8,
            macd: 0.95,
            macdSignal: 1.05,
            macdHist: -0.10,
            trend: 'UP'
          },
          fourHour: {
            ema50: 167.40,
            ema200: 164.20,
            rsi: 48.2,
            macd: 0.45,
            macdSignal: 0.55,
            macdHist: -0.10,
            trend: 'SIDEWAYS',
            bullishPattern: false
          },
          volume: 35000000,
          avgVolume: 28000000,
          volumeRatio: 1.25,
          atr: 4.20,
          signal: 'WATCH',
          confidence: 0.65,
          entry: null,
          stopLoss: null,
          target1: null,
          target2: null,
          riskReward: null,
          swingLow: 164.80,
          resistance: 170.20,
          support: 165.80
        }
      ],
      crypto: [
        {
          symbol: 'BTC-USD',
          price: 67850.00,
          change: 1250.00,
          changePercent: 1.88,
          daily: {
            ema50: 66200.00,
            ema200: 61500.00,
            rsi: 64.2,
            macd: 850.50,
            macdSignal: 720.30,
            macdHist: 130.20,
            trend: 'UP'
          },
          fourHour: {
            ema50: 67100.00,
            ema200: 65800.00,
            rsi: 68.5,
            macd: 425.80,
            macdSignal: 380.20,
            macdHist: 45.60,
            trend: 'UP',
            bullishPattern: true
          },
          volume: 2800000000,
          avgVolume: 2200000000,
          volumeRatio: 1.27,
          atr: 2450.00,
          signal: 'BUY',
          confidence: 0.88,
          entry: 67850.00,
          stopLoss: 65400.00,
          target1: 72750.00,
          target2: 75200.00,
          riskReward: '1:2.0',
          swingLow: 64800.00,
          resistance: 69500.00,
          support: 66200.00
        },
        {
          symbol: 'ETH-USD',
          price: 3680.50,
          change: 85.30,
          changePercent: 2.37,
          daily: {
            ema50: 3620.80,
            ema200: 3420.00,
            rsi: 59.8,
            macd: 48.25,
            macdSignal: 42.10,
            macdHist: 6.15,
            trend: 'UP'
          },
          fourHour: {
            ema50: 3650.20,
            ema200: 3580.40,
            rsi: 62.4,
            macd: 28.90,
            macdSignal: 24.50,
            macdHist: 4.40,
            trend: 'UP',
            bullishPattern: true
          },
          volume: 1800000000,
          avgVolume: 1500000000,
          volumeRatio: 1.20,
          atr: 185.60,
          signal: 'BUY',
          confidence: 0.82,
          entry: 3680.50,
          stopLoss: 3494.90,
          target1: 4051.70,
          target2: 4237.30,
          riskReward: '1:2.2',
          swingLow: 3480.20,
          resistance: 3750.00,
          support: 3620.80
        }
      ],
      commodities: [
        {
          symbol: 'GC=F',
          price: 2385.60,
          change: 15.40,
          changePercent: 0.65,
          daily: {
            ema50: 2370.80,
            ema200: 2320.40,
            rsi: 61.5,
            macd: 8.95,
            macdSignal: 7.20,
            macdHist: 1.75,
            trend: 'UP'
          },
          fourHour: {
            ema50: 2378.20,
            ema200: 2355.60,
            rsi: 58.8,
            macd: 4.85,
            macdSignal: 4.10,
            macdHist: 0.75,
            trend: 'UP',
            bullishPattern: true
          },
          volume: 125000000,
          avgVolume: 95000000,
          volumeRatio: 1.32,
          atr: 28.90,
          signal: 'BUY',
          confidence: 0.78,
          entry: 2385.60,
          stopLoss: 2356.70,
          target1: 2443.40,
          target2: 2472.30,
          riskReward: '1:2.0',
          swingLow: 2350.20,
          resistance: 2400.00,
          support: 2370.80
        }
      ]
    };
    return mockData[market] || [];
  };

  const [currentData, setCurrentData] = useState([]);

  // Load data when market changes
  useEffect(() => {
    const loadData = async () => {
      const data = await fetchMarketData(selectedMarket);
      setCurrentData(data);
      setLastUpdate(new Date());
    };
    
    loadData();
  }, [selectedMarket]);

  // Refresh data function
  const refreshData = async () => {
    const data = await fetchMarketData(selectedMarket);
    setCurrentData(data);
    setLastUpdate(new Date());
  };

  const getSignalColor = (signal) => {
    switch(signal) {
      case 'BUY': return 'text-green-600 bg-green-100 border-green-200';
      case 'SELL': return 'text-red-600 bg-red-100 border-red-200';
      case 'WATCH': return 'text-yellow-600 bg-yellow-100 border-yellow-200';
      default: return 'text-gray-600 bg-gray-100 border-gray-200';
    }
  };

  const getTrendIcon = (trend) => {
    return trend === 'UP' ? 
      <TrendingUp className="w-5 h-5 text-green-600" /> : 
      <TrendingDown className="w-5 h-5 text-red-600" />;
  };

  const getConfidenceColor = (confidence) => {
    if (confidence >= 0.8) return 'text-green-600 bg-green-100';
    if (confidence >= 0.6) return 'text-yellow-600 bg-yellow-100';
    return 'text-red-600 bg-red-100';
  };

  const MarketSelector = () => (
    <div className="flex flex-wrap gap-2 mb-6">
      {[
        { key: 'nasdaq', label: 'NASDAQ 100', icon: '📈' },
        { key: 'crypto', label: 'Top Crypto', icon: '₿' },
        { key: 'commodities', label: 'Commodities', icon: '🥇' },
        { key: 'etfs', label: 'ETFs', icon: '📊' }
      ].map(market => (
        <button
          key={market.key}
          onClick={() => setSelectedMarket(market.key)}
          className={`px-4 py-2 rounded-lg font-medium transition-colors flex items-center gap-2 ${
            selectedMarket === market.key
              ? 'bg-blue-600 text-white shadow-lg'
              : 'bg-gray-200 text-gray-700 hover:bg-gray-300'
          }`}
        >
          <span>{market.icon}</span>
          {market.label}
        </button>
      ))}
    </div>
  );

  const TimeframeSelector = () => (
    <div className="flex gap-2 mb-4 px-6">
      {[
        { key: '1d', label: 'Daily' },
        { key: '4h', label: '4 Hour' },
        { key: '1h', label: '1 Hour' }
      ].map(tf => (
        <button
          key={tf.key}
          onClick={() => setSelectedTimeframe(tf.key)}
          className={`px-3 py-1 rounded text-sm font-medium transition-colors ${
            selectedTimeframe === tf.key
              ? 'bg-blue-500 text-white'
              : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
          }`}
        >
          {tf.label}
        </button>
      ))}
    </div>
  );

  const StrategyCard = () => (
    <div className="bg-gradient-to-r from-blue-50 to-indigo-50 border border-blue-200 rounded-lg p-6 mb-6">
      <h3 className="font-bold text-blue-900 mb-4 flex items-center text-lg">
        <Activity className="w-6 h-6 mr-3" />
        Multi-Timeframe Momentum Strategy
      </h3>
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 text-sm">
        <div className="bg-white p-3 rounded-lg border border-blue-100">
          <div className="font-semibold text-blue-800 mb-2">📊 Trend Analysis</div>
          <div className="space-y-1">
            <div className="flex items-center">
              <div className="w-2 h-2 bg-blue-500 rounded-full mr-2"></div>
              Daily: EMA50 > EMA200
            </div>
            <div className="flex items-center">
              <div className="w-2 h-2 bg-blue-500 rounded-full mr-2"></div>
              4H: Bullish structure
            </div>
          </div>
        </div>
        
        <div className="bg-white p-3 rounded-lg border border-green-100">
          <div className="font-semibold text-green-800 mb-2">🎯 Entry Signals</div>
          <div className="space-y-1">
            <div className="flex items-center">
              <div className="w-2 h-2 bg-green-500 rounded-full mr-2"></div>
              Pullback to EMA50
            </div>
            <div className="flex items-center">
              <div className="w-2 h-2 bg-green-500 rounded-full mr-2"></div>
              RSI > 50
            </div>
            <div className="flex items-center">
              <div className="w-2 h-2 bg-green-500 rounded-full mr-2"></div>
              MACD Bullish Cross
            </div>
          </div>
        </div>
        
        <div className="bg-white p-3 rounded-lg border border-purple-100">
          <div className="font-semibold text-purple-800 mb-2">🛡️ Risk Management</div>
          <div className="space-y-1">
            <div className="flex items-center">
              <div className="w-2 h-2 bg-purple-500 rounded-full mr-2"></div>
              Stop: 1 ATR below swing low
            </div>
            <div className="flex items-center">
              <div className="w-2 h-2 bg-purple-500 rounded-full mr-2"></div>
              Target: 2-3x Risk
            </div>
            <div className="flex items-center">
              <div className="w-2 h-2 bg-purple-500 rounded-full mr-2"></div>
              Volume confirmation
            </div>
          </div>
        </div>
      </div>
    </div>
  );

  const SignalsTable = () => (
    <div className="bg-white rounded-lg shadow-lg overflow-hidden">
      <div className="bg-gray-50 px-6 py-4 border-b flex justify-between items-center">
        <div>
          <h2 className="text-xl font-bold text-gray-900">Live Trading Signals</h2>
          <p className="text-sm text-gray-500">
            Last updated: {lastUpdate.toLocaleTimeString()}
          </p>
          {apiConnected && (
            <p className="text-xs text-green-600 flex items-center gap-1">
              <div className="w-2 h-2 bg-green-500 rounded-full"></div>
              Connected to FastAPI Backend
            </p>
          )}
          {error && (
            <p className="text-xs text-orange-600 flex items-center gap-1">
              <div className="w-2 h-2 bg-orange-500 rounded-full"></div>
              Using mock data (API offline)
            </p>
          )}
        </div>
        <button
          onClick={refreshData}
          disabled={loading}
          className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 transition-colors"
        >
          <div className={`w-4 h-4 border-2 border-white border-t-transparent rounded-full ${loading ? 'animate-spin' : ''}`}></div>
          Refresh
        </button>
      </div>
      
      <TimeframeSelector />
      
      <div className="overflow-x-auto">
        <table className="w-full">
          <thead className="bg-gray-100">
            <tr>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Symbol</th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Price</th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Change</th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Daily Trend</th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">4H Trend</th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">RSI</th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">MACD</th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Volume</th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Signal</th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Confidence</th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Entry</th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Stop Loss</th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Target</th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">R:R</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200">
            {currentData.map((item, index) => (
              <tr key={index} className="hover:bg-gray-50 transition-colors">
                <td className="px-6 py-4 whitespace-nowrap">
                  <div className="font-medium text-gray-900">{item.symbol}</div>
                  <div className="text-xs text-gray-500">
                    S: ${item.support?.toLocaleString() || 'N/A'} | R: ${item.resistance?.toLocaleString() || 'N/A'}
                  </div>
                </td>
                <td className="px-6 py-4 whitespace-nowrap">
                  <div className="font-medium text-gray-900">${item.price?.toLocaleString()}</div>
                </td>
                <td className="px-6 py-4 whitespace-nowrap">
                  <div className={`font-medium ${(item.change || 0) >= 0 ? 'text-green-600' : 'text-red-600'}`}>
                    {(item.change || 0) >= 0 ? '+' : ''}{(item.change || 0).toFixed(2)}
                  </div>
                  <div className={`text-xs ${(item.changePercent || 0) >= 0 ? 'text-green-500' : 'text-red-500'}`}>
                    {(item.changePercent || 0) >= 0 ? '+' : ''}{(item.changePercent || 0).toFixed(2)}%
                  </div>
                </td>
                <td className="px-6 py-4 whitespace-nowrap">
                  <div className="flex items-center gap-2">
                    {getTrendIcon(item.daily?.trend || 'SIDEWAYS')}
                    <div className="text-xs">
                      <div>RSI: {item.daily?.rsi?.toFixed(1) || 'N/A'}</div>
                      <div>MACD: {item.daily?.macd?.toFixed(2) || 'N/A'}</div>
                    </div>
                  </div>
                </td>
                <td className="px-6 py-4 whitespace-nowrap">
                  <div className="flex items-center gap-2">
                    {getTrendIcon(item.fourHour?.trend || 'SIDEWAYS')}
                    <div className="text-xs">
                      <div>RSI: {item.fourHour?.rsi?.toFixed(1) || 'N/A'}</div>
                      <div className={`${item.fourHour?.bullishPattern ? 'text-green-600' : 'text-gray-500'}`}>
                        {item.fourHour?.bullishPattern ? '✓ Pattern' : '✗ Pattern'}
                      </div>
                    </div>
                  </div>
                </td>
                <td className="px-6 py-4 whitespace-nowrap">
                  <div className="text-sm">
                    <div className={`font-medium ${(item.daily?.rsi || 0) > 50 ? 'text-green-600' : 'text-red-600'}`}>
                      {item.daily?.rsi?.toFixed(1) || 'N/A'}
                    </div>
                    <div className="text-xs text-gray-500">
                      4H: {item.fourHour?.rsi?.toFixed(1) || 'N/A'}
                    </div>
                  </div>
                </td>
                <td className="px-6 py-4 whitespace-nowrap">
                  <div className="text-sm">
                    <div className={`font-medium ${(item.daily?.macdHist || 0) > 0 ? 'text-green-600' : 'text-red-600'}`}>
                      {item.daily?.macd?.toFixed(2) || 'N/A'}
                    </div>
                    <div className="text-xs text-gray-500">
                      Hist: {item.daily?.macdHist?.toFixed(2) || 'N/A'}
                    </div>
                  </div>
                </td>
                <td className="px-6 py-4 whitespace-nowrap">
                  <div className="flex items-center gap-2">
                    <div className={`w-3 h-3 rounded-full ${(item.volumeRatio || 0) > 1.1 ? 'bg-green-400' : 'bg-gray-400'}`}></div>
                    <div className="text-sm">
                      <div className="font-medium">{((item.volumeRatio || 0) * 100).toFixed(0)}%</div>
                      <div className="text-xs text-gray-500">vs avg</div>
                    </div>
                  </div>
                </td>
                <td className="px-6 py-4 whitespace-nowrap">
                  <span className={`px-3 py-1 rounded-full text-xs font-medium border ${getSignalColor(item.signal)}`}>
                    {item.signal}
                  </span>
                </td>
                <td className="px-6 py-4 whitespace-nowrap">
                  <span className={`px-2 py-1 rounded text-xs font-medium ${getConfidenceColor(item.confidence)}`}>
                    {((item.confidence || 0) * 100).toFixed(0)}%
                  </span>
                </td>
                <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-blue-600">
                  {item.entry ? `$${item.entry.toLocaleString()}` : '-'}
                </td>
                <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-red-600">
                  {item.stopLoss ? `$${item.stopLoss.toLocaleString()}` : '-'}
                </td>
                <td className="px-6 py-4 whitespace-nowrap text-sm">
                  {item.target1 ? (
                    <div>
                      <div className="text-green-600 font-medium">${item.target1.toLocaleString()}</div>
                      <div className="text-xs text-gray-500">${item.target2?.toLocaleString() || 'N/A'}</div>
                    </div>
                  ) : '-'}
                </td>
                <td className="px-6 py-4 whitespace-nowrap text-sm font-medium">
                  {item.riskReward || '-'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );

  const StatsCards = () => {
    const buySignals = currentData.filter(item => item.signal === 'BUY').length;
    const watchSignals = currentData.filter(item => item.signal === 'WATCH').length;
    const avgRiskReward = currentData
      .filter(item => item.riskReward)
      .map(item => parseFloat(item.riskReward.split(':')[1]))
      .reduce((a, b) => a + b, 0) / currentData.filter(item => item.riskReward).length || 0;
    const avgConfidence = currentData.length > 0 ? 
      (currentData.reduce((sum, item) => sum + (item.confidence || 0), 0) / currentData.length * 100) : 0;

    return (
      <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-6">
        <div className="bg-white p-6 rounded-lg shadow-lg border-l-4 border-green-500">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-gray-600 text-sm font-medium">Buy Signals</p>
              <p className="text-3xl font-bold text-green-600">{buySignals}</p>
              <p className="text-xs text-gray-500 mt-1">Active opportunities</p>
            </div>
            <Target className="w-12 h-12 text-green-600 opacity-20" />
          </div>
        </div>
        
        <div className="bg-white p-6 rounded-lg shadow-lg border-l-4 border-yellow-500">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-gray-600 text-sm font-medium">Watch List</p>
              <p className="text-3xl font-bold text-yellow-600">{watchSignals}</p>
              <p className="text-xs text-gray-500 mt-1">Potential setups</p>
            </div>
            <AlertCircle className="w-12 h-12 text-yellow-600 opacity-20" />
          </div>
        </div>
        
        <div className="bg-white p-6 rounded-lg shadow-lg border-l-4 border-blue-500">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-gray-600 text-sm font-medium">Avg Risk:Reward</p>
              <p className="text-3xl font-bold text-blue-600">1:{avgRiskReward.toFixed(1)}</p>
              <p className="text-xs text-gray-500 mt-1">Risk management</p>
            </div>
            <Shield className="w-12 h-12 text-blue-600 opacity-20" />
          </div>
        </div>
        
        <div className="bg-white p-6 rounded-lg shadow-lg border-l-4 border-purple-500">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-gray-600 text-sm font-medium">Avg Confidence</p>
              <p className="text-3xl font-bold text-purple-600">{avgConfidence.toFixed(0)}%</p>
              <p className="text-xs text-gray-500 mt-1">Signal strength</p>
            </div>
            <Activity className="w-12 h-12 text-purple-600 opacity-20" />
          </div>
        </div>
      </div>
    );
  };

  return (
    <div className="min-h-screen bg-gray-100 p-4">
      <div className="max-w-7xl mx-auto">
        <div className="bg-gradient-to-r from-blue-600 to-indigo-700 rounded-lg shadow-lg p-6 mb-6 text-white">
          <div className="flex justify-between items-center">
            <div>
              <h1 className="text-3xl font-bold mb-2">Advanced Trading Strategy Dashboard</h1>
              <p className="text-blue-100">Multi-timeframe momentum strategy with EMA, RSI, MACD, and volume confirmation</p>
              <div className="flex items-center gap-4 mt-3 text-sm">
                <div className="flex items-center gap-1">
                  <Clock className="w-4 h-4" />
                  Real-time data from yfinance
                </div>
                <div className="flex items-center gap-1">
                  <Activity className="w-4 h-4" />
                  Multi-timeframe analysis
                </div>
                <div className={`flex items-center gap-1 px-2 py-1 rounded text-xs ${
                  apiConnected ? 'bg-green-100 text-green-800' : 'bg-orange-100 text-orange-800'
                }`}>
                  API: {apiConnected ? 'Connected' : 'Offline'}
                </div>
              </div>
            </div>
            <div className="text-right">
              <div className="text-2xl font-bold">{currentData.length}</div>
              <div className="text-blue-200 text-sm">Assets monitored</div>
            </div>
          </div>
        </div>
        
        <StrategyCard />
        <MarketSelector />
        
        {loading ? (
          <div className="flex justify-center items-center h-64 bg-white rounded-lg shadow-lg">
            <div className="text-center">
              <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600 mx-auto mb-4"></div>
              <p className="text-gray-600">Fetching latest market data...</p>
              <p className="text-sm text-gray-500 mt-2">
                {apiConnected ? 'Loading from FastAPI backend...' : 'Loading mock data...'}
              </p>
            </div>
          </div>
        ) : error && !apiConnected ? (
          <div className="bg-orange-50 border border-orange-200 rounded-lg p-6 mb-6">
            <div className="flex items-center gap-3 mb-4">
              <AlertCircle className="w-6 h-6 text-orange-600" />
              <h3 className="text-lg font-semibold text-orange-800">API Connection Notice</h3>
            </div>
            <p className="text-orange-700 mb-4">
              FastAPI backend is not running. Dashboard is showing mock data for demonstration.
            </p>
            <div className="text-sm text-orange-600">
              <p className="mb-2"><strong>To connect to real data:</strong></p>
              <ol className="list-decimal list-inside space-y-1">
                <li>Run: <code className="bg-orange-100 px-1 rounded">python main.py</code></li>
                <li>Ensure API is running on http://localhost:8000</li>
                <li>Refresh this page</li>
              </ol>
            </div>
          </div>
        ) : null}
        
        <StatsCards />
        <SignalsTable />
      </div>
    </div>
  );
};

export default TradingStrategyDashboard;