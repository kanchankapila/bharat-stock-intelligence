import { expect, it, vi } from 'vitest';

vi.mock('../lib/trpc', () => ({ trpc: {} }));
const { fmtPct } = await import('./ScreenerBrowserPage');

// STLTECH rose from 96.30 to 577 and the paper screen printed 49925.6%.
it('prints a stored percentage as it is', () => {
  expect(fmtPct(499.2559885466834)).toBe('499.3%');
  expect(fmtPct(null)).toBe('—');
});
