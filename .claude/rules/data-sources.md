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

Read before adding a fetcher, a provider, or a table keyed on a provider-issued id. This is the checklist; the evidence, worked
failures, start steps and full vendor notes are in `docs/rules-history/data-sources.md`. **Grep that file for the vendor or the
section name; never load it whole.**

## RULE ZERO — never conclude data is unavailable until you have searched for it here

Before writing "no source covers this" or asking the owner, search all of these, in order. It applies to a missing FIELD as much as
to a missing source: report "X lacks it, Y has it", never just "unavailable" or "NULL by design".

1. **Our tables:** `information_schema.columns WHERE column_name ILIKE '%<thing>%'`, then COUNT the non-nulls in each candidate and
   compare values. Two tables from one vendor can hold different definitions of the same name.
2. **Our scripts:** `graphify query "<thing> backfill"`, or grep `backfill_*`, `*_sync`, `*_fetcher`.
3. **The catalogs:** `market_endpoint_registry`, `url_endpoints`, `url_candidates_validation_audit` (already tried and failed?),
   `src/server/ontology/datamap/external_sources.txt` (our verdict per address), and the optional local corpus `urls_v2.db`
   (gitignored; the deleted list is `git show c2ceae0e^:unique_urls.txt`). Then the market-data atlas, below.
4. **Vendors already wired in:** MoneyControl, Trendlyne, NiftyTrader, MarketsMojo and InvestSights send far more than we read.

A round-number `--limit` default with a "provisional" comment is our own cap, not a vendor limit: measure it.

### Canonical Identifier

The **NSE symbol** is the only canonical id. Every provider id is derived from it, never the reverse.

### Provider ID Map

