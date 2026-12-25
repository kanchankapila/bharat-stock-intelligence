import React, { useMemo } from 'react';
import { C, ChartBox, Txt, dayMonth, linePath, monthOf, scale, signedPct, sma, ticks } from './kit';

const int = (v: number) => Math.round(v).toLocaleString('en-IN');
export const inr = (v: number, d = 2) => v.toLocaleString('en-IN', { minimumFractionDigits: d, maximumFractionDigits: d });

export function monthTicks(times: Array<number | string>, x: (i: number) => number, minGap: number, maxX: number) {
  const out: Array<{ x: number; label: string }> = [];
  let last = -Infinity;
  times.forEach((t, i) => {
    if (i === 0 || monthOf(t) === monthOf(times[i - 1])) return;
    if (x(i) - last > minGap && x(i) < maxX) { out.push({ x: x(i), label: monthOf(t) }); last = x(i); }
  });
  return out;
}

/** Closing price with its 50 and 200-day averages. `rows` is oldest first and may be longer than `bars`. */
export function IndexChart({ rows, bars = 170, height = 360, name }: { rows: Array<{ time: number; close: number }>; bars?: number; height?: number; name: string }) {
  const { view, a50, a200 } = useMemo(() => {
    const close = rows.map(r => r.close), start = Math.max(0, rows.length - bars);
    return { view: rows.slice(start), a50: sma(close, 50).slice(start), a200: sma(close, 200).slice(start) };
  }, [rows, bars]);
  const last = view.at(-1)!;
  return (
    <ChartBox height={height} label={`${name}: daily close over ${view.length} sessions, ending at ${inr(last.close)} on ${dayMonth(last.time)}, with 50 and 200-day averages`}>
      {(W, { tip, setTip }) => {
        const n = W < 480 ? Math.min(90, view.length) : view.length, off = view.length - n, k = view.slice(off);
        const right = 58, bottom = height - 26, vals = [...k.map(r => r.close), ...a50.slice(off), ...a200.slice(off)].filter((v): v is number => v != null);
        const pad = (Math.max(...vals) - Math.min(...vals)) * 0.05;
        const lo = Math.min(...vals) - pad, hi = Math.max(...vals) + pad;
        const x = scale(0, n - 1, 0, W - right), y = scale(lo, hi, bottom, 8);
        const pts = k.map((r, i) => [x(i), y(r.close)]);
        const avg = (a: Array<number | null>) => linePath(a.slice(off).flatMap((v, i) => (v == null ? [] : [[x(i), y(v)]])));
        const at = typeof tip?.key === 'number' ? tip.key : null;
        const move = (e: React.PointerEvent<SVGRectElement>) => {
          const box = e.currentTarget.getBoundingClientRect();
          const i = Math.max(0, Math.min(n - 1, Math.round(((e.clientX - box.left) / box.width) * (n - 1))));
          const prev = i > 0 ? k[i - 1].close : null, f = a50[off + i], s = a200[off + i];
          setTip({ x: x(i), y: y(k[i].close), key: i, body: <>
            <div className="font-semibold">{dayMonth(k[i].time)}: {inr(k[i].close)}{prev ? ` (${signedPct((k[i].close / prev - 1) * 100)})` : ''}</div>
            {f != null && <div>50-day average {int(f)}</div>}{s != null && <div>200-day average {int(s)}</div>}
          </> });
        };
        return <>
          {ticks(lo, hi, 4).map(v => <g key={v}><line x1={0} x2={W - right} y1={y(v)} y2={y(v)} stroke={C.grid} /><Txt x={W - right + 8} y={y(v) + 4}>{int(v)}</Txt></g>)}
          {monthTicks(k.map(r => r.time), x, 56, W - right - 20).map(m => <Txt key={m.x} x={m.x} y={height - 6}>{m.label}</Txt>)}
          <path d={`${linePath(pts)}L${W - right} ${bottom}L0 ${bottom}Z`} fill={C.fill} />
          <path d={avg(a200)} fill="none" stroke={C.muted} strokeWidth={1.5} />
          <path d={avg(a50)} fill="none" stroke={C.average} strokeWidth={1.5} />
          <path d={linePath(pts)} fill="none" stroke={C.line} strokeWidth={2.25} strokeLinejoin="round" />
          {at != null && k[at] && <line x1={x(at)} x2={x(at)} y1={8} y2={bottom} stroke={C.muted} strokeDasharray="2 3" />}
          <circle cx={x(at ?? n - 1)} cy={y(k[at ?? n - 1]?.close ?? last.close)} r={5} fill={C.line} stroke={C.surface} strokeWidth={2} />
          <rect x={0} y={0} width={W - right} height={bottom} fill="transparent" onPointerMove={move} />
        </>;
      }}
    </ChartBox>
  );
}

