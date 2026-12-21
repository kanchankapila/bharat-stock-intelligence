import { describe, it, expect, beforeEach, afterAll } from 'vitest';
import { dbAll, dbRun } from '../dbAsync';
import { classifyAggressor, recordDepth, recordTrade, flushOrderflowMinutes, resetOrderflowForTests } from '../orderflowMinutes';

const SYM = 'ZZFLOWTEST';
const T0 = Date.parse('2030-01-07T03:45:00Z');
const depth = { bestBid: 99, bestAsk: 101, spreadBps: 200, top5Imbalance: 0.2, bidLevels: 5 };
const clean = () => dbRun('DELETE FROM orderflow_minute WHERE symbol = ?', [SYM]);

beforeEach(async () => { resetOrderflowForTests(); await clean(); });
afterAll(clean);

describe('classifyAggressor', () => {
  const book = { bestBid: 99, bestAsk: 101 };
  it('classes a price by which side of the mid it traded', () => {
    expect(classifyAggressor(101, book)).toBe('buy');
    expect(classifyAggressor(100.5, book)).toBe('buy');
    expect(classifyAggressor(99, book)).toBe('sell');
    expect(classifyAggressor(100, book)).toBeNull();
  });
  it('says nothing without a two-sided book', () => {
    expect(classifyAggressor(101, undefined)).toBeNull();
    expect(classifyAggressor(101, { bestBid: 99, bestAsk: null })).toBeNull();
  });
});

describe('recordTrade', () => {
  it('does not use a book older than five seconds', () => {
    recordDepth(SYM, depth, T0);
    expect(recordTrade(SYM, 101, 1, T0 + 1_000)).toBe('buy');
    expect(recordTrade(SYM, 101, 1, T0 + 6_000)).toBeNull();
  });
});

describe('flushOrderflowMinutes', () => {
  const rows = () => dbAll<any>('SELECT * FROM orderflow_minute WHERE symbol = ? ORDER BY minute', [SYM]);

  it('writes only finished minutes, and merges the two halves of a restarted one', async () => {
    recordDepth(SYM, depth, T0 + 1_000);
    recordTrade(SYM, 101, 10, T0 + 2_000);
    recordTrade(SYM, 99, 4, T0 + 3_000);
    await flushOrderflowMinutes(T0 + 30_000);
    expect(await rows()).toHaveLength(0);
    await flushOrderflowMinutes(T0 + 60_000);

    recordDepth(SYM, { ...depth, top5Imbalance: 0.8, spreadBps: 100 }, T0 + 40_000);
    recordTrade(SYM, 100, 5, T0 + 41_000);
    await flushOrderflowMinutes(T0 + 60_000);

    const [r, ...rest] = await rows();
    expect(rest).toHaveLength(0);
    expect([r.trade_frames, Number(r.buy_qty), Number(r.sell_qty), Number(r.unknown_qty)]).toEqual([3, 10, 4, 5]);
    expect(Number(r.last_price)).toBe(100);
    expect(r.depth_frames).toBe(2);
    expect(Number(r.top5_imbalance)).toBeCloseTo(0.5);
    expect(Number(r.spread_bps)).toBeCloseTo(150);
    expect(Number(r.close_imbalance)).toBeCloseTo(0.8);
  });
});
