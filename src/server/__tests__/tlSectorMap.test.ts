/**
 * Trendlyne sector / industry / index map (AF-20261212-10): the insight rules and the router that serves them.
 * Rules are statements about one stored snapshot; none of them is a forecast.
 */
import { vi, describe, test, expect } from 'vitest';
import {
  breadthRatio, buildTlSectorMap, flagsFor, ranks, rotationPoint, sectorMovers, toTlRow, type TlRow,
} from '../tlSectorInsights';

const blank = (over: Partial<TlRow> & Pick<TlRow, 'level' | 'tlId' | 'name'>): TlRow => ({
  parentSector: null, nseCode: null, companiesCount: 20,
  chg: { '1d': null, '1w': null, '1m': null, '3m': null, '6m': null, '1y': null, '3y': null, '5y': null, '10y': null },
  breadth: { '1d': null, '1w': null, '1m': null, '3m': null, '1y': null },
  score: null, pe: null, peg: null, pb: null, roe: null, divYield: null, salesYoy: null, profitYoy: null,
  price: null, high52: null, low52: null, ...over,
});
const chg = (o: Partial<TlRow['chg']>): TlRow['chg'] => ({ ...blank({ level: 'sector', tlId: 0, name: '' }).chg, ...o });
const nifty = blank({ level: 'index', tlId: 1887, name: 'Nifty 50', chg: chg({ '1d': 0.5, '1w': 1, '1m': 2 }) });

describe('rotation point', () => {
  test('a sector ahead on the month and speeding up is Leading', () => {
    const s = blank({ level: 'sector', tlId: 1, name: 'A', chg: chg({ '1w': 3, '1m': 6 }) });
    const p = rotationPoint(s, nifty)!;
    expect(p.x).toBe(4);
    expect(p.y).toBeCloseTo(2 - 4 / 4.345, 1);
    expect(p.quadrant).toBe('Leading');
  });
  test('behind on the month but a strong week is Improving; ahead but a weak week is Weakening', () => {
    const imp = blank({ level: 'sector', tlId: 2, name: 'B', chg: chg({ '1w': 4, '1m': 1 }) });
    const wk = blank({ level: 'sector', tlId: 3, name: 'C', chg: chg({ '1w': 1, '1m': 9 }) });
    expect(rotationPoint(imp, nifty)!.quadrant).toBe('Improving');
    expect(rotationPoint(wk, nifty)!.quadrant).toBe('Weakening');
  });
  test('missing benchmark or period gives no point rather than a zero', () => {
    const s = blank({ level: 'sector', tlId: 4, name: 'D', chg: chg({ '1w': 4 }) });
    expect(rotationPoint(s, nifty)).toBeNull();
    expect(rotationPoint(blank({ level: 'sector', tlId: 5, name: 'E', chg: chg({ '1w': 1, '1m': 2 }) }), null)).toBeNull();
  });
});

describe('breadth flags', () => {
  const adv = (a: number, d: number) => ({ '1d': null, '1w': { adv: a, dec: d }, '1m': null, '3m': null, '1y': null });
  test('narrow rally, broad rally, broad sell-off, hidden strength', () => {
    const f = (w: number, a: number, d: number) => flagsFor(blank({ level: 'sector', tlId: 1, name: 'x', companiesCount: a + d, chg: chg({ '1w': w }), breadth: adv(a, d) }));
    expect(f(2, 5, 15)).toEqual(['narrow_rally']);
    expect(f(2, 15, 5)).toEqual(['broad_rally']);
    expect(f(-2, 4, 16)).toEqual(['broad_selloff']);
    expect(f(-2, 13, 7)).toEqual(['hidden_strength']);
  });
  test('a tiny group is never flagged on breadth (3 stocks is not a breadth reading)', () => {
    expect(flagsFor(blank({ level: 'industry', tlId: 1, name: 'x', companiesCount: 3, chg: chg({ '1w': 2 }), breadth: adv(1, 2) }))).toEqual([]);
  });
  test('price ahead of earnings and earnings ahead of price', () => {
    expect(flagsFor(blank({ level: 'sector', tlId: 1, name: 'x', chg: chg({ '3m': 12 }), profitYoy: -5 }))).toEqual(['price_ahead_of_earnings']);
    expect(flagsFor(blank({ level: 'sector', tlId: 1, name: 'x', chg: chg({ '6m': -1 }), profitYoy: 40 }))).toEqual(['earnings_ahead_of_price']);
    expect(flagsFor(blank({ level: 'sector', tlId: 1, name: 'x', chg: chg({ '3m': 12 }), profitYoy: null }))).toEqual([]);
  });
  test('breadthRatio guards an empty group', () => {
    expect(breadthRatio({ adv: 0, dec: 0 })).toBeNull();
    expect(breadthRatio(null)).toBeNull();
    expect(breadthRatio({ adv: 3, dec: 1 })).toBe(0.75);
  });
});

