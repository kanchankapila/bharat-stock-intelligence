import React, { useState, useEffect, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AreaChart, Area, XAxis, YAxis, ResponsiveContainer, Tooltip, CartesianGrid, BarChart, Bar,
} from 'recharts';
import { motion, AnimatePresence } from 'motion/react';
import {
  Activity, Zap, TrendingUp, ArrowUpRight, ArrowDownRight,
  History, Plus, RefreshCw, Cpu, Radio, BarChart2, Gauge,
} from 'lucide-react';
import { format } from 'date-fns';
import { cn } from '../lib/utils';
import { trpc } from '../lib/trpc';
import { useNewsFeed } from '../services/newsService';
import type { MarketData } from '../services/marketService';
import { MarketIndices } from './MarketIndices';
import { SectorHeatmap } from './SectorIntelligence';
import { MomentumIntelligence } from './MomentumIntelligence';
import { TopMoversIntelligence } from './TopMoversIntelligence';
import { IntradayBreakouts } from './IntradayBreakouts';
import { IndexOverview } from './MarketInsights';
import { GlobalMarkets } from './GlobalMarkets';
import { PremarketPanel } from './PremarketPanel';
import { LiveMarketScreener } from './LiveMarketScreener';
import { EODMarketScreener } from './EODMarketScreener';
import { ActivityFeed } from './ActivityFeed';
import { MarketBreadthIntraday } from './MarketBreadthIntraday';
import { MarketMoodGauge } from './MarketMoodGauge';
import { V1MacroRegimeHeader } from './V1MacroRegimeHeader';
import { V1ConfluenceMatrixWidget } from './V1ConfluenceMatrixWidget';
import { V1SmartMoneyFlowWidget } from './V1SmartMoneyFlowWidget';
import { V1FnOMicrostructureWidget } from './V1FnOMicrostructureWidget';
import { V1TradeRiskCalculatorWidget } from './V1TradeRiskCalculatorWidget';
import { dailyCloses } from '../lib/dailyCloses';
import { buildSignalBatch, refreshFailureMessage, QUEUE_UNAVAILABLE_MESSAGE, INDEX_SYMBOLS } from '../lib/signalBatch';
import { TermText } from './TermText';

// ─── Fonts injected once ──────────────────────────────────────────────────────
const FONT_FAMILY_DISPLAY = "var(--font-sans)";
const FONT_FAMILY_MONO = "var(--font-data)";

// ─── Design tokens ────────────────────────────────────────────────────────────
const amber = '#b4531a';   // saffron accent
const emerald = '#15794c'; // bullish
const rose = '#bd3529';    // bearish
const hold = '#9a620f';    // hold

// ─── Helpers ─────────────────────────────────────────────────────────────────
const pct1 = (n: number | null | undefined) => (n == null ? '—' : `${n.toFixed(1)}%`);

function fmtPct(n: number) {
  return (n > 0 ? '+' : '') + n.toFixed(2) + '%';
}

// ─── BreadthGauge ─────────────────────────────────────────────────────────────
const BreadthGauge: React.FC<{ stocks: MarketData[] }> = ({ stocks }) => {
  const adv = stocks.filter(s => s.changePct > 0).length;
  const dec = stocks.filter(s => s.changePct < 0).length;
  const total = adv + dec || 1;
  const ratio = adv / total;

  const R = 58;
  const cx = 70; const cy = 70;
  const startAngle = Math.PI * 0.85;
  const endAngle   = Math.PI * 0.15;
  const sweep      = 2 * Math.PI - (startAngle - endAngle);

  const arcPath = (fraction: number, r: number) => {
    const start = startAngle;
    const end   = start + sweep * fraction;
    const x1 = cx + r * Math.cos(start);
    const y1 = cy + r * Math.sin(start);
    const x2 = cx + r * Math.cos(end);
    const y2 = cy + r * Math.sin(end);
    const large = sweep * fraction > Math.PI ? 1 : 0;
    return `M ${x1} ${y1} A ${r} ${r} 0 ${large} 1 ${x2} ${y2}`;
  };

  const gaugeColor =
    ratio > 0.6 ? emerald :
    ratio < 0.4 ? rose :
    hold;

  return (
    <div className="flex flex-col items-center">
      <svg width={140} height={100} viewBox="0 0 140 100">
        {/* Track */}
        <path d={arcPath(1, R)} fill="none" stroke="rgba(19,33,43,0.06)" strokeWidth={10} strokeLinecap="round" />
        {/* Fill */}
        <motion.path
          d={arcPath(ratio, R)}
          fill="none"
          stroke={gaugeColor}
          strokeWidth={10}
          strokeLinecap="round"
          initial={{ pathLength: 0 }}
          animate={{ pathLength: ratio }}
          transition={{ duration: 1.2, ease: 'easeOut' }}
        />
        {/* Centre text */}
        <text x={cx} y={cy - 4} textAnchor="middle"
          style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 18, fontWeight: 700, fill: '#13212b' }}>
          {Math.round(ratio * 100)}%
        </text>
        <text x={cx} y={cy + 13} textAnchor="middle"
          style={{ fontFamily: FONT_FAMILY_DISPLAY, fontSize: 11, fill: '#5f6e78', textTransform: 'sentence' }}>
          Breadth
        </text>
        {/* Labels */}
        <text x={12} y={95} style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 11, fill: rose }}>{dec}↓</text>
        <text x={110} y={95} style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 11, fill: emerald }}>{adv}↑</text>
      </svg>
    </div>
  );
};

// ─── ConfidenceRing ───────────────────────────────────────────────────────────
const ConfidenceRing: React.FC<{ value: number; signal: string }> = ({ value, signal }) => {
  const r = 14; const c = 18;
  const circ = 2 * Math.PI * r;
  const color = signal === 'BUY' ? emerald : signal === 'SELL' ? rose : hold;
  const pct = Math.min(value, 100) / 100;

  return (
    <svg width={36} height={36} viewBox="0 0 36 36" style={{ flexShrink: 0 }}>
      <circle cx={c} cy={c} r={r} fill="none" stroke="rgba(19,33,43,0.06)" strokeWidth={3} />
      <motion.circle
        cx={c} cy={c} r={r}
        fill="none"
        stroke={color}
        strokeWidth={3}
        strokeLinecap="round"
        strokeDasharray={circ}
        initial={{ strokeDashoffset: circ }}
        animate={{ strokeDashoffset: circ * (1 - pct) }}
        transition={{ duration: 0.9, ease: 'easeOut' }}
        transform={`rotate(-90 ${c} ${c})`}
      />
      <text x={c} y={c + 4} textAnchor="middle"
        style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 11, fill: '#2f414d', fontWeight: 700 }}>
        {value}%
      </text>
    </svg>
  );
};

