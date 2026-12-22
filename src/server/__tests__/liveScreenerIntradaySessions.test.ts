import { beforeEach, describe, expect, it, vi } from 'vitest';

const dbAsync = await import('../dbAsync');
const { dbTransaction } = dbAsync;
const { cacheDelPrefix } = await import('../cacheService');
const { createCallerFactory } = await import('../trpc');
const { appRouter } = await import('../router');

const caller = createCallerFactory(appRouter)({} as any);
const session = (i: number) => new Date(Date.UTC(2026, 8, 1 + i)).toISOString().slice(0, 10);

// AF-20261209-15: three 15-minute repeats of one match used to be enough for a win rate, and the best one was shown.
describe('getLiveScreenerIntradaySignals counts sessions, not repeated scans', () => {
  beforeEach(async () => {
    if (!process.env.VITEST_PG_SCHEMA?.startsWith('vitest_')) throw new Error('needs a private Vitest schema');
    await cacheDelPrefix('live-screener:filter-stats');
    await dbTransaction(async tx => {
      for (const t of ['live_screener_outcomes', 'live_screener_appearances', 'live_screener_runs']) await tx.run(`DELETE FROM ${t}`);
      await tx.run(`INSERT INTO live_screener_runs (id, timestamp, filters_completed, total_filters, status) VALUES (1, '2026-10-01', 2, 2, 'SUCCESS')`);
      for (const f of ['ONE_DAY', 'STEADY']) {
        await tx.run(`INSERT INTO live_screener_appearances (run_id, symbol, filter_key, price) VALUES (1, 'LSIS1', ?, 100)`, [f]);
      }
      let id = 1;
      const add = (f: string, day: string, ret: number) => tx.run(
        `INSERT INTO live_screener_outcomes (appearance_id, symbol, filter_key, appeared_at, entry_price, return_intraday) VALUES (?, 'LSIS1', ?, ?, 100, ?)`,
        [id++, f, day, ret]);
      for (let i = 0; i < 25; i++) await add('ONE_DAY', session(0), 9);
      for (let i = 0; i < 20; i++) await add('STEADY', session(i), i === 0 ? -1 : 1);
      for (let i = 0; i < 30; i++) await add('STEADY', session(0), -1);
    });
  });

  it('ignores a filter seen on one day and weighs every session once', async () => {
    const { stocks } = await caller.getLiveScreenerIntradaySignals() as any;
    expect(stocks).toHaveLength(1);
    expect(stocks[0].best_filter).toBe('STEADY');
    expect(stocks[0].best_session_count).toBe(20);
    expect(stocks[0].best_win_rate).toBeCloseTo(0.95, 6);
    expect(stocks[0].best_avg_return).toBeCloseTo(0.9, 6);
  });

  // Postgres orders NaN above every number, so NaN > 0 was a win and one NaN made the filter's average NaN.
  it('leaves an invalid return out of the win rate and the average', async () => {
    await dbTransaction(async tx => {
      for (let i = 0; i < 3; i++) {
        await tx.run(
          `INSERT INTO live_screener_outcomes (appearance_id, symbol, filter_key, appeared_at, entry_price, return_intraday) VALUES (?, 'LSIS1', 'STEADY', ?, 100, 'NaN')`,
          [900 + i, session(i * 10)]);
      }
    });
    const { stocks } = await caller.getLiveScreenerIntradaySignals() as any;
    expect(stocks[0].best_session_count).toBe(20);
    expect(stocks[0].best_win_rate).toBeCloseTo(0.95, 6);
    expect(stocks[0].best_avg_return).toBeCloseTo(0.9, 6);
  });

  // AF-20261222-62: the open page asks every 30 s, and each time re-read the whole outcomes table.
  it('reads the outcomes table once for repeated page refreshes', async () => {
    await caller.getLiveScreenerIntradaySignals();
    const reads = vi.spyOn(dbAsync, 'dbAll');
    const { stocks } = await caller.getLiveScreenerIntradaySignals() as any;
    const sql = reads.mock.calls.map(c => c[0]);
    reads.mockRestore();
    expect(stocks[0].best_filter).toBe('STEADY');
    expect(sql.some(q => q.includes('live_screener_appearances'))).toBe(true);
    expect(sql.filter(q => q.includes('live_screener_outcomes'))).toEqual([]);
  });

  it('leaves out a stored backtest whose return is invalid', async () => {
    await dbTransaction(async tx => {
      await tx.run(`DELETE FROM backtesting_runs WHERE run_name LIKE 'live_screener_%'`);
      for (const [name, ret] of [['live_screener_3d_BAD', 'NaN'], ['live_screener_3d_GOOD', 4]] as const) {
        await tx.run(`INSERT INTO backtesting_runs (run_name, strategy_config_json, total_return_pct, alpha_pct) VALUES (?, '{}', ?, ?)`, [name, ret, ret]);
      }
    });
    const runs = await caller.getLiveScreenerBacktestRuns() as any[];
    expect(runs.map(r => r.run_name)).toEqual(['live_screener_3d_GOOD']);
  });
});
