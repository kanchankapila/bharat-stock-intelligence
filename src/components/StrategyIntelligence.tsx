import React, { useEffect, useState, useMemo } from 'react';
import { Link } from 'react-router-dom';
import { trpc } from '../lib/trpc';
import {
  TrendingUp, BarChart3, Zap, Shield, Star,
  RefreshCw, ChevronUp, ChevronDown, Activity, Target,
  AlertCircle, CheckCircle2, Loader2, SlidersHorizontal, X,
  ArrowDownRight, ArrowUpRight, Radio,
} from 'lucide-react';
import { cn } from '../lib/utils';
import { debtToEquityRatio } from '../lib/format';
import { LegacyScoreBanner } from './CanonicalSourceNote';
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip } from 'recharts';
import { marketHoursRefetchInterval } from '../lib/timeFormat';
import { PriceFreshnessBadge } from './PriceFreshnessBadge';
import type { FactorBacktestFactor } from '../server/factorBacktestOutput';
import { auth } from '../lib/firebase';
import { onAuthStateChanged } from 'firebase/auth';
import { TermText } from './TermText';

type Strategy = 'composite' | 'momentum' | 'quality' | 'value' | 'confluence' | 'investment_picks';

interface Filters {
  minSharpe?: number;
  maxVol?: number;
  maxDrawdown?: number;
  aboveSma200?: boolean;
  maxPE?: number;
  minROE?: number;
  maxDebtToEquity?: number;
  minPiotroski?: number;
  minMarketCapCr?: number;
}

interface StrategyStock {
  symbol: string;
  name?: string;
  composite_class: string;
  rank_composite: number;
  rank_momentum: number;
  rank_quality: number;
  rank_value: number;
  rank_confluence?: number;
  return_12m?: number;
  return_6m?: number;
  return_3m?: number;
  sharpe_ratio?: number;
  annualized_vol?: number;
  max_drawdown_1y?: number;
  above_sma200?: number;
  trailing_pe?: number;
  forward_pe?: number;
  debt_to_equity?: number;
  return_on_equity?: number;
  piotroski_f_score?: number;
  bullish_screener_count?: number;
  bearish_screener_count?: number;
  screener_net_score?: number;
}

type MarketIndexQuote = {
  value?: number | null;
  change?: number | null;
  changePct?: number | null;
  stale?: boolean;
};

export function normalizeMarketIndexQuote(quote?: MarketIndexQuote | null) {
  const finite = (value: number | null | undefined) =>
    typeof value === 'number' && Number.isFinite(value) ? value : null;
  const value = finite(quote?.value);
  return {
    value,
    change: finite(quote?.change),
    changePct: finite(quote?.changePct),
    stale: quote?.stale === true || value === null,
  };
}

const MARKET_INDICES = [
  { key: 'nifty50', label: 'NIFTY 50' },
  { key: 'sensex', label: 'SENSEX' },
  { key: 'bankNifty', label: 'BANK NIFTY' },
] as const;

