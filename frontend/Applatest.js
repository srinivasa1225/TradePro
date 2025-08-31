import React, { useState, useEffect } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, BarChart, Bar, PieChart, Pie, Cell } from 'recharts';
import { TrendingUp, TrendingDown, Activity, DollarSign, Target, AlertTriangle, Clock, BarChart3, RefreshCw, Bell, Settings, Wifi, WifiOff, Bitcoin, Layers, Globe, TrendingDownIcon } from 'lucide-react';

// API Configuration
const API_BASE_URL = 'http://localhost:8000/api';

// API Service
class TradingAPI {
  static async request(endpoint, options = {}) {
    try {
      const response = await fetch(`${API_BASE_URL}${endpoint}`, {
        headers: {
          'Content-Type': 'application/json',
          ...options.headers,
        },
        ...options,
      });

      if (!response.ok) {
        throw new Error(`API Error: ${response.status} - ${response.statusText}`);
      }

      return await response.json();
    } catch (error) {
      console.error(`API request failed for ${endpoint}:`, error);
      throw error;
    }
  }

  static async getSignals(timeframe, minConfidence = 0.7, limit = 20, assetClass = 'nasdaq100') {
    return this.request(`/signals/${timeframe}?min_confidence=${minConfidence}&limit=${limit}&asset_class=${assetClass}`);
  }

  static async getBacktestResults(timeframe, limit = 15, assetClass = 'nasdaq100') {
    return this.request(`/backtest/${timeframe}?limit=${limit}&asset_class=${assetClass}`);
  }

  static async getSymbolAnalysis(symbol) {
    return this.request(`/analysis/${symbol}`);
  }

  static async getDashboardSummary(assetClass = 'nasdaq100') {
    return this.request(`/dashboard/summary?asset_class=${assetClass}`);
  }

  static async getMarketOverview() {
    return this.request('/market/overview');
  }

  static async getLiveSignal(symbol, timeframe) {
    return this.request(`/signals/live/${symbol}?timeframe=${timeframe}`);
  }

  static async getHealthCheck() {
    return this.request('/health');
  }
}

