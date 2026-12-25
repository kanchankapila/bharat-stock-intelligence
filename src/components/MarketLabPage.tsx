import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowDownRight,
  ArrowUpRight,
  ExternalLink,
  RefreshCw,
  Radio,
  TrendingDown,
  TrendingUp,
} from 'lucide-react';
import { trpc } from '../lib/trpc';
import { formatIST, marketHoursRefetchInterval } from '../lib/timeFormat';
import { cn } from '../lib/utils';
import { tileColour } from './charts/market';
import { layout, parseMktcap, type MapCell } from './MarketMapPage';
import { MarketLabOhlcChart } from './MarketLabOhlcChart';
import { MarketLabCompanyResearch, SectorRotationReplay } from './MarketLabResearchPanels';
import { FactorBacktestLab, normalizeMarketIndexQuote } from './StrategyIntelligence';
import { QueryError } from './IntelligenceQueryError';
import { ClosedAtHighForwardTest } from './ClosedAtHighForwardTest';
import { TermText } from './TermText';

type MoverRow = {
  symbol_name?: string;
  today_close?: number;
  today_volume?: number;
  change_percent?: number;
};

type MarketMapRow = {
  id?: unknown;
  shortname?: unknown;
  mktcap?: unknown;
  percentchange?: unknown;
};

type MapRect = { cell: MapCell; x: number; y: number; w: number; h: number };
export type MarketLabSection = 'movers' | 'sector-map' | 'strategy-research';

const INDEXES = [
  { key: 'nifty50', label: 'NIFTY 50' },
  { key: 'sensex', label: 'SENSEX' },
  { key: 'bankNifty', label: 'BANK NIFTY' },
] as const;

const MAP_INDEXES = [
  { id: '9', label: 'NIFTY 50' },
  { id: '7', label: 'NIFTY 500' },
  { id: '23', label: 'NIFTY BANK' },
];

export function normalizeMarketLabCells(payload: unknown): MapCell[] {
  if (!payload || typeof payload !== 'object' || !('item' in payload) || !Array.isArray(payload.item)) return [];

  return payload.item.flatMap((entry: unknown) => {
    if (!entry || typeof entry !== 'object' || Array.isArray(entry)) return [];
    const row = entry as MarketMapRow;
    const id = typeof row.id === 'string' && row.id.trim() ? row.id.trim() : null;
    const shortname = typeof row.shortname === 'string' && row.shortname.trim() ? row.shortname.trim() : null;
    const name = shortname ?? id;
    const mktcap = parseMktcap(row.mktcap);
    const rawChange = row.percentchange;
    const changePct = typeof rawChange === 'number'
      ? rawChange
      : typeof rawChange === 'string' && rawChange.trim()
        ? Number(rawChange)
        : Number.NaN;

    if (!name || !Number.isFinite(mktcap) || mktcap <= 0 || !Number.isFinite(changePct)) return [];
    return [{ key: id ?? name, name, mktcap, changePct }];
  }).sort((a, b) => b.mktcap - a.mktcap);
}

function formatPrice(value: number | null | undefined): string {
  return typeof value === 'number' && Number.isFinite(value) && value > 0
    ? `₹${value.toLocaleString('en-IN', { maximumFractionDigits: 2 })}`
    : '—';
}

function formatChange(value: number | null | undefined): string {
  return typeof value === 'number' && Number.isFinite(value)
    ? `${value > 0 ? '+' : ''}${value.toFixed(2)}%`
    : '—';
}

function formatVolume(value: number): string {
  return Number.isFinite(value) && value > 0
    ? `${(value / 1_000_000).toFixed(1)}M`
    : '—';
}

