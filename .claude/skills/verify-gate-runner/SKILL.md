---
name: verify-gate-runner
description: Run the Definition-of-done gates that match the changed files (tsc and vitest for .ts/.tsx, pytest for .py) and report pass/fail. Use after the last code edit, before saying a change is done, committing or pushing, when verify-gate.mjs blocks a finish, or when asked to run the tests or gates.
disable-model-invocation: false
user-invocable: true
---

# Verify Gate Runner

Runs the verification commands that `verify-gate.mjs` looks for:

1. **`npx tsc --noEmit`** — TypeScript type checking (TS/TSX files changed)
2. **`npx vitest run`** — Vitest unit tests (TS/TSX files changed)
3. **Python tests (PY files changed)** — only the test files that use the changed module; CI runs the full suite on the pull request.
   Find them: `grep -rlw <module> src/server/__tests__ src/server/tests tests/chatbot`. Windows:
   `backend-python/venv/Scripts/python.exe -m pytest <files>`; macOS/Linux: `backend-python/venv/bin/python -m pytest <files>`.
   Run everything (`src/server/__tests__/ src/server/tests/ tests/chatbot/`) only for the weekend audit or when the owner asks.

Plus, for signal/scoring logic changes:
4. **`backend-python/venv` Python running `src/server/factor_backtest.py`** — Measurement gate (only if touching unified_ranker.py, scoring_engine.py, etc.)

Before any database-backed Vitest or pytest gate, explicitly set `PGTEST_DB` to a dedicated empty test
database and run `node scripts/test_database_preflight.mjs`. Inspect any refusal; never clear a
database to make the check pass, and never let tests fall back to `POSTGRES_URL`.
Use `backend-python/venv` (`bin/python` on macOS/Linux, `Scripts/python.exe` on Windows).

## Invocation

**User**:
```bash
/verify-gate-runner
```

**Claude** (internal):
```
I'll run the verification gates to confirm the changes pass all validation.
```

## What It Does

1. **Detects changed files** via `git diff --name-only HEAD`
2. **Classifies changes**: distinguishes code (*.py, *.ts, *.tsx) from docs/config
3. **Runs required gates** based on what changed:
   - Changed `.ts` or `.tsx` → run tsc + vitest
   - Changed `.py` → run pytest on the test files that use it
   - Changed signal/scoring logic → run factor_backtest.py (or update measurement.md)
4. **Reports status**:
   - ✅ Pass: gate ran and exited 0
   - ❌ Fail: gate ran but exited non-zero (real failure)
   - ⏭️ Skipped: gate not applicable to the changed files
   - ⚠️ Missing: gate should have run but didn't

## Example Output

```
Verify Gate Runner Report
========================

Changed files: 35
  - TypeScript: 30 files
  - Python: 5 files
  - Signal/scoring surface: NO (no risk to measurement)

Gates Status:
  ✅ tsc --noEmit                          PASS (0.2s)
  ✅ npx vitest run                        PASS (27.96s, 1066 passed)
  ✅ backend-python/venv Python -m pytest ... PASS (21s, 64 passed; full suite: CI)

Result: ALL GATES PASSED ✅

Ready to commit.
```

## When to Run

- **Before committing**: Ensure all changes pass validation
- **Before pushing**: Double-check remote-push readiness
- **On demand**: Run anytime to verify current state
- CI does not use this skill or the hook: `.github/workflows/ci.yml` runs its own `build-test`, `python-tests` and `smoke-test` jobs

## What It Verifies

A green gate does not show a new test can fail: negative-control it. If jobs start the file under
test fresh from the live checkout, revert it in a throwaway worktree (`git worktree add`), never in
the live tree, where a job could run the reverted code against production.

### TypeScript Gate
- No type errors in `.ts` or `.tsx` files
- Catches: type mismatches, missing imports, incorrect prop types

### Vitest Gate
- All unit tests in `src/**/__tests__/**` pass
- Catches: logic errors, broken tests, API contract violations

### Pytest Gate
- The Python tests that use the changed modules pass; CI covers the rest of `src/server/__tests__/`, `src/server/tests/`, and `tests/chatbot/`
- Catches: ML logic errors, SQL dialect issues, fixture failures

### Factor Backtest Gate (optional)
- Measurement evidence for signal/scoring changes
- Triggers when: unified_ranker.py, scoring_engine.py, factor_backtest.py, etc. changed
- Catches: unmeasured scoring changes that gate is designed to prevent

## Troubleshooting

**All gates pass but verify-gate.mjs still blocks?**
- Check: did you change measurement.md or measurement-history.md to document a scoring change?
- The gate allows skipping backtest if measurement docs are updated

**Pytest hangs or times out?**
- A full run takes 10-15 minutes; run only the test files that use the changed module
- Check that the isolated `PGTEST_DB` target is reachable; do not use `POSTGRES_URL` for tests.
- Run the read-only database preflight before retrying.

**Vitest fails but same test passes locally?**
- Check: did you edit a fixture or conftest file?
- Vitest runs a throwaway Postgres schema; schema drift can cause isolated failures
- The throwaway schema is built from `db/schema.postgres.sql` (`vitest.globalSetup.ts`). `npm run schema:drift`
  only compares that file with the live database; `npm run schema:regen` rewrites it from the live database

## Integration with verify-gate.mjs

This skill is a **manual companion** to the `verify-gate.mjs` hook. The hook:
- Runs when a session tries to finish (Stop event), not at commit time
- Reads the transcript for a matching test run, and blocks finishing if it finds none it accepts
- Asks once per write for this session's files to be pushed and in a pull request
- Has known gaps, for example edits made by a subagent. What it accepts is described in
  `docs/agent-operations.md`, "Hook enforcement", and in the comments at the top of the hook

This skill:
- Lets you run gates on demand (before committing)
- Gives full output and pass/fail status
- Helps debug gate failures interactively

So a quiet hook does not prove the change was tested. Run the commands above, after the last edit, and read
their output, then read `python-tests` on the pull request.