describe('ranks and snapshot map', () => {
  const mk = (id: number, w1: number | null) => blank({ level: 'sector', tlId: id, name: `S${id}`, chg: chg({ '1w': w1, '1m': 0 }) });
  test('best is rank 1, ties share a rank, missing values are not ranked', () => {
    const r = ranks([mk(1, 5), mk(2, 5), mk(3, 1), mk(4, null)], '1w');
    expect([r.get(1), r.get(2), r.get(3), r.has(4)]).toEqual([1, 1, 3, false]);
  });
  test('rank change against the previous snapshot is positive when a sector moved up', () => {
    const now = [mk(1, 5), mk(2, 1)];
    const before = [mk(1, 1), mk(2, 5)];
    const m = buildTlSectorMap([...now, nifty], [...before, nifty]);
    expect(m.sectors.find((s) => s.tlId === 1)!.rankChange1w).toBe(1);
    expect(m.sectors.find((s) => s.tlId === 2)!.rankChange1w).toBe(-1);
    expect(buildTlSectorMap([...now, nifty], null).sectors[0].rankChange1w).toBeNull();
  });
  test('the benchmark is the Nifty 50 index row, and relative returns are measured against it', () => {
    const m = buildTlSectorMap([mk(1, 3), nifty], null);
    expect(m.benchmark?.name).toBe('Nifty 50');
    expect(m.sectors[0].rel['1w']).toBe(2);
    expect(buildTlSectorMap([mk(1, 3)], null).benchmark).toBeNull();
  });
});

describe('which stocks moved the sector', () => {
  const m = (symbol: string | null, mcap: number, prev: number | null, close: number | null, listPrice = prev, name = symbol ?? 'Unlisted here') =>
    ({ symbol, name, mcap_cr: mcap, list_price: listPrice, prev_close: prev, close });
  test('contribution is weight times move, largest first whatever its sign, and adds up to the sector move', () => {
    const r = sectorMovers([m('SMALL', 100, 100, 110), m('BIG', 800, 100, 99), m('MID', 100, 100, 100)], 0.3)!;
    expect(r.top.map((x) => [x.label, x.points])).toEqual([['SMALL', 1.1], ['BIG', -0.79]]);
    expect(r.top[1].weightPct).toBeCloseTo(79.0, 0);
    expect(r.top[1].chg).toBe(-1);
    expect(r.reconciles).toBe(true);
  });
  test('a week-old company size is rolled to the day close, so a crashed stock does not keep its old weight (CUPID, 2026-12-31)', () => {
    const r = sectorMovers([m('CUPID', 100, 50, 25, 100), m('REST', 100, 100, 100)], -10)!;
    expect(r.top[0].weightPct).toBe(20);
    expect(r.top[0].points).toBe(-10);
  });
  test('a heavyweight with no price here is named, never credited to the others (Jio Platforms in Telecom)', () => {
    const r = sectorMovers([m(null, 450, null, null, 1371.9, 'Jio Platforms Ltd.'), m('BHARTIARTL', 550, 100, 99)], 0.28)!;
    expect(r.unpriced).toEqual([{ name: 'Jio Platforms Ltd.', weightPct: expect.closeTo(45, 0) }]);
    expect(r.top[0].points).toBeCloseTo(-0.55, 1);
    expect(r.reconciles).toBe(false);
  });
  test('totals that miss the published move are marked, and a small unpriced stock does not excuse it', () => {
    const r = sectorMovers([m('A', 980, 100, 102), m(null, 20, null, null)], 0.5)!;
    expect(r.unpriced).toEqual([]);
    expect(r.reconciles).toBe(false);
  });
  test('no prices, no members or no published move gives no line', () => {
    expect(sectorMovers([], 1)).toBeNull();
    expect(sectorMovers([m('A', 100, null, 10), m('B', 100, 10, null)], 1)).toBeNull();
    expect(sectorMovers([m('A', 100, 10, 11)], null)).toBeNull();
  });
});

