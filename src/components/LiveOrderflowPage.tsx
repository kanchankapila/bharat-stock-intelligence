import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  CandlestickSeries,
  HistogramSeries,
  createChart,
  type IChartApi,
  type ISeriesApi,
  type UTCTimestamp,
} from 'lightweight-charts';
import { Activity, RefreshCw, Wifi, WifiOff } from 'lucide-react';
import { applyDepth, useWebSocket, type MarketFlowPayload, type SignalAlert } from '../hooks/useWebSocket';
import { isNseMarketOpen } from '../lib/timeFormat';

interface Nifty50Symbol {
  s: string;
  id: string;
  sym: string;
  name?: string;
}

interface OrderflowBar {
  t: number;
  o: number;
  h: number;
  l: number;
  c: number;
  v: number | null;
  bv: number | null;
  sell_volume: number | null;
  orderflow_delta: number | null;
  oi: number | null;
}

interface LiveFeedEntry {
  id: string;
  type: SignalAlert['type'];
  symbol: string;
  price?: number;
  flow?: MarketFlowPayload;
  timestamp: string;
}

const FALLBACK_SYMBOLS: Nifty50Symbol[] = [
  { s: 'IN:NSE_EQ:2885', id: '2885', sym: 'RELIANCE', name: 'Reliance Industries' },
  { s: 'IN:NSE_EQ:1333', id: '1333', sym: 'HDFCBANK', name: 'HDFC Bank' },
  { s: 'IN:NSE_EQ:383', id: '383', sym: 'BEL', name: 'Bharat Electronics' },
];

const INTERVALS = [
  { label: '1m', ms: '60000' },
  { label: '5m', ms: '300000' },
  { label: '15m', ms: '900000' },
  { label: '1h', ms: '3600000' },
];

const IST_OFFSET_SEC = 19_800; // Display IST wall-clock time on lightweight-charts UTC axis

function toChartSec(ms: number): UTCTimestamp {
  return (Math.floor(ms / 1000) + IST_OFFSET_SEC) as UTCTimestamp;
}

function formatImbalance(val: number | null | undefined): string {
  if (val === null || val === undefined || !Number.isFinite(val)) return '—';
  return `${val >= 0 ? '+' : ''}${(val * 100).toFixed(1)}%`;
}

