import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';

const holding = (id: number, symbol: string, notes: string | null) => ({
  id, symbol, notes, quantity: 10, buyPrice: 100, buyDate: '2026-12-01', sellDate: null, sector: null,
  currentPrice: 110, currentValue: 1100, pnl: 100, pnlPct: 10,
});
vi.mock('../lib/trpc', () => {
  const mutation = { useMutation: () => ({ mutate: () => {} }) };
  return { trpc: {
    useContext: () => ({}),
    getPortfolioInsights: { useQuery: () => ({ isLoading: false, data: {
      openHoldings: [holding(1, 'AAA', 'Hold until the results.'), holding(2, 'BBB', null)], closedHoldings: [], bySector: [], totals: null,
    } }) },
    deletePortfolioHolding: mutation, reopenPortfolioHolding: mutation,
  } };
});
const { PortfolioTrackerPage } = await import('./PortfolioTrackerPage');

describe('Portfolio page', () => {
  it('shows the saved note under its holding, and no empty row without one', () => {
    const html = renderToStaticMarkup(<PortfolioTrackerPage userId="u1" />);
    expect(html).toContain('BBB');
    expect(html).toContain('Hold until the results.');
    expect(html.match(/<tr/g)).toHaveLength(4); // heading, two holdings, one note
  });
});
