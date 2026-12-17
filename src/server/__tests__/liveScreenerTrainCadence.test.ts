import { describe, it, expect } from 'vitest';
import { isLiveScreenerTrainDay } from '../jobs/sync.jobs';

// AF-20261121-02: the intraday live-screener model has no live edge (deployed AUC 0.378) and the
// 2026-12-17 pre-registered study found no holdout directional value in the filters it learns from,
// so it retrains weekly on the Friday chain instead of every night. --score still runs every 15 min.
describe('isLiveScreenerTrainDay', () => {
  it('trains on the Friday evening chain (IST)', () => {
    expect(isLiveScreenerTrainDay(new Date('2026-12-18T17:00:00Z'))).toBe(true); // Fri 22:30 IST
  });
  it('trains when the Friday chain runs past midnight into Saturday IST', () => {
    expect(isLiveScreenerTrainDay(new Date('2026-12-18T19:30:00Z'))).toBe(true); // Sat 01:00 IST
  });
  it('skips Monday to Thursday chains', () => {
    for (const d of ['2026-12-14', '2026-12-15', '2026-12-16', '2026-12-17']) {
      expect(isLiveScreenerTrainDay(new Date(`${d}T17:00:00Z`))).toBe(false);
    }
  });
  it('reads the IST weekday, not UTC: Thursday 23:59 UTC is Friday 05:29 IST', () => {
    expect(isLiveScreenerTrainDay(new Date('2026-12-17T23:59:00Z'))).toBe(true);
  });
});
