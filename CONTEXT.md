# Project Context — Bharat Stock Intelligence

Orientation for engineers and AI assistants working in this repository. This file explains the
product goal, the live system shape, and the principles changes must preserve. `CLAUDE.md` and
`AGENTS.md` are the operating manuals for detailed rules, workflows, and verification gates;
follow them rather than copying their volatile inventories here.

## Product Goal
Bharat Stock Intelligence (also branded AlphaQuant Pro in the README) is an Indian equity
(NSE/BSE) research and decision-support platform. It brings fragmented market, company, derivatives,
macro, screener, and news data into one system, applies analytical and statistical models, and
surfaces stock research, signals, rankings, and portfolio/risk views through the application and
its connected services.

The product is being built to make that research more dependable and useful over time: data should
be traceable and timely, outputs should carry their horizon and evidence, and model or scoring
changes should earn trust through out-of-sample and cost-aware measurement. The platform contains
outcome tracking, backtesting, and model-training workflows; their existence is infrastructure for
learning and evaluation, not proof that recommendations are profitable or that the system improves
automatically.

Treat displayed recommendations as decision-support outputs, not guaranteed returns or evidence
that a trade was executed. Separate what the code currently does from what the product is intended
to achieve.

## Live System Shape

The code descriptions below are orientation, not a production readback. Inspect the current writer and gates, and query the relevant production batch before asserting what actually contributed to a live run.

The main flow is:

```text
External data providers
  -> Python fetchers and TypeScript services, run directly or by BullMQ jobs
  -> PostgreSQL/TimescaleDB
  -> feature construction and domain engines (technical, fundamental, derivatives, macro,
     screeners, sentiment, ML/DL, and related research systems)
  -> component scores and signals
  -> unified_ranker.py -> unified_recommendations
  -> Express/tRPC APIs and WebSocket -> the React application, Telegram, and chatbot surfaces
```

Daily signal lifecycle, IST weekdays (key times re-checked 2026-12-21, 16:40 and 16:55 on 2026-12-28; crons in `jobSchedules.ts` are UTC and win
over this summary):

- **08:30-16:00 `technical-scan`, every 30 min.** It reads stored daily bars only, so an in-session scan
  re-scans the last completed session. Rows are dated by the bar they were computed from
  (`resolveScanDate`), never the wall clock (AF-20261112-01).
- **16:00** `stock-refresh` (`refresh-all-daily`) writes the day's EOD bar (Yahoo); **16:40**
  `ohlcv-official-close` replaces those closes with NSE's official ones (AF-20261228-09); **16:55** `stuck-signal-resolver` (`signal_lifecycle.py`) closes published `unified_signals` (target/stop/time);
  same-day exits stay provisional until `intraday_day_check.py` settles them on the checked bars at about 19:30.
- **18:50 `ml-daily-ops` (the core run):** everything a score, a model or the ranking reads: pattern scan on the day's final bar, then the full technical grid
  (recomputes any same-date row built on an older bar), enrichers, 19:48 bhavcopy reconcile, ~21:30 ML
  scoring, high-flyer retrospective + Signal Accuracy digest.
- **When it ends, `ml-nightly-extras`** (22 steps, about an hour): the paper book, scorecards and
  pre-registered shadows first, then page data and vendor archives. The ranking neither reads nor waits for
  it (`docs/audits/2026-12-24-nightly-steps.md`).
- **22:00 `quant-eod-sync`** (~23 min).
- **22:30 `unified-ranker`** waits up to 40 min for today's run of the six jobs it reads (`RANKER_UPSTREAM`
  in `rankerReadiness.ts`), then ranks. `computed_at` is the session the ranking is FOR, `generated_at` when
  it was produced. `valid_until`: INTRADAY = that session's 15:30 close, SWING = 5 sessions, POSITIONAL =
  15, counting the entry session as the first.
- **22:40** `recommendations-digest` waits up to 75 min for a ranking generated today. **08:20** morning
  brief re-sends the same ranking (nothing re-ranks overnight) with last session's graded scorecard; it
  keeps the unified INTRADAY picks, which are for that session.
- `confluence-compute` runs every 30 min 06:00-07:30 and 17:00-23:30; its trade levels anchor on the
  latest stored close. **07:30** `outcome-resolver` (moved from 09:30 on 2026-11-19, AF-20261119-18, off the
  opening range) grades with next-open entry and horizons in sessions.
