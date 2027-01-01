---
name: weekend-audit
description: Saturday clean-up of at most ten existing findings and, once a month from February 2027, a whole-system health check across repo/build, services, jobs, Postgres, the ML layer and the frontend — runs existing checks, adds checks for coverage gaps, rotates through deep audit commands, then hands findings to audit-loop for authorized remediation. Use on a weekend, when asked to audit the whole system or check everything is running correctly, or when scheduling a recurring health check.
---

# Weekend audit

Internal project skill; shared contract/replay requirements live in the audit-loop skill.
For shared-skill handoffs use the same installation/staging set, never a staged caller with
an older live checklist. A review-only request runs discovery and reports the remediation
handoff; Lane 8's fix/deploy obligations apply only when the request authorizes implementation.

## Which run is this (owner, 2027-01-01)

- **Most Saturdays: clean-up only.** Take at most ten open rows from `docs/audit-findings.md`: first those that show a wrong number on a page or in a message,
  then those whose `Recheck:` date has arrived. Run them through `audit-loop`, close them, stop. Do not run Lanes 0-7 and do not look for new faults.
  A new fault that shows a wrong number or recommendation, loses data or stops a job is fixed; any other gets one row for the next clean-up.
- **First Saturday of the month, from February 2027: the full check**, all lanes below. A fix that is not urgent waits for a later clean-up (`CLAUDE.md`, standing owner rule 2).
- Deleting stored rows, restarting, releasing the website and changing live scoring each need the owner's yes, in both runs.

Nothing here is a new monitoring engine. The configured `jobWatchdog`, the current checks in
`dataQualityChecks.ts`, and the `.claude/commands/*.md` review files already cover most
of this. (Those commands are user-invoked as `/name` and hidden from the model's skill list via
`disable-model-invocation`; to run one yourself, Read its file and follow it.) This skill exists for the gaps those cannot see:

- **They answer "is it fresh", never "is it correct".** `recurring-bugs.md`'s dominant class is
  a pipeline reporting health while producing nothing — skip stamped as success, a job SIGKILLed
  before its last step, a fresh table whose feature column is 100% NULL, a monitor that has fired
  on 16/16 runs.
- **`data_quality_results` is PK'd on `check_id`** — one row per check, overwritten every run, so
  a check that has always passed and one that started passing an hour ago look identical there.
  `data_quality_history` (added 2026-08-15) is the append-only counterpart — query that for
  verdict-over-time. It starts on 2026-08-15, so anything older than that is only comparable via
  this skill's own ledger.
- **Build, component tests and screenshots cover different things.** Inventory the current
  route trees and their tests rather than assuming that a shell name or a passing build
  proves every live surface is covered. Lane 5 checks what users can actually reach.
- **Deep audits need a recorded rotation.** The rotation below makes missed coverage visible.

Read `.claude/rules/recurring-bugs.md` before starting. Run lanes in order; a red lane does not
stop the others. **Do not fix as you go.** Collect findings through Lane 6, then run the whole set
through the `audit-loop` skill in Lane 8 — that skill owns triage, fixing, live verification and
immunization. An audit that turns into an ad-hoc refactor mid-sweep stops being comparable to last
week's, and skips the triage gate that keeps unmeasured scoring changes from landing.

---

## Lane 0 — What changed, and is it actually deployed

Start by reconciling the open rows in `docs/audit-findings.md` from previous runs. **Re-check
those before hunting new ones** — closing a known issue beats discovering a new one, and an open
row that survives three runs is itself a finding.

```bash
git log --oneline --since="7 days ago" | cat
git status --short
pm2 jlist | node -e "let s='';process.stdin.on('data',d=>s+=d).on('end',()=>{for(const p of JSON.parse(s))console.log(p.name,p.pm2_env.status,'restarts='+p.pm2_env.restart_time,'up_since='+new Date(p.pm2_env.pm_uptime).toISOString())})"
```

`pm_uptime` **older than the newest commit touching `.ts` / `.py` for that service is a finding**,
not a curiosity — committed ≠ deployed, and `.ts` is not hot-reloaded. `restart_time` climbing
between weekends means a crash loop nothing alerted on.
Conversely, a newer uptime does not identify the served build. Verify the deployed revision
and actual changed output before describing a repair as live.

## Lane 1 — Repo & build

```bash
npx tsc --noEmit
npx vitest run
backend-python/venv/Scripts/python.exe -m pytest src/server/__tests__/ src/server/tests/ tests/chatbot/ -q
backend-python/venv/Scripts/python.exe scripts/check_recurring_bugs.py
npm run findings:check      # ledger: closed FIX rows cite a real test, open rows state a reason, tables parse
npm run schema:drift
npm run build
```

