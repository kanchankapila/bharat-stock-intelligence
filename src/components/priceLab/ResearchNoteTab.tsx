import React from 'react';
import { trpc } from '../../lib/trpc';
import { PageFallback } from '../PageFallback';

const pct = (x: number | null | undefined) => (x == null ? null : `${(x * 100).toFixed(1)}%`);
const num = (x: number | null | undefined, d = 1) => (x == null ? null : Number(x).toFixed(d));
const day = (s: string | null | undefined) => (s ? String(s).slice(0, 10) : null);
const crore = (x: number | null | undefined) => (x == null ? null : `${(Number(x) / 1e7).toLocaleString('en-IN', { maximumFractionDigits: 0 })} cr`);

function Missing({ what }: { what: string }) {
  return <p className="text-xs text-slate-500 italic">Not stored for this symbol: {what}.</p>;
}

function Stat({ label, value }: { label: string; value: string | null }) {
  return (
    <div className="rounded border border-slate-800 px-3 py-2">
      <div className="text-[9px] uppercase tracking-widest text-slate-500">{label}</div>
      <div className={value == null ? 'text-slate-600 text-sm' : 'text-slate-100 text-sm font-semibold'}>{value ?? 'not stored'}</div>
    </div>
  );
}

export function ResearchNoteTab({ symbol, onSelectStock }: { symbol: string; onSelectStock?: (s: string) => void }) {
  const q = trpc.getResearchNote.useQuery({ symbol }, { staleTime: 30 * 60_000 });
  if (q.isLoading) return <PageFallback />;
  if (q.isError) return <p className="text-rose-400 text-xs">Research note could not be loaded: {q.error.message}</p>;
  const n = q.data;
  if (!n) return <Missing what="any research data" />;
  const v = n.valuation;
  return (
    <div className="space-y-6 text-[12px] text-slate-300 leading-relaxed">
      <p className="text-[10px] text-slate-500">
        Built only from stored data (company_profiles, nse_filing_financials, stock_fundamentals, nse_stocks). The strengths and
        weaknesses are fixed rules over those numbers, not an opinion or a recommendation.
      </p>

      <section>
        <h4 className="text-[10px] uppercase tracking-widest text-slate-400 mb-1">What the company does</h4>
        <div className="text-[11px] text-slate-500 mb-1">{[n.name, n.sector, n.industry].filter(Boolean).join(' · ') || 'Sector not classified'}</div>
        {n.business ? <p>{n.business}{n.businessAsOf && <span className="text-slate-500"> (as of {day(n.businessAsOf)})</span>}</p> : <Missing what="business description" />}
      </section>

      <section>
        <h4 className="text-[10px] uppercase tracking-widest text-slate-400 mb-1">Recent quarters (as filed with NSE, Rs crore)</h4>
        {n.quarters.length === 0 ? <Missing what="parsed quarterly results" /> : (
          <table className="w-full text-[11px]">
            <thead><tr className="text-slate-500 text-left"><th>Period end</th><th>Revenue</th><th>Net profit</th><th>EPS</th><th>Basis</th></tr></thead>
            <tbody>{n.quarters.map(r => (
              <tr key={String(r.period_end)} className="border-b border-slate-800/60">
                <td className="py-1">{day(r.period_end)}</td>
                <td>{r.revenue == null ? '—' : Number(r.revenue).toLocaleString('en-IN', { maximumFractionDigits: 0 })}</td>
                <td className={r.pat != null && r.pat < 0 ? 'text-rose-400' : ''}>{r.pat == null ? '—' : Number(r.pat).toLocaleString('en-IN', { maximumFractionDigits: 0 })}</td>
                <td>{r.eps_basic == null ? '—' : Number(r.eps_basic).toFixed(2)}</td>
                <td className="text-slate-500">{r.consolidated ? 'consolidated' : 'standalone'}</td>
              </tr>))}</tbody>
          </table>)}
      </section>

      <section>
        <h4 className="text-[10px] uppercase tracking-widest text-slate-400 mb-1">
          Valuation and quality{n.valuationAsOf && <span className="normal-case text-slate-500"> · as of {day(n.valuationAsOf)}</span>}
        </h4>
        {!v ? <Missing what="valuation data" /> : (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
            <Stat label="P/E" value={num(v.trailing_pe)} />
            <Stat label={`${n.peerBasis ?? 'Sector'} median P/E`} value={num(n.sectorMedianPe)} />
            <Stat label="P/B" value={num(v.price_to_book, 2)} />
            <Stat label="Market cap" value={crore(v.market_cap)} />
            <Stat label="ROE" value={pct(v.return_on_equity)} />
            <Stat label="Debt / equity" value={v.debt_to_equity == null ? null : `${(v.debt_to_equity / 100).toFixed(2)}x`} />
            <Stat label="Revenue growth" value={pct(v.revenue_growth)} />
            <Stat label="Operating margin" value={pct(v.operating_margins)} />
          </div>)}
      </section>

      <section className="grid md:grid-cols-2 gap-4">
        <div>
          <h4 className="text-[10px] uppercase tracking-widest text-emerald-400 mb-1">Strengths (from the numbers)</h4>
          {n.strengths.length ? <ul className="list-disc ml-4">{n.strengths.map(s => <li key={s}>{s}</li>)}</ul> : <p className="text-xs text-slate-500">None of the rules fire on the stored numbers.</p>}
        </div>
        <div>
          <h4 className="text-[10px] uppercase tracking-widest text-rose-400 mb-1">Weaknesses (from the numbers)</h4>
          {n.weaknesses.length ? <ul className="list-disc ml-4">{n.weaknesses.map(s => <li key={s}>{s}</li>)}</ul> : <p className="text-xs text-slate-500">None of the rules fire on the stored numbers.</p>}
        </div>
      </section>

      <section>
        <h4 className="text-[10px] uppercase tracking-widest text-slate-400 mb-1">Peers by market cap ({n.peerBasis ?? 'no classification'})</h4>
        {n.peers.length === 0 ? <Missing what="a peer group with stored market caps" /> : (
          <table className="w-full text-[11px]">
            <thead><tr className="text-slate-500 text-left"><th>Symbol</th><th>Market cap</th><th>P/E</th><th>ROE</th></tr></thead>
            <tbody>{n.peers.map(p => (
              <tr key={p.symbol} className="border-b border-slate-800/60">
                <td className="py-1"><button className="text-indigo-400 hover:underline" onClick={() => onSelectStock?.(p.symbol)}>{p.symbol}</button></td>
                <td>{crore(p.market_cap) ?? '—'}</td><td>{num(p.trailing_pe) ?? '—'}</td><td>{pct(p.return_on_equity) ?? '—'}</td>
              </tr>))}</tbody>
          </table>)}
      </section>
    </div>
  );
}
