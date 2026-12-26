import { readFileSync } from 'node:fs';
import { describe, expect, it, vi } from 'vitest';

const chain = { value: {} as any };
vi.mock('../optionChainService', () => ({ fetchOptionChain: vi.fn(async () => ({ success: true, data: chain.value })) }));
vi.mock('../stockMapping', () => ({ getStockMapping: () => ({ symbol: 'X' }) }));

const { getFnOSignals } = await import('../fnoService');

// AF-20261221-17: these pages stated a direction that no test here supports.
const CLAIM = /bullish|bearish|defend|support|resistance|floor|magnet|rally|squeeze|reversion|smart money|capping|breakout/i;

describe('option positioning is described, never read as a direction', () => {
  it.each([
    ['Short Buildup', 'Long Buildup', 1.6],
    ['Long Buildup', 'Short Buildup', 0.4],
    ['Short Covering', 'Long Unwinding', 1.0],
  ])('getFnOSignals with calls %s, puts %s, put-call ratio %s', async (callBuiltup, putBuiltup, pcr) => {
    chain.value = {
      pcr,
      marketSentiment: { maxPain: 100, ivRank: 0, ivPercentile: 0 },
      optionChain: [
        { strikePrice: 100, callOi: 5, putOi: 1, callBuiltup, putBuiltup: 'No Conclusion' },
        { strikePrice: 110, callOi: 1, putOi: 5, callBuiltup: 'No Conclusion', putBuiltup },
      ],
    };
    const { success, signals } = await getFnOSignals('X');
    expect(success).toBe(true);
    expect(signals.length).toBeGreaterThanOrEqual(4);
    for (const s of signals) {
      expect(s.sentiment).toBe('neutral');
      expect(s.description).not.toMatch(CLAIM);
      expect(s.description).not.toMatch(/undefined|NaN/);
    }
  });

  it.each([
    'src/components/V1FnOSignals.tsx',
    'src/components/IndexFnoOverview.tsx',
    'src/components/MaxPainAlerts.tsx',
    'src/components/FnOIntelligenceCenter.tsx',
    'src/components/OptionChainView.tsx',
    'src/components/V1FnOMicrostructureWidget.tsx',
    'src/components/OptionsDeskPage.tsx',
    'src/components/V1OptionChain.tsx',
  ])('%s', (file) => {
    const claims = readFileSync(file, 'utf8').split('\n')
      .filter((l) => /(bullish|bearish|defending|(strong|support) floor|magnet|short-squeeze|smart money|(major|zones?) (support|resistance)|(support|resistance) zones?|OI (support|resistance))/i.test(l))
      .filter((l) => !/^\s*(\/\/|\*|import|<Magnet )/.test(l));
    expect(claims).toEqual([]);
  });
});
