import { describe, it, expect, beforeEach } from 'vitest';

/** AF-20261228-09: the stock twin of dataQualityIndexCloses.test.ts. Runs the real SQL. */
if (!process.env.VITEST_PG_SCHEMA) {
  throw new Error('dataQualityStockCloses.test.ts writes fixture rows and refuses to run without VITEST_PG_SCHEMA');
}
const S = process.env.VITEST_PG_SCHEMA;
const { dbRun, dbGet } = await import('../dbAsync');
const { DATA_QUALITY_CHECKS } = await import('../dataQualityChecks');

async function run(id = 'stock-closes-match-exchange') {
  const check = DATA_QUALITY_CHECKS.find(c => c.id === id)!;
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
    for (const t of ['nse_universe_history', 'stock_ohlcv', 'ohlcv_adjustment_factors', 'nse_symbol_isin']) await dbRun(`DELETE FROM "${S}".${t}`);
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

  it('find an old stretch on the wrong scale, which the 30-day check cannot see', async () => {
    const all = () => run('stock-closes-match-exchange-history');
    // two past splits and one to come: before both the scale is 0.1, between them 0.5
    for (const [ago, k] of [[300, 0.5], [200, 0.2], [-9, 0.5]]) await dbRun(`INSERT INTO "${S}".ohlcv_adjustment_factors VALUES ('GGG', ${day(ago)}, ${k})`);
    for (const [ago, px] of [[310, 10], [300, 20], [210, 20], [200, 100]]) { await file('GGG', ago, 100); await bar('GGG', ago, px); }
    await file('GGG', 200, 140, 'BE', 1);
    await file('AAA', 400, 100); await bar('AAA', 400, 130, 1);
    expect((await all()).status).toBe('pass');
    await file('HHH', 400, 100); await bar('HHH', 400, 109);
    expect((await run()).status).toBe('pass');
    const r = await all();
    expect(r.status).toBe('warn');
    expect(r.detail).toContain('HHH 1');
    expect(r.detail).not.toContain('GGG');
  });

  describe('after a change of symbol (AF-20261229-08)', () => {
    const all = () => run('stock-closes-match-exchange-history');
    const isin = (sym: string, id: string, from: number, to: number) => dbRun(
      `INSERT INTO "${S}".nse_symbol_isin (symbol, isin, series, first_seen, last_seen) VALUES ('${sym}', '${id}', 'EQ', ${day(from)}, ${day(to)})`);

    it('compares the older bars with the row NSE filed under the earlier symbol, over two changes', async () => {
      await isin('OLDA', 'INE1', 500, 401); await isin('OLDB', 'INE1', 400, 300);
      await isin('OLDB', 'INE2', 299, 201); await isin('NEWC', 'INE2', 200, 1);
      await file('OLDA', 450, 100); await file('OLDB', 350, 100); await file('NEWC', 100, 100);
      for (const ago of [450, 350, 100]) await bar('NEWC', ago, 100);
      expect((await all()).status).toBe('pass');
      await dbRun(`UPDATE "${S}".stock_ohlcv SET close = 98 WHERE symbol = 'NEWC' AND date <= ${day(350)}`);
      const r = await all();
      expect(r.status).toBe('warn');
      expect(r.detail).toContain('NEWC 2');
    });

    it('leaves out the rows of a new company that took over the old symbol', async () => {
      await isin('REUSED', 'INE1', 500, 300); await isin('NEWC', 'INE1', 100, 1); await isin('REUSED', 'INE9', 250, 1);
      await file('REUSED', 350, 100); await bar('NEWC', 350, 100);
      await file('REUSED', 200, 7); await bar('NEWC', 200, 100);
      await file('NEWC', 50, 100); await bar('NEWC', 50, 100);
      expect((await all()).status).toBe('pass');
    });

    it('warns about a stock whose older bars have nothing to be compared with', async () => {
      await file('RELISTED', 50, 100); await bar('RELISTED', 50, 100);
      for (let ago = 100; ago < 119; ago++) await dbRun(`INSERT INTO "${S}".stock_ohlcv (symbol, date, close, volume, is_suspect) VALUES ('RELISTED', ${day(ago)}, 5, 10, 0)`);
      expect((await all()).status).toBe('pass');
      await dbRun(`INSERT INTO "${S}".stock_ohlcv (symbol, date, close, volume, is_suspect) VALUES ('RELISTED', ${day(119)}, 5, 10, 0)`);
      const r = await all();
      expect(r.status).toBe('warn');
      expect(r.detail).toContain('RELISTED');
    });
  });
});
