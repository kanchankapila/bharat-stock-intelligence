# Agent operations reference

Moved verbatim from CLAUDE.md on 2026-10-28 (CLAUDE.md keeps the rules most tasks need and points here).

## Hook enforcement

These are enforced by hooks in `.claude/settings.json`, not advisory: `verify-gate.mjs` (Stop) blocks finishing
if this session wrote `.ts`/`.py` (edit tool or shell, committed or not) and no matching run shows a pass in its output after the
last edit. For `.py` that run must name every test file that uses the changed module (or be a full run); vitest needs one full run,
after which a targeted re-run covers later edits. It also asks, once per write, for this session's own files to be pushed and in a pull
request, because CI runs the full Python suite only there (2026-12-28; until then a full local run was demanded). Saying "I ran pytest" does not count; `rules-pointer.mjs` / `env-guard.mjs` run on Edit/Write; `graphify-pointer.mjs`
enforces query-the-graph-first; `run-session-start.mjs` is the SessionStart entry. **A hook that cannot run is
indistinguishable from a pass** (exit 0, no output), so after changing one run `npx vitest run .claude/hooks`.
Any `*.sh` a hook calls must stay LF-only (`.gitattributes` pins it).

## Knowledge graph notes

Compare `graphify-out/GRAPH_REPORT.md`'s "Built from commit" with `git rev-parse HEAD` before trusting it; it is
usually behind. The tested Graphify 0.9.129 emits an aggregated `graph.html` community view even above the former
5,000-node cap; it is not the full node-level graph, so `query`/`path`/`explain` remain the interface.
`graphify-out/` is gitignored, so every machine builds its own. Install `graphifyy[sql]` in a dedicated user-level
virtual environment, not the application venv, then run `python -m graphify update .` with that environment's
interpreter. If the CLI has not created `graphify-out/.graphify_python`, point it at that interpreter so graph
queries use the same installation. A tree-sitter "syntax error" warning on a `.tsx` file is not a build error;
check it with the TypeScript compiler before acting on it.

## Services

Production pm2 runs six long-lived processes (`npm start` starts four of them in dev mode: all but `engine-worker` and `bqa-scheduler`). Server `.ts` is not
hot-reloaded: a change to one service is not live in another until that service restarts. Browser files follow `SERVE_FRONTEND` in `.env`:

- `SERVE_FRONTEND=build`: `bharat-server` serves `dist/`. `npm run web:release` type-checks, builds, opens the page in a browser and publishes; a failure
  leaves the live site alone. No restart needed. `npm run web:release -- --rollback` returns to the previous release.
- unset or `vite`: Vite serves the working tree, so a saved `.tsx` or `.css` is live at once, and one that fails to compile blanks the app for the user.

### Alerts and backup copy that survive this machine

All are off until set in `.env`. Treat the two URLs as passwords.

| Setting | Effect | Takes effect |
|---|---|---|
| `HEALTHCHECK_PLATFORM_URL` | `bharat-server` pings it every 5 minutes, or `<url>/fail` when the database does not answer. The outside service alerts when pings stop (sleep, power loss, pm2 down) | `bharat-server` restart |
| `HEALTHCHECK_BACKUP_URL` | `scripts/backup_pg.py` pings it after each backup, `<url>/fail` on a failure | re-register `pg-backup-nightly` from `ecosystem.config.cjs` (pm2 stores the environment) |
| `PG_BACKUP_COPY_DIR` | Each verified dump is copied to this existing folder and read back; the newest 3 are kept (`PG_BACKUP_COPY_RETENTION`) | same |