- **In session, every 15 min (09:15-15:30):** the intraday pipeline (regime nowcast, PCR/GEX, intraday
  ranker) and, after it, the plan guard (`planGuard.ts` / `planGuardAlerts.ts`, AF-20261119-21): each
  published TOP Buy is checked against the session it was published for (gap below stop, stop/target
  touched, opened above the entry zone and never came back) plus high-impact bearish news since
  publication; shown on Alpha's full ranking and sent once per day per state to Telegram. Display and alerts only;
  nothing re-ranks in session. Live quotes refresh every 5 min (`liveQuotes.ts` is the one reader).
- **Inside `ml-daily-ops`, after the bhavcopy step:** exchange F&O files (`nse_fo_bhav_history_fetcher.py
  --days-back 10`, participant-wise OI/volume and the F&O ban list via `nse_fo_market_positioning_fetcher.py`,
  AF-20261119-19). **19:15** Trendlyne daily metrics (moved from 10:00, AF-20261119-22). **21:35**
  results filings, then the earnings beat/miss refresh for names that reported in the last 3 days.
- Known gap, recorded not fixed: the 17:00 `dl-feature-refresh` builds the latest `feature_store` row
  before its flow inputs land (AF-20261112-09); no effect on the blend while ML is gated out.

`unified_ranker.py` stores eight engine slots. The base weights for `ml`, `confluence` and
`technical` are non-zero in every regime; the runtime edge gate can reduce an engine's actual
contribution further. `breakout`, `screener`, `cs`, `dl` and `smart_money` have weight 0.0 in every
regime (`REGIME_WEIGHTS`; `breakout` was zeroed after a realised-return replay on 2026-10-26,
and `dl` was paused by user decision 2026-09-13, then had its inference and retraining retired
2026-11-11, AF-20261111-01). Their keys and reporting columns remain for telemetry; `dl_score` is no
longer refreshed. Read the current weights and gates from the code before relying on this dated summary.

Dated readback, 2026-12-21: `ml` does not reach the blend. Its `ml_score` has had a daily standard
deviation of 0.01-0.04 against the 3.0 floor in `ZERO_DISPERSION_MIN_SD_BY_ENGINE`, so
`drop_zero_dispersion_engines` removes it and no row has `engine_coverage_count` above 2. The published
score is confluence plus technical only. The number of Buys also moves with the regime label, which can
change several times in a fortnight.

`position_size_pct` is not a function of the blended score. It is the larger of an ML bet and a breakout
bet, divided by volatility, then capped, and the breakout engine behind it has zero weight in the blend.
It is unvalidated and the API returns it as null; do not read a size as conviction.

The served table covers a **core universe of about 950 names** (`src/server/core_universe.py`,
AF-20261220-01): median traded value of Rs 5 cr a day or more, price of Rs 15 or more, not on ASM or GSM,
plus held names. `unified_recommendations_history` keeps every ranked name and is the table to grade on.

**Shortlist** (AF-20261231-03): at most 10 swing and positional Buys taken from the canonical ranking, the same on the home page,
Alpha, Best Picks, the evening message and the morning brief. It is a selection, not another score. `shortlist.py` decides who joins and
leaves, once per session, right after `unified_ranker.py`; `shortlist.ts` `fetchShortlist` is the only reader. A stock stays until its stop,
its target or its last session. Nightly it is graded beside the average stock and 1,000 random lists under a frozen protocol
(`docs/audits/2026-12-31-shortlist-preregistration.md`): change no rule before the halfway check.

Outcome resolution, backtests, model evaluation, and monitoring provide feedback for research and
operations. Do not assume every source follows this exact path or that a feedback loop is
autonomous; inspect the relevant writer, consumer, and job before changing one.

This checkout currently has 101 Python `*_fetcher.py` modules and 78 `JOB_REGISTRY` entries
(checked by `npm run doc:numbers:check`). These are inventory snapshots, not targets or enduring truths; rerun
`npm run doc:numbers` and `npm run doc:numbers:check` before quoting or updating them.

### Main Ownership Boundaries
- `server.ts` and `src/server/routers/`: Express/tRPC API; `src/server/router.ts` merges the domain
  routers.
- `src/server/queues.ts` and `src/server/jobs/`: BullMQ queues, schedules, and job registrations.
- `src/server/`: Python data fetchers, scoring and ML/DL engines, outcome resolution, and shared
  server services.
