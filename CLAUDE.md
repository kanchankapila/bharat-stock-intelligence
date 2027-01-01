# Bharat Stock Intelligence — Claude Instructions

Real-time Indian stock market (NSE/BSE) research and decision-support platform. Express + tRPC
backend, React 19 + Vite frontend, PostgreSQL/TimescaleDB, BullMQ jobs, 350 non-test Python modules
in `src/server/` (101 `*_fetcher.py` plus ML engines, jobs and helpers; 1021 `.py` files including tests).

**Goal (owner, 2026-12-30):** work as a market analyst and a quant analyst. Understand all the data we collect, then use it, alone and in combination,
to recommend NSE/BSE stocks for three horizons: **intraday, short term (days to weeks) and long term (months)**, as accurately as the evidence allows.
Compare every recommendation with what the stock then did, learn from the misses, and improve. The web may supply ideas; only our own test makes one usable.
**State (2026-12-21): nothing here has a proven edge after costs.** Work that improves data correctness,
point-in-time integrity, cost realism, risk control or honest grading moves the goal. Another indicator, engine or score does not,
until it passes the bar in `.claude/rules/measurement.md`.

**Purpose check for new work (owner, 2026-12-30).** Before writing a new module, table, job, column or page, name these three in the plan and the pull request.
If one is missing, do not build it: say what is missing and ask.

1. **The decision it improves**, and for which horizon (or the data fault, risk or cost it removes).
2. **Who reads its output**: a `file:line` that exists, or is added in the same pull request.
3. **The check that proves it works**: a test shown failing first, or for a trading idea a pre-registered test against "Already tested".

A repair names the fault instead of a horizon. Before adding, look for something to extend or remove.

What the product is for and the contracts a change must preserve: `CONTEXT.md`. Skills, commands,
subagents and hooks: `AGENTS.md`. Services, layout, hook enforcement and full architecture notes:
`docs/agent-operations.md`.

> **Counts drift.** Every number in a doc is a dated snapshot; `npm run doc:numbers:check` fails on
> drift. Never hand-write a count into a doc or comment.

## Read first

1. **`fable-brain.md`** — standing reasoning discipline; applies to every task.
2. **Memory** — `C:\Users\amitk\.claude\projects\d--Github-bharat-stock-intelligence\memory\MEMORY.md`, plus
   `.agents/memory/MEMORY.md` and `.agents/memory/session_journal.md` (append a dated section per session).
3. **The rule file for what you touch** — it loads on first read of a matching file (`paths:` frontmatter),
   but NOT when you only *quote* a number: then read `measurement.md` yourself.

