import { describe, it, expect, vi } from 'vitest';
import { alertText, applyDepth, dispatchFrame } from './useWebSocket';

const frame = (type: string, extra: object = {}) => JSON.stringify({ type, symbol: 'INFY', timestamp: 't', ...extra });

describe('dispatchFrame', () => {
  it('hands a market tick to onMessage but never makes it the last alert', () => {
    for (const type of ['market_depth', 'market_quote', 'market_trade']) {
      const setAlert = vi.fn();
      const onMessage = vi.fn();
      dispatchFrame(frame(type), setAlert, onMessage);
      expect(onMessage).toHaveBeenCalledTimes(1);
      expect(setAlert).not.toHaveBeenCalled();
    }
  });

  it('makes a signal the last alert', () => {
    const setAlert = vi.fn();
    dispatchFrame(frame('new_signal'), setAlert);
    expect(setAlert).toHaveBeenCalledWith(expect.objectContaining({ type: 'new_signal', symbol: 'INFY' }));
  });

  it('ignores a malformed frame', () => {
    const setAlert = vi.fn();
    dispatchFrame('{', setAlert);
    expect(setAlert).not.toHaveBeenCalled();
  });
});

describe('applyDepth', () => {
  const depth: Parameters<typeof applyDepth>[1] = { type: 'market_depth', flow: { hcSym: 'A', bestBid: 1 } };

  it('keeps the order book when a quote or trade for the same symbol follows', () => {
    const book = applyDepth({}, depth);
    expect(applyDepth(book, { type: 'market_quote', flow: { hcSym: 'A' } })).toBe(book);
    expect(applyDepth(book, { type: 'market_trade', flow: { hcSym: 'A' } })).toBe(book);
    expect(book.A.flow?.bestBid).toBe(1);
  });
});

describe('alertText', () => {
  it('names the direction of a signal and summarises a picks snapshot', () => {
    expect(alertText({ type: 'new_signal', symbol: 'INFY', timestamp: 't', source: 'technical_scan', signal: { signalType: 'SELL' } as any }))
      .toEqual({ title: 'Live Alert: INFY', body: 'New SELL signal (technical_scan)' });
    const picks = ['A', 'B', 'C', 'D', 'E'].map((symbol) => ({ symbol }));
    expect(alertText({ type: 'picks_snapshot', symbol: '', timestamp: 't', day: '2026-12-21', picks }))
      .toEqual({ title: 'Top picks ranked 2026-12-21', body: 'A, B, C and 2 more' });
  });
});
