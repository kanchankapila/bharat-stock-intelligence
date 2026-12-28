import { describe, it, expect, beforeEach } from 'vitest';

/** AF-20261228-09: the stock twin of dataQualityIndexCloses.test.ts. Runs the real SQL. */
if (!process.env.VITEST_PG_SCHEMA) {
  throw new Error('dataQualityStockCloses.test.ts writes fixture rows and refuses to run without VITEST_PG_SCHEMA');
}
const S = process.env.VITEST_PG_SCHEMA;
const { dbRun, dbGet } = await import('../dbAsync');
const { DATA_QUALITY_CHECKS } = await import('../dataQualityChecks');

async function run() {
  const check = DATA_QUALITY_CHECKS.find(c => c.id === 'stock-closes-match-exchange')!;
  return check.evaluate(await dbGet(check.sql, check.params ?? []) as Record<string, any> | undefined, new Date());
}
const day = (ago: number) => `(NOW() AT TIME ZONE 'Asia/Kolkata')::date - ${ago}`;
const file = (sym: string, ago: number, px: number, series = 'EQ', vol = 100) => dbRun(
  `INSERT INTO "${S}".nse_universe_history (date, symbol, series, close, volume) VALUES (${day(ago)}, '${sym}', '${series}', ${px}, ${vol})`);
const bar = (sym: string, ago: number, px: number, suspect = 0) => dbRun(
  `INSERT INTO "${S}".stock_ohlcv (symbol, date, close, is_suspect) VALUES ('${sym}', ${day(ago)}, ${px}, ${suspect})`);

describe('stock closes against the exchange file', () => {
  beforeEach(async () => {
    // The migrated tables, emptied: dropping or re-creating them breaks every other file in this schema.
    for (const t of ['nse_universe_history', 'stock_ohlcv', 'ohlcv_adjustment_factors']) await dbRun(`DELETE FROM "${S}".${t}`);
    await file('AAA', 3, 100); await bar('AAA', 3, 100);
  });

  it('pass when they agree, and warn when there is nothing to compare', async () => {
    expect((await run()).status).toBe('pass');
    await dbRun(`DELETE FROM "${S}".stock_ohlcv`);
    expect((await run()).status).toBe('warn');
  });

  it('fail on a price saved before the close', async () => {
    await file('BBB', 2, 200); await bar('BBB', 2, 201);
    const r = await run();
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('BBB');
  });

  it('allow for a split that has happened, but not for one still to come', async () => {
    await file('CCC', 5, 500); await bar('CCC', 5, 100);
    expect((await run()).status).toBe('fail');
    await dbRun(`INSERT INTO "${S}".ohlcv_adjustment_factors VALUES ('CCC', ${day(4)}, 0.2)`);
    await dbRun(`INSERT INTO "${S}".ohlcv_adjustment_factors VALUES ('AAA', ${day(-9)}, 0.5)`);
    expect((await run()).status).toBe('pass');
  });

  it('leave a stock that splits today to tomorrow', async () => {
    await file('FFF', 1, 500); await bar('FFF', 1, 100);
    await dbRun(`INSERT INTO "${S}".ohlcv_adjustment_factors VALUES ('FFF', ${day(0)}, 0.2)`);
    expect((await run()).status).toBe('pass');
  });

  it('ignore quarantined bars, today, and a thin second series of the same stock', async () => {
    await file('DDD', 2, 50); await bar('DDD', 2, 70, 1);
    await file('EEE', 0, 50); await bar('EEE', 0, 70);
    await file('AAA', 3, 140, 'BE', 1);
    expect((await run()).status).toBe('pass');
  });
});
