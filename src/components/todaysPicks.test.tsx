import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';

const seen: any[] = [];
vi.mock('../lib/trpc', () => ({
  trpc: { getTechnicalConfluenceSignals: { useQuery: (input: any) => { seen.push(input); return { data: [], isLoading: false, error: null, refetch: vi.fn() }; } } },
}));

import { TodaysPicks } from './TodaysPicks';

describe("Today's Picks asks for the latest scan, not the browser's calendar date", () => {
  it('sends no date, so the server falls back to MAX(date) of technical_signals', () => {
    renderToStaticMarkup(<MemoryRouter><TodaysPicks /></MemoryRouter>);
    expect(seen.length).toBeGreaterThan(0);
    expect(seen[0].date).toBeUndefined();
  });
});
