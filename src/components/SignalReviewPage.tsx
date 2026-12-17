import { useMemo, useState } from 'react';
import { ArrowDownRight, ArrowUpRight, RefreshCw, Search } from 'lucide-react';
import { trpc } from '../lib/trpc';
import { EdgeCallBanner } from './AlphaHonesty';
import { fmtFixed, fmtINR, n, numOrNull, s } from './deskUtils';
import { V5KpiStrip } from './V5KpiStrip';
import { V5DeskSkeleton, V5InsightPanel, V5MiniBarChart, V5Sparkline } from './V5Visuals';
import { stockDisplayName } from './stockIdentity';

const WINDOW_OPTIONS = [7, 30] as const;
// The ledger shows 40 rows; the whole 30-day window was 31.6 MB and 2.9 s (AF-20261217-09). Signals arrive by the tens of
// thousands a week, so the newest TRACKING_LIMIT usually sit inside the last day or two whichever window is chosen.
const TRACKING_LIMIT = 2000;

function formatGeneratedDate(value: unknown): string {
  if (typeof value === 'string' && value.trim()) return value.slice(0, 10);
  if (value instanceof Date && !Number.isNaN(value.getTime())) return value.toISOString().slice(0, 10);
  return '—';
}

function formatUpdatedIst(ts: number): string {
  if (!ts) return '—';
  return new Date(ts).toLocaleTimeString('en-IN', {
    timeZone: 'Asia/Kolkata',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }) + ' IST';
}

