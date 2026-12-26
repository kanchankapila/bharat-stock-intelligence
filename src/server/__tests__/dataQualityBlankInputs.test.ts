import { describe, it, expect } from 'vitest';
import { DATA_QUALITY_CHECKS } from '../dataQualityChecks';

// AF-20261227-13/-15/-16: each of these inputs was blank for months while every freshness check was green.
const status = (id: string, row: Record<string, unknown>) => {
  const check = DATA_QUALITY_CHECKS.find((c) => c.id === id);
  expect(check, id).toBeDefined();
  return check!.evaluate(row, new Date());
};

describe('inputs that went blank without an alarm', () => {
  it('names the sector labels that get no global correlation', () => {
    const r = status('sector-inputs-complete', { total: 2300, no_label: 2, no_corr: 775, labels: 'Real Estate, Utilities' });
    expect(r.status).toBe('warn');
    expect(r.detail).toContain('Real Estate');
    expect(status('sector-inputs-complete', { total: 2300, no_label: 2, no_corr: 2, labels: 'Unknown' }).status).toBe('pass');
    expect(status('sector-inputs-complete', { total: 2300, no_label: 60, no_corr: 60, labels: 'Unknown' }).status).toBe('warn');
    expect(status('sector-inputs-complete', { total: 0 }).status).toBe('warn');
  });

  it('warns when the first months of the rebuilt feature window are blank', () => {
    expect(status('feature-store-long-windows', { total: 40000, filled: 400 }).status).toBe('warn');
    expect(status('feature-store-long-windows', { total: 40000, filled: 35600 }).status).toBe('pass');
  });

  it('warns when stored global returns are blank although the close is there', () => {
    expect(status('macro-returns-not-blank', { blank: 91, total: 420 }).status).toBe('warn');
    expect(status('macro-returns-not-blank', { blank: 0, total: 420 }).status).toBe('pass');
  });
});
