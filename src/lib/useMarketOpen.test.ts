import { afterEach, beforeEach, expect, it, vi } from 'vitest';

let session: { isOpen: boolean } | undefined;
vi.mock('./trpc', () => ({ trpc: { getMarketSession: { useQuery: () => ({ data: session }) } } }));
const { useMarketOpen } = await import('./useMarketOpen');

// Friday 25 December 2026, 12:30 IST: inside weekday trading hours, but an NSE holiday.
beforeEach(() => { vi.useFakeTimers(); vi.setSystemTime(new Date('2026-12-25T07:00:00Z')); });
afterEach(() => { vi.useRealTimers(); });

it('is closed on a holiday when the exchange says so', () => {
  session = { isOpen: false };
  expect(useMarketOpen()).toBe(false);
});

it('uses the weekday clock until the exchange status arrives', () => {
  session = undefined;
  expect(useMarketOpen()).toBe(true);
});
