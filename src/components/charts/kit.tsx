import React, { useLayoutEffect, useRef, useState } from 'react';
import { cn } from '../../lib/utils';

/** Chart colours as CSS variables, so a chart follows the theme in index.css. */
export const C = {
  ink: 'var(--color-ink)', muted: 'var(--color-slate-400)', grid: 'var(--color-slate-800)', surface: '#fff',
  line: 'var(--color-indigo-500)', fill: 'var(--color-indigo-950)', soft: 'var(--color-indigo-800)', average: '#c07a1a',
  up: 'var(--color-emerald-500)', down: 'var(--color-rose-500)', well: 'var(--color-slate-900)',
};
export const FS = 12.5;
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

export type Scale = (v: number) => number;
export const scale = (a: number, b: number, c: number, d: number): Scale => v => c + ((v - a) / (b - a || 1)) * (d - c);
export const linePath = (pts: number[][]) => (pts.length ? 'M' + pts.map(p => `${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join('L') : '');
export function ticks(lo: number, hi: number, count: number): number[] {
  const raw = (hi - lo) / count;
  if (!(raw > 0)) return [lo];
  const p = 10 ** Math.floor(Math.log10(raw));
  const step = ([1, 2, 2.5, 5, 10].find(k => k * p >= raw) ?? 10) * p;
  const out: number[] = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) out.push(Math.abs(v) < step / 1e6 ? 0 : v);
  return out;
}
export const sma = (v: number[], n: number): Array<number | null> => {
  let sum = 0;
  return v.map((x, i) => { sum += x; if (i >= n) sum -= v[i - n]; return i < n - 1 ? null : sum / n; });
};
/** Epoch seconds or an ISO date, read in Indian time. */
export function istDate(t: number | string): Date {
  return typeof t === 'number' ? new Date((t + 19_800) * 1000) : new Date(`${t.slice(0, 10)}T00:00:00Z`);
}
export const dayMonth = (t: number | string) => { const d = istDate(t); return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]}`; };
export const monthOf = (t: number | string) => MONTHS[istDate(t).getUTCMonth()];
export const signedPct = (v: number, d = 2) => `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v).toFixed(d)}%`;

/** Draws at the real pixel width, so text keeps its size on a phone. */
export function ChartBox({ height, label, children, className }: {
  height: number; label: string; className?: string; children: (width: number, hover: Hover) => React.ReactNode;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(600);
  const [tip, setTip] = useState<TipState | null>(null);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const measure = () => { if (el.clientWidth > 0) setWidth(el.clientWidth); };
    measure();
    if (typeof ResizeObserver === 'undefined') return;
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const left = tip ? Math.max(4, Math.min(width - 4, tip.x)) : 0;
  return (
    <div ref={ref} className={cn('relative', className)} onPointerLeave={() => setTip(null)}>
      <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} role="img" aria-label={label} className="block max-w-full overflow-visible">
        {children(width, { tip, setTip })}
      </svg>
      {tip && (
        <div
          className="absolute z-10 pointer-events-none rounded-md bg-ink text-white text-[13px] leading-snug px-2.5 py-1.5 shadow-lg whitespace-nowrap"
          style={{ left, top: tip.y, transform: `translate(${left > width / 2 ? 'calc(-100% - 12px)' : '12px'}, -50%)` }}
        >
          {tip.body}
        </div>
      )}
    </div>
  );
}
export interface TipState { x: number; y: number; key?: string | number; body: React.ReactNode }
export interface Hover { tip: TipState | null; setTip: (t: TipState | null) => void }

export function Txt({ x, y, children, anchor = 'start', color = C.muted, weight, size = FS, halo }: {
  x: number; y: number; children: React.ReactNode; anchor?: 'start' | 'middle' | 'end'; color?: string; weight?: number; size?: number; halo?: boolean;
}) {
  return (
    <text x={x} y={y} fontSize={size} fill={color} textAnchor={anchor} fontWeight={weight}
      {...(halo ? { stroke: C.surface, strokeWidth: 4, paintOrder: 'stroke', strokeLinejoin: 'round' as const } : {})}>
      {children}
    </text>
  );
}

export function Legend({ items }: { items: Array<{ color: string; label: string; block?: boolean }> }) {
  return (
    <div className="flex flex-wrap gap-x-4 gap-y-1 text-[13px] text-slate-400">
      {items.map(i => (
        <span key={i.label} className="inline-flex items-center gap-1.5">
          <span aria-hidden="true" className={cn('w-3.5 rounded-sm', i.block ? 'h-2.5' : 'h-[3px]')} style={{ background: i.color }} />{i.label}
        </span>
      ))}
    </div>
  );
}

/** A panel with a title that can state the finding, and one line on what is being measured. */
export function ChartPanel({ title, note, legend, action, children, className }: {
  title: React.ReactNode; note?: React.ReactNode; legend?: React.ReactNode; action?: React.ReactNode; children: React.ReactNode; className?: string;
}) {
  return (
    <section className={cn('v1-card min-w-0 p-5 md:p-6', className)}>
      <div className="flex flex-wrap justify-between gap-x-6 gap-y-1.5 mb-4">
        <div className="min-w-0 max-w-full">
          <h2 className="v1-title-section">{title}</h2>
          {note && <p className="text-sm text-slate-400 mt-0.5 max-w-[68ch]">{note}</p>}
        </div>
        {legend}{action}
      </div>
      {children}
    </section>
  );
}

/** What a panel shows when it has no chart: still loading, failed, or nothing there. */
export function PanelState({ loading, error, empty, height = 200 }: { loading?: boolean; error?: boolean; empty: string; height?: number }) {
  return loading
    ? <div role="status" aria-label="Loading" className="rounded-lg bg-slate-900 animate-pulse" style={{ height }} />
    : <p role={error ? 'alert' : undefined} className="flex items-center text-sm text-slate-400" style={{ minHeight: Math.min(height, 120) }}>{error ? 'This did not load. Reload the page to try again.' : empty}</p>;
}
