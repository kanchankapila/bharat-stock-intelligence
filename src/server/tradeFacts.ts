/**
 * Tradability and risk facts for a published plan: what a trader checks before acting, read from data the
 * platform already stores. Facts only: no score, no probability, and nothing here changes a ranking.
 * Each read is display enrichment, so a failed read leaves its facts null ("not reported"), never drops a pick.
 */
import { dbAll } from './dbAsync';
import { LATEST_COMPLETE_TS_DATE_SQL } from './technicalSignalsDate';

export type CircuitLock = 'UPPER' | 'LOWER';

/** The last session's move against the average liquid stock, and whether results came in the last 20 sessions. */
export interface RiseFacts {
  date: string;
  stockPct: number;
  marketPct: number;
  liquid: boolean;
  recentResults: boolean | null;
  resultsReadTo: string | null;
}

/** The last session's delivered value against the average of the five before it. Information, never a signal. */
export interface DeliveryFacts {
  date: string;
  times: number;
  movePct: number | null;
}

export interface TradeFacts {
  circuitLock: CircuitLock | null;
  lastBarDate: string | null;
  onAsm: boolean | null;
  gsmStage: number | null;
  medianTradedCr: number | null;
  tradedSessions: number | null;
  tradedAsOf: string | null;
  hv20: number | null;
  hvDate: string | null;
  nextResultDate: string | null;
  resultSnapshotDate: string | null;
  rise: RiseFacts | null;
  delivery: DeliveryFacts | null;
}

interface Bar { open: unknown; high: unknown; low: unknown; close: unknown; prev_close: unknown; upper?: unknown; lower?: unknown }

export interface BandState {
  date: string;
  lock: CircuitLock | null;
  /** The day's price band as % from the prior close; null for futures stocks and where no band is stored. */
  upPct: number | null;
  downPct: number | null;
}

const num = (v: unknown): number | null => {
  const x = typeof v === 'string' ? Number(v) : v;
  return typeof x === 'number' && Number.isFinite(x) ? x : null;
};

/**
 * Pure: a close at the exchange's price band is locked at that side. Where no band is stored, a bar that traded at one
 * price beyond the prior close counts. One-price bars alone found 4 of 471 upper-band closes in liquid names since October.
 */
export function circuitLock(bar: Bar): CircuitLock | null {
  const [o, h, l, c, p] = [bar.open, bar.high, bar.low, bar.close, bar.prev_close].map(num);
  const up = num(bar.upper), down = num(bar.lower);
  if (c != null && up && c >= up * 0.9995) return 'UPPER';
  if (c != null && down && c <= down * 1.0005) return 'LOWER';
  if (o == null || h == null || l == null || c == null || p == null) return null;
  if (!(o === h && h === l && l === c)) return null;
  return c > p ? 'UPPER' : c < p ? 'LOWER' : null;
}

/** The latest clean daily bar per symbol (last 15 days) with its lock state (AF-20261117-08). */
export async function fetchCircuitLocks(symbols: string[]): Promise<Map<string, BandState>> {
  const out = new Map<string, BandState>();
  if (!symbols.length) return out;
  const rows = await dbAll<Bar & { symbol: string; date: string }>(`
    SELECT b.*, CASE WHEN COALESCE(s.fno_eligible, 0) = 0 THEN m.upper_circuit END AS upper,
           CASE WHEN COALESCE(s.fno_eligible, 0) = 0 THEN m.lower_circuit END AS lower FROM (
      SELECT symbol, CAST(date AS TEXT) AS date, open, high, low, close,
             lag(close) OVER (PARTITION BY symbol ORDER BY date) AS prev_close,
             row_number() OVER (PARTITION BY symbol ORDER BY date DESC) AS rn
      FROM stock_ohlcv
      WHERE symbol IN (${symbols.map(() => '?').join(',')})
        AND date >= current_date - 15 AND COALESCE(is_suspect, 0) = 0
    ) b
    LEFT JOIN mc_pricefeed_daily m ON m.symbol = b.symbol AND m.date = CAST(b.date AS DATE)
    LEFT JOIN nse_stocks s ON s.symbol = b.symbol
    WHERE rn = 1
  `, symbols);
  for (const r of rows) {
    const p = num(r.prev_close), pct = (band: unknown) => (p && num(band) ? (num(band)! / p - 1) * 100 : null);
    out.set(r.symbol, { date: r.date, lock: circuitLock(r), upPct: pct(r.upper), downPct: pct(r.lower) });
  }
  return out;
}

export async function safe<T>(label: string, read: () => Promise<T[]>): Promise<T[]> {
  try {
    return await read();
  } catch (e) {
    console.warn(`[tradeFacts] ${label} unavailable:`, (e as Error).message);
    return [];
  }
}

