import { describe, expect, it } from 'vitest';
import { normalizeMarketLabCells } from './MarketLabPage';
import { normalizeMarketLabSectorHistory } from './MarketLabResearchPanels';
import { deriveSmcAnnotations, normalizeSmcOhlcBars, type SmcOhlcBar } from './marketLabSmc';

describe('normalizeMarketLabCells', () => {
  it('omits rows without a real market cap and session move', () => {
    expect(normalizeMarketLabCells({
      item: [
        { id: 'bank', shortname: 'Banks', mktcap: '2,000', percentchange: '1.25' },
        { id: 'no-cap', shortname: 'No cap', mktcap: null, percentchange: '0.5' },
        { id: 'no-move', shortname: 'No move', mktcap: '500', percentchange: null },
        { id: 'bad-move', shortname: 'Bad move', mktcap: '300', percentchange: 'n/a' },
      ],
    })).toEqual([
      { key: 'bank', name: 'Banks', mktcap: 2000, changePct: 1.25 },
    ]);
  });

  it('returns no tiles for an absent or malformed payload', () => {
    expect(normalizeMarketLabCells(null)).toEqual([]);
    expect(normalizeMarketLabCells({ item: 'not-an-array' })).toEqual([]);
  });
});

describe('deriveSmcAnnotations', () => {
  it('sorts valid bars and applies the requested history window', () => {
    const bars: SmcOhlcBar[] = [
      { time: 3, open: 12, high: 13, low: 11, close: 12 },
      { time: 1, open: 10, high: 11, low: 9, close: 10 },
      { time: 2, open: 11, high: 12, low: 10, close: 11 },
    ];

    expect(normalizeSmcOhlcBars(bars, 2).map(bar => bar.time)).toEqual([2, 3]);
  });

  it('marks a three-candle fair-value gap at its confirmation bar', () => {
    const bars: SmcOhlcBar[] = [
      { time: 1, open: 10, high: 11, low: 9, close: 10 },
      { time: 2, open: 11, high: 12, low: 10, close: 11 },
      { time: 3, open: 14, high: 15, low: 13, close: 14 },
    ];

    expect(deriveSmcAnnotations(bars)).toContainEqual({
      kind: 'FVG',
      direction: 'bullish',
      time: 3,
      price: 13,
      zone: { low: 11, high: 13 },
    });
  });

  describe('normalizeMarketLabSectorHistory', () => {
    it('selects one stored date, parses numeric strings, and ranks by net score', () => {
      expect(normalizeMarketLabSectorHistory([
        { sector: 'Banks', date: '2026-12-01', net_score: '-2.5', bull_count: '3', bear_count: '6' },
        { sector: 'Energy', date: '2026-12-01', net_score: 4.25, bull_count: 7, bear_count: 2 },
        { sector: 'IT', date: '2026-11-30', net_score: 9, bull_count: 8, bear_count: 1 },
        { sector: 'Unknown', date: '2026-12-01', net_score: 'n/a' },
      ], '2026-12-01')).toEqual([
        { sector: 'Energy', netScore: 4.25, bullCount: 7, bearCount: 2, breadthScore: null },
        { sector: 'Banks', netScore: -2.5, bullCount: 3, bearCount: 6, breadthScore: null },
      ]);
    });
  });

  it('does not mark a structure break until a two-bar pivot is confirmed', () => {
    const bars: SmcOhlcBar[] = [
      { time: 1, open: 9, high: 10, low: 8, close: 9 },
      { time: 2, open: 10, high: 11, low: 9, close: 10 },
      { time: 3, open: 13, high: 14, low: 12, close: 13 },
      { time: 4, open: 11, high: 12, low: 10, close: 11 },
      { time: 5, open: 12, high: 13, low: 11, close: 12 },
      { time: 6, open: 14, high: 16, low: 13, close: 15 },
    ];

    expect(deriveSmcAnnotations(bars.slice(0, 5)).some(annotation => annotation.kind === 'BOS')).toBe(false);
    expect(deriveSmcAnnotations(bars)).toContainEqual({
      kind: 'BOS',
      direction: 'bullish',
      time: 6,
      price: 15,
    });
  });

  it('ignores malformed OHLC bars rather than deriving gaps from them', () => {
    const bars: SmcOhlcBar[] = [
      { time: 1, open: 10, high: 11, low: 9, close: 10 },
      { time: 2, open: 10, high: 9, low: 11, close: 10 },
      { time: 3, open: 14, high: 15, low: 13, close: 14 },
    ];

    expect(deriveSmcAnnotations(bars)).toEqual([]);
  });

  it('marks bearish fair-value gaps and confirmed bearish structure breaks', () => {
    const gapBars: SmcOhlcBar[] = [
      { time: 1, open: 14, high: 15, low: 13, close: 14 },
      { time: 2, open: 13, high: 14, low: 12, close: 13 },
      { time: 3, open: 10, high: 11, low: 9, close: 10 },
    ];
    const structureBars: SmcOhlcBar[] = [
      { time: 1, open: 10, high: 12, low: 9, close: 11 },
      { time: 2, open: 9, high: 11, low: 8, close: 9 },
      { time: 3, open: 7, high: 8, low: 5, close: 6 },
      { time: 4, open: 8, high: 10, low: 7, close: 9 },
      { time: 5, open: 9, high: 11, low: 8, close: 10 },
      { time: 6, open: 6, high: 7, low: 3, close: 4 },
    ];

    expect(deriveSmcAnnotations(gapBars)).toContainEqual({
      kind: 'FVG',
      direction: 'bearish',
      time: 3,
      price: 11,
      zone: { low: 11, high: 13 },
    });
    expect(deriveSmcAnnotations(structureBars)).toContainEqual({
      kind: 'BOS',
      direction: 'bearish',
      time: 6,
      price: 4,
    });
    expect(deriveSmcAnnotations(structureBars)).toContainEqual({
      kind: 'OB',
      direction: 'bearish',
      time: 5,
      price: 9.5,
      zone: { low: 8, high: 11 },
    });
  });
});
