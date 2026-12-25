
import React from 'react';
import { Card } from './Card';
import { cn } from '../lib/utils';

export const ConfluenceSignalCard = ({ signal }: { signal: any }) => {
  const isHigh = signal.conviction_level === 'High';

  return (
    <Card className="bg-slate-800/40 border-slate-700/50">
      <div className="flex flex-row items-center justify-between pb-2">
        <span className="text-sm font-medium text-slate-300">Confluence Signal</span>
        <span className={cn(
          "text-[12px] font-bold px-2 py-0.5 rounded-full whitespace-nowrap sentence",
          isHigh ? "bg-emerald-500/10 text-emerald-400" : "bg-amber-500/10 text-amber-400"
        )}>
          {signal.conviction_level}
        </span>
      </div>
      {/* No ai_conclusion headline: that column has no producer anywhere in the repo
          (confluenceEngine.ts never writes it) and is 100% NULL in production, so this
          slot rendered an empty bold line since inception. trade_reasoning is the
          populated field and is now the card's primary text. */}
      <p className="text-sm text-slate-300">{signal.trade_reasoning}</p>
      <div className="mt-4">
        <div className="text-xs text-slate-400">Confluence Score</div>
        <div className="font-bold text-ink">{signal.confluence_score?.toFixed(2) ?? 'N/A'}</div>
      </div>
    </Card>
  );
};
