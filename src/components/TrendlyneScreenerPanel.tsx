import React, { useState, useEffect } from 'react';
import {
  Search, Zap, TrendingUp, TrendingDown, Loader, RefreshCw,
  ChevronRight, Filter, BarChart3, AlertCircle, Plus, Minus
} from 'lucide-react';
import { cn } from '../lib/utils';
import { trpc } from '../lib/trpc';
import stockData from '../data/stocklist';
import { LegacyScoreBanner } from './CanonicalSourceNote';

interface TrendlyneStock {
  stockId: string;
  name: string;
  symbol?: string;
  ltp: number;
  change: number;
  changePercent: number;
  score?: number;
  return_1w?: number;
  return_1m?: number;
  classification?: string;
  otherScreeners?: string[];
  screenerName: string;
  screenerType?: string;
  [key: string]: any;
}

interface ScreenerCategory {
  id: string;
  name: string;
  description: string;
  screenpk?: string;
  sentiment: 'bullish' | 'bearish' | 'neutral';
  category: 'technical' | 'fundamental' | 'valuation' | 'delivery' | 'intraday' | 'momentum' | 'sector';
  timeframe: 'intraday' | 'long_term';
  source?: 'trendlyne' | 'moneycontrol';
  confidence?: number;
}

function resolveNseSymbol(stock: TrendlyneStock): string | null {
  if (stock.screenerType === 'moneycontrol') return stock.stockId; // Directly use symbol
  
  // 0. check if stockId is actually a valid NSE symbol
  const bySymbol = stockData.find(s => s.symbol === stock.stockId);
  if (bySymbol) return bySymbol.symbol;

  // 1. match Trendlyne stockId against stocklist.stockid
  const byId = stockData.find(s => s.stockid === stock.stockId);
  if (byId) return byId.symbol;
  // 2. exact name match
  const nameLower = stock.name.toLowerCase();
  const byName = stockData.find(s => s.name.toLowerCase() === nameLower);
  if (byName) return byName.symbol;
  // 3. partial name match (first word of Trendlyne name inside stocklist name)
  const firstWord = nameLower.split(' ')[0];
  if (firstWord.length >= 4) {
    const partial = stockData.find(s => s.name.toLowerCase().startsWith(firstWord));
    if (partial) return partial.symbol;
  }
  return null;
}

interface TrendlyneScreenerPanelProps {
  onSelectStock?: (symbol: string) => void;
  watchlist: string[];
  onToggleWatchlist: (symbol: string, metadata?: { price?: number; name?: string; source?: string }) => void;
}

