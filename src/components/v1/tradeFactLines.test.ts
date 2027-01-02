import { describe, expect, it } from 'vitest';
import { deliveryNote, riseCaution, tradeFactLines } from './tradeFactLines';

// The live NITINSPIN plan of 2026-12-22: entry 771.52-783.88 (mid 777.70), stop 761.12, target 810.87.
const FACTS = {
  circuitLock: null, lastBarDate: '2026-12-19', onAsm: false, gsmStage: 0,
  medianTradedCr: 181.8, tradedSessions: 60, tradedAsOf: '2026-12-21',
  hv20: 27.58, hvDate: '2026-12-21', nextResultDate: '2027-02-10', resultSnapshotDate: '2026-12-21',
  rise: { date: '2026-12-21', stockPct: 5.2, marketPct: 0.5, liquid: true, recentResults: false, resultsReadTo: '2026-12-20' },
};
const PICK = {
  classification: 'Buy', entry_zone_low: 771.52, entry_zone_high: 783.88, stop_loss: 761.12, target_1: 810.87,
  valid_until: '2026-12-29T10:00:00.000Z',
  liveCheck: { state: 'STOP_HIT', label: 'Stop touched today: plan invalid', invalidated: true },
  planEvents: ['F&O expiry 29 Dec'], eventRisk: [], tradeFacts: FACTS,
};
const line = (pick: any, key: string) => tradeFactLines(pick, 0.5).find(l => l.key === key)!;

describe('deliveryNote', () => {
  const d = { date: '2027-01-01', times: 6.2, movePct: -3.1 };
  it('says how large the delivery was and what the price did, for a jump of 3 times or more only', () => {
    expect(deliveryNote(d)).toBe('Delivery on 1 January was 6 times its usual level, price down 3.1%. Check the news.');
    expect(deliveryNote({ ...d, times: 3.5, movePct: 0.4 })).toBe('Delivery on 1 January was 3.5 times its usual level, price up 0.4%. Check the news.');
    expect(deliveryNote({ ...d, movePct: 0.02 })).toContain('price unchanged');
    expect(deliveryNote({ ...d, times: 2.99 })).toBeNull();
  });
  it('leaves the price out when it is not known for that day, and says nothing without a delivery figure', () => {
    expect(deliveryNote({ ...d, movePct: null })).toBe('Delivery on 1 January was 6 times its usual level. Check the news.');
    for (const x of [null, undefined, { ...d, times: null }]) expect(deliveryNote(x)).toBeNull();
  });
});

