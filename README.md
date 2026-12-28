# AlphaQuant Pro — Indian Stock Research and Decision Support

A local-first research and decision-support platform for NSE/BSE equities. It combines technical, fundamental, derivatives, macro and news data with models and outcome tracking. These tools do not establish profitable recommendations or automatic improvement; see [measurement guidance](.claude/rules/measurement.md) and [project context](CONTEXT.md).

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│  Data Sources                                                       │
│  MoneyControl · Trendlyne · ETnow · MarketsMojo · Yahoo Finance     │
│  NSE API · Finnhub · FinBERT NLP · LM Studio (local) or Gemini      │
└────────────────────────┬────────────────────────────────────────────┘
                         │ fetch + cache (Redis / in-memory)
                         ▼
┌─────────────────────────────────────────────────────────────────────┐
│  bharat-server  Express + tRPC (300+ procedures) · React frontend   │
│  :3000          WebSocket at /signals · BullMQ job scheduling       │
├─────────────────────────────────────────────────────────────────────┤
│  ml-api :8000       ML ensemble scoring, outcome resolution         │
│  chatbot :8001      LangGraph RAG agent · ChromaDB                  │
│  alphaquant-api     Backtesting, scoring, TV bridge, optimisation   │
│  :8002                                                               │
│  engine-worker      Ingestion Governor, MCP server & Engine Worker  │
│  :8005                                                               │
├─────────────────────────────────────────────────────────────────────┤
│  Signal Pipeline (Node)                                             │
│  technicalSignalsService → confluenceEngine → scoring_engine.py    │
│                                                                     │
│  ML Pipeline (Python; inventory: `npm run doc:numbers`)                 │
│  feature_engineering → regime_detector → ml_ensemble               │
│  outcome_resolver → performance_tracker → reward_engine            │
│  backtester (strategy_optimizer runs by hand only)                 │
│  → unified_ranker.py (canonical cross-source ranking)              │
├─────────────────────────────────────────────────────────────────────┤
│  bharat_alpha/  from-scratch self-grading rewrite (own README) — not    │
│  imported by anything above and not yet serving users                    │
└────────────────────────┬────────────────────────────────────────────┘
                         │ PostgreSQL/TimescaleDB (:5433) — the only DB
                         ▼
