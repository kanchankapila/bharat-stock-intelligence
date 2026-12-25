import { beforeEach, describe, expect, it, vi } from 'vitest';

/**
 * AF-20261225-30/-31: the scan scored a put/call ratio of any age (EXIDEIND gained a point in December from its
 * 27 July ratio), and called an article recent by fetched_at, which every re-fetch advances.
 */
if (!process.env.VITEST_PG_SCHEMA) {
  throw new Error('technicalScanInputAge.test.ts writes fixture rows and refuses to run without VITEST_PG_SCHEMA');
}
const SCHEMA = process.env.VITEST_PG_SCHEMA;
const seen = vi.hoisted(() => ({ calls: [] as [string, unknown[]][] }));
vi.mock('../dbAsync', async (orig) => {
  const real = await orig<typeof import('../dbAsync')>();
  return { ...real, dbAll: (sql: string, params: unknown[] = []) => { seen.calls.push([sql, params]); return real.dbAll(sql, params as any); } };
});
const { dbAll, dbRun } = await import('../dbAsync');
const { loadRecentNewsSentiment, runTechnicalSignalScan } = await import('../technicalSignalsService');

describe('age of the inputs the technical scan scores', () => {
  beforeEach(async () => {
    seen.calls.length = 0;
    for (const t of ['news_sentiment_items', 'stock_options_oi']) await dbRun(`DELETE FROM "${SCHEMA}".${t}`);
  });

  it('counts news by publication, not by the last re-fetch', async () => {
    const add = (id: string, symbol: string, published: string | null, score: number) => dbRun(
      `INSERT INTO "${SCHEMA}".news_sentiment_items (id, title, source, published_at, fetched_at, sentiment_score, symbols_json)
       VALUES (?, 't', 's', ?, '2026-12-24T12:00:00Z', ?, ?)`, [id, published, score, JSON.stringify([symbol])]);
    await add('old', 'AAA', '2026-12-10T06:00:00Z', 0.9);
    await add('new', 'BBB', '2026-12-24T06:00:00Z', 0.5);
    await add('undated', 'CCC', null, 0.4);
    const news = await loadRecentNewsSentiment('2026-12-24', 2);
    expect(Object.fromEntries(news)).toEqual({ BBB: 0.5, CCC: 0.4 });
  });

  it('ignores a put/call ratio from a chain that stopped arriving', async () => {
    await dbRun(`INSERT INTO "${SCHEMA}".stock_options_oi (symbol, date, expiry, pcr)
                 VALUES ('OLD', '2026-07-27', '2026-07-28', 0.3), ('NEW', '2026-12-23', '2026-12-29', 0.3)`);
    await runTechnicalSignalScan({ date: '2026-12-24' }).catch(() => undefined);
    const call = seen.calls.find(([sql]) => /FROM stock_options_oi/.test(sql));
    expect(call).toBeDefined();
    const rows = await dbAll<{ symbol: string }>(call![0], call![1] as any);
    expect(rows.map(r => r.symbol)).toEqual(['NEW']);
  });
});