Before database-backed pytest, explicitly set `PGTEST_DB` to a dedicated empty test database and
run `node scripts/test_database_preflight.mjs`. Inspect any refusal; never clear a database or use
`POSTGRES_URL` as the test target. Include `tests/chatbot/` in the pytest gate.

`check_recurring_bugs.py` normally runs on changed files in CI — run it over the whole tree here;
that is the only pass that sees a class hiding in a file nobody touched this week. Use
`backend-python/venv`, never bare `python` (different sklearn).

When changed fields cross producer-to-reader enum/filter boundaries, or a populated stage
returns an unexpectedly empty API result, load the sibling `../audit-loop/SKILL.md`'s
**Contract checks — producer to public reader** section and run its supplementary checks.
That sibling path is relative to this skill directory, including during a staged preview.
The lane's normal green commands do not imply those checks ran; record their reader coverage
or explicit skip separately.

## Lane 2 — Services

Derive the full required service inventory from the current operating manual and
`ecosystem.config.cjs`; distinguish long-lived services from scheduled one-shots. The probes
below cover the historical app-facing subset, not proof that the full inventory is healthy.
`pm2 jlist` says "online"; that is not the same as answering.

```bash
curl -s -o /dev/null -w "3000 %{http_code}\n" --max-time 5 http://127.0.0.1:3000/
for p in 8000 8001 8002 8005; do curl -s -o /dev/null -w "$p %{http_code}\n" --max-time 5 http://127.0.0.1:$p/docs; done
npm run smoke:ci   # boots the real tRPC router against Postgres — catches router-vs-schema drift
```

**Probe the Python services at `/docs`, not `/`.** All four are FastAPI with no root route, so
`/` returns 404 on a perfectly healthy service — a `/`-based probe reports false DOWNs every
single run, which is how a health check stops being read.

## Lane 3 — Jobs & data quality

```bash
npm run dq:check
backend-python/venv/Scripts/python.exe scripts/integrity_sweep.py
```

`integrity_sweep.py` is the data-layer half and answers what `dq:check` cannot: columns that are
100% NULL on the latest date in an otherwise-fresh table, columns frozen at one value for every
row, and tables stalled against *their own* cadence rather than a hardcoded bar. Run both — a
fresh table is not a delivered feature.

Then the two things neither can report (see Lane 4 for how to run SQL here — `psql` is not on
PATH):

```sql
-- (a) Jobs that never succeed, and jobs that have never failed (a check that cannot fail is not a check)
SELECT job_name, last_status, run_count, fail_count,
       round(100.0*fail_count/NULLIF(run_count,0),1) AS fail_pct,
       to_timestamp(last_success_at/1000) AS last_success, left(coalesce(last_error,''),120) AS err
FROM job_heartbeat
WHERE run_count > 5 AND (fail_count = run_count OR fail_count = 0)
ORDER BY fail_pct DESC NULLS LAST;

-- (b) Everything currently not-pass, with how stale the verdict itself is
SELECT status, critical, check_id, left(detail,140) AS detail,
       to_timestamp(checked_at/1000) AS checked_at
FROM data_quality_results
WHERE status <> 'pass' ORDER BY critical DESC, status;
```

A `checked_at` more than a day old on any row means the watchdog itself stopped running — that
finding outranks every individual check below it.

**For any failing/stale fetcher or data quality failure**: follow `data-sources.md` to search existing data, code and registries, and verify alternates before concluding the vendor is dead.

Then grep the logs for the silent-truncation class (`recurring-bugs.md`: a step at the end of a
script that gets killed at its budget has *never executed*):

```bash
pm2 logs --nostream --lines 3000 2>/dev/null | grep -iE "killed by timeout|Timed out after|SIGKILL|heap out of memory" | sort | uniq -c | sort -rn | head
```

**Before treating a burst of failures as separate job defects, bucket their timestamps by minute.**
If several unrelated jobs fail in the same minute — timeouts with empty stderr and a duration equal
to the full budget, DNS `ENOTFOUND` on several hosts, a missed scheduled snapshot — check the
Windows System log for that window first (Kernel-Power 506/507 Modern Standby enter/exit, plus 42,
107 and 1074, via `Get-WinEvent`). A host that slept through the window explains the whole burst,
and the timeouts fire on resume; record it as one host-power finding, not one finding per job. See
`.claude/commands/production-debug.md` §3.

## Lane 4 — Database

**`psql` is not on PATH on this machine.** Run SQL through the production venv with psycopg2 and
`POSTGRES_URL` from `.env` — and set a statement timeout first, or a slow catalogue query will
hang the whole audit (verified 2026-08-15: two of the queries below did exactly that):

```python
# backend-python/venv/Scripts/python.exe
import os, psycopg2
from dotenv import load_dotenv; load_dotenv(r"d:\Github\bharat-stock-intelligence\.env")
cur = psycopg2.connect(os.environ["POSTGRES_URL"]).cursor()
cur.execute("SET statement_timeout = '25s'")
```

