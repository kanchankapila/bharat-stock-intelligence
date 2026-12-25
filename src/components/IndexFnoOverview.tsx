import React, { useEffect, useMemo, useState } from 'react';
import { cn } from '../lib/utils';
import { trpc } from '../lib/trpc';
import { Activity, Clock, ShieldCheck, AlertTriangle, Zap } from 'lucide-react';
import { Card } from './MCCommon';
import { marketHoursRefetchInterval } from '../lib/timeFormat';
import { TermText } from './TermText';

interface IndexFnoOverviewProps {
  symbol: string;
}

const INDEX_SYMBOLS = new Set(['NIFTY', 'BANKNIFTY', 'FINNIFTY', 'MIDCPNIFTY', 'SENSEX', 'NIFTYNXT50']);

function toFnoSymbol(symbol: string) {
  const s = symbol.toUpperCase();
  if (s === 'NIFTY 50' || s === 'NIFTY50') return 'NIFTY';
  if (s === 'NIFTY BANK' || s === 'BANKNIFTY') return 'BANKNIFTY';
  if (s === 'NIFTY FIN SERVICE' || s === 'FINNIFTY') return 'FINNIFTY';
  if (s === 'NIFTY MIDCAP SELECT' || s === 'MIDCPNIFTY') return 'MIDCPNIFTY';
  return s.replace(/\s+/g, '');
}

function getBuildup(row: any[]): string | null {
  const last = row[row.length - 1];
  return typeof last === 'string' ? last : null;
}

// ── PCR Gauge ──────────────────────────────────────────────────────────────
const PCRGauge: React.FC<{ pcr: number }> = ({ pcr }) => {
  // PCR > 1.3 = very bullish (contrarian), 0.7–1.3 = neutral, < 0.7 = bearish
  const clampedPct = Math.min(100, Math.max(0, ((pcr - 0.5) / 1.5) * 100));
  const interpretation =
    pcr > 1.5 ? { label: 'Extreme Bullish', sub: 'Oversold — reversal likely', color: 'text-emerald-400', bar: 'bg-emerald-500' } :
    pcr > 1.3 ? { label: 'Bullish',          sub: 'Put writers dominate',       color: 'text-emerald-400', bar: 'bg-emerald-500' } :
    pcr > 1.0 ? { label: 'Slightly Bullish', sub: 'Puts > Calls — mild bias',  color: 'text-yellow-400', bar: 'bg-yellow-500'  } :
    pcr > 0.8 ? { label: 'Neutral',           sub: 'Balanced positioning',       color: 'text-slate-300',  bar: 'bg-slate-500'   } :
    pcr > 0.6 ? { label: 'Slightly Bearish', sub: 'Calls > Puts — cautious',   color: 'text-amber-400',  bar: 'bg-amber-500'   } :
                { label: 'Bearish',           sub: 'Call writers in control',    color: 'text-rose-400',   bar: 'bg-rose-500'    };

  return (
    <div className="p-5 glass-strong border border-slate-800/50 rounded-2xl">
      <div className="flex items-center justify-between mb-3">
        <div>
          <p className="text-[12px] font-bold text-slate-400 font-display sentence"><TermText>Put-Call Ratio (PCR)</TermText></p>
          <p className={cn("text-3xl font-bold tabular-nums mt-1", interpretation.color)}>{pcr.toFixed(2)}</p>
        </div>
        <div className="text-right">
          <p className={cn("text-[12px] font-bold sentence", interpretation.color)}>{interpretation.label}</p>
          <p className="text-[12px] text-slate-400 font-bold mt-0.5">{interpretation.sub}</p>
        </div>
      </div>
      <div className="h-2 bg-slate-800 rounded-full overflow-hidden">
        <div className={cn("h-full rounded-full transition-all", interpretation.bar)} style={{ width: `${clampedPct}%` }} />
      </div>
      <div className="flex justify-between mt-1">
        <span className="text-[11px] font-bold text-rose-500">0.5 Bearish</span>
        <span className="text-[11px] font-bold text-slate-400">1.0 Neutral</span>
        <span className="text-[11px] font-bold text-emerald-500">2.0 Bullish</span>
      </div>
    </div>
  );
};

