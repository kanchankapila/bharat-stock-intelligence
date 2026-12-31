import React from 'react';
import { Link } from 'react-router-dom';
import { trpc } from '../../lib/trpc';
import { cn } from '../../lib/utils';
import { SHORTLIST_NAME, rankLabel, recordLine } from '../../lib/shortlist';
import { marketHoursRefetchInterval } from '../../lib/timeFormat';
import type { Shortlist, ShortlistPlace } from '../../server/shortlist';
import { ChartPanel, PanelState, signedPct } from '../charts/kit';
import { PlanBar, Sparkline, inr } from '../charts/market';
import { riseCaution } from './tradeFactLines';

const HORIZON: Record<string, string> = { SWING: 'Days', POSITIONAL: 'Weeks' };
const longDate = (d: string) =>
  new Date(`${d.slice(0, 10)}T00:00:00Z`).toLocaleDateString('en-IN', { timeZone: 'UTC', weekday: 'long', day: 'numeric', month: 'long' });

/** The one query behind every place the list is shown, so the pages share a cache entry. */
export const useShortlist = () => trpc.getShortlist.useQuery(undefined,
  { refetchInterval: marketHoursRefetchInterval(5 * 60_000), staleTime: 5 * 60_000, refetchOnWindowFocus: false });

const Move: React.FC<{ v: number | null }> = ({ v }) => v == null ? <span className="text-slate-500" title="No data">—</span>
  : <span className={cn('font-semibold', v > 0 ? 'text-emerald-400' : v < 0 ? 'text-rose-400' : 'text-slate-400')}>{signedPct(v)}</span>;

/** The first screener names or the written reason; the stored text is sometimes a JSON list. */
function reasonText(value: string | null): string | null {
  if (!value?.trim().startsWith('[')) return value;
  try {
    return (JSON.parse(value) as Array<{ name?: string; sentiment?: string }>).filter(r => r?.name).slice(0, 3)
      .map(r => `${r.name}${r.sentiment ? ` (${r.sentiment})` : ''}`).join(' · ') || null;
  } catch {
    return null;
  }
}

function PlacesTable({ groups, closes, detailed, onSelectStock }: {
  groups: Array<{ title: string; places: ShortlistPlace[] }>; closes: Record<string, number[]> | undefined; detailed?: boolean; onSelectStock?: (s: string) => void;
}) {
  const away = (level: number, price: number | null) => (price ? (level / price - 1) * 100 : null);
  const all = groups.flatMap(g => g.places);
  const min = Math.min(-1, ...all.map(p => away(p.stop, p.livePrice) ?? 0)), max = Math.max(1, ...all.map(p => away(p.target, p.livePrice) ?? 0));
  return (
    <div className="overflow-x-auto -mx-5 px-5 md:mx-0 md:px-0">
      <table className="w-full text-[15px] [&_th]:text-[13px] [&_th]:font-medium [&_th]:text-slate-400 [&_th]:pb-2.5 [&_th]:pr-3 [&_th]:whitespace-nowrap [&_td]:py-2.5 [&_td]:pr-3 [&_td]:border-t [&_td]:border-slate-800">
        <thead><tr>
          <th className="text-left">Stock</th><th className="text-left hidden lg:table-cell">40 days</th><th className="text-right">Price</th><th className="text-right">Today</th>
          <th className="text-right" title="From the opening price on the day it joined, before costs">Since joined</th>
          <th className="text-left pl-4 w-[20%] hidden xl:table-cell">Stop, price and target</th><th className="text-right hidden sm:table-cell">Stop</th><th className="text-right hidden sm:table-cell">Target</th>
          <th className="text-left pl-3 hidden md:table-cell">Session</th><th className="text-right !pr-0">Rank</th>
        </tr></thead>
        {groups.filter(g => g.places.length).map(g => (
          <tbody key={g.title}>
            <tr><th scope="colgroup" colSpan={10} className="text-left pt-4 !text-ink !font-bold">{g.title}</th></tr>
            {g.places.map(p => {
              const stop = away(p.stop, p.livePrice), target = away(p.target, p.livePrice);
              const rise = riseCaution(p.tradeFacts?.rise), reason = detailed ? reasonText(p.reason) : null;
              return (
                <tr key={p.symbol} className="hover:bg-indigo-950/60 align-top">
                  <td>
                    <button type="button" onClick={() => onSelectStock?.(p.symbol)} className="text-left block"><span className="block font-bold text-ink hover:text-indigo-400 hover:underline">{p.symbol}</span><span className="block text-[13px] text-slate-400">{p.sector}</span></button>
                    {p.notes.map(n => <span key={n} className="block max-w-[26rem] text-[13px] text-rose-400">{n}</span>)}
                    {rise && <span className="block max-w-[26rem] text-[13px] text-amber-300">{rise}</span>}
                    {p.planEvents.length > 0 && <span className="block max-w-[26rem] text-[13px] text-amber-300">Before the plan ends: {p.planEvents.join(' · ')}</span>}
                    {detailed && p.entryLow != null && p.entryHigh != null && <span className="block text-[13px] text-slate-400">Entry between ₹{inr(p.entryLow)} and ₹{inr(p.entryHigh)}</span>}
                    {reason && <span className="block max-w-[32rem] text-[13px] text-slate-400">{reason}</span>}
                  </td>
                  <td className="hidden lg:table-cell"><Sparkline values={closes?.[p.symbol]} label={`${p.symbol}: last 40 closes`} /></td>
                  <td className="text-right">{p.livePrice != null ? inr(p.livePrice) : '—'}</td>
                  <td className="text-right"><Move v={p.changePct} /></td>
                  <td className="text-right">{p.isNew && p.sinceJoinedPct == null ? <span className="text-[13px] text-slate-400">New</span> : <Move v={p.sinceJoinedPct} />}</td>
                  <td className="pl-4 hidden xl:table-cell">{stop != null && target != null && stop < 0 && target > 0 ? <PlanBar symbol={p.symbol} stopPct={stop} targetPct={target} min={min} max={max} />
                    : <span className="text-[13px] text-slate-400">{stop == null ? 'No price' : stop >= 0 ? 'At or below its stop' : 'At or past its target'}</span>}</td>
                  <td className="text-right hidden sm:table-cell whitespace-nowrap">{inr(p.stop)}{stop != null && <span className="block text-[13px] text-slate-400">{signedPct(stop, 1)}</span>}</td>
                  <td className="text-right hidden sm:table-cell whitespace-nowrap">{inr(p.target)}{target != null && <span className="block text-[13px] text-slate-400">{signedPct(target, 1)}</span>}</td>
                  <td className="pl-3 hidden md:table-cell whitespace-nowrap">{p.day} of {p.days}<span className="block text-[13px] text-slate-400">{HORIZON[p.timeframe] ?? p.timeframe}</span></td>
                  <td className="text-right !pr-0 whitespace-nowrap">{rankLabel(p.rank, p.of)}</td>
                </tr>
              );
            })}
          </tbody>
        ))}
      </table>
    </div>
  );
}