- `src/data/` and `src/server/stockMapping.ts`: canonical stock universe and provider-symbol maps.
- `src/App.tsx`, `src/v1/V1Routes.tsx`, and `src/components/`: the live React application. There is
  one active v1 route tree; former-version components may remain under `src/components/v*/` but are
  rendered as ordinary v1 components.
- `db/schema.postgres.sql`: checked-in PostgreSQL schema reference.

`bharat_alpha/` is a from-scratch, point-in-time, self-grading rewrite the live application does not import;
its README explains the design and why it is not yet serving users, and a change there does not change the
running product. (Two earlier rebuilds, `greenfield/` and `bharatquant/`, were never wired in and were removed
2026-10-03; any reference to them is stale.)

## Measured State Of The Edge
**No output of this platform has a demonstrated edge that a cash investor can hold after costs.** Read
2026-12-21: `unified_score` orders next returns slightly (rank IC +0.021 at 1 session, +0.046 at 5), but the
longer horizons rest on only 2.7-14.2 effective dates, and published Buys have done about as well as a
random liquid pick once 0.50% a round trip is charged. Longer history (2021-2026) shows the rebuildable
part of the ranker near zero outside rising markets, and most published factors tested here are null,
inverted or smaller than their own trading cost.

**What is shown and how it is judged (owner, 2027-01-01, AF-20270101-01).** Pages and messages show plans of days and weeks only. Same-day calls are recorded and graded
but never listed, and pages say there are no long-term picks. A Buy is judged over its own plan (5 or 15 sessions) by average money made or lost after costs beside random
stocks on the same days; win rate comes second.

A realistic goal is a rank IC of roughly 0.02-0.05 that holds out of sample, on liquid names, with turnover
low enough to keep it. That is a modest edge, not high accuracy, and part of the system's job is not
presenting an unproven ranking as trustworthy. `.claude/rules/measurement.md` has the current readings, the
evidence a claim needs and the ideas already tested. Read it before proposing any reweighting, which is
usually the wrong fix.

What exists today is disclosure, not refusal: the Alpha banner (`src/components/AlphaHonesty.tsx`, `src/lib/callState.ts`),
the "Unproven ranking" badge on `src/components/HighConvictionPage.tsx` and the forward-test line in the morning brief
(`src/server/morningBrief.ts`) label the list as unvalidated while still showing it. The only suppression is the
intraday engine's emission gate, and "NO TRADE TODAY" means the ranking produced no picks, not that the
edge is unproven. An "honest refusal engine" (watch-list, no calls) appears only as an open decision in
`docs/superpowers/specs/2026-10-19-full-data-honest-recommendations-design.md`; no code implements it.

Learning from misses is a gated loop, not automatic reweighting: each published Buy is graded net of cost
against its own session's universe, every miss gets one cause (`call_attribution.py`), and challenger blends
(including weights learned from realised IC) are tested against the published ranking by
`ranker_challenger_gate.py`, which only proposes. Promotion is an owner decision; the steps are in
`.claude/rules/scoring-authority.md`.

## Contracts To Preserve
- **Semantics are contracts, not scoring authority:** `src/server/ontology/definitions/`
  authors data grain, units, timing, label/leakage restrictions and physical bindings.
  `semantic_contracts.py` materializes those definitions; `semantic_evidence.py` records
  evidence, quality state and producer watermarks alongside canonical decisions.
  Static ontology verification is database-independent; live coverage is specific to the
  configured target and does not establish completeness or predictive value. See
  `docs/market-semantic-layer.md` for Windows and Unix build/verification commands.
  These metadata do not automatically certify every model input, change ranker scores or
  replace provider resolvers. Missing evidence and unpublished upstream completeness remain
  unknown. Web terminology and extracted strategy/causal claims are sourced research context,
  never measured edge or permission to promote a model.
- **One database:** PostgreSQL/TimescaleDB is the production database. Do not add a SQLite runtime
  path; Python tests use the explicit PostgreSQL test helpers described in `CLAUDE.md`.
- **One stock identity:** the NSE symbol is canonical. Provider identifiers map from it and must
  never be used to invent or reverse-engineer the canonical symbol.
