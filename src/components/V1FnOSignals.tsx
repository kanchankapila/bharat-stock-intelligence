import React, { useMemo } from 'react';
import { Zap, Activity } from 'lucide-react';
import { trpc } from '../lib/trpc';
import { Card } from './Card';
import { TermText } from './TermText';

// Extracted from App.tsx (2026-08-02 perf pass) so it's lazy-loaded instead of always
// bundled into the main entry chunk -- this tab only mounts when a user opens a stock's
// F&O tab.
export const V1FnOSignals: React.FC<{ symbol: string }> = ({ symbol }) => {
  const { data: fno, isLoading } = trpc.getFnOSignals.useQuery({ symbol });

  const unusualSignals = useMemo(
    () => (fno?.signals ?? []).filter(s => s.type === 'UNUSUAL_VOLUME' || s.type === 'PCR_SIGNAL'),
    [fno?.signals],
  );
  const oiShiftSignals = useMemo(
    () => (fno?.signals ?? []).filter(s => s.type === 'OI_SPIKE' || s.type === 'BUILDUP'),
    [fno?.signals],
  );

  if (isLoading) return <div className="p-10 text-center animate-pulse text-slate-400">Scanning F&O Activity...</div>;
  if (!fno || !fno.success) return null;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="p-4 glass-strong border border-slate-800/50 rounded-2xl">
          <p className="text-[11px] font-bold text-slate-400 font-display mb-1 sentence"><TermText>Put-Call Ratio (PCR)</TermText></p>
          <p className="text-xl font-bold text-ink">{fno.marketSentiment?.pcr?.toFixed(2) ?? '—'}</p>
          <p className="text-[11px] text-slate-400 font-bold mt-1 sentence">Put open interest ÷ call open interest</p>
        </div>
        <div className="p-4 glass-strong border border-slate-800/50 rounded-2xl">
          <p className="text-[11px] font-bold text-slate-400 font-display mb-1 sentence"><TermText>Max Pain Strike</TermText></p>
          <p className="text-xl font-bold text-ink">₹{fno.marketSentiment?.maxPain ?? '—'}</p>
          <p className="text-[11px] text-slate-400 font-bold mt-1 sentence">Least paid to option buyers at expiry</p>
        </div>
        <div className="p-4 glass-strong border border-slate-800/50 rounded-2xl">
          <p className="text-[11px] font-bold text-slate-400 font-display mb-1 sentence"><TermText>Overall OI Trend</TermText></p>
          <p className="text-xl font-bold text-blue-400 sentence">{fno.marketSentiment?.oiTrend ?? '—'}</p>
          <p className="text-[11px] text-slate-400 font-bold mt-1 sentence">Most common strike label</p>
        </div>
        <div className="p-4 glass-strong border border-slate-800/50 rounded-2xl">
          <p className="text-[11px] font-bold text-slate-400 font-display mb-1 sentence">Active Signals</p>
          <p className="text-xl font-bold text-ink">{fno.signals?.length ?? 0}</p>
          <p className="text-[11px] text-slate-400 font-bold mt-1 sentence">From today's option chain</p>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <Card title="Unusual Options Activity" icon={Zap}>
          <div className="space-y-3 pt-2">
            {unusualSignals.map((sig, idx) => (
              <div key={idx} className="p-4 glass border border-slate-800/80 rounded-2xl group hover:border-blue-500/30 transition-all">
                <div className="flex justify-between items-start mb-2">
                  <div className="flex items-center gap-2">
                    <h5 className="text-[12px] font-bold text-ink font-display sentence">{sig.value}</h5>
                  </div>
                </div>
                <p className="text-[12.5px] text-slate-400 font-medium leading-relaxed">{sig.description}</p>
              </div>
            ))}
          </div>
        </Card>

        <Card title="Significant OI Shifts" icon={Activity}>
           <div className="space-y-3 pt-2">
            {oiShiftSignals.map((sig, idx) => (
              <div key={idx} className="p-4 glass border border-slate-800/80 rounded-2xl group hover:border-purple-500/30 transition-all">
                <div className="flex justify-between items-start mb-2">
                  <div className="flex items-center gap-2">
                    <h5 className="text-[12px] font-bold text-ink font-display sentence">{sig.value}</h5>
                  </div>
                  <span className="text-[11px] font-bold px-2 py-0.5 rounded bg-slate-800 text-slate-400 font-display sentence">{sig.type}</span>
                </div>
                <p className="text-[12.5px] text-slate-400 font-medium leading-relaxed">{sig.description}</p>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
};

export default V1FnOSignals;
