import { MIN_DATES_RELIABLE, type ForwardTestReport, type PlanLedger } from './callState';

/** The one comparison of our lists on /signal-report-card. Every row is what happened after publishing, never a past-price test. */
export type TrackVerdict = 'BETTER' | 'BETTER_BUT_LOST' | 'NO_BETTER' | 'WORSE' | 'TOO_EARLY';
export interface TrackRow {
  key: string; list: string; held: string; trades: number;
  /** Stretches of time that do not overlap: trading days divided by the holding period. */
  periods: number;
  /** Average result per trade after costs, in %. `random` is the same trade on random stocks on the same days. */
  own: number | null; random: number | null; gap: number | null;
  /** Share of trades that made money after costs. */
  winRate: number | null; randomWinRate: number | null;
  verdict: TrackVerdict;
  /** 1 is best. Null while it is too early to judge. */
  place: number | null;
}

export const VERDICT_TEXT: Record<TrackVerdict, string> = {
  BETTER: 'Better than random',
  BETTER_BUT_LOST: 'Better than random, but lost money',
  NO_BETTER: 'No better than random',
  WORSE: 'Worse than random',
  TOO_EARLY: 'Too early to judge',
};

export function verdictOf(m: { own: number; random: number; lift: number | null; ci: number | null; low: boolean }): TrackVerdict {
  if (m.low) return 'TOO_EARLY';
  if (m.lift == null || m.ci == null) return 'NO_BETTER';
  if (m.lift - m.ci > 0 && m.own > m.random) return m.own > 0 ? 'BETTER' : 'BETTER_BUT_LOST';
  return m.lift + m.ci < 0 && m.own < m.random ? 'WORSE' : 'NO_BETTER';
}

const LEDGER: Array<[string, string, string]> = [
  ['INTRADAY', 'Buys for one day, no longer shown', '1 session'],
  ['SWING', 'Buys for days', 'Up to 5 sessions'],
  ['POSITIONAL', 'Buys for weeks', 'Up to 15 sessions'],
];
const FIXED: Array<[string, string, string]> = [
  ['long_21', 'All Buys, sold after a month', '21 sessions'],
  ['short_intraday', 'Sell calls, sold short for one day', '1 session'],
];

export function trackRows({ planLedger, forwardTest, closedAtHigh }: {
  planLedger: PlanLedger | null | undefined; forwardTest: ForwardTestReport | null | undefined; closedAtHigh: Record<string, any> | null | undefined;
}): TrackRow[] {
  const rows: Omit<TrackRow, 'place'>[] = [];
  const add = (key: string, list: string, held: string, m: { trades?: number; own?: number | null; random?: number | null; lift?: number | null; ci?: number | null; periods?: number; low?: boolean; win?: number | null; randomWin?: number | null }) => {
    if (!m.trades || m.own == null || m.random == null) return;
    const periods = m.periods ?? 0;
    rows.push({ key, list, held, trades: m.trades, periods, own: m.own, random: m.random, gap: m.own - m.random, winRate: m.win ?? null, randomWinRate: m.randomWin ?? null,
      verdict: verdictOf({ own: m.own, random: m.random, lift: m.lift ?? null, ci: m.ci ?? null, low: !!m.low || periods < MIN_DATES_RELIABLE }) });
  };
  for (const [k, list, held] of LEDGER) {
    const s = planLedger?.summary?.[k];
    if (s) add(k, list, held, { trades: s.trades, own: s.avg_net_pct, random: s.base_avg_net_pct, win: s.win_rate, randomWin: s.base_win_rate, lift: s.win_rate_lift, ci: s.win_rate_lift_ci95, periods: s.eff_dates, low: s.low_data });
  }
  for (const [k, list, held] of FIXED) {
    const t = forwardTest?.blocks?.forward?.trade_profitability?.[k];
    if (t) add(k, list, held, { trades: t.trades, own: t.avg_net_return_pct, random: t.base_avg_net_return_pct, win: t.win_rate, randomWin: t.base_win_rate, lift: t.win_rate_lift, ci: t.win_rate_lift_ci95, periods: t.eff_dates, low: t.low_data });
  }
  // This test stores only its gap to the average stock, and its own frozen rules say when it may be judged.
  const high = closedAtHigh?.summary?.primary;
  if (high?.mean != null && high.trades) {
    rows.push({ key: 'closed_at_high', list: 'Stocks that closed at the day’s high', held: '1 session', trades: high.trades, periods: high.n ?? 0,
      own: null, random: null, gap: high.mean, winRate: null, randomWinRate: null,
      verdict: high.status === 'PASS' ? 'BETTER' : /^(RETIRED|NOT SHOWN)/.test(high.status ?? '') ? 'NO_BETTER' : 'TOO_EARLY' });
  }
  const judged = rows.filter(r => r.verdict !== 'TOO_EARLY').sort((a, b) => b.gap! - a.gap!);
  const early = rows.filter(r => r.verdict === 'TOO_EARLY').sort((a, b) => b.periods - a.periods);
  return [...judged.map((r, i) => ({ ...r, place: i + 1 })), ...early.map(r => ({ ...r, place: null }))];
}

export function trackHeadline(rows: TrackRow[]): string {
  if (!rows.length) return 'Nothing has been graded yet.';
  const won = rows.filter(r => r.verdict === 'BETTER').map(r => r.list);
  return won.length ? `Better than random so far: ${won.join(', ')}.` : 'None of our lists has been shown to beat stocks picked at random.';
}
