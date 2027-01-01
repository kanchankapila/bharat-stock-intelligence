import { describe, expect, it } from 'vitest';
import type { PlanLedgerSummary, TradeProfitability } from './callState';
import { trackHeadline, trackRows, verdictOf } from './trackRecord';

const ledger = (o: Partial<PlanLedgerSummary>) => ({ trades: 500, avg_net_pct: -0.5, base_avg_net_pct: -0.6, win_rate: 0.38, base_win_rate: 0.34, win_rate_lift: 0, win_rate_lift_ci95: 0.05, eff_dates: 30, low_data: false, ...o }) as PlanLedgerSummary;
const input = (summary: Record<string, PlanLedgerSummary>, trades: Record<string, TradeProfitability> = {}, closedAtHigh: any = null) => ({
  planLedger: { summary } as any, forwardTest: { blocks: { forward: { trade_profitability: trades } } } as any, closedAtHigh,
});

describe('verdictOf', () => {
  const m = { own: 1, random: 0.2, lift: 0.08, ci: 0.05, low: false };
  it('needs a win-rate gain larger than luck, a better result and a profit before it says better', () => {
    expect(verdictOf(m)).toBe('BETTER');
    expect(verdictOf({ ...m, ci: 0.09 })).toBe('NO_BETTER');
    expect(verdictOf({ ...m, ci: null })).toBe('NO_BETTER');
    expect(verdictOf({ ...m, own: 0.1 })).toBe('NO_BETTER');
    expect(verdictOf({ ...m, own: -0.1, random: -0.9 })).toBe('BETTER_BUT_LOST');
  });
  it('calls a clear shortfall worse, and thin evidence too early however good it looks', () => {
    expect(verdictOf({ ...m, own: -1, random: 0, lift: -0.08 })).toBe('WORSE');
    expect(verdictOf({ ...m, own: 9, lift: 0.5, low: true })).toBe('TOO_EARLY');
  });
});

describe('trackRows', () => {
  it('orders judged lists by their gap to random stocks, never by win rate, and leaves thin ones unranked at the end', () => {
    const rows = trackRows(input(
      { INTRADAY: ledger({ avg_net_pct: -0.79, base_avg_net_pct: -0.69 }), SWING: ledger({ avg_net_pct: 5, base_avg_net_pct: 0, win_rate_lift: 0.4, eff_dates: 10.6, low_data: true }) },
      { short_intraday: { side: 'short', trades: 3499, avg_net_return_pct: 0.1, base_avg_net_return_pct: 0.09, win_rate_lift: 0.011, win_rate_lift_ci95: 0.017, eff_dates: 56, low_data: false } }));
    expect(rows.map(r => [r.key, r.place, r.verdict])).toEqual([
      ['short_intraday', 1, 'NO_BETTER'], ['INTRADAY', 2, 'NO_BETTER'], ['SWING', null, 'TOO_EARLY'],
    ]);
    expect(rows[1].gap).toBeCloseTo(-0.10);
    expect(rows[1]).toMatchObject({ winRate: 0.38, randomWinRate: 0.34, list: 'Buys for one day, no longer shown' });
  });
  it('applies the 20-period floor itself, so a missing flag cannot promote a thin row', () => {
    expect(trackRows(input({ SWING: ledger({ eff_dates: 19.9 }) }))[0].verdict).toBe('TOO_EARLY');
  });
  it('shows the closed-at-high test against the average stock, and skips a list with nothing graded', () => {
    const rows = trackRows(input({ SWING: ledger({ trades: 0, avg_net_pct: null }) }, {}, { summary: { primary: { n: 4, mean: -3.83, trades: 8, status: 'LOW-DATA' } } }));
    expect(rows).toHaveLength(1);
    expect(rows[0]).toMatchObject({ key: 'closed_at_high', own: null, random: null, gap: -3.83, verdict: 'TOO_EARLY' });
    const ended = (status: string) => trackRows(input({}, {}, { summary: { primary: { n: 120, mean: 0.1, trades: 200, status } } }))[0].verdict;
    expect(['CONTINUE', 'RETIRED (futile at 120)', 'NOT SHOWN', 'PASS'].map(ended)).toEqual(['TOO_EARLY', 'NO_BETTER', 'NO_BETTER', 'BETTER']);
  });
});

describe('trackHeadline', () => {
  it('says so when nothing beats random stocks', () => {
    expect(trackHeadline(trackRows(input({ INTRADAY: ledger({}) })))).toBe('None of our lists has been shown to beat stocks picked at random.');
    expect(trackHeadline([])).toBe('Nothing has been graded yet.');
  });
  it('names a list only when it is better and made money', () => {
    const won = trackRows(input({ INTRADAY: ledger({ avg_net_pct: 1, base_avg_net_pct: 0, win_rate_lift: 0.1 }) }));
    expect(trackHeadline(won)).toContain('Buys for one day');
  });
});
