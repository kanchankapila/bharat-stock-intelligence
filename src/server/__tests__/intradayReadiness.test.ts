import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

const dbGet = vi.hoisted(() => vi.fn());
vi.mock('../dbAsync', () => ({ dbGet }));
import { cycleSlotMs, fetchedInCycle, waitForIntradayBars } from '../intradayReadiness';

const MIN = 60_000;
const slot = Date.UTC(2026, 11, 22, 4, 45); // 10:15 IST

describe('intraday ranker waits for its own cycle\'s bars', () => {
  beforeEach(() => { vi.useFakeTimers(); vi.setSystemTime(slot + 2 * MIN); dbGet.mockReset(); });
  afterEach(() => { vi.useRealTimers(); });

  it('floors to the 15-minute slot', () => {
    expect(cycleSlotMs(slot)).toBe(slot);
    expect(cycleSlotMs(slot + 14 * MIN)).toBe(slot);
  });

  it('accepts only a fetch that started in this cycle', () => {
    expect(fetchedInCycle({ finished_ms: slot + 4 * MIN, duration_ms: 3.9 * MIN }, slot)).toBe(true);
    expect(fetchedInCycle({ finished_ms: slot - 11 * MIN, duration_ms: 4 * MIN }, slot)).toBe(false);
    // overran from the cycle before: finished after the slot, but holds the old bars
    expect(fetchedInCycle({ finished_ms: slot + MIN, duration_ms: 14 * MIN }, slot)).toBe(false);
    expect(fetchedInCycle(undefined, slot)).toBe(false);
  });

  it('polls until the fetch finishes', async () => {
    dbGet.mockResolvedValueOnce({ finished_ms: slot - 11 * MIN, duration_ms: 4 * MIN })
      .mockResolvedValue({ finished_ms: slot + 4 * MIN, duration_ms: 3 * MIN });
    const done = waitForIntradayBars(slot);
    await vi.advanceTimersByTimeAsync(10_000);
    expect(await done).toBe(true);
    expect(dbGet).toHaveBeenCalledTimes(2);
  });

  it('ranks anyway when the fetch is late or its status cannot be read', async () => {
    dbGet.mockResolvedValue(undefined);
    const late = waitForIntradayBars(slot);
    await vi.advanceTimersByTimeAsync(7 * MIN);
    expect(await late).toBe(false);
    dbGet.mockRejectedValue(new Error('down'));
    expect(await waitForIntradayBars(slot)).toBe(false);
  });

  it('the chain sends plan alerts, then waits, then ranks', () => {
    const src = readFileSync(join(__dirname, '..', 'queues.ts'), 'utf8');
    const start = src.indexOf("new StepTracker('market-regime-refresh')");
    const alerts = src.indexOf('await sendPlanGuardAlerts()', start);
    const wait = src.indexOf('await waitForIntradayBars(slotMs)', start);
    const run = src.indexOf("runPython('intraday_ranker.py'", start);
    expect(alerts).toBeGreaterThan(start);
    expect(wait).toBeGreaterThan(alerts);
    expect(run).toBeGreaterThan(wait);
  });
});
