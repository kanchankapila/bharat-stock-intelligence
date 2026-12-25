import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';

const dbAll = vi.hoisted(() => vi.fn());
vi.mock('../dbAsync', () => ({ dbAll }));

import { RANKER_UPSTREAM, waitForClosedDayInputs, waitForRankerInputs, waitForRankerInputsLogged } from '../rankerReadiness';

// The heartbeat query once had two fixed placeholders; a longer job list must reach it whole.
describe('waitForRankerInputs', () => {
  beforeEach(() => { vi.useFakeTimers(); vi.setSystemTime(new Date('2026-11-11T17:00:00Z')); });

  it('asks for every upstream job, and names the one still running when the wait ends', async () => {
    dbAll.mockResolvedValue(RANKER_UPSTREAM.filter((j) => j !== 'quant-scoring')
      .map((job_name) => ({ job_name, last_run_at: String(Date.now()) })));
    expect(await waitForRankerInputs(0)).toEqual(['quant-scoring']);
    const [sql, params] = dbAll.mock.calls[0];
    expect(sql.match(/\?/g)).toHaveLength(RANKER_UPSTREAM.length);
    expect(params).toEqual([...RANKER_UPSTREAM]);
    vi.useRealTimers();
  });
});

// AF-20261225-03: on 2026-12-25 (holiday) the early batch started ml-daily-ops at 07:10 IST and ranked at
// 07:30 on a fixed delay. ml-daily-ops finished at 08:09, so the ranking replaced the evening one half-fed.
describe('waitForClosedDayInputs', () => {
  const dispatched = Date.parse('2026-12-25T01:40:00Z');
  beforeEach(() => { dbAll.mockReset(); vi.useFakeTimers(); vi.setSystemTime(new Date('2026-12-25T02:00:00Z')); });
  afterEach(() => { vi.useRealTimers(); });

  it('ranks only after the ml-daily-ops run of the same batch has finished', async () => {
    const evening = Date.parse('2026-12-24T14:52:00Z');
    const finished = Date.parse('2026-12-25T02:39:00Z');
    dbAll.mockImplementation(async () => [{ last_run_at: String(Date.now() >= finished ? finished : evening) }]);
    const done = waitForClosedDayInputs(dispatched);
    let ranked = false;
    void done.then(() => { ranked = true; });
    await vi.advanceTimersByTimeAsync(38 * 60_000);
    expect(ranked).toBe(false);
    await vi.advanceTimersByTimeAsync(2 * 60_000);
    expect(await done).toBe(true);
  });

  it('is the wait a holiday-batch ranking takes; an evening ranking keeps the evening one', async () => {
    dbAll.mockResolvedValue([{ last_run_at: String(dispatched + 1) }]);
    await waitForRankerInputsLogged({ name: 'closed-day-early', timestamp: dispatched });
    expect(dbAll.mock.calls[0][1]).toEqual(['ml-daily-ops']);
    await waitForRankerInputsLogged({ name: 'unified-ranker-daily', timestamp: dispatched });
    expect(dbAll.mock.calls[1][1]).toEqual([...RANKER_UPSTREAM]);
  });

  it('gives up after its budget', async () => {
    dbAll.mockResolvedValue([{ last_run_at: null }]);
    expect(await waitForClosedDayInputs(dispatched, 0)).toBe(false);
  });
});
