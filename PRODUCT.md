# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Primary user:** A solo Indian equity trader and researcher using the platform for EOD/pre-market preparation and intraday monitoring across NSE/BSE stocks.
- **Jobs to be done:**
  - Review the daily ranked list of about 950 liquid names (`unified_recommendations`), trade levels (entry zone, stop, targets), and intraday plan-guard alerts (`planGuard.ts`).
  - Research individual NSE stocks across technicals, fundamentals, derivatives (F&O, PCR/GEX), institutional/smart-money flows, sector breadth, earnings, and news.
  - Run screeners, backtests, portfolio/risk checks, and model/signal outcome evaluations without treating unvalidated scores as guaranteed alpha.

## Product Purpose

Bharat Stock Intelligence consolidates fragmented Indian market data (equities, F&O, macro, screeners, news, and filings) into one analytical and decision-support platform. The goal is recommendations for three horizons (intraday, short term, long term). Today it shows plans of days and weeks only: same-day calls are recorded but not shown, and there are no long-term picks (owner, 2027-01-01). It compares each recommendation with what happened, and learns from the misses. Success means timely, traceable data, clear horizon and evidence disclosure on every output, and honest out-of-sample, cost-aware evaluation of model and scoring changes.

## Positioning

Unlike opaque signal terminals that hide model uncertainty, Bharat Stock Intelligence pairs a unified multi-engine ranking surface (`unified_recommendations`) with explicit edge-honesty disclosures (`AlphaHonesty`, "Unproven ranking" badges, net-of-cost grading, and `call_attribution.py` miss attribution), treating recommendations as decision-support infrastructure rather than executed trades or guaranteed returns.

## Operating Context

- **Session cadence (IST):**
  - Pre-market / morning brief (`08:20` IST) and EOD pipeline (`18:50`–`22:40` IST) for daily bar refresh, technical/pattern scans, F&O positioning, and `unified-ranker` publication.
  - Intraday monitoring (`09:15`–`15:30` IST) for 15-minute regime/PCR/GEX updates, 5-minute live quote refreshes, and plan-guard checks on published TOP Buys.
- **Surfaces:** React 19 web application (`src/v1/V1Routes.tsx`, `src/App.tsx`), Telegram alerts/digests, and Python chatbot (`src/server/chatbot/app.py`).
- **Device footprint:** Equal priority across desktop and mobile web.

## Capabilities and Constraints

- **Core capabilities:** Unified stock ranking, intraday & swing/positional trade plans, plan-guard alerts, live & EOD screeners, F&O & options desks, sector heatmaps/breadth, portfolio & risk analytics, backtesting, outcome resolution, and system/job monitoring.
- **Canonical identity & authority:**
  - NSE symbol is the single canonical stock identity (`nse_stocks`, `src/server/stockMapping.ts`); provider IDs map from it and never invent symbols.
  - `unified_recommendations` (written by `src/server/unified_ranker.py`) is the single canonical cross-source ranking surface; `stock_scores` and `quant_scores` are component inputs only.
- **Data & temporal integrity:**
  - PostgreSQL/TimescaleDB is the single production database.
  - Logical trading-date helpers (`as_of.logical_trading_date()`) govern date attribution; missing/stale values are never silently coerced to zero.
  - `dl_score` inference and retraining are retired (no forward edge); `bharat_alpha/` is a separate non-serving rewrite.
- **Honest disclosure constraint:** Displayed recommendations are decision-support outputs, not guaranteed returns or proof of trade execution. Unproven rankings must remain clearly labeled (`AlphaHonesty`).

## Brand Commitments

- **Product name:** Bharat Stock Intelligence
- **UI brand:** AlphaQuant Pro

## Evidence on Hand

- **Live UI & routes:** `src/v1/V1Routes.tsx`, `src/components/`, `src/styles/v6-theme.css`
- **Product & system contracts:** `CONTEXT.md`, `CLAUDE.md`, `AGENTS.md`, `.claude/rules/scoring-authority.md`, `.claude/rules/measurement.md`
- **Active data & pipeline:** current inventory counts are in `CONTEXT.md` (checked by `npm run doc:numbers:check`), PostgreSQL schema in `db/schema.postgres.sql`
- **Absences not to fabricate:** No external user testimonials, pricing tiers, or proven live-trading profitability claims exist; current measured edge in `.claude/rules/measurement.md` shows no proven edge after costs and must not be overstated.

## Product Principles

1. **Traceability over opacity:** Every score, pick, and metric should trace back to its source, timestamp/session date, and horizon.
2. **Honesty over hype:** Disclose unproven edge, regime/dispersion gating, and net-of-cost outcomes plainly rather than presenting unvalidated signals as high-conviction alpha.
3. **One canonical truth:** Preserve single authorities for stock identity (NSE symbol), final ranking (`unified_recommendations`), and live quotes (`liveQuotes.ts`).
4. **Equal desktop and mobile utility:** Critical research, picks, and intraday monitoring workflows must work cleanly on both desktop workstations and mobile viewports.

## Accessibility & Inclusion

- Equal priority across desktop and mobile web viewports; interactive tables, charts, and decision cockpits must remain legible and operable on small screens as well as wide monitors.
- No formal WCAG certification target has been established yet (open decision).
