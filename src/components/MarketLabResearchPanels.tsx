import React, { useMemo, useState } from 'react';
import { formatIST } from '../lib/timeFormat';
import { cn } from '../lib/utils';
import { trpc } from '../lib/trpc';
import { ProfileAnalysisProvenance } from './ProfileAnalysisProvenance';
import { QueryError } from './IntelligenceQueryError';

type SectorRotationRow = {
  sector: string;
  netScore: number;
  bullCount: number | null;
  bearCount: number | null;
  breadthScore: number | null;
};

function finiteNumber(value: unknown): number | null {
  const parsed = typeof value === 'number'
    ? value
    : typeof value === 'string' && value.trim()
      ? Number(value)
      : Number.NaN;
  return Number.isFinite(parsed) ? parsed : null;
}

function dateKey(value: unknown): string | null {
  if (typeof value === 'string' && value.trim()) return value.slice(0, 10);
  if (value instanceof Date && Number.isFinite(value.getTime())) return value.toISOString().slice(0, 10);
  return null;
}

export function normalizeMarketLabSectorHistory(history: unknown, selectedDate: string): SectorRotationRow[] {
  if (!Array.isArray(history)) return [];

  return history.flatMap((entry: unknown) => {
    if (!entry || typeof entry !== 'object' || Array.isArray(entry)) return [];
    const row = entry as Record<string, unknown>;
    const sector = typeof row.sector === 'string' && row.sector.trim() ? row.sector.trim() : null;
    const netScore = finiteNumber(row.net_score);
    if (!sector || dateKey(row.date) !== selectedDate || netScore === null) return [];
    return [{
      sector,
      netScore,
      bullCount: finiteNumber(row.bull_count),
      bearCount: finiteNumber(row.bear_count),
      breadthScore: finiteNumber(row.breadth_score),
    }];
  }).sort((a, b) => b.netScore - a.netScore);
}

export function SectorRotationReplay() {
  const [selectedDate, setSelectedDate] = useState('');
  const query = trpc.getSectorRotationHistory.useQuery(
    { days: 60 },
    { staleTime: 15 * 60_000, refetchOnWindowFocus: false },
  );
  const dates = query.data?.dates ?? [];
  const activeDate = dates.includes(selectedDate) ? selectedDate : dates[dates.length - 1] ?? '';
  const rows = useMemo(
    () => normalizeMarketLabSectorHistory(query.data?.history, activeDate),
    [query.data?.history, activeDate],
  );
  const maxMagnitude = Math.max(1, ...rows.map(row => Math.abs(row.netScore)));

  return (
    <section className="v1-card overflow-hidden">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-800 px-4 py-4 md:px-5">
        <div>
          <p className="v1-data-label">Stored screener-sector rotation · history</p>
          <h3 className="mt-1 font-display text-lg font-bold text-white">Replay the sector research tape</h3>
          <p className="mt-1 text-xs text-slate-500">Daily net activity score, not sector price return or a live quote.</p>
        </div>
        <div className="flex flex-col items-end gap-1">
          <label htmlFor="market-lab-history-date" className="text-[9px] font-bold uppercase tracking-wider text-slate-500">Stored date</label>
          <select
            id="market-lab-history-date"
            value={activeDate}
            onChange={event => setSelectedDate(event.target.value)}
            disabled={dates.length === 0}
            className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-xs text-slate-200"
          >
            {dates.length === 0 ? <option value="">No dates</option> : dates.map(date => <option key={date} value={date}>{date}</option>)}
          </select>
        </div>
      </div>

      {query.isError ? (
        <div className="p-4"><QueryError retry={() => void query.refetch()} /></div>
      ) : query.isLoading ? (
        <div className="m-4 h-40 animate-pulse rounded-lg bg-slate-800/50" />
      ) : rows.length === 0 ? (
        <p className="p-5 text-sm text-slate-500">No valid stored sector rows for this date.</p>
      ) : (
        <div className="divide-y divide-slate-800/70 px-4 md:px-5">
          {rows.map(row => {
            const positive = row.netScore >= 0;
            const width = Math.min(50, Math.abs(row.netScore) / maxMagnitude * 50);
            return (
              <div key={row.sector} className="grid grid-cols-[minmax(90px,1fr)_minmax(80px,1.3fr)_auto] items-center gap-3 py-2.5">
                <span className="truncate text-xs font-semibold text-slate-200">{row.sector}</span>
                <div className="relative h-2 rounded-full bg-slate-800">
                  <span className="absolute left-1/2 top-0 h-2 w-px bg-slate-500" />
                  <span
                    className={cn(
                      'absolute top-0 h-2 rounded-full',
                      positive ? 'bg-emerald-400/80' : 'bg-rose-400/80',
                    )}
                    style={{
                      width: `${width}%`,
                      left: positive ? '50%' : `${50 - width}%`,
                    }}
                  />
                </div>
                <span className={cn(
                  'w-24 text-right font-mono text-[10px] tabular-nums',
                  positive ? 'text-emerald-300' : 'text-rose-300',
                )}>
                  {row.netScore.toFixed(2)}
                  <span className="ml-2 text-slate-600">{row.bullCount ?? '—'}/{row.bearCount ?? '—'}</span>
                </span>
              </div>
            );
          })}
        </div>
      )}

      <p className="border-t border-slate-800 px-4 py-3 text-[10px] text-slate-600 md:px-5">
        BSI received {query.dataUpdatedAt ? formatIST(query.dataUpdatedAt) : '—'} · score shown with bull/bear counts; historical research data can lag the current session.
      </p>
    </section>
  );
}

