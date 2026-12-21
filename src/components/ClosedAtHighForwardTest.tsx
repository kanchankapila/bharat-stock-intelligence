import React from 'react';
import { trpc } from '../lib/trpc';
import { cn } from '../lib/utils';
import { QueryError } from './IntelligenceQueryError';

// Pre-registered forward test (closed_at_high_shadow.py, AF-20261217-12). Research, not a pick list:
// every number below comes from the stored nightly snapshot, dated by the bhavcopy session it was built from.

type Row = Record<string, any>;

const pct = (v: unknown, d = 2) => (typeof v === 'number' && Number.isFinite(v) ? `${v > 0 ? '+' : ''}${v.toFixed(d)}%` : '—');
const num = (v: unknown, d = 2) => (typeof v === 'number' && Number.isFinite(v) ? v.toLocaleString('en-IN', { maximumFractionDigits: d }) : '—');
const tone = (v: unknown) => (typeof v === 'number' && v > 0 ? 'text-emerald-300' : typeof v === 'number' && v < 0 ? 'text-rose-300' : 'text-slate-300');

const STATUS_TEXT: Record<string, string> = {
  entered: 'Entered at open',
  skipped_gap: 'Skipped: opened ≥ 4.9% up',
  unpriced: 'No valid next bar',
  unpriced_exit: 'No exit bar',
};

function Th({ children, right }: { children: React.ReactNode; right?: boolean }) {
  return <th className={cn('px-3 py-2 text-[10px] font-bold uppercase tracking-wider text-slate-500', right ? 'text-right' : 'text-left')}>{children}</th>;
}

function Td({ children, right, className }: { children: React.ReactNode; right?: boolean; className?: string }) {
  return <td className={cn('px-3 py-2 tabular-nums', right && 'text-right', className)}>{children}</td>;
}

function Symbol({ s, onSelectStock }: { s: string; onSelectStock: (symbol: string) => void }) {
  return (
    <button type="button" onClick={() => onSelectStock(s)} className="font-semibold text-white hover:text-amber-200 focus:outline-none focus-visible:ring-1 focus-visible:ring-amber-300">
      {s}
    </button>
  );
}

function Tile({ label, value, sub, className }: { label: string; value: React.ReactNode; sub?: React.ReactNode; className?: string }) {
  return (
    <div className="bg-slate-950/60 px-4 py-3">
      <p className="text-[10px] font-bold uppercase tracking-[0.14em] text-slate-500">{label}</p>
      <p className={cn('mt-1 font-display text-xl font-bold tabular-nums text-white', className)}>{value}</p>
      {sub && <p className="mt-0.5 text-[10px] text-slate-500">{sub}</p>}
    </div>
  );
}