// ─── SignalCard ───────────────────────────────────────────────────────────────
const SignalCard: React.FC<{
  signal: any;
  onClick: () => void;
  onHistory: () => void;
}> = ({ signal, onClick, onHistory }) => {
  const color = signal.signal === 'BUY' ? emerald : signal.signal === 'SELL' ? rose : hold;
  const bg    = signal.signal === 'BUY' ? 'rgba(21,121,76,0.06)' : signal.signal === 'SELL' ? 'rgba(189,53,41,0.06)' : 'rgba(154,98,15,0.06)';

  return (
    <motion.div
      initial={{ opacity: 0, x: 12 }}
      animate={{ opacity: 1, x: 0 }}
      className="group cursor-pointer"
      style={{
        background: bg,
        border: `1px solid ${color}22`,
        borderRadius: 10,
        padding: '10px 12px',
        marginBottom: 6,
      }}
      onClick={onClick}
    >
      <div className="flex items-center gap-3">
        <ConfidenceRing value={signal.confidence} signal={signal.signal} />
        <div className="flex-1 min-w-0">
          <div className="flex items-center justify-between gap-2">
            <span style={{ fontFamily: FONT_FAMILY_DISPLAY, fontSize: 13, fontWeight: 700, color: '#13212b' }}>
              {signal.symbol}
            </span>
            <span style={{
              fontFamily: FONT_FAMILY_DISPLAY, fontSize: 11, fontWeight: 700,
              color, background: `${color}18`, border: `1px solid ${color}30`,
              borderRadius: 4, padding: '1px 6px',
            }}>
              {signal.signal}
            </span>
          </div>
          <p className="text-slate-400 truncate" style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 11, marginTop: 2 }}>
            {signal.reasoning?.slice(0, 48) ?? ''}…
          </p>
          <div className="flex items-center gap-3 mt-1.5">
            <span style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 11, color: '#5f6e78' }}>
              ₹{signal.entry} <span style={{ color: emerald }}>▲{signal.target}</span>
            </span>
            <button
              onClick={(e) => { e.stopPropagation(); onHistory(); }}
              className="ml-auto flex items-center gap-1 text-slate-400 hover:text-slate-300 transition-colors"
              style={{ fontSize: 11, fontFamily: FONT_FAMILY_DISPLAY }}
            >
              <History size={9} /> HIST
            </button>
          </div>
        </div>
      </div>
    </motion.div>
  );
};

// ─── SignalHistoryModal ───────────────────────────────────────────────────────
export const SignalHistoryModal: React.FC<{ symbol: string; onClose: () => void }> = ({ symbol, onClose }) => {
  const { data: history, isLoading } = trpc.getSignalHistory.useQuery({ symbol });

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center p-4">
      <motion.div
        initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
        onClick={onClose}
        className="absolute inset-0 bg-ink/40"
      />
      <motion.div
        initial={{ opacity: 0, scale: 0.95, y: 20 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        exit={{ opacity: 0, scale: 0.95, y: 20 }}
        className="relative w-full max-w-2xl flex flex-col max-h-[85vh]"
        style={{
          background: '#ffffff',
          border: '1px solid rgba(19,33,43,0.08)',
          borderRadius: 16,
          overflow: 'hidden',
        }}
      >
        {/* Header */}
        <div style={{ borderBottom: '1px solid rgba(19,33,43,0.06)', padding: '16px 20px' }}
          className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div style={{ width: 32, height: 32, borderRadius: 8, background: 'rgba(180,83,26,0.1)',
              border: '1px solid rgba(180,83,26,0.2)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <History size={14} color={amber} />
            </div>
            <div>
              <div style={{ fontFamily: FONT_FAMILY_DISPLAY, fontSize: 16, fontWeight: 700, color: '#13212b' }}>
                {symbol} — SIGNAL HISTORY
              </div>
              <div style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 11, color: '#5f6e78', marginTop: 1 }}>
                Historical AI performance audit
              </div>
            </div>
          </div>
          <button onClick={onClose} className="text-slate-400 hover:text-ink transition-colors">
            <Plus className="w-5 h-5 rotate-45" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto hide-scrollbar" style={{ padding: 16 }}>
          {isLoading ? (
            <div className="flex flex-col items-center justify-center py-16">
              <Activity className="w-8 h-8 animate-pulse" style={{ color: amber, opacity: 0.4 }} />
              <p style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 12, color: '#5f6e78', marginTop: 12 }}>
                SYNCING HISTORY…
              </p>
            </div>
          ) : history && (history as any[]).length > 0 ? (
            <div className="space-y-3">
              {(history as any[]).map((sig: any) => {
                const c = sig.type === 'BUY' ? emerald : rose;
                return (
                  <div key={sig.id} style={{
                    background: '#ffffff', border: '1px solid rgba(19,33,43,0.05)',
                    borderRadius: 10, padding: '12px 14px',
                  }}>
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <span style={{
                          fontFamily: FONT_FAMILY_DISPLAY, fontSize: 12, fontWeight: 700,
                          color: c, background: `${c}12`, border: `1px solid ${c}28`,
                          borderRadius: 4, padding: '2px 7px',
                        }}>{sig.type}</span>
                        <span style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 11, color: '#5f6e78' }}>
                          {sig.createdAt?.seconds
                            ? format(new Date(sig.createdAt.seconds * 1000), 'MMM dd, HH:mm')
                            : 'Recent'}
                        </span>
                      </div>
                      {sig.status && (
                        <span style={{
                          fontFamily: FONT_FAMILY_MONO, fontSize: 11,
                          color: sig.status === 'COMPLETED' ? emerald : sig.status === 'FAILED' ? rose : '#5a6973',
                        }}>{sig.status}</span>
                      )}
                    </div>
                    {sig.reasoning && (
                      <p style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 11, color: '#5a6973', marginTop: 6, lineHeight: 1.5 }}>
                        {sig.reasoning}
                      </p>
                    )}
                    <div className="flex gap-4 mt-2">
                      {sig.entry && <span style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 11, color: '#5f6e78' }}>ENTRY ₹{sig.entry}</span>}
                      {sig.target && <span style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 11, color: emerald }}>TGT ₹{sig.target}</span>}
                      {sig.stopLoss && <span style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 11, color: rose }}>SL ₹{sig.stopLoss}</span>}
                    </div>
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="flex flex-col items-center justify-center py-16">
              <BarChart2 size={28} style={{ color: '#2f414d' }} />
              <p style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 12, color: '#5a6973', marginTop: 10 }}>
                No history found
              </p>
            </div>
          )}
        </div>
      </motion.div>
    </div>
  );
};

