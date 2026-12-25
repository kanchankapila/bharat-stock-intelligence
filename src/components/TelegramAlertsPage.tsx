import React, { useMemo, useState } from 'react';
import { CheckCircle2, AlertTriangle, RefreshCw, Search, Target, ShieldAlert } from 'lucide-react';
import { trpc } from '../lib/trpc';

const FONT_FAMILY_DISPLAY = "var(--font-sans)";
const FONT_FAMILY_MONO = "var(--font-data)";

const amber = '#b4531a';
const emerald = '#15794c';
const rose = '#bd3529';
const hold = '#9a620f';

const KpiChip: React.FC<{
  label: string;
  value: string;
  sub?: string;
  up?: boolean | null;
  accent?: string;
  icon?: React.ReactNode;
}> = ({ label, value, sub, up, accent = amber, icon }) => (
  <div
    className="glass border border-slate-800/50"
    style={{
      flex: 1,
      minWidth: 180,
      borderRadius: 10,
      padding: '12px 16px',
      display: 'flex',
      flexDirection: 'column',
      gap: 4,
    }}
  >
    <div
      className="flex items-center gap-1.5"
      style={{
        fontFamily: FONT_FAMILY_DISPLAY,
        fontSize: 11,
        color: '#5a6973',
      }}
    >
      {icon}
      {label}
    </div>
    <div style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 18, fontWeight: 700, color: '#13212b', letterSpacing: -0.5 }}>
      {value}
    </div>
    {sub !== undefined && (
      <div
        style={{
          fontFamily: FONT_FAMILY_MONO,
          fontSize: 12,
          color: up === true ? emerald : up === false ? rose : '#5a6973',
        }}
      >
        {sub}
      </div>
    )}
  </div>
);

const SectionLabel: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div
    style={{
      fontFamily: FONT_FAMILY_DISPLAY,
      fontSize: 11,
      fontWeight: 700,
      color: '#5a6973',
      marginBottom: 10,
      display: 'flex',
      alignItems: 'center',
      gap: 6,
    }}
  >
    {children}
  </div>
);

interface PlanOutcome {
  timeframe: string;
  plans: number;
  targetHits: number;
  stopHits: number;
  trailHits: number;
  bothHits: number;
  neither: number;
  successPct: number | null;
  breakEvenPct: number | null;
  graded: number;
  avgNetReturnPct: number | null;
}

const TIMEFRAME_LABEL: Record<string, string> = { intraday: 'Intraday', long_term: 'Long-term', technical_scan: 'Technical scan' };

const PlanOutcomeTable: React.FC<{ title: string; rows?: PlanOutcome[] }> = ({ title, rows }) => (
  <div className="glass border border-slate-800/50" style={{ borderRadius: 10, padding: '12px 16px' }}>
    <SectionLabel>{title}</SectionLabel>
    {!rows ? (
      <div className="text-slate-500" style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 12.5 }}>Loading…</div>
    ) : rows.length === 0 ? (
      <div className="text-slate-500" style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 12.5 }}>No positions watched in this window.</div>
    ) : (
      <table className="w-full text-left border-collapse" style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 12.5 }}>
        <thead>
          <tr className="border-b border-slate-800/80 text-slate-500" style={{ fontSize: 12 }}>
            <th className="py-1.5 pr-2">Timeframe</th>
            <th className="py-1.5 pr-2 text-right" title="One per stock while its plan is open: daily re-issues of an open Buy are the same position">Positions</th>
            <th className="py-1.5 pr-2 text-right">Target</th>
            <th className="py-1.5 pr-2 text-right">Stop</th>
            <th className="py-1.5 pr-2 text-right" title="Trailing stop fired at or above entry: a protected exit, not a stop-loss">Trail</th>
            <th className="py-1.5 pr-2 text-right" title="Target and stop in the same 15-minute tick: order unknown">Both</th>
            <th className="py-1.5 pr-2 text-right">No level</th>
            <th className="py-1.5 pr-2 text-right">Success</th>
            <th className="py-1.5 pr-2 text-right">Break-even</th>
            <th className="py-1.5 text-right" title="Mean net return of graded plans (next-open fill, after costs)">Net/plan</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => {
            const below = r.successPct != null && r.breakEvenPct != null && r.successPct < r.breakEvenPct;
            return (
              <tr key={r.timeframe} className="border-b border-slate-800/40">
                <td className="py-1.5 pr-2 text-slate-200">{TIMEFRAME_LABEL[r.timeframe] ?? r.timeframe}</td>
                <td className="py-1.5 pr-2 text-right text-slate-300">{r.plans}</td>
                <td className="py-1.5 pr-2 text-right text-emerald-400">{r.targetHits}</td>
                <td className="py-1.5 pr-2 text-right text-rose-400">{r.stopHits}</td>
                <td className="py-1.5 pr-2 text-right text-orange-400">{r.trailHits}</td>
                <td className="py-1.5 pr-2 text-right text-yellow-400">{r.bothHits}</td>
                <td className="py-1.5 pr-2 text-right text-slate-400">
                  {r.neither} <span className="text-slate-600">({r.plans ? Math.round((r.neither / r.plans) * 100) : 0}%)</span>
                </td>
                <td className="py-1.5 pr-2 text-right" style={{ color: r.successPct == null ? '#5a6973' : below ? rose : emerald }}>
                  {r.successPct != null ? `${r.successPct.toFixed(1)}%` : '—'}
                </td>
                <td className="py-1.5 pr-2 text-right text-slate-300">{r.breakEvenPct != null ? `${r.breakEvenPct.toFixed(1)}%` : '—'}</td>
                <td className="py-1.5 text-right" style={{ color: r.avgNetReturnPct == null ? '#5a6973' : r.avgNetReturnPct > 0 ? emerald : rose }}
                    title={`${r.graded} graded positions`}>
                  {r.avgNetReturnPct != null ? `${r.avgNetReturnPct > 0 ? '+' : ''}${r.avgNetReturnPct.toFixed(2)}%` : '—'}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    )}
  </div>
);