A `tsx` script is the other option. It still wants `import 'dotenv/config'` (for `POSTGRES_URL`
and provider credentials), but the old "without it you silently read dev SQLite" failure is gone
as of 2026-08-15 — `dbAsync` has no SQLite arm and `usePostgres()` reads no env var. A misconfigured
script now fails to connect loudly instead of answering wrongly. Don't check `USE_POSTGRES` to
confirm the dialect; it is `undefined` on a correct script.

Run in this order — cheap and actionable first:

```sql
-- 1. Connections and anything wedged. Fast, and the most actionable row in this lane.
SELECT state, count(*) FROM pg_stat_activity GROUP BY 1;
SELECT pid, state, now()-xact_start AS xact_age, left(query,100)
FROM pg_stat_activity WHERE state <> 'idle' AND now()-xact_start > interval '5 min';

-- 2. Bloat / autovacuum keeping up (migration 1787030000000 tuned thresholds for large tables)
SELECT relname, n_live_tup, n_dead_tup,
       round(100.0*n_dead_tup/NULLIF(n_live_tup+n_dead_tup,0),1) AS dead_pct,
       last_autovacuum, last_autoanalyze
FROM pg_stat_user_tables
WHERE n_dead_tup > 100000 ORDER BY dead_pct DESC LIMIT 20;

-- 3. Hypertable compression still applying (a predicate-wide UPDATE can silently destroy it)
SELECT hypertable_name, count(*) FILTER (WHERE is_compressed) AS compressed, count(*) AS chunks
FROM timescaledb_information.chunks GROUP BY 1 ORDER BY 3 DESC;

-- 4. EXPENSIVE — run last, expect timeouts under load. Size growth vs last weekend's ledger:
SELECT c.relname, pg_size_pretty(pg_total_relation_size(c.oid)) AS total
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind = 'r'
ORDER BY pg_total_relation_size(c.oid) DESC LIMIT 20;

-- 5. EXPENSIVE — indexes nobody reads (write cost, no read benefit)
SELECT relname, indexrelname, idx_scan, pg_size_pretty(pg_relation_size(indexrelid)) AS sz
FROM pg_stat_user_indexes WHERE idx_scan = 0 AND pg_relation_size(indexrelid) > 50*1024*1024
ORDER BY pg_relation_size(indexrelid) DESC;
```

Reading the results:

- **A multi-hour `active` query is the finding**, not the backdrop. Queries running 70+ minutes
  hold snapshots that block autovacuum on every table they touched, which then shows up as bloat
  in query 2 — treat query 1 as the cause and query 2 as the symptom, in that order.
- **If queries 4 and 5 time out, that is itself a datapoint** about contention, not a reason to
  skip the lane. Record it and move on; retry them when the tape is quiet.
- Compare sizes against last weekend's ledger entry, never against a gut feel.

## Lane 5 — Frontend

Use the `run-bharat-stock-intelligence` skill, starting with its route-target pre-flight.
Read `src/main.tsx`, follow the applications and nested route trees it actually imports,
and record how each planned browser target is reached. Existing examples are the `/*` v1 shell,
`/tala/*` and `/concept`; they are examples to re-check, not a permanent coverage allowlist.
Inspect the imported `src/v1/V1Routes.tsx` and `src/tala/TalaRoutes.tsx` where still applicable,
including newly nested surfaces. Do not use retired generation names or component directories
as proof that a route is live. Check the deployed build separately from working-tree imports.

Screenshot the actual default landing surface, then a representative page in every mounted
application tree. Audit simulated concept pages separately and label their values as simulated;
do not present them as live-data verification. A route with no import chain is not an audit target.

- Browser console clean of errors on load?
- Does the home surface show real numbers, or the "looks healthy, is actually broken" shape —
  zeros, `--`, yesterday's date rendered as if live? (`data-honesty-review` covers this properly
  when it comes up in rotation.)

## Lane 6 — Deep audit rotation

Roughly three per weekend, so every group lands once in 6 weeks. Pick the group by ISO week (`date +%V`) mod 6:

| week % 6 | Group | Commands |
|---|---|---|
| 0 | Data layer | `/data-coverage-audit` · `/fetcher-accuracy-review` · `/cross-writer-collision-audit` |
| 1 | Backend | `/job-runtime-audit` · `/trpc-surface-review` · `/migration-safety-review` |
| 2 | ML & measurement | `/signal-accuracy-review` · `/measurement-integrity-review` · `/ml-promotion-gate-review` |
| 3 | Frontend & canonical | `/canonical-read-audit` · `/data-honesty-review` — `/shell-parity-audit` retired; use Lane 5's current route inventory, not historical shell counts |
| 4 | Silent-green | `/temporal-correctness-audit` · `/test-integrity-audit` · `/threshold-calibration-audit` |
| 5 | Platform | `/performance-audit` · `/security-audit` · `/deploy-reliability-review` |

