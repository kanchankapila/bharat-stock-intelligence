import { describe, expect, it } from 'vitest';
import { normalizeMarketIndexQuote } from './StrategyIntelligence';

describe('normalizeMarketIndexQuote', () => {
  it('keeps unavailable spot values unavailable instead of turning them into zero', () => {
    expect(normalizeMarketIndexQuote({ value: null, change: null, changePct: null })).toEqual({
      value: null,
      change: null,
      changePct: null,
      stale: true,
    });
  });

  it('preserves finite quotes while retaining the provider stale flag', () => {
    expect(normalizeMarketIndexQuote({ value: 24800, change: 120, changePct: 0.49, stale: true })).toEqual({
      value: 24800,
      change: 120,
      changePct: 0.49,
      stale: true,
    });
  });
});
