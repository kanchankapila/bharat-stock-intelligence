import { afterEach, expect, it, vi } from 'vitest';

// AF-20261224-64: after the 15:35 restart one batch group timed out (2,197 of 2,597 quotes). The market
// was closed, so the server counted that as done and served the short list until the next open.
vi.mock('../dbAsync', () => ({ dbAll: vi.fn(async () => []), dbGet: vi.fn(async () => null), dbRun: vi.fn() }));
vi.mock('../marketStatusService', () => ({ isMarketOpen: vi.fn(async () => false) }));
const cacheSet = vi.fn(async (_key: string, _value: any, _ttl: number) => {});
vi.mock('../cacheService', () => ({ cacheGet: vi.fn(async () => null), cacheSet }));

afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

it('after the close, repeats a refresh that missed many quotes and stops once the list is full', async () => {
  vi.useFakeTimers();
  let batches = 0;
  vi.stubGlobal('fetch', vi.fn(async (input: any) => {
    const url = new URL(String(input));
    const symbols = url.searchParams.get('symbols');
    if (!symbols) return new Response('', { status: 503 });
    if (++batches <= 8) throw new Error('aborted');
    return Response.json({ quoteResponse: { result: symbols.split(',').map(symbol => ({ symbol, regularMarketPrice: 100 })) } });
  }));
  const { startBackgroundRefresh } = await import('../liveStockData');
  const listSizes = () => cacheSet.mock.calls.filter(c => Array.isArray(c[1])).map(c => c[1].length);

  startBackgroundRefresh();
  await vi.advanceTimersByTimeAsync(4 * 60_000);
  expect(listSizes()).toHaveLength(1);

  await vi.advanceTimersByTimeAsync(5 * 60_000);
  expect(listSizes()).toHaveLength(2);
  expect(listSizes()[1] - listSizes()[0]).toBe(400);

  await vi.advanceTimersByTimeAsync(15 * 60_000);
  expect(listSizes()).toHaveLength(2);
});
