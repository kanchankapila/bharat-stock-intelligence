import { describe, it, expect, beforeEach } from 'vitest';

if (!process.env.VITEST_PG_SCHEMA) {
  throw new Error('stockMappingRetiredIds.test.ts writes fixture rows and refuses to run without VITEST_PG_SCHEMA');
}
const SCHEMA = process.env.VITEST_PG_SCHEMA;
const { dbAll, dbRun } = await import('../dbAsync');
const { copyRetiredTrendlyneIds } = await import('../../../scripts/syncAllStockMappings');

const add = (symbol: string, isin: string | null, status: string, tlid: string | null = null, tlname: string | null = null) =>
  dbRun(`INSERT INTO "${SCHEMA}".nse_stocks (symbol, name, isin, status, tlid, tlname) VALUES (?, ?, ?, ?, ?, ?)`,
    [symbol, symbol, isin, status, tlid, tlname]);

// AF-20270102-22: a renamed stock arrived with no Trendlyne id although the retired row of the same ISIN had it.
describe('copyRetiredTrendlyneIds', () => {
  beforeEach(async () => { await dbRun(`DELETE FROM "${SCHEMA}".nse_stocks WHERE symbol LIKE 'ZZ%'`); });

  const ids = async () => Object.fromEntries((await dbAll<{ symbol: string; tlid: string | null; tlname: string | null }>(
    `SELECT symbol, tlid, tlname FROM "${SCHEMA}".nse_stocks WHERE symbol LIKE 'ZZ%'`)).map((r) => [r.symbol, [r.tlid, r.tlname]]));

  it('fills the current row from the retired row with the same ISIN, once', async () => {
    await add('ZZOLD', 'INE000Z01011', 'RENAMED', '11', 'zz-ltd');
    await add('ZZNEW', 'INE000Z01011', 'ACTIVE');
    expect(await copyRetiredTrendlyneIds()).toBe(1);
    expect((await ids()).ZZNEW).toEqual(['11', 'zz-ltd']);
    expect(await copyRetiredTrendlyneIds()).toBe(0);
  });

  it('never overwrites, never crosses ISINs, and skips an ambiguous match', async () => {
    await add('ZZHASOLD', 'INE000Z01029', 'RENAMED', '21', 'old');
    await add('ZZHAS', 'INE000Z01029', 'ACTIVE', '22', 'own');
    await add('ZZOTHEROLD', 'INE000Z01037', 'RENAMED', '31', 'other');
    await add('ZZOTHER', 'INE000Z01045', 'ACTIVE');
    await add('ZZTWOA', 'INE000Z01052', 'RENAMED', '41', 'a');
    await add('ZZTWOB', 'INE000Z01052', 'DELISTED', '42', 'b');
    await add('ZZTWO', 'INE000Z01052', 'ACTIVE');
    await add('ZZPAIROLD', 'INE000Z01060', 'RENAMED', '51', 'pair');
    await add('ZZPAIRA', 'INE000Z01060', 'ACTIVE');
    await add('ZZPAIRB', 'INE000Z01060', 'ACTIVE');
    await add('ZZBLANKOLD', '', 'RENAMED', '61', 'blank');
    await add('ZZBLANK', '', 'ACTIVE');
    expect(await copyRetiredTrendlyneIds()).toBe(0);
    const got = await ids();
    expect(got.ZZHAS).toEqual(['22', 'own']);
    for (const s of ['ZZOTHER', 'ZZTWO', 'ZZPAIRA', 'ZZPAIRB', 'ZZBLANK']) expect(got[s]).toEqual([null, null]);
  });
});
