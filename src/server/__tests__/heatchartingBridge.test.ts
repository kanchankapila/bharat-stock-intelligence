import { describe, it, expect, vi, beforeEach } from 'vitest';

const { mockBroadcastMarketFlow } = vi.hoisted(() => ({
  mockBroadcastMarketFlow: vi.fn(),
}));

vi.mock('../websocketService', () => ({
  wsSignalService: {
    broadcastMarketFlow: mockBroadcastMarketFlow,
  },
}));

const { mockAuthorized, mockSpawn, mockLoopback, limiter } = vi.hoisted(() => ({
  mockAuthorized: vi.fn(), mockSpawn: vi.fn(), mockLoopback: vi.fn(() => false), limiter: { limited: false },
}));
vi.mock('../internalAuth', () => ({
  isAuthorizedInternalOrUser: mockAuthorized,
  isLoopbackRequest: mockLoopback,
  makeRateLimiter: () => () => limiter.limited,
}));
vi.mock('child_process', () => ({ spawn: mockSpawn }));
const { mockMarketOpen } = vi.hoisted(() => ({ mockMarketOpen: vi.fn(async () => true) }));
vi.mock('../marketStatusService', () => ({ isMarketOpen: mockMarketOpen }));

import { EventEmitter } from 'events';
import { forwardHeatChartingEvent, extractSymbol, handleHeatChartingHistory, handleHeatChartingNifty50, handleHeatChartingStatus,
  startHeatChartingBridge, stopHeatChartingBridge } from '../heatchartingBridge';

function fakeRes() {
  const res: any = { statusCode: 200, body: undefined };
  res.status = (c: number) => { res.statusCode = c; return res; };
  res.json = (b: unknown) => { res.body = b; return res; };
  return res;
}

describe('heatchartingBridge routes (AF-20261204-05)', () => {
  it('refuse an unauthorised caller before touching the paid session', async () => {
    mockAuthorized.mockResolvedValue(false);
    const fetchSpy = vi.spyOn(globalThis, 'fetch');
    for (const h of [handleHeatChartingNifty50, handleHeatChartingHistory, handleHeatChartingStatus]) {
      const res = fakeRes();
      await h({ query: {}, socket: {} } as any, res);
      expect(res.statusCode).toBe(401);
    }
    expect(fetchSpy).not.toHaveBeenCalled();
    fetchSpy.mockRestore();
  });

  it('rate-limits remote callers on the vendor routes only, never the app on loopback', async () => {
    mockAuthorized.mockResolvedValue(true);
    limiter.limited = true;
    const fetchStub = vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response('{"symbols":[],"bars":[]}'));
    try {
      mockLoopback.mockReturnValue(false);
      for (const h of [handleHeatChartingNifty50, handleHeatChartingHistory]) {
        const res = fakeRes();
        await h({ query: {}, socket: {} } as any, res);
        expect(res.statusCode).toBe(429);
      }
      const status = fakeRes();
      await handleHeatChartingStatus({ query: {}, socket: {} } as any, status);
      expect(status.statusCode).not.toBe(429);
      mockLoopback.mockReturnValue(true);
      const local = fakeRes();
      await handleHeatChartingHistory({ query: {}, socket: {} } as any, local);
      expect(local.statusCode).not.toBe(429);
    } finally {
      limiter.limited = false;
      mockLoopback.mockReturnValue(false);
      fetchStub.mockRestore();
    }
  });
});

