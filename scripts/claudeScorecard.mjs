#!/usr/bin/env node
// Weekly scorecard for the correctness of the work Claude does in this repo (AF-20261222-18).
//
//   node scripts/claudeScorecard.mjs                 # print this week's numbers beside the saved ones
//   node scripts/claudeScorecard.mjs --save          # also store them in docs/claude-scorecard.json
//   node scripts/claudeScorecard.mjs --sample        # this week's 10 closed fixes to re-check: the problem only, not the claimed fix
//   node scripts/claudeScorecard.mjs --record AF-20261222-01 holds "what was run and what it showed"
//
// Verdicts: holds | broken | unclear. The re-check is the only number here that tests whether a
// "closed" fix is really fixed; the other three measure the process around it.
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { overdueRows } from './checkFindingsLedger.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const STORE = resolve(ROOT, 'docs/claude-scorecard.json');
const REPO = 'kanchankapila/bharat-stock-intelligence';
const DAY = 86_400_000;
export const SAMPLE_SIZE = 10;
export const SAMPLE_WINDOW_DAYS = 90;
export const VERDICTS = ['holds', 'broken', 'unclear'];

const iso = ms => new Date(ms).toISOString().slice(0, 10);
const addDays = (day, n) => iso(Date.parse(day) + n * DAY);
/** Monday of the week holding `day`: the key for a week's snapshot and sample. */
export const weekOf = day => addDays(day, -((new Date(day).getUTCDay() + 6) % 7));

export function ledgerRows(text) {
  return text.split(/\r?\n/).filter(l => l.startsWith('| AF-'))
    .map(l => l.split(/(?<!\\)\|/).slice(1, -1).map(c => c.trim())).filter(c => c.length === 8)
    .map(([id, found, cls, finding, lane, status, immunized, closed]) =>
      ({ id, found, cls, finding, lane, status, immunized, closed: closed.match(/^\*{0,2}(\d{4}-\d{2}-\d{2})/)?.[1] ?? null }));
}

const closedFixes = (rows, from, to) => rows.filter(r => /FIX/i.test(r.lane) && r.closed && r.closed > from && r.closed <= to);

// The ledger records this in prose, so the count is of rows that SAY the test failed without the fix:
// any mention in the test's own cell, only an explicit phrase in the longer Status narrative.
const IN_TEST_CELL = /\b(?:fail(?:s|ed)?|red)\b|negative[- ]control|mutat/i;
const IN_STATUS = /\b(?:failed|red) (?:first|before)\b|\bfail(?:s|ed) (?:on|with|without) the (?:unfixed|old|fix)|negative[- ]control/i;
export function failedFirst(rows, from, to) {
  const fixes = closedFixes(rows, from, to);
  return { closed: fixes.length, failedFirst: fixes.filter(r => IN_TEST_CELL.test(r.immunized) || IN_STATUS.test(r.status)).length };
}

/** The same rows for everyone who asks in one week, so the sample cannot be re-drawn until it looks good. */
export function sample(rows, today, done = new Set()) {
  const week = weekOf(today);
  const rank = r => createHash('sha256').update(`${week}:${r.id}`).digest('hex');
  return closedFixes(rows, addDays(week, -SAMPLE_WINDOW_DAYS), addDays(week, -1)).filter(r => !done.has(r.id))
    .map(r => [rank(r), r]).sort(([a], [b]) => (a < b ? -1 : 1)).slice(0, SAMPLE_SIZE).map(([, r]) => r);
}

/** `runs`: { conclusion, testsSkipped }. Cancelled and unfinished runs are neither pass nor fail. */
export function ciSummary(runs) {
  const done = runs.filter(r => r.conclusion === 'success' || r.conclusion === 'failure');
  return { runs: done.length, passed: done.filter(r => r.conclusion === 'success').length, testsSkipped: done.filter(r => r.testsSkipped).length };
}

export function recheckSummary(rechecks) {
  const n = v => rechecks.filter(r => r.verdict === v).length;
  return { holds: n('holds'), broken: n('broken'), unclear: n('unclear') };
}

const share = (a, b) => (b ? `${a} of ${b} (${Math.round((100 * a) / b)}%)` : 'none this week');

