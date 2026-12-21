import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';

vi.mock('../lib/trpc', () => ({
  trpc: {
    getOptionsIntelligence: {
      useQuery: () => ({
        data: [2.0, 1.2, 0.8, 0.3].map((pcr, i) => ({ symbol: `S${i}`, expiry: '2026-12-29', pcr, market_pcr: 1, total_call_oi: 10, total_put_oi: 20 })),
        isLoading: false, error: null, refetch: vi.fn(),
      }),
    },
    runPcrFetch: { useMutation: () => ({ mutate: vi.fn(), isPending: false }) },
  },
}));

import OptionsIntelligence from './OptionsIntelligence';

describe('OptionsIntelligence', () => {
  it('shows the put-call ratio without calling a direction, which testing did not support', () => {
    const html = renderToStaticMarkup(<OptionsIntelligence />);
    expect(html).toContain('2.00');
    expect(html).toContain('0.30');
    expect(html).not.toMatch(/bullish|bearish|oversold|overbought/i);
    expect(html).not.toMatch(/v1-card-(up|down)|text-(emerald|rose|orange)-/);
  });
});
