---
paths:
  - "**/*.test.{ts,tsx,mjs}"
  - "**/tests/**"
  - "**/__tests__/**"
  - "**/conftest.py"
  - "src/server/pg_test_support.py"
  - "vite.config.ts"
  - "vitest.*.ts"
  - ".claude/hooks/**"
  - ".github/**"
  - "package.json"
  - "{,backend-python/}requirements*.txt"
  - "ecosystem.config.cjs"
  - "scripts/*.ps1"
  - "scripts/sql.py"
  - "src/server/pyboot/**"
  - "src/server/pythonRunner.ts"
  - ".gitattributes"
---
# Testing, environment & deploy bug classes

This is the checklist: one line per bug class, each of which has recurred here. The incident behind a line (evidence, exact fix, traps)
is in `docs/rules-history/bugs-testing-env.md`: grep that file for the first words of the line, or its section heading; never load it whole. **🤖** = enforced by `scripts/check_recurring_bugs.py`.

## Investigating production without breaking it

- **A client-side timeout does NOT cancel the server-side query — it orphans it**
- **Matching a `pg_stat_activity` row to a suspected-orphan bug BY QUERY TEXT ALONE, without checking its `query_start` against wall-clock time, can kill the wrong connection — including the very job you're trying to unblock.** Tell: `idle in transaction` alone is not evidence of an orphan — a live batch job legitimately sits `idle in transaction` between statements while accumulating a batch before its next `commit()`.
- **A migration's own "files remaining" progress counter cannot count the files it never reaches**
- **A test that WRITES through one engine (a raw driver) and READS through another (an app-level facade) asserts nothing**
- **Moving a test substrate onto the real dialect is not fixture churn — budget for real production bugs it will surface**
- **A test parser that reads another file by hardcoded PATH and swallows the read error (`except OSError: continue`) degrades silently** Assert the file exists; don't silently continue on a missing input.
- **A schema DDL file that qualifies some statements to a schema but not others (e.g. indexes but not `CREATE TABLE`) creates tables where you point it and then indexes production's copy**

## Automated bulk-edit passes

- **A Python `open(p,'w')` rewrite of a source file on Windows turns LF into CRLF (2026-10-09).**
- **A script that injects the same lines into hundreds of files will land them in the wrong place in a handful, and the wrong place is not distributed evenly -- it clusters on the files with an unusual header.** Tells, in the order they are cheap to check: (1) `py_compile` every file the pass touched -- not a sampled few, and note that `pytest -q`'s summary line does NOT distinguish "collected and passed" from "aborted during collection", so read for …
- **An import-time dependency added by a bulk pass must be declared where CI installs from, and in this repo that is `backend-python/requirements.txt`, NOT the repo-root `requirements.txt`.**
- **"Onboarded N files" is a count of files EDITED, never of capability delivered -- verify the injected construct is actually reachable before recording it as done.**
- **A test that locates a value in SOURCE TEXT by character distance from a marker breaks when you add a COMMENT — and the failure names the source, not your comment.**
- **`open(p, 'wb').write(fn(read))` truncates the file BEFORE `fn` runs, so an assertion inside `fn` leaves an EMPTY file (2026-10-15).** Rule: compute every new text first, assert, and only then open anything for writing: ; for a file another session may have dirty, copy it aside before the first scripted rewrite.
- **The auto-mode classifier refuses production DB writes even after in-chat approval**

## Environment & deploy