┌─────────────────────────────────────────────────────────────────────┐
│  Frontend  React 19 · Vite · TailwindCSS 4 · Recharts              │
│  One v1 shell (classic AppShell tab list) — former v2–v6 pages     │
│  folded in as components under src/components/v{2,4,5,6}/          │
└─────────────────────────────────────────────────────────────────────┘
```

The PM2 configuration (`ecosystem.config.cjs`) includes the services above, the Bharat Alpha
pre-open scheduler, and the `pg-backup-nightly` and `bqa-daily` scheduled jobs. Configuration
does not establish which processes are currently running. The earlier `greenfield/` and `bharatquant/` rebuilds were
removed 2026-10-03 (never wired in; recoverable from git history). `npm start` runs the 4 core
dev services directly without pm2.

See [Data Source Integration Guide](docs/DATA_SOURCE_INTEGRATION_GUIDE.md) for the reusable
provider catalog, endpoint families, identifier mappings, authentication, output ownership,
testing requirements, and known broken sources.

### Services

| pm2 name | Entry point | Port (env var) | Purpose |
|---|---|---|---|
| `bharat-server` | `server.ts` | 3000 (`PORT`) | tRPC API, React frontend, WebSocket at `/signals` |
| `ml-api` | `src/server/python_api.py` | 8000 (`PYTHON_API_PORT`) | ML ensemble scoring, outcome resolution (the DL endpoints remain but nothing calls them) |
| `chatbot` | `src/server/chatbot/app.py` | 8001 (`CHATBOT_PORT`) | LangGraph RAG agent, ChromaDB |
| `alphaquant-api` | `backend-python/main.py` | 8002 (`PYTHON_PORT`) | Backtesting, scoring, TV bridge, optimisation |
| `engine-worker` | `src/server/worker_service.py` | 8005 (`ENGINE_WORKER_PORT`) | Ingestion Governor, MCP server, Engine Worker |
| `bqa-scheduler` | `bharat_alpha/src/bharat_alpha/cli.py` | — | Bharat Alpha pre-open capture scheduler |

A change to server `.ts` or to a long-running Python service needs `pm2 restart <name>`. Python scripts that jobs
spawn are read fresh on every run. Browser files (`.tsx`, `.css`) go live through `npm run web:release` when `SERVE_FRONTEND=build` is set in `.env`; without it Vite serves them as soon as they are saved.

### Frontend — one v1 shell (2026-08-29 consolidation)

Every page renders through `V1Routes` inside the classic `AppShell`; `App.tsx` force-migrates any
stored `dashboardVersion` to `'v1'` on mount. The former v2/v4/v5/v6 pages weren't deleted — they
were folded in as ordinary components under `src/components/v{2,4,5,6}/` (e.g. v5's desk pages,
v6's Screener Browser / Portfolio Tracker, v4's `MarketCommandCenter`), given v1's page chrome via
`V1PageFrame`, and routed like any other v1 page. Old references to "six dashboards,"
`dashboardVersion` branching, or shell names (`V2AppShell`, `V6Shell`, …) predate this
consolidation and do not reflect the live app.

---

## Features

This section is an orientation to components, not a current production inventory or evidence
of predictive performance. Check the owning code, schedules and current ledger before relying
on a feature, probability, refresh interval or provider description.

### Signal Intelligence & Confluence Engine
- **Multi-screener confluence**: aggregates Trendlyne + MoneyControl + ETnow screeners, deduplicates correlated signals, scores by source/category caps with exponential decay
- **Consensus bonus**: grants extra score when Technical + Fundamental + Momentum + Delivery domains align
- **Confluence signals table**: ranked ELITE/STRONG/MODERATE/WEAK opportunities, refreshed every 30 min
- **Real-time WebSocket**: pushes new signals to connected clients

### Technical Analysis Engine
- **2000+ stocks scanned** every 30 minutes from 08:30 to 16:00 IST on weekdays, from stored daily bars, for EMA crossovers, RSI divergences, Bollinger Band squeezes, MACD signals, candlestick patterns
- **Multi-timeframe alignment**: 1D / 1W / 1M trend confirmation with MTF alignment score
- **Intraday setups**: a separate 15-minute pipeline runs during market hours
- **Win probability**: each signal scored by a stacking ensemble (`ml_ensemble.py`). It ranks weakly, is not a calibrated probability, and does not currently reach the published ranking
- **Regime-aware signals**: attaches current HMM market regime to every signal

### Market Regime Detector
- **5-state Gaussian HMM**: classifies market into BULL / SIDEWAYS / HIGH_VOL / BEAR / CRASH
- Trained on Nifty returns, volatility, VIX, FII flows, macro factors (US10Y, DXY, SP500)
- Updates daily (`regime_detector.py --mode update`); retrain yearly (`--mode train`)
- Stored in `market_regimes` table; used by scoring engine and signal labeling

### Feature Engineering Pipeline
- **ML-ready features** per symbol per day (the column list is `feature_store` in `db/schema.postgres.sql`): price returns, momentum, volatility, volume, FII/DII flows, fundamentals, macro indicators, sentiment, options data
- Publication lags against leakage: `DEEP_QUARTERLY_LAG_DAYS = 60` for quarterly fundamentals, `FII_LAG_DAYS = 1` for FII flows
- Values are stored raw (unscaled); a model that needs scaling does it itself
- Writes to `feature_store`; consumed by `ml_ensemble.py` (and the unscheduled `dl_engine.py` / `online_learner.py`)

### ML Continuous Learning Framework
- **Stacking Ensemble** (`ml_ensemble.py`): LightGBM + XGBoost + RandomForest + ExtraTrees + LogisticRegression (+ CatBoost when installed) with OOF stacking and calibrated probabilities
- **Online SGD** (`online_learner.py`): incremental `partial_fit` with 40% SGD / 60% ensemble blend, rolling 180-day window. Unscheduled since 2026-08-31 (live CV AUC 0.5017; nothing reads its output)
- **Deep Learning** (`dl_engine.py`, `dl_trainer.py`): LSTM-based sequence model, predicts prob_up_1d/5d/15d. Unscheduled since 2026-11-11 (no measured edge; manual runs only)
- **Outcome Resolver** (`outcome_resolver.py`): labels each signal WIN/LOSS/NEUTRAL/STOP_LOSS against OHLCV at 5-day and 15-day horizons
- **Performance Tracker** (`performance_tracker.py`): computes win rates, Sharpe, alpha vs Nifty; segments by signal_type / regime / sector / score_bucket
- **Reward Engine** (`reward_engine.py`): EMA-smoothed reward propagation updates `signal_type_weights`. `scoring_engine.py` reads them as a bounded multiplier; the technical score stopped reading them on 2026-12-22 (AF-20261221-14)
- **Strategy Optimizer** (`strategy_optimizer.py`): scipy `differential_evolution` on CATEGORY_WEIGHTS + SOURCE_WEIGHTS; persists to `app_settings`. Unscheduled since 2026-12-22 (AF-20261222-80): it rewrote live weights from past data with no forward test
- **Drift Detector** (`drift_detector.py`): monitors feature distribution shift; triggers retraining alerts

### Fundamental Analysis
- **Trendlyne**: DVM scores, SWOT, checklists, advanced technical metrics, sector rotation
- **MoneyControl**: SWOT, essentials, ratios, analyst ratings, earnings forecasts, price forecasts, consensus, OHLC, insights
- **Stock fundamentals**: P/E, P/B, ROE, debt-to-equity, operating margins, EPS growth, revenue growth, Piotroski F-score, earnings yield

### Derivatives (F&O) Intelligence
- **Options chain**: strike-level OI, IV, Greeks via NiftyTrader API
- **PCR scanner** (`pcr_fetcher.py`): daily Put/Call Ratio from NSE
- **F&O heatmaps**: Trendlyne FnO heatmap + MC FnO overview
- **Buildup analysis**: Long Buildup / Short Buildup / Long Unwinding / Short Covering
- **Bulk & block deals**: tracked in `block_deals` (NSE `block_deal_fetcher.py` + Tickertape `tickertape_deals_fetcher.py`, the latter carrying `pctTransacted` — % of float traded) — not the dead `bulk_deals` table, which has had no writer since 2026-05

### Sentiment & News
- **News ingestion**: corporate actions, earnings, order wins, macro events
- **FinBERT NLP** (`finbert_scorer.py`): sentiment polarity −1.0 to +1.0 with publisher quality-tier multiplier
- **Institutional flows** (`institutional_quant_engine.py`): FII/DII net flows, block deals, insider trades — on-demand only (not on any automatic schedule since 2026-08, see Python Scripts Reference below)
- **FII/DII fetcher** (`fii_dii_fetcher.py`): daily institutional data from NSE API

### Global Macro
- **`global_macro_fetcher.py`**: fetches US10Y, DXY, Crude, Gold, SP500, Nifty50 via yfinance into `macro_asset_prices`
- Macro features fed into feature store and regime detector

### NSE Stock Discovery
- **All active NSE equities with 60 or more observed sessions** (count: `SELECT count(*) FROM nse_stocks WHERE status='ACTIVE'`) with sector, industry, ISIN, market cap, P/E, dividend yield
- Full-text search, sector/industry cascading filters
- Card grid and tabular views

### Backtesting
- **`backtester.py`**: replays historical `technical_signals` against `stock_ohlcv` with stop-loss enforcement, equal-weight sizing, Nifty benchmark comparison
- **`backtest_optimizer.py`**: grid search for optimal backtest parameters. Unscheduled since 2026-12-22 (AF-20261222-80), manual only
- Results stored in `backtesting_runs` (equity curve, trade log, Sharpe, alpha)

### OHLCV Management
- **`backfill_ohlcv.py`**: gap-fill or full-backfill from Yahoo Finance
  - `--mode gap-fill --lookback 30`: fill recent gaps (weekly)
  - `--mode full`: complete historical backfill

### System Monitor (`/monitor`)
Visual dashboard for all Python pipeline scripts. Per-script status (Never / Running / OK / Stale / Failed), last-run time, key stats, and "Run Now" button. Auto-refreshes every 30 seconds.

Scripts tracked:

> The main jobs only, times in IST. `src/server/jobRegistry.ts` holds every job (its cron patterns are UTC) and wins over this table.

| Job | Schedule | Populates |
|---|---|---|
| Outcome Resolver | Weekdays 7:30 AM | `signal_outcomes` (1/5/15-session horizons) |
| DL Macro Fetch | Weekdays 8:00 AM | `macro_asset_prices` |
| Morning brief | Weekdays 8:20 AM | Telegram |
| Intraday bars, regime, intraday ranker | Every 15 min in session | `intraday_ohlcv`, `intraday_recommendations` |
| Stock/OHLCV Refresh | Weekdays 4:00 PM | `stock_ohlcv` |
| Official closing prices | Weekdays 4:40 PM | `stock_ohlcv`, from the closing file NSE publishes at about 4:33 PM |
| Stuck-signal resolver | Weekdays 4:55 PM | closes published `unified_signals` |
| Feature Engineering | Weekdays 5:00 PM | `feature_store` |
| Screener syncs | Weekdays from 6:00 PM | `*_screeners`, `*_screener_stocks` |
| **ML Daily Ops** | Weekdays 6:50 PM, about 3 hours | final-bar technical scan, flows, bhavcopy, ML scoring, accuracy reports and shadow tests |
| Stock Scoring, Quant Scoring | Weekdays 8:30 PM and 8:50 PM | `stock_scores`, `quant_scores` |
| Confluence Outcomes | Weekdays 9:10 PM | confluence-sourced `signal_outcomes` |
| Quant EOD Sync | Weekdays 10:00 PM | `proprietary_scores_history` |
| **Unified Ranker** | **Weekdays 10:30 PM**, after ML Daily Ops and Quant EOD Sync | `unified_recommendations` (canonical ranking) |
| Recommendations digest | Weekdays 10:40 PM | Telegram |
| Data-quality report | Daily 3:00 AM | Telegram |
| ML weekly data | Friday 11:30 PM | training inputs |
| Fundamentals Sync | Saturday 8:30 AM | `stock_fundamentals` |
| ML weekly retrain, backtest | Sunday 10:30 AM | `model_registry`, `backtesting_runs` |
| Mover Reverse-Engineering Study | Sunday 2:00 PM | `mover_study_results`, `docs/mover_study_report.md` |

**Holiday-aware scheduling.** On a mid-week NSE trading holiday (a weekday the exchange is shut —
not caught by cron's own day-of-week check), a dedicated `closed-day-early-batch` job runs the
critical daily pipeline early instead (~7:10 AM IST: Outcome Resolver → ML Daily Ops → Unified
Ranker), and every other job in the table above skips its normal run for that day — there is no
new market data to fetch or re-score, so running the full evening/night chain again would just
duplicate the same output. See `src/server/marketStatusService.ts`'s `isTradingHolidayToday()` /
`shouldSkipOnTradingHoliday()`. Weekends need no such handling — nearly every job above is already
weekday-only by cron pattern.

### Telegram Alerts
Set `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID` in `.env` to receive signal alerts in a Telegram chat. Also configurable via the platform's settings page.

### AlphaQuant MCP Server
Local stdio MCP server, `src/server/mcpServer.ts` (it has no port). Exposes tools: `get_market_dashboard`, `get_stock_profile`, `query_stocks_db`, `run_analytical_engine`, `search_codebase`, `get_db_schema`.

---

## Setup

### Prerequisites
- Node.js matching `package.json` engines: `^22.12.0`, `^24.0.0`, or `>=26.0.0` (CI runs 22; required by Vitest 5)
- Python 3.11+ with pip (production runs 3.11, CI runs 3.12; the pinned `numpy`/`scipy`/`scikit-learn` require 3.11)
- Redis (optional — falls back to in-memory cache + setInterval)

> **AI features use a local model by default (since 2026-12-14).** With no `GEMINI_API_KEY`, the chatbot and company
> profiles call LM Studio at `LM_STUDIO_BASE_URL`; with a key they call Gemini. If neither is available they fail
> with an error rather than inventing an answer. The Ollama and Claude paths were removed.

### 1. Clone and install dependencies

```bash
git clone https://github.com/kanchankapila/bharat-stock-intelligence
cd bharat-stock-intelligence

