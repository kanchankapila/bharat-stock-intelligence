import { expect, it, vi } from 'vitest';

// SBCL went ex-bonus (2:1) on 2026-12-24; the vendor kept the pre-bonus close (1165.4) as prevClose,
// so the Losers list showed -66.93% for a stock that closed 0.8% lower.
const dbAll = vi.fn(async (): Promise<any[]> => [{ symbol: 'SBCL', prev_close: 388.466674436 }]);
vi.mock('../dbAsync', () => ({ dbAll, dbGet: vi.fn(async () => null), dbRun: vi.fn() }));
const { rebaseExDatePrevClose } = await import('../liveStockData');
const quote = () => [
  { symbol: 'SBCL', price: 385.4, prevClose: 1165.4, change: -780, changePct: -66.93 },
  { symbol: 'INFY', price: 1500, prevClose: 1490, change: 10, changePct: 0.67 },
] as any[];

it('recomputes the change from the adjusted close before a bonus or split ex-date', async () => {
  const [sbcl, infy] = await rebaseExDatePrevClose(quote());
  expect(sbcl).toMatchObject({ prevClose: 388.47, change: -3.07, changePct: -0.79 });
  expect(infy.changePct).toBe(0.67);
  expect((dbAll.mock.calls as any[])[0][1]).toEqual(['SBCL']);
});

it('keeps the quote when the stored close does not bring the move inside the band', async () => {
  dbAll.mockResolvedValueOnce([{ symbol: 'SBCL', prev_close: 1165.4 }]);
  expect((await rebaseExDatePrevClose(quote()))[0].changePct).toBe(-66.93);
});

it('does not query when no move is beyond the band, and fails open', async () => {
  dbAll.mockClear();
  await rebaseExDatePrevClose([quote()[1]]);
  expect(dbAll).not.toHaveBeenCalled();
  dbAll.mockRejectedValueOnce(new Error('down'));
  expect((await rebaseExDatePrevClose(quote()))[0].changePct).toBe(-66.93);
});