export function MarketLabCompanyResearch({ symbol }: { symbol: string | null }) {
  const query = trpc.getCompanyProfileAnalysis.useQuery(
    { symbol: symbol ?? '' },
    { enabled: symbol !== null, staleTime: 15 * 60_000, refetchOnWindowFocus: false },
  );
  const profile = query.data;
  const score = finiteNumber(profile?.growth_score);
  const growthFlag = profile?.high_growth_scope === 1 || profile?.high_growth_scope === '1';
  const newsFlag = profile?.in_news_for_growth === 1 || profile?.in_news_for_growth === '1';

  return (
    <section className="v1-card overflow-hidden">
      <div className="border-b border-slate-800 px-4 py-4 md:px-5">
        <p className="v1-data-label">Stored company research</p>
        <h3 className="mt-1 font-display text-lg font-bold text-white">{symbol ?? 'Choose a mover to inspect'}</h3>
      </div>

      {query.isError ? (
        <div className="p-4"><QueryError retry={() => void query.refetch()} /></div>
      ) : !symbol ? (
        <p className="p-5 text-sm text-slate-500">Select a mover to look for its stored company profile.</p>
      ) : query.isLoading ? (
        <div className="m-4 h-32 animate-pulse rounded-lg bg-slate-800/50" />
      ) : !profile ? (
        <p className="p-5 text-sm text-slate-500">No stored profile analysis for {symbol}.</p>
      ) : (
        <div className="p-4 md:p-5">
          <ProfileAnalysisProvenance updatedAt={profile.last_updated} />
          <div className="mb-3 flex flex-wrap items-center gap-2">
            {growthFlag && <span className="rounded-full border border-emerald-500/20 bg-emerald-500/[0.05] px-2.5 py-1 text-[10px] text-emerald-300">High-growth scope</span>}
            {newsFlag && <span className="rounded-full border border-amber-500/20 bg-amber-500/[0.05] px-2.5 py-1 text-[10px] text-amber-300">Growth in news</span>}
            {score !== null && <span className="rounded-full border border-slate-700 px-2.5 py-1 font-mono text-[10px] text-slate-300">Stored growth score {score}/100</span>}
          </div>
          {typeof profile.description === 'string' && profile.description.trim() && (
            <p className="mb-3 text-xs leading-relaxed text-slate-400">{profile.description}</p>
          )}
          {typeof profile.ai_analysis === 'string' && profile.ai_analysis.trim() ? (
            <p className="text-sm leading-relaxed text-slate-200">{profile.ai_analysis}</p>
          ) : (
            <p className="text-sm text-slate-500">Profile row exists but has no saved qualitative analysis.</p>
          )}
        </div>
      )}
    </section>
  );
}