/**
 * Same definitions as research/out/edge-diagnosis-20261228/rise_caution.py: the average is over stocks trading Rs 5 cr or
 * more a day (20-session median), one-day moves over 35% are left out, a filing after 15:30 IST counts to the next
 * session, and only a quarter's first filing is its results. No filing on record, or none from anyone for a week,
 * is unknown rather than "no results".
 */
export async function fetchRiseFacts(symbols: string[]): Promise<Map<string, RiseFacts>> {
  if (!symbols.length) return new Map();
  const ph = symbols.map(() => '?').join(',');
  const rows = await safe('rise against the market', () => dbAll<{
    symbol: string; date: string; stock_pct: number; market_pct: number; liquid: boolean; recent_results: boolean | null; read_to: string | null;
  }>(`
    WITH liq AS (
      SELECT symbol FROM (
        SELECT symbol, turnover_lacs, row_number() OVER (PARTITION BY symbol ORDER BY date DESC) AS rn
          FROM nse_universe_history WHERE date >= current_date - 45 AND series IN ('EQ', 'BE')) u
       WHERE rn <= 20 GROUP BY symbol
      HAVING count(*) >= 15 AND percentile_cont(0.5) WITHIN GROUP (ORDER BY turnover_lacs) >= 500),
    bars AS (
      SELECT symbol, date, close / NULLIF(lag(close) OVER (PARTITION BY symbol ORDER BY date), 0) - 1 AS r
        FROM stock_ohlcv WHERE date >= current_date - 15 AND COALESCE(is_suspect, 0) = 0),
    moves AS (SELECT * FROM bars WHERE abs(r) <= 0.35),
    market AS (SELECT date, avg(r) AS r, count(*) AS n FROM moves JOIN liq USING (symbol) GROUP BY date),
    today AS (SELECT date, r FROM market WHERE n >= 0.5 * (SELECT max(n) FROM market) ORDER BY date DESC LIMIT 1),
    before_window AS (
      SELECT DISTINCT date FROM nse_universe_history
       WHERE date >= current_date - 60 AND date <= (SELECT date FROM today) ORDER BY date DESC OFFSET 21 LIMIT 1),
    feed AS (SELECT CAST(max(broadcast_ts) AT TIME ZONE 'Asia/Kolkata' AS date) AS read_to FROM nse_results_filings),
    results AS (
      SELECT symbol, CAST(max(first_ts) AT TIME ZONE 'Asia/Kolkata' + interval '8 hours 30 minutes' AS date) AS last
        FROM (SELECT symbol, min(broadcast_ts) AS first_ts FROM nse_results_filings
               WHERE symbol IN (${ph}) GROUP BY symbol, period_end) q
       GROUP BY symbol)
    SELECT m.symbol, CAST(m.date AS TEXT) AS date, m.r * 100 AS stock_pct, t.r * 100 AS market_pct,
           EXISTS (SELECT 1 FROM liq WHERE liq.symbol = m.symbol) AS liquid,
           CASE WHEN f.read_to >= t.date - 7 THEN res.last > (SELECT date FROM before_window) END AS recent_results,
           CAST(f.read_to AS TEXT) AS read_to
      FROM today t JOIN moves m USING (date) CROSS JOIN feed f LEFT JOIN results res ON res.symbol = m.symbol
     WHERE m.symbol IN (${ph})`, [...symbols, ...symbols]));
  return new Map(rows.map(r => [r.symbol, {
    date: r.date, stockPct: r.stock_pct, marketPct: r.market_pct, liquid: r.liquid,
    recentResults: r.recent_results, resultsReadTo: r.read_to,
  }]));
}

/**
 * Delivered value, not shares, so a split or bonus does not look like a jump. Ordinary (EQ) series only: every share in BE is
 * delivered. A stock with no row for the market's newest session, or any of its five sessions missing a figure, has no entry.
 */
export async function fetchDeliveryJumps(symbols: string[]): Promise<Map<string, { date: string; times: number }>> {
  if (!symbols.length) return new Map();
  const rows = await safe('delivery', () => dbAll<{ symbol: string; date: string; times: number }>(`
    WITH days AS (SELECT DISTINCT date FROM nse_universe_history WHERE date >= current_date - 30 AND series = 'EQ' ORDER BY date DESC LIMIT 6),
    d AS (SELECT symbol, date, deliv_qty * avg_price AS v, date = (SELECT max(date) FROM days) AS last
            FROM nse_universe_history
           WHERE date IN (SELECT date FROM days) AND series = 'EQ' AND deliv_qty > 0 AND avg_price > 0
             AND symbol IN (${symbols.map(() => '?').join(',')}))
    SELECT symbol, CAST(max(date) AS TEXT) AS date,
           CAST(max(v) FILTER (WHERE last) / avg(v) FILTER (WHERE NOT last) AS float8) AS times
      FROM d GROUP BY symbol HAVING count(*) = 6`, symbols));
  return new Map(rows.map(r => [r.symbol, { date: r.date, times: r.times }]));
}