describe('tradeFactLines', () => {
  it('puts an invalidated plan first, as a warning', () => {
    const first = tradeFactLines(PICK, 0.5)[0];
    expect(first).toMatchObject({ key: 'today', tone: 'warn', text: 'Stop touched today: plan invalid' });
  });

  it('states stop distance in percent and in daily volatility units (hv20 annualised, so /sqrt(252))', () => {
    expect(line(PICK, 'stop').text).toBe('2.13% from entry mid · 1.2 × daily σ (20-day)');
  });

  it('shows the target gross and after the round-trip cost', () => {
    expect(line(PICK, 'target').text).toBe('4.27% gross · 3.77% after 0.5% round trip');
  });

  it('says "not reported" when volatility is missing, never a zero multiple', () => {
    const t = line({ ...PICK, tradeFacts: { ...FACTS, hv20: null } }, 'stop').text;
    expect(t).toBe('2.13% from entry mid · volatility not reported');
  });

  it('reads asm 0 / gsm 0 as off both lists, and a listed name as a warning', () => {
    expect(line(PICK, 'surveillance')).toMatchObject({ tone: 'ok', text: 'Not on ASM or GSM' });
    expect(line({ ...PICK, tradeFacts: { ...FACTS, onAsm: true } }, 'surveillance')).toMatchObject({ tone: 'warn', text: "On NSE's ASM list" });
    expect(line({ ...PICK, tradeFacts: { ...FACTS, gsmStage: 2 } }, 'surveillance')).toMatchObject({ tone: 'warn', text: 'GSM stage 2' });
  });

  it('flags a price-band lock on the last daily bar', () => {
    expect(line(PICK, 'band')).toMatchObject({ tone: 'ok', text: 'Not band-locked on 2026-12-19 (last daily bar)' });
    expect(line({ ...PICK, tradeFacts: { ...FACTS, circuitLock: 'UPPER' } }, 'band'))
      .toMatchObject({ tone: 'warn', text: 'Locked at upper circuit on 2026-12-19: buy orders may not have filled' });
  });

  it('cautions on a Buy that rose 3 points more than the average stock with no recent results', () => {
    const l = line(PICK, 'rise');
    expect(l.tone).toBe('warn');
    expect(l.text).toBe('+5.2% on 2026-12-21, 4.7 points more than the average stock, with no results in 20 sessions (filings read to 2026-12-20). '
      + 'Since 2024 such stocks, bought the next morning, trailed the average by 0.38% over 3 sessions before costs; 58% trailed.');
    expect(riseCaution(FACTS.rise)).toBe('Rose 4.7 points more than the average stock on 2026-12-21, no recent results: such stocks tended to lag over the next 3 sessions');
  });

  it('gives no caution where the test found or covered none, and never on a Sell', () => {
    const rise = (r: object) => ({ ...PICK, tradeFacts: { ...FACTS, rise: { ...FACTS.rise, ...r } } });
    for (const r of [{ stockPct: 3.4 }, { recentResults: true }, { recentResults: null }, { liquid: false }]) {
      expect(riseCaution({ ...FACTS.rise, ...r })).toBeNull();
      expect(line(rise(r), 'rise').tone).not.toBe('warn');
    }
    expect(line(rise({ stockPct: 3.4 }), 'rise')).toMatchObject({ tone: 'ok', text: '+3.4% on 2026-12-21, average stock +0.5%' });
    expect(line(rise({ recentResults: null }), 'rise')).toMatchObject({ tone: 'muted', text: '+5.2% on 2026-12-21, average stock +0.5% · results dates not reported' });
    expect(line({ ...PICK, classification: 'Sell' }, 'rise')).toBeUndefined();
    expect(riseCaution(null)).toBeNull();
  });

  it('gives traded value with its sample, and warns below the Rs 5 cr floor', () => {
    expect(line(PICK, 'value')).toMatchObject({ tone: 'ok', text: '₹181.8 cr a day (median, 60 sessions to 2026-12-21)' });
    expect(line({ ...PICK, tradeFacts: { ...FACTS, medianTradedCr: 3.2 } }, 'value').tone).toBe('warn');
  });

  it('dates results and warns only when they fall inside the plan', () => {
    expect(line(PICK, 'results')).toMatchObject({ tone: 'ok', text: '2027-02-10, after the plan ends (calendar of 2026-12-21)' });
    expect(line({ ...PICK, tradeFacts: { ...FACTS, nextResultDate: '2026-12-24' } }, 'results'))
      .toMatchObject({ tone: 'warn', text: '2026-12-24, inside the plan (calendar of 2026-12-21)' });
  });

  it('lists scheduled events and bearish news, and says none when the list is empty', () => {
    expect(line(PICK, 'events')).toMatchObject({ tone: 'warn', text: 'F&O expiry 29 Dec' });
    expect(line(PICK, 'news')).toMatchObject({ tone: 'ok', text: 'None since publication' });
  });

  it('says "not reported" for every fact when the server sent none (not yet deployed)', () => {
    const bare = { ...PICK, liveCheck: undefined, planEvents: undefined, eventRisk: undefined, tradeFacts: undefined };
    for (const key of ['today', 'band', 'rise', 'surveillance', 'value', 'results', 'events', 'news']) {
      expect(line(bare, key)).toMatchObject({ tone: 'muted', text: 'not reported' });
    }
    expect(line(bare, 'stop').text).toBe('2.13% from entry mid · volatility not reported');
  });

  it('marks stop and target as belonging to an expired plan', () => {
    const exp = { ...PICK, planStatus: 'EXPIRED' };
    expect(line(exp, 'stop')).toMatchObject({ tone: 'muted', text: 'Expired plan · 2.13% from entry mid · 1.2 × daily σ (20-day)' });
    expect(line(exp, 'target')).toMatchObject({ tone: 'muted', text: 'Expired plan · 4.27% gross · 3.77% after 0.5% round trip' });
  });

  it('says a Sell or Hold row has no long plan to check, and drops the buy-order clause from a lock', () => {
    const sell = { ...PICK, classification: 'Strong Sell', liveCheck: null, tradeFacts: { ...FACTS, circuitLock: 'UPPER' } };
    expect(line(sell, 'today')).toMatchObject({ tone: 'muted', text: 'No live check: plans are long-only, this row is Strong Sell' });
    expect(line(sell, 'band')).toMatchObject({ tone: 'warn', text: 'Locked at upper circuit on 2026-12-19' });
  });

  it('says the check waits for the next session when the server sent a null live check', () => {
    expect(line({ ...PICK, liveCheck: null }, 'today')).toMatchObject({ tone: 'muted', text: 'Checked once the next session opens' });
  });
});
