---
paths:
  - "**/*.py"
  - "src/**/*.ts"
  - "src/**/*.tsx"
  - "scripts/**"
  - "migrations/**"
  - "db/**"
  - "**/*.sql"
  - ".claude/hooks/**"
  - "ecosystem.config.cjs"
---
# Recurring Bug Classes

Each of these has bitten this codebase **more than once**. Grep for the signature before you write, and again before you claim a fix is done. Full forensic detail (exact dates, investigation steps, specific numbers) for every entry below: `docs/recurring-bugs-history.md` (split out 2026-08-28 for length — that file is the derivation, this one is what to grep before writing).

**🤖 = enforced by `scripts/check_recurring_bugs.py`** (runs in CI on changed files). Everything unmarked is enforced only by you remembering to read this file — and the recurrence counts below were all recorded *after* the class was documented here, so assume prose alone does not hold. If you fix a class that recurs again, the durable move is a check in that script, not another paragraph here.

Currently automated (15 checks; the multi-word-cast check was retired 2026-12-03 with the SQLite path it guarded): predicate-wide UPDATE against a compressed hypertable (`check_predicate_wide_hypertable_update`), a superseded measurement still quoted as a live edge in a skill (`check_superseded_edge_quoted_as_live`), asymmetric directional-classification polarity (`check_asymmetric_classification_polarity` — one pole's "strong" tier named and the other's not), `date.today()` write-anchor, short calendar-day read cutoff (`check_short_calendar_lookback`), raw `%s` placeholder, missing `live_datasource` test, `x != x` NaN test in SQL, skip-path-stamped-as-success (`.ts`, `check_skip_not_success`), unqualified `information_schema` query (`check_information_schema_missing_table_schema`), degraded-read `print()` to stdout (`check_degraded_print_to_stdout`), exact-case `screener_catalog.source` filter (`check_screener_catalog_exact_case_source`), unparseable `.py` (`check_python_file_parses`), job-step `catch` that only `console.*`s in `queues.ts`/`*.jobs.ts` (`check_job_step_catch_console`), and eager executor submission comprehensions (`check_unbounded_executor_submit`, a counted ratchet over explicitly baselined older sites). Also automated, in `verify-gate.mjs` rather than `check_recurring_bugs.py`: unmeasured signal/scoring changes require backtest evidence before "done" is accepted. (That class, and every other model/harness class, lives in `.claude/rules/ml-model-bugs.md`.) Deliberately not automated: `float(x or 0)` — measured at 50 matches repo-wide, mostly legitimate `None`→0 on DB aggregates; catching it needs type information the script doesn't have.

## Where each class lives (split 2026-09-26)

This file used to hold every class (~127 KB) and loaded on the first `.py`/`.ts` read. The classes now live in four area files, each with its own `paths:` scope, so Claude Code loads only the areas you touch. **Before writing code in an area, read its file** — since 2026-12-30 each is a one-line-per-class checklist, and the full text sits under the same headings in `docs/rules-history/<same name>` (search it, never load it whole; an audit that covers one section reads that section there). A reference elsewhere to "recurring-bugs.md's X entry" means the section named X below.

