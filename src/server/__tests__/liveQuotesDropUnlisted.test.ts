import { expect, it, vi } from 'vitest';

// AF-20261222-02: MITTAL left the NSE list, its vendor quote jumped tenfold, and it led the Gainers list at +900%.
const dbAll = vi.fn(async (): Promise<any[]> => [{ symbol: 'MITTAL' }]);
vi.mock('../dbAsync', () => ({ dbAll, dbGet: vi.fn(async () => null), dbRun: vi.fn() }));
const { dropUnlisted } = await import('../liveStockData');
const quotes = [{ symbol: 'MITTAL', changePct: 900 }, { symbol: 'INFY', changePct: 1 }] as any[];

it('drops quotes of names NSE no longer lists', async () => {
  expect((await dropUnlisted(quotes)).map(q => q.symbol)).toEqual(['INFY']);
});

it('serves everything when the master cannot be read', async () => {
  dbAll.mockRejectedValueOnce(new Error('down'));
  expect(await dropUnlisted(quotes)).toHaveLength(2);
});
