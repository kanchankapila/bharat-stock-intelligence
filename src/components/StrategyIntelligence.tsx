import { useState } from 'react';
import { trpc } from '../lib/trpc';
import { BarChart3, Loader2 } from 'lucide-react';
import type { FactorBacktestFactor } from '../server/factorBacktestOutput';
import { useSession } from '../lib/session';
import { TermText } from './TermText';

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
  const signedIn = useSession().user !== null;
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
  const queueErrorMessage = enqueue.error?.data?.code === 'UNAUTHORIZED'
    ? 'Sign in with an admin account to queue this run.'
    : enqueue.error?.message === 'Admin access required'
      ? 'Your account is not authorized to queue this admin-only run.'
      : enqueue.error?.message;

  return (
    <section className="v1-card space-y-4 p-4 md:p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="v1-data-label">Swing / delivery research</p>
          <h3 className="mt-1 font-display text-lg font-bold text-ink">Cost-aware factor portfolio test</h3>
          <p className="mt-1 max-w-3xl text-xs leading-relaxed text-slate-400">
            Queue one fixed-protocol historical run. This is a full-sample description, not an out-of-sample test,
            forecast, or recommendation.
          </p>
        </div>
        <span className="rounded-full border border-amber-500/25 bg-amber-500/[0.06] px-2.5 py-1 text-[12px] font-bold text-amber-300 sentence">
          Admin run · serialized
        </span>
      </div>

      <div className="grid gap-3 md:grid-cols-[minmax(0,1fr)_auto] md:items-end">
        <label className="block space-y-1.5">
          <span className="text-[12px] font-bold text-slate-500 sentence">Factor</span>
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

      <div className="grid gap-2 text-[12px] text-slate-400 sm:grid-cols-2 lg:grid-cols-4">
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
            {jobId && <span className="font-mono text-[12px] text-slate-600">Job {jobId}</span>}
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
              <p className="text-[12px] text-slate-500">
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
                    <p className="text-[11px] font-bold text-slate-500 sentence"><TermText>{label}</TermText></p>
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
                <p className="mb-2 text-[11px] font-bold text-slate-500 sentence">
                  Annual net excess vs universe · {benchmarkSane ? 'descriptive' : 'void: implausible benchmark'}
                </p>
                <div className="flex flex-wrap gap-2">
                  {years.map(([year, excess]) => (
                    <span key={year} className="rounded-md border border-slate-800 px-2 py-1 text-[12px] tabular-nums text-slate-300">
                      {year} {formatBacktestMetric(benchmarkSane ? excess : null)}
                    </span>
                  ))}
                </div>
              </div>
              <p className="text-[12px] leading-relaxed text-slate-500">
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