| Touching… | Read |
|---|---|
| scoring, ranking, any `*_signals` / `*_outcomes` table | `.claude/rules/scoring-authority.md` |
| a fetcher, a provider, a provider-issued id, onboarding/triaging a datasource | `.claude/rules/data-sources.md` |
| any accuracy / win-rate / IC / backtest number | `.claude/rules/measurement.md` |
| a model, a promotion gate, a measurement harness | `.claude/rules/ml-model-bugs.md` |
| `docs/audit-findings.md` — opening, updating or closing any finding | `.claude/rules/findings-ledger.md` |
| an unfamiliar trading term (VCP, RRG, BOS, max pain) | `python -m ontology term <term>` from `src/server`: meaning, purpose here, tested verdict, code (data: `src/shared/glossary.json`, also the app's hover text). Longer background: `INDIAN_MARKET_TRADING_KNOWLEDGE.md`, never evidence |
| any table or column, before using it in SQL, a model or a page | `python -m ontology use "<SQL or file>"` from `src/server`: purpose, grain, unit, traps, and a warning when today's values are joined to past rows (`scripts/sql.py` and the pre-edit hook print the same facts; cloud threads have no hook, so run it) |
| a module whose purpose is unclear | `python -m ontology term <file>.py`, then its docstring |
| what the product is for, its audience, page wording | `PRODUCT.md`, then `CONTEXT.md` |
| **anything** — skim before writing Python or SQL | `.claude/rules/recurring-bugs.md` |

`docs/session-log.md` is the historical changelog (over 12,000 lines and growing — never load it whole; grep a dated entry).

## Standing owner rule (2026-12-12): alternate source, fix, ask

1. When a datasource does not work properly, **look for an alternate source** (other tables, `market_endpoint_registry`, `--find-alternates`, the market-data atlas at `127.0.0.1:8090` (often not running; start steps in `data-sources.md`), vendors already wired in) before accepting the gap.
   **Wrong data counts as not working** (2026-12-28): settle who is right with a third source, correct the stored rows, and when the other source is better, **move to it permanently** so the fault cannot return.
2. **Fix at once only what matters now** (2027-01-01, replaces the 2026-12-28 rule): a fault that shows a wrong number or recommendation, loses data or stops a job is fixed before moving on.
   Any other fault gets one row in `docs/audit-findings.md`, marked "calendar-blocked: clean-up of <Saturday's date>" with that `Recheck:` date, and waits. Never work around a fault without a row.
3. **Ask the owner whenever anything is unclear**; never declare a source dead or substitute a non-equivalent one on assumption.
4. **Look the data up before deciding how to use it, or which source to use** (2026-12-30). In this order: `python -m ontology use "<SQL or file>"` from `src/server`
   (meaning, unit, grain, traps); the column or JSON key in `docs/datamap.md` or the local `docs/data_dictionary.csv`; the vendor address's verdict in
   `src/server/ontology/datamap/external_sources.txt`; its parameters in `docs/data-source-parameters.md`; stand-ins, load and tested uses in `docs/data-source-options.md`.
   Say in the plan or pull request what they told you. Where they are silent or end in "?", measure it or ask, and correct the entry in the same change.
   The dictionary CSV stays on this machine: never publish it, not even without the sample values.

## Resolve findings, don't just log them

A finding is done only when **fixed, verified against live production, and closed with a date and
evidence** — in the same session. Every fix ships with a regression test shown to FAIL on the unfixed
code, named in the ledger row's `Immunized` cell. `docs/audit-findings.md` is the **only** open/pending
tracker for every agent (stable `AF-YYYYMMDD-NN` ids; never delete a row, closed rows may move to `docs/audit-findings-archive.md`; re-read a row before updating it).
A row may stay open only for EVIDENCE, calendar-blocked, needs-a-user-decision, depends-on-another-row or DEPLOY-PENDING;
the full rules, the dead-vendor lookup order and the shared-backlog contract are in
`.claude/rules/findings-ledger.md`. Run `npm run backlog:check` and `npm run findings:check` before handing off.

## Quant standard (applies to every signal, score, backtest and trading claim)

- **Test before you build.** Check "Already tested" in `measurement.md`, pre-register, then test. A web article, a vendor score or a social-media setup is a
  hypothesis, however often it is repeated.
- **Trade what could have been traded:** next open after the information was public, names with Rs 5 cr or more of daily value at that time, no fill at a locked
  price band, costs from `indian_market_costs.py`, long-only (cash equity cannot be shorted overnight).
- **Count honestly:** per date, not pooled; independent windows, not rows; every variant tried, not the survivor. Under 20 independent dates is LOW-DATA.
- **Say what is known.** Show a call with its horizon, evidence and sample. Never present a score as a probability, a size as conviction, or a backtest as a forecast.
- **Labels are not features.** Outcomes, plans and rankings never feed a model that predicts them.

## Definition of done

Not done until the relevant check has actually run and passed — claiming "done" without one is this repo's most repeated failure.
Set `PGTEST_DB` explicitly to a dedicated test database before running database-backed Vitest or
pytest gates — in the shell or in `.env` (the runners copy only `PGTEST_*` keys from `.env`, never
`POSTGRES_URL`; a shell value wins). An explicit name alone does not verify that the database is safe; check the target
first. `node scripts/test_database_preflight.mjs` performs a read-only inventory of the `PGTEST_*`
target and refuses user tables in the inspected schemas; it is a point-in-time check, not a guarantee
that every test uses that target or that it will remain empty. Inspect any refusal; never clear a
database to make the check pass. CI sets its own isolated service database. Live datasource canaries
have a separate contract.

```bash
npx tsc --noEmit                                    # any .ts change
npx vitest run                                      # any .ts logic change
python -m pytest <test files that use the changed module>  # any .py change; the full suite runs in CI, on the pull request
npm run schema:drift                                # any migration
npm run doc:numbers:check                           # any doc/comment quoting a repo inventory count
npm run findings:check                              # any session that touched docs/audit-findings.md
```

**Do not run the full Python suite locally for an ordinary change** (owner, 2026-12-28: about 15 minutes each time, on a machine short of
memory). Find the files with `grep -rlw <module> src/server/__tests__ src/server/tests tests/chatbot`; the Stop hook names any you missed.
A change is done when CI's `python-tests` is green on its pull request. The monthly health check keeps one full local run (Windows, Python 3.11).

**Finish by shipping** (owner, 2026-12-28): when the work is finished, commit your own hunks by explicit path, push a branch and open a
pull request, without being asked. CI does not run on a branch without one. Merging and restarting still need the owner's yes, with one exception (2027-01-01, overrides the
`ship-to-main` skill): a chat may merge its own pull request when it changes **only records** (`docs/audit-findings.md` and its archive, `docs/session-log.md`,
`docs/master-tracker.md`, `.agents/memory/`, study write-ups and outputs) and all four checks pass. Code, rule files (`CLAUDE.md`, `.claude/`), stored data, scoring and website
releases always need a yes. The live folder is updated only together with an approved code change.