/** How many stocks moved by how much. The end bars hold everything beyond the range. */
export function MoveHistogram({ changes, height = 260, range = 6, step = 0.5 }: { changes: number[]; height?: number; range?: number; step?: number }) {
  const bins = useMemo(() => {
    const n = Array<number>((2 * range) / step).fill(0);
    for (const v of changes) if (v !== 0) n[Math.max(0, Math.min(n.length - 1, Math.floor((v + range) / step)))]++;
    return n;
  }, [changes, range, step]);
  return (
    <ChartBox height={height} label={`How far ${int(changes.length)} stocks moved today, in steps of ${step}%`}>
      {(W, { tip, setTip }) => {
        const w = W / bins.length, y = scale(0, Math.max(1, ...bins), height - 26, 10), base = height - 26;
        return <>
          {bins.map((n, i) => {
            const lo = -range + i * step, edge = i === 0 ? `−${range - step}% or worse` : i === bins.length - 1 ? `+${range - step}% or better` : `${signedPct(lo, 1)} to ${signedPct(lo + step, 1)}`;
            return (
              <g key={i} onPointerEnter={() => setTip({ x: i * w + w / 2, y: Math.min(y(n), base - 24), key: i, body: <><b>{int(n)} stocks</b><div>{edge}</div></> })}>
                <rect x={i * w} y={0} width={w} height={base} fill="transparent" />
                <rect x={i * w + 1} y={y(n)} width={w - 2} height={base - y(n)} rx={2} fill={lo < 0 ? C.down : C.up} opacity={tip && tip.key !== i ? 0.55 : 1} />
              </g>
            );
          })}
          <line x1={W / 2} x2={W / 2} y1={0} y2={base} stroke={C.ink} />
          {[-range, -range / 2, 0, range / 2, range].map(v => (
            <Txt key={v} x={((v + range) / (2 * range)) * W} y={height - 6} anchor={v === -range ? 'start' : v === range ? 'end' : 'middle'}>{v === 0 ? '0' : signedPct(v, 0)}</Txt>
          ))}
        </>;
      }}
    </ChartBox>
  );
}

/** One signed bar per session, oldest first. */
export function FlowBars({ rows, height = 260, who }: { rows: Array<{ date: string; value: number }>; height?: number; who: string }) {
  return (
    <ChartBox height={height} label={`${who}: net buying each session from ${dayMonth(rows[0].date)} to ${dayMonth(rows.at(-1)!.date)}, in crore rupees`}>
      {(W, { tip, setTip }) => {
        const right = 48, v = rows.map(r => r.value), lo = Math.min(0, ...v), hi = Math.max(0, ...v), base = height - 26;
        const y = scale(lo, hi, base, 8), w = (W - right) / rows.length, every = Math.ceil(rows.length / (W < 380 ? 3 : 4));
        return <>
          {ticks(lo, hi, 4).map(t => <g key={t}><line x1={0} x2={W - right} y1={y(t)} y2={y(t)} stroke={t === 0 ? C.muted : C.grid} /><Txt x={W - right + 6} y={y(t) + 4}>{t === 0 ? '0' : `${t < 0 ? '−' : ''}${Math.abs(t) >= 1000 ? `${Math.abs(t / 1000)}k` : Math.abs(t)}`}</Txt></g>)}
          {rows.map((r, i) => (
            <g key={r.date} onPointerEnter={() => setTip({ x: (i + 0.5) * w, y: y(r.value / 2), key: i, body: <><b>{r.value < 0 ? 'Sold' : 'Bought'} ₹{int(Math.abs(r.value))} crore</b><div>{dayMonth(r.date)}</div></> })}>
              <rect x={i * w} y={0} width={w} height={base} fill="transparent" />
              <rect x={i * w + 1} y={Math.min(y(0), y(r.value))} width={Math.max(1, w - 2)} height={Math.max(1, Math.abs(y(r.value) - y(0)))} rx={1.5} fill={r.value < 0 ? C.down : C.up} opacity={tip && tip.key !== i ? 0.55 : 1} />
            </g>
          ))}
          {rows.map((r, i) => (i % every === 0 && i <= rows.length - every) || i === rows.length - 1
            ? <Txt key={r.date} x={i === rows.length - 1 ? W - right : i * w} y={height - 6} anchor={i === rows.length - 1 ? 'end' : 'start'}>{dayMonth(r.date)}</Txt> : null)}
        </>;
      }}
    </ChartBox>
  );
}

