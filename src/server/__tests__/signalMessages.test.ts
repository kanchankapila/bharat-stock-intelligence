import { describe, it, expect, vi } from 'vitest';

const { mockDbAll } = vi.hoisted(() => ({ mockDbAll: vi.fn() }));
vi.mock('../dbAsync', async (importOriginal) => ({ ...(await importOriginal<object>()), dbAll: mockDbAll }));
vi.mock('../telegramService', () => ({ telegramService: {} }));

const { scanAlert } = await import('../technicalSignalsService');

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
