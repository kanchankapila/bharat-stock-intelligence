import { beforeEach, describe, expect, it, vi } from 'vitest';

const mockDbAll = vi.hoisted(() => vi.fn());
const mockDbRun = vi.hoisted(() => vi.fn());
const mockSend = vi.hoisted(() => vi.fn());
const mockIsConfigured = vi.hoisted(() => vi.fn());
vi.mock('../dbAsync', () => ({ dbAll: mockDbAll, dbRun: mockDbRun }));
vi.mock('../telegramService', () => ({
  sanitizeMarkdown: (s: string) => s,
  telegramService: { isConfigured: mockIsConfigured, sendMarkdownMessage: mockSend },
}));

import { checkRecPlanHits, detectPlanHits, formatPlanHits, istWindowStart, naiveUtcIso, summarizePlanCohort, type PlanBarRow } from '../recPlanAlerts';

const row = (o: Partial<PlanBarRow>): PlanBarRow => ({
  id: 1, symbol: 'ABC', stop_loss: 95, trailing_stop: null, target_1: 110,
  stop_alerted_at: null, target_alerted_at: null, day_low: 100, day_high: 105, ...o,
});

describe('detectPlanHits (AF-20261117-15)', () => {
  it('uses the trailing stop when it has ratcheted above the published stop', () => {
    const [hit] = detectPlanHits([row({ trailing_stop: 101, day_low: 100.5 })]);
    expect(hit).toMatchObject({ kind: 'TRAILING_STOP', level: 101, price: 100.5 });
  });

  it('differentiates wick graze from confirmed breach via last_close', () => {
    const [wick] = detectPlanHits([row({ day_low: 94, last_close: 96 })]);
    expect(wick).toMatchObject({ kind: 'STOP', level: 95, price: 94, confirmed: false, lastPrice: 96 });

    const [confirmed] = detectPlanHits([row({ day_low: 94, last_close: 93 })]);
    expect(confirmed).toMatchObject({ kind: 'STOP', level: 95, price: 94, confirmed: true, lastPrice: 93 });
  });

  it('formats wick graze with bounce price and adds macro warning on stop velocity', () => {
    const [hit] = detectPlanHits([row({ day_low: 94, last_close: 96 })]);
    const text = formatPlanHits([hit], '2026-11-23');
    expect(text).toContain('wick-grazed (low ₹94.00, bounced to ₹96.00)');

    // 8 stops trigger macro warning
    const eightHits = Array.from({ length: 8 }, (_, i) => ({
      id: i + 1, symbol: `SYM${i}`, kind: 'STOP' as const, level: 100, price: 98, confirmed: true,
    }));
    const macroText = formatPlanHits(eightHits, '2026-11-23');
    expect(macroText).toContain('Macro Alert');
    expect(macroText).toContain('8 stocks touched a stop');
  });

  it('flags a target reached and stays silent when no level is touched', () => {
    expect(detectPlanHits([row({ day_high: 111 })])).toEqual([
      expect.objectContaining({ kind: 'TARGET', level: 110 }),
    ]);
    expect(detectPlanHits([row({})])).toEqual([]);
  });

  it('never re-alerts, and sends no target alert after a stop-out', () => {
    expect(detectPlanHits([row({ day_low: 90, stop_alerted_at: '2026-11-18' })])).toEqual([]);
    expect(detectPlanHits([row({ day_high: 120, stop_alerted_at: '2026-11-18' })])).toEqual([]);
    expect(detectPlanHits([row({ day_high: 120, target_alerted_at: '2026-11-18' })])).toEqual([]);
  });
});

describe('checkRecPlanHits delivery', () => {
  beforeEach(() => {
    mockDbAll.mockReset();
    mockDbRun.mockReset();
    mockSend.mockReset();
    mockIsConfigured.mockReset().mockResolvedValue(true);
  });

  it('stamps the alerted rows only after Telegram accepts the message', async () => {
    mockDbAll.mockResolvedValue([row({ id: 7, day_low: 90 }), row({ id: 8, day_high: 112 })]);
    mockSend.mockResolvedValue(true);
    const res = await checkRecPlanHits(new Date('2026-11-18T06:00:00Z'));
    expect(res.alerted).toBe(2);
    expect(String(mockSend.mock.calls[0][0])).toContain('2026-11-18');
    const sql = mockDbRun.mock.calls.map(c => [String(c[0]), c[1]]);
    expect(sql).toEqual([
      [expect.stringContaining('stop_alerted_at = now()'), [7]],
      [expect.stringContaining('target_alerted_at = now()'), [8]],
    ]);
    expect(mockDbAll.mock.calls[0][1]).toEqual(['2026-11-18T09:15:00+05:30', '2026-11-18']);
  });

  it('throws and leaves rows unstamped when delivery fails, so the next tick retries', async () => {
    mockDbAll.mockResolvedValue([row({ day_low: 90 })]);
    mockSend.mockResolvedValue(false);
    await expect(checkRecPlanHits()).rejects.toThrow(/delivery failed/);
    expect(mockDbRun).not.toHaveBeenCalled();
  });

  it('skips notification without failing the intraday job when Telegram is unconfigured', async () => {
    mockDbAll.mockResolvedValue([row({ day_low: 90 })]);
    mockIsConfigured.mockResolvedValue(false);

    await expect(checkRecPlanHits()).resolves.toEqual({ checked: 1, alerted: 0 });
    expect(mockSend).not.toHaveBeenCalled();
    expect(mockDbRun).not.toHaveBeenCalled();
  });
});

