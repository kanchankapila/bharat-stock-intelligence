import { describe, expect, it, vi } from 'vitest';

vi.mock('../lib/trpc', () => ({ trpc: {} }));
import { keyMetrics } from './MCStockInfoPanel';

describe('keyMetrics', () => {
  // Live TCS row, 2026-12-29. Trade Brains answers 403, so the page showed a dash for a return on equity we store.
  const row = { return_on_equity: 0.45573, debt_to_equity: 9.83, current_ratio: 2.479, dividend_yield: 1.94, trailing_pe: 17.35, price_to_book: 7.53, eps_ttm: 142.66 };

  it('falls back to our stored figures in the units of the page', () => {
    const k = keyMetrics(null, row);
    expect(k.roe).toBeCloseTo(45.57);
    expect(k.debt_equity).toBeCloseTo(0.1);
    expect(k).toMatchObject({ divyield: 1.94, current_ratio: 2.48, pe: 17.35, pb: 7.53, eps: 142.66 });
  });

  it('keeps the vendor figure when there is one and shows nothing when neither has it', () => {
    expect(keyMetrics({ keyMetrics: { roe: 40, pe: null } }, row)).toMatchObject({ roe: 40, pe: 17.35 });
    expect(keyMetrics(null, null).roe).toBeUndefined();
    expect(keyMetrics(null, { return_on_equity: null }).roe).toBeUndefined();
  });
});