function MoverList({
  rows,
  positive,
  selectedSymbol,
  onSelect,
  onOpen,
}: {
  rows: MoverRow[];
  positive: boolean;
  selectedSymbol: string | null;
  onSelect: (symbol: string) => void;
  onOpen: (symbol: string) => void;
}) {
  const Icon = positive ? TrendingUp : TrendingDown;
  const visibleRows = rows
    .slice(0, 7)
    .filter((row): row is MoverRow & { symbol_name: string } =>
      typeof row.symbol_name === 'string' && row.symbol_name.trim().length > 0);

  return (
    <div className="space-y-1">
      {visibleRows.map((row, index) => {
        const symbol = row.symbol_name.trim();
        const change = typeof row.change_percent === 'number' && Number.isFinite(row.change_percent) ? row.change_percent : null;
        const active = symbol === selectedSymbol;
        return (
          <div
            key={`${symbol}-${index}`}
            className={cn(
              'grid grid-cols-[minmax(0,1fr)_auto_auto] items-center gap-3 rounded-lg border px-2.5 py-2 transition-colors',
              active ? 'border-amber-400/35 bg-amber-400/[0.06]' : 'border-transparent hover:border-slate-700 hover:bg-slate-800/50',
            )}
          >
            <button type="button" onClick={() => onSelect(symbol)} className="min-w-0 text-left">
              <span className="block truncate text-xs font-bold text-slate-100">{symbol}</span>
              <span className="mt-0.5 block text-[12px] text-slate-500">Vol {formatVolume(row.today_volume)}</span>
            </button>
            <div className="text-right">
              <span className="block text-xs font-semibold tabular-nums text-slate-200">{formatPrice(row.today_close)}</span>
              <span className={cn(
                'mt-0.5 flex items-center justify-end gap-0.5 text-[12px] font-bold tabular-nums',
                change == null ? 'text-slate-500' : change >= 0 ? 'text-emerald-400' : 'text-rose-400',
              )}>
                {change == null ? null : change >= 0 ? <ArrowUpRight className="h-3 w-3" /> : <ArrowDownRight className="h-3 w-3" />}
                {formatChange(change)}
              </span>
            </div>
            <button
              type="button"
              onClick={() => onOpen(symbol)}
              aria-label={`Open ${symbol} stock details`}
              className="rounded-md p-1.5 text-slate-500 hover:bg-slate-700 hover:text-amber-300"
            >
              <ExternalLink className="h-3.5 w-3.5" />
            </button>
          </div>
        );
      })}
      {visibleRows.length === 0 && <p className="px-2 py-6 text-center text-xs text-slate-500">No rows returned for this side of the list.</p>}
      <div className="flex items-center gap-1.5 px-2 pt-1 text-[11px] text-slate-600 sentence">
        <Icon className="h-3 w-3" />
        {positive ? 'Up on the provider list' : 'Down on the provider list'}
      </div>
    </div>
  );
}

