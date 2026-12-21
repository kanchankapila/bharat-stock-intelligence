import React, { useState } from 'react';
import { trpc } from '../lib/trpc';
import { Card } from './Card';
import { Loader2, Activity } from 'lucide-react';
import { TermText } from './TermText';

type Row = {
  signal_source?: string;
  regime?: string;
  horizon_days?: number;
  total?: number;
  wins?: number;
  losses?: number;
  neutrals?: number;
  stops?: number;
  profitable?: number;
  win_rate?: number | null;
  profitable_rate?: number | null;
  decisive_rate?: number | null;
  neutral_rate?: number | null;
  avg_return?: number | null;
  eff_windows?: number | null;
  low_data?: boolean;
  win_ci_lo?: number | null;
  win_ci_hi?: number | null;
  profitable_ci_lo?: number | null;
  profitable_ci_hi?: number | null;
};

// AF-20261119-13: a cell with fewer than 20 independent windows (distinct signal dates / horizon)
// is not evidence either way, so it is shown greyed rather than coloured as a verdict.
const winCell = (r: Row) => {
  const range = r.win_ci_lo != null && r.win_ci_hi != null ? `${r.win_ci_lo.toFixed(0)}–${r.win_ci_hi.toFixed(0)}` : null;
  return (
    <span title={range ? `95% interval ${range}% on ${r.eff_windows ?? '?'} independent windows` : undefined}>
      {pct(r.win_rate)}
      {range && <span className="ml-1 text-[10px] text-slate-500">({range})</span>}
    </span>
  );
};
const lowData = (r: Row) => r.low_data === true;
const windowsCell = (r: Row) => (
  <span className={lowData(r) ? 'text-slate-600' : 'text-slate-400'} title="Independent windows = distinct signal dates / horizon">
    {r.eff_windows == null ? '—' : r.eff_windows.toFixed(1)}{lowData(r) ? ' · low data' : ''}
  </span>
);

// Postgres returns ROUND()/NUMERIC as strings via node-pg — coerce everything to a number.
const N = (v: unknown): number | null => {
  if (v == null) return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
};
const pct = (v?: unknown) => { const n = N(v); return n == null ? '—' : `${n.toFixed(1)}%`; };
const ret = (v?: unknown) => { const n = N(v); return n == null ? '—' : `${n >= 0 ? '+' : ''}${n.toFixed(2)}%`; };
const int = (v?: unknown) => (N(v) ?? 0).toLocaleString();

// A live signal is healthy when it actually RESOLVES (high decisive) and wins when it does.
const decisiveColor = (v?: unknown) => { const n = N(v); return n == null ? 'text-slate-500' : n >= 60 ? 'text-emerald-400' : n >= 35 ? 'text-amber-400' : 'text-rose-400'; };
const winColor = (v?: unknown) => { const n = N(v); return n == null ? 'text-slate-500' : n >= 55 ? 'text-emerald-400' : n >= 45 ? 'text-slate-300' : 'text-rose-400'; };
const retColor = (v?: unknown) => { const n = N(v); return n == null ? 'text-slate-500' : n > 0 ? 'text-emerald-400' : 'text-rose-400'; };

function StatTile({ label, value, sub, tone }: { label: string; value: string; sub?: string; tone?: string }) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/60 px-4 py-3">
      <div className="text-[11px] font-display uppercase tracking-wider text-slate-500"><TermText>{label}</TermText></div>
      <div className={`mt-1 text-2xl font-semibold ${tone ?? 'text-white'}`}>{value}</div>
      {sub && <div className="mt-0.5 text-[11px] text-slate-500">{sub}</div>}
    </div>
  );
}

