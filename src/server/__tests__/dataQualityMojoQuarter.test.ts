import { describe, it, expect } from 'vitest';
import { DATA_QUALITY_CHECKS } from '../dataQualityChecks';

/**
 * AF-20261203-05: the fetcher's 90-day skip left the Sep-2026 quarter on 7 symbols a month after the results season,
 * while the fetched_at freshness check stayed green. This one asks whether the newest filed quarter actually arrived.
 */
const check = () => DATA_QUALITY_CHECKS.find(c => c.id === 'marketsmojo-latest-quarter-coverage')!;
const NOW = new Date('2026-12-04T12:00:00+05:30');
const status = (row: Record<string, any> | undefined) => check().evaluate(row, NOW).status;

describe('marketsmojo-latest-quarter-coverage', () => {
  it('warns when companies have filed a quarter the table does not hold', () => {
    expect(status({ quarter: '2026-09-30', filed: 1650, stored: 7 })).toBe('warn');
  });

  it('warns when there is nothing to compare', () => {
    expect(status(undefined)).toBe('warn');
    expect(status({ quarter: null, filed: 0, stored: 0 })).toBe('warn');
  });

  it('passes when most filers are stored', () => {
    expect(status({ quarter: '2026-09-30', filed: 1650, stored: 1580 })).toBe('pass');
  });

  it('compares exchange filings with the stored quarter label', () => {
    expect(check().sql).toMatch(/nse_results_filings/);
    expect(check().sql).toMatch(/marketsmojo_financials_history/);
    expect(check().sql).toMatch(/period_label/);
  });
});
