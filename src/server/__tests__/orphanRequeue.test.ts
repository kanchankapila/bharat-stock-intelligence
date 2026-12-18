import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import {
  reclaimStaleActiveJobs,
  requeueOrphanedJob,
  ORPHAN_REQUEUE_MAX_AGE_MS,
  ORPHAN_REQUEUE_SKIP_WINDOW_MS,
  MAX_ORPHAN_REQUEUE_GENERATIONS,
} from '../jobs/registerJob';

/**
 * AF-20260909-06: a job orphaned by a pm2 restart mid-run used to be FAILED by
 * reclaimStaleActiveJobs and never re-queued -- and the failed state was self-masking, since
 * the orphan's fresh finishedOn made addJobWithCatchup's missed-slot detector believe the job
 * had "just run". That is how the 2026-09-08 ml-daily-ops batch (block deals, exit labels,
 * performance_tracker, mf_sector_allocation) was silently lost for a full day while every
 * sibling heartbeat stayed green.
 *
 * These tests drive the REAL reclaimStaleActiveJobs + requeueOrphanedJob through a fake queue
 * (same reason as addJobWithCatchupReclaims.test.ts: a spy cannot intercept same-module ESM
 * calls, and asserting the real queue.add side effect is the more honest test).
 *
 * The Telegram alert is fire-and-forget via a dynamic import; vi.mock replaces the module so
 * the tests stay hermetic (no DB settings lookup, no network).
 */
vi.mock('../telegramService', () => ({
  telegramService: { sendMarkdownMessage: vi.fn().mockResolvedValue(true) },
  sanitizeMarkdown: (t: string) => t,
}));

const HOUR = 60 * 60_000;

// AF-20261218-02: ml-daily-ops is a HEAVY_MAKEUP_JOB, so requeueOrphanedJob adds msUntilMarketCloseIST(now) to the delay while NSE is
// open and these tests failed on any run between 09:00 and 15:30 IST. Pin a closed-market instant (Friday 18:30 IST); deferral has its
// own suite, orphanRequeueMarketHours.test.ts. setSystemTime mocks Date without useFakeTimers; afterEach restores it.
const AFTER_CLOSE = Date.parse('2026-09-18T13:00:00Z');
const pinClock = () => vi.setSystemTime(AFTER_CLOSE);

function makeOrphanJob(id: string, processedOn: number) {
  return {
    id, name: 'ml-daily-ops', processedOn,
    data: { foo: 'bar' },
    moveToFailed: vi.fn().mockResolvedValue(undefined),
  };
}

function fakeQueue(opts: {
  activeJobs?: ReturnType<typeof makeOrphanJob>[];
  repeatables?: Array<{ name: string; next?: number }>;
  inFlight?: Array<{ name: string; data?: any }>;
} = {}) {
  return {
    name: 'ml-queue',
    getRepeatableJobs: vi.fn().mockResolvedValue(opts.repeatables ?? []),
    removeRepeatableByKey: vi.fn(),
    drain: vi.fn(),
    add: vi.fn().mockResolvedValue(undefined),
    getJobs: vi.fn().mockImplementation((states: string[]) => {
      // reclaimStaleActiveJobs calls with ['active'] only; the guard's in-flight check calls
      // with ['active','waiting','delayed'] -- distinguish them or the orphan itself (still in
      // the active list) shadows the inFlight fixture.
      if (states.length === 1 && states[0] === 'active') {
        return Promise.resolve(opts.activeJobs ?? []);
      }
      return Promise.resolve(opts.inFlight ?? []);
    }),
  } as any;
}

