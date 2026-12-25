import React, { useMemo } from 'react';
import { C, ChartBox, Txt, dayMonth, linePath, scale, signedPct, sma, ticks } from './kit';
import { inr, monthTicks } from './market';

export interface Bar { time: number; open: number; high: number; low: number; close: number; volume?: number | null }
export interface PlanLevels { stop: number; target: number; entryLow?: number | null; entryHigh?: number | null }
const int = (v: number) => Math.round(v).toLocaleString('en-IN');

/** Daily candles with averages, volume, and the plan's levels drawn over the latest sessions. `bars` is oldest first. */
export function PlanCandles({ bars, plan, name, height = 460, show = 110 }: { bars: Bar[]; plan?: PlanLevels | null; name: string; height?: number; show?: number }) {
  const { view, a50, a200 } = useMemo(() => {
    const close = bars.map(b => b.close), from = Math.max(0, bars.length - show);
    return { view: bars.slice(from), a50: sma(close, 50).slice(from), a200: sma(close, 200).slice(from) };
  }, [bars, show]);
  const last = view.at(-1)!;
  return (
    <ChartBox height={height} label={`${name}: daily candles over ${view.length} sessions, last close ${inr(last.close)} on ${dayMonth(last.time)}${plan ? `, stop ${inr(plan.stop)}, target ${inr(plan.target)}` : ''}`}>
      {(W, { tip, setTip }) => {
        const n = Math.min(view.length, W < 480 ? 55 : view.length), off = view.length - n, k = view.slice(off);
        const right = plan ? 116 : 62, base = height - 24, vh = height * 0.13, pb = base - vh - 14;
        const rawLo = Math.min(...k.map(b => b.low), plan?.stop ?? Infinity), rawHi = Math.max(...k.map(b => b.high), plan?.target ?? -Infinity), pad = (rawHi - rawLo) * 0.04;
        const lo = rawLo - pad, hi = rawHi + pad;
        const x = scale(-0.5, n - 0.5, 0, W - right), y = scale(lo, hi, pb, 6), slot = (W - right) / n, bw = Math.max(2, slot * 0.64);
        const vol = scale(0, Math.max(1, ...k.map(b => b.volume ?? 0)), 0, vh), zx = x(Math.max(0, n - 12));
        const levels = [{ v: last.close, text: `Last ${inr(last.close)}`, color: C.ink, from: 0 },
          ...(plan ? [{ v: plan.target, text: `Target ${inr(plan.target)}`, color: C.up, from: zx }, { v: plan.stop, text: `Stop ${inr(plan.stop)}`, color: C.down, from: zx }] : [])];
        const avg = (a: Array<number | null>) => linePath(a.slice(off).flatMap((v, i) => (v == null || v < lo || v > hi ? [] : [[x(i), y(v)]])));
        const at = typeof tip?.key === 'number' ? tip.key : null;
        const move = (e: React.PointerEvent<SVGRectElement>) => {
          const box = e.currentTarget.getBoundingClientRect(), i = Math.max(0, Math.min(n - 1, Math.floor(((e.clientX - box.left) / box.width) * n))), b = k[i];
          const prev = i > 0 ? k[i - 1].close : null;
          setTip({ x: x(i), y: y((b.high + b.low) / 2), key: i, body: <>
            <div className="font-semibold">{dayMonth(b.time)}: {inr(b.close)}{prev ? ` (${signedPct((b.close / prev - 1) * 100)})` : ''}</div>
            <div>Open {inr(b.open)}, high {inr(b.high)}, low {inr(b.low)}</div>{b.volume ? <div>Volume {int(b.volume)}</div> : null}
          </> });
        };
        return <>
          {ticks(lo, hi, 5).map(v => <g key={v}><line x1={0} x2={W - right} y1={y(v)} y2={y(v)} stroke={C.grid} />{levels.every(l => Math.abs(y(l.v) - y(v)) > 16) && <Txt x={W - right + 8} y={y(v) + 4}>{hi - lo < 10 ? v.toFixed(1) : int(v)}</Txt>}</g>)}
          {monthTicks(k.map(b => b.time), x, 48, W - right - 20).map(m => <Txt key={m.x} x={m.x} y={height - 6}>{m.label}</Txt>)}
          {plan?.entryLow != null && plan.entryHigh != null && <rect x={zx} y={y(plan.entryHigh)} width={W - right - zx} height={Math.max(2, y(plan.entryLow) - y(plan.entryHigh))} fill={C.soft} opacity={0.7} />}
          {k.map((b, i) => { const c = b.close >= b.open ? C.up : C.down; return (
            <g key={b.time} opacity={at != null && at !== i ? 0.5 : 1}>
              <line x1={x(i)} x2={x(i)} y1={y(b.high)} y2={y(b.low)} stroke={c} />
              <rect x={x(i) - bw / 2} y={y(Math.max(b.open, b.close))} width={bw} height={Math.max(1, Math.abs(y(b.open) - y(b.close)))} fill={c} />
              {b.volume ? <rect x={x(i) - bw / 2} y={base - vol(b.volume)} width={bw} height={vol(b.volume)} fill="var(--color-slate-700)" /> : null}
            </g>); })}
          <path d={avg(a200)} fill="none" stroke={C.muted} strokeWidth={1.75} /><path d={avg(a50)} fill="none" stroke={C.average} strokeWidth={1.75} />
          {levels.map(l => <g key={l.text}><line x1={l.from} x2={W - right} y1={y(l.v)} y2={y(l.v)} stroke={l.color} strokeWidth={l.from ? 2 : 1} strokeDasharray={l.from ? undefined : '2 4'} /><Txt x={W - right + 8} y={y(l.v) + 4} color={l.color} weight={600} size={13}>{l.text}</Txt></g>)}
          <rect x={0} y={0} width={W - right} height={base} fill="transparent" onPointerMove={move} />
        </>;
      }}
    </ChartBox>
  );
}

