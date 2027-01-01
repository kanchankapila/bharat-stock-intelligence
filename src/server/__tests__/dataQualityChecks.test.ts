import { describe, it, expect, vi, beforeEach } from 'vitest';

const mockRow: { current: Record<string, any> | undefined } = { current: undefined };
const mockRows: { current: Array<Record<string, any>> } = { current: [] };
const dbRunCalls: Array<{ sql: string; params: any[] }> = [];
vi.mock('../dbAsync', () => ({
  dbGet: vi.fn(async () => mockRow.current),
  dbAll: vi.fn(async () => mockRows.current),
  dbRun: vi.fn(async (sql: string, params: any[] = []) => { dbRunCalls.push({ sql, params }); }),
  dbExec: vi.fn(async () => {}),
}));

// AF-20260929-02: the sweep's reads now go through withTransientRetry with a wider budget than
// pgQuery's ~4.3s (pool starvation during the post-close cluster produced false 'error' pages).
// Mocked as a transparent passthrough so every existing orchestration test keeps its exact
// behaviour (no delays); the retry semantics themselves are unit-tested in pgClient.test.ts,
// and the wiring test below pins the budget this file hands over.
// importOriginal, not a stub-only factory: vitest.setup.ts's afterAll imports this module for
// closePool(), so replacing the whole module fails the file at teardown.
const { withTransientRetryMock } = vi.hoisted(() => ({
  withTransientRetryMock: vi.fn((fn: () => Promise<any>) => fn()),
}));
vi.mock('../pgClient', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../pgClient')>();
  return { ...actual, withTransientRetry: withTransientRetryMock };
});

import {
  DATA_QUALITY_CHECKS, daysStale, tradingDaysStale, safeRatio, runDataQualityChecks,
  getLatestDataQualityResults, DQ_CHECK_CONCURRENCY, loadDeclaredHolidays,
  DQ_STATIC_PROPERTY_CHECK_IDS, RETIRED_TECHNICAL_SIGNAL_COLUMNS, CANONICAL_TIMEFRAMES,
} from '../dataQualityChecks';
import { dbAll, dbGet } from '../dbAsync';
import { readFileSync } from 'node:fs';

describe('daysStale', () => {
  const now = new Date('2026-07-19T12:00:00Z');

  it('returns null for missing/empty values', () => {
    expect(daysStale(null, now)).toBeNull();
    expect(daysStale(undefined, now)).toBeNull();
    expect(daysStale('', now)).toBeNull();
  });

  it('returns null for an unparseable date', () => {
    expect(daysStale('not-a-date', now)).toBeNull();
  });

  it('computes fractional days for a date string', () => {
    expect(daysStale('2026-07-17T12:00:00Z', now)).toBeCloseTo(2, 5);
  });

  it('accepts a Date instance directly', () => {
    expect(daysStale(new Date('2026-07-18T12:00:00Z'), now)).toBeCloseTo(1, 5);
  });
});

describe('timestamped screener membership run integrity', () => {
  it('warns when the latest run is missing or empty and fails on a mismatched count', () => {
    const check = DATA_QUALITY_CHECKS.find(c => c.id === 'screener-membership-run-integrity')!;
    expect(check.evaluate(undefined, new Date()).status).toBe('warn');
    expect(check.evaluate({ membership_count: 0, actual_count: 0 }, new Date()).status).toBe('warn');
    expect(check.evaluate({ membership_count: 3, actual_count: 2 }, new Date()).status).toBe('fail');
    expect(check.evaluate({ membership_count: 3, actual_count: 3 }, new Date()).status).toBe('pass');
  });
});

describe('XBRL observation integrity', () => {
  it('warns before the first capture and checks the latest identity without claiming coverage', () => {
    const check = DATA_QUALITY_CHECKS.find(c => c.id === 'xbrl-observation-latest-integrity')!;
    expect(check.evaluate(undefined, new Date()).status).toBe('warn');
    expect(check.evaluate({ identity_consistent: false }, new Date()).status).toBe('fail');
    expect(check.evaluate({ identity_consistent: true }, new Date()).status).toBe('pass');
    expect(check.evaluate({ identity_consistent: true }, new Date()).detail).toContain('coverage is not established');
  });
});

describe('weekly ticker-mapping audit', () => {
  it('surfaces missing, stale, partial, and clean audit watermarks honestly', () => {
    const check = DATA_QUALITY_CHECKS.find(c => c.id === 'nse-ticker-mapping-audit')!;
    const now = new Date('2026-11-28T12:00:00Z');
    expect(check.evaluate(undefined, now).status).toBe('warn');
    expect(check.evaluate({ completeness_status: 'partial', expected_rows: 2631, rejected_rows: 12,
      source_version: 'nse_equity_master+symbolchange.csv', recorded_at: '2026-11-28T10:00:00Z' }, now))
      .toMatchObject({ status: 'warn', detail: expect.stringContaining('12 mapping finding(s)') });
    expect(check.evaluate({ completeness_status: 'complete', expected_rows: 2631, rejected_rows: 0,
      source_version: 'nse_equity_master+symbolchange.csv', recorded_at: '2026-11-28T10:00:00Z' }, now).status)
      .toBe('pass');
    expect(check.evaluate({ completeness_status: 'complete', expected_rows: 2631, rejected_rows: 0,
      source_version: 'nse_equity_master+symbolchange.csv', recorded_at: '2026-11-01T10:00:00Z' }, now).status)
      .toBe('warn');
  });
});

describe('tradingDaysStale', () => {
  it('returns null for missing/unparseable values, same as daysStale', () => {
    const now = new Date('2026-08-03T12:00:00Z');
    expect(tradingDaysStale(null, now)).toBeNull();
    expect(tradingDaysStale('not-a-date', now)).toBeNull();
  });

  it('subtracts the weekend from a Friday-to-Monday gap (the regression this fixes)', () => {
    // Friday 2026-07-31 -> Monday 2026-08-03, ~08:40 IST (03:10 UTC) check time.
    const now = new Date('2026-08-03T03:10:00Z');
    const raw = daysStale('2026-07-31', now)!;
    const adjusted = tradingDaysStale('2026-07-31', now)!;
    expect(raw).toBeGreaterThan(3); // this is what falsely warned before the fix
    expect(adjusted).toBeLessThan(2); // Sat+Sun subtracted -> reads as a normal same-week lag
    expect(raw - adjusted).toBeCloseTo(2, 5);
  });

  it('does not subtract anything for a same-week weekday gap', () => {
    // Tuesday -> Wednesday, no weekend in between.
    const now = new Date('2026-07-22T12:00:00Z');
    expect(tradingDaysStale('2026-07-21', now)).toBeCloseTo(daysStale('2026-07-21', now)!, 5);
  });

  // AF-20261228-01: 2026-12-25 was a Friday holiday, so on Monday morning ten healthy tables read a day too old.
  it('subtracts a declared exchange holiday, and nothing for a day the exchange was open', () => {
    const now = new Date('2026-12-28T02:23:00Z');
    const none = tradingDaysStale('2026-12-24T10:00:00Z', now, new Set())!;
    const declared = tradingDaysStale('2026-12-24T10:00:00Z', now, new Set(['2026-12-25']))!;
    expect(none - declared).toBeCloseTo(1, 5);
    expect(declared).toBeLessThan(1);
    expect(tradingDaysStale('2026-12-24T10:00:00Z', now, new Set(['2026-12-10', '2026-12-26']))).toBeCloseTo(none, 5);
  });

  it('reads the declared holidays from market_holidays, without the ones guessed from missing bars', async () => {
    const now = new Date('2026-12-28T02:23:00Z');
    const before = tradingDaysStale('2026-12-24T10:00:00Z', now)!;
    vi.mocked(dbAll).mockResolvedValueOnce([{ d: '2026-12-25' }]);
    await loadDeclaredHolidays();
    expect(vi.mocked(dbAll).mock.lastCall![0]).toContain("NOT LIKE 'derived%'");
    expect(before - tradingDaysStale('2026-12-24T10:00:00Z', now)!).toBeCloseTo(1, 5);
    vi.mocked(dbAll).mockResolvedValueOnce([]);
    await loadDeclaredHolidays();
  });

  it('never goes negative even if the weekend subtraction would overshoot', () => {
    const now = new Date('2026-08-01T01:00:00Z'); // Saturday, just after Friday close
    const adjusted = tradingDaysStale('2026-07-31T18:30:00Z', now)!;
    expect(adjusted).toBeGreaterThanOrEqual(0);
  });
});

describe('safeRatio', () => {
  it('divides normally', () => {
    expect(safeRatio(3, 12)).toBeCloseTo(0.25, 6);
  });

  it('returns 0 for a zero or missing denominator instead of throwing/NaN', () => {
    expect(safeRatio(5, 0)).toBe(0);
    expect(safeRatio(5, undefined)).toBe(0);
    expect(safeRatio(5, null)).toBe(0);
  });

  it('treats a non-numeric numerator as 0', () => {
    expect(safeRatio(undefined, 10)).toBe(0);
  });
});

