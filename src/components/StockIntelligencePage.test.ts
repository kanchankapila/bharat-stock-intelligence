import { describe, expect, it, vi } from 'vitest';

// Every query is empty except the stored screener score, which carries a rating that must not reach the page.
vi.mock('../lib/trpc', () => ({ trpc: new Proxy({}, { get: (_t, name) => ({ useQuery: () => ({
  data: name === 'getStockScoreDetail' ? { score: { score: 87, classification: 'Strong Sell', confidence: 80, reasons: [] }, factors: { technical: 40 } } : undefined,
}) }) }) }));
vi.mock('./WhyThisPick', () => ({ WhyThisPick: () => null }));
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { fundamentalRows, OverviewTab } from './StockIntelligencePage';

describe('OverviewTab', () => {
  // Two ratings for one stock: the headline carries the main ranking's, so this card carries none.
  it('shows the screener and news inputs without a rating of their own', () => {
    const html = renderToStaticMarkup(createElement(OverviewTab, { symbol: 'X' }));
    expect(html).toContain('Screener and news inputs');
    expect(html).not.toMatch(/Sell|certainty|>87</);
  });
});

describe('fundamentalRows', () => {
  // Live RELIANCE row, 2026-12-29: the page printed "ROE % 0.09" and a market cap of 16,628,784,824,320 "Cr".
  const row = { market_cap: 16628784824320, return_on_equity: 0.08759, operating_margins: 0.1122, revenue_growth: 0.298, earnings_growth: null,
    trailing_pe: 20.25, debt_to_equity: 44.325 };

  it('shows stored fractions as percent and rupees as crore', () => {
    const get = Object.fromEntries(Object.values(fundamentalRows(row)).flat());
    expect(get['Market Cap (Cr)']).toBeCloseTo(1662878.48, 1);
    expect(get['ROE %']).toBeCloseTo(8.759);
    expect(get['Operating Margin %']).toBeCloseTo(11.22);
    expect(get['Revenue Growth %']).toBeCloseTo(29.8);
    expect(get['Earnings Growth %']).toBeNull();
    expect(get['Debt/Equity']).toBeCloseTo(0.443);
  });

  // computePiotroski is not the F-score: no year-on-year test, and its cash-versus-profit point is never earned.
  it('does not call our checklist the Piotroski score', () => {
    const labels = Object.values(fundamentalRows(row)).flat().map(([label]) => label);
    expect(labels).toContain('Accounts checklist (of 8)');
    expect(labels.join()).not.toMatch(/Piotroski/);
  });
});