/** The Shortlist as every page shows it (AF-20261231-03). `detailed` adds the entry range and the reason each stock ranked. */
export function ShortlistPanel({ onSelectStock, detailed, action }: { onSelectStock?: (symbol: string) => void; detailed?: boolean; action?: React.ReactNode }) {
  const { data, isLoading, isError } = useShortlist();
  const list = data as (Shortlist & { sameDay: any[] }) | undefined;
  const places = list?.places ?? [], sameDay = list?.sameDay ?? [];
  const symbols = places.map(p => p.symbol);
  const { data: closes } = trpc.getRecentCloseSeries.useQuery({ symbols, days: 40 }, { staleTime: 30 * 60_000, refetchOnWindowFocus: false, enabled: symbols.length > 0 });
  return (
    <ChartPanel
      title={list?.session ? `${SHORTLIST_NAME}, for ${longDate(list.session)}` : SHORTLIST_NAME}
      note={<>At most 10 stocks, the same here, on the home page, Alpha, Best Picks and Telegram. Each stays until its stop, its target or its last session. It is a place to start looking, not a forecast. {list && recordLine(list.record)}</>}
      action={action}
    >
      {list && !list.upToDate && (
        <p role="status" className="mb-3 text-[15px] text-amber-300">
          {list.session ? `This list was not updated for ${list.rankedFor ? longDate(list.rankedFor) : 'the latest ranking'}. It is the one made for ${longDate(list.session)}.` : 'The list has not been made yet. It is made each evening after the ranking.'}
        </p>
      )}
      {places.length ? (
        <PlacesTable closes={closes as Record<string, number[]> | undefined} detailed={detailed} onSelectStock={onSelectStock}
          groups={[{ title: 'New today', places: places.filter(p => p.isNew) }, { title: 'Still running', places: places.filter(p => !p.isNew) }]} />
      ) : !list || list.session ? <PanelState loading={isLoading} error={isError} empty="No stock is on the list." height={160} /> : null}

      {sameDay.length > 0 && (
        <section className="mt-6" aria-label="Same-day calls">
          <h3 className="text-[15px] font-bold text-ink">Today only: same-day calls</h3>
          <p className="text-[13px] text-slate-400">Not part of the list. They end at the close, and their prices are from the previous close.</p>
          <ul className="mt-2">
            {sameDay.map((p: any) => (
              <li key={p.symbol} className="py-2 border-t border-slate-800 text-[15px]">
                <button type="button" onClick={() => onSelectStock?.(p.symbol)} className="font-bold text-ink hover:text-indigo-400 hover:underline">{p.symbol}</button>
                <span className="text-slate-400"> · {rankLabel(p.rank, p.of)}{p.entry != null && ` · entry ₹${inr(p.entry)}`}{p.stopLoss != null && ` · stop ₹${inr(p.stopLoss)}`}{p.target != null && ` · target ₹${inr(p.target)}`}</span>
                {p.executionWarning && <span className="block text-[13px] text-rose-400">{p.executionWarning}</span>}
              </li>
            ))}
          </ul>
        </section>
      )}
      <Link to="/signal-report-card" className="mt-4 inline-block text-sm font-semibold text-indigo-400 hover:underline">How our lists have done</Link>
    </ChartPanel>
  );
}
