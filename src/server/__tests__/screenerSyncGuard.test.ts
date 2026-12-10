import { describe, it, expect } from 'vitest';
import { looksLikeFailedScrape, observedSession } from '../screenerSyncGuard';

describe('screener sync failed-scrape guard (AF-20261210-06)', () => {
  it('treats an empty result for a populated screener as a failed scrape', () => {
    expect(looksLikeFailedScrape(40, 0)).toBe(true);
  });
  it('treats a collapse below half of a sizeable screener as a failed scrape', () => {
    expect(looksLikeFailedScrape(40, 15)).toBe(true);
  });
  it('allows a normal shrink and a first-ever sync', () => {
    expect(looksLikeFailedScrape(40, 25)).toBe(false);
    expect(looksLikeFailedScrape(0, 0)).toBe(false);
  });
  it('does not apply the halving rule to tiny screeners', () => {
    expect(looksLikeFailedScrape(6, 2)).toBe(false);
  });
  it('stamps the IST date, not the UTC date', () => {
    expect(observedSession(Date.parse('2026-12-10T19:00:00Z'))).toBe('2026-12-11');
  });
});