function RollupTable({ title, keyName, rows }: { title: string; keyName: 'signal_source' | 'regime'; rows: Row[] }) {
  return (
    <Card title={title}>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-[11px] font-display uppercase tracking-wider text-slate-500">
              <th className="py-1.5 pr-2">{keyName === 'signal_source' ? 'Source' : 'Regime'}</th>
              <th className="py-1.5 px-2 text-right">n</th>
              <th className="py-1.5 px-2 text-right">Windows</th>
              <th className="py-1.5 px-2 text-right">Decisive</th>
              <th className="py-1.5 px-2 text-right">Neutral</th>
              <th className="py-1.5 px-2 text-right">Resolver WIN</th>
              <th className="py-1.5 px-2 text-right">Net profitable</th>
              <th className="py-1.5 pl-2 text-right">Avg net ret</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i} className={`border-t border-slate-800/70 ${lowData(r) ? 'opacity-50' : ''}`}>
                <td className="py-1.5 pr-2 font-medium text-slate-200">{(r as any)[keyName] ?? '—'}</td>
                <td className="py-1.5 px-2 text-right tabular-nums text-slate-400">{int(r.total)}</td>
                <td className="py-1.5 px-2 text-right tabular-nums">{windowsCell(r)}</td>
                <td className={`py-1.5 px-2 text-right tabular-nums ${decisiveColor(r.decisive_rate)}`}>{pct(r.decisive_rate)}</td>
                <td className="py-1.5 px-2 text-right tabular-nums text-slate-400">{pct(r.neutral_rate)}</td>
                <td className={`py-1.5 px-2 text-right tabular-nums ${lowData(r) ? 'text-slate-500' : winColor(r.win_rate)}`}>{winCell(r)}</td>
                <td className={`py-1.5 px-2 text-right tabular-nums text-slate-200`}>{pct(r.profitable_rate)}</td>
                <td className={`py-1.5 pl-2 text-right tabular-nums ${retColor(r.avg_return)}`}>{ret(r.avg_return)}</td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr><td colSpan={8} className="py-4 text-center text-slate-500">No resolved outcomes in window.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

export function LiveHitRates() {
  const [days, setDays] = useState<number>(180);
  const [side, setSide] = useState<'LONG' | 'SHORT'>('LONG');
  const { data, isLoading, error } = trpc.getLiveHitRates.useQuery({ days, minSignals: 10, side });

  const windows = [90, 180, 365];

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Activity className="h-5 w-5 text-indigo-400" />
          <div>
            <h2 className="text-lg font-semibold text-white">Resolved Signal Outcomes</h2>
            <p className="text-xs text-slate-500">
              Emitted-signal outcomes from <code className="text-slate-400">unified_signal_outcomes</code>, by source × regime × horizon,
              one side at a time (Long = target above stop; Short = target below stop, a multi-day short that profits when the
              price falls and needs futures or stock lending in India; Sell calls graded as intraday shorts are on Edge Evidence).
              <span className="text-slate-200"> <TermText>Trade win rate</TermText></span> = resolved trades whose net, direction-signed return is above zero,
              flat exits included. Resolver WIN is the volatility-threshold label among decisive signals, kept as a diagnostic.
              These are simulated from recorded prices, not broker fills. A low <span className="text-rose-400">decisive</span> rate means signals expire flat before resolving.
              Rows overlap in time, so evidence is counted in independent windows (distinct dates ÷ horizon);
              cells under 20 windows are greyed: not evidence either way. The honest verdict on published
              calls is the frozen forward test.
            </p>
          </div>
        </div>
        <div className="flex gap-2">
        <div className="flex gap-1 rounded-lg border border-slate-800 bg-slate-900/60 p-1">
          {(['LONG', 'SHORT'] as const).map((s) => (
            <button
              key={s}
              onClick={() => setSide(s)}
              aria-pressed={side === s}
              className={`rounded-md px-2.5 py-1 text-xs font-medium transition ${
                side === s ? 'bg-indigo-600 text-white' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              {s === 'LONG' ? 'Long' : 'Short (futures/SLB)'}
            </button>
          ))}
        </div>
        <div className="flex gap-1 rounded-lg border border-slate-800 bg-slate-900/60 p-1">
          {windows.map((w) => (
            <button
              key={w}
              onClick={() => setDays(w)}
              className={`rounded-md px-2.5 py-1 text-xs font-medium transition ${
                days === w ? 'bg-indigo-600 text-white' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              {w}d
            </button>
          ))}
        </div>
        </div>
      </div>

      {isLoading ? (
        <Card title="Resolved Signal Outcomes">
          <div className="flex items-center justify-center py-16 text-slate-400">
            <Loader2 className="mr-3 h-6 w-6 animate-spin" /> Loading outcomes…
          </div>
        </Card>
      ) : error || !data ? (
        <Card title="Resolved Signal Outcomes">
          <div className="text-rose-300">Unable to load hit rates. {error?.message ?? ''}</div>
        </Card>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
            <StatTile label="Resolved signals" value={int(data.overall?.total)} sub={`last ${data.windowDays}d`} />
            <StatTile label="Decisive rate" value={pct(data.overall?.decisive_rate)} tone={decisiveColor(data.overall?.decisive_rate)} sub="resolved directionally" />
            <StatTile label="Neutral rate" value={pct(data.overall?.neutral_rate)} sub="expired flat" />
            {/* A win rate alone says nothing about money (40% can pay, 60% can lose): no green/red here; the
                average return beside it carries the sign. */}
            <StatTile label="Trade win rate (net > 0)" value={pct(data.overall?.profitable_rate)}
              tone={data.overall?.low_data ? 'text-slate-400' : 'text-slate-100'}
              sub={`${int(data.overall?.profitable)} of ${int(data.overall?.total)}${data.overall?.profitable_ci_lo != null ? ` · 95% ${data.overall.profitable_ci_lo.toFixed(0)}–${data.overall.profitable_ci_hi?.toFixed(0)}%` : ''} · ${data.overall?.eff_windows ?? '?'} windows${data.overall?.low_data ? ' · low data' : ''}`} />
            <StatTile label="Avg return" value={ret(data.overall?.avg_return)} tone={retColor(data.overall?.avg_return)} />
          </div>

          <div className="grid gap-3 lg:grid-cols-2">
            <RollupTable title="By source" keyName="signal_source" rows={(data.bySource ?? []) as Row[]} />
            <RollupTable title="By regime" keyName="regime" rows={(data.byRegime ?? []) as Row[]} />
          </div>

          <Card title="Source × Regime × Horizon (≥10 signals)">
            <div className="max-h-[26rem] overflow-auto">
              <table className="w-full text-sm">
                <thead className="sticky top-0 bg-slate-900">
                  <tr className="text-left text-[11px] font-display uppercase tracking-wider text-slate-500">
                    <th className="py-1.5 pr-2">Source</th>
                    <th className="py-1.5 px-2"><TermText>Regime</TermText></th>
                    <th className="py-1.5 px-2 text-right">Hzn</th>
                    <th className="py-1.5 px-2 text-right">n</th>
                    <th className="py-1.5 px-2 text-right">Windows</th>
                    <th className="py-1.5 px-2 text-right">Decisive</th>
                    <th className="py-1.5 px-2 text-right">Neutral</th>
                    <th className="py-1.5 px-2 text-right">Resolver WIN</th>
                    <th className="py-1.5 px-2 text-right">Net profitable</th>
                    <th className="py-1.5 px-2 text-right">Stops</th>
            <th className="py-1.5 pl-2 text-right">Avg net ret</th>
                  </tr>
                </thead>
                <tbody>
                  {(data.grid as Row[] ?? []).map((r, i) => (
                    <tr key={i} className={`border-t border-slate-800/70 ${lowData(r) ? 'opacity-50' : ''}`}>
                      <td className="py-1.5 pr-2 font-medium text-slate-200">{r.signal_source}</td>
                      <td className="py-1.5 px-2 text-slate-300">{r.regime}</td>
                      <td className="py-1.5 px-2 text-right tabular-nums text-slate-400">{r.horizon_days}d</td>
                      <td className="py-1.5 px-2 text-right tabular-nums text-slate-400">{int(r.total)}</td>
                      <td className="py-1.5 px-2 text-right tabular-nums">{windowsCell(r)}</td>
                      <td className={`py-1.5 px-2 text-right tabular-nums ${decisiveColor(r.decisive_rate)}`}>{pct(r.decisive_rate)}</td>
                      <td className="py-1.5 px-2 text-right tabular-nums text-slate-400">{pct(r.neutral_rate)}</td>
                      <td className={`py-1.5 px-2 text-right tabular-nums ${lowData(r) ? 'text-slate-500' : winColor(r.win_rate)}`}>{winCell(r)}</td>
                      <td className={`py-1.5 px-2 text-right tabular-nums text-slate-200`}>{pct(r.profitable_rate)}</td>
                      <td className="py-1.5 px-2 text-right tabular-nums text-slate-400">{int(r.stops)}</td>
                      <td className={`py-1.5 pl-2 text-right tabular-nums ${retColor(r.avg_return)}`}>{ret(r.avg_return)}</td>
                    </tr>
                  ))}
                  {(data.grid as Row[] ?? []).length === 0 && (
                    <tr><td colSpan={11} className="py-4 text-center text-slate-500">No source×regime×horizon cell has ≥10 resolved signals in this window.</td></tr>
                  )}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