export interface LineSeries { name: string; color: string; values: number[] }
/** A few short series, each named at its own end. */
export function LabelledLines({ series, labels, height = 240, what }: { series: LineSeries[]; labels: string[]; height?: number; what: string }) {
  return (
    <ChartBox height={height} label={`${what}. ${series.map(s => `${s.name} from ${s.values[0].toFixed(1)}% to ${s.values.at(-1)!.toFixed(1)}%`).join(', ')}`}>
      {(W, { setTip }) => {
        const all = series.flatMap(s => s.values), lo = Math.min(...all), hi = Math.max(...all), p = Math.max(1, (hi - lo) * 0.1), base = height - 26;
        const x = scale(0, Math.max(1, labels.length - 1), 20, W - 124), y = scale(lo - p, hi + p, base, 12);
        const ends = series.map(s => ({ s, y: y(s.values.at(-1)!) + 4 })).sort((a, b) => a.y - b.y);
        ends.forEach((e, i) => { if (i && e.y - ends[i - 1].y < 17) e.y = ends[i - 1].y + 17; });
        return <>
          {series.map(s => <g key={s.name}>
            <path d={linePath(s.values.map((v, i) => [x(i), y(v)]))} fill="none" stroke={s.color} strokeWidth={2.25} />
            {s.values.map((v, i) => <circle key={i} cx={x(i)} cy={y(v)} r={4.5} fill={s.color} stroke={C.surface} strokeWidth={1.5} onPointerEnter={() => setTip({ x: x(i), y: y(v), body: <><b>{s.name} {v.toFixed(2)}%</b><div>{labels[i]}</div></> })} />)}
          </g>)}
          {ends.map(e => <Txt key={e.s.name} x={x(labels.length - 1) + 11} y={e.y} color={C.ink} weight={600} size={13}>{e.s.name} {e.s.values.at(-1)!.toFixed(1)}%</Txt>)}
          {labels.map((l, i) => <Txt key={l} x={x(i)} y={height - 6} anchor="middle">{l.split(' ').length === 3 ? l.split(' ')[1] : l}</Txt>)}
        </>;
      }}
    </ChartBox>
  );
}