| pm2 name | Entry point | Port (env var) | Purpose |
|---|---|---|---|
| `bharat-server` | `server.ts` | 3000 (`PORT`) | tRPC API, React frontend, WebSocket at `/signals` |
| `ml-api` | `src/server/python_api.py` | 8000 (`PYTHON_API_PORT`) | Outcome resolution, pending-signal scoring; its `/api/train-dl` and `/api/infer-dl` routes remain but nothing schedules them since the DL retirement (AF-20261111-01) |
| `chatbot` | `src/server/chatbot/app.py` | 8001 (`CHATBOT_PORT`) | LangGraph RAG agent, ChromaDB |
| `alphaquant-api` | `backend-python/main.py` | 8002 (`PYTHON_PORT`) | Backtesting, scoring, TV bridge, optimisation |
| `engine-worker` | `src/server/worker_service.py` | 8005 | MCP tool dispatch + ingestion health/risk endpoints |
| `bqa-scheduler` | `bharat_alpha/src/bharat_alpha/cli.py preopen-scheduler` | none | Persistent Bharat Alpha pre-open scheduler |

`ecosystem.config.cjs` registers **8** pm2 apps: these six plus the `cron_restart` jobs `pg-backup-nightly` and
`bqa-daily` (the `bharat_alpha` daily run). A `cron_restart` app at `stopped`/`pid 0` looks identical whether idle
or dormant after a failed first launch — see `recurring-bugs.md`. `bharat_alpha/` is a from-scratch, self-grading
rewrite with its own README; the live app does not import it and it is not yet serving users, so editing it
changes nothing a user sees. The earlier `greenfield/` and `bharatquant/` rebuilds were removed 2026-10-03
(never wired in); a reference to either is stale and the code is in git history.

### Repairing a lost session

The watchdog sends "Last session's jobs were lost" on a weekend or market holiday when a critical weekday job has no
success for the last session. Nothing retries it: the weekend rule skips the make-up run.

1. Do not requeue the jobs. On a closed day a queued run stamps rows with today's date (AF-20261205-02).
2. Check that no training or repair is running. If only one job is named, run that job's script alone, with the date pinned as in step 3.
3. If `ml-daily-ops` never ran, copy `research/out/friday-rerun-20261220/rerun_1218.py` (kept on the production PC, not in git)
   and set `DAY` and `GRID`. It pins `LOGICAL_TRADING_DATE`, writes rollback files first and ends with the ranker.
4. Scoring skips rows that already have a probability. After repairing features, rescore the date with
   `research/out/friday-rerun-20261205/rescore_1204.py` as the pattern.
5. Read the rows back for that date; an exit code of 0 is not proof.

### macOS development box (AF-20261207-06)

The selected deployment host is Windows and CI is Linux; these are development notes, not Windows qualification.
Install application dependencies from `backend-python/requirements.txt` using the platform-appropriate torch build;
the untracked root requirements file is not the CI dependency authority.
- Configure a compatible PostgreSQL/TimescaleDB installation. This Mac uses port 5432; Windows Docker uses 5433.
  Keep UTC timestamp semantics consistent with CI. `PGTEST_DB` must name a separate, verified-empty test database:
  setting its port alone does not isolate tests. Never clear an existing database to pass the preflight.
- XGBoost/LightGBM may require Homebrew `libomp`. Configure Redis with the repository's authenticated,
  noeviction/AOF settings rather than an unauthenticated development default.
- AF-20261207-06 reproduced a duplicate OpenMP crash on one Apple Silicon environment. Its local workaround
  aligned torch's bundled runtime with Homebrew's after retaining the original library. This is package-specific
  environment repair, not a portable instruction to overwrite installed libraries. Reinstallation can undo it;
  reproduce the conflict and verify both import orders before applying any approved environment repair.
- Where GSSAPI-first connections cause the documented delay, `PGGSSENCMODE=disable` avoids that negotiation;
  this does not disable PostgreSQL TLS. Test helpers already default it (AF-20261208-07).
- The OpenBLAS cap tests inspect the actual NumPy backend. They skip only when it reports no OpenBLAS pool,
  rather than assuming every macOS wheel uses Accelerate.

## Layout

