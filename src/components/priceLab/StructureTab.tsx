import React, { useEffect, useMemo, useRef } from 'react';
import { CandlestickSeries, createChart, createSeriesMarkers, LineStyle, type SeriesMarker, type Time } from 'lightweight-charts';
import { trpc } from '../../lib/trpc';
import { PageFallback } from '../PageFallback';

type Bar = { date: string; open: number; high: number; low: number; close: number };
type Event = { date: string; type: 'BOS' | 'CHoCH' | 'Sweep'; dir: number; level: number };
type Zone = { kind: 'fvg_bull' | 'fvg_bear' | 'ob_bull' | 'ob_bear'; lo: number; hi: number; born_date: string };
type SetupHit = { date: string; setup: string; close: number; stop: number };
export type StructureReport = {
  symbol: string; as_of?: string; error?: string; bars_stored?: number; setups_evaluable?: boolean;
  bars: Bar[]; trend: number; events: Event[]; zones: Zone[]; recent_setups: SetupHit[]; today: SetupHit[];
};

const ZONE_STYLE: Record<Zone['kind'], { color: string; label: string }> = {
  fvg_bull: { color: '#10b981', label: 'FVG+' },
  fvg_bear: { color: '#f43f5e', label: 'FVG-' },
  ob_bull: { color: '#38bdf8', label: 'OB+' },
  ob_bear: { color: '#f59e0b', label: 'OB-' },
};
const MAX_ZONES = 6;

