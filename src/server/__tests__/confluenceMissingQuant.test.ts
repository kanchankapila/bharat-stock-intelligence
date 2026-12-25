import { describe, expect, it, vi } from 'vitest';

/**
 * A stock with no quant_scores row (a recent listing) scored 0 to 3 of 15 for trend, the same as a stock in a
 * confirmed downtrend. It is unknown, so it is null, and unified_ranker imputes the median.
 */
vi.mock('../dbAsync', () => ({ dbGet: vi.fn(), dbAll: vi.fn(async () => []), dbTransaction: vi.fn() }));
vi.mock('../dbBulk', () => ({ rowGroups: () => '', bulkUpsert: vi.fn() }));
vi.mock('../pythonRunner', () => ({ runPython: vi.fn() }));

import { scoreStock } from '../confluenceEngine';

const data = { symbol: 'NEWCO', screenerIds: [], screenerNames: [], screenerClasses: [] };

describe('confluence without a quant row', () => {
  it('reports trend and own-momentum as unknown', () => {
    const r = scoreStock(data, { above_sma200: null, volume_ratio: 1 }, null, null, null);
    expect(r.trendScore).toBeNull();
    expect(r.sectorScore).toBeNull();
    expect(Number.isFinite(r.confluenceScore)).toBe(true);
  });

  it('still scores a measured downtrend as 0', () => {
    const quant = { momentum_score: 0, above_sma200: 0, sma200_distance_pct: -20, rank_composite: 10 };
    const r = scoreStock(data, { above_sma200: 0 }, quant, null, null);
    expect(r.trendScore).toBe(0);
    expect(r.sectorScore).toBe(0);
  });
});
