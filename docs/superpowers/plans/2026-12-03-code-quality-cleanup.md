# Code-quality cleanup from the 2026-12-03 review

Spec: the review reply of 2026-12-03 (rows 1-6 of "Still wrong, and how to correct it") and the
user's instruction "fix all one by one ... testing once it's resolved". No separate spec file.

## Global Constraints

- Work lands on `main` (CLAUDE.md: "Land work on main"); commit by explicit path; other sessions
  have uncommitted hunks in `docs/audit-findings.md` and `src/components/*` - never stage them.
- No DB-backed test suites 22:00-00:30 IST and no bulk manual production writes 18:50-00:30 IST.
  Before 00:30 only non-DB checks run: pytest collection, `tsc`, single test files that do not
  touch Postgres, `check_recurring_bugs.py`, `findings:check`, `backlog:check`, `doc:numbers:check`.
- Never delete another session's work: a worktree or file is removed only when it has no
  uncommitted change and no commit missing from `main`.
- Push only at the end, after every task's checks pass; CI runs the full suites.

### Task 1: Delete confirmed-dead modules and the dead SQLite cast helper

**As executed (ruling after the user asked for a one-by-one re-review):** deleted `fix_audit`,
`audit_new_modules`, `workflow_orchestrator` (+test), `screener_optimization_engine`,
`mojo_factor_decomposition`, `microstructure_features`, `microstructure_signals`,
`cost_aware_sizing`, `market_constraints` (+test) and `stripPgCasts`. Kept `cpcv`,
`trend_scanning`, `graded_alpha_adapter`, `dynamic_exit`, `transaction_costs`,
`backfill_macro_history`, `provider_score_reverse_engineering` (it writes the table
`scoring.router` serves) and the DL engine. The list below is the original plan.

Files: delete `src/server/{backfill_macro_history,cpcv,fix_audit,graded_alpha_adapter,
microstructure_features,mojo_factor_decomposition,provider_score_reverse_engineering,
screener_optimization_engine,trend_scanning,workflow_orchestrator}.py` and their own tests
(`src/server/tests/test_{cpcv,graded_alpha_adapter,trend_scanning,workflow_orchestrator}.py`);
delete `stripPgCasts` from `src/server/sqlTranslate.ts` and its cases in
`src/server/__tests__/sqlTranslate.test.ts`; fix comments that cite it.

Out of scope (ruled): the DL engine files. `backend-python/main.py` still serves
`dl_engine.train_lstm`/`run_inference` endpoints, so they are not dead code.

1. Re-run the reference scan for each name (code + docs, excluding the session log).
   Expected: no reference outside the module and its own test.
2. Delete, then `python -m pytest src/server/__tests__ src/server/tests tests/chatbot --collect-only -q`.
   Expected: collection succeeds, no ImportError.
3. `npx tsc --noEmit` and `npx vitest run src/server/__tests__/sqlTranslate.test.ts`.
   Expected: both pass.
4. Commit.

Test command: `npx vitest run src/server/__tests__/sqlTranslate.test.ts`

### Task 2: Retire the multi-word-cast check that guards a removed path

`check_multiword_pg_cast` in `scripts/check_recurring_bugs.py` exists for the SQLite
`stripPgCasts` path removed in Task 1. Remove the check, its test cases and its mention in
`recurring-bugs.md` (count of automated checks) and `bugs-data-layer.md`.

1. Find the check's tests. 2. Remove check + tests + doc mentions. 3. Run the checker's own test
file and `python scripts/check_recurring_bugs.py --all` (or its documented full mode).
Expected: tests pass; checker exits 0 with one fewer check listed.

Test command: the checker's test file.

### Task 3: A guard for every recurred bug class that has none

1. Inventory every entry in `bugs-*.md`/`ml-model-bugs.md` marked RECURRED (or with a
   recurrence count above 1) and map each to its existing guard (a `check_recurring_bugs.py`
   check, a named test, or a shared helper). Write the table into the ledger.
2. For each class with no guard and a static signature, add the guard test-first: the check
   must fire on the recorded pre-fix shape and stay silent on the fixed shape and on the whole
   current tree (or carry an explicit baseline). Classes with no static signature get a ruling.
3. Commit per guard.

Test command: the new tests plus the checker's test file.

### Task 4: Recheck dates on open ledger rows that have none

`findings:check` warns that open rows have no `Recheck:` date. Add one to each of MY-touchable
rows without changing any other text: the date the row itself names as its unblock date when it
names one, else 2026-12-10 (one week; the date someone must re-read the row). Working copy and
HEAD copy get the same edit; commit only the HEAD+edit blob.

Expected: `npm run findings:check` OK with zero "no Recheck date" warnings.

### Task 5: Prune stale worktrees and stray root files

For each extra worktree: `git -C <wt> status --porcelain` and `git log main..<branch>`.
Remove only those with neither. For untracked root files (`opportunities.txt`,
`opportunities.err`, `mcp.json`): identify the producer and age; delete only regenerable
script output older than today, never configuration.

Expected: `git worktree list` shows only kept worktrees, each with a recorded reason.

### Task 6: Resolve the missing vendor ids (AF-20261203-16)

1. Find existing resolvers for MoneyControl `stockid`, ET `companyid`, Tickertape `sid`.
2. Build/extend a dry-run resolver that accepts an id only when the vendor's own payload
   carries the symbol's NSE ISIN; test it first on known positives and a known wrong match.
3. Dry-run over the missing liquid names; write the plan to a CSV.
4. The production write waits for 00:30 IST at the earliest (bulk-write window); if the
   window is not reached in this session the row stays calendar-blocked with the CSV named.

Test command: the resolver's test file.

### Task 7: Finish

Session log, ledger, `graphify update .`, push `main`, watch CI.
