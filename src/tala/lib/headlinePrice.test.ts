import { describe, expect, it } from 'vitest';
import { headlinePrice } from './headlinePrice';

// TCS on 2026-12-30 at 11:20 IST: the page showed the close of 29 December as "LTP" while the market was open.
const stored = { livePrice: null, cmp: 2470.7, changePercent: null, change_pct: -0.87 };

describe('headlinePrice', () => {
  it('shows the live quote and its own change', () => {
    expect(headlinePrice({ price: 2486.2, changePct: 0.63 }, stored)).toEqual({ label: 'LTP', price: 2486.2, change: 0.63 });
  });
  it('never pairs a live price with the stored change', () => {
    expect(headlinePrice({ price: 2486.2 }, stored).change).toBeNull();
  });
  it('names a stored price for what it is when there is no quote', () => {
    for (const q of [undefined, null, { price: 0, changePct: 0 }])
      expect(headlinePrice(q, stored)).toEqual({ label: 'Last stored close', price: 2470.7, change: -0.87 });
  });
});
