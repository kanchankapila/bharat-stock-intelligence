import { ResponsiveContainer, ComposedChart, Line, XAxis, YAxis, Tooltip, ReferenceLine, CartesianGrid, BarChart, Bar, Cell } from 'recharts';
import { trpc } from '../lib/trpc';
import { relativeFromNow } from '../lib/timeFormat';
import { deriveCallState, type ForwardTier, type ForwardTestReport, type PlanLedger } from '../lib/callState';

// Evidence sections for /signal-report-card (spec 2026-10-08 section 2.D). Daily data: no polling.
const DAILY = { staleTime: 30 * 60_000, refetchOnWindowFocus: false } as const;
const num = (x: number | null | undefined, d = 3) => (x == null || !Number.isFinite(x) ? 'n/a' : x.toFixed(d));
const pctTxt = (x: number | null | undefined, d = 1) => (x == null || !Number.isFinite(x) ? 'n/a' : `${(x * 100).toFixed(d)}%`);

export function ForwardTestPanel() {
  const { data, isError } = trpc.getEdgeStatus.useQuery(undefined, DAILY);
  const ft = data?.forwardTest as ForwardTestReport | null | undefined;
  const block = ft?.blocks?.forward;
  // Rows without `side` are the superseded v1 Buy-only shape; they are not shown as trades.
  const trades = Object.entries(block?.trade_profitability ?? {}).filter(([, t]) => t.side != null);
  const call = deriveCallState(ft);
  return (
    <section className="v1-card p-4 space-y-3" aria-label="Forward test">
      <div>
        <h2 className="v1-title-section">Forward test (frozen protocol)</h2>
        <p className="text-[12.5px] text-slate-400 mt-1">
          Source: app_settings forward_test_report{ft?.protocol_hash ? ` · protocol hash ${ft.protocol_hash}` : ''}
          {block ? ` · since ${block.since} · ${block.sessions ?? 0} sessions · ${block.calls ?? 0} calls` : ''}
          {data?.forwardTestAsOf ? ` · as of ${relativeFromNow(data.forwardTestAsOf)}` : ''}.
          Entry next open, fixed 0.25% cost per side, exits N sessions later at the open; these rows measure beating the
          equal-weight liquid ranked universe, not the fraction of trades with positive P&L. A tier needs
          {' '}{data?.minIndependentWindows ?? 20} independent windows (dates / horizon) before its verdict is evidence.
          The published row grades Buy/Strong Buy calls against the universe; the trade table below grades Buy and Sell calls as trades.
        </p>
        <p className="text-[12.5px] text-amber-300 mt-1">{call.message}</p>
      </div>
      {isError && <div className="text-rose-400 text-sm" role="alert">Could not load the forward test.</div>}
      {!isError && !block && <div className="text-slate-500 text-sm">No forward-test report has been persisted yet.</div>}
      {block && Object.entries(block.tiers ?? {}).map(([hz, rows]) => (
        <div key={hz} className="overflow-x-auto">
          <div className="text-[12.5px] text-slate-300 mb-1">
            Horizon {hz} sessions
            {data?.calendarBlockedUntil?.[hz] ? ` · calendar-blocked until about ${data.calendarBlockedUntil[hz]} (weekdays; holidays push it later)` : ''}
          </div>
          <table className="w-full text-[12.5px] tabular-nums">
            <thead className="text-slate-500">
              <tr>{['Tier (top %)', 'Dates', 'Independent windows', 'Beat-universe rate', 'Random-pick beat rate', 'Lift ±95%', 'Excess after cost', 't', 'Verdict'].map(h =>
                <th key={h} scope="col" className="text-left font-normal px-1.5 py-1">{h}</th>)}</tr>
            </thead>
            <tbody>
              {(rows as ForwardTier[]).map((r: any) => (
                <tr key={String(r.tier)} className="border-t border-slate-800 text-slate-300">
                  <td className="px-1.5 py-1">{r.tier === 'published' ? 'published' : `${r.coverage_pct}%`}</td>
                  <td className="px-1.5 py-1">{r.dates}</td>
                  <td className="px-1.5 py-1">{num(r.eff_dates, 1)}</td>
                  <td className="px-1.5 py-1">{pctTxt(r.hit_rate)}</td>
                  <td className="px-1.5 py-1">{pctTxt(r.base_hit)}</td>
                  <td className="px-1.5 py-1">{r.hit_lift == null ? 'n/a' : `${pctTxt(r.hit_lift)} ± ${pctTxt(r.hit_ci95)}`}</td>
                  <td className="px-1.5 py-1">{r.mean_excess_pct == null ? 'n/a' : `${num(r.mean_excess_pct, 2)}%`}</td>
                  <td className="px-1.5 py-1">{num(r.t_eff, 2)}</td>
                  <td className={r.verdict === 'EDGE' ? 'px-1.5 py-1 text-emerald-400' : r.verdict === 'NEGATIVE' ? 'px-1.5 py-1 text-rose-400' : 'px-1.5 py-1 text-slate-400'}>{r.verdict}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ))}
      {block && trades.length > 0 && (
        <div className="overflow-x-auto">
          <h3 className="text-[13px] font-semibold text-slate-200">Published calls as trades · win rate after costs</h3>
          <p className="text-[12px] text-slate-500 mt-1">
            One trade per entry into the call (a name that stays Buy for 21 sessions is one position). Buy/Strong Buy: long
            from the next open, exit at the open N sessions later, 0.25% per side. Sell/Strong Sell: intraday short sale, sold
            at the next open and bought back at that session's close, 0.09% per side; it wins when the price falls. A win is a
            net return above zero. The random-pick rate is the same trade on every liquid ranked name on the same dates, so
            lift is skill above chance; a lift inside its ± interval is not an edge. Only EQ-series names count as shorts
            (trade-to-trade and SME series cannot be squared off intraday). Recorded prices, not broker fills; dividends excluded.
          </p>
          <table className="w-full text-[12.5px] tabular-nums mt-2">
            <thead className="text-slate-500">
              <tr>{['Trade', 'Trades', 'Win rate', 'Random-pick win rate', 'Lift', 'Avg win', 'Avg loss', 'Profit factor', 'Avg net / trade', 'Independent windows'].map(h =>
                <th key={h} scope="col" className="text-left font-normal px-1.5 py-1">{h}</th>)}</tr>
            </thead>
            <tbody>
              {trades.map(([key, t]) => (
                <tr key={key} className={`border-t border-slate-800 ${t.low_data ? 'text-slate-500' : 'text-slate-300'}`}>
                  <td className="px-1.5 py-1">{t.side === 'short' ? 'Sell → intraday short' : `Buy → long ${t.horizon}`}</td>
                  <td className="px-1.5 py-1">{t.trades}</td>
                  <td className="px-1.5 py-1">{pctTxt(t.win_rate)}</td>
                  <td className="px-1.5 py-1">{pctTxt(t.base_win_rate)}</td>
                  <td className="px-1.5 py-1">{t.win_rate_lift == null ? 'n/a' : `${t.win_rate_lift >= 0 ? '+' : ''}${pctTxt(t.win_rate_lift)}${t.win_rate_lift_ci95 == null ? '' : ` ± ${pctTxt(t.win_rate_lift_ci95)}`}`}</td>
                  <td className="px-1.5 py-1">{t.avg_win_pct == null ? 'n/a' : `${num(t.avg_win_pct, 2)}%`}</td>
                  <td className="px-1.5 py-1">{t.avg_loss_pct == null ? 'n/a' : `${num(t.avg_loss_pct, 2)}%`}</td>
                  <td className="px-1.5 py-1">{num(t.profit_factor, 2)}</td>
                  <td className={`px-1.5 py-1 ${t.low_data ? '' : (t.avg_net_return_pct ?? 0) > 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                    {t.avg_net_return_pct == null ? 'n/a' : `${num(t.avg_net_return_pct, 2)}%`}
                  </td>
                  <td className="px-1.5 py-1">{num(t.eff_dates, 1)}{t.low_data ? ' · low data' : ''}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {block && trades.length === 0 && (
        <div className="text-[12.5px] text-amber-300">Trade win rates appear after the nightly report runs with the trade protocol.</div>
      )}
    </section>
  );
}

const WINDOW: Record<string, string> = { INTRADAY: 'Intraday · 1 session', SWING: 'Swing · 5 sessions', POSITIONAL: 'Positional · 15 sessions', ALL: 'All' };
const REASON: Record<string, [string, string]> = {
  TARGET: ['Target reached', 'text-emerald-400'], STOP: ['Stop reached', 'text-rose-400'], TIME: ['Time ran out', 'text-slate-400'],
};
const signed = (x: number | null | undefined) => (x == null ? 'n/a' : `${x > 0 ? '+' : ''}${x.toFixed(2)}%`);

export function PlanLedgerPanel() {
  const { data, isError } = trpc.getEdgeStatus.useQuery(undefined, DAILY);
  const led = data?.planLedger as PlanLedger | null | undefined;
  const th = 'text-left font-normal px-1.5 py-1';
  const td = 'px-1.5 py-1';
  return (
    <section className="v1-card p-4 space-y-3" aria-label="Closed picks">
      <div>
        <h2 className="v1-title-section">Published Buys closed at stop or target</h2>
        <p className="text-[12.5px] text-slate-400 mt-1">
          Each Buy or Strong Buy is bought at the next open and closed at its stop or its target, whichever is reached first, or at the
          last close of its holding period. A stock published again while its position is open is the same trade.
          {led ? ` Since ${led.since}, prices through ${led.prices_through ?? 'n/a'}, ${led.cost_round_trip_pct.toFixed(2)}% round-trip cost.` : ''}
        </p>
        <p className="text-[12.5px] text-slate-500 mt-1">
          The win rate waits until a trade's whole holding period has passed, even when it closed early; otherwise it would mostly show
          whichever level sits nearer. The random pick is a ranked stock bought the same morning with an equally wide stop and target.
          If one day touches both levels, it counts as the stop. Recorded prices, not broker fills.
        </p>
      </div>
      {isError && <div className="text-rose-400 text-sm" role="alert">Could not load the closed picks.</div>}
      {!isError && !led && <div className="text-slate-500 text-sm">The nightly run has not closed any picks yet.</div>}
      {led && (
        <div className="overflow-x-auto">
          <table className="w-full text-[12.5px] tabular-nums">
            <thead className="text-slate-500">
              <tr>{['Holding period', 'Open now', 'Closed', 'Counted trades', 'Win rate', 'Random-pick win rate', 'Lift ±95%', 'Target / stop / time', 'Avg net / trade', 'Random avg net', 'Independent windows'].map(h =>
                <th key={h} scope="col" className={th}>{h}</th>)}</tr>
            </thead>
            <tbody>
              {['INTRADAY', 'SWING', 'POSITIONAL', 'ALL'].filter(k => led.summary[k]).map(k => {
                const s = led.summary[k];
                return (
                  <tr key={k} className={`border-t border-slate-800 ${s.low_data ? 'text-slate-400' : 'text-slate-200'}`}>
                    <td className={td}>{WINDOW[k]}</td>
                    <td className={td}>{s.open}</td>
                    <td className={td}>{s.closed}</td>
                    <td className={td}>{s.trades}</td>
                    <td className={td}>{pctTxt(s.win_rate)}</td>
                    <td className={td}>{pctTxt(s.base_win_rate)}</td>
                    <td className={td}>{s.win_rate_lift == null ? 'n/a' : `${s.win_rate_lift > 0 ? '+' : ''}${pctTxt(s.win_rate_lift)}${s.win_rate_lift_ci95 == null ? '' : ` ± ${pctTxt(s.win_rate_lift_ci95)}`}`}</td>
                    <td className={td}>{s.target} / {s.stop} / {s.time}</td>
                    <td className={td}>{signed(s.avg_net_pct)}</td>
                    <td className={td}>{signed(s.base_avg_net_pct)}</td>
                    <td className={td}>{num(s.eff_dates, 1)}{s.low_data ? ' · too few to judge' : ''}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {led && led.recent_closed.length > 0 && (
        <details>
          <summary className="cursor-pointer text-[13px] font-semibold text-slate-200">Last {led.recent_closed.length} closed picks</summary>
          <div className="overflow-x-auto">
            <table className="w-full text-[12.5px] tabular-nums mt-2">
              <thead className="text-slate-500">
                <tr>{['Stock', 'Bought', 'Closed', 'Why', 'Entry', 'Exit', 'Net'].map(h => <th key={h} scope="col" className={th}>{h}</th>)}</tr>
              </thead>
              <tbody>
                {led.recent_closed.map(p => (
                  <tr key={`${p.symbol}-${p.opened}`} className="border-t border-slate-800 text-slate-300">
                    <td className={`${td} font-semibold text-ink`}>{p.symbol}</td>
                    <td className={td}>{p.opened}</td>
                    <td className={td}>{p.closed}</td>
                    <td className={`${td} ${REASON[p.reason ?? 'TIME'][1]}`}>{REASON[p.reason ?? 'TIME'][0]}</td>
                    <td className={td}>₹{p.entry.toFixed(2)}</td>
                    <td className={td}>{p.exit == null ? 'n/a' : `₹${p.exit.toFixed(2)}`}</td>
                    <td className={td}>{signed(p.net_pct)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}
    </section>
  );
}

export function ReliabilityPanel() {
  const { data, isError } = trpc.getReliabilityCurve.useQuery(undefined, DAILY);
  if (isError) return <section className="v1-card p-4 text-rose-400 text-sm" role="alert">Could not load the reliability curve.</section>;
  if (!data) return null;
  const cost = data.roundTripCostPct;
  const pts = data.bins.map((b: any) => ({ ...b, predictedPct: b.predicted * 100, realisedPct: b.realised * 100 }));
  const dec = data.deciles.map((d: any) => ({ ...d, net: d.mean_return_pct - cost }));
  return (
    <section className="v1-card p-4 space-y-4" aria-label="Reliability">
      <div>
        <h2 className="v1-title-section">Resolver-label probability: predicted vs realised WIN rate</h2>
        <p className="text-[12.5px] text-slate-400 mt-1">
          Brier {num(data.brier)} · base rate {pctTxt(data.baseRate)} · n {data.n} decisive outcomes (WIN vs LOSS/STOP_LOSS; flat
          NEUTRAL exits left out) over {data.dates} signal dates · through {data.asOf ?? 'n/a'}. Source: {data.source}. Overlapping
          5-session windows mean the dates are not independent. Unified scores elsewhere are ranks, not probabilities.
        </p>
      </div>
      <div className="h-56">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={pts} margin={{ top: 8, right: 12, bottom: 8, left: 0 }}>
            <CartesianGrid stroke="#dde5e9" />
            <XAxis dataKey="predictedPct" type="number" domain={[0, 100]} unit="%" tick={{ fontSize: 12, fill: '#4a5a65' }} />
            <YAxis domain={[0, 100]} unit="%" tick={{ fontSize: 12, fill: '#4a5a65' }} />
            <Tooltip formatter={(v: any) => `${Number(v).toFixed(1)}%`} />
            <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 100, y: 100 }]} stroke="#5f6e78" strokeDasharray="4 4" />
            {data.baseRate != null && <ReferenceLine y={data.baseRate * 100} stroke="#9a620f" strokeDasharray="3 3" />}
            <Line dataKey="realisedPct" name="realised" stroke="#2f6ea3" dot />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <table className="w-full text-[12.5px] tabular-nums">
        <caption className="sr-only">Predicted vs realised hit rate by probability bin</caption>
        <thead className="text-slate-500"><tr>{['Bin', 'Predicted', 'Realised', 'n', 'Dates'].map(h => <th key={h} scope="col" className="text-left font-normal px-1.5">{h}</th>)}</tr></thead>
        <tbody>{pts.map((b: any) => (
          <tr key={b.bin} className="border-t border-slate-800 text-slate-300">
            <td className="px-1.5">{(b.lo * 100).toFixed(0)}-{(b.hi * 100).toFixed(0)}%</td>
            <td className="px-1.5">{pctTxt(b.predicted)}</td><td className="px-1.5">{pctTxt(b.realised)}</td>
            <td className="px-1.5">{b.n}</td><td className="px-1.5">{b.dates}</td>
          </tr>))}
        </tbody>
      </table>
      <div>
        <h3 className="text-[13px] text-slate-300">Realised 5-session return by calibrated-probability decile</h3>
        <p className="text-[12px] text-slate-500">Mean return per signal, gross and net of a {cost}% round trip; every resolved outcome (NEUTRAL included).</p>
        <div className="h-44">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={dec} margin={{ top: 8, right: 12, bottom: 8, left: 0 }}>
              <CartesianGrid stroke="#dde5e9" />
              <XAxis dataKey="decile" tick={{ fontSize: 12, fill: '#4a5a65' }} />
              <YAxis unit="%" tick={{ fontSize: 12, fill: '#4a5a65' }} />
              <Tooltip formatter={(v: any) => `${Number(v).toFixed(2)}%`} />
              <ReferenceLine y={0} stroke="#5f6e78" />
              <Bar dataKey="net" name="net">{dec.map((d: any) => <Cell key={d.decile} fill={d.net >= 0 ? '#15794c' : '#bd3529'} />)}</Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
        <table className="w-full text-[12.5px] tabular-nums">
          <thead className="text-slate-500"><tr>{['Decile', 'Gross', 'Net', 'n', 'Dates'].map(h => <th key={h} scope="col" className="text-left font-normal px-1.5">{h}</th>)}</tr></thead>
          <tbody>{dec.map((d: any) => (
            <tr key={d.decile} className="border-t border-slate-800 text-slate-300">
              <td className="px-1.5">{d.decile}</td><td className="px-1.5">{d.mean_return_pct.toFixed(2)}%</td>
              <td className="px-1.5">{d.net.toFixed(2)}%</td><td className="px-1.5">{d.n}</td><td className="px-1.5">{d.dates}</td>
            </tr>))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