function ciRuns(from, to) {
  const gh = path => JSON.parse(execFileSync('gh', ['api', path], { encoding: 'utf8', maxBuffer: 1 << 28, stdio: ['ignore', 'pipe', 'ignore'] }));
  const runs = [];
  for (let page = 1; ; page++) {
    const got = gh(`repos/${REPO}/actions/workflows/ci.yml/runs?branch=main&event=push&created=${addDays(from, 1)}..${to}&per_page=100&page=${page}`).workflow_runs;
    runs.push(...got);
    if (got.length < 100) break;
  }
  return runs.map(r => ({
    conclusion: r.conclusion,
    testsSkipped: r.conclusion === 'failure' && gh(`repos/${REPO}/actions/runs/${r.id}/jobs?per_page=50`).jobs
      .some(j => (j.steps ?? []).some(s => /^(Unit tests|Run pytest)$/.test(s.name) && s.conclusion === 'skipped')),
  }));
}

function main(argv) {
  const today = iso(Date.now() + 5.5 * 3_600_000); // IST
  const ledger = readFileSync(resolve(ROOT, 'docs/audit-findings.md'), 'utf8');
  const rows = ledgerRows(ledger + '\n' + readFileSync(resolve(ROOT, 'docs/audit-findings-archive.md'), 'utf8'));
  const store = existsSync(STORE) ? JSON.parse(readFileSync(STORE, 'utf8')) : { weeks: [], rechecks: [] };
  const write = () => writeFileSync(STORE, `${JSON.stringify(store, null, 2)}\n`);
  const week = weekOf(today);

  if (argv[0] === '--sample') {
    const earlier = new Set(store.rechecks.filter(r => r.week !== week).map(r => r.id));
    for (const r of sample(rows, today, earlier)) console.log(`${r.id}  closed ${r.closed}  ${r.cls}\n  ${r.finding}\n`);
    return 0;
  }
  if (argv[0] === '--record') {
    const [, id, verdict, evidence] = argv;
    if (!rows.some(r => r.id === id && r.closed) || !VERDICTS.includes(verdict) || !evidence?.trim()) {
      console.error(`usage: --record <closed AF id> <${VERDICTS.join('|')}> "<evidence>"`);
      return 1;
    }
    store.rechecks = store.rechecks.filter(r => r.week !== week || r.id !== id);
    store.rechecks.push({ week, id, verdict, evidence });
    write();
    if (verdict === 'broken') console.log(`Re-open ${id} in docs/audit-findings.md, or add a row that names it.`);
    return 0;
  }

  const from = addDays(today, -7);
  let ci = null;
  try { ci = ciSummary(ciRuns(from, today)); } catch (e) { console.error(`CI numbers unavailable (gh: ${String(e.message).split('\n')[0]})`); }
  const now = {
    week, asOf: today, ci, fixes: failedFirst(rows, from, today),
    ledger: { open: rows.filter(r => !r.closed).length, overdue: overdueRows(ledger, today).length },
    rechecks: recheckSummary(store.rechecks.filter(r => r.week === week)),
  };
  for (const w of [...store.weeks.filter(w => w.week !== week).slice(-4), now]) {
    const judged = w.rechecks.holds + w.rechecks.broken;
    console.log(`\nWeek of ${w.week} (7 days to ${w.asOf})`);
    console.log(`  1. main runs that passed:              ${w.ci ? `${share(w.ci.passed, w.ci.runs)}; tests skipped in ${w.ci.testsSkipped}` : 'unavailable'}`);
    console.log(`  2. fixes whose test failed first:      ${share(w.fixes.failedFirst, w.fixes.closed)}`);
    console.log(`  3. findings past their recheck date:   ${share(w.ledger.overdue, w.ledger.open)}`);
    console.log(`  4. closed fixes that still hold:       ${judged ? share(w.rechecks.holds, judged) : 'not re-checked yet'}${w.rechecks.unclear ? `; ${w.rechecks.unclear} unclear` : ''}`);
  }
  if (argv[0] === '--save') {
    store.weeks = [...store.weeks.filter(w => w.week !== week), now];
    write();
  }
  return 0;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) process.exit(main(process.argv.slice(2)));
