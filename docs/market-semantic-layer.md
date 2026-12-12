# Market semantic layer: operator runbook

> This is an implementation snapshot. Check the current migrations, writers, readers, and production schema before treating the described objects or workflows as live.

## What is implemented

The repository now has a PostgreSQL-first semantic control plane:

- `src/server/ontology/` is the authored T-box ontology and physical data-card layer.
- `market_data_contract` and `semantic_feature_definition` are executable, versioned contracts.
- `market_issuer`, `market_instrument`, `market_listing`, `market_identifier`, and
  `market_identifier_gap` provide conservative issuer/instrument/listing identity.
- `market_graph_node` and `market_graph_edge` provide a small bitemporal instance graph.
- `market_evidence`, `market_claim`, and `market_claim_evidence` separate source material from
  claims and claim support.
- `market_decision_event`, `market_decision_evidence`, and `market_decision_outcome` record the
  decision contract and realized outcomes.
- `market_data_watermark` records producer-published completeness, not just freshness.
- `unified_ranker.py` emits an evidence bundle additively after the canonical ranking write.
- `/mcp/decision-tools` is a read-only decision-agent surface; operational fetcher, backtest, and
  agent-execution tools remain on the operations surface.
- The chatbot receives ontology context and abstains when verified data is insufficient.

The layer does **not** treat `unified_score`, a vector similarity, vendor sentiment, or generated
`trade_reasoning` as a calibrated probability or independent proof. PostgreSQL remains the system
of record; the graph is a typed projection.

### Collected data: role before use

| Data family | Correct role | Required boundary |
|---|---|---|
| OHLCV and corporate actions | Observed prices, entry/exit substrate and price-derived features | Canonical NSE identity, per-row adjustment basis, suspect-bar exclusion and completed-bar availability |
| Filing financials and vendor fundamentals | Dated issuer facts and separately identified vendor estimates | Preserve reporting period, consolidation basis, units, filing/source identity and first availability; current snapshots are not historical PIT facts |
| Delivery, F&O positioning and option chains | Ownership/positioning proxies and market-risk context | Respect publication lag, contract/expiry grain and observation time; insufficient-history defaults are not measured ranks |
| Screeners and news | Candidate membership, provider opinion and source-backed claims | A semantic bullish label is not forward-return evidence; overlapping providers are not independent votes |
| Technical and quant scores | Derived component inputs and research diagnostics | Keep producer, scale, horizon and recipe; `stock_scores` is a screener/news composite, not a pure fundamental observation |
| ML probabilities | Model output subject to artifact, feature-contract, calibration and edge qualification | Missing features must not become silent zero inputs; raw dispersion does not override a no-trust gate |
| Canonical recommendations and published plans | Decision-support output, with frozen generation and executable-entry context | Daily authority remains `unified_recommendations`; intraday ranking is a separate session product, not another daily final score |
| Outcomes and attribution | Labels and research feedback | Never direct model inputs; preserve label definition, horizon, entry convention, costs and untouched holdout |

These are usage boundaries, not a claim that every stored column already meets them. The authored
cards identify concrete writers and caveats; an undocumented unit, derivation or availability
remains uncertified rather than receiving an invented predictive interpretation.

## Portable builds and target-specific verification

Authored definitions are versioned source, not a discovery dump from whichever database is
nearby. Static generation is designed to be independent of host paths and database contents;
the Windows runtime still needs its own verification, tracked in AF-20261208-10.
Do not regenerate contracts from sampled rows or replace production coverage with a Mac
snapshot. A larger database does not require loading its OHLCV, feature history or news
into memory to build the ontology.

Run these commands from the **repository root**, using its installed Python environment.
Database commands use the configured target; do not assume the same port on every host
(the current Mac installation uses 5432, the Windows installation uses 5433). Never put
credentials in reports or commit them.

### Windows PowerShell

```powershell
$py = Join-Path (Get-Location) 'backend-python/venv/Scripts/python.exe'
$env:PYTHONPATH = Join-Path (Get-Location) 'src/server'
$out = Join-Path $env:TEMP 'bsi-ontology'
& $py -m ontology verify
if ($LASTEXITCODE -ne 0) { throw 'Ontology verification failed' }
& $py -m ontology build --no-store --out "$out"
if ($LASTEXITCODE -ne 0) { throw 'Static ontology build failed' }
```

### macOS/Linux