export interface RotationPoint { sector: string; rs_ratio: number; rs_momentum: number; quadrant: string; sector_return: number | null }
const QUADRANT: Record<string, string> = { Leading: C.up, Weakening: C.average, Improving: C.line, Lagging: C.muted };

/** Relative strength (across) against its momentum (up). 100 is the market on both axes. */
export function RotationMap({ points, height = 260 }: { points: RotationPoint[]; height?: number }) {
  return (
    <ChartBox height={height} label={`Sector rotation for ${points.length} sectors. Leading: ${points.filter(p => p.quadrant === 'Leading').map(p => p.sector).join(', ') || 'none'}`}>
      {(W, { tip, setTip }) => {
        const span = (v: number[]) => { const lo = Math.min(99, ...v), hi = Math.max(101, ...v), p = (hi - lo) * 0.08; return [lo - p, hi + p]; };
        const [x0, x1] = span(points.map(p => p.rs_ratio)), [y0, y1] = span(points.map(p => p.rs_momentum));
        const base = height - 26, x = scale(x0, x1, 0, W), y = scale(y0, y1, base, 0);
        const taken: number[][] = [...points.map(p => [x(p.rs_ratio) - 7, y(p.rs_momentum) - 7, x(p.rs_ratio) + 7, y(p.rs_momentum) + 7]), [0, 0, 74, 20], [W - 64, 0, W, 20], [0, base - 20, 60, base], [W - 84, base - 20, W, base]];
        const far = [...points].sort((a, b) => Math.hypot(b.rs_ratio - 100, b.rs_momentum - 100) - Math.hypot(a.rs_ratio - 100, a.rs_momentum - 100));
        const labels = far.flatMap(p => {
          const px = x(p.rs_ratio), py = y(p.rs_momentum), text = p.sector.replace(/ & .*$/, ''), w = text.length * 6.6;
          for (const [lx, anchor] of [[px + 10, 'start'], [px - 10, 'end']] as const) {
            const box = [anchor === 'start' ? lx : lx - w, py - 8, anchor === 'start' ? lx + w : lx, py + 8];
            const clear = box[0] >= 0 && box[2] <= W && taken.every(t => t[0] === px - 7 && t[1] === py - 7 ? true : box[2] < t[0] || box[0] > t[2] || box[3] < t[1] || box[1] > t[3]);
            if (clear) { taken.push(box); return [{ key: p.sector, x: lx, y: py + 4, anchor, text }]; }
          }
          return [];
        });
        return <>
          <rect x={x(100)} y={0} width={W - x(100)} height={y(100)} fill="var(--color-emerald-950)" />
          <rect x={0} y={y(100)} width={x(100)} height={base - y(100)} fill={C.well} />
          <line x1={x(100)} x2={x(100)} y1={0} y2={base} stroke={C.muted} /><line x1={0} x2={W} y1={y(100)} y2={y(100)} stroke={C.muted} />
          <Txt x={6} y={15}>Improving</Txt><Txt x={W - 6} y={15} anchor="end">Leading</Txt><Txt x={6} y={base - 7}>Lagging</Txt><Txt x={W - 6} y={base - 7} anchor="end">Weakening</Txt>
          {points.map(p => (
            <circle key={p.sector} cx={x(p.rs_ratio)} cy={y(p.rs_momentum)} r={tip?.key === p.sector ? 8 : 6} fill={QUADRANT[p.quadrant] ?? C.muted} stroke={C.surface} strokeWidth={1.5}
              onPointerEnter={() => setTip({ x: x(p.rs_ratio), y: y(p.rs_momentum), key: p.sector, body: <><b>{p.sector}</b><div>{p.quadrant}{p.sector_return != null ? `, ${signedPct(p.sector_return)} latest weekly reading` : ''}</div></> })} />
          ))}
          <g pointerEvents="none">{labels.map(l => <Txt key={l.key} x={l.x} y={l.y} anchor={l.anchor} color={C.ink} weight={500} halo>{l.text}</Txt>)}</g>
          <Txt x={0} y={height - 6}>↑ Gaining pace</Txt><Txt x={W} y={height - 6} anchor="end">Stronger than the market →</Txt>
        </>;
      }}
    </ChartBox>
  );
}