describe('DATA_QUALITY_CHECKS registry', () => {
  it('has no duplicate ids', () => {
    const ids = DATA_QUALITY_CHECKS.map(c => c.id);
    expect(new Set(ids).size).toBe(ids.length);
  });

  it('covers at least 55 checks (25 hand-written + the 2026-08-03 live-datasource sweep)', () => {
    // Not a magic-number pin on the exact count -- a floor. This exists so a future refactor
    // that accidentally drops the generated TABLE_FRESHNESS_CHECKS entries (e.g. forgetting the
    // spread into DATA_QUALITY_CHECKS) fails a test instead of silently shrinking coverage back
    // toward the ~25 checks this file started with.
    expect(DATA_QUALITY_CHECKS.length).toBeGreaterThanOrEqual(55);
  });

  it('every generated freshness check\'s SQL targets its own declared table', () => {
    // Spot-checks a representative sample rather than every entry -- this is a wiring
    // sanity check (did the factory interpolate the right table name), not a re-test of the
    // factory's own logic (covered by the dedicated describe block below).
    const sample = ['nse-universe-history-freshness', 'confluence-signals-freshness', 'mf-sector-allocation-recency'];
    for (const id of sample) {
      const check = DATA_QUALITY_CHECKS.find(c => c.id === id)!;
      expect(check).toBeDefined();
      expect(check.sql).toMatch(/FROM \S+/);
    }
  });

  it('measures label and intraday freshness from write timestamps, not logical dates', () => {
    const excursions = DATA_QUALITY_CHECKS.find(c => c.id === 'signal-excursions-freshness')!;
    const breadth = DATA_QUALITY_CHECKS.find(c => c.id === 'intraday-breadth-snapshots-freshness')!;
    expect(excursions.sql).toMatch(/MAX\(computed_at\)::text.*signal_excursions/is);
    expect(excursions.sql).not.toMatch(/MAX\(signal_date/);
    expect(breadth.sql).toMatch(/MAX\(snapshot_at\).*intraday_breadth_snapshots/is);
    expect(breadth.sql).not.toMatch(/MAX\(date::text\)/);

    // At 08:00 IST, yesterday's 15:30 close snapshot is <1 day old and must remain green.
    const premarket = new Date('2026-10-06T02:30:00Z');
    expect(breadth.evaluate({ last_date: '2026-10-05T10:00:06.351Z' }, premarket).status).toBe('pass');
    expect(excursions.evaluate({ last_date: '2026-10-05T15:20:06.060Z' }, premarket).status).toBe('pass');
  });

  it('every check has a non-empty label and sql', () => {
    for (const c of DATA_QUALITY_CHECKS) {
      expect(c.label.length).toBeGreaterThan(0);
      expect(c.sql.length).toBeGreaterThan(0);
    }
  });

  it('fails when an HTTP snapshot is advertised as a realtime tick feed', () => {
    const check = DATA_QUALITY_CHECKS.find(c => c.id === 'market-endpoint-tick-label-honesty')!;
    expect(check).toBeDefined();
    expect(check.sql).toMatch(/update_frequency = 'REALTIME_TICK'/);
    expect(check.sql).toMatch(/target_url/);
    expect(check.evaluate({ bad: 1 }, new Date()).status).toBe('fail');
    expect(check.evaluate({ bad: 0 }, new Date()).status).toBe('pass');
  });

  it('labels endpoint registry status as stale validation evidence, not current health', () => {
    const check = DATA_QUALITY_CHECKS.find(c => c.id === 'market-endpoint-validation-age')!;
    expect(check).toBeDefined();
    expect(check.sql).toMatch(/validated_at/);
    expect(check.sql).toMatch(/FILTER\s*\(/i);
    const now = new Date('2026-10-15T12:00:00Z');
    expect(check.evaluate({ total: 10, recent: 10, last_validated_at: '2026-10-14T12:00:00Z' }, now).status).toBe('pass');
    const partial = check.evaluate({ total: 10, recent: 1, last_validated_at: '2026-10-14T12:00:00Z' }, now);
    expect(partial.status).toBe('warn');
    expect(partial.detail).toContain('1/10');
    expect(check.sql).toMatch(/stale_by_provider/);
    const named = check.evaluate({ total: 10, recent: 7, last_validated_at: '2026-10-14T12:00:00Z', stale_by_provider: 'Trendlyne 2, NSE India 1' }, now);
    expect(named.detail).toContain('stale: Trendlyne 2, NSE India 1');
    const stale = check.evaluate({ total: 10, recent: 0, last_validated_at: '2026-09-13T12:00:00Z' }, now);
    expect(stale.status).toBe('warn');
    expect(stale.detail).toContain('discovery evidence');
    expect(stale.detail).not.toContain('currently working');
  });

  it('financial-ratio tables follow the fetcher\'s 20-day smart cadence', () => {
    const ratios = DATA_QUALITY_CHECKS.find(c => c.id === 'tl-financial-quality-freshness')!;
    const cashflow = DATA_QUALITY_CHECKS.find(c => c.id === 'et-cashflow-history-recency')!;
    const now = new Date('2026-10-09T12:00:00Z');

    expect(ratios.sql).toMatch(/MAX\(fetched_at\)/);
    for (const check of [ratios, cashflow]) {
      expect(check.evaluate({ last_date: '2026-09-26T00:30:19Z' }, now).status).toBe('pass');
      expect(check.evaluate({ last_date: '2026-09-15T00:00:00Z' }, now).status).toBe('warn');
      expect(check.evaluate({ last_date: '2026-09-01T00:00:00Z' }, now).status).toBe('fail');
    }
  });
});

describe('individual evaluate() functions', () => {
  const now = new Date('2026-07-19T12:00:00Z');
  const byId = (id: string) => DATA_QUALITY_CHECKS.find(c => c.id === id)!;

  it('distinguishes an intentionally edge-gated ML blend from a dead raw ML source', () => {
    const check = byId('ur-engine-dispersion-collapse');
    const gated = check.evaluate({
      dates: 10, collapse_ml: 10, collapse_dl: 0, collapse_technical: 0,
      raw_dates: 10, raw_collapse_ml: 0, edge_adjustment_enabled: true,
    }, now);
    expect(gated.status).toBe('pass');
    expect(gated.detail).toContain('raw ML source remains dispersed');
    expect(gated.detail).toContain('deliberately excluded');

    // A held-out ML must not hide another engine that is dying.
    const alsoDl = check.evaluate({
      dates: 10, collapse_ml: 10, collapse_dl: 10, collapse_technical: 0,
      raw_dates: 10, raw_collapse_ml: 0, edge_adjustment_enabled: true,
    }, now);
    expect(alsoDl.status).toBe('fail');
    expect(alsoDl.detail).toContain('dl dropped from the blend');

    const dead = check.evaluate({
      dates: 10, collapse_ml: 10, collapse_dl: 0, collapse_technical: 0,
      raw_dates: 10, raw_collapse_ml: 10, edge_adjustment_enabled: true,
    }, now);
    expect(dead.status).toBe('fail');
    expect(dead.detail).toContain('raw ML source');
  });

  it('ohlcv-freshness-coverage fails when there is no recent data', () => {
    const r = byId('ohlcv-freshness-coverage').evaluate(undefined, now);
    expect(r.status).toBe('fail');
  });

  it('ohlcv-freshness-coverage fails on thin universe coverage even if fresh', () => {
    const r = byId('ohlcv-freshness-coverage').evaluate({ last_date: '2026-07-19', symbols: 50 }, now);
    expect(r.status).toBe('fail');
  });

  it('ohlcv-freshness-coverage passes for fresh, broad data', () => {
    const r = byId('ohlcv-freshness-coverage').evaluate({ last_date: '2026-07-19T00:00:00Z', symbols: 2000 }, now);
    expect(r.status).toBe('pass');
  });

  it('ohlcv-corporate-action-gap warns when a new raw split/bonus-shaped gap recurs', () => {
    const check = byId('ohlcv-corporate-action-gap');
    expect(check).toBeDefined();
    expect(check.sql).toMatch(/ohlcv_adjustment_factors/);
    expect(check.sql).toMatch(/0\.35/);
    expect(check.sql).toContain('COALESCE(is_suspect, 0) = 0');
    expect(check.evaluate({ gap_count: 0, symbol_count: 0, latest_gap_date: null }, now).status).toBe('pass');
    const r = check.evaluate({ gap_count: 2, symbol_count: 2, latest_gap_date: '2026-07-18' }, now);
    expect(r.status).toBe('warn');
    expect(r.detail).toContain('2');
    expect(r.detail).toContain('repair_unadjusted_splits.py');
  });

  it('ohlcv-exit-carryforward passes when no symbol carries bars past its exchange exit', () => {
    const r = byId('ohlcv-exit-carryforward').evaluate(undefined, now);
    expect(r.status).toBe('pass');
    expect(r.detail).toContain('no bars past');
  });

  it('ohlcv-exit-carryforward warns on a small post-exit residue', () => {
    const r = byId('ohlcv-exit-carryforward').evaluate({ symbols: 3, bars: 12 }, now);
    expect(r.status).toBe('warn');
    expect(r.detail).toContain('3 post-exit symbol');
  });

  it('ohlcv-exit-carryforward fails on the AF-20260914-05-shaped accumulation', () => {
    const r = byId('ohlcv-exit-carryforward').evaluate({ symbols: 48, bars: 3199 }, now);
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('fabricated bar');
  });

  it('ohlcv-exit-carryforward fails on many symbols even when each is small (the guard-fell-open shape)', () => {
    const r = byId('ohlcv-exit-carryforward').evaluate({ symbols: 12, bars: 24 }, now);
    expect(r.status).toBe('fail');
  });

  it('ohlcv-freshness-coverage does not false-warn on a Monday morning check for Friday data (regression)', () => {
    const mondayMorning = new Date('2026-08-03T03:10:00Z'); // ~08:40 IST
    const r = byId('ohlcv-freshness-coverage').evaluate({ last_date: '2026-07-31', symbols: 2436 }, mondayMorning);
    expect(r.status).toBe('pass');
  });

  it('fii-dii-flow-freshness does not false-warn on a Monday morning check for Friday data (regression)', () => {
    const mondayMorning = new Date('2026-08-03T03:10:00Z');
    const r = byId('fii-dii-flow-freshness').evaluate({ last_date: '2026-07-31' }, mondayMorning);
    expect(r.status).toBe('pass');
  });

  it('market-regimes-freshness does not false-warn on a Monday morning check for Friday data (regression)', () => {
    const mondayMorning = new Date('2026-08-03T03:10:00Z');
    const r = byId('market-regimes-freshness').evaluate({ last_date: '2026-07-31' }, mondayMorning);
    expect(r.status).toBe('pass');
  });

  it('ohlcv/fii-dii/market-regimes freshness checks still fail a real multi-weekday outage', () => {
    // A full week stale (well beyond any weekend adjustment) must still fail/warn.
    const aWeekLater = new Date('2026-08-07T12:00:00Z');
    expect(byId('ohlcv-freshness-coverage').evaluate({ last_date: '2026-07-31', symbols: 2436 }, aWeekLater).status).toBe('fail');
    expect(byId('fii-dii-flow-freshness').evaluate({ last_date: '2026-07-31' }, aWeekLater).status).toBe('fail');
    expect(byId('market-regimes-freshness').evaluate({ last_date: '2026-07-31' }, aWeekLater).status).toBe('fail');
  });

  it('insider-trades-recency reads the parsed date_iso column, not the raw non-sortable display-text date', () => {
    // insider_trades.date is NSE's raw "22 May, 2026"-style text -- MAX(date) sorts lexically and
    // silently returns the wrong "latest" row. date_iso is the ISO column added to fix that.
    expect(byId('insider-trades-recency').sql).toMatch(/date_iso/);
    expect(byId('insider-trades-recency').sql).not.toMatch(/MAX\(date\)/);
  });

  it('bulk-deals-recency (id kept stable) now points at the live block_deals table, not the dead bulk_deals one', () => {
    expect(byId('bulk-deals-recency').sql).toMatch(/block_deals/);
    expect(byId('bulk-deals-recency').sql).not.toMatch(/\bbulk_deals\b/);
  });

  it('regime-edge-trust-floor passes as informational when no regime has enough history yet', () => {
    const r = byId('regime-edge-trust-floor').evaluate({ breached_count: 0, ready_count: 0, latest_computed_at: null }, now);
    expect(r.status).toBe('pass');
    expect(r.detail).toMatch(/not.*enough history|no regime/i);
  });

  // 2026-09-24: a breach used to WARN unconditionally. The breach is the mitigation's INPUT --
  // ml_calibration.py's regime_edge_weight() already shrinks every breached regime toward neutral
  // 0.5 and edge_adjusted_probability() consumes it live (HIGH_VOL measured AUC 0.473 -> weight
  // pinned at 0.0). Re-warning every morning about a state the system neutralises is what trains a
  // reader to skip the line. The check now grades MECHANISM health: a breach with the decay applied
  // is correct behaviour; a breach WITHOUT it is the genuine defect (full-confidence no-edge
  // scoring). The breach itself is still named in the detail, so nothing is hidden.
  it('regime-edge-trust-floor passes on a breach WHEN the decay is enabled (mitigation verified, no action)', () => {
    const r = byId('regime-edge-trust-floor').evaluate(
      { breached_count: 1, ready_count: 3, latest_computed_at: now.toISOString(), worst_breached_auc: 0.473, adjustment_enabled: true }, now);
    expect(r.status).toBe('pass');
    expect(r.detail).toMatch(/1 of 3/);
    // The no-edge regime stays visible in the report even though it is not a warning.
    expect(r.detail).toMatch(/0\.473/);
    expect(r.detail).toMatch(/shrinking each toward neutral/);
  });

  it('regime-edge-trust-floor FAILS on a breach when edge adjustment is disabled (unmitigated no-edge scoring)', () => {
    // The regression the old warn-only version could not express: the decay silently turning off
    // left a below-floor regime scoring at FULL confidence, which is strictly worse than a breach.
    const r = byId('regime-edge-trust-floor').evaluate(
      { breached_count: 2, ready_count: 3, latest_computed_at: now.toISOString(), worst_breached_auc: 0.473, adjustment_enabled: false }, now);
    expect(r.status).toBe('fail');
    expect(r.detail).toMatch(/2 of 3/);
    expect(r.detail).toMatch(/FULL confidence/);
  });

  it('regime-edge-trust-floor does not treat a missing adjustment flag as enabled (fails safe)', () => {
    // A NULL/unreadable flag must not silently satisfy the `if (!row?.adjustment_enabled)`
    // branch into the passing path -- if the row lacks the field entirely, treat it as off.
    const r = byId('regime-edge-trust-floor').evaluate(
      { breached_count: 1, ready_count: 1, latest_computed_at: now.toISOString() }, now);
    expect(r.status).toBe('fail');
  });

  it('regime-edge-trust-floor SQL reads the edge_adjustment_enabled app setting (not hard-coded)', () => {
    // The mechanism grade is only meaningful if the flag is actually read from the live setting --
    // a hard-coded assumption would make the new pass branch unfalsifiable.
    const sql = byId('regime-edge-trust-floor').sql!;
    expect(sql).toMatch(/edge_adjustment_enabled/);
    expect(sql).toMatch(/app_settings/);
  });

  it('regime-edge-trust-floor passes when every ready regime clears the trust floor', () => {
    const r = byId('regime-edge-trust-floor').evaluate(
      { breached_count: 0, ready_count: 2, latest_computed_at: now.toISOString(), adjustment_enabled: true }, now);
    expect(r.status).toBe('pass');
    expect(r.detail).toMatch(/clear the 0\.55 live-edge trust floor/);
  });

  // AF-20260927-08: the branches above can only see a BREACH. They are structurally blind to the
  // gate going inert, and "every ready regime clears the floor" (the pass directly above) is the
  // exact row that hides it -- it is indistinguishable from "nothing is ever shrunk anywhere".
  // These four cases pin both degenerate directions and, critically, that a discriminating
  // snapshot still passes (a guard that fired on every snapshot would carry no information either).
  it('regime-edge-trust-floor warns when every regime clips to weight 1.0 (the gate is a no-op)', () => {
    // The live 2026-09-25 snapshot, verbatim: per_regime_auc() moved to a horizon-stratified AUC,
    // every regime landed 0.57-0.62, and clip((auc-0.5)/0.05,0,1) returns 1.0 for all of them AND
    // for the __GLOBAL__ fallback -- so edge_adjusted_probability() passes win_probability through
    // unshrunk platform-wide while edge_adjustment_enabled=true advertises a live mitigation.
    const r = byId('regime-edge-trust-floor').evaluate(
      {
        breached_count: 0, ready_count: 4, latest_computed_at: now.toISOString(),
        adjustment_enabled: true,
        min_ready_auc: 0.5699789, max_ready_auc: 0.5971017, global_auc: 0.6082106,
      }, now);
    expect(r.status).toBe('warn');
    expect(r.detail).toMatch(/NO information/);
    expect(r.detail).toMatch(/UNSHRUNK/);
    // The numbers have to survive into the detail, or the reader cannot act on it.
    expect(r.detail).toMatch(/0\.5700\.\.0\.6082/);
    expect(r.detail).toMatch(/AF-20260927-08/);
  });

  it('regime-edge-trust-floor warns when every regime clips to weight 0.0 (the inverted no-op)', () => {
    // The mirror failure: a floor so far above the data that no regime can ever be credited.
    // Silence reads as health in both directions, so both must be caught.
    const r = byId('regime-edge-trust-floor').evaluate(
      {
        breached_count: 3, ready_count: 3, latest_computed_at: now.toISOString(),
        adjustment_enabled: true, worst_breached_auc: 0.41,
        min_ready_auc: 0.41, max_ready_auc: 0.4903, global_auc: 0.48,
      }, now);
    expect(r.status).toBe('warn');
    expect(r.detail).toMatch(/NO information/);
    expect(r.detail).toMatch(/cannot ever credit/);
  });

  it('regime-edge-trust-floor does NOT warn when the weights actually discriminate', () => {
    // Non-vacuity control: one regime partially trusted (0.52 -> 0.4), another fully (0.58 -> 1.0).
    // The gate is doing its job, so this must fall through to the ordinary mechanism grade.
    const r = byId('regime-edge-trust-floor').evaluate(
      {
        breached_count: 1, ready_count: 3, latest_computed_at: now.toISOString(),
        adjustment_enabled: true, worst_breached_auc: 0.52,
        min_ready_auc: 0.52, max_ready_auc: 0.58, global_auc: 0.56,
      }, now);
    expect(r.status).toBe('pass');
    expect(r.detail).not.toMatch(/NO information/);
  });

  it('regime-edge-trust-floor follows the gate onto calib_slope once it is populated', () => {
    // regime_edge_weight() prefers the measured slope from 2026-09-27; the check must grade the
    // field that actually drives the weight. Here the AUCs are the degenerate live 09-25 set
    // (all clipping to 1.0) while the slopes discriminate -- so a check still looking at AUC
    // would warn about a path the gate no longer uses.
    const r = byId('regime-edge-trust-floor').evaluate(
      {
        breached_count: 0, ready_count: 4, latest_computed_at: now.toISOString(),
        adjustment_enabled: true,
        min_ready_auc: 0.5699789, max_ready_auc: 0.5971017, global_auc: 0.6082106,
        min_ready_slope: 0.339, max_ready_slope: 0.812, global_slope: 0.5547,
      }, now);
    expect(r.status).toBe('pass');
    expect(r.detail).not.toMatch(/NO information/);
    // The verdict must report the field that actually drives the weight. Saying "clears the 0.55
    // trust floor" once the slope is live is true-but-irrelevant, and an unactionable digest line
    // is how a real one gets skipped.
    expect(r.detail).toMatch(/calib_slope/);
    expect(r.detail).toMatch(/0\.339\.\.0\.812/);
    expect(r.detail).toMatch(/no longer in the weight path/);
  });

  it('regime-edge-trust-floor keeps the AUC-formula wording while calib_slope is still NULL', () => {
    // Continuity: before ml_calibration.py populates the column, the AUC path IS the weight path,
    // so the verdict must still describe clip((auc-0.5)/0.05) and must NOT mention calib_slope.
    //
    // Note which branch this has to use, because it is the finding in miniature: under the AUC
    // formula, "no breach" means every ready AUC is >= 0.55, which ALL clamp to 1.0 -- so the
    // all-clear pass is UNREACHABLE by construction once AUC values are supplied, and the only
    // AUC state that discriminates is one where something sits below the floor. That degeneracy
    // above the floor is exactly why the weight was moved off AUC (AF-20260927-08).
    const r = byId('regime-edge-trust-floor').evaluate(
      {
        breached_count: 1, ready_count: 3, latest_computed_at: now.toISOString(),
        adjustment_enabled: true, worst_breached_auc: 0.52,
        min_ready_auc: 0.52, max_ready_auc: 0.58, global_auc: 0.56,   // weights 0.4 / 1.0 / 1.0
      }, now);
    expect(r.status).toBe('pass');
    expect(r.detail).toMatch(/clip\(\(auc-0\.5\)\/0\.05, 0, 1\)/);
    expect(r.detail).not.toMatch(/calib_slope/);
  });

  it('regime-edge-trust-floor still catches a degenerate slope, and says so in slope terms', () => {
    const r = byId('regime-edge-trust-floor').evaluate(
      {
        breached_count: 0, ready_count: 4, latest_computed_at: now.toISOString(),
        adjustment_enabled: true,
        min_ready_auc: 0.52, max_ready_auc: 0.58, global_auc: 0.56,
        min_ready_slope: 1.4, max_ready_slope: 2.0, global_slope: 1.6,
      }, now);
    expect(r.status).toBe('warn');
    expect(r.detail).toMatch(/calib_slope range/);
    expect(r.detail).toMatch(/UNSHRUNK/);
    // Must not prescribe the already-completed AUC-floor remedy when the slope is what is broken.
    expect(r.detail).not.toMatch(/predates calib_slope/);
  });

  it('regime-edge-trust-floor passes when different measured slopes are all zero or below (live 2026-12-21)', () => {
    // Different slopes on 55k-62k rows each are a measurement, not a stuck panel: win_probability is
    // uninformative everywhere, and shrinking it to 0.5 is the gate working.
    const row = {
      breached_count: 1, ready_count: 2, latest_computed_at: now.toISOString(), adjustment_enabled: true,
      worst_breached_auc: 0.469, min_ready_auc: 0.469, max_ready_auc: 0.555, global_auc: 0.532,
      min_ready_slope: -0.146, max_ready_slope: -0.0032, global_slope: -0.1097,
    };
    const r = byId('regime-edge-trust-floor').evaluate(row, now);
    expect(r.status).toBe('pass');
    expect(r.detail).toMatch(/win_probability adds nothing to any score/);
    // One value everywhere is still the stuck-panel signature, and an unapplied shrink is still a failure.
    expect(byId('regime-edge-trust-floor').evaluate(
      { ...row, min_ready_slope: -0.1, max_ready_slope: -0.1, global_slope: -0.1 }, now).status).toBe('warn');
    expect(byId('regime-edge-trust-floor').evaluate({ ...row, adjustment_enabled: false }, now).status).toBe('fail');
  });

  it('regime-edge-trust-floor SQL exposes both the AUC and the calib_slope range', () => {
    const sql = byId('regime-edge-trust-floor').sql!;
    expect(sql).toMatch(/min_ready_slope/);
    expect(sql).toMatch(/global_slope/);
  });

  it('regime-edge-trust-floor SQL exposes the AUC range the discrimination guard needs', () => {
    // The guard is only meaningful if evaluate() is actually fed these columns live -- without
    // them gateAucs is empty and the branch silently never runs (the failure mode this whole
    // finding is about, one layer down).
    const sql = byId('regime-edge-trust-floor').sql!;
    expect(sql).toMatch(/min_ready_auc/);
    expect(sql).toMatch(/max_ready_auc/);
    expect(sql).toMatch(/global_auc/);
  });

  it('regime-edge-trust-floor warns if its own snapshot has gone stale, even with no breach', () => {
    const fourDaysLater = new Date(now.getTime() + 4 * 86_400_000);
    const r = byId('regime-edge-trust-floor').evaluate(
      { breached_count: 0, ready_count: 2, latest_computed_at: now.toISOString() }, fourDaysLater);
    expect(r.status).toBe('warn');
    expect(r.detail).toMatch(/refresh/);
  });

  it('screener-sentiment-catalog-master-divergence passes when nothing to compare yet', () => {
    const r = byId('screener-sentiment-catalog-master-divergence').evaluate({ total: 0, mismatched: 0 }, now);
    expect(r.status).toBe('pass');
  });

  it('screener-sentiment-catalog-master-divergence passes when every pair agrees', () => {
    const r = byId('screener-sentiment-catalog-master-divergence').evaluate({ total: 900, mismatched: 0 }, now);
    expect(r.status).toBe('pass');
    expect(r.detail).toMatch(/agree/);
  });

  it('screener-sentiment-catalog-master-divergence warns below the 5% floor', () => {
    const r = byId('screener-sentiment-catalog-master-divergence').evaluate({ total: 1000, mismatched: 10 }, now);
    expect(r.status).toBe('warn');
    expect(r.detail).toMatch(/10\/1000/);
  });

  it('screener-sentiment-catalog-master-divergence fails above the 5% floor (matches the live AF-20260829-12/20 reading)', () => {
    const r = byId('screener-sentiment-catalog-master-divergence').evaluate({ total: 972, mismatched: 222 }, now);
    expect(r.status).toBe('fail');
    expect(r.detail).toMatch(/222\/972/);
  });

  it('NEGATIVE CONTROL: screener-sentiment-catalog-master-divergence SQL actually checks direction, not just inequality', () => {
    // A bare `<>` would also flag two rows that mean the same thing with different casing/wording
    // -- the check must specifically compare bullish/bearish/neutral, matching the class this
    // repo's cross-writer-collision-audit exists to catch.
    const sql = byId('screener-sentiment-catalog-master-divergence').sql!;
    expect(sql).toMatch(/bullish/);
    expect(sql).toMatch(/bearish/);
    expect(sql).toMatch(/neutral/);
    expect(sql).toMatch(/screener_catalog/);
    expect(sql).toMatch(/screener_master/);
  });

  it('NEGATIVE CONTROL: regime-edge-trust-floor does not false-positive on a Friday snapshot checked Monday evening', () => {
    // ml_calibration.py only runs weekdays (ml-daily-ops, '20 13 * * 1-5'). Friday 18:00 UTC to
    // Monday 20:00 UTC is 3.083 RAW calendar days -- pre-fix (plain daysStale) that alone clears
    // the >3 bar and prints the false "hasn't refreshed" warning purely off the Sat/Sun gap, even
    // though only Monday's own not-yet-arrived run is missing. tradingDaysStale subtracts the
    // 2 weekend days, giving ~1.08 -- correctly not stale. Live-caught 2026-08-17: this check's
    // own message read "3.1d" on a Monday for a Friday snapshot that hadn't missed anything.
    const fridaySnapshot = new Date('2026-08-14T18:00:00Z');
    const mondayEvening = new Date('2026-08-17T20:00:00Z');
    const r = byId('regime-edge-trust-floor').evaluate(
      { breached_count: 1, ready_count: 2, latest_computed_at: fridaySnapshot.toISOString() }, mondayEvening);
    // Must fall through to the breach-count branch (real signal), not the stale-refresh branch
    // (false alarm) -- the tell is which message comes back.
    expect(r.detail).toMatch(/1 of 2/);
    expect(r.detail).not.toMatch(/hasn't refreshed/);
  });

  it('technical-signals-freshness-coverage fails on the exact silent-collapse regression (low coverage, job still "fresh")', () => {
    const r = byId('technical-signals-freshness-coverage').evaluate(
      { total: 2000, scored: 40, last_date: '2026-07-19T00:00:00Z' }, now,
    );
    expect(r.status).toBe('fail');
    expect(r.detail).toMatch(/coverage/);
  });

  it('technical-signals-freshness-coverage does not false-fail on a Monday morning check for Friday data (regression 2026-08-10)', () => {
    // data-quality-daily runs 08:40 IST, well before technical-signals-daily's own 8:30am-4pm
    // IST weekday window has produced a fresh Monday row -- Friday's last scan is correctly
    // only ~0.7 trading-days old, not the ~2.7-3.1 raw calendar days that flagged this "fail"
    // every Monday until this check used tradingDaysStale() like its 3 siblings already did.
    const mondayMorning = new Date('2026-08-10T03:10:00Z');
    const r = byId('technical-signals-freshness-coverage').evaluate(
      { total: 2200, scored: 1800, last_date: '2026-08-07' }, mondayMorning,
    );
    expect(r.status).toBe('pass');
  });

  it('technical-signals-financial-ratio-delivery fails when fresh wide rows lost the ratio family', () => {
    const r = byId('technical-signals-financial-ratio-delivery').evaluate(
      { total: 2151, fcf_n: 0, coverage_n: 0, roce_n: 0, measured_date: '2026-10-23' }, now,
    );
    expect(r.status).toBe('fail');
    expect(r.detail).toMatch(/0\.0%/);
    expect(r.detail).toMatch(/2151/);
  });

  it('fundamental-observation-writer-contract fails on a removed archive trigger', () => {
    const check = byId('fundamental-observation-writer-contract');
    expect(check.evaluate({ covered: 3 }, now).status).toBe('fail');
    expect(check.evaluate({ covered: 4 }, now).status).toBe('pass');
  });

  it('earnings-revision-shadow-freshness requires a real research consumer snapshot', () => {
    const check = byId('earnings-revision-shadow-freshness');
    expect(check.evaluate({}, now).status).toBe('fail');
    expect(check.evaluate({ last_date: new Date(now).toISOString() }, now).status).toBe('pass');
  });

  it('calibration-shadow-integrity distinguishes empty, valid and retroactive records', () => {
    const check = byId('calibration-shadow-integrity');
    expect(check.evaluate({ total: 0, invalid: 0 }, now).status).toBe('warn');
    expect(check.evaluate({ total: 3, invalid: 0 }, now).status).toBe('pass');
    expect(check.evaluate({ total: 3, invalid: 1 }, now).status).toBe('fail');
  });

  it('technical-signals-financial-ratio-delivery passes at the measured healthy-session baseline', () => {
    const r = byId('technical-signals-financial-ratio-delivery').evaluate(
      { total: 2133, fcf_n: 1624, coverage_n: 1589, roce_n: 1589, measured_date: '2026-10-22' }, now,
    );
    expect(r.status).toBe('pass');
  });

  it('NEGATIVE CONTROL: mc-deals-news-freshness does not false-warn on a Friday row checked over the weekend', () => {
    // MoneyControl Deals only publishes on trading days. Raw daysStale() read a Friday row as
    // stale on the very next Sunday it was checked (>1 raw calendar day) -- live-confirmed
    // 2026-08-19 (/temporal-correctness-audit): warn on 18/74 sampled Sundays, 1/3 Saturdays,
    // 0/0 any weekday. tradingDaysStale() subtracts the Sat/Sun gap, same fix as
    // technical-signals-freshness-coverage above.
    const fridayRow = new Date('2026-08-14T18:00:00Z');
    const sunday = new Date('2026-08-16T20:00:00Z');
    const r = byId('mc-deals-news-freshness').evaluate({ last_date: fridayRow.toISOString() }, sunday);
    expect(r.status).toBe('pass');
  });

  it('technical-signals-freshness-coverage still fails a real multi-weekday outage', () => {
    const aWeekLater = new Date('2026-08-14T12:00:00Z');
    const r = byId('technical-signals-freshness-coverage').evaluate(
      { total: 2200, scored: 1800, last_date: '2026-08-07' }, aWeekLater,
    );
    expect(r.status).toBe('fail');
    expect(r.detail).toMatch(/old/);
  });

  it('technical-signals-range-bounds fails when any row violates RSI/probability bounds', () => {
    const r = byId('technical-signals-range-bounds').evaluate({ bad: 3 }, now);
    expect(r.status).toBe('fail');
  });

  it('technical-signals-range-bounds passes with zero violations', () => {
    const r = byId('technical-signals-range-bounds').evaluate({ bad: 0 }, now);
    expect(r.status).toBe('pass');
  });

  it('technical-signals-range-bounds reports the population it checked, so its detail moves', () => {
    const a = byId('technical-signals-range-bounds').evaluate({ bad: 0, total: 4331, rsi_n: 4331, wp_n: 4331 }, now);
    const b = byId('technical-signals-range-bounds').evaluate({ bad: 0, total: 0, rsi_n: 0, wp_n: 0 }, now);
    expect(a.detail).toContain('4331 rows');
    expect(a.detail).not.toBe(b.detail);
  });

  it('technical-signals-stuck-value fails when every row has the same signal_score', () => {
    const r = byId('technical-signals-stuck-value').evaluate({ distinct_scores: 1, total: 500 }, now);
    expect(r.status).toBe('fail');
  });

  it('technical-signals-stuck-value reads the latest session and fails only when that is over 3 trading days old', () => {
    const check = byId('technical-signals-stuck-value');
    const row = { distinct_scores: 900, total: 2300, last_date: '2026-07-16' };
    expect(check.sql).toContain('MAX(date)');
    expect(check.evaluate(row, new Date('2026-07-20T02:00:00Z')).status).toBe('pass');
    expect(check.evaluate(row, new Date('2026-07-24T02:00:00Z')).status).toBe('fail');
    expect(check.evaluate({ distinct_scores: 0, total: 0, last_date: null }, now).status).toBe('fail');
  });

  it('unified-recommendations-conviction-enum fails on an unrecognized value', () => {
    const r = byId('unified-recommendations-conviction-enum').evaluate({ bad: 2 }, now);
    expect(r.status).toBe('fail');
  });

  it('signal-outcomes-resolution-rate fails when most resolvable signals are stuck PENDING', () => {
    const r = byId('signal-outcomes-resolution-rate').evaluate({ total: 200, pending: 150 }, now);
    expect(r.status).toBe('fail');
  });

  it('signal-outcomes-resolution-rate passes when the backlog is mostly resolved', () => {
    const r = byId('signal-outcomes-resolution-rate').evaluate({ total: 200, pending: 10 }, now);
    expect(r.status).toBe('pass');
  });

  describe('model-registry-active-ensemble (ml-promotion-gate-review, 2026-08-15)', () => {
    it('fails when there is no active model at all', () => {
      const r = byId('model-registry-active-ensemble').evaluate(
        { active_trained_at: null, active_auc: null, last_run_at: null }, now);
      expect(r.status).toBe('fail');
    });

    it('passes a fresh active model with a fresh run', () => {
      const r = byId('model-registry-active-ensemble').evaluate(
        { active_trained_at: '2026-07-15T00:00:00Z', active_auc: 0.65,
          last_run_at: '2026-07-15T00:00:00Z' }, now);
      expect(r.status).toBe('pass');
    });

    it('warns when the retrain job itself has not run in a long time', () => {
      const r = byId('model-registry-active-ensemble').evaluate(
        { active_trained_at: '2026-05-01T00:00:00Z', active_auc: 0.65,
          last_run_at: '2026-05-01T00:00:00Z' }, now);
      expect(r.status).toBe('warn');
    });

    it('does NOT warn when the active model is old but the job has kept running and correctly rejecting -- the fix', () => {
      // The bug this check used to have: reading only the ACTIVE row's trained_at means a
      // weekly retrain that keeps correctly rejecting a still-best stale baseline (the
      // staleness-override safety valve hasn't fired yet) looked identical to a job that
      // stopped running entirely. promote_or_register() writes a model_registry row on every
      // run, promoted or rejected, so last_run_at is real evidence the job ran recently even
      // though the ACTIVE row is 60 days old.
      const r = byId('model-registry-active-ensemble').evaluate(
        { active_trained_at: '2026-05-01T00:00:00Z', active_auc: 0.65,
          last_run_at: '2026-07-15T00:00:00Z' }, now);
      expect(r.status).toBe('pass');
      expect(r.detail).toContain('active model is');
    });
  });

  // ml-promotion-gate-review, 2026-08-19: 'ensemble' was the only model_registry model_name with
  // a freshness check even though the other registry-backed engines write a row on
  // every run the same way -- pins that all of them got the same check, and derives the list from
  // DATA_QUALITY_CHECKS itself (not a hand-typed count) so a future model_promotion.py consumer
  // silently missing this coverage would fail here, per this repo's own "a hand-enumerated
  // allowlist only guards what someone remembered to list" lesson.
  // (cs_ranker/online_sgd dropped from this list 2026-08-31 with their deactivation — their
  // checks no longer exist in DATA_QUALITY_CHECKS by design, see dataQualityChecks.ts.)
  describe('model-registry-active-* covers every model_registry consumer (ml-promotion-gate-review, 2026-08-19)', () => {
    const now = new Date('2026-08-19T00:00:00Z');
    // BiLSTM dropped 2026-11-11: the DL retrain is retired (AF-20261111-01). exit_policy: AF-20261230-35.
    for (const modelName of ['confluence_ml']) {
      it(`model-registry-active-${modelName} exists and passes on a fresh model + fresh run`, () => {
        const r = byId(`model-registry-active-${modelName}`).evaluate(
          { active_trained_at: '2026-08-15T00:00:00Z', active_auc: 0.6,
            last_run_at: '2026-08-18T00:00:00Z' }, now);
        expect(r.status).toBe('pass');
      });

      it(`model-registry-active-${modelName} fails when there is no active model at all`, () => {
        const r = byId(`model-registry-active-${modelName}`).evaluate(
          { active_trained_at: null, active_auc: null, last_run_at: null }, now);
        expect(r.status).toBe('fail');
      });
    }
  });
});

describe('mc-consolidated-metrics-freshness (hand-rolled: needs a WHERE source_api filter the factory cannot express)', () => {
  const now = new Date('2026-08-03T12:00:00Z'); // a Monday
  const byId = (id: string) => DATA_QUALITY_CHECKS.find(c => c.id === id)!;

  it('filters on source_api so a sibling writer (et_marketstats) sharing this table cannot mask this source going stale', () => {
    // The mandate this check exists to satisfy is specifically that a bare MAX(fetched_at)
    // over the whole table would report "fresh" purely from et_marketstats' own daily writes.
    expect(byId('mc-consolidated-metrics-freshness').sql).toMatch(/source_api\s*=\s*'mc_consolidated'/);
  });

  it('is non-critical and reads an empty table as a soft warn, not a fail (request-time writer, no fixed schedule)', () => {
    const check = byId('mc-consolidated-metrics-freshness');
    expect(check.critical).toBe(false);
    const r = check.evaluate(undefined, now);
    expect(r.status).toBe('warn');
  });

  it('never fails even when very stale (sparse-by-nature style, matching insider-trades-recency)', () => {
    const sixtyDaysAgo = new Date(now.getTime() - 60 * 86_400_000).toISOString();
    const r = byId('mc-consolidated-metrics-freshness').evaluate({ last_date: sixtyDaysAgo }, now);
    expect(r.status).toBe('warn');
  });

  it('passes when a recent row exists', () => {
    const r = byId('mc-consolidated-metrics-freshness').evaluate({ last_date: now.toISOString() }, now);
    expect(r.status).toBe('pass');
  });
});

describe('trendlyne-screener-constituent-coverage (hand-rolled: per-screener, aggregate check cannot express it)', () => {
  const now = new Date('2026-08-03T12:00:00Z'); // a Monday
  const byId = (id: string) => DATA_QUALITY_CHECKS.find(c => c.id === id)!;
  const check = () => byId('trendlyne-screener-constituent-coverage');

  it('passes at the live-measured 2026-08-11 baseline (96/1003 gated upstream) — must not cry wolf on correct data', () => {
    const r = check().evaluate({ total: 1003, empty_count: 96 }, now);
    expect(r.status).toBe('pass');
    expect(r.detail).toContain('9.6%');
  });

  it('warns once the empty share grows clear of that baseline', () => {
    expect(check().evaluate({ total: 1003, empty_count: 200 }, now).status).toBe('warn');
  });

  it('fails on the shape a real parser regression takes — nsecode header renamed, every screener empties at once', () => {
    expect(check().evaluate({ total: 1003, empty_count: 1003 }, now).status).toBe('fail');
  });

  it('fails when discovery has never run, rather than dividing by zero into a false pass', () => {
    expect(check().evaluate({ total: 0, empty_count: 0 }, now).status).toBe('fail');
    expect(check().evaluate(undefined, now).status).toBe('fail');
  });
});

describe('bulk-endpoint-fetcher-coverage (hand-rolled: a fresh table is not a delivered feature, AF-20260904-01/02/03)', () => {
  it('does not warn on the 2026-11-27 pre-open day: the exchange book itself held 2,139 names (AF-20261128-03)', () => {
    // nse_stocks had grown to 2,594 rows, past the source's own 45-day best of 2,502
    const row = { canon_universe: 2594, fno_universe: 218, bhav_n: 2500, preopen_n: 2133, preopen_universe: 2502, opt_n: 218 };
    const evaluate = (r: Record<string, unknown>) => DATA_QUALITY_CHECKS.find(c => c.id === 'bulk-endpoint-fetcher-coverage')!.evaluate(r, new Date());
    expect(evaluate(row).status).toBe('pass');
    expect(evaluate({ ...row, preopen_n: 1900 }).status).toBe('warn');
    // a master that keeps growing must not drag the line back over healthy days
    expect(evaluate({ ...row, canon_universe: 3200, bhav_n: 3100 }).status).toBe('pass');
    // and a source whose own ceiling has collapsed still fails against the master
    expect(evaluate({ ...row, preopen_n: 210, preopen_universe: 210 }).status).toBe('fail');
  });

  const byId = (id: string) => DATA_QUALITY_CHECKS.find(c => c.id === id)!;
  const check = () => byId('bulk-endpoint-fetcher-coverage');
  const healthyRow = {
    canon_universe: 2366, fno_universe: 210,
    bhav_n: 2329, bhav_date: '2026-09-04',
    preopen_n: 2364, preopen_date: '2026-09-04',
    opt_n: 160, opt_date: '2026-09-04',
  };

  it('passes at the live-measured 2026-09-04 baseline for all three tables — must not cry wolf on correct data', () => {
    expect(check().evaluate(healthyRow, new Date()).status).toBe('pass');
  });

  it('fails on the exact shape AF-20260904-01 measured: bhavcopy-style table collapses to a sliver of the canonical universe', () => {
    // mc_pattern_signals' real 2,338 -> 68 collapse, reproduced against nse_universe_history's
    // shape (not literally that table, which this check deliberately excludes per its own
    // comment — the point is the mechanism, a bulk response containing only currently-active
    // rows instead of one row per symbol).
    const r = check().evaluate({ ...healthyRow, bhav_n: 68 }, new Date());
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('nse_universe_history');
  });

  it('fails on the exact shape this session measured live: preopen stuck at the F&O-only count for a week', () => {
    const r = check().evaluate({ ...healthyRow, preopen_n: 210 }, new Date());
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('preopen_stock_snapshot');
  });

  it('does not fail so_option_chain at its normal ~72-78% F&O-coverage band', () => {
    expect(check().evaluate({ ...healthyRow, opt_n: 151 }, new Date()).status).toBe('pass');
  });

  it('fails so_option_chain on the real 2026-09-01 dip (36/210), but not the normal band', () => {
    const r = check().evaluate({ ...healthyRow, opt_n: 36 }, new Date());
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('so_option_chain');
  });

  it('fails outright when nse_stocks itself is empty rather than dividing by zero into a false pass', () => {
    expect(check().evaluate({ ...healthyRow, canon_universe: 0 }, new Date()).status).toBe('fail');
    expect(check().evaluate(undefined, new Date()).status).toBe('fail');
  });

  it('REGRESSION GUARD: preopen is graded against its OWN demonstrated ceiling, not the canonical universe', () => {
    // The live 2026-09-24 shape that produced the false alarm: 2,208 symbols on a day whose own
    // trailing-45d ceiling was 2,479. Against canon_universe (2,366) that reads 93.3% and warned
    // every morning; the feed was healthy and 2,208 is the middle of its own range.
    // 2208/2479 = 89.1% -> above the 85% warn floor, so this must PASS.
    const liveShape = { ...healthyRow, preopen_n: 2208, preopen_universe: 2479 };
    expect(check().evaluate(liveShape, new Date()).status).toBe('pass');

    // ...and the check must still catch a genuine collapse against that SAME denominator. The
    // 210-symbol F&O-only stuck state is the exact regression this check was written for
    // (AF-20260904-01); 210/2479 = 8.5%, far below the 60% fail floor.
    const collapse = check().evaluate({ ...liveShape, preopen_n: 210 }, new Date());
    expect(collapse.status).toBe('fail');
    expect(collapse.detail).toContain('preopen_stock_snapshot');

    // The whole point of a max-based ceiling: a sustained collapse must not be able to
    // re-baseline itself into a pass. Feeding back a window whose max has ratcheted down to the
    // collapsed value cannot rescue it, because the fail floor is absolute -- but the SQL must
    // also never report a denominator BELOW the worst healthy day, which is why it uses MAX.
    expect(check().evaluate({ ...liveShape, preopen_n: 210, preopen_universe: 210 }, new Date()).status).toBe('fail');
  });

  it('falls back to the canonical universe for preopen only when the SQL supplies no measured ceiling', () => {
    // A table with no 45-day history has nothing to learn a ceiling from; the old denominator is
    // then strictly better than dividing by zero, and the empty-table branch still fails.
    expect(check().evaluate({ ...healthyRow, preopen_n: 2364 }, new Date()).status).toBe('pass');
  });

  it('a healthy preopen day can never trip the warn band, but a partial degradation still surfaces', () => {
    // warnBelow 0.85 = 2,107 symbols, i.e. below the WORST healthy session measured (2,179).
    // 2,179/2,479 = 87.9% passes; 1,900/2,479 = 76.6% warns.
    expect(check().evaluate({ ...healthyRow, preopen_n: 2179, preopen_universe: 2479 }, new Date()).status).toBe('pass');
    const r = check().evaluate({ ...healthyRow, preopen_n: 1900, preopen_universe: 2479 }, new Date());
    expect(r.status).toBe('warn');
    expect(r.detail).toContain('preopen_stock_snapshot');
  });
});

describe('generated freshness checks (TABLE_FRESHNESS_CHECKS via makeFreshnessCheck)', () => {
  const now = new Date('2026-08-03T12:00:00Z'); // a Monday
  const byId = (id: string) => DATA_QUALITY_CHECKS.find(c => c.id === id)!;

  it('a critical, standard 3-tier check (nse_universe_history) fails on an empty table', () => {
    const r = byId('nse-universe-history-freshness').evaluate(undefined, now);
    expect(r.status).toBe('fail');
  });

  it('a non-critical standard check reads empty as a warn, not a fail', () => {
    const r = byId('so-option-chain-freshness').evaluate(undefined, now);
    expect(r.status).toBe('warn');
  });

  it('a "sparse by nature" check (no failDays) never returns fail, only warn/pass', () => {
    // 66 days stale -- would be a hard fail under a standard 3-tier threshold.
    const r = byId('insider-transactions-recency').evaluate({ last_date: '2026-05-29' }, now);
    expect(r.status).toBe('warn');
    expect(r.detail).toMatch(/sparse by nature/);
  });

  it('mf-sector-allocation-recency (found empty by this very sweep) reads as warn on a real empty table', () => {
    const r = byId('mf-sector-allocation-recency').evaluate(undefined, now);
    expect(r.status).toBe('warn');
    // The reason this table is empty is known and upstream (AMFI's portfolio-disclosure
    // endpoint now serves the scheme master list), so the daily report must SAY that rather
    // than repeat a bare "is empty" every morning -- a re-stated, already-triaged alert is
    // the kind that trains people to skim the report and miss a genuinely new failure.
    expect(r.detail).toMatch(/^mf_sector_allocation is empty/);
    expect(r.detail).toMatch(/AMFI/);
  });

  it('emptyDetail is opt-in -- a table without one still gets the bare default', () => {
    // Negative control for the field added alongside the AMFI note above: if the factory ever
    // starts applying one check's emptyDetail to another's, this catches it.
    const r = byId('mf-stock-holdings-recency').evaluate(undefined, now);
    expect(r.status).toBe('warn');
    expect(r.detail).toBe('mf_stock_holdings is empty');
  });

  it('mf_stock_holdings stays green across its monthly cadence and warns on a skipped month', () => {
    // 2026-11-06: August month-end, first fetched 10-02, next due 11-07 -- the cadence's own peak.
    const check = byId('mf-stock-holdings-recency');
    const asOf = new Date('2026-11-06T03:00:00Z');
    expect(check.evaluate({ last_date: '2026-08-31' }, asOf).status).toBe('pass');
    expect(check.evaluate({ last_date: '2026-07-31' }, asOf).status).toBe('warn');
  });

  it('trading-day-aware checks absorb a weekend gap (Friday data on a Monday check)', () => {
    // Same regression shape as the ohlcv/fii-dii/market-regimes fix above, exercised through
    // the generic factory this time instead of a bespoke evaluate().
    const r = byId('nse-universe-history-freshness').evaluate({ last_date: '2026-07-31' }, now);
    expect(r.status).toBe('pass');
  });

  it('confluence-signals-freshness is NOT trading-day-aware, but tolerates the real 9h30m daily skip window', () => {
    // Fixed 2026-08-07: confluence-compute does NOT run every 30 minutes every day (that was
    // the bug this threshold was originally, wrongly, sized around) -- processConfluenceCompute
    // deliberately skips ALL real writes for ~9.5h/trading day (isMarketOpen() 9:15am-3:30pm PLUS
    // isConfluenceComputeWindow()'s wider 8am-9:15am/3:30pm-5pm skip -- see confluence.jobs.ts).
    // A naive hour-scale threshold false-alarmed WARN then CRITICAL FAIL every single trading
    // day -- live-caught via `npm run dq:check` mid-warn at 10am IST.
    //
    // Re-calibrated 2026-09-24 (AF-20260924-04): the window's LAST compute slot is 07:30 IST
    // (jobRegistry's lateDeadlineCronPatterns end at UTC 02:00), not 08:00, so the true
    // structural gap is 07:30 -> 17:00 = 9h30m. warnDays 0.375 was EXACTLY 9.00h, which made a
    // WARN an arithmetic certainty inside the last 30 minutes of every normal day -- live-caught
    // 16:48 IST at a 9.31h gap with the 17:00 run 12 minutes away. Now 0.42d = 10.08h.
    //
    // The pins below are the real numbers, not round ones chosen to look tidy: 9h sits inside the
    // legitimate 9h30m gap and must PASS; 10.5h is past it and must WARN; 13h must still FAIL, so
    // the abnormal 15h scheduler-pause case this check exists for is still reported.
    const threeHoursAgo = new Date(now.getTime() - 3 * 3_600_000).toISOString();
    expect(byId('confluence-signals-freshness').evaluate({ last_date: threeHoursAgo }, now).status).toBe('pass');
    const nineHoursAgo = new Date(now.getTime() - 9 * 3_600_000).toISOString();
    expect(byId('confluence-signals-freshness').evaluate({ last_date: nineHoursAgo }, now).status).toBe('pass');
    const tenAndAHalfHoursAgo = new Date(now.getTime() - 10.5 * 3_600_000).toISOString();
    expect(byId('confluence-signals-freshness').evaluate({ last_date: tenAndAHalfHoursAgo }, now).status).toBe('warn');
    const thirteenHoursAgo = new Date(now.getTime() - 13 * 3_600_000).toISOString();
    expect(byId('confluence-signals-freshness').evaluate({ last_date: thirteenHoursAgo }, now).status).toBe('fail');
    // A weekend gap must still NOT be absorbed here (not trading-day-aware) -- Saturday's data
    // is genuinely stale by Monday, far beyond even the widened threshold.
    const satMorning = new Date(now.getTime() - 2.2 * 86_400_000).toISOString();
    expect(byId('confluence-signals-freshness').evaluate({ last_date: satMorning }, now).status).toBe('fail');
  });

  it('nativeDateColumn casts the aggregate to ::text in the generated SQL', () => {
    // macro_asset_prices.date is a native Postgres DATE column (see stock_ohlcv precedent).
    // The cast sits outside MAX() so an index on the column stays usable.
    expect(byId('macro-asset-prices-freshness').sql).toMatch(/MAX\(date\)::text/);
  });

  it('news-sentiment-freshness is NOT trading-day-aware (news lands 7 days a week) and does not absorb a weekend gap', () => {
    // A tradingDayAware:true check would forgive a Fri->Mon gap (~2 weekend days subtracted)
    // and read this as fresh. This table is fed by RSS/Google News/BSE/GNews around the
    // clock, so the same raw gap must still register as stale, never silently absorbed to 'pass'.
    const satMorning = new Date(now.getTime() - 2.2 * 86_400_000).toISOString();
    expect(byId('news-sentiment-freshness').evaluate({ last_date: satMorning }, now).status).toBe('warn');

    // Comfortably past failDays=3 with no weekend-forgiveness applied -> fail.
    const fourDaysAgo = new Date(now.getTime() - 4 * 86_400_000).toISOString();
    expect(byId('news-sentiment-freshness').evaluate({ last_date: fourDaysAgo }, now).status).toBe('fail');
  });

  it('news-sentiment-freshness reads empty as a warn (non-critical)', () => {
    const r = byId('news-sentiment-freshness').evaluate(undefined, now);
    expect(r.status).toBe('warn');
  });

  it('mc-swot-history-freshness (request-time writer, no fixed schedule) never fails, only warns/passes', () => {
    const check = byId('mc-swot-history-freshness');
    expect(check.critical).toBe(false);
    const sixtyDaysAgo = new Date(now.getTime() - 60 * 86_400_000).toISOString();
    expect(check.evaluate({ last_date: sixtyDaysAgo }, now).status).toBe('warn');
    expect(check.evaluate({ last_date: now.toISOString() }, now).status).toBe('pass');
  });
});

describe('runDataQualityChecks (orchestration)', () => {
  beforeEach(() => { mockRow.current = undefined; });

  it('produces one result per registered check, never throwing on a bad row shape', async () => {
    const results = await runDataQualityChecks(new Date('2026-07-19T12:00:00Z'));
    expect(results.length).toBe(DATA_QUALITY_CHECKS.length);
    for (const r of results) {
      expect(['pass', 'warn', 'fail', 'error']).toContain(r.status);
    }
  });

  // A removed check's last verdict stayed readable forever: persistResult() upserts per
  // check_id and never deletes, so 'deploy-drift'/'port-drift' (removed 2026-08-29) were still
  // being reported as failing by the daily digest on 2026-08-31. Both halves are guarded — the
  // sweep purges, and the read filters — because either alone leaves one path exposed.
  it('purges snapshot rows for check ids the sweep did not produce', async () => {
    dbRunCalls.length = 0;
    await runDataQualityChecks(new Date('2026-07-19T12:00:00Z'));

    const purge = dbRunCalls.find(c => /DELETE FROM data_quality_results/i.test(c.sql));
    expect(purge, 'sweep must delete rows for checks that no longer exist').toBeDefined();
    expect(purge!.sql).toMatch(/NOT IN/i);
    expect(purge!.params.length).toBe(DATA_QUALITY_CHECKS.length);
    expect(purge!.params).toContain(DATA_QUALITY_CHECKS[0].id);
    expect(purge!.params).not.toContain('deploy-drift');
  });

  // dq-uninformative-checks grades HISTORY, so it needs the same live-set guard the purge above
  // provides for the snapshot table. Without it the 30-day window keeps re-reporting checks that
  // were deleted: AF-20260930-15 removed semantic-claim-freshness / semantic-evidence-freshness on
  // 2026-09-30 (they had no producer, so their verdict could never vary -- which is precisely what
  // made them look stuck), and on 2026-10-01 dq-uninformative-checks still named them, reporting
  // the completed fix as unfixed. Deleting a stuck check could only ever clear the alert 30 days
  // later, and would re-report every single day in between.
  it('dq-uninformative-checks only judges check ids that still exist', () => {
    const check = DATA_QUALITY_CHECKS.find(c => c.id === 'dq-uninformative-checks');
    expect(check, 'dq-uninformative-checks must remain registered').toBeDefined();
    expect(check!.sql).toMatch(/check_id\s+IN\s*\(\s*SELECT\s+check_id\s+FROM\s+data_quality_results\s*\)/i);
  });

  // Regression guard for a self-inflicted break during that fix: the SQL lives in a template
  // literal, so a backtick-quoted identifier in a comment TERMINATES the string and the whole
  // module fails to parse (esbuild: Expected "}" but found "data_quality_results").
  it('every check SQL template is parseable -- no backticks inside a sql literal', () => {
    const offenders = DATA_QUALITY_CHECKS.filter(c => typeof c.sql === 'string' && c.sql.includes('`'));
    expect(
      offenders.map(c => c.id),
      'a backtick inside a check sql template literal breaks the module at parse time',
    ).toEqual([]);
  });

  // 169 checks ran strictly one at a time: 45.7s warm / 93.2s cold per sweep (measured
  // 2026-09-11), every 15 minutes. Each check is an independent pool query, so a small fixed
  // number may run at once -- bounded so a sweep never takes a large share of the 22-connection
  // pool the request path also uses.
  it('runs checks concurrently, bounded by DQ_CHECK_CONCURRENCY, in registry order', async () => {
    let inFlight = 0;
    let peak = 0;
    vi.mocked(dbGet).mockImplementation(async () => {
      inFlight++;
      peak = Math.max(peak, inFlight);
      await new Promise(r => setTimeout(r, 2));
      inFlight--;
      return mockRow.current;
    });
    try {
      const results = await runDataQualityChecks(new Date('2026-07-19T12:00:00Z'));
      expect(peak).toBeGreaterThan(1);
      expect(peak).toBeLessThanOrEqual(DQ_CHECK_CONCURRENCY);
      expect(results.map(r => r.id)).toEqual(DATA_QUALITY_CHECKS.map(c => c.id));
    } finally {
      vi.mocked(dbGet).mockImplementation(async () => mockRow.current);
    }
  });

  it('the 15-minute sweep reuses a recent pass of a whole-table invariant, never a failure', async () => {
    const sqlOf = (id: string) => DATA_QUALITY_CHECKS.find(c => c.id === id)!.sql;
    const heavy = sqlOf('signal-outcomes-label-definition-consistent');
    const reads = () => vi.mocked(dbGet).mock.calls.filter(([sql]) => sql === heavy).length;
    const at = (hhmm: string) => new Date(`2026-07-21T${hhmm}:00Z`);
    const sweep = { reuseRecentPasses: true };

    vi.mocked(dbGet).mockClear();
    mockRow.current = { mixed_sources: 1 };
    await runDataQualityChecks(at('12:00'), sweep);
    await runDataQualityChecks(at('12:15'), sweep);
    expect(reads(), 'a failing invariant is read on every sweep').toBe(2);

    mockRow.current = { mixed_sources: 0 };
    await runDataQualityChecks(at('12:30'), sweep);
    expect(reads()).toBe(3);
    dbRunCalls.length = 0;
    const reused = await runDataQualityChecks(at('12:45'), sweep);
    expect(reads(), 'a fresh pass is reused').toBe(3);
    expect(reused.find(r => r.id === 'signal-outcomes-label-definition-consistent')?.status).toBe('pass');
    expect(dbRunCalls.some(c => /INTO data_quality_results/i.test(c.sql)
      && c.params[0] === 'signal-outcomes-label-definition-consistent'), 'checked_at keeps the real read time').toBe(false);

    await runDataQualityChecks(at('13:00'));
    expect(reads(), 'the daily report always reads').toBe(4);
    await runDataQualityChecks(at('19:30'), sweep);
    expect(reads(), 'the pass expires after six hours').toBe(5);
  });

  it('the sweep reuses a warning of the full-history price check, which a few open names keep on warn for weeks', async () => {
    const { sql } = DATA_QUALITY_CHECKS.find(c => c.id === 'stock-closes-match-exchange-history')!;
    const reads = () => vi.mocked(dbGet).mock.calls.filter(([q]) => q === sql).length;
    const status = (rs: { id: string; status: string }[]) => rs.find(r => r.id === 'stock-closes-match-exchange-history')!.status;
    vi.mocked(dbGet).mockClear();
    mockRow.current = { compared: 10, wrong: 2, stocks: 1, examples: 'HHH 2' };
    await runDataQualityChecks(new Date('2026-07-23T12:00:00Z'), { reuseRecentPasses: true });
    expect(status(await runDataQualityChecks(new Date('2026-07-23T12:15:00Z'), { reuseRecentPasses: true }))).toBe('warn');
    expect(reads()).toBe(1);
    await runDataQualityChecks(new Date('2026-07-24T21:30:00Z'), { reuseRecentPasses: true });
    expect(reads(), 'it expires like a pass').toBe(2);
  });

  // AF-20261224-60: each of these read 100 MB or more in the 12:25 IST sweep of 2026-12-24.
  it('the sweep reuses a pass of every heavy non-critical check, and never of a critical one', async () => {
    const heavy = [
      'marketsmojo-latest-quarter-coverage', 'semantic-market-evidence-freshness', 'technical-signals-provenance-timestamps',
      'ur-engine-score-zero-not-null', 'screener-history-log-open-episodes-unique', 'et-marketstats-screener-stocks-freshness',
      'bulk-endpoint-fetcher-coverage', 'synthetic-neutral-outcomes', 'outcomes-impossible-excursion', 'ohlcv-exit-carryforward',
      'win-probability-scored-in-time', 'screener-membership-run-integrity', 'ohlcv-unflagged-ghost-bar',
      'signal-provenance-monotonic', 'semantic-decision-outcome-freshness', 'ur-engine-dispersion-collapse',
    ];
    const byId = new Map(DATA_QUALITY_CHECKS.map(c => [c.id, c]));
    expect(heavy.filter(id => !byId.get(id)?.reusePassForMs)).toEqual([]);
    expect(DATA_QUALITY_CHECKS.filter(c => c.critical && c.reusePassForMs).map(c => c.id)).toEqual([]);

    const freshness = byId.get('semantic-market-evidence-freshness')!;
    const reads = () => vi.mocked(dbGet).mock.calls.filter(([sql]) => sql === freshness.sql).length;
    vi.mocked(dbGet).mockClear();
    mockRow.current = { last_date: '2026-07-22' };
    await runDataQualityChecks(new Date('2026-07-22T12:00:00Z'), { reuseRecentPasses: true });
    await runDataQualityChecks(new Date('2026-07-22T12:15:00Z'), { reuseRecentPasses: true });
    expect(reads(), 'a table-freshness pass is reused too').toBe(1);
  });

  it('persists every check before purging orphans', async () => {
    dbRunCalls.length = 0;
    await runDataQualityChecks(new Date('2026-07-19T12:00:00Z'));
    const purgeAt = dbRunCalls.findIndex(c => /DELETE FROM data_quality_results/i.test(c.sql));
    const snapshots = dbRunCalls.slice(0, purgeAt).filter(c => /INSERT INTO data_quality_results/i.test(c.sql));
    expect(snapshots.length).toBe(DATA_QUALITY_CHECKS.length);
  });

  // AF-20260929-02: on 2026-09-28 ~23:55 IST every shared-pool slot was held by the post-close
  // cluster past the 15s checkout timeout, so five checks recorded "timeout exceeded when trying
  // to connect" and paged Telegram -- while the very next sweep 20 minutes later passed all of
  // them. Each check's read now goes through withTransientRetry with a budget deliberately wider
  // than pgQuery's built-in ~4.3s; this pins the wiring (the retry semantics are covered in
  // pgClient.test.ts's withTransientRetry cases).
  it('reads every check through the wider transient-retry budget', async () => {
    withTransientRetryMock.mockClear();
    await runDataQualityChecks(new Date('2026-07-19T12:00:00Z'));
    expect(withTransientRetryMock).toHaveBeenCalledTimes(DATA_QUALITY_CHECKS.length);
    expect(withTransientRetryMock).toHaveBeenCalledWith(expect.any(Function), [5_000, 20_000]);
  });

  // 2026-09-20 re-verification: job_heartbeat held one row per check id (markAlerted()'s
  // Telegram-dedupe insert) with last_status=NULL / run_count=0 forever -- NULL reads as
  // "unmonitored", not healthy. The sweep is now the producer for its own check ids: a
  // job_heartbeat upsert per check, and deliberately NO job_run_history append (that would
  // be ~169 checks × ~96 sweeps/day of noise in a table whose job is real run attribution).
  it('stamps a job_heartbeat row per check (liveness) without appending job_run_history', async () => {
    dbRunCalls.length = 0;
    await runDataQualityChecks(new Date('2026-07-19T12:00:00Z'));

    const heartbeats = dbRunCalls.filter(c => /INSERT INTO job_heartbeat/i.test(c.sql));
    expect(heartbeats.length).toBe(DATA_QUALITY_CHECKS.length);
    expect(new Set(heartbeats.map(c => c.params[0]))).toEqual(new Set(DATA_QUALITY_CHECKS.map(c => c.id)));
    // recordHeartbeat() appends job_run_history on every call; the DQ writer must not.
    expect(dbRunCalls.some(c => /INSERT INTO job_run_history/i.test(c.sql))).toBe(false);
    // Same lifetime-counter convention as jobHeartbeat.ts's UPSERT_SQL: increment, never set.
    for (const hb of heartbeats) {
      expect(hb.sql).toMatch(/run_count\s*=\s*job_heartbeat\.run_count \+ 1/);
      expect(hb.sql).toMatch(/ON CONFLICT\(job_name\) DO UPDATE/i);
      expect(['success', 'failed']).toContain(hb.params[1]);
    }
  });
});

describe('getLatestDataQualityResults (decommissioned-check leakage)', () => {
  beforeEach(() => { mockRows.current = []; });

  it('drops persisted rows whose check no longer exists in the registry', async () => {
    const liveId = DATA_QUALITY_CHECKS[0].id;
    mockRows.current = [
      { check_id: liveId, label: 'live', category: 'reference', critical: 1, status: 'pass', detail: 'ok' },
      { check_id: 'deploy-drift', label: 'gone', category: 'reference', critical: 1, status: 'fail', detail: 'checker stopped' },
    ];

    const results = await getLatestDataQualityResults();

    expect(results.map(r => r.id)).toEqual([liveId]);
    expect(results.some(r => r.status === 'fail')).toBe(false);
  });
});

// ── pg-backup-recency ────────────────────────────────────────────────────────────────
// scripts/backup_pg.py existed since P5 hardening but was scheduled NOWHERE, so it had never
// run — and no check could reveal that, because a backup leaves no trace in any data table.
// The "never ran" case below is the one that was live until 2026-08-19; it must be a hard
// fail, not a pass-by-absence, or this check reproduces the very blind spot it exists to close.
describe('pg-backup-recency', () => {
  const byId = (id: string) => DATA_QUALITY_CHECKS.find(c => c.id === id)!;
  const now = new Date('2026-08-19T12:00:00Z');
  const daysAgo = (n: number) => new Date(now.getTime() - n * 86_400_000).toISOString();

  it('is critical because logical-corruption recovery depends on a verified dump', () => {
    expect(byId('pg-backup-recency').critical).toBe(true);
  });

  it('FAILS when no heartbeat row exists (the never-scheduled case, live until 2026-08-19)', () => {
    const r = byId('pg-backup-recency').evaluate(undefined, now);
    expect(r.status).toBe('fail');
    expect(r.detail).toMatch(/never run/i);
  });

  it('FAILS when the job has run but never once succeeded', () => {
    const r = byId('pg-backup-recency').evaluate(
      { last_status: 'failed', last_run_at: daysAgo(0.5), last_success_at: null, last_error: 'disk full' },
      now,
    );
    expect(r.status).toBe('fail');
    expect(r.detail).toMatch(/NEVER succeeded/i);
    expect(r.detail).toMatch(/disk full/);
  });

  it('passes on a fresh verified backup', () => {
    const r = byId('pg-backup-recency').evaluate(
      { last_status: 'success', last_run_at: daysAgo(0.4), last_success_at: daysAgo(0.4), last_error: null },
      now,
    );
    expect(r.status).toBe('pass');
  });

  it('warns after a missed nightly slot, fails after two overdue recovery opportunities', () => {
    const check = byId('pg-backup-recency');
    const at = (d: number) => check.evaluate(
      { last_status: 'success', last_run_at: daysAgo(d), last_success_at: daysAgo(d), last_error: null },
      now,
    ).status;
    expect(at(1.5)).toBe('warn');
    expect(at(2.5)).toBe('fail');
    expect(at(4)).toBe('fail');
  });

  it('does not call a 45-hour recovery point healthy after a missed nightly slot', () => {
    const check = byId('pg-backup-recency');
    const at = (hours: number) => check.evaluate(
      { last_status: 'success', last_run_at: daysAgo(hours / 24),
        last_success_at: daysAgo(hours / 24), last_error: null },
      now,
    ).status;
    expect(at(24)).toBe('pass');
    expect(at(45)).toBe('warn');
    expect(at(53)).toBe('fail');
  });

  it('warns when a verified backup is recent but the LATEST run failed', () => {
    // The dangerous middle state: yesterday's dump is fine, tonight's silently broke. Without
    // this branch the check reads 'pass' and the failure is invisible until the gap widens.
    const r = byId('pg-backup-recency').evaluate(
      { last_status: 'failed', last_run_at: daysAgo(0.2), last_success_at: daysAgo(1.2),
        last_error: 'pg_restore --list failed (corrupt dump?)' },
      now,
    );
    expect(r.status).toBe('warn');
    expect(r.detail).toMatch(/MOST RECENT run failed/);
  });

  it('keeps the fatal error after lengthy pg_dump warnings', () => {
    const r = byId('pg-backup-recency').evaluate(
      { last_status: 'failed', last_run_at: daysAgo(0.2), last_success_at: daysAgo(1.2),
        last_error: `${'circular foreign key warning; '.repeat(30)}There is not enough space on the disk.` },
      now,
    );
    expect(r.detail).toContain('not enough space on the disk');
  });

  it('does NOT weekend-adjust — a Saturday disk loss costs as much as a Tuesday one', () => {
    // Deliberately not tradingDaysStale(): the DB accumulates rows 24/7. If this ever gets
    // "fixed" to be trading-day-aware, a Fri→Mon outage would read as ~1 day and pass.
    const monday = new Date('2026-08-17T03:10:00Z');           // Monday
    const r = byId('pg-backup-recency').evaluate(
      { last_status: 'success', last_run_at: '2026-08-13T20:00:00Z',
        last_success_at: '2026-08-13T20:00:00Z', last_error: null },
      monday,
    );
    expect(r.status).toBe('fail');
  });
});

// NOTE: the 'deploy-drift' describe block (and the 'port-drift' check, which had no
// dedicated tests) were removed 2026-08-29 (AF-20260829-17) along with their DATA_QUALITY_CHECKS
// entries — see dataQualityChecks.ts's note at the removal site for why.

// ── Regression guards for the four defects the 2026-08-11 audit found live ────────────
// Each was invisible for weeks because the table was fresh and full the whole time -- just
// full of the wrong rows. Freshness checks cannot catch any of them, which is why these
// evaluate() bodies exist. The SQL was validated by running it against live Postgres; these
// tests pin the decision logic, including that a clean table does NOT alarm.
describe('audit regression guards (2026-08-11)', () => {
  const find = (id: string) => {
    const c = DATA_QUALITY_CHECKS.find(x => x.id === id);
    expect(c, `check ${id} is not registered`).toBeDefined();
    return c!;
  };
  const now = new Date('2026-08-11T12:00:00Z');

  it('ghost-symbol check fails when a ranked symbol has no price history', () => {
    const c = find('unified-recommendations-ghost-symbols');
    expect(c.evaluate({ ghosts: 29014 }, now).status).toBe('fail');
    expect(c.evaluate({ ghosts: 29014 }, now).detail).toContain('--ghost-recommendations');
    expect(c.evaluate({ ghosts: 0 }, now).status).toBe('pass');
    expect(c.critical).toBe(true);
  });

  it('trading-day check fails on a snapshot dated to a closed day', () => {
    const c = find('unified-recommendations-trading-day');
    expect(c.evaluate({ bad_days: 4 }, now).status).toBe('fail');
    expect(c.evaluate({ bad_days: 4 }, now).detail).toContain('logical_session_date');
    expect(c.evaluate({ bad_days: 0, total_days: 1, latest_day: '2026-10-30' }, now).status).toBe('pass');
    expect(c.sql).toContain('COALESCE(s.is_suspect, 0) = 0');
  });

  it('trading-day check reports the inspected population and does not pass an empty table', () => {
    const c = find('unified-recommendations-trading-day');
    expect(c.evaluate({ bad_days: 0, total_days: 0, latest_day: null }, now).status).not.toBe('pass');
    const first = c.evaluate({ bad_days: 0, total_days: 12, latest_day: '2026-10-30' }, now);
    const next = c.evaluate({ bad_days: 0, total_days: 13, latest_day: '2026-11-02' }, now);
    expect(first.status).toBe('pass');
    expect(first.detail).toContain('12');
    expect(first.detail).toContain('2026-10-30');
    expect(next.detail).not.toBe(first.detail);
  });

  it('technical-composite-age warns on the real 2026-10-04 shape and stays quiet on a refreshed table (AF-20261003-02)', () => {
    const c = find('technical-composite-age');
    const warn = c.evaluate({ total: 2002, stale: 549 }, now);       // live 27.4%
    expect(warn.status).toBe('warn');
    expect(warn.detail).toContain('549/2002');
    expect(c.evaluate({ total: 2002, stale: 40 }, now).status).toBe('pass');
    expect(c.evaluate({ total: 0, stale: 0 }, now).status).toBe('warn');
    expect(c.critical).toBe(false);          // monitoring only: no score change is justified yet
    expect(c.sql).toContain('technical_composite_scores');
  });

  it('technical-composite-age counts only listed symbols and names them (AF-20261120-05)', () => {
    // 2026-11-20: 143 of the 145 stale rows were symbols no longer in nse_stocks (never refreshed,
    // never ranked), which pinned the check at a byte-identical 145/2002 for 382 runs.
    const c = find('technical-composite-age');
    expect(c.sql).toContain('nse_stocks');
    expect(c.sql).toContain('n.core_universe');       // only served names are refreshed
    expect(c.sql).toContain("n.status = 'ACTIVE'");   // renamed-away rows (LTIM, TATAMOTORS) stay INACTIVE in nse_stocks
    const r = c.evaluate({ total: 1859, stale: 2, sample: 'AAA BBB' }, now);
    expect(r.status).toBe('pass');
    expect(r.detail).toContain('AAA BBB');
  });

  it('technical_composite_scores has a writer freshness check, so a dead Trendlyne TA refresh is seen in days (AF-20261120-05)', () => {
    // The age check above can only notice a dead writer once 15% of rows pass 30 days.
    const c = find('technical-composite-scores-freshness');
    expect(c.sql).toContain('technical_composite_scores');
    expect(c.sql).toContain('last_updated');
    expect(c.evaluate({ last_date: new Date(now.getTime() - 86_400_000).toISOString() }, now).status).toBe('pass');
    expect(c.evaluate({ last_date: new Date(now.getTime() - 14 * 86_400_000).toISOString() }, now).status).not.toBe('pass');
  });

  it('synthetic-neutral-outcomes warns on the real 2026-10-05 shape and stays quiet on the residue (AF-20261005-03)', () => {
    const c = find('synthetic-neutral-outcomes');
    // ml-api held the pre-fix outcome_resolver in memory and wrote 8,615 fake 0% NEUTRAL rows in 24h.
    const warn = c.evaluate({ synthetic: 8615 }, now);
    expect(warn.status).toBe('warn');
    expect(warn.detail).toContain('8615');
    expect(warn.detail).toContain('restart ml-api');
    expect(warn.detail).toContain('--zero-neutral-outcomes');
    expect(c.evaluate({ synthetic: 14 }, now).status).toBe('pass');    // unrepairable residue
    expect(c.evaluate({ synthetic: 0 }, now).status).toBe('pass');
    expect(c.sql).toContain('unified_signal_outcomes');
    expect(c.sql).toContain('exit_price IS NULL');
  });

  it('the AF-20261221-05 intraday checks fail on the damage they were written for and pass without it', () => {
    const zero = find('intraday-ohlcv-bar-plausibility');
    expect(zero.evaluate({ bad: 3, total: 1000 }, now).status).toBe('fail');
    expect(zero.evaluate({ bad: 0, total: 1000 }, now).status).toBe('pass');
    expect(zero.evaluate({ bad: 0, total: 0 }, now).status).toBe('warn');
    const range = find('intraday-ohlcv-exchange-range');
    expect(range.evaluate({ outside: 2300, compared: 2356, day: '2026-06-15' }, now).status).toBe('fail');
    expect(range.evaluate({ outside: 7, compared: 2300, day: '2026-12-18' }, now).status).toBe('pass');
    const copied = find('intraday-ohlcv-copied-bars');
    expect(copied.evaluate({ groups: 3, widest: 2356 }, now).status).toBe('fail');
    const a = copied.evaluate({ groups: 0, widest: 4, checked: 250000 }, now);
    expect(a.status).toBe('pass');
    expect(a.detail).not.toBe(copied.evaluate({ groups: 0, widest: 4, checked: 251000 }, now).detail);
    expect(copied.evaluate({ groups: 0, widest: 0, checked: 0 }, now).status).toBe('warn');
    const outcomes = find('outcomes-impossible-excursion');
    expect(outcomes.evaluate({ impossible: 6009, checked: 90000 }, now).status).toBe('fail');
    expect(outcomes.evaluate({ impossible: 0, checked: 90000 }, now).status).toBe('pass');
    // A zero price on a Sell signal reads as exactly +100% and a WIN, not as a -100% fall.
    expect(outcomes.sql).toContain('intraday_max_return_pct BETWEEN 99.99 AND 100.01');
  });

  it('core-universe checks page on one wrong bar and on a lost session, not on a normal day', () => {
    const daily = find('core-universe-daily-bars');
    expect(daily.critical).toBe(true);
    expect(daily.evaluate({ traded: 949, bad: 0, age_days: 3, day: '2026-12-18' }, now).status).toBe('pass');
    const one = daily.evaluate({ traded: 949, bad: 1, age_days: 1, day: '2026-12-18', names: 'ABC (no bar)' }, now);
    expect(one.status).toBe('fail');
    expect(one.detail).toContain('ABC (no bar)');
    expect(daily.evaluate({ traded: 949, bad: 0, age_days: 6 }, now).status).toBe('fail');
    expect(daily.evaluate({ traded: 0, bad: 0 }, now).status).toBe('fail');
    const intraday = find('core-universe-intraday-bars');
    expect(intraday.critical).toBe(true);
    expect(intraday.evaluate({ traded: 949, wrong: 0, gaps: 0 }, now).status).toBe('pass');
    expect(intraday.evaluate({ traded: 949, wrong: 0, gaps: 8, names: 'X (no bars)' }, now).status).toBe('warn');
    expect(intraday.evaluate({ traded: 949, wrong: 1, gaps: 0, names: 'X (zero price)' }, now).status).toBe('fail');
    expect(intraday.evaluate({ traded: 949, wrong: 0, gaps: 941, names: 'X (partial day)' }, now).status).toBe('fail');
  });

  it('ohlcv-bar-plausibility catches mixed-scale daily ranges', () => {
    const check = find('ohlcv-bar-plausibility');
    expect(check.sql).toContain('high / NULLIF(low, 0) > 3');
  });

  it('synthetic-neutral-outcomes proves its zero is from a moving live population', () => {
    const c = find('synthetic-neutral-outcomes');
    const a = c.evaluate({ synthetic: 0, checked: 8123, latest_computed_at: '2026-10-12T15:00:00Z' }, now);
    const b = c.evaluate({ synthetic: 0, checked: 8350, latest_computed_at: '2026-10-13T15:00:00Z' }, now);
    expect(a.status).toBe('pass');
    expect(a.detail).toContain('0/8123');
    expect(a.detail).not.toBe(b.detail);
    expect(c.sql).toMatch(/COUNT\(\*\).*checked/is);
    expect(c.sql).toMatch(/MAX\(.*computed_at.*latest_computed_at/is);
  });

  it('stock-options-oi-pcr-bounds reports the population it checked and warns when there is none (AF-20261006-01)', () => {
    const c = find('stock-options-oi-pcr-bounds');
    // The old detail was the literal "No PCR outliers in the last 5 days" on every run, so the
    // dq-uninformative-checks meta check read it as a frozen input - and "0 bad of 0 rows" passed.
    const a = c.evaluate({ bad: 0, total: 3620, pcr_min: 0.21, pcr_max: 4.8 }, now);
    const b = c.evaluate({ bad: 0, total: 3611, pcr_min: 0.22, pcr_max: 4.9 }, now);
    expect(a.status).toBe('pass');
    expect(a.detail).toContain('3620');
    expect(a.detail).not.toBe(b.detail);                       // moves with the data it reads
    expect(c.evaluate({ bad: 0, total: 0, pcr_min: null, pcr_max: null }, now).status).toBe('warn');
    expect(c.evaluate({ bad: 3, total: 3620, pcr_min: -1, pcr_max: 80 }, now).status).toBe('warn');
    expect(c.sql).toContain('MIN(pcr)');
  });

  // AF-20261006-02: six freshness warnings in the 2026-10-06 daily report were cadence mismatches, not outages.
  describe('freshness thresholds match each source real cadence (AF-20261006-02)', () => {
    const day = 86_400_000;
    const ago = (d: number) => new Date(now.getTime() - d * day);

    it('mc_earnings_* pass while the vendor is quiet IF the writer ran, and still fail when the writer is dead', () => {
      for (const id of ['mc-earnings-rapid-freshness', 'mc-sector-earnings-freshness']) {
        const c = find(id);
        expect(c.sql).toContain("job_name = 'ml-daily-ops'");
        // 9 days since the vendor last returned a row, but ml-daily-ops succeeded 12h ago: results-season gap.
        const quiet = c.evaluate({ last_date: ago(9), writer_ran_at: ago(0.5) }, now);
        expect(quiet.status).toBe('pass');
        expect(quiet.detail).toContain('ml-daily-ops');
        // Table old AND the writer's parent job has not succeeded for 9 days: a dead writer, not a quiet vendor.
        expect(c.evaluate({ last_date: ago(9), writer_ran_at: ago(9) }, now).status).toBe('fail');
        // No heartbeat row at all: fall back to the table's own age.
        expect(c.evaluate({ last_date: ago(9), writer_ran_at: null }, now).status).toBe('fail');
        expect(c.evaluate({ last_date: ago(1), writer_ran_at: null }, now).status).toBe('pass');
      }
    });

    it('index_option_oi allows the vendor one-session publication lag (warn at 3d, not 1d)', () => {
      const c = find('index-option-oi-freshness');
      expect(c.evaluate({ last_date: ago(1.7) }, now).status).toBe('pass');   // the 2026-10-06 report: 1.7d
      // trading-day aware: `now` is a Tuesday, so ~2 weekend days are subtracted from these calendar ages
      expect(c.evaluate({ last_date: ago(6) }, now).status).toBe('warn');
      expect(c.evaluate({ last_date: ago(9) }, now).status).toBe('fail');
    });

    it('stock_mf_holdings is a monthly source: 12 days is normal, 45+ is not', () => {
      const c = find('stock-mf-holdings-recency');
      expect(c.evaluate({ last_date: ago(12) }, now).status).toBe('pass');
      expect(c.evaluate({ last_date: ago(60) }, now).status).toBe('warn');
      expect(c.evaluate({ last_date: ago(90) }, now).status).toBe('fail');
    });

    it('mf_sector_allocation tolerates the monthly publication lag (47d passes, 90d warns)', () => {
      const c = find('mf-sector-allocation-recency');
      expect(c.evaluate({ last_date: ago(47) }, now).status).toBe('pass');
      expect(c.evaluate({ last_date: ago(90) }, now).status).toBe('warn');
    });

    it('forward-test snapshot warns then fails when the nightly report stops (AF-20261006-03)', () => {
      const c = find('forward-test-report-freshness');
      expect(c.sql).toContain("key = 'forward_test_report'");
      expect(c.evaluate({ last_date: ago(1) }, now).status).toBe('pass');
      expect(c.evaluate({ last_date: ago(6) }, now).status).toBe('warn');
      expect(c.evaluate({ last_date: ago(12) }, now).status).toBe('fail');
      expect(c.evaluate({ last_date: null }, now).status).toBe('warn');   // never run yet
    });

    it('ranker challenger gate surfaces candidates and an invalid control (AF-20261119)', () => {
      const c = find('ranker-challenger-gate');
      const snap = (o: object) => ({ last_date: ago(1), value: JSON.stringify(o) });
      expect(c.evaluate(snap({ status: 'OK', candidates: [], arms: { reblend: { verdict: 'NO DIFFERENCE' } } }), now).status).toBe('pass');
      const cand = c.evaluate(snap({ status: 'OK', candidates: ['reblend_learned'], arms: { reblend_learned: { verdict: 'CANDIDATE' } } }), now);
      expect(cand.status).toBe('warn');
      expect(cand.detail).toContain('reblend_learned');
      expect(c.evaluate(snap({ status: 'INVALID', candidates: [] }), now).status).toBe('fail');
      expect(c.evaluate({ last_date: ago(12), value: '{}' }, now).status).toBe('fail');
      expect(c.evaluate({ last_date: null, value: null }, now).status).toBe('warn');
    });

    it('forward-test live decay relays the harness verdict for the published Buys (AF-20261117-17)', () => {
      const c = find('forward-test-live-decay');
      const report = (verdict: string) => ({ value: JSON.stringify({ blocks: { forward: { tiers: { '5': [
        { tier: 0.01, verdict: 'EDGE' },
        { tier: 'published', verdict, mean_excess_pct: -0.4, t_eff: -2.3, eff_dates: 24 },
      ] } } } }) });
      expect(c.evaluate(report('NEGATIVE'), now).status).toBe('fail');
      expect(c.evaluate(report('NEGATIVE'), now).detail).toContain('t_eff -2.30');
      expect(c.evaluate(report('NO EDGE'), now).status).toBe('warn');
      expect(c.evaluate(report('LOW-DATA'), now).status).toBe('pass');
      expect(c.evaluate({ value: null }, now).status).toBe('warn');
      // Python writes NaN, which plain JSON.parse rejects.
      expect(c.evaluate({ value: '{"blocks":{"forward":{"tiers":{"5":[{"tier":"published","verdict":"NEGATIVE","t_eff":NaN}]}}}}' }, now).status).toBe('fail');
    });

    it('ranker input snapshot warns then fails when the nightly archive stops', () => {
      const c = find('ranker-input-snapshot-freshness');
      expect(c.sql).toContain("key = 'ranker_input_snapshot_last'");
      expect(c.critical).toBe(false);
      expect(c.evaluate({ last_date: ago(1) }, now).status).toBe('pass');
      expect(c.evaluate({ last_date: ago(6) }, now).status).toBe('warn');
      expect(c.evaluate({ last_date: ago(12) }, now).status).toBe('fail');
      expect(c.evaluate({ last_date: null }, now).status).toBe('warn');   // never run yet
    });

    it('Q2 drift shadow-arm snapshot warns then fails when the nightly grader stops (AF-20261008-42)', () => {
      const c = find('q2-drift-shadow-arm-freshness');
      expect(c.sql).toContain("key = 'q2_drift_shadow_arm'");
      expect(c.critical).toBe(false);
      expect(c.evaluate({ last_date: ago(1) }, now).status).toBe('pass');
      expect(c.evaluate({ last_date: ago(6) }, now).status).toBe('warn');
      expect(c.evaluate({ last_date: ago(12) }, now).status).toBe('fail');
      expect(c.evaluate({ last_date: null }, now).status).toBe('warn');   // never run yet
    });

    it('NSE filing XBRL monitor reports a resumable backlog and fails beyond one run budget', () => {
      const c = find('nse-filing-financials-backlog');
      expect(c.sql).toContain('nse_filing_financials');
      expect(c.sql).toContain('nse_results_filings');
      expect(c.evaluate({ backlog: 0, eligible: 42, as_of: '2026-10-13' }, now)).toMatchObject({ status: 'pass' });
      expect(c.evaluate({ backlog: 7, eligible: 42, as_of: '2026-10-13' }, now)).toMatchObject({ status: 'warn' });
      expect(c.evaluate({ backlog: 601, eligible: 700, as_of: '2026-10-13' }, now)).toMatchObject({ status: 'fail' });
      expect(c.evaluate({ backlog: 0, eligible: 42, as_of: '2026-10-13' }, now).detail).toContain('0/42');
      expect(c.evaluate({ backlog: 0, eligible: 42, as_of: '2026-10-13' }, now).detail).toContain('2026-10-13');
    });

    it('accuracy scorecard snapshot warns then fails when the nightly step stops, and surfaces alerts', () => {
      const c = find('accuracy-scorecard-freshness');
      expect(c.sql).toContain("key = 'accuracy_scorecard'");
      expect(c.evaluate({ last_date: ago(1), value: JSON.stringify({ alerts: [] }) }, now).status).toBe('pass');
      expect(c.evaluate({ last_date: ago(6), value: JSON.stringify({ alerts: [] }) }, now).status).toBe('warn');
      expect(c.evaluate({ last_date: ago(12), value: JSON.stringify({ alerts: [] }) }, now).status).toBe('fail');
      expect(c.evaluate({ last_date: null }, now).status).toBe('warn');
      const alerted = c.evaluate({ last_date: ago(1), value: JSON.stringify({ alerts: [{ code: 'brier_worse_than_base', message: 'x' }] }) }, now);
      expect(alerted.status).toBe('warn');
      expect(alerted.detail).toContain('brier_worse_than_base');
    });

    it('accuracy scorecard alerts include their moving snapshot and measured Brier values', () => {
      const c = find('accuracy-scorecard-freshness');
      const value = JSON.stringify({
        generated_at: '2026-10-13T00:31:14',
        alerts: [{ code: 'brier_worse_than_base' }],
        calibration: { '15': { n: 20759, brier: 0.2702, brier_base: 0.2250 } },
      });
      const r = c.evaluate({ last_date: ago(1), value }, now);
      expect(r.status).toBe('warn');
      expect(r.detail).toContain('2026-10-13T00:31:14');
      expect(r.detail).toContain('15d Brier 0.2702 vs base 0.2250');
    });

    it('request-driven MC caches (swot, consolidated) only warn after a month with no panel opens', () => {
      for (const id of ['mc-swot-history-freshness', 'mc-consolidated-metrics-freshness']) {
        const c = find(id);
        expect(c.evaluate({ last_date: ago(16) }, now).status).toBe('pass');
        expect(c.evaluate({ last_date: ago(45) }, now).status).toBe('warn');
      }
    });
  });

  it('liquid-coverage check fails when the ranker universe diverges from the tradeable one', () => {
    const c = find('unified-recommendations-liquid-coverage');
    // The real 2026-07-29 shape: 8 of 1,534 liquid names ranked while the table held 2,301 rows.
    expect(c.evaluate({ liquid: 1534, covered: 8 }, now).status).toBe('fail');
    expect(c.evaluate({ liquid: 949, covered: 440 }, now).status).toBe('fail');
    expect(c.evaluate({ liquid: 949, covered: 800 }, now).status).toBe('warn');
    // The real post-fix shape.
    expect(c.evaluate({ liquid: 949, covered: 940 }, now).status).toBe('pass');
  });

  it('liquid-coverage warns rather than dividing by zero on an empty universe', () => {
    const c = find('unified-recommendations-liquid-coverage');
    expect(c.evaluate({ liquid: 0, covered: 0 }, now).status).toBe('warn');
  });

  it('delivery-trades check fails when trades duplicates delivery_qty', () => {
    const c = find('stock-delivery-trades-not-duplicated');
    // The original defect, verbatim: the positional read captured DELIV_QTY for every row.
    expect(c.evaluate({ dupes: 664006, populated: 664006 }, now).status).toBe('fail');
    expect(c.evaluate({ dupes: 664006, populated: 664006 }, now).detail).toContain('--delivery-trades');
    expect(c.evaluate({ dupes: 0, populated: 664006 }, now).status).toBe('pass');
  });

  it('delivery-trades check tolerates a coincidental match on an illiquid name', () => {
    // Live 2026-08-11: ASTAR traded 4 shares in 4 trades at 100% delivery, so trades = 4 =
    // delivery_qty on correct data. Under the old bare `dupes > 0` rule that one row failed the
    // whole check. A check that fails on correct data stops being read.
    const c = find('stock-delivery-trades-not-duplicated');
    const r = c.evaluate({ dupes: 1, populated: 4888 }, now);
    expect(r.status).toBe('pass');
    expect(r.detail).toContain('coincidental');
  });

  it('delivery-trades check still fires well below a full-table drift', () => {
    // Guards the floor itself: partial drift (e.g. one exchange segment's columns moving) must
    // not slip under it. 10% of rows is nothing like arithmetic coincidence.
    const c = find('stock-delivery-trades-not-duplicated');
    expect(c.evaluate({ dupes: 500, populated: 5000 }, now).status).toBe('fail');
  });

  it('delivery-trades check warns when the column is entirely unpopulated', () => {
    const c = find('stock-delivery-trades-not-duplicated');
    const r = c.evaluate({ dupes: 0, populated: 0 }, now);
    expect(r.status).toBe('warn');
    expect(r.detail).toContain('entirely NULL');
  });

  it('all four are registered and none duplicates an existing id', () => {
    const ids = DATA_QUALITY_CHECKS.map(c => c.id);
    expect(new Set(ids).size).toBe(ids.length);
    for (const id of [
      'unified-recommendations-ghost-symbols',
      'unified-recommendations-trading-day',
      'unified-recommendations-liquid-coverage',
      'stock-delivery-trades-not-duplicated',
    ]) expect(ids).toContain(id);
  });
});

describe('technical-signals-provenance-timestamps', () => {
  const check = DATA_QUALITY_CHECKS.find(c => c.id === 'technical-signals-provenance-timestamps')!;
  const now = new Date('2026-08-15T12:00:00Z');

  it('is registered', () => {
    expect(check).toBeDefined();
  });

  it('NEGATIVE CONTROL: fails when the columns are dead — the exact pre-migration state', () => {
    // All 73,563 rows had created_at/updated_at NULL before migration 1787040000000. This is the
    // state that made the 2026-08-15 win_probability look-ahead undetectable; if this check
    // cannot fail on it, it protects nothing.
    const r = check.evaluate!({ todays_rows: 2192, created_at_set: 0, updated_at_set: 0 }, now);
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('created_at');
    expect(r.detail).toContain('updated_at');
  });

  it('fails when only updated_at is dead (DEFAULT applied but trigger missing)', () => {
    // The realistic partial-failure mode: a DEFAULT fires on INSERT so created_at populates,
    // while updated_at stays NULL because the BEFORE UPDATE trigger was dropped. That still
    // destroys write-time provenance for the later enrichment UPDATEs, which is the whole point.
    const r = check.evaluate!({ todays_rows: 2192, created_at_set: 2192, updated_at_set: 0 }, now);
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('updated_at');
    expect(r.detail).not.toContain('created_at and');
  });

  it('passes when both are populated', () => {
    const r = check.evaluate!({ todays_rows: 2192, created_at_set: 2192, updated_at_set: 2192 }, now);
    expect(r.status).toBe('pass');
  });

  it('passes vacuously only when no rows exist yet today (holiday/pre-scan)', () => {
    const r = check.evaluate!({ todays_rows: 0, created_at_set: 0, updated_at_set: 0 }, now);
    expect(r.status).toBe('pass');
    expect(r.detail).toContain('nothing to check');
  });
});

describe('ml-scoring-due-grid-coverage', () => {
  const check = DATA_QUALITY_CHECKS.find(c => c.id === 'ml-scoring-due-grid-coverage')!;
  const now = new Date('2026-09-17T04:00:00Z');

  it('alerts through the critical watchdog path', () => {
    expect(check.critical).toBe(true);
    expect(check.sql).toContain("INTERVAL '1 day 3 hours 45 minutes'");
    expect(check.sql).toContain('t.date = due.d');
    expect(check.sql).toContain('t.win_probability_scored_at <= NOW()');
  });
  it.each([undefined, { rows: 0 }, { rows: 2168, scored: 0 }, { rows: 2168, scored: 1 }])(
    'fails for missing data or an unscored/one-row batch: %j', (row) => {
      expect(check.evaluate(row, now).status).toBe('fail');
    },
  );
  it('warns on a small partial batch and passes only on complete coverage', () => {
    expect(check.evaluate({ rows: 100, scored: 95 }, now).status).toBe('warn');
    expect(check.evaluate({ rows: 100, scored: 94 }, now).status).toBe('fail');
    expect(check.evaluate({ rows: 2168, scored: 2168 }, now).status).toBe('pass');
  });
});

describe('win-probability-scored-in-time', () => {
  const check = DATA_QUALITY_CHECKS.find(c => c.id === 'win-probability-scored-in-time')!;
  const now = new Date('2026-08-15T12:00:00Z');

  it('is registered', () => expect(check).toBeDefined());

  it('NEGATIVE CONTROL: fails on a multi-day scoring lag, whatever the cadence turns out to be', () => {
    // A value written days after its signal date cannot have been traded on at the next open.
    // That property is about the LAG, not about how often the scorer runs -- an earlier version
    // of this comment asserted `--score` runs only in the weekly retrain, which measurement.md
    // withdrew on 2026-08-15 (it runs daily via queues.ts:1037 `pythonApi.scorePending()`).
    // The scenario below is valid either way; only the explanation was wrong.
    const r = check.evaluate!({ scored: 2192, median_lag_days: 5.2, max_lag_days: 8.9 }, now);
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('look-ahead');
  });

  it('NEGATIVE CONTROL: refuses to render a verdict from a single manual write', () => {
    // Live on 2026-08-16 exactly ONE row carried a stamp, at 1.41d -- which measurement.md
    // records as "an artifact of a manual test write, NOT the real cadence". Without the
    // minimum-sample floor this row alone drove a WARN on 36/36 consecutive runs, which is what
    // put this check on the unvarying-verdict meta-check's list. Same shape as measurement.md's
    // "dramatic number from a small filtered subsample" (t=-3.44 -> -1.28 once re-anchored).
    // Pre-fix this returned 'warn'; it must now decline to judge.
    const r = check.evaluate!({ scored: 1, median_lag_days: 1.41, max_lag_days: 1.41 }, now);
    expect(r.status).toBe('pass');
    expect(r.detail).toMatch(/too thin to judge/i);
  });

  it('the minimum-sample floor does not swallow a real defect once a full batch lands', () => {
    // 2,192 rows at a 5.2d lag is a genuine batch and must still FAIL, not be excused as thin.
    const r = check.evaluate!({ scored: 2192, median_lag_days: 5.2, max_lag_days: 8.9 }, now);
    expect(r.status).toBe('fail');
  });

  it('warns when the write lands after the next open but is not yet a backfilled label', () => {
    const r = check.evaluate!({ scored: 2192, median_lag_days: 1.8, max_lag_days: 2.4 }, now);
    expect(r.status).toBe('warn');
  });

  it('judges the usual lag, so one session scored again days later does not make every session late', () => {
    // 2026-12-28: 19 of 20 sessions near 0.7d and one re-scored on Sunday at 3.6d averaged 1.01d.
    expect(check.sql).toMatch(/percentile_cont\(0\.5\)/i);
    const r = check.evaluate!({ scored: 43619, median_lag_days: 0.67, max_lag_days: 3.82 }, now);
    expect(r.status).toBe('pass');
    expect(r.detail).toContain('0.67d');
  });

  it('passes on same-evening scoring, which is genuinely actionable next-open', () => {
    // The 1.41d lag measured live on 2026-08-15 sits in the warn band by design: a value written
    // ~34h after the signal date has missed the next session's open.
    const r = check.evaluate!({ scored: 2192, median_lag_days: 0.4, max_lag_days: 0.9 }, now);
    expect(r.status).toBe('pass');
  });

  it('passes explicitly-uninformatively before the scorer has run at all', () => {
    const r = check.evaluate!({ scored: 0, median_lag_days: null, max_lag_days: null }, now);
    expect(r.status).toBe('pass');
    // Assert the BEHAVIOUR (it names the migration and says nothing has landed yet), not a
    // substring of one sentence -- the previous assertion pinned the phrase "has not run" from
    // wording that encoded the withdrawn weekly-cadence claim, so correcting the claim broke a
    // test that was never about cadence.
    expect(r.detail).toContain('1787050000000');
  });
});

describe('dq-uninformative-checks', () => {
  const check = DATA_QUALITY_CHECKS.find(c => c.id === 'dq-uninformative-checks')!;
  const now = new Date('2026-08-17T12:00:00Z');

  it('is registered', () => expect(check).toBeDefined());

  it('does not claim constant healthy measurements prove a monitor cannot fail', () => {
    const r = check.evaluate!({
      judged: 50, stuck_bad: 0, stuck_good: 2,
      stuck_good_ids: 'nse-stocks-mcsymbol-unique, nse-stocks-tlid-unique',
    }, now);
    expect(r.status).toBe('warn');
    expect(r.detail).toContain('investigate');
    expect(r.detail).not.toContain('cannot currently fail');
    expect(r.detail).not.toContain('reading a frozen input');
  });

  it('NEGATIVE CONTROL: an always-PASS check whose measured value is FROZEN is flagged (was invisible pre-fix)', () => {
    // Found live 2026-08-17 (/threshold-calibration-audit): the SQL only ever computed
    // stuck_bad, so a check that is structurally incapable of ever failing had no way to
    // surface here no matter how much history accumulated. This is the "candidate list", not
    // proof any one of them is broken -- status is 'warn', matching stuck_bad's severity.
    //
    // Updated 2026-09-24: the green half now requires a FROZEN detail as well as a uniform
    // verdict. Counting a uniform verdict alone reported 106 checks, 103 of which were live
    // monitors reading values that move every run.
    const r = check.evaluate!({ judged: 50, stuck_bad: 0, stuck_bad_ids: '', stuck_good: 3, stuck_good_ids: 'foo, bar, baz', earned_green: 0 }, now);
    expect(r.status).toBe('warn');
    expect(r.detail).toContain('byte-identical measured value');
    expect(r.detail).toContain('foo, bar, baz');
  });

  it('REGRESSION GUARD: a green check whose measured value MOVES is not flagged (103 live monitors were false-alarmed)', () => {
    // The false alarm this guards against is loud: 78 of those 106 were makeFreshnessCheck()
    // monitors, which are SILENT BY DESIGN -- MAX(date) on a healthy table only moves forward,
    // so their green is correct and earned, not proof they "cannot fail". Reporting them every
    // ~30 min buried the 3 genuinely frozen ones. earned_green carries them as context instead.
    const r = check.evaluate!({ judged: 50, stuck_bad: 0, stuck_bad_ids: '', stuck_good: 0, stuck_good_ids: '', earned_green: 103 }, now);
    expect(r.status).toBe('pass');
    expect(r.detail).toContain('none stuck on a single verdict either direction');
  });

  it('reports earned greens as context alongside a real frozen finding, so a real one is never hidden', () => {
    const r = check.evaluate!({ judged: 180, stuck_bad: 0, stuck_bad_ids: '', stuck_good: 1, stuck_good_ids: 'frozen-one', earned_green: 103 }, now);
    expect(r.status).toBe('warn');
    expect(r.detail).toContain('frozen-one');
    expect(r.detail).toContain('103 further check(s)');
  });

  it('does not flag stuck-good below the 200-run bar, even if the same check would clear the 10-run stuck-bad bar', () => {
    // A check that has simply been healthy for a day or two must not read the same as one that
    // can never fail -- that distinction is the entire point of the higher bar.
    const r = check.evaluate!({ judged: 5, stuck_bad: 0, stuck_bad_ids: '', stuck_good: 0, stuck_good_ids: '' }, now);
    expect(r.status).toBe('pass');
  });

  it('reports stuck-bad and stuck-good together when both fire in the same run', () => {
    const r = check.evaluate!({ judged: 50, stuck_bad: 1, stuck_bad_ids: 'dead-check', stuck_good: 2, stuck_good_ids: 'a, b' }, now);
    expect(r.status).toBe('warn');
    expect(r.detail).toContain('dead-check');
    expect(r.detail).toContain('a, b');
  });

  it('passes when nothing is stuck either direction', () => {
    const r = check.evaluate!({ judged: 120, stuck_bad: 0, stuck_bad_ids: '', stuck_good: 0, stuck_good_ids: '' }, now);
    expect(r.status).toBe('pass');
    expect(r.detail).toContain('none stuck on a single verdict either direction');
  });

  // The meta-check grades itself in SQL, and SQL cannot see object properties -- so the
  // `assertsStaticProperty` marker on a check had no path into this check at all. These three
  // assert a STATIC property of code/schema, so their detail is legitimately invariant forever,
  // and the first version of the frozen-detail discriminator flagged all three as "cannot fail".
  // The id set is the bridge between the marker and the SQL; this pins the two in agreement so
  // neither can drift, and the SQL must actually exclude them.
  it('DQ_STATIC_PROPERTY_CHECK_IDS matches exactly the checks tagged assertsStaticProperty', () => {
    const tagged = DATA_QUALITY_CHECKS.filter(c => c.assertsStaticProperty).map(c => c.id).sort();
    expect([...DQ_STATIC_PROPERTY_CHECK_IDS].sort()).toEqual(tagged);
    // Every exemption must name a real check, and every tagged id must be unique.
    expect(new Set(DQ_STATIC_PROPERTY_CHECK_IDS).size).toBe(DQ_STATIC_PROPERTY_CHECK_IDS.size);
    expect(tagged.length).toBeGreaterThan(0);
  });

  it('excludes the marked static assertions from stuck_good in SQL (the marker is actually read)', () => {
    for (const id of DQ_STATIC_PROPERTY_CHECK_IDS) {
      expect(check.sql).toContain(`'${id}'`);
    }
    expect(check.sql).toMatch(/NOT IN/);
    expect(check.sql).toMatch(/static_invariant/);
  });

  it('does not warn when only marked static assertions are frozen — they are exempt, but still reported', () => {
    const r = check.evaluate!({
      judged: 180, stuck_bad: 0, stuck_bad_ids: '', stuck_good: 0, stuck_good_ids: '',
      earned_green: 103, static_invariant: 3,
    }, now);
    expect(r.status).toBe('pass');
    // Still surfaced as context, so the exemption set cannot grow silently.
    expect(r.detail).toContain('assert a static property');
  });

  it('still warns on a real frozen check even when static assertions are exempt', () => {
    const r = check.evaluate!({
      judged: 180, stuck_bad: 0, stuck_bad_ids: '', stuck_good: 1, stuck_good_ids: 'truly-frozen',
      earned_green: 103, static_invariant: 3,
    }, now);
    expect(r.status).toBe('warn');
    expect(r.detail).toContain('truly-frozen');
    expect(r.detail).toContain('3 further check(s)');
  });
});

describe('technical-signals-feature-coverage — self-baselining (AF-20260816-11)', () => {
  const byId = (id: string) => DATA_QUALITY_CHECKS.find((c) => c.id === id)!;
  const now = new Date('2026-09-10T12:00:00Z');

  // The check used to count columns that were 100% NULL on ONE anchor date and grade that
  // scalar against a baseline of 53 (warn>55 / fail>65). Measured live 2026-09-10, that
  // quantity's own healthy range is 5..50 across 12 consecutive dates — a spread of 45
  // against a 10-wide warn band — because different writers land on different weekdays.
  // Every date read `pass`, so a regression that killed 20 columns on a good day (5 -> 25)
  // was invisible: `recurring-bugs.md`'s "a monitor that can never fire carries no
  // information", which is harder to notice than a noisy one because silence reads healthy.
  //
  // Widening to a windowed scalar was measured too and REJECTED: the K=10 dead count over 25
  // past anchors ran 4,4,4,7,8,8,7,28,...,76 — non-stationary, because the table gains and
  // retires writers over time, so any fixed threshold rots exactly like the 53 did.
  //
  // The shipped design is a SET DIFFERENCE against the table's own recent past: a column is
  // "newly dead" only if it was written at least once in the reference window and has zero
  // non-null values across the whole recent window. Measured null over 18 anchors: 0,1,2
  // (p50=1), and the non-zero cases are real, documented writer stops (`pead_score`, whose
  // nightly schedule was retired 2026-08-20, and `flyer_probability`). A retirement ages out
  // of the reference window on its own, so the warn is transient by construction.

  it('passes when no column stopped being written', () => {
    const r = byId('technical-signals-feature-coverage').evaluate(
      { newly_dead_count: 0, newly_dead_cols: null, recent_dates: 10, ref_dates: 10 }, now);
    expect(r.status).toBe('pass');
  });

  it('warns and NAMES the column when one writer stops', () => {
    const r = byId('technical-signals-feature-coverage').evaluate(
      { newly_dead_count: 1, newly_dead_cols: 'pead_score', recent_dates: 10, ref_dates: 10 }, now);
    expect(r.status).toBe('warn');
    expect(r.detail).toContain('pead_score');
  });

  it('fails when several writers stop at once', () => {
    // >=3 is outside the measured null (max 2) and means a systemic regression, not one
    // deliberate retirement.
    const r = byId('technical-signals-feature-coverage').evaluate(
      { newly_dead_count: 3, newly_dead_cols: 'a, b, c', recent_dates: 10, ref_dates: 10 }, now);
    expect(r.status).toBe('fail');
  });

  it('does not fire before enough history exists to baseline against', () => {
    // A young table has no reference window; firing there would be the false-positive the
    // old fixed baseline produced. Must not report a regression it cannot have measured.
    const r = byId('technical-signals-feature-coverage').evaluate(
      { newly_dead_count: 7, newly_dead_cols: 'a, b', recent_dates: 3, ref_dates: 0 }, now);
    expect(r.status).toBe('pass');
    expect(r.detail).toMatch(/history/i);
  });

  it('no longer grades against the retired fixed baseline of 53', () => {
    // Negative control for the actual defect: 50 columns dead on a single date was a NORMAL
    // reading (measured 2026-08-26), and the old check called it pass purely because 50 < 55.
    // The new check must not consult a scalar dead-count baseline at all.
    const check = byId('technical-signals-feature-coverage');
    expect(check.sql).not.toMatch(/baseline 53/);
    expect(JSON.stringify(check.sql)).toMatch(/newly_dead/);
  });

  // The check's own message used to say a deliberate retirement "ages out of the reference window
  // on its own and this clears without action". That is true but slow, and cs_score proved the
  // cost: it stopped 2026-08-31 and sat at rank 18 of a 20-date window, so the same un-actionable
  // warn repeated for ~2 more sessions. RETIRED_TECHNICAL_SIGNAL_COLUMNS makes the decision
  // explicit instead of leaving the check to ask a human the same question every morning.
  it('splits recorded retirements out of newly_dead_count rather than counting them as writer deaths', () => {
    const check = byId('technical-signals-feature-coverage');
    // The SQL must carry BOTH sides, or a retirement is either counted or invisible.
    expect(check.sql).toMatch(/NOT IN/);
    expect(check.sql).toMatch(/retired_dead_cols/);
    for (const col of Object.keys(RETIRED_TECHNICAL_SIGNAL_COLUMNS)) {
      expect(check.sql).toContain(`'${col}'`);
    }
  });

  it('does not report the deliberately retired movement model as an unexplained writer death', () => {
    const check = byId('technical-signals-feature-coverage');
    expect(check.sql).toContain("'movement_probability'");
    expect(RETIRED_TECHNICAL_SIGNAL_COLUMNS.movement_probability).toMatch(/AF-20261119-18/);
    const result = check.evaluate!({
      newly_dead_count: 0, retired_dead_cols: 'movement_probability',
      recent_dates: 10, ref_dates: 10,
    }, now);
    expect(result.status).toBe('pass');
    expect(result.detail).toContain('movement_probability');
  });

  it('every recorded retirement carries a non-empty reason (an entry cannot be added silently)', () => {
    for (const [col, reason] of Object.entries(RETIRED_TECHNICAL_SIGNAL_COLUMNS)) {
      expect(reason, `${col} is missing a retirement reason`).toBeTruthy();
      expect(reason.trim().length).toBeGreaterThan(20);
    }
  });

  it('passes and NAMES the retirement when the only dead column is a recorded one', () => {
    // The live cs_score case: SQL now returns it under retired_dead_cols, not newly_dead_count.
    const r = byId('technical-signals-feature-coverage').evaluate(
      { newly_dead_count: 0, newly_dead_cols: null, retired_dead_cols: 'cs_score', recent_dates: 10, ref_dates: 10 }, now);
    expect(r.status).toBe('pass');
    // Visible, not a silent hole in coverage.
    expect(r.detail).toContain('cs_score');
    expect(r.detail).toContain('RETIRED_TECHNICAL_SIGNAL_COLUMNS');
    expect(r.detail).toMatch(/no unexplained/i);
  });

  it('still warns for a genuine writer death alongside recorded retirements', () => {
    // The registry must not become a blanket allowlist that swallows real regressions.
    const r = byId('technical-signals-feature-coverage').evaluate(
      { newly_dead_count: 1, newly_dead_cols: 'brand_new_writer', retired_dead_cols: 'cs_score', recent_dates: 10, ref_dates: 10 }, now);
    expect(r.status).toBe('warn');
    expect(r.detail).toContain('brand_new_writer');
  });

  it('cs_score is registered as retired, with its decommission recorded', () => {
    expect(RETIRED_TECHNICAL_SIGNAL_COLUMNS.cs_score).toMatch(/DECOMMISSIONED/i);
  });
});

// ── morning-brief-delivery ────────────────────────────────────────────────────────────
// 2026-10-12 and 2026-10-19 sent no pre-open brief and nothing noticed. Commit 1f9a8411 then made
// the brief's two bad-data branches SUCCESSFUL "degraded" sends, so job_run_history and the
// heartbeat stay green on a stale or missing ranking: the only signal is the message text. The
// check therefore re-derives (a) delivery and (b) ranking staleness itself, and reports them
// distinctly. Its SQL (holiday-aware latest-due-session) is exercised in
// dataQualityMorningBriefDelivery.test.ts; these cases pin evaluate().
describe('morning-brief-delivery', () => {
  const byId = (id: string) => DATA_QUALITY_CHECKS.find(c => c.id === id)!;
  const now = new Date('2026-10-20T08:00:00Z');
  const healthy = {
    brief_day: '2026-10-20', receipt: '2026-10-19 17:00:02.1+00', receipt_covers: true,
    ranking_at: '2026-10-19 17:00:02.1+00', ranking_date: '2026-10-19', session_date: '2026-10-19',
    ranking_age_hours: 15,
  };

  it('is registered, critical, an infra fact, and not a frozen-invariant check', () => {
    const c = byId('morning-brief-delivery');
    expect(c).toBeDefined();
    expect(c.critical).toBe(true);
    expect(c.category).toBe('infra');
    expect(c.assertsStaticProperty).toBeUndefined();
  });

  it('passes when the receipt covers the ranking the due brief would carry and that ranking is current', () => {
    expect(byId('morning-brief-delivery').evaluate(healthy, now).status).toBe('pass');
  });

  it("passes on a Monday brief that carries Friday's ranking (Friday is still the latest completed session)", () => {
    const r = byId('morning-brief-delivery').evaluate(
      { ...healthy, brief_day: '2026-10-19', ranking_date: '2026-10-16', session_date: '2026-10-16', ranking_age_hours: 58 }, now);
    expect(r.status).toBe('pass');
  });

  it('passes on a ranking stamped on the brief day itself while EOD tables still lag (07:11 IST ranker run)', () => {
    const r = byId('morning-brief-delivery').evaluate(
      { ...healthy, ranking_date: '2026-10-20', session_date: '2026-10-19', ranking_age_hours: 1 }, now);
    expect(r.status).toBe('pass');
  });

  it('FAILS with NOT DELIVERED when the receipt predates the ranking the due brief would carry', () => {
    const r = byId('morning-brief-delivery').evaluate({ ...healthy, receipt: '2026-10-15 17:00:02+00', receipt_covers: false }, now);
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('NOT DELIVERED');
    expect(r.detail).toContain('2026-10-20');
    expect(r.detail).not.toContain('DEGRADED');
  });

  it('FAILS when no receipt row exists at all', () => {
    const r = byId('morning-brief-delivery').evaluate({ ...healthy, receipt: null, receipt_covers: null }, now);
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('NOT DELIVERED');
  });

  it('FAILS as DELIVERED-but-DEGRADED when a brief went out on a stale ranking, and says so distinctly', () => {
    const r = byId('morning-brief-delivery').evaluate(
      { ...healthy, ranking_date: '2026-10-14', session_date: '2026-10-19', ranking_age_hours: 130 }, now);
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('DEGRADED');
    expect(r.detail).toContain('2026-10-14');
    expect(r.detail).not.toContain('NOT DELIVERED');
  });

  it('FAILS as degraded on an empty: receipt (a brief went out but no ranking existed)', () => {
    const r = byId('morning-brief-delivery').evaluate(
      { ...healthy, receipt: 'empty:2026-10-20', receipt_covers: null, ranking_at: null, ranking_date: null,
        session_date: null, ranking_age_hours: null }, now);
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('DEGRADED');
    expect(r.detail).toMatch(/no ranking/i);
    expect(r.detail).not.toContain('NOT DELIVERED');
  });

  it("treats a ranking older than the job's 7-day cap as stale even if its session happens to match", () => {
    const r = byId('morning-brief-delivery').evaluate({ ...healthy, ranking_age_hours: 24 * 8 }, now);
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('DEGRADED');
  });

  it('reports both problems when nothing was delivered AND the ranking is stale', () => {
    const r = byId('morning-brief-delivery').evaluate(
      { ...healthy, receipt_covers: false, ranking_date: '2026-10-14', ranking_age_hours: 130 }, now);
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('NOT DELIVERED');
    expect(r.detail).toContain('DEGRADED');
  });

  it('returns a clear failing verdict naming a malformed receipt instead of judging delivery on it', () => {
    const r = byId('morning-brief-delivery').evaluate({ ...healthy, receipt: 'garbage', receipt_malformed: true, receipt_covers: null }, now);
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('MALFORMED RECEIPT');
    expect(r.detail).toContain('garbage');
  });

  it('warns rather than inventing a verdict when no due trading day was found', () => {
    expect(byId('morning-brief-delivery').evaluate({ ...healthy, brief_day: null }, now).status).toBe('warn');
    expect(byId('morning-brief-delivery').evaluate(undefined, now).status).toBe('warn');
  });
});

// ── unified-recommendations-timeframe-coverage ────────────────────────────────────────
// timeframe='LONG_TERM' last produced 2026-09-28 and nothing alerted for three weeks. The set of
// timeframes is derived from what the ranking itself produced over the trailing window, never a
// hardcoded list, so retiring a horizon on purpose does not become a permanent red. The SQL
// (IST ranking dates, trailing 10 ranking days) runs against a real schema in
// dataQualityTimeframeCoverage.test.ts; these cases pin evaluate().
describe('unified-recommendations-timeframe-coverage', () => {
  const byId = (id: string) => DATA_QUALITY_CHECKS.find(c => c.id === id)!;
  const now = new Date('2026-10-20T08:00:00Z');
  const row = (latest: string, trailing: string, extra: Record<string, unknown> = {}) =>
    ({ latest_day: '2026-10-19', trailing_days: 10, latest_set: latest, trailing_set: trailing, ...extra });

  it('is registered under scoring and does not claim to assert a frozen invariant', () => {
    const c = byId('unified-recommendations-timeframe-coverage');
    expect(c).toBeDefined();
    expect(c.category).toBe('scoring');
    expect(c.assertsStaticProperty).toBeUndefined();
  });

  it('fails when a timeframe that produced rows last week produced none on the latest ranking day, and names it', () => {
    const r = byId('unified-recommendations-timeframe-coverage')
      .evaluate(row('SWING,POSITIONAL,INTRADAY', 'INTRADAY,LONG_TERM,POSITIONAL,SWING'), now);
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('LONG_TERM');
    expect(r.detail).not.toContain('SWING');
    expect(r.detail).toContain('2026-10-19');
  });

  it('names every silent timeframe', () => {
    const r = byId('unified-recommendations-timeframe-coverage')
      .evaluate(row('SWING', 'INTRADAY,LONG_TERM,POSITIONAL,SWING'), now);
    expect(r.status).toBe('fail');
    for (const tf of ['INTRADAY', 'LONG_TERM', 'POSITIONAL']) expect(r.detail).toContain(tf);
  });

  it('passes when every timeframe seen in the trailing window is present', () => {
    const r = byId('unified-recommendations-timeframe-coverage')
      .evaluate(row('INTRADAY,POSITIONAL,SWING', 'INTRADAY,POSITIONAL,SWING'), now);
    expect(r.status).toBe('pass');
  });

  it('does not fail for a non-canonical timeframe that has never been produced', () => {
    const r = byId('unified-recommendations-timeframe-coverage')
      .evaluate(row('INTRADAY,POSITIONAL,SWING', 'INTRADAY,POSITIONAL,SWING'), now);
    expect(r.status).toBe('pass');
  });

  it('does not fail when a new timeframe appears on the latest day', () => {
    const r = byId('unified-recommendations-timeframe-coverage')
      .evaluate(row('INTRADAY,POSITIONAL,SWING,MOMENTUM', 'INTRADAY,POSITIONAL,SWING'), now);
    expect(r.status).toBe('pass');
  });

  it('a CANONICAL horizon absent from the latest day fails even when absent from the whole trailing window', () => {
    const r = byId('unified-recommendations-timeframe-coverage')
      .evaluate(row('POSITIONAL,SWING', 'POSITIONAL,SWING'), now);
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('INTRADAY');
    expect(r.detail).toMatch(/canonical horizon/i);
    expect(r.detail).not.toMatch(/recently-produced/i);
  });

  it('says which kind of miss it is: canonical vs recently-produced', () => {
    const r = byId('unified-recommendations-timeframe-coverage')
      .evaluate(row('SWING', 'INTRADAY,LONG_TERM,POSITIONAL,SWING'), now);
    expect(r.detail).toMatch(/canonical horizon[^|]*INTRADAY, POSITIONAL/);
    expect(r.detail).toMatch(/recently-produced[^|]*LONG_TERM/);
  });

  it('LONG_TERM (folded onto POSITIONAL, AF-20261001-06) absent and outside the trailing window passes', () => {
    const r = byId('unified-recommendations-timeframe-coverage')
      .evaluate(row('INTRADAY,POSITIONAL,SWING', 'INTRADAY,POSITIONAL,SWING'), now);
    expect(r.status).toBe('pass');
  });

  it("CANONICAL_TIMEFRAMES equals unified_ranker.py's tuple (source parity, non-vacuous)", () => {
    const src = readFileSync(new URL('../unified_ranker.py', import.meta.url), 'utf8');
    const m = src.match(/^CANONICAL_TIMEFRAMES\s*=\s*\(([^)]*)\)/m);
    expect(m, 'CANONICAL_TIMEFRAMES tuple not found in unified_ranker.py').not.toBeNull();
    const py = [...m![1].matchAll(/'([A-Z_]+)'/g)].map(x => x[1]);
    expect(py.length).toBeGreaterThan(0);
    expect([...CANONICAL_TIMEFRAMES]).toEqual(py);
  });

  it('fails when the ranking produced no timeframe rows at all on the latest day', () => {
    const r = byId('unified-recommendations-timeframe-coverage')
      .evaluate(row('', 'POSITIONAL,SWING'), now);
    expect(r.status).toBe('fail');
    expect(r.detail).toContain('POSITIONAL');
  });

  it('fails when there is no ranking in the lookback window at all (no evidence is not health)', () => {
    const r = byId('unified-recommendations-timeframe-coverage')
      .evaluate({ latest_day: null, trailing_days: 0, latest_set: '', trailing_set: '' }, now);
    expect(r.status).toBe('fail');
    expect(byId('unified-recommendations-timeframe-coverage').evaluate(undefined, now).status).toBe('fail');
  });
});

describe('ranker / stock_scores freshness across a weekend (AF-20261202-15)', () => {
  // data_quality_history 2026-10-18..12-02: stock-scores warned 50 times, all on Mondays, and the
  // ranker check 103 times, all on Sundays and Mondays -- raw calendar days counted Sat and Sun.
  const monday = new Date('2026-11-30T15:45:00Z'); // 21:15 IST Monday: 3.02 calendar days, 1.02 trading days
  const friday = '2026-11-27T15:00:00Z';           // 20:30 IST Friday run
  it('passes on Monday when Friday evening was the last run', () => {
    const ur = DATA_QUALITY_CHECKS.find(c => c.id === 'unified-recommendations-freshness-coverage')!;
    expect(ur.evaluate({ computed_at: friday, row_count: 2500 }, monday).status).toBe('pass');
    const ss = DATA_QUALITY_CHECKS.find(c => c.id === 'stock-scores-freshness-coverage')!;
    expect(ss.evaluate({ total: 2000, universe: 2500, last_updated: friday }, monday).status).toBe('pass');
  });
  it('still warns on a real multi-weekday gap', () => {
    const ur = DATA_QUALITY_CHECKS.find(c => c.id === 'unified-recommendations-freshness-coverage')!;
    expect(ur.evaluate({ computed_at: '2026-11-24T15:00:00Z', row_count: 2500 }, monday).status).not.toBe('pass');
    const ss = DATA_QUALITY_CHECKS.find(c => c.id === 'stock-scores-freshness-coverage')!;
    expect(ss.evaluate({ total: 2000, universe: 2500, last_updated: '2026-11-24T15:00:00Z' }, monday).status).toBe('warn');
  });
});

// proprietary_scores_history is written by several vendors, so a whole-table MAX(date) stayed green
// for three months while Tickertape wrote nothing.
describe('Tickertape scorecard freshness', () => {
  // AF-20261223-50: the table is shared, so without the filter a Tickertape or Trendlyne row hides a dead
  // Moneycontrol writer, and MAX(date) reads the whole (source, date) index.
  it("reads only Moneycontrol's rows for the Altman/Ohlson/Graham/DuPont freshness check", () => {
    const check = DATA_QUALITY_CHECKS.find(c => c.id === 'proprietary-scores-history-freshness')!;
    expect(check.sql).toContain("FROM proprietary_scores_history WHERE source = 'moneycontrol'");
  });

  it('reads only Tickertape rows and fails when the weekly run stops landing', () => {
    const check = DATA_QUALITY_CHECKS.find(c => c.id === 'tickertape-scorecard-freshness')!;
    expect(check.sql).toContain("FROM proprietary_scores_history WHERE source = 'tickertape'");
    const now = new Date('2026-12-08T12:00:00Z');
    expect(check.evaluate({ last_date: '2026-12-05' }, now).status).toBe('pass');
    expect(check.evaluate({ last_date: '2026-08-29' }, now).status).toBe('fail');
  });
});

describe('filed corporate actions freshness', () => {
  it('stays quiet between results seasons and still fails when nothing has landed for months', () => {
    const check = DATA_QUALITY_CHECKS.find(c => c.id === 'nse-filed-corporate-actions-freshness')!;
    const now = new Date('2027-01-02T20:00:00Z');
    expect(check.evaluate({ last_date: '2026-12-28T14:11:42Z' }, now).status).toBe('pass');
    expect(check.evaluate({ last_date: '2026-12-10T14:11:42Z' }, now).status).toBe('warn');
    expect(check.evaluate({ last_date: '2026-10-15T14:11:42Z' }, now).status).toBe('fail');
  });
});
