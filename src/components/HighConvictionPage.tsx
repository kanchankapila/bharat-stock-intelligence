import { AlertTriangle } from 'lucide-react';
import { trpc } from '../lib/trpc';
import { cn } from '../lib/utils';
import type { ShortlistPlace } from '../server/shortlist';
import { ShortlistPanel, useShortlist } from './v1/ShortlistPanel';
import { V1PageFrame } from './v1/V1PageFrame';

// AF-20261119-12 (display only): the Shortlist read as one equal-weight book. A look-back on
// today's holdings over ~120 sessions, not a track record; nothing here changes a score.
function BookRiskCard({ picks }: { picks: ShortlistPlace[] }) {
  const symbols = picks.map((p) => p.symbol);
  const sectors = Object.fromEntries(picks.map((p) => [p.symbol, p.sector]));
  const risk = trpc.getBuyBookRisk.useQuery(
    { symbols, sectors },
    { enabled: symbols.length > 0, staleTime: 15 * 60_000, refetchOnWindowFocus: false },
  );
  if (!symbols.length || risk.isLoading) return null;
  if (risk.isError || !risk.data) {
    return <div className="rounded-xl border border-slate-800 bg-slate-950/40 p-3 text-xs text-slate-500">Book view unavailable.</div>;
  }
  const d = risk.data;
  const top = d.sectorWeights[0];
  const fmt = (v: number | null | undefined, suffix = '') => (v == null ? '—' : `${v}${suffix}`);
  const cells: Array<[string, string, string?]> = [
    ['Beta to NIFTY 50', fmt(d.beta), d.beta != null && d.beta > 1.2 ? 'Moves more than the market' : undefined],
    ['Annualised volatility', fmt(d.annualVolPct, '%')],
    ['Avg pairwise correlation', fmt(d.avgPairCorr), d.avgPairCorr != null && d.avgPairCorr > 0.5 ? 'Names move together; fewer real bets' : undefined],
    ['Max drawdown (look-back)', fmt(d.maxDrawdownPct, '%')],
    ['Largest sector', top ? `${top.sector} ${top.weightPct}%` : '—', top && top.weightPct > 30 ? 'Above the ranker\'s 30% sector cap' : undefined],
  ];
  return (
    <div className="v1-card p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div className="text-[12px] font-bold text-slate-400 sentence">The list as one book</div>
        <div className="text-[12px] text-slate-500">
          Equal weight · {d.names} names · last {d.sessions} sessions · look-back on today&apos;s list, not a track record
          {d.excluded.length > 0 && ` · ${d.excluded.length} excluded (short history)`}
        </div>
      </div>
      <div className="mt-3 grid gap-2 sm:grid-cols-3 lg:grid-cols-5">
        {cells.map(([label, value, warn]) => (
          <div key={label} className="rounded-xl border border-slate-800 bg-slate-900/50 p-2.5">
            <div className="text-[11px] font-bold text-slate-500 sentence">{label}</div>
            <div className={cn('mt-1 text-base font-bold tabular-nums', warn ? 'text-amber-300' : 'text-ink')}>{value}</div>
            {warn && <div className="mt-0.5 text-[12px] text-amber-300/80">{warn}</div>}
          </div>
        ))}
      </div>
    </div>
  );
}

export function HighConvictionPage({ onSelectStock }: { onSelectStock?: (symbol: string) => void }) {
  const { data } = useShortlist();
  return (
    <V1PageFrame title="Best Picks" description="The Shortlist with the reason each stock ranked, its entry range, and how the ten move together." contentClassName="space-y-4">
      <ShortlistPanel detailed onSelectStock={onSelectStock} />
      <BookRiskCard picks={(data?.places ?? []) as ShortlistPlace[]} />
      <div className="v1-card flex items-start gap-3 p-4">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-300" />
        <p className="max-w-[75ch] text-[15px] text-slate-400">
          A rank compares a stock with the others in the same ranking. It is not a probability, and no list here has shown a profit after costs that random stocks would not have made.
          Before acting, check that the price is still between the stop and the target, that no results are due, and that you can trade the size you want.
        </p>
      </div>
    </V1PageFrame>
  );
}
