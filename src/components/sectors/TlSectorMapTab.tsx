import React, { useMemo, useState } from 'react';
import { ScatterChart, Scatter, XAxis, YAxis, Tooltip, ResponsiveContainer, ReferenceLine, Legend } from 'recharts';
import { trpc } from '../../lib/trpc';
import { QueryError } from '../IntelligenceQueryError';
import { AsOfLine } from '../AsOfLine';
import { cn } from '../../lib/utils';
import type { SectorMovers } from '../../server/tlSectorInsights';

type PeriodKey = '1d' | '1w' | '1m' | '3m' | '6m' | '1y';
type Quadrant = 'Leading' | 'Weakening' | 'Improving' | 'Lagging';
type Row = {
  level: 'sector' | 'industry' | 'index'; tlId: number; name: string; parentSector: string | null; nseCode: string | null;
  companiesCount: number | null;
  chg: Record<string, number | null>;
  breadth: Record<string, { adv: number; dec: number } | null>;
  score: number | null; pe: number | null; peg: number | null; pb: number | null; roe: number | null;
  divYield: number | null; salesYoy: number | null; profitYoy: number | null;
  price: number | null; high52: number | null; low52: number | null;
  rel: Record<PeriodKey, number | null>;
  breadthRatio: Record<string, number | null>;
  rank: Record<PeriodKey, number | null>;
  rankChange1w: number | null;
  rotation: { x: number; y: number; quadrant: Quadrant } | null;
  flags: string[];
  movers?: SectorMovers | null;
};
type MapData = {
  empty: false; snapshotDate: string; previousSnapshotDate: string | null; dataAsOf: string | null; capturedAt: string;
  snapshots: number; firstSnapshotDate: string;
  benchmark: { name: string; chg: Record<string, number | null> } | null;
  sectors: Row[]; industries: Row[]; indices: Row[];
  summary: { sectorsUp1d: number; sectorCount: number; leaders1w: string[]; laggards1w: string[]; accelerating: string[]; narrow: string[]; hidden: string[] };
};
type Member = {
  isin: string; symbol: string | null; nse_code: string | null; name: string | null; mcap_cr: number | null;
  pe_ttm: number | null; roe: number | null; sales_yoy_q: number | null; profit_yoy_q: number | null;
  valuation: number | null; momentum: number | null;
};

const PERIODS: { key: PeriodKey; label: string; heat: number }[] = [
  { key: '1d', label: '1D', heat: 3 }, { key: '1w', label: '1W', heat: 6 }, { key: '1m', label: '1M', heat: 10 },
  { key: '3m', label: '3M', heat: 20 }, { key: '6m', label: '6M', heat: 30 }, { key: '1y', label: '1Y', heat: 60 },
];
const BREADTH_PERIODS = new Set(['1d', '1w', '1m', '3m', '1y']);
const QUADRANT_COLOR: Record<Quadrant, string> = { Leading: '#15794c', Improving: '#0e7c86', Weakening: '#9a620f', Lagging: '#bd3529' };
const FLAG_LABEL: Record<string, { short: string; text: string; tone: string }> = {
  narrow_rally: { short: 'Narrow', tone: 'text-amber-300', text: 'Up on the week but fewer than 40% of its stocks are: a few large names carry it' },
  broad_rally: { short: 'Broad up', tone: 'text-emerald-300', text: 'Up on the week with more than 65% of its stocks rising: a broad move' },
  broad_selloff: { short: 'Broad down', tone: 'text-rose-300', text: 'Down on the week with fewer than 35% of its stocks rising: a broad sell-off' },
  hidden_strength: { short: 'Hidden strength', tone: 'text-cyan-300', text: 'Down on the week but more than 55% of its stocks rose: a few heavy names are dragging it' },
  price_ahead_of_earnings: { short: 'Price > earnings', tone: 'text-amber-300', text: 'Up 10%+ in 3 months while latest-quarter profit is down year on year' },
  earnings_ahead_of_price: { short: 'Earnings > price', tone: 'text-cyan-300', text: 'Latest-quarter profit up 20%+ year on year while the 6-month price change is flat or negative' },
};