npm install
python -m pip install -r backend-python/requirements.txt
```

### 2. Configure environment

Create `.env` in the repo root (it is gitignored, so a fresh clone has none) with the keys below.

Minimum required to run (all others have safe defaults or are optional):

```env
POSTGRES_URL=postgresql://bharat:bharat@localhost:5433/bharat_intel
LM_STUDIO_BASE_URL=http://127.0.0.1:1234  # local model for the chatbot and profiles; or set GEMINI_API_KEY
PYTHON_PATH=/usr/bin/python3          # full path to Python binary
```

> **Postgres is the only database.** `USE_POSTGRES` and `DATABASE_URL` used to appear here and are
> no longer read by any real process (2026-08-15) — the dialect consults no environment variable
> at all. Setting them does nothing; omitting them breaks nothing. A bad `POSTGRES_URL` now fails
> loudly instead of silently answering from a stale local SQLite file.

Optional but recommended:

```env
FINNHUB_API_KEY=                      # Secondary live price source
TELEGRAM_BOT_TOKEN=                   # Signal alert notifications
TELEGRAM_CHAT_ID=
REDIS_HOST=localhost                  # BullMQ + distributed cache
```

### 3. Start the platform

```bash
npm start
```

Starts both Express tRPC server (port 3000) and Vite dev server.

- Web UI: http://localhost:3000
- tRPC API: http://localhost:3000/api/trpc
- WebSocket: ws://localhost:3000/signals

---

## Navigation Pages

> These routes are v1 — the only shell (the 2026-08-29 consolidation folded v2–v6 into
> components under `src/components/v{2,4,5,6}/`; see "Frontend — one v1 shell" above).

| Route | Page |
|---|---|
| `/dashboard` | Live market overview, indices, global markets |
| `/trade-cockpit` | Trade Decision Cockpit — signal confluence, entry/target/SL |
| `/top-rated` | Top-rated stocks by AI composite score |
| `/indices` | Nifty 50, Bank Nifty, Sensex detail pages |
| `/market-map` | Sector heatmap |
| `/screener` | NSE stock screener + discovery |
| `/fno-scanners` | F&O intelligence, options chain, buildup analysis |
| `/smart-money` | FII/DII flows, institutional data |
| `/trendlyne` | Trendlyne screeners and sector rotation |
| `/discover` | NSE stock discovery with filters |
| `/backtest` | Backtesting strategies |
| `/portfolio` | Portfolio analytics |
| `/watchlist` | Personal watchlist |
| `/signals` | Signal history and accuracy metrics |
| `/sentiment` | News sentiment, sector sentiment |
| `/economics` | Global macro indicators |
| `/strategy` | Strategy builder |
| `/monitor` | System Monitor — pipeline script status + manual triggers |
| `/todo` | Task list |

---

## Python Scripts Reference

> On the production host `python` means `backend-python/venv/Scripts/python.exe`; another interpreter has different
> library versions. These commands write to the database in `POSTGRES_URL`. Do not run one while its job is running.

### Daily (illustrative manual invocations — see the schedule table above for real auto-run times)

Most of the scripts below are auto-scheduled; check the table above for the time. Most of these (everything from `fii_dii_fetcher.py` through `ml_ensemble.py --score`) actually run as
steps inside `ml-daily-ops` at 6:50 PM IST, not standalone.

```bash
# Institutional flow data from NSE
python src/server/fii_dii_fetcher.py