Group 4 covers the three clusters with the highest recorded recurrence counts: date anchors and trading-day arithmetic (~35 instances), suites that are
green while protecting nothing, and monitors whose verdict never varies.

Record which group ran, so a skipped weekend is visible as a gap rather than silently rotating on.
If a lane above went red in a way another available audit command is built for, run that one too
regardless of rotation — the schedule is the floor, not the ceiling.

When the changes under review affect a learner or its feature history, load
the sibling `../audit-loop/SKILL.md`'s **Learner replay — conditional evidence gate** section
before accepting quantitative claims. Carry its paired replay, independent-date counts,
actual-ranking diagnostics and cost-aware verdict into the handoff. Missing evidence stays
explicitly missing; a green pipeline is not a profitable-prediction claim.

## Lane 7 — Report and ledger

Everything lands in **one file — `docs/audit-findings.md`** (create it if absent): the findings
table at the top, carried across runs with stable IDs, and a per-run lane table appended under
"Run log". One file, so a finding and the run that produced it can't drift apart.

Keep the lane table's shape identical every week or the trend is unreadable — lanes 0-7, a
✅/⚠️/❌ verdict each, and **`skipped` written as `skipped`**. A lane that didn't run is never
reported as green; the 2026-08-15 baseline run skipped lanes 5 and 6 and says so.

Close each entry with **New this week / Unchanged from last week / Fixed and live-verified**. A
finding unchanged across 3 runs is its own finding — escalate it rather than letting it roll.

**Before forwarding any check's pass/fail verdict into the report or the handoff, check the grader
that produced it**: every label value reaches a branch, its buckets sum to the population, and its
verdict actually varies. Use `audit-loop`'s "The instruments themselves" step (§0); don't restate it
here. A grader defect is worse than the same defect in what it grades, because every freshness and
liveness check stays green.

State plainly what is red, what got worse *since last weekend* (the part no other tool in this
repo can tell you), and what you deliberately did not fix. Only claim a lane passed if its command
actually ran — a skipped lane is reported as skipped, never as green.

### Scorecard for Claude's own work

`npm run scorecard:claude -- --save` prints and stores four numbers in `docs/claude-scorecard.json`. The first three
measure process. The fourth is the only one that tests whether a "closed" fix is fixed, so do it every week:

1. In a session (or subagent) that did not write the fixes, run `npm run scorecard:claude -- --sample`. It prints the
   problem only. Do not open the row's Status or Immunized cell until you have a verdict; they hold the claim under test.
2. For each row, work out what would show the problem still exists, then run that against current code and, for a data
   problem, production rows. A passing test that already existed is not enough on its own.
3. `npm run scorecard:claude -- --record <id> holds|broken|unclear "<what you ran and what it showed>"`. Use `unclear`
   when it could not be checked. Never swap a row for an easier one; the sample is fixed for the week.
4. Re-open every `broken` row in the ledger, then run `--save` again.

Report `holds` out of `holds + broken` with the count. Ten rows is a small sample: 9 of 10 is consistent with a true rate
anywhere from about 55% to 100%, so read the trend over several weeks.

## Lane 8 — Remediate

Hand every finding from Lanes 0-7 to the **`audit-loop`** skill. It owns the rest: triage into
FIX / EVIDENCE / INVESTIGATE / ACCEPT, fix the safe ones root-cause-first, negative-control each
test, verify against live production via `deploy-and-verify`, immunize with a static check in
`./scripts/check_recurring_bugs.py` where possible, and carry every unclosed finding forward in
`docs/audit-findings.md` with a stable ID.

**Report-only is not an outcome of this skill (user, 2026-09-30).** Lanes 0-7 say "do not fix as
you go" only so the sweep stays comparable — Lane 8 is not optional and the run is not finished
until every urgent FIX-lane finding (wrong number or recommendation, lost data, stopped job) is fixed
and every other one has a row dated for a clean-up (owner, 2027-01-01). Each fix has a regression test that failed before the fix, and
`npm run findings:check` exits 0 for this run's rows. For a dead/NULL/frozen column or an
"unavailable" field, run `data-sources.md` RULE ZERO (other sources for the SAME field) before
recording it as by-design.

Do not shortcut it here. The triage gate is what keeps an unmeasured scoring change from riding
in on a green test suite — the single most repeated failure in this repo's history.

---

## Scheduling it

Two options, both external to this skill:

- `/schedule` — a cloud cron agent running `/weekend-audit`, e.g. Saturdays 09:00 IST; the run type follows "Which run is this".
- `/loop` — for a one-off supervised run in the current session.

Do not add a BullMQ job for this. It needs a model in the loop to read the results and drive
Lane 8; a cron that writes an unread report is exactly the failure mode this skill exists to
detect.
