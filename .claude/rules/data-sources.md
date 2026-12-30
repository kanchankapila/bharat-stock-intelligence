---
paths:
  - "src/server/**/*fetcher*"
  - "src/server/**/*_client*"
  - "{src,migrations}/**/*{screener,Screener}*"
  - "src/server/stockMapping.ts"
  - "src/server/dataQualityChecks.ts"
  - "src/data/**"
  - "scripts/stocklist.json"
  - "src/server/url_explorer/**"
  - "DATA_FETCHING_GUIDE.md"
---
# Data Sources & Ticker Resolution

Read before adding a fetcher, a provider, or a table keyed on a provider-issued id.

## RULE ZERO — never conclude data is unavailable until you have searched for it here (2026-09-29)

**Before writing "no source covers this", "this field isn't available", or escalating a data gap
to the user, search the places below. All of them. In order.** This is not the dead-vendor flow
(that is its own section further down) — it applies whenever you need a field, a label, a
history, or a mapping you do not currently have, including when the missing data is the reason a
feature, a constraint or a model is underperforming.

1. **The database tables themselves** — `information_schema.columns WHERE column_name ILIKE
   '%<thing>%'`, then COUNT the non-nulls per candidate table. A column existing is not a column
   populated, and a column being empty in one table says nothing about its twin.
2. **The scripts** — `graphify query "<thing> backfill"`, or grep for `backfill_*`, `*_sync`,
   `*_fetcher`. Check existing implementations before concluding a new one is needed.
3. **`market_endpoint_registry`**, the `url_endpoints` catalog, and, if present, the
   optional local raw URL corpus `urls_v2.db` (gitignored and absent from fresh checkouts). Also
   inspect the companion `urls-explorer` repository's catalogs: `all_market_sources.csv`/`.json`
   (9,554 request variants across 47 host families), `unique_successful_endpoints.csv` (1,395
   normalized endpoint patterns), `working_urls_consolidated.xlsx` (3,408 validated endpoints),
   and `DATA_CATALOG.md` (1,068 endpoints with key-value data dictionary across 14 categories). If
   present, also inspect the recovered `unique_urls.txt`; with full Git history the deleted
   version remains available through `git show c2ceae0e^:unique_urls.txt`. Concrete paths can
   differ even when the catalog groups them into one structural template.
   **Then the market-data atlas** (`http://127.0.0.1:8090`, section "Market-data atlas" below):
   a concept search over ~11.8k captured endpoints. Search it by concept before declaring a gap
   and before onboarding anything.
4. **The vendor APIs already wired in** — MoneyControl, Trendlyne, NiftyTrader, MarketsMojo,
   InvestSights all expose far more than the fields currently consumed.

**Worked failure, 2026-09-29 — this rule exists because of it.** `bqa portfolio`'s sector cap was
binding on `__unknown__` because `alpha.instrument.sector` was 11.7% populated. Three sources were
checked — `nse_constituents` (NIFTY 500 only, and its Health *declares* `fill_rates={"sector":
0.2}`), legacy `stock_master.sector` (2,001 rows, **0** non-null), `src/data/stocklist.ts` (no
sector field) — and the gap was filed as needing a user decision between widening ingestion,
changing the cap, or accepting a restricted book. **All three options were unnecessary.**
`nse_stocks.sector` is **2,366 rows, 100% populated, 14 sectors**, and
`src/server/backfill_sectors.py` already exists to maintain it. One `information_schema` query
across every table with a `sector` column would have found it in seconds; stopping at three
plausible tables did not.

The asymmetry that makes this worth a rule: searching costs minutes, while a wrong "unavailable"
conclusion produces a filed finding, a user decision request, and sometimes a workaround built
around data you already own. **"I checked the obvious places" is not the bar. The bar is the
`information_schema` sweep plus a graphify query.**

**It applies to a missing FIELD, not only a missing source (user, 2026-09-30): "this vendor does
not send that field, so the column is NULL by design" is not a conclusion until the OTHER sources
have been checked for the same field.** Worked failure, same day: `index_option_oi.ce_ltp/pe_ltp`
are 100% NULL, and `mc_index_oi_fetcher.py` documents that MoneyControl's OI-change payload has
no per-strike LTP. That was reported as "not a bug, expected by design" — correct about
MoneyControl, and wrong as a conclusion: NiftyTrader `option/option-chain-data` (already used by
`pcr_fetcher.py`, no auth) returns `calls_ltp`/`puts_ltp` for the same `(strike_price,
expiry_date)`. Whether to WIRE an alternate is then a separate question (here: no reader of
`ce_ltp` exists, so it is recorded in the fetcher, not fetched), but the report must say
"source X lacks it, source Y has it" — never just "unavailable". Checklist for a dead/NULL/frozen
column: (1) `information_schema` for the column name in every table and COUNT non-nulls;
(2) the other providers already wired for that data family (MoneyControl / NiftyTrader /
Trendlyne / NSE / NDTV / Sensibull) — probe their existing endpoints for the field;
(3) `market_endpoint_registry` full-text on the metric; then decide.

### Canonical Identifier

The **NSE symbol** (e.g., `HDFCBANK`, `INFY`, `BAJAJ-AUTO`) is the single source of truth across the entire platform. All provider-specific IDs are derived from it, never the reverse.

### Provider ID Map

| Provider | ID field in `StockMapping` | Format | Example |
|---|---|---|---|
| NSE / internal | `symbol` | Uppercase ticker | `HDFCBANK` |
| Yahoo Finance | _(derived)_ | `symbol + ".NS"` | `HDFCBANK.NS` |
| MoneyControl | `mcsymbol` | Opaque short code | `HDF01` |
| Trendlyne | `tlid` / `tlname` | Numeric string / kebab slug | `533` / `hdfc-bank-ltd` |
| ET / ETnow | `companyid` | Numeric string | `9195` |
| ISIN (universal) | `isin` | 12-char alphanumeric | `INE040A01034` |
| MarketsMojo | `stockid` | Numeric string | `592009` |
| Tickertape | `tickertape_sid` | Provider slug / ticker | `HDFCBANK` / `AUFI` |
| Upstox V3 | _(derived from isin)_ | `"NSE_EQ\|" + isin` | `NSE_EQ\|INE040A01034` |
| TejHQ | `symbol` | Uppercase ticker | `HDFCBANK` |
| BSE | `scripcode` / `fincode` | Numeric integer/string | `500180` / `132921` |
| EquityPandit / CMOTS | `cocode` | Positive integer (`coCode` in the API) | `17808` (ADANIPOWER) |

**Verifying a MoneyControl code (2026-11-18, AF-20261118-06).** `mcsymbol` names ONE company on MoneyControl's side;
`https://priceapi.moneycontrol.com/pricefeed/nse/equitycash/{code}` returns its `NSEID` and `isinid` (no auth). A code
two `nse_stocks` rows share is our error, never MC's: the ISIN match names the owner. Never accept an autosuggest hit that
does not carry the symbol (the old "first suggestion as best effort" seeded 54 wrong codes), and never write a code another
active stock carries. DQ check `nse-stocks-mcsymbol-unique` fails on any shared active code.

**MarketsMojo (onboarded 2026-08-11)** — 5 fetchers (`marketsmojo_{technical,financials,fintrend,index,shareholding}_fetcher.py`) writing 5 `marketsmojo_*_history` tables. It keys on `stockid`, read through `load_sid_map()` (`stock_codes.load_stock_rows`: `scripts/stocklist.json`, then `nse_stocks` for what the file lacks). **Corrected 2026-12-04:** this was documented as "the MoneyControl `stockid`", but it is MarketsMojo's own `Id` (MoneyControl's `priceapi .../equitycash/{mcsymbol}` payload does not carry it). Resolve a missing one with `scripts/fetch_marketsmojo_stockid.py`: `www.marketsmojo.com/common_services/searchScrips?section=stock&domain=mm&SearchPhrase=SYM` (User-Agent only) gives candidates, and MarketsMojo's own stock page must list exactly our ISIN (AF-20261203-16). Data endpoints need a `Referer: https://www.marketsmojo.com/` header. Any future table keyed on `stockid` still needs the provider in the PK per the composite-key rule below; the existing 5 are keyed on `symbol`.

**Tickertape** — `tickertape_sid` is populated for about two thirds of `stocklist.ts` rows (2026-12-03). Powers batch live quotes (`https://quotes-api.tickertape.in/quotes?sids=...`), scorecards (`analyze.api.tickertape.in/stocks/scorecard/{symbol}`), and deals insights (`analyze.api.tickertape.in/stocks/deals/insight`). When querying by SID, always map via `(symbol, isin, tickertape_sid)` to avoid collision, and verify timestamp `ts` age (<10 min) and prior close agreement within 0.5%.