export function SignalReviewPage({ onSelectSymbol }: { onSelectSymbol?: (symbol: string) => void }) {
  const [days, setDays] = useState<number>(30);
  const [sourceFilter, setSourceFilter] = useState<string>('ALL');
  const [query, setQuery] = useState<string>('');

  const reportQ = trpc.getSignalReportCard.useQuery(undefined, {
    refetchInterval: 120_000,
    refetchOnWindowFocus: true,
  });

  const trackingQ = trpc.getSignalTracking.useQuery({ days, limit: TRACKING_LIMIT }, {
    refetchInterval: 60_000,
    refetchOnWindowFocus: true,
  });

  const queueQ = trpc.getQueueStats.useQuery(undefined, {
    refetchInterval: 30_000,
    refetchOnWindowFocus: true,
  });

  const sourceSummary = reportQ.data?.sourceSummary ?? [];
  const allRows = trackingQ.data ?? [];

  const totalSignals = sourceSummary.reduce((sum: number, x: any) => sum + n(x.total_signals), 0);
  const activeSignals = sourceSummary.reduce((sum: number, x: any) => sum + n(x.active_signals), 0);

  // Weight confidence by signal count across non-null sources so 1-signal engines or nulls do not skew the mean.
  const { weightedConfidence, hasConfidence } = useMemo(() => {
    let weightSum = 0;
    let totalWeight = 0;
    for (const x of sourceSummary as any[]) {
      const conf = numOrNull(x.avg_confidence_score);
      const count = n(x.total_signals);
      if (conf != null && count > 0) {
        weightSum += conf * count;
        totalWeight += count;
      }
    }
    if (totalWeight > 0) return { weightedConfidence: weightSum / totalWeight, hasConfidence: true };
    const nonNull = (sourceSummary as any[]).map((x) => numOrNull(x.avg_confidence_score)).filter((v): v is number => v != null);
    if (nonNull.length) {
      return { weightedConfidence: nonNull.reduce((a, b) => a + b, 0) / nonNull.length, hasConfidence: true };
    }
    return { weightedConfidence: 0, hasConfidence: false };
  }, [sourceSummary]);

  const queuePending = numOrNull((queueQ.data as any)?.pending);

  const uniqueSources = useMemo(() => {
    const set = new Set<string>();
    for (const row of allRows as any[]) {
      const src = s(row.signal_source).trim();
      if (src) set.add(src);
    }
    return Array.from(set).sort();
  }, [allRows]);

  const filteredRows = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (allRows as any[]).filter((row) => {
      if (sourceFilter !== 'ALL' && s(row.signal_source) !== sourceFilter) return false;
      if (!q) return true;
      const sym = s(row.symbol).toLowerCase();
      const name = stockDisplayName(s(row.symbol), '').toLowerCase();
      return sym.includes(q) || name.includes(q);
    });
  }, [allRows, query, sourceFilter]);

  const recent = filteredRows.slice(0, 40);

  const confidenceBars = useMemo(() => {
    const seen = new Set<string>();
    return (sourceSummary as any[])
      .slice(0, 6)
      .map((x, idx) => {
        const raw = s(x.signal_source, `Source ${idx + 1}`).trim();
        let label = raw.length > 14 ? `${raw.slice(0, 13)}…` : raw;
        if (seen.has(label)) label = `${raw.slice(0, 11)}#${idx + 1}`;
        seen.add(label);
        return {
          label,
          value: numOrNull(x.avg_confidence_score),
          colorClass: 'v5-mini-fill-indigo',
          suffix: '%',
        };
      });
  }, [sourceSummary]);

  const rankedSources = useMemo(
    () =>
      (sourceSummary as any[])
        .filter((x) => numOrNull(x.avg_confidence_score) != null)
        .sort((a, b) => Number(b.avg_confidence_score) - Number(a.avg_confidence_score)),
    [sourceSummary],
  );
  const winner = rankedSources[0];
  const loser = rankedSources.length > 1 ? rankedSources[rankedSources.length - 1] : undefined;

  const growthSeries = useMemo(
    () => recent.slice().reverse().map((row: any) => numOrNull(row.growth_pct)),
    [recent],
  );
  const validGrowth = growthSeries.filter((x): x is number => x != null);
  const avgGrowth = validGrowth.length
    ? validGrowth.reduce((sum, x) => sum + x, 0) / validGrowth.length
    : null;

  const kpis = [
    { label: 'Total Signals', value: String(totalSignals) },
    { label: 'Active Signals', value: String(activeSignals) },
    {
      label: 'Weighted Confidence',
      value: hasConfidence ? `${weightedConfidence.toFixed(1)}%` : '—',
      tone: !hasConfidence ? ('neutral' as const) : weightedConfidence >= 60 ? ('positive' as const) : ('warning' as const),
      pct: hasConfidence ? weightedConfidence : undefined,
    },
    { label: 'Queue Pending', value: queuePending == null ? '—' : String(queuePending) },
  ];

  const reviewInsights = [
    `Active/Total utilization: ${activeSignals}/${totalSignals} live signals (${days}d window).`,
    winner
      ? `Top confidence engine: ${s(winner.signal_source)} at ${fmtFixed(winner.avg_confidence_score, 1)}%.`
      : 'Top confidence engine unavailable from current data.',
    winner && loser && s(winner.signal_source) !== s(loser.signal_source)
      ? `Confidence dispersion: ${fmtFixed(winner.avg_confidence_score, 1)}% (${s(winner.signal_source)}) vs ${fmtFixed(loser.avg_confidence_score, 1)}% (${s(loser.signal_source)}).`
      : 'Confidence dispersion requires multiple scored engines.',
  ];

  const isInitialLoading = reportQ.isLoading || trackingQ.isLoading;
  const failedQueries = [
    reportQ.isError ? 'signal report card' : null,
    trackingQ.isError ? 'signal tracking ledger' : null,
    queueQ.isError ? 'queue stats' : null,
  ].filter(Boolean);
  const isFetching = reportQ.isFetching || trackingQ.isFetching || queueQ.isFetching;
  const lastUpdated = Math.max(reportQ.dataUpdatedAt, trackingQ.dataUpdatedAt, queueQ.dataUpdatedAt);

  const handleRefreshAll = () => {
    void reportQ.refetch();
    void trackingQ.refetch();
    void queueQ.refetch();
  };

  if (isInitialLoading) {
    return <V5DeskSkeleton rows={4} />;
  }

  return (
    <section className="v5-grid" aria-busy={isFetching}>
      {/* Honesty disclosure & single KPI header */}
      <div className="col-span-full space-y-3">
        <EdgeCallBanner />

        {failedQueries.length > 0 && (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--v6-negative,#f43f5e)]/40 bg-[var(--v6-negative-soft,rgba(244,63,94,0.12))] px-4 py-3 text-sm text-[var(--v5-ink)]"
          >
            <div>
              <span className="font-semibold text-[var(--v5-negative)]">Failed to load {failedQueries.join(', ')}.</span>{' '}
              <span className="text-[var(--v5-muted)]">Displayed counts may be incomplete.</span>
            </div>
            <button
              type="button"
              onClick={handleRefreshAll}
              className="inline-flex min-h-[36px] items-center gap-1.5 rounded-lg border border-[var(--v5-border)] bg-[var(--v5-surface)] px-3 py-1.5 text-xs font-semibold text-[var(--v5-ink)] hover:border-[var(--v5-accent)]"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Retry
            </button>
          </div>
        )}

        <V5KpiStrip items={kpis} />

        {/* Window & freshness bar */}
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--v5-border)] bg-[var(--v5-surface)] px-4 py-2.5">
          <div className="flex items-center gap-1.5" role="group" aria-label="Tracking window">
            <span className="mr-1 text-xs font-semibold uppercase tracking-wider text-[var(--v5-muted)]">Window</span>
            {WINDOW_OPTIONS.map((w) => (
              <button
                key={w}
                type="button"
                onClick={() => setDays(w)}
                aria-pressed={days === w}
                className={`min-h-[32px] rounded-lg px-2.5 py-1 text-xs font-semibold transition-colors ${
                  days === w
                    ? 'bg-[var(--v5-accent-soft)] text-[var(--v5-accent-deep)] border border-[var(--v5-accent)]/40'
                    : 'text-[var(--v5-muted)] hover:text-[var(--v5-ink)]'
                }`}
              >
                {w}d
              </button>
            ))}
          </div>

          <div className="flex items-center gap-3 text-xs text-[var(--v5-muted)]">
            <span className="font-mono tabular-nums">Updated {formatUpdatedIst(lastUpdated)}</span>
            <button
              type="button"
              onClick={handleRefreshAll}
              disabled={isFetching}
              className="inline-flex min-h-[32px] items-center gap-1.5 rounded-lg border border-[var(--v5-border)] px-2.5 py-1 text-xs font-semibold text-[var(--v5-ink-soft)] hover:text-[var(--v5-ink)] disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${isFetching ? 'animate-spin' : ''}`} aria-hidden="true" />
              Refresh
            </button>
          </div>
        </div>
      </div>

      {/* Primary surface: Live Signal Ledger */}
      <div className="v5-card col-span-full p-4 xl:col-span-7">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="v5-title text-base font-semibold">Live Signal Ledger</h2>
            <p className="text-xs text-[var(--v5-muted)]">
              Showing <span className="font-mono tabular-nums">{recent.length}</span> of{' '}
              <span className="font-mono tabular-nums">{filteredRows.length}</span> signals ({days}d{allRows.length >= TRACKING_LIMIT ? `, newest ${TRACKING_LIMIT.toLocaleString('en-IN')} only` : ''})
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <label className="relative flex items-center">
              <Search className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-[var(--v5-muted)]" aria-hidden="true" />
              <input
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Filter symbol…"
                aria-label="Filter ledger by symbol or company name"
                className="v5-input min-h-[36px] w-40 pl-8 pr-2.5 text-xs"
              />
            </label>
            <select
              value={sourceFilter}
              onChange={(e) => setSourceFilter(e.target.value)}
              aria-label="Filter ledger by signal source"
              className="v5-input min-h-[36px] px-2.5 text-xs"
            >
              <option value="ALL">All sources</option>
              {uniqueSources.map((src) => (
                <option key={src} value={src}>{src}</option>
              ))}
            </select>
          </div>
        </div>

        <div className="overflow-x-auto" tabIndex={0} aria-label="Scrollable Live Signal Ledger">
          <table className="min-w-full text-sm" aria-label="Live Signal Ledger">
            <thead>
              <tr className="border-b border-[var(--v5-border)] text-left text-xs uppercase tracking-wide text-[var(--v5-muted)]">
                <th scope="col" className="sticky left-0 z-10 bg-[#0a0b10] px-3 py-2">Stock</th>
                <th scope="col" className="px-3 py-2">Source</th>
                <th scope="col" className="px-3 py-2">Type</th>
                <th scope="col" className="px-3 py-2 text-right">Entry</th>
                <th scope="col" className="px-3 py-2 text-right">Current</th>
                <th scope="col" className="px-3 py-2 text-right">Growth</th>
                <th scope="col" className="px-3 py-2 text-right">Generated</th>
              </tr>
            </thead>
            <tbody>
              {recent.map((row: any) => {
                const growth = numOrNull(row.growth_pct);
                const entry = numOrNull(row.entry_price);
                const current = numOrNull(row.current_price);
                const sym = s(row.symbol).trim();
                const display = stockDisplayName(sym, sym || '—');
                const canOpen = Boolean(sym && onSelectSymbol);

                return (
                  <tr key={String(row.id)} className="v5-table-row-intel border-b border-[var(--v5-border)]">
                    <td className="sticky left-0 z-10 bg-[#0a0b10] px-3 py-2 font-semibold text-[var(--v5-ink)]">
                      {canOpen ? (
                        <button
                          type="button"
                          onClick={() => onSelectSymbol?.(sym)}
                          aria-label={`Open ${sym} stock intelligence`}
                          className="inline-flex min-h-[44px] flex-col justify-center text-left hover:text-[var(--v5-positive)] hover:underline"
                        >
                          <span>{display}</span>
                          <span className="font-mono text-[11px] font-medium text-[var(--v5-muted)]">{sym}</span>
                        </button>
                      ) : (
                        <div className="inline-flex min-h-[44px] flex-col justify-center">
                          <span>{display}</span>
                          <span className="font-mono text-[11px] font-medium text-[var(--v5-muted)]">{sym || '—'}</span>
                        </div>
                      )}
                    </td>
                    <td className="px-3 py-2 text-xs text-[var(--v5-ink-soft)]">{s(row.signal_source, '—')}</td>
                    <td className="px-3 py-2 text-xs text-[var(--v5-ink-soft)]">{s(row.signal_type, '—')}</td>
                    <td className="px-3 py-2 text-right font-mono tabular-nums">{entry == null ? '—' : `₹${fmtINR(entry, 2)}`}</td>
                    <td className="px-3 py-2 text-right font-mono tabular-nums">{current == null ? '—' : `₹${fmtINR(current, 2)}`}</td>
                    <td className="px-3 py-2 text-right font-mono tabular-nums">
                      {growth == null ? (
                        <span className="text-[var(--v5-muted)]">—</span>
                      ) : (
                        <span className={growth >= 0 ? 'inline-flex items-center justify-end gap-1 text-[var(--v5-positive)]' : 'inline-flex items-center justify-end gap-1 text-[var(--v5-negative)]'}>
                          {growth >= 0 ? <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" /> : <ArrowDownRight className="h-3.5 w-3.5" aria-hidden="true" />}
                          {growth >= 0 ? '+' : ''}{fmtFixed(growth, 2)}%
                        </span>
                      )}
                    </td>
                    <td className="px-3 py-2 text-right font-mono text-xs tabular-nums text-[var(--v5-muted)]">
                      {formatGeneratedDate(row.signal_generated_at)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          {!recent.length && (
            <div className="flex flex-col items-center gap-2 py-6 text-center">
              <p className="text-sm text-[var(--v5-muted)]">
                {allRows.length ? 'No signals match the active filter.' : `No signals available in the ${days}d window.`}
              </p>
              {(query || sourceFilter !== 'ALL') && (
                <button
                  type="button"
                  onClick={() => {
                    setQuery('');
                    setSourceFilter('ALL');
                  }}
                  className="min-h-[32px] rounded-lg border border-[var(--v5-border)] px-3 py-1 text-xs font-semibold text-[var(--v5-ink-soft)] hover:text-[var(--v5-ink)]"
                >
                  Clear filters
                </button>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Supporting surface: Engine Source Health & Insights */}
      <div className="v5-card col-span-full p-4 xl:col-span-5">
        <h2 className="v5-title mb-3 text-base font-semibold">Engine Source Health</h2>
        <div className="mb-4 grid gap-3">
          <V5InsightPanel title="Review Insights" insights={reviewInsights} />
          <V5MiniBarChart title="Confidence by Source" items={confidenceBars} />
          <V5Sparkline
            title={`Growth Across Latest ${recent.length} Signals (oldest → newest)`}
            values={growthSeries}
            colorClass={avgGrowth == null ? 'v5-sparkline-stroke-indigo' : avgGrowth >= 0 ? 'v5-sparkline-stroke-teal' : 'v5-sparkline-stroke-rose'}
            minLabel={validGrowth.length ? `${Math.min(...validGrowth).toFixed(1)}%` : undefined}
            maxLabel={validGrowth.length ? `${Math.max(...validGrowth).toFixed(1)}%` : undefined}
          />
        </div>

        <div className="space-y-2">
          {sourceSummary.map((src: any) => (
            <div key={s(src.signal_source)} className="rounded-xl border border-[var(--v5-border)] p-3">
              <div className="flex items-center justify-between">
                <div className="font-semibold text-[var(--v5-ink)]">{s(src.signal_source, '—')}</div>
                <div className="font-mono text-xs tabular-nums text-[var(--v5-muted)]">{n(src.active_signals)} active</div>
              </div>
              <div className="mt-2 grid grid-cols-3 gap-2 text-[11px]">
                <div>
                  <div className="text-[var(--v5-muted)]">Total</div>
                  <div className="font-mono font-semibold tabular-nums text-[var(--v5-ink-soft)]">{n(src.total_signals)}</div>
                </div>
                <div>
                  <div className="text-[var(--v5-muted)]">Avg Conf</div>
                  <div className="font-mono font-semibold tabular-nums text-[var(--v5-ink-soft)]">{fmtFixed(src.avg_confidence_score, 1)}%</div>
                </div>
                <div>
                  <div className="text-[var(--v5-muted)]">Age</div>
                  <div className="font-mono font-semibold tabular-nums text-[var(--v5-ink-soft)]">{fmtFixed(src.avg_age_days, 1)}d</div>
                </div>
              </div>
            </div>
          ))}
          {!sourceSummary.length && <p className="text-sm text-[var(--v5-muted)]">Signal source summary unavailable.</p>}
        </div>
      </div>
    </section>
  );
}