- **Declared ≠ installed.** A dependency in `package.json`/`requirements.txt` but not actually installed silently breaks a live job for days.
- **On Windows `pip` cannot upgrade a package whose `.pyd` a running service holds open (`[WinError 5] Access is denied`), and an interrupted upgrade leaves `~pkg` + `~pkg-x.y.dist-info` that make `pip check` call a working package "not installed".**
- **SQLite-era SQL that Postgres rejects, inside a bare `except`, reads as "no data" for weeks:** Always set a server-side `SET statement_timeout` on probes: a client-side timeout leaves an orphaned scan loading the shared DB.
- **Written ≠ applied.** A migration verified against a throwaway cluster is not applied to production.
- **A saved server file can be live before the restart.** Code loaded with `await import(...)` (most jobs) is read from disk on first use, while modules already in memory stay old: a new export in a shared file then fails the job (AF-20270101-03). Do not leave such an edit in the live folder overnight; restart, or edit in a copy.
- **Committed ≠ deployed.** Server `.ts` is not hot-reloaded; `pm2 restart bharat-server` is required. Check `pm_uptime` against the fix commit's timestamp.
- **pm2 on Windows watches the PID it LAUNCHED, and here that is never the real process — so `max_memory_restart` and `node_args` silently apply to a wrapper.** Tell: `pm2 list` memory in the single-digit MB for a process that imports torch.
- **Registered ≠ running, for a pm2 `cron_restart` job specifically.**
- **A standalone script that imports the DB facade without loading `.env` can silently talk to the wrong backend and print convincing wrong numbers.** Print the resolved connection target and assert a row count against a number you already know from a trusted client before believing an ad hoc script's output.
- **A server that binds its port LAST will restart forever on `EADDRINUSE` without pm2 ever detecting instability**
- **A manual `UPDATE app_settings` is not a fix** — it reverts on any fresh DB and is invisible to every other environment.
- **Deleting a thing does not delete the checks and instructions that point at it — and an orphaned check does not go quiet, it starts emitting false signals in the opposite direction.** Tell for the latter: a freshness check that has NEVER passed is more likely watching an abandoned table than reporting a real outage — grep who actually reads the table before fixing the fetcher.
- **A hook that cannot run exits 0 and prints nothing — indistinguishable from a hook that passed.** Tell: a rule stated in three separate places with zero observed effect; test the hook by replaying its declared command with the payload on stdin and asserting stdout (`npx vitest run …
- **Windows PowerShell 5.1 writes a UTF-8 BOM, and a BOM in a JSON data file breaks every reader that isn't defensively coded -- while the defensive ones make it invisible.** Fix the file, not the readers: -- converting readers to `utf-8-sig` one by one is the per-call-site guard class.
- **CRLF from a Windows checkout breaks every bash script under `.claude/hooks/`.**
- **Another project on this host can kill this project's Python by image name, and the failure reads as a flaky job.** Tell: an ordinary non-zero exit with NO peak-memory report from `pyboot/sitecustomize.py` (a deliberate exit writes one), several unrelated steps failing in the same minute, pm2 services restarting …
- **A step that finishes all its work and then dies in native teardown is a failed job unless the work itself declares completion.** Print an explicit marker as the last line of `__main__` (`[BSI] COMPLETE`) and let the step tolerate a crash only after it (`tolerateCompletedCrash`, `completedBeforeExit`).
- **A command that connects to the database before checking its own inputs passes locally and fails in CI (2026-12-20, AF-20261220-18).**

## Testing

- **A host-memory guard stop names the test it interrupted, not the cause, and a stopping test that changes every run is the tell.** Never lower the stop line to get a pass.
- **A test timeout does not cancel its unfinished async fixture.**
- **A teardown import can load a real dependency that a mock-only suite never used.**
- **A test process using the production logger can pollute the production incident record without touching production data.** Keep console reporting for the test runner, but disable all persistent transports in test processes.
- **A warning printed by a test runner is not a verdict — CI and hooks read the EXIT CODE.**
- **A live test that SKIPS when its source is empty stops testing anything the day that source retires -- and the skip reason ("holiday or blocked") keeps it looking benign forever.** Tell: `SKIPPED` lines whose reason blames a holiday on a weekday -- run with `-rs` and read them, a skip count alone says nothing.
- **A `live_datasource`-gated test is code that DOES NOT RUN by default, so it rots silently**
- **An unqualified `information_schema.columns`/`information_schema.tables` query can silently read a leaked throwaway test schema as a second copy of a real table** Fix: `AND table_schema = current_schema()`, not a hardcoded `'public'` (which breaks inside test fixtures that deliberately scope into their own schema).
- **`pg_memory_conn()` isolates only the connection it returns.** Code under test that opens its own connection still reached production (AF-20261227-03: a new test ran an engine against live `quant_scores` twice).
- **A throwaway-schema fixture that keeps `public` on the `search_path` reaches PRODUCTION for every name the fixture forgot to create — and on a busy table the ACCESS EXCLUSIVE LOCK, not the DDL, is the damage.** When two places describe the same guard incompatibly, believe neither until you run the probe.
- **`CREATE EXTENSION IF NOT EXISTS` is database-global and is not concurrency-safe.** Always unlock in finally; never suppress the creation error.
- **CI and this repo's dev boxes can run DIFFERENT MAJOR pandas versions, and the gap is a behaviour difference, not a warning — it fails only on CI, after you have pushed.** Tell: a test that passes locally and fails on CI with a dtype-, null- or writeability-shaped error.
- **A vitest file's exact-count or exact-order assertion is only as isolated as the schema it reads, and the clock it runs on (2026-12-18, AF-20261218-01/-02/-03).** Tell: a failure that appears or vanishes with the hour a full run started.
- **`monkeypatch.delenv(key, raising=False)` on an ABSENT key records nothing, so a later direct `os.environ[key] = ...` outlives the test (2026-12-11, AF-20261211-09).** Tell: many setup errors naming one wrong port or path across unrelated files, passing in isolation; grep tests for `delenv(` with `raising=False` beside a code path that writes `os.environ` itself.
- **Negative-control every new test** : revert the fix, confirm the test fails, restore.
- **A test that reimplements the logic under test** (hand-copies the resolution logic into the test file instead of importing it) passes against the unfixed source, because the mirror never sees the fix or the bug. Call the real function.
- **A test that derives its expectation from the constant it is testing**
- **A test that relies on a library's inferred default to manufacture its own precondition**
- **Env vars a shared facade reads are shared state across a test worker process** Guard any real-credential-loading import inside the same conditional that gates the suite, never as a static top-level import.
- **A config env var a library snapshots at IMPORT time is a no-op if set after the import, and the obvious test for it passes against the broken ordering**
- **A guard test built on a hand-enumerated allowlist only guards what someone remembered to list.** Derive the list from the source tree (scan for the pattern and assert the scan equals the allowlist) so a new instance fails the test instead of silently slipping through.
- **A tokenizer/AST-based check whose logic silently depends on which Python version parses it**
- **A daily job's output read before its upstream landed looks exactly like broken wiring.**
- **A legacy display-format TEXT date column twinned with a parsed ISO column poisons every ad-hoc max(date)/min(date).** When a table carries both, normalize the display column to ISO at the writer AND backfill the rows; update any test that pins the display format - the pin is the bug.
- **A fix to a module that a long-running Python SERVICE imports at startup is not live until that service restarts — and the service keeps writing the pre-fix defect.** Tell: a defect that "recurs" right after a repair with an identical `computed_at` to the microsecond across thousands of rows (one bulk statement), and a service whose pm2 `created at` predates the fix …
- **Heavy ad-hoc analysis and DB-backed test suites do not run during the market or the evening chain (decided 2026-11-13, AF-20261026-48).** Run suites in the late-morning or 16:30-21:30 gaps, and read a failed night's chain against what else was running before blaming the code.
