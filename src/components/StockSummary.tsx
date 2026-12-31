import { useMemo } from 'react';
import { trpc } from '../lib/trpc';
import { breakEvenWinRate, stockFindings, type Finding } from '../lib/findings';
import type { PlanLedger } from '../lib/callState';
import { debtToEquityRatio } from '../lib/format';
import { dividendText } from '../lib/keyMetrics';
import { C, ChartPanel, Legend, PanelState, istDate, signedPct } from './charts/kit';
import { inr } from './charts/market';
import { LabelledLines, OddsBar, PartsBar, PlanCandles, RangeBar, ScoreHistory, type Bar } from './charts/stock';
import { plainRating } from '../lib/shortlist';

const DAILY = { staleTime: 30 * 60_000, refetchOnWindowFocus: false } as const;
const LENGTH: Record<string, string> = { SWING: 'about a week', POSITIONAL: 'up to three weeks' };
const n = (v: unknown): number | null => { const x = typeof v === 'string' && v.trim() ? Number(v) : typeof v === 'number' ? v : NaN; return Number.isFinite(x) ? x : null; };
const day = (d: unknown) => new Date(String(d)).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'long' });

function Reasons({ title, items, good, empty }: { title: string; items: Finding[]; good: boolean; empty: string }) {
  return (
    <section className="v1-card p-5 md:p-6 min-w-0">
      <h2 className="v1-title-section mb-1">{title}</h2>
      {items.length === 0 && <p className="text-[15px] text-slate-400 py-2">{empty}</p>}
      {items.map(f => (
        <div key={f.title} className="grid grid-cols-[24px_1fr] py-3 border-t border-slate-800 first-of-type:border-t-0">
          <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true" className="mt-1.5"><path d={good ? 'M7 1v12M1 7h12' : 'M1 7h12'} stroke={good ? C.up : C.down} strokeWidth="2.5" /></svg>
          <div><h3 className="text-[15px] font-bold text-ink">{f.title}</h3><p className="text-[15px] text-slate-400">{f.text}</p></div>
        </div>
      ))}
    </section>
  );
}