// ─── KPI Chip ─────────────────────────────────────────────────────────────────
const KpiChip: React.FC<{
  label: string;
  value: string;
  sub?: string;
  up?: boolean | null;
  accent?: string;
  icon?: React.ReactNode;
}> = ({ label, value, sub, up, accent = amber, icon }) => (
  <div className="glass border border-slate-800/50" style={{
    flex: 1, minWidth: 0,
    borderRadius: 10,
    padding: '12px 16px',
    display: 'flex', flexDirection: 'column', gap: 4,
  }}>
    <div className="flex items-center gap-1.5" style={{ fontFamily: FONT_FAMILY_DISPLAY, fontSize: 11, color: '#5a6973', textTransform: 'sentence' }}>
      {icon}
      {label}
    </div>
    <div style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 18, fontWeight: 700, color: '#13212b', letterSpacing: -0.5 }}>
      {value}
    </div>
    {sub !== undefined && (
      <div style={{
        fontFamily: FONT_FAMILY_MONO, fontSize: 12,
        color: up === true ? emerald : up === false ? rose : '#5a6973',
      }}>
        {sub}
      </div>
    )}
  </div>
);

// ─── SectionLabel ─────────────────────────────────────────────────────────────
const SectionLabel: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div style={{
    fontFamily: FONT_FAMILY_DISPLAY, fontSize: 11, fontWeight: 700,
    color: '#5a6973',
    marginBottom: 10,
    display: 'flex', alignItems: 'center', gap: 6,
  }}>
    {children}
  </div>
);

// ─── DashboardPage ────────────────────────────────────────────────────────────
interface DashboardPageProps {
  stocks: MarketData[];
  onNewSignal: (signal: any) => void;
  onSelectStock: (symbol: string) => void;
  watchlist: string[];
  onToggleWatchlist: (symbol: string, metadata?: { price?: number; name?: string; source?: string }) => void;
  onSelectIndex?: (id: string, name: string) => void;
  userId?: string | null;
}