# Put/Call ratios from NSE options data
python src/server/pcr_fetcher.py

# FinBERT sentiment scoring on today's news
python src/server/finbert_scorer.py --days 1

# Market regime detection (updates market_regimes table) — its own dedicated 4:45 PM IST job,
# not part of ml-daily-ops
python src/server/regime_detector.py --mode update

# Feature engineering — today-only fast mode (writes 1 row per symbol) — its own dedicated
# 5:00 PM IST job, not part of ml-daily-ops
python src/server/feature_engineering.py --date today

# Resolve signal outcomes at 1/5/15-day horizons
python src/server/outcome_resolver.py --horizon 1
python src/server/outcome_resolver.py --horizon 5
python src/server/outcome_resolver.py --horizon 15

# Compute win rates, Sharpe, alpha vs Nifty
python src/server/performance_tracker.py --horizon 5

# EMA reward propagation → signal_type_weights
python src/server/reward_engine.py

# ML ensemble win probability scoring on today's signals
python src/server/ml_ensemble.py --score

# Global macro data (US10Y, DXY, Crude, Gold, SP500)
python src/server/global_macro_fetcher.py
```

> `institutional_quant_engine.py` (block deals, insider trades) is **not** on any automatic
> schedule — it was retired as a nightly writer in 2026-08 because its full DELETE+re-INSERT into
> `quant_scores` was always clobbered a few hours later by `quantScoringService.ts`'s own upsert.
> Still reachable on-demand via the AlphaQuant MCP server's `run_analytical_engine` tool.

### Weekly (see the schedule table above)

```bash
# Retrain stacking ensemble (models listed under "ML Continuous Learning Framework")
python src/server/ml_ensemble.py --train --score