- **One canonical cross-source ranking:** `unified_recommendations`, written by
  `src/server/unified_ranker.py`, is the final ranking surface. `stock_scores` and `quant_scores`
  are component inputs, not parallel final recommendations. New scoring work should feed the
  existing authority rather than create a competing final score or UI read path.
- **Keep signal storage bounded:** the signal-table design has an explicit ceiling. Read
  `.claude/rules/scoring-authority.md` before changing signal writers, outcome schemas, or consumers;
  do not add another signal table or merge existing tables based only on naming similarity.
- **Preserve time and information boundaries:** use the repository's logical trading-date helpers
  (`as_of.logical_trading_date()`, never `date.today()` — post-close jobs routinely finish after IST
  midnight), respect exchange calendars and source availability, and prevent future information from
  leaking into historical features or evaluations. A missing or stale value is not automatically zero.
  Cron expressions in `jobSchedules.ts` are **UTC** (IST = UTC+5:30).
- **Do not re-merge deliberately separated jobs, or revive retired ones without evidence:** the DL
  retrain (`dl-retrain-weekly`) ran on a different day from `ml-weekly-retrain` because together they
  exhausted host memory. DL inference and retraining were retired on 2026-11-11 (AF-20261111-01):
  `dl_score` has no forward edge in any role, so do not reschedule them without a new measurement.
- **Do not promote complexity as evidence:** a model score, rank correlation, hit rate, or passing
  unit test alone does not establish a tradable edge. Check the dated measurement guidance and use
  appropriate out-of-sample, liquidity, turnover, and transaction-cost evidence before changing
  score weights or describing predictive performance.

## Working Agreement For AI Assistants
1. Establish whether a statement is **current behavior**, **product intent**, or a **dated finding**.
   Inspect the owning code and its tests for behavior; use docs and the knowledge graph to navigate,
   not as substitutes for current source or live data.
2. Trace a change through its writer, stored data, readers, and scheduled/runtime path. A successful
   function or test does not by itself prove the production workflow writes and consumes correct
   rows.
3. Preserve the contracts above, prefer the smallest change within the owning module, and add a
   focused regression test for behavior changes. Run the checks required by `CLAUDE.md`.
4. Never invent counts, live status, model accuracy, coverage, or causal explanations. Re-derive
   mutable facts from their current source, and attach a date and method to any measurement you
   report.
5. For data-source work, follow `.claude/rules/data-sources.md` before declaring a provider dead or
   adding a fetcher. For unresolved bugs and follow-ups, use `docs/audit-findings.md`, the single
   findings tracker.

## Sources Of Truth
| Question | Start here |
|---|---|
| Repository rules and definition of done | `CLAUDE.md`, `AGENTS.md` |
| Current UI routes and pages | `src/v1/V1Routes.tsx`, `src/App.tsx` |
| Current API surface | `src/server/router.ts`, `src/server/routers/` |
| Job schedules and runtime behavior | `src/server/jobSchedules.ts` (every job's time), `src/server/queues.ts`, `src/server/jobs/`, `src/server/jobRegistry.ts` |
| Database schema and drift | `db/schema.postgres.sql`, `npm run schema:drift` |
| Stock identity and provider mapping | `nse_stocks` and `stock_master` production readbacks alongside `src/data/stocklist.ts` and `src/server/stockMapping.ts`; verify the specific mapping |
| Canonical scoring and signal contracts | `.claude/rules/scoring-authority.md`, `src/server/unified_ranker.py` |
| Measurement interpretation | `.claude/rules/measurement.md` and `docs/measurement-history.md` for dated evidence and corrections; rerun the relevant measurement for a current claim |
| Data freshness and quality checks | `src/server/dataQualityChecks.ts` |
| Data-source onboarding and endpoint discovery | `.claude/rules/data-sources.md`, `DATA_FETCHING_GUIDE.md` (how-to call endpoints), `docs/DATA_SOURCE_INTEGRATION_GUIDE.md` (in-repo catalog), `docs/INGESTION_PIPELINE.md` (per-fetcher run/ops) |
| Open findings | `docs/audit-findings.md` |
| Historical decisions | `docs/session-log.md` (search for a specific date/topic; do not load the whole file) |

For read-only production SQL, use `scripts/sql.py` as documented in `CLAUDE.md`. For a consolidated
health check, use the `repo-doctor` skill. A code change is not deployed merely because it is
committed; deployment and live verification are described in `CLAUDE.md` and the
`deploy-and-verify` skill.
