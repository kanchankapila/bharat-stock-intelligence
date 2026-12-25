import { expect, it, vi } from 'vitest';

vi.mock('../data/lazyStockData', () => ({ useNseStocks: () => null }));
const { getMarketStatus } = await import('./AppShell');

// 2026-12-25 (Christmas, an NSE holiday) 12:30 IST: the sidebar said "NSE LIVE, 3h 0m to close"
// because it only knew weekdays. The server's isMarketOpen() reads the exchange's own status.
const xmasNoon = new Date('2026-12-25T07:00:00Z');

it('shows a weekday session closed when the exchange says it is closed', () => {
  expect(getMarketStatus(xmasNoon, false)).toMatchObject({ isOpen: false, countdown: 'Closed today' });
});

it('trusts the exchange when it says open', () => {
  expect(getMarketStatus(new Date('2026-12-24T07:00:00Z'), true)).toMatchObject({ isOpen: true, countdown: '3h 0m to close' });
});

it('falls back to the weekday clock until the exchange status arrives', () => {
  expect(getMarketStatus(xmasNoon, undefined).isOpen).toBe(true);
  expect(getMarketStatus(new Date('2026-12-26T07:00:00Z'), undefined)).toMatchObject({ isOpen: false, countdown: 'Opens Monday 9:15 AM' });
});