const TradingDashboard = () => {
  const [activeTab, setActiveTab] = useState('signals');
  const [timeframe, setTimeframe] = useState('1d');
  const [assetClass, setAssetClass] = useState('crypto');
  const [signals, setSignals] = useState([]);
  const [backtestResults, setBacktestResults] = useState([]);
  const [summary, setSummary] = useState({
    active_signals: 0,
    high_confidence_signals: 0,
    weekly_signals_count: 0,
    avg_accuracy: 0,
    top_performers: [],
    market_overview: {}
  });
  const [selectedSymbol, setSelectedSymbol] = useState('');
  const [symbolAnalysis, setSymbolAnalysis] = useState(null);
  const [loading, setLoading] = useState(false);
  const [lastUpdated, setLastUpdated] = useState(new Date());
  const [connectionStatus, setConnectionStatus] = useState('connected');
  const [error, setError] = useState(null);

  const timeframes = [
    { value: '1wk', label: 'Weekly', color: 'bg-purple-500' },
    { value: '1d', label: '1 Day', color: 'bg-blue-500' },
    { value: '4h', label: '4 Hour', color: 'bg-green-500' },
    { value: '1h', label: '1 Hour', color: 'bg-orange-500' }
  ];

  const assetClasses = [
    { value: 'crypto', label: 'Crypto Top 50', icon: Bitcoin, color: 'bg-orange-500', textColor: 'text-orange-600' },
    { value: 'nasdaq100', label: 'NASDAQ 100', icon: TrendingUp, color: 'bg-blue-500', textColor: 'text-blue-600' },
    { value: 'forex', label: 'Forex Pairs', icon: Globe, color: 'bg-green-500', textColor: 'text-green-600' },
    { value: 'etfs', label: 'Top ETFs', icon: Layers, color: 'bg-purple-500', textColor: 'text-purple-600' },
    { value: 'nifty50', label: 'NIFTY 50', icon: BarChart3, color: 'bg-indigo-500', textColor: 'text-indigo-600' }
  ];

  const cryptoMajors = [
    'BTC-USD', 'ETH-USD', 'BNB-USD', 'SOL-USD', 'XRP-USD', 'ADA-USD', 
    'DOGE-USD', 'AVAX-USD', 'SHIB-USD', 'DOT-USD', 'LINK-USD', 'MATIC-USD'
  ];

  // Initialize dashboard
  useEffect(() => {
    initializeDashboard();
    
    // Set up periodic refresh every 5 minutes
    const interval = setInterval(() => {
      if (!loading) {
        refreshData();
      }
    }, 300000);

    return () => clearInterval(interval);
  }, []);

  // Fetch data when tab, timeframe, or asset class changes
  useEffect(() => {
    if (activeTab === 'signals') {
      fetchSignals();
    } else if (activeTab === 'backtest') {
      fetchBacktestResults();
    }
    fetchAssetClassSummary();
  }, [activeTab, timeframe, assetClass]);

  const initializeDashboard = async () => {
    try {
      setConnectionStatus('connecting');
      
      // Check API health
      await TradingAPI.getHealthCheck();
      setConnectionStatus('connected');
      
      // Load initial data
      await Promise.all([
        fetchAssetClassSummary(),
        fetchSignals()
      ]);
      
      setError(null);
    } catch (err) {
      console.error('Failed to initialize dashboard:', err);
      setConnectionStatus('disconnected');
      setError('Failed to connect to trading API. Please check if the backend is running.');
    }
  };

  const fetchAssetClassSummary = async () => {
    try {
      const data = await TradingAPI.getDashboardSummary(assetClass);
      setSummary(data);
    } catch (err) {
      console.error('Error fetching asset class summary:', err);
    }
  };

  const fetchSignals = async () => {
    setLoading(true);
    try {
      const data = await TradingAPI.getSignals(timeframe, 0.7, 20, assetClass);
      setSignals(data?.signals || []);
      setError(null);
    } catch (err) {
      console.error('Error fetching signals:', err);
      setError(`Failed to fetch signals for ${assetClass} ${timeframe}`);
      setSignals([]);
    } finally {
      setLoading(false);
    }
  };

  const fetchBacktestResults = async () => {
    setLoading(true);
    try {
      const data = await TradingAPI.getBacktestResults(timeframe, 15, assetClass);
      setBacktestResults(data?.backtest_results || []);
      setError(null);
    } catch (err) {
      console.error('Error fetching backtest results:', err);
      setError(`Failed to fetch backtest results for ${assetClass} ${timeframe}`);
      setBacktestResults([]);
    } finally {
      setLoading(false);
    }
  };

  const fetchSymbolAnalysis = async (symbol) => {
    setSelectedSymbol(symbol);
    setLoading(true);
    try {
      const data = await TradingAPI.getSymbolAnalysis(symbol);
      setSymbolAnalysis(data || null);
      setError(null);
    } catch (err) {
      console.error(`Error fetching analysis for ${symbol}:`, err);
      setError(`Failed to fetch analysis for ${symbol}`);
      setSymbolAnalysis(null);
    } finally {
      setLoading(false);
    }
  };

  const refreshData = async () => {
    try {
      await fetchAssetClassSummary();
      
      if (activeTab === 'signals') {
        await fetchSignals();
      } else if (activeTab === 'backtest') {
        await fetchBacktestResults();
      }
      
      setConnectionStatus('connected');
      setLastUpdated(new Date());
    } catch (err) {
      setConnectionStatus('disconnected');
    }
  };

  const handleRefresh = async () => {
    setLoading(true);
    await refreshData();
    setLoading(false);
  };

  const getSignalColor = (signalType, confidence) => {
    if ((confidence || 0) < 0.6) return 'text-gray-500';
    if (signalType === 'BUY') return 'text-green-600';
    if (signalType === 'SELL') return 'text-red-600';
    return 'text-yellow-600';
  };

  const getSignalBgColor = (signalType, confidence) => {
    if ((confidence || 0) < 0.6) return 'bg-gray-100';
    if (signalType === 'BUY') return 'bg-green-100';
    if (signalType === 'SELL') return 'bg-red-100';
    return 'bg-yellow-100';
  };

  const getBorderColor = (signalType) => {
    if (signalType === 'BUY') return 'border-green-500';
    if (signalType === 'SELL') return 'border-red-500';
    return 'border-yellow-500';
  };

  // Enhanced crypto symbol formatting
  const formatCryptoSymbol = (symbol) => {
    if (symbol.endsWith('-USD')) {
      return symbol.replace('-USD', '');
    }
    return symbol;
  };

  const getCryptoIcon = (symbol) => {
    const crypto = formatCryptoSymbol(symbol);
    const cryptoIcons = {
      'BTC': 'â‚¿',
      'ETH': 'Îž',
      'BNB': 'BNB',
      'SOL': 'â—Ž',
      'ADA': 'â‚³',
      'DOT': 'â—',
      'LINK': 'ðŸ”—',
      'AVAX': 'ðŸ”º',
      'DOGE': 'ðŸ•'
    };
    return cryptoIcons[crypto] || 'â‚¿';
  };

  // Safe formatting functions with null checks
  const formatPercent = (value) => `${((value || 0) * 100).toFixed(2)}%`;
  const formatCurrency = (value, isCrypto = false) => {
    if (isCrypto && value < 1) {
      return `$${(value || 0).toFixed(6)}`;
    }
    return `$${(value || 0).toFixed(2)}`;
  };
  const formatDateTime = (dateString) => {
    try {
      return dateString ? new Date(dateString).toLocaleString() : 'N/A';
    } catch {
      return 'N/A';
    }
  };

  const safeToFixed = (value, decimals = 2) => {
    return (value || 0).toFixed(decimals);
  };

  // Error Display Component
  const ErrorDisplay = ({ error, onRetry }) => (
    <div className="bg-red-50 border border-red-200 rounded-lg p-4 mb-4">
      <div className="flex items-center">
        <AlertTriangle className="h-5 w-5 text-red-500 mr-3" />
        <div>
          <p className="text-red-800 font-medium">Error</p>
          <p className="text-red-700 text-sm">{error}</p>
        </div>
        {onRetry && (
          <button
            onClick={onRetry}
            className="ml-auto bg-red-100 hover:bg-red-200 text-red-800 px-3 py-1 rounded text-sm"
          >
            Retry
          </button>
        )}
      </div>
    </div>
  );

  // Connection Status Component
  const ConnectionStatus = () => (
    <div className="flex items-center space-x-2">
      {connectionStatus === 'connected' ? (
        <>
          <Wifi className="h-4 w-4 text-green-500" />
          <span className="text-sm text-green-600">Live Data</span>
        </>
      ) : connectionStatus === 'connecting' ? (
        <>
          <div className="w-4 h-4 border-2 border-yellow-500 border-t-transparent rounded-full animate-spin"></div>
          <span className="text-sm text-yellow-600">Connecting...</span>
        </>
      ) : (
        <>
          <WifiOff className="h-4 w-4 text-red-500" />
          <span className="text-sm text-red-600">Disconnected</span>
        </>
      )}
    </div>
  );

  // Header Component
  const Header = () => {
    const currentAssetClass = assetClasses.find(ac => ac.value === assetClass);
    const AssetIcon = currentAssetClass?.icon || TrendingUp;

    return (
      <header className="bg-white shadow-sm border-b border-gray-200 mb-8">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between items-center h-16">
            <div className="flex items-center space-x-3">
              <div className={`flex items-center justify-center w-10 h-10 ${currentAssetClass?.color || 'bg-gradient-to-r from-blue-600 to-purple-600'} rounded-lg`}>
                <AssetIcon className="h-6 w-6 text-white" />
              </div>
              <div>
                <h1 className="text-xl font-bold text-gray-900">TradePro Dashboard</h1>
                <p className="text-xs text-gray-500">{currentAssetClass?.label} Analytics</p>
              </div>
            </div>

            <div className="flex items-center space-x-4">
              <ConnectionStatus />
              <button className="p-2 text-gray-400 hover:text-gray-600 relative">
                <Bell className="h-5 w-5" />
                {signals.filter(s => (s.confidence || 0) > 0.85).length > 0 && (
                  <span className="absolute -top-1 -right-1 w-4 h-4 bg-red-500 text-white text-xs rounded-full flex items-center justify-center">
                    {signals.filter(s => (s.confidence || 0) > 0.85).length}
                  </span>
                )}
              </button>
              <button className="p-2 text-gray-400 hover:text-gray-600">
                <Settings className="h-5 w-5" />
              </button>
              <div className="w-8 h-8 bg-gray-300 rounded-full flex items-center justify-center">
                <span className="text-sm font-medium text-gray-700">U</span>
              </div>
            </div>
          </div>
        </div>
      </header>
    );
  };

  // Asset Class Selector
  const AssetClassSelector = () => (
    <div className="mb-6">
      <h3 className="text-sm font-medium text-gray-700 mb-3">Asset Class</h3>
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        {assetClasses.map((ac) => {
          const Icon = ac.icon;
          return (
            <button
              key={ac.value}
              onClick={() => setAssetClass(ac.value)}
              className={`p-3 rounded-lg border-2 transition-all duration-200 ${
                assetClass === ac.value
                  ? `${ac.color} border-transparent text-white shadow-lg transform scale-105`
                  : 'bg-white border-gray-200 hover:border-gray-300 text-gray-700 hover:shadow-md'
              }`}
            >
              <div className="flex flex-col items-center space-y-2">
                <Icon className="h-6 w-6" />
                <span className="text-xs font-medium">{ac.label}</span>
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );

  // Summary Cards Component
  const SummaryCards = () => {
    const currentTimeframeLabel = timeframes.find(t => t.value === timeframe)?.label || timeframe;
    const currentAssetClass = assetClasses.find(ac => ac.value === assetClass);
    
    return (
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
        <div className="bg-white rounded-lg shadow-md p-6 hover:shadow-lg transition-shadow">
          <div className="flex items-center">
            <Activity className="h-8 w-8 text-blue-500" />
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-500">Active Signals</p>
              <p className="text-2xl font-bold text-gray-900">{summary.active_signals || 0}</p>
              <p className="text-xs text-blue-600">
                {currentTimeframeLabel} â€¢ High confidence: {summary.high_confidence_signals || 0}
              </p>
            </div>
          </div>
        </div>
        
        <div className="bg-white rounded-lg shadow-md p-6 hover:shadow-lg transition-shadow">
          <div className="flex items-center">
            <Target className="h-8 w-8 text-green-500" />
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-500">Market Coverage</p>
              <p className="text-2xl font-bold text-gray-900">{summary.total_symbols || 0}</p>
              <p className="text-xs text-green-600">
                {currentAssetClass?.label} symbols
              </p>
            </div>
          </div>
        </div>
        
        <div className="bg-white rounded-lg shadow-md p-6 hover:shadow-lg transition-shadow">
          <div className="flex items-center">
            <BarChart3 className="h-8 w-8 text-purple-500" />
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-500">Avg Confidence</p>
              <p className="text-2xl font-bold text-gray-900">{formatPercent(summary.avg_accuracy || 0)}</p>
              <p className="text-xs text-purple-600">{currentTimeframeLabel} signals</p>
            </div>
          </div>
        </div>
        
        <div className="bg-white rounded-lg shadow-md p-6 hover:shadow-lg transition-shadow">
          <div className="flex items-center">
            <Clock className="h-8 w-8 text-orange-500" />
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-500">Market Sentiment</p>
              <p className="text-lg font-bold text-gray-900">
                {summary.market_overview?.sentiment || 'Loading...'}
              </p>
              <p className="text-xs text-orange-600">
                {(summary.market_overview?.bullish_percentage || 0) > 0
                  ? `${safeToFixed(summary.market_overview.bullish_percentage || 0, 1)}% bullish`
                  : `Analyzing...`}
              </p>
            </div>
          </div>
        </div>
      </div>
    );
  };

  // Crypto Quick Stats
  const CryptoQuickStats = () => {
    if (assetClass !== 'crypto') return null;

    const cryptoSignals = signals.filter(s => cryptoMajors.includes(s.symbol));

    return (
      <div className="bg-gradient-to-r from-orange-500 to-yellow-500 rounded-lg p-6 mb-6 text-white">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-lg font-bold">Crypto Market Pulse</h3>
            <p className="text-sm opacity-90">Major cryptocurrencies analysis</p>
          </div>
          <Bitcoin className="h-12 w-12 opacity-75" />
        </div>
        
        <div className="grid grid-cols-3 gap-4 mt-4">
          <div className="text-center">
            <p className="text-2xl font-bold">{cryptoSignals.filter(s => s.signal_type === 'BUY').length}</p>
            <p className="text-xs opacity-90">Buy Signals</p>
          </div>
          <div className="text-center">
            <p className="text-2xl font-bold">{cryptoSignals.filter(s => s.confidence > 0.8).length}</p>
            <p className="text-xs opacity-90">High Confidence</p>
          </div>
          <div className="text-center">
            <p className="text-2xl font-bold">{cryptoSignals.length}</p>
            <p className="text-xs opacity-90">Total Signals</p>
          </div>
        </div>
      </div>
    );
  };

  // Loading Spinner Component
  const LoadingSpinner = () => (
    <div className="flex justify-center items-center h-40">
      <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-500"></div>
      <span className="ml-3 text-gray-500">Loading data...</span>
    </div>
  );

  // Enhanced Signals Panel Component
  const SignalsPanel = () => (
    <div className="space-y-6">
      {error && <ErrorDisplay error={error} onRetry={fetchSignals} />}
      
      <CryptoQuickStats />
      
      <div className="bg-white rounded-lg shadow-md p-6">
        <div className="flex justify-between items-center mb-6">
          <h3 className="text-lg font-semibold">
            Trading Signals - {timeframes.find(t => t.value === timeframe)?.label}
          </h3>
          <div className="flex items-center space-x-3">
            <span className="text-sm text-gray-500">
              High-Confidence Only (â‰¥70%)
            </span>
            {connectionStatus === 'connected' && (
              <div className="w-3 h-3 bg-green-500 rounded-full animate-pulse"></div>
            )}
          </div>
        </div>
        
        {loading ? <LoadingSpinner /> : (
          <div className="space-y-4">
            {signals.length === 0 ? (
              <div className="text-center py-12">
                <Activity className="h-12 w-12 text-gray-400 mx-auto mb-4" />
                <p className="text-gray-500 text-lg">No high-confidence signals available</p>
                <p className="text-gray-400 text-sm mt-2">
                  Signals will appear when confidence â‰¥ 70%
                </p>
              </div>
            ) : (
              signals.map((signal, index) => {
                const isCrypto = assetClass === 'crypto';
                return (
                  <div
                    key={`${signal.symbol}-${index}`}
                    className={`p-4 rounded-lg border-l-4 ${getBorderColor(signal.signal_type)} ${getSignalBgColor(signal.signal_type, signal.confidence)} hover:shadow-md transition-shadow`}
                  >
                    <div className="flex justify-between items-start">
                      <div className="flex-1">
                        <div className="flex items-center space-x-3 mb-3">
                          {isCrypto && (
                            <span className="text-xl">{getCryptoIcon(signal.symbol)}</span>
                          )}
                          <span className="font-bold text-lg">
                            {isCrypto ? formatCryptoSymbol(signal.symbol) : signal.symbol}
                          </span>
                          <span className={`font-semibold px-2 py-1 rounded text-sm ${getSignalColor(signal.signal_type, signal.confidence || 0)}`}>
                            {signal.signal_type}
                          </span>
                          <span className="text-sm bg-white px-2 py-1 rounded shadow-sm">
                            {formatPercent(signal.confidence || 0)} confidence
                          </span>
                          {(signal.confidence || 0) > 0.85 && (
                            <span className="text-xs bg-yellow-100 text-yellow-800 px-2 py-1 rounded">
                              â­ Premium
                            </span>
                          )}
                          {signal.volume_confirmation && (
                            <span className="text-xs bg-blue-100 text-blue-800 px-2 py-1 rounded">
                              ðŸ“ˆ Volume
                            </span>
                          )}
                        </div>
                        <div className="grid grid-cols-2 md:grid-cols-5 gap-4 text-sm">
                          <div className="space-y-1">
                            <span className="text-gray-500 block">Entry Price</span>
                            <span className="font-medium text-gray-900">
                              {formatCurrency(signal.entry_price || 0, isCrypto)}
                            </span>
                          </div>
                          <div className="space-y-1">
                            <span className="text-gray-500 block">Target</span>
                            <span className="font-medium text-green-600">
                              {formatCurrency(signal.target_price || 0, isCrypto)}
                            </span>
                          </div>
                          <div className="space-y-1">
                            <span className="text-gray-500 block">Stop Loss</span>
                            <span className="font-medium text-red-600">
                              {formatCurrency(signal.stop_loss || 0, isCrypto)}
                            </span>
                          </div>
                          <div className="space-y-1">
                            <span className="text-gray-500 block">R:R Ratio</span>
                            <span className="font-medium text-blue-600">{safeToFixed(signal.risk_reward_ratio || 0, 2)}</span>
                          </div>
                          <div className="space-y-1">
                            <span className="text-gray-500 block">Trend</span>
                            <span className="font-medium text-purple-600">{signal.trend_strength || 'Moderate'}</span>
                          </div>
                        </div>
                        {signal.timestamp && (
                          <div className="mt-2 text-xs text-gray-400">
                            Generated: {formatDateTime(signal.timestamp)}
                          </div>
                        )}
                      </div>
                      <button
                        onClick={() => {
                          fetchSymbolAnalysis(signal.symbol);
                          setActiveTab('analysis');
                        }}
                        className="ml-4 px-4 py-2 bg-blue-600 text-white text-sm font-medium rounded-lg hover:bg-blue-700 transition-colors"
                      >
                        Analyze â†’
                      </button>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        )}
      </div>
    </div>
  );

  // Backtest Panel Component (unchanged from original)
  const BacktestPanel = () => (
    <div className="space-y-6">
      {error && <ErrorDisplay error={error} onRetry={fetchBacktestResults} />}
      
      <div className="bg-white rounded-lg shadow-md p-6">
        <div className="flex justify-between items-center mb-6">
          <h3 className="text-lg font-semibold">
            Backtest Results - {timeframes.find(t => t.value === timeframe)?.label}
          </h3>
          <div className="text-sm text-gray-500">
            {backtestResults.length} symbols analyzed
          </div>
        </div>
        
        {loading ? <LoadingSpinner /> : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-gray-200">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Symbol</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Trades</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Win Rate</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Total Return</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Profit Factor</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Sharpe</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Max DD</th>
                </tr>
              </thead>
              <tbody className="bg-white divide-y divide-gray-200">
                {backtestResults.length === 0 ? (
                  <tr>
                    <td colSpan="7" className="px-6 py-8 text-center text-gray-500">
                      No backtest results available for this timeframe
                    </td>
                  </tr>
                ) : (
                  backtestResults.map((result, index) => {
                    const isCrypto = assetClass === 'crypto';
                    return (
                      <tr key={`${result.symbol}-${index}`} className={index % 2 === 0 ? 'bg-white' : 'bg-gray-50'}>
                        <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900">
                          <div className="flex items-center space-x-2">
                            {isCrypto && <span className="text-sm">{getCryptoIcon(result.symbol)}</span>}
                            <span>{isCrypto ? formatCryptoSymbol(result.symbol || 'N/A') : (result.symbol || 'N/A')}</span>
                          </div>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                          {result.total_trades || 0}
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap text-sm">
                          <span className={`inline-flex px-2 py-1 text-xs rounded-full ${
                            (result.win_rate || 0) > 0.7 ? 'bg-green-100 text-green-800' : 
                            (result.win_rate || 0) > 0.6 ? 'bg-yellow-100 text-yellow-800' : 'bg-red-100 text-red-800'
                          }`}>
                            {formatPercent(result.win_rate || 0)}
                          </span>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap text-sm">
                          <span className={(result.total_return || 0) > 0 ? 'text-green-600 font-medium' : 'text-red-600 font-medium'}>
                            {formatPercent(result.total_return || 0)}
                          </span>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                          {safeToFixed(result.profit_factor || 0, 2)}
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                          {safeToFixed(result.sharpe_ratio || 0, 2)}
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap text-sm text-red-600">
                          {formatPercent(result.max_drawdown || 0)}
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {backtestResults.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="bg-white rounded-lg shadow-md p-6">
            <h4 className="text-lg font-semibold mb-4">Win Rate Distribution</h4>
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={backtestResults.slice(0, 10).map(r => ({
                ...r,
                symbol: assetClass === 'crypto' ? formatCryptoSymbol(r.symbol) : r.symbol
              }))}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="symbol" />
                <YAxis />
                <Tooltip formatter={(value) => formatPercent(value)} />
                <Bar dataKey="win_rate" fill="#10b981" />
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div className="bg-white rounded-lg shadow-md p-6">
            <h4 className="text-lg font-semibold mb-4">Total Returns</h4>
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={backtestResults.slice(0, 10).map(r => ({
                ...r,
                symbol: assetClass === 'crypto' ? formatCryptoSymbol(r.symbol) : r.symbol
              }))}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="symbol" />
                <YAxis />
                <Tooltip formatter={(value) => formatPercent(value)} />
                <Bar dataKey="total_return" fill="#3b82f6" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
    </div>
  );

  // Enhanced Analysis Panel Component
  const AnalysisPanel = () => (
    <div className="space-y-6">
      {error && <ErrorDisplay error={error} onRetry={() => fetchSymbolAnalysis(selectedSymbol)} />}
      
      <div className="bg-white rounded-lg shadow-md p-6">
        <div className="flex items-center space-x-3 mb-6">
          {assetClass === 'crypto' && selectedSymbol && (
            <span className="text-2xl">{getCryptoIcon(selectedSymbol)}</span>
          )}
          <h3 className="text-lg font-semibold">
            Multi-Timeframe Analysis - {
              selectedSymbol 
                ? (assetClass === 'crypto' ? formatCryptoSymbol(selectedSymbol) : selectedSymbol)
                : 'Select a Symbol'
            }
          </h3>
        </div>
        
        {loading ? <LoadingSpinner /> : symbolAnalysis ? (
          <div>
            {/* Market Data Summary */}
            {symbolAnalysis.market_data && (
              <div className="mb-6 p-4 bg-gray-50 rounded-lg">
                <h4 className="font-semibold mb-3">Market Data</h4>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
                  <div>
                    <span className="text-gray-600">Current Price:</span>
                    <p className="font-medium">
                      {formatCurrency(symbolAnalysis.market_data.current_price || 0, assetClass === 'crypto')}
                    </p>
                  </div>
                  <div>
                    <span className="text-gray-600">Day Change:</span>
                    <p className={`font-medium ${(symbolAnalysis.market_data.day_change || 0) >= 0 ? 'text-green-600' : 'text-red-600'}`}>
                      {formatPercent((symbolAnalysis.market_data.day_change_percent || 0) / 100)}
                    </p>
                  </div>
                  <div>
                    <span className="text-gray-600">52W High:</span>
                    <p className="font-medium">
                      {formatCurrency(symbolAnalysis.market_data['52_week_high'] || 0, assetClass === 'crypto')}
                    </p>
                  </div>
                  <div>
                    <span className="text-gray-600">52W Low:</span>
                    <p className="font-medium">
                      {formatCurrency(symbolAnalysis.market_data['52_week_low'] || 0, assetClass === 'crypto')}
                    </p>
                  </div>
                </div>
              </div>
            )}

            {/* Timeframe Analysis */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {Object.entries(symbolAnalysis.analysis || {}).map(([tf, analysis]) => (
                analysis && (
                  <div key={tf} className="border rounded-lg p-4 hover:shadow-md transition-shadow">
                    <div className="flex items-center justify-between mb-4">
                      <h4 className="font-semibold text-lg">
                        {timeframes.find(t => t.value === tf)?.label || tf}
                      </h4>
                      <span className={`px-3 py-1 rounded-full text-sm font-medium ${
                        analysis.signal_type === 'BUY' ? 'bg-green-100 text-green-800' :
                        analysis.signal_type === 'SELL' ? 'bg-red-100 text-red-800' :
                        'bg-yellow-100 text-yellow-800'
                      }`}>
                        {analysis.signal_type || 'HOLD'}
                      </span>
                    </div>
                    
                    <div className="space-y-3">
                      <div className="flex justify-between items-center">
                        <span className="text-gray-600">Confidence:</span>
                        <div className="flex items-center space-x-2">
                          <div className="w-20 bg-gray-200 rounded-full h-2">
                            <div 
                              className="bg-blue-600 h-2 rounded-full" 
                              style={{width: `${(analysis.confidence || 0) * 100}%`}}
                            ></div>
                          </div>
                          <span className="font-medium text-sm">{formatPercent(analysis.confidence || 0)}</span>
                        </div>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-gray-600">Entry Price:</span>
                        <span className="font-medium">
                          {formatCurrency(analysis.entry_price || 0, assetClass === 'crypto')}
                        </span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-gray-600">Target:</span>
                        <span className="font-medium text-green-600">
                          {formatCurrency(analysis.target_price || 0, assetClass === 'crypto')}
                        </span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-gray-600">Stop Loss:</span>
                        <span className="font-medium text-red-600">
                          {formatCurrency(analysis.stop_loss || 0, assetClass === 'crypto')}
                        </span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-gray-600">R:R Ratio:</span>
                        <span className="font-medium text-blue-600">{safeToFixed(analysis.risk_reward_ratio || 0, 2)}</span>
                      </div>
                      {analysis.volume_confirmation !== undefined && (
                        <div className="flex justify-between">
                          <span className="text-gray-600">Volume:</span>
                          <span className={`font-medium ${analysis.volume_confirmation ? 'text-green-600' : 'text-gray-500'}`}>
                            {analysis.volume_confirmation ? 'Confirmed' : 'Normal'}
                          </span>
                        </div>
                      )}
                      {analysis.trend_strength && (
                        <div className="flex justify-between">
                          <span className="text-gray-600">Trend:</span>
                          <span className="font-medium text-purple-600">{analysis.trend_strength}</span>
                        </div>
                      )}
                    </div>
                  </div>
                )
              ))}
            </div>
          </div>
        ) : (
          <div className="text-center py-12">
            <Activity className="h-12 w-12 text-gray-400 mx-auto mb-4" />
            <p className="text-gray-500 text-lg">Select a symbol from signals to view analysis</p>
            <p className="text-gray-400 text-sm mt-2">Multi-timeframe confluence analysis will appear here</p>
            <button
              onClick={() => setActiveTab('signals')}
              className="mt-4 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
            >
              View Signals
            </button>
          </div>
        )}
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-gray-50">
      <Header />
      
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {/* Dashboard Header */}
        <div className="mb-8">
          <div className="flex justify-between items-center mb-6">
            <div>
              <h1 className="text-3xl font-bold text-gray-900">Multi-Asset Trading Dashboard</h1>
              <p className="mt-2 text-sm text-gray-600">
                Advanced Multi-Timeframe Analysis & High-Accuracy Signals Across All Markets
              </p>
            </div>
            <div className="flex items-center space-x-4">
              <div className="text-sm text-gray-500">
                Last updated: {lastUpdated.toLocaleTimeString()}
                <span className="ml-2 px-2 py-1 bg-blue-100 text-blue-700 rounded-full text-xs font-medium">
                  {timeframes.find(t => t.value === timeframe)?.label} View
                </span>
              </div>
              <button
                onClick={handleRefresh}
                disabled={loading}
                className="p-2 text-gray-500 hover:text-gray-700 rounded-lg hover:bg-gray-100 transition-colors disabled:opacity-50"
                title="Refresh data"
              >
                <RefreshCw className={`h-5 w-5 ${loading ? 'animate-spin' : ''}`} />
              </button>
              <select
                value={timeframe}
                onChange={(e) => setTimeframe(e.target.value)}
                disabled={loading}
                className="border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent disabled:opacity-50"
              >
                {timeframes.map((tf) => (
                  <option key={tf.value} value={tf.value}>{tf.label}</option>
                ))}
              </select>
            </div>
          </div>

          {/* Asset Class Selector */}
          <AssetClassSelector />

          {/* Tab Navigation */}
          <nav className="flex space-x-8 border-b border-gray-200">
            {[
              { id: 'signals', name: 'Trading Signals', icon: TrendingUp },
              { id: 'analysis', name: 'Symbol Analysis', icon: Activity },
              { id: 'backtest', name: 'Backtest Results', icon: BarChart3 }
            ].map((tab) => (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`flex items-center space-x-2 py-4 px-1 border-b-2 font-medium text-sm transition-colors duration-200 ${
                  activeTab === tab.id
                    ? 'border-blue-500 text-blue-600'
                    : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
                }`}
              >
                <tab.icon className="h-5 w-5" />
                <span>{tab.name}</span>
              </button>
            ))}
          </nav>
        </div>

        {/* Global Error Display */}
        {error && connectionStatus === 'disconnected' && (
          <ErrorDisplay 
            error="Unable to connect to the trading API. Please ensure the backend server is running on http://localhost:8000"
            onRetry={initializeDashboard}
          />
        )}

        {/* Summary Cards */}
        <SummaryCards />
        
        {/* Main Content */}
        <div className="transition-all duration-300">
          {activeTab === 'signals' && <SignalsPanel />}
          {activeTab === 'analysis' && <AnalysisPanel />}
          {activeTab === 'backtest' && <BacktestPanel />}
        </div>
      </div>
    </div>
  );
};

export default TradingDashboard;