export function StockSummary({ symbol, name }: { symbol: string; name: string }) {
  const { data: quote } = trpc.getLiveStockQuote.useQuery({ symbol }, { retry: false });
  const ohlcQ = trpc.getOHLCData.useQuery({ symbol, dur: '1Y' }, DAILY);
  const { data: tech } = trpc.getTechnicalPredictions.useQuery({ symbol }) as { data: any };
  const { data: unified, isLoading: rankLoading } = trpc.getUnifiedScoreForSymbol.useQuery({ symbol }) as { data: any; isLoading: boolean };
  const { data: fund } = trpc.getStockFundamentals.useQuery({ symbol }) as { data: any };
  const holdQ = trpc.getShareholding.useQuery({ symbol }, DAILY) as { data: any; isLoading: boolean; isError: boolean };
  const brokersQ = trpc.getMcConsensus.useQuery({ symbol }, DAILY) as { data: any; isLoading: boolean; isError: boolean };
  const { data: screeners } = trpc.getStockScreeners.useQuery({ stockId: symbol }, { staleTime: 15 * 60_000 }) as { data: any[] | undefined };
  const timelineQ = trpc.getPlanTimeline.useQuery({ symbol }, DAILY);
  const { data: edge } = trpc.getEdgeStatus.useQuery(undefined, DAILY);

  const price = n(quote?.price) ?? n(tech?.cmp);
  const latest = timelineQ.data?.lastBar;
  const bars = useMemo(() => {
    const rows = ((ohlcQ.data?.data ?? []) as any[]).filter(b => [b.open, b.high, b.low, b.close].every(v => n(v) != null)) as Bar[];
    // The chart feed can end a session behind our stored bars. The stored bar has no open, so take it from the quote of the same session.
    const last = rows.at(-1);
    if (!last || !latest || !quote?.open || latest.close == null || latest.high == null || latest.low == null || latest.close !== quote.price) return rows;
    return istDate(last.time).toISOString().slice(0, 10) < latest.date
      ? [...rows, { time: Date.parse(`${latest.date}T04:00:00Z`) / 1000, open: quote.open, high: latest.high, low: latest.low, close: latest.close }] : rows;
  }, [ohlcQ.data, latest, quote]);

  const isBuy = /Buy/.test(unified?.classification ?? '');
  const [stop, target, target2, low, high] = ['stop_loss', 'target_1', 'target_2', 'entry_zone_low', 'entry_zone_high'].map(k => n(unified?.[k]));
  // Cash shares cannot be sold short overnight, so only a Buy has a plan to follow.
  const sameDay = isBuy && unified?.timeframe === 'INTRADAY';
  const plan = isBuy && !sameDay && stop != null && target != null ? { stop, target, entryLow: low, entryHigh: high } : null;
  const current = timelineQ.data?.plans?.[0] as any;
  const ended = plan && current?.firstTouch?.result === 'SL' ? `The price reached the stop on ${day(current.firstTouch.date)}, so this plan is over.`
    : plan && current?.firstTouch?.result === 'T1' ? `The price reached the first target on ${day(current.firstTouch.date)}, so this plan is over.`
    : plan && current?.firstTouch?.result === 'EXPIRED' ? 'This plan has passed its end date.' : null;

  const ledger = edge?.planLedger as PlanLedger | null | undefined;
  const past = ledger?.summary?.[unified?.timeframe ?? ''];
  const needed = plan ? breakEvenWinRate(price, plan.stop, plan.target, ledger?.cost_round_trip_pct ?? 0.5) : null;

  const quarters = (k: string) => ((holdQ.data?.[k] ?? []) as any[]).map(q => ({ label: q.dateStr as string, v: n(q.percentage) })).filter((q): q is { label: string; v: number } => q.v != null).reverse();
  const foreign = quarters('fiiQuarterly');
  const owners = [
    { name: 'Promoters', color: C.ink, q: quarters('promotersQuarterly') }, { name: 'Foreign', color: C.line, q: foreign },
    { name: 'Domestic', color: C.average, q: quarters('diiQuarterly') }, { name: 'Public', color: C.muted, q: quarters('othersQuarterly') },
  ].filter(o => o.q.length >= 2 && o.q.length === foreign.length);

  const graph = (brokersQ.data?.graphData ?? []) as Array<{ name: string; data: number[] }>;
  const count = (k: string) => n(graph.find(g => g.name === k)?.data?.at(-1)) ?? 0;
  const brokers = [{ name: 'Buy', color: 'var(--color-emerald-500)' }, { name: 'Outperform', color: 'var(--color-emerald-900)', dark: true }, { name: 'Hold', color: 'var(--color-slate-700)', dark: true }, { name: 'Underperform', color: 'var(--color-rose-900)', dark: true }, { name: 'Sell', color: 'var(--color-rose-500)' }]
    .map(p => ({ ...p, value: count(p.name) }));
  const brokerTotal = brokers.reduce((s, b) => s + b.value, 0);

  const says = (k: string) => screeners?.filter(s => s.sentiment === k).length;
  const { forIt, against, verdict } = stockFindings({
    price, sma50: n(tech?.sma50), sma200: n(tech?.sma200), rsi: n(tech?.rsi), yearPct: n(fund?.fifty_two_week_change_pct),
    rating: unified?.classification, score: n(unified?.unified_score), bullish: says('bullish'), bearish: says('bearish'),
    foreign: foreign.map(q => q.v), promoterPledgePct: quarters('pledgeQuarterly').at(-1)?.v,
    pe: n(fund?.trailing_pe), forwardPe: n(fund?.forward_pe), earningsGrowth: n(fund?.earnings_growth),
    brokers: brokerTotal ? { positive: count('Buy') + count('Outperform'), negative: count('Underperform') + count('Sell'), total: brokerTotal } : null,
    sectorRet21d: n(tech?.sector_ret_21d), daysToResults: n(unified?.days_to_next_results), debtRatio: debtToEquityRatio(fund?.debt_to_equity), interestCover: n(unified?.interest_coverage),
  });

  const history = ((timelineQ.data?.plans ?? []) as any[]).filter(p => n(p.unified_score) != null).map(p => ({ date: String(p.computed_at).slice(0, 10), score: n(p.unified_score)!, rating: plainRating(p.classification) ?? 'Not rated' })).reverse();
  const yearLow = n(quote?.low52w) ?? n(fund?.fifty_two_week_low), yearHigh = n(quote?.high52w) ?? n(fund?.fifty_two_week_high);
  const f1 = (v: unknown, d = 1, after = '') => (n(v) != null ? `${n(v)!.toFixed(d)}${after}` : '—');
  const keys: Array<[string, string]> = [
    ['P/E, trailing', f1(fund?.trailing_pe)], ['P/E, next year', f1(fund?.forward_pe)], ['Price to book', f1(fund?.price_to_book, 2)],
    ['Return on equity', n(fund?.return_on_equity) != null ? `${(n(fund.return_on_equity)! * 100).toFixed(1)}%` : '—'],
    ['Earnings growth', n(fund?.earnings_growth) != null ? signedPct(n(fund.earnings_growth)! * 100, 1) : '—'], ['Dividend yield', dividendText(fund) ?? '—'],
    ['Market value', n(fund?.market_cap) != null ? `₹${Math.round(n(fund.market_cap)! / 1e7).toLocaleString('en-IN')} cr` : '—'], ['Delivered volume', f1(tech?.delivery_pct, 1, '%')],
  ];
  const levels: Array<[string, string, string]> = plan ? [
    ['Entry zone', low != null && high != null ? `${inr(low)} to ${inr(high)}` : '—', ''],
    ...([['Stop', plan.stop], ['First target', plan.target], ['Second target', target2]] as const).filter(r => r[1] != null).map(([l, v]): [string, string, string] => [l, inr(v!), price ? signedPct((v! / price - 1) * 100, 1) : '']),
  ] : [];

  return (
    <div className="space-y-4">
      <section className="rounded-[10px] bg-indigo-900/70 px-5 md:px-6 py-5">
        {rankLoading ? <PanelState loading empty="" height={56} /> : <>
          <h2 className="v1-title-section">{verdict.title}</h2><p className="mt-1 text-[15px] text-ink max-w-[88ch]">{verdict.text}</p>
        </>}
      </section>

      <div className="grid gap-4 lg:grid-cols-[minmax(0,1.9fr)_minmax(0,1fr)]">
        <ChartPanel title={plan ? 'Price and plan' : 'Price'} legend={<Legend items={[{ color: C.average, label: '50-day average' }, { color: C.muted, label: '200-day average' }, ...(plan ? [{ color: C.soft, label: 'Entry zone', block: true }] : [])]} />}>
          {bars.length > 1 ? <PlanCandles bars={bars} plan={plan} name={name} /> : <PanelState loading={ohlcQ.isLoading} error={ohlcQ.isError} empty={`We hold no daily prices for ${symbol}.`} height={460} />}
        </ChartPanel>
        <ChartPanel title="The plan" note={!plan ? undefined : current?.valid_until ? `Hold for ${LENGTH[unified?.timeframe] ?? 'a limited time'}, until ${day(current.valid_until)}.` : undefined}>
          {rankLoading ? <PanelState loading empty="" height={240} /> : !plan ? (
            <p className="text-[15px] text-slate-400">{sameDay ? 'There is no plan to follow. This is a same-day call, and we stopped showing those because they lost more than random stocks.' : unified?.classification ? `There is no plan, because the stock is rated ${plainRating(unified.classification)}. Only a Buy comes with an entry, a stop and a target.` : 'There is no plan, because the stock is not in our latest ranking.'}</p>
          ) : <>
            {ended && <p role="status" className="mb-4 rounded-lg bg-amber-950 text-amber-300 px-3.5 py-2.5 text-sm font-medium">{ended}</p>}
            <table className="w-full text-[15px]"><tbody>
              {levels.map(([l, v, d]) => <tr key={l} className="border-t border-slate-800"><th scope="row" className="py-2.5 text-left font-normal text-slate-400">{l}</th><td className="py-2.5 text-right font-bold text-ink">{v}</td><td className="py-2.5 pl-3 text-right w-16">{d}</td></tr>)}
            </tbody></table>
            {needed != null && past?.win_rate != null && <>
              <h3 className="text-[15px] font-bold text-ink mt-6 mb-3">Is the reward worth the risk?</h3>
              <OddsBar won={past.win_rate * 100} needed={needed * 100} />
              <p className="mt-2 text-sm text-slate-400">
                Our plans of this length have won {past.win_rate < needed ? 'less often than' : 'at least as often as'} this one needs, after {(ledger?.cost_round_trip_pct ?? 0.5)}% costs. That is {past.trades.toLocaleString('en-IN')} trades{past.low_data ? ', too few independent dates to rely on' : ''}.
              </p>
            </>}
          </>}
        </ChartPanel>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Reasons title="Reasons to buy" items={forIt} good empty="Nothing in our data leans in its favour." />
        <Reasons title="Reasons to wait" items={against} good={false} empty="Nothing in our data leans against it." />
      </div>
      <p className="text-sm text-slate-400 px-1">These describe the data as it stands. None of them has been shown to predict the next move.</p>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        <ChartPanel title="Who owns it" note="Share of the company, by quarter">
          {owners.length ? <LabelledLines what="Shareholding by quarter" labels={foreign.map(q => q.label)} series={owners.map(o => ({ name: o.name, color: o.color, values: o.q.map(q => q.v) }))} />
            : <PanelState loading={holdQ.isLoading} error={holdQ.isError} empty="No shareholding figures for this stock." height={240} />}
        </ChartPanel>
        <ChartPanel title={history.length > 1 ? `Our score, last ${history.length} rankings` : 'Our score'} note="Filled dots were rated Buy">
          {history.length > 1 ? <ScoreHistory points={history} /> : <PanelState loading={timelineQ.isLoading} error={timelineQ.isError} empty="Not enough rankings to draw yet." height={240} />}
        </ChartPanel>
        <ChartPanel className="md:col-span-2 xl:col-span-1" title="Broker ratings" note={brokerTotal ? `${brokerTotal} brokers, ${brokersQ.data?.categories?.at(-1) ?? 'latest month'}` : undefined}>
          {brokerTotal ? <PartsBar parts={brokers} /> : <PanelState loading={brokersQ.isLoading} error={brokersQ.isError} empty="No broker covers this stock in our data." height={70} />}
          {price != null && yearLow != null && yearHigh != null && yearHigh > yearLow && <><h3 className="text-[15px] font-bold text-ink mt-7 mb-2.5">One-year range</h3><RangeBar low={yearLow} high={yearHigh} value={price} /></>}
        </ChartPanel>
      </div>

      <section className="v1-card p-5 md:p-6">
        <h2 className="v1-title-section mb-4">Key numbers</h2>
        <dl className="grid grid-cols-2 sm:grid-cols-4 xl:grid-cols-8 gap-x-6 gap-y-4">
          {keys.map(([k, v]) => <div key={k}><dt className="text-[13px] text-slate-400">{k}</dt><dd className="text-lg font-semibold text-ink">{v}</dd></div>)}
        </dl>
      </section>
    </div>
  );
}
