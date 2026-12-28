import { describe, it, expect, beforeEach } from 'vitest';

/** AF-20261211-07: stop exits at prices the exchange never traded stayed in the graded history. Runs the real SQL. */
if (!process.env.VITEST_PG_SCHEMA) {
  throw new Error('dataQualityGradedExits.test.ts writes fixture rows and refuses to run without VITEST_PG_SCHEMA');
}
const S = process.env.VITEST_PG_SCHEMA;
const { dbRun, dbGet } = await import('../dbAsync');
const { DATA_QUALITY_CHECKS } = await import('../dataQualityChecks');

async function run() {
  const check = DATA_QUALITY_CHECKS.find(c => c.id === 'graded-exits-inside-day-range')!;
  return check.evaluate(await dbGet(check.sql, check.params ?? []) as Record<string, any> | undefined, new Date());
}
const day = (ago: number) => `((NOW() AT TIME ZONE 'Asia/Kolkata')::date - ${ago})`;
const exchange = (sym: string, ago: number, low: number, high: number) => dbRun(
  `INSERT INTO "${S}".nse_universe_history (date, symbol, series, low, high) VALUES (${day(ago)}, '${sym}', 'EQ', ${low}, ${high})`);
let id = 0;
const grade = (sym: string, ago: number, exit: number, ret: number | null = -3) => dbRun(
  `INSERT INTO "${S}".unified_signal_outcomes (unified_signal_id, symbol, signal_date, signal_source, horizon_days, entry_price, entry_time, check_date, exit_price, return_pct, outcome)
   VALUES (${++id}, '${sym}', ${day(ago + 1)}, 'technical', 5, 100, NOW(), ${day(ago)}, ${exit}, ${ret}, 'LOSS')`);

describe('graded exits against the exchange range', () => {
  beforeEach(async () => {
    for (const t of ['nse_universe_history', 'unified_signal_outcomes', 'ohlcv_adjustment_factors']) await dbRun(`DELETE FROM "${S}".${t}`);
    await exchange('AAA', 6, 95, 105); await grade('AAA', 6, 100);
  });

  it('pass inside the range, one paisa outside it included, and warn with nothing to compare', async () => {
    await exchange('PAISA', 6, 1.14, 1.25); await grade('PAISA', 6, 1.13);
    expect((await run()).status).toBe('pass');
    await dbRun(`DELETE FROM "${S}".unified_signal_outcomes`);
    expect((await run()).status).toBe('warn');
  });

  it('fail on a price the exchange never traded (UMIYA-MRO: stopped out at 10 on a day it traded 88 to 92)', async () => {
    await exchange('UMIYA-MRO', 7, 88.21, 91.78); await grade('UMIYA-MRO', 7, 10, -89);
    const r = await run();
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('UMIYA-MRO');
  });

  it('leave alone the newest days, ungraded rows, and prices re-based by a later split', async () => {
    await exchange('NEW', 2, 95, 105); await grade('NEW', 2, 50);
    await exchange('NOGRADE', 6, 95, 105); await grade('NOGRADE', 6, 50, null);
    await exchange('SPLIT', 6, 95, 105); await grade('SPLIT', 6, 20);
    await dbRun(`INSERT INTO "${S}".ohlcv_adjustment_factors VALUES ('SPLIT', ${day(5)}, 0.2)`);
    expect((await run()).status).toBe('pass');
  });
});
