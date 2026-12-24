import { describe, expect, it } from 'vitest';
import { breakEvenWinRate, marketFindings, marketHeadline, stockFindings, summariseMoves } from './findings';

const moves = (falls: number, rises: number, size = 0.5) =>
  [...Array(falls).fill(-size), ...Array(rises).fill(size)];

describe('marketHeadline', () => {
  it('says whether most stocks went with the index or against it', () => {
    expect(marketHeadline(-0.96, summariseMoves(moves(60, 40)))).toBe('Nifty fell 1.0%, and most stocks fell with it');
    expect(marketHeadline(0.6, summariseMoves(moves(60, 40)))).toBe('Nifty rose 0.6%, but more stocks fell than rose');
    expect(marketHeadline(0.05, summariseMoves(moves(40, 60)))).toBe('Nifty was little changed, while more stocks rose than fell');
  });
  it('claims nothing about stocks it has no prices for', () => {
    expect(marketHeadline(-0.96, null)).toBe('Nifty fell 1.0%');
    expect(marketHeadline(null, null)).toBe('Today in the market');
  });
});

describe('marketFindings', () => {
  const flow = (recent: number, before: number) =>
    [...Array(10).fill(recent), ...Array(10).fill(before)].map((fii_net, i) => ({ date: `d${i}`, fii_net }));
  const titles = (x: Parameters<typeof marketFindings>[0]) => marketFindings(x).map(f => f.title);

  it('returns nothing when no data has arrived', () => {
    expect(marketFindings({})).toEqual([]);
  });
  it('separates a broad shallow fall from a deep one', () => {
    expect(titles({ moves: summariseMoves(moves(65, 35, 0.4)) })).toEqual(['The fall was broad, not deep']);
    expect(titles({ moves: summariseMoves(moves(80, 20, 2)) })).toEqual(['The fall was broad and deep']);
    expect(titles({ moves: summariseMoves(moves(51, 49)) })).toEqual(['Winners and losers were nearly even']);
  });
  it('compares the last ten sessions of foreign flow with the ten before', () => {
    expect(titles({ flows: flow(100, 1000) })).toEqual(['Foreign buying has slowed']);
    expect(titles({ flows: flow(-100, 1000) })).toEqual(['Foreign funds have turned to selling']);
    expect(titles({ flows: flow(500, -1000) })).toEqual(['Foreign funds have turned to buying']);
    expect(titles({ flows: flow(-900, -1000) })).toEqual(['Foreign funds keep selling']);
  });
  it('needs twenty sessions with a value, and does not read a gap as zero', () => {
    expect(marketFindings({ flows: flow(100, 1000).slice(0, 15) })).toEqual([]);
    expect(marketFindings({ flows: flow(100, 1000).map((f, i) => (i === 3 ? { ...f, fii_net: null } : f)) })).toEqual([]);
  });
  it('reads VIX against the direction of the index', () => {
    expect(titles({ niftyPct: -1, vixPct: -3 })).toEqual(['Nobody rushed for protection']);
    expect(titles({ niftyPct: -1, vixPct: 6 })).toEqual(['Traders paid up for protection']);
  });
  it('places the index against its own averages', () => {
    const [f] = marketFindings({ trend: { distPct: 5.26, fromHighPct: -4 } });
    expect(f).toEqual({ title: 'The long trend still points up', text: 'Nifty is 5.3% above its 200-day average and 4.0% below its one-year high.' });
  });
});

describe('breakEvenWinRate', () => {
  it('is the win rate at which target gains pay for stop losses and costs', () => {
    // win 9.7, lose 8.08 after 0.5 costs -> 8.08 / 17.78
    expect(breakEvenWinRate(341.1, 315.26, 375.9, 0.5)).toBeCloseTo(0.4544, 3);
  });
  it('is unknown for levels the price has already passed', () => {
    expect(breakEvenWinRate(300, 315.26, 375.9, 0.5)).toBeNull();
    expect(breakEvenWinRate(341, 315.26, 342, 0.5)).toBeNull();
    expect(breakEvenWinRate(null, 315.26, 375.9, 0.5)).toBeNull();
  });
});

describe('stockFindings', () => {
  const base = { price: 341.1, sma50: 349.4, sma200: 323.85, rsi: 43 };
  it('sorts each fact by which way it leans', () => {
    const f = stockFindings({ ...base, bullish: 17, bearish: 37, foreign: [24.93, 26.04, 27.71, 28.54], sectorRet21d: -3.6 });
    expect(f.forIt.map(x => x.title)).toEqual(['Above its long-term average', 'Foreign funds are adding']);
    expect(f.against.map(x => x.title)).toEqual(['Weak over recent weeks', 'More screeners are bearish', 'Its sector is weak']);
  });
  it('never invents a reason from missing data', () => {
    expect(stockFindings({})).toEqual({ forIt: [], against: [], verdict: { title: 'Not enough data for a view', text: 'We hold too little on this stock to weigh it up.' } });
  });
  it('says the evidence is split when a Buy rating has as much against it as for it', () => {
    expect(stockFindings({ ...base, rating: 'Strong Buy', score: 85.9, bullish: 17, bearish: 37 }).verdict.title)
      .toBe('Rated Strong Buy, but the evidence is split');
    expect(stockFindings({ price: 110, sma50: 105, sma200: 100, rating: 'Buy', score: 80, bullish: 30, bearish: 5 }).verdict.title)
      .toBe('Rated Buy, and most of the evidence agrees');
    expect(stockFindings({ ...base, rating: 'Hold', score: 55 }).verdict.title).toBe('Rated Hold: no call either way');
  });
});
