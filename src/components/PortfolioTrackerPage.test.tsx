import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';

const holding = (id: number, symbol: string, notes: string | null, status: object | null = null) => ({
  id, symbol, notes, status, quantity: 10, buyPrice: 100, buyDate: '2026-12-01', sellDate: null, sector: null,
  currentPrice: 110, currentValue: 1100, pnl: 100, pnlPct: 10,
});
const STATUS = vi.hoisted(() => ({ facts: ['Results to Sep 2026.'], against: ['Results are close.'], unchecked: ['price levels'], newResultsSinceNote: true }));
vi.mock('../lib/trpc', () => {
  const mutation = { useMutation: () => ({ mutate: () => {} }) };
  return { trpc: {
    useContext: () => ({}),
    getPortfolioInsights: { useQuery: () => ({ isLoading: false, data: {
      openHoldings: [holding(1, 'AAA', 'Hold until the results.', STATUS), holding(2, 'BBB', null), holding(3, 'CCC', null, { ...STATUS, against: [] }), holding(4, 'DDD', null, { ...STATUS, against: [], unchecked: [] })], closedHoldings: [], bySector: [], totals: null,
    } }) },
    deletePortfolioHolding: mutation, reopenPortfolioHolding: mutation,
  } };
});
const { PortfolioTrackerPage } = await import('./PortfolioTrackerPage');

describe('Portfolio page', () => {
  it('shows the automatic status and the saved note under each holding', () => {
    const html = renderToStaticMarkup(<PortfolioTrackerPage userId="u1" />);
    expect(html).toContain('BBB');
    expect(html).toContain('Hold until the results.');
    for (const text of ['Results to Sep 2026.', 'Results are close.', 'Could not check: price levels', 'New results have come out since this note was written']) expect(html).toContain(text);
    expect(html).toContain('Automatic update unavailable');
    expect(html.match(/None of these checks stands against/g)).toHaveLength(1); // DDD only: CCC has a check that could not run
  });
});
