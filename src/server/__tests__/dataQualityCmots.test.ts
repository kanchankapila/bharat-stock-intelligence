import { describe, it, expect } from 'vitest';
import { DATA_QUALITY_CHECKS } from '../dataQualityChecks';

// cmots_quarterly_fetcher.py (2026-12-22). The vendor's company code is not derivable from the ticker, so a code two
// active stocks share would file one company's statements under both.
describe('nse-stocks-cocode-unique', () => {
  const check = DATA_QUALITY_CHECKS.find((c) => c.id === 'nse-stocks-cocode-unique')!;

  it('fails when an active cocode is shared', () => {
    expect(check).toBeDefined();
    const r = check.evaluate({ shared: 2, codes: '17808, 4244' }, new Date());
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('17808');
  });

  it('passes when none is shared', () => {
    expect(check.evaluate({ shared: 0, codes: '' }, new Date()).status).toBe('pass');
  });
});

// Measured 2026-12-22: revenue and profit within 1% of the NSE filing on 88% of 199 consolidated quarters. The floors
// sit under that: a fetcher reading the wrong line falls far below them, a definition difference does not.
describe('cmots-quarterly-vs-nse-filings', () => {
  const check = DATA_QUALITY_CHECKS.find((c) => c.id === 'cmots-quarterly-vs-nse-filings')!;
  const at = (pairs: number, rev: number, pat: number) => check.evaluate({ pairs, rev_ok: rev, pat_ok: pat }, new Date());

  it('exists and reads the measured level as healthy', () => {
    expect(check).toBeDefined();
    expect(at(199, 175, 176).status).toBe('pass');
  });

  it('warns below 80% and fails below 70% on either figure', () => {
    expect(at(200, 150, 190).status).toBe('warn');
    expect(at(200, 190, 130).status).toBe('fail');
  });

  it('does not judge a thin overlap', () => {
    expect(at(10, 0, 0).status).toBe('pass');
  });
});

describe('cmots-quarterly-freshness', () => {
  it('watches the fetch-state stamp, which moves on every successful ask', () => {
    const f = DATA_QUALITY_CHECKS.find((c) => c.id === 'cmots-quarterly-freshness')!;
    expect(f).toBeDefined();
    expect(f.sql).toContain('cmots_fetch_state');
    expect(f.sql).toContain('last_ok_at');
  });
});
