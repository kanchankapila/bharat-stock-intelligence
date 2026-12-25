import { describe, it, expect } from 'vitest';
import { DATA_QUALITY_CHECKS } from '../dataQualityChecks';

// AF-20261118-06: 52 MoneyControl codes were shared by two active stocks, and every MC fetcher booked one
// company's corporate actions under both. The check must FAIL on a shared code and pass on none.
describe('nse-stocks-mcsymbol-unique', () => {
  const check = DATA_QUALITY_CHECKS.find((c) => c.id === 'nse-stocks-mcsymbol-unique')!;

  it('exists and fails when an active code is shared', () => {
    expect(check).toBeDefined();
    const r = check.evaluate({ shared: 2, codes: 'MR, LC03' }, new Date());
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('MR, LC03');
  });

  it('passes when no code is shared', () => {
    expect(check.evaluate({ shared: 0, codes: '' }, new Date()).status).toBe('pass');
  });
});

// AF-20261119-11: three Trendlyne ids (2668, 220, 2492906) were carried by two active stocks each.
describe('nse-stocks-tlid-unique', () => {
  const check = DATA_QUALITY_CHECKS.find((c) => c.id === 'nse-stocks-tlid-unique')!;

  it('exists and fails when an active tlid is shared', () => {
    expect(check).toBeDefined();
    const r = check.evaluate({ shared: 3, ids: '220, 2492906, 2668' }, new Date());
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('2668');
  });

  it('passes when no tlid is shared', () => {
    expect(check.evaluate({ shared: 0, ids: '' }, new Date()).status).toBe('pass');
  });
});

// AF-20261203-18: MoneyControl logged a new open episode per symbol per day (401,625 open rows in 7,623 pairs).
describe('screener-history-log-open-episodes-unique', () => {
  const check = DATA_QUALITY_CHECKS.find((c) => c.id === 'screener-history-log-open-episodes-unique')!;

  it('fails when a pair holds more than one open episode', () => {
    expect(check).toBeDefined();
    const r = check.evaluate({ pairs: 7623, worst: 110, sources: 'moneycontrol' }, new Date());
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('7623');
    expect(r.detail).toContain('moneycontrol');
  });

  it('passes when every pair has at most one open episode', () => {
    expect(check.evaluate({ pairs: 0, worst: 0, sources: '' }, new Date()).status).toBe('pass');
  });

  // AF-20261224-62: 53 open rows of stocks that had left the screener sat beside the 11 pairs this check could see.
  it('fails when an open episode outlived the membership', () => {
    const r = check.evaluate({ pairs: 0, worst: 0, sources: '', ghosts: 53 }, new Date());
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('53');
  });
});