describe('15-min alert monitor window and per-timeframe summary (AF-20261202-08)', () => {
  it('"Today" is the IST calendar day, not the last 24 hours', () => {
    // 01:30 IST on 12-03 is still 12-02 in UTC; a rolling 24h window would reach back into 12-02's session.
    expect(istWindowStart(new Date('2026-12-02T20:00:00Z'), 1)).toBe('2026-12-03');
    expect(istWindowStart(new Date('2026-12-02T10:00:00Z'), 1)).toBe('2026-12-02');
    expect(istWindowStart(new Date('2026-12-02T10:00:00Z'), 7)).toBe('2026-11-26');
    expect(istWindowStart(new Date('2026-12-02T10:00:00Z'), 0)).toBeNull();
  });

  it('counts plans that touched neither level and reports break-even beside success', () => {
    const [s] = summarizePlanCohort([
      { grp: 'intraday', plans: '100', target: '10', stop: '20', both: '2', avg_break_even: 0.378 },
    ]);
    expect(s).toEqual({
      timeframe: 'intraday', plans: 100, targetHits: 10, stopHits: 20, trailHits: 0, bothHits: 2, neither: 68,
      successPct: 33.3, breakEvenPct: 37.8, graded: 0, avgNetReturnPct: null,
    });
  });

  it('leaves success and break-even blank when nothing was decided or no level is usable', () => {
    const [s] = summarizePlanCohort([{ grp: 'long_term', plans: 5, target: 0, stop: 0, both: 0, avg_break_even: null }]);
    expect(s.successPct).toBeNull();
    expect(s.breakEvenPct).toBeNull();
    expect(s.neither).toBe(5);
  });

  it('keeps trailed exits at or above entry out of the stop-loss count and reports graded net return (AF-20261217-04)', () => {
    const [s] = summarizePlanCohort([{
      grp: 'long_term', plans: '100', target: '20', stop: '30', both: '0', trail: '10',
      avg_break_even: 0.36, graded: '40', avg_net_return: 0.0612,
    }]);
    expect(s).toMatchObject({ targetHits: 20, stopHits: 30, trailHits: 10, neither: 40, successPct: 40, graded: 40, avgNetReturnPct: 0.06 });
  });
});

describe('alert message counts stocks, not overlapping plans (AF-20261217-04)', () => {
  it('lists a stock once with its plan count, and the macro warning counts distinct stocks', () => {
    const hits = Array.from({ length: 9 }, (_, i) => ({
      id: i + 1, symbol: 'ONE', kind: 'STOP' as const, level: 100, price: 98, confirmed: true,
    }));
    const text = formatPlanHits(hits, '2026-12-17');
    expect(text.match(/\*ONE\*/g)).toHaveLength(1);
    expect(text).toContain('(9 open plans)');
    expect(text).not.toContain('Macro Alert');
  });

  it('labels a trailing stop at or above entry as a protected exit, not a stop-loss', () => {
    const [hit] = detectPlanHits([row({ entry_price: 100, trailing_stop: 102, day_low: 101.5 })]);
    expect(formatPlanHits([hit], '2026-12-17')).toContain('at/above entry, gain protected');
  });
});

describe('ranker cycle time (AF-20261202-13)', () => {
  it('marks a naive UTC cycle_at as UTC so the browser does not read it as local time', () => {
    expect(naiveUtcIso('2026-12-02T10:00:17.009147')).toBe('2026-12-02T10:00:17.009147Z');
    expect(new Date(naiveUtcIso('2026-12-02T10:00:17')!).toISOString()).toBe('2026-12-02T10:00:17.000Z');
    expect(naiveUtcIso('2026-12-02T10:00:17Z')).toBe('2026-12-02T10:00:17Z');
    expect(naiveUtcIso('2026-12-02T15:30:17+05:30')).toBe('2026-12-02T15:30:17+05:30');
    expect(naiveUtcIso(null)).toBeNull();
  });
});