function SectorMap() {
  const [indexId, setIndexId] = useState('9');
  const [selected, setSelected] = useState<MapCell | null>(null);
  const query = trpc.getMarketMapData.useQuery(
    { indId: indexId },
    {
      staleTime: 120_000,
      refetchInterval: marketHoursRefetchInterval(5 * 60_000),
      refetchOnWindowFocus: false,
    },
  );
  const cells = useMemo(() => normalizeMarketLabCells(query.data), [query.data]);
  const totalCap = cells.reduce((sum, cell) => sum + cell.mktcap, 0);
  const rects = useMemo(() => {
    const out: MapRect[] = [];
    if (cells.length > 0) layout(cells, 0, 0, 100, 100, out);
    return out;
  }, [cells]);
  const advancing = cells.filter(cell => cell.changePct > 0).length;
  const declining = cells.filter(cell => cell.changePct < 0).length;

  return (
    <section
      id="market-lab-sector-map"
      tabIndex={-1}
      className="v1-card scroll-mt-24 overflow-hidden"
    >
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-800 px-4 py-4 md:px-5">
        <div>
          <p className="v1-data-label">Sector map · session snapshot</p>
          <h3 className="mt-1 font-display text-lg font-bold text-ink">Where the weight is moving</h3>
          <p className="mt-1 text-xs text-slate-500">Tile area follows vendor market cap; colour shows the reported session move.</p>
        </div>
        <div className="flex items-center gap-2">
          <label className="sr-only" htmlFor="market-lab-map-index">Index universe</label>
          <select
            id="market-lab-map-index"
            value={indexId}
            onChange={event => {
              setIndexId(event.target.value);
              setSelected(null);
            }}
            className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-xs text-slate-200"
          >
            {MAP_INDEXES.map(index => <option key={index.id} value={index.id}>{index.label}</option>)}
          </select>
          <button
            type="button"
            onClick={() => void query.refetch()}
            disabled={query.isFetching}
            aria-label="Refresh sector map"
            className="rounded-lg border border-slate-700 p-2 text-slate-400 hover:border-amber-400/50 hover:text-amber-300 disabled:opacity-50"
          >
            <RefreshCw className={cn('h-3.5 w-3.5', query.isFetching && 'animate-spin')} />
          </button>
        </div>
      </div>

      {query.isError && <div className="p-4"><QueryError retry={() => void query.refetch()} /></div>}

      <div className="grid gap-4 p-4 md:grid-cols-[minmax(0,1fr)_220px] md:p-5">
        <div>
          {query.isLoading ? (
            <div className="h-[320px] animate-pulse rounded-xl border border-slate-800 bg-slate-950/60" />
          ) : rects.length === 0 ? (
            <div className="flex h-[320px] items-center justify-center rounded-xl border border-dashed border-slate-700 text-sm text-slate-500">
              No valid sector rows returned.
            </div>
          ) : (
            <div className="relative h-[320px] overflow-hidden rounded-xl border border-slate-800 bg-slate-950/60">
              {rects.map(rect => {
                const width = Math.abs(rect.w);
                const height = Math.abs(rect.h);
                const showLabel = width > 8 && height > 11;
                return (
                  <button
                    key={rect.cell.key}
                    type="button"
                    onClick={() => setSelected(rect.cell)}
                    title={`${rect.cell.name}: ${formatChange(rect.cell.changePct)}`}
                    aria-label={`${rect.cell.name}, ${formatChange(rect.cell.changePct)}`}
                    style={{
                      left: `${rect.x}%`,
                      top: `${rect.y}%`,
                      width: `${width}%`,
                      height: `${height}%`,
                      background: tileColour(rect.cell.changePct),
                    }}
                    className={cn(
                      'absolute overflow-hidden border border-white p-1.5 text-left transition-[filter] hover:brightness-110 focus-visible:z-10 focus-visible:outline focus-visible:outline-2 focus-visible:outline-amber-300',
                      selected?.key === rect.cell.key && 'z-10 outline outline-2 outline-amber-300',
                    )}
                  >
                    {showLabel && (
                      <>
                        <span className="block truncate text-[12px] font-semibold text-white">{rect.cell.name}</span>
                        <span className="block font-mono text-[12px] text-white">{formatChange(rect.cell.changePct)}</span>
                      </>
                    )}
                  </button>
                );
              })}
            </div>
          )}
          <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[12px] text-slate-500">
            <span>Moneycontrol market-map feed · sector-level only</span>
            <span>BSI received {query.dataUpdatedAt ? formatIST(query.dataUpdatedAt) : '—'}</span>
          </div>
        </div>

        <aside className="space-y-3">
          <div className="grid grid-cols-2 gap-2">
            <div className="rounded-lg border border-emerald-500/15 bg-emerald-500/[0.04] p-3">
              <p className="text-[11px] font-bold text-slate-500 sentence">Sectors up</p>
              <p className="mt-1 font-display text-xl font-bold tabular-nums text-emerald-300">{query.isLoading ? '—' : advancing}</p>
            </div>
            <div className="rounded-lg border border-rose-500/15 bg-rose-500/[0.04] p-3">
              <p className="text-[11px] font-bold text-slate-500 sentence">Sectors down</p>
              <p className="mt-1 font-display text-xl font-bold tabular-nums text-rose-300">{query.isLoading ? '—' : declining}</p>
            </div>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-950/50 p-3">
            <p className="text-[11px] font-bold text-slate-500 sentence">Selected sector</p>
            {selected ? (
              <>
                <p className="mt-2 truncate font-display text-base font-bold text-ink">{selected.name}</p>
                <p className={cn('mt-1 font-mono text-sm font-bold', selected.changePct >= 0 ? 'text-emerald-300' : 'text-rose-300')}>
                  {formatChange(selected.changePct)}
                </p>
                <p className="mt-2 text-[12px] leading-relaxed text-slate-500">
                  ₹{Math.round(selected.mktcap).toLocaleString('en-IN')} Cr market cap · {totalCap > 0 ? `${((selected.mktcap / totalCap) * 100).toFixed(1)}% of mapped cap` : 'share unavailable'}
                </p>
              </>
            ) : (
              <p className="mt-2 text-xs text-slate-500">Select a tile to inspect its session move and market-cap share.</p>
            )}
          </div>
          <p className="text-[12px] leading-relaxed text-slate-600">This feed provides today’s sector snapshot, not historical replay or stock-level composition.</p>
        </aside>
      </div>
    </section>
  );
}

