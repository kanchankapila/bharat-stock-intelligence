import { describe, expect, it } from 'vitest';
import fs from 'fs';
import { chainSteps, coreMinutes, nights, parseRuns, summarise } from './nightlyStepReport.mjs';

const line = (timestamp, script, args, durationMs, extra = {}) => JSON.stringify({
  level: 'info', message: `[PY] ${script} execution completed`, timestamp, script, args, durationMs, peakMemMb: 100, ...extra,
});
const ANCHOR = 'backfill_technical_features.py --full-today';

describe('nightly step report', () => {
  it('reads the real chain, starting at the step it anchors a night on', () => {
    const steps = chainSteps(fs.readFileSync('src/server/queues.ts', 'utf8'));
    expect(steps[0]).toBe(ANCHOR);
    expect(steps).toContain('nse_bhavcopy_fetcher.py');
    expect(steps).toContain('ml_ensemble.py --incremental --incr-days 3 --label triple_barrier');
  });

  it('ignores commented-out steps and other functions', () => {
    const src = "async function processMlDailyOps() {\n  // await runPython('old.py', [], 1)\n  await runPython('a.py', ['--x', '5'], 1)\n}\nrunPython('b.py', [], 1)";
    expect(chainSteps(src)).toEqual(['a.py --x 5']);
  });

  it('counts a run that logged stdout and stderr once, and keeps its failure', () => {
    const runs = parseRuns([
      line('2026-12-22 19:01:00', 'a.py', [], 60_000),
      line('2026-12-22 19:01:00', 'a.py', [], 60_000, { level: 'error', message: '[PY] a.py encountered an error' }),
      'not json "[PY] ',
    ]);
    expect(runs).toHaveLength(1);
    expect(runs[0]).toMatchObject({ step: 'a.py', durationMs: 60_000, failed: true, peakMb: 100 });
  });

  it('assigns steps to their night across midnight and reports waits, misses and failures', () => {
    const steps = [ANCHOR, 'a.py', 'b.py'];
    const runs = parseRuns([
      line('2026-12-21 18:55:00', 'a.py', [], 1_000), // another job's run, before the chain
      line('2026-12-22 19:00:00', 'backfill_technical_features.py', ['--full-today'], 120_000),
      line('2026-12-22 19:10:00', 'a.py', [], 300_000), // starts 19:05, five minutes after the last step
      line('2026-12-23 00:10:00', 'b.py', [], 60_000, { level: 'error' }),
      line('2026-12-23 19:00:00', 'backfill_technical_features.py', ['--full-today'], 240_000),
      line('2026-12-23 19:01:00', 'a.py', [], 60_000),
    ]);
    const ns = nights(runs, steps);
    expect(ns.map((n) => n.start)).toEqual(['2026-12-22 18:58', '2026-12-23 18:56']);
    expect(ns[0].runs.map((r) => r.gapMs)).toEqual([0, 300_000, 299 * 60_000]);
    expect(ns[1].missing).toEqual(['b.py']);
    expect(coreMinutes(ns[0], [ANCHOR, 'a.py'])).toBe(12); // b.py ran five hours later and is not core
    const rows = summarise(ns, steps);
    expect(rows[1]).toMatchObject({ step: 'a.py', nights: 2, medianMin: 3, maxMin: 5, failures: 0 });
    expect(rows[2]).toMatchObject({ nights: 1, failures: 1 });
  });
});
