import { afterAll, beforeEach, expect, it, vi } from 'vitest';

/** AF-20270102-30: the stored direction of a list must reach the page, and a wrong stored name must be corrected. */
if (!process.env.VITEST_PG_SCHEMA) {
  throw new Error('screenerStoredLabel.test.ts writes fixture rows and refuses to run without VITEST_PG_SCHEMA');
}

const LIST = '362';
const vendor = vi.hoisted(() => ({ name: undefined as string | undefined }));
vi.mock('../lib/async', async (orig) => ({ ...(await orig<object>()), delay: async () => {} }));
vi.mock('../mcApiService', () => ({
  mcFetchJson: async (url: string) => (url.endsWith(`scanId=${LIST}`)
    ? { success: 1, data: { list: { scannerName: vendor.name, scannerDetails: [] } } }
    : { success: 0 }),
}));

const { dbAll, dbRun } = await import('../dbAsync');
const { findEtMarketstatsScreenersByStock } = await import('../etMarketstatsSync');
const { syncMoneyControlScreeners } = await import('../moneycontrolScreener');

const wipe = async () => {
  await dbRun(`DELETE FROM screener_master WHERE scan_id IN (?, 'tst-et')`, [LIST]);
  await dbRun(`DELETE FROM moneycontrol_screeners WHERE scan_id = ?`, [LIST]);
  await dbRun(`DELETE FROM et_marketstats_screener_stocks WHERE screener_key = 'tst-et'`);
  await dbRun(`DELETE FROM et_marketstats_screeners WHERE screener_key = 'tst-et'`);
};
beforeEach(wipe);
afterAll(wipe);

it('returns the stored direction of an ET Marketstats list, and neutral when none is stored', async () => {
  await dbRun(`INSERT INTO et_marketstats_screeners (screener_key, label, endpoint) VALUES ('tst-et', 'RoE', 'e')`);
  await dbRun(`INSERT INTO et_marketstats_screener_stocks (screener_key, symbol) VALUES ('tst-et', 'TSTA')`);
  expect((await findEtMarketstatsScreenersByStock('TSTA')).map(s => s.sentiment)).toEqual(['neutral']);
  // Another provider's list with the same id must not lend its direction.
  await dbRun(`INSERT INTO screener_master (scan_id, source, name, inferred_sentiment) VALUES ('tst-et', 'ETnow', 'x', 'bearish')`);
  await dbRun(`INSERT INTO screener_master (scan_id, source, name, inferred_sentiment) VALUES ('tst-et', 'et_marketstats', 'RoE', 'bullish')`);
  expect((await findEtMarketstatsScreenersByStock('TSTA')).map(s => s.sentiment)).toEqual(['bullish']);
});

const stored = async () => (await dbAll<{ source: string; name: string; subcategory: string | null }>(
  `SELECT source, name, subcategory FROM screener_master WHERE scan_id = ? ORDER BY source`, [LIST]));

it.each([
  ['a changed name is corrected and re-classified', 'Cash Kings', 'Cash Kings', null],
  ['the same name keeps its classification', 'oversold - RSI below 30 ', 'Oversold - RSI below 30', 'kept'],
  ['a missing name changes nothing', undefined, 'Oversold - RSI below 30', 'kept'],
])('MoneyControl sync: %s', async (_case, sent, name, subcategory) => {
  for (const source of ['MoneyControl', 'ETnow']) {
    await dbRun(`INSERT INTO screener_master (scan_id, source, name, subcategory) VALUES (?, ?, 'Oversold - RSI below 30', 'kept')`, [LIST, source]);
  }
  vendor.name = sent;
  await syncMoneyControlScreeners();
  expect(await stored()).toEqual([
    { source: 'ETnow', name: 'Oversold - RSI below 30', subcategory: 'kept' },
    { source: 'MoneyControl', name, subcategory },
  ]);
});
