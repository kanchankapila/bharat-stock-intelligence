import { describe, it, expect } from 'vitest';
import { CronExpressionParser } from 'cron-parser';
import { computeCronLateness } from '../jobHeartbeat';
import { JOB_REGISTRY } from '../jobRegistry';
import { CRON, EVERY, LATE_DEADLINES } from '../jobSchedules';
import { MONITOR_SCRIPTS } from '../monitorScripts';

/**
 * Late deadlines that are not simply the job's own schedule. A job whose schedule also fires when it deliberately
 * does nothing must be judged on narrower times, or it is reported late every evening.
 */
describe('late deadlines', () => {
  it("news-sentiment's deadline cron fires exactly as often as the job repeats", () => {
    const interval = CronExpressionParser.parse(LATE_DEADLINES['news-sentiment'][0], { currentDate: new Date('2024-01-01T00:00:00Z'), tz: 'Etc/UTC' });
    let prev = interval.next().toDate().getTime();
    for (let i = 0; i < 20; i++) {
      const next = interval.next().toDate().getTime();
      expect(next - prev).toBe(EVERY['news-sentiment'].every);
      prev = next;
    }
  });

  it('outcome-resolver-5d/-15d follow both their sources on the monitor page, and ml-daily-ops alone in JOB_REGISTRY', () => {
    for (const id of ['outcome-resolver-5d', 'outcome-resolver-15d']) {
      expect((MONITOR_SCRIPTS as readonly any[]).find(s => s.id === id)?.cronPatterns).toEqual([CRON['outcome-resolver'], CRON['ml-daily-ops']]);
      expect(JOB_REGISTRY.find(j => j.jobName === id)?.cronPattern).toBe(CRON['ml-daily-ops']);
    }
  });

  describe("intraday-breadth-capture's synthesized cronPatterns fix (2026-08-05)", () => {
    // Reproduces the exact live false-positive found via the daily Telegram digest: real
    // last capture 2026-08-04T10:00:00.238Z (market close, 15:30 IST), checked at various
    // points through that evening and the next trading day's open.
    const REAL_LAST_SNAPSHOT = new Date('2026-08-04T10:00:00.238Z').getTime();

    it('entry carries the narrowed 3-pattern set, not the coarse hour-rounded job cron', () => {
      const entry = (MONITOR_SCRIPTS as readonly any[]).find(s => s.id === 'intraday-breadth-capture');
      expect(entry?.cronPatterns).toEqual(['45 3 * * 1-5', '*/15 4-9 * * 1-5', '0 10 * * 1-5']);
    });

    it('the 3 sub-patterns never expect an occurrence past 10:00 UTC on the capture day', () => {
      const patterns = ['45 3 * * 1-5', '*/15 4-9 * * 1-5', '0 10 * * 1-5'];
      const cap = new Date('2026-08-04T10:00:00.000Z').getTime();
      // Check every 5 minutes from shortly after close through midnight -- expectedAt must
      // stay pinned at/before 10:00 UTC throughout, never advance to 10:15/10:30/10:45 the
      // way the old coarse '*/15 3-10 * * 1-5' pattern did. Start at +5min: cron-parser's
      // .prev() is exclusive of `now` itself, so checking exactly AT 10:00:00 returns the
      // PRIOR (09:45) occurrence -- not a bug, just means the boundary instant itself needs
      // its own margin, same as any exclusive-prev cron check.
      for (let mins = 5; mins <= 14 * 60; mins += 5) {
        const now = new Date(cap + mins * 60_000);
        const { late, expectedAt } = computeCronLateness(patterns, 25, REAL_LAST_SNAPSHOT, now);
        expect(expectedAt.getTime()).toBeLessThanOrEqual(cap);
        expect(late).toBe(false);
      }
    });

    it('NEGATIVE CONTROL: the old coarse single pattern really does false-flag "stale" for the rest of the evening', () => {
      // Proves the bug was real, not hypothetical -- the exact pattern this entry carried
      // before the 2026-08-05 fix. Checked at 11:15 UTC = 10:45 (last coarse occurrence) +
      // 25min grace + 5min margin, i.e. just past the deadline the real digest alert crossed.
      const oldPattern = ['*/15 3-10 * * 1-5'];
      const checkAt = new Date('2026-08-04T11:15:00Z');
      const { late, expectedAt } = computeCronLateness(oldPattern, 25, REAL_LAST_SNAPSHOT, checkAt);
      expect(expectedAt.toISOString()).toBe('2026-08-04T10:45:00.000Z');
      expect(late).toBe(true); // <-- this is the false "Critical engine stale" alert from the digest
    });

    it('correctly flags genuinely stale (zero captures all day) once that day\'s session has closed', () => {
      // NOTE: during continuous market hours this check structurally can't fire "late" for a
      // 15-min-cadence pattern with a 25min grace (interval < grace means the rolling deadline
      // is always a few minutes in the FUTURE relative to `now`) -- by design, an intraday gap
      // is only ever caught once the day's window has actually closed with nothing landed.
      const patterns = ['45 3 * * 1-5', '*/15 4-9 * * 1-5', '0 10 * * 1-5'];
      // Last real snapshot is a full trading day earlier than the day being checked -- i.e.
      // 2026-08-04 had ZERO captures at all, checked that same evening (same checkpoint as
      // the false-positive scenario above, but this time genuinely nothing landed that day).
      const staleSince = new Date('2026-08-03T10:00:00.238Z').getTime();
      const checkAt = new Date('2026-08-04T11:15:00Z');
      const { late } = computeCronLateness(patterns, 25, staleSince, checkAt);
      expect(late).toBe(true);
    });
  });

  it('technical-scan deadlines cover only slots where isMarketOpen permits real work', () => {
    const entry = (MONITOR_SCRIPTS as readonly any[]).find(s => s.id === 'technical-scan');
    expect(entry?.cronPatterns).toEqual(['0,30 4-9 * * 1-5', '0 10 * * 1-5']);
  });

  it('technical-scan is green after the 15:30 IST close when its final real scan succeeded', () => {
    const entry = (MONITOR_SCRIPTS as readonly any[]).find(s => s.id === 'technical-scan');
    const lastSuccess = new Date('2026-10-06T10:00:10Z').getTime();
    const checkedAt = new Date('2026-10-06T12:00:00Z');
    expect(computeCronLateness(entry.cronPatterns, entry.graceMinutes, lastSuccess, checkedAt).late).toBe(false);

    // Negative control: the registered coarse cron expects a 10:30 UTC job that the handler
    // deliberately skips outside market hours, creating a permanent false late verdict.
    expect(computeCronLateness(['*/30 3-10 * * 1-5'], entry.graceMinutes, lastSuccess, checkedAt).late).toBe(true);
  });
});