const norm = (s: string | null | undefined) => (s ?? '').toLowerCase().replace(/&/g, 'and').replace(/\s+/g, ' ').trim();
const fmt = (v: number | null | undefined, d = 2) => (typeof v === 'number' && Number.isFinite(v) ? v.toFixed(d) : '—');
const pct = (v: number | null | undefined, d = 2) => (typeof v === 'number' && Number.isFinite(v) ? `${v > 0 ? '+' : ''}${v.toFixed(d)}%` : '—');
const tone = (v: number | null | undefined) => (v == null ? 'text-slate-500' : v > 0 ? 'text-emerald-300' : v < 0 ? 'text-rose-300' : 'text-slate-300');
function heat(v: number | null | undefined, scale: number): React.CSSProperties {
  if (v == null || !Number.isFinite(v)) return {};
  const a = Math.min(Math.abs(v) / scale, 1) * 0.55;
  return { backgroundColor: v >= 0 ? `rgba(21,121,76,${a})` : `rgba(189,53,41,${a})` };
}
const stamp = (s: string | null | undefined) => {
  const t = s ? Date.parse(s.replace(' ', 'T').replace(/\+00$/, 'Z')) : NaN;
  return Number.isFinite(t) ? t : null;
};

function MoversLine({ m, day }: { m: SectorMovers; day: number | null }) {
  const named = m.reconciles || m.unpriced.length > 0;
  return (
    <p className="mt-0.5 text-[12px] text-slate-400">
      On the day {pct(day)}
      {!named ? ': the stock moves we hold do not add up to this move, so none are named' : m.top.map((t, i) => (
        <span key={t.label} title={`${t.name}: ${t.weightPct}% of the sector, ${pct(t.chg)} on the day`}>
          {i === 0 ? ': ' : ', '}{t.label} <span className={cn('font-mono', tone(t.points))}>{t.points > 0 ? '+' : ''}{t.points.toFixed(2)}</span>
        </span>
      ))}
      {m.unpriced.map((u) => <span key={u.name} className="text-amber-300"> · {u.name} ({Math.round(u.weightPct)}% of the sector) has no usable price here</span>)}
    </p>
  );
}

function BreadthBar({ ratio, b }: { ratio: number | null; b: { adv: number; dec: number } | null }) {
  if (ratio == null || !b) return <span className="text-slate-600">—</span>;
  return (
    <span className="inline-flex items-center gap-1.5" title={`${b.adv} advancing, ${b.dec} declining`}>
      <span className="h-1.5 w-14 rounded-full bg-rose-500/40 overflow-hidden">
        <span className="block h-full bg-emerald-400/80" style={{ width: `${Math.round(ratio * 100)}%` }} />
      </span>
      <span className="font-mono text-[12px] text-slate-400">{b.adv}/{b.dec}</span>
    </span>
  );
}

