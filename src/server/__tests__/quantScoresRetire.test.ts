import { describe, it, expect } from 'vitest';
import { DATA_QUALITY_CHECKS } from '../dataQualityChecks';

const { dbTransaction } = await import('../dbAsync');
const { retireUnwrittenQuantScores } = await import('../quantScoringService');

// AF-20261227-01: a symbol that dropped below MIN_DAYS kept its last row for ever. Live 2026-12-27,
// 201 of 2,447 rows were frozen since August and still fed the confluence score and the ranker.
describe('retireUnwrittenQuantScores', () => {
  /** Seeds 10 old rows, rewrites `written` of them as a run does, then retires in the same
   *  transaction. The temp table shadows the schema's own, which other test files share. */
  const run = (written: number) => dbTransaction(async tx => {
    await tx.run('CREATE TEMP TABLE quant_scores (LIKE quant_scores INCLUDING ALL) ON COMMIT DROP');
    await tx.run(`INSERT INTO quant_scores (symbol, last_computed)
      SELECT 'S' || g, CAST('2026-08-24' AS timestamptz) FROM generate_series(0, 9) g`);
    for (let i = 0; i < written; i++) {
      await tx.run('UPDATE quant_scores SET last_computed = CURRENT_TIMESTAMP WHERE symbol = ?', [`S${i}`]);
    }
    const removed = await retireUnwrittenQuantScores(tx);
    const left = (await tx.all('SELECT symbol FROM quant_scores ORDER BY symbol')).map((r: any) => r.symbol);
    return { removed, left };
  });

  it('removes only the rows this run did not write', async () => {
    const { removed, left } = await run(9);
    expect(removed).toBe(1);
    expect(left).toEqual(['S0', 'S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7', 'S8']);
  });

  it('keeps every row when a short price load would remove too many', async () => {
    const { removed, left } = await run(5);
    expect(removed).toBe(0);
    expect(left).toHaveLength(10);
  });

  it('the data-quality check warns about rows an older run left behind', () => {
    const check = DATA_QUALITY_CHECKS.find(c => c.id === 'quant-scores-freshness-coverage')!;
    const now = new Date('2026-12-28T20:00:00Z');
    const row = { total: 2447, last_computed: '2026-12-28T17:40:00Z' };
    expect(check.evaluate({ ...row, old_rows: 0 }, now).status).toBe('pass');
    expect(check.evaluate({ ...row, old_rows: 201 }, now).status).toBe('warn');
  });
});
