import { describe, expect, it, vi } from 'vitest';

vi.mock('../lib/trpc', () => ({ trpc: {} }));
import { fundamentalRows } from './StockIntelligencePage';

describe('fundamentalRows', () => {
  // Live RELIANCE row, 2026-12-29: the page printed "ROE % 0.09" and a market cap of 16,628,784,824,320 "Cr".
  const row = { market_cap: 16628784824320, return_on_equity: 0.08759, operating_margins: 0.1122, revenue_growth: 0.298, earnings_growth: null,
    trailing_pe: 20.25, debt_to_equity: 44.325 };

  it('shows stored fractions as percent and rupees as crore', () => {
    const get = Object.fromEntries(Object.values(fundamentalRows(row, null)).flat());
    expect(get['Market Cap (Cr)']).toBeCloseTo(1662878.48, 1);
    expect(get['ROE %']).toBeCloseTo(8.759);
    expect(get['Operating Margin %']).toBeCloseTo(11.22);
    expect(get['Revenue Growth %']).toBeCloseTo(29.8);
    expect(get['Earnings Growth %']).toBeNull();
    expect(get['Debt/Equity']).toBeCloseTo(0.443);
  });
});
