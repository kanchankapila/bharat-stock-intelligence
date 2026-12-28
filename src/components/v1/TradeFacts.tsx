import { tradeFactLines, type FactTone } from './tradeFactLines';

const TONE: Record<FactTone, string> = {
  warn: 'v1-text-bearish',
  ok: 'text-slate-300',
  muted: 'text-slate-500',
};

export function TradeFacts({ pick, costPct }: { pick: any; costPct: number | null | undefined }) {
  const lines = tradeFactLines(pick, costPct);
  return (
    <div>
      <div className="font-display text-[11px] font-bold text-slate-500 sentence">Before you trade · facts, not a score</div>
      <dl className="mt-1 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-[12.5px] [&_dt]:text-slate-500 [&_dd]:m-0 [&_dd]:text-right">
        {lines.map(l => (
          <div key={l.key} className="contents" data-fact={l.key} data-tone={l.tone}>
            <dt>{l.label}</dt>
            <dd className={`font-data ${TONE[l.tone]}`}>{l.text}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-1 font-data text-[11px] leading-snug text-slate-600">
        Last daily bar (stock_ohlcv) · NSE ASM/GSM lists (nse_stocks) · median turnover (nse_universe_history) · 20-day volatility (technical_signals) ·
        results calendar (earnings_calendar_snapshots) · results filed (nse_results_filings) · ex-dates and expiry · high-impact bearish headlines (news_sentiment_items)
      </p>
    </div>
  );
}
