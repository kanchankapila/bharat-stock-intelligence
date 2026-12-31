import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';

const riskInput = vi.hoisted(() => vi.fn());
vi.mock('../lib/trpc', () => ({ trpc: {
  getShortlist: { useQuery: () => ({ isLoading: false, isError: false, data: { session: '2026-12-31', rankedFor: '2026-12-31', upToDate: true, record: null, sameDay: [], places: [{
    symbol: 'RELIANCE', sector: 'Energy', timeframe: 'SWING', joined: '2026-12-31', isNew: true, day: 1, days: 5, stop: 2735, target: 2910, rank: 12, of: 946, livePrice: 2812.4,
    changePct: 1.2, sinceJoinedPct: null, notes: ['Do not enter: at the upper price band', 'News since it joined: SEBI order against promoter entity'], planEvents: [], reason: 'above its 200-day average',
    entryLow: 2780, entryHigh: 2820, screenersJson: null, screenerCount: null, engineCoverage: 4, score: 82.4,
    tradeFacts: { rise: { date: '2026-10-17', stockPct: 5.2, marketPct: 0.5, liquid: true, recentResults: false, resultsReadTo: '2026-10-16' } },
  }] } }) },
  getRecentCloseSeries: { useQuery: () => ({ data: undefined }) },
  getBuyBookRisk: { useQuery: (input: unknown) => { riskInput(input); return { isLoading: false, isError: false, data: { names: 1, excluded: [], sessions: 120, beta: 1.31, annualVolPct: 24.5,
    avgPairCorr: null, maxDrawdownPct: -9.4, sectorWeights: [{ sector: 'Energy', weightPct: 100 }], weighting: 'equal' } }; } },
} }));
const { HighConvictionPage } = await import('./HighConvictionPage');
const html = renderToStaticMarkup(<MemoryRouter><HighConvictionPage /></MemoryRouter>);

describe('Best Picks', () => {
  it('shows the Shortlist with reasons, entry range and warnings', () => {
    for (const t of ['RELIANCE', '12th of 946', 'above its 200-day average', 'Do not enter: at the upper price band', 'SEBI order against promoter entity',
      'Rose 4.7 points more than the average stock on 2026-10-17, no recent results']) expect(html).toContain(t);
  });
  it('reads the same stocks as one book (AF-20261119-12)', () => {
    expect(riskInput).toHaveBeenCalledWith({ symbols: ['RELIANCE'], sectors: { RELIANCE: 'Energy' } });
    for (const t of ['The list as one book', 'not a track record', '1.31', 'Moves more than the market', 'Above the ranker']) expect(html).toContain(t);
  });
  it('claims no proven setup and no probability', () => {
    expect(html).toContain('It is not a probability');
    expect(html).not.toMatch(/validated|Strong Buy/i);
  });
});