describe('requeueOrphanedJob (AF-20260909-06)', () => {
  beforeEach(() => { vi.clearAllMocks(); pinClock(); });
  afterEach(() => { vi.useRealTimers(); });

  it('requeues a make-up run for an orphan whose next scheduled slot is far away', async () => {
    const queue = fakeQueue({
      repeatables: [{ name: 'ml-daily-ops', next: Date.now() + 22 * HOUR }],
    });
    const ok = await requeueOrphanedJob(queue, makeOrphanJob('1', Date.now() - 2 * HOUR));
    expect(ok).toBe(true);
    expect(queue.add).toHaveBeenCalledTimes(1);
    const [name, data, opts] = queue.add.mock.calls[0];
    expect(name).toBe('ml-daily-ops');
    expect(data).toMatchObject({ foo: 'bar', isCatchup: true, orphanRequeue: true, requeuedFrom: '1' });
    expect(opts.attempts).toBe(1);           // no retry cascade on top of a make-up
    expect(opts.delay).toBe(0);              // first stagger slot
    expect(String(opts.jobId)).toContain('orphan-requeue');
  });

  it('does NOT requeue when the regular schedule fires again within the skip window', async () => {
    const queue = fakeQueue({
      repeatables: [{ name: 'ml-daily-ops', next: Date.now() + 10 * 60_000 }],
    });
    const ok = await requeueOrphanedJob(queue, makeOrphanJob('2', Date.now() - HOUR));
    expect(ok).toBe(false);
    expect(queue.add).not.toHaveBeenCalled();
  });

  it('does NOT suppress the requeue just because a STALE PAST next exists (cron-swap case)', async () => {
    // 2026-09-09: the mover queue's old 16:05 repeatable sat with a past `next` while the new
    // registration was pending -- a past fire covers nothing and must not block the make-up.
    const queue = fakeQueue({
      repeatables: [{ name: 'ml-daily-ops', next: Date.now() - 5 * HOUR }],
    });
    const ok = await requeueOrphanedJob(queue, makeOrphanJob('3', Date.now() - HOUR));
    expect(ok).toBe(true);
    expect(queue.add).toHaveBeenCalledTimes(1);
  });

  it('does NOT stack a duplicate when a make-up/catch-up is already in flight', async () => {
    const queue = fakeQueue({
      inFlight: [{ name: 'ml-daily-ops', data: { isCatchup: true } }],
    });
    const ok = await requeueOrphanedJob(queue, makeOrphanJob('4', Date.now() - HOUR));
    expect(ok).toBe(false);
    expect(queue.add).not.toHaveBeenCalled();
  });

  it('recognizes its own orphanRequeue marker as an in-flight make-up too', async () => {
    const queue = fakeQueue({
      inFlight: [{ name: 'ml-daily-ops', data: { orphanRequeue: true } }],
    });
    const ok = await requeueOrphanedJob(queue, makeOrphanJob('5', Date.now() - HOUR));
    expect(ok).toBe(false);
    expect(queue.add).not.toHaveBeenCalled();
  });

  it('ignores unrelated pending jobs (different name or plain scheduled occurrence)', async () => {
    const queue = fakeQueue({
      repeatables: [{ name: 'ml-daily-ops', next: Date.now() + 22 * HOUR }],
      // the repeatable's own next occurrence sits delayed with the same name but no marker
      inFlight: [{ name: 'ml-daily-ops', data: {} }, { name: 'other-job', data: { isCatchup: true } }],
    });
    const ok = await requeueOrphanedJob(queue, makeOrphanJob('6', Date.now() - HOUR));
    expect(ok).toBe(true);
    expect(queue.add).toHaveBeenCalledTimes(1);
  });

  it('alerts only (no requeue) when the orphan is past the staleness horizon', async () => {
    const queue = fakeQueue();
    const old = makeOrphanJob('7', Date.now() - ORPHAN_REQUEUE_MAX_AGE_MS - HOUR);
    const ok = await requeueOrphanedJob(queue, old);
    expect(ok).toBe(false);
    expect(queue.add).not.toHaveBeenCalled();
  });

  it('treats a missing processedOn as requeueable (no staleness evidence)', async () => {
    const queue = fakeQueue();
    const { processedOn, ...noTs } = makeOrphanJob('8', Date.now());
    const ok = await requeueOrphanedJob(queue, noTs as any);
    expect(ok).toBe(true);
    expect(queue.add).toHaveBeenCalledTimes(1);
  });

  it('requeues a make-up that itself died, but only up to the retry budget', async () => {
    // AF-20261001-05: the old rule was "a make-up NEVER gets a second make-up", written to stop
    // the dl-retrain-weekly OOM cascade (23:48, 00:42, 06:34 IST — each boot requeued a job that
    // killed the host again). But it also discarded the ordinary case measured on 2026-09-30:
    // ml-daily-ops was orphaned 9 min into its run by one pm2 restart, and the make-up was then
    // orphaned 44 min later by a SECOND restart inside the same 4h window — so 3,152 gradeable
    // intraday signals were never closed and nothing re-ran them. The invariant that was actually
    // wanted is BOUNDED: a job may be re-made-up a few times, never in an unbounded loop.
    const queue = fakeQueue({
      repeatables: [{ name: 'ml-daily-ops', next: Date.now() + 22 * HOUR }],
    });
    const makeup = { ...makeOrphanJob('10', Date.now() - HOUR),
      data: { foo: 'bar', isCatchup: true, orphanRequeue: true,
              orphanRequeueGeneration: 1, requeuedFrom: '9' } };
    const ok = await requeueOrphanedJob(queue, makeup);
    expect(ok).toBe(true);
    expect(queue.add).toHaveBeenCalledTimes(1);
    // The generation must ADVANCE, or the next boot would read the same value and the ladder
    // would never terminate -- that is the loop the budget exists to bound.
    const [, data] = queue.add.mock.calls[0];
    expect(data.orphanRequeueGeneration).toBe(2);
  });

  it('STOPS requeueing once the make-up has died MAX_ORPHAN_REQUEUE_GENERATIONS times', async () => {
    // The host-killing cascade Guard 0 was written for: bounded, alerted, not looped. At the cap
    // the reclaim must fall back to alert-only exactly as the one-shot rule did.
    const queue = fakeQueue({
      repeatables: [{ name: 'ml-daily-ops', next: Date.now() + 22 * HOUR }],
    });
    const makeup = { ...makeOrphanJob('11', Date.now() - HOUR),
      data: { isCatchup: true, orphanRequeue: true,
              orphanRequeueGeneration: MAX_ORPHAN_REQUEUE_GENERATIONS, requeuedFrom: '9' } };
    const ok = await requeueOrphanedJob(queue, makeup);
    expect(ok).toBe(false);
    expect(queue.add).not.toHaveBeenCalled();
  });

  it('treats a make-up with NO generation field as generation 0 (pre-ladder, still retried)', async () => {
    // A make-up queued by the previous build carries no generation. Treating it as "already
    // exhausted" would refuse exactly the recovery this change exists for, so the default is 0.
    const queue = fakeQueue({
      repeatables: [{ name: 'ml-daily-ops', next: Date.now() + 22 * HOUR }],
    });
    const makeup = { ...makeOrphanJob('12', Date.now() - HOUR),
      data: { isCatchup: true, orphanRequeue: true, requeuedFrom: '9' } };
    const ok = await requeueOrphanedJob(queue, makeup);
    expect(ok).toBe(true);
    const [, data] = queue.add.mock.calls[0];
    expect(data.orphanRequeueGeneration).toBe(1);
  });

  it('never throws even when the queue add fails', async () => {
    const queue = fakeQueue();
    queue.add.mockRejectedValue(new Error('redis down'));
    await expect(requeueOrphanedJob(queue, makeOrphanJob('9', Date.now() - HOUR))).resolves.toBe(false);
  });
});