const DashboardPage: React.FC<DashboardPageProps> = ({
  stocks, onNewSignal, onSelectStock, watchlist, onToggleWatchlist, onSelectIndex, userId,
}) => {
  const navigate = useNavigate();
  const news = useNewsFeed();
  const [aiSignals, setAiSignals] = useState<any[]>([]);
  const [isGenerating, setIsGenerating] = useState(false);
  const [queueProgress, setQueueProgress] = useState<{ completed: number; total: number } | null>(null);
  const [historySymbol, setHistorySymbol] = useState<string | null>(null);
  const [refreshError, setRefreshError] = useState<string | null>(null);

  const { data: niftyOhlc } = trpc.getOHLCData.useQuery({ symbol: 'in;NSX', dur: '1M' });
  const { data: vixData } = trpc.getIndiaVix.useQuery(undefined, { refetchInterval: 30000 });

  // Quant Performance section (win-rate/Sharpe/alpha, FII-DII flow, feature importances, model
  // registry + strategy performance) -- ported from v2's V2Dashboard, which had this and v1 did
  // not (2026-08-20 v1 consolidation pass). Same 3 queries, same source data, restyled to this
  // page's own .glass/KpiChip/SectionLabel language instead of v2's terminal-panel classes.
  const { data: perfDashboardRaw } = trpc.getPerformanceDashboard.useQuery();
  const perfDashboard = perfDashboardRaw as any;
  const { data: fiiDiiRaw } = trpc.getFiiDiiFlow.useQuery({ days: 10 });
  const { data: featureImportanceRaw } = trpc.getFeatureImportance.useQuery({ modelName: 'ensemble', topN: 8 });
  const fiiDiiFlowData = useMemo(() => (fiiDiiRaw ?? []).slice().reverse().map((f: any) => ({
    date: f.date, FII: f.fii_net ?? 0, DII: f.dii_net ?? 0,
  })), [fiiDiiRaw]);
  const featureImportanceData = useMemo(() => (featureImportanceRaw ?? []).map((f: any) => ({
    name: String(f.feature_name).replace(/_/g, ' ').toUpperCase(), Weight: f.importance * 100,
  })), [featureImportanceRaw]);
  const graphData = useMemo(
    () => dailyCloses(niftyOhlc?.data ?? [], 30).map((d, i) => ({ time: i, date: d.date, value: d.value })),
    [niftyOhlc],
  );

  const enqueueSignalsMutation = trpc.enqueueSignals.useMutation();
  const { data: queueStats, refetch: refetchStats } = trpc.getQueueStats.useQuery(undefined, {
    refetchInterval: isGenerating ? 2000 : false,
  });
  const { data: accuracyMetrics } = trpc.getAccuracyMetrics.useQuery(undefined, {
    staleTime: 15 * 60 * 1000,
  });
  const { data: savedSignals, refetch: refetchSignals } = trpc.getSignals.useQuery(
    { limit: 50 },
    { refetchInterval: isGenerating ? 3000 : false },
  );

  useEffect(() => {
    if (!isGenerating || !savedSignals) return;
    const mapped = (savedSignals as any[]).map((s: any) => ({
      symbol: s.symbol, type: s.type, signal: s.type,
      entry: s.entry, target: s.target, stopLoss: s.stopLoss,
      confidence: s.confidence, reasoning: s.reasoning, history: [],
    }));
    setAiSignals(mapped);

    if (queueStats) {
      const { waiting, active, total } = queueStats as any;
      setQueueProgress({ completed: (queueStats as any).completed ?? 0, total: total ?? 0 });
      if ((waiting === 0 && active === 0 && total > 0) || !(queueStats as any).available) {
        setIsGenerating(false);
        setQueueProgress(null);
        mapped.filter((s: any) => (s.type === 'BUY' || s.type === 'SELL') && s.confidence > 70)
          .slice(0, 5).forEach((s: any) => onNewSignal(s));
      }
    }
  }, [queueStats, savedSignals, isGenerating]);

  const handleGenerateSignals = async () => {
    if (stocks.length === 0) return;
    setIsGenerating(true);
    setRefreshError(null);
    const payload = buildSignalBatch(stocks);
    setQueueProgress({ completed: 0, total: payload.length });
    try {
      const result = await enqueueSignalsMutation.mutateAsync(payload);
      if (!result.queueAvailable) {
        setRefreshError(QUEUE_UNAVAILABLE_MESSAGE);
        setIsGenerating(false);
        setQueueProgress(null);
      } else {
        setQueueProgress({ completed: 0, total: result.queued });
        refetchStats();
        refetchSignals();
      }
    } catch (err) {
      // An empty catch here hid a 71-day always-rejected REFRESH (AF-20261025-07): surface it.
      setRefreshError(refreshFailureMessage(err));
      setIsGenerating(false);
      setQueueProgress(null);
    }
  };

  // Derived market stats — this component polls getQueueStats every 2s and getSignals every
  // 3s while signal generation is running (potentially minutes on a cold cache), and every
  // tick re-rendered this component. These sorts/filters over the full live `stocks` list only
  // need to recompute when the market data itself changes, not on every queue-status tick.
  const { advancers, decliners, topGainers, topLosers, niftyStock } = useMemo(() => ({
    advancers: stocks.filter(s => s.changePct > 0).length,
    decliners: stocks.filter(s => s.changePct < 0).length,
    topGainers: [...stocks].sort((a, b) => b.changePct - a.changePct).slice(0, 5),
    topLosers: [...stocks].sort((a, b) => a.changePct - b.changePct).slice(0, 5),
    niftyStock: stocks.find(s => INDEX_SYMBOLS.includes(s.symbol)) ?? stocks[0],
  }), [stocks]);

  const signalCount = aiSignals.filter(s => s.signal === 'BUY' || s.signal === 'SELL').length;
  const buySignals  = aiSignals.filter(s => s.signal === 'BUY').length;

  // Chart min/max for Y-axis domain
  const chartMin = graphData.length ? Math.min(...graphData.map(d => d.value)) * 0.9995 : 'auto';
  const chartMax = graphData.length ? Math.max(...graphData.map(d => d.value)) * 1.0005 : 'auto';

  // Trend: is today's last value > first value?
  const chartTrending = graphData.length > 1
    ? graphData[graphData.length - 1].value >= graphData[0].value
    : true;
  const chartColor = chartTrending ? emerald : rose;

  // Process VIX data
  const vixResult = (vixData as any)?.resultData;
  const vixGraphData = useMemo(() => {
    if (!vixResult?.chart_data) return [];
    return vixResult.chart_data.split(',').map((v: string, i: number) => ({
      time: i,
      value: parseFloat(v),
    }));
  }, [vixResult]);

  const vixChangeKnown = vixResult?.change_per != null;
  const vixTrending = (vixResult?.change_per ?? 0) >= 0;
  // Falling VIX is bullish (emerald), Rising VIX is bearish (rose)
  const vixColor = !vixChangeKnown ? '#5a6973' : !vixTrending ? emerald : rose;

  const vixMin = vixGraphData.length ? Math.min(...vixGraphData.map(d => d.value)) * 0.98 : 'auto';
  const vixMax = vixGraphData.length ? Math.max(...vixGraphData.map(d => d.value)) * 1.02 : 'auto';

  return (
    <div style={{ padding: '12px 16px', background: 'transparent', minHeight: '100vh' }}>

      {/* ── Macro Regime & Institutional Ticker Bar ───────────────────── */}
      <div style={{ marginBottom: 12 }}>
        <V1MacroRegimeHeader onSelectStock={onSelectStock} />
      </div>

      {/* ── V4 entry point ───────────────────────────────────────────────
          This dashboard (v1) is still the default landing experience, but v4's
          MarketCommandCenter/StockIntelligencePage are already reachable via the sidebar
          ("Market Command"/"Stock Intelligence" in both AppShell.tsx and V2AppShell.tsx) --
          just not prominently, buried among 30+ other nav items. This is a second, more
          discoverable entry point from the page every session actually lands on first. */}
      <button
        onClick={() => navigate('/market-command')}
        style={{
          display: 'flex', alignItems: 'center', justifyContent: 'space-between',
          width: '100%', marginBottom: 12, padding: '10px 16px',
          background: 'linear-gradient(90deg, rgba(11,92,115,0.15), rgba(47,110,163,0.08))',
          border: '1px solid rgba(11,92,115,0.3)', borderRadius: 10,
          cursor: 'pointer', textAlign: 'left',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <Gauge size={16} color="#0b5c73" />
          <div>
            <div style={{ fontSize: 13, fontWeight: 700, color: '#2f414d' }}>
              Try the new Market Command Center
            </div>
            <div style={{ fontSize: 12, color: '#4a5a65', marginTop: 1 }}>
              Regime/breadth header, pre-market briefing, F&amp;O read, sector rotation — the next-gen dashboard
            </div>
          </div>
        </div>
        <ArrowUpRight size={14} color="#0b5c73" style={{ flexShrink: 0 }} />
      </button>

      {/* ── Top Picks entry point ────────────────────────────────────────
          One canonical Buy-classified page (S_ELITE/A_HIGH conviction mirrors the
          classification and is not a graded accuracy scale, AF-20261008-05) instead of navigating through the many screener/scanner
          pages to find what's actually worth acting on. Also surfaces same-day intraday
          picks with an honest gate-open/closed status, previously not shown anywhere. */}
      <button
        onClick={() => navigate('/alpha')}
        style={{
          display: 'flex', alignItems: 'center', justifyContent: 'space-between',
          width: '100%', marginBottom: 12, padding: '10px 16px',
          background: 'linear-gradient(90deg, rgba(21,121,76,0.15), rgba(21,121,76,0.08))',
          border: '1px solid rgba(21,121,76,0.3)', borderRadius: 10,
          cursor: 'pointer', textAlign: 'left',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <TrendingUp size={16} color="#15794c" />
          <div>
            <div style={{ fontSize: 13, fontWeight: 700, color: '#2f414d' }}>
              View Top Picks — Buy-rated names (conviction mirrors the rating)
            </div>
            <div style={{ fontSize: 12, color: '#4a5a65', marginTop: 1 }}>
              S/A-tier Buy calls plus gated intraday picks, instead of scanning every screener page
            </div>
          </div>
        </div>
        <ArrowUpRight size={14} color="#15794c" style={{ flexShrink: 0 }} />
      </button>

      {/* ── Row 0: Market Indices Strip ─────────────────────────────────── */}
      <div style={{ marginBottom: 12 }}>
        <MarketIndices onSelect={(id, name) => onSelectIndex?.(id, name)} />
      </div>

      {/* ── Row 1: KPI Chips ─────────────────────────────────────────────── */}
      <div style={{ display: 'flex', gap: 8, marginBottom: 12 }}>
        <KpiChip
          label="Market Breadth"
          value={`${advancers}↑  ${decliners}↓`}
          sub={advancers > decliners ? 'Bullish bias' : 'Bearish bias'}
          up={advancers > decliners}
          accent={advancers > decliners ? emerald : rose}
          icon={<Activity size={9} />}
        />
        <KpiChip
          label="AI Signals Active"
          value={String(signalCount)}
          sub={`${buySignals} BUY · ${signalCount - buySignals} SELL`}
          up={buySignals > signalCount / 2}
          accent={amber}
          icon={<Cpu size={9} />}
        />
        <KpiChip
          label="Signal Queue"
          value={isGenerating ? `${queueProgress?.completed ?? 0}/${queueProgress?.total ?? 0}` : 'IDLE'}
          sub={isGenerating ? 'Analysing…' : 'Ready'}
          up={null}
          accent={isGenerating ? amber : '#2f414d'}
          icon={<Radio size={9} />}
        />
        {/* 15d trade win rate per side of the published signal geometry: share of resolved trades whose net,
            direction-signed return is above zero (a short wins when the price falls), flat exits included. The
            short leg is a 15-session short (futures/SLB, not a cash-market trade); Sell calls graded as intraday
            shorts are on the Edge Evidence page. Simulated from recorded prices. */}
        <KpiChip
          label="Signal Trade Win Rate · 15d (S = futures/SLB short)"
          value={accuracyMetrics
            ? `L ${pct1(accuracyMetrics.long.netProfitRate)} · S ${pct1(accuracyMetrics.short.netProfitRate)}`
            : '—'}
          sub={accuracyMetrics
            ? [accuracyMetrics.long, accuracyMetrics.short].map(s =>
                `${s.side === 'LONG' ? 'long' : 'short'} n=${s.resolvedSignals.toLocaleString('en-IN')} avg ${s.avgNetReturnPct == null ? '—' : `${s.avgNetReturnPct.toFixed(2)}%`}`,
              ).join(' · ') + ' net of costs'
            : 'No completed outcomes yet'}
          up={accuracyMetrics?.long.netProfitRate == null ? null : accuracyMetrics.long.netProfitRate >= 50}
          accent={emerald}
          icon={<TrendingUp size={9} />}
        />
      </div>

      {/* ── Row 2: Main 3-Column Body ────────────────────────────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-[220px_1fr_280px] gap-2.5 mb-3 [&>*]:min-w-0">

        {/* LEFT: Breadth + Movers */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>

          {/* Breadth gauge */}
          <div className="glass border border-slate-800/50" style={{
            borderRadius: 10,
            padding: '14px 10px',
          }}>
            <SectionLabel><TermText>Breadth</TermText></SectionLabel>
            <BreadthGauge stocks={stocks} />
            <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 8 }}>
              <div style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 11, color: emerald }}>
                ADV {advancers}
              </div>
              <div style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 11, color: '#5f6e78' }}>
                UNCH {stocks.length - advancers - decliners}
              </div>
              <div style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 11, color: rose }}>
                DEC {decliners}
              </div>
            </div>
          </div>

          {/* Top movers */}
          <div className="glass border border-slate-800/50" style={{
            borderRadius: 10,
            padding: '14px 12px',
            flex: 1,
          }}>
            <SectionLabel>Top Gainers</SectionLabel>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 5 }}>
              {topGainers.map(s => (
                <button
                  key={s.symbol}
                  onClick={() => onSelectStock(s.symbol)}
                  style={{
                    display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                    background: 'rgba(21,121,76,0.04)', border: '1px solid rgba(21,121,76,0.1)',
                    borderRadius: 6, padding: '5px 8px', cursor: 'pointer',
                  }}
                >
                  <span style={{ fontFamily: FONT_FAMILY_DISPLAY, fontSize: 12.5, fontWeight: 700, color: '#2f414d', letterSpacing: 0.5 }}>
                    {s.symbol}
                  </span>
                  <span style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 12, color: emerald }}>
                    {fmtPct(s.changePct)}
                  </span>
                </button>
              ))}
            </div>

            <div style={{ margin: '10px 0 8px', height: 1, background: 'rgba(19,33,43,0.04)' }} />

            <SectionLabel>Top Losers</SectionLabel>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 5 }}>
              {topLosers.map(s => (
                <button
                  key={s.symbol}
                  onClick={() => onSelectStock(s.symbol)}
                  style={{
                    display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                    background: 'rgba(189,53,41,0.04)', border: '1px solid rgba(189,53,41,0.1)',
                    borderRadius: 6, padding: '5px 8px', cursor: 'pointer',
                  }}
                >
                  <span style={{ fontFamily: FONT_FAMILY_DISPLAY, fontSize: 12.5, fontWeight: 700, color: '#2f414d', letterSpacing: 0.5 }}>
                    {s.symbol}
                  </span>
                  <span style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 12, color: rose }}>
                    {fmtPct(s.changePct)}
                  </span>
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* CENTER: Nifty Chart + Sector Heatmap */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>

          {/* Nifty chart */}
          <div className="glass border border-slate-800/50" style={{
            borderRadius: 10,
            padding: '14px 16px',
          }}>
            <div className="flex items-center justify-between" style={{ marginBottom: 12 }}>
              <div>
                <SectionLabel>NIFTY 50 — 30D</SectionLabel>
                {graphData.length > 0 && (
                  <div style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 22, fontWeight: 700, color: '#13212b', lineHeight: 1 }}>
                    {graphData[graphData.length - 1].value.toLocaleString('en-IN', { maximumFractionDigits: 0 })}
                  </div>
                )}
              </div>
              {graphData.length > 1 && (
                <div style={{
                  fontFamily: FONT_FAMILY_MONO, fontSize: 12.5,
                  color: chartTrending ? emerald : rose,
                  display: 'flex', alignItems: 'center', gap: 4,
                }}>
                  {chartTrending ? <ArrowUpRight size={12} /> : <ArrowDownRight size={12} />}
                  {fmtPct(((graphData[graphData.length - 1].value - graphData[0].value) / graphData[0].value) * 100)}
                </div>
              )}
            </div>

            <div style={{ height: 180 }}>
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={graphData} margin={{ top: 4, right: 0, bottom: 0, left: 0 }}>
                  <defs>
                    <linearGradient id="chartGradDash" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor={chartColor} stopOpacity={0.25} />
                      <stop offset="95%" stopColor={chartColor} stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="2 4" stroke="rgba(0,0,0,0.04)" vertical={false} />
                  <XAxis dataKey="time" hide />
                  <YAxis hide domain={[chartMin, chartMax]} />
                  <Tooltip
                    contentStyle={{
                      background: '#ffffff', border: '1px solid rgba(0,0,0,0.08)',
                      borderRadius: 8, fontFamily: FONT_FAMILY_MONO, fontSize: 12, color: '#13212b',
                    }}
                    formatter={(v: any) => [v.toLocaleString('en-IN', { maximumFractionDigits: 0 }), 'Nifty']}
                    labelFormatter={() => ''}
                  />
                  <Area
                    type="monotone"
                    dataKey="value"
                    stroke={chartColor}
                    strokeWidth={2}
                    fill="url(#chartGradDash)"
                    dot={false}
                    activeDot={{ r: 4, fill: chartColor, strokeWidth: 0 }}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* VIX chart */}
          {vixResult && (
            <div className="glass border border-slate-800/50" style={{
              borderRadius: 10,
              padding: '14px 16px',
            }}>
              <div className="flex items-center justify-between" style={{ marginBottom: 12 }}>
                <div>
                  <SectionLabel><TermText>India VIX</TermText></SectionLabel>
                  <div style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 22, fontWeight: 700, color: '#13212b', lineHeight: 1 }}>
                    {vixResult.last_trade_price?.toFixed(2)}
                  </div>
                </div>
                <div style={{
                  fontFamily: FONT_FAMILY_MONO, fontSize: 12.5,
                  color: vixColor,
                  display: 'flex', alignItems: 'center', gap: 4,
                }}>
                  {vixTrending ? <ArrowUpRight size={12} /> : <ArrowDownRight size={12} />}
                  {fmtPct(vixResult.change_per)}
                </div>
              </div>

              <div style={{ height: 100 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={vixGraphData} margin={{ top: 4, right: 0, bottom: 0, left: 0 }}>
                    <defs>
                      <linearGradient id="vixGradDash" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor={vixColor} stopOpacity={0.25} />
                        <stop offset="95%" stopColor={vixColor} stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="2 4" stroke="rgba(0,0,0,0.04)" vertical={false} />
                    <XAxis dataKey="time" hide />
                    <YAxis hide domain={[vixMin, vixMax]} />
                    <Tooltip
                      contentStyle={{
                        background: '#ffffff', border: '1px solid rgba(0,0,0,0.08)',
                        borderRadius: 8, fontFamily: FONT_FAMILY_MONO, fontSize: 12, color: '#13212b',
                      }}
                      formatter={(v: any) => [v.toFixed(2), 'VIX']}
                      labelFormatter={() => ''}
                    />
                    <Area
                      type="monotone"
                      dataKey="value"
                      stroke={vixColor}
                      strokeWidth={2}
                      fill="url(#vixGradDash)"
                      dot={false}
                      activeDot={{ r: 4, fill: vixColor, strokeWidth: 0 }}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          {/* Sector Heatmap */}
          <div className="glass border border-slate-800/50" style={{
            borderRadius: 10,
            padding: '14px 16px',
            flex: 1,
          }}>
            <SectionLabel>Sector Heatmap</SectionLabel>
            <SectorHeatmap className="h-full" />
          </div>
        </div>

        {/* RIGHT: AI Signals + News */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>

          {/* AI Signals */}
          <div className="glass border border-slate-800/50" style={{
            borderRadius: 10,
            padding: '14px 12px',
            flex: 1,
            minHeight: 0,
            overflow: 'hidden',
            display: 'flex', flexDirection: 'column',
          }}>
            <div className="flex items-center justify-between" style={{ marginBottom: 10 }}>
              <SectionLabel>AI Signals</SectionLabel>
              <button
                onClick={handleGenerateSignals}
                disabled={isGenerating}
                style={{
                  fontFamily: FONT_FAMILY_MONO, fontSize: 11,
                  color: isGenerating ? '#5a6973' : amber,
                  background: 'transparent', border: 'none', cursor: isGenerating ? 'not-allowed' : 'pointer',
                  display: 'flex', alignItems: 'center', gap: 4,
                }}
              >
                <RefreshCw size={9} className={isGenerating ? 'animate-spin' : ''} />
                {isGenerating ? 'SCANNING' : 'REFRESH'}
              </button>
            </div>

            {refreshError && (
              <div role="alert" style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 11, color: '#bd3529', marginBottom: 8 }}>
                {refreshError}
              </div>
            )}

            {/* Progress bar */}
            {isGenerating && queueProgress && queueProgress.total > 0 && (
              <div style={{ marginBottom: 8 }}>
                <div style={{ height: 2, background: 'rgba(0,0,0,0.05)', borderRadius: 1, overflow: 'hidden' }}>
                  <motion.div
                    style={{ height: '100%', background: amber, borderRadius: 1 }}
                    animate={{ width: `${Math.round((queueProgress.completed / queueProgress.total) * 100)}%` }}
                    transition={{ duration: 0.4 }}
                  />
                </div>
                <div style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 11, color: '#5a6973', marginTop: 3, textAlign: 'right' }}>
                  {queueProgress.completed}/{queueProgress.total}
                </div>
              </div>
            )}

            <div style={{ flex: 1, overflowY: 'auto' }} className="hide-scrollbar">
              {aiSignals.length > 0 ? (
                aiSignals.slice(0, 8).map((sig, i) => (
                  <SignalCard
                    key={`${sig.symbol}-${i}`}
                    signal={sig}
                    onClick={() => onSelectStock(sig.symbol)}
                    onHistory={() => setHistorySymbol(sig.symbol)}
                  />
                ))
              ) : (
                <div className="flex flex-col items-center justify-center py-12">
                  <Zap size={24} style={{ color: `${amber}33` }} />
                  <p style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 11, color: '#5a6973', marginTop: 10 }}>
                    {/* aiSignals only fill after an on-demand Refresh run -- "ENGINE INITIALISING"
                        claimed work in progress while nothing was running (AF-20260930-45). */}
                    {isGenerating ? 'GENERATING…' : 'NO SIGNALS THIS SESSION — PRESS REFRESH'}
                  </p>
                </div>
              )}
            </div>
          </div>

          {/* Latest News */}
          <div className="glass border border-slate-800/50" style={{
            borderRadius: 10,
            padding: '14px 12px',
          }}>
            <SectionLabel>Live News</SectionLabel>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {news.slice(0, 4).map(item => (
                <div key={item.id} style={{ borderBottom: '1px solid rgba(0,0,0,0.05)', paddingBottom: 8 }}>
                  <div className="flex items-center gap-2" style={{ marginBottom: 3 }}>
                    <span style={{
                      fontFamily: FONT_FAMILY_MONO, fontSize: 11,
                      color: item.category === 'Economy' ? '#9a620f' : item.category === 'Stock' ? '#2f6ea3' : '#64508f',
                      background: item.category === 'Economy' ? 'rgba(154,98,15,0.1)' : item.category === 'Stock' ? 'rgba(47,110,163,0.1)' : 'rgba(167,139,250,0.1)',
                      padding: '1px 5px', borderRadius: 3,
                    }}>{item.category}</span>
                    <span style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 11, color: '#5a6973' }}>{item.time}</span>
                  </div>
                  <p style={{ fontFamily: FONT_FAMILY_DISPLAY, fontSize: 12.5, fontWeight: 600, color: '#5a6973', lineHeight: 1.4, display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
                    {item.title}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* ── Institutional Confluence & Derivatives Grid ───────────────────── */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mb-3">
        <V1ConfluenceMatrixWidget onSelectStock={onSelectStock} />
        <V1SmartMoneyFlowWidget onSelectStock={onSelectStock} />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mb-3">
        <V1FnOMicrostructureWidget onSelectStock={onSelectStock} />
        <V1TradeRiskCalculatorWidget />
      </div>
      <div className="glass border border-slate-800/50" style={{ borderRadius: 10, padding: '10px 16px', marginBottom: 12 }}>
        <MarketMoodGauge />
      </div>

      {/* ── Row 2.6: Quant Performance — see the query block above for provenance. ─────────── */}
      <div style={{ display: 'flex', gap: 10, marginBottom: 12, flexWrap: 'wrap' }}>
        {/* V-10: strategy_performance 'overall' = every technical signal_outcomes row (path_barrier
            label), NEUTRAL in the denominator, gross -- not an ensemble. */}
        <KpiChip
          label={`Technical Resolver WIN Label Rate · ${perfDashboard?.overall?.horizon_days ?? '—'}d`}
          value={perfDashboard?.overall?.win_rate != null ? `${(perfDashboard.overall.win_rate * 100).toFixed(1)}%` : '—'}
          sub={perfDashboard?.overall?.total_signals != null
            ? `n=${Number(perfDashboard.overall.total_signals).toLocaleString('en-IN')} · technical path-barrier labels, not net-profit rate${perfDashboard.overall.last_computed ? ` · as of ${String(perfDashboard.overall.last_computed).slice(0, 10)}` : ''}`
            : undefined}
          accent={emerald}
          icon={<Gauge size={11} />}
        />
        <KpiChip
          label={`Sharpe · ${perfDashboard?.overall?.horizon_days ?? '—'}d trades, ×√(252/h)`}
          value={perfDashboard?.overall?.sharpe_ratio != null ? perfDashboard.overall.sharpe_ratio.toFixed(2) : '—'}
          accent={amber}
          icon={<TrendingUp size={11} />}
        />
        <KpiChip
          label="Graded Signals"
          value={perfDashboard?.overall?.total_signals != null ? String(perfDashboard.overall.total_signals) : '—'}
          accent="#5a6973"
          icon={<Radio size={11} />}
        />
        <KpiChip
          label="Alpha vs Nifty 50"
          value={perfDashboard?.overall?.alpha_vs_nifty != null ? `${perfDashboard.overall.alpha_vs_nifty >= 0 ? '+' : ''}${perfDashboard.overall.alpha_vs_nifty.toFixed(2)}%` : '—'}
          accent={perfDashboard?.overall?.alpha_vs_nifty != null ? (perfDashboard.overall.alpha_vs_nifty >= 0 ? emerald : rose) : '#5a6973'}
          icon={<BarChart2 size={11} />}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-[2fr_1fr] gap-2.5 mb-3 [&>*]:min-w-0">
        <div className="glass border border-slate-800/50" style={{ borderRadius: 10, padding: '14px 16px' }}>
          <SectionLabel>FII &amp; DII Daily Flow</SectionLabel>
          {fiiDiiFlowData.length > 0 ? (
            <div style={{ height: 220 }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={fiiDiiFlowData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(19,33,43,0.04)" vertical={false} />
                  <XAxis dataKey="date" tick={{ fill: '#5a6973', fontSize: 11 }} />
                  <YAxis tick={{ fill: '#5a6973', fontSize: 11 }} />
                  <Tooltip contentStyle={{ backgroundColor: '#ffffff', border: '1px solid #dde5e9' }} />
                  <Bar dataKey="FII" fill={rose} radius={[2, 2, 0, 0]} name="FII Net" />
                  <Bar dataKey="DII" fill={emerald} radius={[2, 2, 0, 0]} name="DII Net" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : <div style={{ height: 220, display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#5a6973', fontSize: 12 }}>No flow data</div>}
        </div>
        <div className="glass border border-slate-800/50" style={{ borderRadius: 10, padding: '14px 16px' }}>
          <SectionLabel>Feature Importances</SectionLabel>
          {featureImportanceData.length > 0 ? (
            <div style={{ height: 220 }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={featureImportanceData} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(19,33,43,0.04)" horizontal={false} />
                  <XAxis type="number" hide />
                  <YAxis dataKey="name" type="category" tick={{ fill: '#4a5a65', fontSize: 11 }} width={90} />
                  <Tooltip contentStyle={{ backgroundColor: '#ffffff', border: '1px solid #dde5e9' }} />
                  <Bar dataKey="Weight" fill="#64508f" radius={[0, 2, 2, 0]} name="Weight %" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : <div style={{ height: 220, display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#5a6973', fontSize: 12 }}>No features loaded</div>}
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5 mb-3 [&>*]:min-w-0">
        <div className="glass border border-slate-800/50" style={{ borderRadius: 10, padding: '14px 16px' }}>
          <SectionLabel>Active Model Registry</SectionLabel>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            {(perfDashboard?.latestModel ?? []).map((m: any, i: number) => (
              <div key={i} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '8px 10px', borderRadius: 8, background: 'rgba(19,33,43,0.02)', border: '1px solid rgba(19,33,43,0.04)' }}>
                <div>
                  <div style={{ fontSize: 12.5, fontWeight: 700, color: '#2f414d' }}>{m.model_name}</div>
                  <div style={{ fontSize: 11, color: '#5a6973', textTransform: 'sentence' }}>{m.model_type}</div>
                </div>
                <div style={{ textAlign: 'right' }}>
                  <div style={{ fontSize: 12.5, fontWeight: 700, color: '#0b5c73' }}>AUC: {m.cv_roc_auc != null ? m.cv_roc_auc.toFixed(3) : 'N/A'}</div>
                  <div style={{ fontSize: 11, color: '#5a6973' }}>{m.training_samples} samples</div>
                </div>
              </div>
            ))}
            {(!perfDashboard?.latestModel || perfDashboard.latestModel.length === 0) && (
              <div style={{ fontSize: 12, color: '#5a6973', textAlign: 'center', padding: '12px 0' }}>No models registered</div>
            )}
          </div>
        </div>
        <div className="glass border border-slate-800/50" style={{ borderRadius: 10, padding: '14px 16px' }}>
          <SectionLabel>Top Strategy Performance</SectionLabel>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            {(perfDashboard?.topSignals ?? []).map((s: any, i: number) => (
              <div key={i} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '8px 10px', borderRadius: 8, background: 'rgba(19,33,43,0.02)', border: '1px solid rgba(19,33,43,0.04)' }}>
                <div>
                  <div style={{ fontSize: 12.5, fontWeight: 700, color: '#2f414d', textTransform: 'sentence' }}>{s.strategy_name?.replace(/_/g, ' ')}</div>
                  <div style={{ fontSize: 11, color: '#5a6973' }}>{s.total_signals} total signals</div>
                </div>
                <div style={{ textAlign: 'right' }}>
                  <div style={{ fontSize: 12.5, fontWeight: 700, color: emerald }}>{s.win_rate != null ? `${(s.win_rate * 100).toFixed(1)}% WR` : '—'}</div>
                  <div style={{ fontSize: 11, color: '#5a6973' }}>Sharpe: {s.sharpe_ratio != null ? s.sharpe_ratio.toFixed(2) : 'N/A'}</div>
                </div>
              </div>
            ))}
            {(!perfDashboard?.topSignals || perfDashboard.topSignals.length === 0) && (
              <div style={{ fontSize: 12, color: '#5a6973', textAlign: 'center', padding: '12px 0' }}>No strategy data</div>
            )}
          </div>
        </div>
      </div>

      {/* ── Row 3: Index Overview + Global Markets ────────────────────────── */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5 mb-3 [&>*]:min-w-0">
        <div className="glass border border-slate-800/50" style={{ borderRadius: 10, padding: '14px 16px' }}>
          <SectionLabel>Index Overview</SectionLabel>
          <IndexOverview onSelectIndex={onSelectIndex} />
        </div>
        <div className="glass border border-slate-800/50" style={{ borderRadius: 10, padding: '14px 16px' }}>
          <SectionLabel>Global Markets</SectionLabel>
          <GlobalMarkets />
        </div>
      </div>

      {/* ── Row 3.4: Market Breadth (Intraday) — same shared, 10s-polled widget used on
          Market Command Center and the Index Detail page. ─────────────────────────────── */}
      <div style={{ marginBottom: 12 }}>
        <MarketBreadthIntraday ex="N" refetchInterval={10000} />
      </div>

      {/* ── Row 3.5: Activity Feed — reverse-chronological signals + news, so a trader can
          scan "what happened, in order" right from the landing page. ────────────────────── */}
      <div className="glass border border-slate-800/50" style={{ borderRadius: 10, padding: '14px 16px', marginBottom: 12 }}>
        <SectionLabel>Activity Feed</SectionLabel>
        <ActivityFeed onSelectStock={onSelectStock} />
      </div>

      {/* ── Row 4: Top Movers ─────────────────────────────────────────────── */}
      <div style={{ marginBottom: 12 }}>
        <TopMoversIntelligence onSelectStock={onSelectStock} userId={userId} />
      </div>

      {/* ── Row 5: Intraday Breakouts ────────────────────────────────────── */}
      <div style={{ marginBottom: 12 }}>
        <IntradayBreakouts onSelectStock={onSelectStock} />
      </div>

      {/* ── Row 6: Momentum ──────────────────────────────────────────────── */}
      <div>
        <MomentumIntelligence watchlist={watchlist} onToggle={onToggleWatchlist} onSelectStock={onSelectStock} />
      </div>

      {/* Pre-Market Intelligence */}
      <div className="mt-6">
        <PremarketPanel onSelectStock={onSelectStock} />
      </div>

      {/* ── Row 7: Live Market Screener ──────────────────────────────────── */}
      <div style={{ marginTop: 24, marginBottom: 12 }}>
        <LiveMarketScreener onSelectStock={onSelectStock} />
      </div>

      {/* ── Row 8: EOD Market Screener ───────────────────────────────────── */}
      <div style={{ marginTop: 24, marginBottom: 12 }}>
        <EODMarketScreener onSelectStock={onSelectStock} />
      </div>

      {/* ── Modals ───────────────────────────────────────────────────────── */}
      <AnimatePresence>
        {historySymbol && (
          <SignalHistoryModal symbol={historySymbol} onClose={() => setHistorySymbol(null)} />
        )}
      </AnimatePresence>

      {/* ponytail: dead "AI Deep Analysis" modal deleted — selectedSignal was never set to
          non-null anywhere (card click already navigates to the full stock page instead),
          so nothing in this file requests a second, weaker preview path. */}
    </div>
  );
};

export default DashboardPage;
