import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';

const combo = { filters: ['A', 'B'], win_rate: 0.8, avg_return: 2, sample_count: 40 };
const { tab } = vi.hoisted(() => ({ tab: { value: 'ai' } }));
vi.mock('react', async importOriginal => {
  const actual = await importOriginal<typeof import('react')>();
  const useState = (init: unknown) => actual.useState(init === 'screener' ? tab.value : init);
  return { ...actual, useState, default: { ...actual, useState } };
});
vi.mock('../lib/trpc', () => ({
  trpc: new Proxy({}, {
    get: (_t, name: string) => ({
      useQuery: () => ({
        isLoading: false, refetch: () => undefined,
        data: name.includes('Combinations') ? { optimal_combinations: [combo, { ...combo, avg_return: -1.5 }] }
          : name === 'getLiveScreenerIntradaySignals' ? { asOf: null, stocks: [] } : name.includes('Runs') ? [] : undefined,
      }),
    }),
  }),
}));

vi.stubGlobal('document', { visibilityState: 'visible' });
const { LiveMarketScreener } = await import('./LiveMarketScreener');

describe('LiveMarketScreener does not turn a gross win rate into a call', () => {
  it.each(['ai', 'intraday'])('%s tab labels every combination as unproven', value => {
    tab.value = value;
    const html = renderToStaticMarkup(<LiveMarketScreener />);
    expect(html).toContain('Unproven');
    expect(html).not.toMatch(/STRONG BUY|STRONG \(AI\)|BULLISH/);
    expect(html).not.toContain('+-');
  });
});
