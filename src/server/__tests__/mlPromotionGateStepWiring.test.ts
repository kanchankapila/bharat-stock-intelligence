import { describe, it, expect } from 'vitest';
import { readFileSync, readdirSync } from 'fs';
import { join } from 'path';

// ml-promotion-gate-review, 2026-08-19: cs_ranker.py/exit_policy.py/online_learner.py each write
// a promotion decision to model_registry, but their runPython() calls were bare
// `.catch(e => console.warn(...))` instead of T.run(...) -- the same steps' siblings
// (ml-ensemble-train, strategy-optimizer, densify-feature-matrix, event-triggers) had already
// been upgraded to T.run for exactly this reason (queues.ts's own comment: "so their monitor
// state reflects the REAL outcome ... not the blanket 'success' the completed handler used to
// stamp"). A source scan, not a call-through test, because these are BullMQ processor functions
// with heavy real I/O -- pinning the wiring is what regresses if someone reverts to a bare
// .catch, which is the actual failure mode this closes.
describe('promotion-gate training steps are tracked by StepTracker, not a bare .catch', () => {
  const src = readFileSync(join(__dirname, '..', 'queues.ts'), 'utf8');

  it.each([
    ['breakout-classifier-train', "runPython('breakout_classifier.py', ['--train']"],
  ])('%s wraps its runPython call in T.run(...)', (stepName, callSnippet) => {
    const idx = src.indexOf(callSnippet);
    expect(idx, `${callSnippet} not found in queues.ts`).toBeGreaterThan(-1);
    // The call snippet must sit inside a `T.run('<stepName>', () => ...)` on the same statement.
    const lineStart = src.lastIndexOf('\n', idx);
    const statement = src.slice(lineStart, idx);
    expect(statement).toContain(`T.run('${stepName}'`);
  });
});

// AF-20261213-09: ml_ensemble --train ran 77.6 min standalone on an idle host (2026-12-13) and
// was killed at its 90 min budget inside the weekly chain the same day. Budget >= ~1.9x standalone.
describe('ml-ensemble-train budget covers its measured runtime', () => {
  const src = readFileSync(join(__dirname, '..', 'queues.ts'), 'utf8');
  it('allows about twice the 77.6 min standalone run', () => {
    const m = src.match(/runPython\('ml_ensemble\.py', \['--train', '--score'[^\]]*\], (\d+) \* 60_000\)/);
    expect(m, 'ml_ensemble.py --train call not found in queues.ts').not.toBeNull();
    expect(Number(m![1])).toBeGreaterThanOrEqual(150);
  });
});

// AF-20261119-18: breakout scores once per run (train, then score with the active model), and the
// retired no-edge movement predictor stays off the nightly chain.
describe('nightly model chain does no redundant or retired work', () => {
  const src = readFileSync(join(__dirname, '..', 'queues.ts'), 'utf8');
  const calls = (snippet: string) => src.split(snippet).length - 1;

  it('scores breakout_classifier exactly once', () => {
    expect(calls("runPython('breakout_classifier.py', ['--score']")).toBe(1);
    expect(calls("'--train', '--score']")).toBe(0);
  });

  it('does not train exit_policy.py, whose output has no reader (AF-20261230-35)', () => {
    expect(calls("runPython('exit_policy.py'")).toBe(0);
  });

  // Its only page was removed on 2026-12-31 (AF-20261231-08).
  it('no job or engine runs confluence_ml_engine.py, whose output has no reader', () => {
    const server = join(__dirname, '..');
    const files = ['queues.ts', 'confluenceEngine.ts', ...readdirSync(join(server, 'jobs')).filter(f => f.endsWith('.ts')).map(f => `jobs/${f}`)];
    expect(files).toContain('jobs/confluence.jobs.ts');
    const callers = files.filter(f => readFileSync(join(server, f), 'utf8').includes("runPython('confluence_ml_engine.py'"));
    expect(callers).toEqual([]);
  });

  // AF-20261230-33: the promotion gate compares cv_auc, which tuning would score on the rows it tuned on.
  it('trains the ensemble without --tune', () => {
    expect(calls("'--tune'")).toBe(0);
  });

  it('does not schedule movement_predictor.py', () => {
    expect(calls("runPython('movement_predictor.py'")).toBe(0);
  });
});

