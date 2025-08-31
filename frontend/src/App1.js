import React, { useState, useEffect } from 'react';
import { TrendingUp, TrendingDown, CheckCircle, XCircle, Target, Shield, BarChart3, Activity } from 'lucide-react';

const TradingStrategyAnalyzer = () => {
  const [trades, setTrades] = useState([]);
  const [currentTrade, setCurrentTrade] = useState({
    symbol: '',
    dailyTrend: false,
    pullbackToEMA: false,
    bullishPattern: false,
    rsiAbove50: '',
    macdConfirmation: false,
    volumeSpike: false,
    entryPrice: '',
    stopLoss: '',
    target: '',
    riskReward: ''
  });

  const [stats, setStats] = useState({
    totalTrades: 0,
    winRate: 0,
    avgRiskReward: 0,
    totalPnL: 0
  });

  useEffect(() => {
    calculateStats();
  }, [trades]);

  const calculateStats = () => {
    if (trades.length === 0) return;
    
    const completedTrades = trades.filter(t => t.status === 'closed');
    const winners = completedTrades.filter(t => t.outcome === 'win');
    
    setStats({
      totalTrades: trades.length,
      winRate: completedTrades.length > 0 ? (winners.length / completedTrades.length * 100) : 0,
      avgRiskReward: completedTrades.length > 0 ? 
        completedTrades.reduce((sum, t) => sum + parseFloat(t.riskReward || 0), 0) / completedTrades.length : 0,
      totalPnL: completedTrades.reduce((sum, t) => {
        const rr = parseFloat(t.riskReward || 0);
        return sum + (t.outcome === 'win' ? rr : -1);
      }, 0)
    });
  };

  const checkCriteria = () => {
    const criteria = [
      currentTrade.dailyTrend,
      currentTrade.pullbackToEMA,
      currentTrade.bullishPattern,
      parseFloat(currentTrade.rsiAbove50) > 50,
      currentTrade.macdConfirmation,
      currentTrade.volumeSpike
    ];
    
    return criteria.filter(Boolean).length;
  };

  const calculateRiskReward = () => {
    const entry = parseFloat(currentTrade.entryPrice);
    const stop = parseFloat(currentTrade.stopLoss);
    const target = parseFloat(currentTrade.target);
    
    if (entry && stop && target) {
      const risk = Math.abs(entry - stop);
      const reward = Math.abs(target - entry);
      const rr = risk > 0 ? (reward / risk).toFixed(2) : '0';
      
      setCurrentTrade(prev => ({...prev, riskReward: rr}));
    }
  };

  useEffect(() => {
    calculateRiskReward();
  }, [currentTrade.entryPrice, currentTrade.stopLoss, currentTrade.target]);

  const addTrade = () => {
    if (!currentTrade.symbol || !currentTrade.entryPrice) return;
    
    const criteriaCount = checkCriteria();
    const riskReward = parseFloat(currentTrade.riskReward);
    
    const newTrade = {
      ...currentTrade,
      id: Date.now(),
      timestamp: new Date().toLocaleString(),
      criteriaCount,
      qualityScore: criteriaCount >= 5 && riskReward >= 2 ? 'High' : 
                   criteriaCount >= 4 && riskReward >= 1.5 ? 'Medium' : 'Low',
      status: 'open'
    };
    
    setTrades(prev => [newTrade, ...prev]);
    resetForm();
  };

  const resetForm = () => {
    setCurrentTrade({
      symbol: '',
      dailyTrend: false,
      pullbackToEMA: false,
      bullishPattern: false,
      rsiAbove50: '',
      macdConfirmation: false,
      volumeSpike: false,
      entryPrice: '',
      stopLoss: '',
      target: '',
      riskReward: ''
    });
  };

  const closeTrade = (id, outcome) => {
    setTrades(prev => prev.map(trade => 
      trade.id === id ? { ...trade, status: 'closed', outcome } : trade
    ));
  };

  const criteriaCount = checkCriteria();
  const isValidSetup = criteriaCount >= 5 && parseFloat(currentTrade.riskReward) >= 2;

  return (
    <div className="max-w-6xl mx-auto p-6 bg-gray-50 min-h-screen">
      <div className="bg-white rounded-lg shadow-lg p-6 mb-6">
        <div className="flex items-center gap-3 mb-6">
          <BarChart3 className="h-8 w-8 text-blue-600" />
          <h1 className="text-3xl font-bold text-gray-800">Trading Strategy Analyzer</h1>
        </div>
        
        {/* Strategy Rules */}
        <div className="bg-blue-50 rounded-lg p-4 mb-6">
          <h3 className="font-semibold text-blue-800 mb-3">Strategy Rules:</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-sm text-blue-700">
            <div>✓ Daily Trend = Up (EMA50 > EMA200, HH/HL)</div>
            <div>✓ Price pulls back to EMA50 or support</div>
            <div>✓ 4H bullish pattern + RSI > 50 + MACD confirm</div>
            <div>✓ Volume spike confirms breakout</div>
            <div>✓ Stop Loss = below swing low / 1 ATR</div>
            <div>✓ Target = 2x to 3x risk (R:R ≥ 1:2)</div>
          </div>
        </div>

        {/* Stats Dashboard */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
          <div className="bg-gradient-to-r from-green-400 to-green-500 rounded-lg p-4 text-white">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-green-100">Total Trades</p>
                <p className="text-2xl font-bold">{stats.totalTrades}</p>
              </div>
              <Activity className="h-8 w-8 text-green-200" />
            </div>
          </div>
          
          <div className="bg-gradient-to-r from-blue-400 to-blue-500 rounded-lg p-4 text-white">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-blue-100">Win Rate</p>
                <p className="text-2xl font-bold">{stats.winRate.toFixed(1)}%</p>
              </div>
              <Target className="h-8 w-8 text-blue-200" />
            </div>
          </div>
          
          <div className="bg-gradient-to-r from-purple-400 to-purple-500 rounded-lg p-4 text-white">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-purple-100">Avg R:R</p>
                <p className="text-2xl font-bold">{stats.avgRiskReward.toFixed(2)}</p>
              </div>
              <Shield className="h-8 w-8 text-purple-200" />
            </div>
          </div>
          
          <div className={`rounded-lg p-4 text-white ${stats.totalPnL >= 0 ? 'bg-gradient-to-r from-emerald-400 to-emerald-500' : 'bg-gradient-to-r from-red-400 to-red-500'}`}>
            <div className="flex items-center justify-between">
              <div>
                <p className="text-white/80">Total P&L</p>
                <p className="text-2xl font-bold">{stats.totalPnL >= 0 ? '+' : ''}{stats.totalPnL.toFixed(2)}R</p>
              </div>
              {stats.totalPnL >= 0 ? <TrendingUp className="h-8 w-8 text-white/60" /> : <TrendingDown className="h-8 w-8 text-white/60" />}
            </div>
          </div>
        </div>
      </div>

      {/* Trade Entry Form */}
      <div className="bg-white rounded-lg shadow-lg p-6 mb-6">
        <h2 className="text-xl font-bold mb-4">New Trade Setup</h2>
        
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Left Column - Basic Info */}
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium mb-2">Symbol</label>
              <input
                type="text"
                className="w-full p-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                placeholder="e.g., EURUSD, AAPL"
                value={currentTrade.symbol}
                onChange={(e) => setCurrentTrade(prev => ({...prev, symbol: e.target.value.toUpperCase()}))}
              />
            </div>
            
            <div className="grid grid-cols-3 gap-3">
              <div>
                <label className="block text-sm font-medium mb-2">Entry Price</label>
                <input
                  type="number"
                  step="0.0001"
                  className="w-full p-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                  value={currentTrade.entryPrice}
                  onChange={(e) => setCurrentTrade(prev => ({...prev, entryPrice: e.target.value}))}
                />
              </div>
              
              <div>
                <label className="block text-sm font-medium mb-2">Stop Loss</label>
                <input
                  type="number"
                  step="0.0001"
                  className="w-full p-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                  value={currentTrade.stopLoss}
                  onChange={(e) => setCurrentTrade(prev => ({...prev, stopLoss: e.target.value}))}
                />
              </div>
              
              <div>
                <label className="block text-sm font-medium mb-2">Target</label>
                <input
                  type="number"
                  step="0.0001"
                  className="w-full p-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                  value={currentTrade.target}
                  onChange={(e) => setCurrentTrade(prev => ({...prev, target: e.target.value}))}
                />
              </div>
            </div>
            
            <div>
              <label className="block text-sm font-medium mb-2">RSI Value</label>
              <input
                type="number"
                min="0"
                max="100"
                className="w-full p-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                placeholder="RSI value (should be > 50)"
                value={currentTrade.rsiAbove50}
                onChange={(e) => setCurrentTrade(prev => ({...prev, rsiAbove50: e.target.value}))}
              />
            </div>
          </div>
          
          {/* Right Column - Criteria Checklist */}
          <div className="space-y-4">
            <h3 className="font-semibold text-gray-700">Strategy Criteria</h3>
            
            <div className="space-y-3">
              <label className="flex items-center space-x-3">
                <input
                  type="checkbox"
                  className="w-5 h-5 text-blue-600"
                  checked={currentTrade.dailyTrend}
                  onChange={(e) => setCurrentTrade(prev => ({...prev, dailyTrend: e.target.checked}))}
                />
                <span className="text-sm">Daily Trend Up (EMA50 > EMA200, HH/HL)</span>
              </label>
              
              <label className="flex items-center space-x-3">
                <input
                  type="checkbox"
                  className="w-5 h-5 text-blue-600"
                  checked={currentTrade.pullbackToEMA}
                  onChange={(e) => setCurrentTrade(prev => ({...prev, pullbackToEMA: e.target.checked}))}
                />
                <span className="text-sm">Pullback to EMA50 or Support</span>
              </label>
              
              <label className="flex items-center space-x-3">
                <input
                  type="checkbox"
                  className="w-5 h-5 text-blue-600"
                  checked={currentTrade.bullishPattern}
                  onChange={(e) => setCurrentTrade(prev => ({...prev, bullishPattern: e.target.checked}))}
                />
                <span className="text-sm">4H Bullish Candle Pattern</span>
              </label>
              
              <label className="flex items-center space-x-3">
                <input
                  type="checkbox"
                  className="w-5 h-5 text-blue-600"
                  checked={currentTrade.macdConfirmation}
                  onChange={(e) => setCurrentTrade(prev => ({...prev, macdConfirmation: e.target.checked}))}
                />
                <span className="text-sm">MACD Confirmation</span>
              </label>
              
              <label className="flex items-center space-x-3">
                <input
                  type="checkbox"
                  className="w-5 h-5 text-blue-600"
                  checked={currentTrade.volumeSpike}
                  onChange={(e) => setCurrentTrade(prev => ({...prev, volumeSpike: e.target.checked}))}
                />
                <span className="text-sm">Volume Spike Confirmation</span>
              </label>
            </div>
            
            {/* Setup Quality Indicator */}
            <div className="mt-4 p-4 bg-gray-50 rounded-lg">
              <div className="flex justify-between items-center mb-2">
                <span className="font-medium">Setup Quality:</span>
                <div className="flex items-center gap-2">
                  <span className="text-sm">{criteriaCount}/6 criteria</span>
                  {isValidSetup ? <CheckCircle className="h-5 w-5 text-green-500" /> : <XCircle className="h-5 w-5 text-red-500" />}
                </div>
              </div>
              
              <div className="flex justify-between items-center mb-3">
                <span className="font-medium">Risk:Reward:</span>
                <span className={`font-bold ${parseFloat(currentTrade.riskReward) >= 2 ? 'text-green-600' : 'text-red-600'}`}>
                  1:{currentTrade.riskReward || '0.00'}
                </span>
              </div>
              
              <button
                onClick={addTrade}
                disabled={!currentTrade.symbol || !currentTrade.entryPrice}
                className={`w-full py-3 px-4 rounded-lg font-medium transition-colors ${
                  isValidSetup ? 
                    'bg-green-600 hover:bg-green-700 text-white' : 
                    'bg-orange-500 hover:bg-orange-600 text-white'
                } disabled:bg-gray-300 disabled:cursor-not-allowed`}
              >
                {isValidSetup ? '✓ Add High Quality Trade' : '⚠ Add Trade (Low Quality)'}
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Trade History */}
      <div className="bg-white rounded-lg shadow-lg p-6">
        <h2 className="text-xl font-bold mb-4">Trade History</h2>
        
        {trades.length === 0 ? (
          <div className="text-center py-8 text-gray-500">
            <BarChart3 className="h-12 w-12 mx-auto mb-3 text-gray-300" />
            <p>No trades recorded yet. Add your first trade setup above!</p>
          </div>
        ) : (
          <div className="space-y-3">
            {trades.map((trade) => (
              <div key={trade.id} className="border border-gray-200 rounded-lg p-4">
                <div className="grid grid-cols-1 lg:grid-cols-6 gap-4 items-center">
                  <div>
                    <div className="font-bold text-lg">{trade.symbol}</div>
                    <div className="text-sm text-gray-500">{trade.timestamp}</div>
                  </div>
                  
                  <div className="text-center">
                    <div className="text-sm text-gray-600">Entry</div>
                    <div className="font-medium">{trade.entryPrice}</div>
                  </div>
                  
                  <div className="text-center">
                    <div className="text-sm text-gray-600">R:R</div>
                    <div className={`font-bold ${parseFloat(trade.riskReward) >= 2 ? 'text-green-600' : 'text-orange-600'}`}>
                      1:{trade.riskReward}
                    </div>
                  </div>
                  
                  <div className="text-center">
                    <div className="text-sm text-gray-600">Quality</div>
                    <span className={`px-2 py-1 rounded-full text-xs font-medium ${
                      trade.qualityScore === 'High' ? 'bg-green-100 text-green-800' :
                      trade.qualityScore === 'Medium' ? 'bg-yellow-100 text-yellow-800' :
                      'bg-red-100 text-red-800'
                    }`}>
                      {trade.qualityScore} ({trade.criteriaCount}/6)
                    </span>
                  </div>
                  
                  <div className="text-center">
                    <div className="text-sm text-gray-600">Status</div>
                    <span className={`px-2 py-1 rounded-full text-xs font-medium ${
                      trade.status === 'open' ? 'bg-blue-100 text-blue-800' :
                      trade.outcome === 'win' ? 'bg-green-100 text-green-800' :
                      'bg-red-100 text-red-800'
                    }`}>
                      {trade.status === 'open' ? 'Open' : 
                       trade.outcome === 'win' ? 'Won' : 'Lost'}
                    </span>
                  </div>
                  
                  {trade.status === 'open' && (
                    <div className="flex gap-2">
                      <button
                        onClick={() => closeTrade(trade.id, 'win')}
                        className="px-3 py-1 bg-green-500 text-white rounded text-sm hover:bg-green-600"
                      >
                        Win
                      </button>
                      <button
                        onClick={() => closeTrade(trade.id, 'loss')}
                        className="px-3 py-1 bg-red-500 text-white rounded text-sm hover:bg-red-600"
                      >
                        Loss
                      </button>
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default TradingStrategyAnalyzer;