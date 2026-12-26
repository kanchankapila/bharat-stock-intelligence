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

Split out of `recurring-bugs.md` (the index) on 2026-09-26 so each area loads only when you touch matching files. Same rules as the index: every class here has recurred; **🤖** = enforced by `scripts/check_recurring_bugs.py`; forensic detail in `docs/recurring-bugs-history.md`.

## Investigating production without breaking it

- **A client-side timeout does NOT cancel the server-side query — it orphans it**, and on a big table that orphan can hold a lock that blocks the whole platform for hours, which then gets misdiagnosed as a storage-engine cost problem. Diagnose lock contention (`pg_stat_activity`, `wait_event_type = 'Lock'`) before theorizing about decompression/storage cost — a query "hanging" on one specific table while others respond normally is lock contention until proven otherwise. Prevent it with a server-side `SET LOCAL statement_timeout`, not a client-side `timeout` wrapper.

- **Matching a `pg_stat_activity` row to a suspected-orphan bug BY QUERY TEXT ALONE, without checking its `query_start` against wall-clock time, can kill the wrong connection — including the very job you're trying to unblock.** 2026-08-30: a genuinely orphaned `idle in transaction` connection from an earlier killed script (matching the exact bug class above) was found and `pg_terminate_backend()`'d — but a SECOND `pg_stat_activity` snapshot, taken right after relaunching the real job, showed another `idle in transaction` row with the same `INSERT INTO feature_store...` query text and a `duration` that read as suspiciously small (single-digit/negative milliseconds from a JS `now() - query_start` computation). That row was pattern-matched to "another instance of the same orphan bug" and killed too — except a near-zero duration is the opposite signal: it meant the transaction had JUST started, i.e. it was the newly-launched legitimate job's own connection caught mid-batch between commits, not a stale orphan. Killing it crashed the job (`sqlalchemy.exc.PendingRollbackError: Can't reconnect until invalid transaction is rolled back`). No data was lost (the writes were `ON CONFLICT DO UPDATE`, so already-committed rows survived), but the job had to be restarted from scratch. **Tell:** `idle in transaction` alone is not evidence of an orphan — a live batch job legitimately sits `idle in transaction` between statements while accumulating a batch before its next `commit()`. Before terminating any backend PID, cross-check `query_start` against `now()` on the SAME query (not two separate snapshots minutes apart) and prefer `pg_blocking_pids(pid)` / a `wait_event_type = 'Lock'` read on some OTHER session to confirm something is actually blocked ON this connection, not just that this connection's query text looks familiar.
- **A migration's own "files remaining" progress counter cannot count the files it never reaches** — derive coverage counts from the source tree (`grep -rl`), never from the instrument measuring its own coverage.
- **A test that WRITES through one engine (a raw driver) and READS through another (an app-level facade) asserts nothing**, and stays green as long as both happen to land on the same backend. Pick one; if the code under test uses the facade, the fixture must too.
- **Moving a test substrate onto the real dialect is not fixture churn — budget for real production bugs it will surface**, because the old substrate structurally could not fail on them (wrong column names, wrong PK assumptions, methods the driver doesn't support all passed silently under a more forgiving engine).
- **A test parser that reads another file by hardcoded PATH and swallows the read error (`except OSError: continue`) degrades silently**, and the failure surfaces somewhere unrelated with a message that reads like a different bug entirely. Assert the file exists; don't silently continue on a missing input.
- **A schema DDL file that qualifies some statements to a schema but not others (e.g. indexes but not `CREATE TABLE`) creates tables where you point it and then indexes production's copy** when applied anywhere but the default schema. Schema-qualify everything or assert nothing outside the target schema was touched.

## Automated bulk-edit passes
- **A Python `open(p,'w')` rewrite of a source file on Windows turns LF into CRLF (2026-10-09).** Source-scanning tests that anchor on `'\n'`
  (e.g. `queuesSkipNotStampedAsSuccess.test.ts` searching `'/**\n * Overall execution budget'`) then fail locally while CI, which checks out LF, stays green.
  Edit with the Edit tool, or read/write in binary mode (`open(p,'rb')`/`'wb'`), and rerun the full vitest after any scripted rewrite.

- **A script that injects the same lines into hundreds of files will land them in the wrong
  place in a handful, and the wrong place is not distributed evenly -- it clusters on the files
  with an unusual header.** A 2026-08-28 pass inserted `import polars as pl` at absolute line 1
  of ~200 `src/server/*.py`. In 17 files that put it ABOVE the shebang (making `#!` inert), and
  in `event_triggers.py` it pushed `from __future__ import annotations` out of first-statement
  position -- a hard `SyntaxError` that failed pytest at COLLECTION, so **the entire suite ran
  zero tests while the session-log recorded it as "running green."** In one more
  (`investsights_fundamentals_fetcher.py`) the injected class block landed INSIDE the module
  docstring, where it is inert text that no import error ever reports.
  **Tells, in the order they are cheap to check:** (1) `py_compile` every file the pass touched
  -- not a sampled few, and note that `pytest -q`'s summary line does NOT distinguish "collected
  and passed" from "aborted during collection", so read for `Interrupted:`/`ERROR collecting`
  specifically; (2) `head -1` every touched file and confirm nothing precedes a `#!`;
  (3) AST-walk for the injected symbol rather than grepping for it -- a grep matches the copy
  sitting dead inside a docstring, an `ast.ImportFrom` walk does not.
- **An import-time dependency added by a bulk pass must be declared where CI installs from, and
  in this repo that is `backend-python/requirements.txt`, NOT the repo-root `requirements.txt`.**
  The same pass made `polars`/`tenacity` import-time deps of ~200 modules and declared them only
  at the root, so every one of them would `ModuleNotFoundError` on a clean checkout while passing
  locally purely because the dev venv already had both. Sibling of "Declared != installed" below,
  inverted: installed where you are testing, undeclared where it runs.
- **"Onboarded N files" is a count of files EDITED, never of capability delivered -- verify the
  injected construct is actually reachable before recording it as done.** The same pass added a
  `BaseFetcher` subclass to 74 fetchers and a `WorkflowDAG` import to 37 engines; measured
  afterwards, **zero of the 74 classes were instantiated, `@governed_fetcher` decorated zero
  functions, zero DAGs were built, and the injected `to_polars_df` helper had zero call sites
  across all 199 copies.** Nothing behaved differently than before the pass. The check is one
  grep per construct (instantiation, decorator application, call site) -- and it is the
  difference between scaffolding and a feature. Same family as ml-model-bugs.md's
  "evidence-shaped output" class, in bulk-refactor form.

- **A test that locates a value in SOURCE TEXT by character distance from a marker breaks when
  you add a COMMENT — and the failure names the source, not your comment.**
  `jobRegistryGraceMinutesConsistency.test.ts` finds each job's `lockDuration` by scanning
  forward from the first occurrence of its jobName marker, capped at `MAX_LOOKAHEAD = 4000`
  chars. Adding a 3-line explanatory comment INSIDE `addJobWithCatchup(regimeQueue, ...)`'s opts
  object pushed `'regime-intraday'` -> `lockDuration` from 3933 to 4189 and failed two cases with
  "no lockDuration found near marker ... source shape may have changed" (CI 2026-08-31). Nothing
  about the behaviour changed; only the whitespace between two tokens did.
  **Second instance in this file** — `queues.ts` already carries an inline warning about the
  same hazard for the `'ml-daily-ops'` marker, which is what makes this a class and not an
  accident. It was documented, read, and walked into anyway.
  **Two traps when fixing it, both hit here on the first attempt (which made it WORSE, 4646):**
  (1) moving the comment ABOVE the call is the right fix — text before the marker costs zero
  distance — but (2) if your new comment QUOTES the marker string, the comment becomes the
  FIRST occurrence and moves the search origin earlier, which is worse than where you started.
  The test's own docstring warns about a stray reference to the same string; that warning applies
  to comments you add while fixing it. Refer to the marker descriptively, and assert the literal
  still appears exactly the expected number of times.
  **Margins here are thin by nature** (~100 chars after the fix; only 67 on main beforehand), so
  measure rather than eyeball: compute `src.indexOf(marker)` and the nearest `lockDuration` match
  offset directly, and compare against the pre-change baseline from `git show <ref>:<file>` — not
  merely against the cap, or you will land back at the edge without noticing.
  **How it reached CI:** the comment edits were followed by `tsc --noEmit` only. CLAUDE.md
  requires vitest for ANY `.ts` change, and the green vitest run being relied on predated the
  edits. A typecheck cannot see a source-text-parsing test. **Re-run the suite after the LAST
  edit, not after the last edit you considered risky** — this one looked like a pure comment.
- **`open(p, 'wb').write(fn(read))` truncates the file BEFORE `fn` runs, so an assertion inside `fn`
  leaves an EMPTY file (2026-10-15).** A scripted insert into `src/server/dataQualityChecks.ts`
  asserted its anchor inside the transform; the anchor was absent from the working copy, the assertion
  fired after `open(..., 'wb')` had already emptied the shared file, and another session's uncommitted
  hunks were gone (rebuilt from scratchpad snapshots; one hunk was re-derived from its test).
  **Rule: compute every new text first, assert, and only then open anything for writing**; for a file
  another session may have dirty, copy it aside before the first scripted rewrite. The compute-first
  shape also makes a two-target edit (working copy + `HEAD` blob) all-or-nothing, which is what the
  "blob trick" for committing only your own hunk needs.
- **The auto-mode classifier refuses production DB writes even after in-chat approval** (2026-10-15:
  `ohlcv_adjust.py --persist`, `repair_unadjusted_splits.py --apply`, `flag_ghost_bars.py --apply`).
  Do not retry in a loop or route around it; hand the user the exact commands to run with `!`, verify
  afterwards with a read-only query, then close the ledger row. A refusal can also be a CONDITION ("restart
  if no critical job is running"): check `job_heartbeat` and the python process list, then proceed.

## Environment & deploy

- **Declared ≠ installed.** A dependency in `package.json`/`requirements.txt` but not actually installed silently breaks a live job for days.
- **On Windows `pip` cannot upgrade a package whose `.pyd` a running service holds open (`[WinError 5] Access is denied`), and an interrupted upgrade leaves `~pkg` + `~pkg-x.y.dist-info` that make `pip check` call a working package "not installed".** Found 2026-09-25 (AF-20260925-01): `websockets` 16.0 files present, metadata half-removed, held by a uvicorn service. pip rolls back cleanly (verify with `pip freeze` diff), so a failed attempt is safe but useless — aligning the venv needs the four venv services (`ml-api`, `chatbot`, `alphaquant-api`, `engine-worker`) stopped first. Also: the manifest can be the one that is wrong — `curl_cffi` was pinned OLDER (0.15.0) than what production runs (0.16.2); check installed-vs-pinned direction before "aligning", and never downgrade a TLS-fingerprint library on a hunch.
- **SQLite-era SQL that Postgres rejects, inside a bare `except`, reads as "no data" for weeks:** a SELECT alias used in `HAVING`/`WHERE` (`HAVING total_news >= 3`), a non-aggregated column beside `GROUP BY`, `ROUND(double, int)`, and column names that only existed on the old schema (`auc`/`accuracy`/`created_at` vs `cv_roc_auc`/`cv_accuracy`/`trained_at`). Three chatbot tools were dead this way (AF-20260925-05) with a green suite. Immunise with a connection proxy that records failed statements, call EVERY function and EVERY branch on the real production schema (`pg_db_conn`), assert zero failures, and negative-control against `HEAD`. **Hypertable "latest row per symbol" (`MAX(ts) GROUP BY symbol`) must be time-bounded on BOTH the subquery and the outer scan** — bounding only the subquery still walked every chunk (>60s); bounded on both it is 0.3-0.7s. Always set a server-side `SET statement_timeout` on probes: a client-side timeout leaves an orphaned scan loading the shared DB.
- **Written ≠ applied.** A migration verified against a throwaway cluster is not applied to production. Confirm `npm run migrate:up` ran against the real `POSTGRES_URL`.
- **Committed ≠ deployed.** Server `.ts` is not hot-reloaded; `pm2 restart bharat-server` is required. Browser files are the reverse: Vite serves them live on save. Check `pm_uptime` against the fix commit's timestamp.
- **pm2 on Windows watches the PID it LAUNCHED, and here that is never the real process — so
  `max_memory_restart` and `node_args` silently apply to a wrapper.** `venv\Scripts\python.exe` is
  a redirector that spawns the real interpreter; `tsx`'s CLI spawns a child node. Measured
  2026-09-11: pm2 reported 1MB per Python service while the real interpreters held 2.0-2.6GB
  private, and 18MB for bharat-server whose real node held 0.7GB without the
  `--max-old-space-size` flag (the default V8 limit, 4,288MB here, is the cap that actually
  applies). And `runPython` children are invisible to pm2 entirely — which is how dl_trainer
  reached 38-52.7GB commit and killed the WSL2 VM three times. **Tell:** `pm2 list` memory in the
  single-digit MB for a process that imports torch. **The ceiling that works is kernel-enforced on
  the real process:** `src/server/pyboot/sitecustomize.py` (Windows Job Object, whole process
  tree) — on every runPython child via `pythonRunner.ts` (`PY_CHILD_MEM_LIMIT_MB`, default
  20480, observe-first until measured peaks justify tightening) and on the four Python services
  via `ecosystem.config.cjs`'s `pyService` env. Every
  runPython run now logs `peakMemMb`; set ceilings from those, not from estimates.
  **The same wrapper makes `online` meaningless as a liveness signal (2026-12-16, AF-20261217-01).** With
  `node_modules/tsx/dist/cli.mjs` gone (95 packages had lost `package.json`), `ProcessContainerFork` failed its
  ESM import, `logs/pm2-err` printed `ERR_MODULE_NOT_FOUND`, and `pm2 list` showed bharat-server and
  engine-worker `online` with 0 restarts for ~10 h. Nothing ran and nothing alerted, because the watchdog
  and the digests live inside the dead server. **Tell:** `online` at ~50-70 MB with no new lines in
  `logs/pm2-out.log`. Check `curl 127.0.0.1:3000/api/health` and the err log, never the status column;
  repair with `npm ci` (lockfile-exact). `session-start.sh` now probes both (`session-start-app.test.mjs`).
- **Registered ≠ running, for a pm2 `cron_restart` job specifically.** `pm2 start` launches it immediately once regardless of schedule; if that first launch fails (dependency not up yet), it settles into `stopped`/`pid 0` and waits for its NEXT cron slot with zero retries — up to 7 days of silent dormancy for a weekly job, indistinguishable in `pm2 list` from healthy idling. Check `pm2 describe <name>` / `pm2 logs` for the actual last failure before concluding "no scheduler exists." After fixing the underlying cause, a `cron_restart` job does not self-heal — `pm2 restart <name>` manually.
- **A standalone script that imports the DB facade without loading `.env` can silently talk to the wrong backend and print convincing wrong numbers.** Print the resolved connection target and assert a row count against a number you already know from a trusted client before believing an ad hoc script's output. (Structurally closed here 2026-08-15 — `usePostgres()`/`use_postgres()` now default to Postgres unconditionally with no env-var override for any real process, so this specific failure mode is history; the general lesson — verify the connection before trusting the result — still applies to any future default-selection logic.)
- **A server that binds its port LAST will restart forever on `EADDRINUSE` without pm2 ever detecting instability**, if the crash happens after `min_uptime` has already elapsed (e.g. after initializing other services first). Attach an explicit error handler to the listener so a bind failure surfaces immediately instead of escalating through generic exception handling with the real cause buried in noise.
- **A manual `UPDATE app_settings` is not a fix** — it reverts on any fresh DB and is invisible to every other environment. Seed it in a migration.
- **Deleting a thing does not delete the checks and instructions that point at it — and an orphaned check does not go quiet, it starts emitting false signals in the opposite direction.** Grep the removed identifier across `.md`, `.claude/commands/`, `.claude/skills/`, and validator/bootstrap code whenever you remove an env var, column, file, or fallback — a stale check can crash a correct process, or a freshness check pointed at a superseded table can warn on every run forever while the table nothing reads sits there as the actual bug. **Tell for the latter:** a freshness check that has NEVER passed is more likely watching an abandoned table than reporting a real outage — grep who actually reads the table before fixing the fetcher.

- **A hook that cannot run exits 0 and prints nothing — indistinguishable from a hook that passed.** Measured 2026-09-15: all three `.claude/settings.json` hook commands were dead on this Windows host. `bash` on PATH resolves to WSL's `bash.exe`, which cannot open a Windows path (`/bin/bash: d:\Github\...\session-start.sh: No such file or directory`, exit 127), and where it did start, `session-start.sh`'s own `cd "$CLAUDE_PROJECT_DIR" || exit 0` hit the same mismatch and exited 0 — so the session-start environment/Definition-of-done check and both `graphify` PreToolUse reminders were documented in `CLAUDE.md` and every skill while enforcing nothing. **The two graphify hooks were inline bash one-liners wrapping `python3`**, and WSL bash could not parse their embedded `\"` quoting at all (`syntax error near unexpected token '('`, exit 127). **Tell:** a rule stated in three separate places with zero observed effect; test the hook by replaying its declared command with the payload on stdin and asserting stdout (`npx vitest run .claude/hooks/settings-hooks.replay.test.mjs`). Fix: a hook must be a `node .claude/hooks/*.mjs` module with a vitest suite beside it (the repo's other three already were — the two that broke were the two without tests), and a shell script it calls must be launched by a bash that resolves the repo (Git Bash) with a RELATIVE path from the repo root, never through `$CLAUDE_PROJECT_DIR`, which is a Windows path. A hook must never exit non-zero: bricking a session is worse than the problem it reports.
- **Windows PowerShell 5.1 writes a UTF-8 BOM, and a BOM in a JSON data file breaks every reader
  that isn't defensively coded -- while the defensive ones make it invisible.** 2026-09-18
  (AF-20260918-03): `scripts/stocklist.json`, the provider-mapping master, gained `EF BB BF` in
  commit `d6d39566` (2026-09-12) and kept it for six days. Every production fetcher reads it via
  helpers using `encoding="utf-8-sig"`, so production was fine and nothing alerted; everything
  reading plain `utf-8` broke -- 28 live_datasource tests across 9 vendors errored at SETUP, and the
  mapping-regeneration scripts in `scripts/` would have failed on their next run. Node's
  `JSON.parse` rejects a BOM too; RFC 8259 forbids one.
  **Attribution tell: many unrelated vendors failing in the SAME few files at SETUP is a shared
  fixture, not the vendors.** Group errors by message before reading any of them.
  **Fix the file, not the readers** -- converting readers to `utf-8-sig` one by one is the
  per-call-site guard class. From PowerShell 5.1 write BOM-less with
  `[IO.File]::WriteAllText($p, $text, [Text.UTF8Encoding]::new($false))`; `Set-Content -Encoding
  utf8` and `Out-File -Encoding utf8` both add one. Guarded by
  `src/server/tests/test_json_files_have_no_bom.py` (derived from `git ls-files '*.json'`).
  Same family as the `.graphify_python` BOM noted in memory and the CRLF entry below: Windows
  tooling silently changing bytes that other tools treat as content.

- **CRLF from a Windows checkout breaks every bash script under `.claude/hooks/`.** git's `core.autocrlf=true` rewrote `session-start.sh` to CRLF on checkout, so bash rejected it outright (`$'\r': command not found`, `set: pipefail: invalid option name`) — and the failure re-appears on every fresh clone until the repository pins it. `* text=auto` (if previously set) does not survive: the file must be pinned `*.sh text eol=lf` in `.gitattributes`, and re-normalized in the working copy (`scratch_verify/lf_fix.py`). Native Node accepts CRLF, but **Vite 6 SSR's `/^#!.*\n/` matcher misses CRLF hashbangs** and injects imports/exports BEFORE `#!`, causing `SyntaxError: Invalid or unexpected token` when a test imports an otherwise valid CLI. Found on the isolated fresh Windows checkout during the Vitest 5 migration (2026-10-26); `node --check` alone passed. Pin `*.mjs text eol=lf` too (`scripts/dependencySecurity.test.mjs` guards the policy and imported checker). Source-scanning tests must normalize CRLF before matching literal LF boundaries; preserve the assertions and test negative controls with both endings (`queuesSkipNotStampedAsSuccess.test.ts`).

- **Another project on this host can kill this project's Python by image name, and the failure reads as a flaky job.** 2026-11-15 (AF-20261115-02): `d:\sql`'s Flask app was restarted with `taskkill /f /im python.exe`, which ended three ml-weekly-retrain steps (exit-policy-train, ml-ensemble-train, strategy-optimizer) and restarted all five pm2 Python services. **Tell:** an ordinary non-zero exit with NO peak-memory report from `pyboot/sitecustomize.py` (a deliberate exit writes one), several unrelated steps failing in the same minute, pm2 services restarting together with 0 errors. `pythonRunner.buildFailureReason` now says `KILLED FROM OUTSIDE` for it. The rule for the other project lives in `d:\sql\CLAUDE.md` and `d:\sql\frontend\restart_server.ps1` (stops the process tree that owns the port); a global hook denying `taskkill /im python.exe` is optional and not installed.
- **A step that finishes all its work and then dies in native teardown is a failed job unless the work itself declares completion.** `ml_ensemble.py --train --tune --score` printed its results and crashed on exit. Print an explicit marker as the last line of `__main__` (`[BSI] COMPLETE`) and let the step tolerate a crash only after it (`tolerateCompletedCrash`, `completedBeforeExit`). Do not accept "the exit code looks like a teardown crash" without the marker; that would also pass a crash halfway through.

- **A command that connects to the database before checking its own inputs passes locally and fails in CI (2026-12-20,
  AF-20261220-18).** A developer's `POSTGRES_URL` is production, so a test of the "input missing" path silently connected to it;
  CI has no server on that port. Validate arguments and input files before `connect()`, and prove a no-database test with
  `POSTGRES_URL=postgresql://x:x@127.0.0.1:1/x`.

## Testing

- **A host-memory guard stop names the test it interrupted, not the cause, and a stopping test that changes every run is the tell.** Four sessions read 13-25% stops as a possible suite leak (AF-20261030-12). A per-test trace of the process's private bytes plus host available separates them in one run: pytest was flat while `vmmemWSL` grew, and the stops landed on the clock (16:30:01, ~16:46, 17:00:31), the slots of a ~2.5 GB job scheduled every 15 minutes. **Check three things before suspecting tests: the wall-clock time of the stop against `peakMemMb` in the app log, the WSL VM's file cache (Linux `free -m` shows it; Windows cannot reclaim it while the VM is busy), and whether a jump repeats (run the call six times; a plateau is a one-time library cost).** Never lower the stop line to get a pass. Use `scripts/pytest_memory_guard.py`. A hypothesis you like still needs its disconfirming run: per-test TRUNCATE looked guilty and measured 13 MB.

- **A test timeout does not cancel its unfinished async fixture.** Per-row autocommit seeders
  in accuracy/timeframe coverage tests exceeded their budgets under shared Postgres I/O load;
  the timed-out timeframe seed then continued into later cases after their cleanup, producing
  duplicate keys and wrong-window assertions. Batch the same fixture rows into bounded writes,
  preserve the scenarios/assertions/budgets, and await the actual writer/commit (not an early
  success object). A later isolated pass does not erase the failed full run. AF-20261025-30/32.
  Recurred in `mlRankPct.test.ts` and `mlRouterResolvedPopulation.test.ts` (2026-10-26): per-row fixture commits timed out and spilled
  into the next case. Batch the same values/defaults in an awaited transaction; do not adjust
  ranking assertions or the hook budget. `dependencySecurity.test.mjs` guards the seed shape.

- **A teardown import can load a real dependency that a mock-only suite never used.** The
  global pool hook imported pgClient at afterAll even when every DB call in the file was mocked;
  under load that import exceeded its hook budget. Register cleanup when a real test pool is
  opened instead, keyed across module resets, and consume callbacks without importing the
  driver. Never move the import to setup (it defeats vi.mock hoisting), skip real open pools,
  or swallow cleanup failures. `vitestPoolCleanup.test.ts` uses a throwing unused-module factory;
  `pgClient.test.ts` asserts actual pool registration. The production registration guard is VITEST.
  Expiring the existing closePool budget must also REJECT, not print "NOT a clean shutdown"
  and resolve successfully. Its real-module fake-clock control failed on that false-green path.
  Import-time `pgEnsureColumns()` also started unawaited legacy DDL in mock-only suites. Under
  Vitest the explicit schema bootstrap owns DDL, not facade imports; verify both this boundary
  and unchanged normal startup with `scripts/dbAsyncBootstrap.test.ts`.

- **A test process using the production logger can pollute the production incident record without
  touching production data.** Failure-path tests are supposed to emit errors (memory ceilings,
  timeouts, malformed payloads); if the shared logger installs rotating file, exception or
  rejection transports under `VITEST`, those synthetic errors become indistinguishable from PM2
  failures in the next log sweep. Keep console reporting for the test runner, but disable all
  persistent transports in test processes. Assert the actual transport list, then prove a full
  failure-heavy suite adds no fixture signature to `logs/app-*` / `logs/error-*`. AF-20261021-11.

- **A warning printed by a test runner is not a verdict — CI and hooks read the EXIT CODE.** A suite that skips everything it can't reach (e.g. no DB) and still exits 0 is advisory-only to any automation consuming it; flip the exit code non-zero when a test was skipped for a reason that shouldn't be silently tolerated (e.g. an unreachable required dependency).
- **A live test that SKIPS when its source is empty stops testing anything the day that source
  retires -- and the skip reason ("holiday or blocked") keeps it looking benign forever.**
  2026-09-18 (AF-20260918-05): four tests skipped on every run. The bulk-deals test probed only
  the NSE routes, which had retired, while production had moved to a MoneyControl fallback that
  no test covered; the rollover test built a bare `requests.Session()` that nsearchives refuses,
  while the fetcher (with a Referer) wrote 210 symbols a day. Behind the permanent skip sat a real
  defect (stale DDL, above) and a read-back from the wrong table that had never executed.
  **Two rules fall out.** (1) A live test must call the fetcher's OWN entry point -- its source
  chain, its session factory, its URL builder -- never a copy; every case today was a copy that
  had drifted (`TODAY_PLUS_14`, the NSE-only chain, the bare session). (2) On a trading day an
  empty source is a FAILURE, not a skip; reserve skips for genuinely closed-market conditions.
  **Tell:** `SKIPPED` lines whose reason blames a holiday on a weekday -- run with `-rs` and read
  them, a skip count alone says nothing.
- **A `live_datasource`-gated test is code that DOES NOT RUN by default, so it rots silently** — the gate must stay (a third-party outage must never redden CI), but treat these files as needing a periodic manual full run, and after any bulk change touching test fixtures, explicitly check which of the gated files it did not execute. A stub that dispatches on its input (not a blanket return) fails loudly on an unexpected call instead of confidently answering with someone else's data.
- **An unqualified `information_schema.columns`/`information_schema.tables` query can silently read a leaked throwaway test schema as a second copy of a real table**, producing duplicate column names that break downstream code with an error naming no table or schema. 🤖 Automated — `check_information_schema_missing_table_schema`. Fix: `AND table_schema = current_schema()`, not a hardcoded `'public'` (which breaks inside test fixtures that deliberately scope into their own schema).
- **`pg_memory_conn()` isolates only the connection it returns.** Code under test that opens its own connection still reached
  production (AF-20261227-03: a new test ran an engine against live `quant_scores` twice). `conftest.py` now points the default
  connection at the test database; use the `pg_db_conn` fixture for code that connects by itself.
- **A throwaway-schema fixture that keeps `public` on the `search_path` reaches PRODUCTION for every name the fixture forgot to create — and on a busy table the ACCESS EXCLUSIVE LOCK, not the DDL, is the damage.** Caught live 2026-09-17 (AF-20260917-11): `conftest.py`'s `pg_schema` used `SET search_path TO "<throwaway>", public` under a comment asserting "the throwaway schema is FIRST, so an unqualified name can only ever shadow a production table, never write to one." **"First" only protects a name the schema HAS.** A test whose schema held 2 tables ran `ALTER TABLE technical_signals ADD COLUMN IF NOT EXISTS …` against `public.technical_signals`; the column already existed so the DDL was a no-op, but the queued ACCESS EXCLUSIVE lock — stuck behind the nightly `pg_dump` — blocked **every subsequent reader** of the platform's main feature table for minutes. An `IF NOT EXISTS` that changes nothing still takes the lock. **Two tells, both cheap:** (1) `SHOW search_path` in the fixture — if `public` is on it, the isolation is partial by construction; (2) in `pg_stat_activity`, a DDL statement whose backend has a `t_`/`pytest_` search_path but whose target table is not in that schema. **The meta-lesson is the one this file already states in the comments-vs-guards entry**: the sibling fixture `pg_test_support.pg_memory_conn()` omitted `public` and documented exactly this hazard, and `CLAUDE.md` said `pg_conn` "puts `public` on the search_path, so a table the fixture forgot silently resolves to the real one" — three sources, two of them right, and the wrong one was the one sitting next to the code. When two places describe the same guard incompatibly, believe neither until you run the probe. Immunized by `src/server/tests/test_pg_schema_isolation.py`, whose negative control is that `SELECT 1 FROM technical_signals` **does not raise** against the unfixed fixture.

  **2026-10-26 recurrence:** worker endpoint tests probed `db_compat` reachability at collection
  time instead of requesting a private fixture. They read pre-existing production tables locally
  and skipped in CI; an empty dedicated database exposed two UndefinedTable failures. Bind the
  actual endpoint connector via `pg_db`, assert `current_schema()` is private, and verify seeded
  private rows through the real endpoints (`test_worker_service.py`). Reachable is not isolated.

- **`CREATE EXTENSION IF NOT EXISTS` is database-global and is not concurrency-safe.** Concurrent
  Vitest/Python setup on a new test database raced on `pg_extension_name_index` for
  `pg_stat_statements`, poisoning one session-scoped fixture and producing ninety setup errors
  (2026-10-26). Bootstrap missing extensions in public, outside disposable schemas, under the
  SAME database-scoped session advisory lock in both runners. Always unlock in finally; never
  suppress the creation error. Existing extension homes are preserved, not silently relocated.
  Guarded by `scripts/testPgExtensions.test.ts` and `test_extension_bootstrap_lock.py`, including
  a real blocked initializer and failure-propagation controls. Keep runner databases separate
  during broad parallel gates to avoid fixture I/O contention as well as shared DDL state.

- **CI and this repo's dev boxes can run DIFFERENT MAJOR pandas versions, and the gap is a
  behaviour difference, not a warning — it fails only on CI, after you have pushed.** Measured
  2026-09-28/29 in `bharat_alpha`: CI resolves pandas 3.x (`pyproject` says `pandas>=2.2`), the
  container here had 2.3.3, and the same afternoon produced two separate CI-only failures:
  (1) a NULL in a mixed text column reads back as `nan` on 3 and `None` on 2, so a dict
  comparison in a test passed locally and failed on CI; (2) **`Series.to_numpy()` returns a
  READ-ONLY array on pandas 3**, so `col = s.to_numpy(); col[a:b] = ...` raises
  `ValueError: assignment destination is read-only` there and passes here.
  The second one also sat, unnoticed, in code already on main (`features.event_features`) —
  invisible because no test created the event that reaches its loop, which is the
  "a `live_datasource`-gated test rots silently" class in a different costume: an unexercised
  branch is an untested branch whatever gates it.
  **Two rules.** (1) Never write into the array `to_numpy()` returns — pass `copy=True`, or
  assign through pandas. Guarded by `bharat_alpha/tests/test_no_numpy_view_writes.py`, an AST
  scan derived from the source tree (with its own emptiness self-test, per the entry below).
  (2) For any assertion about a MISSING value, read it through a cursor, not a DataFrame: what
  a null becomes in pandas is version-dependent and is not what you are trying to test.
  **Tell:** a test that passes locally and fails on CI with a dtype-, null- or writeability-shaped
  error. Check `pandas.__version__` on both sides before theorising about anything else.

- **A vitest file's exact-count or exact-order assertion is only as isolated as the schema it reads, and the clock it runs on (2026-12-18, AF-20261218-01/-02/-03).** `globalSetup` creates ONE schema per run and every file in it shares the tables, so `toEqual` on the newest N rows or `toBe(1)` on a count of 'all qualifying rows' fails whenever another file holds a row that qualifies (`signalTrackingLimit` saw `TEST_DEDUP_SYM`/`WIPRO`, `unifiedSignalBroadcast` got 3 for 1). It is intermittent by construction and passes alone, which is how it reads as a flake. Date the fixture where no other file writes (a far-future day when the reader has no upper bound, as the file's other tests already did), insert a rival qualifying row in `beforeEach` so the isolation is proven on every run, and delete both in `afterAll`. The same session found the clock version: a later rule made `requeueOrphanedJob` depend on market hours, and `orphanRequeue.test.ts` (real `Date.now()`, no pin) failed only between 09:00 and 15:30 IST while every midnight full run stayed green. **Tell:** a failure that appears or vanishes with the hour a full run started. A fix that adds time-of-day behaviour must pin the clock in EVERY existing test of the function, not just its own new suite: grep the function's other callers' tests (`vi.setSystemTime`, restored with `vi.useRealTimers()` in `afterEach`). Negative-control by moving the pinned instant into the window or the fixture back to now, not by waiting for the failure.
- **`monkeypatch.delenv(key, raising=False)` on an ABSENT key records nothing, so a later direct `os.environ[key] = ...` outlives the test (2026-12-11, AF-20261211-09).** `load_pgtest_dotenv` wrote `PGTEST_PORT=5432` after such a delenv; every later `_pg_dsn()` read it and 40 `pg_db` setups errored against a host whose Postgres is :5433, while each affected file passed alone. Fix shape: `monkeypatch.setenv(key, "")` then `monkeypatch.delenv(key)`, which records the absent state so teardown restores it. **Tell:** many setup errors naming one wrong port or path across unrelated files, passing in isolation; grep tests for `delenv(` with `raising=False` beside a code path that writes `os.environ` itself. Guard: `test_pg_test_support_dotenv.py::test_zz_no_earlier_test_in_this_file_leaked_pgtest_port`.
- **Negative-control every new test**: revert the fix, confirm the test fails, restore. Suites here have been 100% green while protecting nothing.
- **A test that reimplements the logic under test** (hand-copies the resolution logic into the test file instead of importing it) passes against the unfixed source, because the mirror never sees the fix or the bug. Call the real function.
- **A test that derives its expectation from the constant it is testing** passes vacuously (`all([])` is `True`).
- **A test that relies on a library's inferred default to manufacture its own precondition** silently stops testing anything when the library changes its default. Construct the condition explicitly.
- **Env vars a shared facade reads are shared state across a test worker process** — a static top-level `import`/env-set in one test file can pollute every other test file sharing that worker, even in a suite that's itself skipped. Guard any real-credential-loading import inside the same conditional that gates the suite, never as a static top-level import.
- **A config env var a library snapshots at IMPORT time is a no-op if set after the import, and the obvious test for it passes against the broken ordering** — `os.environ["X"] == "1"` after import passes whether or not the setting took effect if a `setdefault` was used. Assert the library's own resolved constant (in a clean subprocess), not `os.environ`.
- **A guard test built on a hand-enumerated allowlist only guards what someone remembered to list.** Derive the list from the source tree (scan for the pattern and assert the scan equals the allowlist) so a new instance fails the test instead of silently slipping through.
  A source census must also recognize the actual execution vocabulary after refactoring:
  transactional `tx.run`/`tx.exec` drops were invisible to the standalone-DB-call scanner.
  Exercise both spellings and non-execution negatives through the scanner used by the census
  (`testsDoNotDropProductionTables.test.ts`, AF-20261026-06), not a separate test-only regex.
- **A tokenizer/AST-based check whose logic silently depends on which Python version parses it** (e.g. PEP 701 f-string tokenization changed in 3.12) can pass on a dev venv and fail on CI with neither side erroring. Keep a local venv matching CI's actual interpreter version for testing changes to any such check; write the check's own emptiness self-test (assert it finds what it's meant to guard) so a silent 0-matches failure mode can't hide behind a merely-passing suite.
- **A daily job's output read before its upstream landed looks exactly like broken wiring.** feature_store's latest-day rows showed pcr_oi 3.5% / delivery/fii/max_pain 0% while the same joins measured 78-100% over the prior week - the refresh (17:26 IST) simply ran before the option-chain/PCR writers (18:30 IST), and a holiday removed the T-1 source entirely (NULLs are NEVER_FILL semantics, not a defect). Coverage verdicts need a WINDOW of dates plus an upstream max(date) cross-check, never the latest day alone; after upstream lands, a same-day targeted rebuild (`feature_engineering.py --date today`) repairs the rows.
- **A legacy display-format TEXT date column twinned with a parsed ISO column poisons every ad-hoc max(date)/min(date).** insider_trades `date` held '31 Oct, 2025' display strings beside ISO rows, so string sort made the table read 10.5 months stale in three separate audits while `date_iso` (the column every reader actually uses) was fresh. When a table carries both, normalize the display column to ISO at the writer AND backfill the rows; update any test that pins the display format - the pin is the bug.

- **A fix to a module that a long-running Python SERVICE imports at startup is not live until that service restarts — and the service keeps writing the pre-fix defect.** 2026-10-05 (AF-20261005-03): `outcome_resolver.py` stopped fabricating 0% NEUTRAL outcomes on 2026-10-03 (20:15 IST), but `ml-api` had imported it at 12:12 IST and kept running the old `expire_stale_pending` for two more days: 7,847 fake rows in one statement on 10-04, 768 on 10-05, right after a repair had cleaned 67,917. Spawn-per-run scripts (`runPython`) pick a fix up on the next run; the four Python services (`ml-api`, `chatbot`, `alphaquant-api`, `engine-worker`) do not. **Tell:** a defect that "recurs" right after a repair with an identical `computed_at` to the microsecond across thousands of rows (one bulk statement), and a service whose pm2 `created at` predates the fix commit. Check `pm2 describe <svc>` against `git log -1 --format=%ad -- <module>` before concluding a fix failed. A lazy `import` inside a handler (alphaquant-api) loads the on-disk file at first call and is not affected. Watched since by the `synthetic-neutral-outcomes` data-quality check.

- **Heavy ad-hoc analysis and DB-backed test suites do not run during the market or the evening chain (decided 2026-11-13, AF-20261026-48).** Not 09:00-16:00 IST on weekdays, and not 22:00-00:30 IST. The 2026-11-11 and 2026-11-12 `screener-performance` chains both failed their step budgets on nights a full vitest run, then the triage agents' and the session's DB-backed test files, ran against `bharat_pgtest` on the SAME Postgres while the nightly `pg_dump` (23:15) ran: `max_connections` is 60 and the I/O is shared, so a different database name is not isolation from load. Windows Update is already confined to 07:00-01:00 active hours. Run suites in the late-morning or 16:30-21:30 gaps, and read a failed night's chain against what else was running before blaming the code. **A manual production re-grade or repair is the same load (2026-11-16, AF-20261117-01):** an outcome re-grade run from 18:35 to 20:12 IST timed out three `ml-daily-ops` steps that normally take 4-10 s (fundamentals_snapshot, asm_gsm_fetcher, reconcile-stock-ohlcv). Keep bulk manual work on production out of 18:50-00:30 IST on trading days, and re-run any step it starved.
