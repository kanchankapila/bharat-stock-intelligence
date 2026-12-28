---
name: deploy-and-verify
description: Take a finished code/migration/package change from "committed" to "actually live and producing correct rows" — restarts the right pm2 process, applies migrations against the real POSTGRES_URL, and re-runs the change against production to query the result back. Use when a change is about to be called done, when asked to deploy/restart/apply a fix, or before claiming any fix "is live."
---

# Deploy and Verify

This repo's own history is the reason this skill exists: `.claude/rules/bugs-testing-env.md`'s
"Environment & deploy" section and CLAUDE.md's "Definition of done" both say committed ≠
deployed ≠ applied, and it still recurs because that's prose someone has to remember, not a
gate. Follow this end to end before calling anything done — don't stop at a green `tsc --noEmit`
or `pytest` run, both of which only prove the code runs, not that it's live or correct.

## 1. Identify what actually needs to move

| Change touches | Action required | It is NOT live until |
|---|---|---|
| `server.ts`, `src/server/**/*.ts`, `src/shared/`, `src/data/` | `pm2 restart bharat-server` | `pm_uptime` (below) postdates the fix commit |
| browser files (`src/components`, `src/v1`, `src/lib`, CSS) | with `SERVE_FRONTEND=build` in production's `.env`: `npm run web:release`, no restart. Without it: none, Vite serves them live on save, committed or not | the page has been opened and checked |
| `src/server/*.py` imported by a long-running service | restart each service that imports it: `ml-api`, `chatbot`, `engine-worker`, `alphaquant-api` (route `getLiveVersion` lists what each one loads) | same as the first row |
| `src/server/*.py` that jobs only spawn | none: read fresh on every run (section 5) | a run after the save wrote the expected rows |
| `src/server/chatbot/*.py` | `pm2 restart chatbot` | same as the first row |
| `backend-python/*.py` | `pm2 restart alphaquant-api` | same as the first row |
| `bharat_alpha/` code used by the scheduler | `pm2 restart bqa-scheduler` | same as the first row |
| a new/changed migration file | `npm run migrate:up` against the **real** `POSTGRES_URL` | the column/table exists in production `information_schema`, not just a local/throwaway DB |
| a new package (`package.json`/`requirements.txt` entry) | `npm install` / install into the **correct venv** (`backend-python/venv`, not bare `python`) | the import actually resolves in the running process, not just on disk |
| BullMQ queue/cron definition (`queues.ts`, `jobs/*.jobs.ts`) | process restart AND check the job actually re-registers on the new schedule | next scheduled fire happens at the new time, confirmed via logs, not just the schedule table read back |

If the task touched more than one of these, do all of them — a session that restarts the server
but not the ML API on a change spanning both leaves half the fix undeployed with no error.

`scripts/lib/deployPlan.mjs` holds the same mapping as tested code; `node scripts/deploy_on_pull.mjs --dry-run`
prints the plan without acting. Without `--dry-run`, that script (also `npm run deploy:pull`, and the opt-in
`.githooks/post-merge`) **migrates, installs and restarts services**. `DEPLOY_ON_PULL_RESTART=0` turns off only the
restarts. There is no standing approval to restart, so ask the owner before running it. `npm run deploy:status`
shows what was last deployed that way.

## 2. Restart safely, then confirm identity, not just uptime

### Restart safety (preflight and restart are ONE command)

A healthy process is not necessarily idle. Before restarting a process that runs queue or
background work:

1. Enumerate active queue jobs. Separate work that is progressing from stale or orphaned work.
2. Wait for a zero-active boundary. Where the queue cadence would let new work race into that
   boundary, hold new work back until the restart completes.
3. Record any job you intentionally interrupt, and its recovery path.

Run as ONE command, and report times from its output (never from when the call was issued):

```bash
date; <active-job check>; git status --short; pm2 restart <name>; pm2 jlist | node -e "const j=JSON.parse(require('fs').readFileSync(0));console.log(j.find(p=>p.name==='<name>').pm2_env.pm_uptime)"; git log -1 --format=%cI -- <changed path>
```

A `pm_uptime` after the commit time is a timing clue, not proof of the revision loaded: read back one
real output (section 5) before saying "deployed". If it predates the commit, check
`pm2 logs <name> --lines 50 --nostream` first. Never restart a shared working tree without checking
concurrent edits and in-flight jobs.

`scripts/check_deploy_drift.mjs` is not a read-only verification command: it writes a heartbeat and
may restart `bharat-server` when its drift threshold is met. Inspect its configuration and live
conditions before running it; a successful timestamp comparison does not replace identity or output
verification.

## 3. Migrations: applied, not just written

Run `npm run migrate:up`, then confirm in production `information_schema` that the column/table exists
(a run against the wrong `POSTGRES_URL` or an unloaded `.env` exits 0 having done nothing), then
`npm run schema:drift`.

## 4. The hand-run script trap

Hand-run scripts must hit production, not another venv: use `backend-python/venv`, never bare `python`,
and compare a row count in the script's output with a direct query. A number off by an order of
magnitude means the wrong database. (`USE_POSTGRES` is dead since 2026-08-15; don't check it.)

## 5. Live-verify the actual change, not just its plumbing

**A script that jobs start fresh from the live checkout is deployed the moment the file is saved.**
Never revert it in that tree to prove a test fails: a job can start during the revert and run the old
code against production. Do the negative control in a throwaway worktree (`git worktree add`), then
remove it.

**To ask "has the new code run?", read step-level logs, not only job history.** `job_run_history`
records a chain when the whole chain finishes, so one of its steps can have run the new code hours
before any row says so.

**Before committing a file other sessions also edit (`docs/audit-findings.md`), read
`git diff -- <file>` and confirm every hunk is yours.** Committing by explicit path protects other
files, not their hunks inside that one. Chain the edit and the commit with `&&` or `set -e`, so a
failed edit cannot fall through to `git commit`.

Re-run the code path the fix touches against real production data and query the result back
(`.claude/rules/measurement.md`): a fetcher fix means re-run it for one symbol and `SELECT` the row
(non-NULL, finite), not just exit 0; a scoring change means before/after row counts moved as expected;
a freshness check must be shown firing red on a deliberately stale table.

## 6. Report

State explicitly, for each moving part: committed (commit hash), deployed (`pm_uptime` check
passed / process name), applied (migration confirmed in `information_schema`, if relevant),
live-verified (the specific query/re-run and what it showed). A "done" that skips any of these
four is not done — say which step was skipped and why, rather than rounding up to "deployed."