// ── IV Skew Widget ──────────────────────────────────────────────────────────
const IVSkewWidget: React.FC<{ callIV: number | null; putIV: number | null; skew: number | null }> = ({ callIV, putIV, skew }) => (
  <div className="p-5 glass-strong border border-slate-800/50 rounded-2xl">
    <p className="text-[12px] font-bold text-slate-400 font-display mb-3 sentence"><TermText>IV Skew (Put IV − Call IV)</TermText></p>
    <div className="flex flex-wrap gap-x-4 gap-y-3">
      <div>
        <p className="text-[11px] font-bold text-emerald-500 mb-1 sentence"><TermText>Call IV (avg)</TermText></p>
        <p className="text-xl font-bold text-emerald-400 tabular-nums">{callIV != null ? `${callIV.toFixed(1)}%` : '—'}</p>
      </div>
      <div className="w-px bg-slate-800" />
      <div>
        <p className="text-[11px] font-bold text-rose-500 mb-1 sentence"><TermText>Put IV (avg)</TermText></p>
        <p className="text-xl font-bold text-rose-400 tabular-nums">{putIV != null ? `${putIV.toFixed(1)}%` : '—'}</p>
      </div>
      <div className="w-px bg-slate-800" />
      <div>
        <p className="text-[11px] font-bold text-amber-500 mb-1 sentence">Skew</p>
        <p className={cn("text-xl font-bold tabular-nums", skew != null && skew > 0 ? 'text-amber-400' : 'text-sky-400')}>
          {skew != null ? `${skew >= 0 ? '+' : ''}${skew.toFixed(1)}%` : '—'}
        </p>
      </div>
    </div>
    {skew != null && (
      <p className="text-[12px] text-slate-400 font-bold mt-2 font-display sentence">
        {skew > 3 ? '→ Elevated put premium — hedging demand / fear' :
         skew < -3 ? '→ Calls costlier — aggressive upside bets placed' :
         '→ Balanced skew — no extreme directional bias'}
      </p>
    )}
  </div>
);

// ── Key Strike Row ──────────────────────────────────────────────────────────
const StrikeRow: React.FC<{
  strike: number; oi: number; ltp: number; iv: number | null;
  buildup: string | null; type: 'CE' | 'PE'; rank: number
}> = ({ strike, oi, ltp, iv, buildup, type, rank }) => {
  const buildupColors: Record<string, string> = {
    'Long Build Up':  'text-emerald-400',
    'Short Build Up': 'text-rose-400',
    'Short Covering': 'text-sky-400',
    'Long Unwinding': 'text-amber-400',
  };
  return (
    <div className={cn("flex items-center justify-between p-3 rounded-xl border transition-all",
      rank === 0 ? (type === 'CE' ? 'bg-rose-500/5 border-rose-500/20' : 'bg-emerald-500/5 border-emerald-500/20')
                : 'glass-strong border-slate-800/30')}>
      <div className="flex items-center gap-2.5">
        <span className={cn("text-[12px] font-bold w-4 text-center", rank === 0 ? (type === 'CE' ? 'text-rose-400' : 'text-emerald-400') : 'text-slate-400')}>
          #{rank + 1}
        </span>
        <div>
          <div className="flex items-center gap-1.5">
            <span className={cn("text-[11px] font-bold px-1.5 py-0.5 rounded sentence",
              type === 'CE' ? 'bg-emerald-500/10 text-emerald-400' : 'bg-rose-500/10 text-rose-400')}>
              {type}
            </span>
            <span className="text-xs font-bold text-ink">₹{strike.toLocaleString('en-IN')}</span>
            {rank === 0 && (
              <span className={cn("text-[11px] font-bold sentence px-1 py-0.5 rounded",
                type === 'CE' ? 'bg-rose-500/15 text-rose-400' : 'bg-emerald-500/15 text-emerald-400')}>
                {type === 'CE' ? 'Resistance' : 'Support'}
              </span>
            )}
          </div>
          {buildup && (
            <p className={cn("text-[11px] font-bold mt-0.5", buildupColors[buildup] || 'text-slate-400')}>{buildup}</p>
          )}
        </div>
      </div>
      <div className="text-right">
        <p className="text-[12.5px] font-bold text-ink tabular-nums">₹{ltp.toLocaleString('en-IN', { maximumFractionDigits: 1 })}</p>
        <div className="flex gap-2 justify-end mt-0.5">
          <span className="text-[11px] font-bold text-slate-400">OI: {oi >= 1e6 ? `${(oi / 1e6).toFixed(1)}M` : `${(oi / 1000).toFixed(0)}K`}</span>
          {iv != null && <span className="text-[11px] font-bold text-amber-500">IV: {iv.toFixed(1)}%</span>}
        </div>
      </div>
    </div>
  );
};

