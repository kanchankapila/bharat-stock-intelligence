import { describe, it, expect } from 'vitest';
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';

/**
 * AF-20261231-06: four vendor syncs each held a copy of the step that records a stock joining or leaving a list,
 * and two faults were fixed in one copy and missed in another (AF-20261203-17, AF-20261224-62). There is one step
 * now, screenerMembership.ts; screenerMembership.test.ts checks the rows it writes. This fails when a copy returns.
 *
 * AF-20261120-06: vendors issue overlapping list ids, so every statement of that step must name the source, or it
 * closes the OTHER vendor's open episode for the same stock.
 */
const root = join(__dirname, '..');
const lines = readdirSync(root, { recursive: true, encoding: 'utf8' })
  .map(f => f.replace(/\\/g, '/'))
  .filter(f => f.endsWith('.ts') && !f.includes('__tests__/'))
  .flatMap(file => readFileSync(join(root, file), 'utf8').split('\n').map(line => ({ file, line })));
const filesWith = (re: RegExp) => lines.filter(l => re.test(l.line)).map(l => l.file);
const STEP = 'screenerMembership.ts';

describe('one step records who joined and left a list (AF-20261231-06)', () => {
  it.each([
    ['opens an episode', /INSERT\b.*\bINTO screener_appearances\b/],
    ['closes an episode', /UPDATE screener_appearances SET exited_date/],
    ['opens a history row', /INSERT\b.*\bINTO screener_history_log\b/],
    ['closes a history row', /UPDATE screener_history_log SET exit_date/],
    ['reads the open members', /SELECT symbol FROM screener_appearances WHERE screener_id = \? AND exited_date IS NULL/],
  ])('only screenerMembership.ts %s', (_what, re) => {
    expect(filesWith(re)).toEqual([STEP]);
  });

  it('each vendor sync calls it once, under its own source', () => {
    const calls = lines.flatMap(({ file, line }) =>
      [...line.matchAll(/await recordScreenerMembership\('(\w+)'/g)].map(m => `${file} ${m[1]}`));
    expect(calls.sort()).toEqual([
      'etMarketstatsSync.ts et_marketstats', 'etnowScreenerSync.ts etnow',
      'moneycontrolScreener.ts moneycontrol', 'trendlyneScreener.ts trendlyne']);
  });

  it('every read and exit in it names the source (AF-20261120-06)', () => {
    const statements = lines.filter(l => l.file === STEP && /(SELECT symbol FROM|UPDATE) screener_/.test(l.line));
    expect(statements).toHaveLength(3);
    for (const { line } of statements) expect(line).toContain('AND source = ?');
  });
});