const TrendlyneScreenerPanel: React.FC<TrendlyneScreenerPanelProps> = ({ onSelectStock, watchlist = [], onToggleWatchlist }) => {
  const [selectedScreener, setSelectedScreener] = useState<ScreenerCategory | null>(null);
  const [screenerSearchQuery, setScreenerSearchQuery] = useState('');
  const [stockSearchQuery, setStockSearchQuery] = useState('');
  const [filteredStocks, setFilteredStocks] = useState<TrendlyneStock[]>([]);
  const [rawStocks, setRawStocks] = useState<TrendlyneStock[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [activeTab, setActiveTab] = useState<'screeners' | 'details'>('screeners');
  
  // Category filters
  const [filterSentiment, setFilterSentiment] = useState<string>('all');
  const [filterType, setFilterType] = useState<string>('all');
  const [filterTimeframe, setFilterTimeframe] = useState<string>('all');
  const [filterSource, setFilterSource] = useState<string>('all');

  // TRPC hooks
  const getTrendlyneScreener = trpc.getTrendlyneScreener.useQuery(
    {
      screenpk: selectedScreener?.screenpk || '',
      screenerName: selectedScreener?.name || '',
      pageNumber: 0
    },
    { enabled: !!selectedScreener?.screenpk && !!selectedScreener?.name }
  );

  const getTrendlyneScreenerNames = trpc.getTrendlyneScreenerNames.useQuery();
  const getTrendlyneCategories = trpc.getTrendlyneCategories.useQuery();

  // Fetch screener data when a screener is selected
  useEffect(() => {
    if (selectedScreener?.screenpk) {
      setIsLoading(true);
      // The query will automatically trigger when selectedScreener changes
      // but we use the refetch/promise pattern here to handle loading state consistently
      getTrendlyneScreener.refetch().then(result => {
        if (result.data?.success) {
          const stocks = (result.data.data || []) as TrendlyneStock[];
          setRawStocks(stocks);
        } else {
          setRawStocks([]);
        }
        setIsLoading(false);
      }).catch(error => {
        console.error('❌ Error fetching screener:', error);
        setIsLoading(false);
      });
    }
  }, [selectedScreener?.id, selectedScreener?.screenpk, selectedScreener?.name]);

  // Apply search filter to stocks independently
  useEffect(() => {
    let filtered = rawStocks;
    if (stockSearchQuery) {
      filtered = rawStocks.filter(s =>
        s.name.toLowerCase().includes(stockSearchQuery.toLowerCase())
      );
    }
    setFilteredStocks(filtered);
  }, [rawStocks, stockSearchQuery]);

  // Use dynamic screener names if available, fallback to hardcoded categories
  const dynamicCategories = (getTrendlyneScreenerNames.data || []) as ScreenerCategory[];
  const categories = (dynamicCategories && dynamicCategories.length > 0)
    ? dynamicCategories
    : ((getTrendlyneCategories.data || []) as ScreenerCategory[]);

  // Apply filters to screeners list
  const filteredCategories = categories.filter(c => {
    const matchSentiment = filterSentiment === 'all' || c.sentiment === filterSentiment;
    const matchType = filterType === 'all' || c.category === filterType;
    const matchTimeframe = filterTimeframe === 'all' || c.timeframe === filterTimeframe;
    const matchSource = filterSource === 'all' || c.source === filterSource;
    const matchSearch = screenerSearchQuery === '' || c.name.toLowerCase().includes(screenerSearchQuery.toLowerCase());
    return matchSentiment && matchType && matchTimeframe && matchSource && matchSearch;
  });

  const isPositive = (value: number) => value >= 0;

  return (
    <div className="v1-page space-y-6">
      <LegacyScoreBanner note="Bullish/bearish tags here are keyword-classified off the screener's name, never validated against a realized outcome -- measured sentiment consensus is significantly negative and inverted (bullish minus bearish -0.11pp, t=-4.61). Treat as directional context, not a signal. Check Alpha / Buy Recs for the canonical view." />
      {/* Header */}
      <div className="bg-slate-900 rounded-lg border border-slate-800/30 p-6">
        <div className="flex flex-col md:flex-row items-start justify-between gap-4">
          <div className="flex-1">
            <div className="flex items-center gap-2 mb-2">
              <div className="p-2 bg-amber-500/10 rounded-lg border border-amber-500/20">
                <BarChart3 className="w-6 h-6 text-amber-400" />
              </div>
              <div>
                <h2 className="v1-title-page tracking-tight sentence">Screener Intelligence</h2>
                <p className="text-[12px] font-bold text-slate-400 font-display sentence mt-0.5 flex items-center gap-2">
                  <span className="bg-indigo-500/20 text-indigo-400 px-1.5 py-0.5 rounded text-[11px] border border-indigo-500/20">FinBERT news sentiment (unvalidated)</span>
                  Advanced Multi-Factor Market Scanners
                </p>
              </div>
            </div>
          </div>
          <div className="flex gap-2">
            {selectedScreener && (
              <button
                onClick={() => {
                  setRawStocks([]);
                  setFilteredStocks([]);
                  getTrendlyneScreener.refetch();
                }}
                disabled={isLoading}
                className="flex items-center gap-2 px-4 py-2 bg-amber-500/10 hover:bg-amber-500/20 border border-amber-400/50 rounded-lg text-amber-400 font-bold text-xs font-display transition-all disabled:opacity-50 sentence"
              >
                <RefreshCw className={cn("w-3 h-3", isLoading && "animate-spin")} />
                Refresh Data
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Tabs and Filters */}
      <div className="space-y-4">
        <div className="flex items-center justify-between border-b border-slate-800/50 pb-px">
          <div className="flex gap-1">
            <button
              onClick={() => setActiveTab('screeners')}
              className={cn(
                "px-4 py-3 text-[12px] font-bold font-display border-b-2 transition-all sentence",
                activeTab === 'screeners'
                  ? "border-amber-400 text-amber-400 bg-amber-400/5"
                  : "border-transparent text-slate-400 hover:text-slate-300"
              )}
            >
              Active Scans
            </button>
            <button
              onClick={() => setActiveTab('details')}
              className={cn(
                "px-4 py-3 text-[12px] font-bold font-display border-b-2 transition-all sentence",
                activeTab === 'details'
                  ? "border-amber-400 text-amber-400 bg-amber-400/5"
                  : "border-transparent text-slate-400 hover:text-slate-300"
              )}
            >
              Master Directory
            </button>
          </div>
          
          <div className="flex items-center gap-4">
             <div className="relative w-64 hidden md:block">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-3 h-3 text-slate-400" />
                <input 
                  type="text" 
                  placeholder="SEARCH SCREENERS..."
                  value={screenerSearchQuery}
                  onChange={(e) => setScreenerSearchQuery(e.target.value)}
                  className="w-full glass border border-slate-800/50 rounded-full pl-9 pr-4 py-1.5 text-[12px] font-bold text-slate-100 placeholder:text-slate-400 focus:outline-none focus:border-amber-500/50"
                />
             </div>
          </div>
        </div>

        {/* Global Filters */}
        <div className="flex flex-wrap gap-3 v1-card p-3">
          <div className="flex items-center gap-2 bg-slate-800/50 px-2 py-1 rounded-lg">
            <TrendingUp className="w-3 h-3 text-slate-400" />
            <select 
              value={filterSentiment} 
              onChange={(e) => setFilterSentiment(e.target.value)}
              className="bg-transparent text-[12px] font-bold text-slate-300 focus:outline-none sentence"
            >
              <option value="all">All sentiments</option>
              <option value="bullish">Bullish</option>
              <option value="bearish">Bearish</option>
              <option value="neutral">Neutral</option>
            </select>
          </div>
          
          <div className="flex items-center gap-2 bg-slate-800/50 px-2 py-1 rounded-lg">
            <Filter className="w-3 h-3 text-slate-400" />
            <select 
              value={filterType} 
              onChange={(e) => setFilterType(e.target.value)}
              className="bg-transparent text-[12px] font-bold text-slate-300 focus:outline-none sentence"
            >
              <option value="all">All types</option>
              <option value="fundamental">Fundamental</option>
              <option value="technical">Technical</option>
              <option value="valuation">Valuation</option>
              <option value="momentum">Momentum</option>
              <option value="sector">Sector / thematic</option>
              <option value="delivery">Delivery</option>
            </select>
          </div>

          <div className="flex items-center gap-2 bg-slate-800/50 px-2 py-1 rounded-lg">
            <Zap className="w-3 h-3 text-slate-400" />
            <select 
              value={filterTimeframe} 
              onChange={(e) => setFilterTimeframe(e.target.value)}
              className="bg-transparent text-[12px] font-bold text-slate-300 focus:outline-none sentence"
            >
              <option value="all">All timeframes</option>
              <option value="intraday">Intraday</option>
              <option value="long_term">Long term</option>
            </select>
          </div>

          <div className="flex items-center gap-2 bg-slate-800/50 px-2 py-1 rounded-lg">
            <BarChart3 className="w-3 h-3 text-slate-400" />
            <select 
              value={filterSource} 
              onChange={(e) => setFilterSource(e.target.value)}
              className="bg-transparent text-[12px] font-bold text-slate-300 focus:outline-none sentence"
            >
              <option value="all">All sources</option>
              <option value="trendlyne">Trendlyne</option>
              <option value="moneycontrol">Moneycontrol</option>
              <option value="etnow">ET Now</option>
            </select>
          </div>
        </div>
      </div>

      {activeTab === 'screeners' ? (
        <>
          {/* Stocks Grid (Now on Top) */}
          {!isLoading && filteredStocks.length > 0 && (
            <div className="space-y-4 mb-12">
              <div className="flex items-center justify-between px-2">
                 <div className="flex items-center gap-3">
                   <div className={cn(
                     "w-2 h-2 rounded-full",
                     selectedScreener?.sentiment === 'bullish' ? "bg-emerald-500" : "bg-rose-500"
                   )} />
                   <h3 className="text-sm font-bold text-ink font-display sentence">
                     {selectedScreener?.name} <span className="text-slate-400 font-bold not-italic ml-2">({filteredStocks.length} Results)</span>
                   </h3>
                 </div>
                 <div className="relative w-48 hidden md:block">
                    <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-3 h-3 text-slate-400" />
                    <input 
                      type="text" 
                      placeholder="FILTER STOCKS..."
                      value={stockSearchQuery}
                      onChange={(e) => setStockSearchQuery(e.target.value)}
                      className="w-full glass border border-slate-800/50 rounded-full pl-9 pr-4 py-1.5 text-[11px] font-bold text-slate-100 placeholder:text-slate-400 focus:outline-none focus:border-amber-500/50"
                    />
                 </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
                {filteredStocks.map((stock) => {
                  const nseSymbol = resolveNseSymbol(stock);
                  return (
                  <div
                    key={`${stock.stockId}-${stock.screenerName}`}
                    onClick={() => nseSymbol && onSelectStock && onSelectStock(nseSymbol)}
                    className={cn(
                      "bg-slate-950/40 border rounded-xl p-4 transition-all group relative overflow-hidden",
                      nseSymbol && onSelectStock ? "cursor-pointer border-slate-800/50 hover:border-amber-500/40" : "border-slate-800/50"
                    )}
                  >
                    <div className="flex items-start justify-between mb-3">
                      <div className="min-w-0">
                        <h3 className="font-bold text-ink text-[13px] tracking-tight group-hover:text-amber-400 transition-colors leading-none truncate sentence">
                          {stock.name}
                        </h3>
                        <div className="flex items-center gap-2 mt-1.5">
                           <span className="text-[11px] font-bold text-slate-400 font-display sentence">{nseSymbol || '—'}</span>
                           <span className="w-1 h-1 rounded-full bg-slate-800" />
                           <span className={cn(
                             "text-[11px] font-bold sentence px-1.5 py-0.5 rounded",
                             stock.score >= 70 ? "text-emerald-400 bg-emerald-500/10" : "text-amber-400 bg-amber-500/10"
                           )}>
                             {Math.round(stock.score || 0)}
                           </span>
                        </div>
                      </div>
                      <div className="flex items-center gap-1.5 z-10 animate-fade-in" onClick={(e) => e.stopPropagation()}>
                        {nseSymbol && (
                          watchlist.includes(nseSymbol) ? (
                            <button
                              onClick={() => onToggleWatchlist(nseSymbol)}
                              className="p-1.5 bg-rose-500/10 border border-rose-500/20 rounded-lg text-rose-500 hover:bg-rose-500 hover:text-indigo-600 transition-all flex items-center justify-center w-7 h-7"
                              title="Remove from Watchlist"
                            >
                              <Minus className="w-3 h-3" />
                            </button>
                          ) : (
                            <button
                              onClick={() => onToggleWatchlist(nseSymbol, { price: stock.ltp, name: stock.name, source: `Trendlyne: ${selectedScreener?.name || 'Screener'}` })}
                              className="p-1.5 bg-emerald-500/10 border border-emerald-500/20 rounded-lg text-emerald-500 hover:bg-emerald-500 hover:text-indigo-600 transition-all flex items-center justify-center w-7 h-7"
                              title="Add to Watchlist"
                            >
                              <Plus className="w-3 h-3" />
                            </button>
                          )
                        )}
                        <div className={cn(
                          "p-1.5 rounded-lg border flex items-center justify-center w-7 h-7",
                          stock.changePercent == null ? "bg-slate-700/10 border-slate-600/10 text-slate-500" : stock.changePercent >= 0 ? "bg-emerald-500/5 border-emerald-500/10 text-emerald-500" : "bg-rose-500/5 border-rose-500/10 text-rose-500"
                        )}>
                          {stock.changePercent == null ? null : stock.changePercent >= 0 ? <TrendingUp className="w-3 h-3" /> : <TrendingDown className="w-3 h-3" />}
                        </div>
                      </div>
                    </div>

                    <div className="grid grid-cols-2 gap-2 mb-3">
                      <div className="glass p-2 rounded-lg border border-slate-800/20">
                        <p className="text-[11px] font-bold text-slate-400 sentence mb-0.5">LTP</p>
                        <p className="text-[13px] font-bold text-ink leading-none">₹{stock.ltp.toLocaleString()}</p>
                      </div>
                      <div className={cn("p-2 rounded-lg border border-slate-800/20", stock.changePercent == null ? "bg-slate-700/5" : stock.changePercent >= 0 ? "bg-emerald-500/5" : "bg-rose-500/5")}>
                        <p className="text-[11px] font-bold text-slate-400 sentence mb-0.5">24H</p>
                        <p className={cn("text-[13px] font-bold leading-none", stock.changePercent == null ? "text-slate-500" : stock.changePercent >= 0 ? "text-emerald-400" : "text-rose-400")}>
                          {stock.changePercent == null ? '—' : `${stock.changePercent >= 0 ? '+' : ''}${stock.changePercent.toFixed(2)}%`}
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center justify-between border-t border-slate-800/30 pt-3">
                       <div className="flex gap-3">
                          <div className="flex flex-col">
                            <span className="text-[11px] font-bold text-slate-400 sentence">1W</span>
                            <span className={cn("text-[12px] font-bold", stock.return_1w == null ? "text-slate-500" : stock.return_1w >= 0 ? "text-emerald-500" : "text-rose-500")}>
                              {stock.return_1w != null ? `${stock.return_1w.toFixed(1)}%` : '—'}
                            </span>
                          </div>
                          <div className="flex flex-col">
                            <span className="text-[11px] font-bold text-slate-400 sentence">1M</span>
                            <span className={cn("text-[12px] font-bold", stock.return_1m == null ? "text-slate-500" : stock.return_1m >= 0 ? "text-emerald-500" : "text-rose-500")}>
                              {stock.return_1m != null ? `${stock.return_1m.toFixed(1)}%` : '—'}
                            </span>
                          </div>
                       </div>
                       <ChevronRight className="w-3 h-3 text-slate-300 group-hover:text-amber-500 transition-colors" />
                    </div>
                  </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Quick Select Grid (Now at Bottom) */}
          <div className="space-y-4">
            <h4 className="v1-title-section px-2">Quick Directory</h4>
            <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-2">
              {filteredCategories.map((screener) => (
                <button
                  key={screener.id}
                  onClick={() => setSelectedScreener(screener)}
                  className={cn(
                    "p-3 transition-all relative overflow-hidden group text-left",
                    screener.sentiment === 'bullish' ? "v1-card-up" : screener.sentiment === 'bearish' ? "v1-card-down" : "v1-card-neutral",
                    selectedScreener?.id === screener.id && "bg-slate-800/80"
                  )}
                >
                  <div className="relative z-10">
                    <p className={cn(
                      "text-[11px] font-bold mb-1 sentence",
                      screener.sentiment === 'bullish' ? "text-emerald-400" : screener.sentiment === 'bearish' ? "text-rose-400" : "text-yellow-500"
                    )}>
                      {screener.sentiment || 'NEUTRAL'}
                    </p>
                    <p className="text-[12px] font-bold text-ink leading-tight group-hover:text-amber-400 transition-colors break-words whitespace-normal sentence">
                      {screener.name}
                    </p>
                  </div>
                </button>
              ))}
            </div>
          </div>

          {/* Loading State */}
          {isLoading && (
            <div className="flex flex-col items-center justify-center py-20 bg-slate-950/30 rounded-2xl border border-dashed border-slate-800/50">
              <Loader className="w-10 h-10 text-amber-500 animate-spin mb-4" />
              <p className="text-[12px] font-bold text-slate-400 font-display sentence">Compiling live results...</p>
            </div>
          )}

          {/* No Results */}
          {!isLoading && filteredStocks.length === 0 && (
            <div className="bg-slate-950/30 border border-dashed border-slate-800/50 rounded-2xl p-12 text-center">
              <AlertCircle className="w-12 h-12 text-slate-300 mx-auto mb-4" />
              <p className="text-[12.5px] font-bold text-slate-400 sentence">Select a scan to view results</p>
              <p className="text-[12px] font-bold text-slate-400 mt-2 font-display sentence">
                Data will be fetched in real-time from Trendlyne
              </p>
            </div>
          )}
        </>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {filteredCategories.map((screener) => (
            <div
              key={screener.id}
              onClick={() => {
                setSelectedScreener(screener);
                setActiveTab('screeners');
              }}
              className={cn(
                "glass border rounded-2xl p-6 hover:bg-slate-800/50 transition-all cursor-pointer group relative",
                screener.sentiment === 'bullish' ? "border-emerald-500" :
                screener.sentiment === 'bearish' ? "border-rose-500" :
                "border-yellow-500"
              )}
            >
              <div className={cn(
                "w-1 h-12 rounded-full absolute left-0 top-1/2 -translate-y-1/2 transition-all group-hover:h-full group-hover:w-1.5",
                screener.sentiment === 'bullish' ? "bg-emerald-500" : screener.sentiment === 'bearish' ? "bg-rose-500" : "bg-yellow-500"
              )} />
              
              <div className="flex items-center justify-between mb-3">
                 <div className="flex gap-2">
                    <span className={cn(
                      "px-2 py-0.5 rounded text-[11px] font-bold font-display border sentence",
                      screener.sentiment === 'bullish' ? "bg-emerald-500/10 text-emerald-500 border-emerald-500/20" : 
                      screener.sentiment === 'bearish' ? "bg-rose-500/10 text-rose-500 border-rose-500/20" : 
                      "bg-yellow-500/10 text-yellow-500 border-yellow-500/20"
                    )}>
                      {screener.sentiment}
                    </span>
                    <span className="px-2 py-0.5 bg-slate-800 rounded text-[11px] font-bold text-slate-400 font-display border border-slate-800/30 sentence">
                      {screener.category}
                    </span>
                 </div>
                 <span className="text-[11px] font-bold text-slate-400 font-display sentence">{screener.timeframe}</span>
              </div>

              <h3 className="font-bold text-ink text-base mb-2 group-hover:text-amber-400 transition-colors break-words whitespace-normal sentence">{screener.name}</h3>
              <p className="text-[12.5px] font-bold text-slate-400 leading-relaxed line-clamp-2">{screener.description}</p>
              
              {screener.confidence && (
                <div className="mt-3 flex items-center gap-2">
                  <div className="flex-1 h-1 bg-slate-800 rounded-full overflow-hidden">
                    <div 
                      className="h-full bg-indigo-500" 
                      style={{ width: `${screener.confidence * 100}%` }} 
                    />
                  </div>
                  <span className="text-[11px] font-bold text-indigo-400 font-display sentence">AI {Math.round(screener.confidence * 100)}%</span>
                </div>
              )}
              
              <div className="mt-4 pt-4 border-t border-slate-800/50 flex items-center justify-between">
                 <span className="text-[12px] font-bold text-amber-500/80 font-display sentence">Execute Scan</span>
                 <ChevronRight className="w-4 h-4 text-slate-300 group-hover:text-amber-500 transition-all group-hover:translate-x-1" />
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Footer Info */}
      <div className="mt-12 p-6 glass border border-slate-800/50 rounded-2xl">
         <div className="flex flex-col md:flex-row items-center justify-between gap-6">
            <div className="flex items-center gap-4">
               <div className="p-3 bg-slate-800 rounded-xl">
                  <AlertCircle className="w-5 h-5 text-slate-400" />
               </div>
               <div>
                  <p className="text-[12px] font-bold text-slate-400 font-display sentence">Intelligence Network</p>
                  <p className="text-[12px] font-bold text-slate-400 font-display mt-1 sentence">
                    Powered by Trendlyne & Moneycontrol APIs • Database Optimized
                  </p>
               </div>
            </div>
            <div className="flex gap-4">
               <div className="text-right">
                  <p className="v1-data-value text-ink tabular-nums">{categories.length}</p>
                  <p className="v1-data-label">Total Screeners</p>
               </div>
               <div className="w-px h-10 bg-slate-800" />
               <div className="text-right">
                  <p className="v1-data-value text-amber-500 tabular-nums">
                     {categories.filter(c => c.sentiment === 'bullish').length}
                  </p>
                  <p className="v1-data-label">Bullish Scans</p>
               </div>
            </div>
         </div>
      </div>
    </div>
  );
};

export default TrendlyneScreenerPanel;
