import { readFileSync } from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';

// substring(computed_at) in the filter cannot use idx_ur_date_score, so every read of the latest
// picks scanned the whole table (up to 31 s per call in production, 2026-12-22).
describe('latest-day filter on unified_recommendations', () => {
  it.each(['telegramRecommendations.ts', 'unifiedSignalBroadcast.ts'])('%s filters the bare column', (file) => {
    const src = readFileSync(path.resolve(__dirname, '..', file), 'utf8');
    const queries = src.match(/`[^`]*FROM unified_recommendations[^`]*`/g) ?? [];
    expect(queries.length).toBeGreaterThan(0);
    for (const sql of queries) {
      expect(sql).not.toMatch(/WHERE\s+substring\(computed_at/i);
      expect(sql).not.toMatch(/SELECT\s+max\(substring\(computed_at, 1, 10\)\)\s+(AS d\s+)?FROM unified_recommendations/i);
    }
  });
});
