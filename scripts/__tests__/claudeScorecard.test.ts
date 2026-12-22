import { describe, expect, it } from 'vitest';
// @ts-expect-error -- plain .mjs module, no type declarations
import { ciSummary, failedFirst, ledgerRows, recheckSummary, sample, SAMPLE_SIZE, weekOf } from '../claudeScorecard.mjs';

const row = (id: string, closed: string, { lane = 'FIX', status = 'done', immunized = '`a.test.ts`' } = {}) =>
  `| ${id} | 2026-12-01 | x | the problem | ${lane} | ${status} | ${immunized} | ${closed} |`;
const many = (n: number) => ledgerRows(Array.from({ length: n }, (_, i) => row(`AF-20261201-${i + 10}`, '2026-12-10')).join('\n'));

describe('claude scorecard', () => {
  it('counts only fixes closed in the window, and only those that say the test failed without the fix', () => {
    const rows = ledgerRows([
      row('AF-20261201-01', '2026-12-16', { immunized: '`a.test.ts` (failed on the old router)' }),
      row('AF-20261201-02', '**2026-12-17**', { status: 'Fixed; negative control run' }),
      row('AF-20261201-03', '2026-12-18', { status: 'the nightly job failed until the first retry' }),
      row('AF-20261201-04', '2026-12-18', { immunized: '`test_failed_rows.py`' }),
      row('AF-20261201-05', '2026-12-14', { immunized: 'failed first' }),
      row('AF-20261201-06', '2026-12-18', { lane: 'EVIDENCE', immunized: 'failed first' }),
      row('AF-20261201-07', '—'),
    ].join('\n'));
    expect(failedFirst(rows, '2026-12-15', '2026-12-22')).toEqual({ closed: 4, failedFirst: 2 });
  });

  it('draws one fixed sample a week, and a different one the next week', () => {
    const ids = (day: string, done?: Set<string>) => sample(many(60), day, done).map((r: { id: string }) => r.id);
    const monday = ids('2026-12-21');
    expect(monday).toHaveLength(SAMPLE_SIZE);
    expect(ids('2026-12-27')).toEqual(monday);
    expect(ids('2026-12-28')).not.toEqual(monday);
    expect(ids('2026-12-28', new Set(ids('2026-12-28')))).not.toContain(ids('2026-12-28')[0]);
    expect(weekOf('2026-12-27')).toBe('2026-12-21');
  });

  it('does not sample a row closed during the week, which would change the draw', () => {
    expect(sample(ledgerRows(row('AF-20261201-01', '2026-12-22')), '2026-12-23')).toEqual([]);
  });

  it('leaves cancelled and running jobs out, and unclear verdicts visible', () => {
    expect(ciSummary([
      { conclusion: 'success', testsSkipped: false }, { conclusion: 'failure', testsSkipped: true },
      { conclusion: 'cancelled', testsSkipped: false }, { conclusion: null, testsSkipped: false },
    ])).toEqual({ runs: 2, passed: 1, testsSkipped: 1 });
    expect(recheckSummary([{ verdict: 'holds' }, { verdict: 'broken' }, { verdict: 'unclear' }])).toEqual({ holds: 1, broken: 1, unclear: 1 });
  });
});
