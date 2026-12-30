import React, { useMemo } from 'react';
import { Link } from 'react-router-dom';
import { trpc } from '../lib/trpc';
import { cn } from '../lib/utils';
import { deriveCallState, type ForwardTestReport, type PlanLedger } from '../lib/callState';
import { marketFindings, marketHeadline, summariseMoves } from '../lib/findings';
import { isNseMarketOpen, marketHoursRefetchInterval } from '../lib/timeFormat';
import { useMarketOpen } from '../lib/useMarketOpen';
import type { MarketData } from '../services/marketService';
import { C, ChartPanel, Legend, PanelState, signedPct } from './charts/kit';
import { FlowBars, IndexChart, MoneyMap, MoveHistogram, PlanBar, RecordChart, RotationMap, Sparkline, inr, type RotationPoint } from './charts/market';
import { riseCaution } from './v1/tradeFactLines';
import { V1PageFrame } from './v1/V1PageFrame';

const DAILY = { staleTime: 30 * 60_000, refetchOnWindowFocus: false } as const;
const num = (v: unknown) => { const n = typeof v === 'string' ? parseFloat(v.replace(/,/g, '')) : typeof v === 'number' ? v : NaN; return Number.isFinite(n) ? n : null; };
const longDate = (d: string, weekday = false) =>
  new Date(`${d.slice(0, 10)}T00:00:00Z`).toLocaleDateString('en-IN', { timeZone: 'UTC', day: 'numeric', month: 'long', ...(weekday ? { weekday: 'long' } : {}) });
const HORIZON: Record<string, string> = { INTRADAY: '1 day', SWING: 'Days', POSITIONAL: 'Weeks' };
const BUY = new Set(['Buy', 'Strong Buy']);
const SECTOR_LABEL: Record<string, string> = { FMCG: 'consumer goods', Pharma: 'pharma', Auto: 'autos', Metal: 'metals', Realty: 'property', Media: 'media', Energy: 'energy', 'PSU Bank': 'state-owned banks', 'Pvt Bank': 'private banks' };

/** "829.6K" and "2.3M" from the quote feed, in shares. */
export function parseVolume(v: unknown): number | null {
  if (typeof v === 'number') return Number.isFinite(v) ? v : null;
  const m = /^([\d.,]+)\s*([KMB]|L|Cr)?$/i.exec(String(v ?? '').trim());
  if (!m) return null;
  return parseFloat(m[1].replace(/,/g, '')) * ({ K: 1e3, M: 1e6, B: 1e9, L: 1e5, CR: 1e7 }[(m[2] ?? '').toUpperCase()] ?? 1);
}

/** `inHours` is the weekday clock: closed inside those hours means a holiday. */
export function sessionLine(open: boolean, inHours: boolean, asOf?: string | null): string {
  if (open) return 'The market is open, and prices refresh every five minutes.';
  const close = asOf ? `Close of ${longDate(asOf, true)}.` : null;
  if (inHours) return close ? `The market is closed today. ${close}` : 'The market is closed today.';
  return close ?? 'The market is closed.';
}

/** The index history can end a session behind the latest stored close; add that close rather than draw a short line. */
export function withLatestClose(rows: Array<{ time: number; close: number }>, date: string | null | undefined, close: number | null | undefined) {
  const last = rows.at(-1);
  if (!last || !date || close == null) return rows;
  const day = (t: number) => new Date((t + 19_800) * 1000).toISOString().slice(0, 10);
  return day(last.time) < date ? [...rows, { time: Date.parse(`${date}T04:00:00Z`) / 1000, close }] : rows;
}

const Change: React.FC<{ v: number | null | undefined; neutral?: boolean }> = ({ v, neutral }) =>
  v == null ? <span className="text-slate-500" title="No data">—</span>
    : <span className={cn('font-semibold', neutral ? 'text-ink' : v > 0 ? 'text-emerald-400' : v < 0 ? 'text-rose-400' : 'text-slate-400')}>{signedPct(v)}</span>;