interface Tile { symbol: string; name: string; change: number; value: number }
type Box = { x: number; y: number; w: number; h: number };
export function squarify<T extends { value: number }>(items: T[], box: Box): Array<T & Box> {
  const out: Array<T & Box> = [];
  let { x, y, w, h } = box;
  const total = items.reduce((s, i) => s + i.value, 0);
  let rest = items.map(i => ({ i, a: (i.value / total) * w * h }));
  const worst = (row: typeof rest, side: number) => { const m = row.reduce((s, r) => s + r.a, 0); return Math.max(...row.map(r => Math.max((side * side * r.a) / (m * m), (m * m) / (side * side * r.a)))); };
  while (rest.length) {
    const side = Math.min(w, h), wide = w >= h;
    let n = 1;
    while (n < rest.length && worst(rest.slice(0, n + 1), side) <= worst(rest.slice(0, n), side)) n++;
    const row = rest.slice(0, n), thick = row.reduce((s, r) => s + r.a, 0) / side;
    let p = 0;
    for (const r of row) { const len = r.a / thick; out.push({ ...r.i, ...(wide ? { x, y: y + p, w: thick, h: len } : { x: x + p, y, w: len, h: thick }) }); p += len; }
    if (wide) { x += thick; w -= thick; } else { y += thick; h -= thick; }
    rest = rest.slice(n);
  }
  return out;
}
// Fixed dark steps, so white text stays readable on every tile.
export const tileColour = (v: number) => {
  if (Math.abs(v) < 0.1) return '#5f6e78';
  const k = Math.min(1, 0.3 + Math.abs(v) / 3), from = [95, 110, 120], to = v > 0 ? [13, 107, 64] : [169, 44, 33];
  return `rgb(${from.map((f, i) => Math.round(f + (to[i] - f) * k)).join(' ')})`;
};

/** Size is value traded, colour is the day's move. */
export function MoneyMap({ tiles, height = 330, onSelect }: { tiles: Tile[]; height?: number; onSelect?: (symbol: string) => void }) {
  return (
    <ChartBox height={height} label={`The ${tiles.length} most traded stocks. Largest: ${tiles.slice(0, 3).map(t => `${t.symbol} ${signedPct(t.change)}`).join(', ')}`}>
      {(W, { setTip }) => squarify(tiles, { x: 0, y: 0, w: W, h: height }).map(t => {
        const fs = Math.min(19, Math.max(12, Math.sqrt(t.w * t.h) / 7.2), (t.w - 13) / (t.symbol.length * 0.7)), show = fs >= 9.5 && t.h > fs * 1.6;
        return (
          <g key={t.symbol} className={onSelect && 'cursor-pointer'} onClick={() => onSelect?.(t.symbol)}
            onPointerEnter={() => setTip({ x: t.x + t.w / 2, y: t.y + t.h / 2, body: <><b>{t.name}</b><div>{signedPct(t.change)}, ₹{int(t.value)} crore traded</div></> })}>
            <rect x={t.x + 1} y={t.y + 1} width={Math.max(0, t.w - 2)} height={Math.max(0, t.h - 2)} rx={2} fill={tileColour(t.change)} />
            {show && <Txt x={t.x + 7} y={t.y + fs + 5} size={fs} color="#fff" weight={600}>{t.symbol}</Txt>}
            {show && t.h > fs * 2.8 && <Txt x={t.x + 7} y={t.y + fs * 2.2 + 6} size={fs * 0.9} color="#fff">{signedPct(t.change)}</Txt>}
          </g>
        );
      })}
    </ChartBox>
  );
}

