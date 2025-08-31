import React, { useState, useEffect } from 'react';
import { TrendingUp, TrendingDown, AlertCircle, Target, Shield, Activity, Clock, BarChart3, Award, ChevronLeft, ChevronRight } from 'lucide-react';

const TradingStrategyDashboard = () => {
  const [selectedMarket, setSelectedMarket] = useState('nasdaq');
  const [selectedTimeframe, setSelectedTimeframe] = useState('1d');
  const [currentData, setCurrentData] = useState([]);
  const [loading, setLoading] = useState(false);
  const [lastUpdate, setLastUpdate] = useState(new Date());
  const [apiConnected, setApiConnected] = useState(false);
  const [error, setError] = useState(null);
  const [backtestResults, setBacktestResults] = useState(null);
  const [backtestLoading, setBacktestLoading] = useState(false);
  
  // Pagination states
  const [signalsPagination, setSignalsPagination] = useState({
    current_page: 1,
    per_page: 10,
    total_records: 0,
    total_pages: 0,
    has_next: false,
    has_prev: false
  });
  
  const [backtestPagination, setBacktestPagination] = useState({
    current_page: 1,
    per_page: 10
  });

  // API Configuration
  const API_BASE_URL = 'http://localhost:8000';

  // API integration function with pagination
  const fetchMarketData = async (market, page = 1) => {
    try {
      setLoading(true);
      setError(null);
      
      const response = await fetch(`${API_BASE_URL}/signals/${market}?page=${page}&per_page=10`);
      
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      
      const data = await response.json();
      setApiConnected(true);
      
      if (data.pagination) {
        setSignalsPagination(data.pagination);
        return data.data;
      }
      
      return data;
      
    } catch (error) {
      console.error('API Error:', error);
      setApiConnected(false);
      setError(`Failed to connect to API: ${error.message}`);
      
      setSignalsPagination({
        current_page: page,
        per_page: 10,
        total_records: 0,
        total_pages: 0,
        has_next: false,
        has_prev: false
      });
      
      return [];
    } finally {
      setLoading(false);
    }
  };
  
  // Fetch backtest results from FastAPI
  const fetchBacktestResults = async (market) => {
    try {
      setBacktestLoading(true);
      const response = await fetch(`${API_BASE_URL}/backtest/batch?market=${market}&period=1y&interval=1d`);
      if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
      const data = await response.json();
      setBacktestResults(data);
    } catch (err) {
      console.error('Backtest API Error:', err);
      setBacktestResults(null);
    } finally {
      setBacktestLoading(false);
    }
  };

  // Load data when market changes
  useEffect(() => {
    const loadData = async () => {
      const data = await fetchMarketData(selectedMarket, 1);
      setCurrentData(data);
      setLastUpdate(new Date());
    };
    
    loadData();
  }, [selectedMarket]);

  // Load backtest data when market changes
  useEffect(() => {
    fetchBacktestResults(selectedMarket);
    setBacktestPagination({ current_page: 1, per_page: 10 });
  }, [selectedMarket]);

  // Refresh data function
  const refreshData = async () => {
    const data = await fetchMarketData(selectedMarket, signalsPagination.current_page);
    setCurrentData(data);
    setLastUpdate(new Date());
  };

  // Handle signals pagination
  const handleSignalsPageChange = async (newPage) => {
    const data = await fetchMarketData(selectedMarket, newPage);
    setCurrentData(data);
  };

  // Handle backtest pagination
  const handleBacktestPageChange = (newPage) => {
    setBacktestPagination({ ...backtestPagination, current_page: newPage });
  };

  // Get paginated backtest results
  const getPaginatedBacktestResults = () => {
    if (!backtestResults?.symbol_results) return [];
    
    const { current_page, per_page } = backtestPagination;
    const start = (current_page - 1) * per_page;
    const end = start + per_page;
    
    return backtestResults.symbol_results.slice(start, end);
  };

  // Calculate backtest pagination info
  const getBacktestPaginationInfo = () => {
    const total = backtestResults?.symbol_results?.length || 0;
    const { current_page, per_page } = backtestPagination;
    
    return {
      current_page,
      per_page,
      total_records: total,
      total_pages: Math.ceil(total / per_page),
      has_next: current_page * per_page < total,
      has_prev: current_page > 1
    };
  };

  // Pagination Component
  const Pagination = ({ pagination, onPageChange, disabled = false }) => {
    const { current_page, total_pages, has_prev, has_next } = pagination;
    
    const getVisiblePages = () => {
      const pages = [];
      const start = Math.max(1, current_page - 2);
      const end = Math.min(total_pages, current_page + 2);
      
      for (let i = start; i <= end; i++) {
        pages.push(i);
      }
      return pages;
    };

    if (total_pages <= 1) return null;

    return (
      <div className="flex items-center justify-between px-6 py-4 bg-gray-50 border-t">
        <div className="text-sm text-gray-700">
          Showing page {current_page} of {total_pages} ({pagination.total_records} total records)
        </div>
        
        <div className="flex items-center space-x-2">
          <button
            onClick={() => onPageChange(current_page - 1)}
            disabled={!has_prev || disabled}
            className={`px-3 py-2 text-sm font-medium rounded-md ${
              !has_prev || disabled
                ? 'bg-gray-100 text-gray-400 cursor-not-allowed'
                : 'bg-white text-gray-700 border border-gray-300 hover:bg-gray-50'
            }`}
          >
            <ChevronLeft className="w-4 h-4" />
          </button>

          {getVisiblePages().map((page) => (
            <button
              key={page}
              onClick={() => onPageChange(page)}
              disabled={disabled}
              className={`px-3 py-2 text-sm font-medium rounded-md ${
                page === current_page
                  ? 'bg-blue-600 text-white'
                  : disabled
                  ? 'bg-gray-100 text-gray-400 cursor-not-allowed'
                  : 'bg-white text-gray-700 border border-gray-300 hover:bg-gray-50'
              }`}
            >
              {page}
            </button>
          ))}

          <button
            onClick={() => onPageChange(current_page + 1)}
            disabled={!has_next || disabled}
            className={`px-3 py-2 text-sm font-medium rounded-md ${
              !has_next || disabled
                ? 'bg-gray-100 text-gray-400 cursor-not-allowed'
                : 'bg-white text-gray-700 border border-gray-300 hover:bg-gray-50'
            }`}
          >
            <ChevronRight className="w-4 h-4" />
          </button>
        </div>
      </div>
    );
  };

  const getSignalColor = (signal) => {
    switch(signal) {
      case 'BUY': return 'text-green-600 bg-green-100 border-green-200';
      case 'STRONG_WATCH': return 'text-blue-600 bg-blue-100 border-blue-200';
      case 'WATCH': return 'text-yellow-600 bg-yellow-100 border-yellow-200';
      case 'SELL': return 'text-red-600 bg-red-100 border-red-200';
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
    <div className="bg-gradient-to-r from-emerald-50 to-teal-50 border border-emerald-200 rounded-lg p-6 mb-6">
      <h3 className="font-bold text-emerald-900 mb-4 flex items-center text-lg">
        <Activity className="w-6 h-6 mr-3" />
        High Accuracy Momentum Strategy
      </h3>
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 text-sm">
        <div className="bg-white p-3 rounded-lg border border-emerald-100">
          <div className="font-semibold text-emerald-800 mb-2">🎯 Strict Entry Criteria</div>
          <div className="space-y-1">
            <div className="flex items-center">
              <div className="w-2 h-2 bg-emerald-500 rounded-full mr-2"></div>
              EMA20 > EMA50 > EMA200
            </div>
            <div className="flex items-center">
              <div className="w-2 h-2 bg-emerald-500 rounded-full mr-2"></div>
              RSI: 55-75 (optimal zone)
            </div>
            <div className="flex items-center">
              <div className="w-2 h-2 bg-emerald-500 rounded-full mr-2"></div>
              Volume surge: >30% avg
            </div>
          </div>
        </div>
        
        <div className="bg-white p-3 rounded-lg border border-blue-100">
          <div className="font-semibold text-blue-800 mb-2">📊 Multi-Factor Analysis</div>
          <div className="space-y-1">
            <div className="flex items-center">
              <div className="w-2 h-2 bg-blue-500 rounded-full mr-2"></div>
              MACD bullish acceleration
            </div>
            <div className="flex items-center">
              <div className="w-2 h-2 bg-blue-500 rounded-full mr-2"></div>
              Stochastic not overbought
            </div>
            <div className="flex items-center">
              <div className="w-2 h-2 bg-blue-500 rounded-full mr-2"></div>
              Bollinger position check
            </div>
          </div>
        </div>
        
        <div className="bg-white p-3 rounded-lg border border-purple-100">
          <div className="font-semibold text-purple-800 mb-2">🛡️ Enhanced Risk Control</div>
          <div className="space-y-1">
            <div className="flex items-center">
              <div className="w-2 h-2 bg-purple-500 rounded-full mr-2"></div>
              2% position sizing
            </div>
            <div className="flex items-center">
              <div className="w-2 h-2 bg-purple-500 rounded-full mr-2"></div>
              3:1 minimum R:R
            </div>
            <div className="flex items-center">
              <div className="w-2 h-2 bg-purple-500 rounded-full mr-2"></div>
              Dynamic stop losses
            </div>
          </div>
        </div>
        
        <div className="bg-white p-3 rounded-lg border border-amber-100">
          <div className="font-semibold text-amber-800 mb-2">⚡ High Performance</div>
          <div className="space-y-1">
            <div className="flex items-center">
              <div className="w-2 h-2 bg-amber-500 rounded-full mr-2"></div>
              85%+ confidence for BUY
            </div>
            <div className="flex items-center">
              <div className="w-2 h-2 bg-amber-500 rounded-full mr-2"></div>
              Quality filtering system
            </div>
            <div className="flex items-center">
              <div className="w-2 h-2 bg-amber-500 rounded-full mr-2"></div>
              Max 20-day holding
            </div>
          </div>
        </div>
      </div>
      
      <div className="mt-4 p-3 bg-emerald-100 rounded-lg border border-emerald-200">
        <div className="text-sm text-emerald-800">
          <strong>Strategy Goal:</strong> Higher win rate (70%+) with superior risk-adjusted returns through strict filtering and institutional-grade risk management.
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
            Last updated: {lastUpdate.toLocaleTimeString()} | 
            Showing {signalsPagination.total_records} total signals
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
              API offline - Please start backend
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
            {currentData.length > 0 ? currentData.map((item, index) => (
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
            )) : (
              <tr>
                <td colSpan={14} className="px-6 py-8 text-center text-gray-500">
                  {loading ? 'Loading data...' : 'No signals available. Please ensure the FastAPI backend is running.'}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      
      <Pagination 
        pagination={signalsPagination} 
        onPageChange={handleSignalsPageChange}
        disabled={loading}
      />
    </div>
  );

  // Backtest Results Section
  const BacktestResultsSection = () => {
    if (backtestLoading) {
      return (
        <div className="bg-white rounded-lg shadow-lg p-8 mt-8">
          <div className="flex justify-center items-center">
            <div className="text-center">
              <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600 mx-auto mb-4"></div>
              <p className="text-gray-600">Running backtest analysis...</p>
            </div>
          </div>
        </div>
      );
    }

    if (!backtestResults) {
      return (
        <div className="bg-white rounded-lg shadow-lg p-8 mt-8">
          <div className="text-center text-gray-500">
            <BarChart3 className="w-12 h-12 mx-auto mb-4 opacity-50" />
            <p>No backtest results available</p>
            <button 
              onClick={() => fetchBacktestResults(selectedMarket)}
              className="mt-4 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700"
            >
              Run Backtest
            </button>
          </div>
        </div>
      );
    }

    const { market_info, summary } = backtestResults;

    return (
      <div className="mt-8 space-y-6">
        {/* Market Summary Card */}
        <div className="bg-gradient-to-r from-purple-50 to-indigo-50 border border-purple-200 rounded-lg p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-xl font-bold text-purple-900 flex items-center gap-2">
              <BarChart3 className="w-6 h-6" />
              Backtest Results - {market_info?.name?.toUpperCase() || selectedMarket.toUpperCase()}
            </h2>
            <div className="text-sm text-purple-600">
              Period: {market_info?.period || '1y'} | Interval: {market_info?.interval || '1d'}
            </div>
          </div>
          
          <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-4">
            <div className="bg-white p-4 rounded-lg border border-purple-100">
              <div className="text-xs text-gray-500 mb-1">Total Processed</div>
              <div className="text-2xl font-bold text-purple-900">{summary?.total_processed || 0}</div>
            </div>
            <div className="bg-white p-4 rounded-lg border border-green-100">
              <div className="text-xs text-gray-500 mb-1">Successful</div>
              <div className="text-2xl font-bold text-green-600">{summary?.successful_backtests || 0}</div>
            </div>
            <div className="bg-white p-4 rounded-lg border border-blue-100">
              <div className="text-xs text-gray-500 mb-1">Total Trades</div>
              <div className="text-2xl font-bold text-blue-600">{summary?.total_trades || 0}</div>
            </div>
            <div className="bg-white p-4 rounded-lg border border-yellow-100">
              <div className="text-xs text-gray-500 mb-1">Avg Win Rate</div>
              <div className="text-2xl font-bold text-yellow-600">{summary?.avg_win_rate?.toFixed(1) || 0}%</div>
            </div>
            <div className="bg-white p-4 rounded-lg border border-green-100">
              <div className="text-xs text-gray-500 mb-1">Avg Return</div>
              <div className="text-2xl font-bold text-green-600">{summary?.avg_total_return?.toFixed(1) || 0}%</div>
            </div>
            <div className="bg-white p-4 rounded-lg border border-red-100">
              <div className="text-xs text-gray-500 mb-1">Max Drawdown</div>
              <div className="text-2xl font-bold text-red-600">{((summary?.avg_max_drawdown || 0) * 100).toFixed(1)}%</div>
            </div>
          </div>

          {/* Best and Worst Performers */}
          {summary?.best_performer && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-4">
              <div className="bg-green-50 border border-green-200 rounded-lg p-4">
                <div className="flex items-center gap-2 mb-2">
                  <Award className="w-5 h-5 text-green-600" />
                  <h3 className="font-semibold text-green-800">Best Performer</h3>
                </div>
                <div className="text-2xl font-bold text-green-900">{summary.best_performer.symbol}</div>
                <div className="text-sm text-green-700">
                  Return: {summary.best_performer.total_return?.toFixed(1)}% | 
                  Win Rate: {summary.best_performer.win_rate?.toFixed(1)}% |
                  Trades: {summary.best_performer.trades}
                </div>
              </div>
              <div className="bg-red-50 border border-red-200 rounded-lg p-4">
                <div className="flex items-center gap-2 mb-2">
                  <TrendingDown className="w-5 h-5 text-red-600" />
                  <h3 className="font-semibold text-red-800">Worst Performer</h3>
                </div>
                <div className="text-2xl font-bold text-red-900">{summary.worst_performer?.symbol}</div>
                <div className="text-sm text-red-700">
                  Return: {summary.worst_performer?.total_return?.toFixed(1)}% | 
                  Win Rate: {summary.worst_performer?.win_rate?.toFixed(1)}% |
                  Trades: {summary.worst_performer?.trades}
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Individual Symbol Results Table */}
        <div className="bg-white rounded-lg shadow-lg overflow-hidden">
          <div className="bg-gray-50 px-6 py-4 border-b flex justify-between items-center">
            <h3 className="text-lg font-bold text-gray-900">Individual Symbol Performance</h3>
            <div className="text-sm text-gray-500">
              {getBacktestPaginationInfo().total_records} symbols analyzed | 
              Page {getBacktestPaginationInfo().current_page} of {getBacktestPaginationInfo().total_pages}
            </div>
          </div>
          
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-gray-100">
                <tr>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Symbol</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Total Trades</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Wins</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Losses</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Win Rate %</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Total Return</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Max Drawdown</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Profit Factor</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Data Points</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {getPaginatedBacktestResults().length > 0 ? getPaginatedBacktestResults().map((result, index) => (
                  <tr key={index} className="hover:bg-gray-50 transition-colors">
                    <td className="px-6 py-4 whitespace-nowrap font-medium text-gray-900">
                      {result.symbol}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                      {result.trades || 0}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-green-600">
                      {result.wins || 0}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-red-600">
                      {result.losses || 0}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm">
                      <span className={`px-2 py-1 rounded text-xs font-medium ${
                        (result.win_rate || 0) >= 70 ? 'bg-green-100 text-green-800' :
                        (result.win_rate || 0) >= 50 ? 'bg-yellow-100 text-yellow-800' :
                        'bg-red-100 text-red-800'
                      }`}>
                        {result.win_rate?.toFixed(1) || '0.0'}%
                      </span>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm">
                      <span className={`font-medium ${
                        (result.total_return || 0) >= 0 ? 'text-green-600' : 'text-red-600'
                      }`}>
                        {(result.total_return || 0) >= 0 ? '+' : ''}{result.total_return?.toFixed(1) || '0.0'}%
                      </span>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-purple-600 font-medium">
                      {((result.max_drawdown || 0) * 100).toFixed(1)}%
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-blue-600 font-medium">
                      {result.profit_factor && result.profit_factor !== Infinity ? result.profit_factor.toFixed(2) : 'N/A'}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                      {result.data_points || 0}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <span className={`px-2 py-1 rounded-full text-xs font-medium ${
                        result.status === 'success' 
                          ? 'bg-green-100 text-green-800' 
                          : 'bg-red-100 text-red-800'
                      }`}>
                        {result.status || 'unknown'}
                      </span>
                    </td>
                  </tr>
                )) : (
                  <tr>
                    <td colSpan={10} className="px-6 py-8 text-center text-gray-500">
                      {backtestLoading ? 'Loading backtest data...' : 'No backtest results available'}
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
          
          {/* Pagination for Backtest Results */}
          <Pagination 
            pagination={getBacktestPaginationInfo()} 
            onPageChange={handleBacktestPageChange}
            disabled={backtestLoading}
          />
        </div>

        {/* Errors Section */}
        {backtestResults?.errors && backtestResults.errors.length > 0 && (
          <div className="bg-red-50 border border-red-200 rounded-lg p-6">
            <h3 className="text-lg font-semibold text-red-800 mb-4 flex items-center gap-2">
              <AlertCircle className="w-5 h-5" />
              Failed Backtests ({backtestResults.errors.length})
            </h3>
            <div className="space-y-2">
              {backtestResults.errors.map((error, index) => (
                <div key={index} className="flex justify-between items-center bg-white p-3 rounded border border-red-100">
                  <span className="font-medium text-red-900">{error.symbol}</span>
                  <span className="text-sm text-red-600">{error.error}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    );
  };

  const StatsCards = () => {
    const buySignals = currentData.filter(item => item.signal === 'BUY').length;
    const strongWatchSignals = currentData.filter(item => item.signal === 'STRONG_WATCH').length;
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
              <p className="text-xs text-gray-500 mt-1">High confidence (85%+)</p>
            </div>
            <Target className="w-12 h-12 text-green-600 opacity-20" />
          </div>
        </div>
        
        <div className="bg-white p-6 rounded-lg shadow-lg border-l-4 border-blue-500">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-gray-600 text-sm font-medium">Strong Watch</p>
              <p className="text-3xl font-bold text-blue-600">{strongWatchSignals}</p>
              <p className="text-xs text-gray-500 mt-1">Quality setups (75%+)</p>
            </div>
            <Activity className="w-12 h-12 text-blue-600 opacity-20" />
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
        
        <div className="bg-white p-6 rounded-lg shadow-lg border-l-4 border-purple-500">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-gray-600 text-sm font-medium">Avg Risk:Reward</p>
              <p className="text-3xl font-bold text-purple-600">1:{avgRiskReward.toFixed(1)}</p>
              <p className="text-xs text-gray-500 mt-1">Min 3:1 target</p>
            </div>
            <Shield className="w-12 h-12 text-purple-600 opacity-20" />
          </div>
        </div>
      </div>
    );
  };

  return (
    <div className="min-h-screen bg-gray-100 p-4">
      <div className="max-w-7xl mx-auto">
        <div className="bg-gradient-to-r from-emerald-600 to-teal-700 rounded-lg shadow-lg p-6 mb-6 text-white">
          <div className="flex justify-between items-center">
            <div>
              <h1 className="text-3xl font-bold mb-2">High Accuracy Trading Strategy Dashboard</h1>
              <p className="text-emerald-100">Multi-timeframe momentum strategy with strict filtering and institutional-grade risk management</p>
              <div className="flex items-center gap-4 mt-3 text-sm">
                <div className="flex items-center gap-1">
                  <Clock className="w-4 h-4" />
                  Real-time data from Yahoo Finance
                </div>
                <div className="flex items-center gap-1">
                  <Activity className="w-4 h-4" />
                  High accuracy filtering (85%+ for BUY)
                </div>
                <div className="flex items-center gap-1">
                  <Shield className="w-4 h-4" />
                  3:1 minimum risk/reward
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
              <div className="text-emerald-200 text-sm">Assets monitored</div>
              <div className="text-sm text-emerald-100 mt-1">
                Page {signalsPagination.current_page} of {signalsPagination.total_pages}
              </div>
            </div>
          </div>
        </div>
        
        <StrategyCard />
        <MarketSelector />
        
        {loading ? (
          <div className="flex justify-center items-center h-64 bg-white rounded-lg shadow-lg">
            <div className="text-center">
              <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-emerald-600 mx-auto mb-4"></div>
              <p className="text-gray-600">Fetching latest market data...</p>
              <p className="text-sm text-gray-500 mt-2">
                {apiConnected ? 'Loading from FastAPI backend...' : 'Connecting to API...'}
              </p>
            </div>
          </div>
        ) : error && !apiConnected ? (
          <div className="bg-orange-50 border border-orange-200 rounded-lg p-6 mb-6">
            <div className="flex items-center gap-3 mb-4">
              <AlertCircle className="w-6 h-6 text-orange-600" />
              <h3 className="text-lg font-semibold text-orange-800">API Connection Required</h3>
            </div>
            <p className="text-orange-700 mb-4">
              FastAPI backend is not running. Please start the backend to access real-time trading signals.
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
        <BacktestResultsSection />
      </div>
    </div>
  );
};

export default TradingStrategyDashboard;