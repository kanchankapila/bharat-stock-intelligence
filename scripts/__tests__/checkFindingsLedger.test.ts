import { describe, expect, it } from 'vitest';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
// @ts-expect-error -- plain .mjs module, no type declarations
import { validate, validateDetailed, missingIds, goneRows, crossFileDuplicates, overdueRows, unscheduledRows, forwardTestsWithoutRow } from '../checkFindingsLedger.mjs';

const HDR = '| ID | Found | Class | Finding | Lane | Status | Immunized | Closed |\n|---|---|---|---|---|---|---|---|';
const table = (...rows: string[]) => [HDR, ...rows].join('\n');

// The first lookup walks every test directory; on a loaded host that exceeded the 5s default.
describe('checkFindingsLedger.validate', { timeout: 60_000 }, () => {
  it('rejects a row a scripted edit split into one cell per character instead of skipping it', () => {
    // 2026-11-12: a regex mangled in a shell heredoc turned four rows into "||| |A|F|-|2|0|..." lines;
    // the validator ignored any line not starting "| AF-" and stayed green.
    const good = '| AF-20260930-90 | 2026-09-30 | x | bug | FIX | fixed | `test_nt_change_oi_fetcher.py` | 2026-09-30 |';
    const mangled = '|||' + ' ' + [...good.replace(/\|/g, '')].join('|');
    expect(validate(table(good))).toEqual([]);
    expect(validate(table(good, mangled)).join()).toMatch(/not an AF- row/);
  });

  it('rejects a damaged row that lost its leading pipe and so broke out of the end of its table', () => {
    // Opus review 2026-11-13: such a line was read as "the table ended" and never flagged.
    const good = '| AF-20260930-90 | 2026-09-30 | x | bug | FIX | fixed | `test_nt_change_oi_fetcher.py` | 2026-09-30 |';
    const broken = [...good.replace(/\|/g, '')].join('|');
    expect(validate(table(good, broken)).join()).toMatch(/broke out of its table/);
    expect(validate(table(good) + '\n\nA sentence after the table with one | pipe.')).toEqual([]);
  });

  it('missingIds reports a row that was deleted since an earlier version of the ledger', () => {
    const a = '| AF-20260930-90 | 2026-09-30 | x | bug | FIX | fixed | y | 2026-09-30 |';
    const b = '| AF-20260930-91 | 2026-09-30 | x | bug | FIX | fixed | y | 2026-09-30 |';
    expect(missingIds(table(a, b), table(a))).toEqual(['AF-20260930-91']);
    expect(missingIds(table(a), table(a, b))).toEqual([]);
  });

  it('accepts a closed FIX row that cites an existing test file', () => {
    const t = table('| AF-20260930-90 | 2026-09-30 | x | bug | FIX | fixed | `test_nt_change_oi_fetcher.py` | 2026-09-30 |');
    expect(validate(t)).toEqual([]);
  });

  it('accepts an existing TSX render regression by path or basename', () => {
    for (const name of ['src/components/CommandCenterDashboard.test.tsx', 'CommandCenterDashboard.test.tsx']) {
      expect(validate(table(`| AF-20261025-99 | 2026-10-25 | x | UI bug | FIX | fixed | ${name} | 2026-10-25 |`))).toEqual([]);
    }
  });

  it('does not accept an existing filename merely as a prefix of a nonexistent artifact', () => {
    expect(validate(table('| AF-20261025-99 | 2026-10-25 | x | UI bug | FIX | fixed | src/components/CommandCenterDashboard.test.tsx.nonexistent | 2026-10-25 |')).join()).toMatch(/cites no existing regression test/);
  });

  it('accepts a closed FIX row that cites an existing named test class', () => {
    const t = table('| AF-20260930-90 | 2026-09-30 | x | bug | FIX | fixed | `TestFetchRetriesTransient405` | 2026-09-30 |');
    expect(validate(t)).toEqual([]);
  });

  it('finds a named test in either of two files with the same name', () => {
    // Only the last one listed was read, and Windows lists them in another order than CI.
    for (const name of ['test_resolve_outcomes_uses_horizon_not_30_days', 'test_batch_lookup_runs_on_the_fixture_tables']) {
      expect(validate(table(`| AF-20260930-90 | 2026-09-30 | x | bug | FIX | fixed | \`${name}\` | 2026-09-30 |`))).toEqual([]);
    }
  });

  it('rejects a closed FIX row with no regression test', () => {
    const t = table('| AF-20260930-91 | 2026-09-30 | x | bug | FIX | fixed | — | 2026-09-30 |');
    expect(validate(t).join()).toMatch(/cites no existing regression test/);
  });

  it('rejects a closed FIX row citing a test that does not exist', () => {
    const t = table('| AF-20260930-92 | 2026-09-30 | x | bug | FIX | fixed | `TestNoSuchThingAnywhere` and `test_made_up_file.py` | 2026-09-30 |');
    expect(validate(t).join()).toMatch(/cites no existing regression test/);
  });

  it('rejects an open row with no stated reason, accepts one with a reason', () => {
    expect(validate(table('| AF-20260930-93 | 2026-09-30 | x | bug | FIX | will do later | — | — |')).join())
      .toMatch(/none of the four reasons/);
    expect(validate(table('| AF-20260930-94 | 2026-09-30 | x | bug | EVIDENCE | measuring first | — | — |'))).toEqual([]);
  });

  describe('FIX rows cannot stay open on EVIDENCE', () => {
    const row = (found: string, lane: string, status: string) => table(`| AF-20261103-90 | ${found} | x | bug | ${lane} | ${status} | — | — |`);

    it('rejects a post-FIX_RULE_START open FIX row whose only reason is EVIDENCE', () => {
      expect(validate(row('2026-11-04', 'FIX', 'EVIDENCE: the local fix passes')).join()).toMatch(/AF-20261103-90.*FIX row.*EVIDENCE/);
      expect(validate(row('2026-11-04', 'fix', 'EVIDENCE: the local fix passes')).join()).toMatch(/FIX row.*EVIDENCE/);
      expect(validate(row('2026-11-04', '**FIX**', 'EVIDENCE: the local fix passes')).join()).toMatch(/FIX row.*EVIDENCE/);
    });

    it('accepts DEPLOY-PENDING and a user decision on a FIX row', () => {
      expect(validate(row('2026-11-04', 'FIX', 'DEPLOY-PENDING: needs pm2 restart'))).toEqual([]);
      expect(validate(row('2026-11-04', 'FIX', 'needs a user decision: which vendor'))).toEqual([]);
    });

    it('matches DEPLOY-PENDING as a case-sensitive token, not prose', () => {
      expect(validate(row('2026-11-04', 'FIX', 'deploy pending, EVIDENCE only')).join()).toMatch(/FIX row.*EVIDENCE/);
    });

    it('still accepts EVIDENCE on an EVIDENCE-lane row', () => {
      expect(validate(row('2026-11-04', 'EVIDENCE', 'Open - EVIDENCE: measure first'))).toEqual([]);
    });

    it('only warns for FIX rows found between RULE_START and FIX_RULE_START', () => {
      const r = validateDetailed(row('2026-10-20', 'FIX', 'EVIDENCE: the local fix passes'));
      expect(r.problems).toEqual([]);
      expect(r.warnings.join()).toMatch(/AF-20261103-90/);
    });

    it('only warns for a FIX row found on 2026-11-03', () => {
      const r = validateDetailed(row('2026-11-03', 'FIX', 'EVIDENCE: the local fix passes'));
      expect(r.problems).toEqual([]);
      expect(r.warnings.join()).toMatch(/AF-20261103-90/);
    });

    it('does not warn about a closed FIX row', () => {
      const r = validateDetailed(table('| AF-20261103-91 | 2026-11-03 | x | bug | FIX | EVIDENCE noted | `test_nt_change_oi_fetcher.py` | 2026-11-03 |'));
      expect(r).toEqual({ problems: [], warnings: [] });
    });
  });

  it('does not re-judge rows found before the rule started', () => {
    expect(validate(table('| AF-20260801-01 | 2026-08-01 | x | bug | FIX | fixed | — | 2026-08-01 |'))).toEqual([]);
  });

  it('flags structural breakage: headerless rows, stray pipes, control chars, duplicate ids', () => {
    const out = validate([
      'prose',
      '| AF-20260930-95 | 2026-09-30 | x | bug | FIX | fixed | `test_nt_change_oi_fetcher.py` | 2026-09-30 |',
      HDR,
      '| AF-20260930-96 | 2026-09-30 | x | a | b | c | FIX | fixed | x | 2026-09-30 |',
      '| AF-20260930-97 | 2026-09-30 | x | bug | EVIDENCE | open\x0b | — | — |',
      '| AF-20260930-97 | 2026-09-30 | x | bug | EVIDENCE | open | — | — |',
    ].join('\n')).join('\n');
    // Evidence requirements remain date-scoped, but active IDs must always be unique.
    const old = validateDetailed(table(
      '| AF-20260801-02 | 2026-08-01 | x | a | EVIDENCE | open | — | — |',
      '| AF-20260801-02 | 2026-08-01 | x | a | EVIDENCE | restated | — | — |'));
    expect(old.problems.join()).toMatch(/duplicate ID/);
    expect(old.warnings).toEqual([]);
    expect(out).toMatch(/outside any table/);
    expect(out).toMatch(/10 cells in a 8-column table/);
    expect(out).toMatch(/vertical-tab/);
    expect(out).toMatch(/duplicate ID/);
  });

  // The live ledger is checked for STRUCTURE here (structure is never legitimately "in
  // progress"). The per-row policy checks run via `npm run findings:check` in the audit-loop /
  // weekend-audit / session-close skills: a concurrent session's half-written row must not turn
  // every other session's suite red.
  //
  // AF-20260930-03 left AF-20260823-79/-80/-81 and AF-20260824-82 here as a known-blocked list --
  // headerless rows after prose, blank lines between them, -79/-80 missing four columns entirely,
  // and -82 split across seven physical lines. REPAIRED 2026-10-01 (user-authorised): the four
  // missing columns filled in from each row's own prose, -82 joined into one line and closed
  // against the non-NULL held-out AUC rows it was waiting on, and the table header + separator
  // restored above the block. The list is therefore EMPTY, which is the stronger end state -- it
  // now guards the whole ledger rather than four known holes. `npm run findings:check` is green.
  const KNOWN_BLOCKED: string[] = [];

  it('the real ledger has no structural problems beyond the known-blocked rows', () => {
    const real = readFileSync(resolve(__dirname, '../../docs/audit-findings.md'), 'utf8');
    const structural = (validate(real) as string[]).filter(p => !/cites no existing|none of the four reasons|FIX row|Closed cell|no "Recheck/.test(p));
    const unexpected = structural.filter(p => !KNOWN_BLOCKED.some(id => p.includes(id)));
    expect(unexpected).toEqual([]);
    const stillBroken = KNOWN_BLOCKED.filter(id => structural.some(p => p.includes(id)));
    expect(stillBroken, 'repaired -- remove these from KNOWN_BLOCKED').toEqual(KNOWN_BLOCKED);
  });
});

// 2026-11-27: closed rows move to docs/audit-findings-archive.md at the user's request.
describe('findings ledger with an archive file', () => {
  const row = (id: string) => `| ${id} | 2026-10-01 | c | f | EVIDENCE | calendar-blocked | x | 2026-10-02 |`;
  const tbl = (...ids: string[]) =>
    ['| ID | Found | Class | Finding | Lane | Status | Immunized | Closed |', '|---|---|---|---|---|---|---|---|', ...ids.map(row)].join('\n');

  it('keeps pre-rule archive history grandfathered without allowing modern duplicate IDs', () => {
    const legacy = table(
      '| AF-20260801-01 | 2026-08-01 | c | f | ACCEPT | accepted | — | 2026-08-02 |',
      '| AF-20260801-01 | 2026-08-01 | c | f | ACCEPT | historical update | — | 2026-08-03 |',
    );
    const history = validateDetailed(legacy, { archive: true });
    expect(history.problems).toEqual([]);
    expect(history.warnings.join()).toMatch(/duplicate ID/);
    expect(validateDetailed(tbl('AF-20261001-01', 'AF-20261001-01'), { archive: true }).problems.join())
      .toMatch(/duplicate ID/);
  });

  it('treats an archived row as present and still reports one that is in neither file', () => {
    const before = [tbl('AF-20261001-01', 'AF-20261001-02', 'AF-20261001-03'), ''];
    expect(goneRows(before, [tbl('AF-20261001-01'), tbl('AF-20261001-02')])).toEqual(['AF-20261001-03']);
  });

  it('rejects an id used in both the ledger and the archive', () => {
    expect(crossFileDuplicates(tbl('AF-20261001-01'), tbl('AF-20261001-01'))).toEqual(['AF-20261001-01']);
    expect(crossFileDuplicates(tbl('AF-20260801-01'), tbl('AF-20260801-01'))).toEqual([]);
  });
});

describe('recheck dates and the Closed cell (AF-20261127-07)', { timeout: 60_000 }, () => {
  const open = (id: string, found: string, status: string, closed = '') =>
    `| ${id} | ${found} | x | bug | EVIDENCE | Open: EVIDENCE. ${status} | | ${closed} |`;

  it('lists open rows whose Recheck date has arrived, and no closed or future ones', () => {
    const t = table(
      open('AF-20261001-01', '2026-10-01', 'Recheck: 2026-11-27.'),
      open('AF-20261001-02', '2026-10-01', 'Recheck: 2026-11-29.'),
      '| AF-20261001-03 | 2026-10-01 | x | bug | EVIDENCE | done. Recheck: 2026-11-01. | | 2026-11-02 |',
      // history prepended to a cell: the first token is the current one
      open('AF-20261001-04', '2026-10-01', 'Recheck: 2027-01-01. Earlier: Recheck: 2026-11-01.'),
    );
    expect(overdueRows(t, '2026-11-28')).toEqual([{ id: 'AF-20261001-01', recheck: '2026-11-27' }]);
    expect(unscheduledRows(table(open('AF-20261001-05', '2026-10-01', ''), open('AF-20261001-06', '2026-10-01', 'Recheck: 2027-01-01.'))))
      .toEqual(['AF-20261001-05']);
  });

  it('carries the plain name of a study beside its date', () => {
    const t = table(open('AF-20261001-01', '2026-10-01', 'Recheck: 2026-11-27. Study: "20-session hold vs. the index fund". Earlier: x.'));
    expect(overdueRows(t, '2026-11-28')).toEqual([
      { id: 'AF-20261001-01', recheck: '2026-11-27', study: '20-session hold vs. the index fund' }]);
  });

  it('rejects a running forward test with no open study row: two were closed once their code was live', () => {
    const rules = '## Forward tests running now\n\n| Test | Bar | Verdict |\n|---|---|---|\n| A (AF-20261001-01) | 1 | 2027 |\n| B (`b_shadow`) | 1 | 2027 |\n| C (same script) | 1 | 2027 |\n\n## Already tested\n| D (AF-20261001-09) | x | y |';
    const a = open('AF-20261001-01', '2026-10-01', 'Recheck: 2027-01-01. Study: "a".');
    const b = open('AF-20261001-02', '2026-10-01', 'Runs `b_shadow`. Recheck: 2027-01-01. Study: "b".');
    expect(forwardTestsWithoutRow(table(a, b), rules)).toEqual([]);
    expect(forwardTestsWithoutRow(table(a), rules)).toEqual(['b_shadow']);
    expect(forwardTestsWithoutRow(table(a.replace('|  |', '| 2026-11-02 |'), b), rules)).toEqual(['AF-20261001-01']);
    // another open row may carry a closed one's test, as long as it names it
    expect(forwardTestsWithoutRow(table(b.replace('Runs', 'AF-20261001-01; runs')), rules)).toEqual([]);
    expect(forwardTestsWithoutRow(table(a, b), 'no such section')).toEqual(['the "Forward tests running now" table']);
  });

  it('rejects a placeholder in the Closed cell, which hid 35 open rows from the open count', () => {
    for (const cell of ['open', 'partial', '�', '(a)(b) 2026-09-10']) {
      expect(validate(table(open('AF-20261001-01', '2026-10-01', '', cell))).join()).toMatch(/Closed cell/);
    }
  });

  it('requires a Recheck date on an open row found from 2026-11-29', () => {
    expect(validate(table(open('AF-20261129-01', '2026-11-29', ''))).join()).toMatch(/Recheck/);
    expect(validate(table(open('AF-20261129-01', '2026-11-29', 'Recheck: 2026-12-06.')))).toEqual([]);
    expect(validate(table(open('AF-20261128-01', '2026-11-28', '')))).toEqual([]);
  });
});