describe('heatchartingBridge child (AF-20261204-05)', () => {
  async function withFakeStream(run: (children: any[]) => Promise<void>) {
    vi.useFakeTimers();
    const children: any[] = [];
    mockSpawn.mockReset();
    mockSpawn.mockImplementation(() => {
      const c: any = new EventEmitter();
      c.stdout = new EventEmitter(); c.stderr = new EventEmitter(); c.kill = vi.fn(); c.killed = false;
      children.push(c);
      return c;
    });
    const old = process.env.HEATCHARTING_COOKIE;
    process.env.HEATCHARTING_COOKIE = 'hc_sess=x';
    try {
      await run(children);
    } finally {
      stopHeatChartingBridge();
      mockMarketOpen.mockResolvedValue(true);
      vi.useRealTimers();
      if (old === undefined) delete process.env.HEATCHARTING_COOKIE; else process.env.HEATCHARTING_COOKIE = old;
    }
  }

  it('respawns the stream after it exits, and stops for good on shutdown', () => withFakeStream(async (children) => {
    startHeatChartingBridge({ nifty50: true });
    await vi.advanceTimersByTimeAsync(0);
    expect(mockSpawn).toHaveBeenCalledTimes(1);
    children[0].emit('exit', 1, null);
    await vi.advanceTimersByTimeAsync(60_000);
    expect(mockSpawn).toHaveBeenCalledTimes(2);
    stopHeatChartingBridge();
    expect(children[1].kill).toHaveBeenCalled();
    children[1].emit('exit', null, 'SIGTERM');
    await vi.advanceTimersByTimeAsync(600_000);
    expect(mockSpawn).toHaveBeenCalledTimes(2);
  }));

  it('streams only while the market is open', () => withFakeStream(async (children) => {
    mockMarketOpen.mockResolvedValue(false);
    startHeatChartingBridge({ nifty50: true });
    await vi.advanceTimersByTimeAsync(600_000);
    expect(mockSpawn).not.toHaveBeenCalled();

    mockMarketOpen.mockResolvedValue(true);
    await vi.advanceTimersByTimeAsync(60_000);
    expect(mockSpawn).toHaveBeenCalledTimes(1);

    mockMarketOpen.mockResolvedValue(false);
    await vi.advanceTimersByTimeAsync(60_000);
    expect(children[0].kill).toHaveBeenCalled();
    children[0].emit('exit', null, 'SIGTERM');
    await vi.advanceTimersByTimeAsync(600_000);
    expect(mockSpawn).toHaveBeenCalledTimes(1);
  }));
});

describe('heatchartingBridge', () => {
  beforeEach(() => {
    mockBroadcastMarketFlow.mockClear();
  });

  it('maps a HeatCharting key to the NSE symbol and never serves the numeric id', () => {
    expect(extractSymbol('IN:NSE_EQ:383', { 'IN:NSE_EQ:383': 'BEL' })).toBe('BEL');
    expect(extractSymbol('IN:BSE_EQ:500180')).toBeNull();
  });

  it('forwards depth, quote, and trade events to wsSignalService', () => {
    expect(forwardHeatChartingEvent({
      k: 'd',
      hc_sym: 'IN:NSE_EQ:383',
      best_bid: 419.15,
      best_ask: 419.25,
      mid_price: 419.2,
      spread_bps: 2.38,
      top5_imbalance: 0.25,
      total_imbalance: 0.1,
      bid_levels: 200,
      ask_levels: 200,
    }, { 'IN:NSE_EQ:383': 'BEL' })).toBe(true);

    expect(mockBroadcastMarketFlow).toHaveBeenCalledWith(
      'market_depth',
      'BEL',
      expect.objectContaining({
        hcSym: 'IN:NSE_EQ:383',
        bestBid: 419.15,
        bestAsk: 419.25,
        bidLevels: 200,
      }),
      419.2,
    );

    expect(forwardHeatChartingEvent({ k: 'q', hc_sym: 'IN:NSE_EQ:1333', symbol: 'HDFCBANK', ltp: 865.3 })).toBe(true);
    expect(forwardHeatChartingEvent({ k: 't', hc_sym: 'IN:NSE_EQ:1333', symbol: 'HDFCBANK', price: 865.4, qty: 10, side: 'B' })).toBe(true);
    mockBroadcastMarketFlow.mockClear();
    // AF-20261204-05: an event with no NSE symbol used to go out as '1333'
    expect(forwardHeatChartingEvent({ k: 'q', hc_sym: 'IN:NSE_EQ:1333', ltp: 865.3 })).toBe(false);
    expect(mockBroadcastMarketFlow).not.toHaveBeenCalled();
    expect(forwardHeatChartingEvent({ k: 'hello' })).toBe(false);
  });

  it('labels a trade that arrives without a side from the latest book, and keeps the vendor side when there is one', () => {
    const at = { hc_sym: 'IN:NSE_EQ:1', symbol: 'ZZSIDE' };
    forwardHeatChartingEvent({ ...at, k: 'd', best_bid: 99, best_ask: 101 });
    mockBroadcastMarketFlow.mockClear();
    forwardHeatChartingEvent({ ...at, k: 't', price: 101, qty: 5, side: null });
    forwardHeatChartingEvent({ ...at, k: 't', price: 101, qty: 5, side: 'S' });
    expect(mockBroadcastMarketFlow.mock.calls.map((c) => [c[2].side, c[2].sideInferred])).toEqual([['buy', true], ['S', false]]);
  });
});
