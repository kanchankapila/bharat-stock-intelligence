import React from 'react';
import { Link } from 'react-router-dom';
import { trpc } from '../lib/trpc';
import { cn } from '../lib/utils';
import type { ForwardTestReport, PlanLedger } from '../lib/callState';
import { NO_OTHER_PICKS, recordLine, type ShortlistRecord } from '../lib/shortlist';
import { trackHeadline, trackRows, VERDICT_TEXT, type TrackVerdict } from '../lib/trackRecord';
import { ForwardTestPanel, PlanLedgerPanel, ReliabilityPanel } from './EdgeEvidence';
import { SetupStudies } from './SwingLabPage';
import { useShortlist } from './v1/ShortlistPanel';
import { V1PageFrame } from './v1/V1PageFrame';

const DAILY = { staleTime: 30 * 60_000, refetchOnWindowFocus: false } as const;
const pct = (v: number | null) => (v == null ? '—' : `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v).toFixed(2)}%`);
const share = (v: number | null) => (v == null ? '—' : `${(v * 100).toFixed(1)}%`);
const TONE: Record<TrackVerdict, string> = {
  BETTER: 'text-emerald-400', BETTER_BUT_LOST: 'text-amber-300', NO_BETTER: 'text-ink', WORSE: 'text-rose-400', TOO_EARLY: 'text-slate-500',
};
const longDate = (d: string) => new Date(`${d.slice(0, 10)}T00:00:00Z`).toLocaleDateString('en-IN', { timeZone: 'UTC', day: 'numeric', month: 'long', year: 'numeric' });

interface Gate { long?: { open: boolean; avg_pnl_pct: number | null; n_trades: number }; short?: { open: boolean; avg_pnl_pct: number | null; n_trades: number } }

/** The Intraday page's list has no random comparison stored, so it gets a sentence and no place in the table. */
export function intradayLine(gate: Gate | null | undefined): string | null {
  const sides = ([['buys', gate?.long], ['sells', gate?.short]] as const).filter(([, s]) => s?.avg_pnl_pct != null);
  if (!sides.length) return null;
  const results = sides.map(([name, s]) => `${s!.n_trades.toLocaleString('en-IN')} ${name} averaged ${pct(s!.avg_pnl_pct)}`).join(' and ');
  const off = sides.every(([, s]) => !s!.open) ? ' It is switched off until that turns positive.' : '';
  return `The Intraday page’s own list is not in the table, because we store no random comparison for it. Over the last 10 sessions, ${results} after costs.${off}`;
}

const Fold: React.FC<{ title: string; children: React.ReactNode }> = ({ title, children }) => (
  <details className="v1-card p-4">
    <summary className="cursor-pointer text-[15px] font-semibold text-ink min-h-8">{title}</summary>
    <div className="mt-4 space-y-5">{children}</div>
  </details>
);