`/verify-gate-runner` runs the first three. Run pytest with `backend-python/venv` (production, Python 3.11);
CI runs 3.12. For anything touching signal, scoring or model logic, also: **negative-control your tests**
(revert the fix, confirm the test fails, restore); **query the result back from live production** with
`backend-python/venv/Scripts/python.exe scripts/sql.py "<SQL>"`; and remember **committed ≠ deployed**
(`.ts` needs `pm2 restart bharat-server`, a migration `npm run migrate:up` against the real `POSTGRES_URL`).
`/deploy-and-verify` does it end to end. A hook (`verify-gate.mjs`) checks part of this and has known
gaps, so a quiet hook is not proof. Details in `docs/agent-operations.md`.

There is no standing approval to restart a service. When your change is left deploy-pending, ask the
user in the same session whether to restart (preflight: the `deploy-and-verify` skill); do not only
record it as pending.

**Cloud threads of a claude.ai project** load this file, the skills, commands and agents, but not `.claude/settings.json`: no hook
runs, no `deny`/`ask` rule applies, no plugin loads. So there, run the checks above yourself, read the rule file and matching
`.claude/commands/` review for what you touch, and before code work run `bash .claude/hooks/session-start.sh` once (under two minutes:
npm and Python packages, the knowledge graph).

## One chat at a time (owner, 2027-01-01)

The aim is that every chat can be closed: none running, nothing unsaved in the live folder, no pull request waiting. Open findings are normal.

- **Only one chat may change files.** Others only answer questions. Before the first edit run `git status --short` and `gh pr list`; if another chat's work is there, say so and ask.
- **No new study, page or whole-system review until 2027-01-31**, repairs only. The owner can allow a named idea; allowed so far: the futures position-limit test and live closing alerts for the ten (AF-20270101-08).
- **Saturday: one clean-up chat**, at most ten existing findings, wrong visible numbers first, no hunting for new ones. From February 2027 one full health check a month (`weekend-audit`).
- **Every night the Telegram job report is the only regular check.** A "Needs attention" item earns a chat when it is still there the next night; a missing evening list, or no message at all, the same day.

## Keep sessions small (owner, 2026-12-30)

Every call re-sends the whole conversation, so a long session is the main cost here.

- **One goal per session.** When it is finished, say so and suggest `/clear`. If unrelated work arrives in a long session, suggest a new one
  once, then do as asked. For unfinished work, offer `/claude-mem:handoff` first.
- **Broad searches go to a subagent; this is standing permission to start one.** When an answer means reading more than about five files and only
  the conclusion matters, use `Explore` or `graphify-explorer` and ask for `file:line` plus the conclusion. Not for a known file, a single grep, or an edit.
- **Grep first to find a name; `graphify` for how one part reaches another** ("how does X get into table Y"):
  `& (Get-Content graphify-out/.graphify_python) -m graphify query "<question>"` (bash: `"$(cat graphify-out/.graphify_python)" -m graphify ...`; or
  `path "A" "B"` / `explain "Symbol"`). Run `graphify update .` after significant changes.
