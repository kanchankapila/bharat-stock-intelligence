import { describe, it, expect, beforeEach } from 'vitest';

/** AF-20261228-07, -08: wrong index closes stood for years because no check compared two sources. Runs the real SQL. */
if (!process.env.VITEST_PG_SCHEMA) {
  throw new Error('dataQualityIndexCloses.test.ts writes fixture rows and refuses to run without VITEST_PG_SCHEMA');
}
const SCHEMA = process.env.VITEST_PG_SCHEMA;
const { dbRun, dbGet } = await import('../dbAsync');
const { DATA_QUALITY_CHECKS } = await import('../dataQualityChecks');

async function run(id: string) {
  const check = DATA_QUALITY_CHECKS.find(c => c.id === id)!;
  const row = await dbGet(check.sql, check.params ?? []);
  return check.evaluate(row as Record<string, any> | undefined, new Date());
}

const good = [100, 101, 102, 103, 104, 105, 106, 107];

async function seed(index: number[], bars: number[]) {
  const day = (i: number) => `DATE '2026-01-05' + ${i}`;
  await dbRun(`INSERT INTO "${SCHEMA}".marketsmojo_index_history (index_id, name, date, price, fetched_at)
               VALUES ${index.map((p, i) => `(145, 'NIFTYIT', ${day(i)}, ${p}, current_date)`).join(', ')}`);
  await dbRun(`INSERT INTO "${SCHEMA}".stock_ohlcv (symbol, date, open, high, low, close, volume, is_suspect)
               VALUES ${bars.map((p, i) => `('NIFTYIT', ${day(i)}, ${p}, ${p}, ${p}, ${p}, 0, 0)`).join(', ')}`);
}

describe('index closes', () => {
  beforeEach(async () => {
    await dbRun(`CREATE TABLE IF NOT EXISTS "${SCHEMA}".marketsmojo_index_history (
      index_id INTEGER NOT NULL, name TEXT NOT NULL, date DATE NOT NULL, price DOUBLE PRECISION, fetched_at DATE, PRIMARY KEY (index_id, date))`);
    await dbRun(`CREATE TABLE IF NOT EXISTS "${SCHEMA}".stock_ohlcv (
      symbol TEXT NOT NULL, date DATE NOT NULL, open DOUBLE PRECISION, high DOUBLE PRECISION, low DOUBLE PRECISION,
      close DOUBLE PRECISION, volume BIGINT, is_suspect SMALLINT DEFAULT 0, suspect_reason TEXT, PRIMARY KEY (symbol, date))`);
    await dbRun(`DELETE FROM "${SCHEMA}".marketsmojo_index_history`);
    await dbRun(`DELETE FROM "${SCHEMA}".stock_ohlcv WHERE symbol = 'NIFTYIT'`);
  });

  it('pass when both sources hold the same prices', async () => {
    await seed(good, good);
    expect((await run('index-closes-two-sources-agree')).status).toBe('pass');
    expect((await run('index-closes-are-prices')).status).toBe('pass');
  });

  it('fail on a bar saved before the close, 0.5% away from the other source', async () => {
    await seed(good, good.map((p, i) => (i === 3 ? p * 1.005 : p)));
    const r = await run('index-closes-two-sources-agree');
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('NIFTYIT 2026-01-08');
  });

  it('fail on traded value stored as a price', async () => {
    await seed(good.map((p, i) => (i === 3 ? 41747742.72 : p)), good);
    expect((await run('index-closes-are-prices')).status).toBe('fail');
  });

  it('fail on a frozen series but not on one repeated close', async () => {
    await seed([100, 101, 101, 102, 103, 104, 105, 106], good);
    expect((await run('index-closes-are-prices')).status).toBe('pass');
    await dbRun(`UPDATE "${SCHEMA}".marketsmojo_index_history SET price = 100`);
    expect((await run('index-closes-are-prices')).status).toBe('fail');
  });

  it('warn, not pass, when there is nothing to compare', async () => {
    expect((await run('index-closes-two-sources-agree')).status).toBe('warn');
  });
});