export function MarketLabPage({
  onSelectStock,
  initialSection,
}: {
  onSelectStock: (symbol: string) => void;
  initialSection?: MarketLabSection;
}) {
  useEffect(() => {
    if (!initialSection) {
      window.scrollTo({ top: 0 });
      return;
    }

    const target = document.getElementById(`market-lab-${initialSection}`);
    target?.focus({ preventScroll: true });
    target?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }, [initialSection]);

  const [selectedSymbol, setSelectedSymbol] = useState<string | null>(null);
  const marketQuery = trpc.getMarketOverview.useQuery(undefined, {
    staleTime: 5_000,
    refetchInterval: marketHoursRefetchInterval(15_000),
    refetchOnWindowFocus: false,
  });
  const moversQuery = trpc.getTopMovers.useQuery(undefined, {
    staleTime: 30_000,
    refetchInterval: marketHoursRefetchInterval(60_000),
    refetchOnWindowFocus: false,
  });
  const breadthQuery = trpc.getIntradayBreadth.useQuery(undefined, {
    staleTime: 20_000,
    refetchInterval: marketHoursRefetchInterval(30_000),
    refetchOnWindowFocus: false,
  });
  const fallbackSymbol = moversQuery.data?.topGainers[0]?.symbol_name
    ?? moversQuery.data?.topLosers[0]?.symbol_name
    ?? null;
  const activeSymbol = selectedSymbol ?? (fallbackSymbol?.trim() || null);
  const movers = moversQuery.data;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-400 max-w-[70ch]">
          Prices are polled snapshots, not a live tick stream. Everything here is context, not a recommendation.
        </p>
        <div className="flex flex-wrap items-center gap-2">
          <Link to="/live-orderflow" className="v1-btn-secondary"><Radio className="h-4 w-4" /> Live orderflow</Link>
          <Link to="/strategy" className="v1-btn-secondary">Full strategy desk <ExternalLink className="h-4 w-4" /></Link>
        </div>
      </div>

      <section
        className="v1-card overflow-hidden"
      >
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 px-4 py-3 md:px-5">
          <div>
            <p className="v1-data-label">Index tape · provider spot snapshots</p>
            <p className="mt-1 text-[12px] text-slate-500">API response received, not an exchange-provided quote timestamp.</p>
          </div>
          <span className="text-[12px] tabular-nums text-slate-500">
            Checked {marketQuery.dataUpdatedAt ? formatIST(marketQuery.dataUpdatedAt) : '—'}
          </span>
        </div>
        <div className="grid gap-px bg-slate-800 sm:grid-cols-3">
          {INDEXES.map(({ key, label }) => {
            const quote = normalizeMarketIndexQuote(marketQuery.data?.[key]);
            const isUp = quote.changePct != null ? quote.changePct >= 0 : (quote.change ?? 0) >= 0;
            return (
              <div key={key} className="bg-slate-950/60 px-4 py-4 md:px-5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[12px] font-bold text-slate-400">{label}</span>
                  <span className={cn(
                    'rounded-full border px-2 py-0.5 text-[11px] font-bold sentence',
                    quote.stale ? 'border-amber-500/20 text-amber-300' : 'border-emerald-500/20 text-emerald-300',
                  )}>
                    {quote.stale ? (quote.value == null ? 'Unavailable' : 'Delayed') : 'Spot'}
                  </span>
                </div>
                <div className="mt-3 flex items-end justify-between gap-3">
                  <span className="font-display text-2xl font-bold tabular-nums text-ink">
                    {quote.value == null ? '—' : quote.value.toLocaleString('en-IN', { maximumFractionDigits: 2 })}
                  </span>
                  <span className={cn(
                    'font-mono text-sm font-bold tabular-nums',
                    quote.stale ? 'text-slate-500' : isUp ? 'text-emerald-300' : 'text-rose-300',
                  )}>
                    {formatChange(quote.changePct)}
                  </span>
                </div>
                <p className="mt-1 text-[12px] tabular-nums text-slate-500">
                  {quote.change == null || !Number.isFinite(quote.change)
                    ? 'Point change unavailable'
                    : `${quote.change > 0 ? '+' : ''}${quote.change.toFixed(2)} pts`}
                </p>
              </div>
            );
          })}
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-800 bg-slate-950/40 px-4 py-3 text-[12px] md:px-5">
          <span className="font-bold text-slate-500 sentence"><TermText>Intraday breadth snapshot</TermText></span>
          <span className={cn(
            'tabular-nums',
            breadthQuery.data?.isStale === false ? 'text-emerald-300' : 'text-amber-300',
          )}>
            {breadthQuery.isLoading
              ? 'Loading'
              : breadthQuery.data?.ageMinutes == null
                ? 'Unavailable'
                : `${breadthQuery.data.isStale ? 'Delayed' : 'Updated'} · ${breadthQuery.data.ageMinutes}m ago`}
          </span>
          <span className="text-slate-500">Daily regime: {breadthQuery.data?.dailyRegime ?? '—'}</span>
        </div>
        {marketQuery.isError && <div className="px-4 pb-4"><QueryError retry={() => void marketQuery.refetch()} /></div>}
        {breadthQuery.error && <p role="alert" className="px-4 pb-4 text-xs text-rose-300">{breadthQuery.error.message}</p>}
      </section>

      <div className="grid gap-4">
        <section
          id="market-lab-movers"
          tabIndex={-1}
          className="v1-card scroll-mt-24 overflow-hidden"
        >
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 px-4 py-4 md:px-5">
            <div>
              <p className="v1-data-label">NiftyTrader · market movers</p>
              <h3 className="mt-1 font-display text-lg font-bold text-ink">Today’s strongest and weakest</h3>
            </div>
            <span className="text-[12px] tabular-nums text-slate-500">
              BSI received {moversQuery.dataUpdatedAt ? formatIST(moversQuery.dataUpdatedAt) : '—'} · 60 s poll in session
            </span>
          </div>
          {moversQuery.isError ? (
            <div className="p-4"><QueryError retry={() => void moversQuery.refetch()} /></div>
          ) : movers && !movers.success ? (
            <p role="alert" className="m-4 rounded-lg border border-amber-500/20 bg-amber-500/[0.05] p-3 text-xs text-amber-200">
              The provider did not return a valid mover snapshot{movers.error ? `: ${movers.error}` : '.'}
            </p>
          ) : moversQuery.isLoading ? (
            <div className="grid gap-4 p-4 md:grid-cols-2 md:p-5">
              {[0, 1].map(side => (
                <div key={side} className="space-y-2">
                  {[0, 1, 2, 3].map(row => <div key={row} className="h-12 animate-pulse rounded-lg bg-slate-800/60" />)}
                </div>
              ))}
            </div>
          ) : (
            <div className="grid gap-4 p-4 md:grid-cols-2 md:p-5">
              <div>
                <p className="mb-2 flex items-center gap-2 text-[12px] font-bold text-emerald-300 sentence">
                  <TrendingUp className="h-3.5 w-3.5" /> Gainers
                </p>
                <MoverList
                  rows={movers?.topGainers ?? []}
                  positive
                  selectedSymbol={activeSymbol}
                  onSelect={setSelectedSymbol}
                  onOpen={onSelectStock}
                />
              </div>
              <div>
                <p className="mb-2 flex items-center gap-2 text-[12px] font-bold text-rose-300 sentence">
                  <TrendingDown className="h-3.5 w-3.5" /> Losers
                </p>
                <MoverList
                  rows={movers?.topLosers ?? []}
                  positive={false}
                  selectedSymbol={activeSymbol}
                  onSelect={setSelectedSymbol}
                  onOpen={onSelectStock}
                />
              </div>
            </div>
          )}
        </section>

      </div>

      <MarketLabOhlcChart symbol={activeSymbol} />

      <SectorMap />

      <div className="grid gap-4 xl:grid-cols-2">
        <SectorRotationReplay />
        <MarketLabCompanyResearch symbol={activeSymbol} />
      </div>

      <ClosedAtHighForwardTest onSelectStock={onSelectStock} />

      <section
        id="market-lab-strategy-research"
        tabIndex={-1}
        className="scroll-mt-24 space-y-3"
      >
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="v1-data-label">Swing / delivery research</p>
            <h3 className="mt-1 font-display text-xl font-bold text-ink">Test a defined factor portfolio</h3>
          </div>
          <span className="text-[12px] text-slate-500">Existing serialized backtest harness · no live ranking change</span>
        </div>
        <FactorBacktestLab />
      </section>

      <p className="px-1 text-[12px] leading-relaxed text-slate-600">
        Market snapshots and OHLC history are separate data paths. Sector tiles are sector-level only; this page does not claim sub-second stock streaming, signal quality, or strategy profitability.
      </p>
    </div>
  );
}
