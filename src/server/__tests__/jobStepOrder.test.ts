import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

/**
 * AF-20261231-05: every "this step before that one" rule of the four long jobs in queues.ts, with its reason.
 * A step in the wrong place raises no error: it reads last night's rows and reports success.
 * Each rule was checked against what the two scripts read and write, not copied from a comment.
 * The hand-over to ml-nightly-extras is covered by nightlyCoreExtrasSplit.test.ts.
 */
const SERVER = join(__dirname, '..');
const queues = readFileSync(join(SERVER, 'queues.ts'), 'utf8').replace(/\r\n/g, '\n');

/** A job's top-level statements in order. Steps inside one Promise.allSettled share a statement: they run together. */
function statements(source: string, job: string): string[] {
  const start = source.indexOf(`async function ${job}(`);
  if (start < 0) throw new Error(`${job} not found`);
  const lines = source.slice(start, source.indexOf('\n}\n', start)).split('\n').slice(1).filter((l) => !/^\s*\/\//.test(l));
  const out: string[] = [];
  for (const line of lines) {
    if (/^ {2}[^\s})\].]/.test(line) || !out.length) out.push(line);
    else out[out.length - 1] += `\n${line}`;
  }
  return out;
}

/** Where a step is. It must be there exactly once, so a renamed, removed or doubled step fails instead of passing. */
function position(steps: string[], step: string): number {
  const at = steps.flatMap((s, i) => Array(s.split(step).length - 1).fill(i) as number[]);
  if (at.length !== 1) throw new Error(`"${step}" found ${at.length} times, expected once`);
  return at[0];
}

type Pair = { before: string; after: string; why: string };
/** The earlier step must be an awaited statement of its own, ahead of the later one. */
const holds = (steps: string[], { before, after }: Pair) => {
  const b = position(steps, before);
  return b < position(steps, after) && steps[b].startsWith('  await ');
};
const rule = (before: string | string[], after: string | string[], why: string): Pair[] =>
  [before].flat().flatMap((b) => [after].flat().map((a) => ({ before: b, after: a, why })));

const py = (script: string, args = '') => `runPython('${script}.py', [${args}]`;
const GRID = py('backfill_technical_features', "'--full-today'");
const PCR = py('pcr_fetcher');
const BHAVCOPY = py('nse_bhavcopy_fetcher');
const RECONCILE = py('reconcile_stock_ohlcv_from_bhavcopy');
const SPLITS = py('auto_split_repair');
const DAY_CHECK = py('intraday_day_check');
const QUALITY = py('ohlcv_quality', "'--no-ingest'");
const STOCK_CHAIN = py('stock_option_chain_fetcher');
const IV_SECOND = py('iv_features');
const OUTCOMES = [1, 5, 15].map((h) => `resolveOutcomesResilient(${h})`);
const DENSIFY = py('densify_feature_matrix');
const ENSEMBLE_UPDATE = "runPython('ml_ensemble.py', ['--incremental'";
const ENSEMBLE_SCORE = 'pythonApi.scorePending(';
const CALIBRATION = py('ml_calibration');
const BREAKOUT_TRAIN = py('breakout_classifier', "'--train'");
const BREAKOUT_SCORE = py('breakout_classifier', "'--score'");
const NEWS_LINK = py('data_integrity_repair', "'--news-link'");
const SCORECARD = py('accuracy_scorecard', "'--persist'");
const GATE = py('ranker_challenger_gate', "'--persist'");

/** Steps that fill technical_signals: every fetcher, and every script that updates that table. */
const AFTER_THE_FILL = /'(nse_symbol_isin_fetcher|ml_ensemble|ml_calibration|breakout_classifier|densify_feature_matrix)\.py'/;
const featureSteps = [...statements(queues, 'processMlDailyOps').join('\n').matchAll(/runPython\('(\w+\.py)', \[[^\]]*\]/g)]
  .filter(([call, script]) => call !== GRID && !AFTER_THE_FILL.test(call)
    && (script.endsWith('_fetcher.py') || readFileSync(join(SERVER, script), 'utf8').includes('UPDATE technical_signals')))
  .map(([call]) => call);

