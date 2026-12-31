import React, { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { trpc } from '../lib/trpc';
import { PageFallback } from './PageFallback';
import { TermText } from './TermText';

const fmt = (x: number | null | undefined, d = 2) => (x == null || !Number.isFinite(x) ? '—' : x.toFixed(d));
const verdictClass = (v: string) => (v === 'PASS' ? 'text-emerald-400' : v === 'LOW-DATA' ? 'text-slate-400' : 'text-rose-400');

type ScanRow = { symbol: string; close: number; chg_pct: number; adt_cr: number; setups: { setup: string; stop: number }[] };

function StudyBanner() {
  return (
    <div className="rounded-lg border border-amber-500/30 bg-amber-500/5 p-3 text-[12.5px] text-amber-200 leading-relaxed">
      This page lists daily swing setups on the latest stored bar. <b>None is a recommendation.</b> The historical
      studies are LOCAL-PANEL results on today's surviving active symbols, not Windows production qualification.
      Their next-day entry, costs and benchmark differ from simply observing a setup. Treat it as a chart description,
      not a reason to trade; the adjustment basis of stored prices is not certified by this page.
    </div>
  );
}

function ScanTable({ onSelectStock, verdictOf }: {
  onSelectStock?: (s: string) => void; verdictOf: Map<string, { verdict: string; netExcessPct: number | null }>;
}) {
  const q = trpc.getSwingLabScan.useQuery(undefined, { staleTime: 60 * 60_000, retry: 1 });
  const [filter, setFilter] = useState('');
  const rows: ScanRow[] = useMemo(() => {
    const all: ScanRow[] = q.data?.rows ?? [];
    return filter ? all.filter(r => r.setups.some(s => s.setup === filter)) : all;
  }, [q.data, filter]);
  if (q.isLoading) return <PageFallback />;
  if (q.isError) return <p className="text-rose-400 text-xs">Scan failed: {q.error.message}</p>;
  if (!q.data?.as_of) return <p className="text-slate-400 text-xs">No stored daily bars to scan.</p>;
  return (
    <section className="space-y-2">
      <div className="flex flex-wrap items-center gap-3 text-[12.5px] text-slate-400">
        <span>Latest bar <b className="text-slate-200">{q.data.as_of}</b> · liquid universe (60-day mean traded value ≥ Rs {q.data.min_adt_cr} cr) · {q.data.rows.length} stocks with at least one setup</span>
        <select className="ml-auto bg-slate-900 border border-slate-700 rounded px-2 py-1" value={filter} onChange={e => setFilter(e.target.value)}>
          <option value="">All setups</option>
          {[...verdictOf.keys()].map(s => <option key={s} value={s}>{s}</option>)}
        </select>
      </div>
      {rows.length === 0 ? <p className="text-xs text-slate-500">No stock fired {filter || 'any setup'} on {q.data.as_of}.</p> : (
        <div className="max-h-[480px] overflow-auto">
          <table className="w-full text-[12.5px]">
            <thead className="sticky top-0 bg-[#ffffff] text-slate-500 text-left">
              <tr><th className="py-1">Symbol</th><th>Close</th><th>Day %</th><th>ADT (cr)</th><th>Setups fired (measured h10 net excess)</th></tr>
            </thead>
            <tbody>{rows.map(r => (
              <tr key={r.symbol} className="border-b border-slate-800/60 align-top">
                <td className="py-1"><button className="text-indigo-400 hover:underline" onClick={() => onSelectStock?.(r.symbol)}>{r.symbol}</button></td>
                <td>{fmt(r.close)}</td>
                <td className={r.chg_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'}>{fmt(r.chg_pct, 1)}</td>
                <td>{fmt(r.adt_cr, 0)}</td>
                <td className="flex flex-wrap gap-1">{r.setups.map(s => {
                  const v = verdictOf.get(s.setup);
                  return (
                    <span key={s.setup} className="rounded border border-slate-700 px-1.5 py-0.5" title={`stop ${fmt(s.stop)}`}>
                      {s.setup} <span className={v ? verdictClass(v.verdict) : 'text-slate-500'}>{v ? `${v.verdict} ${fmt(v.netExcessPct)}%` : 'unmeasured'}</span>
                    </span>);
                })}</td>
              </tr>))}</tbody>
          </table>
        </div>)}
    </section>
  );
}

/** Past-price tests of chart setups, shown on the Track Record page. */
export function SetupStudies() {
  const v = trpc.getResearchVerdicts.useQuery(undefined, { staleTime: 60 * 60_000 });
  const swing = v.data?.swing;
  const pyne = v.data?.pyne;
  return (
    <div className="space-y-6 text-slate-300">
      <section>
        <h3 className="text-[12.5px] text-slate-400 mb-2 sentence">Measured result per setup (pre-registered, h = 10 days)</h3>
        {v.isError ? <p className="text-xs text-rose-400">Study could not be loaded: {v.error.message}</p>
          : v.isLoading ? <PageFallback /> : !swing ? <p className="text-xs text-slate-500">Study result file not found.</p> : (
          <>
            <p className="text-[12px] text-slate-500 mb-2">
              {swing.ledger} · {swing.panel?.symbols} symbols, {swing.panel?.first} to {swing.panel?.last} · net excess = return minus the
              equal-weight universe minus the delivery round trip, averaged per signal date. Gross excess is averaged
              per event, not per date · source {swing.file} · LOCAL-PANEL, not production evidence
            </p>
            <table className="w-full text-[12.5px]">
              <thead className="text-slate-500 text-left"><tr><th>Setup</th><th>Events</th><th>Gross excess % (event)</th><th>Net excess % (date)</th><th>t</th><th>Holm</th><th>Verdict</th></tr></thead>
              <tbody>{swing.rows.map(r => (
                <tr key={r.setup} className="border-b border-slate-800/60">
                  <td className="py-1">{r.setup}</td><td>{r.events}</td><td>{fmt(r.grossExcessPct, 3)}</td><td>{fmt(r.netExcessPct, 3)}</td>
                  <td>{fmt(r.t)}</td><td>{r.holm ? 'yes' : 'no'}</td><td className={verdictClass(r.verdict)}>{r.verdict}</td>
                </tr>))}</tbody>
            </table>
          </>)}
      </section>

      <section>
        <h3 className="text-[12.5px] text-slate-400 mb-2 sentence">PyneCore pilot (TradingView scripts run on NSE daily bars)</h3>
        {v.isError ? <p className="text-xs text-rose-400">Pilot could not be loaded: {v.error.message}</p>
          : v.isLoading ? <PageFallback /> : !pyne ? <p className="text-xs text-slate-500">Pilot result file not found.</p> : (
          <div className="grid lg:grid-cols-2 gap-6">
            <div>
              <p className="text-[12px] text-slate-500 mb-2">{pyne.ledger} · {pyne.universeSize} liquid symbols from 2023 · daily rank IC vs the next 10 days · Holm over 10</p>
              <table className="w-full text-[12.5px]">
                <thead className="text-slate-500 text-left"><tr><th>Indicator</th><th><TermText>Mean IC</TermText></th><th>t</th><th>p (cal)</th><th>Label</th></tr></thead>
                <tbody>{pyne.indicators.map(r => (
                  <tr key={r.name} className="border-b border-slate-800/60">
                    <td className="py-1">{r.name.replace(/_[A-Za-z0-9]{8}$/, '').replace(/_/g, ' ')}</td>
                    <td>{fmt(r.meanIc, 4)}</td><td>{fmt(r.t)}</td><td>{fmt(r.pCal, 3)}</td>
                    <td className={r.label === 'ORDERING' ? 'text-emerald-400' : 'text-slate-400'}>{r.label}</td>
                  </tr>))}</tbody>
              </table>
            </div>
            <div>
              <p className="text-[12px] text-slate-500 mb-2">Long trades from 2023 · net of delivery costs, against the 100-stock universe · t on entry dates</p>
              <table className="w-full text-[12.5px]">
                <thead className="text-slate-500 text-left"><tr><th>Strategy</th><th>Trades</th><th>Net excess %/trade</th><th>Days</th><th>t</th><th>Nominated</th></tr></thead>
                <tbody>{pyne.strategies.map(r => (
                  <tr key={r.name} className="border-b border-slate-800/60">
                    <td className="py-1">{r.name.replace(/_[A-Za-z0-9]{8}$/, '').replace(/_/g, ' ')}</td>
                    <td>{r.trades}</td><td>{fmt(r.netExcessPct, 3)}</td><td>{fmt(r.days, 0)}</td><td>{fmt(r.t)}</td>
                    <td className={r.nominated ? 'text-emerald-400' : 'text-slate-400'}>{r.nominated ? 'yes' : 'no'}</td>
                  </tr>))}</tbody>
              </table>
            </div>
          </div>)}
      </section>
    </div>
  );
}

export function SwingLabPage({ onSelectStock }: { onSelectStock?: (s: string) => void }) {
  const v = trpc.getResearchVerdicts.useQuery(undefined, { staleTime: 60 * 60_000 });
  const verdictOf = useMemo(() => new Map((v.data?.swing?.rows ?? []).map(r => [r.setup, r])), [v.data]);
  return (
    <div className="space-y-8 text-slate-300">
      <StudyBanner />
      <ScanTable onSelectStock={onSelectStock} verdictOf={verdictOf} />

      <p className="text-[12.5px] text-slate-400">How each setup did on past prices is on the <Link to="/signal-report-card" className="text-indigo-400 hover:underline">Track Record</Link> page.</p>
    </div>
  );
}

export default SwingLabPage;
