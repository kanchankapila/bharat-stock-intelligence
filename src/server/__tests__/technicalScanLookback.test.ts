import { beforeEach, describe, expect, it, vi } from 'vitest';

/**
 * The scan loaded 300 calendar days (about 205 sessions) while WEEK_52_BREAKOUT and NEAR_52W_HIGH need 254, so
 * neither could fire; and a missing 200-day average was stored as the last close with above_sma200 = 0.
 */
vi.mock('../dbAsync', () => ({ dbGet: vi.fn(async () => undefined), dbAll: vi.fn(async () => []), dbTransaction: vi.fn() }));

import { dbAll } from '../dbAsync';
import { detectSignals, runTechnicalSignalScan, SCAN_LOOKBACK_DAYS } from '../technicalSignalsService';

function weekdayBars(end: string, calendarDays: number) {
  const rows = [];
  const endMs = Date.parse(end);
  for (let k = calendarDays; k >= 0; k--) {
    const d = new Date(endMs - k * 86_400_000);
    if (d.getUTCDay() === 0 || d.getUTCDay() === 6) continue;
    const close = 100 + rows.length;
    rows.push({ date: d.toISOString().slice(0, 10), open: close, high: close + 0.5, low: close - 1, close, volume: 1000 });
  }
  return rows;
}

describe('technical scan lookback', () => {
  beforeEach(() => vi.mocked(dbAll).mockClear());

  it('loads enough history for the 52-week patterns, even after 20 exchange holidays', () => {
    const rows = weekdayBars('2026-12-23', SCAN_LOOKBACK_DAYS).slice(20);
    expect(rows.length).toBeGreaterThanOrEqual(254);
    expect(detectSignals(rows).signals.map(s => s.type)).toContain('WEEK_52_BREAKOUT');
  });

  it('asks the database for that window and leaves suspect bars out', async () => {
    await runTechnicalSignalScan({ date: '2026-12-23' });
    const call = vi.mocked(dbAll).mock.calls.find(([sql]) => /FROM stock_ohlcv\s+WHERE date <= \?/.test(sql));
    expect(call).toBeDefined();
    const [upper, lower] = call![1] as string[];
    expect((Date.parse(upper) - Date.parse(lower)) / 86_400_000).toBeGreaterThanOrEqual(400);
    expect(call![0]).toMatch(/COALESCE\(is_suspect,\s*0\)\s*=\s*0/);
  }, 30_000);
});

describe('moving averages without a full window', () => {
  it('are unknown, not the last close', () => {
    const r = detectSignals(weekdayBars('2026-12-23', 94));
    expect(r.sma50).not.toBeNull();
    expect(r.sma200).toBeNull();
    expect(r.aboveSma200).toBeNull();
  });
});
