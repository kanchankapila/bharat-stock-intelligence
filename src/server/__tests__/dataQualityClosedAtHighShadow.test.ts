import { readFileSync } from 'fs';
import { join } from 'path';
import { describe, it, expect } from 'vitest';

/**
 * AF-20261217-12: the closed-at-the-high forward arm is only evidence if it keeps accumulating, and its next-open
 * candidate list is only useful when built from the latest bhavcopy session. Pins that ml-daily-ops runs it with
 * --persist right after the bhavcopy step, and that its freshness check fires on a missing, stale or lagging snapshot.
 */
if (!process.env.VITEST_PG_SCHEMA) {
  throw new Error('dataQualityClosedAtHighShadow.test.ts runs real SQL and refuses to run without VITEST_PG_SCHEMA');
}
const SCHEMA = process.env.VITEST_PG_SCHEMA;
const { dbGet, dbRun } = await import('../dbAsync');
const { DATA_QUALITY_CHECKS } = await import('../dataQualityChecks');

const check = () => DATA_QUALITY_CHECKS.find(c => c.id === 'closed-at-high-shadow-freshness')!;
const NOW = new Date('2026-12-09T12:00:00+05:30'); // a Wednesday
const status = (row: Record<string, any> | undefined) => check().evaluate(row, NOW).status;

describe('closed-at-high-shadow-freshness', () => {
  it('reads the candidate session out of the stored snapshot', async () => {
    await dbRun(`DELETE FROM "${SCHEMA}".app_settings WHERE key = 'closed_at_high_shadow'`);
    await dbRun(`INSERT INTO "${SCHEMA}".app_settings (key, value, "updatedAt")
                 VALUES ('closed_at_high_shadow', '{"live":{"latest_session":"2026-12-08"},"sessions":[]}', now())`);
    const row = await dbGet(check().sql, check().params ?? []) as Record<string, any>;
    expect(row.latest_session).toBe('2026-12-08');
    expect(row.last_date).toBeTruthy();
    await dbRun(`DELETE FROM "${SCHEMA}".app_settings WHERE key = 'closed_at_high_shadow'`);
  });

  it('warns when the arm has never written a snapshot', () => {
    expect(status(undefined)).toBe('warn');
  });

  it('passes on a fresh snapshot built from the latest bhavcopy session', () => {
    expect(status({ last_date: '2026-12-08T19:30:00+05:30', latest_session: '2026-12-08', bhav_latest: '2026-12-08' })).toBe('pass');
  });

  it('warns when bhavcopy holds a newer session than the candidate list', () => {
    expect(status({ last_date: '2026-12-08T19:30:00+05:30', latest_session: '2026-12-07', bhav_latest: '2026-12-08' })).toBe('warn');
  });

  it('fails once the arm has stopped accumulating', () => {
    expect(status({ last_date: '2026-11-27T19:30:00+05:30', latest_session: '2026-11-27', bhav_latest: '2026-11-27' })).toBe('fail');
  });

  it('ml-daily-ops runs the arm with --persist right after the bhavcopy step and records its failure', () => {
    const queues = readFileSync(join(__dirname, '..', 'queues.ts'), 'utf8').replace(/\r\n/g, '\n');
    const bhav = queues.indexOf("runPython('nse_bhavcopy_fetcher.py'");
    const arm = queues.indexOf("runPython('closed_at_high_shadow.py'");
    expect(bhav).toBeGreaterThan(0);
    expect(arm).toBeGreaterThan(bhav);
    expect(queues).toMatch(
      /await runPython\('closed_at_high_shadow\.py', \['--persist'\], [^)]*\)\n\s*\.catch\(e => T\.fail\('closed_at_high_shadow', e\)\);/,
    );
  });

  it('the pre-open job refetches the bhavcopy and rebuilds the eligible list before the open', () => {
    // NSE usually publishes the day's file near 23:55 IST, after ml-daily-ops, so without this the list is a day late.
    const queues = readFileSync(join(__dirname, '..', 'queues.ts'), 'utf8').replace(/\r\n/g, '\n');
    const start = queues.indexOf("'intraday-preopen-daily', {}");
    const body = queues.slice(start, queues.indexOf('T.finish()', start));
    const bhav = body.indexOf("runPython('nse_bhavcopy_fetcher.py', []");
    const arm = body.indexOf("runPython('closed_at_high_shadow.py', ['--persist']");
    expect(start).toBeGreaterThan(0);
    expect(bhav).toBeGreaterThan(0);
    expect(arm).toBeGreaterThan(bhav);
  });
});