describe('database row mapping', () => {
  test('numeric strings and nulls map without coercing missing values to zero', () => {
    const r = toTlRow({ level: 'sector', tl_id: '22', name: 'Telecom', chg_1d: '-2.39', chg_1w: null, adv_1d: 7, dec_1d: 13, adv_1w: null, dec_1w: null, pe: 'NaN' });
    expect(r.tlId).toBe(22);
    expect(r.chg['1d']).toBe(-2.39);
    expect(r.chg['1w']).toBeNull();
    expect(r.breadth['1d']).toEqual({ adv: 7, dec: 13 });
    expect(r.breadth['1w']).toBeNull();
    expect(r.pe).toBeNull();
  });
});

vi.mock('../dbAsync', () => ({
  dbGet: vi.fn(async (sql: string) => (sql.includes('COUNT(DISTINCT snapshot_date)') ? { n: 1, first: '2026-12-11' } : null)),
  dbAll: vi.fn(async (sql: string) => {
    if (sql.includes('GROUP BY snapshot_date')) return [{ d: '2026-12-11', data_asof: '2026-12-11 10:01:00+00', fetched_at: '2026-12-12 12:00:00+00' }];
    if (sql.includes('FROM tl_sector_snapshots WHERE snapshot_date')) {
      return [{ level: 'sector', tl_id: 22, name: 'Telecom Eq', chg_1d: -2.39, chg_1w: -4.44, chg_1m: -5.8, adv_1w: 6, dec_1w: 14, companies_count: 20 },
              { level: 'index', tl_id: 1887, name: 'Nifty 50', chg_1d: 0.79, chg_1w: 1, chg_1m: 2 }];
    }
    if (sql.includes('FROM tl_sector_members')) {
      return [{ tl_id: 22, symbol: 'HFCL', name: 'HFCL Ltd.', mcap_cr: '600', list_price: '100', prev_close: '100', close: '96' },
              { tl_id: 22, symbol: 'ITI', name: 'ITI Ltd.', mcap_cr: '400', list_price: '100', prev_close: '100', close: '100' }];
    }
    return [];
  }),
}));
vi.mock('../cacheService', () => ({ fetchWithCache: (_k: string, fn: () => unknown) => fn() }));
vi.mock('../strategySignalsService', () => ({ getLatestNiftyRegime: vi.fn(async () => 'SIDEWAYS') }));
vi.mock('../marketData', () => ({ fetchAllIndianIndices: vi.fn(), fetchSectorAdvanceDecline: vi.fn(), fetchSectorStocks: vi.fn(), fetchIndexStocksList: vi.fn() }));
vi.mock('../indexApiService', () => ({ fetchIndexFullDetails: vi.fn(), fetchIndexFundamentals: vi.fn(), fetchIndexTechnicals: vi.fn() }));
vi.mock('../sectorApiService', () => ({ fetchSectorTechnicalTrends: vi.fn() }));
vi.mock('../liveStockData', () => ({ getOrRefreshAllStocks: vi.fn() }));
vi.mock('../../services/aiService', () => ({ generateStockAnalysis: vi.fn() }));

const { sectorsRouter } = await import('../routers/sectors.router');

describe('getTlSectorMap', () => {
  test('serves the vendor-dated snapshot with its capture time and the history it really has', async () => {
    const res: any = await sectorsRouter.createCaller({} as any).getTlSectorMap();
    expect(res.empty).toBe(false);
    expect(res.snapshotDate).toBe('2026-12-11');
    expect(res.capturedAt).toBe('2026-12-12 12:00:00+00');
    expect(res.snapshots).toBe(1);
    expect(res.sectors).toHaveLength(1);
    expect(res.sectors[0].rel['1w']).toBe(-5.44);
    expect(res.previousSnapshotDate).toBeNull();
    expect(res.sectors[0].movers.top[0]).toMatchObject({ label: 'HFCL', points: -2.36 });
    expect(res.sectors[0].movers.reconciles).toBe(true);
  });
});
