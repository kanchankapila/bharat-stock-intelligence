import { describe, expect, it, vi } from 'vitest';

// BOSCHLTD went ex-split and ex-bonus on 2026-12-23 and the page showed it as a -94.9% gap down: the
// stored previous close was on the old price scale (AF-20261223-33).
const row = (symbol: string, gap: number) => ({ symbol, iep: 100, prev_close: 100, iep_gap_pct: gap, preopen_imbalance: null });

vi.mock('../cacheService', () => ({ fetchWithCache: (_k: string, f: () => unknown) => f() }));
vi.mock('../dbAsync', () => ({
  dbAll: vi.fn(async (sql: string) => {
    if (sql.includes('MAX(snapshot_date)')) return [{ d: '2026-12-23' }];
    if (sql.includes('FROM preopen_stock_snapshot')) return [row('UPCO', 4), row('FLATCO', 0.1), row('DOWNCO', -3), row('BOSCHLTD', -94.9)];
    if (sql.includes('stock_corporate_action_history')) return [
      { symbol: 'BOSCHLTD', action_type: 'split', event_date: '2026-12-23' },
      { symbol: 'DOWNCO', action_type: 'dividend', event_date: '2026-12-23' },
      { symbol: 'UPCO', action_type: 'bonus', event_date: '2026-12-24' },
    ];
    return [];
  }),
}));

const { createCallerFactory } = await import('../trpc');
const { macroRouter } = await import('../routers/macro.router');

describe('getPreMarketMovers', () => {
  it('leaves out a stock whose price scale changed that day, and keeps ex-dividend and later ex-dates', async () => {
    const out: any = await createCallerFactory(macroRouter)({} as any).getPreMarketMovers({ limit: 1 });
    expect(out.gapDown.map((r: any) => r.symbol)).toEqual(['DOWNCO']);
    expect(out.gapUp.map((r: any) => r.symbol)).toEqual(['UPCO']);
  });
});
