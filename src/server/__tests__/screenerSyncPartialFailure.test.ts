import { beforeEach, describe, expect, it, vi } from 'vitest';

// AF-20261209-21: provider screener syncs caught every per-definition error and reported success,
// and the Trendlyne save helper swallowed write errors, so a run that saved almost nothing read green.

const dbAsync = vi.hoisted(() => ({
  dbAll: vi.fn(), dbGet: vi.fn(), dbRun: vi.fn(), dbTransaction: vi.fn(),
}));
const etApi = vi.hoisted(() => ({
  initEtMarketstatsScreeners: vi.fn(),
  getEtMarketstatsScreenerDefs: vi.fn(),
  fetchEtMarketstatsAllPages: vi.fn(),
  getFieldValue: vi.fn(),
  cleanNseSymbol: vi.fn((s: string) => s),
  extractMetricRows: vi.fn(() => []),
  isBseListing: vi.fn(() => false),
}));

vi.mock('../dbAsync', () => dbAsync);
vi.mock('../etMarketstats', () => etApi);
vi.mock('../lib/async', () => ({ delay: vi.fn().mockResolvedValue(undefined) }));
vi.mock('../telegramService', () => ({ telegramService: { sendMarkdownMessage: vi.fn() } }));

const { syncEtMarketstatsScreeners } = await import('../etMarketstatsSync');
const { saveScreenerStocksToDB } = await import('../trendlyneScreener');
const { screenerSyncVerdict } = await import('../jobs/screeners.jobs');

beforeEach(() => {
  for (const fn of Object.values(dbAsync)) fn.mockReset();
  dbAsync.dbAll.mockResolvedValue([]);
  dbAsync.dbRun.mockResolvedValue(undefined);
  etApi.fetchEtMarketstatsAllPages.mockReset();
});

describe('ET Marketstats sync reports per-definition outcomes', () => {
  it('returns attempted/synced/failed instead of nothing', async () => {
    etApi.getEtMarketstatsScreenerDefs.mockResolvedValue([
      { screenerKey: 'a', label: 'Broken' },
      { screenerKey: 'b', label: 'Fine' },
    ]);
    etApi.fetchEtMarketstatsAllPages
      .mockRejectedValueOnce(new Error('HTTP 503'))
      .mockResolvedValueOnce({ dataList: [{ assetSymbol: 'TCS', data: [] }] });
    dbAsync.dbTransaction.mockImplementation(async (cb: any) => cb({ all: vi.fn().mockResolvedValue([]), run: vi.fn() }));

    const counts = await syncEtMarketstatsScreeners();

    expect(counts).toEqual({ attempted: 2, synced: 1, failed: 1 });
    expect(screenerSyncVerdict('et_marketstats', counts!, 0).success).toBe(false);
  });
});

describe('ET Marketstats metric retention (AF-20261220-16)', () => {
  const metricDeletes = () => dbAsync.dbRun.mock.calls.filter(([sql]: any) => /DELETE FROM mc_general_metrics/.test(sql));
  beforeEach(() => {
    etApi.getEtMarketstatsScreenerDefs.mockResolvedValue([{ screenerKey: 'a', label: 'A' }]);
    dbAsync.dbTransaction.mockImplementation(async (cb: any) => cb({ all: vi.fn().mockResolvedValue([]), run: vi.fn() }));
  });

  it('drops only its own rows older than 30 days after a sync that saved something', async () => {
    etApi.fetchEtMarketstatsAllPages.mockResolvedValue({ dataList: [{ assetSymbol: 'TCS', data: [] }] });
    await syncEtMarketstatsScreeners();
    const [[sql, params]] = metricDeletes() as any;
    expect(sql).toMatch(/source_api = 'et_marketstats'/);
    expect((Date.now() - Date.parse(params[0])) / 86_400_000).toBeGreaterThanOrEqual(30);
    expect((Date.now() - Date.parse(params[0])) / 86_400_000).toBeLessThan(32);
  });

  it('keeps the old rows when every definition failed', async () => {
    etApi.fetchEtMarketstatsAllPages.mockRejectedValue(new Error('HTTP 503'));
    await syncEtMarketstatsScreeners();
    expect(metricDeletes()).toHaveLength(0);
  });
});

describe('Trendlyne save helper', () => {
  it('propagates a write failure so the sync loop counts the screener as failed', async () => {
    dbAsync.dbTransaction.mockRejectedValue(new Error('deadlock detected'));
    await expect(saveScreenerStocksToDB('s1', [{ stockId: '59', name: 'X', symbol: 'X' }]))
      .rejects.toThrow('deadlock detected');
  });
});

describe('screenerSyncVerdict', () => {
  it('throws when every definition failed', () => {
    expect(() => screenerSyncVerdict('trendlyne', { attempted: 10, failed: 10 }, 0.01)).toThrow(/all 10/);
  });
  it('degrades above the failure share and passes at or below it', () => {
    expect(screenerSyncVerdict('trendlyne', { attempted: 1013, failed: 11 }, 0.01))
      .toEqual({ success: false, failedSteps: ['trendlyne: 11/1013 screener definitions failed'] });
    expect(screenerSyncVerdict('trendlyne', { attempted: 1013, failed: 4 }, 0.01)).toEqual({ success: true });
  });
  it('passes an empty definition set', () => {
    expect(screenerSyncVerdict('et_marketstats', { attempted: 0, failed: 0 }, 0)).toEqual({ success: true });
  });
});