| Section | File |
|---|---|
| Dates & scheduling | `bugs-data-layer.md` |
| NaN & null | `bugs-data-layer.md` |
| SQL dialect (`db_compat` / `sqlTranslate`) | `bugs-data-layer.md` |
| Writes & keys | `bugs-data-layer.md` |
| Signals, writes & job runtime | `bugs-jobs-runtime.md` |
| Provider identifiers, reverse maps and "the vendor is dead" (2026-09-12 pm2 warn/error sweep) | `bugs-data-layer.md` |
| Limits in the wrong unit, and orderings that are only a comment (2026-09-12) | `bugs-jobs-runtime.md` |
| Monitoring blind spots | `bugs-monitoring.md` |
| Noise floors, and metrics that overflow into a plausible wrong number | `bugs-monitoring.md` |
| Repairs, fallbacks and skip-lists that don't do what they say | `bugs-jobs-runtime.md` |
| Investigating production without breaking it | `bugs-testing-env.md` |
| Write amplification & memory on the hot paths (2026-09-11 performance sweep) | `bugs-data-layer.md` |
| Connection budgets | `bugs-jobs-runtime.md` |
| Automated bulk-edit passes | `bugs-testing-env.md` |
| Environment & deploy | `bugs-testing-env.md` |
| Placeholder credential in an executable alert path = registered-but-never-delivered monitoring (2026-09-14) | `bugs-monitoring.md` |
| Testing | `bugs-testing-env.md` |
| "Not measured" reported as "measured and found nothing" (2026-09-29) | `bugs-monitoring.md` |
| A cleanup keyed on a label another writer overwrites (2026-09-30) | `bugs-data-layer.md` (Writes & keys) |
| Everyday memory contention: pinned-host leak, stale weight table, unbounded latest-per-symbol on a compressed hypertable (2026-09-30) | `bugs-jobs-runtime.md` |
| PM2 Windows redirector orphans and `kill_timeout` mistaken for a runtime cap (2026-10-15) | `bugs-jobs-runtime.md` |
| Making a hidden provider failure loud is observability, not a root-cause fix (2026-10-04) | `bugs-data-layer.md` |
| Provider RetryInfo longer than the job budget; provider failure persisted as factual defaults (2026-10-06) | `bugs-jobs-runtime.md` |
| Split monitoring registries/evidence sources; polling cron broader than the worker's real-work window (2026-10-06) | `bugs-monitoring.md` |
| Raw-age market-session checks plus provider-name/generic failure suppression create simultaneous false reds and false greens (2026-10-10) | `bugs-monitoring.md` |
| Fan-out parent/child heartbeats, retry-idempotent batch finalisation and honest aggregate status (2026-10-15) | `bugs-monitoring.md` |
| Recovery history reported as current failure; catch-ups clustered across distinct outages; raw vs gated model populations (2026-10-15) | `bugs-monitoring.md` |
| A job duration summed from tracked steps read as runtime; naive `now()` into timestamptz (2026-11-12) | `bugs-monitoring.md` |
| A row dated by the wall clock but computed from stored data that lags it (2026-11-12) | `bugs-data-layer.md` (Dates & scheduling) |
| Fresh-but-meaningless features: forward-filled countdowns, partial-day `MAX(date)` joins, `mcsymbol` SQL joins, dict-row DataFrame NaN, fixes in unrouted components (2026-10-08); warm-up-zero-filled indicator columns invisible to non-null coverage (2026-10-20) | `bugs-data-layer.md` |
| Declared corporate action with no clean ratio left as a fake -90% return; priced-but-unlisted alias symbols ranked as separate stocks; float32 price storage (2026-10-15) | `bugs-data-layer.md` |
| A nightly step that handles only the newest session, leaving a permanent hole after an outage (2026-12-21) | `bugs-jobs-runtime.md` |
| Off-schedule guard discarding the post-outage catch-up; timeout bumped instead of a per-iteration plan fix (2026-10-15) | `bugs-jobs-runtime.md` |
| One-shot PM2 backup starting before its own `cron_restart` and racing a second dump (2026-10-17) | `bugs-jobs-runtime.md` |
| A check keyed on the latest session firing before its closer's slot; a status registry that can only say "working" (2026-10-15) | `bugs-monitoring.md` |
| Truncate-then-compute script emptying a shared file; classifier-refused production writes and conditional approvals (2026-10-15) | `bugs-testing-env.md` |
| Deadline charged during the consumer's work, read as a slow source; a step-function count mistaken for a rate (2026-11-02) | `bugs-jobs-runtime.md` |
| Memory-guard stop blamed on the interrupted test: VM file cache, scheduled host jobs, one-time library cost (2026-11-02) | `bugs-testing-env.md` |
| Test failures persisted into production logs; primary-source errors emitted before fallback verdict (2026-10-21) | `bugs-testing-env.md` / `bugs-monitoring.md` |
| A price-derived factor table re-creating its own errors after a cleanup; judging prices by our own factor table; a review label with a tolerance hiding a real row (2026-11-15) | `bugs-data-layer.md` |
| Another project killing Python by image name; a step that completes then dies in native teardown (2026-11-15) | `bugs-testing-env.md` |
| A vendor refusal stopped in one fetcher and not its siblings; a rotation slot longer than its cron; non-OK HTTP read as no data (2026-11-17) | `bugs-jobs-runtime.md` |
| Grading published levels against back-adjusted or raw bars; a run-level cutoff grading rows before their own horizon; non-cash dividend amounts (2026-11-18) | `bugs-data-layer.md` |
| A predicate-wide write against a compressed hypertable; a superseded measurement still quoted as a live edge (2026-11-23) | `bugs-data-layer.md` |
| One thin session blanks every rolling window; top-up `--days N` upsert overwriting older history with NULL (2026-11-29); F&O 15:15 closing auction session cutoff (2026-11-30) | `bugs-data-layer.md` |
| A provider's code served under `symbol`; a short company name matching inside a longer one (2026-11-30) | `bugs-data-layer.md` |

When you add a class: one line (the rule, plus its fix or tell) in the area file whose `paths:` cover the code it bites, the incident under the same heading in `docs/rules-history/`, and its row here. `claude-config.test.mjs` fails when a rule file outgrows its limit.
