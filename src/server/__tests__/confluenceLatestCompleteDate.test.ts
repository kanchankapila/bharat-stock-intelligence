import { describe, expect, it, vi } from 'vitest';

// The no-date fallback must pick the latest COMPLETE grid: the evening scan fills date D from 18:50 IST,
// and plain MAX(date) would return D while it holds a few hundred rows (technicalSignalsDate.ts).
const sqls: string[] = [];
vi.mock('../dbAsync', () => ({
  dbGet: vi.fn(async (sql: string) => { sqls.push(sql); return { d: '2026-12-21' }; }),
  dbAll: vi.fn(async () => []),
}));
for (const m of ['../marketData', '../technicalScanner', '../technicalSignalsService', '../stockMapping', '../alphaQuantClient', '../cacheService']) {
  vi.doMock(m, () => ({}));
}

const { createCallerFactory } = await import('../trpc');
const { technicalsRouter } = await import('../routers/technicals.router');
const { LATEST_COMPLETE_TS_DATE_SQL } = await import('../technicalSignalsDate');

describe('getTechnicalConfluenceSignals with no date', () => {
  it('resolves the date through LATEST_COMPLETE_TS_DATE_SQL, not a bare MAX(date)', async () => {
    await createCallerFactory(technicalsRouter)({} as any).getTechnicalConfluenceSignals({});
    expect(sqls[0]).toContain(LATEST_COMPLETE_TS_DATE_SQL);
  });
});
