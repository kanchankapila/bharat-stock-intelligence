import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { computeCronLateness, isJobSupposedToRunOnDate } from '../jobHeartbeat';
import { JOB_REGISTRY } from '../jobRegistry';

// AF-20261231-10: a closed-market slot stamped success for both jobs, which could cover a failed last run of the day.
const src = readFileSync(join(__dirname, '..', 'queues.ts'), 'utf8').replace(/\r\n/g, '\n');
const closed = /console\.log\('\[QUEUE\] intraday pipeline skipped[\s\S]*?\n        \}/.exec(src)![0];
const entries = ['market-regime-refresh', 'intraday-ranker'].map((n) => JOB_REGISTRY.find((j) => j.jobName === n)!);
const at = (iso: string) => new Date(iso).getTime();

describe('intraday pipeline with the market closed', () => {
  it('records no heartbeat and reports a skip', () => {
    expect(closed).not.toContain('recordHeartbeat');
    expect(closed).toContain('return { skipped: true };');
  });

  describe.each(entries)('$jobName late check with no idle successes', (entry) => {
    const late = (lastSuccess: string, now: string) =>
      computeCronLateness(entry.lateDeadlineCronPatterns!, entry.graceMinutes, at(lastSuccess), new Date(now)).late;

    it('is not late after the 15:15 IST run, through the evening and until the next open', () => {
      // Tuesday 2027-01-05, last real run 09:45 UTC (15:15 IST); the 15:30 slot may find the market shut.
      for (const now of ['2027-01-05T10:46:00Z', '2027-01-05T12:00:00Z', '2027-01-05T18:00:00Z', '2027-01-06T03:00:00Z']) {
        expect(late('2027-01-05T09:46:00Z', now)).toBe(false);
      }
    });

    it('is late by 16:01 IST when the 15:15 run failed', () => {
      expect(late('2027-01-05T09:31:00Z', '2027-01-05T10:31:00Z')).toBe(true);
    });

    it('is not due at a weekend or on a trading holiday', () => {
      expect(isJobSupposedToRunOnDate(entry, new Date('2027-01-09T06:00:00Z'), false)).toBe(false);
      expect(isJobSupposedToRunOnDate(entry, new Date('2027-01-26T06:00:00Z'), true)).toBe(false);
    });
  });
});