# Optimize CATEGORY_WEIGHTS + SOURCE_WEIGHTS via differential evolution — unscheduled since 2026-12-22, manual only
python src/server/strategy_optimizer.py

# OHLCV gap fill — 30-day lookback
python src/server/backfill_ohlcv.py --mode gap-fill --lookback 30

# Retrain online SGD learner (180-day rolling window) — unscheduled since 2026-08-31, manual only
python src/server/online_learner.py --window 180

# DL model retrain (uses feature_store) — unscheduled since 2026-11-11 (AF-20261111-01), manual only
python src/server/dl_trainer.py --trigger scheduled

# Drift detection + optional retraining trigger
python src/server/drift_detector.py
```

### Monthly / One-time

```bash
# Full historical backtest vs Nifty benchmark
python src/server/backtester.py --start 2023-01-01

# Grid search for optimal backtest parameters — unscheduled since 2026-12-22, manual only
python src/server/backtest_optimizer.py

# Full feature store bootstrap — all symbols, 504-day lookback (slow, ~60 min)
python src/server/feature_engineering.py

# HMM regime model retrain (once yearly or after major market regime change)
python src/server/regime_detector.py --mode train

# Sync full OHLCV history from scratch
python src/server/backfill_ohlcv.py --mode full

# NSE stock master sync
# Trigger via tRPC: syncNSEStocks
```

### Regime Detector operations

```bash
# Train new HMM model (run after major regime shift or yearly)
python src/server/regime_detector.py --mode train

