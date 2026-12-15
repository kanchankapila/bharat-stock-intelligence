import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({
  auth: { currentUser: null as { uid: string } | null },
  useMutation: vi.fn(() => ({ mutate: vi.fn(), isPending: false, error: null })),
  useQuery: vi.fn(() => ({ data: undefined, error: null, refetch: vi.fn() })),
}));

vi.mock('../lib/firebase', () => ({ auth: mocks.auth }));
vi.mock('firebase/auth', () => ({ onAuthStateChanged: vi.fn(() => () => {}) }));
vi.mock('../lib/trpc', () => ({
  trpc: {
    runFactorBacktest: { useMutation: mocks.useMutation },
    getFactorBacktestStatus: { useQuery: mocks.useQuery },
  },
}));

import { FactorBacktestLab, normalizeMarketIndexQuote } from './StrategyIntelligence';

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

  describe('FactorBacktestLab access', () => {
    it('does not offer the admin queue action to signed-out visitors', () => {
      const html = renderToStaticMarkup(createElement(FactorBacktestLab));

      expect(html).toContain('Sign in with an admin account to queue this run.');
      expect(html).toMatch(/<button[^>]*disabled=""[^>]*>.*?Run factor test/s);
    });
  });
});
