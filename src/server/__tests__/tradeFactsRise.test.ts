import { beforeEach, describe, expect, it } from 'vitest';

/** The Buy caution: a day's rise against the average liquid stock, and whether results explain it. Runs the real SQL. */
if (!process.env.VITEST_PG_SCHEMA) {
  throw new Error('tradeFactsRise.test.ts writes fixture rows and refuses to run without VITEST_PG_SCHEMA');
}
const S = process.env.VITEST_PG_SCHEMA;
const { dbRun } = await import('../dbAsync');
const { fetchRiseFacts } = await import('../tradeFacts');

// 30 sessions on consecutive days ending yesterday. Every stock is flat at 100 until the last close.
const turnover = (sym: string, lacs: number) => dbRun(
  `INSERT INTO "${S}".nse_universe_history (date, symbol, series, turnover_lacs)
   SELECT current_date - g, '${sym}', 'EQ', ${lacs} FROM generate_series(1, 30) g`);
const bars = (sym: string, last: number) => dbRun(
  `INSERT INTO "${S}".stock_ohlcv (symbol, date, open, high, low, close, volume)
   SELECT '${sym}', current_date - g, 100, 100, 100, CASE WHEN g = 1 THEN ${last} ELSE 100 END, 1000 FROM generate_series(1, 10) g`);
const filed = (sym: string, daysAgo: number, time = '12:00', period = '2026-09-30') => dbRun(
  `INSERT INTO "${S}".nse_results_filings (symbol, period_end, period, consolidated, broadcast_ts)
   VALUES ('${sym}', '${period}', 'Quarterly', 'Standalone', ((current_date - ${daysAgo}) + time '${time}') AT TIME ZONE 'Asia/Kolkata')`);

describe('fetchRiseFacts', () => {
  beforeEach(async () => {
    for (const t of ['nse_universe_history', 'stock_ohlcv', 'nse_results_filings']) await dbRun(`DELETE FROM "${S}".${t}`);
    for (const [s, last] of [['UP', 106], ['FLATA', 100], ['FLATB', 100], ['FLATC', 98]] as const) { await turnover(s, 2000); await bars(s, last); }
    await turnover('SMALL', 100); await bars('SMALL', 130);
    await filed('FEED', 1);
  });
  const get = async (s: string) => (await fetchRiseFacts([s])).get(s);

  it('compares the stock with the average liquid stock, leaving thinly traded names out of the average', async () => {
    await filed('UP', 60);
    const f = (await get('UP'))!;
    expect(f.stockPct).toBeCloseTo(6, 5);
    expect(f.marketPct).toBeCloseTo(1, 5);
    expect(f).toMatchObject({ liquid: true, recentResults: false });
    expect((await get('SMALL'))!.liquid).toBe(false);
  });

  it('counts 20 sessions back, and a filing after 15:30 belongs to the next session', async () => {
    // The last session is 1 day ago, so 21 days ago is 20 sessions before it.
    await filed('UP', 21);
    expect((await get('UP'))!.recentResults).toBe(true);
    await dbRun(`DELETE FROM "${S}".nse_results_filings WHERE symbol = 'UP'`);
    await filed('UP', 22);
    expect((await get('UP'))!.recentResults).toBe(false);
    await dbRun(`DELETE FROM "${S}".nse_results_filings WHERE symbol = 'UP'`);
    await filed('UP', 22, '15:30');
    expect((await get('UP'))!.recentResults).toBe(true);
  });

  it('does not take a later re-filing of an old quarter for new results', async () => {
    await filed('UP', 60);
    await dbRun(`INSERT INTO "${S}".nse_results_filings (symbol, period_end, period, consolidated, broadcast_ts) VALUES ('UP', '2026-09-30', 'Quarterly', 'Consolidated', now() - interval '3 days')`);
    expect((await get('UP'))!.recentResults).toBe(false);
  });

  it('says unknown, not "no results", without a filing on record or when the filings stopped arriving', async () => {
    expect((await get('UP'))!.recentResults).toBeNull();
    await filed('UP', 60);
    await dbRun(`DELETE FROM "${S}".nse_results_filings WHERE symbol = 'FEED'`);
    expect((await get('UP'))!.recentResults).toBeNull();
  });

  it('ignores a session only a few stocks have a bar for, and a move too large to be a day of trading', async () => {
    await filed('UP', 60);
    await dbRun(`INSERT INTO "${S}".stock_ohlcv (symbol, date, open, high, low, close, volume) VALUES ('UP', current_date, 106, 130, 106, 130, 1)`);
    expect((await get('UP'))!.stockPct).toBeCloseTo(6, 5);
    await dbRun(`UPDATE "${S}".stock_ohlcv SET close = 200 WHERE symbol = 'UP' AND date = current_date - 1`);
    expect(await get('UP')).toBeUndefined();
  });
});