```bash
export PYTHONPATH="$PWD/src/server"
backend-python/venv/bin/python -m ontology verify &&
backend-python/venv/bin/python -m ontology build --no-store --out "${TMPDIR:-/tmp}/bsi-ontology"
```

`build --no-store` is offline unless `--coverage` or `--fresh` is explicitly supplied.
Artifacts use UTF-8/LF, and paths with spaces are supported. A static manifest says
`not-requested` for coverage; that is not a database-health verdict. Exporting into a directory
removes an older `coverage.json` when no new report was requested, so use a separate directory
for target observations you want to retain.

### Deployment order

1. Apply the additive migration, if needed, with the normal migration runner against the
   intended configured target:

   ```powershell
   npm run migrate:up
   if ($LASTEXITCODE -ne 0) { throw 'Migration failed' }
   ```

2. Inspect target schema coverage before materializing:

   ```powershell
   & $py -m ontology coverage --json --out "$out-windows-coverage.json"
   if ($LASTEXITCODE -ne 0) { throw 'Inspect target schema drift before proceeding' }
   ```

   Coverage without `--fresh` reads schema metadata, not historical rows. An undocumented
   table is a visible semantic gap, not necessarily drift; inspect the gap lists rather than
   treating `ok` as complete consumer coverage. The decision-bearing census is still an
   authored scope, not a proof that every active SQL reader was discovered.

3. Materialize the ontology, contracts and identity projection:

   ```powershell
   & $py -m ontology build --no-export
   if ($LASTEXITCODE -ne 0) { throw 'Ontology materialization failed' }
   ```

   `build` is ordered: verify → export → `kg_*` store → contracts → identity sync. If the target
   database does not have the semantic migration, contracts and identity report `unavailable`
   and exit nonzero. These are separate transactions, not an all-or-nothing deployment.
   After correcting a failure, rerun and query the active contract version back. Contract
   materialization scales with authored cards/properties; identity sync reads the instrument
   master, not the historical feature panel.

4. Freshness is a separate, optional data probe:

   ```powershell
   & $py -m ontology coverage --fresh --timeout-ms 5000 `
     --json --out "$out-windows-freshness.json"
   if ($LASTEXITCODE -ne 0) { throw 'Inspect drift or failed freshness probes' }
   ```

   Each `MAX(freshness_column)` has a server-side timeout. On a large unindexed table it may
   time out: the report records an error and exits nonzero, rather than claiming success or
   leaving an uncancelled query behind. Probes run sequentially; this bounds each query, not
   the entire command. A stale verdict is reported separately from probe failure; inspect
   the report's `stale` list even when the schema matches. The timeout is restored and a
   failed probe rolls back only its savepoint, preserving caller-owned transactions.

   For a write-free materialization plan, use `ontology store --dry-run`. Unix database
   commands are identical after substituting `backend-python/venv/bin/python` for `& $py`.
   Do not benchmark Windows materialization throughput from the smaller Mac database.

## Read-only decision surface

The safe MCP endpoint/tool family is:

- `get_ontology_context`
- `get_decision_evidence`
- `get_entity_graph`
- `resolve_instrument`
- `get_top_conviction_picks`
- `analyze_stock_risk`
- `inspect_ingestion_health`
- `get_fetcher_status`
- `query_market_rag`

Example:

```powershell
Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:8005/mcp/decision-tools `
  -ContentType 'application/json' `
  -Body '{"tool_name":"get_decision_evidence","arguments":{"symbol":"RELIANCE"}}'
