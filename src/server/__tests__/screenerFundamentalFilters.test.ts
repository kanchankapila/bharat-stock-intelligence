import { expect, it, vi } from 'vitest';

// AF-20261221-26: the /screener sliders were sent to the server, which ignored every one of them.
vi.mock('../dbAsync', () => ({
  dbGet: vi.fn(async () => null),
  dbAll: vi.fn(async () => [
    { symbol: 'GOOD', trailing_pe: 18, return_on_equity: 0.21, debt_to_equity: 40, price_to_book: 3 },
    { symbol: 'DEBT', trailing_pe: 18, return_on_equity: 0.21, debt_to_equity: 180, price_to_book: 3 },
    { symbol: 'LOWROE', trailing_pe: 18, return_on_equity: 0.05, debt_to_equity: 40, price_to_book: 3 },
    { symbol: 'NODATA', trailing_pe: null, return_on_equity: null, debt_to_equity: null, price_to_book: null },
  ]),
}));
vi.mock('../liveStockData', () => ({
  fetchStockDataWithCache: vi.fn(),
  getOrRefreshAllStocks: vi.fn(async () => ['GOOD', 'DEBT', 'LOWROE', 'NODATA', 'UNSCORED'].map(symbol => ({ symbol, changePct: 1 }))),
}));

const { marketRouter } = await import('../routers/market.router');
const caller = marketRouter.createCaller({} as any);
const run = async (sliders: object) =>
  (await caller.getScreenerResults({ filter: 'All', ...sliders })).map((s: any) => s.symbol);

it('applies each slider in the unit the page shows', async () => {
  expect(await run({ maxDe: 1.5 })).toEqual(['GOOD', 'LOWROE']);
  expect(await run({ minRoe: 15 })).toEqual(['GOOD', 'DEBT']);
  expect(await run({ maxPe: 20, maxPb: 5, minRoe: 15, maxDe: 1 })).toEqual(['GOOD']);
  expect(await run({ maxPe: 15 })).toEqual([]);
  expect(await run({ maxPb: 2 })).toEqual([]);
});

it('applies the High ROE and Low Debt presets, and lets a slider override them', async () => {
  expect(await run({ filter: 'High ROE' })).toEqual(['GOOD', 'DEBT']);
  expect(await run({ filter: 'Low Debt' })).toEqual(['GOOD', 'LOWROE']);
  expect(await run({ filter: 'Low Debt', maxDe: 2 })).toEqual(['GOOD', 'DEBT', 'LOWROE']);
});

it('filters nothing while the sliders are at rest', async () => {
  expect(await run({ maxPe: 0, minRoe: 0 })).toHaveLength(5);
});