const RULES: Record<string, Pair[]> = {
  processMlDailyOps: [
    rule('runTechnicalSignalScan(', GRID, "the grid keeps any row already there, so the scan of the day's final bar must write first"),
    rule(GRID, featureSteps, 'feature steps update rows; without the full grid most stocks have no row to update'),
    rule(featureSteps, DENSIFY, 'a feature written after the fill is missing from what the models read tonight'),
    rule(DENSIFY, [ENSEMBLE_UPDATE, ENSEMBLE_SCORE, BREAKOUT_TRAIN], 'models must train and score on filled rows'),

    rule("runPython('extra_endpoints_fetcher.py', ['--scope', 'daily']", py('extra_features_parser'), 'the parser reads the stored responses'),
    rule(py('investsights_fundamentals_fetcher', "'--limit', '2500'"), py('fundamentals_snapshot'), "the snapshot copies tonight's fundamentals"),
    rule(py('fii_dii_fetcher'), py('fii_dii_history_fetcher'), "the history step only fills blanks, so NSE's own row must be in place first"),
    rule(py('tickertape_deals_fetcher', "'--pages', '5', '--insider'"), py('insider_features'), 'insider features read the filings it stores'),
    rule(py('delivery_volume_fetcher', "'--days', '1'"), py('delivery_trend_fetcher'), "the trend reads today's delivery row"),
    rule(py('screener_features_fetcher'), py('screener_sector_rotation'), 'the sector totals add up the per-stock screener counts'),

    rule(PCR, [py('iv_features', "'--date', 'today'"), py('oi_delta_features'), py('sector_fo_proxy')], 'they read the option rows it stores'),
    rule(py('nt_dashboard_fetcher'), STOCK_CHAIN, 'the dashboard gives the list of stocks with options'),
    rule([STOCK_CHAIN, "runPython('so_option_chain_fetcher.py', ['--delay', '0.3']"], IV_SECOND, 'the second pass reads per-stock option prices'),
    rule(IV_SECOND, py('hv_features'), 'its ratio divides by the volatility that pass has just written (AF-20261225-07)'),
    rule(STOCK_CHAIN, [py('oi_delta_features'), py('sector_fo_proxy')], 'it stores the option rows of about 200 stocks; the earlier step stores 20'),

    rule(BHAVCOPY, [py('closed_at_high_shadow', "'--persist'"), py('nse_fo_bhav_history_fetcher', "'--days-back', '10', '--max-requests', '30'"),
      py('nse_fo_market_positioning_fetcher', "'--days-back', '10'"), RECONCILE, SPLITS, DAY_CHECK], "they read the exchange's own row for the day"),
    rule(RECONCILE, QUALITY, 'bad bars are flagged on the corrected prices'),
    rule(SPLITS, [DAY_CHECK, QUALITY, ...OUTCOMES], 'an unadjusted split reads as a fall of up to 80% (AF-20261211-03)'),
    rule(DAY_CHECK, [py('intraday_features'), py('intraday_outcome_resolver')], 'the 15-minute bars are provisional until checked (AF-20261224-92)'),
    rule(QUALITY, [py('relative_strength'), py('mc_price_features_ohlcv'), ...OUTCOMES], 'they skip the bars it flags'),

    rule(OUTCOMES, [py('exit_labeler', "'--limit', '500'"), ENSEMBLE_UPDATE, CALIBRATION, py('reward_engine')], "they learn from tonight's graded results"),
    rule(ENSEMBLE_UPDATE, ENSEMBLE_SCORE, 'scoring uses the updated model'),
    rule(ENSEMBLE_SCORE, CALIBRATION, 'it calibrates the probabilities just written'),
    rule(NEWS_LINK, py('event_triggers'), 'the news count reads the link table that step rebuilds'),
    rule(py('high_flyer_retrospective'), 'sendAccuracyDigest(', 'the message reports what it has just computed'),
    rule(py('nse_symbol_isin_fetcher', "'--recent'"), BREAKOUT_TRAIN, 'training admits a delisted stock only when its ISIN is stored (AF-20261213-08)'),
    rule(BREAKOUT_TRAIN, BREAKOUT_SCORE, 'one scoring pass, with whichever model is active after training (AF-20261119-18)'),
    rule(py('intraday_outcome_resolver'), py('intraday_strategy_learner'), 'the learner reads the trades just graded'),
  ].flat(),

  processMlNightlyExtras: [
    rule(SCORECARD, GATE, 'the gate reads the scorecard snapshot'),
    rule([py('call_attribution', "'--persist'"), GATE], 'sendLearningReview(', "Friday's message reports both"),
    rule(py('paper_book', "'--persist'"), py('sizing_shadow_arm', "'--persist'"), "it re-weights the paper book's own holdings"),
    rule(['forward_test_report', 'plan_ledger', 'gap_up_delay_shadow', 'combo_reversal_shadow', 'accuracy_scorecard', 'call_attribution',
      'ranker_challenger_gate', 'paper_book', 'sizing_shadow_arm', 'liquid_hold_shadow'].map((s) => py(s, "'--persist'")),
    py('performance_tracker', "'--horizon', '5'"), "graders judge last night's ranking, so they run before the long steps, ahead of the 22:30 ranking"),
  ].flat(),

  processMlWeeklyData: [
    rule(py('marketsmojo_fintrend_fetcher'), py('fintrend_forward_test', "'--persist'"), 'it tests the score just captured'),
    rule([py('outcome_resolver', "'--horizon', '5'"), py('outcome_resolver', "'--horizon', '15'")], py('exit_labeler'), 'exits are labelled only for graded calls'),
  ].flat(),

  processMlWeeklyRetrain: [
    rule(py('engine_composite'), "'--table', 'engine_composite_scores'", 'the grade reads the composite just stored'),
  ].flat(),
};