/** Our score at each ranking, oldest first. A filled dot was rated Buy. */
export function ScoreHistory({ points, height = 240 }: { points: Array<{ date: string; score: number; rating: string }>; height?: number }) {
  return (
    <ChartBox height={height} label={`Score over the last ${points.length} rankings, from ${points[0].score.toFixed(0)} to ${points.at(-1)!.score.toFixed(0)}`}>
      {(W, { setTip }) => {
        const lo = Math.max(0, Math.floor((Math.min(...points.map(p => p.score)) - 5) / 10) * 10), base = height - 26;
        const x = scale(0, Math.max(1, points.length - 1), 12, W - 42), y = scale(lo, 100, base, 10), mid = Math.floor((points.length - 1) / 2);
        return <>
          {ticks(lo, 100, 4).map(v => <g key={v}><line x1={0} x2={W - 32} y1={y(v)} y2={y(v)} stroke={C.grid} /><Txt x={W} y={y(v) + 4} anchor="end">{v}</Txt></g>)}
          <path d={linePath(points.map((p, i) => [x(i), y(p.score)]))} fill="none" stroke={C.line} strokeWidth={2.25} />
          {points.map((p, i) => { const buy = /Buy/.test(p.rating); return <circle key={p.date} cx={x(i)} cy={y(p.score)} r={buy ? 6 : 4.5} fill={buy ? C.line : C.surface} stroke={C.line} strokeWidth={2} onPointerEnter={() => setTip({ x: x(i), y: y(p.score), body: <><b>{p.score.toFixed(1)}, {p.rating}</b><div>{dayMonth(p.date)}</div></> })} />; })}
          {[...new Set([0, mid, points.length - 1])].map(i => <Txt key={i} x={x(i)} y={height - 6} anchor={i === 0 ? 'start' : i === mid ? 'middle' : 'end'}>{dayMonth(points[i].date)}</Txt>)}
        </>;
      }}
    </ChartBox>
  );
}

/** One bar split into named parts, each labelled below by a legend row. */
export function PartsBar({ parts }: { parts: Array<{ name: string; value: number; color: string; dark?: boolean }> }) {
  const shown = parts.filter(p => p.value > 0), total = shown.reduce((s, p) => s + p.value, 0);
  return (
    <div>
      <div className="flex gap-0.5 h-8 rounded overflow-hidden" role="img" aria-label={shown.map(p => `${p.name} ${p.value}`).join(', ')}>
        {shown.map(p => <span key={p.name} title={`${p.name}: ${p.value} of ${total}`} className={cnText(p.dark)} style={{ flexGrow: p.value, flexBasis: 0, background: p.color }}>{p.value}</span>)}
      </div>
      <div className="mt-2.5 flex flex-wrap gap-x-4 gap-y-1 text-[13px] text-slate-400">
        {shown.map(p => <span key={p.name} className="inline-flex items-center gap-1.5"><span aria-hidden="true" className="w-2.5 h-2.5 rounded-sm" style={{ background: p.color }} />{p.name}</span>)}
      </div>
    </div>
  );
}
const cnText = (dark?: boolean) => `flex items-center justify-center text-sm font-semibold ${dark ? 'text-ink' : 'text-white'}`;

export function RangeBar({ low, high, value }: { low: number; high: number; value: number }) {
  const at = Math.max(0, Math.min(100, ((value - low) / (high - low || 1)) * 100));
  return (
    <div role="img" aria-label={`${inr(value)} between a one-year low of ${inr(low)} and a high of ${inr(high)}`}>
      <div className="relative h-4 flex items-center mx-2"><div className="h-1.5 w-full rounded-full" style={{ background: C.soft }} /><span className="absolute w-4 h-4 rounded-full bg-ink border-2 border-white -translate-x-1/2" style={{ left: `${at}%` }} /></div>
      <div className="mt-1.5 flex justify-between text-[13px] text-slate-400"><span>Low {inr(low)}</span><span>High {inr(high)}</span></div>
    </div>
  );
}

/** How often plans like this have won, against how often this one must win to break even. Both in percent. */
export function OddsBar({ won, needed }: { won: number; needed: number }) {
  return (
    <ChartBox height={66} label={`${won.toFixed(1)}% have won, ${needed.toFixed(0)}% needed to break even`}>
      {W => {
        const x = scale(0, Math.max(60, won, needed) * 1.1, 0, W), edge = (v: number) => (x(v) < 130 ? 'start' : x(v) > W - 130 ? 'end' : 'middle') as 'start' | 'middle' | 'end';
        const place = (v: number) => (edge(v) === 'start' ? 0 : edge(v) === 'end' ? W : x(v));
        return <>
          <rect x={0} y={24} width={W} height={10} rx={5} fill={C.soft} /><rect x={0} y={24} width={x(won)} height={10} rx={5} fill={C.line} />
          <line x1={x(needed)} x2={x(needed)} y1={16} y2={42} stroke={C.ink} strokeWidth={2.5} />
          <Txt x={place(won)} y={13} anchor={edge(won)} color={C.ink} weight={600} size={13}>{won.toFixed(1)}% have won</Txt>
          <Txt x={place(needed)} y={59} anchor={edge(needed)} color={C.ink} weight={600} size={13}>{needed.toFixed(0)}% needed to break even</Txt>
        </>;
      }}
    </ChartBox>
  );
}
