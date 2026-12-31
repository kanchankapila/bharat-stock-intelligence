import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';

const q = (data: unknown) => ({ useQuery: () => ({ data, isLoading: false, error: null, isError: false }) });
const tierRows = (verdict: string) => [
  { tier: 0.01, coverage_pct: 1, calls_per_date: 0, dates: 0, eff_dates: 0, hit_rate: null, base_hit: null, hit_lift: null, hit_ci95: null, mean_excess_pct: null, t_eff: null, verdict },
  { tier: 'published', coverage_pct: null, calls_per_date: 0, dates: 0, eff_dates: 0, hit_rate: null, base_hit: null, hit_lift: null, hit_ci95: null, mean_excess_pct: null, t_eff: null, verdict },
];
vi.mock('../lib/trpc', () => ({
  trpc: {
    getClosedAtHighShadow: q({ report: { summary: { primary: { n: 4, mean: -3.83, trades: 8, status: 'LOW-DATA' } } } }),
    getIntradayEmissionGateStatus: q({ long: { open: false, avg_pnl_pct: -0.689, n_trades: 985 }, short: { open: false, avg_pnl_pct: -0.443, n_trades: 908 } }),
    getShortlist: q({ places: [], record: null }),
    getResearchVerdicts: q({ swing: { panel: {}, ledger: 'AF-20261207-08', file: 'x', rows: [{ setup: 'VCP', events: 10, grossExcessPct: 0.1, netExcessPct: -0.2, t: -1, holm: false, verdict: 'FAIL' }] }, pyne: null }),
    getEdgeStatus: q({
      forwardTest: { protocol_hash: '13210b4e2c3ae688', generated_at: '2026-10-08T21:27:09',
        blocks: { forward: { since: '2026-10-06', calls: 4650, sessions: 2, tiers: { '5': tierRows('LOW-DATA'), '10': tierRows('LOW-DATA') },
          trade_profitability: {
            long_5: { side: 'long', horizon: '5d', trades: 1135, wins: 463, win_rate: 0.408, base_win_rate: 0.443, win_rate_lift: -0.035,
              avg_net_return_pct: -0.787, avg_win_pct: 4.741, avg_loss_pct: -4.596, profit_factor: 0.711, eff_dates: 5, low_data: true },
            short_intraday: { side: 'short', horizon: 'intraday', trades: 2125, wins: 1113, win_rate: 0.524, base_win_rate: 0.52, win_rate_lift: 0.004, win_rate_lift_ci95: 0.017, base_avg_net_return_pct: -0.06,
              avg_net_return_pct: -0.053, avg_win_pct: 1.727, avg_loss_pct: -2.014, profit_factor: 0.945, eff_dates: 29, low_data: false },
            '21': { buy_calls: 9, profit_rate: 0.99 },   // superseded v1 Buy-only shape: must not render as a trade
          } } } },
      planLedger: { since: '2026-10-06', prices_through: '2026-12-23', plans: 900, cost_round_trip_pct: 0.5, not_opened: {},
        summary: { SWING: { opened: 40, open: 7, closed: 33, closed_window_running: 3, ungraded: 0, trades: 30, wins: 11, target: 9, stop: 17, time: 4,
          win_rate: 0.367, base_win_rate: 0.391, win_rate_lift: -0.024, win_rate_lift_ci95: 0.06, avg_net_pct: -0.61, base_avg_net_pct: -0.55,
          avg_win_pct: 4, avg_loss_pct: -3, both_touched: 1, one_price_exits: 0, dates: 20, eff_dates: 4, low_data: true } },
        recent_closed: [{ symbol: 'TLN', timeframe: 'SWING', opened: '2026-12-18', closed: '2026-12-22', entry: 100, stop: 95, target: 110, exit: 95, reason: 'STOP', net_pct: -5.5 }],
        open_positions: [] },
      planLedgerAsOf: '2026-12-23', forwardTestAsOf: '2026-10-08 15:57:04+00', scorecard: null, scorecardAsOf: null, minIndependentWindows: 20,
      calendarBlockedUntil: { '5': '2027-02-23', '10': '2027-07-13', '21': null },
    }),
    getReliabilityCurve: q({
      bins: [{ bin: 5, lo: 0.4, hi: 0.5, n: 6334, dates: 42, predicted: 0.4816, realised: 0.3047 },
             { bin: 8, lo: 0.7, hi: 0.8, n: 16355, dates: 60, predicted: 0.7895, realised: 0.4498 }],
      deciles: [{ decile: 1, n: 100, dates: 10, predicted: 0.3, mean_return_pct: -0.4 }, { decile: 10, n: 100, dates: 10, predicted: 0.8, mean_return_pct: 0.2 }],
      n: 42614, dates: 70, baseRate: 0.41, brier: 0.2712, asOf: '2026-10-01', roundTripCostPct: 0.5,
      source: 'signal_outcomes (technical, 5-session horizon, last 365 days) joined to technical_signals.calibrated_win_probability',
    }),
  },
}));

