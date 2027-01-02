import { describe, expect, it } from 'vitest';
import { dividendText, growthFigures, keyMetrics } from './keyMetrics';

describe('keyMetrics', () => {
  // Live TCS row, 2026-12-29.
  const row = { return_on_equity: 0.45573, debt_to_equity: 9.83, current_ratio: 2.479, dividend_yield: 1.94, trailing_pe: 17.35, price_to_book: 7.53, eps_ttm: 142.66 };

  it('gives our stored figures in the units of the page', () => {
    const k = keyMetrics(row);
    expect(k.roe).toBeCloseTo(45.57);
    expect(k.debt_equity).toBeCloseTo(0.1);
    expect(k).toMatchObject({ divyield: '1.94%', current_ratio: 2.48, pe: 17.35, pb: 7.53, eps: 142.66 });
  });

  it('names a special dividend apart', () => {
    expect(dividendText({ dividend_yield: 2.62, dividend_special: 1.83 })).toBe('2.62% + 1.83% special');
    expect(dividendText({ dividend_yield: 0, dividend_special: 0 })).toBe('0.00%');
    expect(dividendText({ dividend_yield: null, dividend_special: 0 })).toBeUndefined();
  });

  it('shows nothing when we hold no figure', () => {
    expect(keyMetrics(null).roe).toBeUndefined();
    expect(keyMetrics({ return_on_equity: null }).roe).toBeUndefined();
  });

  it('gives growth as percent and leaves out what we do not hold', () => {
    expect(growthFigures({ revenue_growth: 0.147, earnings_growth: -0.05 })).toEqual([
      { label: 'Revenue Growth', value: 14.7 }, { label: 'Earnings Growth', value: -5 },
    ]);
    expect(growthFigures({ revenue_growth: null, earnings_growth: 0 })).toEqual([{ label: 'Earnings Growth', value: 0 }]);
    expect(growthFigures(null)).toEqual([]);
  });
});
