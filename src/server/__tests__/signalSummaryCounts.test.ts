import { afterEach, describe, expect, it } from 'vitest';

const { dbRun } = await import('../dbAsync');
const { getSignalSummary, getTechnicalSignalsForDate } = await import('../technicalSignalsService');

// AF-20261222-24: technical_signals holds one row per scanned stock. Counting them all showed about
// 2,165 "setups detected" on a day when only a fraction had a pattern.
describe('getSignalSummary', () => {
  const D = '2099-01-05';
  const seedStock = (sym: string) => dbRun(
    `INSERT INTO nse_stocks (symbol, name, status) VALUES (?, ?, 'ACTIVE') ON CONFLICT (symbol) DO NOTHING`, [sym, sym]);
  afterEach(async () => {
    await dbRun(`DELETE FROM technical_signals WHERE date = ?`, [D]);
    await dbRun(`DELETE FROM nse_stocks WHERE symbol LIKE 'SUM_'`);
  });

  it('counts only stocks where a pattern fired', async () => {
    const seed = (sym: string, score: number, types: string[]) => dbRun(
      `INSERT INTO technical_signals (symbol, date, signal_score, signals_json) VALUES (?, ?, ?, ?)`,
      [sym, D, score, JSON.stringify(types.map(type => ({ type })))]);
    for (const sym of ['SUMA', 'SUMB', 'SUMC']) await seedStock(sym);
    await seed('SUMA', 5, ['GOLDEN_CROSS']);
    await seed('SUMB', 0, []);
    await seed('SUMC', 0, []);
    const s = await getSignalSummary();
    expect(s.totalToday).toBe(1);
    expect(s.byScore).toEqual({ '1-3': 0, '4-6': 1, '7-10': 0 });
  });

  // AF-20261222-50: the scan also covers index bars, and NIFTYSMALLCAP was listed as the sixth stock.
  it('leaves an index out of the stock list and the count', async () => {
    await seedStock('SUMA');
    for (const sym of ['SUMA', 'NIFTYSMALLCAP']) {
      await dbRun(`INSERT INTO technical_signals (symbol, date, signal_score, signals_json) VALUES (?, ?, 5, '[]')`, [sym, D]);
    }
    expect((await getTechnicalSignalsForDate(D)).map(r => r.symbol)).toEqual(['SUMA']);
    expect((await getSignalSummary()).totalToday).toBe(1);
  });
});