| Provider | Field | Format | Example |
|---|---|---|---|
| NSE / internal, TejHQ | `symbol` | uppercase ticker | `HDFCBANK` |
| Yahoo Finance | _(derived)_ | `symbol + ".NS"` | `HDFCBANK.NS` |
| MoneyControl | `mcsymbol` | opaque short code | `HDF01` |
| Trendlyne | `tlid` / `tlname` | numeric / slug | `533` / `hdfc-bank-ltd` |
| ET / ETnow | `companyid` | numeric string | `9195` |
| ISIN | `isin` | 12 characters | `INE040A01034` |
| MarketsMojo | `stockid` (its own id, not MoneyControl's) | numeric string | `592009` |
| Tickertape | `tickertape_sid` | slug / ticker | `HDFCBANK` / `AUFI` |
| Upstox V3 | _(derived from isin)_ | `"NSE_EQ\|" + isin` | `NSE_EQ\|INE040A01034` |
| BSE | `scripcode` / `fincode` | numeric | `500180` / `132921` |
| EquityPandit / CMOTS | `cocode` | positive integer | `17808` |

- **Prove a MoneyControl code** with `https://priceapi.moneycontrol.com/pricefeed/nse/equitycash/{code}` (`NSEID`, `isinid`). Never
  accept an autosuggest hit that does not carry the symbol, nor write a code another active stock carries.
- **MarketsMojo** data routes need `Referer: https://www.marketsmojo.com/`; resolve a missing id with `scripts/fetch_marketsmojo_stockid.py`.
- **Tickertape:** map through `(symbol, isin, tickertape_sid)`, and check the quote's age and its prior close.

### Resolution Files

- **`nse_stocks` (Postgres) is the live mapping master.** Python reads it, through `stock_codes.load_stock_rows()`; never open `stocklist.json` directly.
- `src/data/stocklist.ts` / `scripts/stocklist.json` mirror it for the TypeScript resolvers. A difference is a defect: prove it by ISIN and fix both.
- `src/data/nseStocks.ts` is symbol and basic facts only. `src/server/stockMapping.ts` holds the lookups.
- New listings get their vendor codes from the Saturday `nse-sync` (`scripts/fill_vendor_codes.py`), proven by ISIN.

### Resolution Order (for any new provider)

Mapping master, then the provider's autocomplete (cached), then ISIN. **Never guess or construct an opaque id.** Check the id's shape
before building the URL: `trendlyne_screener_stocks.stock_id` holds symbols as well as ids, so prefer `nse_stocks.tlid`.

### Adding a New Provider

Find its id type; add a `StockMapping` field and an `nse_stocks` column only for an opaque id; fill it by script and expect gaps; add a
resolver in `stockMapping.ts` like `resolveMoneycontrolSymbol`; cache by uppercase symbol.

### Adding a New Data Source (MANDATORY test + monitoring requirements)

Use the `onboard-data-source` skill. Every fetcher, new or existing, needs **both**:

1. **One `@pytest.mark.live_datasource` test** that hits the real endpoint for one well-known name through the fetcher's own resolver,
   parser and DB-write function, then reads the row back (`assert_non_empty_response`, `assert_looks_like_ticker`,
   `assert_numeric_and_finite` in `src/server/tests/live_datasource_helpers.py`). Skipped unless `RUN_LIVE_DATASOURCE_TESTS=1`; run it by hand before merging.
2. **A freshness check** ("Freshness-check mandate" below).

A TypeScript test that calls the network is gated by the same variable:
`describe.runIf(process.env.RUN_LIVE_DATASOURCE_TESTS === '1')`. A mocked test does not replace either item: a parser that fell back to
"column 0" wrote URLs into `symbol` on about 2.1M rows and only a real request showed it.

### Index Resolution

Indices use `indexData` in `stockMapping.ts` through `getIndexMapping(query)`, not `StockMapping`.

## The parameters are part of the source

Look up each parameter in `docs/data-source-parameters.md` and try another value before judging a source. MoneyControl `financialType` /
`requestType`: S = standalone, C = consolidated; store which one it was. An id from the wrong scheme gives an empty answer, not an error.

## Composite primary keys for provider-issued ids

- A table keyed on an id a provider issues has the provider in its key: `(source, provider_id)`. Carry `source` through every writer, reader and aggregate.
- The same holds for a natural key two fetchers can both write. Ask: can more than one fetcher write a row for this exact key?
- Judged exception: `so_option_chain` has no `source`; NSE only fills names SmartOptions left empty (`ON CONFLICT DO NOTHING`). NSE open
  interest is in **lots**, the table stores **shares**; missing Greeks are `null`, never 0; URL-encode `&` in symbols.

## Collect only what something reads, and say how long it is kept

Before adding a table, column family or vendor card, name the reader (`file:line`) and the retention, and prune in the writer. With no
reader, do not collect it, unless it cannot be refetched later (order book, pre-open auction): then say so in the writer.

## Fetching many items from one vendor

Use `fetch_utils.fetch_ahead(items, fetch, workers)` with the pause inside `fetch` and writes on one connection. Not for Trendlyne or
NSE, which ration the total number of requests. Fetch monthly data when it is due, not every night.

## Freshness-check mandate

Every datasource table gets a `TABLE_FRESHNESS_CHECKS` entry in `src/server/dataQualityChecks.ts` (one line, through `makeFreshnessCheck()`).
Keep `tradingDayAware: true` unless the table really updates on non-trading days; omit `failDays` for sparse data (IPOs, insider, bulk
deals). Write a custom `evaluate()` only for coverage, range or plausibility. Internal ML state is not a datasource.

## Vendor-onboarding freeze: REMOVED 2026-11-13 (owner instruction)

New sources may be onboarded. Still mandatory: the live test, the freshness check, and a backtest reading before a column reaches a production blend.

## A source that stops returning data: ASK, don't conclude "dead"

1. First the cheap lookups: RULE ZERO above, `--find-alternates`, repo grep, route-by-route probes.
2. Then ask the owner with the per-route evidence, for an alternative URL **or a captured browser fetch (DevTools network entry)**. Never
   declare a source dead or swap in a non-equivalent one without asking. "This endpoint cannot be made to work" is not "this data is
   unobtainable": NiftyTrader had only moved host.
3. Verify a supplied alternative **route by route**, and find the **minimum** it needs (see Isolating headers). A token that is really needed goes in `.env`.
4. Trace the readers of each payload family before one retired sub-route fails a parent job. Never put another vendor's ids in a proprietary-id column.
5. A vendor that rations requests needs rotation and resume (`so_option_chain_fetcher.py` `resume_order()`), not a new source.

### Market-data atlas (`127.0.0.1:8090`) — search it by concept, always

After our tables and the registry, before "no source": `curl "http://127.0.0.1:8090/api/search-data?q=vwap&status=200&limit=30"`
(or `?concept=estimates.eps_forecast`; `/api/ontology` for id schemes and headers). The repo is `D:/Github/urls-explorer`.

- **Down?** Check that port 8090 is free and `db/market_data_ontology.sqlite` exists there, then
  `Start-Process python -ArgumentList "data_atlas_server.py","--port","8090" -WorkingDirectory "D:\Github\urls-explorer" -WindowStyle Hidden`.
  Loopback only. Or read that SQLite file with `mode=ro`. Full steps are in the history file.
- Discovery only: no production code, job or test calls it. A row is a past capture, its tags are regexes, and it is not owner approval.
  Do not call `/api/probe` in a loop. The repo is public: no bulk URL lists, sample values or tokens in commits.

### Catalog-assisted alternate lookup

From `src/server`: `python -m url_explorer.ingest --find-alternates "pcr,delivery_pct" --exclude <failing-host>`. Results are candidates, not verdicts.

### Endpoint discovery registry — look here FIRST for alternates and for new data

`SELECT provider, target_url, required_params, auth_type, use_case FROM market_endpoint_registry WHERE to_tsvector('english', use_case||' '||endpoint_name||' '||category) @@ to_tsquery('english','option & chain')`

- `is_working` / 200 means it answered, not that it returned data: read the body. Check the age of `validated_at`.
- `output_fields` is a template per provider, not the measured response: search `use_case` or the URL's `columns=`.
- `provider` spelling varies: use `ILIKE`.
- [`DATA_FETCHING_GUIDE.md`](../../DATA_FETCHING_GUIDE.md) shows how to call and parse a hit. Do not copy its full header set, its 20-50
  worker pools, its Trendlyne unpacker or its generic client; the history file lists each conflict.

## Isolating headers: `sec-fetch-site` has a WRONG value as well as a right one

Probe with **no headers first**, then add one at a time: a wrong value or an extra token can lower access. 405 on a GET means POST it; only
a 401 to the real method and payload proves a gate.

## One empty symbol must not discard a valid per-symbol batch

Parse and validate per symbol. A `null` sentinel for one name is not a failed batch; stay strict for payloads that claim rows. Test a mixed payload.

## An HTTP-200 historical snapshot is not a live source

Check the newest business date or period in the payload, not only its shape and row count.

## Prices have one referee: the exchange file

`nse_universe_history` (bhavcopy) decides. `reconcile_stock_ohlcv_from_bhavcopy.py` corrects daily bars, `intraday_day_check.py` the 15-minute
ones (`--from .. --to .. --dir ..`, then `--apply`); do not write another repair script. A new writer of either table is listed in `test_price_table_writers.py`.

## Vendor notes (grep the history file for the vendor before using it)

- **Upstox V3:** keyless candles from January 2022, one month a request, newest first. Minute bars are **back-adjusted**: never mix them with raw
  exchange bars. Its index daily closes are our source for Indian indices.
- **TejHQ:** keyless raw daily prices, corporate actions and a whole-market snapshot, EQ series only.
- **NSE:** older BE-series rows are in the legacy bhavcopy zip; the pre-open auction must be captured 09:00-09:08 IST.
- **MoneyControl:** corporate actions by `section` (`d`, `b`, `s`, `bm`); quarterly results page by `start` with `limit=40`.
- **Chart history:** MoneyControl techCharts is adjusted for split, bonus and demerger; ET intraday is raw, ET daily misses demergers, and ET
  returns 1-minute bars for an unknown `resolution`. Store the adjustment basis with every bar.
- **ET screeners:** `pageno` starts at 1; stop on `pageSummary.pageno >= totalpages`, never on `requestObj.pageno`, which repeats page 1.
- **NiftyTrader:** host is `www.niftytrader.in/api/niftytrader/*`; always send `expiryDate`; filter expiries by `symbol_name`.
- **MarketsMojo:** `per_page` is at most 50 (above it: 200 with an error 422 inside); check `is_blur`.
- **Zerodha Kite CLI:** manual daily login that can place orders, so never for a job. `api.kite.trade/instruments` needs no login.
- **Equisense:** owner-approved as an ALTERNATE in its own tables, through `equisense_fetcher.py` only, at its present pace; never swap it into a
  reader without asking. Join on `symbol` and `first_seen_at`.
- **EquityPandit / CMOTS:** keyed on `cocode`; `/S` is standalone and `/C` consolidated; only consolidated quarterly results are fetched, and old
  quarters are not point-in-time. Its ratings are never a ranker input.
- **StockEdge** IPO list, **SapphireBroking** (cookie plus Origin), **TapeTide** summaries: request shapes are in the history file.