/** Orders that are wrong today. Take an entry out in the change that fixes it. */
const KNOWN_BROKEN = [
  `AF-20261231-12: ${STOCK_CHAIN} -> ${py('oi_delta_features')}`,
  `AF-20261231-12: ${STOCK_CHAIN} -> ${py('sector_fo_proxy')}`,
  `AF-20261231-13: ${NEWS_LINK} -> ${py('event_triggers')}`,
];
const name = (r: Pair) => `${r.before} -> ${r.after}`;
const known = new Set(KNOWN_BROKEN.map((k) => k.slice(k.indexOf(': ') + 2)));

describe.each(Object.entries(RULES))('%s step order', (job, rules) => {
  const steps = statements(queues, job);

  it('breaks no rule except the ones already in the ledger', () => {
    const broken = rules.filter((r) => !holds(steps, r));
    expect(broken.filter((r) => !known.has(name(r))).map((r) => `${name(r)} (${r.why})`)).toEqual([]);
    // A known fault that is now in order must leave KNOWN_BROKEN, or it could come back unnoticed.
    expect(rules.filter((r) => known.has(name(r)) && holds(steps, r)).map(name)).toEqual([]);
  });

  it('every rule fails when its two steps change places', () => {
    const blind = rules.filter((r) => !known.has(name(r))).filter((r) => {
      const [b, a] = [position(steps, r.before), position(steps, r.after)];
      const swapped = [...steps];
      [swapped[b], swapped[a]] = [steps[a], steps[b]];
      return holds(swapped, r);
    });
    expect(blind.map(name)).toEqual([]);
  });
});

describe('step order rules', () => {
  it('every known fault is still one of the rules', () => {
    const all = new Set(Object.values(RULES).flat().map(name));
    expect([...known].filter((k) => !all.has(k))).toEqual([]);
  });

  it('finds the feature steps by what they do, not by a typed list', () => {
    expect(featureSteps).toContain(py('hv_features')); // updates the table
    expect(featureSteps).toContain(py('mf_sector_allocation_fetcher')); // a fetcher that writes through a helper
  });

  it('weekend training fetches nothing and labels nothing (AF-20260912-13)', () => {
    expect(statements(queues, 'processMlWeeklyRetrain').join('\n')).not.toMatch(/runPython\('(\w+_fetcher|outcome_resolver|exit_labeler)\.py'/);
  });

  it('does not count steps that run together, or are not waited for, as ordered', () => {
    const job = (body: string) => statements(`async function j() {\n${body}\n}\n`, 'j');
    const ab = { before: 'a.py', after: 'b.py', why: '' };
    expect(holds(job("  await runPython('a.py')\n    .catch(x);\n  await runPython('b.py');"), ab)).toBe(true);
    expect(holds(job("  await Promise.allSettled([\n    runPython('a.py'),\n    runPython('b.py'),\n  ]);"), ab)).toBe(false);
    expect(holds(job("  void runPython('a.py');\n  await runPython('b.py');"), ab)).toBe(false);
    expect(() => holds(job("  // await runPython('a.py');\n  await runPython('b.py');"), ab)).toThrow('found 0 times');
  });
});
