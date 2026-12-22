import { beforeEach, describe, expect, it, vi } from 'vitest';

const q = vi.hoisted(() => ({
  getJobSchedulers: vi.fn(), removeJobScheduler: vi.fn(), upsertJobScheduler: vi.fn(), drain: vi.fn(), add: vi.fn(), getJobs: vi.fn(),
}));
vi.mock('bullmq', () => ({
  Queue: class { name = 'company-profiles-sync'; constructor() { Object.assign(this, q); } },
  Worker: class { on = vi.fn(); },
}));
vi.mock('../dbAsync', () => ({ dbGet: vi.fn(), dbAll: vi.fn(async () => []), dbRun: vi.fn() }));
vi.mock('../telegramService', () => ({ telegramService: { sendMarkdownMessage: vi.fn() } }));

import { registerRepeatableJob } from '../jobs/registerJob';

// AF-20261017-08 (user decision 2026-10-29): company-profiles-sync failed every night because
// GEMINI_API_KEY is unset. A job can be left unscheduled with a stated reason: its stored
// repeatable is cleared and not re-added, while its worker still runs a manual enqueue.
const cfg = (extra: Record<string, unknown> = {}) => ({
  queueName: 'company-profiles-sync', jobName: 'sync-company-profiles', connection: {} as any,
  repeat: { pattern: '30 0 * * 0' }, jobId: 'company-profiles-sync-weekly',
  processor: vi.fn(), monitorName: 'company-profiles-sync', ...extra,
}) as any;

describe('registerRepeatableJob unscheduledReason', () => {
  beforeEach(() => {
    delete process.env.SCHEDULER_PAUSED;
    for (const f of Object.values(q)) f.mockReset();
    q.getJobSchedulers.mockResolvedValue([{ key: 'stale-key', id: 'company-profiles-sync-weekly', name: 'sync-company-profiles', next: Date.now() + 1e6 }]);
    q.getJobs.mockResolvedValue([]);
  });

  it('clears the stored schedule and does not re-add it', async () => {
    const out = await registerRepeatableJob(cfg({ unscheduledReason: 'GEMINI_API_KEY not set' }));
    expect(q.removeJobScheduler).toHaveBeenCalledWith('stale-key');
    expect(q.add).not.toHaveBeenCalled();
    expect(q.upsertJobScheduler).not.toHaveBeenCalled();
    expect(out.worker).toBeDefined();
  });

  it('still schedules normally without a reason', async () => {
    await registerRepeatableJob(cfg());
    expect(q.upsertJobScheduler).toHaveBeenCalled();
  });

  it('removes only delayed occurrences of the disabled schedule, preserving manual and other jobs', async () => {
    q.getJobSchedulers.mockResolvedValue([
      { key: 'stale-key', id: 'company-profiles-sync-daily', name: 'sync-company-profiles' },
      { key: 'other-key', id: 'other-schedule', name: 'other-job' },
    ]);
    const scheduled = { name: 'sync-company-profiles', repeatJobKey: 'stale-key', remove: vi.fn() };
    const manual = { name: 'sync-company-profiles', remove: vi.fn() };
    const other = { name: 'other-job', repeatJobKey: 'other-key', remove: vi.fn() };
    q.getJobs.mockImplementation(async (states: string[]) => states.includes('delayed') ? [scheduled, manual, other] : []);
    await registerRepeatableJob(cfg({ unscheduledReason: 'GEMINI_API_KEY not set' }));
    expect(q.drain).not.toHaveBeenCalled();
    expect(q.removeJobScheduler).toHaveBeenCalledTimes(1);
    expect(q.removeJobScheduler).toHaveBeenCalledWith('stale-key');
    expect(scheduled.remove).toHaveBeenCalledOnce();
    expect(manual.remove).not.toHaveBeenCalled();
    expect(other.remove).not.toHaveBeenCalled();
  });

  it('recognizes BullMQ repeatables that do not expose a job id', async () => {
    q.getJobSchedulers.mockResolvedValue([{ key: 'unknown-key', name: 'sync-company-profiles' }]);
    await registerRepeatableJob(cfg({ unscheduledReason: 'GEMINI_API_KEY not set' }));
    expect(q.removeJobScheduler).toHaveBeenCalledWith('unknown-key');
    expect(q.drain).not.toHaveBeenCalled();
  });
});