export const LiveOrderflowPage: React.FC = () => {
  const [symbols, setSymbols] = useState<Nifty50Symbol[]>(FALLBACK_SYMBOLS);
  const [selectedHcSym, setSelectedHcSym] = useState<string>('IN:NSE_EQ:2885');
  const [intervalMs, setIntervalMs] = useState<string>('300000');
  const [bars, setBars] = useState<OrderflowBar[]>([]);
  const [provider, setProvider] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [depthBySym, setDepthBySym] = useState<Record<string, LiveFeedEntry>>({});
  const [feedLog, setFeedLog] = useState<LiveFeedEntry[]>([]);
  const [bridgeStatus, setBridgeStatus] = useState<{
    running?: boolean;
    upstreamFeed?: string | null;
    lastHelloAt?: string | null;
    lastEventAt?: string | null;
  } | null>(null);

  const chartWrapRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const candleRef = useRef<ISeriesApi<'Candlestick'> | null>(null);
  const deltaRef = useRef<ISeriesApi<'Histogram'> | null>(null);
  const latestBarRef = useRef<OrderflowBar | null>(null);

  const wsUrl = useMemo(() => {
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    return `${proto}//${window.location.host}/signals`;
  }, []);

  const selectedMeta = useMemo(
    () => symbols.find((s) => s.s === selectedHcSym) ?? { s: selectedHcSym, id: '', sym: selectedHcSym.split(':').pop() || selectedHcSym },
    [symbols, selectedHcSym],
  );

  const tape = feedLog.filter((i) => i.type === 'market_trade' && i.flow?.hcSym === selectedHcSym);
  const sided = tape.reduce((a, i) => (i.flow?.side === 'buy' ? { ...a, buy: a.buy + (i.flow.qty ?? 0) }
    : i.flow?.side === 'sell' ? { ...a, sell: a.sell + (i.flow.qty ?? 0) } : a), { buy: 0, sell: 0 });
  const buyShare = sided.buy + sided.sell > 0 ? Math.round((100 * sided.buy) / (sided.buy + sided.sell)) : null;

  const { isConnected } = useWebSocket({
    url: wsUrl,
    topics: ['market'],
    onMessage: (msg) => {
      if (msg.type !== 'market_depth' && msg.type !== 'market_quote' && msg.type !== 'market_trade') {
        return;
      }
      const hcSym = msg.marketFlow?.hcSym;
      const entry: LiveFeedEntry = {
        id: `${msg.timestamp}-${Math.random().toString(36).slice(2, 7)}`,
        type: msg.type,
        symbol: msg.symbol,
        price: msg.price,
        flow: msg.marketFlow,
        timestamp: msg.timestamp,
      };
      setDepthBySym((prev) => applyDepth(prev, entry));
      if (entry.type === 'market_trade' && hcSym === selectedHcSym) {
        setFeedLog((prev) => [entry, ...prev].slice(0, 40));
      }

      // Live-tick the active candlestick bar if price updates match selected symbol
      const livePrice = msg.price ?? msg.marketFlow?.midPrice;
      if (
        livePrice &&
        Number.isFinite(livePrice) &&
        (hcSym === selectedHcSym || msg.symbol === selectedMeta.sym) &&
        candleRef.current &&
        latestBarRef.current
      ) {
        const b = latestBarRef.current;
        const updated: OrderflowBar = {
          ...b,
          h: Math.max(b.h, livePrice),
          l: Math.min(b.l, livePrice),
          c: livePrice,
        };
        latestBarRef.current = updated;
        candleRef.current.update({
          time: toChartSec(updated.t),
          open: updated.o,
          high: updated.h,
          low: updated.l,
          close: updated.c,
        });
      }
    },
  });

  // Load Nifty 50 list once
  useEffect(() => {
    let cancelled = false;
    fetch('/api/heatcharting/nifty50')
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (!cancelled && data?.symbols?.length) {
          setSymbols(data.symbols);
        }
      })
      .catch(() => {
        // Keep fallback symbols if endpoint unavailable
      });
    return () => { cancelled = true; };
  }, []);

  const loadHistory = async (sym = selectedHcSym, ms = intervalMs) => {
    setLoading(true);
    setError(null);
    try {
      const qs = new URLSearchParams({ sym, ms, want: '120' }).toString();
      const resp = await fetch(`/api/heatcharting/history?${qs}`);
      const contentType = resp.headers.get('content-type') || '';
      if (!contentType.includes('application/json')) {
        setError('Backend route /api/heatcharting/history returned HTML instead of JSON. Restart the backend server so the new routes are loaded.');
        setBars([]);
        return;
      }
      const data = await resp.json();
      if (!resp.ok) {
        setError(data?.error || `HTTP ${resp.status}`);
        setBars([]);
        return;
      }
      setProvider(data.provider ?? null);
      setBars(Array.isArray(data.bars) ? data.bars : []);
    } catch (err: any) {
      setError(err?.message || 'Failed to fetch history');
      setBars([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadHistory(selectedHcSym, intervalMs);
    const id = window.setInterval(() => {
      if (isNseMarketOpen()) void loadHistory(selectedHcSym, intervalMs);
    }, 30_000);
    return () => window.clearInterval(id);
  }, [selectedHcSym, intervalMs]);

  // Poll HeatCharting bridge status & hydrate recent events if any arrived before mount
  useEffect(() => {
    let cancelled = false;
    const poll = () => {
      fetch('/api/heatcharting/status')
        .then((r) => (r.ok && (r.headers.get('content-type') || '').includes('application/json') ? r.json() : null))
        .then((data) => {
          if (cancelled || !data) return;
          setBridgeStatus({
            running: Boolean(data.running),
            upstreamFeed: data.upstreamStatus?.feed ?? null,
            lastHelloAt: data.lastHelloAt ?? null,
            lastEventAt: data.lastEventAt ?? null,
          });
          if (Array.isArray(data.recentEvents) && data.recentEvents.length > 0) {
            setFeedLog((prev) =>
              prev.length > 0
                ? prev
                : data.recentEvents.map((e: any, i: number) => ({
                    id: `${e.timestamp}-${i}`,
                    type: e.type,
                    symbol: e.symbol,
                    price: e.price,
                    flow: e.marketFlow,
                    timestamp: e.timestamp,
                  })),
            );
            setDepthBySym((prev) => {
              if (Object.keys(prev).length > 0) return prev;
              const next: Record<string, LiveFeedEntry> = {};
              for (const e of data.recentEvents) {
                const hcSym = e?.marketFlow?.hcSym;
                if (e?.type === 'market_depth' && hcSym && !next[hcSym]) {
                  next[hcSym] = {
                    id: `${e.timestamp}-${hcSym}`,
                    type: e.type,
                    symbol: e.symbol,
                    price: e.price,
                    flow: e.marketFlow,
                    timestamp: e.timestamp,
                  };
                }
              }
              return next;
            });
          }
        })
        .catch(() => {});
    };
    poll();
    const id = window.setInterval(poll, 10_000);
    return () => {
      cancelled = true;
      window.clearInterval(id);
    };
  }, []);

  // Initialize lightweight-charts v5
  useEffect(() => {
    const el = chartWrapRef.current;
    if (!el) return;

    const chart = createChart(el, {
      width: el.clientWidth,
      height: 440,
      layout: {
        background: { color: '#07090e' },
        textColor: '#94a3b8',
      },
      grid: {
        vertLines: { color: '#131924' },
        horzLines: { color: '#131924' },
      },
      crosshair: { mode: 1 },
      rightPriceScale: { borderColor: '#1e293b' },
      timeScale: { borderColor: '#1e293b', timeVisible: true, secondsVisible: false },
    });

    const candles = chart.addSeries(CandlestickSeries, {
      upColor: '#10b981',
      downColor: '#f43f5e',
      borderUpColor: '#10b981',
      borderDownColor: '#f43f5e',
      wickUpColor: '#10b981',
      wickDownColor: '#f43f5e',
      priceScaleId: 'right',
    });
    candles.priceScale().applyOptions({ scaleMargins: { top: 0.06, bottom: 0.28 } });

    const delta = chart.addSeries(HistogramSeries, {
      priceScaleId: 'delta',
      priceFormat: { type: 'volume' },
    });
    delta.priceScale().applyOptions({ scaleMargins: { top: 0.78, bottom: 0.02 } });

    chartRef.current = chart;
    candleRef.current = candles;
    deltaRef.current = delta;

    const onResize = () => {
      if (chartWrapRef.current && chartRef.current) {
        chartRef.current.applyOptions({ width: chartWrapRef.current.clientWidth });
      }
    };
    window.addEventListener('resize', onResize);
    return () => {
      window.removeEventListener('resize', onResize);
      chart.remove();
      chartRef.current = null;
      candleRef.current = null;
      deltaRef.current = null;
    };
  }, []);

  // Push sorted, deduplicated bars into chart
  useEffect(() => {
    if (!candleRef.current || !deltaRef.current) return;
    if (bars.length === 0) {
      candleRef.current.setData([]);
      deltaRef.current.setData([]);
      latestBarRef.current = null;
      return;
    }
    const byTime = new Map<number, OrderflowBar>();
    for (const b of bars) {
      if (typeof b.t === 'number' && typeof b.o === 'number' && typeof b.c === 'number') {
        byTime.set(b.t, b);
      }
    }
    const sorted = Array.from(byTime.values()).sort((a, b) => a.t - b.t);
    latestBarRef.current = sorted[sorted.length - 1] ?? null;

    candleRef.current.setData(
      sorted.map((b) => ({
        time: toChartSec(b.t),
        open: b.o,
        high: b.h,
        low: b.l,
        close: b.c,
      })),
    );
    deltaRef.current.setData(
      sorted.map((b) => {
        const d = b.orderflow_delta ?? 0;
        return {
          time: toChartSec(b.t),
          value: d,
          color: d >= 0 ? 'rgba(16, 185, 129, 0.55)' : 'rgba(244, 63, 94, 0.55)',
        };
      }),
    );
    chartRef.current?.timeScale().fitContent();
  }, [bars]);

  const activeDepth = depthBySym[selectedHcSym];
  const latestBar = bars.length > 0 ? bars[bars.length - 1] : null;
  const top5Pct = activeDepth?.flow?.top5Imbalance != null ? ((activeDepth.flow.top5Imbalance + 1) / 2) * 100 : 50;
  const totalPct = activeDepth?.flow?.totalImbalance != null ? ((activeDepth.flow.totalImbalance + 1) / 2) * 100 : 50;

  return (
    <div className="space-y-4 p-4 text-slate-100">
      {/* Controls Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-900/70 p-3">
        <div className="flex flex-wrap items-center gap-3">
          <select
            aria-label="Select Nifty 50 Symbol"
            value={selectedHcSym}
            onChange={(e) => setSelectedHcSym(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm font-medium text-slate-100 focus:border-emerald-500 focus:outline-none"
          >
            {symbols.map((s) => (
              <option key={s.s} value={s.s}>
                {s.sym} {s.name ? `— ${s.name}` : ''}
              </option>
            ))}
          </select>

          <div className="flex items-center gap-1 rounded-lg border border-slate-800 bg-slate-950 p-1">
            {INTERVALS.map((iv) => (
              <button
                key={iv.ms}
                onClick={() => setIntervalMs(iv.ms)}
                className={`rounded px-2.5 py-1 text-xs font-medium transition-colors ${
                  intervalMs === iv.ms
                    ? 'bg-emerald-600 text-white'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                {iv.label}
              </button>
            ))}
          </div>

          <button
            onClick={() => void loadHistory(selectedHcSym, intervalMs)}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>

        <div className="flex items-center gap-3 text-xs">
          {provider && (
            <span className="rounded bg-slate-800 px-2 py-1 font-mono text-slate-300">
              bars: {provider}
            </span>
          )}
          {bridgeStatus && (
            <span
              className={`rounded px-2 py-1 font-mono ${
                bridgeStatus.upstreamFeed === 'live'
                  ? 'bg-emerald-500/15 text-emerald-300'
                  : 'bg-amber-500/15 text-amber-300'
              }`}
              title="HeatCharting upstream SSE feed state"
            >
              upstream: {bridgeStatus.upstreamFeed || (bridgeStatus.running ? 'starting' : 'stopped')}
            </span>
          )}
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 font-medium ${
              isConnected
                ? 'bg-emerald-500/15 text-emerald-400'
                : 'bg-rose-500/15 text-rose-400'
            }`}
          >
            {isConnected ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
            {isConnected ? 'WS Live' : 'WS Reconnecting'}
          </span>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-500/40 bg-rose-950/30 px-4 py-3 text-sm text-rose-200">
          {error}
        </div>
      )}

      {/* Main Grid: OHLC + Orderflow Chart (8 cols) | Live Depth & Tape (4 cols) */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="rounded-xl border border-slate-800 bg-[#07090e] p-3 lg:col-span-8">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2 px-1">
            <div className="flex items-center gap-3">
              <span className="text-base font-semibold text-white">{selectedMeta.sym}</span>
              <span className="font-mono text-xs text-slate-400">{selectedHcSym}</span>
              {latestBar && (
                <span className="font-mono text-sm font-semibold text-emerald-400">
                  ₹{latestBar.c.toFixed(2)}
                </span>
              )}
            </div>
            {latestBar && (
              <div className="flex items-center gap-4 font-mono text-xs text-slate-400">
                <span>Vol: {latestBar.v?.toLocaleString() ?? '—'}</span>
                <span className={(latestBar.orderflow_delta ?? 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'}>
                  Vendor delta (est. from price): {latestBar.orderflow_delta != null ? `${latestBar.orderflow_delta >= 0 ? '+' : ''}${Math.round(latestBar.orderflow_delta).toLocaleString()}` : '—'}
                </span>
              </div>
            )}
          </div>
          <div ref={chartWrapRef} className="w-full" />
        </div>

        <div className="space-y-4 lg:col-span-4">
          {/* Live Orderbook (200 levels for one symbol, 5 for the rest) */}
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
            <div className="mb-3 flex items-center justify-between">
              <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
                <Activity className="h-4 w-4 text-emerald-400" />
                Live Order Book ({selectedMeta.sym})
              </h3>
              <span className="font-mono text-xs text-slate-400">
                {activeDepth?.flow?.bidLevels ?? 0}B / {activeDepth?.flow?.askLevels ?? 0}A levels
              </span>
            </div>

            {activeDepth?.flow ? (
              <div className="space-y-3 text-xs">
                <div className="grid grid-cols-3 gap-2 rounded-lg bg-slate-950 p-2.5 font-mono">
                  <div>
                    <div className="text-slate-400">Best Bid</div>
                    <div className="text-sm font-semibold text-emerald-400">
                      {activeDepth.flow.bestBid?.toFixed(2) ?? '—'}
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-400">Spread</div>
                    <div className="text-sm font-semibold text-slate-200">
                      {activeDepth.flow.spreadBps != null ? `${activeDepth.flow.spreadBps.toFixed(2)} bps` : '—'}
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-slate-400">Best Ask</div>
                    <div className="text-sm font-semibold text-rose-400">
                      {activeDepth.flow.bestAsk?.toFixed(2) ?? '—'}
                    </div>
                  </div>
                </div>

                <div>
                  <div className="mb-1 flex justify-between text-slate-300">
                    <span>Top-5 Imbalance</span>
                    <span className="font-mono">{formatImbalance(activeDepth.flow.top5Imbalance)}</span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-rose-500/40">
                    <div className="h-full bg-emerald-500 transition-all" style={{ width: `${top5Pct}%` }} />
                  </div>
                </div>

                {/* A 5-level frame's full book IS its top 5. */}
                {(activeDepth.flow.bidLevels ?? 0) > 5 && <div>
                  <div className="mb-1 flex justify-between text-slate-300">
                    <span>Full-Book Imbalance</span>
                    <span className="font-mono">{formatImbalance(activeDepth.flow.totalImbalance)}</span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-rose-500/40">
                    <div className="h-full bg-emerald-500 transition-all" style={{ width: `${totalPct}%` }} />
                  </div>
                </div>}
              </div>
            ) : (
              <p className="text-xs text-slate-400">
                Waiting for live WebSocket depth frames for {selectedMeta.sym}. Ensure{' '}
                <code className="text-slate-300">HEATCHARTING_COOKIE</code> is set in{' '}
                <code className="text-slate-300">.env</code> during market hours.
              </p>
            )}
          </div>

          {/* Buy/sell tape: trades of the selected symbol */}
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
            <div className="mb-1 flex items-center justify-between">
              <h3 className="text-sm font-semibold text-white">Trade Tape ({selectedMeta.sym})</h3>
              {buyShare != null && (
                <span className="font-mono text-xs text-slate-300">
                  {buyShare}% buy / {100 - buyShare}% sell
                </span>
              )}
            </div>
            <p className="mb-2 text-xs text-slate-400">
              Buy or sell is estimated from the trade price against the best bid and ask. The split covers the rows shown.
            </p>
            {tape.length === 0 ? (
              <p className="text-xs text-slate-400">No trades received for {selectedMeta.sym} yet.</p>
            ) : (
              <div className="max-h-64 space-y-1.5 overflow-y-auto pr-1 font-mono text-xs">
                {tape.map((item) => (
                  <div
                    key={item.id}
                    className="flex items-center justify-between rounded border border-slate-800/80 bg-slate-950/70 px-2.5 py-1.5"
                  >
                    <span className="text-slate-200">{item.price != null ? `₹${item.price.toFixed(2)}` : '—'}</span>
                    <span className="text-slate-400">{item.flow?.qty?.toLocaleString() ?? '—'}</span>
                    <span className={item.flow?.side === 'buy' ? 'text-emerald-400' : item.flow?.side === 'sell' ? 'text-rose-400' : 'text-slate-500'}>
                      {item.flow?.side ?? 'unclear'}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default LiveOrderflowPage;
