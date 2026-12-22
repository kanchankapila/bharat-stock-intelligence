/**
 * intraday-fetcher and the regime/ranker chain fire on the same 15-minute cron. The fetch takes
 * about 4 minutes and the ranker started within 2-3, so a cycle could rank on the previous
 * cycle's bars. The ranker waits, bounded, for the fetch that STARTED in its own cycle: a run
 * that overran from the cycle before also finishes after this slot, with old bars.
 */
import { dbGet } from './dbAsync';
import log from './logger';

const CYCLE_MS = 15 * 60_000;

export const cycleSlotMs = (nowMs: number): number => Math.floor(nowMs / CYCLE_MS) * CYCLE_MS;

/** A failed run counts: waiting longer would not change what it wrote. */
export function fetchedInCycle(
  run: { finished_ms: number | string | null; duration_ms: number | string | null } | undefined, slotMs: number,
): boolean {
  if (run?.finished_ms == null) return false;
  return Number(run.finished_ms) - Number(run.duration_ms ?? 0) >= slotMs;
}

/** True once this cycle's bars are in; false when the wait ran out. Never throws. */
export async function waitForIntradayBars(slotMs: number, maxWaitMs = 8 * 60_000, pollMs = 10_000): Promise<boolean> {
  const deadline = slotMs + maxWaitMs;
  for (;;) {
    try {
      const run = await dbGet<{ finished_ms: number | string | null; duration_ms: number | string | null }>(
        `SELECT EXTRACT(EPOCH FROM ran_at) * 1000 AS finished_ms, duration_ms
           FROM job_run_history WHERE job_name = ? ORDER BY ran_at DESC LIMIT 1`, ['intraday-fetcher']);
      if (fetchedInCycle(run, slotMs)) return true;
    } catch (e) {
      log.warn('[QUEUE] intraday-ranker: could not read the fetch status', { error: (e as Error).message });
      return false;
    }
    if (Date.now() >= deadline) {
      log.warn('[QUEUE] intraday-ranker: ranking WITHOUT this cycle\'s bars (fetch not finished)');
      return false;
    }
    await new Promise((resolve) => setTimeout(resolve, pollMs));
  }
}
