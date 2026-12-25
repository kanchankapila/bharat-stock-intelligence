// Unit tests for rules-pointer.mjs
// Verifies that path patterns accurately resolve relevant rule files (including ml-model-bugs.md,
// recurring-bugs.md, data-sources.md, scoring-authority.md, measurement.md, and migration reviews).
import { describe, it, expect } from 'vitest';
import { existsSync, rmSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { getRulesForPath, getTableNotes } from './rules-pointer.mjs';

describe('rules-pointer', () => {
  it('returns null for non-code files like .md or .json', () => {
    expect(getRulesForPath('README.md')).toBeNull();
    expect(getRulesForPath('package.json')).toBeNull();
  });

  it('matches ml-model-bugs.md and recurring-bugs.md for ML ensemble python files', () => {
    const res = getRulesForPath('src/server/ml_ensemble.py');
    expect(res).not.toBeNull();
    expect(res.rules).toContain('ml-model-bugs.md');
    expect(res.rules).toContain('recurring-bugs.md');
  });

  it('matches ml-model-bugs.md for model promotion and drift scripts', () => {
    const res = getRulesForPath('src/server/model_promotion.py');
    expect(res).not.toBeNull();
    expect(res.rules).toContain('ml-model-bugs.md');
  });

  it('matches data-sources.md and recurring-bugs.md for fetchers', () => {
    const res = getRulesForPath('src/server/mover_screener_fetcher.py');
    expect(res).not.toBeNull();
    expect(res.rules).toContain('data-sources.md');
    expect(res.rules).toContain('recurring-bugs.md');
  });

  it('matches scoring-authority.md for signal and scoring services', () => {
    const res = getRulesForPath('src/server/scoring_engine.py');
    expect(res).not.toBeNull();
    expect(res.rules).toContain('scoring-authority.md');
  });

  it('matches measurement.md for backtester and factor scripts', () => {
    const res = getRulesForPath('src/server/factor_backtest.py');
    expect(res).not.toBeNull();
    expect(res.rules).toContain('measurement.md');
    expect(res.rules).toContain('ml-model-bugs.md');
  });

  // The reviews carry disable-model-invocation, so Claude cannot run them as /name: it must be given the file.
  it.each([
    ['migrations/20260825_test_migration.sql', 'migration-safety-review.md'],
    ['src/server/routers/ml.router.ts', 'trpc-surface-review.md'],
    ['src/server/model_promotion.py', 'ml-promotion-gate-review.md'],
    ['src/server/factor_backtest.py', 'measurement-integrity-review.md'],
  ])('%s points at a review file that exists', (path, review) => {
    const res = getRulesForPath(path);
    expect(res.extras).toEqual([review]);
    expect(res.hookSpecificOutput.additionalContext).toContain(`.claude/commands/${review}`);
    expect(existsSync(`.claude/commands/${review}`)).toBe(true);
  });

  it('names no review for a file none of them covers, or for a test', () => {
    expect(getRulesForPath('src/server/mover_screener_fetcher.py').extras).toEqual([]);
    expect(getRulesForPath('src/server/tests/test_model_promotion.py').extras).toEqual([]);
  });

  it('handles Windows backslash paths seamlessly', () => {
    const res = getRulesForPath('src\\server\\dl_engine.py');
    expect(res).not.toBeNull();
    expect(res.rules).toContain('ml-model-bugs.md');
    expect(res.rules).toContain('recurring-bugs.md');
  });
});

describe('data dictionary notes on an edit', () => {
  const sql = 'SELECT 1 FROM signal_outcomes so JOIN quant_scores qs ON qs.symbol = so.symbol JOIN no_such_table x ON true';

  it('says what each documented table holds and how it misleads', () => {
    const res = getTableNotes('src/server/x.py', sql);
    expect(res.tables).toEqual(['signal_outcomes', 'quant_scores']);
    expect(res.text).toContain('signal_outcomes (model input: labels');
    expect(res.text).toContain('Current snapshot only');
    expect(res.text).toContain('python -m ontology use');
  });

  it('is quiet for tests, prose, code without tables, and tables already explained', () => {
    expect(getTableNotes('src/server/tests/test_x.py', sql).tables).toEqual([]);
    expect(getTableNotes('docs/x.md', sql).tables).toEqual([]);
    expect(getTableNotes('src/server/x.ts', 'const from = 1').tables).toEqual([]);
    expect(getTableNotes('src/server/x.py', sql, ['quant_scores']).tables).toEqual(['signal_outcomes']);
  });

  it('runs as the declared hook, once per table per session, and survives a bad payload', () => {
    const run = input => spawnSync('node', ['.claude/hooks/rules-pointer.mjs'], {
      input, encoding: 'utf8', env: { ...process.env, VITEST: '', NODE_ENV: '' },
    });
    const sid = `vitest-${process.pid}`;
    const payload = JSON.stringify({ session_id: sid, tool_input: { file_path: 'src/server/x.py', new_string: sql } });
    try {
      const first = JSON.parse(run(payload).stdout).hookSpecificOutput.additionalContext;
      expect(first).toContain('recurring-bugs.md');
      expect(first).toContain('- quant_scores');
      const second = JSON.parse(run(payload).stdout).hookSpecificOutput.additionalContext;
      expect(second).toContain('recurring-bugs.md');
      expect(second).not.toContain('- quant_scores');
    } finally {
      rmSync(`.claude/.session-start/tables-${sid}.json`, { force: true });
    }
    expect(run('not json')).toMatchObject({ status: 0, stdout: '' });
  });
});
