import { beforeEach, describe, expect, it } from 'vitest';

const { dbExec, dbRun, dbGet, dbAll } = await import('../dbAsync');
const { getStrategyStocks } = await import('../quantScoringService');

beforeEach(async () => {
  for (const table of ['quant_scores', 'unified_recommendations', 'nse_stocks', 'stock_fundamentals']) {

    await dbExec(`DELETE FROM ${table}`);

  }
});

const insertQS = (symbol: string, rankComposite: number) =>
  dbRun(`INSERT INTO quant_scores (symbol, rank_composite) VALUES (?, ?)`, [symbol, rankComposite]);

const insertUR = (symbol: string, computedAt: string, unifiedScore = 80) =>
  dbRun(`INSERT INTO unified_recommendations
    (symbol, computed_at, regime, unified_score, conviction_level, classification)
    VALUES (?, ?, 'BULL', ?, 'B_MEDIUM', 'Buy')`, [symbol, computedAt, unifiedScore]);

// unified_recommendations context for getStrategyStocks (score-consolidation, 2026-08). A
// straight table swap (like getTopRatedStocks' UR-first/stock_scores-fallback) doesn't work
// here -- UR and quant_scores share no filterable columns -- so this adds read-only context
// columns plus an opt-in coverage gate that never changes default filtering/ranking.
describe('getStrategyStocks unified_recommendations involvement', () => {
  it('surfaces ur_unified_score/ur_classification as extra context by default (no filtering change)', async () => {
    await insertQS('A', 90);
    await insertQS('B', 80);
    await insertUR('A', new Date().toISOString().split('T')[0], 77);

    const rows = await getStrategyStocks('composite', 10, {}) as any[];

    expect(rows.map(r => r.symbol).sort()).toEqual(['A', 'B']);
    const a = rows.find(r => r.symbol === 'A');
    const b = rows.find(r => r.symbol === 'B');
    expect(a.ur_unified_score).toBe(77);
    expect(a.ur_classification).toBe('Buy');
    expect(b.ur_unified_score ?? null).toBeNull();
  });

  it('requireUnifiedCoverage restricts to symbols in the latest UR snapshot when UR has rows', async () => {
    await insertQS('A', 90);
    await insertQS('B', 80);
    await insertUR('A', new Date().toISOString().split('T')[0]);

    const rows = await getStrategyStocks('composite', 10, { requireUnifiedCoverage: true }) as any[];

    expect(rows.map(r => r.symbol)).toEqual(['A']);
  });

  it('requireUnifiedCoverage falls back to the full quant_scores universe when UR is empty (cold start)', async () => {
    await insertQS('A', 90);
    await insertQS('B', 80);

    const rows = await getStrategyStocks('composite', 10, { requireUnifiedCoverage: true }) as any[];

    expect(rows.map(r => r.symbol).sort()).toEqual(['A', 'B']);
  });

  it('requireUnifiedCoverage only matches the LATEST UR snapshot, not a stale earlier one', async () => {
    await insertQS('A', 90);
    await insertQS('B', 80);
    await insertUR('A', '2020-01-01'); // stale snapshot -- must not count as coverage
    const today = new Date().toISOString().split('T')[0];
    await insertUR('B', today);

    const rows = await getStrategyStocks('composite', 10, { requireUnifiedCoverage: true }) as any[];

    expect(rows.map(r => r.symbol)).toEqual(['B']);
  });
});

it('reads the minimum ROE in percent, as the page labels it', async () => {
  await insertQS('HIGH', 90);
  await insertQS('LOW', 80);
  await dbRun(`UPDATE quant_scores SET return_on_equity = CASE symbol WHEN 'HIGH' THEN 0.2 ELSE 0.05 END`);
  expect((await getStrategyStocks('composite', 10, { minROE: 10 })).map((r: any) => r.symbol)).toEqual(['HIGH']);
});
