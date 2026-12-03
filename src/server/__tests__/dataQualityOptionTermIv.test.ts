import { describe, it, expect } from 'vitest';
import { DATA_QUALITY_CHECKS } from '../dataQualityChecks';

/**
 * AF-20261203-04: next_expiry_iv / iv_term_slope were NULL for every symbol from 2026-10-01 because the fetcher guessed
 * a holiday-shifted expiry and swallowed the miss. This check is what would have said so in October.
 */
const check = () => DATA_QUALITY_CHECKS.find(c => c.id === 'option-term-iv-coverage')!;
const NOW = new Date('2026-12-04T12:00:00+05:30');
const status = (row: Record<string, any> | undefined) => check().evaluate(row, NOW).status;

describe('option-term-iv-coverage', () => {
  it('warns when there is no row for the latest date', () => {
    expect(status(undefined)).toBe('warn');
    expect(status({ last_date: '2026-12-03', n: 0, iv: 0 })).toBe('warn');
  });

  it('warns when the term-structure leg left the latest date empty or nearly empty', () => {
    expect(status({ last_date: '2026-12-03', n: 222, iv: 0 })).toBe('warn');
    expect(status({ last_date: '2026-12-03', n: 222, iv: 40 })).toBe('warn');
  });

  it('passes on healthy coverage', () => {
    expect(status({ last_date: '2026-12-03', n: 222, iv: 200 })).toBe('pass');
  });

  it('reads the real column from the latest date of stock_option_features', () => {
    const sql = check().sql;
    expect(sql).toMatch(/next_expiry_iv/);
    expect(sql).toMatch(/stock_option_features/);
    expect(sql).toMatch(/MAX\(date\)/i);
  });
});