**Upstox V3** — Intraday 1-minute and 5-minute historical candles from January 2022 (`https://api.upstox.com/v3/historical-candle/NSE_EQ%7C{isin}/minutes/{interval}/{to_date}/{from_date}`) and 5-level market quote depth (`/v3/market-quote/quotes`). Derives cleanly from universal `isin` (`StockMapping.isin`, 99% populated), needing no new opaque provider ID column. **Index daily closes** (`/days/1/{to}/{from}` with `BSE_INDEX|SENSEX`, `NSE_INDEX|Nifty 50`; ten years a request, the running day only on `/intraday/{key}/days/1`) are the source for Indian indices since 2026-12-28: MarketsMojo had 486 wrong closes (AF-20261228-07).

**TejHQ** — Keyless raw EOD OHLCV (`https://api.tejhq.dev/v1/ohlcv/nse/{symbol}`), corporate actions (`https://api.tejhq.dev/v1/actions/{symbol}`), and whole-market daily snapshot (`https://api.tejhq.dev/v1/snapshot/nse?date={date}`). Uses canonical NSE `symbol`.

### Resolution Files

- **`nse_stocks` (Postgres) — the live mapping master (owner confirmed 2026-12-12).** One row per NSE symbol with `isin`, `mcsymbol`, `stockid`, `companyid`, `tickertape_sid`, `tlid`, `tlname`, `fincode`, `scripcode`, `sector`, `fno_eligible`, `status`. Python fetchers, jobs, the data-quality checks (`nse-stocks-mcsymbol-unique`) and every new fetcher read it. Measured 2026-12-12 against `scripts/stocklist.json`: `nse_stocks` has 2,567 ACTIVE rows, 39 of them absent from the file; on the 2,528 symbols in both, `isin` differs on 4, `stockid` on 2, `companyid` on 3, `tickertape_sid` on 3, `mcsymbol` on none, and `tlid` on 53 (the table fills 2,293 against the file's 2,242). Re-run that comparison before relying on the numbers.
- **New listings get their ET, Tickertape and MarketsMojo codes from the Saturday `nse-sync`** (`scripts/fill_vendor_codes.py`, AF-20261228-24): each code proven by ISIN, saved to `nse_stocks` only where empty. A Python fetcher must read codes through `stock_codes.load_stock_rows()`, never open `stocklist.json` itself, or it will not see them. A code two stocks claim is not filled (AF-20261229-05). The TypeScript resolvers still read only the static list.
- **`src/data/stocklist.ts` / `scripts/stocklist.json`** — the seed and mirror of that table for the TypeScript resolvers and the MarketsMojo fetchers (`load_sid_map()`), where a missing field is filled by an autocomplete resolver and persisted. A value that differs from `nse_stocks` is a defect in one of them: prove it by ISIN on the provider's own payload and fix both; never pick one by file order.
- **`src/data/nseStocks.ts`** — master list of 2000+ NSE stocks; NSE symbol + basic info only, no provider mappings.
- **`src/server/stockMapping.ts`** — lookup functions; `stocklist.ts` takes precedence over `nseStocks.ts`.

### Resolution Order (for any new provider)

1. **The mapping master first** — Python reads `nse_stocks`; TypeScript calls `getStockMapping(nseTicker)` (`stocklist.ts`, the mirror) to get the full `StockMapping` object and read the provider's field directly.
2. **Provider autocomplete API second** — if the stock is not in `stocklist.ts`, or its row has an empty value for the field you need, call the provider's search/autocomplete endpoint with the NSE symbol and cache the result in the `scIdCache` pattern already used for MoneyControl (`scIdCache` in `stockMapping.ts`). Absent rows are now rare; the per-field gaps above are the common reason to reach this step.
3. **ISIN as fallback** — if the provider accepts ISIN, `StockMapping.isin` was populated on every row on 2026-12-03, but check the value is non-empty rather than assuming it.
4. **Never guess** — do not construct provider IDs by convention. Each provider's ID scheme is opaque and must be resolved explicitly.

### Adding a New Provider

When integrating a new data source (new URL, new API endpoint):

1. **Identify the provider's ID type** — look at its API docs/response to find what it uses to identify a stock (symbol, ISIN, internal ID, slug).
2. **Add a field to `StockMapping`** in `src/data/stocklist.ts` if the provider has its own opaque ID not derivable from existing fields.
3. **Populate mappings in `stocklist.ts`** before writing any fetch logic. It holds thousands of rows, so backfilling a new provider field across all of them is a scripted job, not a hand edit — and partial coverage is normal (see the per-field percentages above), so the fetcher must handle an empty value rather than assume every row resolves.
4. **Add a resolver function** in `src/server/stockMapping.ts` following the `resolveMoneycontrolSymbol` pattern: hardcoded map first → in-memory cache → provider autocomplete API fallback.
5. **For Yahoo Finance-style providers** — if the provider accepts `symbol.NS` or `symbol.BO` suffix conventions, derive it inline without adding a new field.
6. **Cache the resolved ID** — use `Map<string, string>` keyed on the uppercase NSE symbol, populated on first resolution.

### Adding a New Data Source (MANDATORY test + monitoring requirements)

A new fetcher needs **two** things, not just the test below: (1) the `live_datasource` test
described in this section, and (2) a freshness check in `src/server/dataQualityChecks.ts` — see
the "General Rules" mandate above for how (a one-line `TABLE_FRESHNESS_CHECKS` entry via the
`makeFreshnessCheck()` factory in almost every case). The test catches a fetcher that's silently
wrong on day one; the data-quality check catches one that's silently wrong (or dead) on day
200 — neither substitutes for the other.

Every fetcher that reads from an external URL/API — new or existing — needs one test marked
`@pytest.mark.live_datasource` (see `src/server/conftest.py` — moved up from `tests/` on 2026-08-17, `src/server/tests/live_datasource_helpers.py`,
and the two worked examples `test_live_datasource_trendlyne_screener.py` /
`test_live_datasource_et_stats.py`) that:

1. Hits the real endpoint for **one** real, well-known ticker/screener/companyId — using the
   fetcher's own resolution helpers (`getStockMapping`/`load_companyid_map`/etc.), not a
   hardcoded ID that could go stale silently.
2. Parses the response with the fetcher's **own** parsing function — never a hand-rolled
   reimplementation, or the test can pass while the real code is broken.
3. Asserts the response is non-empty and shaped as expected (`assert_non_empty_response`).
4. If the fetcher writes to the DB, writes through its **own** DB-write function into a
   throwaway/in-memory DB, then reads the row back and asserts it's ML-usable:
   identifier columns look like real identifiers, not a URL or scrape artifact
   (`assert_looks_like_ticker`); numeric columns are real finite numbers, not `None`/NaN/an
   unconverted string (`assert_numeric_and_finite`).

These tests are **skipped by default** (`conftest.py` — opt in with `RUN_LIVE_DATASOURCE_TESTS=1`)
and never run in CI (no guaranteed network access to third-party financial sites, and a
transient upstream outage must never fail the build). Run them by hand before merging a new
fetcher, or periodically as a manual canary.

**This applies to TypeScript tests too, under the same env var** — not just pytest. Any
`*.test.ts` that calls the real network must be gated:

```ts
const RUN_LIVE = process.env.RUN_LIVE_DATASOURCE_TESTS === '1';
describe.runIf(RUN_LIVE)('… [live]', () => { … });
```

One switch runs every live check in the repo, in both languages. This is not hypothetical:
`mcapiProxy.test.ts` (28 cases proxying to MoneyControl's real API) was ungated and failed
`npm test` and CI on 2026-08-11 when `/mcapi/v1/premarket/get-global-marketdata` began
returning 400/422 upstream, with nothing in this repo changed. **A suite that fails on someone
else's outage stops being a signal** — the pressure becomes to ignore red CI rather than fix it.

**Why this is mandatory, not optional:** on 2026-07-23, `trendlyne_screener_discovery.py` had
a silent bug (a blind "column 0" fallback when no table header matched an expected field
name) that wrote a raw Trendlyne profile URL into the `symbol` column instead of a ticker —
undetected for its entire life because nothing ever hit the real API and checked the shape of
what came back. It corrupted ~2.1M rows across 7 tables (`confluence_signals`,
`unified_recommendations`, `stock_scores`, `stock_factor_breakdown`,
`stock_factor_breakdown_history`, `recommendation_log`, `intraday_recommendations`) before
being found by a live database review, not by any test. Writing the `live_datasource` test
for that fetcher *after* the fix immediately caught a second, independent, previously-unknown
bug in the same code (the header-matching logic checked the wrong JSON key — `field`/`key`
instead of the API's real `unique_name` — meaning the script's symbol extraction had never
actually worked, always silently falling through to the same corrupt path). A mocked unit
test would have caught neither; only hitting the real endpoint did.

### Index Resolution

Indices use a separate `indexData` array in `src/server/stockMapping.ts` with `{ symbol, name, id }` tuples. Provider IDs for indices (e.g., MoneyControl `id` field) are stored there, not in `StockMapping`. Follow the same lookup-first pattern via `getIndexMapping(query)` before calling any index API.

## The parameters are part of the source (2026-12-29, AF-20261229-17)

Search `src/server/ontology/datamap/external_sources.txt` first: it has a verdict and reason for each reviewed address we do not store. Add yours there.
A captured address carries one page's choice of parameters. Look each one up in `docs/data-source-parameters.md` and try another value before judging a source
or storing its answer. MoneyControl's `financialType` and `requestType`: S = standalone, C = consolidated (owner). Some companies have only one of the two, or an old
copy of the other: keep the one with the newer period and store which it was. A value from the wrong id scheme gives an empty answer, not an error.

## Composite primary keys for provider-issued ids

- **Any table keyed on an ID a third-party provider issues must include the provider as part of the primary key — never a bare provider-issued integer/string alone.** MoneyControl, Trendlyne, ETnow, and et_marketstats each hand out their own small-integer/opaque `scan_id`/`screener_id`/`screenpk` independently, and their ranges overlap in practice (confirmed collisions, not theoretical). This exact bug — a bare `scan_id`/`screener_id` PK letting one provider's row silently overwrite or misclassify another's — was fixed three separate times in 48 hours (2026-08-03–05: `screener_master`, `screener_reliability`, `screener_performance_v2`, each its own migration to a composite `(source, id)` key) before this rule was written down. The later recurrence in `screener_appearances` (AF-20261120-06) also omitted source from exit/return updates, performance aggregates and UI detail lookup: preserve provider identity through every writer and reader, not just the table key. Before adding a new table that stores any screener/scanner/deal/rating id from an external source, ask: does more than one provider issue this kind of id independently? If yes, the PK is `(source, provider_id)`, not `provider_id` alone — don't wait for a fourth occurrence to discover this.

- **The same class extends beyond provider-issued IDs to any table keyed on a natural key (not an opaque id) that two providers can independently produce a row for.** `index_max_pain`'s PK was `(index_name, date, expiry)` — a real, meaningful key with no opaque id at all — but both `mc_index_oi_fetcher.py` and `nt_oi_snapshot_fetcher.py` independently derive `max_pain`/`pcr_oi` for NIFTY50/NIFTYBANK from their own OI data and upsert onto that same key, so whichever ran later in the day silently overwrote the other's numbers. Found in the 2026-08-14 12-audit sweep, fixed 2026-08-15 (migration `1787010000000`, widened to `(source, index_name, date, expiry)`, existing rows backfilled deterministically from `fetched_at`'s format — MC's ends `Z`, NT's doesn't). Live-verified: both providers' rows now coexist for the identical `(NIFTY50, date, expiry)` with different `pcr_oi` values. The tell is the same as the opaque-id case: ask "can more than one fetcher independently write a row for this exact key?", not just "does this column look like a provider-issued id?"

- **Judged exception — NSE option-chain gap-fill (`so_option_chain`, 2026-11-27 owner ruling, AF-20261127-03):** `so_option_chain` has no `source` column; when SmartOptions blocks (HTTP 405), NSE fills only names with no chain that day using `ON CONFLICT DO NOTHING` (never overwriting SmartOptions). **Unit & encoding traps:** NSE option-chain OI is in **lots**, whereas `so_option_chain` stores **shares** — convert using per-expiry lot sizes from `nt_fno_expiry` with NSE `fo_mktlots.csv` as fallback; use `pchangeinOpenInterest` (not absolute OI change); URL-encode `&` in symbols (`M&M`, `GVT&D`) in both sources; and render missing Greeks/IV on NSE rows as `null`/dash (`AF-20261128-01`), never `0`.

## Collect only what something reads, and say how long it is kept (2026-12-20, AF-20261220-16)

A review found about 20 GB that no code read, or read only the last weeks of: seven weekly and monthly indicator series
(about 90% of a 4.4 GB table), 368 ET metrics written daily (2.5 GB), a 13 GB snapshot table, and a trigger that journalled
timestamp-only updates (73% of 8.6 GB). Before adding a table, a column family or a vendor card: name the reader (a `file:line`,
not "future ML") and the retention window, and prune in the writer. No reader yet means do not collect it, unless the source
cannot be refetched later (an order book, a pre-open auction): then say that in the writer. A larger request that returns extra
fields for free is not a reason to store them.

## Fetching many items from one vendor (2026-12-22, AF-20261222-43)

Use `fetch_utils.fetch_ahead(items, fetch, workers)`: requests run on a few threads, writes stay on the
caller's one connection. Keep the pause between requests inside `fetch`. Do not use it for Trendlyne or NSE,
which limit the total number of requests, and do not split one job across vendors unless their fields
mean the same thing. Data that changes monthly is fetched when it is due, not every night.

## Freshness-check mandate

- **Every new live datasource (a fetcher that writes to its own table from an external API) must also get a freshness check in `src/server/dataQualityChecks.ts`.** This is not optional, for the same reason the `live_datasource`-test mandate above isn't: on 2026-08-03, a full sweep of every `runPython()` call site found the file covered only ~25 of the platform's ~140 DB-writing fetchers — most had zero monitoring, and one (`mf_sector_allocation`, `mf_sector_flow_fetcher.py`'s own target table) turned out to be completely empty, indistinguishable from healthy in every existing dashboard. Adding a check is a **one-line config addition**, not a hand-rolled block — push a `{ id, label, category, critical, table, dateColumn, ... }` entry onto the `TABLE_FRESHNESS_CHECKS` array (see the factory + its doc comment in `dataQualityChecks.ts`) and `makeFreshnessCheck()` generates the SQL + evaluate() logic. Use `tradingDayAware: true` (the default) for anything that only updates on NSE trading days — weekends must not false-positive a Monday-morning check (see the same file's `tradingDaysStale()`); set it `false` only for genuinely 24/7-cadence tables (e.g. `confluence_signals`, which runs 7 days a week — CORRECTED 2026-09-25: NOT "every 30 min year-round": `confluence-compute` runs every 30 min only in two off-hours windows, IST 06:00-07:30 and 17:00-23:30, and SKIPS market hours by design (`confluence.jobs.ts`, and the `confluence-compute` entry in `jobRegistry.ts`); measured 13-19 runs/day, largest gap in 14 days 17.5h, so mid-session its newest row is the ~07:31 IST pre-open run and that is not staleness). Omit `failDays` for a "sparse by nature" datasource (insider filings, IPOs, bulk deals) so it only ever warns, matching `insider-trades-recency`'s existing style — a hand-rolled bespoke check is still fine for anything needing custom logic beyond simple freshness (coverage %, enum/range validation, plausibility bounds), the factory is only for "is this table still getting fresh rows." Only a hand-rolled `evaluate()` (not the factory) is needed for a genuinely internal/derived table (model registries, RL Q-tables, weight-history bookkeeping) — those are ML state, not datasources, and don't belong in this mandate.

## Vendor-onboarding freeze: REMOVED 2026-11-13 (owner instruction)

The 2026-08-30 rule that asked for a named hypothesis and a graded feature backlog before onboarding any new vendor, and called a feature or vendor column that stays ungraded for 6+ months a removal candidate, is gone: new data sources may be onboarded. What still applies without it is what was already mandatory and separate: the `live_datasource` test and the `dataQualityChecks.ts` freshness check above for every new fetcher, and a new column reaching a production blend only with a backtest reading (`verify-gate.mjs` enforces that for scoring-surface diffs; `measurement.md`). The removed text is in git history (`git log -S"Vendor-onboarding freeze" -- .claude/rules/data-sources.md`).

## A source that stops returning data: ASK, don't conclude "dead" (added 2026-09-05)

**Whenever a datasource stops returning data — 404, 401/Unauthorized, an empty body, a
restructured response — report it to the user and ask, before concluding it is dead and before
hunting for a replacement yourself.** This is a standing user instruction, not a judgement call,
and it applies to every case rather than only to obviously-broken URLs.

**Order, reconciled with the later instructions (2026-09-13, 2026-10-04):** first run the cheap
lookups that need no one else (discovery registry, `--find-alternates`, repo grep, route-by-route
probes; see "Endpoint discovery registry" below and `bugs-data-layer.md`'s mandatory sequence), then
ask with that per-route evidence. What this section forbids is declaring a source dead, or
swapping in a non-equivalent substitute, without asking.

Ask for either an alternative URL **or a captured browser fetch / DevTools network entry** from
the working site. Name the captured-fetch option explicitly — it is the one that actually works.

**Why this is a rule and not a preference.** NiftyTrader had been recorded here as dead for
weeks: `webapi.niftytrader.in` answered every request with
`{"result":0,"resultMessage":"Unauthorized: You are not authorized to access this resource."}`.
That was verified three independent ways on 2026-09-05 — plain `requests`, full browser headers,
and `curl_cffi` Chrome TLS impersonation (the JA3 fix that works for Trendlyne) — plus a check
that the site issues **no cookies at all** and that the API host sends no `Set-Cookie`. The
endpoint also returned a *distinct* `Url not found` for unknown routes, proving the route existed
and was gated. Every one of those measurements was correct, and the conclusion drawn from them
("no client-side change can fix this") was correct too — and completely useless.

The user then pasted a captured `fetch(...)` from their browser. The vendor had simply **moved
the API**: `webapi.niftytrader.in/webapi/*` → `www.niftytrader.in/api/niftytrader/*`. Measured
route by route, 6 dead routes came back immediately — `option/option-chain-data`,
`Symbol/other-stock-spot-data` (INDIA VIX), `symbol/psymbol-list`, `symbol/stock-index-data`,
`symbol/today-spot-data`, `symbol/top-gainers-data` — and they require **no token, no cookie and
no headers at all**. 27 files across `.py` and `.ts` were pointing at a retired host.

**The lesson to generalise:** *"I have proven this endpoint cannot be made to work"* is not the
same as *"this data is unobtainable."* A vendor that moved, versioned, or re-fronted its API is
indistinguishable from one that revoked access, when observed only from outside. The user has a
logged-in browser and its network tab holds the answer; asking costs one message and no tokens.

**Three things that are still yours to do, not the user's:**

1. **Verify a user-supplied alternative route by route, not in aggregate.** Of NiftyTrader's 19
   routes: 6 were fixed by the move, 8 already worked on both hosts (so no regression risk), and
   3 fail on *both* — meaning they are a separate, still-open problem the migration does not
   solve. Reporting "the fix works" without that breakdown would have hidden the remaining 3.
2. **Determine the MINIMUM the new call needs.** Test with headers, then without each one. Here
   the answer was "nothing" — which turned a fix that would have required storing a JWT with a
   3-week expiry into a plain base-URL change with no credential to rotate. Do not store a
   user-supplied cookie/token in the repo before checking whether the endpoint needs it; if it
   genuinely does, it belongs in `.env`, never in code.
3. **Trace consumers per payload family before letting one retired sub-route fail a parent job.**
   A provider page can mix canonical facts with proprietary identifiers and several independently
   consumed sections. On 2026-10-10, `sync_tl_index_map.py` made the critical weekly data-prep job
   depend on Trendlyne's retired sector/industry analysis route, even though
   `trendlyne_sector`/`trendlyne_industry` had no code reader. The consumed `trendlyne` index ids
   remained available from the healthy global-index endpoint, while canonical stock sector and
   industry facts already came from MoneyControl/Yahoo. Search every reader first; preserve old
   provider ids, keep refreshing the live consumed family, and remove an unused dead family from
   the critical path. Do not substitute another vendor's ids into a proprietary-id namespace.

Related failure shape, different cause: a vendor that answers but *rations* — see
`trendlyne_waf_request_allowance_2026_08_17` in memory and `so_option_chain_fetcher.py`'s
`resume_order()`. A cumulative request allowance also presents as "this source doesn't work",
but no amount of asking helps there; rotation does.

### Market-data atlas (`127.0.0.1:8090`, added 2026-12-12) — search it by concept, always

The sibling repo `D:/Github/urls-explorer` serves a concept-indexed catalog of its captured
endpoints. **Whenever you look for data, a field, an alternate source, or the request shape for a
provider, search it after your own tables and `market_endpoint_registry` and before writing "no
source".** It answers "which provider carries X, under which id, with which parameters".

```powershell
curl "http://127.0.0.1:8090/api/search-data?q=vwap&status=200&limit=30"          # free text over urls, json keys, aliases
curl "http://127.0.0.1:8090/api/search-data?concept=estimates.eps_forecast&status=200"
curl "http://127.0.0.1:8090/api/ontology"      # concepts, relations, datasources (id scheme, headers, caveats), playbooks
curl "http://127.0.0.1:8090/api/endpoints?limit=50"   # paged endpoint list
python D:/Github/urls-explorer/build_market_ontology_db.py --search "vwap"        # same index, CLI (read-only)
```

**Starting it when it is down** (`curl http://127.0.0.1:8090/api/ontology` refuses or times out):

1. Check the port first so you do not start a second copy:
   `Get-NetTCPConnection -LocalPort 8090 -State Listen -ErrorAction SilentlyContinue`. If something
   listens but does not answer, it is wedged: `Stop-Process -Id <OwningProcess>` (confirm in
   `Get-CimInstance Win32_Process -Filter "ProcessId=<id>"` that the command line is `data_atlas_server.py`
   before you stop anything).
2. Check the index exists: `Test-Path D:/Github/urls-explorer/db/market_data_ontology.sqlite` (about 300 MB).
   If it is missing, build it once from the sibling repo (slow, reads `db/urls_v2.db` and the JSON key-value
   catalog; never run it while the server is answering a query):
   `cd D:/Github/urls-explorer; python build_market_ontology_db.py`. A bare run **rebuilds**; only `--search`
   and `--concept` are read-only.
3. Start it detached, bound to loopback only, from the sibling repo (it resolves `db/` and
   `all_market_sources.csv` relative to its own folder):
   ```powershell
   Start-Process python -ArgumentList "data_atlas_server.py","--port","8090" -WorkingDirectory "D:\Github\urls-explorer" -WindowStyle Hidden
   ```
   The interpreter needs that repo's `requirements.txt` (`pip install -r requirements.txt` there if the
   import of `market_data_client` fails). It is stdlib `ThreadingHTTPServer`, no auth: never bind it to
   anything but `127.0.0.1`.
4. Verify with `curl "http://127.0.0.1:8090/api/ontology"` (expect `concepts`, `relations`, `datasources`,
   `playbooks`). A `{"error": "market_data_ontology.sqlite not built"}` body means step 2.
5. Do not call `/api/probe` (the UI's "Probe Live") from an agent loop: it makes real requests to the
   providers. Probe a candidate yourself, once, with the minimum headers.
6. Still down? Use the read-only SQLite fallback below, and say so in your report.

**Service down and cannot start?** Read the file directly and read-only:
`sqlite3.connect("file:D:/Github/urls-explorer/db/market_data_ontology.sqlite?mode=ro", uri=True)`
(tables `datasources`, `endpoints`, `endpoint_kv_fields`, `ontology_concepts`, `ontology_relations`,
`analytical_playbooks`, `concept_field_mappings`; `fts_data_search` is the FTS5 index).

Limits that are not negotiable:

1. **Discovery only.** The atlas is a localhost process over SQLite from another repo. Production code,
   fetchers, jobs and tests never import it or call port 8090; this repo's database is Postgres.
2. **A row is a historical capture, not a live source.** `latest_http_status=200` says it answered once
   (see "An HTTP-200 historical snapshot is not a live source" below). Probe live with the minimum
   headers before trusting it, and onboard through the `onboard-data-source` skill: identity,
   `live_datasource` test, freshness check.
3. **Its concept tags are regexes, not semantics.** `investsights` VWAP is filed under "Fundamentals &
   Estimates"; `screener.membership` alone carries 126k fields. Use the tags to find candidates; never
   copy its domains, mappings or playbook text into the authored ontology as facts.
4. **Identity still comes from our master.** A URL carries whatever id its provider uses; read the
   parameter table in `docs/DATA_SOURCE_INTEGRATION_GUIDE.md` §9.6 and resolve from `nse_stocks`
   (never construct an id). The repo is public: describe endpoint families in docs, keep bulk URL lists,
   sample values and any cookie or token value out of commits.
5. **Terms of use and robots still apply.** An endpoint being in the atlas is not owner approval (see the
   Equisense section).

### Catalog-assisted alternate lookup (added 2026-09-13)

The "grep the repo for an alternate source and probe that too" step is now a query. The
consolidated catalog (`url_endpoints`, 830 endpoint templates — see `docs/DATA_SOURCE_INTEGRATION_GUIDE.md`
§9.2) carries harmonized feature-target names per endpoint; alternates for a failing source's
DATA rank by target overlap, provider, and last-known health (run from `src/server`):

```powershell
python -m url_explorer.ingest --find-alternates "pcr,delivery_pct" --exclude <failing-host>
```

Results are candidates, not verdicts — the route-by-route probing and minimum-header discipline
above still applies. A row whose `verified_json` shows zero HTTP-200 evidence is
access-controlled-or-retired, not confirmed dead; one with a healthy `last_status` was live the
last time `url_explorer` fetched it.

### Endpoint discovery registry — look here FIRST for alternates and for new data (added 2026-09-13)

**Standing instruction (user, 2026-09-13):** whenever a source stops returning data, or you are
exploring whether *any* source carries a metric the platform lacks, query the discovery registry
in the production database **before** grepping the repo, hunting the web, or asking the user.
It lives in `bharat_intel` (:5433), populated outside this repo (built by `urls-explorer`'s
`scratch/build_pg_registry.py`) — nothing in `src/` reads or writes it, so this rule is the only
pointer to it. **How to CALL and PARSE a registry hit is documented in
[`DATA_FETCHING_GUIDE.md`](../../DATA_FETCHING_GUIDE.md)** (repo root) — per-provider headers,
handshakes, POST payloads, JSONP/Trendlyne-matrix unwrapping. Use it, but read the conflicts list
below first: parts of it contradict this file and were measured wrong.

| Object | Rows (live 2026-09-13) | What it is |
|---|---|---|
| `market_endpoint_registry` | 3,408 (2,864 GET / 544 POST) | one row per endpoint that answered 200: `provider`, `data_domain`, `category`/`sub_category`, `scope`, `update_frequency`, `use_case` (prose), `target_url`, `url_template`, `required_params[]`, `request_headers`/`request_payload` (jsonb), `auth_type`, `output_fields[]`, `latency_ms`, `response_bytes`, `sample_info`, `validated_at` |
| `url_candidates_validation_audit` | 4,477 (3,408 ok / 1,069 not) | every candidate probed, incl. failures with `status_code`/`error_msg` — check it before re-probing a URL someone already found dead |
| `v_working_market_endpoints` / `v_stock_screeners` (2,709) / `v_fno_endpoints` (82) / `v_endpoint_discovery_summary` | views | convenience projections |

GIN indexes exist on `output_fields`, `required_params`, and a `to_tsvector` over
`use_case || endpoint_name || category`, so these are cheap:

```sql
-- by intent (most reliable column — see caveats)
SELECT provider, http_method, target_url, url_template, required_params, auth_type, use_case
FROM market_endpoint_registry
WHERE to_tsvector('english', use_case||' '||endpoint_name||' '||category) @@ to_tsquery('english','option & chain');
-- by taxonomy
SELECT ... WHERE category = 'Fundamental Financials & Valuation' AND scope = 'SINGLE_STOCK';
-- by field name (candidate generator only)
SELECT ... WHERE output_fields @> ARRAY['pcr']::text[];
-- was it already tried and failed?
SELECT status_code, error_msg, validated_at FROM url_candidates_validation_audit WHERE url ILIKE '%<host>%';
```

**Live re-read 2026-12-03:** the registry has since been re-validated (2026-11-02..11-19) and some rows
now read `is_working = false` (`SELECT count(*), count(*) FILTER (WHERE is_working), min(validated_at),
max(validated_at) FROM market_endpoint_registry`). The row counts in the table and caveats 1 and 4 below are the 2026-09-13 snapshot;
caveat 1's NiftyTrader point still holds (41 rows on the retired host, none on the new one).

**Order of lookup:** this registry (broadest) → `url_endpoints` /
`--find-alternates` above (recorded discovery and fetch evidence, not current health) → repo grep → ask the
user with the per-route breakdown. Both catalogs are candidate generators; neither is a verdict.

**Caveats measured live 2026-09-13 — do not skip these, each one would mislead you:**

1. **`is_working = true` means "HTTP 200", not "returned data".** All 3,408 rows are `true` /
   `200`, so the flag discriminates nothing. The 41 NiftyTrader rows all point at the **retired
   `webapi.niftytrader.in` host** (see the NiftyTrader section above); probed live, the
   option-chain row returns `200 {"result":0,"resultMessage":"Unauthorized: ..."}` — a 110-byte
   error envelope recorded as working. 153 rows have `response_bytes < 1000`; treat those as
   suspects. Always fetch the candidate yourself and inspect the body.
2. **`output_fields` is a per-provider/category TEMPLATE, not the measured response schema.**
   Only 144 distinct arrays across 3,408 rows; **2,048 Trendlyne rows share one identical array**
   (`stockId, name, lastPrice, changePercent, pe_ttm, marketCap, dvm_score`) — including a
   "Promoter Holding" screener whose own `columns=` param requests FII/promoter/pledge fields and
   no `pe_ttm`. So `output_fields @> ARRAY['pe_ttm']` returns screeners that may not carry it,
   and misses endpoints that do. 147 rows have an empty array. Prefer `use_case` full-text or
   the URL's own `columns=` parameter, then confirm the field in a real response.
3. **`provider` is not normalized** — `MoneyControl` (324) vs `Moneycontrol` (175), `ETnow` /
   `EconomicTimes` / `Economic Times` / `ETnow / Economic Times`. Filter with `ILIKE`, never `=`.
4. **`validated_at` is a single ~15-minute sweep (2026-09-13 11:43–11:57 UTC).** It is a
   snapshot; a row's health is only as current as that date.
5. **A registry hit does not bypass the rest of this file.** Resolve the provider id from
   `stocklist.ts` (never construct it from `url_template`'s example), find the minimum headers
   route by route (`auth_type` is a hint — 12 Akamai/NSE and 12 SapphireBroking session rows),
   add the `live_datasource` test and freshness check, and note that a new column reaches a production
   blend only with a backtest reading (`verify-gate.mjs`, `measurement.md`).

#### Using `DATA_FETCHING_GUIDE.md` — where it is right, and where this repo overrides it

**Verified live 2026-09-13 (trust these):** §3.4 SapphireBroking genuinely needs BOTH the
`sapp_session` cookie from the homepage AND an `Origin`/`Referer` — no cookie → `401 "A valid
session cookie is required"`, cookie without Origin → `403 "Cross-origin requests are not
accepted"`. §3.1 Trendlyne `kayal.trendlyne.com/broker-webview/...` base answers 200 with the
`head`/`body.tableHeaders`/`tableData` matrix it describes. §3.2 ET `screenerByScreenerIdForWeb`
POST with the documented payload returned 200 / 167 records — **ET is reachable again**, contrary
to the 2026-09-12 "host-wide 503" note in `bugs-data-layer.md`; re-probe before treating ET as down.

**Overridden by this repo — do NOT copy these from the guide:**

| Guide says | Why it is wrong here | Do instead |
|---|---|---|
| Header "Status: Verified Live, HTTP 200 … with active response payloads" | 200 ≠ data; see caveat 1 (Unauthorized envelope stored as working) | classify the BODY (ok / empty / error-envelope) on every call |
| §2.1 "every request must carry" the full browser header set | headers are per-route and a token/header can LOWER access (`bugs-data-layer.md`) | start from the guide's set, then isolate the minimum route by route |
| §2.2 / §7 pool 25–50 per host, 20–25 workers, retry only 5xx | Trendlyne rations a cumulative request allowance; 429 is never retried; throttled and empty collapse to the same `[]` | bounded slice + resume-from-DB for Trendlyne; honor `retry_after`; count throttles separately and abort on sustained ones |
| §5 client `_unpack_trendlyne_matrix` keys on `cell["parameter"]` only | the 2026-07-23 corruption was exactly a wrong-key header match; §3.1's own unpacker checks `unique_name` first | reuse the repo's existing Trendlyne parser / `tl_fetch.py`, and assert `assert_looks_like_ticker` on the symbol column |
| §5 / §6 "drop-in production client" | a second generic HTTP client in `src/` duplicates existing fetcher helpers and bypasses the `live_datasource` / freshness mandates | reference it for header/payload shapes only; build the fetcher with `/onboard-data-source` |
| §9 Recipe 1 `output_fields @> ARRAY['pe_ttm']` | `output_fields` is a template (caveat 2) | search `use_case` / the URL's `columns=` param, confirm in a real response |
| §"File Location Reference" `file:///d:/Github/urls-explorer/...` | those links point at a different repo | the guide's copy here is the repo-root file; the CSV/XLSX live only in `urls-explorer` |

## The alternate is often already in your own database — check the TABLE, not just the fetcher (2026-09-18)

**Before concluding that no in-repo source can replace a decayed vendor field, enumerate every
table with a column of that name and measure each one.** AF-20260917-07: Yahoo's
`returnOnEquity` decayed from 86% to 6.1% coverage over six weeks. Four candidate tables carry an
ROE column. I measured `investsights_factor_scores.roe` (Pearson 0.7727 vs yfinance, percent
scale, sign flips), rejected it correctly, and **reported that no drop-in existed — which was
wrong.** The right table was `investsights_fundamentals_history.return_on_equity`: **Pearson
0.9608, same fraction scale, ZERO sign flips**, already fetched daily, already carrying its own
`live_datasource` test and freshness check. Two tables from the SAME vendor held two different
ROE definitions, and I measured the worse one.

`SELECT table_name, column_name FROM information_schema.columns WHERE column_name ILIKE '%roe%'`
takes one second and lists every candidate. Run it before saying "no alternate exists".

**And check whether the constraint is the vendor or your own cap.** The real reason that table
only had 288 symbols was a `--limit 300` default in its fetcher, carrying a `ponytail:` note
saying *"no confirmed rate-limit budget from this provider yet ... widen once a real run's timing
is known."* Nobody had taken that measurement. Taken: **1000/1000 symbols stored in 129 seconds,
zero failures**; six arbitrary symbols from outside the cached universe returned 200 with real
data. Coverage went 287 -> 929 symbols from one run. **A self-documented placeholder cap is a
measurement someone deferred, not a vendor limit — and it will read as "this source doesn't have
the data" forever until someone runs it.** Tell: a `--limit`/`LIMIT` default that is a round
number with a comment explaining why it is provisional.

## Isolating headers: `sec-fetch-site` has a WRONG value as well as a right one (2026-09-18)

`bugs-data-layer.md` records that adding a token can LOWER access. The same is true of a header
with the wrong VALUE, and it is easier to walk into. Probing NiftyTrader with
`sec-fetch-site: same-site` returned **403 on all four routes** — which reads exactly like a
vendor-wide regression, and was very nearly reported as one. With **no headers at all**,
`symbol/top-gainers-data` returns 200/25KB and `option/option-chain-data` 200/145KB. The correct
value is `same-origin` (`niftytraderService.ts` documents this from its own 2026-09-08 probe).

**So the isolation ladder must include the empty set.** Probe bare (no headers) first, then add
one header at a time. Starting from a "realistic browser header set" and subtracting is how a
wrong value hides: every variant carries it, so every variant fails identically and the vendor
looks dead.

**Also distinguish 405 from 401 before concluding a route is gated.** NiftyTrader's two screener
routes answer **405 Method Not Allowed** to a GET — they are POST endpoints. Only when POSTed
with the real payload and a valid Bearer token do they return 401, which is what actually proves
the Prime gate. A 403/405 on a GET proves nothing about entitlement.

## One empty symbol must not discard a valid per-symbol batch (2026-10-14)

An endpoint can return a structurally valid no-data sentinel for one symbol while returning real
rows for hundreds of others. Parse and validate each symbol at the per-symbol boundary; preserve
strict row validation for every payload that claims to contain rows. Never flatten the whole batch
through one strict parser if one expected empty sentinel can raise after all network requests have
already succeeded. AF-20261014-12: NSE `results-comparision` returned HTTP 200 with
`resCmpData: null` for ABFRL, ABINFRA, ATGL and BBOX, while adjacent symbols returned valid lists.
The all-or-nothing comprehension threw on the first null and discarded the valid batch after a
29-minute sweep. The live test's three blue-chip symbols all returned lists, so the sentinel path
needed its own mixed-payload regression.

## An HTTP-200 historical snapshot is not a live source (2026-10-15)

Validate the newest business date/period in a snapshot response, not only its shape and row count.
NSE's `results-comparision` endpoint continued returning five well-formed quarters for thousands
of symbols after NSE moved March-2025-and-later results to Integrated Filing. A full BQA sweep took
four hours, wrote/read 13,715 plausible rows and reported success, while `max(period_end)` remained
2024-12-31 and `max(knowable_at)` remained 2025-02-14. The replacement is the already-canonical
Integrated Filing + XBRL pipeline (`nse_results_filings` -> `nse_filing_financials`), mirrored into
BQA with the real exchange broadcast timestamp. When a provider changes publication routes,
check the provider page's transition notice and the payload's maximum effective date before
optimising retries or loosening a parser.

## Resolve provider IDs from the canonical master before derived membership tables (2026-10-15)

Trendlyne stock endpoints require a numeric `tlid`. `nse_stocks.tlid` is the maintained canonical
mapping; `trendlyne_screener_stocks.stock_id` is derived membership history and contains legacy
symbol-shaped debris. Live: LMW had canonical `tlid=785` but screener `stock_id='LMW'`; the daily
metrics fetcher skipped the canonical table, requested `/LMW/`, and received a deterministic 404.
Resolution order is static mapping → `nse_stocks.tlid` → numeric-only screener fallback. Validate
the identifier shape before constructing the URL. A non-empty provider-id column is not sufficient
evidence that it contains provider IDs.

## Upstox V3 historical minute candles & quote depth (2026-11-11 discovery)

Upstox V3 exposes historical 1-minute and 5-minute OHLCV candles back to January 2022 and 5-level
bid/ask market quote depth. It requires no opaque provider ID: its instrument key format is
`NSE_EQ|{isin}` (or URL-encoded `NSE_EQ%7C{isin}`), which resolves directly from universal `isin`
(`StockMapping.isin`, 99% populated in `stocklist.ts`).

- **Minute candles endpoint**: `GET https://api.upstox.com/v3/historical-candle/NSE_EQ%7C{isin}/minutes/{interval}/{to_date}/{from_date}`
  (`interval`: `1` or `5`; date format: `YYYY-MM-DD`; maximum date range per request: 1 month).
  Tested live: 375 one-minute bars returned per session for tested tickers (INFY, HDFCBANK).
- **Full market quote & depth**: `GET https://api.upstox.com/v3/market-quote/quotes?instrument_key=NSE_EQ%7C{isin}`
  returns 5-level bid/ask depth and timestamped quotes.

**CRITICAL GOTCHA — Retrospective corporate-action adjustment on minute candles:**
Upstox retroactively applies bonus and split adjustments to historical minute bars. For HDFCBANK on
2025-01-03 (preceding the 1:1 bonus of 2025-08-26), the first-minute open was ~₹842 (half the raw NSE
daily open of ₹1684.50) with ~2x volume. **Never mix Upstox minute candles with raw exchange daily bars
without verifying and documenting the adjustment basis.** Minute OHLCV cannot prove historical first-seen
availability, queue position, or fill probability.

**Third source for bad 15-minute days (2026-12-24, AF-20261221-05).** `.../minutes/15/{to}/{from}` needs no login and answers
where ET and MoneyControl do not: 951 of 1,140 leftover bad symbol-days passed the exchange gate (range, close, bar count, volume, open/close order).
Candles arrive newest first. Use it through `repair_intraday_bad_bars.py --step plan` (default sources UPSTOX, MC); the gate rejects adjusted days.

## Prices have one referee: the exchange file (2026-12-24, AF-20261224-92)

`nse_universe_history` (bhavcopy) decides. `reconcile_stock_ohlcv_from_bhavcopy.py` corrects the daily bars; `intraday_day_check.py`
keeps a 15-minute session only when it matches, else replaces it from Upstox, then MoneyControl, else takes it out. Live 15-minute
bars are provisional until `intraday_day_check` has a `verified` row. A new program that writes either table fails
`test_price_table_writers.py` until it is listed there with the step that checks its rows. For a wrong history range run
`intraday_day_check.py --from .. --to .. --dir ..` (dry run), then `--apply`; do not write another repair script.

## Zerodha Kite CLI (checked 2026-12-24, v0.2.10, signed out)

`kite historical candles` (1-minute to daily, with OI), `kite options chain` and `kite market quote` are free with a Zerodha login and
need no Kite Connect subscription. **Not usable by a job:** login is typed by hand with 2FA and expires about 06:00 IST every day. The same
session can place orders (a command is a preview until `--confirm`), so never keep its token on the server. Candle depth and
adjustment basis are untested: nobody has signed in. `https://api.kite.trade/instruments` (CSV, about 10 MB, no login) is the
useful part: every NSE/BSE/NFO contract with lot size and tick size, a cross-check for F&O membership and symbols.

## TejHQ keyless market data & corporate actions (2026-11-11 discovery)

TejHQ (`api.tejhq.dev`) provides keyless endpoints keyed directly on the canonical NSE `symbol`:

- **Raw EOD OHLCV**: `GET https://api.tejhq.dev/v1/ohlcv/nse/{symbol}?from={YYYY-MM-DD}&to={YYYY-MM-DD}`
- **Corporate actions**: `GET https://api.tejhq.dev/v1/actions/{symbol}` returns structured bonus,
  split, cash dividend amounts, ex-dates, and ratio numerator/denominator (`ratio_num`, `ratio_den`).
- **Whole-market daily snapshot**: `GET https://api.tejhq.dev/v1/snapshot/nse?date={YYYY-MM-DD}`.
  Tested live on 2024-03-02: 2,129 shared symbols matched official NSE closes within ₹0.011.

**Caveats:**
1. **Omission of non-EQ series**: The snapshot omitted 288 rows present in NSE's security-wise file,
   including 158 SME (`SM`) series and 20 `ST` series. It is an EQ-only snapshot.
2. **Keyless limit**: Keyless requests return only unadjusted raw prices. Requesting adjusted history
   returns HTTP 401 `key_required` (requires a free API key from the provider).

## NSE official feeds: Legacy Bhavcopy recovery, Pre-Open auction & MarketWatch

Empirical audits in `urls-explorer` verified three high-value official exchange access paths:

1. **Legacy Bhavcopy Archive (BE / trade-to-trade recovery)**:
   Modern `sec_bhavdata_full` exchange files omit certain non-EQ series on historical dates. Legacy
   bhavcopies hosted at `https://archives.nseindia.com/content/historical/EQUITIES/{YYYY}/{MON}/cm{DDMONYYYY}bhav.csv.zip`
   recovered 57 previously missing observations across 5 tickers (E2E, GEEKAYWIRE, MASKINVEST,
   MHLXMIRU, NDRAUTO) as verified `BE` series rows. Check the legacy bhavcopy ZIP archive before
   declaring historical exchange price data missing for trade-to-trade or surveillance-stage stocks.
2. **Pre-Open Market Auction**:
   `GET https://www.nseindia.com/api/market-data-pre-open?key=ALL` returns indicative equilibrium price,
   matched quantity, order quantities, and pre-open gap during the auction window (09:00–09:08 IST).
   **Rule**: Must be captured strictly during the auction with provider and local observation timestamps;
   fetching post-open only captures the final static state and loses intermediate order book dynamics.
3. **MarketWatch NextApi**:
   `GET https://www.nseindia.com/api/NextApi/apiClient/marketWatchApi?functionName=getIndicesData&symbol=NIFTY%2050`
   (or `NIFTY%20500`) provides real-time constituent quotes (`lastPrice`, `previousClose`,
   `lastUpdateTime`). Requires verifying `container.marketStatus.market == 'CM'` and `marketStatus == 'open'`.

## MoneyControl corporate actions & multi-decade financials pagination

1. **Structured corporate actions by section**:
   `GET https://api.moneycontrol.com/mcapi/v1/stock/corporate-action?deviceType=W&scId={mcsymbol}&section={section}&start=0&limit={limit}`
   Valid sections: `d` (dividends), `b` (bonus), `s` (splits), `bm` (board meetings). Returns announcement
   dates, ex-dates, and record dates.
2. **Multi-decade quarterly results pagination**:
   `GET https://appfeeds.moneycontrol.com/jsonapi/stocks/quarterly_results_responsive?sc_id={mcsymbol}&type_format={quarterly|cons_quarterly}&start={start}&limit=40`
   Paginates cleanly via `start=0, 40, 80...` with `limit=40`. Tested live back to 1998 (over 28 years of
   quarterly financials). Consolidated (`cons_quarterly`) typically has fewer historical periods than
   standalone (`quarterly`).
3. **Market breadth snapshot**:
   `GET https://api.moneycontrol.com/mcapi/v1/indices/chart/exchange-advdec?ex=N` returns active advances,
   declines, and unchanged counts.

## Chart-history endpoints and their adjustment basis: MoneyControl techCharts vs ET (2026-12-08 probe)

These are dated observations for the sampled instruments, not current health guarantees or universal adjustment
contracts. An observed ET `EQ` alias is not permission to construct provider identifiers by suffix: resolve and verify
the returned NSE identity/ISIN per instrument before production use.

Both answer anonymously in TradingView UDF shape (`s`, `t`, `o`, `h`, `l`, `c`, `v`). Measured against TEJ raw closes
on BEL, TECHM, TRENT, E2E, DBEIL, VGL, TMPV and RELIANCE:

| | MoneyControl `priceapi.moneycontrol.com/techCharts/indianMarket/stock/history` | ET `etapi.indiatimes.com/charts/mrkts/history` |
|---|---|---|
| symbol | plain NSE symbol (`BEL`) | NSE symbol + `EQ` (`BELEQ`); bare `BEL` is a different (likely BSE) series |
| price adjustment | split, bonus **and demerger** (TMPV smooth across 2025-10-14) | split and bonus; demerger **not** adjusted; VGL's 5:2 split applied as /3.5 (a fake +40% day) |
| volume adjustment | yes | **no** (pre-bonus volume is raw) |
| dividends | not adjusted | not adjusted |
| intraday bars | back-adjusted | **raw** (TECHM 15-min reads 1,839 the day before its 1:1 bonus) |
| `resolution` | `1`,`3`,`5`,`15`,`30`,`60`,`1D`,`1W`,`1M`; anything else is an explicit error / `no_data` | `1`,`5`,`15`(`30` returns 15),`60`,`1d`; `1w`/`1M`/`W` return DAILY; unknown values (`15m`,`5m`,`1h`,`240`) silently return 1-MINUTE bars |
| depth | daily from listing; 5/15/30/60-min exactly 1 year; 1/3-min capped by `countback` | daily to 2003+; 15-min from 2020-08; 60-min from 2023-07; 1-min ~11 months; a 5-min full range errors at the CDN, fetch in chunks |
| window | **`countback` decides**: last countback+1 bars ending at `to`, past `from`; `countback=0` errors | `from`/`to` honoured for daily; `countback=0` = no limit |
| quirks | 15-min sums to daily volume within 0.1% and its 15:30 bar carries the official close; occasional zero-volume 15:15 bar | hourly series has an extra `15:01` bar larger than the day; 15:15 15-min bar always zero volume; **15-min `o` and `c` are exchanged on most sessions since mid-2026** and volume is often partial (AF-20261224-91); 1-min has duplicate timestamps; one intraday close disagreed with the daily close (TECHM 2026-11-30) |

`techCharts/indianMarket/stock/marks?symbol=X&from=..&to=..&resolution=1D` returns the symbol's whole corporate-action
history whatever the window: `label` D (dividend amount) / B (bonus ratio) / S (split ratio) / R (rights ratio +
premium), `time` = ex-date, details as HTML in `text`. It omits demergers and capital reductions (AQYLON) and has
some `Rs.0.00` dividend rows.

Use: MC daily is the reference series for basis checks (`scripts/ohlcv_mc_basis_scan.py`, AF-20261208-04); a break
against it still needs the exchange raw value before a repair. ET is the only one with 15-min history before the last
year, stored raw and adjusted with a verified factor table. Both re-adjust history after the fact, so record the
adjustment basis with every stored bar.
The basis-scan CLI writes a partial report but exits nonzero for failed fetches, absent overlap or invalid prices.
Its `common_dates` count covers usable positive finite price pairs; a zero-break report is not proof of full coverage.

## Economic Times screener V2 pagination protocol & page-clamp trap

Tested across `screenerByScreenerIdForWeb`, `technical-data`, and `intraday-stats` (POST endpoints):

- **Page size**: Supports `pagesize=1000` (and up to `10000` for saved and technical screens), allowing
  full-universe ingestion in 1–2 requests rather than tens of 25-row requests. Intraday stats cap at 5,000.
- **1-based `pageno`**: Page index starts at `1`, not `0`.
- **Page-clamp trap on saved screens**: When requesting `pageno=2` on a screen whose total records fit on
  page 1, the response echoes `requestObj.pageno: 2` but sets `pageSummary.pageno: 1` and **re-returns
  page 1 rows**. Never evaluate pagination termination from `requestObj.pageno`; terminate strictly when
  `pageSummary.pageno >= pageSummary.totalpages`.
- **Sector breadth**: `GET https://etmarketsapis.indiatimes.com/ET_Stats/sectorperformance?pagesize=25&exchange=NSE&pageno=1`
  returns 25 top sectors with `marketCapPercentChange` and `lasttradeddate`.

## NiftyTrader dual-auth & stale contract protocol

1. **Host update**: `www.niftytrader.in/api/niftytrader/*` is the active host; `webapi.niftytrader.in` is retired.
2. **Dual-token requirement for webapi routes**: Account login (`user_email`, `user_password`) yields a Bearer
   token. Webapi data requests additionally require a short-lived `x-api-key`, which the browser frontend
   retrieves and caches in `niftytrader-api-key-cache-v1`. Both credentials must be sent if calling webapi routes.
3. **Stale chain trap**: Calling `/api/option/option-chain-data` with an empty `expiryDate=` returns historical
   or stale options (e.g. contracts from May 2026). Always supply an explicit `expiryDate=YYYY-MM-DD`.
4. **Cross-symbol inventory trap**: `/api/Symbol/symbol-expiry-all` returns expiries across multiple symbols
   even when queried for a specific ticker; always filter rows by `symbol_name`.

## MarketsMojo pagination limits & blur flags

- **Page size cap**: Uses 1-based `page` and `per_page`. Maximum allowed `per_page` is **50**. Passing
  `per_page=1000` returns HTTP 200 with application error `422`.
- **Blur flag (`is_blur=1`)**: Mover endpoints (`/market_Gainersloser/getData`) and peer endpoints mark
  certain fields with `is_blur=1`. Verify field-level entitlement before consuming.

## Equisense (`equisense.ai/api/v1`, catalogued 2026-12-12, fetched by `equisense_fetcher.py`)

Anonymous, ISIN-keyed JSON; the Equisense templates are in `EQUISENSE_ENDPOINTS` (`endpoint_registry.py`, `enabled=False`) and `url_endpoints`, each description starting `[robots:ALLOWED]` or `[robots:DISALLOWED]`. `robots.txt` disallows `/api/` and opens only a short allow-list (`EQUISENSE_ROBOTS_ALLOWED`: quote, surveillance, snapshot, overview cached, revenue-mix, shareholdings, PEAD, delivery, big-bulls stock, concalls streaming/today, `concall/last?symbol=`, chart `period=6M`).  The owner approved three families on 2026-12-12: results glance, filings glance and the concalls list, fetched only by `equisense_fetcher.py` (honest user agent, one request per 1.5 s, page caps, stops at the first stored page, job `equisense-sync` daily 18:15 IST). Tables `equisense_results` / `equisense_filings` / `equisense_concalls` are append-only versions keyed `(id, content_hash)`; join as-of on `first_seen_at` (ours), never on the vendor's epoch, and join on `symbol` (resolved from ISIN), never `vendor_symbol`. **2026-12-13: the owner widened this to every catalogued route, as an ALTERNATE source that spreads load off single vendors and ruled the robots-disallowed ones in as well.** Five market-wide feeds were added (`deals` = smart-money/recent, `big_bulls`, `top_gainers`, `patterns`, `events`; tables `equisense_deals` / `_big_bulls` / `_top_gainers` / `_patterns` / `_events`, same versioning). They are ADDITIONAL tables: never swap one into a reader in place of an incumbent without asking, because equivalence is only proven where stated. Measured against our own tables 2026-12-13: top-gainers `pChange` and `cmp` match our `stock_ohlcv` on 47 of 47 resolved names; bulk deals match NSE `nse_bulk_block_deals` net quantity exactly on 15 of 17 shared symbols, the other two being vendor `HFT` rows that net round-trips per client (HPL 56,670 against NSE's raw 142,595), and its five NSE gaps are SME names absent from `nse_stocks`. Its patterns (`shapes-v4`) are a different construction from `mc_chart_patterns` and are NOT a substitute. `events` is a POST with its parameters in the QUERY STRING (a JSON body is ignored and returns type OTHER) and 1-based pages. Still catalog-only, on purpose (2026-12-13): the per-ISIN routes (expectations, overview, snapshot, shareholdings, delivery, bulk/block/insider/SAST by ISIN), about 2,300 requests (~1 h at the 1.5 s pace) per family. Measured field sets say they are NOT drop-ins for the InvestSights data that fails most: `expectations` is an AI implied-growth model (`impliedGrowth`, `ciGrowthEstimate`), `snapshot` carries annual metrics and narrative, neither has a PE-band history, TTM ratios (ROE, ROCE, Piotroski, Altman) or DCF. Crawl one only when a named reader needs that exact field, with a sliced resumable run; the InvestSights failures themselves were fixed and closed on 12-12 (AF-20261210-10/-11/-14, AF-20261212-01). Do not raise the pace; do not turn the fetcher into a crawler. Match on ISIN (59.8% of its ISINs are in `nse_stocks`); its `symbol` is stale for renamed companies. Premium fields arrive as locked teasers, list routes clamp `pageSize` to 50, `/events` is POST-only. Before building a fetcher, check the table you would write against `delivery_trend_fetcher`, the shareholding tables and the bulk/insider tables, which it largely duplicates.

## EquityPandit / CMOTS (`cocode`; catalogued 2026-12-22, quarterly results fetched by `cmots_quarterly_fetcher.py`)

Two anonymous hosts, no key, no cookie, all HTTP 200 on 2026-12-22: `uapi.equitypandit.com/serve/api/v1/` (market-scans, ratings, pivot calculator, corporate events) and `equitypanditfinancial.cmots.com/api/` (CMOTS, a licensed data vendor: price charts, results, balance sheet, cash flow, shareholding, fund holdings, company background, directors, 221 indices). **The key is the vendor company code `cocode`, not the ticker.** Resolve it from the NSE symbol through `scripts/stocklist.json` / `src/data/stocklist.ts` (`cocode`, 2,592 of 2,592 rows, no two rows share one, mirrored in both files by `test_stocklist_cocode_is_complete_unique_and_mirrored_in_the_ts_copy`). It came from `market-scans/stocks?perPage=100&currentPage=N` (the paging parameter is `currentPage`, not `page`: `page` is ignored and returns page 1 forever; 6,921 records, NSE and BSE), matched on ISIN then symbol with 0 disagreements. Proof of ownership: 60 of 60 random rows return the same ISIN in `CompBackground/{cocode}`. `?search=` takes a symbol or name, not an ISIN. `nse_stocks.cocode` is the mapping master's column (migration `20261222100000`; `cmots_quarterly_fetcher.py --sync-cocodes` fills it by ISIN, 2,575 of 2,575 ACTIVE rows on 2026-12-22, none shared; DQ check `nse-stocks-cocode-unique`), the JSON/TS files mirror it.

The 25 routes are in `CMOTS_ENDPOINTS` (`endpoint_registry.py`, `enabled=False`, provider `EquityPandit/CMOTS`) and synced into `ai_endpoint_registry` by `extra_endpoints_fetcher.py --registry-only`. Measured against our own tables 2026-12-22 (ADANIPOWER): daily OHLC from `PricechartData` equals `stock_ohlcv` on every price (volume there is RAW and ours is split-adjusted: 2,235,524 x 5 = 11,177,620); `QuarterlyResults/{cocode}/44/C` matched `nse_filing_financials` exactly for ADANIPOWER (Net Sales 19,438.68, PAT 7,019.32 for 2026-09-30) but NOT in general: over 504 consolidated quarters of the first 100 names, revenue is within 1% of the NSE filing on 89% and profit on 93% (199 pairs at the 50-name slice: 88% / 88% / owners' profit 82%). The misses are definition differences (NSE `pat` against the vendor's Reported PAT, revenue lines such as ADANIGREEN's) and NSE originals later amended (AARTIIND 2026-09-30: the amended filing matches the vendor, the original does not). So it is depth, not a drop-in; the DQ check `cmots-quarterly-vs-nse-filings` watches the share. The `/S` routes are STANDALONE and differ (17,415.64 against 19,438.68), so the `S`/`C` suffix is the statement basis; `ShareHoldPattern` and `ShareHoldPatternSummary` are byte-identical; shareholding categories, MF holdings and FCF/capex already sit in `marketsmojo_shareholding_history`, `stock_mf_holdings` and `tl_financial_quality`. The `ratings` route is a vendor score (fundamental/technical/final out of 10 with a same-sector rank): a hypothesis, never a ranker input (`scoring-authority.md`). The pivot and technical-summary routes are derivable from our own bars. What is NOT already held: 44 quarters of consolidated results per name (our NSE-filing table keeps about 5), full cash-flow line items, a second authority for price basis. **Fetched (owner said yes 2026-12-22): only consolidated quarterly results**, `cmots_quarterly_results` (symbol, basis C/S, period_end, typed revenue/total income/PAT/EPS + every non-zero line as JSONB, versioned by `content_hash`) and `cmots_fetch_state`, for the served core universe (`core_only`), weekly job `cmots-quarterly` (Wednesday 17:30 IST, stalest first, 44 quarters on first sight then 8, 1.5 s pace, stops itself at 70 min, standalone only where the vendor has no consolidated statement). Traps measured: lines are keyed by NAME because `RID` differs between the C and S payloads; `RID 0` rows are headers; the vendor sends `0.0` for not-applicable, so all-zero lines are dropped; the route returns 44 quarters at most (`60` errors, `100` returns 10); a bank can use the 44-row industrial layout while NBFCs and insurers use a 76-row finance layout. **Not point-in-time:** the first crawl stamps eleven years with one `first_seen_at`, so a reader uses the exchange filing time or a filing deadline after `period_end` for old quarters. Intended readers `earnings_preview.py:196` and `q2_drift_shadow_arm.py`, neither wired; nothing here reaches a score without a measured edge. Every other route stays catalog-only: crawl one only for a named reader, sliced and resumable, at a polite pace (about 2,600 requests per route family).

## Specialized catalog feeds: StockEdge, SapphireBroking, TapeTide

- **StockEdge**: `GET https://api.stockedge.com/Api/IPODashboardApi/GetOngoingIPOs` provides structured ongoing
  and upcoming IPO details, issue sizes, price bands, and dates.
- **SapphireBroking**: Requires fetching a homepage session cookie (`sapp_session` from
  `https://stocks.sapphirebroking.com/`) combined with `Origin: https://stocks.sapphirebroking.com` and
  `Referer` headers before calling market breadth endpoints.
- **TapeTide**: `GET https://ai-chat.tapetide.com/insights/{symbol}?period_type=quarterly` provides
  AI-structured earnings summaries and document metadata.