const { SignalReportCard, intradayLine } = await import('./SignalReportCard');
const html = renderToStaticMarkup(<MemoryRouter><SignalReportCard /></MemoryRouter>);

describe('/signal-report-card comparison of our lists', () => {
  it('opens with the verdict and puts every list beside random stocks', () => {
    expect(html).toContain('None of our lists has been shown to beat stocks picked at random.');
    expect(html.indexOf('Sell calls, sold short for one day')).toBeLessThan(html.indexOf('Buys for days'));   // judged before unranked
    expect(html).toContain('No better than random');
    expect(html).toContain('Too early to judge');
    expect(html).toContain('No result yet: its first session has not been graded.');
  });
  it('carries no list ranked by win rate or growth, which had no random comparison', () => {
    expect(html).not.toMatch(/Trade Candidates|Alpha Candidates|Resolver WIN|Top Strategy Performance/);
  });
  it('says why the Intraday page is not in the table', () => {
    expect(html).toContain('985 buys averaged −0.69% and 908 sells averaged −0.44% after costs. It is switched off');
    expect(intradayLine({ long: { open: true, avg_pnl_pct: 0.2, n_trades: 300 } })).not.toContain('switched off');
    expect(intradayLine(null)).toBeNull();
  });
  it('shows the past-price setup tests', () => expect(html).toContain('VCP'));
});

describe('/signal-report-card forward test and reliability sections', () => {
  it('renders the frozen forward test per coverage tier with hash, windows and calendar block', () => {
    expect(html).toContain('Forward test');
    expect(html).toContain('13210b4e2c3ae688');
    expect(html).toContain('published');
    expect(html).toContain('LOW-DATA');
    expect(html).toContain('calendar-blocked until about 2027-02-23');
    expect(html).toMatch(/independent windows/);
  });

  it('grades Buy calls as longs and Sell calls as intraday shorts, each against a random pick', () => {
    expect(html).toContain('Buy → long 5d');
    expect(html).toContain('Sell → intraday short');
    expect(html).toContain('Random-pick win rate');
    expect(html).toContain('40.8%');      // Buy win rate
    expect(html).toContain('44.3%');      // the random pick it has to beat
    expect(html).toContain('-3.5%');      // lift: worse than chance
    expect(html).toContain('52.4%');      // short win rate
    expect(html.match(/Buy → long/g)?.length).toBe(1);   // the v1 row is not shown as a trade
  });

  it('shows picks closed at stop, target or deadline beside a random pick, with the open ones', () => {
    expect(html).toContain('Published Buys closed at stop or target');
    expect(html).toContain('36.7%');
    expect(html).toContain('39.1%');
    expect(html).toContain('9 / 17 / 4');
    expect(html).toContain('4.0 · too few to judge');
    expect(html).toContain('Stop reached');
    expect(html).toContain('-5.50%');
  });

  it('renders the reliability curve titled predicted vs realised with Brier, base rate and n per bin', () => {
    expect(html).toContain('predicted vs realised WIN rate');
    expect(html).toContain('Brier 0.271');
    expect(html).toContain('base rate 41.0%');
    expect(html).toContain('16355');
    expect(html).toMatch(/ranks, not probabilities/);
  });

  it('renders the score-decile realised return with gross and net of the round-trip cost', () => {
    expect(html).toContain('Realised 5-session return by calibrated-probability decile');
    expect(html).toContain('-0.90%');   // decile 1 net = -0.4 - 0.5
  });
});