export async function fetchTradeFacts(symbols: string[]): Promise<Map<string, TradeFacts>> {
  const out = new Map<string, TradeFacts>();
  if (!symbols.length) return out;
  const ph = symbols.map(() => '?').join(',');
  const [locks, lists, traded, hv, results, rise, delivery] = await Promise.all([
    fetchCircuitLocks(symbols).catch((e) => {
      console.warn('[tradeFacts] price-band lock unavailable:', (e as Error).message);
      return new Map<string, BandState>();
    }),
    // Current exchange lists, from asm_gsm_fetcher. technical_signals.asm_flag is a daily copy that
    // reads 0 for every name on a day the copy did not run (2026-12-18), so it is not read here.
    safe('surveillance', () => dbAll<{ symbol: string; is_asm: unknown; gsm_stage: unknown }>(
      `SELECT symbol, is_asm, gsm_stage FROM nse_stocks WHERE symbol IN (${ph})`, symbols)),
    // The core-universe measure (core_universe.py): median daily turnover over 90 calendar days.
    safe('traded value', () => dbAll<{ symbol: string; cr: unknown; sessions: unknown; as_of: string }>(`
      SELECT symbol, percentile_cont(0.5) WITHIN GROUP (ORDER BY turnover_lacs) / 100 AS cr,
             count(*) AS sessions, CAST(max(date) AS TEXT) AS as_of
        FROM nse_universe_history
       WHERE symbol IN (${ph}) AND date >= current_date - 90 AND series IN ('EQ', 'BE')
       GROUP BY symbol`, symbols)),
    safe('volatility', () => dbAll<{ symbol: string; hv_20d: unknown; date: string }>(`
      SELECT symbol, hv_20d, CAST(date AS TEXT) AS date FROM technical_signals
       WHERE date = ${LATEST_COMPLETE_TS_DATE_SQL} AND symbol IN (${ph})`, symbols)),
    // Same reading as the ontology metric earnings_next_result_date: the newest calendar snapshot.
    safe('results calendar', () => dbAll<{ symbol: string; snapshot_date: string; next_result_date: string | null }>(`
      WITH latest AS (
        SELECT symbol, max(snapshot_date) AS sd FROM earnings_calendar_snapshots
         WHERE symbol IN (${ph}) AND snapshot_date >= current_date - 14
         GROUP BY symbol)
      SELECT l.symbol, CAST(l.sd AS TEXT) AS snapshot_date,
             (SELECT CAST(min(c.result_date) AS TEXT) FROM earnings_calendar_snapshots c
               WHERE c.symbol = l.symbol AND c.snapshot_date = l.sd AND c.result_date >= current_date) AS next_result_date
        FROM latest l`, symbols)),
    fetchRiseFacts(symbols),
    fetchDeliveryJumps(symbols),
  ]);
  const listBy = new Map(lists.map(r => [r.symbol, r]));
  const tradedBy = new Map(traded.map(r => [r.symbol, r]));
  const hvBy = new Map(hv.map(r => [r.symbol, r]));
  const resBy = new Map(results.map(r => [r.symbol, r]));
  for (const s of symbols) {
    const l = listBy.get(s), t = tradedBy.get(s), v = hvBy.get(s), r = resBy.get(s), k = locks.get(s), up = rise.get(s) ?? null, d = delivery.get(s);
    const cr = num(t?.cr);
    out.set(s, {
      circuitLock: k?.lock ?? null,
      lastBarDate: k?.date ?? null,
      onAsm: l ? num(l.is_asm) === 1 : null,
      gsmStage: l ? (num(l.gsm_stage) ?? 0) : null,
      medianTradedCr: cr == null ? null : Math.round(cr * 10) / 10,
      tradedSessions: num(t?.sessions),
      tradedAsOf: t?.as_of ?? null,
      hv20: num(v?.hv_20d),
      hvDate: v?.date ?? null,
      nextResultDate: r?.next_result_date ?? null,
      resultSnapshotDate: r?.snapshot_date ?? null,
      rise: up,
      delivery: d ? { ...d, movePct: up?.date === d.date ? up.stockPct : null } : null,
    });
  }
  return out;
}
