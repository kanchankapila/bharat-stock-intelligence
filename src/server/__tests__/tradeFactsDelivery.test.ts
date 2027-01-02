import { beforeEach, describe, expect, it } from 'vitest';

/** The delivery note beside the ten: the last session's delivered value against the five sessions before. Runs the real SQL. */
if (!process.env.VITEST_PG_SCHEMA) {
  throw new Error('tradeFactsDelivery.test.ts writes fixture rows and refuses to run without VITEST_PG_SCHEMA');
}
const S = process.env.VITEST_PG_SCHEMA;
const { dbRun } = await import('../dbAsync');
const { fetchDeliveryJumps } = await import('../tradeFacts');

const row = (sym: string, daysAgo: number, qty: number | null, price = 100, series = 'EQ') => dbRun(
  `INSERT INTO "${S}".nse_universe_history (date, symbol, series, deliv_qty, avg_price) VALUES (current_date - ${daysAgo}, '${sym}', '${series}', ${qty}, ${price})`);
const week = async (sym: string, last: number, price = 100, from = 1) => {
  for (let g = from + 1; g <= from + 7; g++) await row(sym, g, 1000);
  await row(sym, from, last, price);
};

describe('fetchDeliveryJumps', () => {
  beforeEach(async () => { await dbRun(`DELETE FROM "${S}".nse_universe_history`); });
  const get = async (s: string) => (await fetchDeliveryJumps([s])).get(s)?.times;

  it('divides the last session by the average of the five before it', async () => {
    await week('UP', 6000);
    expect(await get('UP')).toBeCloseTo(6, 5);
  });

  it('is not fooled by a split, which multiplies the shares and divides the price', async () => {
    await week('SPLIT', 10000, 10);
    expect(await get('SPLIT')).toBeCloseTo(1, 5);
  });

  it('says nothing when the newest row is older than the market, too few sessions are stored, or the series changed', async () => {
    await week('MARKET', 1000);
    await week('OLD', 6000, 100, 2);
    for (const g of [5, 4, 3, 2]) await row('SHORT', g, 1000);
    await row('SHORT', 1, 6000);
    for (let g = 2; g <= 8; g++) await row('MOVED', g, 1000);
    await row('MOVED', 1, 6000, 100, 'BE');
    for (const s of ['OLD', 'SHORT', 'MOVED']) expect(await get(s)).toBeUndefined();
  });

  it('says nothing when a delivery figure is missing', async () => {
    await week('GAP', 6000);
    await dbRun(`UPDATE "${S}".nse_universe_history SET deliv_qty = NULL WHERE symbol = 'GAP' AND date = current_date - 3`);
    expect(await get('GAP')).toBeUndefined();
  });
});
