import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const api = vi.hoisted(() => ({ list: {} as any }));
vi.mock('../../lib/trpc', () => ({ trpc: {
  getShortlist: { useQuery: () => ({ isLoading: false, isError: false, ...api.list }) },
  getRecentCloseSeries: { useQuery: () => ({ data: undefined }) },
} }));
const { ShortlistPanel } = await import('./ShortlistPanel');
const draw = (props = {}) => renderToStaticMarkup(<MemoryRouter><ShortlistPanel {...props} /></MemoryRouter>);
const place = (symbol: string, over = {}) => ({ symbol, sector: 'IT', timeframe: 'SWING', joined: '2026-12-31', isNew: true, day: 1, days: 5, stop: 95, target: 110,
  rank: 3, of: 946, livePrice: 100, changePct: 1, sinceJoinedPct: null, notes: [], planEvents: [], reason: null, entryLow: 99, entryHigh: 101,
  screenersJson: null, screenerCount: null, engineCoverage: null, score: 80, tradeFacts: null, ...over });
const data = (over = {}) => ({ session: '2026-12-31', rankedFor: '2026-12-31', upToDate: true, record: null, sameDay: [], places: [
  place('OLDONE', { isNew: false, day: 3, sinceJoinedPct: -2.5, rank: 40, notes: ['No longer ranked a Buy (40th of 946)'] }), place('NEWONE')], ...over });

describe('ShortlistPanel', () => {
  beforeEach(() => { api.list = { data: data() }; });

  it('separates new from running, by rank, with the notes and the result', () => {
    const html = draw();
    expect(html.indexOf('New today')).toBeLessThan(html.indexOf('NEWONE'));
    expect(html.indexOf('NEWONE')).toBeLessThan(html.indexOf('Still running'));
    expect(html.indexOf('Still running')).toBeLessThan(html.indexOf('OLDONE'));
    for (const t of ['3rd of 946', '3 of 5', '−2.50%', 'No longer ranked a Buy (40th of 946)', 'No result yet']) expect(html).toContain(t);
    expect(html).not.toContain('Strong');
    expect(html).not.toContain('Today only');
  });

  it('shows the stop and target prices and how far they are', () => {
    expect(draw()).toMatch(/95\.00<span[^>]*>−5\.0%/);
    expect(draw()).toMatch(/110\.00<span[^>]*>\+10\.0%/);
  });

  it('gives the reason and the entry range only where asked', () => {
    api.list = { data: data({ places: [place('A', { reason: '[{"name":"Strength","sentiment":"bullish"}]' })] }) };
    expect(draw()).not.toContain('Strength');
    expect(draw({ detailed: true })).toContain('Strength (bullish)');
    expect(draw({ detailed: true })).toContain('Entry between ₹99.00 and ₹101.00');
  });

  it('keeps same-day calls apart', () => {
    api.list = { data: data({ sameDay: [{ symbol: 'DAYCALL', rank: 7, of: 946, entry: 10, stopLoss: 9, target: 12, executionWarning: null }] }) };
    const html = draw();
    expect(html.indexOf('OLDONE')).toBeLessThan(html.indexOf('Today only'));
    expect(html.indexOf('Today only')).toBeLessThan(html.indexOf('DAYCALL'));
  });

  it('says when the list is old, missing, empty or did not load', () => {
    api.list = { data: data({ upToDate: false, rankedFor: '2027-01-01' }) };
    expect(draw()).toContain('was not updated for Friday, 1 January');
    api.list = { data: data({ session: null, upToDate: false, places: [] }) };
    expect(draw()).toContain('has not been made yet');
    api.list = { data: data({ places: [] }) };
    expect(draw()).toContain('No stock is on the list.');
    api.list = { data: undefined, isError: true };
    expect(draw()).toContain('did not load');
  });
});