```

The endpoint rejects operational tools. Do not expose `/mcp/tools`, fetcher subprocesses, DLQ
requeue operations, backtests, or autonomous agent execution to a decision agent.

## Data-readiness rules

A decision is not considered fully reconstructed unless its event records:

- logical session and generation time;
- an explicit knowledge-cutoff bound and cutoff kind;
- ranker policy and feature-set versions;
- observed registry versions trained before generation, explicitly distinguished from verified
  historical activation;
- critical data-quality state;
- upstream completeness watermarks;
- structured support, contradiction, context, and veto evidence;
- guardrails explaining score/probability and vendor-opinion boundaries;
- outcome rows with an explicit `label_definition` and horizon.

A fresh latest row is not proof that a partition is complete. The watermark table is the source for
that distinction.

## Safe operating boundaries

- The LLM explains and summarizes the evidence; it does not create facts, probabilities, or trade
  actions.
- `market_evidence` records source material. An extracted item starts as `candidate` until a
  verification policy marks it otherwise.
- `market_claim` is not automatically true. `claim_status`, method, stance, and evidence links are
  part of the meaning.
- Vendor screener membership is candidate/context evidence, never ground truth.
- Outcomes from different `label_definition` values must never be aggregated together.
- A `provisional_symbol` identity is intentionally not merged by company name.
- `recommendation_log` (published plans and their realised outcome) and `call_attribution` (one
  cause per missed Buy) are labels, not features. Their cards forbid `outcome`,
  `actual_return_pct`, `trailing_stop` and the whole attribution table as model inputs; the
  learning loop that reads them is described in `.claude/rules/scoring-authority.md`.
- `technical_signals.rsi` currently mixes two definitions (Wilder from the scanners, a simple-mean
  RSI from `backfill_technical_features.py`, AF-20261119-15); do not compare RSI values across
  writers or dates until that row closes.

## Evidence limits and tracked work

The shared backlog is [audit-findings.md](audit-findings.md), not this runbook. Windows target
verification and the remaining semantic-consumer work are tracked by AF-20261208-10.
Ontology 1.2.1 adds source cards checked against the active ensemble's actual training and scoring
queries. The ensemble rejects authored label/high-leakage/forbidden input names at numeric reads,
training and inference, and rejects missing or duplicate artifact features instead of zero-filling
them. This is a bounded exclusion guard, not certification of every derived feature's units,
availability, aliases or historical point-in-time join. Artifact compatibility still needs target
replay; the retired DL loader must not be revived to demonstrate coverage.

Watermark support is not producer-wide completeness. Missing upstream watermarks remain
unknown; a fresh row or an output count equal to itself is not evidence that the expected
input universe was processed. Decision snapshots exclude post-generation watermarks, quality
results and model training records. Current quality/registry tables do not reconstruct overwritten
check results or historical model activation: the payload names these limits explicitly.
The ranker supplies an independent candidate universe and generation context, so partial and
entirely missing output batches cannot certify themselves complete. Malformed evidence and
mixed generations are rejected rather than silently skipped or conflated.

`ontology identity --audit-drift` is read-only and compares master declarations with their typed
projection; it does not directly verify provider identifiers or replace the resolver. Historical
evidence backfill and unstructured claim verification require separate point-in-time validation
before influencing a decision.

The 2026-12-09 read-only Mac lifecycle trace failed on missing upstream outputs despite populated
canonical recommendations. Its local registry is empty and its ensemble artifact absent; these are
local provisioning findings under AF-20261208-17, not reproduction of the Windows accuracy report.
End-to-end public-reader qualification and column-level semantic coverage remain under
AF-20261208-10. No scoring weights, thresholds, models or production history were changed to
manufacture a green trace.

### External knowledge review (2026-12-08)

These are references, not installed dependencies or measured trading strategies:

| Repository | Useful idea | Decision and boundary |
|---|---|---|
| [nse-xbrl-parser](https://github.com/eggmasonvalue/nse-xbrl-parser) | Preserve filing concept, period, statement basis, dimensions, unit and precision together, instead of flattening labels into one value. README and public API expose context-preserving facts and taxonomy-backed views. | Useful design reference for filing evidence. Its manifest requires Python >=3.12; GitHub reports no license and the inspected root has no license file. Do not vendor/install it into the Windows runtime without permission, runtime compatibility checks, and filing-fixture validation. Bundled taxonomy rights also need review. |
| [Indian stock-market knowledge representation](https://github.com/vaishnavi-88/A-Knowledge-Representation-System-for-Indian-Stock-Market) | Formal concept analysis over fundamental-ratio attributes. The repository contains spreadsheets and a C concept-lattice implementation. | Educational clustering reference, not a production market vocabulary or a demonstrated forecasting edge. GitHub reports no license. Do not import its snapshots, thresholds or code as executable authority. |
| [EconomicKG](https://github.com/rahulsamant37/majorproject-economickg) | Separate entity extraction, relation extraction, retrieval and explanation for macroeconomic documents. | Extracted causal language is a candidate claim, not verified causation. The inspected extractor uses an LLM with regex/keyword fallback, including co-occurrence rules that emit causal relations. GitHub reports no license. No new Neo4j service or scoring dependency is justified by this review. |
| [Tapetide MCP](https://github.com/Tapetide-hq/nse-bse-indian-stock-market-data-mcp) | Tool-catalog and read-only research interface reference. | Its MIT-licensed local entrypoint is a bridge to a remote authenticated service, not a self-contained NSE/BSE ingestion engine. Code licensing does not establish market-data reuse rights or price-adjustment accuracy. No credentials, private prompts or internal data were sent to it, and it was not installed or connected. |

Web terminology may enrich explanation/retrieval only when it carries a source, retrieval
date, definition, units, applicable market/horizon and verification status. Strategy descriptions
remain hypotheses: promotion needs this repository's point-in-time, cost-aware measurement.
External names do not override canonical NSE identity, the authored contracts or the ranker.

### TheOneTrade organization review (2026-12-08)

The public inventory was checked through every page of GitHub repository search with
`org:theonetrade fork:true`; the default search omits forks, including important research
examples. The tables cover every returned repository. All non-fork roots and the fork
READMEs were screened; selected candidates were inspected beyond their descriptions,
using manifests, source files, upstream license headers and selected tests.
This was a source review, not an execution audit, Windows certification or new backtest.
No external code, skills, MCP servers or dependencies were installed by this review.

| Repository | Useful content and fit | Decision and boundary |
|---|---|---|
| [pynecore-strategies](https://github.com/theonetrade/pynecore-strategies) | An offline Pine/Python research corpus with original sources, parameter metadata and separate trade/statistics/bar outputs. Useful for reproducible research adapters, not another live engine. | Already evaluated locally under AF-20261207-09; the recorded pilot nominated nothing. The newer measurement note also identifies daily-bar exit-fill artifacts. Do not restart the same search merely because the corpus is large. Its README says its own runs check execution, not profitability, and did not repeat upstream TradingView equivalence verification. Root MIT does not replace individual Pine licenses: the inspected MACD source has MPL-2.0 terms. |
| [pynecore-indicators](https://github.com/theonetrade/pynecore-indicators) | Same-time-of-day volume comparison is a useful intraday research concept; indicator values, drawings and strategy trades have distinct output contracts. | Do not copy the bundle under its root MIT license: the inspected [Volume by Time](https://github.com/theonetrade/pynecore-indicators/blob/master/assets/volume-by-time-luxalgo-intraday-volume-profile-with-historical-average.pine) and clustered-profile sources carry CC BY-NC-SA-4.0 terms. The compiled volume-by-time implementation adds the current bar before computing its average; that is not a prior-session-only surprise baseline. A causal NSE baseline would need completed bars, prior-session slots, the exchange calendar, timezone and missing-slot policy. |
| [pynecore-skills](https://github.com/theonetrade/pynecore-skills) | MIT-licensed documentation, CLI discovery and [file-provider template](https://github.com/theonetrade/pynecore-skills/tree/main/skills/pynecore-plugin/templates/pynecore-fileprovider) illustrate explicit provider contracts and offline replay. | Reference only; do not globally install third-party agent instructions or replace this repository's rules. An isolated research export can use files, but no SQLite production path or crypto calendar should enter BSI. Python compatibility and actual Windows execution remain separate checks. |
| [garch](https://github.com/theonetrade/garch) | MIT TypeScript volatility-model implementations; [forecast source](https://github.com/theonetrade/garch/blob/master/src/predict.ts) exposes units, convergence/data warnings and reliability, while scale-invariance tests exercise numerical behavior. | A possible risk-band research comparator, not directional alpha or calibrated Buy probability. The inspected high-level interval type is intraday-only and its annualization assumes continuous crypto trading. It is not a drop-in NSE daily forecaster. Any evaluation needs a session-aware definition, held-out coverage/QLIKE comparisons and simple volatility baselines before adoption. |
| [volume-anomaly](https://github.com/theonetrade/volume-anomaly) | Time-separated baseline/detection windows, robust volume/rate statistics and calibration diagnostics. Manifest declares MIT and no runtime dependencies; no root license file was listed. | Its [input contract](https://github.com/theonetrade/volume-anomaly/blob/master/src/types.ts) needs timestamped trades, quantities and aggressor-side information: OHLCV cannot reconstruct that stream. Its opt-in evaluation uses a BTC trade day and statistical burst labels, not NSE forward returns. Treat `confidence`, `moveScore` and direction as source-specific outputs, not platform probabilities or evidence of institutional buying. |
| [pump-anomaly](https://github.com/theonetrade/pump-anomaly) | MIT source includes [candle-adapter conformance checks](https://github.com/theonetrade/pump-anomaly/blob/master/src/doctor.ts), explicit [bar-open/range/entry timing](https://github.com/theonetrade/pump-anomaly/blob/master/src/candle.ts), and an [all-fit-attempt ledger](https://github.com/theonetrade/pump-anomaly/blob/master/src/meta-ledger.ts) to expose repeated model selection. These are useful testing/provenance patterns. | Do not import a pump detector or its trade plans. Synthetic tests and its certification policy do not establish NSE edge. Preserve separate feature cutoffs and future-label windows; transfer the contract-testing idea, not its UTC fixed-step assumptions, default fees, thresholds or refit schedule. Author-cluster ideas are only an analogy for correlated screener evidence, not proof of independent sources. |
| [trading-signals-mcp](https://github.com/theonetrade/trading-signals-mcp) | MIT stdio MCP server registers separate timeframe, book and indicator tools. Useful interface reference. | Its advertised data source is Binance, not an NSE resolver or adjustment source. BSI already has a read-only decision-tool boundary: extend that authority if needed rather than adding an independent signal/MCP stack. Tool names and indicator prose do not validate their market interpretation. |
| [trading-agents-docker](https://github.com/theonetrade/trading-agents-docker) | A REST/Docker wrapper and explicit vendor-tool substitution around TradingAgents; Windows launcher scripts are listed. | Not a semantic ontology or a replacement for the canonical ranker. The inspected startup selects only social/news analysts despite the README listing a market analyst; exchange tools fetch Binance daily bars and stock-only fundamentals are stubbed. No root license was listed, and upstream/dependency rights need separate checking. Its LLM verdicts must not become facts, probabilities or live trade authority. |
| [theonetrade](https://github.com/theonetrade/theonetrade) and [theonetrade.github.io](https://github.com/theonetrade/theonetrade.github.io) | The first manifest identifies a Next.js landing site; the second contains published static assets. | The repository description advertises trading infrastructure, but the inspected root README/manifest describe marketing-site code, not that engine. No backend integration is justified by these repositories. |
| [.github](https://github.com/theonetrade/.github) | Organization profile links an ecosystem hosted under `tripolskypetr/backtest-kit`; the organization also carries a fork assessed below. | Discovery pointer only. The profile's claim that look-ahead is impossible is not an established property of BSI or evidence of point-in-time news correctness. The upstream project and installed package versions were not independently executed or certified. |
| [balance](https://github.com/theonetrade/balance) | Archived React/MobX/chart frontend; inspected manifest uses the older Create React App stack. | No migration recommended: it adds a second UI architecture without fixing a demonstrated BSI requirement. |

Forks are not independent confirmations of their shared framework or performance claims.
The following screening distinguishes source-checked ideas from README-only examples;
unreviewed licensing/dependency rights are not implied by public visibility.

| Fork | Evidence and useful idea | Decision and boundary |
|---|---|---|
| [backtest-news-claims](https://github.com/theonetrade/backtest-news-claims) | Strongest semantic fit: [Agent.ts](https://github.com/theonetrade/backtest-news-claims/blob/main/classes/Agent.ts) defines structured price claims with direction, horizon and source quote, then checks quote inclusion; [Dataset.ts](https://github.com/theonetrade/backtest-news-claims/blob/main/classes/Dataset.ts) filters publication time/TTL and keeps article text in a bounded day cache with a file-offset index. | Useful reference for BSI's candidate-claim/evidence boundary and bounded retrieval. The price guard uses digit-substring matching, not exact numeric verification; source availability is assumed from article metadata, not established first observation. Its LLMs place trades, unlike BSI's explanation-only contract. No root license was listed. Do not copy code, article data, prompts or autonomous execution; an extracted quoted claim still needs verification. |
| [backtest-stock-dividend](https://github.com/theonetrade/backtest-stock-dividend) | MIT; separates price PnL from cash distributions through `commitDividend`. Inspected the reference strategy and [UzSEDividends.ts](https://github.com/theonetrade/backtest-stock-dividend/blob/main/content/2021/classes/UzSEDividends.ts). | The README describes a yearly hold, but current reference code is dividend capture before a future decision. `getUpcoming` supplies the eventual amount using an assumed advance-notice window, without a historical announcement timestamp. Accrual uses the decision date, not established ex-date entitlement/payment. This is not a point-in-time NSE dividend backtest or adjusted-price source. Separate cashflows are a useful accounting idea only; avoid double counting dividends already in a total-return series. |
| [backtest-kit](https://github.com/theonetrade/backtest-kit) | MIT runtime; inspected [exchange.ts](https://github.com/theonetrade/backtest-kit/blob/master/src/function/exchange.ts), whose readers require execution/method context and delegate to the exchange service. | Time-context propagation and common replay/live interfaces are design references, not reasons to replace BSI's harness. The same API surface also exposes future-candle access; context presence alone does not prove consumer isolation, filing/news availability, adjusted prices or valid fills. No end-to-end equivalence or Windows/database-scale benchmark was run. |
| [backtest-kit-redis-postgres-pgpool-docker](https://github.com/theonetrade/backtest-kit-redis-postgres-pgpool-docker) | MIT; source-checked `SignalDbService`/`CandleDbService` use atomic conflict updates with `RETURNING`, and cache the returned row's ID instead of performing a second lookup to obtain it. | Closest infrastructure fit to PostgreSQL/Redis BSI, but the upsert pattern already exists in the contract writer. Do not add TypeORM, Pgpool or another cluster merely to reuse it. Cached IDs still lead to database reads, so replica read-after-write guarantees require separate validation. Its immutable-candle conflict policy must not prevent vendor corrections or corporate-action rebasing in BSI. |
| [uzse-backtest-app](https://github.com/theonetrade/uzse-backtest-app) | Source-checked trade-to-OHLCV aggregation and composite candle identity. | Reject its gap-fill policy: [build-candles.ts](https://github.com/theonetrade/uzse-backtest-app/blob/master/scripts/build-candles.ts) manufactures zero-volume carry-forward bars throughout every UTC day, including non-trading days. This would recreate BSI's ghost-bar problem, not solve it. NSE resampling needs the actual session calendar and explicit missing/synthetic-bar status. |
| [backtest-index-fund](https://github.com/theonetrade/backtest-index-fund) | README-screened historical-universe snapshots and explicit portfolio allocation assumptions. | Not a validated NSE strategy. Description says weekly, README says quarterly; daily Yahoo candles are sampled into a minute feed, which supplies no real intrabar path. Do not infer minute execution validity, adopt the BTC/gold gate or transplant reported returns. |
| [ai-trading-mcp](https://github.com/theonetrade/ai-trading-mcp) and [wallet-manager](https://github.com/theonetrade/wallet-manager) | README-screened separation between tool transport and operation errors, order reconciliation, and cancel/verify/sell sequencing. | Broker operations, not read-only research. The wallet README explicitly says real orders and no dry-run mode. Do not install, connect credentials, enable trade tools or copy an autonomous LLM execution loop into BSI. |
| [backtest-ollama-crontab](https://github.com/theonetrade/backtest-ollama-crontab) and [backtest-ollama-casual](https://github.com/theonetrade/backtest-ollama-casual) | README-screened separation of source direction, entry-zone reachability, exit management and evaluation horizon; useful ablation questions. | Small, crypto/Telegram-specific research, not a transferable accuracy claim. LLM request cost, deleted/edited messages, first-seen timestamps and historical universe/exit assumptions need independent validation. No strategy or filtering rule selected. |
| [backtest-kit-redis-mongo-docker](https://github.com/theonetrade/backtest-kit-redis-mongo-docker) and [backtest-kit-minio-s3-docker](https://github.com/theonetrade/backtest-kit-minio-s3-docker) | README-screened persistence adapters that separate durable state from lookup caches. | BSI already requires PostgreSQL as the source of truth. No MongoDB/MinIO migration or duplicate persistence stack is justified; advertised latency/storage claims were not benchmarked here. |
| [backtest-monorepo-parallel](https://github.com/theonetrade/backtest-monorepo-parallel) | README-screened shared connection pools and concurrent symbol runs. | Its speed headline is extrapolated from a short hot-cache replay, not a benchmark of Windows BSI or its larger database. Do not copy unbounded parallelism or bypass the existing heavy-job slot/resource guards. |
| [backtest-kit-skills](https://github.com/theonetrade/backtest-kit-skills) | README-screened API/reference and agent-task examples. | Documentation reference only. Do not install global skills or replace repository policy; any future adoption requires independent code/license/version review. |

**Assessment:** the strongest transferable ideas are adapter conformance tests, explicit
bar-availability/range contracts, quote-backed candidate claims, bounded retrieval,
separate distribution cashflows, numerical invariants and complete experiment provenance.
Those fit the existing semantic contracts and measurement harnesses; they do not justify a
new graph database, ranker or broker. Forecasting/anomaly packages remain optional research
comparators, not selected dependencies. None of the inspected material establishes a remedy
for BSI's NSE corporate-action/adjusted-OHLCV defects. Those remain under AF-20261208-04.
Semantic consumer and Windows qualification remain under AF-20261208-10; this review does
not close them or certify any third-party performance claim.

### Trading-knowledge review (2026-12-12)

Sources: [INDIAN_MARKET_TRADING_KNOWLEDGE.md](../INDIAN_MARKET_TRADING_KNOWLEDGE.md) (a synthesis of SwingEdge
Academy material, RRG/sector-rotation practice and `urls-explorer` research) and the 10 `analytical_playbooks`
in the atlas ([data-sources.md](../.claude/rules/data-sources.md), "Market-data atlas"). Both are **hypotheses
with a source and a retrieval date, not measured edges**; the atlas playbooks are authored text attached to
regex-tagged concepts. Nothing below changes a score, weight, label or model input.

**What was taken into the authored ontology.** Vocabularies `vix_band` and `mmi_zone` (edges are the
document's conventions; this platform has only seen VIX 10.4 to 18.4 and MMI 45 to 65 since 2026-07, so the
upper bands are unobserved), and three runnable metrics on tables that already have data cards:
`vix_mmi_latest`, `fo_ban_flag_latest`, `futures_oi_buildup_latest`. The RRG-quadrant and OI-buildup
vocabularies already existed. Each metric carries its caveats and a `graded_status` of `ungraded`, `live` (a
tradability constraint) or `low-data`.

**What was not taken, and why.**
- *Sector RRG quadrant per symbol.* `sector_rrg_history` uses InvestSights' 20 sector names (Banking,
  Automobile, FMCG, ...) with 159 daily snapshots since 2026-05-12 (31 calendar weeks, each a rolling 12-week window, so overlapping); `nse_stocks.sector` uses 13 GICS-style names (Materials,
  Industrials, ...) and `investsights_factor_scores.sector` a third taxonomy. No table crosswalks a symbol to the
  RRG sectors, so a per-symbol metric would need an invented mapping. Blocked on an owner decision.
- *20-day FII net flow* (`fii_dii_flow`) and *earnings-in-window* (`earnings_calendar_snapshots`, keyed by
  `symbol` with `known_at`): both tables lack a data card and property bindings, and the ontology refuses a
  metric whose source table has no card. Write the cards first.
- *The atlas's concept tags and playbook prose*, because they are regex matches (see its limits).

**Playbook to data map.** "Verdict" quotes this repo's own record in
[measurement.md](../.claude/rules/measurement.md) (dated there; re-run before quoting). The cost wall still
stands: the platform's delivery round trip is about 0.28% in the 2026-12-07 study (0.222% statutory), and the
ranker has no demonstrated forward-return edge.

| Playbook (source claim) | BSI tables | Verdict already on record | What a valid test still needs |
|---|---|---|---|
| VCP / volume-surge breakout | `stock_ohlcv`, `technical_signals`, `stock_delivery_data` | `price_setups.py` swing study, 2026-12-07: 0 of 23 setups pass after costs; VCP +0.05% net (t 0.30). Classic breakout and pullback entries are not to be re-proposed without a new reason. | Only a *new* reason: delivery % as a conditioner on a setup, pre-registered with a stated horizon and a cost-aware book. |
| Institutional delivery accumulation | `stock_delivery_data`, `stock_delivery_volume`, `nse_shareholding_history` | Delivery trend (5d minus 20d), 2024-2026: h5 IC +0.0248 (t +4.89, halves agree) but top decile -0.12% net (t -1.77): ranks, does not pay. T+1 lag: never same-session. | Delivery as a filter on the combined reversal book below, not as a standalone entry. |
| VWAP / anchored-VWAP pullback | `intraday_ohlcv`, `stock_ohlcv` | Intraday H5 VWAP deviation fails on halves (IC -0.083); on ADT >= Rs 5 cr it orders stocks the *reversal* way and no book clears costs. Anchored VWAP is untested: nothing stores an anchor. | An anchor table (earnings date, swing low) with completed-bar availability, then a pre-registered test. |
| Sector rotation / RRG leadership | `sector_rrg_history`, `screener_sector_rotation`, `nse_stocks.sector` | Sector-relative 5d return, 2024-2026: h5 IC -0.0322 (t -4.52), a reversal, not leadership continuation; does not pay. RRG itself is `low-data` (overlapping 12-week windows, about 2 to 3 independent ones so far) and has no symbol crosswalk. | The crosswalk (owner decision), then a history long enough for 20+ non-overlapping windows. |
| Breadth and regime exposure scaling (1.0x / 0.6x / 0.3x) | `market_breadth`, `market_regimes`, `intraday_breadth_snapshots`, `intraday_regime_history`, `fii_dii_flow` | Regime is a weight gate, not alpha (relation graded in `relations.py`). The exposure multipliers are untested here. | A walk-forward comparison of drawdown and net return with and without the gate, defined before looking. |
| F&O long buildup + put-writing support | `stock_futures_oi_history`, `so_option_chain`, `index_option_oi`, `nt_index_pcr_ts` | All-expiry futures OI change is a *reversal* input: h5 IC -0.0174 (t -4.42); long lowest quintile -23.3 bps after 0.30% (t -5.91). The "long buildup is bullish" direction is contradicted. PCR panels are low-data. | Per-stock PCR history long enough to grade; until then context only. |
| Analyst revision / earnings catalyst | `analyst_estimates_history`, `mc_earnings_forecast`, `trendlyne_analyst_targets`, `stock_earnings_beats` | PEAD proxies not significant and underpowered (3 periods, t -1.79). Results *strength* is forecastable before the filing; the price reaction is not (2026-10-27). | Revision series with first-seen timestamps, 12+ months. |
| Cash-conversion quality screen | `finstack_cashflow_history`, `et_cashflow_history`, `fundamentals_history` | Book-to-price not significant; cash-conversion untested. Mixing annual and quarterly cash flows is a known trap. | A point-in-time fundamentals panel with the reporting-basis column. |
| Corporate-action and event guard | `corporate_actions`, `stock_earnings_dates`, `earnings_calendar_snapshots`, `nse_fo_ban_list`, `technical_signals.asm_flag` | A risk guard, so it is judged by tail loss avoided, not by return. Ban history exists only from 2026-11-19. | Count gap losses in flagged versus unflagged names over the guard window. |
| Pre-open auction imbalance | `preopen_snapshot`, `preopen_stock_snapshot` | The 09:08 snapshot is hypothesis H2 in the intraday study in `measurement.md`; read its row before proposing anything. | Same-day IEP versus prior close with the auction-completion state. |

**Making the best use of the data, as the record supports it.** (1) Treat exchange gates (surveillance, F&O
ban, results-window, corporate-action seams, regime) as filters and risk limits: they remove losses rather than
claim returns. (2) Several short-horizon inputs order stocks by *reversal* (gaps, sector-relative moves, VWAP
deviation, OI build-up), and none clears the round trip alone. The one direction the record names as untested is
combining them into a single reversal score and testing that as one pre-registered, cost-aware book, with
delivery trend and the gates above as conditioners. That is a measurement task for the owner to approve, not a
change made here. (3) The knowledge document's factor claims (12-1 momentum works; 5-day spikes revert) are
not adopted: `momentum_12_1` read t=1.45 on this platform, and the 2026-09-26 refresh flipped the
`mean_reversion_14` verdict on the liquid panel, so quote neither without re-running them. (4) A candidate
counts as USABLE only at |IC| >= 0.03 with `ic_p` < 0.05.

## Regenerating the ontology docs

After editing definitions or vocabularies, run the offline verification/build above.
To regenerate the checked-in static docs, use `python -m ontology export` with
`PYTHONPATH=src/server` (the default output is repo-root `docs/ontology`, independent of cwd).
Commit the regenerated static artifacts. Target-specific coverage belongs in a separate report;
never present it as a portable build result or overwrite it with another host's observations.

## Verification

The implementation is verified by the repository's normal gate:

```powershell
npx tsc --noEmit
npx vitest run
python -m pytest src/server/__tests__/ src/server/tests/ tests/chatbot/ -q
```

Focused semantic verification additionally covers migration application, identity synchronization,
decision evidence, graph facts/claims, ontology contracts, RAG metadata, MCP dispatch, worker
read-only routing, and chatbot abstention.
