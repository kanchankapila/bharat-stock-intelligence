import { describe, it, expect, beforeEach } from 'vitest';

/**
 * AF-20261113-28: every split/bonus NSE declared in the last 90 days must be in our factor table at NSE's ratio, and the
 * stored prices must actually carry it. Runs the check's real SQL against the vitest throwaway schema.
 */
if (!process.env.VITEST_PG_SCHEMA) {
  throw new Error('dataQualityNseDeclaredRatio.test.ts writes fixture rows and refuses to run without VITEST_PG_SCHEMA');
}
const SCHEMA = process.env.VITEST_PG_SCHEMA;
const { dbRun, dbGet } = await import('../dbAsync');
const { DATA_QUALITY_CHECKS } = await import('../dataQualityChecks');

const ID = 'ohlcv-nse-declared-ratio';
async function run() {
  const check = DATA_QUALITY_CHECKS.find(c => c.id === ID);
  expect(check, `check ${ID} is registered`).toBeDefined();
  const row = await dbGet(check!.sql, check!.params ?? []);
  return check!.evaluate(row as Record<string, any> | undefined, new Date());
}

/** 30 sessions ending yesterday. Raw price is 100 before the ex-date and 100*trueFactor from it; `stored` maps days-ago to the stored/raw ratio. */
async function seed(symbol: string, exDaysAgo: number, trueFactor: number, stored: (daysAgo: number) => number) {
  for (let g = 1; g <= 30; g++) {
    const raw = g > exDaysAgo ? 100 : 100 * trueFactor;
    await dbRun(`INSERT INTO "${SCHEMA}".nse_universe_history (symbol, date, series, close, volume) VALUES (?, CURRENT_DATE - ?::int, 'EQ', ?, 1000)`, [symbol, g, raw]);
    await dbRun(`INSERT INTO "${SCHEMA}".stock_ohlcv (symbol, date, open, high, low, close, volume, is_suspect)
                 VALUES (?, CURRENT_DATE - ?::int, ?, ?, ?, ?, 1000, 0)`, [symbol, g, ...Array(4).fill(raw * stored(g))]);
  }
}
async function declare(symbol: string, exDaysAgo: number, type: string, nseRatio: number | null, seenDaysAgo = 0) {
  await dbRun(`INSERT INTO "${SCHEMA}".corporate_actions (symbol, ex_date, action_type, nse_ratio, source, ingested_at)
               VALUES (?, CURRENT_DATE - ?::int, ?, ?, 'NSE_BULK', (now() - make_interval(days => ?::int))::text)`, [symbol, exDaysAgo, type, nseRatio, seenDaysAgo]);
}
async function factor(symbol: string, exDaysAgo: number, f: number) {
  await dbRun(`INSERT INTO "${SCHEMA}".ohlcv_adjustment_factors (symbol, ex_date, factor) VALUES (?, CURRENT_DATE - ?::int, ?)`, [symbol, exDaysAgo, f]);
}
const adjusted = (ex: number, f: number) => (g: number) => (g > ex ? f : 1);

describe('ohlcv-nse-declared-ratio (our adjustments against NSE, read-only)', () => {
  beforeEach(async () => {
    for (const t of ['stock_ohlcv', 'nse_universe_history', 'ohlcv_adjustment_factors', 'corporate_actions']) await dbRun(`DELETE FROM "${SCHEMA}".${t}`);
  });

  it('a correctly adjusted bonus passes', async () => {
    await seed('GOOD', 5, 0.5, adjusted(5, 0.5)); await declare('GOOD', 5, 'BONUS', 2); await factor('GOOD', 5, 0.5);
    const r = await run();
    expect(r.status).toBe('pass');
    expect(r.detail).toContain('1 ');
  });

  it('prices never adjusted fail and name the stock', async () => {
    await seed('RAWCO', 5, 0.8, () => 1); await declare('RAWCO', 5, 'BONUS', 1.25); await factor('RAWCO', 5, 0.8);
    const r = await run();
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('RAWCO');
  });

  it('prices adjusted twice fail', async () => {
    await seed('TWICE', 5, 0.5, adjusted(5, 0.25)); await declare('TWICE', 5, 'BONUS', 2); await factor('TWICE', 5, 0.5);
    expect((await run()).status).toBe('fail');
  });

  it('a history adjusted only next to the ex-date fails', async () => {
    await seed('PARTCO', 5, 0.5, g => (g > 5 && g <= 12 ? 0.5 : 1)); await declare('PARTCO', 5, 'BONUS', 2); await factor('PARTCO', 5, 0.5);
    expect((await run()).status).toBe('fail');
  });

  it('a factor that differs from NSE, or is missing, fails', async () => {
    await seed('WRONGF', 5, 0.5, adjusted(5, 0.5)); await declare('WRONGF', 5, 'BONUS', 2); await factor('WRONGF', 5, 0.4);
    expect((await run()).status).toBe('fail');
    await dbRun(`DELETE FROM "${SCHEMA}".ohlcv_adjustment_factors`);
    expect((await run()).status).toBe('fail');
  });

  it('a split and a bonus on one day are multiplied', async () => {
    await seed('BOSCHLTD', 5, 0.05, adjusted(5, 0.05));
    await declare('BOSCHLTD', 5, 'BONUS', 4); await declare('BOSCHLTD', 5, 'SPLIT', 5); await factor('BOSCHLTD', 5, 0.05);
    expect((await run()).status).toBe('pass');
  });

  it('two actions on different days are judged separately', async () => {
    await seed('TWODAYS', 5, 0.5, g => (g > 5 ? 0.5 : 1)); // stored 50 throughout: raw 200, then 100, then 50
    await dbRun(`UPDATE "${SCHEMA}".nse_universe_history SET close = 200 WHERE symbol = 'TWODAYS' AND date < CURRENT_DATE - 15`);
    await declare('TWODAYS', 5, 'BONUS', 2); await factor('TWODAYS', 5, 0.5);
    await declare('TWODAYS', 15, 'SPLIT', 2); await factor('TWODAYS', 15, 0.5);
    expect((await run()).status).toBe('pass');
  });

  it('an ex-date on the newest session only warns: the repair runs that evening', async () => {
    await seed('TODAYCO', 1, 0.5, () => 1); await declare('TODAYCO', 1, 'BONUS', 2);
    expect((await run()).status).toBe('warn');
  });

  it('a ratio we could not read warns and names the stock', async () => {
    await seed('GOOD', 5, 0.5, adjusted(5, 0.5)); await declare('GOOD', 5, 'BONUS', 2); await factor('GOOD', 5, 0.5);
    await declare('ODDCO', 5, 'BONUS', null);
    const r = await run();
    expect(r.status).toBe('warn');
    expect(r.detail).toContain('ODDCO');
  });

  it('an entry NSE no longer lists on that date is not judged', async () => {
    await seed('GOOD', 5, 0.5, adjusted(5, 0.5)); await declare('GOOD', 5, 'BONUS', 2); await factor('GOOD', 5, 0.5);
    await seed('MOVED', 5, 1, () => 1); await declare('MOVED', 5, 'BONUS', 2, 3);
    expect((await run()).status).toBe('pass');
  });

  it('no NSE data, or data not refreshed for a week, warns and never passes', async () => {
    expect((await run()).status).toBe('warn');
    await seed('GOOD', 5, 0.5, adjusted(5, 0.5)); await declare('GOOD', 5, 'BONUS', 2, 7); await factor('GOOD', 5, 0.5);
    expect((await run()).status).toBe('warn');
  });
});
