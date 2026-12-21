import { describe, it, expect, vi } from 'vitest';

const { mockDbAll } = vi.hoisted(() => ({ mockDbAll: vi.fn() }));
vi.mock('../dbAsync', async (importOriginal) => ({ ...(await importOriginal<object>()), dbAll: mockDbAll }));
vi.mock('../telegramService', () => ({ telegramService: {} }));

const { scanAlert } = await import('../technicalSignalsService');
const { fetchPicksSnapshot } = await import('../unifiedSignalBroadcast');

describe('technical scan alert', () => {
  it('says which direction the setup points', () => {
    const alert = scanAlert(
      { symbol: 'INFY', cmp: 1500, signalScore: 6, signals: [] },
      { signalType: 'SELL', entry: 1500, target: 1400, stop: 1550 },
      '2026-12-21T05:00:00.000Z',
    );
    expect(alert.signal).toMatchObject({ signalType: 'SELL', entryPrice: 1500, targetPrice: 1400, stopLoss: 1550 });
    expect(alert.source).toBe('technical_scan');
  });
});

describe('picks snapshot', () => {
  it('sends the latest ranked day with missing levels as null, not zero', async () => {
    mockDbAll.mockImplementation(async (sql: string) =>
      sql.includes('AS d FROM')
        ? [{ d: '2026-12-21' }]
        : [{ symbol: 'INFY', classification: 'Buy', conviction_level: 'A_HIGH', unified_score: 70, entry_zone_low: null, target_1: null, stop_loss: null, trade_reasoning: null }],
    );
    const snap = await fetchPicksSnapshot();
    expect(snap).toMatchObject({ type: 'picks_snapshot', day: '2026-12-21' });
    expect(snap!.picks).toEqual([{ symbol: 'INFY', classification: 'Buy', entry: null, target: null, stop: null }]);
  });

  it('sends nothing when no pick qualifies', async () => {
    mockDbAll.mockResolvedValue([]);
    expect(await fetchPicksSnapshot()).toBeNull();
  });
});
