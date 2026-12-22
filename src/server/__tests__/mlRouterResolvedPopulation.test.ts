import { describe, it, expect, beforeEach } from 'vitest';

const { dbTransaction } = await import('../dbAsync');
const { createCallerFactory } = await import('../trpc');
const { appRouter } = await import('../router');

const caller = createCallerFactory(appRouter)({} as any);

// AF-20261001-38: both recommendation_log readers filtered `outcome IS NOT NULL`, and 'PENDING'
// is not NULL -- live 2026-10-01, 11,268 of 64,914 such rows (17%) were ungraded, plus 868
// expiry-fabricated flat NEUTRALs with no exit price, all counted as closed trades. The report
// card additionally hardcoded `15 AS horizon_days` over a signal_outcomes population pooling
// h1+h5+h15, labelling a mostly-h1 number as h15.
describe('ml.router resolved populations exclude PENDING and fabricated labels', () => {
  beforeEach(async () => {
    if (!process.env.VITEST_PG_SCHEMA?.startsWith('vitest_')) {
      throw new Error('Resolved-population fixtures require a private Vitest schema');
    }
    await dbTransaction(async tx => {
      await tx.run(`DELETE FROM recommendation_log WHERE symbol LIKE 'MLRT%'`);
      await tx.run(`DELETE FROM signal_outcomes WHERE symbol LIKE 'MLRT%'`);
    });
  });

  const recs = (rows: [string, string, number | null, number | null][]) =>
    dbTransaction(async tx => tx.run(`INSERT INTO recommendation_log
      (symbol, rec_type, signal_date, generated_at, entry_price, outcome, actual_return_pct,
       actual_exit_price, status, source, horizon_days)
      VALUES ${rows.map(() => "(?, 'BUY', '2020-01-01', CURRENT_TIMESTAMP, 100, ?, ?, ?, 'RESOLVED', 'scoring_engine', 15)").join(',')}`,
      rows.flat()));

  it('getSignalQualityReport counts only graded recommendations', async () => {
    await recs([
      ['MLRT1', 'WIN', 4, 104],
      ['MLRT2', 'PENDING', null, null],
      ['MLRT3', 'NEUTRAL', 0, null],      // expiry-fabricated flat label
    ]);
    const res = await caller.getSignalQualityReport({ horizonDays: 15 }) as any;
    expect(Number(res.recommendationStats.total)).toBe(1);
    expect(Number(res.recommendationStats.wins)).toBe(1);
  });

  it('getSignalReportCard reports each horizon under its own label', async () => {
    await recs([['MLRT4', 'WIN', 4, 104], ['MLRT5', 'PENDING', null, null]]);
    // Horizons no sibling test writes (they use 1/5/15): this file shares one throwaway schema
    // with every other unit test, so a count scoped to a horizon someone else populates is a
    // flake, not an assertion.
    await dbTransaction(async tx => {
      await tx.run(`INSERT INTO signal_outcomes
        (symbol, signal_date, horizon_days, entry_price, exit_price, outcome, return_pct,
         signal_source, label_definition)
        VALUES ('MLRT21H', '2020-01-01', 21, 100, 104, 'LOSS', 4, 'technical', 'path_barrier'),
               ('MLRT63H', '2020-01-01', 63, 100, 104, 'WIN', 4, 'technical', 'path_barrier')`);
      await tx.run(`INSERT INTO signal_outcomes
      (symbol, signal_date, horizon_days, entry_price, outcome, return_pct, signal_source, label_definition)
      VALUES ('MLRTP', '2020-01-01', 126, 100, 'PENDING', NULL, 'technical', 'path_barrier')`);
    });

    const res = await caller.getSignalReportCard({ horizonDays: 15 }) as any;
    const rows: any[] = res.outcomeSummary ?? [];
    const tech = rows.filter(r => r.signal_source === 'TECHNICAL');
    const horizons = tech.map(r => Number(r.horizon_days));
    // one row per horizon (the bug stamped a single hardcoded 15 on the pooled population)
    expect(new Set(horizons).size).toBe(horizons.length);
    expect(horizons).toContain(21);
    expect(horizons).toContain(63);
    expect(horizons).not.toContain(126);          // PENDING is not a closed trade
    for (const r of tech.filter(x => [21, 63].includes(Number(x.horizon_days)))) {
      expect(Number(r.total_outcomes)).toBe(1);
    }
    const recRow = rows.find(r => r.signal_source === 'RECOMMENDATION');
    expect(Number(recRow.total_outcomes)).toBe(1);
  });

  // AF-20261222-14: the table keeps a row per most-common regime, so a group whose regime shifted has an old
  // row beside the new one, and the readers rank by win rate.
  it('strategy performance readers return only the newest run', async () => {
    await dbTransaction(async tx => {
      await tx.run(`DELETE FROM strategy_performance`);
      const row = async (name: string, seg: string, regime: string, wr: number, at: string) => { for (const h of [5, 15]) await tx.run(
        `INSERT INTO strategy_performance (perf_key, strategy_name, segment, segment_value, horizon_days, market_regime,
           total_signals, win_rate, last_computed) VALUES (?, ?, ?, ?, ?, ?, 100, ?, ?)`,
        [`${name}|${regime}|${h}`, name, seg, name, h, regime, wr, at]); };
      await row('MLRT_SIG', 'signal_type', 'BEAR', 0.9, '2026-05-23T12:00:00Z');
      await row('MLRT_SIG', 'signal_type', 'BULL', 0.1, '2026-12-21T12:00:00Z');
      await row('BULL', 'nifty_regime', 'BULL', 0.2, '2026-12-21T12:00:00Z');
    });
    const wr = (rows: any[]) => rows.filter(r => (r.strategy_name ?? r.signal_type) === 'MLRT_SIG').map(r => Number(r.win_rate));
    const dash = await caller.getPerformanceDashboard() as any;
    expect(wr(dash.topSignals)).toEqual([0.1]);
    expect(dash.byRegime.map((r: any) => [r.market_regime, Number(r.avg_win_rate)])).toEqual([['BULL', 0.2]]);
    expect(wr(await caller.getStrategyPerformance({ horizonDays: 15 }) as any)).toEqual([0.1]);
    expect(wr((await caller.getSignalQualityReport({ horizonDays: 15 }) as any).bySignalType)).toEqual([0.1]);
    // Horizon 5: this result is cached per horizon and the test above already read 15.
    expect(wr((await caller.getSignalReportCard({ horizonDays: 5 }) as any).strategyPerformance)).toEqual([0.1]);
  });
});
