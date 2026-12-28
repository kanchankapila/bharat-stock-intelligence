import { describe, it, expect, vi, beforeEach } from 'vitest';

/** AF-20261228-09: a price refresh that runs late must not put a vendor quote back over NSE's official bar. Real SQL. */
if (!process.env.VITEST_PG_SCHEMA) {
  throw new Error('officialCloseSurvivesRefresh.test.ts writes fixture rows and refuses to run without VITEST_PG_SCHEMA');
}
const S = process.env.VITEST_PG_SCHEMA;
const bulk = vi.hoisted(() => ({ broken: false }));
vi.mock('../dbBulk', async (real) => {
  const m = await real<typeof import('../dbBulk')>();
  return { ...m, bulkUpsert: (...a: Parameters<typeof m.bulkUpsert>) => (bulk.broken ? Promise.reject(new Error('forced')) : m.bulkUpsert(...a)) };
});
const { dbRun, dbAll } = await import('../dbAsync');
const { persistTodayOHLCVData, _resetCanonicalCacheForTests, _resetPostExitCacheForTests } = await import('../liveStockData');

const today = new Date().toISOString().split('T')[0];
const quote = (symbol: string) => ({ symbol, name: symbol, price: 100, open: 99, high: 101, low: 98, change: 1, changePct: 1, volume: '10K', prevClose: 99 }) as any;

describe('official closes survive a late price refresh', () => {
  beforeEach(async () => {
    _resetCanonicalCacheForTests(); _resetPostExitCacheForTests();
    for (const t of ['nse_universe_history', 'stock_ohlcv', 'nse_stocks']) await dbRun(`DELETE FROM "${S}".${t}`);
    for (const [sym, basis] of [['OFFICIAL', 'nse_bhavcopy_raw'], ['VENDOR', 'split_only']]) {
      await dbRun(`INSERT INTO "${S}".stock_ohlcv (symbol, date, open, high, low, close, volume, adjustment_basis)
                   VALUES ('${sym}', '${today}', 50, 50, 50, 50, 5, '${basis}')`);
    }
  });

  it.each([['the bulk write', false], ['the row-by-row fallback', true]])('%s', async (_name, broken) => {
    bulk.broken = broken;
    await persistTodayOHLCVData([quote('OFFICIAL'), quote('VENDOR'), quote('NEW')]);
    const rows = await dbAll<any>(`SELECT symbol, close FROM "${S}".stock_ohlcv ORDER BY symbol`);
    expect(Object.fromEntries(rows.map(r => [r.symbol, Number(r.close)]))).toEqual({ NEW: 100, OFFICIAL: 50, VENDOR: 100 });
  });
});