// ── Main Component ──────────────────────────────────────────────────────────
const IndexFnoOverview: React.FC<IndexFnoOverviewProps> = ({ symbol }) => {
  const fnoSymbol = toFnoSymbol(symbol);
  const instType = INDEX_SYMBOLS.has(fnoSymbol) ? 'index' : 'stock';

  // Horizon (expiry) selector -- undefined = nearest, matching the backend default.
  const [selectedExpiry, setSelectedExpiry] = useState<string | undefined>(undefined);
  useEffect(() => { setSelectedExpiry(undefined); }, [fnoSymbol]);
  const { data: expiries } = trpc.getFnoAvailableExpiries.useQuery({ symbol: fnoSymbol });

  // Per-symbol option-chain summary -- works for any F&O symbol (previously the PCR/IV-skew/
  // key-strikes cards below only ever populated for NIFTY; see getFnoOptionChainSummary).
  const { data: analysis, isLoading: lAnalysis } = trpc.getFnoOptionChainSummary.useQuery({ symbol: fnoSymbol, expiry: selectedExpiry }, { refetchInterval: marketHoursRefetchInterval(10000) });
  const { data: futData,  isLoading: lFut }  = trpc.getTrendlyneFnoScanners.useQuery({ mtype: 'futures', screenType: 'most-active-contract', instType }, { refetchInterval: marketHoursRefetchInterval(10000) });

  const futRows = useMemo(() => (futData?.tableData || []).filter((r: any[]) => r[0]?.name === fnoSymbol), [futData, fnoSymbol]);

  if (lFut || lAnalysis) return <div className="h-64 glass animate-pulse rounded-3xl" />;

  if (!analysis && !futRows.length) {
    return (
      <div className="p-8 text-center v1-card">
        <AlertTriangle className="w-6 h-6 text-slate-300 mx-auto mb-3" />
        <p className="text-[12px] font-bold text-slate-400 font-display sentence">No F&O data available for {fnoSymbol}</p>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {/* Horizon (expiry) selector -- each expiry is a distinct positioning horizon: nearest
          reflects immediate sentiment, further ones reflect longer-dated hedging/rollover. */}
      {expiries && expiries.length > 1 && (
        <div className="flex items-center gap-2 flex-wrap">
          <span className="text-[11px] font-bold text-slate-400 font-display sentence">Horizon:</span>
          {expiries.map((exp, i) => {
            const active = (selectedExpiry ?? expiries[0]) === exp;
            return (
              <button key={exp} onClick={() => setSelectedExpiry(exp)}
                className={cn("px-2.5 py-1 rounded-lg text-[11px] font-bold font-display transition-all sentence",
                  active ? "bg-indigo-500/20 text-indigo-300 border border-indigo-500/40" : "bg-slate-900/40 text-slate-400 border border-slate-800/50 hover:text-slate-200")}>
                {exp}{i === 0 ? ' · Near' : ''}
              </button>
            );
          })}
        </div>
      )}

      {/* Max Pain / ATM / Spot strip */}
      {analysis && (analysis.maxPain != null || analysis.atm != null || analysis.spot != null) && (
        <div className="flex items-center gap-6 px-5 py-3 glass-strong border border-slate-800/50 rounded-2xl">
          {analysis.spot != null && (
            <div><p className="text-[11px] font-bold text-slate-400 sentence">Spot</p><p className="text-sm font-bold text-ink tabular-nums">₹{analysis.spot.toLocaleString('en-IN')}</p></div>
          )}
          {analysis.maxPain != null && (
            <div><p className="text-[11px] font-bold text-slate-400 sentence"><TermText>Max Pain</TermText></p><p className="text-sm font-bold text-amber-400 tabular-nums">₹{analysis.maxPain.toLocaleString('en-IN')}</p></div>
          )}
          {analysis.atm != null && (
            <div><p className="text-[11px] font-bold text-slate-400 sentence">ATM Strike</p><p className="text-sm font-bold text-ink tabular-nums">₹{analysis.atm.toLocaleString('en-IN')}</p></div>
          )}
          <div className="ml-auto"><p className="text-[11px] font-bold text-slate-400 sentence">Expiry</p><p className="text-sm font-bold text-ink tabular-nums">{analysis.expiry}</p></div>
        </div>
      )}

      {/* PCR + IV Skew row */}
      {analysis && analysis.pcr != null && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <PCRGauge pcr={analysis.pcr} />
          <IVSkewWidget callIV={analysis.avgCallIV} putIV={analysis.avgPutIV} skew={analysis.ivSkew} />
        </div>
      )}

      {/* Key strikes: resistance + support */}
      {analysis && (analysis.top3Calls.length > 0 || analysis.top3Puts.length > 0) && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <Card title={`${fnoSymbol} — Call OI (Resistance Zones)`} icon={AlertTriangle}>
            <div className="space-y-2 pt-2">
              {analysis.top3Calls.length === 0 ? (
                <p className="text-[12px] font-bold text-slate-400 text-center py-4 sentence">No call data</p>
              ) : analysis.top3Calls.map((c, i) => (
                <StrikeRow key={c.strike} strike={c.strike} oi={c.oi} ltp={c.ltp} iv={c.iv} buildup={c.buildup} type="CE" rank={i} />
              ))}
              {analysis.top3Calls[0] && (
                <p className="text-[12px] text-slate-400 font-bold font-display pt-1 sentence">
                  Max call OI at ₹{analysis.top3Calls[0].strike.toLocaleString('en-IN')} — writers defending this level. Breakout above = short-squeeze rally.
                </p>
              )}
            </div>
          </Card>

          <Card title={`${fnoSymbol} — Put OI (Support Zones)`} icon={ShieldCheck}>
            <div className="space-y-2 pt-2">
              {analysis.top3Puts.length === 0 ? (
                <p className="text-[12px] font-bold text-slate-400 text-center py-4 sentence">No put data</p>
              ) : analysis.top3Puts.map((p, i) => (
                <StrikeRow key={p.strike} strike={p.strike} oi={p.oi} ltp={p.ltp} iv={p.iv} buildup={p.buildup} type="PE" rank={i} />
              ))}
              {analysis.top3Puts[0] && (
                <p className="text-[12px] text-slate-400 font-bold font-display pt-1 sentence">
                  Max put OI at ₹{analysis.top3Puts[0].strike.toLocaleString('en-IN')} — put writers providing a strong floor. Break below = delta hedging cascade.
                </p>
              )}
            </div>
          </Card>
        </div>
      )}

      {/* Futures contracts */}
      {futRows.length > 0 && (
        <Card title={`${fnoSymbol} Active Futures`} icon={Activity}>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 pt-2">
            {futRows.slice(0, 3).map((row: any[], idx: number) => {
              const cb = row[0]?.callbackinfo || {};
              const expiry = cb.expiry || '';
              // Use first numeric values after stock object
              const ltp    = typeof row[1] === 'number' ? row[1] : null;
              const dayChg = typeof row[2] === 'number' ? row[2] : (typeof row[3] === 'number' ? row[3] : null);
              // Find OI — scan for the largest number > 1000 that isn't TTV
              const oi     = typeof row[6] === 'number' ? row[6] : (typeof row[7] === 'number' ? row[7] : null);
              const oiChg  = typeof row[7] === 'number' && oi === row[6] ? row[7] : (typeof row[8] === 'number' ? row[8] : null);
              const buildup = getBuildup(row);
              const buildupColors: Record<string, string> = {
                'Long Build Up': 'text-emerald-400', 'Short Build Up': 'text-rose-400',
                'Short Covering': 'text-sky-400', 'Long Unwinding': 'text-amber-400',
              };
              return (
                <div key={idx} className="p-4 glass-strong border border-slate-800/50 rounded-2xl hover:border-blue-500/30 transition-all">
                  <div className="flex items-center gap-2 mb-2">
                    <Clock className="w-3 h-3 text-slate-400" />
                    <span className="text-[12px] font-bold text-slate-400 font-display sentence">{expiry || `Contract ${idx + 1}`}</span>
                  </div>
                  <p className="text-2xl font-bold text-ink tabular-nums leading-none">
                    {ltp != null ? `₹${ltp.toLocaleString('en-IN', { maximumFractionDigits: 2 })}` : '—'}
                  </p>
                  <div className="flex items-center justify-between mt-2">
                    {dayChg != null && (
                      <span className={cn("text-sm font-bold", dayChg >= 0 ? 'text-emerald-400' : 'text-rose-400')}>
                        {dayChg >= 0 ? '+' : ''}{dayChg.toFixed(2)}%
                      </span>
                    )}
                    {oiChg != null && (
                      <span className={cn("text-[12px] font-bold font-display sentence", oiChg >= 0 ? 'text-emerald-500' : 'text-rose-500')}>
                        OI {oiChg >= 0 ? '+' : ''}{oiChg.toFixed(1)}%
                      </span>
                    )}
                  </div>
                  {buildup && (
                    <p className={cn("text-[11px] font-bold font-display mt-2 sentence", buildupColors[buildup] || 'text-slate-400')}>
                      ● {buildup}
                    </p>
                  )}
                </div>
              );
            })}
          </div>
        </Card>
      )}

      {/* OI flow summary */}
      {analysis && (
        <div className="v1-card p-5">
          <div className="flex items-center gap-2 mb-3">
            <Zap className="w-3.5 h-3.5 text-amber-400" />
            <h4 className="text-[12px] font-bold text-amber-400 font-display sentence">OI Intelligence Summary — {fnoSymbol}</h4>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mb-4">
            <div>
              <p className="text-[11px] font-bold text-slate-400 sentence"><TermText>Total Call OI</TermText></p>
              <p className="text-sm font-bold text-emerald-400 tabular-nums">
                {analysis.callTotalOI >= 1e6 ? `${(analysis.callTotalOI / 1e6).toFixed(2)}M` : `${(analysis.callTotalOI / 1000).toFixed(0)}K`}
              </p>
            </div>
            <div>
              <p className="text-[11px] font-bold text-slate-400 sentence"><TermText>Total Put OI</TermText></p>
              <p className="text-sm font-bold text-rose-400 tabular-nums">
                {analysis.putTotalOI >= 1e6 ? `${(analysis.putTotalOI / 1e6).toFixed(2)}M` : `${(analysis.putTotalOI / 1000).toFixed(0)}K`}
              </p>
            </div>
            <div>
              <p className="text-[11px] font-bold text-slate-400 sentence">Key Resistance</p>
              <p className="text-sm font-bold text-ink tabular-nums">
                {analysis.top3Calls[0] ? `₹${analysis.top3Calls[0].strike.toLocaleString('en-IN')}` : '—'}
              </p>
            </div>
            <div>
              <p className="text-[11px] font-bold text-slate-400 sentence">Key Support</p>
              <p className="text-sm font-bold text-ink tabular-nums">
                {analysis.top3Puts[0] ? `₹${analysis.top3Puts[0].strike.toLocaleString('en-IN')}` : '—'}
              </p>
            </div>
          </div>
          <div className="space-y-1.5">
            {/* OI bar: put vs call */}
            <div className="flex items-center gap-2">
              <span className="text-[11px] font-bold text-rose-400 w-8">Put</span>
              <div className="flex-1 h-2 bg-slate-800 rounded-full overflow-hidden flex flex-row-reverse">
                <div className="h-full bg-rose-500 rounded-full transition-all"
                  style={{ width: `${analysis.putTotalOI / Math.max(analysis.callTotalOI + analysis.putTotalOI, 1) * 100}%` }} />
              </div>
              <span className="text-[11px] font-bold text-slate-400 w-12 text-right">
                {(analysis.putTotalOI / Math.max(analysis.callTotalOI + analysis.putTotalOI, 1) * 100).toFixed(0)}%
              </span>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-[11px] font-bold text-emerald-400 w-8">Call</span>
              <div className="flex-1 h-2 bg-slate-800 rounded-full overflow-hidden">
                <div className="h-full bg-emerald-500 rounded-full transition-all"
                  style={{ width: `${analysis.callTotalOI / Math.max(analysis.callTotalOI + analysis.putTotalOI, 1) * 100}%` }} />
              </div>
              <span className="text-[11px] font-bold text-slate-400 w-12 text-right">
                {(analysis.callTotalOI / Math.max(analysis.callTotalOI + analysis.putTotalOI, 1) * 100).toFixed(0)}%
              </span>
            </div>
          </div>
          {analysis.pcr != null && (
            <p className="text-[12px] text-slate-400 font-bold font-display mt-3 sentence">
              {analysis.pcr > 1.2
                ? `PCR of ${analysis.pcr.toFixed(2)} indicates put-heavy positioning — market views current levels as support. Options traders are net bullish via put writing.`
                : analysis.pcr < 0.8
                ? `PCR of ${analysis.pcr.toFixed(2)} indicates call-heavy positioning — participants hedging upside risk or expressing bearish views via call buying.`
                : `PCR of ${analysis.pcr.toFixed(2)} reflects balanced positioning — no dominant directional bias detected at current levels.`}
            </p>
          )}
        </div>
      )}
    </div>
  );
};

export default IndexFnoOverview;
