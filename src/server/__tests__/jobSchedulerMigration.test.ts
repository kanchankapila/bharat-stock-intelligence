import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it, vi } from 'vitest';
import { addJobWithCatchup } from '../jobs/registerJob';

vi.mock('../telegramService', () => ({
  telegramService: { sendMarkdownMessage: vi.fn().mockResolvedValue(true) },
  sanitizeMarkdown: (t: string) => t,
}));

// AF-20261222-08: BullMQ 6 removed the legacy repeatable API. Every schedule is registered as a Job
// Scheduler with a stable id, and the schedule itself must reach BullMQ unchanged.
function makeQueue(schedulers: any[] = []) {
  return {
    name: 'test-queue',
    add: vi.fn().mockResolvedValue({}),
    upsertJobScheduler: vi.fn().mockResolvedValue({}),
    removeJobScheduler: vi.fn().mockResolvedValue(true),
    getJobSchedulers: vi.fn().mockResolvedValue(schedulers),
    getJobs: vi.fn().mockResolvedValue([]),
    drain: vi.fn().mockResolvedValue(undefined),
  } as any;
}

describe('schedules are Job Schedulers with a stable id (AF-20261222-08)', () => {
  it('passes the pattern, timezone and job options through, keyed by the jobId', async () => {
    const q = makeQueue();
    await addJobWithCatchup(q, 'nightly', { a: 1 }, {
      repeat: { pattern: '30 13 * * 1-5', tz: 'Asia/Kolkata' }, jobId: 'nightly-id',
      removeOnComplete: 3, removeOnFail: 5, attempts: 2,
    });
    expect(q.upsertJobScheduler).toHaveBeenCalledWith(
      'nightly-id',
      { pattern: '30 13 * * 1-5', tz: 'Asia/Kolkata' },
      { name: 'nightly', data: { a: 1 }, opts: { removeOnComplete: 3, removeOnFail: 5, attempts: 2 } },
    );
    expect(q.add).not.toHaveBeenCalled();
  });

  it('keys by the job name when there is no jobId, and keeps every and offset', async () => {
    const q = makeQueue();
    await addJobWithCatchup(q, 'hourly', {}, { repeat: { every: 3_600_000, offset: 1_800_000 } });
    expect(q.upsertJobScheduler).toHaveBeenCalledWith('hourly', { every: 3_600_000, offset: 1_800_000 },
      { name: 'hourly', data: {}, opts: {} });
  });

  it('starts an interval job at its next clock-aligned slot, never at boot', async () => {
    // A scheduler with a bare `every` runs immediately, so each restart would fire every interval job at once.
    vi.useFakeTimers();
    try {
      vi.setSystemTime(new Date('2026-12-22T04:02:07Z'));
      const q = makeQueue();
      await addJobWithCatchup(q, 'six-hourly', {}, { repeat: { every: 6 * 3_600_000 } });
      expect(q.upsertJobScheduler.mock.calls[0][1]).toEqual({
        every: 6 * 3_600_000, startDate: Date.parse('2026-12-22T06:00:00Z'),
      });
    } finally { vi.useRealTimers(); }
  });

  it('still defaults a cron pattern with no timezone to UTC', async () => {
    const q = makeQueue();
    await addJobWithCatchup(q, 'utc-job', {}, { repeat: { pattern: '0 3 * * *' } });
    expect(q.upsertJobScheduler.mock.calls[0][1]).toEqual({ pattern: '0 3 * * *', tz: 'Etc/UTC' });
  });

  it('removes the old entry of the same job, legacy hash key included, before registering', async () => {
    const q = makeQueue([
      { key: '1d1f83dc9896d4b7ca1c1b84c9a95208', name: 'nightly', next: Date.now() + 3_600_000 },
      { key: 'other-job', name: 'other', next: Date.now() + 3_600_000 },
    ]);
    await addJobWithCatchup(q, 'nightly', {}, { repeat: { pattern: '0 3 * * *' }, jobId: 'nightly-id' });
    expect(q.removeJobScheduler).toHaveBeenCalledTimes(1);
    expect(q.removeJobScheduler).toHaveBeenCalledWith('1d1f83dc9896d4b7ca1c1b84c9a95208');
    expect(q.upsertJobScheduler).toHaveBeenCalledTimes(1);
  });

  it('adds a one-off job with no repeat exactly as before', async () => {
    const q = makeQueue();
    await addJobWithCatchup(q, 'once', { b: 2 }, { jobId: 'once-1', delay: 5 });
    expect(q.add).toHaveBeenCalledWith('once', { b: 2 }, { jobId: 'once-1', delay: 5 });
    expect(q.upsertJobScheduler).not.toHaveBeenCalled();
  });

  it('no source file uses the legacy repeatable API', () => {
    const root = join(__dirname, '..', '..', '..');
    const files: string[] = [];
    const walk = (dir: string) => {
      for (const n of readdirSync(dir)) {
        const p = join(dir, n);
        if (statSync(p).isDirectory()) { if (n !== '__tests__' && n !== 'node_modules') walk(p); }
        else if (/\.(ts|tsx|mjs|cjs|js)$/.test(n) && !/\.test\./.test(n)) files.push(p);
      }
    };
    walk(join(root, 'src', 'server'));
    walk(join(root, 'scripts'));
    expect(files.length).toBeGreaterThan(100);
    const hits = files.filter(f => /getRepeatableJobs|removeRepeatable(ByKey)?\(/.test(readFileSync(f, 'utf8')));
    expect(hits).toEqual([]);
  });
});