function PicksTable({ picks, closes, onSelectStock }: { picks: any[]; closes: Record<string, number[]> | undefined; onSelectStock: (s: string) => void }) {
  const rows = picks.map(p => {
    const at = (v: unknown) => (num(v) != null && num(p.livePrice) ? (num(v)! / num(p.livePrice)! - 1) * 100 : null);
    return { p, stop: at(p.stop_loss), target: at(p.target_1) };
  });
  const drawable = rows.filter(r => r.stop != null && r.target != null);
  const min = Math.min(-1, ...drawable.map(r => r.stop!)), max = Math.max(1, ...drawable.map(r => r.target!));
  return (
    <div className="overflow-x-auto -mx-5 px-5 md:mx-0 md:px-0">
      <table className="w-full text-[15px] [&_th]:text-[13px] [&_th]:font-medium [&_th]:text-slate-400 [&_th]:pb-2.5 [&_th]:pr-3 [&_th]:whitespace-nowrap [&_td]:py-2.5 [&_td]:pr-3 [&_td]:border-t [&_td]:border-slate-800">
        <thead><tr>
          <th className="text-left">Stock</th><th className="text-left hidden md:table-cell">40 days</th><th className="text-right">Price</th><th className="text-right">Today</th>
          <th className="text-left pl-4 w-[26%] hidden lg:table-cell">Stop, price and target</th><th className="text-right hidden sm:table-cell">To stop</th><th className="text-right hidden sm:table-cell">To target</th>
          <th className="text-left pl-3 hidden md:table-cell">Horizon</th><th className="text-right hidden xl:table-cell">Traded a day</th><th className="text-right !pr-0">Score</th>
        </tr></thead>
        <tbody>
          {rows.map(({ p, stop, target }) => (
            <tr key={p.symbol} className="hover:bg-indigo-950/60">
              <td><button type="button" onClick={() => onSelectStock(p.symbol)} className="text-left block"><span className="block font-bold text-ink hover:text-indigo-400 hover:underline">{p.symbol}</span><span className="block text-[13px] text-slate-400">{p.sector ?? 'Sector unknown'}</span></button>{p.liveCheck?.invalidated && <span className="block max-w-[22rem] text-[13px] text-rose-400">{p.liveCheck.label}</span>}{riseCaution(p.tradeFacts?.rise) && <span className="block max-w-[22rem] text-[13px] text-amber-300">{riseCaution(p.tradeFacts.rise)}</span>}</td>
              <td className="hidden md:table-cell"><Sparkline values={closes?.[p.symbol]} label={`${p.symbol}: last 40 closes`} /></td>
              <td className="text-right">{num(p.livePrice) != null ? inr(num(p.livePrice)!) : '—'}</td>
              <td className="text-right"><Change v={num(p.changePercent)} /></td>
              <td className="pl-4 hidden lg:table-cell">{stop != null && target != null && stop < 0 && target > 0 ? <PlanBar symbol={p.symbol} stopPct={stop} targetPct={target} min={min} max={max} /> : <span className="text-[13px] text-slate-400">{stop != null && stop >= 0 ? 'Below its stop' : target != null ? 'Past its target' : 'No levels'}</span>}</td>
              <td className="text-right hidden sm:table-cell">{stop != null ? signedPct(stop, 1) : '—'}</td>
              <td className="text-right hidden sm:table-cell">{target != null ? signedPct(target, 1) : '—'}</td>
              <td className="pl-3 hidden md:table-cell whitespace-nowrap">{HORIZON[p.timeframe] ?? '—'}</td>
              <td className="text-right hidden xl:table-cell whitespace-nowrap">{p.tradeFacts?.medianTradedCr != null ? `₹${Math.round(p.tradeFacts.medianTradedCr).toLocaleString('en-IN')} cr` : '—'}</td>
              <td className="text-right !pr-0 font-bold">{num(p.unified_score)?.toFixed(1) ?? '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function RecordPanel() {
  const { data, isLoading, isError } = trpc.getEdgeStatus.useQuery(undefined, DAILY);
  const led = data?.planLedger as PlanLedger | null | undefined;
  const all = led?.summary?.ALL;
  const proven = deriveCallState(data?.forwardTest as ForwardTestReport | null | undefined).state === 'EDGE';
  const rows = ([['ALL', 'All Buys'], ['INTRADAY', '1 day'], ['SWING', 'Days'], ['POSITIONAL', 'Weeks']] as const).flatMap(([k, label]) => {
    const s = led?.summary?.[k];
    return s?.win_rate != null && s.base_win_rate != null && s.win_rate_lift_ci95 != null
      ? [{ label, win: s.win_rate * 100, random: s.base_win_rate * 100, ci: s.win_rate_lift_ci95 * 100, trades: s.trades }] : [];
  });
  return (
    <ChartPanel
      title={`Do our Buys work? ${proven ? 'They have so far' : 'Not proven yet'}`}
      note={all?.win_rate != null && all.base_win_rate != null && all.avg_net_pct != null
        ? <>Since {longDate(led!.since)}, {(all.win_rate * 100).toFixed(1)}% of closed Buys made money, against {(all.base_win_rate * 100).toFixed(1)}% for random stocks with the same levels. The average trade {all.avg_net_pct < 0 ? 'lost' : 'made'} {Math.abs(all.avg_net_pct).toFixed(2)}% after costs. The bands show how much could be luck.</>
        : undefined}
    >
      {rows.length ? <>
        <RecordChart rows={rows} />
        <div className="mt-3 flex flex-wrap justify-between gap-2">
          <Legend items={[{ color: C.line, label: 'Our Buys' }, { color: C.muted, label: 'Random stocks' }, { color: C.soft, label: '95% range', block: true }]} />
          <Link to="/signal-report-card" className="text-sm font-semibold text-indigo-400 hover:underline">Full record</Link>
        </div>
      </> : <PanelState loading={isLoading} error={isError} empty="No closed picks to grade yet." />}
    </ChartPanel>
  );
}

export default function TodayPage({ stocks, onSelectStock, onSelectIndex }: {
  stocks: MarketData[]; onSelectStock: (symbol: string) => void; onSelectIndex: (id: string, name: string) => void;
}) {
  const marketOpen = useMarketOpen();
  const { data: indices } = trpc.getAllIndices.useQuery();
  const { data: ohlc, isLoading: ohlcLoading, isError: ohlcError } = trpc.getOHLCData.useQuery({ symbol: 'in;NSX', dur: '1Y' }, DAILY);
  const { data: pulse } = trpc.getMarketPulse.useQuery(undefined, DAILY);
  const flowsQ = trpc.getFiiDiiFlow.useQuery({ days: 30 }, DAILY);
  const rotationQ = trpc.getSectorRotationIntel.useQuery(undefined, DAILY);
  const { data: macro } = trpc.getMacroSnapshot.useQuery(undefined, DAILY);
  const picksQ = trpc.getCommandCenter.useQuery({ conviction: 'ALL', horizon: 'ALL', limit: 30 },
    { refetchInterval: marketHoursRefetchInterval(5 * 60_000), staleTime: 5 * 60_000, refetchOnWindowFocus: false });
  const { data: changed } = trpc.getWhatChanged.useQuery(undefined, DAILY);

  const picks = ((picksQ.data?.eodPicks ?? []) as any[]).filter(p => BUY.has(p.classification)).slice(0, 10);
  const symbols = picks.map(p => p.symbol as string);
  const { data: closes } = trpc.getRecentCloseSeries.useQuery({ symbols, days: 40 }, { ...DAILY, enabled: symbols.length > 0 });

  const groups: any[] = (indices as any)?.data?.indiceList ?? [];
  const quotes = useMemo(() => new Map(groups.flatMap(g => g.list ?? []).map((i: any) => [String(i.name).toUpperCase(), { value: num(i.value), change: num(i.changePer) }])), [groups]);
  const nifty = quotes.get('NIFTY 50'), vix = quotes.get('INDIA VIX');
  const usd = (macro as any[] | undefined)?.find(m => m.symbol === 'USDINR');
  const strip = [
    { label: 'Nifty 50', q: nifty, id: '9' }, { label: 'Bank Nifty', q: quotes.get('NIFTY BANK'), id: '23' },
    { label: 'Midcap 100', q: quotes.get('NIFTY MIDCAP 100'), id: '27' }, { label: 'Smallcap 100', q: quotes.get('NIFTY SMALLCAP 100') },
    { label: 'India VIX', q: vix, neutral: true }, { label: 'US dollar', q: usd ? { value: num(usd.close), change: num(usd.ret1d) } : undefined, neutral: true, prefix: '₹' },
  ];

  const changes = useMemo(() => stocks.map(s => s.changePct).filter(v => v != null && Number.isFinite(v)), [stocks]);
  const moves = useMemo(() => summariseMoves(changes), [changes]);
  const tiles = useMemo(() => stocks.flatMap(s => {
    const shares = parseVolume(s.volume);
    return shares && s.price > 0 && s.changePct != null ? [{ symbol: s.symbol, name: s.name, change: s.changePct, value: (shares * s.price) / 1e7 }] : [];
  }).sort((a, b) => b.value - a.value).slice(0, 30), [stocks]);
  const series = useMemo(() => withLatestClose(((ohlc?.data ?? []) as any[]).filter(r => r.close != null), pulse?.regimeAsOf, pulse?.regime?.close), [ohlc, pulse]);
  const flows = (flowsQ.data ?? []) as Array<{ date: string; fii_net: number | null }>;
  const flowBars = useMemo(() => flows.filter(f => f.fii_net != null).map(f => ({ date: f.date, value: f.fii_net! })).reverse(), [flows]);
  const rotation = ((rotationQ.data?.rrg ?? []) as RotationPoint[]).filter(p => p.rs_ratio != null && p.rs_momentum != null);
  const leading = rotation.filter(p => p.quadrant === 'Leading').sort((a, b) => b.rs_ratio - a.rs_ratio).map(p => p.sector.replace(/ & .*$/, ''));

  const high = series.length >= 240 ? Math.max(...series.map(r => r.close)) : null;
  const sectors = (groups.find(g => g.name === 'Sectoral Indices')?.list ?? []).flatMap((i: any) => {
    const m = /^NIFTY (.+)$/i.exec(i.name), change = num(i.changePer);
    const key = m?.[1] ?? '';
    return change != null && (key === 'IT' || SECTOR_LABEL[key]) ? [{ name: key === 'IT' ? 'IT' : SECTOR_LABEL[key], change }] : [];
  });
  const findings = marketFindings({
    moves, sectors: sectors.map((s: { name: string; change: number }) => s), flows, niftyPct: nifty?.change, vixPct: vix?.change,
    trend: pulse?.regime ? { distPct: pulse.regime.distPct, fromHighPct: high ? (pulse.regime.close / high - 1) * 100 : null } : null,
  });
  const planFor = picks[0]?.computed_at ? String(picks[0].computed_at).slice(0, 10) : null;

  return (
    <V1PageFrame>
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3 mb-5">
        <div>
          <h1 className="v1-title-page">{marketHeadline(nifty?.change, moves)}</h1>
          <p className="mt-1.5 text-[15px] text-slate-400">
            {sessionLine(marketOpen, isNseMarketOpen(), pulse?.regimeAsOf)}
          </p>
        </div>
        <Link to="/dashboard?view=full" className="text-sm font-semibold text-indigo-400 hover:underline min-h-10 inline-flex items-center">Full dashboard</Link>
      </div>

      <div className="space-y-4">
        <section aria-label="Main indices" className="v1-card px-5 md:px-6 py-4 grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-x-6 gap-y-4">
          {strip.map(({ label, q, id, neutral, prefix }) => {
            const body = <>
              <span className="block text-[13px] text-slate-400">{label}</span>
              <span className="block text-xl font-semibold text-ink">{q?.value != null ? `${prefix ?? ''}${inr(q.value)}` : '—'}</span>
              <span className="block text-sm"><Change v={q?.change} neutral={neutral} /></span>
            </>;
            return id ? <button key={label} type="button" onClick={() => onSelectIndex(id, label)} className="text-left rounded-md hover:bg-indigo-950 -m-1 p-1">{body}</button> : <div key={label}>{body}</div>;
          })}
        </section>

        <div className="grid gap-4 lg:grid-cols-[minmax(0,1.75fr)_minmax(0,1fr)]">
          <ChartPanel title="Nifty 50" legend={<Legend items={[{ color: C.line, label: 'Close' }, { color: C.average, label: '50-day average' }, { color: C.muted, label: '200-day average' }]} />}>
            {series.length > 1 ? <IndexChart rows={series} name="Nifty 50" /> : <PanelState loading={ohlcLoading} error={ohlcError} empty="No index history yet." height={360} />}
          </ChartPanel>
          <section className="v1-card p-5 md:p-6 min-w-0">
            <h2 className="v1-title-section mb-1">What the data says</h2>
            {findings.length ? findings.map(f => (
              <div key={f.title} className="py-3.5 border-t border-slate-800 first-of-type:border-t-0">
                <h3 className="text-[15px] font-bold text-ink">{f.title}</h3>
                <p className="text-[15px] text-slate-400 mt-0.5">{f.text}</p>
              </div>
            )) : <PanelState loading empty="" height={300} />}
          </section>
        </div>

        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          <ChartPanel title="How far stocks moved" note={changes.length ? `${changes.length.toLocaleString('en-IN')} stocks by size of move` : undefined}>
            {changes.length ? <MoveHistogram changes={changes} /> : <PanelState loading empty="" height={260} />}
          </ChartPanel>
          <ChartPanel title="Foreign funds, net" note="₹ crore bought or sold each session">
            {flowBars.length > 1 ? <FlowBars rows={flowBars} who="Foreign funds" /> : <PanelState loading={flowsQ.isLoading} error={flowsQ.isError} empty="No flow figures yet." height={260} />}
          </ChartPanel>
          <ChartPanel className="md:col-span-2 xl:col-span-1" title={leading.length === 0 ? 'No sector is leading' : leading.length === 1 ? `${leading[0]} leads` : `${leading[0]} and ${leading[1].replace(/^(?!IT)./, c => c.toLowerCase())} lead`} note={rotation.length ? `${rotation.length} sectors against the market` : undefined}>
            {rotation.length ? <RotationMap points={rotation} /> : <PanelState loading={rotationQ.isLoading} error={rotationQ.isError} empty="No sector readings yet." height={260} />}
          </ChartPanel>
        </div>

        <ChartPanel
          title={planFor ? `Top-ranked Buys for ${longDate(planFor, true)}` : 'Top-ranked Buys'}
          note={<>{changed?.previous ? `${changed.counts.latestBuys} stocks are rated Buy, ${changed.counts.latestBuys < changed.counts.previousBuys ? 'down from' : changed.counts.latestBuys > changed.counts.previousBuys ? 'up from' : 'the same as'} ${changed.counts.previousBuys}. ` : ''}The order is an unproven ranking, not a forecast.</>}
          action={<Link to="/alpha" className="self-center text-[15px] font-semibold text-indigo-400 hover:underline">See the ranking</Link>}
        >
          {picks.length ? <PicksTable picks={picks} closes={closes} onSelectStock={onSelectStock} />
            : <PanelState loading={picksQ.isLoading} error={picksQ.isError} empty="No stock is rated Buy in the latest ranking." height={400} />}
        </ChartPanel>

        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.35fr)]">
          <RecordPanel />
          <ChartPanel title="Where the money traded" note="The 30 most traded stocks. Size is value traded, colour is the day’s move.">
            {tiles.length ? <MoneyMap tiles={tiles} onSelect={onSelectStock} height={360} /> : <PanelState loading empty="" height={360} />}
          </ChartPanel>
        </div>
      </div>
    </V1PageFrame>
  );
}
