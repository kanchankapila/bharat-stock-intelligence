import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('../dbAsync', () => ({ dbRun: vi.fn(), dbTransaction: vi.fn() }));
vi.mock('../marketIntelService', () => ({ fetchLiveMarketScreener: vi.fn() }));
vi.mock('../telegramService', () => ({
  telegramService: { sendMarkdownMessage: vi.fn() },
}));

import { dbRun, dbTransaction } from '../dbAsync';
import { fetchLiveMarketScreener } from '../marketIntelService';
import { runLiveScreenerCollection } from '../liveScreenerCollector';

// AF-20261209-16: a failed live_screener_runs insert or final status update must fail the job,
// not return normally and let the queue report success over a missing or RUNNING run record.
describe('live screener run-record write failures', () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.mocked(dbRun).mockReset();
    vi.mocked(dbTransaction).mockReset();
    vi.mocked(fetchLiveMarketScreener).mockReset();
  });

  it('rejects when the run record cannot be created', async () => {
    vi.mocked(dbRun).mockRejectedValueOnce(new Error('insert refused'));
    await expect(runLiveScreenerCollection()).rejects.toThrow('insert refused');
    expect(fetchLiveMarketScreener).not.toHaveBeenCalled();
  });

  it('rejects when the final status update fails after a fully successful collection', async () => {
    vi.useFakeTimers();
    vi.mocked(dbRun)
      .mockResolvedValueOnce({ lastInsertRowid: 7 } as any)
      .mockRejectedValueOnce(new Error('update refused'));
    vi.mocked(fetchLiveMarketScreener).mockResolvedValue({ result: 1, resultData: [] });

    const run = runLiveScreenerCollection();
    const settled = expect(run).rejects.toThrow('update refused');
    await vi.runAllTimersAsync();
    await settled;
    expect(dbRun).toHaveBeenCalledTimes(2);
  });
});
