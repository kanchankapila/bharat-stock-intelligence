import { describe, it, expect } from 'vitest';
import { classifyScreener } from '../confluenceEngine';

// 2026-12-27: a word inside the name ('breakout', 'profit growth', 'macd cross') decided the direction, so 55
// bearish screeners, 6,113 memberships, added to the conviction score instead of taking away.
describe('classifyScreener direction', () => {
  it.each([
    ['Negative Breakout First Support', 'et_marketstats'],
    ['RSI Power Breakdown', 'MoneyControl'],
    ['MACD Crossover below Signal Line', 'Trendlyne'],
    ['Quarterly Profit Growth YoY less than Industry Profit Growth YoY', 'Trendlyne'],
    ['Bearish Harami (Bearish Reversal)', 'Trendlyne'],
  ])('%s is bearish', (name, source) => {
    expect(classifyScreener(`t-${name}`, name, source).sentiment).toBe('bearish');
  });

  it.each(['Positive Breakout First Resistance', 'Golden Cross', '52 Week High', 'Bullish Harami (Bullish Reversal)'])(
    '%s stays bullish', (name) => {
      expect(classifyScreener(`t-${name}`, name, 'Trendlyne').sentiment).toBe('bullish');
    });
});