function StrategyMarketPulse() {
  const marketQuery = trpc.getMarketOverview.useQuery(undefined, {
    staleTime: 5_000,
    refetchInterval: marketHoursRefetchInterval(15_000),
    refetchOnWindowFocus: false,
  });
  const breadthQuery = trpc.getIntradayBreadth.useQuery(undefined, {
    staleTime: 20_000,
    refetchInterval: marketHoursRefetchInterval(30_000),
    refetchOnWindowFocus: false,
  });

  const quotesAvailable = MARKET_INDICES.some(({ key }) => {
    const quote = normalizeMarketIndexQuote(marketQuery.data?.[key]);
    return quote.value !== null && !quote.stale;
  });
  const breadth = breadthQuery.data;

  return (
    <section className="v1-card relative overflow-hidden p-4 md:p-5">
      <div className="pointer-events-none absolute -right-16 -top-20 h-56 w-56 rounded-full bg-cyan-500/[0.06] blur-3xl" />
      <div className="relative space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex items-start gap-3">
            <div className="rounded-xl border border-cyan-500/20 bg-cyan-500/10 p-2 text-cyan-300">
              <Radio className="h-4 w-4" />
            </div>
            <div>
              <p className="v1-data-label">Market tape · spot indices</p>
              <p className="mt-1 text-xs text-slate-500">Latest provider spot snapshots; independent of the slower quant-score refresh.</p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <span className={cn(
              'flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider',
              quotesAvailable ? 'text-emerald-400' : 'text-amber-400'
            )}>
              <span className={cn('h-1.5 w-1.5 rounded-full', quotesAvailable ? 'bg-emerald-400' : 'bg-amber-400')} />
              {quotesAvailable ? 'Feed responding' : marketQuery.isLoading ? 'Connecting' : 'No fresh quotes'}
            </span>
            <PriceFreshnessBadge updatedAt={marketQuery.dataUpdatedAt} thresholdMs={30_000} label="feed checked" />
          </div>
        </div>

        <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
          {MARKET_INDICES.map(({ key, label }) => {
            const quote = normalizeMarketIndexQuote(marketQuery.data?.[key]);
            const positive = (quote.change ?? quote.changePct ?? 0) >= 0;
            const tone = quote.stale
              ? 'border-amber-500/20 bg-amber-500/[0.04]'
              : positive
                ? 'border-emerald-500/20 bg-emerald-500/[0.04]'
                : 'border-rose-500/20 bg-rose-500/[0.04]';

            return (
              <div key={key} className={cn('rounded-xl border px-3 py-3', tone)}>
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[10px] font-bold tracking-[0.16em] text-slate-400">{label}</span>
                  <span className={cn(
                    'text-[9px] font-bold uppercase tracking-wider',
                    quote.stale ? 'text-amber-400' : 'text-emerald-400'
                  )}>
                    {quote.stale ? (quote.value == null ? 'Unavailable' : 'Delayed') : 'Spot'}
                  </span>
                </div>
                <div className="mt-2 flex items-end justify-between gap-3">
                  <span className="font-display text-xl font-bold tabular-nums text-white">
                    {quote.value == null ? '—' : quote.value.toLocaleString('en-IN', { maximumFractionDigits: 2 })}
                  </span>
                  <span className={cn(
                    'flex items-center gap-1 text-xs font-semibold tabular-nums',
                    quote.stale ? 'text-slate-500' : positive ? 'text-emerald-400' : 'text-rose-400'
                  )}>
                    {quote.changePct == null ? null : positive
                      ? <ArrowUpRight className="h-3 w-3" />
                      : <ArrowDownRight className="h-3 w-3" />}
                    {quote.changePct == null ? '—' : `${positive ? '+' : ''}${quote.changePct.toFixed(2)}%`}
                  </span>
                </div>
                <p className="mt-1 text-[10px] tabular-nums text-slate-500">
                  {quote.change == null ? 'Change unavailable' : `${quote.change >= 0 ? '+' : ''}${quote.change.toFixed(2)} pts`}
                </p>
              </div>
            );
          })}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-800/80 pt-3 text-[10px]">
          <span className="font-bold uppercase tracking-[0.14em] text-slate-500"><TermText>Intraday breadth snapshot</TermText></span>
          <span className={cn(
            'tabular-nums',
            breadth?.isStale === false ? 'text-emerald-400' : 'text-amber-400'
          )}>
            {breadthQuery.isLoading
              ? 'Loading'
              : breadth?.ageMinutes == null
                ? 'Unavailable'
                : `${breadth.isStale ? 'Delayed' : 'Updated'} · ${breadth.ageMinutes}m ago`}
          </span>
        </div>

        {(marketQuery.error || breadthQuery.error) && (
          <p role="alert" className="text-xs text-rose-300">
            Market data issue: {marketQuery.error?.message ?? breadthQuery.error?.message}
          </p>
        )}
        <p className="text-[10px] text-slate-600">“Feed checked” is the latest API response time, not an exchange-provided quote timestamp.</p>
      </div>
    </section>
  );
}

const FACTOR_BACKTEST_OPTIONS: { value: FactorBacktestFactor; label: string }[] = [
  { value: 'momentum_12_1', label: '12–1 momentum' },
  { value: 'mean_reversion_14', label: '14-session mean reversion' },
  { value: 'reversal_x_delivery', label: 'Reversal + delivery' },
  { value: 'momentum_ex_lottery', label: 'Momentum excluding lottery-like names' },
  { value: 'low_vol', label: 'Low volatility' },
  { value: 'value_book_to_price', label: 'Book-to-price value (provisional)' },
];

function formatBacktestMetric(value: number | null | undefined, suffix = '%') {
  return value == null || !Number.isFinite(value) ? '—' : `${value.toFixed(2)}${suffix}`;
}

