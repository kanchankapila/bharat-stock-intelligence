import React, { useEffect, useMemo, useRef } from 'react';
import {
  CandlestickSeries,
  createChart,
  createSeriesMarkers,
  type IChartApi,
  type ISeriesApi,
  type ISeriesMarkersPluginApi,
  type SeriesMarker,
  type Time,
  type UTCTimestamp,
} from 'lightweight-charts';
import { trpc } from '../lib/trpc';
import { formatIST } from '../lib/timeFormat';
import { cn } from '../lib/utils';
import { QueryError } from './IntelligenceQueryError';
import { deriveSmcAnnotations, normalizeSmcOhlcBars } from './marketLabSmc';

const ANNOTATION_COLORS = {
  bullish: '#34d399',
  bearish: '#fb7185',
} as const;

const ANNOTATION_LABELS = ['BOS', 'CHoCH', 'FVG', 'OB'] as const;
const SIX_MONTH_WINDOW_SECONDS = 180 * 24 * 60 * 60;
const barDateFormat = new Intl.DateTimeFormat('en-IN', {
  timeZone: 'Asia/Kolkata',
  day: '2-digit',
  month: 'short',
});

export function MarketLabOhlcChart({ symbol }: { symbol: string | null }) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const candleSeriesRef = useRef<ISeriesApi<'Candlestick', Time> | null>(null);
  const markersRef = useRef<ISeriesMarkersPluginApi<Time> | null>(null);
  const query = trpc.getOHLCData.useQuery(
    { symbol: symbol ?? '', dur: '6m' },
    { enabled: symbol !== null, staleTime: 5 * 60_000, refetchOnWindowFocus: false },
  );
  const bars = useMemo(
    () => normalizeSmcOhlcBars(query.data?.data ?? [], Math.floor(Date.now() / 1000) - SIX_MONTH_WINDOW_SECONDS),
    [query.data],
  );
  const annotations = useMemo(() => deriveSmcAnnotations(bars), [bars]);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const chart = createChart(container, {
      autoSize: true,
      height: 360,
      layout: { background: { color: '#07090e' }, textColor: '#94a3b8' },
      grid: {
        vertLines: { color: '#131924' },
        horzLines: { color: '#131924' },
      },
      crosshair: { mode: 1 },
      rightPriceScale: { borderColor: '#1e293b' },
      timeScale: { borderColor: '#1e293b', timeVisible: true },
    });
    const candles = chart.addSeries(CandlestickSeries, {
      upColor: ANNOTATION_COLORS.bullish,
      downColor: ANNOTATION_COLORS.bearish,
      borderUpColor: ANNOTATION_COLORS.bullish,
      borderDownColor: ANNOTATION_COLORS.bearish,
      wickUpColor: ANNOTATION_COLORS.bullish,
      wickDownColor: ANNOTATION_COLORS.bearish,
    });

    chartRef.current = chart;
    candleSeriesRef.current = candles;
    markersRef.current = createSeriesMarkers(candles, []);
    return () => {
      chart.remove();
      chartRef.current = null;
      candleSeriesRef.current = null;
      markersRef.current = null;
    };
  }, []);

  useEffect(() => {
    const candles = candleSeriesRef.current;
    const markerPlugin = markersRef.current;
    if (!candles || !markerPlugin) return;

    candles.setData(bars.map(bar => ({
      time: bar.time as UTCTimestamp,
      open: bar.open,
      high: bar.high,
      low: bar.low,
      close: bar.close,
    })));

    const grouped = new Map<string, { time: number; events: typeof annotations }>();
    for (const annotation of annotations) {
      const key = `${annotation.time}:${annotation.direction}`;
      const current = grouped.get(key)?.events ?? [];
      grouped.set(key, { time: annotation.time, events: [...current, annotation] });
    }

    const markers = Array.from(grouped.values(), ({ time, events }) => {
      const direction = events[0].direction;
      const labels = Array.from(new Set(events.map(event => event.kind)));
      const marker: SeriesMarker<Time> = {
        time: time as UTCTimestamp,
        position: direction === 'bullish' ? 'belowBar' : 'aboveBar',
        shape: direction === 'bullish' ? 'arrowUp' : 'arrowDown',
        color: ANNOTATION_COLORS[direction],
        text: labels.join(' / '),
        size: 1,
      };
      return marker;
    }).sort((a, b) => Number(a.time) - Number(b.time));
    markerPlugin.setMarkers(markers);
    chartRef.current?.timeScale().fitContent();
  }, [annotations, bars]);

  return (
    <section className="v1-card overflow-hidden">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-800 px-4 py-4 md:px-5">
        <div>
          <p className="v1-data-label">Selected symbol · 6-month daily OHLC + SMC heuristics</p>
          <h3 className="mt-1 font-display text-lg font-bold text-white">{symbol ?? 'Choose a mover to inspect'}</h3>
          <p className="mt-1 text-xs text-slate-500">Candles are historical context; chart annotations are heuristic and research-only.</p>
        </div>
        <span className="text-[10px] tabular-nums text-slate-500">
          BSI received {query.dataUpdatedAt ? formatIST(query.dataUpdatedAt) : '—'}
        </span>
      </div>

      <div className="p-4 md:p-5">
        <div className="relative h-[360px]">
          <div
            ref={containerRef}
            className="h-full w-full"
            aria-label={`${symbol ?? 'Selected symbol'} six-month OHLC candlestick chart`}
          />
          {query.isError ? (
            <div className="absolute inset-0 flex items-center justify-center bg-slate-950/90 p-4">
              <QueryError retry={() => void query.refetch()} />
            </div>
          ) : !symbol ? (
            <div className="absolute inset-0 flex items-center justify-center border border-dashed border-slate-800 bg-slate-950/90 text-sm text-slate-500">
              Select a stock from the mover lists to load its OHLC history.
            </div>
          ) : query.isLoading ? (
            <div className="absolute inset-0 animate-pulse rounded-lg border border-slate-800 bg-slate-950/90" />
          ) : bars.length === 0 ? (
            <div className="absolute inset-0 flex items-center justify-center border border-dashed border-slate-800 bg-slate-950/90 text-sm text-slate-500">
              No valid OHLC bars returned for {symbol}.
            </div>
          ) : null}
        </div>

        <div className="mt-3 flex flex-wrap gap-2" aria-label="SMC annotation legend">
          {ANNOTATION_LABELS.map(label => (
            <span key={label} className={cn(
              'rounded-md border px-2 py-1 font-mono text-[9px] font-bold',
              label === 'FVG' || label === 'OB'
                ? 'border-amber-400/20 text-amber-200'
                : 'border-slate-700 text-slate-300',
            )}>{label}</span>
          ))}
          <span className="self-center text-[10px] text-slate-500">
            {annotations.length} annotations · {bars.length} bars
          </span>
        </div>

        {annotations.length > 0 && (
          <ul className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
            {annotations.slice(-8).reverse().map((annotation, index) => (
              <li
                key={`${annotation.kind}-${annotation.time}-${index}`}
                className="rounded-lg border border-slate-800 bg-slate-950/50 px-3 py-2"
              >
                <span className={cn(
                  'font-mono text-[10px] font-bold',
                  annotation.direction === 'bullish' ? 'text-emerald-300' : 'text-rose-300',
                )}>
                  {annotation.direction.toUpperCase()} {annotation.kind}
                </span>
                <span className="mt-1 block text-[10px] tabular-nums text-slate-400">
                  {barDateFormat.format(new Date(annotation.time * 1000))} · ₹{annotation.price.toLocaleString('en-IN', { maximumFractionDigits: 2 })}
                  {annotation.zone && ` · ${annotation.zone.low.toFixed(2)}–${annotation.zone.high.toFixed(2)}`}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>

      <p className="border-t border-slate-800 px-4 py-3 text-[10px] leading-relaxed text-slate-600 md:px-5">
        Source is not identified by the OHLC endpoint: bars may be Moneycontrol history or the stored stock_ohlcv fallback.
        BOS/CHoCH require a two-bar confirmed pivot; FVG uses a three-candle gap; OB marks the nearest opposing candle within 20 bars before a confirmed break.
        These annotations are unvalidated research context, not trading signals.
      </p>
    </section>
  );
}