```
src/
  App.tsx            main app, layout + tab routing
  v1/V1Routes.tsx    the only route tree; renders every page
  components/        shared React components (components/v{2,4,5,6}/ are folded-in former-shell pages)
  services/          marketService (live prices), aiService (routes to gemini/bedrockService)
  lib/trpc.ts        tRPC client
  data/              stocklist.ts (provider mappings, mirror of `nse_stocks`) · nseStocks.ts (2000+ NSE master)
src/server/
  router.ts          pure mergeRouters of routers/*.ts — procedures live in routers/
  dbAsync.ts         → pgClient.ts   the Postgres facade
  queues.ts          BullMQ definitions + cron schedules (jobs/*.jobs.ts, jobRegistry.ts)
  cacheService.ts    Redis → in-memory fallback
  dataQualityChecks.ts   freshness/coverage checks, daily cron + Telegram
  *.py               fetchers + ML engines/backfills — canonical ranker is unified_ranker.py
db/schema.postgres.sql   schema of record, generated from live (`npm run schema:drift`)
```

Component, procedure and table inventories are deliberately **not** listed — they rot. Grep the source.
v1 (`src/v1/V1Routes.tsx`) is the only legacy route tree. A reference to "six dashboards", `dashboardVersion` or a shell
name (`V2AppShell`, `V6Shell`) is stale; a fix lands in v1 or it does not ship. A second, newer terminal, TALA
(`src/tala/`, mounted at `/tala/*` in `src/main.tsx`), also exists. The v7 Pro pages were retired at the user's
direction (AF-20261027-08, superseding the 2026-10-25 retention); `/v7-*` URLs only redirect to their v1 pages.
Do not add another surface. **Before editing a component, confirm a
route renders it** (grep its import): on 2026-10-08 honesty fixes landed in `BuyRecommendationsPage`, a page nothing imported, so no
user could see them (the page was deleted in `7f46be58`).

## Architecture facts that constrain changes

- **Canonical ranking is `unified_recommendations`** (`unified_ranker.py`). `stock_scores` and `quant_scores`
  are its *inputs*. Never write a parallel "final" score. Details: `scoring-authority.md`.
- **Four signal tables, and that is the ceiling**: `unified_signals`, `technical_signals`, `signal_outcomes`,
  `unified_signal_outcomes`. Do not add a fifth; the merges you might consider were investigated and rejected.
- **NSE symbol is the only canonical identifier.** Every provider id derives from it, never the reverse, and is never constructed by convention.
- **Postgres/TimescaleDB (`:5433`) is the ONLY database** — no SQLite path exists in any `.ts` or `.py`.
  Several tables are compressed hypertables where a predicate-wide `UPDATE`/`ADD CONSTRAINT` fails or destroys compression.
  - TypeScript: `vitest`'s `unit` project runs against a private throwaway schema built from `db/schema.postgres.sql`;
    its `live` project talks to real production on purpose.
  - Python tests use `pg_memory_conn()` (`src/server/pg_test_support.py`) as the 1:1 replacement for an in-memory
    connection, `pg_conn` (empty schema) or `pg_db_conn` (full production schema); `conftest.py` is at `src/server/conftest.py`.
    Never add a `sqlite3.connect`.
  - **Test against an EMPTY database before believing a test passes**: a developer's Postgres IS production, and a table a
    fixture forgot silently resolves to the real one. `PGTEST_DB=<empty db> pytest ...` is the check.
- **Measured state of the edge**: the ranker has no demonstrated forward-return edge and most factors tested are
  null-to-negative. Read `measurement.md` before proposing any reweighting — it is very likely the wrong fix.
- **Restart-orphaned jobs are auto-requeued**: `reclaimStaleActiveJobs` → `requeueOrphanedJob` fails a job left `active`
  by a dead worker and queues a guarded make-up (skipped if the regular slot fires within 90 min or one is pending; orphans
  older than 48h are alert-only). On boot look for `orphanRequeue: true` / `isCatchup: true` before assuming a long `active` job is lost.