export function TlSectorMapTab({ onSelectStock }: { onSelectStock?: (symbol: string) => void }) {
  const q = trpc.getTlSectorMap.useQuery(undefined, { staleTime: 600_000, retry: false, refetchOnWindowFocus: false });
  const [level, setLevel] = useState<'sector' | 'industry'>('sector');
  const [period, setPeriod] = useState<PeriodKey>('1w');
  const [selected, setSelected] = useState<{ level: 'sector' | 'industry'; tlId: number } | null>(null);
  const [indexSearch, setIndexSearch] = useState('');

  const data = q.data as ({ empty: true } | MapData) | undefined;
  const map: MapData | null = data && data.empty === false ? (data as MapData) : null;
  const periodMeta = PERIODS.find((p) => p.key === period)!;

  const rows = useMemo(() => {
    if (!map) return [];
    const src = level === 'sector' ? map.sectors : map.industries;
    return [...src].sort((a, b) => (b.chg[period] ?? -1e9) - (a.chg[period] ?? -1e9));
  }, [map, level, period]);

  const selectedRow = useMemo(() => {
    if (!map || !selected) return null;
    return (selected.level === 'sector' ? map.sectors : map.industries).find((r) => r.tlId === selected.tlId) ?? null;
  }, [map, selected]);

  const childIndustries = useMemo(() => {
    if (!map || !selectedRow || selectedRow.level !== 'sector') return [];
    return map.industries.filter((i) => norm(i.parentSector) === norm(selectedRow.name))
      .sort((a, b) => (b.chg[period] ?? -1e9) - (a.chg[period] ?? -1e9));
  }, [map, selectedRow, period]);

  const members = trpc.getTlSectorMembers.useQuery(
    { level: selected?.level ?? 'sector', tlId: selected?.tlId ?? 1 },
    { enabled: selected != null, staleTime: 900_000, retry: false, refetchOnWindowFocus: false },
  );
  const memberData = members.data as { empty: true; members: Member[] } | { empty: false; snapshotDate: string; capturedAt: string; members: Member[] } | undefined;

  const indexRows = useMemo(() => {
    if (!map) return [];
    const term = indexSearch.trim().toLowerCase();
    return map.indices
      .filter((i) => !term || i.name.toLowerCase().includes(term))
      .sort((a, b) => (b.chg[period] ?? -1e9) - (a.chg[period] ?? -1e9)).slice(0, term ? 60 : 25);
  }, [map, indexSearch, period]);

  const scatter = useMemo(() => {
    const byQ: Record<Quadrant, { name: string; x: number; y: number }[]> = { Leading: [], Improving: [], Weakening: [], Lagging: [] };
    for (const r of rows) if (r.rotation) byQ[r.rotation.quadrant].push({ name: r.name, x: r.rotation.x, y: r.rotation.y });
    return byQ;
  }, [rows]);

  if (q.isError) return <QueryError retry={() => void q.refetch()} />;
  if (q.isLoading) return <p role="status" className="text-slate-400 text-sm">Loading the Trendlyne sector map…</p>;
  if (!map) {
    return (
      <p className="text-slate-400 text-sm">
        No Trendlyne sector snapshot is stored yet (tl_sector_snapshots is empty). The daily tl-sector-map job fills it after the 15:30 IST close; history starts on its first run.
      </p>
    );
  }

  const bench = map.benchmark;
  const flagged = rows.filter((r) => r.flags.length > 0);
  const kpi = (label: string, value: React.ReactNode, sub?: React.ReactNode) => (
    <div className="bsi-kpi"><span className="bsi-kpi-label">{label}</span><span className="bsi-kpi-value">{value}</span>{sub && <span className="bsi-kpi-sub normal-case tracking-normal">{sub}</span>}</div>
  );

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {kpi('Sectors up today', `${map.summary.sectorsUp1d} of ${map.summary.sectorCount}`, bench ? `${bench.name} ${pct(bench.chg['1d'])} on the day` : 'benchmark row missing')}
        {kpi('1W leaders', <span className="text-sm text-emerald-300">{map.summary.leaders1w.join(', ') || '—'}</span>)}
        {kpi('1W laggards', <span className="text-sm text-rose-300">{map.summary.laggards1w.join(', ') || '—'}</span>)}
        {kpi('Breadth warnings', map.summary.narrow.length + map.summary.hidden.length,
          map.summary.narrow.length ? `narrow: ${map.summary.narrow.slice(0, 3).join(', ')}` : 'no narrow rallies this week')}
      </div>

      <div>
        <AsOfLine source="Trendlyne sector-industry-analysis (cap-weighted, NSE + BSE names)" fetchedAt={stamp(map.capturedAt)} dataDate={map.snapshotDate} />
        <p className="bsi-intel-note mt-1">
          Vendor data time {map.dataAsOf ? map.dataAsOf.slice(0, 16) : 'n/a'} UTC · {map.snapshots} stored snapshot{map.snapshots === 1 ? '' : 's'} since {map.firstSnapshotDate}
          {map.snapshots < 2 && ' — rank changes and trends appear from the second snapshot; nothing here is back-filled.'}
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-3" role="group" aria-label="Map controls">
        <div className="inline-flex rounded-lg border border-slate-800 overflow-hidden">
          {(['sector', 'industry'] as const).map((l) => (
            <button key={l} type="button" aria-pressed={level === l} onClick={() => { setLevel(l); setSelected(null); }}
              className={cn('px-3 py-1.5 text-xs font-bold', level === l ? 'bg-sky-500/15 text-sky-300' : 'bg-slate-900/60 text-slate-400 hover:text-ink')}>
              {l === 'sector' ? `Sectors (${map.sectors.length})` : `Industries (${map.industries.length})`}
            </button>
          ))}
        </div>
        <div className="inline-flex rounded-lg border border-slate-800 overflow-hidden">
          {PERIODS.map((p) => (
            <button key={p.key} type="button" aria-pressed={period === p.key} onClick={() => setPeriod(p.key)}
              className={cn('px-3 py-1.5 text-xs font-bold', period === p.key ? 'bg-violet-500/15 text-violet-300' : 'bg-slate-900/60 text-slate-400 hover:text-ink')}>
              {p.label}
            </button>
          ))}
        </div>
        <span className="text-[12.5px] text-slate-500">Ranked by {periodMeta.label} return. Click a row for its stocks.</span>
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-800">
        <table className="w-full text-xs min-w-[920px]">
          <caption className="sr-only">Trendlyne {level} returns, breadth and valuation, ranked by {periodMeta.label} return</caption>
          <thead className="bg-slate-900/70 text-slate-400 text-[12px] sentence">
            <tr>
              <th scope="col" className="px-2 py-2 text-left">#</th>
              <th scope="col" className="px-2 py-2 text-left">{level === 'sector' ? 'Sector' : 'Industry'}</th>
              <th scope="col" className="px-2 py-2 text-right">{periodMeta.label} %</th>
              <th scope="col" className="px-2 py-2 text-right">vs {bench?.name ?? 'benchmark'}</th>
              <th scope="col" className="px-2 py-2 text-left">Breadth {BREADTH_PERIODS.has(period) ? periodMeta.label : ''}</th>
              <th scope="col" className="px-2 py-2 text-left">Position</th>
              <th scope="col" className="px-2 py-2 text-right">Score</th>
              <th scope="col" className="px-2 py-2 text-right">PE</th>
              <th scope="col" className="px-2 py-2 text-right">PEG</th>
              <th scope="col" className="px-2 py-2 text-right">Profit YoY</th>
              <th scope="col" className="px-2 py-2 text-left">Signals</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => {
              const isSel = selected?.level === r.level && selected.tlId === r.tlId;
              return (
                <tr key={`${r.level}-${r.tlId}`} className={cn('border-t border-ink/5', isSel && 'bg-sky-500/10')}>
                  <td className="px-2 py-1.5 font-mono text-slate-500">
                    {r.rank[period] ?? '—'}
                    {period === '1w' && r.rankChange1w != null && r.rankChange1w !== 0 && (
                      <span className={cn('ml-1 text-[12px]', r.rankChange1w > 0 ? 'text-emerald-400' : 'text-rose-400')} title={`Rank change since ${map.previousSnapshotDate}`}>
                        {r.rankChange1w > 0 ? '▲' : '▼'}{Math.abs(r.rankChange1w)}
                      </span>
                    )}
                  </td>
                  <td className="px-2 py-1.5">
                    <button type="button" onClick={() => setSelected(isSel ? null : { level: r.level as 'sector' | 'industry', tlId: r.tlId })}
                      aria-expanded={isSel} className="text-left text-slate-100 hover:text-sky-300 focus:outline-none focus-visible:ring-1 focus-visible:ring-sky-400 rounded">
                      {r.name}
                    </button>
                    <span className="ml-2 text-[12px] text-slate-500">{r.companiesCount ?? '?'} stocks{r.parentSector ? ` · ${r.parentSector}` : ''}</span>
                    {r.movers && <MoversLine m={r.movers} day={r.chg['1d']} />}
                  </td>
                  <td className={cn('px-2 py-1.5 text-right font-mono', tone(r.chg[period]))} style={heat(r.chg[period], periodMeta.heat)}>{pct(r.chg[period])}</td>
                  <td className={cn('px-2 py-1.5 text-right font-mono', tone(r.rel[period]))}>{pct(r.rel[period])}</td>
                  <td className="px-2 py-1.5"><BreadthBar ratio={r.breadthRatio[period] ?? null} b={r.breadth[period] ?? null} /></td>
                  <td className="px-2 py-1.5">
                    {r.rotation ? <span className="text-[12px] font-bold" style={{ color: QUADRANT_COLOR[r.rotation.quadrant] }}>{r.rotation.quadrant}</span> : <span className="text-slate-600">—</span>}
                  </td>
                  <td className="px-2 py-1.5 text-right font-mono text-slate-300">{fmt(r.score, 1)}</td>
                  <td className="px-2 py-1.5 text-right font-mono text-slate-300">{fmt(r.pe, 1)}</td>
                  <td className="px-2 py-1.5 text-right font-mono text-slate-300">{fmt(r.peg, 2)}</td>
                  <td className={cn('px-2 py-1.5 text-right font-mono', tone(r.profitYoy))}>{pct(r.profitYoy, 1)}</td>
                  <td className="px-2 py-1.5">
                    {r.flags.map((f) => <span key={f} title={FLAG_LABEL[f]?.text} className={cn('mr-1 text-[12px] font-semibold', FLAG_LABEL[f]?.tone ?? 'text-slate-300')}>{FLAG_LABEL[f]?.short ?? f}</span>)}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {level === 'sector' && (
        <p className="bsi-intel-note">
          "On the day" names the stocks that added most to or took most from the sector's 1-day move, in percentage points. Approximate: weights are total market value, not free float. Appears once NSE's daily price file is in, about 8:15 pm. It explains a move that has happened and does not predict the next one.
        </p>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <div>
          <h3 className="font-display text-sm text-slate-300 mb-2 sentence">Where {level === 'sector' ? 'sectors' : 'industries'} sit against {bench?.name ?? 'the benchmark'}</h3>
          {rows.every((r) => !r.rotation) ? (
            <p className="bsi-intel-note">No 1-week and 1-month figures for the benchmark, so no quadrant can be drawn.</p>
          ) : (
            <div className="h-80" role="img" aria-label="Scatter of 1-month relative return against recent weekly pace">
              <ResponsiveContainer width="100%" height="100%">
                <ScatterChart margin={{ top: 8, right: 16, bottom: 16, left: 8 }}>
                  <XAxis type="number" dataKey="x" name="1M vs benchmark" unit="%" tick={{ fill: '#4a5a65', fontSize: 12 }} label={{ value: '1M return vs benchmark →', position: 'insideBottom', offset: -8, fill: '#5a6973', fontSize: 12 }} />
                  <YAxis type="number" dataKey="y" name="weekly pace" unit="%" tick={{ fill: '#4a5a65', fontSize: 12 }} />
                  <Tooltip cursor={{ strokeDasharray: '3 3' }} content={({ payload }) => {
                    const p = payload?.[0]?.payload as { name: string; x: number; y: number } | undefined;
                    return p ? <div className="rounded border border-slate-700 bg-slate-900 px-2 py-1 text-xs text-slate-200"><div className="font-semibold">{p.name}</div><div>1M vs benchmark {pct(p.x)}</div><div>Pace {pct(p.y)}</div></div> : null;
                  }} />
                  <ReferenceLine x={0} stroke="rgba(90,105,115,0.4)" />
                  <ReferenceLine y={0} stroke="rgba(90,105,115,0.4)" />
                  <Legend />
                  {(Object.keys(scatter) as Quadrant[]).map((qd) => scatter[qd].length > 0 && <Scatter key={qd} name={qd} data={scatter[qd]} fill={QUADRANT_COLOR[qd]} fillOpacity={0.8} />)}
                </ScatterChart>
              </ResponsiveContainer>
            </div>
          )}
          <p className="bsi-intel-note mt-1">
            x = 1-month return minus {bench?.name ?? 'the benchmark'}'s. y = last week's excess return minus the month's average weekly excess pace, so above zero means the last week ran faster than the month.
            This describes one snapshot; it is not the RS-Ratio / RS-Momentum RRG on the RRG tab.
          </p>
        </div>

        <div>
          <h3 className="font-display text-sm text-slate-300 mb-2 sentence">What this snapshot flags</h3>
          {flagged.length === 0 ? (
            <p className="bsi-intel-note">Nothing in this view meets a flag rule today.</p>
          ) : (
            <ul className="space-y-2 text-xs">
              {flagged.slice(0, 14).map((r) => (
                <li key={`${r.level}-${r.tlId}`} className="border-b border-ink/5 pb-1.5">
                  <button type="button" onClick={() => setSelected({ level: r.level as 'sector' | 'industry', tlId: r.tlId })} className="font-semibold text-slate-100 hover:text-sky-300 text-left">{r.name}</button>
                  <span className="ml-2 font-mono text-slate-400">{pct(r.chg['1w'])} 1W</span>
                  {r.flags.map((f) => <p key={f} className={cn('text-[12.5px]', FLAG_LABEL[f]?.tone)}>{FLAG_LABEL[f]?.text}</p>)}
                </li>
              ))}
            </ul>
          )}
          <p className="bsi-intel-note mt-2">Flags are rules over one snapshot (breadth 8+ stocks, profit growth from the latest reported quarter). They are context, not entries.</p>
        </div>
      </div>

      {selectedRow && (
        <div className="rounded-xl border border-sky-500/30 bg-slate-900/40 p-4 space-y-4" aria-live="polite">
          <div className="flex flex-wrap items-baseline gap-3">
            <h3 className="font-display text-base text-slate-100">{selectedRow.name}</h3>
            <span className="text-xs text-slate-400">{selectedRow.level} · {selectedRow.companiesCount ?? '?'} stocks</span>
            {PERIODS.map((p) => <span key={p.key} className={cn('font-mono text-xs', tone(selectedRow.chg[p.key]))}>{p.label} {pct(selectedRow.chg[p.key], 1)}</span>)}
            <span className={cn('font-mono text-xs', tone(selectedRow.chg['3y']))}>3Y {pct(selectedRow.chg['3y'], 0)}</span>
            <button type="button" onClick={() => setSelected(null)} className="ml-auto text-xs text-slate-400 hover:text-ink">Close</button>
          </div>

          {childIndustries.length > 0 && (
            <div>
              <h4 className="text-[12.5px] text-slate-400 mb-1 sentence">Industries inside, by {periodMeta.label} return</h4>
              <div className="flex flex-wrap gap-2">
                {childIndustries.map((i) => (
                  <button key={i.tlId} type="button" onClick={() => setSelected({ level: 'industry', tlId: i.tlId })}
                    className="rounded-md border border-slate-700 px-2 py-1 text-[12.5px] hover:border-sky-400" style={heat(i.chg[period], periodMeta.heat)}>
                    {i.name} <span className={cn('font-mono', tone(i.chg[period]))}>{pct(i.chg[period], 1)}</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          <div>
            <h4 className="text-[12.5px] text-slate-400 mb-1 sentence">Stocks, largest first</h4>
            {members.isLoading ? (
              <p role="status" className="bsi-intel-note">Loading members…</p>
            ) : members.isError ? (
              <QueryError retry={() => void members.refetch()} />
            ) : !memberData || !('snapshotDate' in memberData) ? (
              <p className="bsi-intel-note">Member list not fetched yet: lists are refreshed in slices over about a week after the first run.</p>
            ) : (
              <>
                <AsOfLine source="Trendlyne market-constituents" fetchedAt={stamp(memberData.capturedAt)} dataDate={memberData.snapshotDate} />
                <div className="overflow-x-auto max-h-96 overflow-y-auto mt-1">
                  <table className="w-full text-xs min-w-[720px]">
                    <caption className="sr-only">Members of {selectedRow.name}</caption>
                    <thead className="text-slate-400 text-[12px] sticky top-0 bg-slate-900 sentence">
                      <tr>
                        <th scope="col" className="px-2 py-1.5 text-left">Stock</th>
                        <th scope="col" className="px-2 py-1.5 text-right">Mcap ₹cr</th>
                        <th scope="col" className="px-2 py-1.5 text-right">PE</th>
                        <th scope="col" className="px-2 py-1.5 text-right">ROE %</th>
                        <th scope="col" className="px-2 py-1.5 text-right">Sales YoY</th>
                        <th scope="col" className="px-2 py-1.5 text-right">Profit YoY</th>
                        <th scope="col" className="px-2 py-1.5 text-right">Valuation</th>
                        <th scope="col" className="px-2 py-1.5 text-right">Momentum</th>
                      </tr>
                    </thead>
                    <tbody>
                      {memberData.members.map((m) => (
                        <tr key={m.isin} className="border-t border-ink/5">
                          <td className="px-2 py-1">
                            {m.symbol && onSelectStock ? (
                              <button type="button" onClick={() => onSelectStock(m.symbol as string)} className="text-sky-300 hover:underline text-left">{m.symbol}</button>
                            ) : <span className="text-slate-300">{m.symbol ?? m.nse_code ?? m.isin}</span>}
                            <span className="ml-2 text-[12px] text-slate-500">{m.name ?? ''}{m.symbol ? '' : ' · not in our NSE universe'}</span>
                          </td>
                          <td className="px-2 py-1 text-right font-mono text-slate-300">{fmt(m.mcap_cr, 0)}</td>
                          <td className="px-2 py-1 text-right font-mono text-slate-300">{fmt(m.pe_ttm, 1)}</td>
                          <td className="px-2 py-1 text-right font-mono text-slate-300">{fmt(m.roe, 1)}</td>
                          <td className={cn('px-2 py-1 text-right font-mono', tone(m.sales_yoy_q))}>{pct(m.sales_yoy_q, 1)}</td>
                          <td className={cn('px-2 py-1 text-right font-mono', tone(m.profit_yoy_q))}>{pct(m.profit_yoy_q, 1)}</td>
                          <td className="px-2 py-1 text-right font-mono text-slate-300">{fmt(m.valuation, 0)}</td>
                          <td className="px-2 py-1 text-right font-mono text-slate-300">{fmt(m.momentum, 0)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </div>
        </div>
      )}

      <div>
        <div className="flex flex-wrap items-center gap-3 mb-2">
          <h3 className="font-display text-sm text-slate-300 sentence">Indices by {periodMeta.label} return</h3>
          <input type="search" value={indexSearch} onChange={(e) => setIndexSearch(e.target.value)} placeholder="Search indices (e.g. Bank, PSU, Midcap)"
            aria-label="Search indices" className="rounded-lg border border-slate-800 bg-slate-900/60 px-3 py-1 text-xs text-slate-200 w-64" />
        </div>
        <div className="overflow-x-auto rounded-xl border border-slate-800">
          <table className="w-full text-xs min-w-[760px]">
            <caption className="sr-only">Indices ranked by {periodMeta.label} return with valuation and 52-week position</caption>
            <thead className="bg-slate-900/70 text-slate-400 text-[12px] sentence">
              <tr>
                <th scope="col" className="px-2 py-2 text-left">Index</th>
                <th scope="col" className="px-2 py-2 text-right">{periodMeta.label} %</th>
                <th scope="col" className="px-2 py-2 text-right">vs {bench?.name ?? 'benchmark'}</th>
                <th scope="col" className="px-2 py-2 text-left">Breadth {BREADTH_PERIODS.has(period) ? periodMeta.label : ''}</th>
                <th scope="col" className="px-2 py-2 text-right">PE</th>
                <th scope="col" className="px-2 py-2 text-right">PB</th>
                <th scope="col" className="px-2 py-2 text-right">Div %</th>
                <th scope="col" className="px-2 py-2 text-left">52-week range</th>
              </tr>
            </thead>
            <tbody>
              {indexRows.length === 0 ? (
                <tr><td colSpan={8} className="px-2 py-4 text-center text-slate-500">No index matches “{indexSearch}”.</td></tr>
              ) : indexRows.map((r) => {
                const span = r.high52 != null && r.low52 != null && r.high52 > r.low52 && r.price != null ? (r.price - r.low52) / (r.high52 - r.low52) : null;
                return (
                  <tr key={r.tlId} className="border-t border-ink/5">
                    <td className="px-2 py-1.5 text-slate-100">{r.name}<span className="ml-2 text-[12px] text-slate-500">{r.nseCode ?? ''}</span></td>
                    <td className={cn('px-2 py-1.5 text-right font-mono', tone(r.chg[period]))} style={heat(r.chg[period], periodMeta.heat)}>{pct(r.chg[period])}</td>
                    <td className={cn('px-2 py-1.5 text-right font-mono', tone(r.rel[period]))}>{pct(r.rel[period])}</td>
                    <td className="px-2 py-1.5"><BreadthBar ratio={r.breadthRatio[period] ?? null} b={r.breadth[period] ?? null} /></td>
                    <td className="px-2 py-1.5 text-right font-mono text-slate-300">{fmt(r.pe, 1)}</td>
                    <td className="px-2 py-1.5 text-right font-mono text-slate-300">{fmt(r.pb, 2)}</td>
                    <td className="px-2 py-1.5 text-right font-mono text-slate-300">{fmt(r.divYield, 2)}</td>
                    <td className="px-2 py-1.5">
                      {span == null ? <span className="text-slate-600">—</span> : (
                        <span className="inline-flex items-center gap-1.5" title={`${fmt(r.low52, 0)} to ${fmt(r.high52, 0)}; now ${fmt(r.price, 0)}`}>
                          <span className="relative h-1.5 w-20 rounded-full bg-slate-700"><span className="absolute top-[-2px] h-2.5 w-1 rounded bg-sky-400" style={{ left: `calc(${Math.round(span * 100)}% - 2px)` }} /></span>
                          <span className="font-mono text-[12px] text-slate-400">{Math.round(span * 100)}%</span>
                        </span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      <p className="bsi-intel-note">
        Source: Trendlyne, captured daily after the close by the tl-sector-map job (member lists in weekly slices). Returns are market-cap weighted by Trendlyne over its NSE + BSE universe, so they differ from NSE index returns.
        On this platform's measured record, sector-relative returns rank a reversal rather than a continuation (measurement.md): use this for context and breadth, not as entry signals. NOT FINANCIAL ADVICE.
      </p>
    </div>
  );
}
