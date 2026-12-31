import type React from 'react';
import { trpc } from '../lib/trpc';
import { cn } from '../lib/utils';
import { deriveCallState, publishedTier, type ForwardTestReport } from '../lib/callState';
import { formatCr } from '../lib/format';
import { relativeFromNow } from '../lib/timeFormat';
import { TermText } from './TermText';
import { Panel, ProvenanceTag, StatTile, Value } from './v1/DataParts';
import { plainRating } from '../lib/shortlist';

// Alpha-page honesty surfaces (spec 2026-10-08 section 2.D). Daily-cadence data: no polling.
const DAILY = { staleTime: 30 * 60_000, refetchOnWindowFocus: false } as const;

export function EdgeCallBanner() {
  const { data } = trpc.getEdgeStatus.useQuery(undefined, DAILY);
  const ft = data?.forwardTest as ForwardTestReport | null | undefined;
  const call = deriveCallState(ft);
  const tier = publishedTier(ft);
  const tone = call.state === 'EDGE'
    ? 'border-sky-500/30 bg-sky-500/[0.06] text-sky-100'
    : 'border-amber-500/40 bg-amber-500/[0.08] text-amber-100';
  return (
    <div className={cn('mt-3 rounded-lg border px-3 py-2 text-[12.5px]', tone)} role="status" aria-live="polite">
      <div className="font-semibold text-[13px]">
        {call.state === 'EDGE' ? 'Measured edge on the published list' : call.state === 'NO_CALL' ? 'No call today' : 'No verified edge yet'}
      </div>
      <p className="mt-0.5">{call.message} Scores are ranks, not probabilities.</p>
      <p className="mt-1 text-[12px] text-slate-400">
        Source: frozen forward test{ft?.protocol_hash ? ` (protocol ${ft.protocol_hash.slice(0, 8)})` : ''},
        published tier, 5-session horizon, 0.25% cost per side
        {tier ? ` · ${tier.eff_dates ?? 0} of ${data?.minIndependentWindows ?? 20} independent windows` : ' · no report persisted'}
        {data?.calendarBlockedUntil?.['5'] && call.state === 'UNPROVEN' ? ` · calendar-blocked until about ${data.calendarBlockedUntil['5']}` : ''}
        {data?.forwardTestAsOf ? ` · as of ${relativeFromNow(data.forwardTestAsOf)}` : ''}
      </p>
    </div>
  );
}

function SymList({ title, rows, render }: { title: string; rows: any[]; render: (r: any) => string }) {
  return (
    <div>
      <div className="text-[12px] text-slate-500 mb-1 sentence">{title} ({rows.length})</div>
      {rows.length === 0 ? <div className="text-[12.5px] text-slate-600">none</div> : (
        <div className="flex flex-wrap gap-1">
          {rows.slice(0, 12).map(r => <span key={r.symbol} className="px-1.5 py-0.5 rounded border border-slate-700 text-[12px] text-slate-300" title={render(r)}>{r.symbol}</span>)}
          {rows.length > 12 && <span className="text-[12px] text-slate-500">+{rows.length - 12} more</span>}
        </div>
      )}
    </div>
  );
}

export function WhatChangedCard() {
  const { data, isError } = trpc.getWhatChanged.useQuery(undefined, DAILY);
  if (isError) return <Panel title="What changed"><span className="text-[12.5px] text-rose-400" role="alert">Could not load what changed.</span></Panel>;
  if (!data?.previous) return null;
  return (
    <Panel
      title={`What changed since ${data.previous}`}
      aria-label="What changed since the previous ranker run"
      footer={<>
        <span className="font-data text-[12px] text-slate-500">ranker {data.previous} → {data.latest} · Buys {data.counts.previousBuys} → {data.counts.latestBuys} · source unified_recommendations</span>
        <span className="font-data text-[12px] text-slate-500">Changes in rank, not evidence of edge.</span>
      </>}
    >
      <div style={{ display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
        <SymList title="New Buys" rows={data.newBuys} render={r => `${plainRating(r.from) ?? 'not ranked'} → ${plainRating(r.to)}`} />
        <SymList title="Dropped from Buy" rows={data.dropped} render={r => `${r.from} → ${r.to ?? 'not ranked'}`} />
        <SymList title="Classification flips" rows={data.flips} render={r => `${plainRating(r.from)} → ${plainRating(r.to)}`} />
        <SymList title="Plans expired" rows={data.expiredPlans} render={r => `valid until ${r.valid_until}`} />
      </div>
    </Panel>
  );
}

export function MarketPulseStrip({ extra }: { extra?: React.ReactNode }) {
  const { data } = trpc.getMarketPulse.useQuery(undefined, DAILY);
  const b = data?.breadth;
  const f = data?.fiiDii;
  const now = new Date();
  return (
    <div className="grid gap-2 grid-cols-2 lg:grid-cols-3 2xl:grid-cols-6" aria-label="Market pulse">
      {extra}
      <StatTile label={<TermText>Advance / decline</TermText>} title={b?.source}
        figure={<span className="font-data">{b ? `${b.advances} / ${b.declines}` : '—'}</span>}
        provenance={b ? <ProvenanceTag source={`stock_ohlcv close vs ${b.vsDate}`} capturedAt={b.asOf} dateOnly /> : <span className="font-data text-[12px] text-slate-500">no data</span>} />
      <StatTile label={<TermText>India VIX</TermText>} value={data?.vix?.value ?? null} kind="num"
        provenance={data?.vix ? <ProvenanceTag source={data.vix.source} capturedAt={data.vix.asOf} now={now} /> : <span className="font-data text-[12px] text-slate-500">no data</span>} />
      <StatTile label="FII / DII net (cash)" title={f?.unit}
        figure={<span className="font-data text-base">{f ? `${formatCr(f.fii_net * 1e7)} / ${formatCr(f.dii_net * 1e7)}` : '—'}</span>}
        provenance={f ? <ProvenanceTag source={`fii_dii_flow${f.source ? ` (${f.source})` : ''}`} capturedAt={f.date} dateOnly /> : <span className="font-data text-[12px] text-slate-500">no data</span>} />
      <StatTile label="Nifty 50 vs 200-day mean"
        title="Index close vs mean of its last 200 closes (stock_ohlcv NIFTY50). A description of the tape, not a forecast."
        figure={<span className="font-data text-base">{data?.regime ? <>{data.regime.label} <Value value={data.regime.distPct} digits={1} /></> : '—'}</span>}
        provenance={data?.regime
          ? <span className="font-data text-[12px] text-slate-500">close {data.regimeAsOf}; objective rule, not the HMM</span>
          : <span className="font-data text-[12px] text-slate-500">{data ? `only ${data.regimeSessions} sessions (needs 200)` : 'no data'}</span>} />
    </div>
  );
}
