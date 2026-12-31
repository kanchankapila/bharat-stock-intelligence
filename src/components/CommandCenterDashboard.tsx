import { useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { trpc } from '../lib/trpc';
import { formatISTWithLocal, marketHoursRefetchInterval } from '../lib/timeFormat';
import { EdgeCallBanner, WhatChangedCard, MarketPulseStrip } from './AlphaHonesty';
import { StockTagRow, type TaggableStock } from './StockTagRow';
import { V1PageFrame } from './v1/V1PageFrame';
import { TermText } from './TermText';
import { FreshnessChip, Meter, Panel, ProvenanceTag, Seg, StatTile, TierMeter, Value } from './v1/DataParts';
import { livePriceFreshness, rankerFreshness } from './v1/freshness';
import { ShortlistPanel } from './v1/ShortlistPanel';
import { TradeFacts } from './v1/TradeFacts';
import { plainRating } from '../lib/shortlist';

type ConvictionFilter = 'ALL' | 'S_ELITE' | 'A_HIGH' | 'B_MEDIUM' | 'C_LOW' | 'D_MARGINAL';
type HorizonFilter    = 'ALL' | 'intraday' | 'swing' | 'long_term';

const TIER_LABEL: Record<string, string> = { S_ELITE: 'S', A_HIGH: 'A', B_MEDIUM: 'B', C_LOW: 'C', D_MARGINAL: 'D' };
const CONVICTIONS: { val: ConvictionFilter; label: string }[] =
  [{ val: 'ALL', label: 'All' }, ...(['S_ELITE', 'A_HIGH', 'B_MEDIUM', 'C_LOW', 'D_MARGINAL'] as const).map(c => ({ val: c, label: TIER_LABEL[c] }))];
const HORIZONS: { val: HorizonFilter; label: string }[] = [
  { val: 'ALL', label: 'All' }, { val: 'intraday', label: 'Intraday' }, { val: 'swing', label: 'Swing' }, { val: 'long_term', label: 'Long term' },
];

const dirClass = (d: string) => d === 'up' ? 'v1-text-bullish font-semibold' : d === 'down' ? 'v1-text-bearish font-semibold' : 'text-slate-400';

const direction = (c: string | null | undefined) =>
  c === 'Buy' || c === 'Strong Buy' ? 'up' : c === 'Sell' || c === 'Strong Sell' ? 'down' : 'flat';

function pickExplanation(pick: any): { label: string; text: string } | null {
  if (pick.trade_reasoning) return { label: 'Trade reasoning', text: pick.trade_reasoning };
  if (!pick.screener_names_json) return null;
  try {
    const parsed = JSON.parse(pick.screener_names_json);
    const names = Array.isArray(parsed?.bull_screeners) ? parsed.bull_screeners : Array.isArray(parsed) ? parsed : [];
    const clean = names.filter((name: unknown): name is string => typeof name === 'string' && name.trim().length > 0);
    return clean.length > 0 ? { label: 'Scanner matches (direction unverified)', text: clean.slice(0, 6).join(' · ') } : null;
  } catch {
    return null;
  }
}

export function PickDetail({ pick, flags, onOpen, pricesStale, costPct }: {
  pick: any; flags?: TaggableStock; onOpen: (sym: string) => void; pricesStale: boolean; costPct?: number | null;
}) {
  const explanation = pickExplanation(pick);
  const dir = direction(pick.classification);
  return (
    <Panel
      title={pick.symbol}
      tone={dir === 'up' ? 'up' : dir === 'down' ? 'down' : 'neutral'}
      status={<span className={dirClass(dir)}>{plainRating(pick.classification) ?? 'Unrated'}</span>}
      footer={<span className="font-data text-[12px] text-slate-500">unified_recommendations · ranker {String(pick.computed_at ?? '').slice(0, 10) || 'date not reported'}</span>}
    >
      <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <div className="flex flex-wrap items-center gap-2">
          <TierMeter tier={pick.conviction_level} />
          <span className="text-[12.5px] text-slate-500">{pick.sector ?? 'sector not reported'}</span>
          {pick.timeframe && <span className="px-1.5 py-0.5 rounded border border-slate-600/40 text-[12px] text-slate-300" title="Heuristic horizon label, not a model output">{pick.timeframe}</span>}
        </div>
        {flags && <StockTagRow p={{ days_to_next_results: flags.days_to_next_results, eps_surprise_q1: flags.eps_surprise_q1, eps_beat_streak: flags.eps_beat_streak }} />}
        <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-[13px] [&_dt]:text-slate-500 [&_dd]:m-0 [&_dd]:text-right">
          <dt>LTP</dt><dd><Value value={pick.livePrice} kind="price" stale={pricesStale} /></dd>
          <dt>Change</dt><dd><Value value={pick.changePercent} stale={pricesStale} arrow /></dd>
          <dt>Entry zone</dt><dd className="font-data">{pick.entry_zone_low != null && pick.entry_zone_high != null
            ? <><Value value={pick.entry_zone_low} kind="price" />–<Value value={pick.entry_zone_high} kind="price" /></> : '—'}</dd>
          <dt>Stop</dt><dd><Value value={pick.stop_loss} kind="price" /></dd>
          <dt>Target 1 / 2</dt><dd><Value value={pick.target_1} kind="price" /> / <Value value={pick.target_2} kind="price" /></dd>
          <dt><TermText>R:R</TermText></dt><dd>{pick.risk_reward != null ? <>1:<Value value={pick.risk_reward} kind="num" /></> : <Value value={null} />}</dd>
          <dt title="Live price against the entry-zone low, gross of costs">vs entry low (gross)</dt><dd><Value value={pick.realizedReturnPct} /></dd>
          <dt>Plan</dt><dd className="text-[12.5px]">{pick.planStatus === 'EXPIRED' ? <span className="v1-text-bearish">expired: stop and target no longer apply</span>
            : pick.valid_until ? `valid till ${formatISTWithLocal(pick.valid_until)}` : 'validity not reported'}</dd>
        </dl>
        <TradeFacts pick={pick} costPct={costPct} />
        <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
          <span className="font-display text-[11px] font-bold text-slate-500 sentence">
            Unified score <Value value={pick.unified_score} kind="num" digits={0} /> · rank 0-100
            {pick.engine_coverage_count != null && <span title="Active weighted engines that had data for this stock"> · {pick.engine_coverage_count} engines</span>}
          </span>
          <Meter label="Screener" value={pick.screener_stock_score} />
          <Meter label="ML" value={pick.ml_score} />
          <Meter label="Confluence" value={pick.confluence_score} />
          <Meter label="Technical" value={pick.technical_score} />
          <Meter label="DL" value={pick.dl_score} />
        </div>
        {explanation && (
          <div>
            <div className="font-display text-[11px] font-bold text-slate-500 sentence">{explanation.label}</div>
            <p className="text-[12.5px] leading-relaxed text-slate-400">{explanation.text}</p>
          </div>
        )}
        <button type="button" className="v1-btn-primary w-full" onClick={() => onOpen(pick.symbol)}>Open in trade cockpit</button>
      </div>
    </Panel>
  );
}

export function CommandCenterDashboard({ onSelectStock }: { onSelectStock: (sym: string) => void }) {
  const [conviction, setConviction] = useState<ConvictionFilter>('ALL');
  const [horizon, setHorizon] = useState<HorizonFilter>('ALL');
  const [selected, setSelected] = useState<string | null>(null);

  const { data, isLoading, isError, refetch, isRefetching } =
    trpc.getCommandCenter.useQuery(
      { conviction, horizon, limit: 30 },
      // The ranking is nightly; only the live-price overlay moves, and only in session.
      { refetchInterval: marketHoursRefetchInterval(5 * 60_000), staleTime: 5 * 60_000, refetchOnWindowFocus: false },
    );
  const picks: any[] = data?.eodPicks ?? [];
  const symbols = picks.map(p => p.symbol as string);
  const { data: earnings } = trpc.getEarningsFlags.useQuery(
    { symbols }, { enabled: symbols.length > 0, staleTime: 30 * 60_000, refetchOnWindowFocus: false });
  const flagsBySymbol = new Map<string, TaggableStock>((earnings?.rows ?? []).map((r: any) => [r.symbol, r]));

  const { mutate: triggerRanker, isPending: isRunning } =
    trpc.runUnifiedRanker.useMutation({ onSuccess: () => refetch() });

  const now = new Date();
  const ranker = rankerFreshness(data?.lastComputedAt, now);
  const livePricesAsOf = data?.livePricesAsOf;
  const liveState = livePriceFreshness(livePricesAsOf, data?.marketOpen, now);
  const pricesStale = liveState === 'stale' || liveState === 'error';
  const regime = data?.regime;
  const current = picks.find(p => p.symbol === selected) ?? picks[0];

  return (
    <V1PageFrame title="Alpha" description="The stocks to look into, and the full ranking they come from." contentClassName="space-y-4" actions={<>
        <FreshnessChip state={ranker.state} title="Nightly ranking, judged by weekday sessions missed (holidays not excluded)">
          Ranker {data?.lastComputedAt ? String(data.lastComputedAt).slice(0, 10) : 'none'}
          {ranker.behind ? ` · ${ranker.behind} session${ranker.behind > 1 ? 's' : ''} behind` : ''}
        </FreshnessChip>
        <FreshnessChip state={liveState} title="Live price overlay from the server's quote cache">
          Prices {liveState === 'unknown' ? 'time not reported' : data?.marketOpen === false ? 'market closed' : liveState}
        </FreshnessChip>
        <button type="button" className="v1-btn-secondary" onClick={() => triggerRanker()} disabled={isRunning || isRefetching}>
          <RefreshCw size={14} className={isRunning || isRefetching ? 'animate-spin' : undefined} />
          {isRunning ? 'Running…' : 'Re-run ranker'}
        </button>
      </>}>

      <EdgeCallBanner />

      <ShortlistPanel onSelectStock={onSelectStock} />

      <details className="space-y-4">
        <summary className="v1-card cursor-pointer p-4 text-[15px] font-semibold text-indigo-400">Show the full ranking and what changed</summary>

      <MarketPulseStrip extra={<>
        <StatTile label="Regime (HMM)" title="Hidden-Markov-model posterior for today's label. It is not a measure of how often the label is right."
          figure={<span className="font-data">{regime?.name ?? '—'}</span>}
          provenance={<span className="font-data text-[12px] text-slate-500">
            {regime?.confidence != null ? `posterior ${(regime.confidence * 100).toFixed(0)}% · ` : ''}market_regimes · {regime?.updated_at ?? 'date not reported'}
          </span>} />
        <StatTile label="90d past-signal return" value={data?.avgEngineTrackRecord ?? null}
          title="Average realised return of past recommendations across all engines, gross of costs, long and short mixed."
          provenance={<span className="font-data text-[12px] text-slate-500">gross · long and short mixed · unified_recommendations</span>} />
      </>} />

      {isLoading ? (
        <Panel title="Ranked plans"><span className="text-slate-500">Loading the ranking…</span></Panel>
      ) : isError ? (
        <Panel title="Ranked plans">
          <span className="v1-text-bearish" role="alert">Could not load the ranking. This is a fetch error, not an empty ranking.</span>{' '}
          <button type="button" className="v1-btn-secondary" onClick={() => refetch()}>Retry</button>
        </Panel>
      ) : (
        <div className="grid gap-4 items-start xl:grid-cols-[minmax(0,1fr)_360px]">
          <Panel
            title={`Ranked plans · ${picks.length} stocks`}
            flush
            actions={<>
              <Seg<ConvictionFilter> label="Conviction tier" value={conviction} options={CONVICTIONS} onChange={setConviction} />
              <Seg<HorizonFilter> label="Horizon" value={horizon} options={HORIZONS} onChange={setHorizon} />
            </>}
            footer={<>
              <ProvenanceTag source="unified_recommendations" capturedAt={data?.lastComputedAt} now={now} />
              <ProvenanceTag source="LTP: live quote cache" capturedAt={livePricesAsOf} now={now} />
              {earnings?.asOf && <span className="font-data text-[12px] text-slate-500">results dates: technical_signals {earnings.asOf}</span>}
              <span className="font-data text-[12px] text-slate-500">Scores are ranks, not probabilities. Closed Buy plans have lost money net of costs. Plans expire at their validity time.</span>
            </>}
          >
            {picks.length === 0 ? (
              <div className="px-4 pb-4 text-sm text-slate-500">No ranking for this filter. The ranker runs after the close.</div>
            ) : (
              <div className="overflow-auto max-h-[70vh]">
                <table className="w-full border-collapse text-[13px]">
                  <thead>
                    <tr className="[&>th]:sticky [&>th]:top-0 [&>th]:z-10 [&>th]:bg-[#ffffff] [&>th]:px-2 [&>th]:py-2 [&>th]:text-left [&>th]:font-display [&>th]:text-[11px] [&>th]:font-bold [&>th]:sentence [&>th]: [&>th]:text-slate-500 [&>th]:border-b [&>th]:border-ink/10 [&>th]:whitespace-nowrap [&>th.num]:text-right">
                      <th scope="col" className="num">#</th>
                      <th scope="col">Symbol</th>
                      <th scope="col">Rating</th>
                      <th scope="col" title="Conviction tier: a rank bucket, direction-agnostic. Read the rating for direction.">Tier</th>
                      <th scope="col" className="num" title="Unified score, a 0-100 rank">Score</th>
                      <th scope="col" className="num">LTP</th>
                      <th scope="col" className="num">Chg</th>
                      <th scope="col" className="num">Entry low</th>
                      <th scope="col" className="num">Stop</th>
                      <th scope="col" className="num">T1</th>
                      <th scope="col" className="num"><TermText>R:R</TermText></th>
                      <th scope="col">Plan</th>
                    </tr>
                  </thead>
                  <tbody className="[&>tr]:cursor-pointer [&>tr:hover]:bg-ink/[0.03] [&>tr[aria-selected=true]]:bg-indigo-500/10 [&>tr[aria-selected=true]>td:first-child]: [&_td]:px-2 [&_td]:py-1.5 [&_td]:border-b [&_td]:border-ink/5 [&_td]:whitespace-nowrap [&_td.num]:text-right">
                    {picks.map((p, i) => (
                      <tr key={p.symbol} data-direction={direction(p.classification)} aria-selected={p.symbol === current?.symbol}
                        onClick={() => setSelected(p.symbol)}>
                        <td className="num font-data text-slate-500">{i + 1}</td>
                        <td>
                          <button type="button" className="font-data font-semibold text-ink hover:text-orange-400 hover:underline" aria-label={`Open ${p.symbol} in the trade cockpit`}
                            onClick={(e) => { e.stopPropagation(); onSelectStock(p.symbol); }}
                            onFocus={() => setSelected(p.symbol)}>{p.symbol}</button>
                        </td>
                        <td><span className={dirClass(direction(p.classification))}>{plainRating(p.classification) ?? '—'}</span></td>
                        <td><TierMeter tier={p.conviction_level} /></td>
                        <td className="num"><Value value={p.unified_score} kind="num" digits={0} /></td>
                        <td className="num"><Value value={p.livePrice} kind="price" stale={pricesStale} /></td>
                        <td className="num"><Value value={p.changePercent} stale={pricesStale} /></td>
                        <td className="num"><Value value={p.entry_zone_low} kind="price" /></td>
                        <td className="num"><Value value={p.stop_loss} kind="price" /></td>
                        <td className="num"><Value value={p.target_1} kind="price" /></td>
                        <td className="num"><Value value={p.risk_reward} kind="num" /></td>
                        <td className="text-[12.5px]">{p.planStatus === 'EXPIRED' ? <span className="v1-text-bearish">expired</span> : p.planStatus === 'ACTIVE' ? 'active' : '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Panel>
          {current && (
            <div className="xl:sticky xl:top-3">
              <PickDetail pick={current} flags={flagsBySymbol.get(current.symbol)} onOpen={onSelectStock} pricesStale={pricesStale} costPct={data?.roundTripCostPct} />
            </div>
          )}
        </div>
      )}

      <WhatChangedCard />
      </details>

      <p className="font-data text-[12px] text-slate-500" style={{ whiteSpace: 'normal' }}>
        Intraday picks and their emission gate are on the Intraday page.
      </p>
    </V1PageFrame>
  );
}
