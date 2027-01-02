/**
 * Data-quality contract testing
 * =============================
 * jobHeartbeat.ts / jobWatchdog.ts answer "did the job run and exit 0?" — this module
 * answers the harder question: "did it write *correct, complete* data?" Every entry in
 * docs/FETCHER_HEALTH_TRACKER.md (a stub silently returning null for every stock, an
 * empty fetch treated as success, a column collapsing to ~1-3% coverage for three weeks
 * unnoticed) was a job that reported success while its output was wrong or missing. That
 * class of bug is invisible to "did it run" monitoring and was only ever caught by manual
 * one-time audits. These checks make it visible continuously instead.
 *
 * Each check is one cheap read-only aggregate query + a pure evaluate() function, so the
 * evaluation logic (the part worth unit-testing) never touches the DB — see
 * __tests__/dataQualityChecks.test.ts.
 *
 * Results are upserted into data_quality_results (one row per check_id, latest result only
 * — same shape as job_heartbeat) and folded into the existing Telegram watchdog/daily
 * digest in jobWatchdog.ts rather than introducing a second alerting path.
 */
import { dbGet, dbAll, dbRun, dbExec } from './dbAsync';
import { mapWithConcurrency } from './lib/async';
import { withTransientRetry } from './pgClient';
import { PG_TABLES_ANALYZED_SQL, isStatsReset } from './pgStatsRecovery';
import { analyzeScreener } from './screenerSemantics';
import { parsePythonJson } from './parsePythonJson';

export type DataQualityStatus = 'pass' | 'warn' | 'fail' | 'error';

export interface DataQualityCheck {
  id: string;
  label: string;
  category:
    | 'ohlcv' | 'signals' | 'ml' | 'scoring' | 'fundamentals'
    | 'options' | 'flows' | 'outcomes' | 'reference' | 'macro'
    // 'meta' = checks ABOUT the check suite itself (new-failure transitions, unvarying
    // verdicts) rather than about a data table. Added 2026-08-15 with dq-new-failures.
    | 'meta'
    // 'infra' = platform survivability rather than data correctness (backups, disk, deploy
    // drift). Distinct from 'meta' because these are real operational facts, not statements
    // about the checks. Added 2026-08-19 with pg-backup-recency.
    | 'infra';
  critical: boolean;
  sql: string;
  params?: unknown[];
  /** This check asserts a STATIC property of code/schema/data-shape (e.g. "table A's columns
   *  mirror table B's", "no two enum values differ only by case") rather than measuring a
   *  time-varying quantity. Its verdict and detail are therefore legitimately invariant for as
   *  long as the schema is correct, and a regression would change them immediately.
   *
   *  Exists so `dq-uninformative-checks` can tell "reads a frozen input and cannot fail" (the
   *  real defect it hunts) from "asserts an invariant that currently holds" (working as designed).
   *  It is NOT a blanket allowlist: it must be set individually, with the reason in a comment, and
   *  the meta-check prints every flagged id so the set cannot grow silently. Added 2026-09-24
   *  after the first version of that check reported 106 permanently-green monitors -- 78 of them
   *  correct-by-design freshness checks, and 3 of these genuine invariant assertions -- as
   *  "proves nothing". */
  assertsStaticProperty?: true;
  /** For an invariant whose query reads whole tables: the 15-minute sweep reuses a pass younger than this
   *  instead of scanning again. Only a pass is reused, so a failure is still re-read every sweep. */
  reusePassForMs?: number;
  /** Reuse a warning as well, for a scan whose known leftovers stay on warn for weeks. Never a failure. */
  reuseWarning?: true;
  evaluate: (row: Record<string, any> | undefined, now: Date) => { status: DataQualityStatus; detail: string };
}

export interface DataQualityResult {
  id: string;
  label: string;
  category: string;
  critical: boolean;
  status: DataQualityStatus;
  detail: string;
}

// ─── Pure helpers (unit-tested directly) ──────────────────────────────────────

/** Days between `now` and a date/timestamp value from a DB row. Returns null if unparseable/absent
 *  — callers must treat null as "no evidence" (usually itself a failure), never as "0 days stale". */
export function daysStale(value: unknown, now: Date): number | null {
  if (value == null || value === '') return null;
  const d = value instanceof Date ? value : new Date(String(value));
  if (Number.isNaN(d.getTime())) return null;
  return (now.getTime() - d.getTime()) / 86_400_000;
}

/** Like daysStale(), but subtracts weekend (Sat/Sun) calendar days that fall strictly between
 *  the value's date and `now` — for tables that only update on trading days, a flat calendar-day
 *  threshold false-positives every Monday morning purely from the Sat/Sun gap, even though
 *  Friday's data landed correctly and Monday's own pipeline simply hasn't run yet (found
 *  2026-08-03: ohlcv-freshness-coverage/fii-dii-flow-freshness/market-regimes-freshness all
 *  warned "3+ days stale" on a Monday morning check that runs at 08:40 IST, hours before that
 *  day's own stock-refresh/fii-dii-fetcher/regime-detector jobs even fire). Exchange holidays are
 *  subtracted too (AF-20261228-01: after the Friday 2026-12-25 holiday ten healthy tables warned on
 *  Monday); a real multi-weekday outage still accumulates past the threshold undiminished. */
export function tradingDaysStale(value: unknown, now: Date, holidays: ReadonlySet<string> = declaredHolidays): number | null {
  const raw = daysStale(value, now);
  if (raw == null) return raw;
  const then = value instanceof Date ? value : new Date(String(value));
  let closedDays = 0;
  const cursor = new Date(Date.UTC(then.getUTCFullYear(), then.getUTCMonth(), then.getUTCDate()));
  const nowMidnight = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()));
  while (cursor < nowMidnight) {
    cursor.setUTCDate(cursor.getUTCDate() + 1);
    const dow = cursor.getUTCDay();
    if (dow === 0 || dow === 6 || holidays.has(cursor.toISOString().slice(0, 10))) closedDays++;
  }
  return Math.max(0, raw - closedDays);
}

let declaredHolidays: ReadonlySet<string> = new Set();

/** 'derived' rows are left out: they were inferred from missing bars, so an outage could excuse itself. */
export async function loadDeclaredHolidays(): Promise<void> {
  try {
    const rows = await dbAll<{ d: string }>(
      `SELECT date::text AS d FROM market_holidays
        WHERE exchange = 'NSE' AND description NOT LIKE 'derived%' AND date >= CURRENT_DATE - 60`);
    declaredHolidays = new Set(rows.map(r => r.d));
  } catch (err) {
    console.warn('[DQ] market_holidays not read; ages count holidays as trading days:', (err as Error).message);
  }
}

/** Safe ratio; undefined denominator/zero denominator reads as "no data" (0), not divide-by-zero. */
export function safeRatio(numerator: unknown, denominator: unknown): number {
  const n = Number(numerator) || 0;
  const d = Number(denominator) || 0;
  if (d <= 0) return 0;
  return n / d;
}

/**
 * AF-20261117-17: fail when the frozen forward test's as-published Buy row reads NEGATIVE
 * (forward_test_report.py: t_eff <= -2 over independent windows), warn on NO EDGE once the
 * harness says the sample is reliable. LOW-DATA passes with the sample size in the detail.
 */
export function evaluateChallengerGate(raw: unknown, stale: number | null): { status: DataQualityStatus; detail: string } {
  if (stale == null) return { status: 'warn', detail: 'No ranker_challenger_gate snapshot yet - run ranker_challenger_gate.py --persist (ml-nightly-extras does this nightly)' };
  if (stale > 6) return { status: 'fail', detail: `ranker_challenger_gate snapshot is ${fmtDays(stale)} old - challengers are no longer being graded` };
  const g = parsePythonJson<{ status?: string; candidates?: string[]; arms?: Record<string, { verdict?: string }> }>(raw as string);
  if (!g) return { status: 'warn', detail: 'ranker_challenger_gate snapshot is unreadable' };
  if (g.status === 'INVALID') {
    return { status: 'fail', detail: 'Gate INVALID: the shuffled-score control read as better than the published ranking - fix the test before trusting any arm' };
  }
  const verdicts = Object.entries(g.arms ?? {}).map(([a, r]) => `${a} ${r?.verdict ?? 'n/a'}`).join(', ');
  if (g.candidates?.length) {
    return { status: 'warn', detail: `Promotion candidate(s) awaiting an owner decision: ${g.candidates.join(', ')} (${verdicts})` };
  }
  return { status: 'pass', detail: verdicts || 'no arms graded' };
}

export function evaluateForwardTestDecay(raw: unknown): { status: DataQualityStatus; detail: string } {
  let row: Record<string, unknown> | undefined;
  try {
    const report = parsePythonJson<{ blocks?: { forward?: { tiers?: Record<string, unknown> } } }>(raw as string);
    const tier = report?.blocks?.forward?.tiers?.['5'];
    row = Array.isArray(tier) ? tier.find((r: any) => r?.tier === 'published') : undefined;
  } catch {
    row = undefined;
  }
  if (!row) return { status: 'warn', detail: 'No as-published 5-session row in forward_test_report yet' };
  const n = (v: unknown, dp: number) => (Number.isFinite(Number(v)) && v != null ? Number(v).toFixed(dp) : 'n/a');
  const detail = `verdict ${row.verdict ?? 'n/a'}: net excess ${n(row.mean_excess_pct, 2)}%/5d after costs, ` +
    `t_eff ${n(row.t_eff, 2)}, ${n(row.eff_dates, 1)} independent windows`;
  if (row.verdict === 'NEGATIVE') {
    return { status: 'fail', detail: `Published Buys are underperforming the universe — ${detail}. Review before trusting the ranker.` };
  }
  if (row.verdict === 'NO EDGE') return { status: 'warn', detail };
  return { status: 'pass', detail };
}

function fmtDays(d: number | null): string {
  if (d == null) return 'unknown';
  return `${d.toFixed(1)}d`;
}

// ─── Registry ──────────────────────────────────────────────────────────────
// Thresholds are deliberately loose (generous grace for weekends/holidays, no NSE
// calendar dependency) — the goal is to catch multi-day silent breakage, not to be a
// precise SLA monitor (jobHeartbeat/JOB_REGISTRY already do cron-aware lateness).

// ─── Generic freshness-check factory ──────────────────────────────────────────
// MANDATE (see CLAUDE.md "General Rules"): every live datasource fetcher writes to a table
// with its own date/timestamp column — adding one entry to TABLE_FRESHNESS_CHECKS below is the
// required way to get that table monitored. This exists because dataQualityChecks.ts started
// with ~25 hand-written checks covering only a fraction of the ~140 DB-writing Python fetchers
// in this codebase (found 2026-08-03, in response to a user request to cover "all live
// datasources") — most fetchers had NO freshness monitoring at all, so a silently-broken one
// (see mf_sector_allocation below, found empty by this very audit) looked identical to a
// healthy one in every dashboard. A declarative registry + one factory function means adding
// a check for a new datasource is a single config object, not a hand-rolled SQL+evaluate()
// block — the friction that made this mandate hard to honor before.
/** How long the 15-minute sweep reuses a pass of a check that reads 100 MB or more. One sweep read about 5.7 GB
 *  and took the host's free memory from 4.4 GB to 0.45 GB (AF-20261224-60). Never set it on a critical check. */
const HEAVY_PASS_REUSE_MS = 6 * 3600_000;

interface TableFreshnessConfig {
  id: string;
  label: string;
  category: DataQualityCheck['category'];
  critical: boolean;
  table: string;
  /** Column holding the row's own date/timestamp. */
  dateColumn: string;
  /** Set true when dateColumn is a native Postgres DATE (not TEXT) — needs a ::text cast to
   *  compare against the JS-computed staleness value the same way stock_ohlcv/feature_store do. */
  nativeDateColumn?: boolean;
  /** Use tradingDaysStale() (subtracts weekends) instead of plain daysStale() — appropriate for
   *  any table that only updates on NSE trading days. Default true; set false for tables fed by
   *  a genuinely 24/7 cadence (e.g. confluence_signals' 30-min-everyMs job). */
  tradingDayAware?: boolean;
  warnDays: number;
  /** Omit for a "sparse by nature" table (matches insider-trades-recency/bulk-deals-recency's
   *  existing style): only ever warns past warnDays, never fails, since the data itself is
   *  naturally episodic (insider filings, IPOs, bulk deals) rather than daily. */
  failDays?: number;
  /** Replaces the bare "<table> is empty" text when the table has no rows at all. Use it when the
   *  reason is already known and understood, so the daily report says what is actually blocked
   *  instead of restating "empty" every morning -- an alert that repeats an already-triaged fact
   *  is the kind people learn to skim past, which is how a real one gets missed. */
  emptyDetail?: string;
  /** A parent job whose job_heartbeat.last_success_at proves the WRITER ran even when the source had
   *  nothing new to return (a results-season gap). Staleness is then the freshest of the table and the
   *  writer, so a quiet vendor passes while a dead writer (parent job not succeeding) still fails. Only
   *  valid when the parent reports failure if any of its steps fails, as ml-daily-ops does (AF-20261006-02). */
  writerJob?: string;
  /** Row filter, for a table several writers share. */
  where?: string;
  reusePassForMs?: number;
}

function makeFreshnessCheck(cfg: TableFreshnessConfig): DataQualityCheck {
  // Cast the aggregate, not the column: MAX(col::text) cannot use an index on col.
  const maxCol = cfg.nativeDateColumn ? `MAX(${cfg.dateColumn})::text` : `MAX(${cfg.dateColumn})`;
  const useTradingDays = cfg.tradingDayAware !== false;
  const from = cfg.where ? `${cfg.table} WHERE ${cfg.where}` : cfg.table;
  return {
    id: cfg.id,
    label: cfg.label,
    category: cfg.category,
    critical: cfg.critical,
    reusePassForMs: cfg.reusePassForMs,
    sql: cfg.writerJob
      ? `SELECT ${maxCol} AS last_date,
                (SELECT to_timestamp(last_success_at / 1000.0) FROM job_heartbeat WHERE job_name = '${cfg.writerJob}') AS writer_ran_at
         FROM ${from}`
      : `SELECT ${maxCol} AS last_date FROM ${from}`,
    evaluate: (row, now) => {
      const staleFn = useTradingDays ? tradingDaysStale : daysStale;
      let stale = staleFn(row?.last_date, now);
      let viaWriter = '';
      if (cfg.writerJob) {
        const ranStale = staleFn(row?.writer_ran_at, now);
        if (ranStale != null && (stale == null || ranStale < stale)) {
          viaWriter = ` (table ${stale == null ? 'empty' : fmtDays(stale)} old, but ${cfg.writerJob} succeeded ${fmtDays(ranStale)} ago - the source had nothing new)`;
          stale = ranStale;
        }
      }
      if (stale == null) return { status: cfg.critical ? 'fail' : 'warn', detail: cfg.emptyDetail ?? `${cfg.table} is empty` };
      if (cfg.failDays == null) {
        if (stale > cfg.warnDays) {
          return { status: 'warn', detail: `Latest ${cfg.table} row is ${fmtDays(stale)} old (sparse by nature, so a soft warn)` };
        }
        return { status: 'pass', detail: `Latest ${cfg.table} row ${fmtDays(stale)} old${viaWriter}` };
      }
      if (stale > cfg.failDays) return { status: 'fail', detail: `Latest ${cfg.table} row is ${fmtDays(stale)} old` };
      if (stale > cfg.warnDays) return { status: 'warn', detail: `Latest ${cfg.table} row is ${fmtDays(stale)} old` };
      return { status: 'pass', detail: viaWriter ? `Latest ${cfg.table} row${viaWriter}` : `Latest ${cfg.table} row ${fmtDays(stale)} old` };
    },
  };
}

// Every entry here is a genuine external-data landing table (a live datasource per CLAUDE.md's
// "Adding a New Data Source" mandate) found via a full sweep of runPython() call sites across
// queues.ts + jobs/*.jobs.ts, cross-referenced against each script's own INSERT/CREATE TABLE
// targets (2026-08-03). Deliberately excludes pure-internal/derived-only tables (model
// registries, RL Q-tables, weight-history bookkeeping, backtest run logs) — those are ML
// state, not datasources, and adding freshness checks for them would dilute what this file is
// for. One check per logically-distinct table; where several sibling fetchers share one table
// (e.g. macro_asset_prices, fed by ~8 different scripts) there is one check, not one per script.
const TABLE_FRESHNESS_CHECKS: TableFreshnessConfig[] = [
  // AF-20261119: call_attribution.py re-derives every closed Buy window nightly in ml-nightly-extras, so computed_at
  // moves every trading day while the step runs.
  { id: 'call-attribution-freshness', label: 'call_attribution (why each published Buy hit or missed)',
    category: 'scoring', critical: false, table: 'call_attribution', dateColumn: 'computed_at',
    nativeDateColumn: true, warnDays: 3, failDays: 6 },
  // AF-20261210-12: ml-weekly-retrain grades these keys weekly; a reader trusts the latest run with no age check
  // of its own (the 2026-12-09 promotion read a 74-day-old grade). run_at is naive local ISO text.
  { id: 'factor-edge-promotion-gate-grade-freshness', label: 'factor_edge_history: win_probability open-entry grade (ml_ensemble promotion gate)',
    category: 'scoring', critical: false, table: 'factor_edge_history', dateColumn: 'run_at', tradingDayAware: false,
    where: "table_name = 'technical_signals__open_entry' AND score_col = 'win_probability'", warnDays: 8, failDays: 15 },
  { id: 'factor-edge-ranker-grade-freshness', label: 'factor_edge_history: unified_recommendations grade (ranker IC readers)',
    category: 'scoring', critical: false, table: 'factor_edge_history', dateColumn: 'run_at', tradingDayAware: false,
    where: "table_name = 'unified_recommendations'", warnDays: 8, failDays: 15 },
  // AF-20261210-07: graded outputs that a report or trainer reads had no freshness check. live_screener_outcomes is
  // left out: MAX(appeared_at) is an unindexed 1.5 s scan and cannot see a partly resolved day; the resolver reports
  // a spent budget on stderr instead.
  { id: 'intraday-recommendation-outcomes-freshness', label: 'intraday_recommendation_outcomes (graded intraday calls)',
    category: 'signals', critical: false, table: 'intraday_recommendation_outcomes', dateColumn: 'resolved_at',
    nativeDateColumn: true, warnDays: 3, failDays: 5 },
  { id: 'strategy-performance-freshness', label: 'strategy_performance (per-strategy graded results)',
    category: 'scoring', critical: false, table: 'strategy_performance', dateColumn: 'last_computed',
    nativeDateColumn: true, warnDays: 3, failDays: 5 },
  { id: 'screener-performance-v2-freshness', label: 'screener_performance_v2 (per-screener graded results)',
    category: 'signals', critical: false, table: 'screener_performance_v2', dateColumn: 'last_computed',
    nativeDateColumn: true, warnDays: 3, failDays: 5 },
  { id: 'nse-equity-master-freshness', label: 'nse_stocks official NSE equity/ETF master reconciliation',
    category: 'reference', critical: true, table: 'nse_stocks', dateColumn: 'exchange_master_updated_at',
    tradingDayAware: false, warnDays: 10, failDays: 16 },
  // AF-20261220-03: MCX, ABBOTINDIA and BAYERCROP results come only from BSE; longest gap between any two of their filing dates 2021-2026 is 98 days.
  { id: 'bse-results-filings-freshness', label: 'nse_results_filings: BSE results announcements (names NSE serves none for)',
    category: 'fundamentals', critical: false, table: 'nse_results_filings', dateColumn: 'broadcast_ts', tradingDayAware: false,
    where: "period = 'BSE-Announcement'", warnDays: 115, failDays: 140 },
  // ohlcv
  { id: 'nse-universe-history-freshness', label: 'nse_universe_history (survivorship-free PIT universe)',
    category: 'ohlcv', critical: true, table: 'nse_universe_history', dateColumn: 'date', warnDays: 3, failDays: 5 },
  // Found 2026-08-13 (fetcher-accuracy-review full-project sweep): intraday_ohlcv had ZERO
  // freshness coverage despite feeding the Intraday Edge tab and live_capitulation_screener.py
  // (the tier-1 'todayCapitulation' combo above) -- a dead intraday_fetcher.py would be
  // invisible to every monitor. datetime is TIMESTAMPTZ in Postgres (confirmed via
  // information_schema.columns, not assumed from db.ts's SQLite schema-of-record --
  // recurring-bugs.md's "column type assumed from db.ts" trap). Matched to
  // live-screener-runs-freshness's 1/2-day thresholds: same market-hours-gated cadence.
  { id: 'intraday-ohlcv-freshness', label: 'intraday_ohlcv (15m bars, feeds Intraday Edge + todayCapitulation)',
    category: 'ohlcv', critical: true, table: 'intraday_ohlcv', dateColumn: 'datetime',
    nativeDateColumn: true, warnDays: 1, failDays: 2 },

  // options
  { id: 'so-option-chain-freshness', label: 'so_option_chain (Trendlyne live options chain)',
    category: 'options', critical: false, table: 'so_option_chain', dateColumn: 'date', warnDays: 3, failDays: 5 },
  // index_option_oi is the one options table whose date column is a TRADE date written the NEXT
  // morning. mc_index_oi_fetcher.py runs on the 'mc-index-oi' post-close job but stamps rows with
  // the PREVIOUS completed session (it walks back to the last session with published OI, same
  // shape as nse_bhavcopy_fetcher's walk-back), and today's live read shows the newest rows are
  // date=2026-09-22 written at fetched_at=2026-09-24T02:09 -- so reading `date` reports a
  // perfectly healthy post-close backfill as "1.9d old" every single morning.
  // Measured live 2026-09-24: data_quality_results said "index-option-oi-freshness warn 1.1d old"
  // while the sibling index-max-pain-freshness -- written by the SAME fetcher in the SAME run --
  // passed at 0.1d old, and index_option_oi's own MAX(fetched_at) was minutes old. Two writers'
  // outputs cannot disagree about whether the job ran; only the chosen column can be wrong here.
  // fetched_at is the honest last-write column (recurring-bugs.md: a date column that lags the
  // writer by design is not staleness). Same fix shape as the trendlyne coverage checks below,
  // which already read fetched_at precisely because their date columns are logical rather than
  // write-time. Threshold kept at 1/3 trading days -- a full session plus a day of grace for a
  // Monday/holiday gap, which tradingDayAware handles by not counting the weekend at all.
  { id: 'index-option-oi-freshness', label: 'index_option_oi (MC index OI/max-pain)',
    // 2026-10-06: warn 1 / fail 3 -> 3 / 5. MoneyControl publishes a session's OI only the NEXT morning
    // (~07:30 IST) and the only scheduled run is the evening ml-daily-ops, so the newest rows are
    // structurally ~1.5 trading days old at the 07:25 report, and a holiday + weekend adds to that: it read
    // 1.7d warn on Tuesday after a Friday holiday with every job healthy. 3d still catches a real outage.
    category: 'options', critical: false, table: 'index_option_oi', dateColumn: 'fetched_at',
    warnDays: 3, failDays: 5 },
  { id: 'nt-index-pcr-ts-freshness', label: 'nt_index_pcr_ts (NiftyTrader PCR/VIX)',
    category: 'options', critical: false, table: 'nt_index_pcr_ts', dateColumn: 'fetched_at', warnDays: 3, failDays: 5 },
  { id: 'stock-option-features-freshness', label: 'stock_option_features (per-stock option chain features)',
    category: 'options', critical: false, table: 'stock_option_features', dateColumn: 'date', warnDays: 3, failDays: 5 },
  // 2026-08-07 urls.txt follow-up (docs/url_explorer) -- see ndtv_fno_basis_fetcher.py.
  { id: 'ndtv-fno-basis-freshness', label: 'ndtv_fno_basis (NDTV futures basis/roll-spread cross-check)',
    category: 'options', critical: false, table: 'ndtv_fno_basis', dateColumn: 'date', warnDays: 3, failDays: 5 },
  // Found 2026-08-13 (fetcher-accuracy-review full-project sweep, batch 2). All five below run
  // daily inside the same ml-daily-ops/queues.ts chain as the checked entries above, so matched
  // to the same 3/5-day daily thresholds rather than re-deriving one per fetcher.
  { id: 'fno-rollover-freshness', label: 'fno_rollover (near/next-expiry OI rollover %)',
    category: 'options', critical: false, table: 'fno_rollover', dateColumn: 'date', warnDays: 3, failDays: 5 },
  // Written by BOTH mc_index_oi_fetcher.py and nt_oi_snapshot_fetcher.py -- one check per
  // table, not one per writer, matching this file's own stated convention (see the comment
  // above TABLE_FRESHNESS_CHECKS).
  { id: 'index-max-pain-freshness', label: 'index_max_pain (MC + NiftyTrader index max-pain/PCR)',
    category: 'options', critical: false, table: 'index_max_pain', dateColumn: 'date', warnDays: 4, failDays: 6 },
  { id: 'nt-index-oi-eod-freshness', label: 'nt_index_oi_eod (NiftyTrader EOD strike-wise index OI)',
    category: 'options', critical: false, table: 'nt_index_oi_eod', dateColumn: 'date', warnDays: 3, failDays: 5 },
  { id: 'nt-index-change-oi-freshness', label: 'nt_index_change_oi (NiftyTrader index OI buildup/unwinding)',
    category: 'options', critical: false, table: 'nt_index_change_oi', dateColumn: 'date', warnDays: 3, failDays: 5 },
  { id: 'so-stock-oi-summary-freshness', label: 'so_stock_oi_summary (Trendlyne per-stock max-pain/MWPL/PCR)',
    category: 'options', critical: false, table: 'so_stock_oi_summary', dateColumn: 'date', warnDays: 3, failDays: 5 },
  // Per-stock FUTURES OI/positioning (mc_stock_futures_oi_fetcher.py, added 2026-08-21). Distinct
  // from so_stock_oi_summary above, which is Trendlyne OPTIONS data and whose fut_oi column has
  // been 100% NULL for its entire life -- this table is what actually captures long/short buildup,
  // rollover and basis, the family measurement.md had recorded as "needs a new data source".
  // Trading-day aware (default): stock futures only trade on NSE sessions.
  { id: 'stock-futures-oi-freshness', label: 'stock_futures_oi_history (MC per-stock futures OI/buildup/rollover)',
    category: 'options', critical: false, table: 'stock_futures_oi_history', dateColumn: 'date', warnDays: 3, failDays: 5 },
  // engine_composite.py's equal-weight blend of the 6 raw engines. Research-only (measured
  // "no edge" -- real IC, AUC short of 0.55), but it must keep accumulating or it can never be
  // re-graded, and a silently-dead producer would look identical to one that is simply flat.
  // Thresholds are the PRODUCER's cadence, not a house default. engine_composite.py runs inside
  // processMlWeeklyRetrain -- WEEKLY, Saturdays -- and backfills the whole preceding week, so
  // max(date) legitimately reaches 7-8 days old just before each run. The previous warn 3 / fail
  // 5 was copied from the daily-cadence sibling below and therefore FAILED on days 5-7 of every
  // single week, by construction, whether or not anything was wrong: measured 2026-09-05, this
  // check read 'fail' at 8 days old while ml-weekly-retrain had run normally on 2026-08-29 and
  // was not yet due again. A monitor whose verdict is decided by the calendar rather than by the
  // data carries no information (see ml-model-bugs.md's drift_detector entry). Warn at 10 = one
  // missed weekly run; fail at 14 = two.
  { id: 'engine-composite-freshness', label: 'engine_composite_scores (equal-weight raw-engine composite, research)',
    category: 'ml', critical: false, table: 'engine_composite_scores', dateColumn: 'date', warnDays: 10, failDays: 14 },
  // exit_labeler.py's path-based MFE/MAE/tb_label excursions -- the entire training input for
  // exit_policy.py (target/stop regressors) and the triple_barrier label ml_ensemble.py trains
  // on. Had NO freshness check at all (found 2026-08-30 investigating why exit_policy.py's
  // retrains kept losing to their baseline -- see measurement.md's cs_ranker/exit_policy
  // feature-completeness finding): a dead exit_labeler.py would silently freeze both models'
  // training data on stale history with nothing flagging it, same "looks healthy, quietly
  // stalled" shape as engine_composite_scores above. Thresholds match that sibling entry.
  // signal_date is intentionally old until the forward horizon matures. Freshness is when the
  // labeler last recomputed the table, not the newest signal it was safe to label.
  { id: 'signal-excursions-freshness', label: 'signal_excursions (exit_policy training labels: MFE/MAE/tb_label)',
    category: 'ml', critical: false, table: 'signal_excursions', dateColumn: 'computed_at',
    nativeDateColumn: true, warnDays: 3, failDays: 5 },

  // flows
  // Watches insider_trades (Tickertape), NOT insider_transactions (NSE corporates-pit).
  // insider_transactions is superseded and NO consumer reads it: factor_backtest.py's
  // insider_net factor and insider_features.py both read insider_trades.date_iso. Its NSE
  // source is also broken upstream -- live-probed 2026-08-17, corporates-pit ignores its own
  // from/to params entirely (four different windows, including "2024 only", return byte-identical
  // rows) and serves a stale most-recent-20 page per symbol, so the table has been frozen at
  // 2026-05-02 while this check warned every run for 114 runs. That is a monitor guarding an
  // abandoned table, which reads as a real gap forever. date_iso, NOT date: insider_trades.date
  // is TEXT holding the vendor's display format ('31 Oct, 2025') -- see insider_features.py:40.
  { id: 'insider-transactions-recency', label: 'insider_trades (Tickertape insider filings)',
    category: 'flows', critical: false, table: 'insider_trades', dateColumn: 'date_iso', warnDays: 14 },
  { id: 'bulk-block-deals-recency', label: 'bulk_block_deals (delivery-trend NSE bulk/block feed)',
    category: 'flows', critical: false, table: 'bulk_block_deals', dateColumn: 'deal_date', warnDays: 14 },
  // NSE daily bulk.csv/block.csv archives (nse_bulk_block_fetcher.py, AF-20261008-38). bulk.csv had
  // 155 rows on 2026-10-09, so a quiet week means the fetch broke, not that nobody traded in bulk.
  // block.csv is often "NO RECORDS", so it is not checked separately. Warn-only (sparse-by-nature style).
  { id: 'nse-bulk-block-deals-recency', label: 'nse_bulk_block_deals (NSE archive bulk/block files)',
    category: 'flows', critical: false, table: 'nse_bulk_block_deals', dateColumn: 'trade_date', warnDays: 3 },
  // AF-20261026-54: one file a session, published the next morning and fetched that evening with the bulk deals.
  { id: 'nse-short-selling-recency', label: 'nse_short_selling (NSE short-selling disclosures)',
    category: 'flows', critical: false, table: 'nse_short_selling', dateColumn: 'published_date', warnDays: 3 },
  // AF-20261119-19: exchange F&O files fetched nightly inside ml-daily-ops. The participant files are
  // published for every session, so they fail; the ban list writes no row on a day nothing is banned,
  // so it only warns (sparse-by-nature style). Its trade_date is the NEXT session, by design.
  { id: 'nse-participant-positions-freshness', label: 'nse_participant_positions (NSE participant-wise OI/volume)',
    category: 'flows', critical: false, table: 'nse_participant_positions', dateColumn: 'trade_date',
    nativeDateColumn: true, warnDays: 2, failDays: 4 },
  { id: 'nse-fo-ban-list-recency', label: 'nse_fo_ban_list (NSE F&O securities in ban period)',
    category: 'flows', critical: false, table: 'nse_fo_ban_list', dateColumn: 'trade_date',
    nativeDateColumn: true, warnDays: 10 },
  // AF-20261120-05: the Trendlyne TA writer (technicalIntelligenceService.ts) refreshes a rolling
  // ~330 rows every few sessions; technical-composite-age could only notice it dying after 30 days.
  { id: 'technical-composite-scores-freshness', label: 'technical_composite_scores (Trendlyne TA composite refresh)',
    category: 'scoring', critical: false, table: 'technical_composite_scores', dateColumn: 'last_updated',
    warnDays: 3, failDays: 5 },
  { id: 'stock-futures-eod-history-freshness', label: 'stock_futures_eod_history (exchange F&O bhavcopy futures)',
    category: 'flows', critical: false, table: 'stock_futures_eod_history', dateColumn: 'trade_date',
    nativeDateColumn: true, warnDays: 3, failDays: 5 },
  { id: 'stock-option-features-history-freshness', label: 'stock_option_features_history (exchange F&O bhavcopy option features)',
    category: 'flows', critical: false, table: 'stock_option_features_history', dateColumn: 'trade_date',
    nativeDateColumn: true, warnDays: 3, failDays: 5 },
  // Tightened from 3/5 to 1/3 on 2026-08-25: this table froze at 2026-08-21 through three
  // consecutive "successful" runs (mc_index_oi-style backdated upserts on the TS side are
  // impossible here, but a fetcher can still exit 0 without advancing THIS table -- NSE
  // publishes the MTO file late and deliveryFetcher.ts returns an empty map silently when
  // it isn't there yet) while the generic 3/5-day threshold stayed green the whole time.
  // One trading day of silence IS the defect signature for a table that lands daily.
  { id: 'stock-delivery-volume-freshness', label: 'stock_delivery_volume (MTO delivery %)',
    category: 'flows', critical: false, table: 'stock_delivery_volume', dateColumn: 'date',
    emptyDetail: 'stock_delivery_volume is empty — NSE MTO fetch has never written a row',
    warnDays: 3, failDays: 5 },
  { id: 'mf-stock-holdings-recency', label: 'mf_stock_holdings (per-stock MF ownership, monthly disclosure)',
    // warnDays 55 TRADING days (2026-11-06): a month-end is disclosed ~14d later and fetched by the
    // FIRST trendlyne-ratios-monthly run of the month after, so it stays the newest until the next
    // first run: legit age peaks ~49 trading days (2026-08-31 first fetched 10-02, next due 11-07;
    // 48.9 on 11-06). At 45 it warned every month before the run; a missed run reads ~70 and warns.
    category: 'flows', critical: false, table: 'mf_stock_holdings', dateColumn: 'as_of_date', warnDays: 55 },
  // Written by mf_sector_allocation_fetcher.py (ET/mcxlivefeeds), which replaced the dead AMFI
  // DownloadSchemeData_Po.aspx feed (now returns the scheme MASTER list, no holdings). Monthly
  // cadence -- `month` is the latest disclosed holding month, so warnDays 45 covers the lag.
  { id: 'mf-sector-allocation-recency', label: 'mf_sector_allocation (MF sector flow)',
    category: 'flows', critical: false, table: 'mf_sector_allocation', dateColumn: 'month', warnDays: 60,  // month-start label, published ~10th of the NEXT month: legit age peaks ~41d (2026-10-06 report: 46.9d on a healthy table)
    emptyDetail: 'mf_sector_allocation is empty — its writer is mf_sector_allocation_fetcher.py (ET/mcxlivefeeds, ml-daily-ops). Check that step\'s last run; the old AMFI source is dead and is not the cause.' },
  // 2026-08-06 urls.txt data analysis (docs/url_explorer) -- see institutional_deals_fetcher.py.
  { id: 'institutional-deal-signals-recency', label: 'institutional_deal_signals (MC ranked topInvestor buy/sell)',
    category: 'flows', critical: false, table: 'institutional_deal_signals', dateColumn: 'deal_date', warnDays: 5, failDays: 10 },
  // 2026-08-15 registry-archive-only backlog closure -- see stockedge_high_delivery_fetcher.py.
  // A daily top-5 alert list, not sparse-by-nature, so the same tight thresholds as its
  // sibling ranked-deal feed above.
  { id: 'stockedge-high-delivery-alerts-recency', label: 'stockedge_high_delivery_alerts (StockEdge top-5 delivery-spike alerts)',
    category: 'flows', critical: false, table: 'stockedge_high_delivery_alerts', dateColumn: 'alert_date', warnDays: 5, failDays: 10 },
  // 2026-08-15 registry-archive-only backlog closure -- see trading80_call_alerts_fetcher.py.
  // No native date column (fetched_at is the only timestamp on this vendor-calls table), so
  // nativeDateColumn stays false (the default) and tradingDayAware handles the weekend gap.
  { id: 'trading80-call-alerts-recency', label: 'trading80_call_alerts (Trading80 vendor buy/sell calls)',
    category: 'flows', critical: false, table: 'trading80_call_alerts', dateColumn: 'fetched_at', warnDays: 5, failDays: 10 },
  // 2026-08-15 registry-archive-only backlog closure -- see marketsmojo_stock_picks_fetcher.py.
  // The endpoint is NOT a daily feed. Live-measured 2026-09-24: the table holds **3 rows in 6
  // weeks** (1 pick on 08-13, 1 on 09-02, 1 on 09-06) -- MarketsMojo publishes a model-portfolio
  // pick only when the model changes, so on most days there is legitimately nothing new to write.
  // The old warnDays:10 was inherited from the "2-3 total picks on a NORMAL DAY" comment above,
  // which no measurement ever supported, and it guaranteed a warn on ~6 of every 7 days purely
  // from the vendor's own sparsity -- a check that cries wolf on correct data stops being read
  // (the same argument the ur-engine-score-zero-not-null floor below already makes).
  // Sized to the observed sparsity, not to make the warning disappear: warnDays 30 still fires
  // if NO pick lands for a full month, which is the real question this check should answer
  // ("is the fetcher still reaching the endpoint?"). Added failDays 90 so a total fetcher death
  // escalates to fail instead of sitting on a permanent warn -- the previous warn-only shape
  // could never distinguish "quiet vendor" from "dead fetcher", which is the same uninformative
  // verdict dq-uninformative-checks exists to catch.
  { id: 'marketsmojo-stock-picks-recency', label: 'marketsmojo_stock_picks (MarketsMojo vendor model-portfolio picks)',
    category: 'flows', critical: false, table: 'marketsmojo_stock_picks', dateColumn: 'fetched_at', warnDays: 30, failDays: 90 },
  // AF-20261120-01: NSE corporate announcements (replaces trendlyne_market_insights, unscheduled). Hundreds of
  // filings are disseminated every trading day, so a gap means the ml-nightly-extras step stopped.
  { id: 'nse-corporate-announcements-freshness', label: 'nse_corporate_announcements (NSE equity filings)',
    category: 'flows', critical: false, table: 'nse_corporate_announcements', dateColumn: 'disseminated_at',
    warnDays: 2, failDays: 4 },
  // Found 2026-08-13 (fetcher-accuracy-review sweep, batch 2).
  { id: 'stock-block-deal-daily-recency', label: 'stock_block_deal_daily (per-symbol daily block-deal roll-up)',
    category: 'flows', critical: false, table: 'stock_block_deal_daily', dateColumn: 'date', warnDays: 14 },
  { id: 'superstar-investor-activity-recency', label: 'superstar_investor_activity (InvestSights notable-investor stake changes)',
    category: 'flows', critical: false, table: 'superstar_investor_activity', dateColumn: 'fetched_at', warnDays: 14 },
  // Found 2026-08-13 while wiring this check up: the table didn't exist in production at all --
  // mf_holdings_fetcher.py's sole endpoint (mfapps.indiatimes.com's MFPortfolioHolding.cms) was
  // dead (clean nginx 404 for every symbol, upstream retired, confirmed with the fetcher's own
  // real headers). Fixed same day: repointed at ET's shareholding-pattern endpoint
  // (marketservices.indiatimes.com/marketservices/shareholding?companyid=), keyed by the
  // standard ET companyid -- also fixed a hard LIMIT 200 in the old bse/nse-code ID resolution.
  // Live-verified against RELIANCE/HDFCBANK/BEL/360ONE/3MINDIA before landing.
  { id: 'stock-mf-holdings-recency', label: 'stock_mf_holdings (per-stock MF ownership %, quarterly disclosure)',
    // Monthly: mf_stock_holdings_fetcher runs in trendlyne-weekly's MONTHLY block (AMFI publishes portfolio
    // disclosures monthly) and `date` is the disclosure date, so the old weekly 10/16-day bars warned on
    // every healthy month (2026-10-06 report: 11.9d). 40/60 = one missed month, then two.
    category: 'flows', critical: false, table: 'stock_mf_holdings', dateColumn: 'date', warnDays: 40, failDays: 60 },

  // fundamentals
  // The weekly parent invokes financial_ratios_fetcher every Saturday, but the fetcher skips a
  // symbol while fetched_at is <=20 calendar days old. In weekly increments that means a healthy
  // row can be almost 21d old immediately before its next refresh. The old 10/16d "weekly" bars
  // therefore warned/failed by construction during weeks 2-3 (live false job warning 2026-10-09
  // at 14.5d). Use actual crawl time, calendar age, and allow one missed eligible weekly run:
  // >23d warns after the due window; >30d fails after the next Saturday also missed.
  { id: 'tl-financial-quality-freshness', label: 'tl_financial_quality (20-day smart-cadence ET ratios)',
    category: 'fundamentals', critical: false, table: 'tl_financial_quality', dateColumn: 'fetched_at',
    tradingDayAware: false, warnDays: 23, failDays: 30 },
  // 2026-08-07: warnDays/failDays were 3/5, but the only writer (trendlyne_fundamentals_
  // fetcher.py) runs weekly (Sunday, inside ml-weekly-retrain) -- flat-out false-alarmed FAIL
  // every Thu/Fri/Sat/Sun-morning, every single week. Matched to tl-financial-quality-
  // freshness's own weekly-cadence values right above (10/16 days) rather than a tighter
  // number, since both are weekly Trendlyne-family checks with the same real cadence.
  { id: 'trendlyne-dvm-scores-freshness', label: 'trendlyne_dvm_scores',
    category: 'fundamentals', critical: false, table: 'trendlyne_dvm_scores', dateColumn: 'date', warnDays: 10, failDays: 16 },
  { id: 'proprietary-scores-history-freshness', label: 'proprietary_scores_history (Altman/Ohlson/Graham/DuPont)',
    category: 'fundamentals', critical: false, table: 'proprietary_scores_history', where: "source = 'moneycontrol'",
    dateColumn: 'date', warnDays: 3, failDays: 5 },
  { id: 'tickertape-scorecard-freshness', label: 'proprietary_scores_history (Tickertape scorecard, weekly)',
    category: 'fundamentals', critical: false, table: 'proprietary_scores_history', where: "source = 'tickertape'",
    dateColumn: 'date', tradingDayAware: false, warnDays: 9, failDays: 16 },
  { id: 'working-capital-history-recency', label: 'working_capital_history (monthly cash-conversion-cycle)',
    category: 'fundamentals', critical: false, table: 'working_capital_history', dateColumn: 'fetched_at', warnDays: 45 },
  // 2026-08-11: marketsmojo_financials_fetcher.py -- MarketsMojo's get-financials (qtype=qoq,
  // paginated) returns ~34 quarters of consolidated+standalone P&L line items, confirmed live
  // and backfilled. dateColumn is fetched_at (crawl recency), not a period column, matching
  // working-capital-history-recency's own pattern right above -- the underlying quarterly
  // figures themselves only change when a company reports, so this checks "is the crawl still
  // running," same reasoning as mc-swot-history-freshness/working-capital-history-recency.
  { id: 'marketsmojo-financials-history-recency', label: 'marketsmojo_financials_history (quarterly P&L line items, consolidated+standalone)',
    category: 'fundamentals', critical: false, table: 'marketsmojo_financials_history', dateColumn: 'fetched_at', warnDays: 45 },
  // 2026-08-11: marketsmojo_fintrend_fetcher.py -- MarketsMojo's finTrendGraph returns the
  // HISTORY of the financial-trend score (previously only ever captured as a single latest
  // value via marketsmojo_header_info's ext_mojo_financial_pts), confirmed live and
  // backfilled. Same fetched_at-based crawl-recency check as the two entries above -- the
  // score itself only moves on ~quarterly earnings cadence.
  { id: 'marketsmojo-fintrend-history-recency', label: 'marketsmojo_fintrend_history (quarterly financial-trend score)',
    category: 'fundamentals', critical: false, table: 'marketsmojo_fintrend_history', dateColumn: 'fetched_at', warnDays: 45 },
  // 2026-08-11: marketsmojo_shareholding_fetcher.py -- MarketsMojo's shareholding_graphs gives
  // real per-quarter ownership-% history (Promoter/FII/MF/Insurance/Other-DII/NII, plus
  // Promoter pledged %), confirmed live and backfilled. This is the first source on the
  // platform with real historical depth for ownership data -- measurement.md flags every
  // existing ownership table as stuck at ~30 dates since 2026-06-30. Same fetched_at-based
  // crawl-recency check as the other marketsmojo_* fundamentals tables above.
  { id: 'marketsmojo-shareholding-history-recency', label: 'marketsmojo_shareholding_history (quarterly Promoter/FII/MF/Insurance/DII/NII holding %)',
    category: 'fundamentals', critical: false, table: 'marketsmojo_shareholding_history', dateColumn: 'fetched_at', warnDays: 45 },
  // nse_shareholding_master_fetcher.py --if-due (`nse-shareholding-master`, quarterly, AF-20261211-06) refreshes every
  // symbol once per filing deadline (21 Jan/Apr/Jul/Oct, at most 92 days apart), so fetched_at
  // legitimately stands still for a quarter; calendar days, past the next deadline plus a week.
  { id: 'nse-shareholding-history-recency', label: 'nse_shareholding_history (NSE shareholding master, refreshed once per quarterly filing deadline)',
    category: 'fundamentals', critical: false, table: 'nse_shareholding_history', dateColumn: 'fetched_at',
    tradingDayAware: false, warnDays: 100, failDays: 130 },
  // intraday_ranker.py's session shadow arm (AF-20261210-06), written every ranker run.
  { id: 'intraday-session-shadow-recency', label: 'intraday_session_shadow (session-observed screener score, shadow arm)',
    category: 'scoring', critical: false, table: 'intraday_session_shadow', dateColumn: 'session_date',
    nativeDateColumn: true, warnDays: 2, failDays: 5,
    emptyDetail: 'intraday_session_shadow is empty: screener syncs stamp observed_session in the evening, the ranker asks for the current session, so no member ever matches (AF-20261211-10)' },
  // finstack_cashflow_fetcher.py (landed 2026-09-01) -- quarterly OCF/CFI/CFF/capex/FCF via the
  // FinStack MCP server (a yfinance-backed wrapper; vendor coverage is a real subset of NSE names,
  // see the fetcher's own docstring). Found missing this check entirely by the 2026-09-03
  // data-coverage-audit (AF-20260903-02) -- the only fetcher in the repo with neither mandatory
  // data-sources.md artifact. Same weekly-cadence/45-day-warn convention as the marketsmojo trio
  // above (vendors restate quarterly figures around results days), which this fetcher's own
  // docstring already anticipated ("45-day warn windows fit any future DQ check").
  { id: 'finstack-cashflow-history-recency', label: 'finstack_cashflow_history (quarterly OCF/CFI/CFF/capex/FCF via FinStack MCP)',
    category: 'fundamentals', critical: false, table: 'finstack_cashflow_history', dateColumn: 'fetched_at', warnDays: 45 },
  { id: 'stock-earnings-beats-recency', label: 'stock_earnings_beats',
    category: 'fundamentals', critical: false, table: 'stock_earnings_beats', dateColumn: 'fetched_at', warnDays: 10 },
  // Found 2026-08-13 (fetcher-accuracy-review sweep): stock_earnings_dates had ZERO freshness
  // coverage -- the exact table behind the days_to_next_results anchor bug fixed earlier this
  // session (84.6% of symbol-days wrong for a full day whenever the nightly chain crossed
  // midnight IST). mc_earnings_fetcher.py runs daily inside ml-daily-ops, so daily thresholds
  // match its sibling fetchers in this section rather than stock-earnings-beats-recency's
  // sparse-style 10-day warn-only.
  { id: 'stock-earnings-dates-freshness', label: 'stock_earnings_dates (feeds days_to_next_results)',
    category: 'fundamentals', critical: false, table: 'stock_earnings_dates', dateColumn: 'fetched_at', warnDays: 3, failDays: 5 },
  { id: 'eps-surprise-history-recency', label: 'eps_surprise_history',
    category: 'fundamentals', critical: false, table: 'eps_surprise_history', dateColumn: 'fetched_at', warnDays: 10 },
  // Written at request time (MCStockInfoPanel opens, see persistMcConsolidatedMetrics() in
  // mcApiService.ts) alongside mc_general_metrics' source_api=mc_consolidated rows above --
  // same "sparse by nature, no fixed schedule" reasoning, but this is its own dedicated table
  // (not shared with another writer), so the generic factory's bare MAX(fetched_at) is safe
  // here unlike mc_general_metrics, which needed the hand-rolled WHERE filter.
  { id: 'mc-swot-history-freshness', label: 'mc_swot_history (per-stock strengths/weaknesses/opportunities/threats)',
    // Request-driven (2026-10-06): written by persistMcConsolidatedMetrics() when a stock panel is opened,
    // on the same days as mc_consolidated (identical write dates 09-03..09-20), so "old" means nobody opened a
    // panel, not that a pipeline broke. 30 trading days of silence is the soft bar, not 10.
    category: 'fundamentals', critical: false, table: 'mc_swot_history', dateColumn: 'fetched_at', warnDays: 30 },
  // 2026-08-06 urls.txt data analysis (docs/url_explorer) -- see investsights_concall_fetcher.py.
  // Sparse by nature: the source's own "recent" window only has content when companies are
  // actively holding earnings calls, so a quiet week outside results season is not a failure.
  // Equisense (2026-12-12), see equisense_fetcher.py. first_seen_at is OUR capture time, so these read "is the
  // daily equisense-sync still landing new versions": results and concalls are seasonal (a quiet week outside
  // results season is not an outage), filings arrive every day including weekends.
  { id: 'equisense-filings-freshness', label: 'equisense_filings (AI-read exchange filings, newest first-seen)',
    category: 'fundamentals', critical: false, table: 'equisense_filings', dateColumn: 'first_seen_at',
    nativeDateColumn: true, tradingDayAware: false, warnDays: 3, failDays: 6 },
  { id: 'equisense-results-freshness', label: 'equisense_results (AI-read quarterly results)',
    category: 'fundamentals', critical: false, table: 'equisense_results', dateColumn: 'first_seen_at',
    nativeDateColumn: true, tradingDayAware: false, warnDays: 21 },
  { id: 'equisense-concalls-freshness', label: 'equisense_concalls (AI concall readings)',
    category: 'fundamentals', critical: false, table: 'equisense_concalls', dateColumn: 'first_seen_at',
    nativeDateColumn: true, tradingDayAware: false, warnDays: 14 },
  // Equisense market feeds (2026-12-13), alternates to our own flow/mover/pattern sources. Same clock: first_seen_at.
  // Deals and big-bulls only land on trading days, so a long weekend is 3-4 quiet days; patterns and the gainer
  // board are rewritten per session; events (upcoming board meetings) are sparse outside results season.
  { id: 'equisense-deals-freshness', label: 'equisense_deals (bulk/block deals, newest first-seen)',
    category: 'flows', critical: false, table: 'equisense_deals', dateColumn: 'first_seen_at',
    nativeDateColumn: true, tradingDayAware: false, warnDays: 4, failDays: 8 },
  { id: 'equisense-big-bulls-freshness', label: 'equisense_big_bulls (named-investor stake changes)',
    category: 'flows', critical: false, table: 'equisense_big_bulls', dateColumn: 'first_seen_at',
    nativeDateColumn: true, tradingDayAware: false, warnDays: 7 },
  { id: 'equisense-top-gainers-freshness', label: 'equisense_top_gainers (vendor end-of-day gainer board)',
    category: 'signals', critical: false, table: 'equisense_top_gainers', dateColumn: 'first_seen_at',
    nativeDateColumn: true, tradingDayAware: false, warnDays: 4, failDays: 8 },
  { id: 'equisense-patterns-freshness', label: 'equisense_patterns (detected chart patterns)',
    category: 'signals', critical: false, table: 'equisense_patterns', dateColumn: 'first_seen_at',
    nativeDateColumn: true, tradingDayAware: false, warnDays: 4, failDays: 8 },
  // CMOTS quarterly results (2026-12-22), see cmots_quarterly_fetcher.py. The results table only gains a row when a
  // company reports or restates, so its own newest first_seen_at says nothing in a quiet week; the fetch STATE table
  // is stamped on every successful ask. The weekly job (Wednesday 17:30 IST) covers every served name in about
  // two runs of its own 70 min budget at worst, so 10 days of silence is one missed run and 21 days is three.
  { id: 'cmots-quarterly-freshness', label: 'cmots_fetch_state (CMOTS quarterly results, newest successful fetch)',
    category: 'fundamentals', critical: false, table: 'cmots_fetch_state', dateColumn: 'last_ok_at',
    nativeDateColumn: true, tradingDayAware: false, warnDays: 10, failDays: 21 },
  { id: 'equisense-events-freshness', label: 'equisense_events (upcoming results board meetings)',
    category: 'fundamentals', critical: false, table: 'equisense_events', dateColumn: 'first_seen_at',
    nativeDateColumn: true, tradingDayAware: false, warnDays: 21 },
  // Trendlyne sector/industry/index map (2026-12-12), see tl_sector_map_fetcher.py. snapshot_date is the vendor's own
  // data date, so a holiday run does not add a row: the daily table reads stale only past a long weekend. Member
  // lists are refreshed in slices over about a week, so the newest member date moves at least weekly.
  { id: 'tl-sector-snapshots-freshness', label: 'tl_sector_snapshots (Trendlyne sector/industry/index returns and breadth)',
    category: 'macro', critical: false, table: 'tl_sector_snapshots', dateColumn: 'snapshot_date',
    nativeDateColumn: true, warnDays: 3, failDays: 6 },
  { id: 'tl-sector-members-freshness', label: 'tl_sector_members (Trendlyne sector/industry member lists, ISIN keyed)',
    category: 'macro', critical: false, table: 'tl_sector_members', dateColumn: 'snapshot_date',
    nativeDateColumn: true, tradingDayAware: false, warnDays: 9, failDays: 16 },
  // NSE symbol -> ISIN (2026-12-13, AF-20261213-08), see nse_symbol_isin_fetcher.py. The backtest survivorship fill fails
  // closed on a symbol it has no ISIN for, so a stale table silently shrinks the delisted-name fill; last_seen only
  // advances when --recent runs, so this reads stale if nobody schedules or runs it.
  { id: 'nse-symbol-isin-freshness', label: 'nse_symbol_isin (bhavcopy ISIN per symbol, survivorship-fill admission)',
    category: 'ohlcv', critical: false, table: 'nse_symbol_isin', dateColumn: 'last_seen',
    nativeDateColumn: true, tradingDayAware: false, warnDays: 45, failDays: 120 },
  { id: 'concall-takeaways-recency', label: 'concall_takeaways (AI concall tone/takeaway)',
    category: 'fundamentals', critical: false, table: 'concall_takeaways', dateColumn: 'announcement_date', warnDays: 14 },
  // 2026-08-07 urls.txt open-source sourcing pass -- see mc_corporate_actions_fetcher.py /
  // investsights_corporate_actions_fetcher.py. Both feed ohlcv_adjust.py's cross-validation
  // (cross_validate_with_mc_actions) as well as the frontend corporate-action panels below.
  // dateColumn is fetched_at, not the event date, matching stock-earnings-beats/eps-surprise-
  // history's own pattern -- a stock's most recent real dividend/bonus/split can genuinely be
  // months old with no staleness implied; what matters is whether the crawl itself is current.
  { id: 'stock-corporate-action-history-freshness', label: 'stock_corporate_action_history (MC per-stock dividends/bonus/splits/rights)',
    category: 'fundamentals', critical: false, table: 'stock_corporate_action_history', dateColumn: 'fetched_at', warnDays: 10, failDays: 16 },
  // mc_quarterly_estimates (AF-20261212-08): fetched_at moves only when a consensus/actual CHANGED, i.e. in
  // results season (mid Jan-Feb, Apr-May, Jul-Aug, Oct-Nov); the longest quiet gap is ~2 months. The writer is
  // a weekly step of trendlyne-ratios-monthly, which throws when any step fails and whose script exits 1 when
  // no stock returns a row, so writerJob lets a quiet season pass while a dead writer or source still fails.
  { id: 'mc-quarterly-estimates-freshness', label: 'mc_quarterly_estimates (MC latest-quarter revenue/net-profit consensus vs actual)',
    category: 'fundamentals', critical: false, table: 'mc_quarterly_estimates', dateColumn: 'fetched_at',
    nativeDateColumn: true, warnDays: 10, failDays: 16, writerJob: 'trendlyne-ratios-monthly' },
  { id: 'nse-filed-corporate-actions-freshness', label: 'nse_filed_corporate_actions (InvestSights, sourced from real NSE filings)',
    category: 'fundamentals', critical: false, table: 'nse_filed_corporate_actions', dateColumn: 'fetched_at', warnDays: 3, failDays: 5 },
  { id: 'earnings-calendar-snapshots-freshness', label: 'earnings_calendar_snapshots (InvestSights forward earnings calendar, one view per day)',
    category: 'fundamentals', critical: false, table: 'earnings_calendar_snapshots', dateColumn: 'snapshot_date', warnDays: 3, failDays: 5 },
  // onboard-data-source batch, 2026-08-13 -- 4 new InvestSights per-stock/screener endpoints.
  // See investsights_fundamentals_fetcher.py / investsights_factor_scores_fetcher.py /
  // investsights_announcement_intel_fetcher.py docstrings for the endpoints + quirks.
  { id: 'investsights-fundamentals-freshness', label: 'investsights_fundamentals_history (TTM + FMP ratios + growth + DCF)',
    category: 'fundamentals', critical: false, table: 'investsights_fundamentals_history', dateColumn: 'fetched_date', warnDays: 3, failDays: 5 },
  { id: 'investsights-factor-scores-freshness', label: 'investsights_factor_scores (cross-sectional PE/ROE/ROCE/growth screener snapshot)',
    category: 'fundamentals', critical: false, table: 'investsights_factor_scores', dateColumn: 'fetched_date', warnDays: 3, failDays: 5 },
  { id: 'investsights-announcement-intel-freshness', label: 'investsights_announcement_intel (per-stock filings/announcements/concall/rating docs)',
    category: 'fundamentals', critical: false, table: 'investsights_announcement_intel', dateColumn: 'fetched_at', warnDays: 3, failDays: 5 },
  // investsights_pe_band_history: initially built against the wrong base path
  // (/fundamentals/{symbol}/pe-band, which 404s), corrected 2026-08-14 to the real
  // /market/pe-band/{symbol}?days=N -- confirmed live, so this gets the same failDays
  // treatment as its investsights siblings above, not a warn-only "sparse by nature" one.
  { id: 'investsights-pe-band-freshness', label: 'investsights_pe_band_history (rolling PE-band chart)',
    category: 'fundamentals', critical: false, table: 'investsights_pe_band_history', dateColumn: 'date', warnDays: 3, failDays: 5 },
  // Found 2026-08-13 (fetcher-accuracy-review sweep, batch 2): 3 more mc_earnings_fetcher.py
  // tables (siblings of stock-earnings-dates-freshness above, same daily fetcher/schedule).
  { id: 'mc-earnings-rapid-freshness', label: 'mc_earnings_rapid (MC results-calendar rapid categories)',
    // writerJob (2026-10-06): the vendor returns "Rapid: 0 total" / "Sectors: no data" between results
    // seasons (mc_earnings_fetcher run live 2026-10-06 07:2x), so the table is legitimately old for weeks while
    // ml-daily-ops - which runs the fetcher and fails if any step fails - succeeds nightly.
    category: 'fundamentals', critical: false, table: 'mc_earnings_rapid', dateColumn: 'fetched_at', warnDays: 3, failDays: 5,
    writerJob: 'ml-daily-ops' },
  { id: 'mc-price-shockers-freshness', label: 'mc_price_shockers (post-results price reaction)',
    category: 'fundamentals', critical: false, table: 'mc_price_shockers', dateColumn: 'fetched_at', warnDays: 3, failDays: 5 },
  { id: 'mc-sector-earnings-freshness', label: 'mc_sector_earnings (sector-level results aggregation)',
    category: 'fundamentals', critical: false, table: 'mc_sector_earnings', dateColumn: 'fetched_at', warnDays: 3, failDays: 5,
    writerJob: 'ml-daily-ops' },
  // mc_pricefeed_fetcher.py is the SOLE writer (confirmed live 2026-08-13: trendlyne_
  // fundamentals_fetcher.py only ever SELECTs from these two tables to compute percentile-rank
  // features -- see its own comment above ensure_schema, "PE/PB dropped: MC's daily fetch
  // already covers them" -- no dual-writer collision despite the table name). Feeds
  // factor_backtest.py's value_book_to_price factor (measurement.md) directly, so a silent
  // gap here would degrade an already-measured result without anyone noticing.
  { id: 'trendlyne-pe-history-freshness', label: 'trendlyne_pe_history (daily PE, feeds value_book_to_price factor)',
    category: 'fundamentals', critical: false, table: 'trendlyne_pe_history', dateColumn: 'fetched_at', warnDays: 3, failDays: 5 },
  { id: 'trendlyne-pb-history-freshness', label: 'trendlyne_pb_history (daily PB, feeds value_book_to_price factor)',
    category: 'fundamentals', critical: false, table: 'trendlyne_pb_history', dateColumn: 'fetched_at', warnDays: 3, failDays: 5 },
  // moneycontrol_fetcher.py runs daily (queues.ts) -- daily thresholds, matching its sibling
  // mc_* tables throughout this section, not the weekly Trendlyne-family pattern below.
  { id: 'mc-analyst-ratings-freshness', label: 'mc_analyst_ratings (MC consensus buy/hold/sell counts)',
    category: 'fundamentals', critical: false, table: 'mc_analyst_ratings', dateColumn: 'fetched_at', warnDays: 3, failDays: 5 },
  // dateColumn was 'date' until 2026-09-05, which is NOT an ingestion date: it is TEXT holding
  // fiscal period labels ('Mar 2026', 'Sep 2026', 19 distinct values), so max() over it is
  // LEXICOGRAPHIC ('Sep' > 'Mar') and the check reported a number that drifted one day per day
  // and said nothing about whether the fetcher ran -- measured 4.1 days on 2026-09-05, i.e. due
  // to flip to a permanent fail the next day. Repointed at the new fetched_at column
  // (migration 20260905130000), matching its four moneycontrol_fetcher.py siblings.
  { id: 'mc-earnings-forecast-freshness', label: 'mc_earnings_forecast (MC forward estimates)',
    category: 'fundamentals', critical: false, table: 'mc_earnings_forecast', dateColumn: 'fetched_at', warnDays: 3, failDays: 5 },
  { id: 'fundamental-observations-freshness', label: 'immutable estimate and financial observations',
    category: 'fundamentals', critical: false, table: 'fundamental_observations', dateColumn: 'observed_at', warnDays: 3, failDays: 5 },
  // 2026-08-13: 3 more moneycontrol_fetcher.py siblings, same daily crawl -- gained fetched_at
  // this session (migration 1786990000000) after fetcher-accuracy-review found they had no
  // timestamp column at all.
  { id: 'mc-estimates-hits-misses-freshness', label: 'mc_estimates_hits_misses (actual vs analyst-estimate surprise)',
    category: 'fundamentals', critical: false, table: 'mc_estimates_hits_misses', dateColumn: 'fetched_at', warnDays: 3, failDays: 5 },
  { id: 'mc-stock-vitals-freshness', label: 'mc_stock_vitals (MC per-stock vitals scorecard)',
    category: 'fundamentals', critical: false, table: 'mc_stock_vitals', dateColumn: 'fetched_at', warnDays: 3, failDays: 5 },
  { id: 'mc-stock-scans-freshness', label: 'mc_stock_scans (MC technical/fundamental scan membership)',
    category: 'fundamentals', critical: false, table: 'mc_stock_scans', dateColumn: 'fetched_at', warnDays: 3, failDays: 5 },
  // mc_seasonality_best_stocks is market-wide (--seasonality flag), run weekly inside
  // trendlyneWeekly.jobs.ts, not the daily crawl above -- matched to that job's cadence.
  { id: 'mc-seasonality-best-stocks-freshness', label: 'mc_seasonality_best_stocks (monthly seasonality patterns)',
    category: 'fundamentals', critical: false, table: 'mc_seasonality_best_stocks', dateColumn: 'fetched_at', warnDays: 10, failDays: 16 },
  // trendlyne_adv_tech_fetcher.py / trendlyne_fundamentals_fetcher.py both run weekly inside
  // trendlyneWeekly.jobs.ts -- matched to tl-financial-quality-freshness's own 10/16-day
  // thresholds right above, the existing pattern for this exact job's cadence.
  { id: 'trendlyne-adv-tech-daily-freshness', label: 'trendlyne_adv_tech_daily (Trendlyne MA/oscillator/RSI/MACD bull-bear counts)',
    category: 'fundamentals', critical: false, table: 'trendlyne_adv_tech_daily', dateColumn: 'date', warnDays: 10, failDays: 16 },
  { id: 'trendlyne-eps-history-freshness', label: 'trendlyne_eps_history',
    category: 'fundamentals', critical: false, table: 'trendlyne_eps_history', dateColumn: 'fetched_at', warnDays: 10, failDays: 16 },
  { id: 'trendlyne-div-yield-history-freshness', label: 'trendlyne_div_yield_history',
    category: 'fundamentals', critical: false, table: 'trendlyne_div_yield_history', dateColumn: 'fetched_at', warnDays: 10, failDays: 16 },
  // trendlyne_overview_fetcher.py runs via companyProfileSyncService.ts's slow incremental
  // per-stock drip (near-static company profile data, not a daily full-crawl -- see that
  // file's own comment), so warnDays is looser than the weekly Trendlyne pattern above,
  // matching mf-stock-holdings-recency's "genuinely slow-moving data" reasoning instead.
  { id: 'trendlyne-analyst-targets-freshness', label: 'trendlyne_analyst_targets (broker target price/rating history)',
    category: 'fundamentals', critical: false, table: 'trendlyne_analyst_targets', dateColumn: 'fetched_at', warnDays: 30 },
  { id: 'trendlyne-stock-profile-freshness', label: 'trendlyne_stock_profile (company description/margins/annual financials)',
    category: 'fundamentals', critical: false, table: 'trendlyne_stock_profile', dateColumn: 'date', warnDays: 30 },
  { id: 'trendlyne-price-analysis-freshness', label: 'trendlyne_price_analysis (return/alpha vs Nifty+industry, multi-horizon)',
    category: 'fundamentals', critical: false, table: 'trendlyne_price_analysis', dateColumn: 'date', warnDays: 10, failDays: 16 },

  // macro
  { id: 'macro-asset-prices-freshness', label: 'macro_asset_prices (VIX/FII-DII/global indices/PCR-GEX/MMI)',
    category: 'macro', critical: true, table: 'macro_asset_prices', dateColumn: 'date', nativeDateColumn: true, warnDays: 3, failDays: 5 },
  // 2026-08-11: marketsmojo_index_fetcher.py -- fills the gap macro_asset_prices leaves for
  // Indian domestic indices (SENSEX, BSE-family, NSE sectoral indices beyond NIFTY50 itself),
  // confirmed live and backfilled. Not critical (macro_asset_prices above already covers the
  // one index -- NIFTY50 -- other engines depend on; this is supplementary breadth).
  { id: 'marketsmojo-index-history-freshness', label: 'marketsmojo_index_history (SENSEX/BSE-family/NSE sectoral index daily prices)',
    category: 'macro', critical: false, table: 'marketsmojo_index_history', dateColumn: 'date', nativeDateColumn: true, warnDays: 3, failDays: 5 },
  { id: 'eco-calendar-recency', label: 'eco_calendar (MC economic calendar)', where: "calendar_id NOT LIKE 'IS-%'",
    category: 'macro', critical: false, table: 'eco_calendar', dateColumn: 'fetched_at', warnDays: 14 },
  { id: 'eco-calendar-coming-events-recency', label: 'eco_calendar (InvestSights, events of the next 30 days)', where: "calendar_id LIKE 'IS-%'",
    category: 'macro', critical: false, table: 'eco_calendar', dateColumn: 'fetched_at', warnDays: 5 },
  { id: 'index-valuation-freshness', label: 'index_valuation (Nifty/Sensex PE-PB)',
    category: 'macro', critical: false, table: 'index_valuation', dateColumn: 'date', warnDays: 3, failDays: 5 },
  { id: 'mc-global-snapshot-freshness', label: 'mc_global_snapshot (global indices/currencies/ADRs/commodities)',
    category: 'macro', critical: false, table: 'mc_global_snapshot', dateColumn: 'date', warnDays: 3, failDays: 5 },
  { id: 'sector-global-corr-freshness', label: 'sector_global_corr',
    category: 'macro', critical: false, table: 'sector_global_corr', dateColumn: 'date', warnDays: 3, failDays: 5 },
  // 2026-08-06 urls.txt data analysis (docs/url_explorer) -- see investsights_sector_intel_fetcher.py.
  { id: 'sector-rrg-history-freshness', label: 'sector_rrg_history (InvestSights Relative Rotation Graph)',
    category: 'macro', critical: false, table: 'sector_rrg_history', dateColumn: 'week_date', warnDays: 3, failDays: 5 },
  { id: 'sector-correlation-summary-freshness', label: 'sector_correlation_summary (InvestSights sector x sector matrix)',
    category: 'macro', critical: false, table: 'sector_correlation_summary', dateColumn: 'data_date', warnDays: 3, failDays: 5 },
  // Found 2026-08-13 (fetcher-accuracy-review sweep, batch 2): same investsights_sector_intel_
  // fetcher.py run, same table family as sector_correlation_summary right above.
  { id: 'sector-correlation-pairs-freshness', label: 'sector_correlation_pairs (InvestSights pairwise sector correlation)',
    category: 'macro', critical: false, table: 'sector_correlation_pairs', dateColumn: 'data_date', warnDays: 3, failDays: 5 },
  { id: 'sector-correlation-stats-freshness', label: 'sector_correlation_stats (InvestSights per-sector return/vol stats)',
    category: 'macro', critical: false, table: 'sector_correlation_stats', dateColumn: 'data_date', warnDays: 3, failDays: 5 },
  { id: 'historical-fno-sentiment-freshness', label: 'historical_fno_sentiment (index-level PCR/GEX)',
    category: 'macro', critical: false, table: 'historical_fno_sentiment', dateColumn: 'date', warnDays: 3, failDays: 5 },
  { id: 'sector-fo-sentiment-freshness', label: 'sector_fo_sentiment',
    category: 'macro', critical: false, table: 'sector_fo_sentiment', dateColumn: 'date', nativeDateColumn: true, warnDays: 3, failDays: 5 },
  { id: 'nse-ipo-calendar-recency', label: 'nse_ipo_calendar',
    category: 'macro', critical: false, table: 'nse_ipo_calendar', dateColumn: 'fetched_at', warnDays: 14 },

  // signals / scoring
  // 2026-08-07: was warnDays/failDays 0.1/0.25 (2.4h/6h) -- but confluence.jobs.ts's
  // processConfluenceCompute() deliberately skips ALL real writes outside a ~9h window
  // (isMarketOpen() 9:15am-3:30pm PLUS isConfluenceComputeWindow()'s further 8am-9:15am/
  // 3:30pm-5pm skip -- see that file's own docstring: "Outside these hours (~00:00-06:00,
  // ~08:00-17:00 IST...)"), so this check false-alarmed WARN then CRITICAL FAIL every single
  // trading day from ~2.4h and ~6h after the ~8am pre-open write, hours before the legitimate
  // 5pm resume -- live-caught mid-warn via `npm run dq:check` at 10am IST. monitorScripts.ts's
  // sibling 'confluence-compute' entry already carries the correct fix (staleLimitHours: 10,
  // "generously above the real ~6h15m gap" per its own comment -- actually ~9h once
  // isConfluenceComputeWindow's wider skip is counted, but 10h safely covers either estimate);
  // this registry was never updated to match when that one was fixed. Matched to the same 10h
  // ceiling here (9/12 = 0.375/0.5 days) rather than re-deriving a tighter number, so both
  // registries agree on what "stale" means for the same underlying table.
  // Thresholds were calibrated 2026-08-07 against this producer's real cadence and are covered
  // by a test that pins 3h->pass / 10h->warn / 13h->fail (dataQualityChecks.test.ts).
  //
  // REVERTED 2026-09-06: they were briefly widened to 10h/14h here on the reasoning that a 9h
  // warn "fires every afternoon by construction". That was an overstatement. isConfluenceCompute
  // Window runs at IST 06-07 and 17-23, so the largest healthy gap is 07:59 -> 17:00 = 9h01m and
  // the warn band is a narrow sliver immediately before the next run, not a standing alarm. The
  // critical failure that prompted the widening was a 15-hour SCHEDULER_PAUSE -- a genuinely
  // abnormal condition this check SHOULD report. Widening it would have muted the one case it
  // exists for. What the incident actually exposed was the missing catch-up path, fixed
  // separately in confluence.jobs.ts's shouldComputeConfluence force flag.
  //
  // 9h -> 10h (2026-09-24, AF-20260924-04): the 9h01m figure above was measured from a 07:59
  // write, but the WINDOW's last slot is 07:30, not 08:00 — jobRegistry's lateDeadlineCronPatterns
  // for confluence-compute end at UTC 02:00 = IST 07:30. The true structural gap is therefore
  // 07:30 -> 17:00 = 9h30m, which is 0.396d, ABOVE warnDays 0.375 (exactly 9.00h). The check was
  // guaranteed to WARN on every single normal day inside the last 30 minutes before the 17:00
  // resume — not an edge case, an arithmetic certainty. Live-caught 16:48 IST 2026-09-24 at a
  // 9.31h gap with the 17:00 run 12 minutes away.
  // 0.42d = 10.08h covers the real 9h30m gap plus the 30-min cadence and a little slack. The
  // 15-hour pause that motivated the earlier revert still FAILS (failDays 0.5 = 12h unchanged),
  // so the genuine abnormal case this check exists for is still reported. Test below pins the
  // corrected boundary: 9h->pass, 10.5h->warn, 13h->fail.
  { id: 'confluence-signals-freshness', label: 'confluence_signals (canonical confluence engine)',
    category: 'scoring', critical: true, table: 'confluence_signals', dateColumn: 'computed_at',
    tradingDayAware: false, warnDays: 0.42, failDays: 0.5 },
  { id: 'unified-signals-freshness', label: 'unified_signals',
    category: 'signals', critical: false, table: 'unified_signals', dateColumn: 'signal_date', warnDays: 3, failDays: 5 },
  { id: 'screener-appearances-freshness', label: 'screener_appearances (feeds screener_momentum_score)',
    category: 'signals', critical: true, table: 'screener_appearances', dateColumn: 'appeared_date', warnDays: 3, failDays: 5 },
  // AF-20261209-21: any provider's sync refreshes screener_appearances, so that check cannot see
  // one provider going stale. Each sync sets last_seen on every current member (text YYYY-MM-DD).
  { id: 'trendlyne-screener-stocks-freshness', label: 'trendlyne_screener_stocks (Trendlyne membership sync)',
    category: 'signals', critical: false, table: 'trendlyne_screener_stocks', dateColumn: 'last_seen', warnDays: 2, failDays: 4 },
  { id: 'moneycontrol-screener-stocks-freshness', label: 'moneycontrol_screener_stocks (MoneyControl membership sync)',
    category: 'signals', critical: false, table: 'moneycontrol_screener_stocks', dateColumn: 'last_seen', warnDays: 2, failDays: 4 },
  { id: 'etnow-screener-stocks-freshness', label: 'etnow_screener_stocks (ETnow membership sync)',
    category: 'signals', critical: false, table: 'etnow_screener_stocks', dateColumn: 'last_seen', warnDays: 2, failDays: 4 },
  { id: 'et-marketstats-screener-stocks-freshness', label: 'et_marketstats_screener_stocks (ET Marketstats membership sync)',
    category: 'signals', critical: false, table: 'et_marketstats_screener_stocks', dateColumn: 'last_seen', warnDays: 2, failDays: 4, reusePassForMs: HEAVY_PASS_REUSE_MS },
  // Found 2026-08-13 (fetcher-accuracy-review sweep): screener_master/screener_catalog -- the
  // EXACT tables corrupted by the 2026-07-23 Trendlyne-id incident (2.1M rows, 7 tables) --
  // had ZERO freshness coverage, still, a full audit cycle later. screener_catalog has no
  // timestamp column of its own at all (checked information_schema.columns; not assumed), so
  // it can't be targeted directly. screener_master.last_updated looked usable but was excluded
  // from trendlyne_screener_discovery.py's ON CONFLICT DO UPDATE SET -- frozen at first-insert
  // forever, would have reported "stale since first backfill" regardless of whether the daily
  // sync ran. Fixed in the same commit (see upsert_screener's own comment) before wiring this
  // check up against it, or the check would have been evidence-shaped, not evidence.
  { id: 'screener-catalog-freshness', label: 'screener_master (proxies screener_catalog, same writer/run, no timestamp of its own)',
    category: 'signals', critical: true, table: 'screener_master', dateColumn: 'last_updated',
    nativeDateColumn: true, warnDays: 3, failDays: 5 },
  // screener_catalog gained its own fetched_at 2026-08-13 (migration 1786990000000) -- checked
  // directly now instead of relying solely on the screener_master proxy above, since the two
  // tables can genuinely diverge (see fix_screener_catalog_source_casing.py's concurrent
  // investigation into screener_id/source identity mismatches between them).
  { id: 'screener-catalog-own-freshness', label: 'screener_catalog (direct, not proxied)',
    category: 'signals', critical: false, table: 'screener_catalog', dateColumn: 'fetched_at', warnDays: 3, failDays: 5 },
  { id: 'stock-event-triggers-freshness', label: 'stock_event_triggers (screener exit/tenure + news attention)',
    category: 'signals', critical: false, table: 'stock_event_triggers', dateColumn: 'date', warnDays: 3, failDays: 5 },
  { id: 'screener-sector-rotation-freshness', label: 'screener_sector_rotation',
    category: 'signals', critical: false, table: 'screener_sector_rotation', dateColumn: 'date', warnDays: 3, failDays: 5 },
  // Found 2026-08-13 (data-coverage-audit): screener_features_fetcher.py's own output table.
  // Also has no live_datasource test (test_screener_features_fetcher.py exists but only
  // covers the date-anchor regression, never calls the real API) -- flagged separately, not
  // fixed here (a test needs a real API call this session hasn't verified against).
  { id: 'screener-membership-snapshot-freshness', label: 'date-only screener membership (capture time unverified)',
    category: 'signals', critical: false, table: 'screener_membership_snapshot', dateColumn: 'as_of_date', warnDays: 3, failDays: 5 },
  { id: 'screener-membership-runs-freshness', label: 'timestamped screener membership run captures',
    category: 'signals', critical: false, table: 'screener_membership_runs', dateColumn: 'captured_at', warnDays: 3, failDays: 5 },
  { id: 'intraday-recommendations-freshness', label: 'intraday_recommendations',
    category: 'signals', critical: false, table: 'intraday_recommendations', dateColumn: 'computed_at', warnDays: 3, failDays: 5 },
  // Found 2026-08-13: live_screener_appearances/live_screener_runs (42 NiftyTrader filters +
  // the new local 'todayCapitulation' combo, both written by processLiveScreenerCollect every
  // 15 min during market hours) had ZERO freshness coverage -- the exact "found empty by this
  // very audit" failure mode this file's own mandate exists to catch, just never actioned for
  // this table. Checks live_screener_runs.timestamp, NOT live_screener_appearances -- the runs
  // table gets a row every cycle regardless of whether any filter matched (a quiet market with
  // genuinely 0 matches must not read as "stale", same reasoning as the promotion-gated/
  // output-table class of false-stale documented in recurring-bugs.md). tradingDayAware stays
  // default (true): unlike confluence_signals this job has no extra intra-day skip window
  // beyond isMarketOpen() itself, so tradingDaysStale()'s plain weekend-discount is sufficient
  // and a Monday-morning check against Friday's last run should not need a special-cased
  // fraction-of-a-day threshold the way that one did.
  { id: 'live-screener-runs-freshness', label: 'live_screener_runs (NiftyTrader filters + todayCapitulation combo)',
    category: 'signals', critical: true, table: 'live_screener_runs', dateColumn: 'timestamp', warnDays: 1, failDays: 2 },
  // 2026-08-11: marketsmojo_technical_fetcher.py -- MarketsMojo's getCardInfo returns a full
  // ~3-year dated series (not just the current value) for weekly/monthly MACD/RSI/BB/KST/MA/
  // Dow/OBV + IndiGraph score, confirmed live and backfilled. dateColumn is the indicator's own
  // `date`, not fetched_at, so this reads whether the series is actually being kept current --
  // same cadence expectation as OHLCV since these are computed off daily bars.
  { id: 'marketsmojo-technical-history-freshness', label: 'marketsmojo_technical_history (MACD/RSI/BB/KST/MA/Dow/OBV/IndiGraph series)',
    category: 'signals', critical: false, table: 'marketsmojo_technical_history', dateColumn: 'date', warnDays: 3, failDays: 5 },

  // Written by trendlyneDailyFetchService.ts's runTrendlyneMetricsBulkFetch() (one bulk sweep of
  // every ACTIVE symbol per weekday since 2026-11-19; before that a top-500 per-symbol fan-out).
  // Not consumed by scoring (deliberate, see METRIC_COLUMNS' comment) so this is warn-only.
  { id: 'trendlyne-stock-metrics-history-freshness', label: 'trendlyne_stock_metrics_history (PEG/PBV/institutional-holding/growth params, unconsumed)',
    category: 'reference', critical: false, table: 'trendlyne_stock_metrics_history', dateColumn: 'date', warnDays: 3 },

  // reference
  // Found 2026-08-13 (fetcher-accuracy-review sweep): asm_gsm_fetcher.py and
  // index_membership_fetcher.py both UPDATE nse_stocks in place (surveillance flags /
  // Nifty50-200-Midcap150-Smallcap250 membership) rather than writing a dedicated dated table,
  // so neither had ever gotten a freshness check -- the standard factory still applies since
  // both fetchers stamp their own *_updated_at column on every write. asm_gsm_fetcher.py runs
  // daily (queues.ts, ml-daily-ops), so 5/10 is already loose relative to its cadence -- a few
  // days' staleness on surveillance flags is a real-world non-event (ASM/GSM entries are rare).
  { id: 'nse-stocks-surveillance-freshness', label: 'nse_stocks.is_asm/gsm_stage (ASM/GSM surveillance flags)',
    category: 'reference', critical: false, table: 'nse_stocks', dateColumn: 'surveillance_updated_at', warnDays: 5, failDays: 10 },
  // index_membership_fetcher.py's own docstring says "Run weekly" and it is wired only into
  // nse-sync-weekly (jobs/sync.jobs.ts, cron '0 2 * * 0' -- Sunday), NOT the daily chain the
  // comment above used to claim it shared with asm-gsm. At 5/10-day thresholds this false-warned
  // every Thu/Fri/Sat of every week (5+ days since the last Sunday run, every week, by
  // construction) -- caught 2026-08-14 from a real daily digest warning at 5.1d. Recalibrated to
  // this file's own established weekly-cadence pair (10/16, see historical-fundamentals-freshness
  // and tl-financial-quality-freshness) instead of the daily 5/10 default.
  { id: 'nse-stocks-index-flags-freshness', label: 'nse_stocks index membership flags (Nifty50/100/200/Midcap150/Smallcap250)',
    category: 'reference', critical: false, table: 'nse_stocks', dateColumn: 'index_flags_updated_at', warnDays: 10, failDays: 16 },
  { id: 'news-broker-calls-freshness', label: 'news_broker_calls (broker calls read from headlines)',
    category: 'reference', critical: false, table: 'news_broker_calls', dateColumn: 'first_seen_at', warnDays: 5, failDays: 10 },
  { id: 'mc-broker-reco-freshness', label: 'mc_broker_reco',
    category: 'reference', critical: false, table: 'mc_broker_reco', dateColumn: 'fetched_at', warnDays: 5, failDays: 10 },
  // Found 2026-08-13 (data-coverage-audit): moneycontrol_fetcher.py writes this (analyst
  // high/mean/low price targets) but no consumer reads it anywhere in the codebase --
  // low-priority per this file's own "orphaned table nothing reads" prioritisation, but the
  // freshness-check mandate is unconditional per live datasource, orphaned or not.
  { id: 'mc-price-forecast-freshness', label: 'mc_price_forecast (analyst target high/mean/low -- currently unconsumed)',
    category: 'reference', critical: false, table: 'mc_price_forecast', dateColumn: 'fetched_at', warnDays: 5, failDays: 10 },
  { id: 'mc-chart-patterns-freshness', label: 'mc_chart_patterns',
    category: 'reference', critical: false, table: 'mc_chart_patterns', dateColumn: 'fetched_at', warnDays: 3, failDays: 5 },
  // Found 2026-08-13 (fetcher-accuracy-review sweep, batch 2): mc_chart_patterns_fetcher.py's
  // sibling table, same fetcher/schedule as the entry right above.
  { id: 'mc-pattern-signals-freshness', label: 'mc_pattern_signals (per-stock bull/bear pattern-signal counts)',
    category: 'reference', critical: false, table: 'mc_pattern_signals', dateColumn: 'date', warnDays: 3, failDays: 5 },
  { id: 'market-breadth-freshness', label: 'market_breadth (advance/decline)',
    category: 'reference', critical: false, table: 'market_breadth', dateColumn: 'date', warnDays: 3, failDays: 5 },
  // mc_advance_decline_fetcher.py's own dedicated table (market_breadth above is its second,
  // shared write target) -- same fetcher/schedule.
  { id: 'mc-advance-decline-freshness', label: 'mc_advance_decline (MC NSE advance/decline ratio)',
    category: 'reference', critical: false, table: 'mc_advance_decline', dateColumn: 'date', warnDays: 3, failDays: 5 },
  { id: 'preopen-snapshot-freshness', label: 'preopen_snapshot',
    category: 'reference', critical: false, table: 'preopen_snapshot', dateColumn: 'snapshot_date', warnDays: 3, failDays: 5 },
  // preopen_fetcher.py's per-stock sibling table to preopen_snapshot right above.
  { id: 'preopen-stock-snapshot-freshness', label: 'preopen_stock_snapshot (per-stock pre-open IEP/imbalance)',
    category: 'reference', critical: false, table: 'preopen_stock_snapshot', dateColumn: 'snapshot_date', warnDays: 3, failDays: 5 },
  // AF-20261203-10: three sweeps a trading day of best-five depth; a single quiet day is worth a look.
  { id: 'orderflow-minute-freshness', label: 'orderflow_minute (one-minute order-flow summaries from the HeatCharting stream)', category: 'flows', critical: false, table: 'orderflow_minute', dateColumn: 'minute', warnDays: 3, failDays: 5 },
  { id: 'nse-orderbook-depth-freshness', label: 'nse_orderbook_depth (F&O best-five depth in the continuous session)',
    category: 'flows', critical: false, table: 'nse_orderbook_depth', dateColumn: 'observed_at', warnDays: 3, failDays: 5 },
  { id: 'nt-fno-dashboard-freshness', label: 'nt_fno_dashboard (NiftyTrader F&O dashboard)',
    category: 'reference', critical: false, table: 'nt_fno_dashboard', dateColumn: 'date', warnDays: 3, failDays: 5 },
  // AF-20261120-01: NSE most-active contracts and OI spurts (replace trendlyne_fno_activity, unscheduled),
  // dated by NSE's closing-snapshot timestamp, one session per ml-nightly-extras run.
  { id: 'nse-fo-activity-contracts-freshness', label: 'nse_fo_activity_contracts (NSE most-active + OI-spurt contracts)',
    category: 'options', critical: false, table: 'nse_fo_activity_contracts', dateColumn: 'trade_date',
    nativeDateColumn: true, warnDays: 2, failDays: 4 },
  { id: 'nse-fo-oi-spurts-underlyings-freshness', label: 'nse_fo_oi_spurts_underlyings (NSE OI change per F&O underlying)',
    category: 'options', critical: false, table: 'nse_fo_oi_spurts_underlyings', dateColumn: 'trade_date',
    nativeDateColumn: true, warnDays: 2, failDays: 4 },
  { id: 'mc-pricefeed-daily-freshness', label: 'mc_pricefeed_daily (IND_PE/CAGR/consensus/delivery)',
    category: 'reference', critical: false, table: 'mc_pricefeed_daily', dateColumn: 'date', warnDays: 3, failDays: 5 },
  { id: 'extra-endpoint-responses-recency', label: 'extra_endpoint_responses',
    category: 'reference', critical: false, table: 'extra_endpoint_responses', dateColumn: 'updated_at', warnDays: 10 },
  // news_sentiment_items -- a TS-side (not Python) live datasource, so it fell outside the
  // 2026-08-03 runPython()-call-site sweep above; genuinely never had a freshness check
  // despite being written by 4 sources (market-wide RSS, per-company Google News, BSE
  // announcements, and now GNews). tradingDayAware:false -- news happens on weekends/holidays
  // too, unlike the NSE-trading-day-gated tables above. warnDays kept tight since the
  // fastest of its writers (market-wide RSS) runs every 15 min.
  { id: 'news-sentiment-freshness', label: 'news_sentiment_items (RSS + Google News + BSE + GNews)',
    category: 'reference', critical: false, table: 'news_sentiment_items', dateColumn: 'fetched_at',
    tradingDayAware: false, warnDays: 1, failDays: 3 },
  // Found 2026-08-13 (data-coverage-audit, TS-side sweep): news_articles/market_sentiment_
  // snapshots are written by the SAME news-sentiment job as news_sentiment_items right above
  // but had no checks of their own -- calibrated identically (same job, same cadence).
  { id: 'news-articles-freshness', label: 'news_articles (BSE event classifier input)',
    category: 'reference', critical: false, table: 'news_articles', dateColumn: 'timestamp',
    nativeDateColumn: true, tradingDayAware: false, warnDays: 1, failDays: 3 },
  { id: 'market-sentiment-snapshots-freshness', label: 'market_sentiment_snapshots',
    category: 'reference', critical: false, table: 'market_sentiment_snapshots', dateColumn: 'snapshot_at',
    nativeDateColumn: true, tradingDayAware: false, warnDays: 1, failDays: 3 },
  // fundamentalsSyncService.ts's runFullFundamentalsSync() runs weekly ('fundamentals-sync-
  // weekly' cron) -- calibrated like tl_financial_quality above (10/16 days), not the 3/5-day
  // daily-cadence default, or this would false-warn every week between syncs.
  { id: 'historical-fundamentals-freshness', label: 'historical_fundamentals (dated fundamentals time series)',
    category: 'fundamentals', critical: false, table: 'historical_fundamentals', dateColumn: 'date', warnDays: 10, failDays: 16 },
  // gdelt_sentiment's freshness check was removed with its job (retired 2026-09-11, see queues.ts):
  // a check on a deliberately unscheduled table can only ever go red.
  // mover_snapshots (mover_screener_fetcher.py, added 2026-08-25) shipped with a
  // live_datasource test but no freshness check -- exactly the mandate gap this file's own
  // header warns about, found during a 2026-08-27 CLAUDE.md-vs-codebase review. Written by
  // 'mover-intraday-capture' (hourly 09:30-13:30 IST weekdays) and the daily calc+live run
  // inside the main scan chain, so trade_date should advance every trading day; 3/5-day
  // thresholds match stock-delivery-volume-freshness's reasoning above. trade_date is TEXT,
  // not a native DATE column.
  { id: 'mover-snapshots-freshness', label: 'mover_snapshots (ground-truth mover screener captures)',
    category: 'flows', critical: false, table: 'mover_snapshots', dateColumn: 'trade_date',
    warnDays: 3, failDays: 5 },

  // 2026-09-14 coverage gap audit (user ask: every datasource table monitored or documented as
  // excluded): et_cashflow_history is financial_ratios_fetcher.py's second write target via
  // ET_Stats cash-flow endpoints -- finstack_cashflow_history and tl_financial_quality were both
  // already checked, this one fell through the 2026-08-03 sweep because the same fetcher shares
  // those tables. It shares the exact 20-day per-symbol smart cadence above, so it must use
  // the same 23/30 calendar-day envelope rather than a weekly 10/16 pair. Fail remains critical:
  // NOT acceptable: it was the probe for AF-20260912-01 (the 13 US-listed companies stored under
  // NSE tickers) and would have caught it on 2026-09-01 instead of 11 days later.
  { id: 'et-cashflow-history-recency', label: 'et_cashflow_history (ET Stats cash flow, INR/currency guard)',
    category: 'fundamentals', critical: true, table: 'et_cashflow_history', dateColumn: 'fetched_at',
    tradingDayAware: false, warnDays: 23, failDays: 30 },
  // 2026-09-14 coverage gap audit: intraday_breadth_snapshots (intradayBreadth.ts breadth scan,
  // level-1/level-2 capture every 15 min during market hours, 1,173 rows). Same cadence as its
  // checked sibling market_breadth (date column native DATE).
  { id: 'intraday-breadth-snapshots-freshness', label: 'intraday_breadth_snapshots (intraday breadth scan)',
    category: 'reference', critical: false, table: 'intraday_breadth_snapshots', dateColumn: 'snapshot_at',
    tradingDayAware: true, warnDays: 1, failDays: 2 },
  // ── semantic control plane (added 2026-09-25) ───────────────────────────────
  // These are not external datasources; they are the semantic/decision layer itself
  // (ontology build -> contracts, identity sync -> issuer/instrument/listing, ranker
  // evidence -> decision event/evidence). They are registered here rather than in
  // EXCLUDED_TABLES so the coverage gate monitors them like every other landing table.
  //
  // All entries are warn-only on purpose until the layer is scheduled and backfilled:
  // an empty semantic table before `python -m ontology build` is expected state, not a
  // failure, and emptyDetail says so instead of repeating "is empty" every run. Once
  // `market_decision_event` is emitted nightly by the ranker, tighten it to failDays 5.
  // market_claim_evidence has no timestamp column, so it takes an EXCLUDED_TABLES entry.
  { id: 'semantic-data-contract-freshness', label: 'market_data_contract (executable ontology contracts)',
    category: 'reference', critical: false, table: 'market_data_contract', dateColumn: 'updated_at',
    warnDays: 10, emptyDetail: 'semantic layer not materialized yet (run `ontology build`)' },
  { id: 'semantic-feature-definition-freshness', label: 'semantic_feature_definition (materialized feature/label contracts)',
    category: 'reference', critical: false, table: 'semantic_feature_definition', dateColumn: 'updated_at',
    warnDays: 10, emptyDetail: 'semantic layer not materialized yet (run `ontology build`)' },
  { id: 'semantic-data-watermark-freshness', label: 'market_data_watermark (producer completeness watermarks)',
    category: 'reference', critical: false, table: 'market_data_watermark', dateColumn: 'recorded_at',
    nativeDateColumn: true, warnDays: 3, emptyDetail: 'no producer has published a completeness watermark yet' },
  { id: 'semantic-issuer-freshness', label: 'market_issuer (canonical issuer identities)',
    category: 'reference', critical: false, table: 'market_issuer', dateColumn: 'recorded_at',
    nativeDateColumn: true, warnDays: 10, emptyDetail: 'identity sync not materialized yet (run `ontology identity`)' },
  { id: 'semantic-instrument-freshness', label: 'market_instrument (canonical ISIN-first instruments)',
    category: 'reference', critical: false, table: 'market_instrument', dateColumn: 'recorded_at',
    nativeDateColumn: true, warnDays: 10, emptyDetail: 'identity sync not materialized yet (run `ontology identity`)' },
  { id: 'semantic-listing-freshness', label: 'market_listing (exchange/segment/symbol listings)',
    category: 'reference', critical: false, table: 'market_listing', dateColumn: 'recorded_at',
    nativeDateColumn: true, warnDays: 10, emptyDetail: 'identity sync not materialized yet (run `ontology identity`)' },
  { id: 'semantic-identifier-freshness', label: 'market_identifier (provider-qualified identifier mappings)',
    category: 'reference', critical: false, table: 'market_identifier', dateColumn: 'recorded_at',
    nativeDateColumn: true, warnDays: 10, emptyDetail: 'identity sync not materialized yet (run `ontology identity`)' },
  { id: 'semantic-identifier-gap-freshness', label: 'market_identifier_gap (unresolvable provider identifiers)',
    category: 'reference', critical: false, table: 'market_identifier_gap', dateColumn: 'last_seen',
    nativeDateColumn: true, warnDays: 14, emptyDetail: 'no identifier collision recorded (healthy when identity is materialized)' },
  { id: 'semantic-graph-node-freshness', label: 'market_graph_node (bitemporal instance-graph nodes)',
    category: 'reference', critical: false, table: 'market_graph_node', dateColumn: 'recorded_at',
    nativeDateColumn: true, warnDays: 10, emptyDetail: 'instance graph not materialized yet (run `ontology identity`)' },
  { id: 'semantic-graph-edge-freshness', label: 'market_graph_edge (typed bitemporal assertions)',
    category: 'reference', critical: false, table: 'market_graph_edge', dateColumn: 'recorded_at',
    nativeDateColumn: true, warnDays: 10, emptyDetail: 'instance graph not materialized yet (run `ontology identity`)' },
  { id: 'semantic-market-evidence-freshness', label: 'market_evidence (source evidence linked to canonical claims)',
    category: 'signals', critical: false, table: 'market_evidence', dateColumn: 'recorded_at',
    nativeDateColumn: true, warnDays: 3, emptyDetail: 'no canonical ranker evidence materialized yet', reusePassForMs: HEAVY_PASS_REUSE_MS },
  { id: 'semantic-market-claim-freshness', label: 'market_claim (status-bearing canonical recommendation claims)',
    category: 'signals', critical: false, table: 'market_claim', dateColumn: 'recorded_at',
    nativeDateColumn: true, warnDays: 3, emptyDetail: 'no canonical recommendation claim materialized yet' },
  { id: 'semantic-decision-event-freshness', label: 'market_decision_event (append-only decision contracts)',
    category: 'signals', critical: false, table: 'market_decision_event', dateColumn: 'created_at',
    nativeDateColumn: true, warnDays: 3, emptyDetail: 'no decision evidence bundle emitted yet (deploy the semantic migration, then run the ranker)' },
  { id: 'semantic-decision-evidence-freshness', label: 'market_decision_evidence (structured support/contradiction/veto)',
    category: 'signals', critical: false, table: 'market_decision_evidence', dateColumn: 'available_at',
    nativeDateColumn: true, warnDays: 3, emptyDetail: 'no decision evidence emitted yet (deploy the semantic migration, then run the ranker)' },
  { id: 'semantic-decision-outcome-freshness', label: 'market_decision_outcome (realized decision outcomes by label/horizon)',
    category: 'signals', critical: false, table: 'market_decision_outcome', dateColumn: 'created_at',
    nativeDateColumn: true, warnDays: 10, emptyDetail: 'no decision outcome recorded yet (resolve outcomes after the horizon elapses)', reusePassForMs: HEAVY_PASS_REUSE_MS },
  { id: 'technical-signal-observation-freshness', label: 'technical_signal_observations (immutable wide-row mutation ledger)',
    category: 'signals', critical: false, table: 'technical_signal_observations', dateColumn: 'recorded_at',
    nativeDateColumn: true, tradingDayAware: true, warnDays: 2, failDays: 5,
    emptyDetail: 'observation trigger has not journalled a technical_signals mutation yet' },
];

/**
 * The ids of every check tagged `assertsStaticProperty` (see the interface doc comment).
 *
 * The marker deliberately lives on the check object, so each exemption carries its reason beside
 * the assertion it covers. But `dq-uninformative-checks` grades itself in SQL, and SQL cannot see
 * object properties -- it can only match ids. This set is the bridge between the two.
 *
 * It is deliberately NOT a blanket allowlist: entries are added one at a time, each with the
 * reason documented at the check, and `dataQualityChecks.test.ts` pins this set in exact
 * agreement with the tagged checks so neither half can drift or grow silently.
 */
export const DQ_STATIC_PROPERTY_CHECK_IDS: ReadonlySet<string> = new Set([
  'screener-semantic-bias-integrity',
  'fundamental-observation-writer-contract',
  'market-endpoint-tick-label-honesty',
  'signal-source-case-collision',
  'signal-source-table-coverage',
  'signal-outcomes-label-definition-consistent',
  'quant-scores-history-column-parity',
]);

/** SQL literal list for {@link DQ_STATIC_PROPERTY_CHECK_IDS}, interpolated into the meta-check. */
const DQ_STATIC_PROPERTY_CHECK_ID_SQL = [...DQ_STATIC_PROPERTY_CHECK_IDS]
  .map(id => `'${id}'`)
  .join(', ');

/**
 * technical_signals columns that were DELIBERATELY retired, mapped to why.
 *
 * The table gains and retires writers over time, so a retired column goes 100% NULL -- which is
 * byte-for-byte the same shape as an accidental writer death. Without a record of intent the two
 * are indistinguishable, so the check can only ask a human to re-confirm the same retirement every
 * morning until it slides out of the reference window on its own.
 *
 * That auto-clear is real but slow, and its claim ages with the data: cs_score stopped on
 * 2026-08-31 and sat at rank 18 of a 20-date window, so it would keep warning for roughly two
 * more sessions. Measured live 2026-09-24: NULL on all 16 dates since 2026-08-28, with no writer
 * change since, i.e. the warning was guaranteed to repeat and could never be acted on.
 *
 * Keyed by column name, valued by the reason. The reason is the thing a reviewer needs at the
 * exact moment they consider adding an entry, so it lives on the same line as the exemption and an
 * entry cannot be added silently. Adding a column here does NOT stop it being checked -- it only
 * stops an already-decided retirement from being reported as an open question.
 */
export const RETIRED_TECHNICAL_SIGNAL_COLUMNS: Record<string, string> = {
  cs_score:
    'cs_ranker DECOMMISSIONED 2026-08-31 (held-out rank correlation 0.176, then misread as an AUC; retest AF-20261227-23). Its --score job ' +
    'is unscheduled, so the column is permanently NULL by design, not by defect.',
  movement_probability:
    'movement_predictor removed from the nightly chain on 2026-11-19 (AF-20261119-18); ' +
    'no measured consumer justified daily retraining. Re-enable only with measured consumer evidence.',
};

/** SQL literal list for {@link RETIRED_TECHNICAL_SIGNAL_COLUMNS}. */
const RETIRED_TECHNICAL_SIGNAL_COLUMNS_SQL = Object.keys(RETIRED_TECHNICAL_SIGNAL_COLUMNS)
  .map(col => `'${col}'`)
  .join(', ');

/** The horizons the ranker emits and the UI filters on. Source of truth: unified_ranker.py's
 *  CANONICAL_TIMEFRAMES (parity pinned in dataQualityChecks.test.ts). LONG_TERM is absent on
 *  purpose: it was folded onto POSITIONAL on 2026-10-03 (commit 8645d47c, AF-20261001-06), so it
 *  is a retired label and is only ever expected via the trailing-window rule. A canonical horizon
 *  missing from the latest ranking day fails and never ages out; changing this list is a reviewed
 *  edit alongside the ranker's tuple. */
export const CANONICAL_TIMEFRAMES = ['INTRADAY', 'SWING', 'POSITIONAL'] as const;

// Sessions NSE declares on a day that is otherwise closed; market_holidays records closures only.
export const NSE_SPECIAL_SESSIONS: string[] = ['2026-11-08']; // Diwali Muhurat

// Symbol and ISIN changed together (a relisting after a restructuring), so nse_symbol_isin cannot join the two. Each pair was matched
// on 42 or more days of equal traded value (AF-20261229-08): [symbol, earlier NSE symbol, its last day].
const RELISTED = [
  ['3IINFOLTD', '3IINFOTECH', '2021-08-27'], ['ACL', 'ANDHRACEMT', '2023-03-02'], ['DIACABS', 'DIAPOWER', '2022-09-12'],
  ['DIGJAMLMTD', 'DIGJAMLTD', '2021-03-02'], ['ESSENTIA', 'INTEGRA', '2022-02-28'], ['GATEWAY', 'GDL', '2022-01-04'],
  ['MICEL', 'MIC', '2021-06-21'], ['MOL', 'MEGH', '2021-05-17'], ['RAJRILTD', 'RAJRAYON', '2021-10-22'],
  ['SPLPETRO', 'SUPPETRO', '2022-04-06'], ['SWANDEF', 'RNAVAL', '2023-07-13'], ['VHLTD', 'VICEROY', '2023-10-19'],
  ['WAAREEINDO', 'INDOSOLAR', '2022-06-24'],
];
// Older bars nobody can judge: terms of the capital reduction not confirmed (the first five), or no NSE row in our archive.
const NOT_COMPARABLE = ['ABMINTLLTD', 'BOHRAIND', 'SEJALLTD', 'SICALLOG', 'UEL', 'EUROTEXIND', 'GFSTEELS', 'NAGREEKCAP', 'SELMC', 'TFL'];

export const DATA_QUALITY_CHECKS: DataQualityCheck[] = [
  {
    id: 'nse-ticker-mapping-audit',
    label: 'Weekly NSE and provider ticker-mapping audit',
    category: 'reference',
    critical: false,
    sql: `SELECT completeness_status, expected_rows, accepted_rows, rejected_rows,
                 source_version, recorded_at
            FROM market_data_watermark
           WHERE dataset = 'nse_ticker_mapping_audit' AND partition_key = 'ALL'
           LIMIT 1`,
    evaluate: (row, now) => {
      if (!row) return { status: 'warn', detail: 'No weekend ticker-mapping audit has completed yet.' };
      const age = daysStale(row.recorded_at, now);
      if (age == null) return { status: 'fail', detail: 'Ticker-mapping audit watermark has no valid recorded_at.' };
      if (age > 10) return { status: 'warn', detail: `Last ticker-mapping audit was ${fmtDays(age)} old.` };
      const findings = Number(row.rejected_rows) || 0;
      if (row.completeness_status !== 'complete' || findings > 0) {
        return { status: 'warn', detail: `${findings} mapping finding(s) across ${Number(row.expected_rows) || 0} NSE symbols; `
          + `latest source ${row.source_version ?? 'unknown'}, provider IDs are report-only until directly verified.` };
      }
      return { status: 'pass', detail: `All ${Number(row.expected_rows) || 0} NSE symbols pass the weekly mapping audit (${row.source_version ?? 'source version unknown'}).` };
    },
  },
  {
    id: 'xbrl-observation-latest-integrity',
    label: 'Latest XBRL observation has a consistent identity',
    category: 'signals',
    critical: false,
    // The detail names the observation it read (2026-11-06): a constant pass line read as a frozen
    // input to dq-uninformative-checks while 589 observations landed in three days.
    sql: `SELECT id, symbol, source_url,
                 COALESCE(jsonb_typeof(payload) = 'object'
                   AND payload->>'symbol' = symbol
                   AND payload->>'source_url' = source_url
                   AND payload->>'period_end' = to_char(period_end, 'YYYY-MM-DD')
                   AND payload->>'filing_period' = filing_period, false) AS identity_consistent
            FROM nse_filing_financial_observations ORDER BY id DESC LIMIT 1`,
    evaluate: (row) => {
      if (!row) return { status: 'warn', detail: 'No prospective XBRL observation captured yet; waiting for a new parse.' };
      return row.identity_consistent === true
        ? { status: 'pass', detail: `Latest XBRL observation #${row.id} (${row.symbol}) identity matches its payload; coverage is not established.` }
        : { status: 'fail', detail: 'Latest XBRL observation identity does not match its payload.' };
    },
  },
  {
    id: 'screener-membership-run-integrity',
    label: 'Latest timestamped screener membership run has consistent count',
    category: 'signals',
    critical: false,
    reusePassForMs: HEAVY_PASS_REUSE_MS,
    sql: `SELECT membership_count,
                 CASE WHEN jsonb_typeof(memberships) = 'array'
                      THEN jsonb_array_length(memberships) ELSE NULL END AS actual_count
            FROM screener_membership_runs ORDER BY captured_at DESC, id DESC LIMIT 1`,
    evaluate: (row) => {
      if (!row) return { status: 'warn', detail: 'No timestamped membership run captured yet.' };
      if (row.membership_count == null || row.actual_count == null ||
          !Number.isFinite(Number(row.membership_count)) || !Number.isFinite(Number(row.actual_count)) ||
          Number(row.membership_count) < 0 || Number(row.membership_count) !== Number(row.actual_count)) {
        return { status: 'fail', detail: 'Latest membership count does not match its captured array.' };
      }
      const count = Number(row.membership_count);
      return count === 0
        ? { status: 'warn', detail: 'Latest membership run is empty.' }
        : { status: 'pass', detail: `Latest membership run has ${count} captured entries.` };
    },
  },
  // ── OHLCV ──────────────────────────────────────────────────────────────
  {
    id: 'ohlcv-freshness-coverage',
    label: 'OHLCV freshness & universe coverage',
    category: 'ohlcv',
    critical: true,
    // stock_ohlcv.date is a native DATE: compare it as one. Casting it to text to match the
    // translated date('now', ...) defeated chunk exclusion -- 1,220ms / 42 chunks vs 207ms / 2 chunks,
    // measured 2026-09-11, every 15 minutes (see dataQualityChecksSargable.test.ts).
    sql: `SELECT MAX(date) AS last_date, COUNT(DISTINCT symbol) AS symbols
          FROM stock_ohlcv WHERE date >= current_date - 10`,
    evaluate: (row, now) => {
      const stale = tradingDaysStale(row?.last_date, now);
      const symbols = Number(row?.symbols) || 0;
      if (stale == null) return { status: 'fail', detail: 'No stock_ohlcv rows in the last 10 days' };
      if (symbols < 300) return { status: 'fail', detail: `Only ${symbols} distinct symbols refreshed in 10d (expected 300+)` };
      if (stale > 5) return { status: 'fail', detail: `Latest bar is ${fmtDays(stale)} old, ${symbols} symbols` };
      if (stale > 3) return { status: 'warn', detail: `Latest bar is ${fmtDays(stale)} old, ${symbols} symbols` };
      return { status: 'pass', detail: `${symbols} symbols, latest bar ${fmtDays(stale)} old` };
    },
  },
  {
    id: 'ohlcv-bar-plausibility',
    label: 'OHLCV bar plausibility (positive, coherent daily range)',
    category: 'ohlcv',
    critical: true,
    // AF-20260917-22 companion fix: this check's own label and contract are "high>=low,
    // close>0" — GENUINELY malformed bars. It also counted `is_suspect = 1` rows as bad,
    // conflating two different states: is_suspect is the QUARANTINE flag written by the
    // closed-session repair/ingest guards for known-bad bars (excluded from every
    // measurement panel by spec), and UNflagged fabricated days have their own critical
    // check below (ohlcv-fabricated-session). Live 2026-09-18: 8,201 recent bars held
    // 1,047 is_suspect flags (1,045 of them the already-quarantined 2026-09-14 holiday
    // fabrication) vs exactly 2 genuinely malformed (close <= 0) — so the check read
    // "12.8% malformed" and fired its CRITICAL alarm daily on a state that was already
    // detected, quarantined and panel-safe. The suspect count stays in the detail (and
    // warns above 5% — a large quarantine jump means new contamination upstream even if
    // every bad row is correctly flagged, e.g. a partially-fabricated day that the
    // >=95%-flat detector below cannot see).
    sql: `SELECT
            (SELECT COUNT(*) FROM stock_ohlcv WHERE date >= current_date - 5
               AND (close <= 0 OR low <= 0 OR high < low OR high / NULLIF(low, 0) > 3)) AS bad,
            (SELECT COUNT(*) FROM stock_ohlcv WHERE date >= current_date - 5) AS total,
            (SELECT COUNT(*) FROM stock_ohlcv WHERE date >= current_date - 5
               AND COALESCE(is_suspect, 0) = 1) AS suspect`,
    evaluate: (row) => {
      const ratio = safeRatio(row?.bad, row?.total);
      const total = Number(row?.total) || 0;
      const suspect = Number(row?.suspect) || 0;
      const suspectNote = suspect > 0
        ? `; ${suspect} quarantined is_suspect=1 rows excluded (panel-safe; watched by ohlcv-fabricated-session)`
        : '';
      if (total === 0) return { status: 'fail', detail: 'No bars in the last 5 days to evaluate' };
      if (ratio > 0.05) return { status: 'fail', detail: `${(ratio * 100).toFixed(1)}% of recent bars are malformed (${row?.bad}/${total})${suspectNote}` };
      if (ratio > 0.01 || suspect / total > 0.05) {
        return { status: 'warn', detail: `${(ratio * 100).toFixed(1)}% of recent bars are malformed (${row?.bad}/${total})${suspectNote}` };
      }
      return { status: 'pass', detail: `${(ratio * 100).toFixed(2)}% malformed (${row?.bad}/${total})${suspectNote}` };
    },
  },
  {
    id: 'intraday-ohlcv-bar-plausibility',
    label: 'intraday_ohlcv 15m bars have positive prices (last 7 days)',
    category: 'ohlcv',
    critical: true,
    // AF-20261221-05: a vendor's empty slot stored as 0 stopped out ~6,000 graded outcomes while freshness stayed green.
    sql: `SELECT COUNT(*) FILTER (WHERE open <= 0 OR high <= 0 OR low <= 0 OR close <= 0) AS bad, COUNT(*) AS total
          FROM intraday_ohlcv WHERE interval = '15m' AND datetime >= NOW() - INTERVAL '7 days'`,
    evaluate: (row) => {
      const bad = Number(row?.bad) || 0;
      const total = Number(row?.total) || 0;
      if (bad > 0) return { status: 'fail', detail: `${bad} of ${total} bars carry a price of 0 or less` };
      if (total === 0) return { status: 'warn', detail: 'No 15m bars in the last 7 days to evaluate' };
      return { status: 'pass', detail: `0 of ${total} bars carry a price of 0 or less` };
    },
  },
  {
    id: 'intraday-ohlcv-exchange-range',
    label: '15m bars stay inside the exchange day range (latest exchange session)',
    category: 'ohlcv',
    critical: false,
    // AF-20261221-05: back-adjusted or wrong-instrument bars in the raw 15m table grade trades at false prices.
    sql: `WITH d AS (SELECT MAX(date) AS d FROM nse_universe_history),
          b AS (SELECT symbol, MAX(high) AS hi, MIN(low) AS lo FROM intraday_ohlcv
                WHERE interval = '15m' AND low > 0
                  AND datetime >= (SELECT d::timestamp AT TIME ZONE 'Asia/Kolkata' FROM d)
                  AND datetime < (SELECT (d + 1)::timestamp AT TIME ZONE 'Asia/Kolkata' FROM d)
                GROUP BY symbol)
          SELECT COUNT(*) FILTER (WHERE b.hi > u.high * 1.02 OR b.lo < u.low * 0.98) AS outside,
                 COUNT(*) AS compared, MAX(u.date)::text AS day
          FROM b JOIN nse_universe_history u ON u.symbol = b.symbol AND u.date = (SELECT d FROM d)`,
    evaluate: (row) => {
      const outside = Number(row?.outside) || 0;
      const compared = Number(row?.compared) || 0;
      if (compared === 0) return { status: 'warn', detail: 'No symbol has both 15m bars and an exchange row for the latest session' };
      const share = outside / compared;
      const detail = `${outside} of ${compared} symbols have a 15m price more than 2% outside the exchange range on ${row?.day}`;
      return { status: share > 0.05 ? 'fail' : share > 0.01 ? 'warn' : 'pass', detail };
    },
  },
  {
    id: 'intraday-ohlcv-copied-bars',
    label: 'No identical 15m bar shared by many symbols (fixture or wrong-instrument rows)',
    category: 'ohlcv',
    critical: true,
    // AF-20261221-05: a test wrote the same three bars for 2,356 symbols into production.
    sql: `SELECT COUNT(*) FILTER (WHERE n > 20) AS groups, COALESCE(MAX(n), 0) AS widest, COALESCE(SUM(n), 0) AS checked
          FROM (SELECT COUNT(*) AS n FROM intraday_ohlcv
                WHERE interval = '15m' AND datetime >= NOW() - INTERVAL '7 days' AND volume > 0
                GROUP BY datetime, open, high, low, close, volume) g`,
    evaluate: (row) => {
      const groups = Number(row?.groups) || 0;
      const checked = Number(row?.checked) || 0;
      if (groups > 0) return { status: 'fail', detail: `${groups} identical bar(s) shared by more than 20 symbols, the widest by ${row?.widest}` };
      if (checked === 0) return { status: 'warn', detail: 'No traded 15m bars in the last 7 days to evaluate' };
      return { status: 'pass', detail: `No bar among ${checked} traded bars is shared by more than 20 symbols` };
    },
  },
  {
    id: 'outcomes-impossible-excursion',
    label: 'Graded outcomes have possible prices (last 7 days)',
    category: 'scoring',
    critical: false,
    reusePassForMs: HEAVY_PASS_REUSE_MS,
    // AF-20261221-05: a -100% excursion or a zero exit price means the grader read a broken bar.
    // On a Sell signal the same zero price reads as exactly +100% and books a WIN.
    sql: `SELECT COUNT(*) FILTER (WHERE intraday_min_return_pct <= -90 OR exit_price <= 0
                 OR intraday_max_return_pct BETWEEN 99.99 AND 100.01) AS impossible, COUNT(*) AS checked
          FROM unified_signal_outcomes WHERE computed_at >= NOW() - INTERVAL '7 days'`,
    evaluate: (row) => {
      const n = Number(row?.impossible) || 0;
      const detail = `${n} of ${Number(row?.checked) || 0} outcomes show a price of 0: a fall of 90% or more, exactly +100%, or an exit price of 0 or less`;
      return { status: n > 100 ? 'fail' : n > 0 ? 'warn' : 'pass', detail };
    },
  },
  {
    id: 'core-universe-daily-bars',
    label: 'Core names: every traded stock has a correct daily bar for the last session',
    category: 'ohlcv',
    critical: true,
    // The core names are what gets served and graded first, so one wrong bar is worth a page.
    // A later split/bonus back-adjusts the stored bar, so it is not compared for those names.
    sql: `WITH s AS (SELECT MAX(date) AS d FROM nse_universe_history WHERE date < (NOW() AT TIME ZONE 'Asia/Kolkata')::date),
          p AS (SELECT u.symbol,
                  CASE WHEN o.symbol IS NULL THEN 'no bar'
                       WHEN o.is_suspect = 1 THEN 'suspect'
                       WHEN ABS(o.close / NULLIF(u.close, 0) - 1) > 0.01 AND NOT EXISTS (
                              SELECT 1 FROM corporate_actions c WHERE c.symbol = u.symbol
                              AND c.action_type IN ('SPLIT', 'BONUS') AND c.ex_date::text > u.date::text) THEN 'close differs'
                  END AS why
                FROM nse_universe_history u
                JOIN nse_stocks n ON n.symbol = u.symbol AND n.core_universe
                LEFT JOIN stock_ohlcv o ON o.symbol = u.symbol AND o.date = u.date
                WHERE u.date = (SELECT d FROM s))
          SELECT (SELECT d::text FROM s) AS day, (SELECT (NOW() AT TIME ZONE 'Asia/Kolkata')::date - d FROM s) AS age_days,
                 COUNT(*) AS traded, COUNT(why) AS bad,
                 (SELECT string_agg(symbol || ' (' || why || ')', ', ') FROM
                    (SELECT symbol, why FROM p WHERE why IS NOT NULL ORDER BY symbol LIMIT 8) q) AS names
          FROM p`,
    evaluate: (row) => {
      const traded = Number(row?.traded) || 0;
      const bad = Number(row?.bad) || 0;
      if (traded === 0) return { status: 'fail', detail: 'No core name has an exchange row for the last session' };
      if (Number(row?.age_days) > 5) return { status: 'fail', detail: `The exchange file is ${row?.age_days} days old (${row?.day}), so the core bars are unchecked` };
      if (bad > 0) return { status: 'fail', detail: `${bad} of ${traded} core names have a wrong daily bar on ${row?.day}: ${row?.names}` };
      return { status: 'pass', detail: `${traded} core names have a matching daily bar on ${row?.day}` };
    },
  },
  {
    id: 'core-universe-intraday-bars',
    label: 'Core names: complete and correct 15m bars for the last session',
    category: 'ohlcv',
    critical: true,
    // 2026-12-18: the platform stopped at 12:00 and 941 core names lost the afternoon with every freshness
    // check green. A full session is 25 bars; weekend special sessions are short by design and skip that test.
    sql: `WITH s AS (SELECT MAX(date) AS d FROM nse_universe_history WHERE date < (NOW() AT TIME ZONE 'Asia/Kolkata')::date),
          b AS (SELECT symbol, COUNT(*) AS n, MAX(high) AS hi, MIN(low) AS lo,
                       COUNT(*) FILTER (WHERE open <= 0 OR high <= 0 OR low <= 0 OR close <= 0) AS z
                FROM intraday_ohlcv
                WHERE interval = '15m'
                  AND datetime >= (SELECT d::timestamp AT TIME ZONE 'Asia/Kolkata' FROM s)
                  AND datetime < (SELECT (d + 1)::timestamp AT TIME ZONE 'Asia/Kolkata' FROM s)
                GROUP BY symbol),
          p AS (SELECT u.symbol,
                  CASE WHEN b.z > 0 THEN 'zero price'
                       WHEN b.hi > u.high * 1.02 OR b.lo < u.low * 0.98 THEN 'outside range'
                       WHEN b.symbol IS NULL THEN 'no bars'
                       WHEN b.n < 20 AND EXTRACT(ISODOW FROM u.date) < 6 THEN 'partial day'
                  END AS why
                FROM nse_universe_history u
                JOIN nse_stocks n ON n.symbol = u.symbol AND n.core_universe
                LEFT JOIN b ON b.symbol = u.symbol
                WHERE u.date = (SELECT d FROM s))
          SELECT (SELECT d::text FROM s) AS day, COUNT(*) AS traded,
                 COUNT(*) FILTER (WHERE why IN ('zero price', 'outside range')) AS wrong,
                 COUNT(*) FILTER (WHERE why IN ('no bars', 'partial day')) AS gaps,
                 (SELECT string_agg(symbol || ' (' || why || ')', ', ') FROM
                    (SELECT symbol, why FROM p WHERE why IS NOT NULL
                     ORDER BY why IN ('zero price', 'outside range') DESC, symbol LIMIT 8) q) AS names
          FROM p`,
    evaluate: (row) => {
      const traded = Number(row?.traded) || 0;
      const wrong = Number(row?.wrong) || 0;
      const gaps = Number(row?.gaps) || 0;
      if (traded === 0) return { status: 'fail', detail: 'No core name has an exchange row for the last session' };
      const detail = `${wrong} wrong and ${gaps} missing or partial of ${traded} core names on ${row?.day}`
        + (wrong + gaps > 0 ? `: ${row?.names}` : '');
      // A handful of names have no 15m feed on a normal day (0-11 over 2026-12-07..17).
      if (wrong > 0 || gaps / traded > 0.02) return { status: 'fail', detail };
      return { status: gaps > 0 ? 'warn' : 'pass', detail };
    },
  },
  {
    id: 'intraday-day-check',
    label: 'Core names: 15m sessions checked against the exchange (last 5 exchange sessions before today)',
    category: 'ohlcv',
    critical: true,
    // AF-20261224-92: 21% of core stock-days were wrong for months because nothing compared them with the exchange.
    // Unchecked means the nightly step did not run or no vendor answered; bad means the bars were taken out.
    sql: `WITH s AS (SELECT DISTINCT date FROM nse_universe_history
                     WHERE date < (NOW() AT TIME ZONE 'Asia/Kolkata')::date ORDER BY date DESC LIMIT 5)
          SELECT COUNT(DISTINCT (u.symbol, u.date)) AS traded,
                 COUNT(DISTINCT (u.symbol, u.date)) FILTER (WHERE k.status = 'verified') AS verified,
                 COUNT(DISTINCT (u.symbol, u.date)) FILTER (WHERE k.status = 'bad') AS bad, MAX(u.date)::text AS day
          FROM nse_universe_history u JOIN s ON s.date = u.date
          JOIN nse_stocks n ON n.symbol = u.symbol AND n.core_universe AND n.status = 'ACTIVE'
          LEFT JOIN intraday_day_check k ON k.symbol = u.symbol AND k.trade_date = u.date
          WHERE u.volume > 0`,
    evaluate: (row) => {
      const traded = Number(row?.traded) || 0;
      const verified = Number(row?.verified) || 0;
      const bad = Number(row?.bad) || 0;
      if (traded === 0) return { status: 'fail', detail: 'No core name has an exchange row for the last 5 sessions' };
      const share = verified / traded;
      const detail = `${verified} of ${traded} core stock-days verified up to ${row?.day}; ${bad} bad and taken out, ${traded - verified - bad} unchecked`;
      return { status: share < 0.95 ? 'fail' : share < 0.99 ? 'warn' : 'pass', detail };
    },
  },
  {
    id: 'ohlcv-corporate-action-gap',
    label: 'No new unadjusted split/bonus-shaped OHLCV gaps near corporate actions',
    category: 'ohlcv',
    critical: false,
    // AF-20261008-41. ohlcv_adjust.py writes adjustment FACTORS, not adjusted bars, while
    // stock_ohlcv's daily writers append raw prices. That left 76 split/bonus-shaped gaps for
    // technicals, ATR geometry and outcome graders to read as real moves. The repair is an
    // explicit, backup-gated production rewrite. Since 2026-12-12 (AF-20261211-03) ml-daily-ops runs
    // auto_split_repair.py, which applies it to a symbol whose every action TEJ confirms; this monitor
    // names what that leaves (no TEJ row, ratio mismatch, no factor row yet) for a manual run of the
    // dry-run-first repair. The verdict window
    // is the last 10 sessions so already-triaged historical ratio mismatches do not warn
    // forever; 45 days of bars gives LAG() prior history at the left edge. Seam definition is
    // repair_unadjusted_splits.py's: zero-volume bars are synthetic and dropped before LAG, and
    // a factor ex_date within +-5 days. An already-adjusted history has no seam, so no gap.
    // A declared action (corporate_actions SPLIT/BONUS/OTHER) counts too: the factor row comes only from
    // the weekly ohlcv_adjust run, so TECHM's 1:1 bonus of 2026-11-30 sat unseen (AF-20261203-15 a).
    sql: `WITH sessions AS (
            SELECT DISTINCT date FROM stock_ohlcv
            WHERE date >= current_date - 30
            ORDER BY date DESC LIMIT 10
          ), recent_bars AS (
            SELECT symbol, date, close,
                   LAG(close) OVER (PARTITION BY symbol ORDER BY date) AS prior_close
            FROM stock_ohlcv
            WHERE date >= current_date - 45
              AND COALESCE(is_suspect, 0) = 0
              AND volume IS DISTINCT FROM 0
          ), candidate_gaps AS (
            SELECT symbol, date
            FROM recent_bars
            WHERE date >= (SELECT MIN(date) FROM sessions)
              AND prior_close > 0
              AND ABS(close / prior_close - 1.0) > 0.35
          ), matched AS (
            SELECT DISTINCT g.symbol, g.date
            FROM candidate_gaps g
            WHERE EXISTS (SELECT 1 FROM ohlcv_adjustment_factors a WHERE a.symbol = g.symbol
                           AND a.ex_date BETWEEN g.date - 5 AND g.date + 5)
               OR EXISTS (SELECT 1 FROM corporate_actions ca WHERE ca.symbol = g.symbol
                           AND ca.action_type IN ('SPLIT', 'BONUS', 'OTHER')
                           AND ca.ex_date BETWEEN g.date - 5 AND g.date + 5)
          )
          SELECT COUNT(*) AS gap_count,
                 COUNT(DISTINCT symbol) AS symbol_count,
                 MAX(date) AS latest_gap_date,
                 (SELECT string_agg(symbol, ', ' ORDER BY symbol)
                    FROM (SELECT DISTINCT symbol FROM matched ORDER BY symbol LIMIT 5) s) AS symbols
          FROM matched`,
    evaluate: (row) => {
      const gaps = Number(row?.gap_count) || 0;
      const symbols = Number(row?.symbol_count) || 0;
      if (gaps === 0) {
        return { status: 'pass', detail: 'no >35% OHLCV gaps near a split/bonus factor in the last 10 sessions' };
      }
      return {
        status: gaps >= 5 ? 'fail' : 'warn',
        detail: `${gaps} split/bonus-shaped gap(s) across ${symbols} symbol(s) (${row?.symbols ?? '?'}), latest ${row?.latest_gap_date ?? 'unknown'}; ` +
          `dry-run \`python scripts/repair/repair_unadjusted_splits.py\`, review every ratio, then ` +
          `\`python scripts/repair/repair_unadjusted_splits.py --apply --dump-path <fresh pg_dump>\``,
      };
    },
  },
  {
    id: 'ohlcv-nse-declared-ratio',
    label: 'Every split/bonus NSE declared in 90 days is in our prices at NSE\'s ratio',
    category: 'ohlcv',
    critical: false,
    // AF-20261113-28. The gap check above needs a >35% jump left in the series, so it cannot see a 1:4 bonus never
    // applied, a wrong ratio, or an adjustment applied twice. Expected value = NSE's own ratio (nse_ratio), never the
    // yfinance `ratio` or our own factor. The step compares stored/raw close on both sides of the ex-date, so a later
    // action cancels out; `far` repeats it on an older bar to catch a history adjusted only near the ex-date.
    // Rights issues and demergers are not covered: NSE publishes no price ratio for them.
    sql: `WITH feed AS (
            SELECT MAX(ingested_at::timestamptz) AS seen FROM corporate_actions WHERE nse_ratio IS NOT NULL
          ), last AS (
            SELECT MAX(date) AS d FROM stock_ohlcv WHERE date >= current_date - 30
          ), declared AS (
            SELECT ca.symbol, ca.ex_date, EXP(-SUM(LN(ca.nse_ratio))) AS expected
            FROM corporate_actions ca, feed, last
            WHERE ca.nse_ratio > 0 AND ca.ex_date BETWEEN current_date - 90 AND last.d
              AND ca.ingested_at::timestamptz >= feed.seen - interval '12 hours'
            GROUP BY 1, 2
          ), basis AS (
            SELECT d.symbol, d.ex_date, d.expected, o.date, o.close / u.close AS r
            FROM declared d
            JOIN stock_ohlcv o ON o.symbol = d.symbol AND o.date BETWEEN d.ex_date - 60 AND d.ex_date + 15
              AND COALESCE(o.is_suspect, 0) = 0 AND o.close > 0
            JOIN LATERAL (SELECT close FROM nse_universe_history h WHERE h.symbol = o.symbol AND h.date = o.date AND h.close > 0
                          ORDER BY volume DESC NULLS LAST LIMIT 1) u ON true
            WHERE NOT EXISTS (SELECT 1 FROM ohlcv_adjustment_factors f WHERE f.symbol = d.symbol AND f.ex_date <> d.ex_date
                                AND ((f.ex_date > o.date AND f.ex_date < d.ex_date) OR (f.ex_date > d.ex_date AND f.ex_date <= o.date)))
          ), steps AS (
            SELECT symbol, ex_date, expected,
                   (ARRAY_AGG(r ORDER BY date DESC) FILTER (WHERE date < ex_date))[1] AS near,
                   (ARRAY_AGG(r ORDER BY date) FILTER (WHERE date < ex_date))[1] AS far,
                   (ARRAY_AGG(r ORDER BY date) FILTER (WHERE date >= ex_date))[1] AS after
            FROM basis GROUP BY 1, 2, 3
          ), judged AS (
            SELECT s.symbol, s.ex_date, s.ex_date < (SELECT d FROM last) AS settled,
                   COALESCE(ABS(f.factor / s.expected - 1) <= 0.02, false)
                   AND COALESCE(ABS(s.near / s.after / s.expected - 1) <= 0.02, true)
                   AND COALESCE(ABS(s.far / s.after / s.expected - 1) <= 0.02, true) AS ok
            FROM steps s LEFT JOIN ohlcv_adjustment_factors f ON f.symbol = s.symbol AND f.ex_date = s.ex_date
          )
          SELECT (SELECT EXTRACT(EPOCH FROM now() - seen) / 86400 FROM feed) AS feed_age_days,
                 COUNT(*) AS checked,
                 COUNT(*) FILTER (WHERE NOT ok AND settled) AS bad,
                 STRING_AGG(symbol || ' ' || ex_date::text, ', ' ORDER BY ex_date DESC) FILTER (WHERE NOT ok AND settled) AS bad_names,
                 STRING_AGG(symbol, ', ') FILTER (WHERE NOT ok AND NOT settled) AS pending_names,
                 (SELECT STRING_AGG(ca.symbol, ', ') FROM corporate_actions ca, feed
                   WHERE ca.source = 'NSE_BULK' AND ca.action_type IN ('SPLIT', 'BONUS') AND ca.nse_ratio IS NULL
                     AND ca.ex_date >= current_date - 90 AND ca.ingested_at::timestamptz >= feed.seen - interval '12 hours') AS unreadable
          FROM judged`,
    evaluate: (row) => {
      const age = row?.feed_age_days == null ? null : Number(row.feed_age_days);
      if (age == null || age > 5) {
        return { status: 'warn', detail: age == null ? 'no split/bonus ratios from NSE stored yet' : `NSE's split/bonus list was last read ${fmtDays(age)} ago` };
      }
      const checked = Number(row?.checked) || 0;
      if (Number(row?.bad) > 0) {
        return { status: 'fail', detail: `${row!.bad} of ${checked} NSE splits/bonuses do not match our prices or factor: ${row!.bad_names}; ` +
          `see the split-gap check's repair command, and compare each ratio with NSE first` };
      }
      if (row?.unreadable) return { status: 'warn', detail: `NSE split/bonus with a ratio we could not read: ${row.unreadable}` };
      if (row?.pending_names) return { status: 'warn', detail: `ex-date is the newest session, repair runs in the evening: ${row.pending_names}` };
      return { status: 'pass', detail: `${checked} NSE splits/bonuses in 90 days match our factors and stored prices` };
    },
  },
  {
    id: 'ohlcv-fabricated-session',
    label: 'stock_ohlcv holds no unflagged bars from a day the exchange never opened',
    category: 'ohlcv',
    // Critical: this silently corrupts the measurement substrate rather than breaking a page.
    critical: true,
    // AF-20260911-15. 4 dates (2026-01-15, 2026-05-01, 2026-05-28, 2026-06-26) held 7,515 bars
    // where EVERY symbol was open==high==low==close with volume 0 -- market holidays on which a
    // live-quote refresh persisted each stock's last close as a whole session. Two harms:
    //   * measurement.md's panel spec excludes `is_suspect = 1`, so unflagged fake bars entered
    //     every forward-return panel as a real session returning exactly 0%;
    //   * market_holidays is derived from weekdays ABSENT from stock_ohlcv, so a fabricated bar
    //     permanently hid the holiday that produced it (the calendar was missing all 4).
    //
    // Nothing caught this for eight months: every freshness/coverage check reads "rows exist for
    // that date" and these days HAVE rows. The tell is the shape of the rows, not their absence.
    //
    // The write-side guard (liveStockData.ts's CLOSED_MARKET_SHARE_FLOOR) and the repair
    // (data_integrity_repair.py --closed-sessions) both use the same 95% floor -- keep all three
    // in step. This check exists because the upstream calendar guard (isTradingHolidayToday)
    // returns false on ANY fetch error, i.e. fails OPEN: one network blip on a holiday
    // reinstates the bug, and only the data's shape reveals it.
    //
    // Second shape (AF-20261117-18): a day whose bars repeat each symbol's previous bar exactly,
    // volume included. Saturday 2026-07-11 held 2,114 of 2,121 such bars unflagged for four
    // months because only the flat zero-volume shape was tested; every real special session
    // (Muhurat, budget Saturdays) has 0 copies. The lag window starts 10 days before the
    // checked window so its first day has a previous bar.
    sql: `SELECT current_date::text AS as_of,
            (SELECT COUNT(*) FROM (
               SELECT date FROM (
                 SELECT date, open, high, low, close, volume, is_suspect,
                        lag(open) OVER w AS po, lag(high) OVER w AS ph, lag(low) OVER w AS pl,
                        lag(close) OVER w AS pc, lag(volume) OVER w AS pv
                 FROM stock_ohlcv
                 WHERE date >= current_date - 100
                 WINDOW w AS (PARTITION BY symbol ORDER BY date)
               ) t
               WHERE date >= current_date - 90
               GROUP BY date
               HAVING COUNT(*) > 50
                  AND (COUNT(*) FILTER (WHERE COALESCE(volume,0) = 0
                         AND open = high AND high = low AND low = close)::float / COUNT(*) >= 0.95
                    OR COUNT(*) FILTER (WHERE open = po AND high = ph AND low = pl
                         AND close = pc AND volume = pv)::float / COUNT(*) >= 0.95)
                  AND COUNT(*) FILTER (WHERE COALESCE(is_suspect,0) = 1) < COUNT(*)
             ) q) AS bad_days`,
    evaluate: (row) => {
      const bad = Number(row?.bad_days) || 0;
      if (bad > 0) {
        return {
          status: 'fail',
          detail: `${bad} session(s) in the last 90d are universe-wide flat/zero-volume or a copy ` +
            `of the previous session's bars, and NOT ` +
            `flagged is_suspect — the exchange was shut and the bars are fabricated. ` +
            `Run: python data_integrity_repair.py --closed-sessions --holidays (AF-20260911-15, AF-20261117-18)`,
        };
      }
      return { status: 'pass', detail: `no unflagged closed-session bars in the 90d window ending ${row?.as_of ?? 'unknown'}` };
    },
  },
  {
    id: 'ohlcv-exit-carryforward',
    label: 'stock_ohlcv holds no bars for a symbol after its exchange-record last trade',
    category: 'ohlcv',
    critical: false,
    reusePassForMs: HEAVY_PASS_REUSE_MS,
    // AF-20260914-05. Companion to ohlcv-fabricated-session above, per-SYMBOL instead of
    // per-DATE: 48 delisted/suspended names (JETAIRWAYS, SRTRANSFIN -- delisted 2022-12 --
    // RELCAPITAL, TATAMETALI, ...) kept receiving one bar per trading day from the live-quote
    // refresh long after nse_universe_history (the exchange's own bhavcopy record) stopped
    // printing them. The bars are frozen vendor snapshots with PLAUSIBLE shape (high>low,
    // volume in the millions) so the closed-market shape check above cannot see them -- but
    // the exchange record can: a symbol absent from bhavcopy for >7 days is not trading, and
    // any bar minted after that is fabricated volume/liquidity that enters every ADT/liquidity
    // feature. 3,199 such bars were purged 2026-09-14 (backup:
    // backups/ohlcv_post_exit_fabricated_bars_2026-09-14.csv); the write-side guard
    // (liveStockData.ts getPostExitSymbols) now drops these names at persist time, and this
    // check is the backstop that does not depend on the guard staying wired. 7-day grace
    // matches the writer's POST_EXIT_GRACE_DAYS -- keep the two in step. Bounded to the last
    // 60 days: the purge owns history, this check watches the present, and the bound keeps the
    // join SARGable for chunk exclusion on the hypertable.
    sql: `SELECT current_date::text AS as_of, COUNT(*) AS symbols, COALESCE(SUM(n), 0) AS bars FROM (
            SELECT o.symbol, COUNT(*) AS n
            FROM stock_ohlcv o
            JOIN (SELECT symbol, MAX(date) AS last_trade FROM nse_universe_history GROUP BY symbol) u
              ON u.symbol = o.symbol
            WHERE o.date >= current_date - 60
              AND o.date > u.last_trade + 7
            GROUP BY o.symbol
          ) t`,
    evaluate: (row) => {
      const symbols = Number(row?.symbols) || 0;
      const bars = Number(row?.bars) || 0;
      if (symbols === 0) {
        return { status: 'pass', detail: `no bars past any symbol's exchange-record last trade (60d window ending ${row?.as_of ?? 'unknown'})` };
      }
      if (bars > 200 || symbols > 10) {
        return {
          status: 'fail',
          detail: `${symbols} post-exit symbol(s) carry ${bars} fabricated bar(s) written after the exchange ` +
            `stopped trading them -- purge and check liveStockData.ts's getPostExitSymbols guard (AF-20260914-05)`,
        };
      }
      return { status: 'warn', detail: `${symbols} post-exit symbol(s) carry ${bars} post-exit bar(s)` };
    },
  },
  {
    id: 'ohlcv-unflagged-ghost-bar',
    label: 'stock_ohlcv holds no unflagged bar a complete official bhavcopy says did not trade',
    category: 'ohlcv',
    critical: false,
    reusePassForMs: HEAVY_PASS_REUSE_MS,
    // CCAVENUE 2026-10-13..15: a halted/frozen listing kept a forward-filled copy of an earlier
    // bar every session, inside the 7-day grace ohlcv-exit-carryforward allows. The nightly
    // reconcile (reconcile_stock_ohlcv_from_bhavcopy.ghost_bar_symbols) quarantines these; this
    // fails if one survives on the latest COMPLETE file date (>= 1,500 symbols, the same floor).
    // Only real listings (an earlier official row) count: nse_stocks aliases such as KOTAK
    // never appear in any file. The quarantine runs minutes after the file lands, so a fail
    // means the flag was cleared or the reconcile did not run.
    sql: `WITH d AS (
            SELECT date FROM nse_universe_history
            WHERE date >= current_date - 14
            GROUP BY date HAVING COUNT(DISTINCT symbol) >= 1500
            ORDER BY date DESC LIMIT 1
          )
          SELECT (SELECT date::text FROM d) AS trade_date, COUNT(*) AS bars,
                 STRING_AGG(o.symbol, ' ' ORDER BY o.symbol) AS symbols
          FROM stock_ohlcv o
          JOIN d ON o.date = d.date
          JOIN nse_stocks m ON m.symbol = o.symbol
          WHERE COALESCE(o.is_suspect, 0) = 0
            AND NOT EXISTS (SELECT 1 FROM nse_universe_history n
                            WHERE n.date = d.date AND n.symbol = o.symbol AND n.close > 0)
            AND EXISTS (SELECT 1 FROM nse_universe_history h
                        WHERE h.symbol = o.symbol AND h.date < d.date)`,
    evaluate: (row) => {
      const bars = Number(row?.bars) || 0;
      if (bars === 0) {
        return { status: 'pass', detail: `no unflagged ghost bars on ${row?.trade_date ?? 'the latest complete bhavcopy date'}` };
      }
      return {
        status: 'fail',
        detail: `${bars} bar(s) on ${row?.trade_date} have no official bhavcopy row and are not quarantined: ` +
          `${String(row?.symbols ?? '').slice(0, 300)} -- run: python scripts/repair/flag_ghost_bars.py ` +
          `(then --apply --dump-path <pg_dump of stock_ohlcv>)`,
      };
    },
  },
  {
    id: 'ohlcv-bhavcopy-coverage',
    label: 'stock_ohlcv has a bar for every active symbol the latest complete bhavcopy traded',
    category: 'ohlcv',
    critical: true,
    // AF-20260903-01: Yahoo's batch EOD sync dropped 412 of 2,550 symbols (RELIANCE included) with
    // only a console.warn. reconcile-stock-ohlcv backfills from the bhavcopy; this is the alarm if it
    // stops. Judged on the latest complete file BEFORE today, so it never fires in the gap between
    // the file landing and the reconcile that runs right after it.
    sql: `WITH d AS (
            SELECT date FROM nse_universe_history
            WHERE date >= current_date - 14 AND date < current_date
            GROUP BY date HAVING COUNT(DISTINCT symbol) >= 1500
            ORDER BY date DESC LIMIT 1
          ),
          t AS (
            SELECT h.symbol, COALESCE(m.is_nifty50, 0) = 1 AS n50 FROM nse_universe_history h
            JOIN d ON h.date = d.date
            JOIN nse_stocks m ON m.symbol = h.symbol AND m.status = 'ACTIVE'
            WHERE h.close > 0 AND COALESCE(h.series, 'EQ') = 'EQ'
          )
          SELECT (SELECT date::text FROM d) AS trade_date, COUNT(*) AS traded,
                 COUNT(*) FILTER (WHERE o.symbol IS NULL) AS missing,
                 COUNT(*) FILTER (WHERE o.symbol IS NULL AND t.n50) AS nifty50_missing,
                 STRING_AGG(t.symbol, ' ' ORDER BY t.symbol) FILTER (WHERE o.symbol IS NULL) AS symbols
          FROM t LEFT JOIN stock_ohlcv o ON o.symbol = t.symbol AND o.date = (SELECT date FROM d)`,
    evaluate: (row) => {
      const traded = Number(row?.traded) || 0;
      const missing = Number(row?.missing) || 0;
      const n50 = Number(row?.nifty50_missing) || 0;
      if (!row?.trade_date || traded === 0) {
        return { status: 'warn', detail: 'no complete bhavcopy in the last 14 days to judge coverage against' };
      }
      if (missing === 0) return { status: 'pass', detail: `all ${traded} active traded symbols have a ${row.trade_date} bar` };
      const detail = `${missing} of ${traded} active symbols traded on ${row.trade_date} (bhavcopy) have no stock_ohlcv bar` +
        `${n50 ? `, ${n50} in NIFTY 50` : ''}: ${String(row?.symbols ?? '').slice(0, 300)} -- check reconcile-stock-ohlcv`;
      return { status: n50 > 0 || missing >= traded * 0.01 ? 'fail' : 'warn', detail };
    },
  },

  {
    id: 'mc-pricefeed-daily-coverage',
    label: 'MoneyControl gave a usable quote for the stocks that traded in the latest complete session',
    category: 'reference',
    critical: false,
    // AF-20270102-09: vendor_check.py stores no row for a quote that is old or impossible, and a lost run stores none at
    // all (2026-12-18: 0 of 2,573, unnoticed because the freshness check needs three days). A stock counts on the session
    // it drops out, not on every one after: some never had a quote, and a frozen one stays frozen. That is a fail, since
    // the nightly message leaves out warnings. Quotes are stored by about 14:15 UTC; judging the day's session from 17:00
    // puts the result in that night's message (17:20).
    sql: `WITH d AS (
            SELECT date, ROW_NUMBER() OVER (ORDER BY date DESC) AS n FROM nse_universe_history
            WHERE date >= current_date - 14 AND date <= (now() AT TIME ZONE 'UTC' - interval '17 hours')::date
            GROUP BY date HAVING COUNT(DISTINCT symbol) >= 1500
          ),
          t AS (
            SELECT DISTINCT h.symbol FROM nse_universe_history h
            JOIN d ON h.date = d.date AND d.n = 1
            JOIN nse_stocks m ON m.symbol = h.symbol AND m.mcsymbol <> ''
          ),
          q AS (
            SELECT t.symbol,
                   EXISTS (SELECT 1 FROM mc_pricefeed_daily p WHERE p.symbol = t.symbol
                           AND p.date = (SELECT date FROM d WHERE n = 1)) AS has,
                   EXISTS (SELECT 1 FROM mc_pricefeed_daily p WHERE p.symbol = t.symbol
                           AND p.date = (SELECT date FROM d WHERE n = 2)) AS had
            FROM t
          )
          SELECT (SELECT date::text FROM d WHERE n = 1) AS trade_date, COUNT(*) AS traded,
                 COUNT(*) FILTER (WHERE NOT has) AS missing,
                 COUNT(*) FILTER (WHERE NOT has AND had) AS newly,
                 STRING_AGG(symbol, ' ' ORDER BY symbol) FILTER (WHERE NOT has AND had) AS symbols
          FROM q`,
    evaluate: (row) => {
      const traded = Number(row?.traded) || 0;
      const missing = Number(row?.missing) || 0;
      const newly = Number(row?.newly) || 0;
      if (!row?.trade_date || traded === 0) {
        return { status: 'warn', detail: 'no complete bhavcopy in the last 14 days to judge coverage against' };
      }
      const detail = `${missing} of ${traded} stocks traded on ${row.trade_date} have no MoneyControl quote, ${newly} of them newly so` +
        `${newly ? `: ${String(row?.symbols ?? '').slice(0, 300)} -- refused or not answered, so the last good quote stays` : ''}`;
      return { status: newly > 0 || missing >= traded * 0.05 ? 'fail' : 'pass', detail };
    },
  },

  {
    id: 'vendor-prices-match-exchange',
    label: 'Every vendor\'s stored prices agree with the exchange close of the latest complete session',
    category: 'reference',
    critical: false,
    // AF-20270102-09: one check for what goes wrong at a vendor, whichever it is: an old quote, another company's quote, or a
    // whole day stored under the wrong date (MoneyControl, 7 days from July to September 2026: 52-58% off). Since 2026-12-22 all
    // six feeds were within 1% for every stock on nearly every day; the worst day had 3 of 2,529 off, so five stocks is no noise.
    // Left out: tl_sector_members (about 5% are BSE prices) and InvestSights' scores (a session late; nothing reads them).
    sql: `WITH d AS (
            SELECT date FROM nse_universe_history
            WHERE date >= current_date - 14 AND date <= (now() AT TIME ZONE 'UTC' - interval '17 hours')::date
            GROUP BY date HAVING COUNT(DISTINCT symbol) >= 1500 ORDER BY date DESC LIMIT 1
          ),
          x AS (
            SELECT DISTINCT ON (symbol) symbol, close FROM nse_universe_history
            WHERE date = (SELECT date FROM d) AND close > 0 ORDER BY symbol, volume DESC NULLS LAST
          ),
          v AS (
            SELECT 'MoneyControl quotes' AS feed, symbol, price::float8 AS price FROM mc_pricefeed_daily WHERE date = (SELECT date FROM d)
            UNION ALL SELECT 'MarketsMojo technicals', symbol, price::float8 FROM marketsmojo_technical_history WHERE date = (SELECT date FROM d)
            UNION ALL SELECT 'Trendlyne technicals', symbol, current_price::float8 FROM trendlyne_adv_tech_daily WHERE date = (SELECT date FROM d)
            UNION ALL SELECT 'NiftyTrader F&O', symbol, ltp::float8 FROM nt_fno_dashboard WHERE date = (SELECT date FROM d)
            UNION ALL SELECT 'NiftyTrader option chain', symbol, spot::float8 FROM stock_option_features WHERE date = (SELECT date FROM d)
            UNION ALL SELECT 'MoneyControl futures', symbol, spot_price::float8 FROM stock_futures_oi_history WHERE date = (SELECT date FROM d)
          ),
          f AS (
            SELECT v.feed, COUNT(DISTINCT v.symbol) AS n,
                   COUNT(DISTINCT v.symbol) FILTER (WHERE abs(v.price / x.close - 1) > 0.01) AS off,
                   (ARRAY_AGG(DISTINCT v.symbol ORDER BY v.symbol) FILTER (WHERE abs(v.price / x.close - 1) > 0.01))[1:8] AS symbols
            FROM v JOIN x ON x.symbol = v.symbol GROUP BY v.feed
          )
          SELECT (SELECT date::text FROM d) AS trade_date, COUNT(*) AS feeds, COALESCE(SUM(n), 0) AS compared, COALESCE(MAX(off), 0) AS worst,
                 STRING_AGG(feed || ': ' || off || ' of ' || n || ' (' || array_to_string(symbols, ' ') || ')', '; ' ORDER BY off DESC)
                   FILTER (WHERE off > 0) AS differences
          FROM f`,
    evaluate: (row) => {
      if (!row?.trade_date || !Number(row?.compared)) {
        return { status: 'warn', detail: 'no vendor price and exchange close on the same day, so nothing was compared' };
      }
      const differences = String(row?.differences ?? '').slice(0, 400);
      return {
        status: Number(row?.worst) >= 5 ? 'fail' : 'pass',
        detail: `${row.trade_date}: ${row.compared} prices from ${row.feeds} vendor feeds compared with NSE's close; ` +
          (differences ? `more than 1% off: ${differences}` : 'all within 1%'),
      };
    },
  },

  {
    id: 'morning-brief-delivery',
    label: 'pre-open brief delivered for the latest due trading day, on a current ranking',
    category: 'infra',
    critical: true,
    // 2026-10-12 and 2026-10-19 sent no pre-open brief and nothing noticed. Since 1f9a8411 the
    // brief's two bad-data branches are SUCCESSFUL "degraded" sends, so job_run_history and the
    // heartbeat stay green on a stale or missing ranking and the message text is the only signal.
    // So this check does not trust the job's status: it re-derives (a) whether the receipt
    // (app_settings morning_brief_last_sent_ranking = the briefed ranking's generated_at, or
    // `empty:<IST date>`) covers the ranking the due brief would have carried, and (b) whether
    // that ranking was stale by processMorningBrief's own rule (same three-table session MAX,
    // same 7-day cap, same session <= ranking date <= brief day rule). Not job_heartbeat: a retry overwrites it.
    // Due day = latest weekday that is not an NSE market_holidays row, and (for today) only once
    // 09:30 IST has passed, because the send is refused from 09:15. The receipt carries no send
    // date (app_settings."updatedAt" is insert-only, no trigger), so "covers" means the receipt
    // is at or after the newest ranking generated before that day's 08:20 send. The only param
    // is an as-of instant for tests; NULL means now().
    sql: `WITH ist AS (
            SELECT (COALESCE(CAST(? AS timestamptz), now()) AT TIME ZONE 'Asia/Kolkata') AS ts
          ), due AS (
            SELECT MAX(ist.ts::date - g) AS day
              FROM ist, generate_series(0, 10) g
             WHERE EXTRACT(ISODOW FROM ist.ts::date - g) < 6
               AND NOT EXISTS (SELECT 1 FROM market_holidays h
                                WHERE h.exchange = 'NSE' AND h.date = ist.ts::date - g)
               AND (g > 0 OR ist.ts::time >= TIME '09:30')
          ), cut AS (
            SELECT due.day, (due.day + TIME '08:20') AT TIME ZONE 'Asia/Kolkata' AS brief_at FROM due
          ), rk AS (
            SELECT MAX(u.generated_at) AS g FROM unified_recommendations u, cut
             WHERE u.generated_at < cut.brief_at AND u.generated_at >= cut.brief_at - interval '30 days'
          ), sess AS (
            SELECT MAX(d) AS d FROM (
              SELECT MAX(date)::date AS d FROM nse_universe_history, cut WHERE date < cut.day
              UNION ALL
              SELECT MAX(date)::date FROM stock_ohlcv, cut WHERE date < cut.day
              UNION ALL
              SELECT MAX(date)::date FROM technical_signals, cut WHERE date < cut.day
            ) s
          ), rc AS (
            -- Strict shape so CAST below can never throw on a hand-edited value; no question
            -- mark in the pattern (the placeholder translator would read it as a parameter).
            SELECT value, value ~ '^[0-9]{4}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]([.][0-9]+){0,1}([+-][0-9]{2}(:[0-9]{2}){0,1}){0,1}$' AS wellformed
              FROM app_settings WHERE key = 'morning_brief_last_sent_ranking'
          )
          SELECT cut.day::text AS brief_day, rc.value AS receipt,
                 (rc.value IS NOT NULL AND NOT rc.wellformed AND rc.value NOT LIKE 'empty:%') AS receipt_malformed,
                 CASE WHEN rc.wellformed AND rk.g IS NOT NULL
                      THEN CAST(rc.value AS timestamptz) >= rk.g END AS receipt_covers,
                 rk.g::text AS ranking_at,
                 (rk.g AT TIME ZONE 'Asia/Kolkata')::date::text AS ranking_date,
                 sess.d::text AS session_date,
                 EXTRACT(EPOCH FROM (cut.brief_at - rk.g)) / 3600 AS ranking_age_hours
            FROM cut LEFT JOIN rk ON true LEFT JOIN sess ON true LEFT JOIN rc ON true`,
    params: [null],
    evaluate: (row) => {
      const day: string | null = row?.brief_day ?? null;
      if (!day) {
        return { status: 'warn', detail: 'no due NSE trading day found in the last 11 days -- cannot judge brief delivery' };
      }
      const receipt: string | null = row?.receipt ?? null;
      if (row?.receipt_malformed === true) {
        return {
          status: 'fail',
          detail: `MALFORMED RECEIPT: app_settings morning_brief_last_sent_ranking = ${JSON.stringify(receipt)} is neither a ranking `
            + `timestamp nor empty:<date>; cannot tell whether the brief for ${day} was delivered`,
        };
      }
      const emptyReceipt = receipt != null && receipt.startsWith('empty:');
      const delivered = emptyReceipt ? receipt!.slice(6) >= day : row?.receipt_covers === true;
      let stale: string | null = null;
      if (!row?.ranking_at) {
        stale = 'no ranking existed before the 08:20 send (unified_recommendations empty)';
      } else {
        const ageH = Number(row.ranking_age_hours);
        if (!(ageH >= 0) || ageH > 168) {
          stale = `ranking is ${Number.isFinite(ageH) ? Math.round(ageH) + 'h' : 'of unknown'} old (job cap 168h)`;
        } else if (!(row.ranking_date === day
            || (row.session_date != null && row.ranking_date >= row.session_date && row.ranking_date <= day))) {
          // Same predicate as processMorningBrief (jobs/digests.jobs.ts): session <= ranking date <= brief
          // day, so a ranking dated on a holiday between the last session and the brief day is current.
          // YYYY-MM-DD strings sort lexically. A null session leaves only ranking date == brief day.
          stale = `ranking session ${row.ranking_date} matches neither the latest completed NSE session `
            + `${row.session_date ?? 'unknown'} nor the brief day ${day}`;
        } else if (emptyReceipt) {
          stale = 'the brief was sent as empty although a ranking existed';
        }
      }
      const problems: string[] = [];
      if (!delivered) {
        problems.push(`NOT DELIVERED: no brief receipt covers ${day} (receipt ${receipt ?? 'absent'}; `
          + `ranking it would carry ${row?.ranking_at ?? 'none'})`);
      }
      if (stale) problems.push(`${delivered ? 'DELIVERED but ' : ''}DEGRADED: ${stale}`);
      if (problems.length) return { status: 'fail', detail: problems.join(' | ') };
      return { status: 'pass', detail: `brief for ${day} delivered on ranking ${row?.ranking_date} (session ${row?.session_date})` };
    },
  },

  {
    id: 'unified-recommendations-timeframe-coverage',
    label: 'every canonical unified_recommendations horizon, and every label seen in the trailing 10 ranking days, is still produced',
    category: 'scoring',
    critical: false,
    // A horizon can stop writing while the table stays fresh and the others keep going. Expected
    // set = CANONICAL_TIMEFRAMES (never ages out) UNION what the ranking itself produced over the
    // 10 ranking days (IST dates) before the latest one, so a label retired on purpose (LONG_TERM,
    // folded onto POSITIONAL 2026-10-03) stops being required once it leaves that window instead
    // of staying red forever, while a dead canonical horizon cannot age out into silence. NULL timeframe is "no horizon", not
    // a label. Ranking days, not calendar days, so no holiday calendar is needed. The only param
    // is an as-of instant for tests; NULL means now().
    sql: `WITH asof AS (
            SELECT COALESCE(CAST(? AS timestamptz), now()) AS t
          ), r AS (
            SELECT (u.generated_at AT TIME ZONE 'Asia/Kolkata')::date AS d, u.timeframe
              FROM unified_recommendations u, asof
             WHERE u.generated_at >= asof.t - interval '45 days'
          ), latest AS (
            SELECT MAX(d) AS d FROM r
          ), trail AS (
            SELECT DISTINCT r.d FROM r, latest WHERE r.d < latest.d ORDER BY r.d DESC LIMIT 10
          )
          SELECT latest.d::text AS latest_day,
                 (SELECT COUNT(*) FROM trail) AS trailing_days,
                 COALESCE((SELECT string_agg(DISTINCT r.timeframe, ',' ORDER BY r.timeframe)
                             FROM r, latest WHERE r.d = latest.d AND r.timeframe <> ''), '') AS latest_set,
                 COALESCE((SELECT string_agg(DISTINCT r.timeframe, ',' ORDER BY r.timeframe)
                             FROM r WHERE r.d IN (SELECT d FROM trail) AND r.timeframe <> ''), '') AS trailing_set
            FROM latest`,
    params: [null],
    evaluate: (row) => {
      if (!row?.latest_day) {
        return { status: 'fail', detail: 'no unified_recommendations row in the last 45 days -- no ranking to judge timeframe coverage on' };
      }
      const split = (s: unknown) => String(s ?? '').split(',').filter(Boolean);
      const present = new Set(split(row.latest_set));
      const canonicalMissing = CANONICAL_TIMEFRAMES.filter(tf => !present.has(tf));
      const recentMissing = split(row.trailing_set)
        .filter(tf => !present.has(tf) && !(CANONICAL_TIMEFRAMES as readonly string[]).includes(tf));
      if (canonicalMissing.length || recentMissing.length) {
        const parts: string[] = [];
        if (canonicalMissing.length) {
          parts.push(`canonical horizon ${canonicalMissing.join(', ')} has no rows on the latest ranking day `
            + `${row.latest_day} (a canonical horizon never ages out -- check unified_ranker's horizon assignment)`);
        }
        if (recentMissing.length) {
          parts.push(`recently-produced label ${recentMissing.join(', ')} had rows in the previous ${row.trailing_days} `
            + `ranking day(s) but none on ${row.latest_day} (a label retired on purpose leaves this window after 10 ranking days)`);
        }
        return { status: 'fail', detail: parts.join(' | ') };
      }
      return {
        status: 'pass',
        detail: `ranking ${row.latest_day} carries timeframes ${[...present].join(', ') || 'none'}; none seen in the previous ${row.trailing_days} ranking day(s) is missing`,
      };
    },
  },

  // ── Technical signals / ML ────────────────────────────────────────────
  {
    id: 'technical-signals-freshness-coverage',
    label: 'technical_signals freshness & win_probability coverage',
    category: 'signals',
    critical: true,
    // win_probability is written by ml-ensemble-score (pythonApi.scorePending(), inside
    // ml-daily-ops), which runs once in the evening -- AFTER technical-scan has already
    // written that day's rows earlier (8:30am-4pm IST). This check runs on a 15-min cycle
    // all day (jobWatchdog.ts), so a naive `date >= date('now','-3 days')` window includes
    // TODAY's not-yet-scored rows in the denominator every single weekday between the
    // morning scan and the evening scoring run -- coverage reads ~50% (today unscored,
    // averaged against 1-2 already-scored prior days) with nothing actually broken. Same
    // "checking before the day's pipeline finished" shape as the tradingDaysStale fix just
    // below (2026-08-10, for the staleness half of this same check) -- that fix anchored
    // `stale` correctly but never touched this ratio's window. total/scored now come from
    // the most recently COMPLETED trading day (date < today), which has had a full day+
    // evening cycle to be scored; last_date stays unbounded so a genuine outage (today's
    // scan never running at all) still fails via the staleness branch below.
    sql: `SELECT
            (SELECT MAX(date) FROM technical_signals) AS last_date,
            (SELECT COUNT(*) FROM technical_signals
               -- ts.date is a native Postgres DATE since the 2026-08-25 migration; the other
               -- date columns here are TEXT and sqlTranslate renders date('now',...) as ::text,
               -- so cast THIS column side to match (stripped as a no-op on SQLite).
               WHERE date::text = (SELECT MAX(date)::text FROM technical_signals WHERE date::text < date('now'))) AS total,
            (SELECT COUNT(win_probability) FROM technical_signals
               WHERE date::text = (SELECT MAX(date)::text FROM technical_signals WHERE date::text < date('now'))) AS scored`,
    evaluate: (row, now) => {
      // technical-signals-daily only runs 8:30am-4pm IST on NSE trading days (queues.ts), so a
      // plain calendar-day gap false-fails every Monday morning purely from the Sat/Sun gap --
      // the exact class already fixed for ohlcv/fii-dii/market-regimes freshness on 2026-08-03,
      // just never migrated to this hand-rolled check. tradingDaysStale() subtracts the weekend.
      const stale = tradingDaysStale(row?.last_date, now);
      const total = Number(row?.total) || 0;
      const coverage = safeRatio(row?.scored, row?.total);
      if (stale == null || total === 0) return { status: 'fail', detail: 'No completed technical_signals trading day to measure coverage against' };
      if (stale > 3) return { status: 'fail', detail: `Latest scan is ${fmtDays(stale)} old` };
      // The exact regression class noted in CLAUDE.md: a filter bug silently collapsed
      // win_probability coverage to ~1-3% for weeks while the job kept exiting 0.
      if (coverage < 0.5) return { status: 'fail', detail: `win_probability coverage only ${(coverage * 100).toFixed(1)}% of ${total} rows (last completed trading day)` };
      if (coverage < 0.8) return { status: 'warn', detail: `win_probability coverage ${(coverage * 100).toFixed(1)}% of ${total} rows (last completed trading day)` };
      return { status: 'pass', detail: `${(coverage * 100).toFixed(1)}% coverage, ${total} rows, latest ${fmtDays(stale)} old` };
    },
  },
  {
    id: 'technical-signals-financial-ratio-delivery',
    label: 'slow-moving financial ratios reach the latest completed technical_signals grid',
    category: 'signals',
    critical: false,
    // AF-20261024-02. The source snapshot can be fresh while the daily wide row silently loses
    // the whole family: financial_ratios_fetcher updates rows that exist at its weekly run, but
    // cannot update a technical_signals row created later. ml_ensemble reads these wide columns
    // and substitutes defaults, so table freshness and non-null model output both stay green.
    // Healthy 2026-10-22 baseline was 74.5-76.1%; 2026-10-23 collapsed to 0/2,151.
    sql: `WITH d AS (
            SELECT MAX(date) AS measured_date FROM technical_signals WHERE date < current_date
          )
          SELECT d.measured_date, COUNT(*) AS total,
                 COUNT(ts.fcf_yield_approx) AS fcf_n,
                 COUNT(ts.interest_coverage) AS coverage_n,
                 COUNT(ts.roce) AS roce_n
          FROM d LEFT JOIN technical_signals ts ON ts.date = d.measured_date
          GROUP BY d.measured_date`,
    evaluate: (row) => {
      const total = Number(row?.total) || 0;
      if (!row?.measured_date || total === 0) {
        return { status: 'fail', detail: 'No completed technical_signals day to verify financial-ratio delivery' };
      }
      const shares = [row?.fcf_n, row?.coverage_n, row?.roce_n]
        .map((n) => safeRatio(n, total));
      const minimum = Math.min(...shares);
      const detail = `minimum ${(minimum * 100).toFixed(1)}% of ${total} rows on ${String(row.measured_date).slice(0, 10)} ` +
        `(FCF ${Number(row?.fcf_n) || 0}, interest coverage ${Number(row?.coverage_n) || 0}, ROCE ${Number(row?.roce_n) || 0})`;
      if (minimum < 0.2) return { status: 'fail', detail };
      if (minimum < 0.6) return { status: 'warn', detail };
      return { status: 'pass', detail };
    },
  },
  {
    id: 'technical-signals-range-bounds',
    label: 'technical_signals value-range invariants (RSI 0-100, win-prob 0-1)',
    category: 'signals',
    critical: true,
    // date is a native DATE (2026-08-25 migration): compare it as a date so the index applies.
    // The detail carries the population it checked (2026-09-30): a bare "No bound violations"
    // was byte-identical every run, so dq-uninformative-checks read it as a frozen input -- and it
    // could not tell "0 of 4,331 rows bad" from "0 of 0 rows checked".
    sql: `SELECT COUNT(*) FILTER (WHERE
            (rsi IS NOT NULL AND (rsi < 0 OR rsi > 100)) OR
            (win_probability IS NOT NULL AND (win_probability < 0 OR win_probability > 1)) OR
            (calibrated_win_probability IS NOT NULL AND (calibrated_win_probability < 0 OR calibrated_win_probability > 1))
          ) AS bad,
          COUNT(*) AS total, COUNT(rsi) AS rsi_n, COUNT(win_probability) AS wp_n
          FROM technical_signals WHERE date >= current_date - 3`,
    evaluate: (row) => {
      const bad = Number(row?.bad) || 0;
      const scope = `${Number(row?.total) || 0} rows (rsi ${Number(row?.rsi_n) || 0}, win_prob ${Number(row?.wp_n) || 0})`;
      if (bad > 0) return { status: 'fail', detail: `${bad} of ${scope} violate RSI/win-probability bounds (last 3d)` };
      return { status: 'pass', detail: `0 of ${scope} violate RSI/win-probability bounds (last 3d)` };
    },
  },
  {
    id: 'technical-signals-stuck-value',
    label: 'technical_signals signal_score variance (catches a stuck default)',
    category: 'signals',
    critical: false,
    sql: `SELECT MAX(date)::text AS last_date, COUNT(DISTINCT signal_score) AS distinct_scores, COUNT(*) AS total
          FROM technical_signals WHERE date = (SELECT MAX(date) FROM technical_signals)`,
    evaluate: (row, now) => {
      const total = Number(row?.total) || 0;
      const distinct = Number(row?.distinct_scores) || 0;
      if (total === 0 || (tradingDaysStale(row?.last_date, now) ?? 0) > 3) {
        return { status: 'fail', detail: `No rows in the last 3 trading days (latest ${row?.last_date ?? 'none'})` };
      }
      if (distinct <= 1) return { status: 'fail', detail: `signal_score is identical across all ${total} rows — looks stuck at a default` };
      return { status: 'pass', detail: `${distinct} distinct signal_score values across ${total} rows` };
    },
  },
  // ── Provenance invariants ─────────────────────────────────────────────
  // These three exist because the 2026-08-12 defects were invisible to every check above:
  // none was a NULL, a staleness gap, or a coverage collapse. A corrupted provenance column is
  // 100% populated and perfectly fresh — the only thing wrong with it is that it disagrees with
  // another column it can never legitimately disagree with. Assert the relationship, not the
  // presence.
  //
  // These use Postgres interval arithmetic deliberately. The live DB is Postgres; on a dev
  // SQLite fallback they surface as status:'error' (the runner catches and reports), which is
  // loud rather than a silent false pass.
  {
    id: 'signal-provenance-monotonic',
    label: 'unified_signals.signal_generated_at is never later than created_at',
    category: 'signals',
    critical: false,
    reusePassForMs: HEAVY_PASS_REUSE_MS,
    // A row cannot be generated after it was created. When signal_generated_at sat in all three
    // writers' ON CONFLICT DO UPDATE SET, every re-run walked it forward and 29,433 of 55,736
    // rows violated this — which silently made 82% of the platform's signals un-gradeable and
    // handed the accuracy review a confident wrong answer (measurement.md retracts it).
    // 5-minute tolerance: app-built timestamps vs the DB's own now() default differ by up to
    // 57s in practice, while the real defect drifted up to 24h. Sized to the defect, not to zero.
    sql: `SELECT SUM(CASE WHEN created_at < signal_generated_at - interval '5 minutes'
                          THEN 1 ELSE 0 END) AS bad,
                 COUNT(*) AS total
          FROM unified_signals
          WHERE created_at IS NOT NULL AND signal_generated_at IS NOT NULL`,
    evaluate: (row) => {
      const bad = Number(row?.bad) || 0;
      const total = Number(row?.total) || 0;
      if (total === 0) return { status: 'warn', detail: 'No unified_signals rows with both timestamps' };
      if (bad > 0) {
        return { status: 'fail', detail: `${bad} of ${total} rows have signal_generated_at LATER than created_at — a writer is refreshing the provenance stamp on re-run (see recurring-bugs.md)` };
      }
      return { status: 'pass', detail: `All ${total} rows have a generation stamp at or before creation` };
    },
  },
  {
    id: 'unified-signals-confidence-scale',
    label: 'unified_signals.confidence_score stays on one (0-100) scale',
    category: 'signals',
    critical: false,
    // Four of the five writers emitted a 0-1 fraction into a column db.ts documents as
    // "0-100, from any source" (measured 2026-08-16: technical_scan 0.10-1.00,
    // SCREENER_SURFACING 0.65-0.74, screener 0.80-1.00, platform 0.80 — against AI's 0-98).
    // Nothing errored, and no NOT NULL/type/drift check can see it: every value is a valid
    // REAL. It only surfaced as downstream nonsense — a threshold filter that was a no-op for
    // half the table, and outcome_resolver.py's round(confidence_score) collapsing 1,411 rows
    // to 0/1. Writers fixed + 8,448 rows backfilled by migration 1787070000000; this is what
    // catches the next writer that regresses.
    //
    // Threshold is a SHARE, not a bare count (recurring-bugs.md: "a check that fires on a bare
    // count > 0 will fail on correct data"). A genuine 0-100 score below 1.0 is legitimate —
    // AI's own minimum is 0.000 — so a handful of sub-1 rows is not evidence of anything. A
    // whole writer back on the wrong scale shows up as a large share, not a few rows.
    sql: `SELECT COUNT(*) AS scored,
                 COUNT(*) FILTER (WHERE confidence_score > 0 AND confidence_score <= 1) AS suspect,
                 COUNT(*) FILTER (WHERE confidence_score > 100 OR confidence_score < 0) AS out_of_range
            FROM unified_signals
           WHERE confidence_score IS NOT NULL
             AND signal_date >= CURRENT_DATE - 30`,
    evaluate: (row) => {
      const scored = Number(row?.scored) || 0;
      const suspect = Number(row?.suspect) || 0;
      const outOfRange = Number(row?.out_of_range) || 0;
      if (scored === 0) return { status: 'pass', detail: 'No scored unified_signals rows in the last 30 days' };
      if (outOfRange > 0) {
        return { status: 'fail', detail: `${outOfRange} row(s) outside 0-100 — a writer is emitting a scale this column does not use` };
      }
      const pct = (suspect / scored) * 100;
      if (pct >= 5) {
        return { status: 'fail', detail: `${suspect}/${scored} (${pct.toFixed(1)}%) of scored rows sit in (0, 1] — a writer has regressed to the 0-1 fraction scale (see migration 1787070000000)` };
      }
      return { status: 'pass', detail: `${scored} scored rows, all within 0-100 (${suspect} in (0,1], ${pct.toFixed(1)}%)` };
    },
  },
  {
    id: 'signal-source-case-collision',
    label: 'No two signal_source values differ only by case',
    category: 'signals',
    critical: false,
    // INVARIANT ASSERTION, not a measurement: "no two values collide case-insensitively" has
    // exactly one correct answer per schema, so both the verdict AND the detail string are
    // legitimately byte-identical forever while the invariant holds. The live counter-example
    // proves it is still a working check, not a dead one: it FAILed on 2026-08-12 with 2
    // collisions, and its detail changed in the same run. Marked assertsStaticProperty
    // 2026-09-24 so dq-uninformative-checks stops reading its correct green as "cannot fail".
    assertsStaticProperty: true,
    reusePassForMs: HEAVY_PASS_REUSE_MS,
    // 'technical' vs 'TECHNICAL' were two different producers for months. Any consumer filtering
    // one silently dropped the other, and reward_engine.py's exclusion list fell straight
    // through the gap. Renamed to 'technical_scan' 2026-08-12 (migration 1786930000000).
    //
    // ALL FIVE tables carrying a signal_source column. The first version of this check listed
    // only unified_signals and unified_signal_outcomes and therefore reported PASS while
    // signal_source_weights still held both spellings — the same hand-enumerated-allowlist
    // failure as screenerAppearedAt.test.ts in recurring-bugs.md. The companion
    // signal-source-table-coverage check below fails if another table ever appears, so this
    // list cannot silently go stale again.
    sql: `SELECT COUNT(*) AS collisions FROM (
            SELECT LOWER(signal_source) AS lowered
            FROM (SELECT signal_source FROM unified_signals
                  UNION ALL SELECT signal_source FROM unified_signal_outcomes
                  UNION ALL SELECT signal_source FROM signal_outcomes
                  UNION ALL SELECT signal_source FROM signal_source_weights) s
            WHERE signal_source IS NOT NULL
            GROUP BY LOWER(signal_source)
            HAVING COUNT(DISTINCT signal_source) > 1) x`,
    evaluate: (row) => {
      const collisions = Number(row?.collisions) || 0;
      if (collisions > 0) {
        return { status: 'fail', detail: `${collisions} signal_source value(s) exist in more than one casing — any consumer filtering on one spelling silently drops the other` };
      }
      return { status: 'pass', detail: 'All signal_source values are unique case-insensitively across all 4 tables' };
    },
  },
  {
    id: 'signal-source-table-coverage',
    label: 'signal-source-case-collision covers every table with a signal_source column',
    category: 'signals',
    critical: false,
    // Schema invariant: the checked count changes immediately if another table gains this column.
    assertsStaticProperty: true,
    // Derives the table list from the schema instead of trusting the hand-written UNION above.
    // Without this, adding another signal_source table leaves the collision check silently
    // partial — which is exactly how the first version of it passed while a real collision sat
    // in signal_source_weights.
    sql: `SELECT COUNT(*) AS n FROM information_schema.columns
          WHERE table_schema = 'public' AND column_name = 'signal_source'`,
    evaluate: (row) => {
      const n = Number(row?.n) || 0;
      const covered = 4;
      if (n !== covered) {
        return { status: 'fail', detail: `${n} tables carry a signal_source column but signal-source-case-collision only UNIONs ${covered} — add the new table(s) to that check, then update this count` };
      }
      return { status: 'pass', detail: `All ${covered} signal_source tables are covered by the collision check` };
    },
  },
  {
    id: 'signal-outcomes-label-definition-consistent',
    label: 'Each signal_outcomes source uses exactly one label_definition',
    category: 'signals',
    critical: false,
    assertsStaticProperty: true,
    reusePassForMs: HEAVY_PASS_REUSE_MS,
    // terminal_pct2 (fixed ±2% terminal) and path_barrier (path-based MFE) are NOT comparable:
    // measured live, the same calendar window gave 88–91% vs 41–44% win rates purely from the
    // label convention. A source carrying both would make its own win rate meaningless, and
    // nothing else in this file would notice. NULLs are reported but do not fail on their own —
    // 1,610 legacy 'technical' rows predate the column, and a permanently-warning check stops
    // being read.
    sql: `SELECT COUNT(*) AS mixed_sources, COALESCE(SUM(nulls), 0) AS null_rows FROM (
            SELECT signal_source,
                   COUNT(DISTINCT label_definition) AS labels,
                   SUM(CASE WHEN label_definition IS NULL THEN 1 ELSE 0 END) AS nulls
            FROM signal_outcomes GROUP BY signal_source
            HAVING COUNT(DISTINCT label_definition) > 1) x`,
    evaluate: (row) => {
      const mixed = Number(row?.mixed_sources) || 0;
      if (mixed > 0) {
        return { status: 'fail', detail: `${mixed} signal_source(s) carry more than one label_definition — win rates across them are not comparable (see measurement.md)` };
      }
      return { status: 'pass', detail: 'Every signal_source uses a single label_definition' };
    },
  },

  {
    id: 'quant-scores-history-column-parity',
    label: 'quant_scores_history mirrors every quant_scores column',
    category: 'scoring',
    critical: false,
    assertsStaticProperty: true,
    // quant_scores has no date column, so quant_scores_history is the ONLY record of what a
    // symbol's momentum/quality/value/vol inputs were on any past date. A column added to
    // quant_scores and not to the history table is silently unrecorded forever — and you find
    // out weeks later, when the history you needed turns out to have a hole in exactly the
    // column you wanted. Derived from information_schema rather than a hand-written list, for
    // the same reason as signal-source-table-coverage.
    sql: `SELECT COUNT(*) AS missing FROM (
            SELECT column_name FROM information_schema.columns
             WHERE table_schema = 'public' AND table_name = 'quant_scores'
            EXCEPT
            SELECT column_name FROM information_schema.columns
             WHERE table_schema = 'public' AND table_name = 'quant_scores_history') x`,
    evaluate: (row) => {
      const missing = Number(row?.missing) || 0;
      if (missing > 0) {
        return { status: 'fail', detail: `${missing} quant_scores column(s) are not mirrored in quant_scores_history — they are being permanently lost every run (see migration 1786960000000)` };
      }
      return { status: 'pass', detail: 'quant_scores_history mirrors all quant_scores columns' };
    },
  },
  {
    id: 'quant-scores-history-freshness',
    label: 'quant_scores_history is accumulating snapshots',
    category: 'scoring',
    critical: false,
    // The snapshot runs at the end of processQuantScoring (17:30 UTC weekdays). If it silently
    // stops, quant_scores history quietly stops accumulating and nothing else notices — the
    // live quant_scores table stays perfectly fresh either way, which is precisely why the
    // absence is invisible without this check.
    sql: `SELECT MAX(snapshot_date) AS last_date, COUNT(DISTINCT snapshot_date) AS dates
          FROM quant_scores_history`,
    evaluate: (row, now) => {
      if (!row?.last_date) return { status: 'fail', detail: 'quant_scores_history is empty — the snapshot step is not running' };
      const stale = tradingDaysStale(row.last_date, now);
      const dates = Number(row.dates) || 0;
      if (stale != null && stale > 3) return { status: 'fail', detail: `Latest quant_scores snapshot is ${fmtDays(stale)} old (${dates} sessions recorded)` };
      return { status: 'pass', detail: `${dates} session(s) recorded, latest ${fmtDays(stale)} old` };
    },
  },
  // ml-promotion-gate-review, 2026-08-19: 'ensemble' was the only model_registry model_name with
  // a freshness check, despite cs_ranker/exit_policy/confluence_ml/online_sgd sharing the exact
  // same "a row is written on EVERY run, promoted or rejected" property the comment below
  // explains -- so a promotion gate correctly rejecting a bad retrain and one that has silently
  // stopped running for weeks were indistinguishable everywhere in this platform's monitoring for
  // 4 of 6 model_registry-backed engines. Confirmed live-relevant, not hypothetical: exit_policy's
  // --train step timed out 2026-08-17 with nothing surfacing it beyond a console.warn in raw pm2
  // logs. Factored into one function so the 5 entries share the exact same MAX(trained_at) logic
  // instead of 5 near-identical hand-rolled blocks.
  ...([
    { modelName: 'ensemble', label: 'Ensemble' },
    { modelName: 'confluence_ml', label: 'Confluence ML' },
    // cs_ranker / online_sgd removed 2026-08-31: both models deactivated and their training
    // jobs unscheduled (cs_ranker: 0.176 is a rank correlation misread as an AUC, retest AF-20261227-23; online_sgd 0.5017 — coin
    // flip; see unified_ranker.py's REGIME_WEIGHTS note). A freshness check on a model that
    // is deliberately never trained again can only ever fail. exit_policy removed likewise 2026-12-31 (AF-20261230-35).
  ] as const).map(({ modelName, label }): DataQualityCheck => ({
    id: `model-registry-active-${modelName}`,
    label: `Active ${label} model exists and was retrained recently`,
    category: 'ml',
    critical: false,
    // Warning past 45 days since the ACTIVE row's own trained_at can misread a correctly-
    // rejected challenger as a problem -- a retrain can legitimately keep rejecting a
    // stale-but-still-best baseline for up to DEFAULT_STALENESS_MAX_REJECTIONS (10) runs before
    // the staleness override self-heals it, same shape as monitorScripts.ts's already-fixed
    // strategy-optimizer/screener_weight_history case ("a gated run is a successful run" -- see
    // monitor.router.ts's LATEST-of-{output probe, stored _ran_at, job_heartbeat} comment).
    // register_model()/_register_cs_model() etc. all write a model_registry row on EVERY run,
    // promoted or rejected -- so unlike strategy-optimizer this doesn't need job_heartbeat/
    // app_settings at all: MAX(trained_at) across every row (not just the active one) is already
    // proof the job ran, whether or not it promoted.
    sql: `SELECT
            (SELECT trained_at FROM model_registry WHERE model_name = ? AND is_active = 1
             ORDER BY id DESC LIMIT 1) AS active_trained_at,
            (SELECT cv_roc_auc FROM model_registry WHERE model_name = ? AND is_active = 1
             ORDER BY id DESC LIMIT 1) AS active_auc,
            (SELECT MAX(trained_at) FROM model_registry WHERE model_name = ?) AS last_run_at`,
    params: [modelName, modelName, modelName],
    evaluate: (row, now) => {
      if (!row || !row.active_trained_at) return { status: 'fail', detail: `No active ${label} model in model_registry` };
      const activeAge = daysStale(row.active_trained_at, now);
      const runAge = daysStale(row.last_run_at, now) ?? activeAge;
      if (runAge != null && runAge > 45) return { status: 'warn', detail: `${label} retrain hasn't RUN in ${fmtDays(runAge)} (active model itself is ${fmtDays(activeAge)} old, AUC/rho ${row.active_auc ?? 'n/a'})` };
      return { status: 'pass', detail: `${label} retrain last ran ${fmtDays(runAge)} ago; active model is ${fmtDays(activeAge)} old, AUC/rho ${row.active_auc ?? 'n/a'}` };
    },
  })),
  {
    id: 'feature-store-freshness',
    label: 'feature_store freshness',
    category: 'ml',
    critical: false,
    // feature_store.date is also a native Postgres DATE column — see the stock_ohlcv note above.
    sql: `SELECT MAX(date) AS last_date, COUNT(DISTINCT symbol) AS symbols
          FROM feature_store WHERE date >= current_date - 10`,
    evaluate: (row, now) => {
      const stale = daysStale(row?.last_date, now);
      if (stale == null) return { status: 'fail', detail: 'No feature_store rows in the last 10 days' };
      if (stale > 5) return { status: 'warn', detail: `Latest feature row is ${fmtDays(stale)} old` };
      return { status: 'pass', detail: `${row?.symbols ?? 0} symbols, latest ${fmtDays(stale)} old` };
    },
  },

  // ── Composite scoring ─────────────────────────────────────────────────
  {
    id: 'stock-scores-freshness-coverage',
    label: 'stock_scores freshness & coverage',
    category: 'scoring',
    critical: true,
    // 'long_term' is the canonical timeframe read by getTopRatedStocks/unified_ranker.py's
    // own join (verified: scoringService.ts:129 default param, unified_ranker.py:432) — the
    // schema also allows 'intraday'/'short' (misc.router.ts:295) but nothing ever writes/reads
    // a 'swing' timeframe; an earlier version of this check used that guessed value and would
    // have always seen 0 rows, alarming as a permanent critical failure.
    sql: `SELECT COUNT(*) AS total,
                 (SELECT COUNT(*) FROM nse_stocks) AS universe,
                 MAX(last_updated) AS last_updated
          FROM stock_scores WHERE timeframe = 'long_term'`,
    evaluate: (row, now) => {
      const total = Number(row?.total) || 0;
      const universe = Number(row?.universe) || 0;
      const stale = tradingDaysStale(row?.last_updated, now);
      if (total === 0) return { status: 'fail', detail: 'stock_scores (long_term) is empty' };
      if (universe > 0 && total < universe * 0.2) {
        return { status: 'fail', detail: `Only ${total}/${universe} NSE stocks have a long_term score` };
      }
      if (stale != null && stale > 3) return { status: 'warn', detail: `Newest stock_scores row is ${fmtDays(stale)} old` };
      return { status: 'pass', detail: `${total} stocks scored (of ${universe} in universe)` };
    },
  },
  {
    id: 'unified-recommendations-freshness-coverage',
    label: 'unified_recommendations (canonical ranker) freshness & coverage',
    category: 'scoring',
    critical: true,
    sql: `SELECT computed_at, COUNT(*) AS row_count
          FROM unified_recommendations
          WHERE computed_at = (SELECT MAX(computed_at) FROM unified_recommendations)
          GROUP BY computed_at`,
    evaluate: (row, now) => {
      if (!row) return { status: 'fail', detail: 'unified_recommendations is empty' };
      const stale = tradingDaysStale(row.computed_at, now);
      const rowCount = Number(row.row_count) || 0;
      if (rowCount < 30) return { status: 'fail', detail: `Latest unified_ranker run only produced ${rowCount} rows` };
      if (stale != null && stale > 4) return { status: 'fail', detail: `Latest unified_ranker run is ${fmtDays(stale)} old` };
      if (stale != null && stale > 2) return { status: 'warn', detail: `Latest unified_ranker run is ${fmtDays(stale)} old` };
      return { status: 'pass', detail: `${rowCount} rows, computed ${fmtDays(stale)} ago` };
    },
  },
  {
    id: 'unified-recommendations-conviction-enum',
    label: 'unified_recommendations.conviction_level enum integrity',
    category: 'scoring',
    critical: false,
    sql: `SELECT COUNT(*) AS total,
                 COUNT(*) FILTER (WHERE conviction_level NOT IN ('S_ELITE','A_HIGH','B_MEDIUM','C_LOW','D_MARGINAL')) AS bad,
                 MAX(computed_at) AS latest_batch
          FROM unified_recommendations
          WHERE computed_at = (SELECT MAX(computed_at) FROM unified_recommendations)`,
    evaluate: (row) => {
      const bad = Number(row?.bad) || 0;
      if (bad > 0) return { status: 'fail', detail: `${bad} rows have an unrecognized conviction_level` };
      return { status: 'pass', detail: `All ${Number(row?.total) || 0} conviction_level values in batch ${row?.latest_batch ?? 'unknown'} are within the known enum` };
    },
  },
  // ── Regression guards for the four defects the 2026-08-11 audit found live ──────────
  // Every one of these was invisible for weeks because nothing compared the canonical table
  // against the price universe it is supposed to describe. Freshness checks cannot catch any
  // of them: the table was fresh and full the whole time, just full of the wrong rows.
  {
    id: 'unified-recommendations-ghost-symbols',
    label: 'unified_recommendations symbols with no price history anywhere',
    category: 'scoring',
    critical: true,
    // 29,014 rows across 2,500 symbols absent from stock_ohlcv on EVERY date were found on
    // 2026-08-11, 3,774 carrying an actionable Buy/Sell. Source was fixed 2026-07-31
    // (_restrict_to_tradeable_universe) but the historical rows survived, because run() purges
    // only the computed_at it is writing. A ghost can never be graded or traded, and it
    // silently biases every measurement taken over the table.
    sql: `SELECT COUNT(*) AS total,
                 COUNT(*) FILTER (WHERE NOT EXISTS (
                   SELECT 1 FROM stock_ohlcv s WHERE s.symbol = u.symbol
                 )) AS ghosts,
                 MAX(computed_at) AS latest_batch
          FROM unified_recommendations u`,
    evaluate: (row) => {
      const ghosts = Number(row?.ghosts) || 0;
      if (ghosts > 0) return {
        status: 'fail',
        detail: `${ghosts} rows name a symbol with no stock_ohlcv history at all — ` +
                `run: python data_integrity_repair.py --ghost-recommendations`,
      };
      return { status: 'pass', detail: `All ${Number(row?.total) || 0} ranked rows through ${row?.latest_batch ?? 'unknown'} name symbols with price history` };
    },
  },
  {
    id: 'unified-recommendations-trading-day',
    label: 'unified_recommendations snapshots dated to a real trading day',
    category: 'scoring',
    critical: true,
    // 9,096 rows sat on 2026-07-05/07-12/07-25/08-09 -- Saturdays and Sundays -- because run()
    // took date.today() while the pipeline deliberately runs early on closed days. Such a
    // snapshot is unreachable to any consumer joining on a trading date. Fixed at source by
    // as_of.logical_session_date(); this catches a regression or a new writer repeating it.
    //
    // NOT a bare "no matching valid stock_ohlcv row" test (2026-08-13 false positive, found live):
    // logical_session_date() also rolls a run whose market OPEN has already passed forward to
    // the NEXT session (as_of.py, 2026-08-12) -- a legitimate evening/post-close re-run for
    // TODAY correctly gets stamped with TOMORROW's date, a real future weekday that simply has
    // no stock_ohlcv row yet because that session hasn't happened. A bare NOT EXISTS flagged
    // 2026-08-14 (a Friday) every night until that day's bar landed. Quarantined fabricated
    // closed-session bars do not establish that a session traded; a weekday is bad only once it
    // is in the past and still has no non-suspect OHLCV bar.
    sql: `WITH snapshot_days AS (
            SELECT DISTINCT computed_at::date AS day FROM unified_recommendations
          )
          SELECT COUNT(*) AS total_days, MAX(u.day)::text AS latest_day,
                 COUNT(*) FILTER (WHERE EXTRACT(ISODOW FROM u.day) IN (6, 7)
             OR (u.day < CURRENT_DATE AND NOT EXISTS (
               SELECT 1 FROM stock_ohlcv s
               WHERE s.date = u.day AND COALESCE(s.is_suspect, 0) = 0
                 ))) AS bad_days
          FROM snapshot_days u`,
    evaluate: (row) => {
      const bad = Number(row?.bad_days) || 0;
      if (bad > 0) return {
        status: 'fail',
        detail: `${bad} snapshot date(s) have no valid trading session — check as_of.logical_session_date(), ` +
                `then: python data_integrity_repair.py --weekend-recommendations`,
      };
      const total = Number(row?.total_days) || 0;
      if (total === 0) return { status: 'warn', detail: 'No recommendation snapshot dates to check' };
      return { status: 'pass', detail: `All ${total} snapshot dates through ${row?.latest_day ?? 'unknown'} are real sessions` };
    },
  },
  {
    id: 'forward-test-report-freshness',
    label: 'forward_test_report snapshot (frozen forward test + selective accuracy, written by ml-nightly-extras)',
    category: 'scoring',
    critical: false,
    // The forward test only has value if it accumulates every trading day; a step that silently stops
    // leaves a plausible-looking stale snapshot. The detail carries the snapshot's own age so it moves.
    sql: `SELECT "updatedAt" AS last_date FROM app_settings WHERE key = 'forward_test_report'`,
    evaluate: (row, now) => {
      const stale = tradingDaysStale(row?.last_date, now);
      if (stale == null) return { status: 'warn', detail: 'No forward_test_report snapshot yet - run forward_test_report.py --persist (ml-nightly-extras does this nightly)' };
      if (stale > 6) return { status: 'fail', detail: `forward_test_report snapshot is ${fmtDays(stale)} old - the forward test has stopped accumulating` };
      if (stale > 3) return { status: 'warn', detail: `forward_test_report snapshot is ${fmtDays(stale)} old` };
      return { status: 'pass', detail: `forward_test_report snapshot ${fmtDays(stale)} old` };
    },
  },
  {
    id: 'plan-ledger-freshness',
    label: 'plan_ledger snapshot (published Buys closed at stop, target or deadline, written by ml-nightly-extras)',
    category: 'scoring',
    critical: false,
    sql: `SELECT "updatedAt" AS last_date FROM app_settings WHERE key = 'plan_ledger'`,
    evaluate: (row, now) => {
      const stale = tradingDaysStale(row?.last_date, now);
      if (stale == null) return { status: 'warn', detail: 'No plan_ledger snapshot yet - run plan_ledger.py --persist (ml-nightly-extras does this nightly)' };
      if (stale > 6) return { status: 'fail', detail: `plan_ledger snapshot is ${fmtDays(stale)} old - published picks are no longer being closed` };
      if (stale > 3) return { status: 'warn', detail: `plan_ledger snapshot is ${fmtDays(stale)} old` };
      return { status: 'pass', detail: `plan_ledger snapshot ${fmtDays(stale)} old` };
    },
  },
  {
    id: 'shortlist-freshness',
    label: 'Shortlist (at most 10 stocks, made from the nightly ranking and graded nightly)',
    category: 'scoring',
    critical: false,
    sql: `SELECT (SELECT value::jsonb->>'session' FROM app_settings WHERE key = 'shortlist') AS list_for,
                 (SELECT "updatedAt" FROM app_settings WHERE key = 'shortlist_record') AS last_date,
                 substring(max(computed_at), 1, 10) AS ranked_for,
                 max(generated_at) < now() - interval '2 hours' AS settled
            FROM unified_recommendations WHERE computed_at = (SELECT max(computed_at) FROM unified_recommendations)`,
    evaluate: (row, now) => {
      if (!row?.ranked_for) return { status: 'warn', detail: 'No ranking to make a Shortlist from' };
      if (!row.list_for) return { status: 'warn', detail: 'No Shortlist yet - shortlist.py --persist runs after unified_ranker.py' };
      if (row.list_for < row.ranked_for && row.settled) {
        return { status: 'fail', detail: `Shortlist is for ${row.list_for}, the ranking is for ${row.ranked_for}: the pages and the evening message show an old list` };
      }
      const stale = tradingDaysStale(row.last_date, now);
      if (stale != null && stale > 3) return { status: 'warn', detail: `Shortlist for ${row.list_for}; its result is ${fmtDays(stale)} old` };
      return { status: 'pass', detail: `Shortlist for ${row.list_for}` };
    },
  },
  {
    id: 'ranker-challenger-gate',
    label: 'Ranker champion/challenger gate (shadow arms vs the published ranking, pre-registered)',
    category: 'scoring',
    critical: false,
    // AF-20261119: the gate proposes, never applies. A CANDIDATE is surfaced for an owner decision; INVALID
    // means the negative control (shuffled scores) read as better than the ranking, so the test is broken.
    sql: `SELECT "updatedAt" AS last_date, value FROM app_settings WHERE key = 'ranker_challenger_gate'`,
    evaluate: (row, now) => evaluateChallengerGate(row?.value, tradingDaysStale(row?.last_date, now)),
  },
  {
    id: 'forward-test-live-decay',
    label: 'Published Buy calls vs the universe in the frozen forward test (5-session, after costs)',
    category: 'scoring',
    critical: false,
    // AF-20261117-17 (owner decision 2026-11-18: monitor + alert, no automatic weight change).
    // Relays forward_test_report.py's own verdict for the as-published row; re-deriving a
    // threshold here would let this monitor and the harness disagree about what is evidence.
    sql: `SELECT value FROM app_settings WHERE key = 'forward_test_report'`,
    evaluate: (row) => evaluateForwardTestDecay(row?.value),
  },
  {
    id: 'fintrend-forward-test-freshness',
    label: 'fintrend_forward_test_report snapshot (frozen forward test of the financial-trend score, written weekly by ml-weekly-data)',
    category: 'scoring',
    critical: false,
    // AF-20261019-02: the wiring decision waits on this test, so a silently stopped weekly step must show.
    sql: `SELECT "updatedAt" AS last_date FROM app_settings WHERE key = 'fintrend_forward_test_report'`,
    evaluate: (row, now) => {
      const stale = tradingDaysStale(row?.last_date, now);
      if (stale == null) return { status: 'warn', detail: 'No fintrend_forward_test_report snapshot yet - run fintrend_forward_test.py --persist' };
      if (stale > 12) return { status: 'fail', detail: `fintrend_forward_test_report is ${fmtDays(stale)} old - the forward test has stopped accumulating` };
      if (stale > 6) return { status: 'warn', detail: `fintrend_forward_test_report is ${fmtDays(stale)} old` };
      return { status: 'pass', detail: `fintrend_forward_test_report ${fmtDays(stale)} old` };
    },
  },
  {
    id: 'paper-book-freshness',
    label: 'paper_book_report snapshot (frozen paper book vs random books, written by ml-nightly-extras)',
    category: 'scoring',
    critical: false,
    // Same reason as forward-test-report-freshness: the paper book is only evidence if it accumulates.
    sql: `SELECT "updatedAt" AS last_date FROM app_settings WHERE key = 'paper_book_report'`,
    evaluate: (row, now) => {
      const stale = tradingDaysStale(row?.last_date, now);
      if (stale == null) return { status: 'warn', detail: 'No paper_book_report snapshot yet - run paper_book.py --persist (ml-nightly-extras does this nightly)' };
      if (stale > 6) return { status: 'fail', detail: `paper_book_report snapshot is ${fmtDays(stale)} old - the paper book has stopped accumulating` };
      if (stale > 3) return { status: 'warn', detail: `paper_book_report snapshot is ${fmtDays(stale)} old` };
      return { status: 'pass', detail: `paper_book_report snapshot ${fmtDays(stale)} old` };
    },
  },
  {
    id: 'sizing-shadow-freshness',
    label: 'sizing_shadow_report snapshot (pre-registered breakout sizing shadow, written by ml-nightly-extras)',
    category: 'scoring',
    critical: false,
    // AF-20261111-02: a forward test is only evidence if it accumulates; same thresholds as paper-book-freshness.
    sql: `SELECT "updatedAt" AS last_date FROM app_settings WHERE key = 'sizing_shadow_report'`,
    evaluate: (row, now) => {
      const stale = tradingDaysStale(row?.last_date, now);
      if (stale == null) return { status: 'warn', detail: 'No sizing_shadow_report snapshot yet - run sizing_shadow_arm.py --persist (ml-nightly-extras does this nightly)' };
      if (stale > 6) return { status: 'fail', detail: `sizing_shadow_report snapshot is ${fmtDays(stale)} old - the sizing shadow has stopped accumulating` };
      if (stale > 3) return { status: 'warn', detail: `sizing_shadow_report snapshot is ${fmtDays(stale)} old` };
      return { status: 'pass', detail: `sizing_shadow_report snapshot ${fmtDays(stale)} old` };
    },
  },
  {
    id: 'liquid-hold-shadow-freshness',
    label: 'liquid_hold_shadow_report snapshot (pre-registered 10-session paper test, written by ml-nightly-extras)',
    category: 'scoring',
    critical: false,
    // AF-20261225-02: a forward test is only evidence if it accumulates; same thresholds as paper-book-freshness.
    sql: `SELECT "updatedAt" AS last_date FROM app_settings WHERE key = 'liquid_hold_shadow_report'`,
    evaluate: (row, now) => {
      const stale = tradingDaysStale(row?.last_date, now);
      if (stale == null) return { status: 'warn', detail: 'No liquid_hold_shadow_report snapshot yet - run liquid_hold_shadow.py --persist (ml-nightly-extras does this nightly)' };
      if (stale > 6) return { status: 'fail', detail: `liquid_hold_shadow_report snapshot is ${fmtDays(stale)} old - the 10-session paper test has stopped accumulating` };
      if (stale > 3) return { status: 'warn', detail: `liquid_hold_shadow_report snapshot is ${fmtDays(stale)} old` };
      return { status: 'pass', detail: `liquid_hold_shadow_report snapshot ${fmtDays(stale)} old` };
    },
  },
  {
    id: 'gap-up-delay-shadow-freshness',
    label: 'gap_up_delay_shadow snapshot (pre-registered entry-timing shadow, written by ml-nightly-extras)',
    category: 'scoring',
    critical: false,
    // AF-20261126-15: graded days are append-only, so a day stuck pending (bars never completed) is lost quietly.
    sql: `SELECT "updatedAt" AS last_date, jsonb_array_length((value::jsonb)->'pending') AS pending
          FROM app_settings WHERE key = 'gap_up_delay_shadow'`,
    evaluate: (row, now) => {
      const stale = tradingDaysStale(row?.last_date, now);
      if (stale == null) return { status: 'warn', detail: 'No gap_up_delay_shadow snapshot yet - run gap_up_delay_shadow.py --persist (ml-nightly-extras does this nightly)' };
      if (stale > 6) return { status: 'fail', detail: `gap_up_delay_shadow snapshot is ${fmtDays(stale)} old - the shadow arm has stopped accumulating` };
      if (stale > 3) return { status: 'warn', detail: `gap_up_delay_shadow snapshot is ${fmtDays(stale)} old` };
      const pending = Number(row?.pending ?? 0);
      if (pending >= 3) return { status: 'warn', detail: `${pending} days pending (15-minute or daily bars incomplete) - they are not being graded` };
      return { status: 'pass', detail: `gap_up_delay_shadow snapshot ${fmtDays(stale)} old, ${pending} days pending` };
    },
  },
  {
    id: 'option-term-iv-coverage',
    label: 'stock_option_features next_expiry_iv coverage on the latest date (IV term structure)',
    category: 'scoring',
    critical: false,
    // AF-20261203-04: the next-month leg is best-effort and swallows every error, so a wrong expiry guess left it NULL
    // for all symbols from 2026-10-01 to 2026-12-03 while every freshness check stayed green.
    sql: `SELECT MAX(date) AS last_date, COUNT(*) AS n, COUNT(next_expiry_iv) AS iv
          FROM stock_option_features WHERE date = (SELECT MAX(date) FROM stock_option_features)`,
    evaluate: (row) => {
      const n = Number(row?.n ?? 0);
      const iv = Number(row?.iv ?? 0);
      if (!row || n === 0) return { status: 'warn', detail: 'No stock_option_features rows for the latest date' };
      const cov = iv / n;
      if (cov < 0.3) {
        return { status: 'warn', detail: `next_expiry_iv is set for ${iv}/${n} symbols on ${String(row.last_date).slice(0, 10)} (${(cov * 100).toFixed(0)}%): the term-structure leg is failing - compare nt_fno_expiry with the vendor chain for the next expiry` };
      }
      return { status: 'pass', detail: `next_expiry_iv set for ${iv}/${n} symbols (${(cov * 100).toFixed(0)}%) on ${String(row.last_date).slice(0, 10)}` };
    },
  },
  {
    id: 'marketsmojo-latest-quarter-coverage',
    label: 'marketsmojo_financials_history holds the newest quarter companies have filed (feeds rev_growth / eps_growth)',
    category: 'fundamentals',
    critical: false,
    reusePassForMs: HEAVY_PASS_REUSE_MS,
    // AF-20261203-05: fetched_at kept moving while a 90-day skip left the whole Sep-2026 results season unfetched.
    // Filings younger than 21 days are not counted: the weekly fetch and the vendor both need time.
    sql: `WITH q AS (SELECT period_end FROM nse_results_filings WHERE broadcast_ts < NOW() - INTERVAL '21 days'
                     GROUP BY period_end HAVING COUNT(DISTINCT symbol) >= 500 ORDER BY period_end DESC LIMIT 1),
               filed AS (SELECT DISTINCT f.symbol, f.period_end FROM nse_results_filings f JOIN q USING (period_end)
                         WHERE f.broadcast_ts < NOW() - INTERVAL '21 days'),
               held AS (SELECT symbol, array_agg(DISTINCT period_label) AS labels
                        FROM marketsmojo_financials_history GROUP BY symbol)
          SELECT MAX(filed.period_end) AS quarter, COUNT(*) AS filed,
                 COUNT(*) FILTER (WHERE lower(to_char(filed.period_end, 'MonYY')) = ANY(held.labels)) AS stored
          FROM filed JOIN held USING (symbol) JOIN nse_stocks n USING (symbol) WHERE n.core_universe`,
    evaluate: (row) => {
      const filed = Number(row?.filed ?? 0);
      const stored = Number(row?.stored ?? 0);
      if (!row || filed === 0) return { status: 'warn', detail: 'No filed quarter to compare against marketsmojo_financials_history' };
      const quarter = row.quarter instanceof Date ? row.quarter.toLocaleDateString('en-CA') : String(row.quarter).slice(0, 10);
      const cov = stored / filed;
      const detail = `${stored}/${filed} covered companies that filed the ${quarter} quarter have it stored (${(cov * 100).toFixed(0)}%)`;
      return cov < 0.8
        ? { status: 'warn', detail: `${detail}: rev_growth / eps_growth are reading an older quarter - check marketsmojo_financials_fetcher` }
        : { status: 'pass', detail };
    },
  },
  {
    id: 'combo-reversal-shadow-freshness',
    label: 'combo_reversal_shadow snapshot (pre-registered reversal + delivery forward arm, written by ml-nightly-extras)',
    category: 'scoring',
    critical: false,
    // AF-20261203-01: graded cohorts are append-only. A cohort skipped for missing signals means a formation day had no
    // delivery data (the 2026-09-15 and 2026-09-30 bhavcopy holes were exactly that), so it is worth a look.
    sql: `SELECT "updatedAt" AS last_date, (value::jsonb)->>'no_signal_cohorts' AS no_signal
          FROM app_settings WHERE key = 'combo_reversal_shadow'`,
    evaluate: (row, now) => {
      const stale = tradingDaysStale(row?.last_date, now);
      if (stale == null) return { status: 'warn', detail: 'No combo_reversal_shadow snapshot yet - run combo_reversal_shadow.py --persist (ml-nightly-extras does this nightly)' };
      if (stale > 6) return { status: 'fail', detail: `combo_reversal_shadow snapshot is ${fmtDays(stale)} old - the shadow arm has stopped accumulating` };
      if (stale > 3) return { status: 'warn', detail: `combo_reversal_shadow snapshot is ${fmtDays(stale)} old` };
      const skipped = Number(row?.no_signal ?? 0);
      if (skipped >= 1) return { status: 'warn', detail: `${skipped} cohort(s) skipped for missing signals - check nse_universe_history (bhavcopy/delivery) for the formation day` };
      return { status: 'pass', detail: `combo_reversal_shadow snapshot ${fmtDays(stale)} old, no cohort skipped` };
    },
  },
  {
    id: 'closed-at-high-shadow-freshness',
    label: 'closed_at_high_shadow snapshot (pre-registered closed-at-the-high forward arm, written by ml-daily-ops)',
    category: 'scoring',
    critical: false,
    // AF-20261217-12: graded sessions are append-only, and the page's next-open candidate list is only useful if the
    // snapshot was rebuilt from the latest bhavcopy session, so a lag between the two is reported too.
    sql: `SELECT "updatedAt" AS last_date, (value::jsonb)->'live'->>'latest_session' AS latest_session,
                 (SELECT MAX(date)::text FROM nse_universe_history WHERE date >= CURRENT_DATE - 14) AS bhav_latest
          FROM app_settings WHERE key = 'closed_at_high_shadow'`,
    evaluate: (row, now) => {
      const stale = tradingDaysStale(row?.last_date, now);
      if (stale == null) return { status: 'warn', detail: 'No closed_at_high_shadow snapshot yet - run closed_at_high_shadow.py --persist (ml-daily-ops does this nightly)' };
      if (stale > 6) return { status: 'fail', detail: `closed_at_high_shadow snapshot is ${fmtDays(stale)} old - the forward arm has stopped accumulating` };
      if (stale > 3) return { status: 'warn', detail: `closed_at_high_shadow snapshot is ${fmtDays(stale)} old` };
      if (row?.bhav_latest && row?.latest_session && row.bhav_latest > row.latest_session) {
        return { status: 'warn', detail: `candidates are from ${row.latest_session} but bhavcopy has ${row.bhav_latest} - the arm ran before the day's bhavcopy` };
      }
      return { status: 'pass', detail: `closed_at_high_shadow snapshot ${fmtDays(stale)} old, candidates from ${row?.latest_session ?? '?'}` };
    },
  },
  {
    id: 'earnings-preview-freshness',
    label: 'earnings preview snapshot + append-only forecast log (earnings_preview.py, ml-nightly-extras)',
    category: 'fundamentals',
    critical: false,
    // The page reads the app_settings snapshot; earnings_preview_snapshots is the pre-result forecast log
    // that grades it. Off-season nights can legitimately log zero rows, so the log's age is reported, not gated.
    sql: `SELECT (SELECT "updatedAt" FROM app_settings WHERE key = 'earnings_preview') AS last_date,
                 (SELECT MAX(created_at) FROM earnings_preview_snapshots) AS last_logged`,
    evaluate: (row, now) => {
      const stale = tradingDaysStale(row?.last_date, now);
      const logged = row?.last_logged ? ` (last forecast logged ${String(row.last_logged).slice(0, 10)})` : ' (no forecast logged yet)';
      if (stale == null) return { status: 'warn', detail: `No earnings_preview snapshot yet - run earnings_preview.py --persist${logged}` };
      if (stale > 6) return { status: 'fail', detail: `earnings_preview snapshot is ${fmtDays(stale)} old${logged}` };
      if (stale > 3) return { status: 'warn', detail: `earnings_preview snapshot is ${fmtDays(stale)} old${logged}` };
      return { status: 'pass', detail: `earnings_preview snapshot ${fmtDays(stale)} old${logged}` };
    },
  },
  {
    id: 'q2-drift-shadow-arm-freshness',
    label: 'q2_drift_shadow_arm snapshot (pre-registered post-results drift arm, written by q2-drift-shadow-arm)',
    category: 'scoring',
    critical: false,
    // AF-20261008-42. The grader re-runs every weekday; a stale snapshot means the pending cohorts stopped
    // being graded or the filings/XBRL steps ahead of it stopped landing new filers.
    sql: `SELECT "updatedAt" AS last_date FROM app_settings WHERE key = 'q2_drift_shadow_arm'`,
    evaluate: (row, now) => {
      const stale = tradingDaysStale(row?.last_date, now);
      if (stale == null) return { status: 'warn', detail: 'No q2_drift_shadow_arm snapshot yet - run q2_drift_shadow_arm.py --persist (the q2-drift-shadow-arm job does this nightly)' };
      if (stale > 6) return { status: 'fail', detail: `q2_drift_shadow_arm snapshot is ${fmtDays(stale)} old - the shadow arm has stopped being graded` };
      if (stale > 3) return { status: 'warn', detail: `q2_drift_shadow_arm snapshot is ${fmtDays(stale)} old` };
      return { status: 'pass', detail: `q2_drift_shadow_arm snapshot ${fmtDays(stale)} old` };
    },
  },
  {
    id: 'news-leads-shadow-freshness',
    label: 'news_leads_shadow snapshot (two pre-registered forward tests, written by q2-drift-shadow-arm)',
    category: 'scoring',
    critical: false,
    sql: `SELECT "updatedAt" AS last_date FROM app_settings WHERE key = 'news_leads_shadow'`,
    evaluate: (row, now) => {
      const stale = tradingDaysStale(row?.last_date, now);
      if (stale == null) return { status: 'warn', detail: 'No news_leads_shadow snapshot yet - the q2-drift-shadow-arm job writes it each weekday evening' };
      if (stale > 6) return { status: 'fail', detail: `news_leads_shadow snapshot is ${fmtDays(stale)} old - the forward tests have stopped being graded` };
      if (stale > 3) return { status: 'warn', detail: `news_leads_shadow snapshot is ${fmtDays(stale)} old` };
      return { status: 'pass', detail: `news_leads_shadow snapshot ${fmtDays(stale)} old` };
    },
  },
  {
    id: 'nse-filing-financials-backlog',
    label: 'nse_filing_financials coverage of recent NSE result-filing XBRL documents',
    category: 'fundamentals',
    critical: false,
    // A timestamp freshness check is wrong here: filings are naturally sparse outside results season.
    // Instead, mirror the nightly fetcher's rolling window and one-row-per-symbol/period selection,
    // then ask whether every eligible XBRL URL has either parsed data or an explicit parse_error row.
    // The date in the result detail moves daily even when the off-season window is empty, so the
    // meta-monitor can distinguish a live zero from a frozen input.
    sql: `WITH ranked AS (
            SELECT r.xbrl_url, r.broadcast_ts,
                   ROW_NUMBER() OVER (
                     PARTITION BY r.symbol, r.period_end
                     ORDER BY (r.relating_to IS DISTINCT FROM 'Revision') DESC,
                              (r.consolidated = 'Consolidated') DESC,
                              r.broadcast_ts DESC
                   ) AS rn
            FROM nse_results_filings r
            WHERE r.period IN ('Quarterly', 'Integrated')
              AND r.broadcast_ts >= (
                    (date_trunc('day', now() AT TIME ZONE 'Asia/Kolkata') - INTERVAL '10 days')
                    AT TIME ZONE 'Asia/Kolkata'
                  )
              AND r.xbrl_url LIKE 'http%'
          ), eligible AS (
            SELECT xbrl_url, broadcast_ts FROM ranked WHERE rn = 1
          )
          SELECT COUNT(*) FILTER (WHERE f.source_url IS NULL) AS backlog,
                 COUNT(*) AS eligible,
                 MAX(e.broadcast_ts) AS latest_filing,
                 (now() AT TIME ZONE 'Asia/Kolkata')::date AS as_of
          FROM eligible e
          LEFT JOIN nse_filing_financials f ON f.source_url = e.xbrl_url`,
    evaluate: (row) => {
      const backlog = Number(row?.backlog) || 0;
      const eligible = Number(row?.eligible) || 0;
      const asOf = row?.as_of ? String(row.as_of).slice(0, 10) : 'unknown date';
      const detail = `${backlog}/${eligible} eligible NSE filing XBRLs remain unparsed in the rolling 10-day window as of ${asOf}`;
      if (backlog > 600) return {
        status: 'fail',
        detail: `${detail}; backlog exceeds the nightly 600-request budget and cannot clear in one run`,
      };
      if (backlog > 0) return {
        status: 'warn',
        detail: `${detail}; the nightly resumable fetcher should retry them`,
      };
      return { status: 'pass', detail };
    },
  },
  {
    id: 'calibration-shadow-integrity',
    label: 'Frozen calibration shadow predictions have valid probabilities and non-retroactive dates',
    category: 'scoring',
    critical: false,
    sql: `SELECT COUNT(*) AS total,
                 COUNT(*) FILTER (WHERE prob < 0 OR prob > 1 OR prob::text IN ('NaN', 'Infinity', '-Infinity')
                   OR fit_max >= date::text
                   -- retroactive = fitted at/after the next weekday's 09:15 IST open (AF-20261029-02)
                   OR fitted_at >= ((date + CASE EXTRACT(ISODOW FROM date)::int WHEN 5 THEN 3 WHEN 6 THEN 2 ELSE 1 END)
                                    + TIME '09:15') AT TIME ZONE 'Asia/Kolkata') AS invalid,
                 MAX(fitted_at) AS latest_fit
          FROM calibration_shadow WHERE fitted_at >= NOW() - INTERVAL '30 days'`,
    evaluate: (row) => {
      const total = Number(row?.total) || 0;
      const invalid = Number(row?.invalid) || 0;
      if (invalid) return { status: 'fail', detail: `${invalid}/${total} calibration shadow predictions have invalid or retroactive inputs` };
      if (!total) return { status: 'warn', detail: 'No frozen calibration shadow predictions in the past 30 days; forward grading is not available' };
      return { status: 'pass', detail: `${total} recent frozen calibration shadow predictions checked; latest fit ${row?.latest_fit ?? 'unknown'}` };
    },
  },
  {
    id: 'ranker-input-snapshot-freshness',
    label: 'ranker_input_snapshot archive (immutable point-in-time ranker inputs, trailing step of unified-ranker)',
    category: 'scoring',
    critical: false,
    // A day the archive misses is lost for good (the inputs are overwritten). The step is runQuiet so it
    // never fails the ranker; this check is its only alarm.
    sql: `SELECT "updatedAt" AS last_date, value FROM app_settings WHERE key = 'ranker_input_snapshot_last'`,
    evaluate: (row, now) => {
      const stale = tradingDaysStale(row?.last_date, now);
      if (stale == null) return { status: 'warn', detail: 'No ranker input snapshot yet - run ranker_input_snapshot.py --persist (unified-ranker does this nightly)' };
      if (stale > 6) return { status: 'fail', detail: `ranker input snapshot is ${fmtDays(stale)} old - point-in-time inputs are being lost every day` };
      if (stale > 3) return { status: 'warn', detail: `ranker input snapshot is ${fmtDays(stale)} old` };
      return { status: 'pass', detail: `ranker input snapshot ${fmtDays(stale)} old` };
    },
  },
  {
    id: 'accuracy-scorecard-freshness',
    label: 'accuracy_scorecard snapshot (shadow arms, objective-regime scorecard and alerts, written by ml-nightly-extras)',
    category: 'scoring',
    critical: false,
    // Same cadence contract as the frozen forward test. A warn also carries any alert the scorecard raised
    // (Brier worse than the base rate, dispersion collapse, a published-tier lift band that includes zero),
    // so a degrading ranking surfaces here instead of only inside a JSON blob.
    sql: `SELECT "updatedAt" AS last_date, value FROM app_settings WHERE key = 'accuracy_scorecard'`,
    evaluate: (row, now) => {
      const stale = tradingDaysStale(row?.last_date, now);
      if (stale == null) return { status: 'warn', detail: 'No accuracy_scorecard snapshot yet - run accuracy_scorecard.py --persist (ml-nightly-extras does this nightly)' };
      if (stale > 6) return { status: 'fail', detail: `accuracy_scorecard snapshot is ${fmtDays(stale)} old - the scorecard has stopped accumulating` };
      let codes: string[] = [];
      let alertEvidence = '';
      try {
        const snapshot = JSON.parse(String(row?.value ?? '{}'));
        codes = (snapshot.alerts ?? []).map((a: { code: string }) => a.code);
        const measured = Object.entries(snapshot.calibration ?? {})
          .filter(([, c]) => Number.isFinite(Number((c as any)?.brier)) && Number.isFinite(Number((c as any)?.brier_base)))
          .map(([h, c]) => `${h}d Brier ${Number((c as any).brier).toFixed(4)} vs base ${Number((c as any).brier_base).toFixed(4)}`);
        const parts = [snapshot.generated_at ? `snapshot ${snapshot.generated_at}` : '', ...measured].filter(Boolean);
        alertEvidence = parts.length ? ` (${parts.join('; ')})` : '';
      } catch { /* unreadable value: age alone decides */ }
      if (stale > 3) return { status: 'warn', detail: `accuracy_scorecard snapshot is ${fmtDays(stale)} old` };
      if (codes.length) return { status: 'warn', detail: `accuracy_scorecard alerts: ${codes.join(', ')}${alertEvidence}` };
      return { status: 'pass', detail: `accuracy_scorecard snapshot ${fmtDays(stale)} old, no alerts` };
    },
  },
  {
    id: 'earnings-revision-shadow-freshness',
    label: 'point-in-time earnings revision research snapshot',
    category: 'fundamentals',
    critical: false,
    sql: `SELECT "updatedAt" AS last_date FROM app_settings WHERE key = 'earnings_revision_shadow'`,
    evaluate: (row, now) => {
      const stale = tradingDaysStale(row?.last_date, now);
      if (stale == null) return { status: 'fail', detail: 'No earnings_revision_shadow snapshot; the research consumer has not run' };
      if (stale > 6) return { status: 'fail', detail: `Research snapshot ${fmtDays(stale)} old` };
      if (stale > 3) return { status: 'warn', detail: `Research snapshot ${fmtDays(stale)} old` };
      return { status: 'pass', detail: `Research snapshot ${row?.last_date ?? 'unknown'} is ${fmtDays(stale)} old; accumulating observations is not an alpha promotion` };
    },
  },
  {
    id: 'fundamental-observation-writer-contract',
    label: 'all four mutable fundamental projections retain observation triggers',
    category: 'fundamentals',
    critical: false,
    // Trigger presence is a schema invariant; a migration changes the count immediately.
    assertsStaticProperty: true,
    sql: `SELECT COUNT(DISTINCT c.relname) AS covered FROM pg_trigger t
          JOIN pg_class c ON c.oid = t.tgrelid
          JOIN pg_namespace n ON n.oid = c.relnamespace
          JOIN pg_proc p ON p.oid = t.tgfoid
          WHERE n.nspname = current_schema() AND NOT t.tgisinternal AND t.tgenabled IN ('O', 'A')
            AND p.proname = 'journal_fundamental_observation'
            AND c.relname IN ('mc_earnings_forecast', 'mc_estimates_hits_misses',
                              'mc_price_forecast', 'tl_financial_quality')`,
    evaluate: (row) => Number(row?.covered) === 4
      ? { status: 'pass', detail: 'All four source writers archive observations atomically' }
      : { status: 'fail', detail: `Only ${Number(row?.covered) || 0}/4 source writers archive observations` },
  },
  {
    id: 'technical-composite-age',
    label: 'Served names: technical_composite_scores rows older than 30 days (scoring_engine consumes them with no age guard)',
    category: 'scoring',
    critical: false,
    // AF-20261003-02: the TS Trendlyne TA writer is throttled by the vendor's cumulative request
    // allowance (HTTP 405), so each run refreshes only ~130 of ~1,860 symbols and 549/2,002 rows were
    // 30+ days old (as old as 2026-07-15) while `scoring_engine.py` adds up to 20 points from them.
    // MEASURED 2026-10-04 before choosing monitoring over a score change: Trendlyne's momentum rank
    // persists (Spearman 0.65 at 30 sessions) but its RSI/trend components decay to 0.17-0.32, and there
    // is no return evidence either way (1d no edge, 5d/21d LOW-DATA on the Python daily history), so
    // zeroing or substituting stale rows is not justified -- but the exposure must be visible.
    // ACTIVE listed symbols only (AF-20261120-05): rows for names that left nse_stocks or were renamed
    // away are never refreshed or ranked, and 145 of them pinned this check at a byte-identical count.
    // Served names only since 2026-12-22: the refresh visits no others.
    sql: `SELECT COUNT(*) AS total,
                 COUNT(*) FILTER (WHERE t.last_updated < NOW() - INTERVAL '30 days') AS stale,
                 STRING_AGG(t.symbol, ' ' ORDER BY t.symbol) FILTER (WHERE t.last_updated < NOW() - INTERVAL '30 days') AS sample
          FROM technical_composite_scores t JOIN nse_stocks n ON n.symbol = t.symbol AND n.status = 'ACTIVE' AND n.core_universe`,
    evaluate: (row) => {
      const total = Number(row?.total) || 0;
      const stale = Number(row?.stale) || 0;
      const names = row?.sample ? ` (${String(row.sample).slice(0, 120)})` : '';
      if (total === 0) return { status: 'warn', detail: 'technical_composite_scores is empty' };
      const share = stale / total;
      const pct = (share * 100).toFixed(1);
      if (share >= 0.15) return {
        status: 'warn',
        detail: `${stale}/${total} (${pct}%) composite rows are 30+ days old but still feed scoring_engine's ` +
                `technical factor; the Trendlyne TA refresh is allowance-limited (AF-20261003-02)`,
      };
      return { status: 'pass', detail: `${stale}/${total} (${pct}%) composite rows are 30+ days old${names}` };
    },
  },
  {
    // AF-20261008-09. Nothing reported whether the signal lifecycle was WORKING. The only
    // unified_signals monitoring was `unified-signals-freshness`, a table-freshness check -- it
    // sees that rows are being WRITTEN and is structurally blind to whether they are ever CLOSED
    // (bugs-monitoring.md: "a table-freshness check cannot see whether the FEATURE that table
    // exists to produce ever landed"). Before signal_lifecycle.py existed, 90,755 technical
    // signals sat ACTIVE back to June and were shown as live to every reader for months with
    // every check green.
    //
    // The window is each source's own horizon in TRADING SESSIONS (signal_lifecycle.py's
    // HORIZON_SESSIONS: screener 0 = same session, technical_scan 5, everything else 15), and the
    // cutoff is the h-th most recent session -- never `today - h days`, which on any long weekend
    // names a date with no session (bugs-data-layer.md's short-calendar-cutoff class, and the same
    // shape expire_stale_recommendations already uses).
    //
    // Calibrated live 2026-10-08: reads 0 overdue (the closer is working). Negative-controlled by
    // running the identical query at horizons 2/3 instead of 5/15, which returns 12,129 -- so a
    // zero here is the closer working, not the query matching nothing.
    id: 'unified-signals-expiry-overdue',
    label: 'unified_signals ACTIVE past their own validity window (the closer is running)',
    category: 'signals',
    critical: true,
    sql: `WITH all_sess AS (
            SELECT DISTINCT date FROM stock_ohlcv
            WHERE date >= (now() AT TIME ZONE 'Asia/Kolkata')::date - 200),
          sess AS (SELECT date, row_number() OVER (ORDER BY date DESC) AS rn FROM all_sess),
          -- the same sessions WITHOUT today's (IST): the day's bar is persisted ~16:00 IST, before
          -- the closer's 16:55 slot, which advances the cutoff by one session and made
          -- this check fail every weekday until the closer had run (AF-20261008-46)
          sess_pre AS (
            SELECT date, row_number() OVER (ORDER BY date DESC) AS rn
            FROM all_sess WHERE date < (now() AT TIME ZONE 'Asia/Kolkata')::date),
          cut AS (
            SELECT 0 AS horizon, (SELECT max(date) FROM sess) AS cutoff, (SELECT max(date) FROM sess_pre) AS cutoff_pre
            UNION ALL SELECT 5,  (SELECT date FROM sess WHERE rn = 5),  (SELECT date FROM sess_pre WHERE rn = 5)
            UNION ALL SELECT 15, (SELECT date FROM sess WHERE rn = 15), (SELECT date FROM sess_pre WHERE rn = 15))
          SELECT
            COUNT(*) FILTER (WHERE (u.signal_date AT TIME ZONE 'Asia/Kolkata')::date < c.cutoff)     AS overdue,
            COUNT(*) FILTER (WHERE (u.signal_date AT TIME ZONE 'Asia/Kolkata')::date < c.cutoff_pre) AS overdue_pre_close,
            COUNT(*) AS active
          FROM unified_signals u
          JOIN cut c ON c.horizon = CASE u.signal_source
                                      WHEN 'screener' THEN 0
                                      WHEN 'technical_scan' THEN 5 ELSE 15 END
          WHERE u.status = 'ACTIVE'`,
    evaluate: (row, now) => {
      // Until 17:30 IST (the closer's 16:55 slot + about 30 minutes) today's session is not counted: the
      // closer has not yet had its slot for it. After that the full count applies, so a closer that
      // never ran is still caught. A row already overdue against yesterday's cutoff fails at any hour.
      const at = now instanceof Date ? now : new Date();
      const istMinutes = (at.getUTCHours() * 60 + at.getUTCMinutes() + 330) % 1440;
      const n = Number(istMinutes < 17 * 60 + 30 ? row?.overdue_pre_close : row?.overdue) || 0;
      // A floor, not any-row: a handful can legitimately sit between the window closing and the
      // next signal-lifecycle run. Sized well under the 12,129 the negative control produced.
      if (n > 500) return {
        status: 'fail',
        detail: `${n} ACTIVE unified_signals are past their own validity window — signal_lifecycle.py ` +
                `is not closing them, so expired signals are being shown as live ` +
                `(python src/server/signal_lifecycle.py --dry-run to see what it would close)`,
      };
      if (n > 0) return {
        status: 'warn',
        detail: `${n} ACTIVE unified_signals are past their validity window (a run is probably pending)`,
      };
      return { status: 'pass', detail: `no ACTIVE signal is past its own validity window (${Number(row?.active) || 0} ACTIVE inspected)` };
    },
  },
  {
    // AF-20261008-08. A terminal status with no exit price is an un-auditable verdict: the win
    // percentage it feeds cannot be computed from the price the signal actually exited at.
    // signal_lifecycle.py stamps status/closed_at/exit_price/exit_reason together; the scheduled
    // `stuck-signal-resolver` wrote only `status` until 2026-10-08, which is why 44,909 of 58,393
    // terminal rows from the trailing 45 days carry no exit at all (43,236 of them `technical`,
    // against 3 for `technical_scan`).
    //
    // Scoped to rows whose signal_date is INSIDE the trailing window so the historical
    // manual-backfill population (which predates every closer and cannot be re-derived without
    // re-grading history) does not pin this at fail forever -- that backlog is tracked as its own
    // ledger row, not as a permanently-red check. INVALIDATED_CONFLICT is excluded on purpose: it
    // is a same-day cancellation by trendlyneScreener.ts, not an exit, so it has no price by
    // design.
    id: 'unified-signals-exit-evidence',
    label: 'unified_signals closed in the last 45 days record the price they exited at',
    category: 'outcomes',
    critical: false,
    sql: `SELECT COUNT(*) AS terminal,
                 COUNT(*) FILTER (WHERE exit_price IS NULL OR exit_reason IS NULL
                                     OR closed_at IS NULL) AS unevidenced
          FROM unified_signals
          WHERE status IN ('COMPLETED', 'FAILED', 'EXPIRED')
            AND signal_date >= NOW() - INTERVAL '45 days'`,
    evaluate: (row) => {
      const terminal = Number(row?.terminal) || 0;
      const bad = Number(row?.unevidenced) || 0;
      if (terminal === 0) return { status: 'pass', detail: 'no signals closed in the last 45 days' };
      const share = bad / terminal;
      const pct = (share * 100).toFixed(1);
      // A SHARE against a floor sized to the real defect's magnitude, not a bare count
      // (bugs-data-layer.md: "a check that fires on a bare count > 0 will fail on correct data").
      // The defect this guards measured 76.9%; the legacy backlog ages out of the window.
      if (share >= 0.20) return {
        status: 'warn',
        detail: `${bad}/${terminal} (${pct}%) signals closed in the last 45 days have no exit price, ` +
                `date or reason — a win rate over them cannot use the price they exited at ` +
                `(check every unified_signals status writer stamps all four columns)`,
      };
      return { status: 'pass', detail: `${bad}/${terminal} (${pct}%) recent closes lack exit evidence` };
    },
  },
  {
    id: 'graded-exits-inside-day-range',
    label: 'Graded signals: exit price inside the exchange\'s range of that day (last 14 days)',
    category: 'outcomes',
    critical: false,
    // AF-20261211-07: 33 stop exits, down to -89%, sat for months on 15m bars that were later thrown out. The newest
    // three days are left out: the nightly re-grade settles them once the exchange file has checked their bars.
    sql: `WITH g AS (SELECT symbol, exit_price AS p, horizon_days AS h,
                       COALESCE((exit_time::timestamptz AT TIME ZONE 'Asia/Kolkata')::date, check_date::date) AS d
                     FROM unified_signal_outcomes
                     WHERE return_pct IS NOT NULL AND exit_price > 0
                       AND check_date::date BETWEEN (NOW() AT TIME ZONE 'Asia/Kolkata')::date - 14
                                                AND (NOW() AT TIME ZONE 'Asia/Kolkata')::date - 4),
               n AS (SELECT symbol, date, MIN(low) AS lo, MAX(high) AS hi FROM nse_universe_history
                     WHERE date >= (NOW() AT TIME ZONE 'Asia/Kolkata')::date - 40 AND low > 0 GROUP BY 1, 2),
               r AS (SELECT g.*, p < lo - GREATEST(lo * 0.01, 0.011) OR p > hi + GREATEST(hi * 0.01, 0.011) AS bad
                     FROM g JOIN n ON n.symbol = g.symbol AND n.date = g.d
                     WHERE NOT EXISTS (SELECT 1 FROM ohlcv_adjustment_factors f WHERE f.symbol = g.symbol AND f.ex_date::date > g.d))
          SELECT COUNT(*) AS n, COUNT(*) FILTER (WHERE bad) AS bad,
                 (SELECT string_agg(x, ', ') FROM (SELECT DISTINCT symbol || ' ' || d AS x FROM r WHERE bad ORDER BY 1 LIMIT 8) q) AS names
          FROM r`,
    evaluate: (row) => {
      const n = Number(row?.n) || 0;
      const bad = Number(row?.bad) || 0;
      if (n === 0) return { status: 'warn', detail: 'No graded exit to compare with the exchange in the last 14 days' };
      return bad > 0
        ? { status: 'fail', detail: `${bad} of ${n} graded exits lie outside the exchange's range of that day: ${row?.names}` }
        : { status: 'pass', detail: `${n} graded exits, all inside the exchange's range of that day` };
    },
  },
  {
    id: 'synthetic-neutral-outcomes',
    label: 'unified_signal_outcomes rows fabricated as 0% NEUTRAL with no exit price (priceable symbols, last 7 days)',
    category: 'scoring',
    critical: false,
    reusePassForMs: HEAVY_PASS_REUSE_MS,
    // AF-20261005-03: the resolver stopped fabricating these on 2026-10-03, but `ml-api` had imported the
    // OLD outcome_resolver at startup and kept writing them (7,847 rows on 10-04, 768 on 10-05) until it was
    // restarted -- a real outcome has an exit price, SUSPECT_DATA has a NULL return. ~14 unrepairable
    // rows (no canonical bar) always remain, hence a threshold rather than any-row.
    sql: `WITH checked_outcomes AS (
            SELECT x.*
            FROM unified_signal_outcomes x
            WHERE x.computed_at > NOW() - INTERVAL '7 days'
              AND EXISTS (SELECT 1 FROM stock_ohlcv o WHERE o.symbol = x.symbol
                          AND o.date > CAST(x.signal_date AS date) AND COALESCE(o.is_suspect, 0) = 0)
          )
          SELECT COUNT(*) FILTER (WHERE outcome = 'NEUTRAL' AND return_pct = 0
                                  AND exit_price IS NULL AND exit_reason IS NULL) AS synthetic,
                 COUNT(*) AS checked,
                 MAX(computed_at) AS latest_computed_at
          FROM checked_outcomes`,
    evaluate: (row) => {
      const n = Number(row?.synthetic) || 0;
      const checked = Number(row?.checked);
      const population = Number.isFinite(checked) ? String(checked) : '?';
      const latest = row?.latest_computed_at ? `; latest write ${row.latest_computed_at}` : '';
      if (n > 100) return {
        status: 'warn',
        detail: `${n}/${population} priceable outcomes were written as fabricated 0% NEUTRAL in the last 7 days${latest} — a long-running ` +
                `service is probably still running a pre-fix outcome_resolver (restart ml-api), then ` +
                `python data_integrity_repair.py --zero-neutral-outcomes`,
      };
      return { status: 'pass', detail: `${n}/${population} synthetic NEUTRAL outcomes in the last 7 days${latest} (unrepairable residue only)` };
    },
  },
  {
    id: 'nse-stocks-mcsymbol-unique',
    label: 'nse_stocks: a MoneyControl code carried by more than one active stock',
    category: 'reference',
    critical: false,
    // AF-20261118-06: 52 codes were shared (MEDICO carried CHENNPETRO's MR), so every MC fetcher booked
    // one company's dividends, splits, shockers and chart patterns under both. A code names one company on
    // MoneyControl's side; the owner is the row whose ISIN matches pricefeed/nse/equitycash/{code}.
    sql: `SELECT COUNT(*) AS shared, COALESCE(string_agg(code, ', ' ORDER BY code), '') AS codes
          FROM (SELECT upper(trim(mcsymbol)) AS code FROM nse_stocks
                WHERE status = 'ACTIVE' AND trim(COALESCE(mcsymbol, '')) <> ''
                GROUP BY 1 HAVING COUNT(DISTINCT symbol) > 1) s`,
    evaluate: (row) => {
      const n = Number(row?.shared) || 0;
      if (n > 0) return {
        status: 'fail',
        detail: `${n} MoneyControl code(s) shared by several active stocks (${String(row?.codes).slice(0, 200)}); `
          + `MC fetchers drop them, and a writer that resolves them books one company's data under another. `
          + `Ask priceapi.moneycontrol.com/pricefeed/nse/equitycash/{code} for the owner's ISIN and clear the others`,
      };
      return { status: 'pass', detail: '0 MoneyControl codes shared by more than one active stock' };
    },
  },
  {
    id: 'nse-stocks-cocode-unique',
    label: 'nse_stocks: a CMOTS company code carried by more than one active stock',
    category: 'reference',
    critical: false,
    // cocode (the vendor's company code, not derivable from the ticker) is filled by `cmots_quarterly_fetcher.py
    // --sync-cocodes` by ISIN and refuses a code two of our stocks would share. A shared code books one company's
    // quarterly statements under another, the same class as the MoneyControl code above (AF-20261118-06).
    sql: `SELECT COUNT(*) AS shared, COALESCE(string_agg(cocode::text, ', ' ORDER BY cocode), '') AS codes
          FROM (SELECT cocode FROM nse_stocks WHERE status = 'ACTIVE' AND cocode IS NOT NULL
                GROUP BY 1 HAVING COUNT(DISTINCT symbol) > 1) s`,
    evaluate: (row) => {
      const n = Number(row?.shared) || 0;
      if (n > 0) return {
        status: 'fail',
        detail: `${n} CMOTS code(s) shared by several active stocks (${String(row?.codes).slice(0, 200)}); `
          + `cmots_quarterly_fetcher.py would file one company's statements under both. Resolve by ISIN on `
          + `equitypanditfinancial.cmots.com/api/CompBackground/{cocode} and clear the wrong row`,
      };
      return { status: 'pass', detail: '0 CMOTS codes shared by more than one active stock' };
    },
  },
  {
    id: 'cmots-quarterly-vs-nse-filings',
    label: 'cmots_quarterly_results: agreement with the NSE filing on the quarters both hold',
    category: 'fundamentals',
    critical: false,
    // Measured 2026-12-22 on 199 consolidated pairs (46 names): revenue and profit within 1% on 88%, owners' profit
    // 82%. The misses are definition differences (NSE `pat` vs the vendor's Reported PAT, revenue lines) and NSE
    // originals later amended, not a fault, so this reads a SHARE against floors sized under the measured level:
    // a fetcher that parsed the wrong line (the Trendlyne SR_Q/REV4Q_Q class) falls far below 70%.
    sql: `SELECT COUNT(*) AS pairs,
                 COUNT(*) FILTER (WHERE abs(c.revenue - n.revenue) <= GREATEST(0.011, 0.01 * abs(n.revenue))) AS rev_ok,
                 COUNT(*) FILTER (WHERE abs(c.reported_pat - n.pat) <= GREATEST(0.011, 0.01 * abs(n.pat))) AS pat_ok
          FROM cmots_quarterly_results c
          JOIN nse_filing_financials n ON n.symbol = c.symbol AND n.period_end = c.period_end
               AND n.consolidated = (c.basis = 'C') AND n.is_original IS NOT FALSE
          WHERE c.period_end >= CURRENT_DATE - INTERVAL '2 years'`,
    evaluate: (row) => {
      const pairs = Number(row?.pairs) || 0;
      if (pairs < 50) return { status: 'pass', detail: `${pairs} overlapping quarters, too few to judge yet (needs 50)` };
      const rev = (Number(row?.rev_ok) || 0) / pairs;
      const pat = (Number(row?.pat_ok) || 0) / pairs;
      const detail = `${pairs} quarters held by both: revenue within 1% on ${(rev * 100).toFixed(0)}%, profit on ${(pat * 100).toFixed(0)}% (measured 88%/88% on 2026-12-22)`;
      if (Math.min(rev, pat) < 0.70) return { status: 'fail', detail: detail + '; the fetcher is probably reading the wrong line or basis' };
      if (Math.min(rev, pat) < 0.80) return { status: 'warn', detail };
      return { status: 'pass', detail };
    },
  },
  {
    id: 'screener-history-log-open-episodes-unique',
    label: 'screener_history_log: a (provider, screener, symbol) with more than one open episode',
    category: 'reference',
    critical: false,
    reusePassForMs: HEAVY_PASS_REUSE_MS,
    // AF-20261203-18: until 2026-11-20 another writer's unscoped exit closed screener_appearances the same
    // day while the log row stayed open, so MoneyControl logged a new open episode per symbol per day:
    // 401,625 open rows in 7,623 pairs. screener_features_fetcher reads CURRENT_DATE - entry_date of every
    // open row, so each ghost row inflated screener_streak_days. Repaired 2026-12-13 (24,237 open remain).
    // Ghosts are open rows of a stock that is no longer a member: 53 sat beside the 11 pairs of AF-20261224-62, unseen.
    sql: `SELECT COUNT(*) AS pairs, COALESCE(MAX(n), 0) AS worst,
                 COALESCE(string_agg(DISTINCT source, ', '), '') AS sources,
                 (SELECT COUNT(*) FROM screener_history_log h WHERE h.exit_date IS NULL AND NOT EXISTS (
                    SELECT 1 FROM screener_appearances a WHERE a.source = h.source AND a.screener_id = h.screener_id
                       AND a.symbol = h.symbol AND a.exited_date IS NULL)) AS ghosts
          FROM (SELECT source, screener_id, symbol, COUNT(*) AS n FROM screener_history_log
                WHERE exit_date IS NULL GROUP BY 1, 2, 3 HAVING COUNT(*) > 1) d`,
    evaluate: (row) => {
      const n = Number(row?.pairs) || 0;
      if (n > 0) return {
        status: 'fail',
        detail: `${n} (screener, symbol) pair(s) hold more than one open episode (worst ${Number(row?.worst) || 0}, `
          + `source: ${String(row?.sources)}); each extra open row inflates screener_streak_days. Close all but the newest `
          + `episode per pair after checking the writer's exit predicate (AF-20261203-18)`,
      };
      const ghosts = Number(row?.ghosts) || 0;
      if (ghosts > 0) return {
        status: 'fail',
        detail: `${ghosts} open episode(s) belong to stocks that already left the screener, so screener_streak_days keeps `
          + `growing. Close each at the exit date in screener_appearances (AF-20261224-62)`,
      };
      return { status: 'pass', detail: 'No (provider, screener, symbol) has more than one open episode, and none outlived its membership' };
    },
  },
  {
    id: 'nse-stocks-tlid-unique',
    label: 'nse_stocks: a Trendlyne id carried by more than one active stock',
    category: 'reference',
    critical: false,
    // AF-20261119-11: LTM (LTIMindtree), BI and UEL inherited Loyal Textile's, Britannia's and Unicommerce's
    // whole provider-id set because getStockMapping fell through to the MC code; every per-symbol Trendlyne
    // fetch resolving nse_stocks.tlid then wrote the other company's data under them.
    sql: `SELECT COUNT(*) AS shared, COALESCE(string_agg(tlid, ', ' ORDER BY tlid), '') AS ids
          FROM (SELECT trim(tlid) AS tlid FROM nse_stocks
                WHERE status = 'ACTIVE' AND trim(COALESCE(tlid, '')) <> ''
                GROUP BY 1 HAVING COUNT(DISTINCT symbol) > 1) s`,
    evaluate: (row) => {
      const n = Number(row?.shared) || 0;
      if (n > 0) return {
        status: 'fail',
        detail: `${n} Trendlyne id(s) shared by several active stocks (${String(row?.ids).slice(0, 200)}); `
          + `per-symbol Trendlyne fetchers write one company's data under another. The owner is the row whose `
          + `symbol Trendlyne's screener rows return as NSEcode for that stock_id; clear the others`,
      };
      return { status: 'pass', detail: '0 Trendlyne ids shared by more than one active stock' };
    },
  },
  {
    id: 'unified-recommendations-liquid-coverage',
    label: 'unified_recommendations coverage of the served core universe (nse_stocks.core_universe)',
    category: 'scoring',
    critical: true,
    // Coverage ran 0.3%-0.5% on seven dates in July 2026 while the table still held 800-2,300
    // rows -- it was ranking a universe almost disjoint from the tradeable one, and row count
    // alone (the existing freshness check) read healthy throughout. Post-fix it runs 59%-92%.
    // AF-20261220-01: only core_universe names are served, so they are the denominator.
    sql: `WITH liq AS (SELECT symbol FROM nse_stocks WHERE core_universe)
          SELECT (SELECT COUNT(*) FROM liq) AS liquid,
                 (SELECT COUNT(*) FROM liq
                  WHERE EXISTS (
                    SELECT 1 FROM unified_recommendations u
                    WHERE u.symbol = liq.symbol
                      AND u.computed_at = (SELECT MAX(computed_at) FROM unified_recommendations)
                  )) AS covered`,
    evaluate: (row) => {
      const liquid = Number(row?.liquid) || 0;
      const covered = Number(row?.covered) || 0;
      if (liquid === 0) return { status: 'warn', detail: 'nse_stocks.core_universe is empty: every ranked name is being served' };
      const pct = (100 * covered) / liquid;
      const d = `${covered}/${liquid} core names ranked (${pct.toFixed(1)}%)`;
      if (pct < 50) return { status: 'fail', detail: `${d} — the ranker's universe has diverged from the tradeable one` };
      if (pct < 90) return { status: 'warn', detail: d };
      return { status: 'pass', detail: d };
    },
  },
  {
    // AF-20261227-13: a hand-typed label list left 775 stocks with no correlation for months.
    id: 'sector-inputs-complete',
    label: 'every traded stock has a sector label and a sector correlation',
    category: 'macro',
    critical: false,
    sql: `WITH d AS (SELECT MAX(date) AS date FROM technical_signals WHERE sector_global_corr_21d IS NOT NULL)
          SELECT COUNT(*) AS total,
                 COUNT(*) FILTER (WHERE COALESCE(n.sector, '') IN ('', 'Unknown')) AS no_label,
                 COUNT(*) FILTER (WHERE t.sector_global_corr_21d IS NULL) AS no_corr,
                 STRING_AGG(DISTINCT COALESCE(n.sector, '(blank)'), ', ') FILTER (WHERE t.sector_global_corr_21d IS NULL) AS labels
          FROM technical_signals t JOIN d ON d.date = t.date JOIN nse_stocks n ON n.symbol = t.symbol`,
    evaluate: (row) => {
      const total = Number(row?.total) || 0;
      if (total === 0) return { status: 'warn', detail: 'no session has a sector correlation' };
      const noLabel = Number(row?.no_label) || 0;
      const noCorr = Number(row?.no_corr) || 0;
      const detail = `${noLabel} of ${total} stocks have no sector label, ${noCorr} have no sector correlation${noCorr ? ` (${row?.labels})` : ''}`;
      return { status: Math.max(noLabel, noCorr) / total > 0.02 ? 'warn' : 'pass', detail };
    },
  },
  {
    // AF-20261227-15: the nightly rebuild blanked its own first year. About 89% is normal: new listings lack 252 bars.
    id: 'feature-store-long-windows',
    label: 'feature_store 252-session returns in the oldest rebuilt months',
    category: 'ml',
    critical: false,
    sql: `SELECT COUNT(*) AS total, COUNT(ret_252d) AS filled FROM feature_store
          WHERE timeframe = 'D' AND date BETWEEN CURRENT_DATE - 490 AND CURRENT_DATE - 460`,
    evaluate: (row) => {
      const share = safeRatio(row?.filled, row?.total);
      return { status: share < 0.7 ? 'warn' : 'pass', detail: `${(100 * share).toFixed(0)}% of rows have a 252-session return` };
    },
  },
  {
    // AF-20261228-07, -08: MarketsMojo sent traded value as a price and weeks shifted by a day; Yahoo bars were saved before
    // the close. Neither was visible in one table alone. The two tables come from different vendors (Upstox against
    // MoneyControl and Yahoo), so a disagreement means one of them is wrong. All history is compared: old rows were wrong too.
    id: 'index-closes-two-sources-agree',
    label: 'Index closes agree between marketsmojo_index_history (Upstox) and stock_ohlcv (MoneyControl, Yahoo)',
    category: 'macro',
    critical: false,
    sql: `SELECT COUNT(*) AS compared, COUNT(*) FILTER (WHERE off) AS wrong,
                 STRING_AGG(symbol || ' ' || date, ', ' ORDER BY date DESC, symbol) FILTER (WHERE off) AS examples
          FROM (SELECT o.symbol, o.date, ABS(o.close / m.price - 1) > 0.001 AS off
                FROM marketsmojo_index_history m
                JOIN (VALUES ('NIFTY', 'NIFTY50'), ('BANKNIFTY', 'NIFTYBANK'), ('NIFTYIT', 'NIFTYIT'), ('NIFTYPHARMA', 'NIFTYPHARMA'),
                             ('NIFTYAUTO', 'NIFTYAUTO'), ('NIFTYFMCG', 'NIFTYFMCG'), ('NIFTYMETAL', 'NIFTYMETAL'), ('NIFTYREALTY', 'NIFTYREALTY'),
                             ('NIFTYENERGY', 'NIFTYENERGY'), ('NIFTYINFRAST', 'NIFTYINFRA'), ('SENSEX', 'SENSEX'), ('NIFTY100', 'NIFTY100'),
                             ('NIFTYMIDCAP', 'NIFTYMIDCAP100'), ('MIDCAP50', 'NIFTYMIDCAP50')) AS k(name, symbol) ON k.name = m.name
                JOIN stock_ohlcv o ON o.symbol = k.symbol AND o.date = m.date
                WHERE m.price > 0 AND o.close > 0 AND COALESCE(o.is_suspect, 0) = 0 AND o.date >= DATE '2021-01-01') x`,
    evaluate: (row) => {
      const compared = Number(row?.compared) || 0;
      const wrong = Number(row?.wrong) || 0;
      if (!compared) return { status: 'warn', detail: 'no index day is held by both tables, so nothing was compared' };
      return {
        status: wrong > 0 ? 'fail' : 'pass',
        detail: wrong > 0
          ? `${wrong} of ${compared} index closes differ by more than 0.1%: ${String(row?.examples ?? '').slice(0, 300)}. Compare with NSE's daily file, then run scripts/repair/repair_index_closes.py`
          : `${compared} index closes agree`,
      };
    },
  },
  {
    // AF-20261228-09: the stock twin of the check above. Coverage and split checks existed, but none compared the closes themselves.
    id: 'stock-closes-match-exchange',
    label: "stock_ohlcv closes equal NSE's official closes (last 30 days, splits allowed for)",
    category: 'ohlcv',
    critical: true,
    sql: `WITH u AS (
            SELECT DISTINCT ON (symbol, date) symbol, date, close FROM nse_universe_history
            WHERE date >= current_date - 30 AND date < (NOW() AT TIME ZONE 'Asia/Kolkata')::date
              AND close > 0 AND series IN ('EQ', 'BE', 'BZ', 'SM', 'ST')
            ORDER BY symbol, date, volume DESC NULLS LAST
          ), x AS (
            SELECT o.symbol, o.date, ABS(o.close / (u.close * COALESCE((
                     SELECT EXP(SUM(LN(f.factor))) FROM ohlcv_adjustment_factors f
                     WHERE f.symbol = o.symbol AND f.factor > 0 AND f.ex_date > o.date
                       AND f.ex_date < (NOW() AT TIME ZONE 'Asia/Kolkata')::date), 1)) - 1) > 0.001 AS off
            FROM stock_ohlcv o JOIN u ON u.symbol = o.symbol AND u.date = o.date
            WHERE o.date >= current_date - 30 AND o.close > 0 AND COALESCE(o.is_suspect, 0) = 0
              -- a stock splitting today is re-scaled this evening, so it is judged from tomorrow
              AND NOT EXISTS (SELECT 1 FROM ohlcv_adjustment_factors t WHERE t.symbol = o.symbol
                              AND t.ex_date = (NOW() AT TIME ZONE 'Asia/Kolkata')::date)
          )
          SELECT COUNT(*) AS compared, COUNT(*) FILTER (WHERE off) AS wrong,
                 STRING_AGG(symbol || ' ' || date, ', ' ORDER BY date DESC, symbol) FILTER (WHERE off) AS examples FROM x`,
    evaluate: (row) => {
      const compared = Number(row?.compared) || 0;
      const wrong = Number(row?.wrong) || 0;
      if (!compared) return { status: 'warn', detail: 'no stock day is held by both tables, so nothing was compared' };
      return {
        status: wrong > 0 ? 'fail' : 'pass',
        detail: wrong > 0
          ? `${wrong} of ${compared} stock closes differ from NSE by more than 0.1%: ${String(row?.examples ?? '').slice(0, 300)}. ` +
            `Whole history off: a split or demerger factor is missing. One day off: run reconcile_stock_ohlcv_from_bhavcopy.py --date <day>`
          : `${compared} stock closes equal NSE's`,
      };
    },
  },
  {
    // The check above looks back 30 days, so 28,750 closes in 83 stocks sat on a wrong scale since 2021 and surfaced one name at a
    // time (AF-20261228-22). One percent, not a tenth: smaller old differences are part-day prints, not a scale.
    // NSE files a day under the symbol of that day, so a renamed stock is followed back through nse_symbol_isin (AF-20261229-08).
    id: 'stock-closes-match-exchange-history',
    label: "stock_ohlcv closes are on NSE's scale since 2021 (splits, bonuses, rights and changes of symbol allowed for)",
    category: 'ohlcv',
    critical: false,
    reusePassForMs: 24 * 3_600_000,          // 20 s, 2.9M rows
    reuseWarning: true,
    sql: `WITH RECURSIVE f AS (
            SELECT symbol, ex_date, factor FROM ohlcv_adjustment_factors
            WHERE factor > 0 AND ex_date <= (NOW() AT TIME ZONE 'Asia/Kolkata')::date
          ), k AS (
            SELECT symbol, COALESCE(LAG(ex_date) OVER (PARTITION BY symbol ORDER BY ex_date), DATE '1900-01-01') AS lo, ex_date AS hi,
                   EXP(SUM(LN(factor)) OVER (PARTITION BY symbol ORDER BY ex_date DESC)) AS k
            FROM f
          ), pair AS (
            SELECT DISTINCT n.symbol, o.symbol AS old, o.last_seen AS upto
            FROM nse_symbol_isin o JOIN nse_symbol_isin n ON n.isin = o.isin AND n.symbol <> o.symbol AND n.last_seen > o.last_seen
            UNION SELECT symbol, old, upto::date FROM (VALUES ${RELISTED.map(([symbol, old, upto]) => `('${symbol}', '${old}', '${upto}')`).join(', ')}) v(symbol, old, upto)
          ), chain AS (
            SELECT symbol, old, upto, 1 AS hop FROM pair
            UNION SELECT c.symbol, p.old, p.upto, c.hop + 1 FROM chain c JOIN pair p ON p.symbol = c.old AND p.upto < c.upto WHERE c.hop < 4
          ), first_own AS (
            SELECT symbol, MIN(date) AS d0 FROM nse_universe_history WHERE date >= DATE '2021-01-01' GROUP BY symbol
          ), names AS MATERIALIZED (          -- which NSE symbol holds a stock's row, and until when
            SELECT symbol, symbol AS nse, DATE '9999-12-31' AS upto FROM first_own
            UNION ALL
            SELECT c.symbol, c.old, LEAST(MAX(c.upto), MIN(w.d0) - 1) FROM chain c JOIN first_own w ON w.symbol = c.symbol
            WHERE c.old <> c.symbol GROUP BY c.symbol, c.old
          ), x AS (
            SELECT o.symbol, n.nse <> o.symbol AS renamed, ABS(o.close / (u.close * COALESCE(k.k, 1)) - 1) > GREATEST(0.01, 0.011 / o.close)
                   -- a stock traded in two series on one day is right when it matches either; looked up for the few misses only
                   AND NOT EXISTS (SELECT 1 FROM nse_universe_history v WHERE v.symbol = u.symbol AND v.date = o.date AND v.series <> u.series
                                   AND v.close > 0 AND ABS(o.close / (v.close * COALESCE(k.k, 1)) - 1) <= GREATEST(0.01, 0.011 / o.close)) AS off
            FROM nse_universe_history u
            JOIN names n ON n.nse = u.symbol AND u.date <= n.upto
            JOIN stock_ohlcv o ON o.symbol = n.symbol AND o.date = u.date
            LEFT JOIN k ON k.symbol = o.symbol AND o.date >= k.lo AND o.date < k.hi
            WHERE u.date >= DATE '2021-01-01' AND u.close > 0 AND u.series IN ('EQ', 'BE', 'BZ', 'SM', 'ST')
              AND o.date >= DATE '2021-01-01' AND o.date < (NOW() AT TIME ZONE 'Asia/Kolkata')::date
              AND o.close > 0 AND COALESCE(o.is_suspect, 0) = 0
              AND NOT EXISTS (SELECT 1 FROM f t WHERE t.symbol = o.symbol AND t.ex_date = (NOW() AT TIME ZONE 'Asia/Kolkata')::date)
          ), s AS (
            SELECT symbol, COUNT(*) AS n, COUNT(*) FILTER (WHERE off) AS wrong, COUNT(*) FILTER (WHERE renamed) AS renamed FROM x GROUP BY symbol
          ), blind AS (          -- traded before NSE's first row under this symbol, and nothing says what it was called
            SELECT w.symbol FROM first_own w
            WHERE NOT EXISTS (SELECT 1 FROM names n WHERE n.symbol = w.symbol AND n.nse <> w.symbol)
              AND (SELECT COUNT(*) FROM (SELECT 1 FROM stock_ohlcv o WHERE o.symbol = w.symbol AND o.date >= DATE '2021-01-01' AND o.date < w.d0
                                         AND o.close > 0 AND o.volume > 0 LIMIT 20) t) = 20
          )
          SELECT SUM(n) AS compared, SUM(wrong) AS wrong, COUNT(*) FILTER (WHERE wrong > 0) AS stocks, SUM(renamed) AS renamed,
                 STRING_AGG(symbol || ' ' || wrong, ', ' ORDER BY wrong DESC, symbol) FILTER (WHERE wrong > 0) AS examples,
                 (SELECT STRING_AGG(symbol, ', ' ORDER BY symbol) FROM blind) AS blind FROM s`,
    evaluate: (row) => {
      const compared = Number(row?.compared) || 0;
      const wrong = Number(row?.wrong) || 0;
      if (!compared) return { status: 'warn', detail: 'no stock day is held by both tables, so nothing was compared' };
      const blind = String(row?.blind ?? '').split(', ').filter(Boolean);
      const unknown = blind.filter(s => !NOT_COMPARABLE.includes(s));
      const parts = [wrong > 0
        ? `${wrong} of ${compared} closes in ${Number(row?.stocks) || 0} stocks are over 1% off NSE's scale: ${String(row?.examples ?? '').slice(0, 300)}. ` +
          `First find the action behind it: either the bars or the factor can be wrong. Bars: repair_single_bars.py --official-bars <list> --adjusted`
        : `${compared} closes since 2021 are on NSE's scale (${Number(row?.renamed) || 0} from before a change of symbol)`];
      if (unknown.length) parts.push(`older bars of ${unknown.slice(0, 10).join(', ')} have no NSE row to be compared with: find the earlier symbol and add it to RELISTED`);
      else if (blind.length) parts.push(`${blind.length} known stocks are not compared before their relisting`);
      return { status: wrong > 0 || unknown.length ? 'warn' : 'pass', detail: parts.join('; ') };
    },
  },
  {
    // AF-20261228-07: 41,747,742 stood as a Nifty Smallcap close and LargeCap repeated one price for ten months.
    id: 'index-closes-are-prices',
    label: 'marketsmojo_index_history holds no jump over 25% that reverses and no price frozen for 5 sessions',
    category: 'macro',
    critical: false,
    sql: `SELECT COUNT(*) FILTER (WHERE spike) AS spikes, COUNT(*) FILTER (WHERE frozen) AS frozen,
                 STRING_AGG(name || ' ' || date, ', ' ORDER BY date DESC, name) FILTER (WHERE spike OR frozen) AS examples
          FROM (SELECT name, date, ABS(price / prev - 1) > 0.25 AND ABS(next / prev - 1) < 0.15 AS spike,
                       price = prev AND price = next AND price = prev2 AND price = next2 AS frozen
                FROM (SELECT name, date, price, LAG(price) OVER w AS prev, LAG(price, 2) OVER w AS prev2,
                             LEAD(price) OVER w AS next, LEAD(price, 2) OVER w AS next2
                      FROM marketsmojo_index_history WHERE price > 0
                      WINDOW w AS (PARTITION BY index_id ORDER BY date)) a) b`,
    evaluate: (row) => {
      const spikes = Number(row?.spikes) || 0;
      const frozen = Number(row?.frozen) || 0;
      return {
        status: spikes + frozen > 0 ? 'fail' : 'pass',
        detail: spikes + frozen > 0
          ? `${spikes} values that are not prices, ${frozen} days inside a frozen series: ${String(row?.examples ?? '').slice(0, 300)}`
          : 'no spike and no frozen series',
      };
    },
  },
  {
    // AF-20261227-16: each fetch blanked the returns of its own first rows.
    id: 'macro-returns-not-blank',
    label: 'macro_asset_prices returns are stored wherever the close is',
    category: 'macro',
    critical: false,
    sql: `SELECT COUNT(*) FILTER (WHERE ret_1d IS NULL OR ret_5d IS NULL) AS blank, COUNT(*) AS total
          FROM macro_asset_prices
          WHERE symbol IN ('US10Y', 'DXY', 'CRUDE', 'GOLD', 'SP500') AND close IS NOT NULL AND date >= CURRENT_DATE - 120`,
    evaluate: (row) => {
      const blank = Number(row?.blank) || 0;
      return { status: blank > 0 ? 'warn' : 'pass', detail: `${blank} of ${Number(row?.total) || 0} global rows have a close but no return` };
    },
  },
  {
    id: 'stock-delivery-trades-not-duplicated',
    label: 'stock_delivery_data.trades is a trade count, not a copy of delivery_qty',
    category: 'ohlcv',   // bhavcopy-derived, same feed as the price bars
    critical: false,
    // deliveryFetcher.ts read NO_OF_TRADES positionally as cols[len-2]; sec_bhavdata_full ends
    // ... NO_OF_TRADES, DELIV_QTY, DELIV_PER, so it captured DELIV_QTY in 100% of 664,006 rows.
    // Fixed to header.indexOf('NO_OF_TRADES'); this catches the column silently drifting again.
    // Compared as a SHARE of populated rows, not a raw count: `trades = delivery_qty` is
    // legitimately true for a genuinely illiquid name, and firing on a bare count > 0 makes this
    // check cry wolf on real data. Live example 2026-08-11: ASTAR on 2026-08-10 traded 4 shares
    // in 4 trades with 100% delivery -- 4 = 4, correct on every column, and it alone flipped the
    // whole check to 'fail'. The defect this guards is not subtle (it was 100% of 664,006 rows,
    // because a positional read captured DELIV_QTY instead of NO_OF_TRADES), so a 5% floor
    // catches any real recurrence with enormous margin while ignoring arithmetic coincidence.
    sql: `SELECT COUNT(*) FILTER (WHERE trades = delivery_qty) AS dupes,
                 COUNT(*) AS populated
          FROM stock_delivery_data
          WHERE trades IS NOT NULL`,
    evaluate: (row) => {
      const dupes = Number(row?.dupes) || 0;
      const populated = Number(row?.populated) || 0;
      if (populated === 0) return { status: 'warn', detail: 'stock_delivery_data.trades is entirely NULL — the fetcher is not populating it' };
      const pct = (100 * dupes) / populated;
      if (pct >= 5) return {
        status: 'fail',
        detail: `${dupes}/${populated} rows (${pct.toFixed(1)}%) have trades = delivery_qty — the NSE column index has drifted again; ` +
                `then: python data_integrity_repair.py --delivery-trades`,
      };
      const tail = dupes > 0 ? ` (${dupes}/${populated} coincidental matches on illiquid names, below the 5% drift floor)` : '';
      return { status: 'pass', detail: `trades is distinct from delivery_qty${tail}` };
    },
  },
  {
    id: 'quant-scores-freshness-coverage',
    label: 'quant_scores freshness & coverage',
    category: 'scoring',
    critical: true,
    sql: `SELECT COUNT(*) AS total, MAX(last_computed) AS last_computed,
                 COUNT(*) FILTER (WHERE last_computed IS DISTINCT FROM (SELECT MAX(last_computed) FROM quant_scores)) AS old_rows
          FROM quant_scores`,
    evaluate: (row, now) => {
      const total = Number(row?.total) || 0;
      const stale = daysStale(row?.last_computed, now);
      if (total < 300) return { status: 'fail', detail: `quant_scores only has ${total} rows` };
      if (stale != null && stale > 4) return { status: 'warn', detail: `quant_scores last computed ${fmtDays(stale)} ago` };
      // One run stamps every row it writes with one timestamp and deletes the rest (AF-20261227-01).
      const old = Number(row?.old_rows) || 0;
      if (old > 0) return { status: 'warn', detail: `${old} of ${total} quant_scores rows were not written by the latest run` };
      return { status: 'pass', detail: `${total} rows, last computed ${fmtDays(stale)} ago` };
    },
  },

  // ── Fundamentals ───────────────────────────────────────────────────────
  {
    id: 'stock-fundamentals-null-rate',
    label: 'stock_fundamentals core-field null rate',
    category: 'fundamentals',
    critical: false,
    sql: `SELECT COUNT(*) AS total,
                 COUNT(trailing_pe) AS has_pe,
                 COUNT(market_cap) AS has_mcap
          FROM stock_fundamentals`,
    evaluate: (row) => {
      const total = Number(row?.total) || 0;
      if (total === 0) return { status: 'fail', detail: 'stock_fundamentals is empty' };
      const mcapCoverage = safeRatio(row?.has_mcap, row?.total);
      if (mcapCoverage < 0.5) return { status: 'fail', detail: `market_cap populated for only ${(mcapCoverage * 100).toFixed(1)}% of ${total} rows` };
      if (mcapCoverage < 0.8) return { status: 'warn', detail: `market_cap populated for ${(mcapCoverage * 100).toFixed(1)}% of ${total} rows` };
      return { status: 'pass', detail: `${total} rows, market_cap coverage ${(mcapCoverage * 100).toFixed(1)}%` };
    },
  },
  {
    id: 'fundamentals-history-freshness',
    label: 'fundamentals_history point-in-time snapshot freshness',
    category: 'fundamentals',
    critical: false,
    sql: `SELECT MAX(as_of_date) AS last_snapshot, COUNT(DISTINCT symbol) AS symbols
          FROM fundamentals_history WHERE as_of_date >= current_date - 10`,
    evaluate: (row, now) => {
      const stale = daysStale(row?.last_snapshot, now);
      if (stale == null) return { status: 'warn', detail: 'No fundamentals_history snapshot in the last 10 days' };
      if (stale > 5) return { status: 'warn', detail: `Latest snapshot is ${fmtDays(stale)} old` };
      return { status: 'pass', detail: `${row?.symbols ?? 0} symbols snapshotted, latest ${fmtDays(stale)} old` };
    },
  },
  {
    id: 'fundamentals-history-vendor-field-decay',
    label: 'fundamentals_history per-field coverage (vendor field silently dropped)',
    category: 'fundamentals',
    critical: true,
    // AF-20260917-07. A freshness check cannot see a vendor QUIETLY DROPPING ONE FIELD while
    // still answering: fundamentals_history stayed fresh daily the whole time its
    // return_on_equity decayed 1,928/2,229 symbols (86%, 2026-07-02) -> 1,443 (65%, 08-03)
    // -> 476 (21%, 08-16) -> 151 (6.1%, 08-23 onward). Six weeks, no alert. Yahoo's
    // quoteSummary returns debtToEquity and returnOnEquity from the SAME financialData object
    // in the SAME response (fundamentalsSyncService.ts), so parsing and auth were provably
    // fine -- the field itself stopped coming back. ROE feeds institutional_quant_engine /
    // multi_factor_scorer / quantScoringWorker percentile ranks, so a collapsed column
    // silently re-bases every one of them.
    // Thresholds measured against live coverage on 2026-09-17, NOT chosen by convention -- a
    // check that fires on every field carries no information (ml-model-bugs.md). Today
    // debt_to_equity reads 85%, operating_margins 97% and piotroski_f_score 97% (all pass);
    // only return_on_equity at 6.1% trips the fail branch. It is meant to be red right now.
    sql: `SELECT COUNT(*) AS total,
                 COUNT(return_on_equity) AS has_roe,
                 COUNT(debt_to_equity) AS has_de,
                 COUNT(operating_margins) AS has_om,
                 COUNT(piotroski_f_score) AS has_pf
          FROM fundamentals_history
          WHERE as_of_date = (SELECT MAX(as_of_date) FROM fundamentals_history)`,
    evaluate: (row) => {
      const total = Number(row?.total) || 0;
      if (total === 0) return { status: 'fail', detail: 'fundamentals_history has no rows on its latest as_of_date' };
      const fields: Array<[string, number]> = [
        ['return_on_equity', safeRatio(row?.has_roe, row?.total)],
        ['debt_to_equity', safeRatio(row?.has_de, row?.total)],
        ['operating_margins', safeRatio(row?.has_om, row?.total)],
        ['piotroski_f_score', safeRatio(row?.has_pf, row?.total)],
      ];
      const pct = (v: number) => `${(v * 100).toFixed(1)}%`;
      const failed = fields.filter(([, c]) => c < 0.25);
      const warned = fields.filter(([, c]) => c >= 0.25 && c < 0.5);
      if (failed.length) {
        return { status: 'fail', detail: `vendor field(s) collapsed on the latest snapshot of ${total} rows: ${failed.map(([n, c]) => `${n} ${pct(c)}`).join(', ')}` };
      }
      if (warned.length) {
        return { status: 'warn', detail: `vendor field(s) degraded: ${warned.map(([n, c]) => `${n} ${pct(c)}`).join(', ')} of ${total} rows` };
      }
      return { status: 'pass', detail: `${total} rows; ${fields.map(([n, c]) => `${n} ${pct(c)}`).join(', ')}` };
    },
  },
  {
    id: 'analyst-estimates-freshness',
    label: 'analyst_estimates_history freshness',
    category: 'fundamentals',
    critical: false,
    sql: `SELECT MAX(as_of_date) AS last_snapshot, COUNT(DISTINCT symbol) AS symbols
          FROM analyst_estimates_history WHERE as_of_date >= current_date - 14`,
    evaluate: (row, now) => {
      const stale = daysStale(row?.last_snapshot, now);
      if (stale == null) return { status: 'warn', detail: 'No analyst_estimates_history snapshot in the last 14 days' };
      if (stale > 10) return { status: 'warn', detail: `Latest snapshot is ${fmtDays(stale)} old` };
      return { status: 'pass', detail: `${row?.symbols ?? 0} symbols, latest ${fmtDays(stale)} old` };
    },
  },

  // ── Options / F&O ──────────────────────────────────────────────────────
  {
    id: 'stock-options-oi-freshness-iv-coverage',
    label: 'stock_options_oi freshness & ATM-IV coverage',
    category: 'options',
    critical: true,
    sql: `SELECT COUNT(*) AS total, COUNT(atm_iv) AS has_iv, MAX(date) AS last_date
          FROM stock_options_oi WHERE date >= current_date - 5`,
    evaluate: (row, now) => {
      const stale = daysStale(row?.last_date, now);
      const total = Number(row?.total) || 0;
      if (stale == null || total === 0) return { status: 'fail', detail: 'stock_options_oi has no rows in the last 5 days' };
      const ivCoverage = safeRatio(row?.has_iv, row?.total);
      if (ivCoverage < 0.3) return { status: 'warn', detail: `atm_iv populated for only ${(ivCoverage * 100).toFixed(1)}% of ${total} recent rows` };
      return { status: 'pass', detail: `${total} rows, IV coverage ${(ivCoverage * 100).toFixed(1)}%, latest ${fmtDays(stale)} old` };
    },
  },
  {
    id: 'stock-options-oi-pcr-bounds',
    label: 'stock_options_oi PCR sanity bounds',
    category: 'options',
    critical: false,
    // The detail carries the population and observed range (2026-10-06): the bare 'No PCR outliers'
    // string was byte-identical every run, so dq-uninformative-checks classed this as a frozen input,
    // and a table with zero recent rows passed it ("0 bad of 0 checked").
    sql: `SELECT COUNT(*) FILTER (WHERE pcr IS NOT NULL AND (pcr < 0 OR pcr > 50)) AS bad,
                 COUNT(pcr) AS total, MIN(pcr) AS pcr_min, MAX(pcr) AS pcr_max
          FROM stock_options_oi WHERE date >= current_date - 5`,
    evaluate: (row) => {
      const bad = Number(row?.bad) || 0;
      const total = Number(row?.total) || 0;
      if (total === 0) return { status: 'warn', detail: 'No PCR values in stock_options_oi over the last 5 days - nothing was checked' };
      const range = `${Number(row?.pcr_min).toFixed(2)}..${Number(row?.pcr_max).toFixed(2)}`;
      if (bad > 0) return { status: 'warn', detail: `${bad} of ${total} rows have a PCR outside [0, 50] (observed ${range}, last 5d) — check for a divide-by-zero` };
      return { status: 'pass', detail: `0 of ${total} PCR values outside [0, 50] (observed ${range}, last 5d)` };
    },
  },

  // ── Flows / institutional ──────────────────────────────────────────────
  {
    id: 'fii-dii-flow-freshness',
    label: 'fii_dii_flow freshness',
    category: 'flows',
    critical: true,
    sql: `SELECT MAX(date) AS last_date FROM fii_dii_flow WHERE fii_net IS NOT NULL`,
    evaluate: (row, now) => {
      const stale = tradingDaysStale(row?.last_date, now);
      if (stale == null) return { status: 'fail', detail: 'No fii_dii_flow rows with a non-null fii_net' };
      if (stale > 5) return { status: 'fail', detail: `Latest FII/DII row is ${fmtDays(stale)} old` };
      if (stale > 3) return { status: 'warn', detail: `Latest FII/DII row is ${fmtDays(stale)} old` };
      return { status: 'pass', detail: `Latest FII/DII row ${fmtDays(stale)} old` };
    },
  },
  {
    id: 'insider-trades-recency',
    label: 'insider_trades recency',
    category: 'flows',
    critical: false,
    // insider_trades.date is NSE's raw display text ("22 May, 2026"), not sortable lexically --
    // MAX(date) returned "31 Oct, 2025" (an alphabetically-late month name) while the real
    // latest row was 2026-07-31, a 276-day false "stale" reading (found 2026-08-03). date_iso
    // is the parsed, ISO, actually-sortable column added for exactly this reason (see CLAUDE.md's
    // 2026-08-01 midnight-crossing/date_iso session) and has had 100% coverage since; use it.
    sql: `SELECT MAX(date_iso) AS last_date FROM insider_trades`,
    evaluate: (row, now) => {
      const stale = daysStale(row?.last_date, now);
      if (stale == null) return { status: 'warn', detail: 'insider_trades is empty' };
      if (stale > 14) return { status: 'warn', detail: `Latest insider trade is ${fmtDays(stale)} old (sparse by nature, so a soft warn)` };
      return { status: 'pass', detail: `Latest insider trade ${fmtDays(stale)} old` };
    },
  },
  {
    id: 'bulk-deals-recency',
    label: 'bulk/block deals recency',
    category: 'flows',
    critical: false,
    // `bulk_deals` was fed by a feature merged 2026-05-19 and reverted 2026-05-21 -- its last
    // real row IS 2026-05-19, so its "76 days stale" reading was correct, not a bug, but it was
    // monitoring a table nothing has written to in 2.5 months. `block_deals` (tickertape_deals_
    // fetcher.py, wired into ml-daily-ops since 2026-07-31, carries pctTransacted/% of float) is
    // the live replacement -- point the check at the table that's actually fed (found 2026-08-03).
    sql: `SELECT MAX(date) AS last_date FROM block_deals`,
    evaluate: (row, now) => {
      const stale = tradingDaysStale(row?.last_date, now);
      if (stale == null) return { status: 'warn', detail: 'block_deals is empty' };
      if (stale > 14) return { status: 'warn', detail: `Latest bulk/block deal is ${fmtDays(stale)} old (sparse by nature, so a soft warn)` };
      return { status: 'pass', detail: `Latest bulk/block deal ${fmtDays(stale)} old` };
    },
  },

  // ── Outcomes / feedback loop ────────────────────────────────────────────
  {
    id: 'signal-outcomes-resolution-rate',
    label: 'signal_outcomes pending-resolution rate (outcome-resolver liveness)',
    category: 'outcomes',
    critical: true,
    sql: `SELECT COUNT(*) AS total, COUNT(CASE WHEN outcome = 'PENDING' THEN 1 END) AS pending
          FROM signal_outcomes WHERE horizon_days = 15 AND signal_date::text <= date('now','-20 days')
            AND signal_source = 'technical'`,
    evaluate: (row) => {
      const total = Number(row?.total) || 0;
      if (total === 0) return { status: 'warn', detail: 'No 15d-horizon signals old enough to expect resolution yet' };
      const pendingRatio = safeRatio(row?.pending, row?.total);
      // These rows are already >20 calendar days past their signal_date with a 15-day
      // horizon — they should have resolved. A high PENDING rate here means the
      // outcome-resolver loop stopped writing, even if the job itself reports success.
      if (pendingRatio > 0.5) return { status: 'fail', detail: `${(pendingRatio * 100).toFixed(1)}% of ${total} resolvable signals are still PENDING` };
      if (pendingRatio > 0.2) return { status: 'warn', detail: `${(pendingRatio * 100).toFixed(1)}% of ${total} resolvable signals are still PENDING` };
      return { status: 'pass', detail: `${(pendingRatio * 100).toFixed(1)}% pending of ${total} resolvable signals` };
    },
  },
  {
    id: 'market-regimes-freshness',
    label: 'market_regimes (regime detector) freshness',
    category: 'outcomes',
    critical: true,
    sql: `SELECT MAX(date) AS last_date FROM market_regimes`,
    evaluate: (row, now) => {
      const stale = tradingDaysStale(row?.last_date, now);
      if (stale == null) return { status: 'fail', detail: 'market_regimes is empty' };
      if (stale > 4) return { status: 'fail', detail: `Latest regime row is ${fmtDays(stale)} old` };
      if (stale > 2) return { status: 'warn', detail: `Latest regime row is ${fmtDays(stale)} old` };
      return { status: 'pass', detail: `Latest regime row ${fmtDays(stale)} old` };
    },
  },
  {
    id: 'macro-series-freshness',
    label: 'macro_asset_prices per-series freshness (HMM inputs: close + ret_5d; RBI repo rate: close)',
    category: 'macro',
    critical: false,
    // Audit B-05 (2026-10-08): macro-asset-prices-freshness reads MAX(date) over the WHOLE table
    // (~8 writers), so it stayed green through a 22-day NULL ret_5d hole on US10Y/DXY/SP500
    // (08-06..09-04). Judge each series the regime HMM reads on its newest row carrying BOTH
    // close and ret_5d. INDIA_VIX is deliberately absent: its ret_5d is never written by design.
    // RBI_REPO_RATE (every Sharpe and Sortino) had no row at all until AF-20261227-06.
    sql: `SELECT json_agg(json_build_object('symbol', s.symbol, 'last_ok', (
              SELECT MAX(m.date)::text FROM macro_asset_prices m
              WHERE m.symbol = s.symbol AND m.date >= CURRENT_DATE - 60
                AND m.close IS NOT NULL AND (m.ret_5d IS NOT NULL OR s.symbol = 'RBI_REPO_RATE')))) AS series
          FROM (VALUES ('INDIAVIX'), ('US10Y'), ('DXY'), ('SP500'), ('RBI_REPO_RATE')) AS s(symbol)`,
    evaluate: (row, now) => {
      const raw = row?.series;
      const series: Array<{ symbol: string; last_ok: string | null }> =
        typeof raw === 'string' ? JSON.parse(raw) : (raw ?? []);
      const ages = series.map(s => ({ symbol: s.symbol, stale: tradingDaysStale(s.last_ok, now) }));
      const missing = ages.filter(a => a.stale == null).map(a => a.symbol);
      if (missing.length) return { status: 'fail', detail: `No usable row in 60d for: ${missing.join(', ')}` };
      const fmt = (xs: typeof ages) => xs.map(a => `${a.symbol} ${fmtDays(a.stale!)}`).join(', ');
      const failing = ages.filter(a => a.stale! > 10);
      if (failing.length) return { status: 'fail', detail: `Stale series: ${fmt(failing)}` };
      const warning = ages.filter(a => a.stale! > 3);
      if (warning.length) return { status: 'warn', detail: `Stale series (NULL ret_5d run or no rows): ${fmt(warning)}` };
      return { status: 'pass', detail: `All series fresh: ${fmt(ages)}` };
    },
  },
  {
    id: 'market-holidays-next-year',
    label: 'market_holidays covers the current and coming year',
    category: 'reference',
    critical: false,
    // AF-20261221-09: with no rows for a year, as_of.py counts every weekday in it as a session.
    sql: `SELECT COUNT(*) FILTER (WHERE date >= date_trunc('year', CURRENT_DATE)
                                    AND date < date_trunc('year', CURRENT_DATE) + interval '1 year') AS this_year,
                 COUNT(*) FILTER (WHERE date >= date_trunc('year', CURRENT_DATE) + interval '1 year') AS next_year,
                 EXTRACT(YEAR FROM CURRENT_DATE)::int AS year,
                 (EXTRACT(MONTH FROM CURRENT_DATE) = 12 AND EXTRACT(DAY FROM CURRENT_DATE) >= 15) AS next_year_due
          FROM market_holidays WHERE exchange = 'NSE'`,
    evaluate: (row) => {
      const year = Number(row?.year);
      const current = Number(row?.this_year) || 0;
      const next = Number(row?.next_year) || 0;
      if (current === 0) return { status: 'fail', detail: `No NSE holidays stored for ${year}: every weekday counts as a session. Run nse_holiday_fetcher.py` };
      if (row?.next_year_due && next === 0) {
        return { status: 'warn', detail: `No NSE holidays stored for ${year + 1} yet (${current} for ${year}). nse_holiday_fetcher.py loads them once NSE publishes the list` };
      }
      return { status: 'pass', detail: `${current} NSE holidays stored for ${year}, ${next} for ${year + 1}` };
    },
  },
  {
    id: 'market-breadth-trading-day',
    label: 'market_breadth rows dated to real NSE sessions',
    category: 'reference',
    critical: false,
    // Audit B-05/C-04 (2026-10-08): rows on 2026-10-02 (holiday) and 10-04 (Sunday), both
    // adv_decline_ratio 0.2219 carried forward, which the HMM ffills. mc_advance_decline_fetcher
    // now skips closed days; this catches a regression or another writer. 30-day window so a
    // repaired history ages out instead of warning forever.
    // The pass detail carries the judged row count and latest date: a fixed sentence was
    // byte-identical for 200+ runs and dq-uninformative-checks rightly called it frozen.
    sql: `WITH b AS (
            SELECT date, date <> ALL(?::date[])
                     AND (EXTRACT(ISODOW FROM date) IN (6, 7)
                          OR EXISTS (SELECT 1 FROM market_holidays h WHERE h.exchange = 'NSE' AND h.date = m.date)) AS closed
            FROM market_breadth m
            WHERE date >= CURRENT_DATE - 30)
          SELECT COUNT(*) FILTER (WHERE closed) AS bad,
                 string_agg(date::text, ', ' ORDER BY date) FILTER (WHERE closed) AS dates,
                 COUNT(*) AS total, MAX(date)::text AS latest
          FROM b`,
    params: [NSE_SPECIAL_SESSIONS],
    evaluate: (row) => {
      const bad = Number(row?.bad) || 0;
      if (bad > 0) return { status: 'warn', detail: `${bad} row(s) on non-trading days: ${row?.dates}` };
      return { status: 'pass', detail: `0 of ${Number(row?.total) || 0} market_breadth rows in 30d fall on weekends/holidays (latest ${row?.latest ?? 'none'})` };
    },
  },
  {
    // Found 2026-08-14 (job-runtime-audit): confluence_outcome_tracker.py had silently failed
    // its 5-min budget every scheduled run for 11 consecutive days (2026-08-03 through 08-14) --
    // its own .catch() in confluence.jobs.ts only console.warns, so BullMQ kept reporting
    // 'completed', and NOTHING watched either of this job's two write targets
    // (screener_reliability, confluence-sourced signal_outcomes), so nothing else could have
    // caught it either. screener_reliability is checked here since it's this job's own
    // exclusive output table (no other writer) -- a clean, unambiguous "is this job still
    // running" signal, unlike signal_outcomes which has multiple signal_source writers sharing
    // one table and would need a source-scoped WHERE the generic factory doesn't support.
    id: 'screener-reliability-freshness',
    label: 'screener_reliability (confluence_outcome_tracker.py liveness)',
    category: 'outcomes',
    critical: true,
    sql: `SELECT MAX(last_updated) AS last_date FROM screener_reliability`,
    evaluate: (row, now) => {
      const stale = tradingDaysStale(row?.last_date, now);
      if (stale == null) return { status: 'fail', detail: 'screener_reliability is empty' };
      if (stale > 4) return { status: 'fail', detail: `Latest screener_reliability row is ${fmtDays(stale)} old -- confluence_outcome_tracker.py may be failing silently` };
      if (stale > 2) return { status: 'warn', detail: `Latest screener_reliability row is ${fmtDays(stale)} old` };
      return { status: 'pass', detail: `Latest screener_reliability row ${fmtDays(stale)} old` };
    },
  },

  // ── Reference / surveillance data ──────────────────────────────────────
  {
    id: 'nse-stocks-universe-size',
    label: 'nse_stocks master list size',
    category: 'reference',
    critical: false,
    sql: `SELECT COUNT(*) AS total FROM nse_stocks WHERE status = 'ACTIVE'`,
    evaluate: (row) => {
      const total = Number(row?.total) || 0;
      if (total < 1000) return { status: 'warn', detail: `Only ${total} ACTIVE nse_stocks rows (expected 1000+)` };
      return { status: 'pass', detail: `${total} ACTIVE stocks in the master list` };
    },
  },
  {
    id: 'corporate-actions-recency',
    label: 'corporate_actions ingestion recency',
    category: 'reference',
    critical: false,
    sql: `SELECT MAX(ingested_at) AS last_ingested FROM corporate_actions`,
    evaluate: (row, now) => {
      const stale = daysStale(row?.last_ingested, now);
      if (stale == null) return { status: 'warn', detail: 'corporate_actions is empty' };
      if (stale > 14) return { status: 'warn', detail: `Last corporate_actions ingest was ${fmtDays(stale)} ago` };
      return { status: 'pass', detail: `Last ingested ${fmtDays(stale)} ago` };
    },
  },
  {
    id: 'credit-rating-events-recency',
    label: 'credit_rating_events fetch recency',
    category: 'reference',
    critical: false,
    sql: `SELECT MAX(fetched_at) AS last_fetched FROM credit_rating_events`,
    evaluate: (row, now) => {
      const stale = daysStale(row?.last_fetched, now);
      if (stale == null) return { status: 'warn', detail: 'credit_rating_events is empty' };
      if (stale > 14) return { status: 'warn', detail: `Last fetch was ${fmtDays(stale)} ago (sparse by nature, so a soft warn)` };
      return { status: 'pass', detail: `Last fetched ${fmtDays(stale)} ago` };
    },
  },

  // ── Macro ────────────────────────────────────────────────────────────
  {
    id: 'macro-indicators-freshness',
    label: 'macro_indicators freshness',
    category: 'macro',
    critical: false,
    sql: `SELECT MAX(date) AS last_date, COUNT(DISTINCT indicator_name) AS indicators
          FROM macro_indicators WHERE date >= current_date - 10`,
    evaluate: (row, now) => {
      const stale = daysStale(row?.last_date, now);
      if (stale == null) return { status: 'warn', detail: 'No macro_indicators rows in the last 10 days' };
      if (stale > 5) return { status: 'warn', detail: `Latest macro indicator is ${fmtDays(stale)} old` };
      return { status: 'pass', detail: `${row?.indicators ?? 0} indicators, latest ${fmtDays(stale)} old` };
    },
  },

  // ── ML state (hand-rolled — not a datasource, so not in TABLE_FRESHNESS_CHECKS) ─────────
  {
    // 2026-08-05: converts a "worth re-checking after any material regime shift, not just
    // trusting it's handled" review note into an actual automated check, rather than leaving
    // it as something a human has to remember to look at. ml_calibration.py's
    // edge_adjusted_probability() only shrinks a regime's win_probability toward neutral once
    // that regime's LIVE discrimination decays below AUC_TRUST_FLOOR (0.55) -- this surfaces
    // the moment that happens in the daily digest instead of relying on someone re-running
    // scripts/diff_edge_adjustment.py by hand.
    id: 'regime-edge-trust-floor',
    label: 'ML win-probability regime edge status',
    category: 'ml',
    critical: false,
    sql: `SELECT
            SUM(CASE WHEN ready = 1 AND auc < 0.55 THEN 1 ELSE 0 END) AS breached_count,
            SUM(CASE WHEN ready = 1 THEN 1 ELSE 0 END) AS ready_count,
            MIN(auc) FILTER (WHERE ready = 1 AND auc < 0.55) AS worst_breached_auc,
            MIN(auc) FILTER (WHERE ready = 1) AS min_ready_auc,
            MAX(auc) FILTER (WHERE ready = 1) AS max_ready_auc,
            MAX(auc) FILTER (WHERE regime = '__GLOBAL__') AS global_auc,
            MIN(calib_slope) FILTER (WHERE ready = 1) AS min_ready_slope,
            MAX(calib_slope) FILTER (WHERE ready = 1) AS max_ready_slope,
            MAX(calib_slope) FILTER (WHERE regime = '__GLOBAL__') AS global_slope,
            MAX(computed_at) AS latest_computed_at,
            (SELECT lower(value) = 'true' FROM app_settings WHERE key = 'edge_adjustment_enabled')
              AS adjustment_enabled
          FROM regime_edge_status`,
    evaluate: (row, now) => {
      const readyCount = Number(row?.ready_count ?? 0);
      const breachedCount = Number(row?.breached_count ?? 0);
      if (readyCount === 0) {
        return { status: 'pass', detail: 'No regime has accumulated enough history yet to evaluate live win-probability edge — expected while history builds.' };
      }
      // ml_calibration.py only runs weekdays (ml-daily-ops, '20 13 * * 1-5' = 18:50 IST) —
      // tradingDaysStale, not daysStale, or a Monday-afternoon check reads Friday's snapshot as
      // stale purely from the Sat/Sun gap before today's own run has had its scheduled slot.
      // Found live 2026-08-17: this was the raw-daysStale form, reading 3.1d on a Monday for a
      // Friday snapshot that hadn't missed anything — recurring-bugs.md's "Raw daysStale() on a
      // freshness check" class, in a hand-rolled 'ML state' check the factory doesn't cover.
      const stale = tradingDaysStale(row?.latest_computed_at, now);
      if (stale != null && stale > 3) {
        return { status: 'warn', detail: `regime_edge_status hasn't refreshed in ${fmtDays(stale)} trading day(s) — ml_calibration.py's nightly snapshot may not be running.` };
      }
      // AF-20260927-08: the branches BELOW can only see a breach. They cannot see the gate going
      // inert, and the 2026-09-24 reframing (from "is any regime below the floor?" to "is the
      // mitigation intact?") is exactly what opened that blind spot: with zero breaches this check
      // reported an unqualified pass, which ALSO describes a gate that shrinks nothing anywhere.
      //
      // That happened live. ml_calibration.py's per_regime_auc() switched to a horizon-STRATIFIED
      // AUC (a correct Simpson's-paradox fix — HIGH_VOL's pooled 0.4732 sat below every one of its
      // own strata), which shifted the whole statistic up: measured 2026-09-25, every regime reads
      // 0.57-0.62 where the pooled numbers spanned 0.47-0.62. AUC_TRUST_FLOOR (0.55) and its
      // reference points ("BEAR ~0.61 trust, BULL/SIDEWAYS ~0.50 no edge", per regime_edge_weight's
      // own docstring) were derived against the POOLED statistic and were never re-derived, so
      // clip((auc-0.5)/0.05, 0, 1) now returns exactly 1.0 for every regime AND for the __GLOBAL__
      // fallback — i.e. regime_edge_weight() is a constant function and edge_adjusted_probability()
      // is a pass-through platform-wide, while edge_adjustment_enabled=true advertises otherwise.
      //
      // This is recurring-bugs' "a monitor that fires on EVERY run carries no information" in its
      // inverted form (one that can never fire carries none either), and drift_detector.py's
      // recalibration entry is explicit that after moving a threshold you must confirm the detector
      // DISCRIMINATES rather than merely having stopped firing. Both degenerate directions are
      // caught here: all-1.0 (nothing is ever shrunk) and all-0.0 (everything is always neutralised).
      // Which field drives the weight changed on 2026-09-27: regime_edge_weight() now prefers the
      // measured calib_slope and only falls back to the AUC-vs-floor formula when the slope is
      // NULL. This check has to follow it -- monitoring the AUC path after the gate stopped using
      // it is the "a check's premise went stale underneath it" class, one level up.
      const nums = (vals: unknown[]) =>
        vals.filter((v) => v != null).map(Number).filter((v) => Number.isFinite(v));
      const clamp01 = (v: number) => Math.max(0, Math.min(1, v));
      const slopes = nums([row?.min_ready_slope, row?.max_ready_slope, row?.global_slope]);
      const usingSlope = slopes.length > 0;
      const edgeWeight = usingSlope
        ? clamp01
        : (auc: number) => clamp01((auc - 0.50) / (0.55 - 0.50));
      const gateAucs = usingSlope
        ? slopes
        : nums([row?.min_ready_auc, row?.max_ready_auc, row?.global_auc]);
      const weightsAll = gateAucs.map(edgeWeight);
      // Different slopes that are all <= 0 are a measured answer (no usable information anywhere), and a weight
      // of 0 is the gate working. One identical slope everywhere is still a stuck panel.
      const measuredNoEdge = usingSlope && Math.max(...slopes) <= 0 && Math.max(...slopes) - Math.min(...slopes) > 1e-6;
      const noEdgeNote = measuredNoEdge
        ? ` Every slope is zero or negative, so win_probability adds nothing to any score.` : '';
      if (gateAucs.length > 0) {
        const weights = weightsAll;
        const spread = Math.max(...weights) - Math.min(...weights);
        if (spread === 0 && !measuredNoEdge) {
          const w = weights[0];
          const range = `${Math.min(...gateAucs).toFixed(4)}..${Math.max(...gateAucs).toFixed(4)}`;
          return {
            status: 'warn',
            detail:
              `regime_edge_weight() carries NO information: every ready regime and the __GLOBAL__ ` +
              `fallback clip to the same weight ${w.toFixed(2)} ` +
              (usingSlope
                ? `(calib_slope range ${range} — the measured Brier-optimal shrinkage)`
                : `(AUC range ${range} against AUC_RANDOM 0.50 / AUC_TRUST_FLOOR 0.55)`) + `. ` +
              (w >= 1
                ? `win_probability is passed through UNSHRUNK in every regime, so edge_adjustment_enabled ` +
                  `is enabled but has no effect — the trust gate is a no-op.`
                : `win_probability is shrunk to neutral 0.5 in every regime, so the gate cannot ever ` +
                  `credit a regime that does have edge.`) +
              (usingSlope
                ? ` Every regime measuring the SAME optimal slope is implausible on real data — ` +
                  `suspect the panel behind per_regime_calibration_slope() (one regime dominating ` +
                  `it, or a stratum floor dropping everything) before adjusting any constant.`
                : ` This snapshot predates calib_slope, so the weight still comes from the ` +
                  `AUC-vs-floor formula, whose floor was calibrated against the older POOLED AUC. ` +
                  `Run ml_calibration.py to populate calib_slope, which removes the floor from the ` +
                  `weight path entirely.`) +
              ` AF-20260927-08.`,
          };
        }
      }
      // 2026-09-24: this used to WARN on any breach, on the reasoning that a regime below the
      // trust floor is news someone should read every morning. Live evidence says that reading is
      // wrong. The breach is not an unhandled defect — it is the mitigation's INPUT.
      // ml_calibration.py's regime_edge_weight() applies clip((auc-0.5)/(0.55-0.5), 0, 1) to
      // every breached regime (HIGH_VOL measured 0.473 over 34,486 samples / 32 days / 3
      // episodes, so its weight is pinned at 0.0 = fully shrunk to neutral 0.5), and
      // edge_adjusted_probability() consumes that weight on the live scoring path. Re-warning
      // every day about a state the system already neutralises trains the reader to skip the
      // line, which is how a real failure in this same file would go unnoticed.
      //
      // So the question changes from "is any regime below the floor?" (a MARKET outcome, and
      // the truthful place for it is the digest's own detail string) to "is the mechanism that
      // handles it intact?" (a PLATFORM fact, which is what a data-quality check is for).
      // A breach WITH the decay applied is correct, live behaviour -> pass. A breach WITHOUT it
      // is the genuine defect: an unmitigated no-edge regime scoring at full confidence -> fail.
      // HIGH_VOL is still named in the detail, so nothing is hidden -- it just no longer cries wolf.
      // Report the field that actually drives the weight. Stating "clears the 0.55 trust floor"
      // once calib_slope is live is true-but-irrelevant — the floor is no longer in the weight
      // path — and a digest line the reader cannot act on is how a real one gets skipped.
      const appliedRange = weightsAll.length
        ? `${Math.min(...weightsAll).toFixed(3)}..${Math.max(...weightsAll).toFixed(3)}`
        : 'n/a';
      if (breachedCount > 0) {
        const worst = row?.worst_breached_auc != null ? ` (worst AUC ${Number(row.worst_breached_auc).toFixed(3)})` : '';
        if (!row?.adjustment_enabled) {
          return {
            status: 'fail',
            detail: `${breachedCount} of ${readyCount} regime(s) sit below the 0.55 AUC trust floor${worst} ` +
                    `AND app_settings.edge_adjustment_enabled is not 'true' — their win_probability is being used ` +
                    `at FULL confidence with no decay toward neutral, whatever the measured weight says. This is ` +
                    `the unmitigated failure, not the expected one: a no-edge regime is actively scoring.`,
          };
        }
        return {
          status: 'pass',
          detail: `${breachedCount} of ${readyCount} regime(s) sit below the 0.55 AUC trust floor${worst}, ` +
                  `and edge_adjustment_enabled=true is shrinking each toward neutral 0.5 — ` +
                  (usingSlope
                    ? `weights come from the measured calib_slope, applying ${appliedRange}.`
                    : `regime_edge_weight = clip((auc-0.5)/0.05, 0, 1).`) +
                  ` Mitigation verified live; no action.` + noEdgeNote,
        };
      }
      return {
        status: 'pass',
        detail: usingSlope
          ? `All ${readyCount} ready regime(s) are being shrunk by their MEASURED calib_slope, ` +
            `applying weights ${appliedRange} (w<1 = win_probability is over-confident there). ` +
            `The 0.55 AUC floor is reported for continuity but is no longer in the weight path.` + noEdgeNote
          : `All ${readyCount} regime(s) with sufficient history clear the 0.55 live-edge trust floor.`,
      };
    },
  },

  // 2026-08-29: AF-20260829-12/20 found screener_master.inferred_sentiment and
  // screener_catalog.signal_bias had drifted apart after an unreviewed reclassification pass
  // updated one table's sentiment column and not the other's -- confirmed live: 222 of 972
  // matching (screener_id, source) pairs (22.8%) now disagree in DIRECTION (bullish vs bearish,
  // or neutral vs either), not just wording. This matters beyond bookkeeping: `event_triggers.py`
  // reads `COALESCE(sc.signal_bias, sm.inferred_sentiment)` -- signal_bias is NOT NULL, so it
  // always wins there, silently pinning that reader to the OLD label while `unified_ranker.py`/
  // `confluence_outcome_tracker.py`/`screener_features_fetcher.py` (which read
  // screener_master.inferred_sentiment directly) already see the NEW one. Two different readers
  // of "the same screener's sentiment" can now disagree. Deliberately NOT auto-synced here --
  // per measurement.md, syncing means propagating an unmeasured relabeling into a scoring input,
  // the exact EVIDENCE-gated action AF-12 says needs a factor_edge.py read first. This check only
  // makes the divergence visible so it can't silently reappear/grow unnoticed.
  {
    id: 'screener-sentiment-catalog-master-divergence',
    label: 'screener_catalog.signal_bias vs screener_master.inferred_sentiment (same screener)',
    category: 'signals',
    critical: false,
    sql: `SELECT
            COUNT(*) AS total,
            COUNT(*) FILTER (
              WHERE (sc.signal_bias = 'bullish' AND sm.inferred_sentiment = 'bearish')
                 OR (sc.signal_bias = 'bearish' AND sm.inferred_sentiment = 'bullish')
                 OR (sc.signal_bias = 'neutral' AND sm.inferred_sentiment IN ('bullish', 'bearish'))
                 OR (sc.signal_bias IN ('bullish', 'bearish') AND sm.inferred_sentiment = 'neutral')
            ) AS mismatched
          FROM screener_catalog sc
          JOIN screener_master sm ON sm.scan_id = sc.screener_id AND LOWER(sm.source) = LOWER(sc.source)`,
    evaluate: (row) => {
      const total = Number(row?.total ?? 0);
      const mismatched = Number(row?.mismatched ?? 0);
      if (total === 0) {
        return { status: 'pass', detail: 'No matching (screener_id, source) pairs to compare yet.' };
      }
      const pct = (mismatched / total) * 100;
      // A screener_id/source pair describes ONE screener -- its sentiment direction should never
      // disagree across the two tables, so this is a should-be-zero invariant, not a naturally
      // noisy metric (recurring-bugs.md's "bare count > 0 fails on correct data" caution doesn't
      // apply the same way here; a small nonzero floor still guards against a single concurrent-
      // write timing race being reported as a full-blown divergence).
      if (pct > 5) {
        return { status: 'fail', detail: `${mismatched}/${total} (${pct.toFixed(1)}%) screener sentiment pairs disagree in direction between screener_catalog and screener_master — see AF-20260829-12/20.` };
      }
      if (mismatched > 0) {
        return { status: 'warn', detail: `${mismatched}/${total} (${pct.toFixed(1)}%) screener sentiment pairs disagree in direction — below the 5% fail floor but worth reconciling.` };
      }
      return { status: 'pass', detail: `All ${total} matching screener_catalog/screener_master pairs agree on sentiment direction.` };
    },
  },

  {
    id: 'screener-semantic-bias-integrity',
    label: 'Stored screener bias against the candidate policy (information only)',
    category: 'signals',
    critical: false,
    assertsStaticProperty: true,
    sql: `SELECT jsonb_agg(t) AS entries, FALSE AS policy_active FROM (
      SELECT name, source, scan_id AS id, inferred_sentiment AS bias FROM screener_master
      UNION ALL SELECT screener_name AS name, source, screener_id AS id, signal_bias AS bias FROM screener_catalog
      UNION ALL SELECT screener_name AS name, 'trendlyne' AS source, screener_id AS id, sentiment AS bias FROM trendlyne_screeners
    ) t`,
    evaluate: (row) => {
      const entries = row?.entries as { name: string; source?: string; id?: string; bias: string }[] | undefined;
      if (!entries?.length) return { status: 'fail', detail: 'No screener labels were available to verify.' };
      const wrong = entries.filter(r => analyzeScreener(r.name, r.source, r.id).semantic_bias !== r.bias);
      const invalid = entries.filter(r => analyzeScreener(r.name, r.source, r.id).role === 'invalid_filter');
      const skipped = invalid.length ? ` ${invalid.length} retired definition(s) whose title contradicts their filter are skipped by scoring.` : '';
      if (row?.policy_active && wrong.length) {
        return { status: 'fail', detail: `${wrong.length} of ${entries.length} stored labels differ from the policy in force: ${wrong.slice(0, 3).map(r => r.name).join(', ')}` };
      }
      // Owner decision 2026-12-22 (AF-20261217-03): the candidate policy was measured and rejected
      // (AF-20261106-01), so a difference from it is information, not a defect. It warned on every run.
      return { status: 'pass', detail: `${wrong.length} of ${entries.length} stored labels differ from a candidate policy that was tested and rejected; no label is changed.${skipped}` };
    },
  },

  // mc_general_metrics is a shared multi-source table (also written by ET Marketstats' daily
  // sync) -- the TABLE_FRESHNESS_CHECKS factory only supports a bare MAX(dateColumn), which
  // would report "fresh" off et_marketstats' own writes even if this source_api stopped
  // writing entirely, so this needs the WHERE filter a hand-rolled check can express.
  // mc_consolidated is written at request time (MCStockInfoPanel opens, see
  // persistMcConsolidatedMetrics() in mcApiService.ts), not on a fixed schedule, so a quiet
  // day with zero panel opens is expected -- soft-warn only, matching insider-trades-recency's
  // "sparse by nature" style rather than failing.
  {
    id: 'mc-consolidated-metrics-freshness',
    label: 'mc_general_metrics (source_api=mc_consolidated, per-stock MC scores)',
    category: 'fundamentals',
    critical: false,
    sql: `SELECT MAX(fetched_at) AS last_date FROM mc_general_metrics WHERE source_api = 'mc_consolidated'`,
    evaluate: (row, now) => {
      const stale = tradingDaysStale(row?.last_date, now);
      if (stale == null) return { status: 'warn', detail: 'No mc_consolidated rows written yet — expected until a stock panel has been opened at least once.' };
      if (stale > 30) return { status: 'warn', detail: `Latest mc_consolidated metric row is ${fmtDays(stale)} old (request-driven: no stock panel opened since; a soft warn)` };
      return { status: 'pass', detail: `Latest mc_consolidated metric row ${fmtDays(stale)} old` };
    },
  },

  // screener-appearances-freshness above probes the whole table, so it reads "fresh" off the
  // ~900 healthy Trendlyne screeners while an individual screener is permanently dead. Measured
  // live 2026-08-11: 96 of 1003 registered Trendlyne screeners (9.6%) have never held a single
  // constituent, and they are the highest-signal ones -- Buys/Sells by Superstar Investors, all
  // four Red Flag screeners, every business-group/thematic list, the pivot R1-R3/S1-S3 breakouts.
  // Verified against the live API rather than assumed: those screenpks return head.status=0 with
  // a correct NSEcode header and tableData=[], with and without groupName, i.e. gated upstream on
  // the broker-webview endpoint -- not a parser bug and not fixable from this side.
  //
  // So 9.6% is the accepted baseline, not the alert. What this catches is that share GROWING,
  // which is the shape a real regression takes: extract_screener_info() skips stock extraction
  // outright when no header matches nsecode/symbol (the 2026-07-23 fix that replaced the blind
  // "column 0" fallback), so if Trendlyne renames `unique_name` again every screener silently
  // goes empty at once and this jumps toward 100%. Thresholds are a SHARE against a floor sized
  // well clear of the real defect, per the "bare count > 0 fires on correct data" rule.
  {
    id: 'trendlyne-screener-constituent-coverage',
    label: 'trendlyne_screeners with zero constituents (per-screener, not aggregate)',
    category: 'signals',
    critical: false,
    sql: `SELECT COUNT(*) AS total,
                 SUM(CASE WHEN NOT EXISTS (
                       SELECT 1 FROM trendlyne_screener_stocks ss
                       WHERE ss.screener_id = s.screener_id
                     ) THEN 1 ELSE 0 END) AS empty_count
          FROM trendlyne_screeners s`,
    evaluate: (row) => {
      const total = Number(row?.total ?? 0);
      const empty = Number(row?.empty_count ?? 0);
      if (total === 0) return { status: 'fail', detail: 'No Trendlyne screeners registered at all — discovery has never run.' };
      const share = safeRatio(empty, total);
      const pct = (share * 100).toFixed(1);
      if (share > 0.25) return { status: 'fail', detail: `${empty}/${total} (${pct}%) Trendlyne screeners hold zero constituents — well above the ~10% gated-upstream baseline. Check that tableHeaders still expose a 'NSEcode' unique_name.` };
      if (share > 0.15) return { status: 'warn', detail: `${empty}/${total} (${pct}%) Trendlyne screeners hold zero constituents, up from the ~10% gated-upstream baseline.` };
      return { status: 'pass', detail: `${empty}/${total} (${pct}%) Trendlyne screeners hold zero constituents — consistent with the subscription-gated baseline.` };
    },
  },

  // The gap every other check in this file structurally cannot see.
  //
  // All ~90 checks above ask "did this TABLE get fresh rows?". None asks "did the FEATURE that
  // table exists to produce actually land on the grid?" -- and those are different questions.
  // Measured 2026-08-12: extra_endpoint_responses was receiving 21,461 fresh rows a night, so
  // its freshness check passed, while all 14 ext_* columns it feeds sat at 0% because the
  // parser was being SIGKILLed before it ever ran. The monitor read 86 pass / 1 fail while 21
  // of ml_ensemble.py's declared inputs were constants for every stock on every date.
  //
  // Deliberately generic (jsonb_each over the row, not a hand-written column list): an
  // enumerated allowlist only ever guards the columns someone remembered to list, which is the
  // failure in .claude/rules/recurring-bugs.md (Testing) that left appeared_at populated on 10
  // rows platform-wide behind a green suite. This counts every column the table actually has,
  // so a NEW feature column that never gets written is caught without anyone updating a list.
  //
  // Thresholds are a REGRESSION guard, not a target. 53 of 302 columns were 100% NULL on the
  // last completed day when this was written (2026-08-13) -- some genuinely broken, many just
  // sparse-by-nature on a single date (DVM is weekly, the mc_* block writes on its own cadence,
  // and densify_feature_matrix.py forward-fills both under an age cap). Failing on all 53 would
  // be the "check that cries wolf on correct data" anti-pattern, so this alarms on the count
  // GROWING instead. Ratchet the numbers down as the backlog is fixed; do not raise them to
  // silence a real regression.
  //
  // Anchored to MAX(date) < today, not today: today's grid is still being written when this
  // runs, and a same-day denominator reads as a false collapse -- the same bug already fixed
  // once in technical-signals-freshness-coverage.
  {
    id: 'dq-new-failures',
    label: 'no data-quality check has newly started failing since the previous run',
    category: 'meta',
    critical: true,
    // THE alerting fix (2026-08-15). The problem was never detection -- it was that a genuine
    // FAIL sat unread inside "145/148 passed, 0 critical failures", because absolute severity
    // cannot distinguish "this broke an hour ago" from "this has been red for three weeks".
    // Novelty is the signal: a pass->fail TRANSITION is urgent and actionable; a long-standing
    // red is a backlog item. This is critical:true precisely because it fires rarely and only
    // on something that just changed -- the opposite of the alert fatigue that buried the
    // original failure.
    sql: `WITH ranked AS (
            SELECT check_id, status, checked_at,
                   ROW_NUMBER() OVER (PARTITION BY check_id ORDER BY checked_at DESC) AS rn
              FROM data_quality_history
             WHERE checked_at > (EXTRACT(epoch FROM now()) - 86400 * 7) * 1000
               AND check_id IN (SELECT check_id FROM data_quality_results)
          ), pairs AS (
            SELECT c.check_id,
                   MAX(CASE WHEN c.rn = 1 THEN c.status END) AS now_status,
                   MAX(CASE WHEN c.rn = 2 THEN c.status END) AS prev_status
              FROM ranked c WHERE c.rn <= 2 GROUP BY c.check_id
          )
          SELECT COUNT(*) FILTER (WHERE now_status IN ('fail','error') AND prev_status = 'pass') AS newly_failing,
                 COUNT(*) FILTER (WHERE now_status = 'warn' AND prev_status = 'pass') AS newly_warning,
                 COALESCE(string_agg(check_id, ', ') FILTER (WHERE now_status IN ('fail','error') AND prev_status = 'pass'), '') AS newly_failing_ids,
                 COUNT(*) AS checks_with_history
            FROM pairs`,
    evaluate: (row) => {
      const hist = Number(row?.checks_with_history ?? 0);
      if (hist === 0) {
        return { status: 'pass', detail: 'No verdict history yet — needs two runs to compare. Re-check after the next data-quality run.' };
      }
      const nf = Number(row?.newly_failing ?? 0);
      const nw = Number(row?.newly_warning ?? 0);
      if (nf > 0) {
        return {
          status: 'fail',
          detail: `${nf} check(s) went pass -> fail since the previous run: ${row?.newly_failing_ids}. ` +
                  `A transition is the actionable signal — investigate these before any long-standing red.`,
        };
      }
      if (nw > 0) return { status: 'warn', detail: `${nw} check(s) went pass -> warn since the previous run.` };
      return { status: 'pass', detail: `No new failures across ${hist} checks with history.` };
    },
  },

  {
    id: 'dq-uninformative-checks',
    label: 'no data-quality check has an unvarying verdict (a check that cannot fail proves nothing)',
    category: 'meta',
    critical: false,
    // Class-3 detection, automated for all ~150 checks at once. A verdict that never varies
    // carries zero information whether it is permanently green or permanently red -- this is
    // exactly how drift_detector fired EMERGENCY_RETRAIN at 16/16 historical evaluation points
    // across 14 months while looking like a functioning monitor, and how two checks written in
    // this same session passed only vacuously. Previously this could only be found by manually
    // replaying one detector over history; now it surfaces on its own.
    //
    // Needs >= 10 runs before judging non-pass stuck verdicts, so a newly-added check is not
    // flagged for being new. Permanently-green needs a MUCH higher bar (>= 200 runs, roughly
    // 4+ days at this check's own ~30-min cadence): a check that has simply been healthy for a
    // day or two is indistinguishable from one that is structurally incapable of ever failing,
    // and reporting the former as the latter is exactly the false-alarm noise that makes a real
    // monitor stop being read. Found live 2026-08-17 (`/threshold-calibration-audit`): the
    // original SQL only ever computed stuck_bad (`only_status <> 'pass'`) despite this comment
    // already describing the green-forever half as intended — it was documented, never wired up.
    // FOUND live 2026-09-24: the stuck_good half as first written counted a monitor GREEN for
    // 200+ runs as proof it "cannot fail", and reported 106 such checks -- including 78 built by
    // makeFreshnessCheck(). That is wrong on both halves. A freshness monitor is SILENT BY
    // DESIGN: MAX(date) on a table whose writer is healthy can only ever move forward, so a
    // permanently-green freshness check is not a broken check, it is a working one. Reporting
    // 78 correctly-functioning monitors as "proves nothing" every 30 minutes is precisely the
    // false-alarm noise this repo's own rules forbid (a check that cries wolf on correct data
    // stops being read), and it buried the real finding: the only 3 checks in the whole 106 with
    // a LITERALLY FROZEN detail string were the genuinely structurally-dead ones.
    //
    // The candidate discriminator is the measured value, not the verdict: `detail` carries the numbers each
    // check just read ("Latest x row is 0.1d old", "2,208/2,366 (93.3%)"). A check whose detail
    // still MOVES is reading live input and its green is earned -- it could fail the moment that
    // input turns bad. Byte-identical detail is only a candidate for investigation: a live
    // uniqueness guard can remain at zero until a bad row arrives. Do not infer frozen input
    // or inability to fail without source-freshness evidence and a failing control.
    // So stuck_good means unchanged-detail only, and the verdict-changing half is reported
    // separately as context so a real transition is still visible.
    //
    // The data_quality_results join below is deliberate: without it, a check deleted from
    // DATA_QUALITY_CHECKS keeps being graded off its own historical rows for the whole 30-day
    // window, so deleting a permanently-red check can only remove the signal AFTER 30 days, and
    // re-reports it every day until then. Measured live 2026-10-01: semantic-claim-freshness /
    // semantic-evidence-freshness were removed the day before (AF-20260930-15 -- no producer at
    // all, which is why their verdict could never vary) and this check still named them, i.e. it
    // reported a completed fix as unfixed. data_quality_results is the authoritative live set
    // (the sweep deletes rows for checks that no longer exist) and dq-new-failures below already
    // joins to it for the same reason.
    sql: `WITH agg AS (
            SELECT check_id, COUNT(*) AS runs, COUNT(DISTINCT status) AS distinct_status,
                   COUNT(DISTINCT detail) AS distinct_detail,
                   MIN(status) AS only_status
              FROM data_quality_history
             WHERE checked_at > (EXTRACT(epoch FROM now()) - 86400 * 30) * 1000
               -- Only judge checks that STILL EXIST. Without this join, a check deleted from
               -- DATA_QUALITY_CHECKS keeps being graded off its own historical rows for the full
               -- 30-day window, so deleting a permanently-red check can only ever remove the
               -- signal AFTER 30 days -- and re-reports it every single day until then.
               -- Measured live 2026-10-01: semantic-claim-freshness / semantic-evidence-freshness
               -- were REMOVED the day before (AF-20260930-15 -- they had no producer at all, which
               -- is exactly why their verdict could never vary), and this very check still named
               -- them: a completed fix reported as unfixed by the monitor built to confirm it.
               -- data_quality_results is the authoritative live set -- the sweep deletes rows for
               -- checks that no longer exist, and dq-new-failures below already joins to it for
               -- exactly this reason.
               AND check_id IN (SELECT check_id FROM data_quality_results)
               -- Its own verdict is derived from the others, so one stuck check made it list itself too.
               AND check_id <> 'dq-uninformative-checks'
             GROUP BY check_id
          )
          SELECT COUNT(*) FILTER (WHERE runs >= 10) AS judged,
                 COUNT(*) FILTER (WHERE runs >= 10 AND distinct_status = 1 AND only_status <> 'pass') AS stuck_bad,
                 COALESCE(string_agg(check_id, ', ') FILTER (WHERE runs >= 10 AND distinct_status = 1 AND only_status <> 'pass'), '') AS stuck_bad_ids,
                 COUNT(*) FILTER (WHERE runs >= 200 AND distinct_status = 1 AND only_status = 'pass'
                                    AND distinct_detail = 1
                                    AND check_id NOT IN (${DQ_STATIC_PROPERTY_CHECK_ID_SQL})) AS stuck_good,
                 COALESCE(string_agg(check_id, ', ') FILTER (WHERE runs >= 200 AND distinct_status = 1 AND only_status = 'pass'
                                    AND distinct_detail = 1
                                    AND check_id NOT IN (${DQ_STATIC_PROPERTY_CHECK_ID_SQL})), '') AS stuck_good_ids,
                 COUNT(*) FILTER (WHERE runs >= 200 AND distinct_status = 1 AND only_status = 'pass'
                                    AND distinct_detail > 1) AS earned_green,
                 COUNT(*) FILTER (WHERE runs >= 200 AND distinct_status = 1 AND only_status = 'pass'
                                    AND distinct_detail = 1
                                    AND check_id IN (${DQ_STATIC_PROPERTY_CHECK_ID_SQL})) AS static_invariant
            FROM agg`,
    evaluate: (row) => {
      const judged = Number(row?.judged ?? 0);
      if (judged === 0) {
        return { status: 'pass', detail: 'Not enough verdict history yet (needs 10+ runs per check) — re-check in a few days.' };
      }
      const bad = Number(row?.stuck_bad ?? 0);
      const good = Number(row?.stuck_good ?? 0);
      const earned = Number(row?.earned_green ?? 0);
      const staticInv = Number(row?.static_invariant ?? 0);
      if (bad > 0 || good > 0) {
        const parts: string[] = [];
        if (bad > 0) {
          parts.push(
            `${bad} check(s) have returned the SAME non-pass verdict on every one of their last 10+ runs: ${row?.stuck_bad_ids}. Reconcile each with its existing finding: an unresolved defect or documented no-trust state may legitimately persist; the history alone does not prove the check is broken.`
          );
        }
        if (good > 0) {
          parts.push(
            `${good} check(s) have passed on every one of their last 200+ runs AND reported a byte-identical measured value each time: ${row?.stuck_good_ids}. Candidates to investigate, not proof of frozen input: a healthy uniqueness invariant can legitimately remain zero. Check source freshness and demonstrate a failing control before declaring a monitor dead.`
          );
        }
        if (earned > 0) {
          parts.push(
            `(${earned} further check(s) are green but their measured value still moves each run — that is a live monitor earning its green, not counted here.)`
          );
        }
        if (staticInv > 0) {
          parts.push(
            `(${staticInv} further check(s) are green with a constant detail because they assert a STATIC property ` +
            `of code/schema, not a time-varying quantity; each carries an assertsStaticProperty marker with its ` +
            `reason, and the set is pinned by test so it cannot grow silently. A regression would change their detail immediately.)`
          );
        }
        return {
          status: 'warn',
          detail: parts.join(' '),
        };
      }
      const base = `${judged} checks judged over 10+ runs; none stuck on a single verdict either direction.`;
      return {
        status: 'pass',
        detail: staticInv > 0
          ? `${base} (${staticInv} of them assert a static property and are exempt by marker.)`
          : base,
      };
    },
  },

  {
    id: 'ml-signal-columns-populated',
    label: 'every ML signal column on technical_signals is actually being written',
    category: 'ml',
    critical: false,
    // Built 2026-08-15 after a session that found defects in these columns ONE AT A TIME over
    // weeks -- fix one, wait days for data, find the next. Checking all of them together is a
    // few seconds and immediately surfaced flyer_probability at 0/2192 on every recent date,
    // which nothing else was watching.
    //
    // These are the columns consumed as SIGNALS (scoring_engine's Factor 3, cs_ranker, the
    // ranker's gates), as opposed to the ~300 feature inputs covered by
    // technical-signals-feature-coverage's aggregate count. A dead signal column is a silently
    // degraded score, not a missing feature -- it must be named, not counted.
    //
    // Adding a new ML output column to technical_signals? Add it here. The list is deliberately
    // explicit rather than derived: these are a handful of known model outputs, and a wrong
    // derivation (matching any *_probability, say) would silently drop coverage the day someone
    // renames one.
    // REMOVED cs_score 2026-09-02: cs_ranker was deliberately DECOMMISSIONED 2026-08-31 (its
    // 0.176 rank correlation was misread as an AUC, AF-20261227-23 — see dataQualityChecks.ts's model-registry note and
    // queues.ts's cs_ranker removal comments); its daily --score job is unscheduled, so the
    // column is now permanently NULL going forward and this check can only ever report it dead.
    // Third+ instance of recurring-bugs.md's "deleting a thing does not delete the checks
    // pointing at it" — the model-registry freshness check was removed for cs_ranker the same
    // day, but this one was missed and false-alarmed for two days before the digest surfaced it.
    // Measured on the last ENRICHED day, not the last day with rows. These columns are written
    // by ml-daily-ops in the EVENING, enriching the previous completed session -- so the most
    // recent date in the table is always the one whose enrichment has not run yet, and reading
    // it reports every enrichment column as 100% dead every single day. Confirmed live
    // 2026-08-15: date 2026-08-14 showed 0/2192 on delivery_pct, roce, iv_hv_ratio and ~20 more,
    // while 2026-08-13 was healthy (1939, 1609, 2185) -- ml-daily-ops last succeeded 08-14 20:23
    // IST and 08-15 was Independence Day, so 08-14's enrichment never ran. This is exactly
    // recurring-bugs.md's "coverage ratio computed over a window that includes today" class, and
    // the first version of this check reintroduced it.
    //
    // Anchor: the newest date strictly OLDER than the last ml-daily-ops RUN, i.e. a day enrichment
    // has had its chance at. Not the last success: a run that fails on an unrelated step still writes
    // these columns, and a success anchor kept grading 2026-12-16 for days after (dataQualityMlSignalColumns.test.ts). Falls back to the second-newest date if
    // no heartbeat exists, rather than silently reverting to the broken same-day read.
    sql: `WITH enriched_through AS (
            SELECT COALESCE(
              (SELECT to_timestamp(MAX(last_run_at)/1000)::date FROM job_heartbeat WHERE job_name = 'ml-daily-ops'),
              (SELECT MAX(date)::date - 1 FROM technical_signals)
            ) AS d
          ), latest AS (
            SELECT * FROM technical_signals
            WHERE date = (SELECT MAX(date) FROM technical_signals
                           WHERE date::date < (SELECT d FROM enriched_through))
          )
          SELECT COUNT(*) AS rows,
                 COUNT(win_probability)            AS win_probability,
                 COUNT(calibrated_win_probability) AS calibrated_win_probability,
                 COUNT(flyer_probability)          AS flyer_probability,
                 COUNT(movement_probability)       AS movement_probability,
                 COUNT(breakout_probability)       AS breakout_probability
            FROM latest`,
    evaluate: (row) => {
      const rows = Number(row?.rows ?? 0);
      if (rows === 0) return { status: 'fail', detail: 'No technical_signals rows on the last completed trading day.' };
      // flyer_probability is deliberately excluded: it is written WEEKLY (live-checked
      // 2026-08-15 -- 2193 rows on 2026-08-07, 0 on every other date), so grading it on a daily
      // bar reports a false failure 6 days in 7. A weekly column needs a weekly-cadence check,
      // not this one. measurement.md also records flyer_classifier as AUC 0.81 / IC -0.041,
      // i.e. a known-bad model -- worth deciding whether it should exist at all.
      // movement_probability left this list 2026-11-19: its producer was retired (AF-20261119-18).
      const cols = ['win_probability', 'calibrated_win_probability', 'breakout_probability'];
      const dead = cols.filter(c => Number(row?.[c] ?? 0) === 0);
      const thin = cols.filter(c => {
        const n = Number(row?.[c] ?? 0);
        return n > 0 && n / rows < 0.5;
      });
      if (dead.length) {
        return {
          status: 'fail',
          detail: `${dead.join(', ')} 100% NULL across all ${rows} rows of the last completed day — ` +
                  `its writer is not landing, and any score consuming it is silently degraded.` +
                  (thin.length ? ` Also thin (<50%): ${thin.join(', ')}.` : ''),
        };
      }
      if (thin.length) {
        return { status: 'warn', detail: `Thin coverage (<50% of ${rows} rows): ${thin.join(', ')}.` };
      }
      return { status: 'pass', detail: `All ${cols.length} ML signal columns populated across ${rows} rows.` };
    },
  },

  {
    id: 'ml-scoring-due-grid-coverage',
    label: 'ML probabilities cover the latest grid due before the next morning',
    category: 'ml',
    critical: true,
    // AF-20260916-05: an old successful batch or one fresh manual score must not hide
    // a stopped scorer. Allow overnight processing until 09:15 IST the following day.
    // Select an actual grid date, so weekends do not manufacture missing daily batches.
    // Upstream grid freshness is monitored separately; this checks completion, not edge.
    sql: `WITH due AS (
            SELECT MAX(date) AS d FROM technical_signals
            WHERE (date::date + INTERVAL '1 day 3 hours 45 minutes') AT TIME ZONE 'UTC' <= NOW()
          )
          SELECT MAX(t.date)::text AS grid_date, COUNT(*) AS rows,
                 COUNT(*) FILTER (WHERE t.win_probability BETWEEN 0 AND 1
                   AND t.win_probability_scored_at IS NOT NULL
                   AND t.win_probability_scored_at >= t.date::date
                   AND t.win_probability_scored_at <= NOW()) AS scored
          FROM technical_signals t JOIN due ON t.date = due.d`,
    evaluate: (row) => {
      const rows = Number(row?.rows ?? 0);
      const scored = Number(row?.scored ?? 0);
      if (!rows) return { status: 'fail', detail: 'No due technical_signals grid available to verify ML scoring.' };
      const detail = `${scored}/${rows} valid, timestamped ML probabilities on due grid ${row?.grid_date}.`;
      // Operational coverage thresholds, not model-quality or trading thresholds.
      if (scored / rows < 0.95) return { status: 'fail', detail: `${detail} Check ml-api and ml-ensemble-score; older scores do not establish recovery.` };
      if (scored < rows) return { status: 'warn', detail: `${detail} Partial batch; investigate missing symbols.` };
      return { status: 'pass', detail };
    },
  },

  {
    id: 'win-probability-scored-in-time',
    label: 'win_probability is written soon enough after its signal date to be a usable signal',
    category: 'ml',
    critical: false,
    reusePassForMs: HEAVY_PASS_REUSE_MS,
    // This check exists because the 2026-08-15 grading of win_probability produced a clean-looking
    // forward edge (raw h=1d rank IC +0.0364, t=+2.58) whose provenance nobody could confirm from
    // the data; win_probability_scored_at (migration 1787050000000) makes the lag measurable, so
    // the question is settled by a number instead of by re-deriving it from the scheduler.
    //
    // CORRECTED 2026-08-16: an earlier version of this comment asserted that `ml_ensemble.py
    // --score` runs ONLY inside the WEEKLY retrain, and that the 2026-08-15 result was therefore
    // pure look-ahead. **measurement.md withdrew that retraction the same day and the comment was
    // never swept.** Scoring runs DAILY -- `queues.ts:1037` calls `pythonApi.scorePending()` ->
    // ml-api -> `ml_ensemble.run(do_train=False, do_score=True)`, which no grep for `--score` can
    // find. Confirmed in data: `unscored = 0` on every recent date. Do not restore the weekly
    // claim; see recurring-bugs.md's "a writer is not found by grepping its CLI flag".
    //
    // A signal must be written before the next session opens to be actionable. One calendar day
    // of slack tolerates the normal post-close scoring window; beyond ~3 days the column cannot
    // be a live signal at all, only a backfilled label.
    sql: `SELECT COUNT(*) AS scored,
                 -- The median: a session scored again after a retrain is not a late night (AF-20261228-01).
                 ROUND((percentile_cont(0.5) WITHIN GROUP (
                   ORDER BY EXTRACT(epoch FROM (win_probability_scored_at - date::date))) / 86400.0)::numeric, 2) AS median_lag_days,
                 MAX(EXTRACT(epoch FROM (win_probability_scored_at - date::date)) / 86400.0) AS max_lag_days
            FROM technical_signals
           WHERE win_probability_scored_at IS NOT NULL
             AND date::date >= CURRENT_DATE - 30`,
    evaluate: (row) => {
      const scored = Number(row?.scored ?? 0);
      if (scored === 0) {
        return {
          status: 'pass',
          detail: 'No rows scored since migration 1787050000000 yet. The daily ml-ensemble-score ' +
                  'step (queues.ts:1037) stamps this on its next run against a fresh trading day.',
        };
      }
      // Minimum-sample guard. A whole batch is ~2,200 rows; anything far below that is not the
      // scorer's real cadence, it is a manual/partial write, and averaging over it produces a
      // confident wrong verdict. Measured 2026-08-16: exactly ONE row carried a stamp (1.41d),
      // which measurement.md itself records as "an artifact of a manual test write, NOT the real
      // cadence" -- and this check reported warn on 36/36 runs off that single row, which is how
      // it landed on the unvarying-verdict meta-check's list. Same family as measurement.md's
      // "dramatic number from a small filtered subsample" (t=-3.44 -> -1.28 once re-anchored).
      const MIN_SAMPLE = 100;
      if (scored < MIN_SAMPLE) {
        return {
          status: 'pass',
          detail: `Only ${scored} row(s) carry a scored-at stamp in the last 30d — below the ` +
                  `${MIN_SAMPLE}-row floor needed to read a cadence. Too thin to judge, so no verdict ` +
                  `is rendered rather than averaging a partial/manual write into a false alarm.`,
        };
      }
      const median = Number(row?.median_lag_days ?? 0);
      const max = Number(row?.max_lag_days ?? 0);
      const detail = `${scored} rows scored in the last 30d; win_probability usually written ` +
                     `${median.toFixed(2)}d after its signal date (worst ${max.toFixed(2)}d).`;
      if (median > 3) {
        return {
          status: 'fail',
          detail: `${detail} That is far too late to be a live signal — it is a backfilled label, and ` +
                  `grading it against next-day entry is look-ahead (see measurement.md's retraction).`,
        };
      }
      if (median > 1) {
        return { status: 'warn', detail: `${detail} Past the next session's open for most rows — not reliably actionable.` };
      }
      return { status: 'pass', detail };
    },
  },

  {
    id: 'technical-signals-provenance-timestamps',
    label: 'technical_signals.created_at/updated_at are actually populated on rows written today',
    category: 'ml',
    critical: false,
    reusePassForMs: HEAVY_PASS_REUSE_MS,
    // A dead PROVENANCE column is categorically different from a dead ML feature, and must not be
    // absorbed into the aggregate dead-column count below. Both were 100% NULL on all 73,563 rows
    // until migration 1787040000000 -- they had no DEFAULT and no writer set them -- and
    // 'technical-signals-feature-coverage' counted them silently inside a baseline of 53 dead
    // columns, where two more were indistinguishable from an unpopulated feature.
    //
    // The cost of that blindness (2026-08-15): win_probability is written by a LATER UPDATE than
    // the row's creation, so "was this knowable before the next session's open?" can only be
    // answered from the UPDATE time. computed_at records the row's BIRTH -- a lower bound that
    // cannot prove a later write landed in time. With updated_at dead, a naive read of computed_at
    // ("same-day, looks fine") produced a confident, wrong "win_probability has forward edge,
    // IC +0.0364, t=+2.58" that had to be retracted once the writer's weekly cadence was traced
    // through the scheduler instead. See recurring-bugs.md.
    //
    // Scoped to rows created TODAY: historical rows are NULL by design (migration 1787040000000
    // deliberately did not backfill -- stamping a fabricated write time onto an audit column is
    // worse than an honest NULL), so a whole-table NULL count would never go green.
    sql: `SELECT COUNT(*) AS todays_rows,
                 COUNT(created_at) AS created_at_set,
                 COUNT(updated_at) AS updated_at_set
            FROM technical_signals
           WHERE computed_at >= CURRENT_DATE`,
    evaluate: (row) => {
      const rows = Number(row?.todays_rows ?? 0);
      const cSet = Number(row?.created_at_set ?? 0);
      const uSet = Number(row?.updated_at_set ?? 0);
      if (rows === 0) {
        return { status: 'pass', detail: 'No technical_signals rows created yet today — nothing to check.' };
      }
      const dead: string[] = [];
      if (cSet === 0) dead.push('created_at');
      if (uSet === 0) dead.push('updated_at');
      if (dead.length) {
        return {
          status: 'fail',
          detail: `${dead.join(' and ')} NULL on all ${rows} rows created today — the DEFAULT/trigger from ` +
                  `migration 1787040000000 is not in effect. Write provenance is unauditable, which is how the ` +
                  `2026-08-15 win_probability look-ahead went undetected.`,
        };
      }
      return {
        status: 'pass',
        detail: `created_at ${cSet}/${rows}, updated_at ${uSet}/${rows} populated on today's rows.`,
      };
    },
  },

  {
    id: 'technical-signals-feature-coverage',
    label: 'technical_signals feature columns that stopped being written',
    category: 'ml',
    critical: false,
    // SELF-BASELINING against the table's own recent past (rewritten 2026-09-10, AF-20260816-11).
    //
    // This used to count columns that were 100% NULL on ONE anchor date and grade that scalar
    // against a hardcoded baseline of 53 (warn>55 / fail>65). Measured live before rewriting:
    // that quantity's own HEALTHY range is 5..50 across 12 consecutive dates -- a spread of 45
    // against a 10-wide warn band -- because different writers land on different weekdays
    // (`delivery_pct`/`iv_hv_ratio` populate on one date, the whole `mc_*` block on another).
    // Every one of those 12 dates read `pass`, so the check could no longer fire at all: a
    // regression killing 20 columns on a good day (5 -> 25) stayed invisible. That is
    // `recurring-bugs.md`'s "a monitor that fires on EVERY run carries no information",
    // inverted -- and the inverted form is worse, because silence reads as health.
    //
    // A windowed scalar was measured and REJECTED as the fix: the 10-date dead count replayed
    // over 25 past anchors runs 4,4,4,7,8,8,7,28,...,76. It is non-stationary, because the
    // table gains and retires writers over time, so ANY fixed threshold on it rots exactly the
    // way the 53 did. There is no correct constant here, which is why this asks a different
    // question instead of retuning the old one.
    //
    // The question that IS stable: did a column that WAS being written STOP? A column counts as
    // newly dead only if it has at least one non-null value in the reference window and zero
    // across the whole recent window. Measured null over 18 anchors: 0, 1, 2 (p50 = 1), and both
    // non-zero cases were real, documented writer stops -- `pead_score` (nightly schedule retired
    // 2026-08-20, see measurement.md) and `flyer_probability`. A deliberate retirement ages out
    // of the reference window by itself, so its warn is transient by construction rather than a
    // permanent siren someone learns to ignore.
    sql: `WITH d AS (
            SELECT date, row_number() OVER (ORDER BY date DESC) AS rn
              FROM (
                SELECT DISTINCT date FROM technical_signals
                 WHERE date < CURRENT_DATE
                 ORDER BY date DESC
                 LIMIT 20
              ) x
          ),
          recent_d AS (SELECT date FROM d WHERE rn <= 10),
          ref_d    AS (SELECT date FROM d WHERE rn >  10),
          rec AS (SELECT * FROM technical_signals WHERE date IN (SELECT date FROM recent_d)),
          rf  AS (SELECT * FROM technical_signals WHERE date IN (SELECT date FROM ref_d)),
          rk AS (
            SELECT key, COUNT(*) FILTER (WHERE value <> 'null'::jsonb) AS nn
              FROM rec t, LATERAL jsonb_each(to_jsonb(t)) GROUP BY key
          ),
          fk AS (
            SELECT key, COUNT(*) FILTER (WHERE value <> 'null'::jsonb) AS nn
              FROM rf t, LATERAL jsonb_each(to_jsonb(t)) GROUP BY key
          ),
          nd AS (
            SELECT rk.key FROM rk JOIN fk USING (key)
             WHERE rk.nn = 0 AND fk.nn > 0
               AND rk.key NOT IN (${RETIRED_TECHNICAL_SIGNAL_COLUMNS_SQL})
          ),
          -- Columns that stopped AND are recorded deliberate retirements. Reported, never
          -- counted: a known decommission is not an open question, but it stays visible
          -- whenever it happens to sit inside the reference window.
          rd AS (
            SELECT rk.key FROM rk JOIN fk USING (key)
             WHERE rk.nn = 0 AND fk.nn > 0
               AND rk.key IN (${RETIRED_TECHNICAL_SIGNAL_COLUMNS_SQL})
          )
          SELECT (SELECT COUNT(*) FROM nd)                           AS newly_dead_count,
                 (SELECT string_agg(key, ', ' ORDER BY key) FROM nd) AS newly_dead_cols,
                 (SELECT string_agg(key, ', ' ORDER BY key) FROM rd) AS retired_dead_cols,
                 (SELECT COUNT(*) FROM recent_d)                     AS recent_dates,
                 (SELECT COUNT(*) FROM ref_d)                        AS ref_dates,
                 (SELECT MAX(date)::text FROM recent_d)              AS recent_max,
                 (SELECT MAX(date)::text FROM ref_d)                 AS ref_max`,
    evaluate: (row) => {
      const recentDates = Number(row?.recent_dates ?? 0);
      const refDates    = Number(row?.ref_dates ?? 0);
      const count       = Number(row?.newly_dead_count ?? 0);
      const cols        = String(row?.newly_dead_cols ?? '');
      const retiredCols = String(row?.retired_dead_cols ?? '');
      // A young table has no past to baseline against. Reporting a regression it cannot have
      // measured is the false positive the old fixed baseline produced; stay quiet instead.
      if (recentDates < 10 || refDates < 5) {
        return {
          status: 'pass',
          detail: `Not enough history to baseline against (${recentDates} recent / ${refDates} ` +
                  `reference dates; need 10/5). No writer regression is measurable yet.`,
        };
      }
      // A recorded retirement is named even when nothing else is wrong, so the exemption is
      // visible in the report instead of being a silent hole in coverage. It is reported with
      // the reason it was retired, not as an open question.
      const retirementNote = retiredCols
        ? ` ${retiredCols.split(', ').length} recorded retirement(s) inside the window ` +
          `(${retiredCols}) are excluded by RETIRED_TECHNICAL_SIGNAL_COLUMNS; they are deliberate, not writer deaths.`
        : '';
      if (count === 0) {
        return {
          status: 'pass',
          detail: `No unexplained feature column stopped being written: everything populated through ` +
                  `${row?.ref_max ?? 'unknown'} in the prior ${refDates} dates is still landing through ` +
                  `${row?.recent_max ?? 'unknown'} in the last ${recentDates}.${retirementNote}`,
        };
      }
      const detail = `${count} feature column(s) written during the prior ${refDates} dates are ` +
                     `now 100% NULL across all of the last ${recentDates}: ${cols}.${retirementNote}`;
      // Measured null is 0-2, so 3+ simultaneous stops is outside anything healthy history did.
      if (count >= 3) {
        return {
          status: 'fail',
          detail: `${detail} The measured null for this check is 0-2, so three at once indicates ` +
                  `a systemic writer regression rather than one deliberate retirement.`,
        };
      }
      return {
        status: 'warn',
        detail: `${detail} Confirm each is a deliberate retirement -- if it is, it ages out of ` +
                `the reference window on its own and this clears without action.`,
      };
    },
  },

  {
    id: 'pg-tables-analyzed',
    label: 'large tables carry planner statistics (no stats reset left unrepaired)',
    category: 'infra',
    critical: false,
    // AF-20261028-22: the unclean 2026-10-26 stop reset the cumulative statistics (177 of 267
    // tables with no analyze time) and autoanalyze ran late until a manual VACUUM (ANALYZE).
    // Sized by pg_class.reltuples, which survives a crash; n_live_tup is zeroed by one.
    // Shared with pgStatsRecovery.ts, which the watchdog uses to repair a reset automatically.
    sql: PG_TABLES_ANALYZED_SQL,
    evaluate: (row) => {
      const big = Number(row?.big) || 0;
      const n = Number(row?.unanalyzed) || 0;
      if (n === 0) return { status: 'pass', detail: `all ${big} large tables have been analyzed` };
      const detail = `${n} of ${big} large tables were never analyzed (${String(row?.sample ?? '').slice(0, 200)}) -- after an unclean restart run VACUUM (ANALYZE)`;
      return { status: isStatsReset(big, n) ? 'fail' : 'warn', detail };
    },
  },
  {
    id: 'pg-backup-recency',
    label: 'Postgres logical backup was fully readable at write time',
    category: 'infra',
    // critical: the local recovery point for logical corruption/DB failure. The dump is on
    // the same host, so it does NOT survive a disk or host loss (AF-20261017-11).
    critical: true,
    // scripts/backup_pg.py shipped with P5 hardening and was then referenced by nothing --
    // not queues.ts, not jobRegistry.ts, not ecosystem.config.cjs. It had never run on a
    // schedule, and no check could have revealed that, because a backup leaves no trace in
    // any data table. Scheduled 2026-08-19 as pm2's `pg-backup-nightly`; this check is the
    // other half, since a scheduled-but-silently-failing backup is the same outcome.
    //
    // NOT tradingDaysStale: the database accumulates rows 24/7 (confluence_signals refreshes
    // every 30 min year-round) and a weekend disk loss costs exactly as much as a weekday one.
    // Backups are one of the few genuinely 7-day-cadence things here.
    //
    // backup_pg.py records success only AFTER reading the entire archive back with pg_restore,
    // so last_success_at is a verified write-time recovery point, not merely "pg_dump exited 0".
    // It does not prove the file remains readable forever or exists off-host.
    sql: `SELECT last_status, last_error,
                 to_timestamp(last_run_at/1000)     AS last_run_at,
                 to_timestamp(last_success_at/1000) AS last_success_at
            FROM job_heartbeat
           WHERE job_name = 'pg-backup'`,
    evaluate: (row, now) => {
      if (!row) {
        return {
          status: 'fail',
          detail: 'No pg-backup heartbeat row has ever been written — the nightly backup has ' +
                  'never run. Check that pm2 has `pg-backup-nightly` registered ' +
                  '(`pm2 describe pg-backup-nightly`) and that ecosystem.config.cjs was reloaded.',
        };
      }
      const sinceSuccess = daysStale(row.last_success_at, now);
      if (sinceSuccess == null) {
        return {
          status: 'fail',
          detail: `pg-backup has run (last_run_at ${row.last_run_at ?? 'unknown'}) but has NEVER ` +
                  `succeeded. Last error: ${row.last_error ?? 'none recorded'}`,
        };
      }
      const d = sinceSuccess.toFixed(1);
      // Nightly slot plus read-back verification normally completes within 24h. The backup
      // script itself triggers a catch-up after 26h; the critical check must not call a
      // 45h-old recovery point healthy (the live 2026-10-17 false-green). Two missed
      // recovery opportunities, 52h, are a hard failure.
      if (sinceSuccess > 52 / 24) {
        return {
          status: 'fail',
          detail: `Last verified Postgres backup was ${d} days ago. Recovery point is now ${d} ` +
                  `days of data. Last status '${row.last_status}'` +
                  (row.last_error ? `: ${String(row.last_error).slice(-300)}` : '.'),
        };
      }
      if (row.last_status !== 'success') {
        return {
          status: 'warn',
          detail: `A verified backup exists from ${d} days ago, but the MOST RECENT run failed: ` +
                  `${String(row.last_error ?? '').slice(-300)}`,
        };
      }
      if (sinceSuccess > 26 / 24) {
        return {
          status: 'warn',
          detail: `Last verified Postgres backup was ${d} days ago on a nightly schedule — one run ` +
                  `was missed or failed. Last status '${row.last_status}'.`,
        };
      }
      return { status: 'pass', detail: `Backup ${d} days old (full archive read at write time).` };
    },
  },
  {
    id: 'pg-backup-copy-recency',
    label: 'A second verified copy of the backup exists (PG_BACKUP_COPY_DIR)',
    category: 'infra',
    critical: false,
    // The nightly dump shares a disk with the database, so one disk failure loses both
    // (AF-20261017-11). backup_pg.py copies it to PG_BACKUP_COPY_DIR and reads the copy back.
    sql: `SELECT last_error, to_timestamp(last_success_at/1000) AS last_success_at
            FROM job_heartbeat
           WHERE job_name = 'pg-backup-copy'`,
    evaluate: (row, now) => {
      if (!row) {
        return {
          status: 'warn',
          detail: 'No second copy has ever been made. Set PG_BACKUP_COPY_DIR in .env to a folder on another disk.',
        };
      }
      const age = daysStale(row.last_success_at, now);
      if (age == null || age > 52 / 24) {
        return {
          status: 'warn',
          detail: `${age == null ? 'No second copy has ever succeeded' : `Last good second copy was ${age.toFixed(1)} days ago`}` +
                  ` (${String(row.last_error ?? 'no error recorded').slice(0, 300)}).`,
        };
      }
      return { status: 'pass', detail: `Second copy ${age.toFixed(1)} days old, read back after copying.` };
    },
  },

  // NOTE: 'deploy-drift' and 'port-drift' checks were removed 2026-08-29 (AF-20260829-17) —
  // their underlying pm2 cron_restart apps (deploy-drift-check, port-drift-check) were
  // deliberately removed from ecosystem.config.cjs on 2026-08-27 (`b27e588`, user-requested),
  // which left both checks structurally guaranteed to fail forever ("checker itself appears to
  // have stopped") rather than reporting a real drift finding. scripts/check_deploy_drift.mjs
  // and scripts/check_port_drift.mjs are untouched and can still be run manually or
  // re-registered in ecosystem.config.cjs if this monitoring is wanted again.

  {
    id: 'trendlyne-per-symbol-fetcher-coverage',
    label: 'Trendlyne per-symbol fetchers cover the universe they claim to, not just a recent sliver',
    category: 'reference',
    critical: false,
    // Hand-rolled, not a TABLE_FRESHNESS_CHECKS entry, and that is the entire point.
    // data-sources.md's freshness mandate is satisfied for both these tables and is structurally
    // blind here: makeFreshnessCheck() reads MAX(date), and ONE partial write keeps MAX(date)
    // recent while ~93% of the universe is missing.
    //
    // Found live 2026-08-16. `trendlyne-midweek` had not succeeded since 2026-08-04 (26/33 runs
    // failed) because Trendlyne began returning `405 Not Allowed` for EVERY id on both
    // adv-technical-analysis and price-performance-analysis. Measured against 2,234 mapped
    // numeric tlids: trendlyne_price_analysis held 165 symbols (7.4%) on its newest date and 357
    // rows in its entire lifetime; trendlyne_adv_tech_daily held 1,350 (60%) on 08-14 but 139 and
    // 125 on the two days before. Both freshness checks reported PASS throughout.
    // recurring-bugs.md: "a fresh table is not a delivered feature."
    //
    // Measured over a ROLLING WINDOW on fetched_at, not "coverage on MAX(date)" -- the original
    // shape of this check, which was wrong in BOTH directions once the fetchers moved (2026-08-17,
    // f498061/19b82b2) from one full-universe pass per run to a bounded slice per run that
    // converges across many runs:
    //
    //   * FALSE ALL-CLEAR. trendlyne_adv_tech_daily stamps its rows with logical_write_floor()
    //     (= MAX(stock_ohlcv.date)), which only advances when a new session's OHLCV lands. Once
    //     that date is fully covered the fetcher correctly no-ops -- _load_stocks returns [] and
    //     main() exits 0. Live 2026-08-17: its newest date was 2026-08-14, three days old and at
    //     2234/2234, and this check reported "100.0%" PASS. Had Trendlyne blocked the endpoint
    //     permanently at that moment, MAX(date) would have stayed pinned there and the check
    //     would have read 100% PASS forever. That is precisely the blind spot the comment above
    //     claims this check exists to close, in mirror image: it caught partial coverage on a
    //     fresh date and could not see full coverage on a dead one.
    //   * FALSE ALARM. trendlyne_price_analysis keys its rows on the real calendar date, so its
    //     coverage resets to zero at every midnight and climbs through the day at ~110 symbols
    //     per 80-minute rotation slot. This check runs at 08:40 IST, ~6 slices in, so a perfectly
    //     healthy fetcher could not read above ~30% at report time and fired FAIL/WARN every
    //     single morning by construction -- which is why dq-unvarying-verdict independently
    //     flagged this check as one that never returns a passing verdict.
    //
    // fetched_at is the honest column for both: it is a true last-write time (both upserts carry
    // `fetched_at = CURRENT_TIMESTAMP` in their ON CONFLICT DO UPDATE list -- verified, not
    // assumed, since a fetched_at absent from that list would silently be a first-seen time, cf.
    // the signal_generated_at incident in recurring-bugs.md) and it is independent of the two
    // fetchers' genuinely different date semantics. It is TEXT in production on both tables
    // (information_schema, not assumed), hence the explicit cast.
    //
    // Core names only since AF-20261220-05: the fetchers no longer visit the rest.
    //
    // A 4-day window is wide enough that a healthy fetcher always contains at least one full
    // pass -- including across a weekend, when adv_tech legitimately writes nothing from Saturday
    // until the next session's OHLCV lands -- and narrow enough to notice a dead endpoint within
    // 4 days, against the previous check's "never". That latency is the deliberate trade.
    sql: `WITH universe AS (
            SELECT COUNT(*)::float AS n FROM nse_stocks
             WHERE tlid IS NOT NULL AND tlid ~ '^[0-9]+$' AND core_universe
          )
          SELECT (SELECT n FROM universe) AS universe,
                 (SELECT COUNT(DISTINCT symbol) FROM trendlyne_adv_tech_daily JOIN nse_stocks USING (symbol)
                   WHERE core_universe AND fetched_at::timestamptz >= NOW() - INTERVAL '4 days') AS adv_tech,
                 (SELECT ROUND((EXTRACT(EPOCH FROM (NOW() - MAX(fetched_at::timestamptz))) / 3600.0)::numeric, 1)
                    FROM trendlyne_adv_tech_daily) AS adv_tech_hrs,
                 (SELECT COUNT(DISTINCT symbol) FROM trendlyne_price_analysis JOIN nse_stocks USING (symbol)
                   WHERE core_universe AND fetched_at::timestamptz >= NOW() - INTERVAL '4 days') AS price_analysis,
                 (SELECT ROUND((EXTRACT(EPOCH FROM (NOW() - MAX(fetched_at::timestamptz))) / 3600.0)::numeric, 1)
                    FROM trendlyne_price_analysis) AS price_analysis_hrs`,
    evaluate: (row) => {
      const universe = Number(row?.universe ?? 0);
      if (universe === 0) return { status: 'fail', detail: 'No core nse_stocks rows carry a numeric tlid — the mapping itself is broken.' };
      const parts = [
        { name: 'trendlyne_adv_tech_daily', n: Number(row?.adv_tech ?? 0), hrs: row?.adv_tech_hrs },
        { name: 'trendlyne_price_analysis', n: Number(row?.price_analysis ?? 0), hrs: row?.price_analysis_hrs },
      ].map(p => ({ ...p, pct: p.n / universe }));
      const detail = parts
        .map(p => `${p.name} ${p.n}/${universe} (${(p.pct * 100).toFixed(1)}%) in the last 4d, ` +
                  `last write ${p.hrs == null ? 'never' : `${Number(p.hrs).toFixed(1)}h ago`}`)
        .join('; ');
      const dead = parts.filter(p => p.pct < 0.50);
      const thin = parts.filter(p => p.pct >= 0.50 && p.pct < 0.85);
      if (dead.length) {
        return {
          status: 'fail',
          detail: `${detail}. ${dead.map(p => p.name).join(', ')} reached under 50% of the mapped universe ` +
                  `across a full 4-day rotation window — that is not a mid-convergence partial run, the ` +
                  `fetcher is not getting through (check job_heartbeat for trendlyne-catchup and ` +
                  `trendlyne-midweek; a 405 on every id means the endpoint is blocked upstream, not a code fault).`,
        };
      }
      if (thin.length) {
        return { status: 'warn', detail: `${detail}. ${thin.map(p => p.name).join(', ')} between 50% and 85% over 4 days — converging slower than the rotation should allow.` };
      }
      return { status: 'pass', detail };
    },
  },

  {
    id: 'bulk-endpoint-fetcher-coverage',
    label: 'Bulk-endpoint fetchers cover the universe a single-call swap claims to, not just today\'s responders',
    category: 'reference',
    critical: false,
    reusePassForMs: HEAVY_PASS_REUSE_MS,
    // Hand-rolled, same reason as trendlyne-per-symbol-fetcher-coverage above: a bulk-endpoint
    // rewrite (one market-wide call replacing N per-stock calls) is a genuine fetch-time win, but
    // is not automatically the same WORK — the bulk response only contains symbols the endpoint
    // currently has something to say about, where the old per-symbol loop wrote an explicit
    // COALESCE/zero row for every symbol regardless. makeFreshnessCheck() (MAX(date) only) cannot
    // see the difference: AF-20260904-01 measured mc_pattern_signals collapse from 2,338 to 68
    // symbols/day on exactly this kind of rewrite while its freshness check stayed green
    // throughout (accepted by the user as a deliberate trade-off, not tracked here — see that
    // ledger row for why this check deliberately does not include mc_pattern_signals: the
    // accepted baseline is ~68-82 active-pattern symbols, not the full universe, so a coverage
    // check against the OLD 2,338-symbol denominator would misreport a healthy day as failing).
    //
    // The three tables below are the ones actually built on a bulk single-call swap besides
    // mc_pattern_signals, per the 2026-09-04 scheduler-review report. Thresholds calibrated
    // against a real live read the same day, not guessed:
    //   - nse_universe_history (bhavcopy): 2,329/2,366 canonical nse_stocks (98.4%) on 09-04,
    //     consistently ~98% across the preceding week. The table also carries ~1,000 non-canonical
    //     securities (ETFs etc, matching AF-20260903-01's finding) that inflate a raw distinct-
    //     symbol count, so this joins against nse_stocks to count only the canonical universe.
    //   - preopen_stock_snapshot: stuck at EXACTLY 210 symbols/day (matching nse_stocks'
    //     fno_eligible=1 count) every day 2026-08-27..09-03 -- an unmeasured version of the same
    //     collapse class, caught only by this session cross-checking the report's own "coverage
    //     went up, not down" claim against live data. Fixed same-day by commit be475d86; today
    //     (09-04) already reads 2,364/2,366 (99.9%). This check exists so the NEXT regression of
    //     this exact shape is caught in a day, not a week.
    //   - so_option_chain (SmartOptions): F&O contracts only exist for nse_stocks.fno_eligible=1
    //     names (210), and even those don't all publish an active chain every day -- observed
    //     range 151-164 (72-78%) on 6 of the last 7 sessions, with one real dip to 36 (17%) on
    //     2026-09-01 that self-recovered the next session. Thresholds set to tolerate the normal
    //     band and catch a repeat of the 09-01-shaped dip, not to demand 100% (structurally
    //     unreachable for this table).
    sql: `WITH canon AS (SELECT COUNT(*)::float AS n FROM nse_stocks),
               fno AS (SELECT COUNT(*)::float AS n FROM nse_stocks WHERE fno_eligible = 1),
               bhav_latest AS (SELECT MAX(date) d FROM nse_universe_history),
               preopen_latest AS (SELECT MAX(snapshot_date) d FROM preopen_stock_snapshot),
               opt_latest AS (SELECT MAX(date) d FROM so_option_chain)
          SELECT (SELECT n FROM canon) AS canon_universe,
                 (SELECT n FROM fno) AS fno_universe,
                 (SELECT COUNT(DISTINCT nuh.symbol) FROM nse_universe_history nuh
                    WHERE nuh.date = (SELECT d FROM bhav_latest)
                      AND EXISTS (SELECT 1 FROM nse_stocks ns WHERE ns.symbol = nuh.symbol)) AS bhav_n,
                 (SELECT d FROM bhav_latest) AS bhav_date,
                 (SELECT COUNT(DISTINCT symbol) FROM preopen_stock_snapshot
                    WHERE snapshot_date = (SELECT d FROM preopen_latest)) AS preopen_n,
                 (SELECT d FROM preopen_latest) AS preopen_date,
                 -- DENOMINATOR FIX 2026-09-24. preopen_stock_snapshot was being divided by the
                 -- nse_stocks canonical universe (2,366), which is the wrong population for this
                 -- source on two counts, both measured live the same day:
                 --   1. The preopen feed's numerator includes 277 symbols that are NOT in
                 --      nse_stocks at all, so canonical-only coverage is really 1,971/2,366
                 --      (83.3%) -- BELOW this check's own 85% fail floor. Tightening the
                 --      numerator to canonical names would have turned a warn into a hard fail
                 --      on a feed that is working exactly as designed.
                 --   2. The source has demonstrably ever published 2,888 distinct symbols --
                 --      MORE than nse_stocks holds -- so no canonical count can be its ceiling.
                 -- Its own sustained recent population is 2,179-2,479, so 2,208 is squarely
                 -- normal, not a dip.
                 --
                 -- The floor must be the source's OWN demonstrated ceiling or this check
                 -- misreports a healthy day forever. Chosen as MAX over the trailing 45 days
                 -- (2,479, from 09-14), not a median: a MEDIAN was the first attempt and it is
                 -- wrong twice over here, both found by running it live before shipping. (a) The
                 -- 45-day window straddles this source's own regime change -- the bulk swap
                 -- landed 2026-09-03, so 17 pre-swap sessions at ~208 symbols outnumber the ~14
                 -- post-swap sessions at ~2,200 and the median returned 210, which would have
                 -- judged a perfect 2,248-symbol day as 1070%. (b) A median ratchets DOWN
                 -- during a sustained collapse, so after 45 bad days it would silently
                 -- re-baseline onto the broken value and go green -- recreating the exact
                 -- "fresh table is not a delivered feature" bug this check was written for.
                 -- MAX cannot ratchet down while any good day remains in the window, and one
                 -- spike cannot hide a collapse the way a high percentile could.
                 --
                 -- The collapse floor (a discounted master) is applied in evaluate(), not here: taken
                 -- whole in SQL it replaced the ceiling once nse_stocks outgrew the source (AF-20261128-03).
                 COALESCE((SELECT MAX(d.n) FROM (SELECT COUNT(DISTINCT symbol) AS n
                             FROM preopen_stock_snapshot
                            WHERE snapshot_date >= (SELECT d FROM preopen_latest) - INTERVAL '45 days'
                            GROUP BY snapshot_date) d), 0) AS preopen_universe,
                 (SELECT COUNT(DISTINCT symbol) FROM so_option_chain
                    WHERE date = (SELECT d FROM opt_latest)) AS opt_n,
                 (SELECT d FROM opt_latest) AS opt_date`,
    evaluate: (row) => {
      const canonUniverse = Number(row?.canon_universe ?? 0);
      const fnoUniverse = Number(row?.fno_universe ?? 0);
      if (canonUniverse === 0 || fnoUniverse === 0) {
        return { status: 'fail', detail: 'nse_stocks universe is empty — cannot compute any coverage ratio.' };
      }
      const parts = [
        { name: 'nse_universe_history', n: Number(row?.bhav_n ?? 0), date: row?.bhav_date, universe: canonUniverse, failBelow: 0.85, warnBelow: 0.95 },
        // preopen's floor is its OWN demonstrated ceiling (see the SQL above), NOT canonUniverse:
        // the feed's population is not the canonical universe and using canon here reported a
        // healthy 2,208-symbol day as 93.3% "below its normal band" every single morning.
        //
        // The bands are re-derived for that denominator from the source's measured post-swap
        // spread (live, last 14 sessions, 2026-09-03..09-23): min 2,179 / mean ~2,263 / max 2,479.
        // Against a 2,479 ceiling that is 87.9%..100%, so the old 85/95 pair -- inherited from the
        // canonical-universe calibration above, where 2,366 was the real ceiling -- would still
        // have WARNED on 10 of those 14 genuinely-healthy days. Keeping them "unchanged so the
        // semantics are identical" was preserving the wrong numbers: the WARN-vs-FAIL MECHANISM is
        // unchanged, the thresholds are what had to move to the new denominator.
        //   failBelow 0.60 = 1,487 symbols: still an order of magnitude above the 210-symbol
        //     collapse this check was written to catch (8.5% of the ceiling) while leaving ~31%
        //     headroom below the worst healthy day.
        //   warnBelow 0.80: must sit below the worst healthy session so a healthy day never trips it
        //     (2,002 of a 2,502 ceiling; 45-day low 2,122 on 2026-11-28).
        //
        // The master is only a collapse anchor, discounted to 0.7: taken whole, it grew to 2,594 rows,
        // past the source's own best (2,502), and warned on a healthy day (AF-20261128-03). At 0.7 a
        // source that has collapsed for 45 days still fails against it.
        { name: 'preopen_stock_snapshot', n: Number(row?.preopen_n ?? 0), date: row?.preopen_date, universe: Math.max(Number(row?.preopen_universe || canonUniverse), Math.round(0.7 * canonUniverse)), failBelow: 0.60, warnBelow: 0.80 },
        { name: 'so_option_chain', n: Number(row?.opt_n ?? 0), date: row?.opt_date, universe: fnoUniverse, failBelow: 0.25, warnBelow: 0.50 },
      ].map(p => ({ ...p, pct: p.n / p.universe }));
      const detail = parts
        .map(p => `${p.name} ${p.n}/${p.universe} (${(p.pct * 100).toFixed(1)}%) on ${p.date ?? 'never'}`)
        .join('; ');
      const dead = parts.filter(p => p.pct < p.failBelow);
      const thin = parts.filter(p => p.pct >= p.failBelow && p.pct < p.warnBelow);
      if (dead.length) {
        return {
          status: 'fail',
          detail: `${detail}. ${dead.map(p => p.name).join(', ')} fell below its coverage floor — ` +
                  `consistent with a bulk-endpoint swap now returning only a sliver of symbols ` +
                  `while the freshness check on the same table stays green (recurring-bugs.md: ` +
                  `"a fresh table is not a delivered feature").`,
        };
      }
      if (thin.length) {
        return { status: 'warn', detail: `${detail}. ${thin.map(p => p.name).join(', ')} below its normal band.` };
      }
      return { status: 'pass', detail };
    },
  },

  // ── News sources added 2026-08-13, source-scoped (hand-rolled, not the TABLE_FRESHNESS_CHECKS
  // factory) -- all four write into the same shared news_sentiment_items table the existing
  // 'news-sentiment-freshness' check already covers, so a bare MAX(fetched_at) over the whole
  // table would stay green even if one of these four sources went silently dead while the other
  // ~15 kept writing. Per data-sources.md's freshness-check mandate: "a hand-rolled bespoke
  // check is still fine for anything needing custom logic beyond simple freshness" -- a
  // WHERE source = ? filter is exactly that, which the factory doesn't support.
  {
    id: 'nse-announcements-freshness', label: 'news_sentiment_items — NSE Announcements source',
    category: 'reference', critical: false,
    sql: `SELECT MAX(fetched_at) AS last_date FROM news_sentiment_items WHERE source = 'NSE Announcements'`,
    evaluate: (row, now) => {
      const stale = daysStale(row?.last_date, now);
      if (stale == null) return { status: 'warn', detail: 'No NSE Announcements rows yet' };
      if (stale > 3) return { status: 'fail', detail: `Latest NSE Announcements row is ${fmtDays(stale)} old` };
      if (stale > 1) return { status: 'warn', detail: `Latest NSE Announcements row is ${fmtDays(stale)} old` };
      return { status: 'pass', detail: `Latest NSE Announcements row ${fmtDays(stale)} old` };
    },
  },
  {
    id: 'mc-earnings-news-freshness', label: 'news_sentiment_items — MoneyControl Earnings source',
    category: 'reference', critical: false,
    sql: `SELECT MAX(fetched_at) AS last_date FROM news_sentiment_items WHERE source = 'MoneyControl Earnings'`,
    evaluate: (row, now) => {
      // Sparse by nature -- only fires when a symbol is actually within the results window
      // (technical_signals.days_to_next_results), which can legitimately be zero on a quiet day.
      const stale = daysStale(row?.last_date, now);
      if (stale == null) return { status: 'warn', detail: 'No MoneyControl Earnings rows yet' };
      if (stale > 7) return { status: 'warn', detail: `Latest MoneyControl Earnings row is ${fmtDays(stale)} old (sparse by nature, so a soft warn)` };
      return { status: 'pass', detail: `Latest MoneyControl Earnings row ${fmtDays(stale)} old` };
    },
  },
  {
    id: 'mc-deals-news-freshness', label: 'news_sentiment_items — MoneyControl Deals source',
    category: 'reference', critical: false,
    sql: `SELECT MAX(fetched_at) AS last_date FROM news_sentiment_items WHERE source = 'MoneyControl Deals'`,
    evaluate: (row, now) => {
      // MC Deals only publishes on trading days (bulk/block deal news) -- unlike the market-wide
      // RSS/Google News/GNews sources this table also holds, which is why the sibling
      // news-sentiment-freshness check above is deliberately tradingDayAware:false but this
      // source-scoped one isn't. Raw daysStale() read a stale Friday row as "stale" every
      // weekend it was checked (found live 2026-08-19, /temporal-correctness-audit: warn on
      // 18/74 sampled Sundays, 1/3 Saturdays, 0/0 any weekday) -- tradingDaysStale() removes
      // the Sat/Sun gap the same way the ohlcv/fii-dii/market-regimes checks were fixed for
      // Monday mornings on 2026-08-03.
      const stale = tradingDaysStale(row?.last_date, now);
      if (stale == null) return { status: 'warn', detail: 'No MoneyControl Deals rows yet' };
      if (stale > 3) return { status: 'fail', detail: `Latest MoneyControl Deals row is ${fmtDays(stale)} old` };
      if (stale > 1) return { status: 'warn', detail: `Latest MoneyControl Deals row is ${fmtDays(stale)} old` };
      return { status: 'pass', detail: `Latest MoneyControl Deals row ${fmtDays(stale)} old` };
    },
  },

  // ── Generated from TABLE_FRESHNESS_CHECKS (see the factory + mandate comment above) ──────
  {
    id: 'market-endpoint-tick-label-honesty',
    label: 'Endpoint registry does not call polled HTTP snapshots exchange tick feeds',
    category: 'reference',
    critical: false,
    // Registry-taxonomy invariant; a mislabeled row changes the count immediately.
    assertsStaticProperty: true,
    sql: `SELECT COUNT(*)::int AS bad
            FROM market_endpoint_registry
           WHERE update_frequency = 'REALTIME_TICK'
             AND target_url ~ '^https?://'`,
    evaluate: (row) => {
      const bad = Number(row?.bad ?? 0);
      if (bad > 0) {
        return {
          status: 'fail',
          detail: `${bad} HTTP endpoint(s) are mislabeled REALTIME_TICK; polling a snapshot is not a tick stream.`,
        };
      }
      return { status: 'pass', detail: 'No polled HTTP endpoint is mislabeled as a realtime tick stream.' };
    },
  },
  {
    id: 'market-endpoint-validation-age',
    label: 'Endpoint registry status is labelled as stale discovery evidence, not current health',
    category: 'reference',
    critical: false,
    // `is_working` / `http_status_code` in market_endpoint_registry were captured when each URL was
    // last probed (validated_at), not on a schedule. Anything that reads them as "currently
    // working" is reading a dated snapshot; this makes the age visible instead of implied.
    sql: `SELECT COUNT(*)::int AS total,
                 COUNT(*) FILTER (
                   WHERE validated_at >= NOW() - INTERVAL '30 days'
                 )::int AS recent,
                 MAX(validated_at) AS last_validated_at,
                 (SELECT string_agg(provider || ' ' || n, ', ' ORDER BY n DESC)
                    FROM (SELECT provider, COUNT(*) AS n FROM market_endpoint_registry
                           WHERE validated_at IS NULL OR validated_at < NOW() - INTERVAL '30 days'
                           GROUP BY provider) s) AS stale_by_provider
            FROM market_endpoint_registry`,
    evaluate: (row, now) => {
      const at = now instanceof Date ? now : new Date();
      const total = Number(row?.total ?? 0);
      const recent = Number(row?.recent ?? 0);
      const last = row?.last_validated_at ? new Date(row.last_validated_at as string).getTime() : NaN;
      if (total === 0 || !Number.isFinite(last)) {
        return { status: 'warn', detail: 'No endpoint in the registry carries a validated_at; its status columns are unvalidated discovery evidence.' };
      }
      const days = Math.floor((at.getTime() - last) / 86_400_000);
      if (recent < total) {
        const byProvider = row?.stale_by_provider ? `; stale: ${row.stale_by_provider}` : '';
        return {
          status: 'warn',
          detail: `${recent}/${total} endpoint registry rows were validated in the last 30d; the remainder are stale discovery evidence (latest validation ${days}d ago)${byProvider}.`,
        };
      }
      if (days > 30) {
        return { status: 'warn', detail: `Endpoint registry was last validated ${days}d ago: its is_working/status columns are discovery evidence from then, not current health.` };
      }
      return { status: 'pass', detail: `All ${total} endpoint registry rows validated within 30d (latest ${days}d ago).` };
    },
  },

  ...TABLE_FRESHNESS_CHECKS.map(makeFreshnessCheck),
  {
    id: 'ur-engine-score-zero-not-null',
    label: 'unified_recommendations *_score columns write NULL (not 0.0) when an engine never scored a symbol',
    category: 'scoring',
    // NOT critical: this is a data-fidelity defect, not an outage. It never breaks a live
    // score -- engine_scores/`unified` are computed from `present` BEFORE these reporting
    // columns are built -- but it silently poisons any MEASUREMENT built on this table.
    critical: false,
    reusePassForMs: HEAVY_PASS_REUSE_MS,
    // AF-20260818-31. Five of the eight reporting columns lacked the
    // `'X' in has_data else None` guard three siblings already had, so an engine that never
    // scored a symbol wrote a literal 0.0. Fixed 2026-08-18 (unified_ranker.py:2454-2461,
    // all 8 columns now guarded).
    //
    // Why it earns a standing check rather than "fixed, move on": the blast radius was only
    // discovered on 2026-08-22, four days later, when an ablation built its historical panel
    // from these columns and reported a NEGATIVE blend IC. ml_score was 0 on 36,400 of 72,223
    // rows and dl_score on 100% of some dates; normalizing a constant-zero engine re-spreads
    // it over a full 0-100 rank, i.e. injects pure noise at a real weight. A wrong number that
    // looks plausible is this repo's most expensive failure mode (measurement.md: "a bug in
    // the measurement tooling is worse than no measurement, because it looks like evidence").
    //
    // The test is a ZERO SPIKE, not any zero at all. Genuine zeros exist and must not alarm:
    // verified live 2026-08-22, dl_score=0 rows have real prob_up_5d values rounding to 0.00,
    // and smart_money_score=0 legitimately means "no deals". The artifact's signature is a
    // whole ENGINE going zero at once (100%, or a systematically-unscored cohort), never a
    // handful of rows.
    //
    // The floor is MEASURED against post-fix dates (2026-08-18+), not guessed: per-date
    // genuine zero share maxes at smart_money 7.0%, dl 2.1%, breakout/cs 0.0%. 15% therefore
    // sits above every genuine rate observed and an order of magnitude below the artifact's.
    // A first version used 5% and WARNed on smart_money's legitimate 6.9% on the very first
    // live run -- recurring-bugs.md is explicit that a check which cries wolf on correct data
    // stops being read, which is the same argument the delivery-data check already lost once.
    sql: `WITH latest AS (SELECT MAX(computed_at)::date AS d FROM unified_recommendations),
               r AS (SELECT * FROM unified_recommendations
                      WHERE computed_at::date = (SELECT d FROM latest))
          SELECT (SELECT d FROM latest) AS d, count(*) AS n,
                 count(*) FILTER (WHERE screener_stock_score = 0) AS z_screener,
                 count(*) FILTER (WHERE ml_score = 0)             AS z_ml,

                 count(*) FILTER (WHERE cs_score = 0)             AS z_cs,
                 count(*) FILTER (WHERE confluence_score = 0)     AS z_confluence,
                 count(*) FILTER (WHERE technical_score = 0)      AS z_technical,
                 count(*) FILTER (WHERE dl_score = 0)             AS z_dl,
                 count(*) FILTER (WHERE breakout_score = 0)       AS z_breakout,
                 count(*) FILTER (WHERE smart_money_score = 0)    AS z_smart_money
            FROM r`,
    evaluate: (row) => {
      const n = Number(row?.n ?? 0);
      if (!n) return { status: 'warn', detail: 'No unified_recommendations rows to check' };
      // cs_score REMOVED 2026-09-24, the same day as the technical-signals-feature-coverage
      // list above (which was fixed 2026-09-02) and alongside model-registry-active-cs (also
      // 2026-09-02): cs_ranker was deliberately DECOMMISSIONED because its
      // 0.176 rank correlation was misread as an AUC (AF-20261227-23), and its daily --score job is unscheduled, so the column is
      // permanently NULL going forward. Left in this list it could only ever contribute 0.0%
      // zeros (vacuously clean), while the sibling coverage check kept reporting a real
      // "cs_score is 100% NULL" warning every day. recurring-bugs.md's "deleting a thing does
      // not delete the checks pointing at it" -- this was the last remaining reference.
      const engines = ['screener', 'ml', 'confluence', 'technical', 'dl', 'breakout', 'smart_money'];
      const spikes = engines
        .map(e => ({ e, share: Number(row['z_' + e] ?? 0) / n }))
        .filter(x => x.share >= 0.15)
        .sort((a, b) => b.share - a.share);
      if (!spikes.length) {
        return { status: 'pass', detail: `No engine writes a zero spike on ${row.d} (${n} rows)` };
      }
      const worst = spikes[0];
      const detail = spikes.map(x => `${x.e} ${(x.share * 100).toFixed(1)}%`).join(', ');
      // >=50% of an entire engine at exactly 0 cannot be a real score distribution.
      const status: 'fail' | 'warn' = worst.share >= 0.5 ? 'fail' : 'warn';
      return {
        status,
        detail: `zero-score spike on ${row.d} (${n} rows): ${detail}. A never-scored engine ` +
          'must write NULL, not 0.0 (AF-20260818-31) — check the has_data guards at ' +
          'unified_ranker.py:2454-2461.',
      };
    },
  },
  {
    // AF-20261025-01: screener_score was 50.0 for every symbol from 2026-08-12 and found on 10-25.
    // A constant cannot change any ranking, so no rank metric or freshness check sees it, but it does
    // shift every name against the Buy/Sell thresholds. Warn, not critical. The owner kept the neutral
    // screener_score of 50 on 2026-12-28, so that one value passes. reversal_score exists only in history, reached per symbol through its index.
    id: 'intraday-blend-component-stuck',
    label: 'Intraday blend component with one value across the universe',
    category: 'scoring',
    critical: false,
    sql: `WITH latest AS (
            SELECT symbol, computed_at, screener_score, breakout_score FROM intraday_recommendations
             WHERE computed_at = (SELECT max(computed_at) FROM intraday_recommendations)
          ),
          rev AS (
            SELECT count(h.reversal_score) AS n, count(DISTINCT h.reversal_score) AS d,
                   min(h.reversal_score) AS v
              FROM latest l
              JOIN intraday_recommendations_history h
                ON h.symbol = l.symbol AND h.computed_at = l.computed_at
          )
          SELECT max(computed_at) AS day,
                 count(screener_score) AS screener_n, count(DISTINCT screener_score) AS screener_d,
                 min(screener_score) AS screener_v,
                 count(breakout_score) AS breakout_n, count(DISTINCT breakout_score) AS breakout_d,
                 min(breakout_score) AS breakout_v,
                 (SELECT n FROM rev) AS reversal_n, (SELECT d FROM rev) AS reversal_d,
                 (SELECT v FROM rev) AS reversal_v
            FROM latest`,
    evaluate: (row) => {
      const stuck: string[] = [];
      const varying: string[] = [];
      const unmeasured: string[] = [];
      let kept = '';
      for (const c of ['screener', 'breakout', 'reversal']) {
        const n = Number(row?.[`${c}_n`] ?? 0);
        const distinct = Number(row?.[`${c}_d`] ?? 0);
        if (n < 50) unmeasured.push(`${c}_score`);
        else if (c === 'screener' && distinct === 1 && Number(row?.screener_v) === 50) {
          kept = `; screener_score is 50 for all ${n} rows, kept by the owner (AF-20261025-01)`;
        } else if (distinct <= 1) stuck.push(`${c}_score is ${Number(row?.[`${c}_v`])} for all ${n} rows`);
        else varying.push(`${c}_score ${distinct} distinct`);
      }
      const missing = unmeasured.length ? `; not measured: ${unmeasured.join(', ')}` : '';
      if (stuck.length) {
        return { status: 'warn', detail: `${row?.day}: ${stuck.join('; ')} -- it cannot rank anything${missing}` };
      }
      if (!varying.length) return { status: 'warn', detail: `No intraday component rows to measure${missing}` };
      return { status: 'pass', detail: `${row?.day}: ${varying.join(', ')}${kept}${missing}` };
    },
  },
  {
    id: 'ur-engine-dispersion-collapse',
    label: 'How often each engine collapses below ZERO_DISPERSION_MIN_SD and is dropped from the blend',
    category: 'scoring',
    // NOT critical: dropping a collapsed engine is CORRECT behaviour, not a bug. The check
    // exists because the RATE is the signal and nothing was reporting it.
    critical: false,
    reusePassForMs: HEAVY_PASS_REUSE_MS,
    // Measured 2026-08-22 over 38 ranker dates, cross-sectional sd on the real 0-100 scale:
    //   dl BELOW 5.0 on 15/38 dates (39%), ml on 13/38 (34%), technical on 7/38 (18%),
    //   confluence 1/38, and screener/cs/breakout/smart_money never.
    // So the ranker genuinely runs without dl or ml about a third of the time. That is
    // already documented as episodic (measurement.md: _get_ml_scores reads
    // calibrated_win_probability, whose isotonic calibrator correctly flattens in a no-edge
    // regime) -- but "correct behaviour" and "fine" are different claims, and until now the
    // rate was invisible: engine_coverage_count records it per row and nothing aggregated it.
    //
    // A sustained rise means an engine is dying, not calibrating. Thresholds sit above the
    // measured baseline (39%) so today's normal does not alarm: warn at 75% of the trailing
    // 10 dates, fail at 90%.
    //
    // Corrected 2026-09-05: this comment previously said "warn at 60% ... fail at 80%",
    // which the code has never done -- evaluate() below uses 0.75 and 0.9. The stale
    // numbers were quoted onward into measurement.md, which then read ml's 80% as sitting
    // at a "documented fail threshold" it was not. The CODE is the better-calibrated side
    // and is left unchanged: measurement.md separately establishes that ml's collapse is
    // calibrated_win_probability's isotonic fit correctly discarding within-band ordering
    // ("NOT a defect -- do not 'fix' it"), so failing at 80% would alarm on known-benign
    // behaviour. Only the comment was wrong.
    //
    // NOTE the scale: ZERO_DISPERSION_MIN_SD = 5.0 is calibrated for 0-100 engine scores and
    // is meaningless against raw model outputs (win_probability is 0-1, sd ~0.07 -- every
    // engine looks collapsed). A 2026-08-22 ablation applied it on the raw scale and dropped
    // ml on 33 of 43 dates, flipping its own result negative. This check reads both the stored
    // 0-100 blend inputs and raw win_probability*100. That split matters because the live
    // edge/calibration gate deliberately shrinks untrusted probabilities toward 50 before the
    // stored score is tested. A collapsed stored score with a dispersed raw source is an honest
    // exclusion; collapse in the raw source itself is the actual dead-engine failure.
    sql: `WITH d AS (SELECT DISTINCT computed_at::date AS dt FROM unified_recommendations
                      ORDER BY 1 DESC LIMIT 10),
          stored AS (
            SELECT ur.computed_at::date AS dt,
                   stddev_samp(ur.ml_score)        AS sd_ml,
                   stddev_samp(ur.dl_score)        AS sd_dl,
                   stddev_samp(ur.technical_score) AS sd_tech
              FROM unified_recommendations ur
             WHERE ur.computed_at::date IN (SELECT dt FROM d)
             GROUP BY 1 HAVING count(*) >= 50
          ),
          raw_d AS (
            SELECT DISTINCT date::date AS dt FROM technical_signals
             WHERE win_probability IS NOT NULL ORDER BY 1 DESC LIMIT 10
          ),
          raw_ml AS (
            SELECT ts.date::date AS dt, stddev_samp(ts.win_probability * 100.0) AS sd_ml
              FROM technical_signals ts
             WHERE ts.date::date IN (SELECT dt FROM raw_d)
             GROUP BY 1 HAVING count(*) >= 50
          )
          SELECT count(*) AS dates,
                 count(*) FILTER (WHERE sd_ml   < 3.0) AS collapse_ml,
                 count(*) FILTER (WHERE sd_dl   < 5.0) AS collapse_dl,
                 count(*) FILTER (WHERE sd_tech < 5.0) AS collapse_technical,
                 (SELECT count(*) FROM raw_ml) AS raw_dates,
                 (SELECT count(*) FROM raw_ml WHERE sd_ml < 3.0) AS raw_collapse_ml,
                 COALESCE((SELECT value = 'true' FROM app_settings
                            WHERE key = 'edge_adjustment_enabled'), false) AS edge_adjustment_enabled
            FROM stored`,
    evaluate: (row) => {
      const dates = Number(row?.dates ?? 0);
      if (dates < 5) return { status: 'pass', detail: `Only ${dates} ranker dates — too few to judge` };
      const rates = ['ml', 'dl', 'technical']
        .map(e => ({ e, rate: Number(row['collapse_' + e] ?? 0) / dates }))
        .sort((a, b) => b.rate - a.rate);
      const detail = rates.map(x => `${x.e} ${(x.rate * 100).toFixed(0)}%`).join(', ') +
        ` of last ${dates} dates (baseline 2026-08-22: dl 39%, ml 34%, technical 18%)`;
      let worst = rates[0];
      let gated = '';
      const rawDates = Number(row?.raw_dates ?? 0);
      const rawMlRate = rawDates > 0 ? Number(row?.raw_collapse_ml ?? 0) / rawDates : null;
      const edgeGateEnabled = row?.edge_adjustment_enabled === true || row?.edge_adjustment_enabled === 'true';

      if (rawDates >= 5 && rawMlRate !== null && rawMlRate >= 0.9) {
        return {
          status: 'fail',
          detail: `raw ML source collapsed on ${(rawMlRate * 100).toFixed(0)}% of its last ${rawDates} ` +
            `dates — this is upstream model/data failure, not the edge gate. Stored blend view: ${detail}`,
        };
      }
      if (worst.e === 'ml' && worst.rate >= 0.9 && edgeGateEnabled &&
          rawDates >= 5 && rawMlRate !== null && rawMlRate < 0.75) {
        gated = `ml deliberately excluded from the blend after the live edge/calibration gate ` +
          `shrunk it toward neutral on ${(worst.rate * 100).toFixed(0)}% of recent ranker dates; ` +
          `the raw ML source remains dispersed (${(rawMlRate * 100).toFixed(0)}% collapsed over ` +
          `${rawDates} dates). This is an honest no-trust state, not a dead input. `;
        worst = rates[1];   // judge the other engines: a held-out ml must not hide one that is dying
      }
      if (worst.rate >= 0.9) {
        return {
          status: 'fail',
          detail: `${gated}${worst.e} dropped from the blend on ${(worst.rate * 100).toFixed(0)}% of recent ` +
            `dates — an engine collapsing this often is dying, not calibrating: ${detail}`,
        };
      }
      if (worst.rate >= 0.75) return { status: 'warn', detail: `${gated}Engine dispersion collapse above baseline: ${detail}` };
      return { status: 'pass', detail: `${gated}Engine dispersion collapse within baseline: ${detail}` };
    },
  },
];

// Fail fast on a duplicate id — two checks silently overwriting the same
// data_quality_results row would hide one of them from the digest forever.
{
  const seen = new Set<string>();
  for (const c of DATA_QUALITY_CHECKS) {
    if (seen.has(c.id)) throw new Error(`Duplicate DATA_QUALITY_CHECKS id: ${c.id}`);
    seen.add(c.id);
  }
}

// ─── Persistence (self-creating table, same pattern as job_heartbeat) ─────────

const DDL = `CREATE TABLE IF NOT EXISTS data_quality_results (
  check_id   TEXT PRIMARY KEY,
  label      TEXT,
  category   TEXT,
  critical   INTEGER,
  status     TEXT,
  detail     TEXT,
  checked_at BIGINT
)`;

// Append-only verdict history, added 2026-08-15. data_quality_results above is a SNAPSHOT --
// one row per check, overwritten every run -- so it cannot answer the two questions that
// actually decide whether a failure gets acted on:
//   1. Did this check just START failing? A pass->fail transition is urgent; a check red for
//      three weeks is a backlog item. Without history both look identical, which is how a real
//      FAIL sat unread inside "145/148 passed, 0 critical failures" (2026-08-15).
//   2. Has this check EVER failed? A verdict that never varies carries zero information whether
//      it is always green or always red -- the exact defect that let drift_detector fire
//      EMERGENCY_RETRAIN 16/16 across 14 months while looking like a working monitor. With
//      history this is detectable automatically, for every check, instead of one at a time.
// Retention is bounded by the pruning in persistHistory (90 days) so this cannot grow unbounded.
const HISTORY_DDL = `CREATE TABLE IF NOT EXISTS data_quality_history (
  check_id   TEXT NOT NULL,
  status     TEXT NOT NULL,
  detail     TEXT,
  checked_at BIGINT NOT NULL
)`;
const HISTORY_IDX = `CREATE INDEX IF NOT EXISTS dq_history_check_time
  ON data_quality_history (check_id, checked_at DESC)`;

let _tableReady: Promise<void> | null = null;
function ensureTable(): Promise<void> {
  if (!_tableReady) {
    _tableReady = dbExec(DDL)
      .then(() => dbExec(HISTORY_DDL))
      .then(() => dbExec(HISTORY_IDX))
      .catch(() => { /* already exists / DB not ready */ });
  }
  return _tableReady;
}

async function persistResult(check: DataQualityCheck, result: { status: DataQualityStatus; detail: string }): Promise<void> {
  try {
    await dbRun(
      `INSERT INTO data_quality_results (check_id, label, category, critical, status, detail, checked_at)
       VALUES (?, ?, ?, ?, ?, ?, ?)
       ON CONFLICT(check_id) DO UPDATE SET
         label = ?, category = ?, critical = ?, status = ?, detail = ?, checked_at = ?`,
      [
        check.id, check.label, check.category, check.critical ? 1 : 0, result.status, result.detail, Date.now(),
        check.label, check.category, check.critical ? 1 : 0, result.status, result.detail, Date.now(),
      ],
    );
    // Append to history as well as upserting the snapshot. Best-effort and separately
    // try/caught: a history write must never break either the snapshot or the check run.
    try {
      await dbRun(
        `INSERT INTO data_quality_history (check_id, status, detail, checked_at) VALUES (?, ?, ?, ?)`,
        [check.id, result.status, result.detail, Date.now()],
      );
    } catch { /* history is diagnostic, never load-bearing */ }
  } catch {
    // Persistence must never break the check run itself.
  }
}

// ── Per-check heartbeat (2026-09-20, measurement.md re-verification) ──────────────────
// job_heartbeat held one row per DATA_QUALITY_CHECKS id (written only by markAlerted()'s
// Telegram-dedupe insert) with last_status=NULL / run_count=0 forever -- "NULL = unmonitored,
// not healthy": the checks reported only into data_quality_results, so every heartbeat reader
// saw a producer that had never run. The sweep is now the producer for its own check ids.
// This upsert mirrors jobHeartbeat.ts's UPSERT_SQL convention with two DELIBERATE deviations
// from recordHeartbeat():
//   1. NO job_run_history append. recordHeartbeat() writes one on every call; here that would
//      be ~169 checks × ~96 sweeps/day ≈ 16k rows/day of noise in a table whose whole job is
//      real run attribution. The sweep-level runs are already attributed ('data-quality-daily'
//      and the watchdog's own heartbeat rows).
//   2. warn maps to 'success'. The heartbeat answers "is this producer alive", not "is the
//      data healthy" -- a warn is a completed run with a degraded verdict, and its severity
//      already lives in data_quality_results and the Telegram path. fail/error → 'failed',
//      with the verdict detail as last_error (a later success clears it, same as the job
//      convention).
// getStaleJobs()'s dataQualityIds exclusion STAYS regardless of these rows now being live:
// a 15-min cadence can never trip a 26h-staleness window, and a check's health signal is its
// verdict, not its heartbeat age.
const DQ_HEARTBEAT_UPSERT_SQL = `
  INSERT INTO job_heartbeat (job_name, last_status, last_run_at, last_success_at, last_error, run_count, fail_count)
  VALUES (?, ?, ?, ?, ?, 1, ?)
  ON CONFLICT(job_name) DO UPDATE SET
    last_status     = ?,
    last_run_at     = ?,
    last_success_at = CASE WHEN ? = 'success' THEN ? ELSE job_heartbeat.last_success_at END,
    last_error      = ?,
    run_count       = job_heartbeat.run_count + 1,
    fail_count      = job_heartbeat.fail_count + ?
`;

async function persistCheckHeartbeat(checkId: string, status: DataQualityStatus, detail: string): Promise<void> {
  const heartbeatStatus = status === 'fail' || status === 'error' ? 'failed' : 'success';
  const now = Date.now();
  const successAt = heartbeatStatus === 'success' ? now : null;
  const err = heartbeatStatus === 'failed' ? detail : null;
  const failInc = heartbeatStatus === 'failed' ? 1 : 0;
  try {
    // Params follow placeholder order: VALUES(id,status,now,successAt,err,failInc),
    // then UPDATE(status, now, status, now, err, failInc) -- same shape as recordHeartbeat().
    await dbRun(DQ_HEARTBEAT_UPSERT_SQL, [
      checkId, heartbeatStatus, now, successAt, err, failInc,
      heartbeatStatus, now, heartbeatStatus, now, err, failInc,
    ]);
  } catch {
    // Heartbeat must never break the check run itself (same contract as persistResult).
  }
}

/** Checks in flight at once. They were strictly sequential: 169 checks took 45.7s warm / 93.2s
 *  cold per sweep (2026-09-11), every 15 minutes. Each is an independent pool query, so a few can
 *  overlap. The live pool-timeout incident showed four simultaneous checkouts can collide with
 *  the heavier Python fan-out; two keeps the sweep bounded without starving other workers. */
export const DQ_CHECK_CONCURRENCY = 2;

/** Backoff budget for each check's read on TRANSIENT connect errors (AF-20260929-02).
 *  Checks are idempotent SELECTs and pgQuery's own pool retry only spans ~4.3s; on 2026-09-28
 *  ~23:55 IST the post-close cluster held every shared-pool slot past even the 15s checkout
 *  timeout, so five checks recorded "timeout exceeded when trying to connect" and paged
 *  Telegram, although the very next 15-minute sweep passed every one. Two sleeps (5s, 20s) ride
 *  out that contention; a sweep extends by <=25s on the rare retry, far cheaper than a false
 *  page. A REAL outage still surfaces unchanged: after both retries the check keeps 'error'. */
export const DQ_TRANSIENT_RETRY_DELAYS_MS = [5_000, 20_000];

const recentPasses = new Map<string, { at: number; status: DataQualityStatus; detail: string }>();

/** Runs every registered check and persists the latest result per check_id. Each check is
 *  isolated — a query error becomes an 'error' status for that one check, not a thrown
 *  exception that skips the rest. */
export async function runDataQualityChecks(
  now: Date = new Date(),
  { reuseRecentPasses = false }: { reuseRecentPasses?: boolean } = {},
): Promise<DataQualityResult[]> {
  await ensureTable();
  await loadDeclaredHolidays();
  const results = await mapWithConcurrency(DATA_QUALITY_CHECKS, DQ_CHECK_CONCURRENCY, async (check) => {
    const { id, label, category, critical } = check;
    const recent = recentPasses.get(id);
    if (reuseRecentPasses && recent && check.reusePassForMs && now.getTime() - recent.at < check.reusePassForMs) {
      // Not persisted again: checked_at must keep saying when the query last ran.
      return { id, label, category, critical, status: recent.status, detail: recent.detail };
    }
    let outcome: { status: DataQualityStatus; detail: string };
    try {
      const row = await withTransientRetry(
        () => dbGet<Record<string, any>>(check.sql, check.params ?? []),
        DQ_TRANSIENT_RETRY_DELAYS_MS,
      );
      outcome = check.evaluate(row, now);
    } catch (err) {
      outcome = { status: 'error', detail: (err as Error).message.slice(0, 300) };
    }
    await persistResult(check, outcome);
    await persistCheckHeartbeat(check.id, outcome.status, outcome.detail);
    const reusable = outcome.status === 'pass' || (outcome.status === 'warn' && check.reuseWarning);
    if (check.reusePassForMs && reusable) recentPasses.set(id, { at: now.getTime(), ...outcome });
    else recentPasses.delete(id);
    return { id, label, category, critical, ...outcome };
  });
  await purgeOrphanResults(results.map(r => r.id));
  return results;
}

/** Deletes snapshot rows for check ids this sweep did not produce. recurring-bugs.md: "any table
 *  written as today's full recomputation needs a purge of rows the run did not produce" -- without
 *  it, deleting a check leaves its last verdict readable forever. data_quality_history is
 *  deliberately NOT purged: it is the append-only record of what was true at the time. */
async function purgeOrphanResults(liveIds: string[]): Promise<void> {
  if (!liveIds.length) return; // never purge on a sweep that produced nothing
  try {
    const placeholders = liveIds.map(() => '?').join(', ');
    await dbRun(`DELETE FROM data_quality_results WHERE check_id NOT IN (${placeholders})`, liveIds);
  } catch {
    // Housekeeping must never break the check run itself.
  }
}

/** Reads the latest persisted result per check_id (written by the most recent
 *  runDataQualityChecks() call, at most 15 minutes stale — the watchdog poll interval)
 *  without re-running any query. Use this for reporting (e.g. the daily digest); use
 *  runDataQualityChecks() only where you need a fresh, synchronous evaluation. */
export async function getLatestDataQualityResults(): Promise<DataQualityResult[]> {
  await ensureTable();
  try {
    const rows = await dbAll<{ check_id: string; label: string; category: string; critical: number; status: DataQualityStatus; detail: string }>(
      'SELECT check_id, label, category, critical, status, detail FROM data_quality_results',
    );
    // Filter to checks that still EXIST. persistResult() upserts one row per check_id and never
    // deletes, so a check removed from DATA_QUALITY_CHECKS leaves its final row frozen in the
    // table forever -- and every consumer reading "latest status per check" then reports that
    // dead verdict as a live one. Measured 2026-08-31: 'deploy-drift'/'port-drift' (removed
    // 2026-08-29, AF-20260829-17) still held status='fail' from their last sweep on 2026-08-29
    // and were still being listed under "Needs attention" in the daily digest two days later,
    // for monitoring that had been deliberately switched off.
    const live = new Set(DATA_QUALITY_CHECKS.map(c => c.id));
    return rows
      .filter(r => live.has(r.check_id))
      .map(r => ({ id: r.check_id, label: r.label, category: r.category, critical: !!r.critical, status: r.status, detail: r.detail }));
  } catch {
    return [];
  }
}