export function ClosedAtHighForwardTest({ onSelectStock }: { onSelectStock: (symbol: string) => void }) {
  const q = trpc.getClosedAtHighShadow.useQuery(undefined, { staleTime: 5 * 60_000, refetchOnWindowFocus: false });
  const rep = q.data?.report as Row | null | undefined;
  const p = rep?.protocol as Row | undefined;
  const s = rep?.summary?.primary as Row | undefined;
  const t5 = rep?.summary?.tier5 as Row | undefined;
  const live = rep?.live as Row | undefined;
  const inSample = rep?.in_sample as Row | undefined;
  const graded = ((rep?.sessions ?? []) as Row[]).filter(d => (d.events ?? []).length > 0).slice(-30).reverse();
  // The evening build runs before NSE publishes day D's file, so both lists are one open behind until 07:50 IST.
  const lagged = live?.calendar_latest && live?.latest_session && live.calendar_latest > live.latest_session ? String(live.calendar_latest) : null;
  const fut = p?.futility_event_days ?? 120;
  const ver = p?.verdict_event_days ?? 500;

  return (
    <section id="market-lab-closed-at-high" tabIndex={-1} className="v1-card scroll-mt-24 overflow-hidden">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-800 px-4 py-4 md:px-5">
        <div className="max-w-3xl">
          <p className="v1-data-label">Forward test · pre-registered · research, not picks</p>
          <h3 className="mt-1 font-display text-lg font-bold text-white">Closed at the high on a 5%+ gain → next open to the following open</h3>
          <p className="mt-1 text-xs leading-relaxed text-slate-400">
            Day D: the stock closes exactly at its day's high, up at least 4.95%. Buy at the D+1 open only if it opens less than 4.9% up
            (a bigger gap is probably locked at the band and cannot be bought). Sell at the D+2 open. Graded against the equal-weight
            liquid universe after a 0.30% round-trip cost. Rules were frozen on 2026-12-17, before any forward session.
          </p>
        </div>
        <div className="text-right text-[10px] tabular-nums text-slate-500">
          <span className={cn('inline-block rounded-full border px-2 py-0.5 font-bold uppercase tracking-wider',
            s?.status === 'PASS' ? 'border-emerald-500/30 text-emerald-300'
              : s?.status?.startsWith?.('RETIRED') || s?.status === 'NOT SHOWN' ? 'border-rose-500/30 text-rose-300'
              : 'border-amber-500/30 text-amber-300')}>
            {s?.status ?? (q.isLoading ? 'Loading' : 'No snapshot')}
          </span>
          <p className="mt-1">Built {rep?.generated_at ? String(rep.generated_at).replace('T', ' ').slice(0, 16) : '—'}</p>
          <p>From bhavcopy session {live?.latest_session ?? '—'}</p>
        </div>
      </div>

      {q.isError ? (
        <div className="p-4"><QueryError retry={() => void q.refetch()} /></div>
      ) : q.isLoading ? (
        <div className="space-y-2 p-4">{[0, 1, 2].map(i => <div key={i} className="h-12 animate-pulse rounded-lg bg-slate-800/60" />)}</div>
      ) : !rep ? (
        <p className="m-4 rounded-lg border border-amber-500/20 bg-amber-500/[0.05] p-3 text-xs text-amber-200">
          No snapshot stored yet. The nightly ml-daily-ops chain writes it right after the bhavcopy step (closed_at_high_shadow.py --persist).
        </p>
      ) : (
        <div className="space-y-5 p-4 md:p-5">
          <div className="grid gap-px overflow-hidden rounded-xl border border-slate-800 bg-slate-800 sm:grid-cols-2 lg:grid-cols-4">
            <Tile label="Event-days graded (₹25 cr+)" value={`${s?.n ?? 0}`} sub={`retire look at ${fut} · verdict at ${ver} · ${s?.trades ?? 0} trades`} />
            <Tile label="Net excess per event-day" value={pct(s?.mean, 3)} className={tone(s?.mean)}
              sub={`t ${typeof s?.t === 'number' ? s.t.toFixed(2) : '—'} · gross ${pct(s?.gross_excess_mean, 3)}`} />
            <Tile label="Net minus NIFTY 50" value={pct(s?.net_vs_nifty_mean, 3)} className={tone(s?.net_vs_nifty_mean)} sub="same D+1 → D+2 open window" />
            <Tile label="₹5 cr+ tier (descriptive)" value={pct(t5?.mean, 3)} className={tone(t5?.mean)} sub={`${t5?.n ?? 0} event-days · not part of the verdict`} />
          </div>

          <p className="rounded-lg border border-slate-800 bg-slate-950/40 px-3 py-2 text-[11px] leading-relaxed text-slate-400">
            <span className="font-semibold text-slate-300">How long this takes:</span> events land on about half of sessions (~118 event-days a year at ₹25 cr+).
            If the in-sample edge held in full, reaching a convincing t ≈ 2 needs ~500 event-days, roughly four years. The
            {` ${fut}`}-day look (~1 year) only retires the rule if its mean is not above zero. Until then the status stays LOW-DATA and a
            few weeks of numbers mean nothing.
          </p>

          <div className="grid gap-4 xl:grid-cols-2">
            <div className="overflow-hidden rounded-xl border border-slate-800">
              <div className="border-b border-slate-800 bg-slate-950/50 px-3 py-2">
                <p className="text-xs font-bold text-white">Eligible for the open after {live?.latest_session ?? '—'}</p>
                <p className="text-[10px] text-slate-500">Closed at the high on {live?.latest_session ?? '—'}; buy only if that open is below the max entry price</p>
                {lagged && (
                  <p className="mt-1 text-[10px] font-semibold text-amber-400">
                    NSE's file for {lagged} is not loaded yet, so this list is for an open that has already passed. It is rebuilt at 07:50 IST.
                  </p>
                )}
              </div>
              {(live?.candidates ?? []).length === 0 ? (
                <p className="px-3 py-4 text-xs text-slate-400">No stock qualified on {live?.latest_session ?? 'the latest session'}. That happens on about half of sessions.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead><tr><Th>Stock</Th><Th right>Day gain</Th><Th right>Close ₹</Th><Th right>Max entry ₹</Th><Th right>ADT ₹ cr</Th><Th right>Tier</Th></tr></thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {(live!.candidates as Row[]).map(c => (
                        <tr key={c.symbol}>
                          <Td><Symbol s={c.symbol} onSelectStock={onSelectStock} /></Td>
                          <Td right className="text-emerald-300">{pct(c.ret_pct)}</Td>
                          <Td right>{num(c.close)}</Td>
                          <Td right className="text-amber-200">{num(c.max_entry_price)}</Td>
                          <Td right>{num(c.adt_cr, 1)}</Td>
                          <Td right>{c.tier === '25' ? '₹25 cr+' : '₹5 cr+'}</Td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className="overflow-hidden rounded-xl border border-slate-800">
              <div className="border-b border-slate-800 bg-slate-950/50 px-3 py-2">
                <p className="text-xs font-bold text-white">Latest trades</p>
                <p className="text-[10px] text-slate-500">Closed at the high on {live?.in_trade_formed ?? '—'}; entered at the {live?.latest_session ?? '—'} open, exits at the open after it</p>
                {lagged && (
                  <p className="mt-1 text-[10px] font-semibold text-amber-400">
                    NSE's file for {lagged} is not loaded yet: these trades were already sold at the {lagged} open. It is rebuilt at 07:50 IST.
                  </p>
                )}
              </div>
              {(live?.in_trade ?? []).length === 0 ? (
                <p className="px-3 py-4 text-xs text-slate-400">Nothing qualified on {live?.in_trade_formed ?? 'the previous session'}.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead><tr><Th>Stock</Th><Th right>Open gap</Th><Th>Status</Th><Th right>Entry ₹</Th><Th right>Open → close</Th></tr></thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {(live!.in_trade as Row[]).map(c => (
                        <tr key={c.symbol}>
                          <Td><Symbol s={c.symbol} onSelectStock={onSelectStock} /></Td>
                          <Td right>{pct(c.gap1_pct)}</Td>
                          <Td className={c.status === 'entered' ? 'text-emerald-300' : 'text-slate-400'}>{STATUS_TEXT[c.status] ?? c.status}</Td>
                          <Td right>{num(c.entry_open)}</Td>
                          <Td right className={tone(c.open_to_close_pct)}>{pct(c.open_to_close_pct)}</Td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>

          <div className="overflow-hidden rounded-xl border border-slate-800">
            <div className="border-b border-slate-800 bg-slate-950/50 px-3 py-2">
              <p className="text-xs font-bold text-white">Graded trades (forward, from {p?.start_date ?? '2026-12-17'})</p>
              <p className="text-[10px] text-slate-500">
                Graded once when the exit open exists and never recomputed · {rep.summary?.graded_sessions ?? 0} sessions graded · waiting on {(rep.pending ?? []).join(', ') || 'none'}
              </p>
            </div>
            {graded.length === 0 ? (
              <p className="px-3 py-4 text-xs text-slate-400">No graded event yet. The first one can be graded two sessions after its signal day.</p>
            ) : (
              <div className="max-h-96 overflow-auto">
                <table className="w-full text-xs">
                  <thead className="sticky top-0 bg-slate-950"><tr><Th>Signal day</Th><Th>Stock</Th><Th right>Day gain</Th><Th right>Open gap</Th><Th>Status</Th><Th right>Open → open</Th><Th right>Universe</Th><Th right>Day net excess (₹25 cr+)</Th></tr></thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {graded.flatMap(d => (d.events as Row[]).map((e, i) => (
                      <tr key={`${d.session}-${e.symbol}`}>
                        <Td className="text-slate-400">{i === 0 ? d.session : ''}</Td>
                        <Td><Symbol s={e.symbol} onSelectStock={onSelectStock} /> <span className="text-[10px] text-slate-500">{e.tier === '25' ? '25cr+' : '5cr+'}</span></Td>
                        <Td right>{pct(e.ret_pct)}</Td>
                        <Td right>{pct(e.gap1_pct)}</Td>
                        <Td className={e.status === 'entered' ? 'text-emerald-300' : 'text-slate-400'}>{STATUS_TEXT[e.status] ?? e.status}</Td>
                        <Td right className={tone(e.oo_pct)}>{pct(e.oo_pct)}</Td>
                        <Td right className="text-slate-400">{i === 0 ? pct(d.benchmark_oo_pct) : ''}</Td>
                        <Td right className={tone(d.tiers?.['25']?.net_excess)}>{i === 0 ? pct(d.tiers?.['25']?.net_excess) : ''}</Td>
                      </tr>
                    )))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {inSample && (
            <div className="overflow-hidden rounded-xl border border-slate-800">
              <div className="border-b border-slate-800 bg-slate-950/50 px-3 py-2">
                <p className="text-xs font-bold text-white">Where the rule came from: in-sample study {inSample.window}</p>
                <p className="text-[10px] text-amber-300">Exploratory: {inSample.note}</p>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead><tr><Th>Liquidity</Th><Th right>Events</Th><Th right>Event-days</Th><Th right>Gross vs universe</Th><Th right>Net vs NIFTY</Th><Th right>Hit rate after cost</Th><Th>By year (gross vs universe)</Th></tr></thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {(['25', '5'] as const).map(k => {
                      const r = inSample.tiers?.[k] as Row | undefined;
                      if (!r) return null;
                      return (
                        <tr key={k}>
                          <Td className="font-semibold text-white">{k === '25' ? '₹25 cr+ (primary)' : '₹5 cr+'}</Td>
                          <Td right>{num(r.events, 0)}</Td>
                          <Td right>{num(r.event_days, 0)}</Td>
                          <Td right className={tone(r.gross_excess)}>{pct(r.gross_excess, 3)} <span className="text-slate-500">t {r.t}</span></Td>
                          <Td right className={tone(r.net_vs_nifty)}>{pct(r.net_vs_nifty, 3)} <span className="text-slate-500">t {r.t_net_vs_nifty}</span></Td>
                          <Td right>{num(r.hit_rate_after_cost, 1)}%</Td>
                          <Td className="text-slate-400">{Object.entries(r.by_year ?? {}).map(([y, v]) => `${y} ${pct(v)}`).join(' · ')}</Td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              <p className="border-t border-slate-800 px-3 py-2 text-[10px] leading-relaxed text-slate-500">{inSample.context}</p>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
