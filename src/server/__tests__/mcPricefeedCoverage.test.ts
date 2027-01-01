import { describe, expect, it, vi } from 'vitest';

vi.mock('../dbAsync', () => ({
  dbGet: vi.fn(async () => undefined), dbAll: vi.fn(async () => []),
  dbRun: vi.fn(async () => {}), dbExec: vi.fn(async () => {}),
}));

import { DATA_QUALITY_CHECKS } from '../dataQualityChecks';

const status = (row: Record<string, unknown>) =>
  DATA_QUALITY_CHECKS.find(c => c.id === 'mc-pricefeed-daily-coverage')!.evaluate(row, new Date('2027-01-02T00:00:00Z')).status;

const sql = DATA_QUALITY_CHECKS.find(c => c.id === 'mc-pricefeed-daily-coverage')!.sql;

describe('mc-pricefeed-daily-coverage (AF-20270102-08)', () => {
  it('fails on the lost run of 18 December', () => {
    expect(status({ trade_date: '2026-12-18', traded: 2573, missing: 2573, newly: 2546 })).toBe('fail');
  });
  it('still fails on a second lost night, when nothing is new', () => {
    expect(status({ trade_date: '2026-12-21', traded: 2577, missing: 2577, newly: 0 })).toBe('fail');
  });
  it('fails on the night a stock drops out, because the nightly message leaves out warnings', () => {
    expect(status({ trade_date: '2026-12-08', traded: 2578, missing: 37, newly: 2, symbols: 'AAA BBB' })).toBe('fail');
  });
  it('stays quiet about stocks that were already missing', () => {
    expect(status({ trade_date: '2027-01-01', traded: 2570, missing: 17, newly: 0 })).toBe('pass');
  });
  it('warns when there is no closing file to judge against', () => {
    expect(status({ trade_date: null, traded: 0, missing: 0, newly: 0 })).toBe('warn');
  });
  it('judges the day it runs on, in time for that night\'s message', () => {
    expect(sql).toContain("(now() AT TIME ZONE 'UTC' - interval '17 hours')::date");
  });
});