export function StructureChart({ report, showSetups }: { report: StructureReport; showSetups: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  const last = report.bars.at(-1)?.close ?? 0;
  const zones = useMemo(
    () => [...report.zones].sort((a, b) => Math.abs((a.lo + a.hi) / 2 - last) - Math.abs((b.lo + b.hi) / 2 - last)).slice(0, MAX_ZONES),
    [report.zones, last],
  );

  useEffect(() => {
    const el = ref.current;
    if (!el || !report.bars.length) return;
    const chart = createChart(el, {
      width: el.clientWidth, height: 420,
      layout: { background: { color: '#07090e' }, textColor: '#94a3b8' },
      grid: { vertLines: { color: '#131924' }, horzLines: { color: '#131924' } },
      rightPriceScale: { borderColor: '#1e293b' }, timeScale: { borderColor: '#1e293b' },
    });
    const candles = chart.addSeries(CandlestickSeries, {
      upColor: '#10b981', downColor: '#f43f5e', borderUpColor: '#10b981', borderDownColor: '#f43f5e',
      wickUpColor: '#10b981', wickDownColor: '#f43f5e',
    });
    candles.setData(report.bars.map(b => ({ time: b.date as Time, open: b.open, high: b.high, low: b.low, close: b.close })));

    const markers: SeriesMarker<Time>[] = report.events.map(e => ({
      time: e.date as Time,
      position: e.dir > 0 ? (e.type === 'Sweep' ? 'belowBar' : 'aboveBar') : (e.type === 'Sweep' ? 'aboveBar' : 'belowBar'),
      color: e.type === 'Sweep' ? '#a78bfa' : e.dir > 0 ? '#10b981' : '#f43f5e',
      shape: e.type === 'Sweep' ? 'circle' : e.dir > 0 ? 'arrowUp' : 'arrowDown',
      text: e.type === 'Sweep' ? '' : e.type,
      size: e.type === 'Sweep' ? 0.5 : 1,
    }));
    if (showSetups) {
      const byDate = new Map<string, string[]>();
      for (const s of report.recent_setups) byDate.set(s.date, [...(byDate.get(s.date) ?? []), s.setup]);
      for (const [date, names] of byDate) {
        markers.push({ time: date as Time, position: 'belowBar', color: '#facc15', shape: 'square', text: names.length > 1 ? `${names.length} setups` : names[0] });
      }
    }
    markers.sort((a, b) => String(a.time).localeCompare(String(b.time)));
    createSeriesMarkers(candles, markers);

    for (const z of zones) {
      const s = ZONE_STYLE[z.kind];
      candles.createPriceLine({ price: z.hi, color: s.color, lineWidth: 1, lineStyle: LineStyle.Dashed, axisLabelVisible: false, title: `${s.label} top` });
      candles.createPriceLine({ price: z.lo, color: s.color, lineWidth: 1, lineStyle: LineStyle.Dotted, axisLabelVisible: false, title: `${s.label} bottom` });
    }
    chart.timeScale().fitContent();
    const onResize = () => chart.applyOptions({ width: el.clientWidth });
    window.addEventListener('resize', onResize);
    return () => { window.removeEventListener('resize', onResize); chart.remove(); };
  }, [report, zones, showSetups]);

  return <div ref={ref} className="w-full" data-testid="structure-chart" />;
}

const trendLabel = (t: number) => (t > 0 ? 'Bullish (last break up)' : t < 0 ? 'Bearish (last break down)' : 'No break yet');

export function StructureTab({ symbol }: { symbol: string }) {
  const [showSetups, setShowSetups] = React.useState(true);
  const q = trpc.getPriceStructure.useQuery({ symbol }, { staleTime: 15 * 60_000, retry: 1 });
  const verdicts = trpc.getResearchVerdicts.useQuery(undefined, { staleTime: 60 * 60_000 });
  const verdictOf = useMemo(() => new Map((verdicts.data?.swing?.rows ?? []).map(r => [r.setup, r])), [verdicts.data]);

  if (q.isLoading) return <PageFallback />;
  if (q.isError) return <p className="text-rose-400 text-xs">Structure could not be computed: {q.error.message}</p>;
  const r = q.data;
  if (!r || 'error' in r || !r.bars.length) {
    return <p className="text-slate-400 text-xs">No stored daily bars for {symbol} in <code>stock_ohlcv</code>, so there is no structure to draw.</p>;
  }
  const lastEvent = r.events.at(-1);
  return (
    <div className="space-y-4">
      <div className="rounded-lg border border-amber-500/30 bg-amber-500/5 p-3 text-[11px] text-amber-200 leading-relaxed">
        Structure (BOS / CHoCH arrows, sweeps as purple dots, fair-value gap and order-block bands as dashed lines) and the yellow swing-setup markers are drawn from stored daily
        bars as of <b>{r.as_of}</b>. They are descriptions, not recommendations. Historical swing and structure studies
        (AF-20261207-08 / AF-20261207-04) are LOCAL-PANEL only, not production qualification. The adjustment basis
        of these stored prices is not certified by this chart.
      </div>
      <div className="flex flex-wrap items-center gap-4 text-[11px] text-slate-300">
        <span>Trend: <b className={r.trend > 0 ? 'text-emerald-400' : r.trend < 0 ? 'text-rose-400' : 'text-slate-300'}>{trendLabel(r.trend)}</b></span>
        {lastEvent && <span>Last event: <b>{lastEvent.type} {lastEvent.dir > 0 ? 'up' : 'down'}</b> through {lastEvent.level.toFixed(2)} on {lastEvent.date}</span>}
        <span>Open zones: {r.zones.length} (nearest {Math.min(r.zones.length, MAX_ZONES)} drawn)</span>
        <label className="ml-auto flex items-center gap-1 cursor-pointer">
          <input type="checkbox" checked={showSetups} onChange={e => setShowSetups(e.target.checked)} /> Swing-setup markers
        </label>
      </div>
      <StructureChart report={r} showSetups={showSetups} />
      <div className="grid md:grid-cols-2 gap-4">
        <div>
          <h4 className="text-[10px] uppercase tracking-widest text-slate-400 mb-2">Open zones at {r.as_of}</h4>
          {r.zones.length === 0 ? <p className="text-xs text-slate-500">None open.</p> : (
            <table className="w-full text-[11px]"><tbody>
              {r.zones.map((z, i) => (
                <tr key={i} className="border-b border-slate-800/60">
                  <td className="py-1" style={{ color: ZONE_STYLE[z.kind].color }}>{ZONE_STYLE[z.kind].label}</td>
                  <td>{z.lo.toFixed(2)} – {z.hi.toFixed(2)}</td><td className="text-slate-500">since {z.born_date}</td>
                </tr>))}
            </tbody></table>)}
        </div>
        <div>
          <h4 className="text-[10px] uppercase tracking-widest text-slate-400 mb-2">Swing setups in the last 120 bars</h4>
          {!r.setups_evaluable ? <p className="text-xs text-slate-500">Fewer than 260 stored bars ({r.bars_stored}); setups are not evaluated.</p>
            : r.recent_setups.length === 0 ? <p className="text-xs text-slate-500">None fired.</p> : (
            <table className="w-full text-[11px]"><tbody>
              {r.recent_setups.slice(0, 15).map((s, i) => {
                const v = verdictOf.get(s.setup);
                return (
                  <tr key={i} className="border-b border-slate-800/60">
                    <td className="py-1">{s.date}</td><td>{s.setup}</td><td>stop {s.stop.toFixed(2)}</td>
                    <td className="text-rose-400" title="Pre-registered h10 net excess vs universe">{v ? `${v.verdict} ${v.netExcessPct?.toFixed(2)}%` : 'unmeasured'}</td>
                  </tr>);
              })}
            </tbody></table>)}
        </div>
      </div>
    </div>
  );
}