export function FactorBacktestLab() {
  const [factor, setFactor] = useState<FactorBacktestFactor>('momentum_12_1');
  const [jobId, setJobId] = useState<string | null>(null);
  const [signedIn, setSignedIn] = useState(Boolean(auth.currentUser));
  useEffect(() => onAuthStateChanged(auth, user => setSignedIn(Boolean(user))), []);
  const enqueue = trpc.runFactorBacktest.useMutation({
    onSuccess: ({ jobId: nextJobId }) => setJobId(nextJobId),
  });
  const status = trpc.getFactorBacktestStatus.useQuery(
    { jobId: jobId ?? '' },
    {
      enabled: jobId !== null,
      refetchInterval: query => {
        const state = query.state.data?.state;
        return state === 'completed' || state === 'failed' || state === 'not_found' ? false : 3_000;
      },
    },
  );

  const run = status.data?.result;
  const result = run?.result;
  const selectedFactor = FACTOR_BACKTEST_OPTIONS.find(option => option.value === factor)!;
  const runFactor = FACTOR_BACKTEST_OPTIONS.find(option => option.value === (status.data?.factor ?? run?.factor ?? factor))!;
  const queued = status.data?.state;
  const checkingStatus = jobId !== null && !status.data && !status.error;
  const isRunning = enqueue.isPending
    || checkingStatus
    || queued === 'waiting'
    || queued === 'active'
    || queued === 'delayed';
  const years = result
    ? Object.entries(result.excess_by_year_pct).sort(([a], [b]) => Number(a) - Number(b))
    : [];
  const benchmarkSane = result?.benchmark_sane === true;
  const queueErrorMessage = enqueue.error?.message === 'Missing bearer token'
    ? 'Sign in with an admin account to queue this run.'
    : enqueue.error?.message === 'Admin access required'
      ? 'Your account is not authorized to queue this admin-only run.'
      : enqueue.error?.message;

  return (
    <section className="v1-card space-y-4 p-4 md:p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="v1-data-label">Swing / delivery research</p>
          <h3 className="mt-1 font-display text-lg font-bold text-white">Cost-aware factor portfolio test</h3>
          <p className="mt-1 max-w-3xl text-xs leading-relaxed text-slate-400">
            Queue one fixed-protocol historical run. This is a full-sample description, not an out-of-sample test,
            forecast, or recommendation.
          </p>
        </div>
        <span className="rounded-full border border-amber-500/25 bg-amber-500/[0.06] px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider text-amber-300">
          Admin run · serialized
        </span>
      </div>

      <div className="grid gap-3 md:grid-cols-[minmax(0,1fr)_auto] md:items-end">
        <label className="block space-y-1.5">
          <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500">Factor</span>
          <select
            value={factor}
            onChange={event => setFactor(event.target.value as FactorBacktestFactor)}
            disabled={isRunning}
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-200 outline-none focus:border-cyan-500/50"
          >
            {FACTOR_BACKTEST_OPTIONS.map(option => (
              <option key={option.value} value={option.value}>{option.label}</option>
            ))}
          </select>
        </label>
        <button
          type="button"
          onClick={() => {
            if (!auth.currentUser) {
              setSignedIn(false);
              return;
            }
            setJobId(null);
            enqueue.mutate({ factor });
          }}
          disabled={!signedIn || isRunning}
          className="v1-btn-primary inline-flex items-center justify-center gap-2 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {isRunning ? <Loader2 className="h-4 w-4 animate-spin" /> : <BarChart3 className="h-4 w-4" />}
          {enqueue.isPending ? 'Queueing…' : checkingStatus ? 'Checking status…' : queued === 'waiting' || queued === 'delayed' ? 'Queued…' : queued === 'active' ? 'Running…' : 'Run factor test'}
        </button>
      </div>

      {!signedIn && (
        <p role="status" className="text-xs text-amber-300">
          Sign in with an admin account to queue this run.
        </p>
      )}

      {factor === 'value_book_to_price' && (
        <p className="rounded-lg border border-amber-500/20 bg-amber-500/[0.04] px-3 py-2 text-xs text-amber-200">
          Provisional: the historical provider value series is backfilled and may not be point-in-time. Treat this run as exploratory only.
        </p>
      )}

      <div className="grid gap-2 text-[10px] text-slate-400 sm:grid-cols-2 lg:grid-cols-4">
        <span className="rounded-lg border border-slate-800 bg-slate-950/50 px-3 py-2">From 2021-01-01 · top 50 · long-only</span>
        <span className="rounded-lg border border-slate-800 bg-slate-950/50 px-3 py-2">21-session rebalance · next-open entry</span>
        <span className="rounded-lg border border-slate-800 bg-slate-950/50 px-3 py-2">25 bps per side · Rs 1 crore minimum ADT</span>
        <span className="rounded-lg border border-slate-800 bg-slate-950/50 px-3 py-2">Survivorship fill enabled · no shorts</span>
      </div>

      {queueErrorMessage && (
        <p role="alert" className="text-xs text-rose-300">
          Could not queue the backtest: {queueErrorMessage}
        </p>
      )}
      {status.error && (
        <div role="alert" className="flex flex-wrap items-center justify-between gap-2 text-xs text-rose-300">
          <span>Could not load backtest status: {status.error.message}</span>
          <button type="button" onClick={() => status.refetch()} className="v1-btn-secondary">Retry status</button>
        </div>
      )}
      {status.data && (
        <div className="space-y-3 border-t border-slate-800 pt-3">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <span className="font-semibold text-slate-200">
              {runFactor.label} · {queued === 'completed' ? 'complete' : queued === 'failed' ? 'failed' : queued === 'not_found' ? 'run no longer available' : queued ?? 'checking'}
            </span>
            {jobId && <span className="font-mono text-[10px] text-slate-600">Job {jobId}</span>}
          </div>

          {queued === 'failed' && status.data.failedReason && (
            <p role="alert" className="text-xs text-rose-300">{status.data.failedReason}</p>
          )}
          {queued === 'not_found' && (
            <p className="text-xs text-amber-300">The job record is no longer retained. Start a new run to view results.</p>
          )}

          {result && (
            <div className="space-y-3">
              {run.factor === 'value_book_to_price' && (
                <p className="rounded-lg border border-amber-500/20 bg-amber-500/[0.04] px-3 py-2 text-xs text-amber-200">
                  Provisional: the historical provider value series is backfilled and may not be point-in-time. Treat this result as exploratory only.
                </p>
              )}
              <p className="text-[10px] text-slate-500">
                {result.periods} rebalance periods · {years.length ? `calendar years ${years[0][0]}–${years[years.length - 1][0]}` : 'no annual slices'} · completed {new Date(run.completedAt).toLocaleString()}
              </p>
              {!benchmarkSane && (
                <p role="alert" className="rounded-lg border border-rose-500/25 bg-rose-500/[0.05] px-3 py-2 text-xs text-rose-200">
                  The harness marked its universe benchmark implausible. Excess and t-statistic comparisons are suppressed; do not interpret this run until the benchmark issue is investigated.
                </p>
              )}
              <div className="grid grid-cols-2 gap-2 md:grid-cols-3 xl:grid-cols-6">
                {[
                  ['Net / rebalance', formatBacktestMetric(result.net_per_period_pct)],
                  ['Net CAGR', formatBacktestMetric(result.cagr_net_pct)],
                  ['Excess vs universe', formatBacktestMetric(benchmarkSane ? result.net_excess_vs_universe_pct : null)],
                  ['Excess t-stat¹', formatBacktestMetric(benchmarkSane ? result.excess_t_stat : null, '')],
                  ['Annual cost drag', formatBacktestMetric(result.annual_cost_drag_pct)],
                  ['Max drawdown', formatBacktestMetric(result.max_drawdown_pct)],
                ].map(([label, value]) => (
                  <div key={label} className="rounded-lg border border-slate-800 bg-slate-950/50 px-3 py-2">
                    <p className="text-[9px] font-bold uppercase tracking-wider text-slate-500"><TermText>{label}</TermText></p>
                    <p className="mt-1 font-display text-sm font-bold tabular-nums text-slate-100">{value}</p>
                  </div>
                ))}
              </div>
              {result.index_name && (
                <p className="text-xs text-slate-400">
                  Excess vs {result.index_name}: <span className="font-semibold text-slate-200">{formatBacktestMetric(benchmarkSane ? result.net_excess_vs_index_pct : null)}</span>
                </p>
              )}
              <div>
                <p className="mb-2 text-[9px] font-bold uppercase tracking-wider text-slate-500">
                  Annual net excess vs universe · {benchmarkSane ? 'descriptive' : 'void: implausible benchmark'}
                </p>
                <div className="flex flex-wrap gap-2">
                  {years.map(([year, excess]) => (
                    <span key={year} className="rounded-md border border-slate-800 px-2 py-1 text-[10px] tabular-nums text-slate-300">
                      {year} {formatBacktestMetric(benchmarkSane ? excess : null)}
                    </span>
                  ))}
                </div>
              </div>
              <p className="text-[10px] leading-relaxed text-slate-500">
                ¹ Descriptive statistic only; periods may be dependent. No holdout period is used, and this result does not validate any live ranking or imply future returns.
              </p>
              {run.failures.length > 0 && (
                <div role="alert" className="rounded-lg border border-amber-500/20 bg-amber-500/[0.04] px-3 py-2 text-xs text-amber-200">
                  Harness reported partial failures: {run.failures.join(' · ')}
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </section>
  );
}

const CLASS_COLORS: Record<string, { bg: string; text: string; dot: string; border: string; pill: string }> = {
  'Strong Buy': { bg: 'bg-emerald-500/10', text: 'text-emerald-400', dot: 'bg-emerald-400', border: 'border-emerald-500/30', pill: 'v1-stat-pill-up' },
  'Buy':        { bg: 'bg-teal-500/10',    text: 'text-teal-400',    dot: 'bg-teal-400',    border: 'border-teal-500/30',    pill: 'v1-stat-pill-up' },
  'Hold':       { bg: 'bg-amber-500/10',   text: 'text-amber-400',   dot: 'bg-amber-400',   border: 'border-amber-500/30',   pill: 'v1-stat-pill-neutral' },
  'Avoid':      { bg: 'bg-orange-500/10',  text: 'text-orange-400',  dot: 'bg-orange-400',  border: 'border-orange-500/30',  pill: 'v1-stat-pill-down' },
  'Sell':       { bg: 'bg-rose-500/10',    text: 'text-rose-400',    dot: 'bg-rose-400',    border: 'border-rose-500/30',    pill: 'v1-stat-pill-down' },
};

const STRATEGY_CHART_COLOR: Record<string, string> = {
  indigo: '#6366f1', emerald: '#10b981', sky: '#0ea5e9', amber: '#f59e0b', violet: '#8b5cf6',
};

const STRATEGIES: { id: Strategy; label: string; icon: React.ElementType; desc: string }[] = [
  { id: 'composite', label: 'Composite',  icon: Star,      desc: 'Best overall: momentum + quality + value + screener confluence' },
  { id: 'momentum',  label: 'Momentum',   icon: TrendingUp, desc: '12M/6M/3M price return weighted, above 200-SMA' },
  { id: 'quality',   label: 'Quality',    icon: Shield,    desc: 'Sharpe ratio, ROE, operating margins, Piotroski F-Score' },
  { id: 'value',     label: 'Value',      icon: BarChart3, desc: 'Trailing/forward PE, earnings yield, D/E ratio' },
  { id: 'confluence',label: 'Confluence', icon: Zap,       desc: 'Screener breadth across Trendlyne + MoneyControl' },
  { id: 'investment_picks', label: 'Best Buys', icon: Star, desc: 'Highest conviction buys: positive trend + high quality + high multi-screener confluence' },
];

function ScoreBar({ value, color = 'indigo' }: { value: number; color?: string }) {
  const colorMap: Record<string, string> = {
    indigo: 'bg-indigo-500',
    emerald: 'bg-emerald-500',
    amber: 'bg-amber-500',
    sky: 'bg-sky-500',
    violet: 'bg-violet-500',
  };
  return (
    <div className="flex items-center gap-2">
      <div className="flex-1 h-1 bg-slate-800 rounded-full overflow-hidden">
        <div className={cn('h-full rounded-full', colorMap[color] || 'bg-indigo-500')} style={{ width: `${Math.max(0, Math.min(100, value))}%` }} />
      </div>
      <span className="text-xs font-bold tabular-nums text-slate-300 w-8 text-right">{value.toFixed(0)}</span>
    </div>
  );
}

function ClassBadge({ cls }: { cls: string }) {
  const c = CLASS_COLORS[cls] ?? CLASS_COLORS['Hold'];
  return (
    <span className={cn('v1-badge text-[10px] font-display uppercase tracking-wider', c.bg, c.border, c.text)}>
      <span className={cn('w-1.5 h-1.5 rounded-full', c.dot)} />
      {cls}
    </span>
  );
}

function fmt(v?: number | null, dec = 1, suffix = '') {
  if (v == null || isNaN(v)) return <span className="text-slate-600">—</span>;
  const s = v.toFixed(dec) + suffix;
  return <span>{s}</span>;
}

function fmtPct(v?: number | null) {
  if (v == null || isNaN(v)) return <span className="text-slate-600">—</span>;
  const cls = v >= 0 ? 'text-emerald-400' : 'text-rose-400';
  return <span className={cls}>{v >= 0 ? '+' : ''}{v.toFixed(1)}%</span>;
}

interface SortState { key: string; dir: 'asc' | 'desc' }

function SortableHeader({ label, sortKey, sort, onSort }: { label: string; sortKey: string; sort: SortState; onSort: (k: string) => void }) {
  const active = sort.key === sortKey;
  return (
    <th
      className="text-left py-2 px-3 text-[10px] font-bold font-display uppercase tracking-wider text-slate-500 cursor-pointer hover:text-slate-300 select-none whitespace-nowrap"
      onClick={() => onSort(sortKey)}
    >
      <span className="flex items-center gap-1">
        {label}
        {active ? (sort.dir === 'desc' ? <ChevronDown className="w-3 h-3" /> : <ChevronUp className="w-3 h-3" />) : null}
      </span>
    </th>
  );
}

function FilterPanel({ filters, onChange, onClose }: { filters: Filters; onChange: (f: Filters) => void; onClose: () => void }) {
  const [local, setLocal] = useState<Filters>(filters);

  function apply() { onChange(local); onClose(); }
  function reset() { setLocal({}); onChange({}); onClose(); }

  function num(key: keyof Filters, label: string, placeholder: string, min?: number, max?: number) {
    return (
      <div className="flex flex-col gap-1">
        <label className="text-[10px] font-bold font-display uppercase tracking-wider text-slate-400">{label}</label>
        <input
          type="number"
          placeholder={placeholder}
          value={(local[key] as number | undefined) ?? ''}
          min={min}
          max={max}
          step="0.1"
          onChange={e => setLocal(p => ({ ...p, [key]: e.target.value === '' ? undefined : parseFloat(e.target.value) }))}
          className="bg-slate-800 border border-slate-700 rounded-lg px-3 py-1.5 text-sm text-white placeholder:text-slate-600 focus:outline-none focus:ring-1 focus:ring-indigo-500/40 w-full"
        />
      </div>
    );
  }

  return (
    <div className="bg-slate-900 border border-slate-700 rounded-2xl p-4 space-y-4 w-72 shadow-2xl">
      <div className="flex items-center justify-between">
        <span className="text-sm font-bold text-white">Filters</span>
        <button onClick={onClose} className="v1-btn-ghost"><X className="w-4 h-4" /></button>
      </div>
      <div className="grid grid-cols-2 gap-3">
        {num('minSharpe', 'Min Sharpe', '0.5', 0)}
        {num('maxVol', 'Max Vol %', '40', 0, 200)}
        {num('maxDrawdown', 'Max Drawdown %', '30', 0, 100)}
        {num('maxPE', 'Max Trailing PE', '40', 0)}
        {num('minROE', 'Min ROE %', '10', 0)}
        {num('maxDebtToEquity', 'Max D/E (%)', '100', 0)}
        {num('minPiotroski', 'Min Piotroski', '5', 0, 9)}
        {num('minMarketCapCr', 'Min MCap (Cr)', '500', 0)}
      </div>
      <div className="flex items-center gap-2">
        <input
          id="sma200"
          type="checkbox"
          checked={local.aboveSma200 ?? false}
          onChange={e => setLocal(p => ({ ...p, aboveSma200: e.target.checked || undefined }))}
          className="rounded"
        />
        <label htmlFor="sma200" className="text-sm text-slate-300">Above 200-day SMA only</label>
      </div>
      <div className="flex gap-2">
        <button onClick={apply} className="v1-btn-primary flex-1">Apply</button>
        <button onClick={reset} className="v1-btn-secondary flex-1">Reset</button>
      </div>
    </div>
  );
}


export function StrategyIntelligence({ onSelectStock }: { onSelectStock: (symbol: string) => void }) {
  const [strategy, setStrategy]     = useState<Strategy>('composite');
  const [limit, setLimit]           = useState(50);
  const [filters, setFilters]       = useState<Filters>({});
  const [showFilters, setShowFilters] = useState(false);
  const [sort, setSort]             = useState<SortState>({ key: 'rank_composite', dir: 'desc' });

  const { data: status } = trpc.getQuantScoringStatus.useQuery(undefined, { refetchInterval: 30_000 });
  const { data: raw, isLoading, error, refetch } = trpc.getStrategyStocks.useQuery(
    { strategy, limit, filters: Object.keys(filters).length > 0 ? filters : undefined },
    { refetchInterval: 5 * 60_000, staleTime: 4 * 60_000, refetchOnWindowFocus: false }
  );

  const stocks: StrategyStock[] = (raw as StrategyStock[] | undefined) ?? [];

  const sorted = useMemo(() => {
    const s = [...stocks];
    s.sort((a, b) => {
      const av = ((a as unknown) as Record<string, number | undefined>)[sort.key] ?? 0;
      const bv = ((b as unknown) as Record<string, number | undefined>)[sort.key] ?? 0;
      return sort.dir === 'desc' ? bv - av : av - bv;
    });
    return s;
  }, [stocks, sort.key, sort.dir]);

  // Score-distribution histogram for the active strategy's ranking key -- deciles 0-100.
  const scoreHistogram = useMemo(() => {
    const buckets = ['0-20', '20-40', '40-60', '60-80', '80-100'];
    const counts = new Array(buckets.length).fill(0);
    stocks.forEach((s) => {
      const v = ((s as unknown) as Record<string, number | undefined>)[sort.key];
      if (v == null || Number.isNaN(v)) return;
      const idx = v < 20 ? 0 : v < 40 ? 1 : v < 60 ? 2 : v < 80 ? 3 : 4;
      counts[idx]++;
    });
    return buckets.map((bucket, i) => ({ bucket, count: counts[i] }));
  }, [stocks, sort.key]);

  function toggleSort(key: string) {
    setSort(p => p.key === key ? { key, dir: p.dir === 'desc' ? 'asc' : 'desc' } : { key, dir: 'desc' });
  }

  const activeFiltersCount = Object.values(filters).filter(v => v !== undefined && v !== false).length;

  const stratInfo = STRATEGIES.find(s => s.id === strategy)!;

  const byClass = (status as { summary?: { byClass?: Record<string, number> } } | undefined)?.summary?.byClass ?? {};
  const total   = (status as { summary?: { totalScored?: number } } | undefined)?.summary?.totalScored ?? 0;

  const scoreColByStrategy: Record<Strategy, { key: string; label: string; color: string }> = {
    composite:  { key: 'rank_composite', label: 'Composite',  color: 'indigo' },
    momentum:   { key: 'rank_momentum',  label: 'Momentum',   color: 'emerald' },
    quality:    { key: 'rank_quality',   label: 'Quality',    color: 'sky' },
    value:      { key: 'rank_value',     label: 'Value',      color: 'amber' },
    confluence: { key: 'rank_confluence',label: 'Confluence', color: 'violet' },
    investment_picks: { key: 'strategy_rank', label: 'Buy Score', color: 'emerald' },
  };
  const { key: scoreKey, label: scoreLabel, color: scoreColor } = scoreColByStrategy[strategy];

  return (
    <div className="p-4 md:p-6 space-y-5">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-start md:justify-between gap-4">
        <div>
          <h2 className="v1-title-page flex items-center gap-2">
            <Target className="w-6 h-6 text-indigo-400" />
            Strategy Intelligence
          </h2>
          <p className="text-slate-500 text-sm mt-1">Live market context and quantitative ranking lenses across {total.toLocaleString()} NSE stocks</p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setShowFilters(p => !p)}
            className={cn(
              'flex items-center gap-2 px-3 py-1.5 rounded-xl text-sm font-bold border transition-colors',
              showFilters || activeFiltersCount > 0
                ? 'bg-indigo-600/20 border-indigo-500/40 text-indigo-300'
                : 'bg-slate-800 border-slate-700 text-slate-400 hover:text-white'
            )}
          >
            <SlidersHorizontal className="w-4 h-4" />
            Filters {activeFiltersCount > 0 && <span className="bg-indigo-500 text-white rounded-full w-4 h-4 flex items-center justify-center text-[10px]">{activeFiltersCount}</span>}
          </button>
          <button onClick={() => refetch()} className="v1-btn-icon">
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>
      </div>

      <StrategyMarketPulse />

      <LegacyScoreBanner note="Ranked from the quant scoring engine (quant_scores) -- computed separately from the unified cross-engine model -- check Alpha / Buy Recs for the canonical, regime-aware view of the same stocks." />

      <div className="v1-card flex flex-col gap-3 border-cyan-500/15 p-4 md:flex-row md:items-center md:justify-between">
        <div>
          <p className="text-xs font-bold uppercase tracking-[0.16em] text-cyan-300">Ranking lenses are not backtest results</p>
          <p className="mt-1 max-w-3xl text-xs leading-relaxed text-slate-400">
            Composite, momentum, quality, value and confluence sort stocks; they do not simulate entries, turnover, costs or out-of-sample portfolio returns.
            Daily factor paper screens show candidate lists only. The runner below tests a limited factor allowlist, not these live ranking lenses, and does not provide out-of-sample validation.
            Require independent evidence before promoting a strategy.
          </p>
        </div>
        <div className="flex shrink-0 flex-wrap gap-2">
          <Link to="/screener-browser" className="v1-btn-secondary inline-flex items-center justify-center gap-2">
            View paper candidates
            <ArrowUpRight className="h-3.5 w-3.5" />
          </Link>
          <Link to="/backtest" className="v1-btn-secondary inline-flex items-center justify-center gap-2">
            <BarChart3 className="h-4 w-4" />
            Open backtest workspace
            <ArrowUpRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>

      <FactorBacktestLab />

      {/* Summary strip */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        {(['Strong Buy','Buy','Hold','Avoid','Sell'] as const).map(cls => {
          const c = CLASS_COLORS[cls];
          return (
            <div key={cls} className={cn('v1-stat-pill', c.pill)}>
              <span className="v1-data-label">{cls}</span>
              <span className={cn('v1-data-value tabular-nums', c.text)}>{byClass[cls] ?? 0}</span>
            </div>
          );
        })}
      </div>

      {/* Score distribution for the active ranking */}
      <div className="v1-card p-3">
        <div className="v1-title-card mb-1">{scoreLabel} score distribution</div>
        <ResponsiveContainer width="100%" height={100}>
          <BarChart data={scoreHistogram} margin={{ top: 4, right: 4, left: -20, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#334155" vertical={false} />
            <XAxis dataKey="bucket" tick={{ fontSize: 9, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
            <YAxis tick={{ fontSize: 9, fill: '#94a3b8' }} axisLine={false} tickLine={false} allowDecimals={false} />
            <Tooltip contentStyle={{ background: '#1e293b', border: '1px solid #334155', fontSize: 11 }} />
            <Bar dataKey="count" fill={STRATEGY_CHART_COLOR[scoreColor] ?? '#6366f1'} radius={[3, 3, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* Strategy selector */}
      <div className="flex flex-wrap gap-2">
        {STRATEGIES.map(s => {
          const Icon = s.icon;
          return (
            <button
              key={s.id}
              onClick={() => { setStrategy(s.id); setSort({ key: `rank_${s.id}`, dir: 'desc' }); }}
              className={cn(
                'flex items-center gap-2 px-3 py-2 rounded-xl text-sm font-bold border transition-all',
                strategy === s.id
                  ? 'bg-indigo-600 border-indigo-500 text-white shadow-[0_0_12px_rgba(99,102,241,0.3)]'
                  : 'bg-slate-900 border-slate-700 text-slate-400 hover:text-white hover:border-slate-500'
              )}
            >
              <Icon className="w-4 h-4" />
              {s.label}
            </button>
          );
        })}
        <div className="ml-auto flex items-center gap-2 text-sm text-slate-500">
          <span className="hidden md:block">{stratInfo.desc}</span>
        </div>
      </div>

      {/* Filter panel (inline) */}
      {showFilters && (
        <FilterPanel filters={filters} onChange={setFilters} onClose={() => setShowFilters(false)} />
      )}

      {/* Error / Loading states */}
      {error && (
        <div className="bg-rose-500/10 border border-rose-500/20 rounded-xl p-4 flex items-center gap-3">
          <AlertCircle className="w-5 h-5 text-rose-400 shrink-0" />
          <div>
            <p className="text-sm font-bold text-rose-400">Failed to load strategy data</p>
            <p className="text-xs text-slate-500 mt-0.5">{(error as { message?: string })?.message ?? String(error)}</p>
          </div>
        </div>
      )}

      {isLoading && !stocks.length && (
        <div className="flex items-center justify-center py-24 gap-3 text-slate-500">
          <Loader2 className="w-5 h-5 animate-spin" />
          <span className="text-sm">Loading strategy data…</span>
        </div>
      )}

      {/* Scores not computed yet */}
      {!isLoading && !error && total === 0 && (
        <div className="flex flex-col items-center py-24 gap-4 text-center">
          <Activity className="w-12 h-12 text-slate-700" />
          <p className="text-white font-bold">Quant scoring not yet computed</p>
          <p className="text-slate-500 text-sm">The engine will run automatically on server start. Check back in a few minutes.</p>
        </div>
      )}

      {/* Main table */}
      {sorted.length > 0 && (
        <div className="v1-card overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="border-b border-slate-800">
              <tr>
                <th className="text-left py-2 px-3 text-[10px] font-bold font-display uppercase tracking-wider text-slate-500 w-8">#</th>
                <SortableHeader label="Symbol" sortKey="symbol" sort={sort} onSort={toggleSort} />
                <SortableHeader label="Class" sortKey="composite_class" sort={sort} onSort={toggleSort} />
                <SortableHeader label={scoreLabel} sortKey={scoreKey} sort={sort} onSort={toggleSort} />
                <SortableHeader label="Comp" sortKey="rank_composite" sort={sort} onSort={toggleSort} />
                <SortableHeader label="Mom" sortKey="rank_momentum" sort={sort} onSort={toggleSort} />
                <SortableHeader label="Quality" sortKey="rank_quality" sort={sort} onSort={toggleSort} />
                <SortableHeader label="Value" sortKey="rank_value" sort={sort} onSort={toggleSort} />
                <SortableHeader label="12M Ret" sortKey="return_12m" sort={sort} onSort={toggleSort} />
                <SortableHeader label="Sharpe" sortKey="sharpe_ratio" sort={sort} onSort={toggleSort} />
                <SortableHeader label="Vol" sortKey="annualized_vol" sort={sort} onSort={toggleSort} />
                <SortableHeader label="MaxDD" sortKey="max_drawdown_1y" sort={sort} onSort={toggleSort} />
                <SortableHeader label="PE" sortKey="trailing_pe" sort={sort} onSort={toggleSort} />
                <SortableHeader label="D/E" sortKey="debt_to_equity" sort={sort} onSort={toggleSort} />
                <SortableHeader label="ROE" sortKey="return_on_equity" sort={sort} onSort={toggleSort} />
                <SortableHeader label="F-Sc" sortKey="piotroski_f_score" sort={sort} onSort={toggleSort} />
                <SortableHeader label="Bull" sortKey="bullish_screener_count" sort={sort} onSort={toggleSort} />
                <th className="text-left py-2 px-3 text-[10px] font-bold font-display uppercase tracking-wider text-slate-500">SMA</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/50">
              {sorted.map((s, i) => {
                const score = ((s as unknown) as Record<string, number | undefined>)[scoreKey] ?? 0;
                return (
                  <tr
                    key={s.symbol}
                    className="hover:bg-white/[0.02] cursor-pointer transition-colors"
                    onClick={() => onSelectStock(s.symbol)}
                  >
                    <td className="py-2 px-3 text-slate-600 text-xs">{i + 1}</td>
                    <td className="py-2 px-3">
                      <div className="font-bold text-white">{s.symbol}</div>
                      {s.name && <div className="text-[10px] text-slate-500 truncate max-w-[120px]">{s.name}</div>}
                    </td>
                    <td className="py-2 px-3"><ClassBadge cls={s.composite_class} /></td>
                    <td className="py-2 px-3 w-32"><ScoreBar value={score} color={scoreColor} /></td>
                    <td className="py-2 px-3 text-slate-300 tabular-nums">{s.rank_composite?.toFixed(1)}</td>
                    <td className="py-2 px-3 text-slate-300 tabular-nums">{s.rank_momentum?.toFixed(1)}</td>
                    <td className="py-2 px-3 text-slate-300 tabular-nums">{s.rank_quality?.toFixed(1)}</td>
                    <td className="py-2 px-3 text-slate-300 tabular-nums">{s.rank_value?.toFixed(1)}</td>
                    <td className="py-2 px-3">{fmtPct(s.return_12m)}</td>
                    <td className="py-2 px-3 tabular-nums text-slate-300">{fmt(s.sharpe_ratio, 2)}</td>
                    <td className="py-2 px-3 tabular-nums text-slate-300">{fmt(s.annualized_vol, 1, '%')}</td>
                    <td className="py-2 px-3 tabular-nums text-slate-300">{fmt(s.max_drawdown_1y, 1, '%')}</td>
                    <td className="py-2 px-3 tabular-nums text-slate-300">{fmt(s.trailing_pe, 1, 'x')}</td>
                    <td className="py-2 px-3 tabular-nums text-slate-300">{fmt(debtToEquityRatio(s.debt_to_equity), 2, 'x')}</td>
                    <td className="py-2 px-3 tabular-nums text-slate-300">{fmt(s.return_on_equity, 1, '%')}</td>
                    <td className="py-2 px-3">
                      <span className={cn(
                        'font-bold tabular-nums',
                        s.piotroski_f_score == null ? 'text-slate-500' :
                        s.piotroski_f_score >= 7 ? 'text-emerald-400' :
                        s.piotroski_f_score >= 4 ? 'text-amber-400' : 'text-rose-400'
                      )}>
                        {s.piotroski_f_score ?? '—'}
                      </span>
                    </td>
                    <td className="py-2 px-3 tabular-nums text-slate-300">{s.bullish_screener_count ?? '—'}</td>
                    <td className="py-2 px-3">
                      {s.above_sma200
                        ? <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                        : <span className="text-slate-700">—</span>}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {/* Load more */}
      {sorted.length >= limit && (
        <div className="flex justify-center">
          <button onClick={() => setLimit(l => l + 50)} className="v1-btn-secondary">
            Load more ({limit} shown)
          </button>
        </div>
      )}

      {/* Legend / methodology note */}
      <div className="v1-card p-4">
        <p className="v1-title-card mb-2">Scoring Methodology</p>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-2 text-[11px] text-slate-500">
          <span><span className="text-indigo-400 font-bold">Composite</span> = 30% Momentum + 25% Quality + 25% Value + 20% Confluence</span>
          <span><span className="text-emerald-400 font-bold">Momentum</span> = 50%×12M + 30%×6M + 20%×3M return percentile rank</span>
          <span><span className="text-sky-400 font-bold">Quality</span> = Sharpe + ROE + Operating Margins + Piotroski F-Score</span>
          <span><span className="text-amber-400 font-bold">Value</span> = Inverse PE + Earnings Yield + D/E rank</span>
        </div>
      </div>
    </div>
  );
}