# Update today's regime entry
python src/server/regime_detector.py --mode update

# Classify a specific date
python src/server/regime_detector.py --mode update --date 2026-01-15
```

### Feature Engineering operations

```bash
# Full backfill — all symbols, 504-day lookback
python src/server/feature_engineering.py

# Today-only fast mode (daily use)
python src/server/feature_engineering.py --date today

# Specific symbols only
python src/server/feature_engineering.py --symbols HDFCBANK INFY RELIANCE

# Custom lookback window
python src/server/feature_engineering.py --lookback 252
```

---

## Database Tables

> Re-derive the live table count from `db/schema.postgres.sql` or `information_schema`
> (never hand-quote a total — they drift; the old "~126 total" heading was already wrong).
> The trade-signal model was consolidated in the Phase-3 program: **four signal tables, and that's
> the ceiling** — `unified_signals`, `technical_signals`, `signal_outcomes`, `unified_signal_outcomes`
> — the legacy `signals` and `technical_analysis_signals` tables were dropped/folded in.
> `unified_recommendations` (from `unified_ranker.py`) is the canonical cross-source ranking;
> `stock_scores`/`quant_scores` are its component *inputs*, not duplicates. The table set has
> grown well past the original 67 as alt-data fetchers were added (delivery, insider, options OI,
> credit ratings, corporate calendar, market breadth, analyst estimates, MarketsMojo, F&O
> positioning, etc.); the groups below list the load-bearing core, not every table.

| Group | Tables |
|---|---|
| Core | `users`, `watchlist`, `nse_stocks`, `stock_ohlcv`, `stock_fundamentals` |
| Signals | `technical_signals`, `technical_scans`, `confluence_signals`, `unified_signals`, `unified_recommendations` |
| Outcomes | `signal_outcomes`, `unified_signal_outcomes`, `recommendation_log` |
| Screeners | `trendlyne_screeners`, `trendlyne_screener_stocks`, `moneycontrol_screeners`, `moneycontrol_screener_stocks`, `etnow_screeners`, `etnow_screener_stocks`, `screener_master`, `screener_reliability` |
| ML Models | `model_registry`, `feature_importance_log`, `feature_store`, `deep_learning_predictions`, `dl_model_performance` |
| ML Ops | `strategy_performance`, `screener_weight_history`, `backtesting_runs`, `signal_type_stats`, `signal_type_weights` |
| Market Data | `stock_scores`, `stock_factor_breakdown`, `quant_scores`, `market_regimes`, `market_sentiment_snapshots` |
| Macro | `macro_asset_prices`, `macro_indicators`, `fii_dii_flow` |
| Options / F&O | `stock_options_oi`, `intraday_ohlcv`, `stock_futures_oi_history` (long/short buildup, rollover, basis), `stock_futures_eod_history` / `stock_option_features_history` (exchange F&O bhavcopy, 2021+, nightly), `nse_participant_positions` (FII/DII/Pro/Client OI and volume), `nse_fo_ban_list` (F&O ban period) |
| News | `news_articles`, `news_sentiment_items` |
| Events | `block_deals`, `bulk_block_deals`, `insider_trades` |
| MarketsMojo | `marketsmojo_{technical,financials,fintrend,index,shareholding}_history` |
| Ops / Monitoring | `job_heartbeat`, `job_run_history`, `data_quality_results` |
| Config | `app_settings`, `_migrations` |

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 19, TypeScript, Vite 6, TailwindCSS 4, Recharts, Framer Motion, Lucide React |
| Backend | Express.js, tRPC, SuperJSON, React Query |
| Database | PostgreSQL + TimescaleDB (:5433) — the only database any **real process** talks to (`usePostgres()` reads no env var outside a test runner). `db/schema.postgres.sql`, regenerated from live via `npm run schema:regen`, is the schema to trust. `db.ts` has been deleted (`a2a20d2`); there is no SQLite schema file left to mis-read |
| Cache / Queue | Redis (ioredis) + BullMQ; in-memory + setInterval fallback |
| Auth | Email and password, accounts and sessions in Postgres; make an account with `npm run auth:user -- --admin` |
| AI | LM Studio (local model) or Google Gemini for the chatbot and company profiles; FinBERT for news sentiment |
| Python Engines | Pandas, NumPy, scikit-learn, SciPy, PyTorch, hmmlearn, ta, yfinance |

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `PORT` | `3000` | HTTP server port |
| `NODE_ENV` | `development` | `development` or `production` |
| `POSTGRES_URL` | `postgresql://bharat:bharat@localhost:5433/bharat_intel` | Postgres connection string |
| ~~`USE_POSTGRES`~~ | — | **Removed 2026-08-15.** Read by no real process. Survives only as a fixture selector inside pytest |
| ~~`DATABASE_URL`~~ | — | **Removed 2026-08-15.** The SQLite fallback it pointed at no longer exists |
| `REDIS_HOST` | `localhost` | Redis host |
| `REDIS_PORT` | `6379` | Redis port |
| `REDIS_PASSWORD` | — | Redis auth password |
| `PYTHON_API_PORT` | `8000` | `ml-api` service port |
| `CHATBOT_PORT` | `8001` | `chatbot` (LangGraph RAG) service port |
| `PYTHON_PORT` | `8002` | `alphaquant-api` service port |
| `ENGINE_WORKER_PORT` | `8005` | `engine-worker` service port |
| `LM_STUDIO_BASE_URL`, `LM_STUDIO_MODEL`, `LM_STUDIO_API_KEY` | — | Local model for the chatbot and company profiles when no Gemini key is set |
| `GEMINI_API_KEY` | — | Google Gemini API key; optional, used instead of LM Studio when set |
| `FINNHUB_API_KEY` | — | Secondary live price source |
| `TELEGRAM_BOT_TOKEN` | — | Telegram bot token for signal alerts |
| `TELEGRAM_CHAT_ID` | — | Telegram chat/channel ID |
| `PYTHON_PATH` | `python3` (Linux) / full path (Win) | Full Python binary path for BullMQ workers and Monitor |
| `ALPHAQUANT_URL` | `http://127.0.0.1:8002` | `alphaquant-api` base URL |
| `QUOTE_FETCH_TIMEOUT_MS` | `8000` | Yahoo Finance batch request timeout |
| `MAX_INDIVIDUAL_FALLBACKS` | `250` | Max symbols for individual fallback fetching |
| `LOG_LEVEL` | `info` | `info` or `debug` |
| `USE_FINBERT` | `true` | Enable FinBERT NLP engine |
| `TRENDLYNE_FETCH_INTERVAL_MS` | `43200000` | Screener sync interval (12h) |
| `TRENDLYNE_SCREENER_NAMES_INTERVAL_MS` | `86400000` | Screener name sync interval (24h) |
| `TRENDLYNE_BASE_DELAY_MS` | `500` | Base delay between Trendlyne requests |
| `TRENDLYNE_JITTER_PERCENT` | `15` | Random jitter % on Trendlyne delays |
| `TRENDLYNE_REQUEST_TIMEOUT_MS` | `30000` | Per-request timeout for Trendlyne |
