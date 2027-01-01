// "No call" state for the Alpha page. The arbiter is the frozen forward test
// (forward_test_report.py, app_settings['forward_test_report']); the published tier at 5d is what
// a user actually sees, so a narrow tier reading EDGE never lifts the page out of UNPROVEN.

export type CallState = 'UNPROVEN' | 'NO_CALL' | 'EDGE';

export interface ForwardTier { tier: number | string; verdict?: string; eff_dates?: number | null; [k: string]: unknown }
export interface TradeProfitability {
  side?: 'long' | 'short';
  horizon?: string;
  cost_round_trip_pct?: number;
  entries_seen?: number;
  trades?: number;
  wins?: number;
  win_rate?: number | null;
  avg_net_return_pct?: number | null;
  avg_win_pct?: number | null;
  avg_loss_pct?: number | null;
  profit_factor?: number | null;
  base_win_rate?: number | null;
  base_avg_net_return_pct?: number | null;
  win_rate_lift?: number | null;
  win_rate_lift_ci95?: number | null;
  dates?: number;
  eff_dates?: number;
  low_data?: boolean;
}
export interface ForwardTestReport {
  protocol_hash?: string;
  trade_profitability_protocol_hash?: string;
  generated_at?: string;
  blocks?: Record<string, {
    since?: string;
    calls?: number;
    sessions?: number;
    tiers?: Record<string, ForwardTier[]>;
    // forward_test_report.trade_profitability: keys long_5 / long_10 / long_21 / short_intraday.
    trade_profitability?: Record<string, TradeProfitability>;
  }>;
}

// plan_ledger.py: published Buys closed at the first of stop, target or deadline.
export interface PlanLedgerSummary {
  opened: number; open: number; closed: number; closed_window_running: number; ungraded: number;
  trades: number; wins: number; target: number; stop: number; time: number;
  win_rate: number | null; base_win_rate: number | null; win_rate_lift: number | null; win_rate_lift_ci95: number | null;
  avg_net_pct: number | null; base_avg_net_pct: number | null; avg_win_pct: number | null; avg_loss_pct: number | null;
  both_touched: number; one_price_exits: number; dates: number; eff_dates: number; low_data: boolean;
}
export interface PlanPosition {
  symbol: string; timeframe: string; opened: string; entry: number; stop: number; target: number; net_pct: number;
  closed?: string; exit?: number; reason?: 'TARGET' | 'STOP' | 'TIME'; last?: number;
}
export interface PlanLedger {
  since: string; prices_through: string | null; plans: number; cost_round_trip_pct: number;
  summary: Record<string, PlanLedgerSummary>;
  not_opened: Record<string, number>;
  recent_closed: PlanPosition[];
  open_positions: PlanPosition[];
}

const dayMonth = (iso: string) =>
  new Date(`${iso.slice(0, 10)}T00:00:00Z`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });

const signed = (v: number) => `${v > 0 ? '+' : ''}${v.toFixed(2)}%`;

/** Dashboard tile, money before win rate (owner, 2027-01-01): published Buys from a start date fixed in advance, each call once, beside random stocks. */
export function buyRecordTile(led: PlanLedger | null | undefined): { label: string; value: string; lines: string[] } {
  const s = led?.summary?.ALL;
  if (!led || !s || s.avg_net_pct == null || !s.trades) return { label: 'Average Buy', value: '—', lines: ['No closed Buys to grade yet'] };
  return {
    label: `Average Buy since ${dayMonth(led.since)}`,
    value: signed(s.avg_net_pct),
    lines: [
      s.base_avg_net_pct == null ? 'after costs' : `after costs; random stocks ${signed(s.base_avg_net_pct)}`,
      ...(s.win_rate == null ? [] : [`Made money ${(s.win_rate * 100).toFixed(1)}% of the time${s.base_win_rate == null ? '' : `, random ${(s.base_win_rate * 100).toFixed(1)}%`}`]),
      `${s.trades.toLocaleString('en-IN')} closed Buys${led.prices_through ? `, prices to ${dayMonth(led.prices_through)}` : ''}`,
      ...(s.low_data ? ['Too little data to judge'] : []),
    ],
  };
}

export const MIN_DATES_RELIABLE = 20; // mirrors factor_edge.MIN_DATES_RELIABLE
export const HEADLINE_HORIZON = '5';

export function publishedTier(report: ForwardTestReport | null | undefined, horizon = HEADLINE_HORIZON): ForwardTier | null {
  return report?.blocks?.forward?.tiers?.[horizon]?.find(r => r.tier === 'published') ?? null;
}

export function deriveCallState(
  report: ForwardTestReport | null | undefined,
): { state: CallState; message: string; verdict: string | null } {
  const verdict = publishedTier(report)?.verdict ?? null;
  if (!verdict || verdict === 'LOW-DATA') {
    return {
      state: 'UNPROVEN', verdict,
      message: 'No verified edge yet. The frozen forward test has too few independent windows to say whether this ranking '
        + 'beats the market after costs. Treat the list below as a watch-list, not as calls.',
    };
  }
  if (verdict !== 'EDGE') {
    return {
      state: 'NO_CALL', verdict,
      message: `No call. The forward test reads "${verdict}" for the published list after costs, so the platform is not `
        + 'making a call today. The list below is a watch-list.',
    };
  }
  return {
    state: 'EDGE', verdict,
    message: 'The published list beat the average stock after costs in the frozen forward test (5-day horizon). Scores are still '
      + 'ranks, not probabilities of a win.',
  };
}

// ponytail: weekdays only; NSE holidays push the real date later. Upgrade to the trading
// calendar if a server procedure ever needs the exact session.
export function calendarBlockedUntil(start: string | null | undefined, horizon: number, minWindows = MIN_DATES_RELIABLE): string | null {
  if (!start) return null;
  const d = new Date(`${start}T00:00:00Z`);
  if (Number.isNaN(d.getTime())) return null;
  let left = minWindows * horizon;
  while (left > 0) {
    d.setUTCDate(d.getUTCDate() + 1);
    const wd = d.getUTCDay();
    if (wd !== 0 && wd !== 6) left--;
  }
  return d.toISOString().slice(0, 10);
}