export function Sparkline({ values, width = 104, height = 30, label }: { values: number[] | undefined; width?: number; height?: number; label: string }) {
  if (!values || values.length < 2) return <span className="text-slate-500" title="No data">—</span>;
  const x = scale(0, values.length - 1, 1, width - 4), y = scale(Math.min(...values), Math.max(...values), height - 3, 3);
  return (
    <svg width={width} height={height} role="img" aria-label={label} className="block">
      <path d={linePath(values.map((v, i) => [x(i), y(v)]))} fill="none" stroke={C.muted} strokeWidth={1.75} strokeLinejoin="round" />
      <circle cx={x(values.length - 1)} cy={y(values.at(-1)!)} r={2.75} fill={C.ink} />
    </svg>
  );
}

/** Stop, price and target on one percentage scale shared by the whole column. */
export function PlanBar({ stopPct, targetPct, min, max, symbol }: { stopPct: number; targetPct: number; min: number; max: number; symbol: string }) {
  return (
    <ChartBox height={26} label={`${symbol}: stop ${signedPct(stopPct, 1)}, target ${signedPct(targetPct, 1)}`}>
      {W => { const x = scale(min, max, 2, W - 2); return <>
        <rect x={x(stopPct)} y={10} width={Math.max(0, x(0) - x(stopPct))} height={6} rx={3} fill={C.down} />
        <rect x={x(0)} y={10} width={Math.max(0, x(targetPct) - x(0))} height={6} rx={3} fill={C.up} />
        <rect x={x(0) - 1.5} y={4} width={3} height={18} rx={1.5} fill={C.ink} />
      </>; }}
    </ChartBox>
  );
}

export interface RecordRow { label: string; win: number; random: number; ci: number; trades: number }
/** Win rate of our calls against random stocks. `ci` is the half-width of the 95% range, all in percent. */
export function RecordChart({ rows, rowHeight = 50 }: { rows: RecordRow[]; rowHeight?: number }) {
  const H = rows.length * rowHeight + 26;
  return (
    <ChartBox height={H} label={rows.map(r => `${r.label}: ${r.win.toFixed(1)}% won, random stocks ${r.random.toFixed(1)}%`).join('. ')}>
      {(W, { setTip }) => {
        const lo = Math.max(0, Math.min(...rows.map(r => r.win - r.ci), 30) - 2), hi = Math.min(100, Math.max(...rows.map(r => r.win + r.ci), 50) + 2);
        const x = scale(lo, hi, 88, W - 10), cut = (v: number) => x(Math.max(lo, Math.min(hi, v)));
        return <>
          {ticks(lo, hi, 5).map(v => <g key={v}><line x1={x(v)} x2={x(v)} y1={0} y2={H - 26} stroke={C.grid} /><Txt x={x(v)} y={H - 6} anchor="middle">{v}%</Txt></g>)}
          {rows.map((r, i) => { const y = i * rowHeight + rowHeight / 2; return (
            <g key={r.label} onPointerEnter={() => setTip({ x: x(r.win), y, body: <><b>{r.win.toFixed(1)}% of {int(r.trades)} trades won</b><div>Random stocks {r.random.toFixed(1)}%</div><div>Could be {Math.max(0, r.win - r.ci).toFixed(0)}% to {Math.min(100, r.win + r.ci).toFixed(0)}% by luck</div></> })}>
              <rect x={0} y={i * rowHeight} width={W} height={rowHeight} fill="transparent" />
              <Txt x={0} y={y + 4} color={C.ink} weight={600} size={14}>{r.label}</Txt>
              <rect x={cut(r.win - r.ci)} y={y - 4} width={Math.max(0, cut(r.win + r.ci) - cut(r.win - r.ci))} height={8} rx={4} fill={C.soft} />
              <line x1={x(r.random)} x2={x(r.random)} y1={y - 12} y2={y + 12} stroke={C.muted} strokeWidth={2.5} />
              <circle cx={x(r.win)} cy={y} r={6.5} fill={C.line} stroke={C.surface} strokeWidth={2} />
            </g>); })}
        </>;
      }}
    </ChartBox>
  );
}
