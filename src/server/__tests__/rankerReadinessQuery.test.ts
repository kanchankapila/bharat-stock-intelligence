import { describe, it, expect, vi, beforeEach } from 'vitest';

const dbAll = vi.hoisted(() => vi.fn());
vi.mock('../dbAsync', () => ({ dbAll }));

import { RANKER_UPSTREAM, waitForRankerInputs } from '../rankerReadiness';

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