- **Rule files are checklists.** The story behind a line is under the same heading in `docs/rules-history/`: grep it, never load it whole.

## Architecture facts that constrain changes

- **Canonical ranking is `unified_recommendations`** (`unified_ranker.py`); never write a parallel "final" score.
- **Four signal tables, and that is the ceiling**: `unified_signals`, `technical_signals`, `signal_outcomes`,
  `unified_signal_outcomes`.
- **NSE symbol is the only canonical identifier**; provider ids derive from it, never by convention.
- **Postgres/TimescaleDB is the only database** — use the configured target (Mac `:5432`, Windows `:5433`),
  and a developer's Postgres IS production. Python
  tests use `pg_memory_conn()` / `pg_conn` / `pg_db_conn`, never `sqlite3.connect`; test against an EMPTY
  database (`PGTEST_DB=<empty db> pytest ...`) before believing a pass. Several tables are compressed
  hypertables where a predicate-wide `UPDATE` / `ADD CONSTRAINT` fails or destroys compression.
- **The ranker has no demonstrated forward-return edge**; read `measurement.md` before proposing any reweighting.
- **v1 (`src/v1/V1Routes.tsx`) is the only route tree** (TALA at `/tala/*` aside); a fix lands there or it does
  not ship. **Before editing a component, confirm a route renders it** (grep its import). Do not add another surface.
- **What goes live when:** server `.ts` and the long-running Python services need a restart. Python scripts that jobs spawn are read fresh on
  every run. **Files the browser loads (`src/components`, `src/v1`, `src/lib`, CSS)**: with `SERVE_FRONTEND=build` in production's `.env`
  they go live only when `npm run web:release` passes, no restart needed. Without that line Vite serves the working tree and a save is live
  at once, committed or not. The line is set since 2026-12-26, so **a page edit needs a release**. The server logs which at boot (`[FRONTEND] serving ...`). Open the page after a change (AF-20261221-22, AF-20261222-82).

## Conventions

- No comments unless the WHY is non-obvious. No error handling for impossible scenarios. No refactoring beyond the task.
- Reuse an existing helper before writing a new one.
- Multiple sessions edit this repo concurrently: commit **by explicit path**, never `git add -A`, and re-check `git status` right before committing.
- Land work on `main` and close it in the ledger; do not leave open work on feature branches.
- Test first: write the failing test, see it fail for the right reason, then fix (see Definition of done). Use a
  method skill when a task needs one, not on every change, and one per job: `production-debug` for a live failure,
  `diagnosing-bugs` for a hard bug, `tdd` for test design, `superpowers` `brainstorming` for a new feature.

## Closing a session

`/session-close` walks it against the real diff: append `docs/session-log.md`; add or extend memory for anything
durable (update `MEMORY.md`); add a recurring bug class as one line in its area file, with the incident in `docs/rules-history/` (index: `recurring-bugs.md`); close what you fixed in
`docs/audit-findings.md` (date + evidence) and state why anything left open is still open. Run `graphify update .`
if files changed significantly.

## Market semantics (read before writing market-data SQL)

Before writing any SQL, data pipeline or trading strategy against this database, read `market_semantics/ontology.yaml`
(domain rules and guardrails) and `market_semantics/semantic_metrics.yaml` (units, grains, exact metric expressions).
`market_semantics/data_dictionary.yaml` lists the core market-data tables; regenerate it with
`backend-python/venv/Scripts/python.exe market_semantics/build_data_dictionary.py` after a schema change.
`market_semantics/semantic_layer.sql` is live as the `semantic` schema (migration `20261213130000_semantic-layer-views`;
keep the two files byte-identical). Prefer `semantic.*` views over raw tables and always filter symbol plus a date range.
Every live table is described in `src/server/ontology/dictionary/<table>.json`; correct the entry in the same change when you find it wrong.
Source address, refresh time and use of every column and JSON key: `docs/datamap.md` (rebuild with `scripts/build_datamap.py`).
Tables outside that scope: `docs/ontology/ontology.md`.