/** The one page that says how accurate our lists are (AF-20261231-08). Other pages link here and quote no success rate of their own. */
export function SignalReportCard() {
  const edge = trpc.getEdgeStatus.useQuery(undefined, DAILY);
  const high = trpc.getClosedAtHighShadow.useQuery(undefined, DAILY);
  const gate = trpc.getIntradayEmissionGateStatus.useQuery(undefined, DAILY);
  const shortlist = useShortlist();
  const ledger = edge.data?.planLedger as PlanLedger | null | undefined;
  const rows = trackRows({ planLedger: ledger, forwardTest: edge.data?.forwardTest as ForwardTestReport | null | undefined, closedAtHigh: high.data?.report });
  const intraday = intradayLine(gate.data as Gate | null | undefined);

  return (
    <V1PageFrame title="Track Record" description="How our lists did after we published them, beside random stocks bought on the same days.">
      <div className="space-y-6">
        <section aria-label="Comparison of our lists">
          <h2 className="v1-title-section">
            {edge.isLoading ? 'Loading the record…' : edge.isError ? 'The record could not be loaded.' : trackHeadline(rows)}
          </h2>
          {rows.length > 0 && <>
            <p className="mt-1.5 text-[14px] text-slate-400 max-w-[75ch]">
              The best list is at the top, by how far it beat random stocks. A high win rate alone means little, because random stocks also win often.
              {ledger ? ` Published since ${longDate(ledger.since)}${ledger.prices_through ? `, with prices to ${longDate(ledger.prices_through)}` : ''}.` : ''}
            </p>
            <div className="v1-card mt-4 overflow-x-auto">
              <table className="w-full text-[14px] tabular-nums">
                <thead>
                  <tr className="text-left text-[12.5px] text-slate-500">
                    {['Place', 'List', 'Our average trade', 'Random stocks', 'Difference', 'Made money', 'Random made money', 'Verdict', 'Trades', 'Separate periods'].map((h, i) =>
                      <th key={h} scope="col" className={cn('px-3 py-2.5 font-normal whitespace-nowrap', [2, 3, 4, 5, 6, 8, 9].includes(i) && 'text-right', h === 'Verdict' && 'hidden md:table-cell')}>{h}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {rows.map(r => (
                    <tr key={r.key} className={cn('border-t border-slate-800', r.place == null && 'text-slate-500')}>
                      <td className="px-3 py-3">{r.place ?? '—'}</td>
                      <td className="px-3 py-3 min-w-44"><span className={cn('font-semibold', r.place != null && 'text-ink')}>{r.list}</span><span className="block text-[12.5px] text-slate-500">{r.held}</span><span className={cn('block text-[12.5px] md:hidden', TONE[r.verdict])}>{VERDICT_TEXT[r.verdict]}</span></td>
                      <td className="px-3 py-3 text-right">{pct(r.own)}</td>
                      <td className="px-3 py-3 text-right">{pct(r.random)}</td>
                      <td className="px-3 py-3 text-right font-semibold">{pct(r.gap)}</td>
                      <td className="px-3 py-3 text-right">{share(r.winRate)}</td>
                      <td className="px-3 py-3 text-right">{share(r.randomWinRate)}</td>
                      <td className={cn('hidden px-3 py-3 min-w-36 md:table-cell', TONE[r.verdict])}>{VERDICT_TEXT[r.verdict]}</td>
                      <td className="px-3 py-3 text-right">{r.trades.toLocaleString('en-IN')}</td>
                      <td className="px-3 py-3 text-right">{r.periods.toFixed(r.periods < 20 ? 1 : 0)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <ul className="mt-3 space-y-1 text-[13px] text-slate-400 max-w-[75ch]">
              <li>{NO_OTHER_PICKS} We stopped showing Buys for one day on 1 January 2027, and still record them.</li>
              <li>Results are per trade, after costs. They use recorded prices, not your broker’s fills.</li>
              <li>We judge a list after 20 separate periods. Trades that overlap in time rise and fall together, so a 5-session trade needs 5 new sessions to add one period.</li>
              <li>“Better” means it won more often than random stocks by more than luck explains, and made money.</li>
              {rows.some(r => r.key === 'closed_at_high') && <li>The closed-at-high test is compared with the average stock, so only its difference is shown. It is an experiment, not a list of picks.</li>}
              {intraday && <li>{intraday}</li>}
            </ul>
          </>}
        </section>

        <section className="v1-card p-4" aria-label="Shortlist record">
          <h2 className="v1-title-section">The Shortlist</h2>
          <p className="mt-1.5 text-[14px] text-slate-300">{shortlist.isError ? 'Its record could not be loaded.' : recordLine(shortlist.data?.record as ShortlistRecord | null | undefined)}</p>
          <p className="mt-1 text-[13px] text-slate-400 max-w-[75ch]">
            It is graded as one list of ten equal places, against 1,000 lists drawn at random under the same rules. It is checked after 125 sessions and judged after 250.
            {' '}<Link to="/alpha" className="font-semibold text-indigo-400 hover:underline">See today’s Shortlist</Link>
          </p>
        </section>

        <Fold title="Chart setups tested on past prices"><SetupStudies /></Fold>
        <Fold title="Every published Buy, closed at its stop or target"><PlanLedgerPanel /></Fold>
        <Fold title="The frozen forward test"><ForwardTestPanel /></Fold>
        <Fold title="Does our win probability match what happens?"><ReliabilityPanel /></Fold>
      </div>
    </V1PageFrame>
  );
}
