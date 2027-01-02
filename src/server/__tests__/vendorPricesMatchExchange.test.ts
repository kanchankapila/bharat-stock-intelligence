import { describe, expect, it, vi } from 'vitest';

vi.mock('../dbAsync', () => ({
  dbGet: vi.fn(async () => undefined), dbAll: vi.fn(async () => []),
  dbRun: vi.fn(async () => {}), dbExec: vi.fn(async () => {}),
}));

import { DATA_QUALITY_CHECKS } from '../dataQualityChecks';

const check = DATA_QUALITY_CHECKS.find(c => c.id === 'vendor-prices-match-exchange')!;
const result = (row: Record<string, unknown>) => check.evaluate(row, new Date('2027-01-02T00:00:00Z'));

// The rows are what the query returned when replayed on those days.
describe('vendor-prices-match-exchange (AF-20270102-09)', () => {
  it('fails on a day stored under the wrong date, and names the vendor', () => {
    const r = result({ trade_date: '2026-09-09', feeds: 6, compared: 6736, worst: 1291, differences: 'MoneyControl quotes: 1291 of 2173 (360ONE)' });
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('MoneyControl quotes: 1291 of 2173');
  });
  it('passes on the three quotes off on 28 December, but still shows them', () => {
    const r = result({ trade_date: '2026-12-28', feeds: 6, compared: 5065, worst: 3, differences: 'MoneyControl quotes: 3 of 2529 (HECPROJECT SELMC TARAPUR)' });
    expect(r.status).toBe('pass');
    expect(r.detail).toContain('HECPROJECT');
  });
  it('passes when every price agrees', () => {
    expect(result({ trade_date: '2027-01-01', feeds: 6, compared: 5057, worst: 0, differences: null }).status).toBe('pass');
  });
  it('does not pass when there was nothing to compare', () => {
    expect(result({ trade_date: null, feeds: 0, compared: 0, worst: 0 }).status).toBe('warn');
    expect(result({ trade_date: '2027-01-01', feeds: 0, compared: 0, worst: 0 }).status).toBe('warn');
  });
  it('judges the day it runs on, in time for that night\'s message', () => {
    expect(check.sql).toContain("(now() AT TIME ZONE 'UTC' - interval '17 hours')::date");
  });
});
