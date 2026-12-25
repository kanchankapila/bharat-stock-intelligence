import { describe, it, expect } from 'vitest';
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { RANKER_UPSTREAM } from '../rankerReadiness';

/**
 * The nightly chain is split in two (2026-12-24): ml-daily-ops holds every step a score, a model or the
 * ranking reads, and ml-nightly-extras holds the rest and starts when it ends. The ranking waits only for
 * the first, so a step on the wrong side means a ranking built on last night's data without any error.
 */
const SERVER = join(__dirname, '..');
const src = readFileSync(join(SERVER, 'queues.ts'), 'utf8').replace(/\r\n/g, '\n');

function body(fn: string): string {
  const start = src.indexOf(`async function ${fn}(`);
  expect(start, `${fn} not found`).toBeGreaterThan(-1);
  return src.slice(start, src.indexOf('\n}\n', start)).replace(/^\s*\/\/.*$/gm, '');
}
const scripts = (fnBody: string) => [...new Set([...fnBody.matchAll(/runPython\(\s*'([^']+\.py)'/g)].map((m) => m[1]))];
const read = (script: string) => readFileSync(join(SERVER, script), 'utf8');

/** A script plus every local module it imports: a fetcher can write through a helper. */
function withImports(script: string, seen = new Set<string>()): Set<string> {
  if (seen.has(script) || !existsSync(join(SERVER, script))) return seen;
  seen.add(script);
  for (const m of read(script).matchAll(/^\s*(?:from|import)\s+([a-z_0-9]+)/gm)) withImports(`${m[1]}.py`, seen);
  return seen;
}
const writes = (text: string) => [...new Set(
  [...text.matchAll(/(?:INSERT\s+INTO|UPDATE)\s+([a-z_][a-z_0-9]*_[a-z_0-9]+)/g)].map((m) => m[1]))];

/** What a step runs: its own source plus the helper functions it imports by name, because
 *  mf_sector_allocation_fetcher.py writes technical_signals only through mf_sector_flow_fetcher.py. */
function ownCode(script: string): string {
  const text = read(script);
  const helpers = [...text.matchAll(/^from ([a-z_0-9]+) import (\([^)]*\)|[^\n]+)/gm)].flatMap(([, mod, names]) => {
    if (!existsSync(join(SERVER, `${mod}.py`))) return [];
    const source = read(`${mod}.py`);
    return (names.match(/[a-z_][a-z_0-9]*/gi) ?? []).map((n) =>
      source.match(new RegExp(`^def ${n}\\([\\s\\S]*?(?=^\\S(?!\\s*->)|$(?![\\s\\S]))`, 'm'))?.[0] ?? '');
  });
  return [text, ...helpers].join('\n');
}

const core = body('processMlDailyOps');
const extras = body('processMlNightlyExtras');

describe('nightly core / extras split', () => {
  it('runs exactly the reviewed steps outside the core run', () => {
    expect(scripts(extras)).toEqual([
      'forward_test_report.py', 'plan_ledger.py', 'gap_up_delay_shadow.py', 'market_lab_agreement_shadow.py', 'combo_reversal_shadow.py',
      'accuracy_scorecard.py', 'call_attribution.py', 'ranker_challenger_gate.py', 'paper_book.py', 'sizing_shadow_arm.py',
      'liquid_hold_shadow.py',
      'earnings_preview.py', 'earnings_revision_shadow.py',
      'performance_tracker.py', 'live_screener_resolver.py',
      'nse_fo_activity_fetcher.py', 'nse_corporate_announcements_fetcher.py', 'nse_ipo_calendar_fetcher.py',
      'marketsmojo_technical_fetcher.py', 'marketsmojo_index_fetcher.py', 'investsights_pe_band_fetcher.py',
      'investsights_announcement_intel_fetcher.py', 'investsights_investor_activity_fetcher.py',
    ]);
  });

  it('runs no step twice', () => {
    expect(scripts(core).filter((s) => scripts(extras).includes(s))).toEqual([]);
  });

  it('no core step, and no scoring job before the ranking, reads a table the extras write', () => {
    const readers = new Set<string>();
    for (const s of [...scripts(core), 'unified_ranker.py', 'scoring_engine.py', 'multi_factor_scorer.py']) withImports(s, readers);
    for (const s of scripts(extras)) readers.delete(s);
    const owned = scripts(extras).flatMap((s) => writes(ownCode(s)));
    expect(owned).toContain('strategy_performance'); // the scan finds real tables
    expect(writes(ownCode('mf_sector_allocation_fetcher.py'))).toContain('technical_signals'); // and writes through a helper
    const table = (t: string) => new RegExp(`(?:FROM|JOIN)\\s+${t}\\b`);
    const hits = owned.filter((t) => t !== 'app_settings')
      .flatMap((t) => [...readers].filter((r) => table(t).test(read(r))).map((r) => `${r} reads ${t}`));
    expect(hits).toEqual([]);
  });

  it('hands over after the last core step, and the ranking waits for the core run only', () => {
    const handOff = core.indexOf('await enqueueNightlyExtras()');
    expect(handOff).toBeGreaterThan(core.lastIndexOf('runPython('));
    expect(handOff).toBeLessThan(core.indexOf('T.finish()'));
    expect(RANKER_UPSTREAM).toContain('ml-daily-ops');
    expect(RANKER_UPSTREAM).not.toContain('ml-nightly-extras');
  });
});