function formatIstDateTime(raw: string | null | undefined): string {
  if (!raw) return '—';
  const d = new Date(raw.includes('T') || raw.includes('+') || raw.endsWith('Z') ? raw : `${raw}T00:00:00+05:30`);
  if (Number.isNaN(d.getTime())) return raw;
  return new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(d);
}

function fmtPrice(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return '—';
  return `₹${v.toFixed(2)}`;
}

interface TelegramAlertsPageProps {
  onSelectStock?: (symbol: string) => void;
}

export const TelegramAlertsPage: React.FC<TelegramAlertsPageProps> = ({ onSelectStock }) => {
  const [days, setDays] = useState<number>(7);
  const [outcomeFilter, setOutcomeFilter] = useState<'ALL' | 'TARGET' | 'STOP' | 'TRAIL' | 'BOTH'>('ALL');
  const [search, setSearch] = useState('');

  const { data, isLoading, isFetching, refetch } = trpc.getTelegram15mAlertFeed.useQuery(
    { days, outcomeFilter, limit: 250 },
    { refetchInterval: 60_000 },
  );

  const summary = data?.summary;
  const filteredAlerts = useMemo(() => {
    const rows = data?.alerts ?? [];
    const q = search.trim().toUpperCase();
    if (!q) return rows;
    return rows.filter((r) => r.symbol.toUpperCase().includes(q));
  }, [data?.alerts, search]);

  const windowLabel = days === 0 ? 'All time' : days === 1 ? 'Today (IST)' : `Last ${days} days (IST)`;

  return (
    <div className="v1-page">
      {/* Header */}
      <div
        className="glass border border-slate-800/50 mb-3 flex flex-wrap items-center justify-between gap-3"
        style={{ borderRadius: 10, padding: '14px 16px' }}
      >
        <div>
          <h1 className="v1-title-page">
            Target &amp; Stop-Loss Hit Tracker
          </h1>
          <p style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 12.5, color: '#4a5a65', marginTop: 2 }}>
            Scoring-engine plans from generation to target reached or stop hit, one row per position. These touches are
            recorded, not sent: Telegram carries the published Best Picks plans (dispatch feed, right).
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1 bg-slate-900/70 border border-slate-800 rounded-lg p-1">
            {[
              { label: 'Today', val: 1 },
              { label: '7D', val: 7 },
              { label: '30D', val: 30 },
              { label: 'All', val: 0 },
            ].map((opt) => (
              <button
                key={opt.val}
                onClick={() => setDays(opt.val)}
                style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 12.5 }}
                className={`px-2.5 py-1 rounded-md transition-colors ${
                  days === opt.val ? 'bg-orange-500/20 text-orange-400 border border-orange-500/40' : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>

          <button
            onClick={() => refetch()}
            disabled={isFetching}
            style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 12.5 }}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-900/70 border border-slate-800 text-slate-300 hover:text-ink hover:border-slate-700 transition-colors"
          >
            <RefreshCw size={12} className={isFetching ? 'animate-spin' : ''} />
            Refresh
          </button>
        </div>
      </div>

      {/* KPI Chips */}
      <div className="flex flex-wrap gap-2 mb-3">
        <KpiChip
          label="Target reached"
          value={summary ? String(summary.targetHits) : '—'}
          sub={`Positions · ${windowLabel}`}
          up={true}
          accent={emerald}
          icon={<Target size={9} />}
        />
        <KpiChip
          label="Stop-loss hit"
          value={summary ? String(summary.stopHits) : '—'}
          sub={[
            summary && summary.trailHits > 0 ? `+ ${summary.trailHits} trailed out at/above entry` : null,
            summary && summary.bothHits > 0 ? `+ ${summary.bothHits} touched both in one tick` : null,
            `Positions · ${windowLabel}`,
          ].filter(Boolean).join(' · ')}
          up={false}
          accent={rose}
          icon={<ShieldAlert size={9} />}
        />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-3 mb-3 [&>*]:min-w-0">
        <PlanOutcomeTable title={`Position outcomes · ${windowLabel}`} rows={data?.timeframes} />
        <PlanOutcomeTable title="Position outcomes · today's session" rows={data?.todayTimeframes} />
      </div>
      <p className="mb-3 text-slate-500" style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 12 }}>
        Plans are logged about 20:30 IST and watched on 15-min bars from the next session's open, so a plan made today
        appears here tomorrow. A stock's long-term Buy is re-issued daily while it stays a Buy; those re-issues are the
        same position, counted once from the first plan until it stops, reaches target or is graded. Success = target
        first among positions that hit one level; a target touched before a later stop counts as target, Trail is a
        trailing stop that fired at or above the published entry price (recorded from 2026-12-17; earlier ones count as
        Stop), and Both means target and stop in the same 15-min tick. Break-even = the success rate the plans' own target
        and stop distances need to stop losing money, before costs; it treats every non-target exit as a full stop-loss, so
        it is conservative once Trail is non-zero. Net = mean graded return after the next-open fill and costs. Long-term
        positions stay open for weeks, so their "no level" count includes positions still running. These levels are
        scoring_engine's and can differ from the Best Picks plan for the same stock.
      </p>

      {/* Main Content Grid */}
      <div className="grid grid-cols-1 xl:grid-cols-[1fr_360px] gap-3 [&>*]:min-w-0">
        {/* Left: Alerted Recommendations Table */}
        <div
          className="glass border border-slate-800/50"
          style={{ borderRadius: 10, padding: '14px 16px' }}
        >
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <SectionLabel>Plan level touches (15-min bars) · one row per position</SectionLabel>
            <div className="flex flex-wrap items-center gap-2">
              <div className="flex items-center gap-1 bg-slate-900/70 border border-slate-800 rounded-lg p-1">
                {(['ALL', 'TARGET', 'STOP', 'TRAIL', 'BOTH'] as const).map((f) => (
                  <button
                    key={f}
                    onClick={() => setOutcomeFilter(f)}
                    style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 12 }}
                    className={`px-2 py-0.5 rounded transition-colors ${
                      outcomeFilter === f ? 'bg-slate-700 text-ink' : 'text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    {f === 'ALL' ? 'All' : f === 'TARGET' ? 'Target' : f === 'STOP' ? 'Stop' : f === 'TRAIL' ? 'Trail' : 'Both'}
                  </button>
                ))}
              </div>
              <div className="relative">
                <Search size={12} className="absolute left-2.5 top-2 text-slate-500" />
                <input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Filter symbol..."
                  style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 12.5 }}
                  className="pl-7 pr-2.5 py-1 rounded-lg bg-slate-900/70 border border-slate-800 text-slate-200 placeholder:text-slate-500 focus:outline-none focus:border-orange-500/50 w-36"
                />
              </div>
            </div>
          </div>

          {isLoading ? (
            <div className="py-12 text-center text-slate-400" style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 13 }}>
              Loading 15-minute plan level history…
            </div>
          ) : filteredAlerts.length === 0 ? (
            <div className="py-12 text-center text-slate-500" style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 13 }}>
              No 15-minute target or stop touches found for this filter.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse" style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 12.5 }}>
                <thead>
                  <tr className="border-b border-slate-800/80 text-slate-500" style={{ fontSize: 12 }}>
                    <th className="py-2 pr-3">Stock</th>
                    <th className="py-2 pr-3">Rec generated (IST)</th>
                    <th className="py-2 pr-3">Hit time (IST)</th>
                    <th className="py-2 pr-3">Result</th>
                    <th className="py-2 pr-3 text-right">Entry</th>
                    <th className="py-2 pr-3 text-right">Effective stop</th>
                    <th className="py-2 text-right">Target</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredAlerts.map((r) => {
                    const effectiveStop = r.trailingStop ?? r.stopLoss;
                    const badge = {
                      TARGET: { color: emerald, bg: 'rgba(21,121,76,0.12)', text: 'TARGET REACHED' },
                      STOP: { color: rose, bg: 'rgba(189,53,41,0.12)', text: 'STOP HIT' },
                      TRAIL: { color: amber, bg: 'rgba(180,83,26,0.12)', text: 'TRAILED ≥ ENTRY' },
                      BOTH: { color: hold, bg: 'rgba(154,98,15,0.12)', text: 'BOTH SAME TICK' },
                    }[r.hitKind];
                    const badgeColor = badge.color;
                    const badgeBg = badge.bg;
                    const badgeText = badge.text;

                    return (
                      <tr
                        key={r.id}
                        className="border-b border-slate-800/40 hover:bg-slate-800/25 transition-colors"
                      >
                        <td className="py-2.5 pr-3">
                          <button
                            onClick={() => onSelectStock?.(r.symbol)}
                            className="font-bold text-slate-100 hover:text-orange-400 transition-colors text-left"
                          >
                            {r.symbol}
                          </button>
                          <div className="text-[12px] text-slate-500">
                            {r.recType} · {r.timeframe ?? 'swing'} · {r.source ?? '—'}
                          </div>
                        </td>
                        <td className="py-2.5 pr-3 text-slate-300 whitespace-nowrap">
                          {formatIstDateTime(r.generatedAt)}
                        </td>
                        <td className="py-2.5 pr-3 text-slate-200 whitespace-nowrap">
                          {formatIstDateTime(r.hitAt)}
                        </td>
                        <td className="py-2.5 pr-3 whitespace-nowrap">
                          <span
                            className="inline-flex items-center gap-1 px-2 py-0.5 rounded font-semibold"
                            style={{ color: badgeColor, background: badgeBg, fontSize: 12 }}
                          >
                            {r.hitKind === 'TARGET' ? <CheckCircle2 size={10} /> : <AlertTriangle size={10} />}
                            {badgeText}
                          </span>
                        </td>
                        <td className="py-2.5 pr-3 text-right text-slate-300">{fmtPrice(r.entryPrice)}</td>
                        <td className="py-2.5 pr-3 text-right text-rose-400">
                          {fmtPrice(r.stopAlertedLevel ?? effectiveStop)}
                          {r.stopAlertedLevel != null && <span className="block text-[11px] text-slate-500">fired here</span>}
                          {r.stopAlertedLevel == null && r.trailingStop != null && r.stopLoss != null && r.trailingStop > r.stopLoss && (
                            <span className="block text-[11px] text-slate-500">trail</span>
                          )}
                        </td>
                        <td className="py-2.5 text-right text-emerald-400">{fmtPrice(r.target1)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Right: Recent 15-min Telegram Dispatch Log */}
        <div
          className="glass border border-slate-800/50"
          style={{ borderRadius: 10, padding: '14px 16px' }}
        >
          <SectionLabel>Live Telegram Dispatch Feed</SectionLabel>
          <div className="space-y-2.5 max-h-[680px] overflow-y-auto pr-1">
            {(data?.dispatches ?? []).length === 0 ? (
              <div className="text-slate-500 py-8 text-center" style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 12.5 }}>
                No recent 15-minute Telegram dispatches logged.
              </div>
            ) : (
              (data?.dispatches ?? []).map((d) => (
                <div
                  key={d.id}
                  className="p-2.5 rounded-lg bg-slate-900/60 border border-slate-800/70"
                  style={{ fontFamily: FONT_FAMILY_MONO, fontSize: 12.5 }}
                >
                  <div className="flex items-center justify-between mb-1.5 text-[12px]">
                    <span className="text-orange-400 font-semibold">{formatIstDateTime(d.sent_at)} IST</span>
                    <span className={d.ok ? 'text-emerald-400' : 'text-rose-400'}>
                      {d.ok ? 'DELIVERED' : 'FAILED'}
                    </span>
                  </div>
                  <pre className="whitespace-pre-wrap text-slate-300 text-[12px] leading-relaxed font-mono">
                    {d.text}
                  </pre>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

    </div>
  );
};

export default TelegramAlertsPage;
