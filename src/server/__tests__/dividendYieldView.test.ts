import pg from 'pg';
import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest';

if (!process.env.VITEST_PG_SCHEMA) throw new Error('dividendYieldView.test.ts writes fixture rows and refuses to run without VITEST_PG_SCHEMA');
// One transaction, rolled back: other test files empty stock_ohlcv while this one runs.
const db = new pg.Client({ connectionString: process.env.VITEST_PG_URL, options: `-c search_path="${process.env.VITEST_PG_SCHEMA}",public` });
vi.mock('../dbAsync', () => ({
  dbGet: async (sql: string, params: unknown[]) => (await db.query(sql.replace('?', '$1'), params)).rows[0],
  dbAll: async (sql: string, params: unknown[] = []) => (await db.query(sql.replace('?', '$1'), params)).rows, dbRun: vi.fn(), dbTransaction: vi.fn(),
}));

const dividend = (symbol: string, daysAgo: number, amount: number, type = 'Interim') => db.query(
  `INSERT INTO stock_corporate_action_history (symbol, action_type, event_key, record_date, amount, detail)
   VALUES ($1, 'dividend', $2, CURRENT_DATE - $3::int, $4, $5)`, [symbol, `${daysAgo}-${type}`, daysAgo, amount, `{"dividend_type": "${type}"}`]);
const factor = (symbol: string, daysAgo: number, f: number, source: string) => db.query(
  `INSERT INTO ohlcv_adjustment_factors (symbol, ex_date, factor, source) VALUES ($1, CURRENT_DATE - $2::int, $3, $4)`, [symbol, daysAgo, f, source]);

beforeAll(async () => {
  await db.connect();
  await db.query('BEGIN');
  for (const [symbol, yahoo] of [['DYPLAIN', 9], ['DYSPLIT', 1], ['DYLIST', 1], ['DYODD', 0], ['DYHIGH', 21], ['DYNONE', 3]] as const) {
    await db.query(`INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume) VALUES ($1, CURRENT_DATE - 1, 100, 100, 100, 100, 1)`, [symbol]);
    await db.query(`INSERT INTO stock_fundamentals (symbol, dividend_yield) VALUES ($1, $2)`, [symbol, yahoo]);
  }
  await db.query(`INSERT INTO nse_stocks (symbol, name, sector, status, dividend_yield) VALUES ('DYPLAIN', 'Plain', 'DYSECTOR', 'ACTIVE', 9)`);
  await db.query(`INSERT INTO quant_scores (symbol) VALUES ('DYPLAIN')`);
  await dividend('DYPLAIN', 30, 2);
  await dividend('DYPLAIN', 60, 1.5, 'Special');
  await dividend('DYPLAIN', 400, 50);                                   // older than 12 months
  await dividend('DYSPLIT', 90, 10);
  await factor('DYSPLIT', 10, 0.2, 'corporate_action');                 // 1:5 split after the dividend
  await dividend('DYLIST', 90, 2);
  await factor('DYLIST', 10, 10, 'bhavcopy_prev_close');                // a listing day, not a consolidation
  await dividend('DYODD', 90, 40);                                      // 40% where Yahoo says 0
  await dividend('DYHIGH', 90, 24);                                     // 24% and Yahoo agrees
});
afterAll(async () => { await db.query('ROLLBACK'); await db.end(); });

describe('v_dividend_yield (AF-20261230-41)', () => {
  it('counts 12 months, keeps specials apart, moves amounts over a split, and blanks a figure Yahoo contradicts', async () => {
    const { rows } = await db.query(`SELECT * FROM v_dividend_yield WHERE symbol LIKE 'DY%'`);
    expect(Object.fromEntries(rows.map((r) => [r.symbol, [r.regular_pct, r.special_pct]]))).toEqual({
      DYPLAIN: [2, 1.5], DYSPLIT: [2, 0], DYLIST: [2, 0], DYODD: [null, 0], DYHIGH: [24, 0],
    });
  });

  it('replaces the stored Yahoo figure in what the stock page reads, blank included', async () => {
    const { getStoredFundamentals } = await import('../fundamentalsSyncService');
    expect(await getStoredFundamentals('DYPLAIN')).toMatchObject({ symbol: 'DYPLAIN', dividend_yield: 2, dividend_special: 1.5 });
    expect((await getStoredFundamentals('DYNONE')).dividend_yield).toBeNull();      // no action history: unknown, not Yahoo's 3
  });

  it('reaches the TALA stock page and the sector-peers table too', async () => {
    const { getQuantScore } = await import('../quantScoringService');
    expect(await getQuantScore('DYPLAIN')).toMatchObject({ dividend_yield: 2, dividend_special: 1.5 });
    const nse = await import('../nseService');
    expect((await nse.getNSEStocksBySectorFromDB('DYSECTOR'))[0]).toMatchObject({ symbol: 'DYPLAIN', dividend_yield: 2 });
    expect((await nse.getNSEStockFromDB('DYPLAIN'))?.dividend_yield).toBe(2);
  });
});