describe('reclaimStaleActiveJobs wires the requeue in (AF-20260909-06)', () => {
  beforeEach(() => { vi.clearAllMocks(); pinClock(); });
  afterEach(() => { vi.useRealTimers(); });

  it('a reclaimed orphan gets its make-up requeued by the reclaim itself', async () => {
    const orphan = makeOrphanJob('old', Date.now() - HOUR);
    const queue = fakeQueue({ activeJobs: [orphan] });
    const reclaimed = await reclaimStaleActiveJobs(queue);
    expect(orphan.moveToFailed).toHaveBeenCalledTimes(1);
    expect(reclaimed).toHaveLength(1);
    expect(reclaimed[0]).toMatchObject({ name: 'ml-daily-ops', id: 'old', requeued: true });
    expect(queue.add).toHaveBeenCalledTimes(1);
  });

  it('an orphan covered by an imminent regular slot is reclaimed but NOT requeued', async () => {
    const orphan = makeOrphanJob('soon', Date.now() - HOUR);
    const queue = fakeQueue({
      activeJobs: [orphan],
      repeatables: [{ name: 'ml-daily-ops', next: Date.now() + ORPHAN_REQUEUE_SKIP_WINDOW_MS / 2 }],
    });
    const reclaimed = await reclaimStaleActiveJobs(queue);
    expect(orphan.moveToFailed).toHaveBeenCalledTimes(1);
    expect(reclaimed[0].requeued).toBe(false);
    expect(queue.add).not.toHaveBeenCalled();
  });
});
