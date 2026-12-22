/**
 * Tradability and risk facts for a published plan: what a trader checks before acting, read from data the
 * platform already stores. Facts only: no score, no probability, and nothing here changes a ranking.
 * Each read is display enrichment, so a failed read leaves its facts null ("not reported"), never drops a pick.
 */
import { dbAll } from './dbAsync';
import { LATEST_COMPLETE_TS_DATE_SQL } from './technicalSignalsDate';

export type CircuitLock = 'UPPER' | 'LOWER';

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
}

interface Bar { open: unknown; high: unknown; low: unknown; close: unknown; prev_close: unknown }

const num = (v: unknown): number | null => {
  const x = typeof v === 'string' ? Number(v) : v;
  return typeof x === 'number' && Number.isFinite(x) ? x : null;
};

/** Pure: a bar that traded at one price beyond the prior close was locked at that side's price band. */
export function circuitLock(bar: Bar): CircuitLock | null {
  const [o, h, l, c, p] = [bar.open, bar.high, bar.low, bar.close, bar.prev_close].map(num);
  if (o == null || h == null || l == null || c == null || p == null) return null;
  if (!(o === h && h === l && l === c)) return null;
  return c > p ? 'UPPER' : c < p ? 'LOWER' : null;
}

/** The latest clean daily bar per symbol (last 15 days) with its lock state (AF-20261117-08). */
export async function fetchCircuitLocks(symbols: string[]): Promise<Map<string, { date: string; lock: CircuitLock | null }>> {
  const out = new Map<string, { date: string; lock: CircuitLock | null }>();
  if (!symbols.length) return out;
  const rows = await dbAll<Bar & { symbol: string; date: string }>(`
    SELECT symbol, date, open, high, low, close, prev_close FROM (
      SELECT symbol, CAST(date AS TEXT) AS date, open, high, low, close,
             lag(close) OVER (PARTITION BY symbol ORDER BY date) AS prev_close,
             row_number() OVER (PARTITION BY symbol ORDER BY date DESC) AS rn
      FROM stock_ohlcv
      WHERE symbol IN (${symbols.map(() => '?').join(',')})
        AND date >= current_date - 15 AND COALESCE(is_suspect, 0) = 0
    ) b
    WHERE rn = 1
  `, symbols);
  for (const r of rows) out.set(r.symbol, { date: r.date, lock: circuitLock(r) });
  return out;
}

async function safe<T>(label: string, read: () => Promise<T[]>): Promise<T[]> {
  try {
    return await read();
  } catch (e) {
    console.warn(`[tradeFacts] ${label} unavailable:`, (e as Error).message);
    return [];
  }
}

export async function fetchTradeFacts(symbols: string[]): Promise<Map<string, TradeFacts>> {
  const out = new Map<string, TradeFacts>();
  if (!symbols.length) return out;
  const ph = symbols.map(() => '?').join(',');
  const [locks, lists, traded, hv, results] = await Promise.all([
    fetchCircuitLocks(symbols).catch((e) => {
      console.warn('[tradeFacts] price-band lock unavailable:', (e as Error).message);
      return new Map<string, { date: string; lock: CircuitLock | null }>();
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
  ]);
  const listBy = new Map(lists.map(r => [r.symbol, r]));
  const tradedBy = new Map(traded.map(r => [r.symbol, r]));
  const hvBy = new Map(hv.map(r => [r.symbol, r]));
  const resBy = new Map(results.map(r => [r.symbol, r]));
  for (const s of symbols) {
    const l = listBy.get(s), t = tradedBy.get(s), v = hvBy.get(s), r = resBy.get(s), k = locks.get(s);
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
    });
  }
  return out;
}
