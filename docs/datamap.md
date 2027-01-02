# Data map

What the platform stores, where each field comes from, what it means and whether a signal uses it.
Captured 2026-12-29 from the live databases. This page is generated: change the sources listed under "How it is built", then rebuild.

**The full dictionary has one row per column and per JSON key: `docs/data_dictionary.csv`, 19,097 rows and 12 fields, plus 6,302 rows for keys we do not collect.** This page is the overview and the audit.
The CSV holds sample values from vendors, so it stays on this machine and is not committed. Build it with the commands below.

## Find a field

- Spreadsheet: open the CSV and filter `schema.table` or `column_or_json_path`.
- Shell: `grep -i "delivery" docs/data_dictionary.csv`
- AI agents: search the CSV by table or key and read only the matching rows; the file is about 10 MB. `python -m ontology use "<SQL>"` from `src/server` adds grain and join traps.

JSON keys are written as a path. `[]` is any list element, `{SYMBOL}`, `{DATE}` or `{KEY}` stands for keys that are data, and `<endpoint_id=25>` names the kind of
record when one column holds many shapes. Example: `raw.counterparties[].netQuantity`.

## Summary audit

| Measure | Count |
|---|---|
| Tables and views inspected | 362 |
| Relational columns mapped | 5,055 |
| Distinct JSON key paths mapped | 14,042 |
| of which from the one-off endpoint probe (`url_fetches`) | 7,577 |
| Rows marked `UNMAPPED_NEEDS_REVIEW` | 11 |
| Extracted columns or keys without a row | 0 |

| Database | Schema | Tables | Views | Columns | JSON keys |
|---|---|---|---|---|---|
| bharat_intel | public | 299 | 17 | 4,675 | 13,686 |
| bharat_alpha | alpha | 37 | 0 | 281 | 356 |
| bharat_intel | semantic | 0 | 9 | 99 | 0 |

| Status | Columns | JSON keys | JSON keys, endpoint probe | Meaning here |
|---|---|---|---|---|
| Active (Used in Signals) | 1,398 | 254 | 0 | Scoring, feature, model or entry-rule code reads it, or it is part of a published score table |
| Available (Unused) | 3,312 | 6,165 | 7,577 | Stored and filled, but no signal code reads it; pages and research may |
| Deprecated | 157 | 46 | 0 | The table or the module behind it is retired or dormant |
| Orphaned | 188 | 0 | 0 | Always empty, or the table has no rows |

`Active` means that code reads the field. It does not mean the field predicts returns: nothing here has a proven edge after costs.

**Not covered:** TimescaleDB's internal storage, the test databases, the empty `postgres` database and `automated_stock_db` (9 tables of a separate older project).
There is no `api_json_catalog` or `unique_urls_json_success.csv` on this machine. The nearest is `json_field_catalog` in the separate `urls-explorer` project, a SQLite file
that this platform does not read. Endpoint templates here come from `url_endpoints`, `ai_endpoint_registry` and the fetchers themselves.

## Needs review

| Table | Fields | Unknown | Where it was found |
|---|---|---|---|
| `public.bulk_deals` | `id`, `date`, `symbol`, `clientName`, `dealType`, `quantity`, `price`, `valueCr`, `source` | source_url, source_provider | No script in the repo writes this table. Its 8 rows do not match market prices, so they look like sample data. Use `block_deals`. |
| `public.url_fetches` | `raw_json<endpoint_id=25>[].net_sales` | unit_and_scale | The vendor's answer does not state the unit of net sales. |
| `public.url_fetches` | `raw_json<endpoint_id=251>.a` | source_provider, indian_market_meaning, unit_and_scale | The stored template is `https://h/p/?x`, which is not a real address: a test entry left in the catalog. |

## Unused fields that could help

These are ideas to test, not findings. Before testing one, read "Already tested" in `.claude/rules/measurement.md` and register the test first.
The first group does not need to predict returns to be useful.

| Use | Fields | What it could do | Limits |
|---|---|---|---|
| cost and risk | `nse_universe_history`: `avg_price` | Fill backtests at the day's average price (VWAP), a steadier assumption than the open or close | From 2021-01-01, whole market; raw prices, so adjust for splits |
| cost and risk | `stock_option_features_history`: `straddle_pct`, `atm_iv` | Size positions by the move the options market expects, for example before results | 309 symbols from 2021-01-01. As a direction signal, implied volatility and skew have failed |
| return ideas, untested or not finished | `nse_filing_financials`: `pat_owners` | Post-results drift on the owners' share of profit | Registered for 2027-06-30 beside AF-20261008-42 (AF-20261229-10); no look before that date. The cash-flow version was tested on 2026-12-29: buying fails, avoiding passes narrowly |
| return ideas, untested or not finished | `cmots_quarterly_results`: `revenue`, `pat_owners`, `diluted_eps` | A longer history for the same drift test, back to 2001 | 954 stocks. No publication time: join a filing date or assume the legal deadline |
| return ideas, untested or not finished | `fundamental_observations`: `values_json` | Changes in analyst estimates, stored as they were seen | From 2026-10-24. A forward arm already runs on it; earlier target-revision tests showed no edge |
| return ideas, untested or not finished | `mc_price_forecast`: `high`, `low` | How far analysts disagree, (high - low) / mean, as a risk flag | 992 stocks from 2026-06-30, few dates per stock. Target upside itself reads negative |
| return ideas, untested or not finished | `equisense_filings`: `impact_score` | Rank filings by the vendor's impact score | Capture began 2026-12-12, so older rows were loaded later. Buying on filing headlines has failed so far |
| return ideas, untested or not finished | `equisense_concalls`: `management_guidance` | Raised or lowered guidance as an event | Capture began 2026-12-12. Tone of the call has already failed |
| return ideas, untested or not finished | `tl_financial_quality`: `roce`, `fcf_yield_approx` | Quality screen on return on capital and free cash flow | History starts 2026-07: two quarters at most |

**Unused for a reason.** These have been tested without success or cannot be tested yet:

| Tables | Result |
|---|---|
| `nse_participant_positions` | FII and client futures positions: no edge |
| `et_cashflow_history` | cash flow against profit in the week after results: buying the best fifth fails; avoiding the worst fifth passed narrowly and has faded since 2024 |
| `orderflow_minute` | its spread column was measured once, for the cost table; the rest belongs to a frozen test, do not read it early |
| `nse_short_selling` | reported short selling, alone and with news: no edge |
| `stock_futures_oi_history`, `stock_futures_eod_history` | open-interest change orders stocks correctly but loses after costs; futures carry earns less than it costs |
| `index_option_oi`, `nt_index_oi_eod`, `index_max_pain` | put-call ratio and option skew: no edge |
| `mf_stock_holdings`, `marketsmojo_shareholding_history` | holding changes: only about five usable quarters, so not testable yet |
| `mc_chart_patterns`, `equisense_patterns`, `marketsmojo_technical_history` | daily chart patterns and technical grades as a family: no edge after costs |
| `mc_analyst_ratings`, `trading80_call_alerts` | analyst consensus, target upside and broker calls: zero or negative |
| `sector_rrg_history` | sector strength as a portfolio: no edge; as a filter on single stocks it is untested |

## The same number from several sources

Vendors define these differently, so use the source of truth and do not mix.

| Quantity | Use | Also found in | Traps |
|---|---|---|---|
| Closing price | public.nse_universe_history.close (raw); public.stock_ohlcv.close (split-adjusted) | 13 tables | NSE bhavcopy settles every price dispute; vendor values are snapshots and can be last-traded, not the official close |
| Price to earnings | public.mc_pricefeed_daily.consensus_pe (consolidated, daily) | 18 tables | mc_pricefeed_daily.pe is standalone and consensus_pe is consolidated despite its name; nse_stocks.pe_ratio is today's value only. Never mix the two bases |
| Price to book | public.mc_pricefeed_daily.consensus_pb (consolidated, daily) | 11 tables | mc_pricefeed_daily.pb is standalone; feature_store.pb is empty, its filled twin is price_to_book |
| Market capitalisation | public.stock_fundamentals.market_cap | 14 tables | Unit trap: Yahoo-fed tables hold rupees; InvestSights, MoneyControl and Trendlyne copies hold rupees crore. Divide rupees by 1e7 before comparing |
| Return on equity | public.investsights_fundamentals_history.return_on_equity | 16 tables | Unit trap: fraction (0.15) in Yahoo and InvestSights history, percent (15) in investsights_factor_scores, trendlyne_stock_profile and tl_sector tables |
| Earnings per share | public.nse_filing_financials.eps_basic | 20 tables | The company's own filing with its publication time; vendors mix quarterly, trailing and annual, and standalone with consolidated |
| Delivery percent | public.stock_delivery_data.delivery_pct | 11 tables | From the NSE file; stock_delivery_volume repeats it from another NSE file. Known only after the close |
| Put-call ratio | public.stock_option_features_history.pcr_oi (stocks), public.nt_index_pcr_ts.pcr (indices) | 14 tables | Worked out from the full NSE file; chain-based copies cover only stored strikes. Values of exactly 1.0 were once a default |
| Dividend yield | public.mc_pricefeed_daily.div_yield | 10 tables | Unit trap: fraction in investsights_fundamentals_history, percent elsewhere |
| Promoter holding and pledge | public.nse_shareholding_history.promoter_pct; pledge: public.trendlyne_stock_profile.pledge_pct | 5 tables | Exchange filing, quarterly; vendor copies lag or round |
| Analyst target price | public.analyst_estimates_history.target_mean | 3 tables | The only copy that keeps history, so the only one usable on past dates |
| FII and DII flow | public.fii_dii_flow | 3 tables | NSE provisional cash figures in rupees crore; vendor copies repeat the same release |
| Futures open interest | public.stock_futures_eod_history.open_interest | 5 tables | From the NSE F&O file, in shares. NSE's website and some vendors show lots |
| Bulk and block deals | public.block_deals (merged, read by the features); public.nse_bulk_block_deals (the raw NSE files, to settle a dispute) | 6 tables | block_deals merges NSE, MoneyControl and Tickertape, so count a deal once |
| Insider trades | public.nse_pit_disclosures | 2 tables | The exchange filing itself, with its publication time |
| Sector and industry | public.nse_stocks.sector | 32 tables | One classification for every stock; vendor sector names do not match each other |

## Offered by vendors, not collected

214 addresses with 6,302 keys that vendors offer and no table holds, from the URL list of 2026-12-29. In the CSV their table name starts with `external.`
and their status is `Not collected`; 0 keys still need review. Keys were read from answers captured on 2026-11-18, so check the address again before building on it.
`login` marks NiftyTrader addresses that answer "Unauthorized" without an account. Which source can stand in for which: `docs/data-source-options.md`.

**Worth collecting: 5 addresses**

| Vendor | Address | Gives | Why |
|---|---|---|---|
| InvestSights | `investsights.in/api/v2/ipo/` | New issues: dates, price band, investor quotas, subscription, grey-market premium, anchor lock-in end dates | The only source here of lock-in end dates. The page asks for upcoming issues; status=listed with limit=300 gives 297 listed since May 2026. New issues trail the market when the 90-day lock-in ends (AF-20261229-18) |
| InvestSights | `investsights.in/api/v2/market/economic-events` | Economic calendar with importance, previous, forecast and actual, up to 30 days ahead | MoneyControl lists the current day only. Wired into mc_eco_calendar_fetcher on 2026-12-29 for India and the US (AF-20261204-07) |
| MoneyControl | `api.moneycontrol.com/mcapi/v1/quarterly-earning/balance-sheet` | Yearly balance sheet of one company, up to 23 years, standalone and consolidated | Our filings hold total assets for two years only; debt, current assets and share capital by year are stored nowhere. No filing dates: take each year as known only after its results date |
| TejHQ | `api.tejhq.dev/v1/snapshot/nse` | Every NSE share's prices of one day in one call, with ISIN, trades and turnover | Closes equal NSE's file for all 3,036 and 3,025 shares on 28 and 29 December 2026, the same evening. Best stand-in when NSE's site refuses us |
| Trendlyne | `trendlyne.com/equity/api/events/calendar-v2/` | Corporate events of a week for all stocks in one call: dividend, bonus, split, board meeting | Could replace the weekly read of about 2,000 stocks one by one for the same facts, and backs up NSE's filing feed for the bonus and split entry rule |

**Alternate for data we hold: 146 addresses**

| Vendor | Address | Gives | Why |
|---|---|---|---|
| ETNow / Economic Times | `economictimes.indiatimes.com/feed_marketslisting.cms` | Index, sector or company lists, or articles | ET lists already run |
| ETNow / Economic Times | `economictimes.indiatimes.com/viewandrecofeed.cms` | Broker views of the day as news stories | mc_broker_reco and et_calls hold the calls as fields |
| ETNow / Economic Times | `etapi.indiatimes.com/et-screener/sector-listing-data` (empty) | Index, sector or company lists, or articles | ET lists already run |
| ETNow / Economic Times | `etapi.indiatimes.com/et-screener/sector-summary` (empty) | Index, sector or company lists, or articles | ET lists already run |
| ETNow / Economic Times | `etapi.indiatimes.com/et-screener/stats-home-page` | Index, sector or company lists, or articles | ET lists already run |
| ETNow / Economic Times | `etapi.indiatimes.com/ipo/listed-ipos` | Recent listings: issue price, listing price, return, total subscription | Second source for the first-day price of a new listing |
| ETNow / Economic Times | `etmarketsapis.indiatimes.com/ET_MfScreeners/getCategoryList` | Index, sector or company lists, or articles | ET lists already run |
| ETNow / Economic Times | `etmarketsapis.indiatimes.com/ET_Stats/getMarketBand` | Index, gold and currency ticker | Live index sources already run. Not price bands, in spite of the name |
| ETNow / Economic Times | `etmarketsapis.indiatimes.com/ET_Stats/sectorperformance` | Index, sector or company lists, or articles | ET lists already run |
| ETNow / Economic Times | `json.bselivefeeds.indiatimes.com/ET_Community/Gain` | Index, sector or company lists, or articles | ET lists already run |
| ETNow / Economic Times | `json.bselivefeeds.indiatimes.com/ET_Community/corporateannounce` | Company announcements | nse_corporate_announcements is the exchange's own |
| ETNow / Economic Times | `json.bselivefeeds.indiatimes.com/ET_Community/indexsummary` | Index, sector or company lists, or articles | ET lists already run |
| ETNow / Economic Times | `json.bselivefeeds.indiatimes.com/ET_Community/industryListingController` | Index, sector or company lists, or articles | ET lists already run |
| ETNow / Economic Times | `json.bselivefeeds.indiatimes.com/ET_Community/ratioperformance` | Ratios of one company | Same figures as mc_pricefeed_daily |
| ETNow / Economic Times | `json.bselivefeeds.indiatimes.com/ET_Community/sectors` | Index, sector or company lists, or articles | ET lists already run |
| ETNow / Economic Times | `json.bselivefeeds.indiatimes.com/marketband.json` | Index, gold and currency ticker | Live index sources already run. Not price bands, in spite of the name |
| ETNow / Economic Times | `json.bselivefeeds.indiatimes.com/marketband_nifty.json` | Index, gold and currency ticker | Live index sources already run. Not price bands, in spite of the name |
| ETNow / Economic Times | `json.bselivefeeds.indiatimes.com/markets_bse.json` | ET home page for BSE | One call, but only 5 rows a list |
| ETNow / Economic Times | `json.bselivefeeds.indiatimes.com/markets_nse.json` | ET home page: movers, 52-week lists, corporate actions, currencies | One call, but only 5 rows a list |
| ETNow / Economic Times | `json.bselivefeeds.indiatimes.com/technicalscreener.json` | Technical lists | ET screeners already run |
| ETNow / Economic Times | `marketservices.indiatimes.com/marketservices/companyshortdata` | Index, sector or company lists, or articles | ET lists already run |
| ETNow / Economic Times | `sas.indiatimes.com/TechnicalsClient/getRSI.htm` | RSI list | We compute RSI |
| InvestSights | `investsights.in/api/v2/consistency/leaderboard/bottom` | Companies whose management met or missed its own guidance | equisense_concalls.guidance_delivery holds the same idea per company |
| InvestSights | `investsights.in/api/v2/consistency/leaderboard/top` | Companies whose management met or missed its own guidance | equisense_concalls.guidance_delivery holds the same idea per company |
| InvestSights | `investsights.in/api/v2/investors/vijay-kumar-reddy` | Holdings of one known investor | equisense_big_bulls and the shareholding filings |
| InvestSights | `investsights.in/api/v2/market-pulse/items` | Vendor's news feed and its counts | investsights_announcement_intel already stores the items that matter |
| InvestSights | `investsights.in/api/v2/market-pulse/summary` | Vendor's news feed and its counts | investsights_announcement_intel already stores the items that matter |
| InvestSights | `investsights.in/api/v2/market/commodities` | Gold, silver, oil and metals prices | mc_global_snapshot holds them |
| InvestSights | `investsights.in/api/v2/market/earnings-season` | Results declared this season, beats and misses, by sector | Our calendar and eps_surprise hold it; 74% of the companies had no estimate |
| InvestSights | `investsights.in/api/v2/market/economic-indicators` | US series (inflation, jobs, rates) and India repo rate, inflation, GDP growth, 10-year yield | macro_indicators holds these from FRED and others |
| InvestSights | `investsights.in/api/v2/market/ideas` | Prices, returns, movers or lists by the vendor | We compute these from NSE prices |
| InvestSights | `investsights.in/api/v2/market/popular-stocks` | Prices, returns, movers or lists by the vendor | We compute these from NSE prices |
| InvestSights | `investsights.in/api/v2/market/related/{symbol}` | Prices, returns, movers or lists by the vendor | We compute these from NSE prices |
| InvestSights | `investsights.in/api/v2/market/sector-rotation` | Sector returns, relative strength quadrant, top members | sector_rrg_history already takes the vendor's rotation graph |
| InvestSights | `investsights.in/api/v2/market/stock-history/{symbol}` | Prices, returns, movers or lists by the vendor | We compute these from NSE prices |
| InvestSights | `investsights.in/api/v2/market/stock-price/{symbol}` | Prices, returns, movers or lists by the vendor | We compute these from NSE prices |
| InvestSights | `investsights.in/api/v2/market/stock-returns/{symbol}` | Prices, returns, movers or lists by the vendor | We compute these from NSE prices |
| InvestSights | `investsights.in/api/v2/market/today-focus/count` (empty) | Prices, returns, movers or lists by the vendor | We compute these from NSE prices |
| InvestSights | `investsights.in/api/v2/market/top-movers` | Prices, returns, movers or lists by the vendor | We compute these from NSE prices |
| InvestSights | `investsights.in/api/v2/news/` | News list | Same stories as our news feeds |
| MarketsMojo | `frapi.marketsmojo.com/Stocks_Returnanalysis/stock_return_beta` | Returns against the index over many periods, beta | We compute these |
| MarketsMojo | `frapi.marketsmojo.com/screener/search` | Peers or search | Reference data |
| MarketsMojo | `frapi.marketsmojo.com/stocks_Returnanalysis/returnAnalysis` | Returns against the index over many periods, beta | We compute these |
| MarketsMojo | `www.marketsmojo.com/technical_card/getPeersData` | Peers or search | Reference data |
| MoneyControl | `api.moneycontrol.com/mcapi/v1/earnings/result-calendar` | Number of results by day | Our earnings calendar |
| MoneyControl | `api.moneycontrol.com/mcapi/v1/explore/explore-market` | Page, search or list data | Reference data we hold |
| MoneyControl | `api.moneycontrol.com/mcapi/v1/fno/options/getStrikePrice` | Page, search or list data | Reference data we hold |
| MoneyControl | `api.moneycontrol.com/mcapi/v1/marketinfo/getMarketInfo` | Page, search or list data | Reference data we hold |
| MoneyControl | `api.moneycontrol.com/mcapi/v1/proscanner/scanner-landing-detail` | Page, search or list data | Reference data we hold |
| MoneyControl | `api.moneycontrol.com/mcapi/v1/quarterly-earning/capital-structure` | Paid-up shares and capital by year | Paid-up capital by quarter is already in marketsmojo_financials_history. Dilution and buybacks were tested on it on 2026-12-29: no edge |
| MoneyControl | `api.moneycontrol.com/mcapi/v1/quarterly-earning/cash-flow` | Yearly cash flow of one company, 12 to 16 years | et_cashflow_history holds the yearly cash flow; this checks it and may reach further back |
| MoneyControl | `api.moneycontrol.com/mcapi/v1/quarterly-earning/peers-comparison` | Peer group with valuation and return ratios | Same figures as mc_pricefeed_daily and our own sector table |
| MoneyControl | `api.moneycontrol.com/mcapi/v1/quarterly-earning/profit-loss` | Yearly profit and loss account of one company with growth of each line | marketsmojo_financials_history has the lines by quarter since 2012 |
| MoneyControl | `api.moneycontrol.com/mcapi/v1/sector/gainer-loser` | Page, search or list data | Reference data we hold |
| MoneyControl | `api.moneycontrol.com/mcapi/v1/stock/market-depth` | Best five buy and sell orders of one stock | nse_orderbook_depth is the exchange's own |
| MoneyControl | `api.moneycontrol.com/mcapi/v1/stock/search` | Page, search or list data | Reference data we hold |
| MoneyControl | `api.moneycontrol.com/mcapi/v1/stock/technical-trend` | Page, search or list data | Reference data we hold |
| MoneyControl | `api.moneycontrol.com/swiftapi/v1/mutualfunds/getScreenerCollection` | Page, search or list data | Reference data we hold |
| MoneyControl | `api.moneycontrol.com/swiftapi/v1/returns/stock` | Page, search or list data | Reference data we hold |
| MoneyControl | `appfeeds.moneycontrol.com/jsonapi/stocks/quarterly_results_responsive` | Quarterly results, banks included, with bad loans | The NSE filings; bank fields are useful for checking |
| MoneyControl | `appfeeds.moneycontrol.com/jsonapi/stocks/yearly_results_responsive` | Yearly results | The NSE filings |
| MoneyControl | `priceapi.moneycontrol.com/pricefeed/usMarket/bond/{instrument}` | US 10-year yield with its changes | macro_indicators holds it from FRED |
| MoneyControl | `priceapi.moneycontrol.com/techCharts/indianMarket/stock/marks` | Page, search or list data | Reference data we hold |
| MoneyControl | `priceapi.moneycontrol.com/techCharts/intra` | Page, search or list data | Reference data we hold |
| MoneyControl | `priceapi.moneycontrol.com/technicalCompanyData/oiData/getFnoOiTrends` | F&O stocks with open-interest change and build-up label, several per call | We build this from the exchange's daily file. Useful intraday only; the labels have no edge |
| MoneyControl | `www.moneycontrol.com/mc/widget/stockdetails/getChartInfo` | Page, search or list data | Reference data we hold |
| NiftyTrader | `api.niftytrader.in/api/Option/historical-greeks` | Greeks by strike through the day | nt_* tables already store the index greeks |
| NiftyTrader | `api.niftytrader.in/api/Option/intraday-greeks` | Greeks by strike through the day | nt_* tables already store the index greeks |
| NiftyTrader | `api.niftytrader.in/api/Option/max-pain-intraday-chart` | Option open interest, max pain or premium through the day | Same content as the nt_* tables and index_option_oi |
| NiftyTrader | `api.niftytrader.in/api/Option/trending-oi-data` | Option open interest, max pain or premium through the day | Same content as the nt_* tables and index_option_oi |
| NiftyTrader | `api.niftytrader.in/api/Other/date-list` | Price, symbol, sector or expiry list | Reference data we hold from NSE |
| NiftyTrader | `api.niftytrader.in/api/Other/high-low-chart-data` | New highs and lows through the day | market_breadth |
| NiftyTrader | `api.niftytrader.in/api/Resource/derivative-summary-data` | Futures and options summary by contract | Current on www.niftytrader.in, frozen at May 2026 on api.niftytrader.in. We have the exchange file |
| NiftyTrader | `api.niftytrader.in/api/Symbol/symbol-fut-expiry-all` | Price, symbol, sector or expiry list | Reference data we hold from NSE |
| NiftyTrader | `api.niftytrader.in/api/Symbol/symbol-strike-price-list` | Price, symbol, sector or expiry list | Reference data we hold from NSE |
| NiftyTrader | `api.niftytrader.in/api/Symbol/top-gainers-historical-data` | Price, symbol, sector or expiry list | Reference data we hold from NSE |
| NiftyTrader | `mf.niftytrader.in/api/historical-data` | Price, symbol, sector or expiry list | Reference data we hold from NSE |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Analysis/symbol-analysis-data` | Price, symbol, sector or expiry list | Reference data we hold from NSE |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Option/delta-option-chain` (empty) | Option open interest, max pain or premium through the day | Same content as the nt_* tables and index_option_oi |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Option/max-pain-intraday-chart` | Option open interest, max pain or premium through the day | Same content as the nt_* tables and index_option_oi |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Option/opt-simulator-expiry-lot-list` | Option open interest, max pain or premium through the day | Same content as the nt_* tables and index_option_oi |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Option/option-chain-calculator-data` | Full option chain with greeks | Fourth source for the option chain |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Option/option-hottest` | Option open interest, max pain or premium through the day | Same content as the nt_* tables and index_option_oi |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Option/option-premium-chart-data` (empty) | Option open interest, max pain or premium through the day | Same content as the nt_* tables and index_option_oi |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Option/trending-oi-data` (empty) | Option open interest, max pain or premium through the day | Same content as the nt_* tables and index_option_oi |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Option/trending-oi-data-specific` | Option open interest, max pain or premium through the day | Same content as the nt_* tables and index_option_oi |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Option/volatility/dashboard/arbitrage` | Volatility pages: VIX rank, implied against realised volatility, skew, expected move, events | iv_features.py computes these from the NSE file. Good for checking ours |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Option/volatility/dashboard/charts` | Volatility pages: VIX rank, implied against realised volatility, skew, expected move, events | iv_features.py computes these from the NSE file. Good for checking ours |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Option/volatility/dashboard/controls` | Volatility pages: VIX rank, implied against realised volatility, skew, expected move, events | iv_features.py computes these from the NSE file. Good for checking ours |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Option/volatility/dashboard/events` | Volatility pages: VIX rank, implied against realised volatility, skew, expected move, events | iv_features.py computes these from the NSE file. Good for checking ours |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Option/volatility/dashboard/expected-move` | Volatility pages: VIX rank, implied against realised volatility, skew, expected move, events | iv_features.py computes these from the NSE file. Good for checking ours |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Option/volatility/dashboard/kpi` | Volatility pages: VIX rank, implied against realised volatility, skew, expected move, events | iv_features.py computes these from the NSE file. Good for checking ours |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Option/volatility/dashboard/regime` | Volatility pages: VIX rank, implied against realised volatility, skew, expected move, events | iv_features.py computes these from the NSE file. Good for checking ours |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Option/volatility/dashboard/screener` | Volatility pages: VIX rank, implied against realised volatility, skew, expected move, events | iv_features.py computes these from the NSE file. Good for checking ours |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Other/ai-news-pagination` | News list | Same stories as our feeds |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Other/date-list` | Price, symbol, sector or expiry list | Reference data we hold from NSE |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Other/high-low-chart-data` | New highs and lows through the day | market_breadth |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Resource/bulk-deal-data` | Bulk deals by day | nse_bulk_block_deals is the exchange's own file |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Resource/contrubutors-date-list` | Price, symbol, sector or expiry list | Reference data we hold from NSE |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Resource/derivative-summary-data` | Futures and options summary by contract | Current on www.niftytrader.in, frozen at May 2026 on api.niftytrader.in. We have the exchange file |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Resource/fno-lot-size` | Lot size of every F&O contract by month | The NSE F&O file carries it |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Resource/index-contribution` | Index points added or taken by each member | Can be worked out from weights and prices |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Screener/industry-list` | Price, symbol, sector or expiry list | Reference data we hold from NSE |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Screener/screener-group-list` | Price, symbol, sector or expiry list | Reference data we hold from NSE |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Symbol/delta-symbol-expiry-list` | Price, symbol, sector or expiry list | Reference data we hold from NSE |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Symbol/future-expiry-chart-data` | Price, symbol, sector or expiry list | Reference data we hold from NSE |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Symbol/future-expiry-data` (empty) | Price, symbol, sector or expiry list | Reference data we hold from NSE |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Symbol/sector-list` | Price, symbol, sector or expiry list | Reference data we hold from NSE |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Symbol/sector-wise-data` | Price, symbol, sector or expiry list | Reference data we hold from NSE |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Symbol/stock-iv-data` | Implied volatility of one symbol through the day | One call per symbol; iv_features.py computes it from the NSE file |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Symbol/stock-list` | Price, symbol, sector or expiry list | Reference data we hold from NSE |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Symbol/symbol-ltp-chart` | Price, symbol, sector or expiry list | Reference data we hold from NSE |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Symbol/symbol-strike-price-list` | Price, symbol, sector or expiry list | Reference data we hold from NSE |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Symbol/today-prev-spot-data` | Price, symbol, sector or expiry list | Reference data we hold from NSE |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Symbol/trading-fno-list` | Price, symbol, sector or expiry list | Reference data we hold from NSE |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Symbol/trading-stock-list` | Price, symbol, sector or expiry list | Reference data we hold from NSE |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/symbol/symbol-expiry-list` | Price, symbol, sector or expiry list | Reference data we hold from NSE |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/usstock/global-market` | Price, symbol, sector or expiry list | Reference data we hold from NSE |
| NiftyTrader | `www.niftytrader.in/api/resource/contributors-data` | Index points by member over a period | Can be worked out from weights and prices |
| StockEdge | `api.stockedge.com/Api/DealsDashboardApi/GetLatestBulkDeals` | Latest bulk deals with the buyer or seller | Ten rows a page; nse_bulk_block_deals is complete |
| StockEdge | `api.stockedge.com/Api/IPODashboardApi/GetOngoingIPOs` | Issues open now: dates, price band, shares offered | Second source for nse_ipo_calendar |
| StockEdge | `api.stockedge.com/Api/MarketHomeDashboardApi/GetLatestFIIAndMainIndices` | FII and DII flow beside the index | fii_dii_flow |
| StockEdge | `api.stockedge.com/Api/SectorDashboardApi/GetSectorPeerList/{id}` | Members of a sector with price and valuation | Our sector table |
| StockEdge | `api.stockedge.com/Api/SecurityDashboardApi/GetTechnicalIndicators/{id}` | Indicators of one stock | We compute these |
| TapeTide | `screener-api.tapetide.com/api/screener/trending` | Technical events of the day | We compute these |
| TapeTide | `tapetide.com/api/data/v1/insight/index-levels` | Index closes | NSE's own file |
| TapeTide | `tapetide.com/api/screener/sectors` | Sector names | Reference |
| TapeTide | `tapetide.com/api/screener/trending` | Technical events of the day | We compute these |
| TejHQ | `api.tejhq.dev/v1/ohlcv/nse/{symbol}` | Daily prices of one stock with trades | Already used to settle price disputes |
| Tickertape | `analyze.api.tickertape.in/v2/stocks/summary/{symbol}` | Company page: ratios against the sector, holdings, dividends | Same figures as mc_pricefeed_daily and the filings |
| Tickertape | `api.tickertape.in/stocks/charts/intra/{symbol}` | Quotes, charts, peers or events | We hold these from NSE and MoneyControl |
| Tickertape | `api.tickertape.in/stocks/charts/peers/{symbol}` | Quotes, charts, peers or events | We hold these from NSE and MoneyControl |
| Tickertape | `api.tickertape.in/stocks/info/{symbol}` | Company profile with ratios and labels | Same figures as mc_pricefeed_daily |
| Tickertape | `api.tickertape.in/stocks/infolite/` | Company profile with ratios and labels | Same figures as mc_pricefeed_daily |
| Tickertape | `api.tickertape.in/stocks/performers` | Quotes, charts, peers or events | We hold these from NSE and MoneyControl |
| Tickertape | `api.tickertape.in/stocks/quotes` | Quotes, charts, peers or events | We hold these from NSE and MoneyControl |
| Tickertape | `api.tickertape.in/stocks/summary/{symbol}` | Quotes, charts, peers or events | We hold these from NSE and MoneyControl |
| Tickertape | `gms-api.tickertape.in/market/{symbol}/status` | US and world quotes and market hours | mc_global_snapshot and Yahoo |
| Tickertape | `gms-api.tickertape.in/quotes/{symbol}/latest` | US and world quotes and market hours | mc_global_snapshot and Yahoo |
| Tickertape | `gms-api.tickertape.in/us/securities/info` | US and world quotes and market hours | mc_global_snapshot and Yahoo |
| Tickertape | `quotes-api.tickertape.in/quotes` | Quotes, charts, peers or events | We hold these from NSE and MoneyControl |
| Trendlyne | `smartoptions.trendlyne.com/phoenix/api/dashboard/all` | F&O home page: index breadth, FII and DII, most active contracts, position-limit use | Our NSE files hold the same |
| Trendlyne | `smartoptions.trendlyne.com/phoenix/api/fno/GetStockLivePrice/` | Live price and returns | Three live price sources already run |
| Trendlyne | `smartoptions.trendlyne.com/phoenix/api/options/oi/chart/` | Open interest by strike, max pain, put-call ratio, one contract's greeks | Third source for the option chain |
| Trendlyne | `smartoptions.trendlyne.com/phoenix/api/upcoming/events/flatdata/` | Upcoming events of F&O stocks | Same content as the events calendar |
| Trendlyne | `trendlyne.com/api/next/financials/tab/{id}/annual-results/` | Quarterly and yearly accounts with ratios of one company | Same statements as the NSE filings and marketsmojo_financials_history. Trendlyne limits our requests, so do not add more |

**Page context only: 12 addresses**

| Vendor | Address | Gives | Why |
|---|---|---|---|
| ETNow / Economic Times | `mcxlivefeeds.indiatimes.com/mf/featuredschemes.htm` | Mutual fund lists | Not about shares |
| ETNow / Economic Times | `mcxlivefeeds.indiatimes.com/mf/returnlatestfund.htm` | Mutual fund lists | Not about shares |
| InvestSights | `investsights.in/api/v2/market/digest` | Daily market summary text | Machine-written text |
| InvestSights | `investsights.in/api/v2/market/market-risk-premium` | Equity and country risk premium by country | One number for India, changes a few times a year; for a cost-of-equity estimate on the valuation page |
| MoneyControl | `api.moneycontrol.com/mcapi/v1/indices/fundamentals/epsdetail` | Earnings per share of an index by quarter | For the index valuation page |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Resource/ban-list` | Stocks in the F&O ban, with position-limit use today and yesterday | nse_fo_ban_list comes from the exchange. This adds the percent of the limit for about 218 stocks, so it shows who is close to a ban; the exchange publishes the same figure in its own file |
| StockEdge | `api.stockedge.com/Api/MarketHomeDashboardApi/GetTrendingStockInsights` | Stocks with a new high or unusual activity, as text | We compute new highs |
| Tickertape | `api.tickertape.in/screener/screens/load/{symbol}` | One saved screen with field definitions | Definitions of the vendor's ratios |
| Tickertape | `api.tickertape.in/stocks/commentaries/{symbol}` | Vendor's short sentences on holdings, growth, valuation | Text |
| Tickertape | `ecosystem.api.tickertape.in/mf-screener/query` | Mutual fund table: size, returns, risk | Not about shares |
| Trendlyne | `trendlyne.com/api/next/financials/param-details/` | The vendor's definitions of its account codes | Glossary for Trendlyne codes; already used for this dictionary |
| Trendlyne | `trendlyne.com/api/next/financials/params/` | List of account items | Glossary |

**Not worth collecting: 51 addresses**

| Vendor | Address | Gives | Why |
|---|---|---|---|
| ETNow / Economic Times | `etapi.indiatimes.com/chartpatterns/scanner/api/v1/patterns` | Chart patterns with breakout volume | Stock names are hidden without a paid login; the same family was tested and failed |
| ETNow / Economic Times | `etforex.indiatimes.com/ET_Forex/currencymaster` | Currency list | Reference |
| ETNow / Economic Times | `etinsights.indiatimes.com/ET_TechnicalIndicator/getPriceBehaviourData` | Share of up and down days since 2005 | Vendor's count without costs; we can compute it |
| ETNow / Economic Times | `etinsights.indiatimes.com/ET_TechnicalIndicator/getTechnicalDashboardData` | Past crossings of an indicator and the move after | No costs, no universe; crossings were tested and failed |
| ETNow / Economic Times | `etinsights.indiatimes.com/ET_TechnicalIndicator/getTechnicalMobileDetail` | Past crossings of an indicator and the move after | No costs, no universe; crossings were tested and failed |
| ETNow / Economic Times | `etpwaapi.economictimes.com/request` | Article search | News search |
| InvestSights | `investsights.in/api/v2/content/stock-of-the-day` | One featured stock | Promotion |
| InvestSights | `investsights.in/api/v2/fundamentals/live-quote` (empty) | Live quote, pivots, averages, intraday VWAP | Answered without data on 2026-12-29 |
| InvestSights | `investsights.in/api/v2/fundamentals/moving-averages` (empty) | Live quote, pivots, averages, intraday VWAP | Answered without data on 2026-12-29 |
| InvestSights | `investsights.in/api/v2/fundamentals/pivot-levels` (empty) | Live quote, pivots, averages, intraday VWAP | Answered without data on 2026-12-29 |
| InvestSights | `investsights.in/api/v2/fundamentals/vwap-intraday` (empty) | Live quote, pivots, averages, intraday VWAP | Answered without data on 2026-12-29 |
| InvestSights | `investsights.in/api/v2/market/fmp-dividends` | Upcoming dividends | Empty on 2026-12-29 |
| InvestSights | `investsights.in/api/v2/market/index-valuation` | P/E, P/B, dividend yield of seven NIFTY indices since 2016 | Dates run one session late against NSE's own file, which is free and complete |
| InvestSights | `investsights.in/api/v2/market/market-momentum` | One market momentum score a day | We compute breadth and share above averages from our own prices |
| InvestSights | `investsights.in/api/v2/market/psychology` | One market mood score a day with five components | One value for the whole market, vendor's own mix |
| MarketsMojo | `frapi.trading80.com/callsapi/getChart/` | Chart of a call alert | Picture data |
| MoneyControl | `api.moneycontrol.com/mcapi/v1/market/seasonality-analysis/search` | Average same-month return by stock | Tested: no edge |
| MoneyControl | `api.moneycontrol.com/mcapi/v1/market/seasonality-analysis/stock-list` | Average same-month return by stock | Tested: no edge |
| MoneyControl | `api.moneycontrol.com/mcapi/v1/stock/estimates/check-forecast` | Whether MoneyControl has a forecast for the stock | Asking first would cost more requests than it saves: 84% of our stocks have a forecast |
| MoneyControl | `api.moneycontrol.com/mcapi/v1/technicals/market-mood` | Market mood gauge | One value for the whole market |
| NiftyTrader | `api.niftytrader.in/api/Option/option-strike-price-chart` | Option strategy builder data | Tool page of the vendor |
| NiftyTrader | `api.niftytrader.in/api/Option/option-strike-price-comparision` | Option strategy builder data | Tool page of the vendor |
| NiftyTrader | `api.niftytrader.in/api/Resource/gap-analysis` | Gap up and gap down lists | We compute gaps; tested, no edge |
| NiftyTrader | `api.niftytrader.in/api/Resource/gap-analysis-date-list` | Gap up and gap down lists | We compute gaps; tested, no edge |
| NiftyTrader | `api.niftytrader.in/api/Resource/open-analysis` | Open equals high or low lists | We compute it from prices |
| NiftyTrader | `webapi.niftytrader.in/webapi/Alert/stock-alert-list` (login) | Price alerts of the signed-in account | Not market data |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Option/option-simulator-expiry-data` | Option strategy builder data | Tool page of the vendor |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Option/option-simulator-future-expiry-data` | Option strategy builder data | Tool page of the vendor |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Option/option-strategy-expiry-list` | Option strategy builder data | Tool page of the vendor |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Option/option-strategy-filter` | Option strategy builder data | Tool page of the vendor |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Other/global-data` | Site settings, broker advertisements | Not market data |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Resource/fibonacci-Default` | Fibonacci levels | Arithmetic on two prices; no test passed |
| NiftyTrader | `www.niftytrader.in/api/niftytrader/Resource/open-analysis` | Open equals high or low lists | We compute it from prices |
| StockEdge | `api.stockedge.com/Api/AlertsApi/GetRelevantListingCategories` | Dates, hours, lists or one price | Reference data we hold |
| StockEdge | `api.stockedge.com/Api/DailyDashboardApi/GetPriceChangePeriodTypes` | Dates, hours, lists or one price | Reference data we hold |
| StockEdge | `api.stockedge.com/Api/ExchangeDashboardApi/GetExchanges` | Dates, hours, lists or one price | Reference data we hold |
| StockEdge | `api.stockedge.com/Api/MarketHomeDashboardApi/GetIntradayChartSecurities` | Dates, hours, lists or one price | Reference data we hold |
| StockEdge | `api.stockedge.com/Api/MarketHomeDashboardApi/GetIntradayDate` (empty) | Dates, hours, lists or one price | Reference data we hold |
| StockEdge | `api.stockedge.com/Api/MarketHomeDashboardApi/GetIntradayMarketTimings` | Dates, hours, lists or one price | Reference data we hold |
| StockEdge | `api.stockedge.com/Api/MarketHomeDashboardApi/GetIntradayPricesByListingID_V2/{id}` | Dates, hours, lists or one price | Reference data we hold |
| StockEdge | `api.stockedge.com/Api/MarketHomeDashboardApi/GetLatestDate` (empty) | Dates, hours, lists or one price | Reference data we hold |
| StockEdge | `api.stockedge.com/api/LatestListingPriceDashboardApi/GetLatestListingPrice/{id}` | Dates, hours, lists or one price | Reference data we hold |
| Tickertape | `api.tickertape.in/stocks/reco/{symbol}` (empty) | Share of analysts with a buy call | Empty on 2026-12-29 for the tested stock |
| Tickertape | `gold.api.tickertape.in/price` | Gold price with tax | mc_global_snapshot holds gold |
| Trendlyne | `trendlyne.com/mapp/v1/stock/web/ohlc/{id}/{symbol}/` | Daily prices of one stock | Trendlyne limits our requests; Upstox, Yahoo and MoneyControl serve prices |
| Trendlyne | `trendlyne.com/mutual-fund/get-mf-analysis-data/` (empty) | Mutual fund pages | Answered without data |
| Trendlyne | `trendlyne.com/mutual-fund/getMFEoD/7383/` (empty) | Mutual fund pages | Answered without data |
| Trendlyne | `trendlyne.com/mutual-fund/getMFdata/` (empty) | Mutual fund pages | Answered without data |
| Trendlyne | `trendlyne.com/mutual-fund/getMFinfo/` (empty) | Mutual fund pages | Answered without data |
| Trendlyne | `trendlyne.com/mutual-fund/mf-index-eod/7383/` (empty) | Mutual fund pages | Answered without data |
| NSE India | `www.nseindia.in/api/NextApi/apiClient/marketWatchApi` (empty) | NSE market watch page | Answered without data |

## Always empty

Tables with no rows: `public.backtest_strategies`, `public.deep_learning_predictions`, `public.mf_portfolio_holdings`, `public.portfolio_holdings`, `public.price_alerts`, `public.signal_portfolio_correlation`, `public.trade_journal`, `public.watchlist`, `alpha.deal`.

| Table | Columns that are always empty |
|---|---|
| `public.cmots_fetch_state` | `last_error`, `last_error_at` |
| `public.confluence_signals` | `ml_trend_probability`, `ai_conclusion` |
| `public.credit_rating_events` | `instrument_type` |
| `public.daily_research_reports` | `error_message` |
| `public.dl_model_performance` | `precision_up`, `recall_up`, `f1_score`, `sharpe_ratio`, `profit_factor`, `sample_count` |
| `public.equisense_results` | `pead_reason` |
| `public.equisense_top_gainers` | `reason` |
| `public.feature_store` | `pb` |
| `public.historical_fundamentals` | `roce` |
| `public.index_option_oi` | `ce_ltp`, `pe_ltp` |
| `public.kg_card` | `retention_note` |
| `public.market_claim` | `superseded_by` |
| `public.market_claim_evidence` | `contribution` |
| `public.market_data_contract` | `unit` |
| `public.market_evidence` | `source_uri`, `content_hash` |
| `public.market_graph_edge` | `object_value`, `valid_from`, `valid_to` |
| `public.market_graph_node` | `valid_from`, `valid_to`, `revision` |
| `public.market_identifier_gap` | `instrument_id` |
| `public.market_instrument` | `valid_to` |
| `public.market_issuer` | `valid_to` |
| `public.market_listing` | `listed_to`, `valid_from`, `valid_to` |
| `public.mc_chart_patterns` | `analyst_name` |
| `public.mc_estimates_hits_misses` | `estimates`, `surprise` |
| `public.nse_bulk_block_deals` | `remarks` |
| `public.nse_pit_disclosures` | `remarks` |
| `public.preopen_snapshot` | `hang_seng_pct`, `nikkei_pct`, `asia_sentiment` |
| `public.screener_bias_overrides` | `corrected_horizon` |
| `public.screener_master` | `created_at`, `updated_at` |
| `public.screener_performance_v2` | `avg_ret_120d` |
| `public.screener_runs` | `params_json`, `records_json` |
| `public.screener_weight_history` | `notes` |
| `public.so_stock_oi_summary` | `fut_price`, `fut_oi`, `fut_oi_chg` |
| `public.stock_fundamentals` | `created_at`, `updated_at` |
| `public.stock_master` | `sector`, `industry` |
| `public.stock_mf_holdings` | `num_funds` |
| `public.strategy_performance` | `best_sector`, `worst_sector` |
| `public.technical_signals` | `ai_insight` |
| `public.tl_financial_quality` | `capex_ttm`, `fcf_ttm`, `ebit_ttm`, `interest_expense_ttm`, `fcf_yield` |
| `public.todos` | `userId` |
| `public.trendlyne_checklist` | `insight` |
| `public.trendlyne_screeners` | `source_tags` |
| `public.users` | `name`, `photoURL` |
| `public.v_technical_signals_current` | `ai_insight` |
| `alpha.external_screen` | `mean_ic` |
| `alpha.instrument` | `industry` |
| `semantic.instrument_master` | `listed_to` |

## Limits of this map

- **Status comes from reading the code**, not from running it. A value handed over in memory or picked by a name built at run time can be missed, so check the code before deleting anything marked unused.
- **36 JSON columns were sampled, 82 were read in full.** A key that appears only in rows that were not read is missing. The table below names each sampled column.
  The totals above are therefore complete for what was read, not a proof that no rarer key exists.
- **Meanings of vendor keys** come from the fetcher code, vendor labels and neighbouring values. Vendors do not publish definitions for most of them.
- **The endpoint probe is old.** `url_fetches` holds one answer per endpoint, mostly from 2026-08-03. Fetch the address again before relying on one.
- **Refresh times** are the scheduled times in IST. A job can fail; the freshness checks show what arrived.

| Sampled JSON column | How it was read | Rows read | Rows in the table (estimate) |
|---|---|---|---|
| `confluence_signals.screener_ids_json` | 429 rows from each of 14 time chunks | 6,006 | 6,892,675 |
| `confluence_signals.screener_names_json` | 429 rows from each of 14 time chunks | 6,006 | 6,892,675 |
| `confluence_signals.screener_weights_json` | 429 rows from each of 14 time chunks | 6,006 | 6,892,675 |
| `equisense_patterns.raw` | ~12000 rows, random blocks | 10,001 | 9,557 |
| `et_marketstats_screener_stocks.raw_data` | ~12000 rows, random blocks | 11,855 | 81,293 |
| `market_claim.object_value` | up to 6000 rows per predicate | 6,000 | 121,755 |
| `market_decision_event.model_versions` | ~12000 rows, random blocks | 12,705 | 158,805 |
| `market_decision_event.quality_snapshot` | ~12000 rows, random blocks | 12,443 | 158,805 |
| `market_decision_event.data_watermarks` | ~12000 rows, random blocks | 12,723 | 158,805 |
| `market_decision_event.veto_reasons` | ~12000 rows, random blocks | 12,464 | 158,805 |
| `market_decision_event.guardrails` | ~12000 rows, random blocks | 11,857 | 158,805 |
| `market_decision_evidence.value_json` | up to 600 rows per metric | 6,000 | 1,365,678 |
| `market_evidence.content` | up to 2000 rows per source_type | 6,000 | 1,031,308 |
| `marketsmojo_technical_history.details` | ~12000 rows, random blocks | 11,020 | 1,751,577 |
| `mover_study_results.detail_json` | ~12000 rows, random blocks | 8,188 | 390,158 |
| `news_sentiment_items.symbols_json` | ~12000 rows, random blocks | 12,463 | 296,805 |
| `recommendation_log.signals_json` | ~12000 rows, random blocks | 419 | 131,668 |
| `recommendation_log.reasoning` | ~12000 rows, random blocks | 11,503 | 131,668 |
| `signal_outcomes.signals_json` | ~12000 rows, random blocks | 826 | 1,945,667 |
| `technical_signal_observations.values_json` | ~12000 rows, random blocks | 13,524 | 5,838,434 |
| `technical_signal_observations.previous_values_json` | ~12000 rows, random blocks | 12,338 | 5,838,434 |
| `technical_signals.signals_json` | ~12000 rows, random blocks | 2,047 | 266,578 |
| `technical_signals.targets` | ~12000 rows, random blocks | 407 | 266,578 |
| `technical_signals.event_type_flags` | ~12000 rows, random blocks | 4,418 | 266,578 |
| `unified_recommendations.screener_names_json` | ~12000 rows, random blocks | 12,112 | 198,373 |
| `unified_recommendations_history.penalties` | ~12000 rows, random blocks | 4,107 | 279,023 |
| `unified_signals.reasoning` | ~12000 rows, random blocks | 11,581 | 336,323 |
| `unified_signals.ai_reasoning` | ~12000 rows, random blocks | 9,538 | 336,323 |
| `v_stock_screeners.request_payload` | first 6000 rows | 438 | view |
| `v_technical_signals_current.signals_json` | first 6000 rows | 6,000 | view |
| `v_technical_signals_current.targets` | first 6000 rows | 6,000 | view |
| `v_technical_signals_current.event_type_flags` | first 6000 rows | 6,000 | view |
| `extra_endpoint_responses.response_json` | up to 176 rows per endpoint_name | 3,534 | 52,291 |
| `mover_snapshots.payload_json` | up to 60 rows per source | 8,182 | 1,490,518 |
| `screener_membership_runs.memberships` | ~12000 rows, random blocks | 78 | 73 |
| `prediction.member_scores` | ~12000 rows, random blocks | 16,676 | 135,729 |

## How it is built

```bash
backend-python/venv/Scripts/python.exe scripts/datamap_extract.py --out logs/datamap_cache.json   # reads both databases, about 3 minutes
backend-python/venv/Scripts/python.exe scripts/build_datamap.py                                   # writes the CSV and this page
backend-python/venv/Scripts/python.exe scripts/build_datamap.py --check                           # is every column and key mapped exactly once?
```

Column meanings come from `src/server/ontology/dictionary/`. Everything else is in `src/server/ontology/datamap/`: `json_meanings.txt` (keys), `extra_columns.txt`
(views and `bharat_alpha`), `external_*` (endpoints we do not store), `lineage.txt` (source addresses and jobs), `overlaps.txt` (duplicates) and `unused_leads.txt`. The build stops if a table has no source, a cited
address is not in the file it cites, or a job does not exist.

## Tables in `bharat_intel`

| Table | Holds | Provider | Refresh | Columns / JSON keys | Fields |
|---|---|---|---|---|---|
| `_migrations` | Bookkeeping for schema changes: one row per migration or idempotent ALTER that the server's startup schema step has applied, so a warm restart does not re-issue them. Rea… | Internal (derived) | Event-driven | 2 / 0 | 0 used, 2 unused |
| `agent_audit_reports` | Daily self-audit of the strategist agent: for each timeframe it grades the previous run's agent_strategy_picks against the latest close (target hit, stop hit or still ope… | Internal (derived) | EOD | 18 / 15 | 0 used, 33 unused |
| `agent_data_scientist_reports` | Daily platform data-health report from the 'data scientist' agent: OHLCV coverage and staleness, fundamentals freshness, the active model's cross-validated AUC, signal re… | Internal (derived) | EOD | 13 / 3 | 0 used, 16 unused |
| `agent_morning_alpha_reports` | Pre-open reading list from the morning-alpha agent: up to five liquid stocks with the most positive news since the last close, each beside the canonical ranker's call. Se… | Internal (derived) | EOD | 5 / 9 | 0 used, 14 unused |
| `agent_optimizer_reports` | Daily log of the optimizer agent: it averages recent agent_audit_reports hit rates, nudges screener_master.weight_override for signal types whose audited hit rate is belo… | Internal (derived) | EOD | 12 / 5 | 0 used, 17 unused |
| `agent_strategy_picks` | Daily top-5 stock picks per timeframe from the strategist agent, with an entry zone around the current price, an ATR-based stop and three R-multiple targets, a blended sc… | Internal (derived) | EOD | 19 / 4 | 0 used, 23 unused |
| `ai_endpoint_registry` | Audit copy of the validated endpoint registry: the hand-curated extra endpoints (curated_extra) plus every row of the root ai_endpoint_memory.json discovery catalogue (ai… | Internal (derived) | Event-driven | 16 / 6 | 0 used, 22 unused |
| `analyst_estimates_history` | Daily point-in-time snapshot of sell-side analyst consensus per stock: number of analysts, consensus rating, the buy/hold/sell split, 12-month price targets and next-year… | MoneyControl | EOD | 13 / 0 | 8 used, 5 unused |
| `app_settings` | Key-value store for runtime state shared across services: job monitor states, learned weights and optimizer outputs, frozen research protocols and their latest reports (p… | Internal (derived) | Event-driven | 3 / 2,066 | 72 used, 1987 unused, 10 deprecated |
| `backtest_strategies` | User-saved backtest strategy definitions from the ML router's saveBacktestStrategy mutation (name, symbol, timeframe and a JSON parameter blob), listed back by getBacktes… | User input | Static | 6 / 0 | 0 used, 0 unused, 6 empty |
| `backtesting_runs` | Stored results of portfolio backtests: the strategy config, summary statistics (return, CAGR, Sharpe, Sortino, Calmar, drawdown, benchmark and alpha, win rate, profit fac… | Internal (derived) | EOD | 24 / 60 | 0 used, 84 unused |
| `block_deals` | Per-deal table of record for NSE bulk and block deals (large negotiated or high-volume trades with a named client), merged from Tickertape, MoneyControl and NSE. feature_… | NSE India + MoneyControl + Tickertape | EOD | 13 / 0 | 9 used, 4 unused |
| `bulk_block_deals` | Raw NSE bulk and block deals captured by delivery_trend_fetcher (NSE live APIs with a MoneyControl deals/list fallback), from which it derives technical_signals.block_dea… | NSE India + MoneyControl | EOD | 10 / 0 | 4 used, 6 unused |
| `bulk_deals` | Legacy bulk-deal table created by moneycontrol_fetcher's schema step for a feature merged 2026-05-19 and reverted 2026-05-21. Nothing writes it; block_deals is the live r… | UNMAPPED_NEEDS_REVIEW | Static | 9 / 0 | 0 used, 0 unused, 9 deprecated |
| `calibration_shadow` | Shadow arm for probability calibration (AF-20261008-17 / AF-20261001-48): an isotonic calibration fitted separately per horizon (1, 5, 15 sessions) on graded technical-si… | Internal (derived) | EOD | 6 / 0 | 6 used, 0 unused |
| `call_attribution` | Grading and failure attribution for every published Buy / Strong Buy (AF-20261119): entry at the next session's open, exit `horizon` sessions later at the open, 25 bps pe… | Internal (derived) | EOD | 25 / 0 | 0 used, 25 unused |
| `cmots_fetch_state` | The CMOTS fetcher's own memory: when each symbol was last asked successfully and how many quarters it answered, so an empty company is not re-asked every run and freshnes… | Internal (derived) | Weekly | 7 / 0 | 0 used, 5 unused, 2 empty |
| `cmots_quarterly_results` | Quarterly income statements from CMOTS (via EquityPandit), consolidated and standalone, with every named line in `lines` and the common lines as typed columns; 44 quarter… | CMOTS / EquityPandit | Quarterly | 15 / 79 | 0 used, 94 unused |
| `company_profiles` | One profile per company: the Trendlyne company description plus an LLM's read of it (high growth scope, in the news for growth, a 0-100 growth score and an analysis text)… | Internal (derived) | Weekly | 8 / 0 | 0 used, 8 unused |
| `concall_takeaways` | InvestSights' AI-written summary of each company's quarterly earnings conference call: a key takeaway and a tone assessment, stored verbatim as reference text (not scored… | InvestSights | EOD | 12 / 0 | 5 used, 7 unused |
| `confluence_signals` | Every 30 minutes, a screener-confluence score per stock: how many and which bullish/bearish screeners flag it, weighted, plus trend, volume, momentum and fundamental over… | Internal (derived) | Intraday/Live | 33 / 4 | 33 used, 2 unused, 2 empty |
| `corporate_actions` | Declared corporate actions per stock (dividends, splits, bonuses, results dates, other) with their ex-date; the input to price-basis adjustment (ohlcv_adjust), outcome re… | NSE India + MoneyControl + Yahoo Finance | EOD | 8 / 0 | 4 used, 4 unused |
| `credit_rating_events` | Credit-rating announcements (upgrade, downgrade, reaffirm) from NSE, resolved to an NSE symbol where the issuer is listed; feeds the ml_ensemble credit_* features. | NSE India | EOD | 9 / 0 | 3 used, 5 unused, 1 empty |
| `daily_research_reports` | The platform's generated pre-market and post-close research report (regime, sentiment, FII flow, top picks, AI blurbs) served by the research router and chatbot. | Internal (derived) | EOD | 12 / 124 | 0 used, 135 unused, 1 empty |
| `dalalos_financial_trends_history` | Quarterly financial trends per stock (revenue, net income, EPS, margins, QoQ/YoY growth) backfilled from MarketsMojo ('Dalalos'), used by earnings_preview and the earning… | MarketsMojo | Static | 20 / 0 | 6 used, 0 unused, 14 deprecated |
| `data_quality_history` | Append-only history of every data-quality check verdict, one row per check per sweep; lets a reader see when a check started failing. | Internal (derived) | EOD | 4 / 0 | 0 used, 4 unused |
| `data_quality_results` | Latest verdict of every data-quality check (one row per check), read by the heartbeat monitor, the ontology and dashboards. | Internal (derived) | EOD | 7 / 0 | 0 used, 7 unused |
| `deep_learning_predictions` | Per-stock predictions of the retired LSTM/TFT deep-learning engine (up/down probabilities at 1/5/15 days, expected return, confidence) plus the realised outcome filled la… | Internal (derived) | Static | 25 / 0 | 0 used, 0 unused, 25 empty |
| `dl_model_performance` | Daily evaluation and drift rows for the deep-learning model (accuracy, AUC, drift score, retrain flag). | Internal (derived) | EOD | 15 / 0 | 0 used, 9 unused, 6 empty |
| `early_hours_predictions` | Pre-open list of stocks expected to move early in the session, scored from the pre-open auction gap, order-book imbalance, delivery spike and corporate actions. | Internal (derived) | EOD | 11 / 1 | 12 used, 0 unused |
| `earnings_calendar_snapshots` | Daily snapshots of the upcoming results calendar (expected result date and consensus EPS/revenue) so a later reader can see what was known on each date. | InvestSights | EOD | 10 / 0 | 3 used, 7 unused |
| `earnings_preview_snapshots` | Pre-results 'earnings preview' scores per stock for the upcoming quarter (equal-weight and learned variants, percentile, decile, features), frozen per as-of date for forw… | Internal (derived) | EOD | 13 / 13 | 26 used, 0 unused |
| `eco_calendar` | Global economic calendar (rate decisions, inflation, PMIs, auctions) with actual, previous and consensus values. | MoneyControl + InvestSights | EOD | 14 / 0 | 0 used, 14 unused |
| `engine_composite_scores` | Equal-weight composite of the per-engine scores per stock per day, a research benchmark for the ranker blend. | Internal (derived) | Weekly | 5 / 0 | 0 used, 5 unused |
| `eps_surprise_history` | Quarterly results versus consensus per stock (net profit, revenue and EPS actual, estimate and surprise) from MoneyControl. | MoneyControl | Quarterly | 13 / 0 | 4 used, 9 unused |
| `equisense_big_bulls` | A named large investor's new, added, trimmed or exited stake (from shareholding patterns) or bulk/block deal, from Equisense big-bulls/changes. | Equisense | EOD | 22 / 24 | 0 used, 46 unused |
| `equisense_concalls` | Earnings and business conference calls with Equisense's AI reading of management tone, guidance and candor. | Equisense | EOD | 26 / 95 | 0 used, 121 unused |
| `equisense_deals` | Bulk, block and insider (SAST/PIT) deals aggregated per (source, trade date, ISIN, side, person category, mode), from Equisense smart-money/recent. | Equisense | EOD | 21 / 24 | 0 used, 45 unused |
| `equisense_events` | Upcoming board meetings for results, from Equisense events (type RESULT). | Equisense | EOD | 14 / 17 | 0 used, 31 unused |
| `equisense_filings` | Exchange announcements (filings) with Equisense's AI headline, summary and impact reading. | Equisense | EOD | 22 / 22 | 0 used, 44 unused |
| `equisense_patterns` | Chart patterns detected by Equisense (range breakouts, bases, inverse head and shoulders...) with pivot, invalidation and stage. | Equisense | EOD | 24 / 52 | 0 used, 76 unused |
| `equisense_results` | Quarterly and half-year results as read by Equisense: reported figures, growth rates and the vendor's AI verdict on the result and its expected post-earnings drift. | Equisense | Quarterly | 35 / 124 | 0 used, 158 unused, 1 empty |
| `equisense_top_gainers` | Equisense's end-of-day top-gainer board with turnover, volume and delivery multiples and the vendor's reason text. | Equisense | EOD | 19 / 38 | 0 used, 56 unused, 1 empty |
| `et_cashflow_history` | Annual cash-flow statement lines (operating, investing, financing) per stock from Economic Times. | Economic Times | Static | 6 / 0 | 0 used, 0 unused, 6 deprecated |
| `et_marketstats_screener_stocks` | Current members of each Economic Times marketstats technical screener, with first/last seen dates. | Economic Times | EOD | 11 / 12 | 4 used, 19 unused |
| `et_marketstats_screeners` | Catalog of Economic Times marketstats technical screeners (label, endpoint, operand/operation rule). | Economic Times | EOD | 13 / 0 | 2 used, 11 unused |
| `et_mf_universe` | Mutual-fund scheme ids discovered on Economic Times, with their AMC, used to drive per-scheme sector-allocation fetches. | Economic Times | Static | 5 / 0 | 0 used, 0 unused, 5 deprecated |
| `etnow_screener_stocks` | Current members of each ET Now screener (fundamental/technical screens), with first/last seen dates. | Economic Times | EOD | 6 / 0 | 4 used, 2 unused |
| `etnow_screeners` | Catalog of ET Now screeners (id, name with description, query condition). | Economic Times | Static | 5 / 0 | 3 used, 2 unused |
| `extra_endpoint_responses` | Raw JSON responses of assorted per-stock vendor endpoints (InvestSights pros/cons, DCF, MF holdings...) cached for parsers. | Several vendors (one per row) | EOD | 4 / 1,597 | 128 used, 1473 unused |
| `factor_edge_history` | Every persisted grading of a score column against forward returns by factor_edge.py (rank IC, hit AUC, calibrated IC p, effective dates, verdict) per table, regime and ho… | Internal (derived) | Weekly | 13 / 0 | 8 used, 5 unused |
| `feature_importance_log` | Feature importances of each trained ml_ensemble model, ranked, for diagnostics and the ML page. | Internal (derived) | EOD | 7 / 0 | 0 used, 7 unused |
| `feature_store` | The daily per-stock feature matrix (technical, volume, options, flows, fundamentals, macro, news, analyst, delivery) plus forward-return labels; the training/research pan… | Internal (derived) | EOD | 112 / 0 | 111 used, 0 unused, 1 empty |
| `fii_dii_flow` | Daily FII/FPI and DII buy, sell and net in Indian cash equities, plus FPI by segment and MF flows; market-wide flow input to features and the money-flow pages. | NSE India + InvestSights + Trade Brains | EOD | 17 / 0 | 3 used, 14 unused |
| `finstack_cashflow_checked` | Bookkeeping of which symbols the finstack cash-flow fetcher has tried and whether the vendor returned data, so it does not re-query empties. | Internal (derived) | Weekly | 3 / 0 | 0 used, 3 unused |
| `finstack_cashflow_history` | Quarterly/annual cash-flow lines (OCF, CFI, CFF, capex, FCF) from the finstack MCP (yfinance-backed). | Yahoo Finance | Static | 9 / 0 | 4 used, 0 unused, 5 deprecated |
| `fno_rollover` | Per-stock F&O rollover around expiry: near/next-month open interest, rollover %, annualised cost of carry, spot and near-month close. | NSE India | EOD | 12 / 0 | 4 used, 8 unused |
| `fundamental_observations` | Append-only change log of vendor fundamental/estimate tables (Trendlyne quality, MC earnings forecast, MC hits/misses): a baseline row then one row per observed change, s… | Internal (derived) | Event-driven | 6 / 71 | 0 used, 77 unused |
| `fundamentals_history` | Daily point-in-time snapshot of key fundamentals per stock (52-week high, Piotroski, D/E, margins, ROE, growth, earnings yield, P/B, market cap, pledge) as known that day… | Internal (derived) | EOD | 14 / 0 | 3 used, 11 unused |
| `gdelt_sentiment` | Daily average news tone per stock from the GDELT global news index, an ml_ensemble sentiment input. | GDELT | Event-driven | 4 / 0 | 0 used, 4 unused |
| `high_flyer_candidates` | Daily list of stocks whose precursor pattern resembles past high flyers (big up-days), with the matched precursors and a score. | Internal (derived) | EOD | 6 / 0 | 0 used, 6 unused |
| `high_flyer_daily_stats` | Per-day summary of the high-flyer retrospective: universe size, number of flyers and divers, recall of each predictor, precursor counts. | Internal (derived) | EOD | 8 / 70 | 0 used, 78 unused |
| `high_flyer_retrospective` | Every big mover of a session (up flyer or down diver) with its return, volume, which of the platform's predictors had called it beforehand, its prior classification and w… | Internal (derived) | EOD | 13 / 0 | 0 used, 13 unused |
| `historical_fno_sentiment` | Daily option-chain sentiment per F&O stock: put/call ratios by OI and volume, max pain, total call and put OI. | NSE India + MoneyControl + NiftyTrader | EOD | 10 / 0 | 7 used, 3 unused |
| `historical_fundamentals` | Weekly point-in-time snapshot of Yahoo Finance valuation and quality ratios per NSE stock, kept so factor research can see what the ratios were on a past date (stock_fund… | Yahoo Finance | Weekly | 17 / 0 | 0 used, 16 unused, 1 empty |
| `index_max_pain` | Per index and expiry, the option max-pain strike, put-call ratio on open interest, and total call/put open interest for the session. Written by two providers side by side… | MoneyControl + NiftyTrader | EOD | 9 / 0 | 0 used, 9 unused |
| `index_option_oi` | Per-strike call and put open interest and day change for NIFTY50 and NIFTYBANK options, the raw chain behind MoneyControl's index_max_pain rows. Read only by dataQualityC… | MoneyControl | EOD | 11 / 0 | 0 used, 9 unused, 2 empty |
| `index_provider_map` | Maps each platform index name to the id a provider uses for it, so index fetchers (MoneyControl OHLC/PE, Trendlyne, NiftyTrader) and indexValuationService.ts can call the… | MoneyControl + NiftyTrader + Trendlyne | Weekly | 3 / 0 | 0 used, 3 unused |
| `index_valuation` | Daily index-level valuation history (P/E, P/B, EPS, dividend yield) for NSE/BSE indices. feature_engineering.py reads NIFTY50 pe as the market-context feature nifty_pe; a… | NSE India + MoneyControl + Trendlyne | EOD | 7 / 0 | 3 used, 4 unused |
| `insider_trades` | Promoter, director and designated-person buy/sell disclosures (SEBI PIT) per stock. insider_features.py turns it into insider_buy_pct_90d and related features read by fea… | MoneyControl + Tickertape | EOD | 11 / 0 | 7 used, 4 unused |
| `insider_transactions` | NSE corporates-pit (SEBI Prohibition of Insider Trading) filings per stock with mode, value and before/after holding percent. Shown on FlowTerminalPage via misc.router.ts… | NSE India | Weekly | 10 / 0 | 0 used, 10 unused |
| `institutional_deal_signals` | MoneyControl's ranked weekly aggregate of the largest institutional bulk/block buyers and sellers per stock. unified_ranker.py sums buy-side deal_value_cr_1w into its sma… | MoneyControl | EOD | 14 / 0 | 4 used, 10 unused |
| `intraday_breadth_snapshots` | Point-in-time intraday market breadth (advancers, decliners, average change and a 0-1 risk-on score) computed from the whole-universe live quote array about every 5 minut… | Internal (derived) | Intraday/Live | 12 / 0 | 2 used, 10 unused |
| `intraday_day_check` | One verdict per stock and session on whether the 15-minute bars in intraday_ohlcv match the exchange's own daily row, and the bars taken out when no source matched. | MoneyControl + Upstox | EOD | 7 / 9 | 0 used, 16 unused |
| `intraday_ohlcv` | 15-minute OHLCV bars (with session VWAP) for NSE stocks and a few indices, the intraday price panel behind the intraday ranker's live price, the intraday outcome resolver… | MoneyControl + Yahoo Finance + Upstox | Intraday/Live | 9 / 0 | 8 used, 1 unused |
| `intraday_recommendation_outcomes` | Same-session paper-trade results of intraday Buy/Sell recommendations on 15-minute bars: entry at the next bar's open, stop/target/close exit, net PnL after costs and WIN… | Internal (derived) | EOD | 14 / 0 | 3 used, 11 unused |
| `intraday_recommendations` | Latest intraday pick per stock per session: the intraday score (screener, breakout and reversal components with regime and news tilts), the Buy/Sell/Hold class, convictio… | Internal (derived) | Intraday/Live | 19 / 0 | 19 used, 0 unused |
| `intraday_recommendations_history` | Append-only trail of every intraday ranker cycle per stock with the PRE-gate class and shadow entry/stop/target, so the outcome resolver can paper-trade the first Buy/Sel… | Internal (derived) | Intraday/Live | 20 / 0 | 0 used, 20 unused |
| `intraday_regime_history` | Every 15-minute intraday regime nowcast (RISK_ON/NEUTRAL/RISK_OFF) with the composite and the inputs that produced it (VIX, MMI, USDINR change, Nifty basis, breadth, PCR)… | Internal (derived) | Intraday/Live | 10 / 0 | 9 used, 1 unused |
| `intraday_session_shadow` | Shadow arm for AF-20261210-06: the intraday screener score computed only from screener members observed in the current session, stored per session so it can be graded aga… | Internal (derived) | Intraday/Live | 6 / 0 | 0 used, 6 unused |
| `intraday_strategy_lifts` | Per learning run, the in-sample win rate and lift of intraday LONG paper trades bucketed by signal dimension (breakout, news, regime, screener breadth, conviction), used … | Internal (derived) | EOD | 8 / 0 | 0 used, 8 unused |
| `investsights_announcement_intel` | Per-stock corporate filings feed (exchange announcements, results, investor presentations, concall transcripts, annual reports, credit ratings, PIT disclosures) from Inve… | InvestSights | EOD | 14 / 19 | 0 used, 33 unused |
| `investsights_factor_scores` | Daily cross-sectional snapshot of InvestSights' advanced-screener row per stock (market cap, price, P/E, ROE, ROCE, D/E, revenue growth, margin, 1-month return). Read onl… | InvestSights | EOD | 16 / 0 | 0 used, 16 unused |
| `investsights_fundamentals_history` | Daily per-stock snapshot of InvestSights fundamentals: TTM statement levels, FMP-computed ratios (including Piotroski and Altman Z), annual growth metrics and an FMP DCF … | InvestSights | EOD | 41 / 0 | 6 used, 35 unused |
| `investsights_pe_band_history` | Per-stock daily P/E-band series: the stock's P/E and five band levels showing where it sits against its own valuation history. InvestSights rows give price-level bands; a… | InvestSights | EOD | 11 / 0 | 0 used, 11 unused |
| `job_heartbeat` | Latest run state of every scheduled job and data-quality check (last status, run/success times, counts, last error, last alert), read by the staleness monitor and dashboa… | Internal (derived) | EOD | 8 / 0 | 0 used, 8 unused |
| `job_run_history` | Append-only log of job runs (status, error, duration), used by failure watch and job reports. | Internal (derived) | Event-driven | 6 / 0 | 0 used, 6 unused |
| `job_sweep_results` | Results of manual job sweeps (each job run once under control, with tables written and row deltas), used to verify the scheduler. | Internal (derived) | Static | 13 / 4 | 0 used, 0 unused, 17 deprecated |
| `kg_alignment` | Knowledge graph of what each table and column means, used by the chatbot and by checks | Internal (derived) | EOD | 7 / 0 | 0 used, 7 unused |
| `kg_binding` | Knowledge graph of what each table and column means, used by the chatbot and by checks | Internal (derived) | EOD | 4 / 0 | 0 used, 4 unused |
| `kg_card` | Knowledge graph of what each table and column means, used by the chatbot and by checks | Internal (derived) | EOD | 15 / 0 | 0 used, 14 unused, 1 empty |
| `kg_class` | Knowledge graph of what each table and column means, used by the chatbot and by checks | Internal (derived) | EOD | 10 / 0 | 0 used, 10 unused |
| `kg_guardrail` | Knowledge graph of what each table and column means, used by the chatbot and by checks | Internal (derived) | EOD | 2 / 0 | 0 used, 2 unused |
| `kg_meta` | Knowledge graph of what each table and column means, used by the chatbot and by checks | Internal (derived) | EOD | 2 / 10 | 0 used, 12 unused |
| `kg_metric` | Knowledge graph of what each table and column means, used by the chatbot and by checks | Internal (derived) | EOD | 19 / 0 | 0 used, 19 unused |
| `kg_property` | Knowledge graph of what each table and column means, used by the chatbot and by checks | Internal (derived) | EOD | 15 / 0 | 0 used, 15 unused |
| `kg_relation` | Knowledge graph of what each table and column means, used by the chatbot and by checks | Internal (derived) | EOD | 12 / 0 | 0 used, 12 unused |
| `kg_term` | Knowledge graph of what each table and column means, used by the chatbot and by checks | Internal (derived) | EOD | 5 / 0 | 0 used, 5 unused |
| `kg_v_class` | Knowledge graph of what each table and column means, used by the chatbot and by checks | Internal (derived) | EOD | 10 / 0 | 0 used, 10 unused |
| `kg_v_column` | Knowledge graph of what each table and column means, used by the chatbot and by checks | Internal (derived) | EOD | 21 / 0 | 0 used, 21 unused |
| `kg_v_dataset` | Knowledge graph of what each table and column means, used by the chatbot and by checks | Internal (derived) | EOD | 12 / 0 | 0 used, 12 unused |
| `kg_v_feature` | Knowledge graph of what each table and column means, used by the chatbot and by checks | Internal (derived) | EOD | 10 / 0 | 0 used, 10 unused |
| `kg_v_guardrail` | Knowledge graph of what each table and column means, used by the chatbot and by checks | Internal (derived) | EOD | 2 / 0 | 0 used, 2 unused |
| `kg_v_metric` | Knowledge graph of what each table and column means, used by the chatbot and by checks | Internal (derived) | EOD | 18 / 0 | 0 used, 18 unused |
| `kg_v_never_feature` | Knowledge graph of what each table and column means, used by the chatbot and by checks | Internal (derived) | EOD | 9 / 0 | 0 used, 9 unused |
| `kg_v_relation` | Knowledge graph of what each table and column means, used by the chatbot and by checks | Internal (derived) | EOD | 10 / 0 | 0 used, 10 unused |
| `kg_v_term` | Knowledge graph of what each table and column means, used by the chatbot and by checks | Internal (derived) | EOD | 7 / 0 | 0 used, 7 unused |
| `kg_vocabulary` | Knowledge graph of what each table and column means, used by the chatbot and by checks | Internal (derived) | EOD | 6 / 0 | 0 used, 6 unused |
| `live_screener_appearances` | Every intraday live-screener hit: which stock matched which filter in which collector run, with price and change at that time. | NiftyTrader | Intraday/Live | 7 / 0 | 3 used, 4 unused |
| `live_screener_outcomes` | Realised returns (intraday, 1, 3 and 5 sessions) after each live-screener appearance, filled by the resolver. | Internal (derived) | EOD | 9 / 0 | 0 used, 9 unused |
| `live_screener_runs` | One row per intraday live-screener collector run with completion counts and errors. | NiftyTrader | Intraday/Live | 7 / 0 | 3 used, 4 unused |
| `macro_asset_prices` | Daily closes and returns of macro assets (crude, gold, DXY, S&P 500, US 10Y) used for macro features and the market mood pages. | NSE India + MoneyControl + NiftyTrader + Yahoo Finance + Tickertape | EOD | 6 / 0 | 5 used, 1 unused |
| `macro_indicators` | Long history of macro indicator values (crude, gold, DXY, S&P 500, US 10Y) back to 2020, used for backfills and regime inputs. | Yahoo Finance | EOD | 5 / 0 | 0 used, 5 unused |
| `market_breadth` | Daily market breadth: share of stocks above the 200-DMA, advance/decline ratio, share at 20-day highs, net new highs minus lows. | MoneyControl | EOD | 6 / 0 | 6 used, 0 unused |
| `market_claim` | Semantic layer: one claim per published recommendation (subject stock, predicate, value, stance, horizon), with when it became available; the auditable statement of what … | Internal (derived) | EOD | 11 / 3 | 0 used, 13 unused, 1 empty |
| `market_claim_evidence` | Links each claim to the evidence items behind it and whether each supports, opposes or only contextualises it. | Internal (derived) | EOD | 5 / 0 | 0 used, 4 unused, 1 empty |
| `market_data_contract` | Versioned data contracts per dataset (grain, cadence, time semantics, training use) generated from the ontology cards, so consumers can check what a dataset promises. | Internal (derived) | EOD | 14 / 12 | 0 used, 25 unused, 1 empty |
| `market_data_watermark` | Completeness watermark per dataset publish (expected/accepted/rejected rows), so a reader knows whether a ranker batch was complete. | Internal (derived) | EOD | 12 / 0 | 0 used, 12 unused |
| `market_decision_event` | Semantic layer: one immutable decision record per published recommendation, with knowledge cutoff, model/feature versions, score, classification, vetoes and guardrails, f… | Internal (derived) | EOD | 20 / 52 | 0 used, 72 unused |
| `market_decision_evidence` | Evidence items attached to each decision (component scores, coverage, vendor opinion aggregates) with their availability time and how they bear on it. | Internal (derived) | EOD | 12 / 21 | 0 used, 33 unused |
| `market_decision_outcome` | Realised outcome of each decision at 1/5/15 sessions (next-open entry): return, MFE, MAE, status. | Internal (derived) | EOD | 13 / 0 | 0 used, 13 unused |
| `market_endpoint_registry` | Registry of ~3,450 discovered vendor endpoints (provider, domain, URL template, params, headers, auth, last HTTP status, latency), the first place to look for an alternat… | Internal (derived) | Event-driven | 26 / 30 | 0 used, 56 unused |
| `market_evidence` | Semantic layer: the evidence items themselves (component scores, coverage, vendor aggregates) with content, observed/available/recorded times and extraction method. | Internal (derived) | EOD | 12 / 16 | 0 used, 26 unused, 2 empty |
| `market_graph_edge` | Edges of the market identity graph (issuer ISSUES instrument, instrument LISTED_AS listing), bitemporal. | Internal (derived) | EOD | 12 / 0 | 0 used, 9 unused, 3 empty |
| `market_graph_node` | Nodes of the market identity graph: issuers, instruments and listings, with canonical NSE symbol where one exists. | Internal (derived) | EOD | 13 / 7 | 0 used, 17 unused, 3 empty |
| `market_holidays` | NSE trading holidays, derived from sessions with no trading in stock_ohlcv plus the published calendar; used by as_of trading-day arithmetic. | NSE India | Annual | 3 / 0 | 2 used, 1 unused |
| `market_identifier` | Provider identifiers (MoneyControl, MarketsMojo, Trading80, NSE, ISIN...) mapped to instruments with a verification status and confidence, bitemporal. | Internal (derived) | EOD | 14 / 0 | 0 used, 14 unused |
| `market_identifier_gap` | Provider identifiers that could not be mapped to exactly one instrument (ambiguous or unknown), with candidates and retry counts. | Internal (derived) | EOD | 9 / 0 | 0 used, 8 unused, 1 empty |
| `market_instrument` | Instruments (equity shares) with issuer, ISIN and how their identity was established. | Internal (derived) | EOD | 15 / 2 | 0 used, 16 unused, 1 empty |
| `market_issuer` | Issuers (companies) with legal name and identity basis. | Internal (derived) | EOD | 12 / 2 | 0 used, 13 unused, 1 empty |
| `market_lab_agreement_shadow` | Research shadow log: every signal the separate Market Lab project logs, beside the canonical call unified_recommendations_history held for that symbol at the time, labell… | Internal (derived) | Static | 21 / 0 | 0 used, 0 unused, 21 deprecated |
| `market_listing` | Exchange listings of instruments (NSE equity) with symbol, status and listing dates. | Internal (derived) | EOD | 16 / 2 | 0 used, 15 unused, 3 empty |
| `market_regimes` | Daily market regime label (BULL, BEAR, SIDEWAYS, HIGH_VOL, CRASH) from the HMM regime detector, with posterior, state and Viterbi path; selects the ranker's regime weight… | Internal (derived) | EOD | 8 / 9 | 17 used, 0 unused |
| `market_sentiment_snapshots` | Intraday snapshots of aggregate news sentiment (score, label, bullish/bearish counts), NIFTY bias with support/resistance, and global cues. | Internal (derived) | Intraday/Live | 16 / 1 | 2 used, 15 unused |
| `marketsmojo_financials_checked` | Bookkeeping of when each symbol's MarketsMojo financials were last checked. | Internal (derived) | Weekly | 2 / 0 | 0 used, 2 unused |
| `marketsmojo_financials_history` | Long-format quarterly/annual statement line items per stock from MarketsMojo (every line item per period, standalone and consolidated). | MarketsMojo | Quarterly | 6 / 0 | 5 used, 1 unused |
| `marketsmojo_fintrend_history` | MarketsMojo 'financial trend' score per stock per results date (Very negative .. Very positive), with direction. | MarketsMojo | Quarterly | 6 / 0 | 0 used, 6 unused |
| `marketsmojo_index_history` | Daily price history of indices (NIFTY sector/size indices and some global exchanges) (Indian ones from Upstox since 2026-12-28, global ones from MarketsMojo), used for se… | MarketsMojo + Upstox | EOD | 5 / 0 | 0 used, 5 unused |
| `marketsmojo_shareholding_history` | Quarterly shareholding pattern per stock from MarketsMojo (promoter, FII, DII, MF, NII... percentages), long format. | MarketsMojo | Quarterly | 5 / 0 | 0 used, 5 unused |
| `marketsmojo_stock_picks` | MarketsMojo's own published stock-pick lists with entry/exit and returns versus BSE 500. | MarketsMojo | EOD | 13 / 0 | 0 used, 13 unused |
| `marketsmojo_technical_history` | Daily/weekly/monthly MarketsMojo technical grades per stock per indicator (MA, MACD, OBV, RSI, Bollinger...) with a numeric flag. | MarketsMojo | EOD | 9 / 1 | 0 used, 10 unused |
| `mc_advance_decline` | Daily advances, declines and unchanged counts on NSE and BSE from MoneyControl. | MoneyControl | EOD | 7 / 0 | 1 used, 6 unused |
| `mc_analyst_ratings` | MoneyControl analyst consensus per stock: final rating and the share of analysts at each rating. | MoneyControl | EOD | 9 / 0 | 0 used, 9 unused |
| `mc_broker_reco` | Individual broker recommendations posted on MoneyControl (broker, call, recommended price, target, dates). | MoneyControl | EOD | 9 / 0 | 5 used, 4 unused |
| `mc_chart_patterns` | MoneyControl chart-pattern trade plans (pattern, timeframe, entry, target, stop, status, analyst). | MoneyControl | EOD | 23 / 21 | 0 used, 43 unused, 1 empty |
| `mc_earnings_forecast` | MoneyControl consensus forecasts per stock per fiscal year (EPS, revenue, net profit: high, low, average and actual). | MoneyControl | EOD | 8 / 0 | 0 used, 8 unused |
| `mc_earnings_rapid` | MoneyControl 'Results Rapid' quarterly result classifications (better/worse performance, positive/negative turnaround, plus the all-results 'latest results' list) with he… | MoneyControl | Quarterly | 15 / 0 | 4 used, 11 unused |
| `mc_estimates_hits_misses` | MoneyControl's per-quarter EPS beat/miss history (consolidated EPS actual and the vendor's positive/negative/inline classification) for each stock. earnings_preview.py re… | MoneyControl | Quarterly | 7 / 0 | 3 used, 2 unused, 2 empty |
| `mc_general_metrics` | Generic entity-attribute-value store for per-stock vendor metrics that have no dedicated table: ET Marketstats screener columns (returns, Bollinger bands, valuation, marg… | MoneyControl + Economic Times | EOD | 7 / 0 | 0 used, 7 unused |
| `mc_global_snapshot` | Daily snapshot of global market context from MoneyControl: 15 world indices, currency pairs, US-listed Indian ADRs and commodities, with multi-period returns, index techn… | MoneyControl | EOD | 22 / 0 | 0 used, 22 unused |
| `mc_pattern_signals` | Daily per-stock aggregate of MoneyControl's active technical-picks chart patterns (counts of active buy and sell patterns, their net, and the mean target return of the bu… | MoneyControl | EOD | 7 / 0 | 4 used, 3 unused |
| `mc_price_forecast` | MoneyControl's analyst 12-month price-target range (lowest, mean and highest target) per stock, snapshotted on each fetch day. Read only by dataQualityChecks.ts today. | MoneyControl | EOD | 5 / 0 | 0 used, 5 unused |
| `mc_price_shockers` | MoneyControl 'price shockers' list: stocks with a large price move since their latest quarterly result, with the gain since the result date. mc_earnings_fetcher.py flags … | MoneyControl | EOD | 7 / 0 | 3 used, 4 unused |
| `mc_pricefeed_daily` | Daily per-stock snapshot of MoneyControl's NSE equity-cash price feed: price, valuation ratios (standalone and consolidated), long-horizon CAGR, 52-week range, moving ave… | MoneyControl | EOD | 50 / 0 | 30 used, 20 unused |
| `mc_quarterly_estimates` | MoneyControl's latest-quarter consensus estimate against the actual for revenue and net profit, with its surprise label; fills the gap left by mc_estimates_hits_misses, w… | MoneyControl | Quarterly | 11 / 0 | 0 used, 11 unused |
| `mc_scid_map` | Fallback crosswalk from MoneyControl's earnings-feed company code (scid) to the NSE symbol, for companies nse_stocks.mcsymbol cannot place (mostly recent IPO and SME list… | MoneyControl | Weekly | 5 / 0 | 2 used, 3 unused |
| `mc_seasonality_best_stocks` | MoneyControl seasonality 'high probability stocks' lists: for each calendar month, up to 50 stocks that have historically risen (bullish) or fallen (bearish) in that mont… | MoneyControl | Monthly | 11 / 0 | 0 used, 11 unused |
| `mc_sector_earnings` | Latest MoneyControl sector-level earnings growth for the current results season: aggregate market cap and quarter-on-quarter / year-on-year growth in revenue, net profit … | MoneyControl | Quarterly | 9 / 0 | 5 used, 4 unused |
| `mc_stock_scans` | Which MoneyControl technical/candlestick scans a stock appeared in on the stock-scans widget (e.g. 'VWAP Breakout', 'Intraday SuperTrend Rider - Bearish', candlestick pat… | MoneyControl | EOD | 4 / 0 | 0 used, 4 unused |
| `mc_stock_vitals` | Latest MoneyControl 'stock vitals' widget scores per stock: Altman Z score, Ohlson O score, Graham number and DuPont ROE, each with the vendor's one-line interpretation. … | MoneyControl | EOD | 5 / 0 | 0 used, 5 unused |
| `mc_swot_history` | Dated log of MoneyControl's SWOT bullet points (strength, weakness, opportunity, threat) for a stock, captured as a side effect when the consolidated MoneyControl stock v… | MoneyControl | Event-driven | 4 / 0 | 0 used, 4 unused |
| `mf_holdings_no_coverage` | Skip-cache for mf_holdings_fetcher.py: symbols for which ET's shareholding endpoint answered cleanly but showed no mutual-fund holding, so the next runs within the cache … | Internal (derived) | Weekly | 2 / 0 | 2 used, 0 unused |
| `mf_portfolio_holdings` | A signed-in user's own mutual-fund holdings ledger (scheme, units, buy and sell NAV and dates), maintained by hand through the portfolio router (getMfHoldings, addMfHoldi… | User input | Event-driven | 14 / 0 | 0 used, 0 unused, 14 empty |
| `mf_scheme_sector_allocation` | Per-scheme monthly top-sector holdings of Indian equity mutual funds from Economic Times (sector weight, rupee value and month-on-month change). It is the raw layer that … | Economic Times | Monthly | 8 / 0 | 2 used, 6 unused |
| `mf_sector_allocation` | Monthly mutual-fund sector allocation aggregate: per canonical sector, total rupee holdings and an allocation percentage. Shown on the Sectors page (sectors.router.ts, Se… | Economic Times | Monthly | 4 / 0 | 3 used, 1 unused |
| `mf_stock_holdings` | Monthly per-stock mutual-fund ownership flow aggregated from ET's 'funds investing in this stock' list: how many schemes hold the stock, total shares they hold, net share… | Economic Times | Monthly | 9 / 0 | 2 used, 7 unused |
| `model_registry` | One row per trained model version of every ML engine (stacking ensemble, BiLSTM, confluence breakout model, exit-policy regressors, cross-sectional ranker, online SGD) wi… | Internal (derived) | EOD | 18 / 7 | 7 used, 18 unused |
| `moneycontrol_screener_stocks` | Current members of each MoneyControl pro/technical scan, with first/last seen. | MoneyControl | EOD | 7 / 0 | 4 used, 3 unused |
| `moneycontrol_screeners` | Catalog of MoneyControl scans (scan id, category, name, pro/tech type, bullish flag). | MoneyControl | EOD | 7 / 0 | 4 used, 3 unused |
| `mover_snapshots` | Daily snapshots of mover lists (gap up/down, open=high/low, top gainers/losers, volume shockers) from NiftyTrader and computed sources, with rank and metric. | MoneyControl + NiftyTrader + Economic Times + MarketsMojo | Intraday/Live | 8 / 137 | 0 used, 145 unused |
| `mover_study_results` | Results of the weekly reverse-engineering study of movers: cohort lifts, factor ICs, engine hit rates per mover class. | Internal (derived) | Weekly | 9 / 50 | 0 used, 59 unused |
| `ndtv_fno_basis` | Per-stock futures basis, roll spread, rollover, OI change and PCR from NDTV Profit's F&O page. | NDTV Profit | EOD | 14 / 0 | 0 used, 14 unused |
| `news_articles` | News and exchange announcements with category, sentiment and tagged symbols, served to the news pages (twin of news_sentiment_items). | NSE India + BSE India + Economic Times + Google News + Mint + CNBC-TV18 + Investing.com + Business Standard | Intraday/Live | 9 / 0 | 6 used, 3 unused |
| `news_broker_calls` | Broker calls read from news headlines (stock, broker, rating, target), kept so brokers absent from MoneyControl can be graded later. | Google News | Intraday/Live | 13 / 0 | 0 used, 13 unused |
| `news_sentiment_items` | Scored news items: sentiment label and score, impact, category, tagged symbols, sector, and FinBERT tone probabilities; the source of news features. | NSE India + BSE India + Economic Times + Google News + Mint + CNBC-TV18 + Investing.com + Business Standard | Intraday/Live | 22 / 2 | 9 used, 15 unused |
| `news_symbol_link` | One row per (news item, symbol) link with publication time and sentiment, the join table news features read. | Internal (derived) | EOD | 4 / 0 | 3 used, 1 unused |
| `nse_bulk_block_deals` | NSE bulk and block deals (client, side, quantity, price, value) per session. | NSE India | EOD | 12 / 0 | 0 used, 11 unused, 1 empty |
| `nse_corporate_announcements` | NSE corporate announcements (category, subject, attachment, industry, announced/disseminated times). | NSE India | EOD | 13 / 0 | 4 used, 9 unused |
| `nse_filed_corporate_actions` | Switched off 2027-01-02 (the feed had thinned to nothing); use corporate_actions, which has the same events from NSE's own list. Archive of corporate actions parsed from NSE filings via InvestSights. | InvestSights | Static | 12 / 0 | 0 used, 12 unused |
| `nse_filing_financial_observations` | Raw observations of NSE XBRL financial-results filings (payload as filed), kept so parses can be re-derived. | NSE India | Quarterly | 9 / 24 | 0 used, 33 unused |
| `nse_filing_financials` | Parsed quarterly results from NSE XBRL filings (revenue, PAT, PBT, EPS, assets, YTD cash flow), dated by NSE broadcast time: the point-in-time results source. | NSE India | Quarterly | 25 / 0 | 8 used, 17 unused |
| `nse_fo_activity_contracts` | NSE F&O activity screens per session (long/short buildup, unwinding, most active): contract, price change, OI change, turnover. | NSE India | EOD | 22 / 0 | 0 used, 22 unused |
| `nse_fo_ban_list` | Securities in the NSE F&O ban period (market-wide position limit above 95%) per session. | NSE India | EOD | 4 / 0 | 0 used, 4 unused |
| `nse_fo_oi_spurts_underlyings` | NSE OI-spurts screen per underlying: latest and previous OI, change, average, volume and values. | NSE India | EOD | 15 / 0 | 0 used, 15 unused |
| `nse_ipo_calendar` | NSE IPO calendar (past, current and upcoming issues: dates, price band, size, series, subscription, listing date). | NSE India | EOD | 12 / 0 | 0 used, 12 unused |
| `nse_orderbook_depth` | Snapshots of the NSE five-level order book per stock (bids, asks, total buy/sell quantity, impact cost), captured a few times a day since 2026-12-03. | NSE India | Intraday/Live | 29 / 0 | 0 used, 29 unused |
| `nse_participant_positions` | NSE participant-wise open interest and volume (Client, DII, FII, Pro, Total) by instrument and side, daily since 2022. | NSE India | EOD | 19 / 0 | 0 used, 19 unused |
| `nse_pit_disclosures` | NSE insider-trading (SEBI PIT Regulation 7) disclosures: who traded, category, mode, quantity, value, holdings before and after, and when it was disseminated. | NSE India | Event-driven | 30 / 0 | 0 used, 29 unused, 1 empty |
| `nse_results_filings` | Index of NSE financial-results filings (period, audited, consolidated, Ind-AS flags, filing and broadcast times, XBRL URL): the results calendar as it actually happened. | NSE India | Quarterly | 21 / 0 | 5 used, 16 unused |
| `nse_shareholding_history` | NSE shareholding-pattern filings per stock per quarter (promoter, public, employee-trust %), with submission and broadcast times and revisions. | NSE India | Quarterly | 14 / 0 | 0 used, 14 unused |
| `nse_short_selling` | NSE's daily short-selling disclosure: shares that clients told their brokers were sold short, per stock and session. | NSE India | EOD | 5 / 0 | 0 used, 5 unused |
| `nse_stocks` | The stock master: one row per NSE symbol with name, sector, ISIN, status, index memberships, F&O eligibility, surveillance flags, vendor ids and universe admission. | NSE India + MoneyControl + NiftyTrader | EOD | 39 / 0 | 17 used, 22 unused |
| `nse_symbol_isin` | Every NSE symbol to ISIN pair seen in the exchange's CM bhavcopy since 2021, with series; lets the backtest admit a bhavcopy-only symbol only when its ISIN is an equity (… | NSE India | EOD | 5 / 0 | 0 used, 5 unused |
| `nse_universe_history` | Full NSE bhavcopy per session since 2021 (every series: OHLC, prev close, average price, volume, turnover, trades, delivery): survivorship-free raw prices. | NSE India | EOD | 14 / 0 | 12 used, 2 unused |
| `nt_fno_dashboard` | NiftyTrader F&O dashboard per stock per session: price, max pain, PCR, call/put OI and volume, OI changes and an OI direction score. | NiftyTrader | EOD | 18 / 0 | 4 used, 14 unused |
| `nt_fno_expiry` | F&O symbols with their upcoming expiries and lot sizes from NiftyTrader. | NiftyTrader | Weekly | 4 / 0 | 2 used, 2 unused |
| `nt_index_change_oi` | Per-strike change in index option OI and its value at the close, per index, expiry and session (NiftyTrader). | NiftyTrader | EOD | 11 / 0 | 0 used, 11 unused |
| `nt_index_oi_eod` | End-of-day index option chain per strike: call/put OI, OI change, volume and OI value (NiftyTrader). | NiftyTrader | EOD | 15 / 0 | 0 used, 15 unused |
| `nt_index_pcr_ts` | Intraday time series of index PCR, volume PCR and change-OI PCR per index and expiry (NiftyTrader), plus India VIX rows. | NiftyTrader | EOD | 8 / 0 | 3 used, 5 unused |
| `ohlcv_adjustment_factors` | Price-adjustment factors per symbol per ex-date (splits, bonuses, rights, demergers), with the source that justified each: the single factor table that turns raw prices i… | NSE India + TejHQ | Event-driven | 4 / 0 | 4 used, 0 unused |
| `ohlcv_corporate_actions_checked` | Which symbols the OHLCV quality job last checked for unapplied corporate actions, and when. | Internal (derived) | EOD | 2 / 0 | 0 used, 2 unused |
| `orderflow_minute` | One-minute order-flow summaries of the Nifty 50 from the HeatCharting stream: estimated buy/sell volume, spread and order-book imbalance. | HeatCharting | Intraday/Live | 15 / 0 | 0 used, 15 unused |
| `pg_stat_statements` | PostgreSQL extension view: time and I/O spent per kind of query | PostgreSQL | Intraday/Live | 43 / 0 | 0 used, 43 unused |
| `pg_stat_statements_info` | PostgreSQL extension view: time and I/O spent per kind of query | PostgreSQL | Intraday/Live | 2 / 0 | 0 used, 2 unused |
| `pgmigrations` | node-pg-migrate's ledger of applied migrations. | Internal (derived) | Event-driven | 3 / 0 | 0 used, 3 unused |
| `portfolio_holdings` | User portfolio holdings entered in the app (quantity, buy/sell price and date). | User input | Static | 11 / 0 | 0 used, 0 unused, 11 empty |
| `preopen_snapshot` | Market-level pre-open snapshot each morning (GIFT Nifty level and change, Dow futures, Nasdaq, a global risk score). | NSE India + MoneyControl | Intraday/Live | 13 / 0 | 0 used, 10 unused, 3 empty |
| `preopen_stock_snapshot` | Per-stock NSE pre-open (09:00-09:08) snapshot at ~09:10: indicative equilibrium price, gap vs previous close, buy/sell quantity and imbalance. | NSE India | Intraday/Live | 11 / 0 | 8 used, 3 unused |
| `price_alerts` | User-defined price alerts: a logged-in user asks to be notified when a stock crosses above or falls below a price. alerts.router.ts creates and cancels them; the stock-re… | User input | Event-driven | 9 / 0 | 0 used, 0 unused, 9 empty |
| `proprietary_scores_history` | Long-format store of dated vendor/proprietary stock scores from several providers (Trendlyne DVM legs, a NiftyTrader-derived technical rating, MoneyControl stock-vitals d… | MoneyControl + NiftyTrader + Trendlyne + Tickertape | EOD | 7 / 0 | 6 used, 1 unused |
| `provider_score_consistency_audit` | Results of a one-off research study (provider_score_reverse_engineering.py) comparing vendor scores (Trendlyne, Tickertape, NiftyTrader, MoneyControl) and the internal qu… | Internal (derived) | Event-driven | 16 / 4 | 0 used, 20 unused |
| `quant_scores` | Current per-stock quant factor snapshot: price momentum, volatility, Sharpe/Sortino/beta/VaR, copied fundamentals, screener confluence and percentile ranks, plus the mult… | Internal (derived) | EOD | 44 / 0 | 44 used, 0 unused |
| `quant_scores_history` | Daily append-only copy of quant_scores keyed by snapshot_date, so past quant ranks and risk values can be read point-in-time (quant_scores itself is overwritten each run)… | Internal (derived) | EOD | 45 / 0 | 4 used, 41 unused |
| `recommendation_log` | Published long-only trade plans (BUY / STRONG_BUY): entry, published stop, targets T1-T3, cost estimate, the ratcheted trailing stop, lifecycle status and the graded outc… | Internal (derived) | Intraday/Live | 34 / 7 | 20 used, 21 unused |
| `regime_edge_status` | Per-market-regime trust record for the ML win_probability: how well it separated WIN from LOSS (AUC), its Brier-optimal calibration slope, and whether the regime has enou… | Internal (derived) | EOD | 11 / 0 | 9 used, 2 unused |
| `screener_appearances` | Episode log of stock membership in vendor screeners (Trendlyne, MoneyControl, ET Marketstats, ETnow): one row when a stock first appears on a screener on a date, closed w… | MoneyControl + Trendlyne + Economic Times | Intraday/Live | 13 / 0 | 12 used, 1 unused |
| `screener_bias_overrides` | Audit and enforcement record for manually reviewed screener bias/horizon corrections (AF-20261210-06): scripts/apply_screener_bias_overrides.py writes one row per correct… | Internal (derived) | Static | 10 / 0 | 0 used, 0 unused, 9 deprecated, 1 empty |
| `screener_catalog` | Enriched catalog of vendor screeners (Trendlyne, MoneyControl, ET Marketstats, ETnow) carrying the platform's inferred signal bias, category, investment horizon and confi… | Internal (derived) | EOD | 15 / 0 | 9 used, 6 unused |
| `screener_history_log` | Simplified entry/exit log of Trendlyne and MoneyControl screener memberships, written alongside screener_appearances by the screener syncs. screener_features_fetcher.py r… | MoneyControl + Trendlyne | Intraday/Live | 6 / 0 | 3 used, 3 unused |
| `screener_instances` | Per-screener instance layer of the url_explorer endpoint catalog: for each vendor screener (Trendlyne, ETnow, MoneyControl) the endpoint, captured query condition/payload… | Internal (derived) | Event-driven | 12 / 0 | 0 used, 12 unused |
| `screener_master` | Master list of vendor screeners (Trendlyne, MoneyControl, ETnow, ET Marketstats) with the platform's inferred sentiment, category, timeframe, classification confidence, p… | MoneyControl + Trendlyne + Economic Times | Event-driven | 18 / 0 | 11 used, 5 unused, 2 empty |
| `screener_membership_runs` | Append-only audit record of each screener_features_fetcher.py run: the full membership set (symbol, source, screener_id) it used to build that day's screener features, wi… | Internal (derived) | EOD | 5 / 3 | 0 used, 8 unused |
| `screener_membership_snapshot` | Point-in-time membership set behind each day's screener features: which stock was counted as a member of which screener on as_of_date when screener_features_fetcher.py bu… | Internal (derived) | EOD | 4 / 0 | 0 used, 4 unused |
| `screener_performance_history` | Point-in-time daily history of each screener's Bayesian quality score and tier, computed from screener_appearances outcomes resolved strictly before as_of_date minus a 30… | Internal (derived) | EOD | 9 / 0 | 6 used, 3 unused |
| `screener_performance_v2` | Current per-screener performance summary: win rates, mean/median returns, alpha vs NIFTY, a Sharpe-like ratio and the Bayesian composite score and tier, recomputed by scr… | Internal (derived) | EOD | 23 / 0 | 5 used, 17 unused, 1 empty |
| `screener_reliability` | Per-screener reliability summary from confluence_outcome_tracker.py: for each screener's CURRENT member symbols, the win rate and mean return of those symbols' confluence… | Internal (derived) | EOD | 23 / 0 | 23 used, 0 unused |
| `screener_runs` | Run log of screener discovery/fetch runs. In practice only trendlyne_screener_discovery.py writes it: one row per daily Trendlyne discovery run with the number of distinc… | Internal (derived) | EOD | 9 / 0 | 0 used, 7 unused, 2 empty |
| `screener_sector_rotation` | Daily sector-level aggregate of screener signals: per NSE sector, the summed bullish/bearish screener counts of its stocks (from technical_signals screener features), net… | Internal (derived) | EOD | 10 / 2 | 0 used, 12 unused |
| `screener_weight_history` | History of strategy_optimizer.py runs: scipy differential_evolution searches for category and source weights of the scoring engine that maximise a blend of win rate, prof… | Internal (derived) | Event-driven | 11 / 13 | 0 used, 23 unused, 1 empty |
| `sector_correlation_pairs` | InvestSights sector-pair return correlations over a rolling ~60-day window, tagged diversifier or redundant. | InvestSights | EOD | 8 / 0 | 0 used, 8 unused |
| `sector_correlation_stats` | InvestSights per-sector return statistics over the same window (average daily return, volatility, total return). | InvestSights | EOD | 9 / 0 | 0 used, 9 unused |
| `sector_correlation_summary` | InvestSights one-line market summary of sector correlations (average pairwise correlation, share of pairs above 0.7, takeaway). | InvestSights | EOD | 7 / 0 | 0 used, 7 unused |
| `sector_fo_sentiment` | Sector put/call ratio built by summing stock option OI per sector each session. | Internal (derived) | EOD | 6 / 0 | 5 used, 1 unused |
| `sector_global_corr` | 21- and 63-day correlation of each sector's returns with global benchmarks (S&P 500, DXY, crude, gold). | Internal (derived) | EOD | 5 / 0 | 4 used, 1 unused |
| `sector_rrg_history` | Relative Rotation Graph per sector (RS-ratio, RS-momentum, quadrant Leading/Weakening/Lagging/Improving) from InvestSights. | InvestSights | EOD | 10 / 0 | 0 used, 10 unused |
| `semantic_feature_definition` | The semantic feature contract: one definition per feature/property (description, type, unit, timing, derivation, leakage risk, point-in-time notes, physical table/column … | Internal (derived) | EOD | 17 / 3 | 0 used, 20 unused |
| `signal_excursions` | Path statistics of every technical/confluence signal per horizon: max favourable and adverse excursion, which came first, trailing-stop exit, ATR, triple-barrier label. | Internal (derived) | EOD | 16 / 0 | 0 used, 16 unused |
| `signal_outcomes` | Graded outcomes of technical and confluence signals per horizon (entry, exit, return, WIN/LOSS/NEUTRAL/STOP_LOSS). | Internal (derived) | EOD | 15 / 4 | 12 used, 7 unused |
| `signal_portfolio_correlation` | Correlation of a signal's stock with a user's portfolio holdings (hedge potential, momentum alignment). | Internal (derived) | Static | 10 / 0 | 0 used, 0 unused, 10 empty |
| `signal_source_weights` | Reward-engine weight per signal source by regime and sector, from that source's graded win rate, return and Sharpe. | Internal (derived) | EOD | 11 / 0 | 11 used, 0 unused |
| `signal_type_stats` | Win rate and mean/median return per technical signal type per horizon per regime (current). | Internal (derived) | EOD | 9 / 0 | 9 used, 0 unused |
| `signal_type_stats_history` | Daily snapshots of signal_type_stats. | Internal (derived) | EOD | 9 / 0 | 6 used, 3 unused |
| `signal_type_weights` | Reward-engine weight per technical signal type by regime and sector (0.3 floor, 2.0 cap). | Internal (derived) | EOD | 7 / 0 | 7 used, 0 unused |
| `signal_type_weights_history` | Daily snapshots of signal_type_weights. | Internal (derived) | EOD | 6 / 0 | 0 used, 6 unused |
| `so_option_chain` | End-of-day stock option chains per strike (premium, volume, OI, IV, greeks, buildup) for both calls and puts. | Trendlyne | EOD | 29 / 0 | 8 used, 21 unused |
| `so_stock_oi_summary` | Per-stock option summary per session: max pain, ATM strike, MWPL usage, call/put IV, PCR. | Trendlyne | EOD | 13 / 0 | 6 used, 4 unused, 3 empty |
| `stock_block_deal_daily` | Per stock per day aggregate of block deals (buy, sell, net quantity, value, count). | NSE India | EOD | 8 / 0 | 4 used, 4 unused |
| `stock_corporate_action_history` | MoneyControl corporate-action history (dividend, bonus, rights, split) with announce/record dates, ratio and amount, back to the 1990s. | MoneyControl | Event-driven | 11 / 20 | 4 used, 27 unused |
| `stock_delivery_data` | Daily delivery quantity and percentage per stock (NSE security-wise delivery). | NSE India | EOD | 7 / 0 | 4 used, 3 unused |
| `stock_delivery_volume` | NSE delivery data per stock per series from the bhavcopy (traded vs deliverable quantity). | NSE India | EOD | 7 / 0 | 5 used, 2 unused |
| `stock_earnings_beats` | Per-stock quarterly EPS vs consensus (actual, average/high/low estimate, surprise %, beat type). | MoneyControl | Quarterly | 12 / 0 | 8 used, 4 unused |
| `stock_earnings_dates` | MoneyControl results calendar: upcoming and past results dates per company, with when we learned each date (known_at). | MoneyControl | EOD | 9 / 0 | 4 used, 5 unused |
| `stock_event_triggers` | Per stock per day event context: screener exits (bullish/bearish) in 5 days, bullish tenure, news count, sentiment and attention percentile, and named triggers. | Internal (derived) | EOD | 12 / 0 | 3 used, 9 unused |
| `stock_factor_breakdown` | Current per-stock factor contributions to the scoring-engine score (technical, fundamental, valuation, news...) per timeframe. | Internal (derived) | EOD | 9 / 0 | 9 used, 0 unused |
| `stock_factor_breakdown_history` | Daily snapshots of stock_factor_breakdown with the regime. | Internal (derived) | EOD | 11 / 0 | 2 used, 9 unused |
| `stock_fundamentals` | Current fundamentals per stock from Yahoo-style quote summary (P/E, P/B, EPS, 52-week range, margins, growth, ROE, Piotroski F-score). | Yahoo Finance | Weekly | 30 / 0 | 22 used, 6 unused, 2 empty |
| `stock_futures_eod_history` | NSE F&O bhavcopy futures per contract per session since 2021 (close, settle, contracts, OI, OI change, near/next rank, expiry-day flag). | NSE India | EOD | 13 / 0 | 0 used, 13 unused |
| `stock_futures_oi_history` | MoneyControl stock futures per session: OI, OI change, buildup label, rollover, OI PCR, futures vs spot price, basis, volume. | MoneyControl | EOD | 17 / 0 | 0 used, 17 unused |
| `stock_master` | Legacy instrument master: one row per exchange ticker with its ISIN and the vendor-private ids used to reach that instrument at each provider. Superseded by nse_stocks (t… | Internal (derived) | Static | 14 / 0 | 0 used, 0 unused, 12 deprecated, 2 empty |
| `stock_mf_holdings` | Mutual-fund ownership level per stock (percent of shares held by MFs, from the latest quarterly shareholding pattern) and its quarter-on-quarter change, captured weekly f… | Economic Times | Quarterly | 6 / 0 | 2 used, 3 unused, 1 empty |
| `stock_ohlcv` | The canonical daily price table: adjusted OHLCV per stock per session, with suspect flags and the adjustment basis. | NSE India + MoneyControl + Yahoo Finance + TejHQ | EOD | 10 / 0 | 10 used, 0 unused |
| `stock_option_features` | Daily per-stock option-chain summary for F&O stocks from NiftyTrader's nearest-expiry chain: ATM straddle-implied expected move, ATM implied volatility, next-expiry IV an… | NiftyTrader | EOD | 15 / 0 | 3 used, 12 unused |
| `stock_option_features_history` | Exchange-derived daily option features per F&O underlying back to 2021, reduced in memory from NSE's F&O bhavcopy (old format to 2024-07-05, UDiFF after): forward, ATM IV… | NSE India | EOD | 27 / 0 | 0 used, 27 unused |
| `stock_options_oi` | Daily per-stock nearest-expiry option open interest and put-call ratio from NiftyTrader, plus the ATM IV mirrored from stock_option_features. Feeds the PCR_EXTREME signal… | NiftyTrader | EOD | 12 / 0 | 8 used, 4 unused |
| `stock_scores` | Latest screener-driven score per stock and timeframe from scoring_engine.py: a 0-100 score, a Buy/Sell classification, a heuristic confidence, the dominant factor domain … | Internal (derived) | EOD | 12 / 5 | 15 used, 2 unused |
| `stockedge_high_delivery_alerts` | Switched off 2027-01-02 (the vendor's terms forbid automated access); use nse_universe_history.deliv_qty, which has the same figure for every stock. … | StockEdge | Static | 14 / 0 | 0 used, 14 unused |
| `strategy_performance` | Aggregate track record of the platform's technical signals, sliced by signal type, sector, score bucket, NIFTY regime and overall, at 5- and 15-session horizons: win/loss… | Internal (derived) | EOD | 24 / 0 | 0 used, 22 unused, 2 empty |
| `superstar_investor_activity` | Named 'superstar' investor portfolio changes from InvestSights: which large, tracked investor (LIC, Government Pension Fund Global, SBI Life, ...) entered, exited, increa… | InvestSights | Quarterly | 10 / 0 | 0 used, 10 unused |
| `technical_composite_scores` | Latest rule-based technical composite score per stock (0-100) built from Trendlyne's advanced technical-analysis payload: eight point buckets (trend, momentum, oscillator… | Trendlyne | EOD | 14 / 4 | 17 used, 1 unused |
| `technical_scans` | 30-minute cache of the on-demand per-stock 'technical scan' (signal list, volatility label, candlestick narrative) built by technicalScanner.ts for the UI. Nothing else r… | MoneyControl | Event-driven | 3 / 12 | 0 used, 15 unused |
| `technical_signal_observations` | Append-only, transaction-time journal of every INSERT, UPDATE and DELETE applied to technical_signals, written by a database trigger. Lets an audit reconstruct when each … | Internal (derived) | Event-driven | 10 / 600 | 0 used, 610 unused |
| `technical_signals` | The per-stock per-session feature row: technical indicators, signals that fired, model probabilities, and ~250 enrichment columns from fundamentals, flows, options, scree… | Internal (derived) | Intraday/Live | 305 / 6 | 310 used, 0 unused, 1 empty |
| `telegram_report_log` | Delivery log of every outbound Telegram report or alert the platform sends: when, whether delivery succeeded, how many message chunks, and the full text. Read by telegram… | Internal (derived) | Event-driven | 6 / 0 | 3 used, 3 unused |
| `tl_financial_quality` | Financial-quality ratios per stock per as-of date: TTM cash flows, FCF yield, ROCE, coverage, EV/EBITDA, cash-flow CAGRs, and bank ratios (NIM, NPA, capital adequacy). | Economic Times | Annual | 51 / 0 | 3 used, 43 unused, 5 empty |
| `tl_sector_members` | Members of each Trendlyne sector and industry with ISIN, NSE/BSE codes and per-stock valuation, growth and Trendlyne DVM scores; also the P/E source for quantScoringServi… | Trendlyne | EOD | 24 / 0 | 5 used, 19 unused |
| `tl_sector_snapshots` | Daily Trendlyne snapshot of every sector, industry and index: cap-weighted returns over 1 day to 10 years, advances/declines, valuation and earnings growth. | Trendlyne | EOD | 43 / 0 | 0 used, 43 unused |
| `todos` | Per-user to-do items for the app's ToDo page (todo.router.ts add/update/delete/list). Holds 4 rows created on 2026-05-16. | User input | Static | 9 / 0 | 0 used, 0 unused, 8 deprecated, 1 empty |
| `trade_journal` | Journal of the owner's real trades, graded against what the backtest says the same trade should have earned: model (open-to-close from stock_ohlcv) versus real (actual fi… | Internal (derived) | Static | 19 / 0 | 0 used, 0 unused, 19 empty |
| `trading80_call_alerts` | Archive of Trading80's own published buy/sell calls: newly opened calls ('new' list) and updates on open calls ('changes' list), each with target, stop-loss, current pric… | Trading80 | EOD | 14 / 0 | 0 used, 14 unused |
| `trendlyne_adv_tech_daily` | Trendlyne advanced technicals per stock per session: MA/oscillator bull-bear counts, RSI, MACD, ADX, ATR, MFI, CCI, ROC, pivots, returns 1d-5y, delivery averages, volume … | Trendlyne | EOD | 43 / 0 | 2 used, 41 unused |
| `trendlyne_analyst_targets` | Individual broker research reports per stock as listed on Trendlyne's stock overview: broker, report date, target price, price at recommendation and rating. feature_engin… | Trendlyne | Event-driven | 8 / 0 | 3 used, 5 unused |
| `trendlyne_checklist` | Latest Trendlyne 'checklist' per stock: a set of yes/no quality questions (Financials, Ownership, Value And Momentum, Peer Comparison, Banking) with the count passed and … | Trendlyne | Event-driven | 7 / 10 | 0 used, 16 unused, 1 empty |
| `trendlyne_div_yield_history` | Quarterly dividend-yield history per stock from Trendlyne. | Trendlyne | EOD | 4 / 0 | 0 used, 4 unused |
| `trendlyne_dvm_scores` | Trendlyne Durability, Valuation and Momentum scores (0-100) with colour bands per stock per day. | Trendlyne | EOD | 9 / 0 | 2 used, 7 unused |
| `trendlyne_eps_history` | Quarterly trailing EPS history per stock from Trendlyne. | Trendlyne | Quarterly | 4 / 0 | 3 used, 1 unused |
| `trendlyne_fno_activity` | Trendlyne F&O screens per session (OI gainers/losers, most active by value): option contract, price, volume, OI, IV, greeks, buildup. | Trendlyne | Event-driven | 25 / 0 | 0 used, 25 unused |
| `trendlyne_market_insights` | Trendlyne's pre-classified corporate-event feed (order wins, target upgrades, block deals, IPO listings, management changes...), one row per event already resolved to an … | Trendlyne | Static | 9 / 0 | 0 used, 0 unused, 9 deprecated |
| `trendlyne_pb_history` | Daily price-to-book per stock. History up to 2026-06-29 is a one-time Trendlyne backfill; from 2026-07-10 the MoneyControl price feed appends today's P/B daily. feature_e… | MoneyControl + Trendlyne | EOD | 4 / 0 | 3 used, 1 unused |
| `trendlyne_pe_history` | Daily trailing P/E per stock. History up to 2026-06-29 is a one-time Trendlyne backfill (vendor's current view, back to 2013-2016); from 2026-07-10 the MoneyControl price… | MoneyControl + Trendlyne | EOD | 4 / 0 | 3 used, 1 unused |
| `trendlyne_price_analysis` | Daily snapshot of Trendlyne's price-performance page per stock: period returns of the stock, NIFTY 50 and its industry, relative returns, 5-year monthly seasonality and d… | Trendlyne | EOD | 37 / 0 | 2 used, 35 unused |
| `trendlyne_screener_pk_history` | Every Trendlyne screener primary key (screenpk) ever seen for each screener slug, so an old pk stays discoverable when trendlyne_screeners.screenpk is overwritten by a ne… | Trendlyne | EOD | 4 / 0 | 0 used, 4 unused |
| `trendlyne_screener_stocks` | Current membership of each tracked Trendlyne screener: which stocks pass it now. Rows are deleted when a stock leaves, so it is a current-state snapshot, not history. Rea… | Trendlyne | Intraday/Live | 6 / 0 | 5 used, 1 unused |
| `trendlyne_screeners` | Catalog of Trendlyne screeners the platform tracks: name, Trendlyne pk and URL, the screener's query, member count, and a platform-inferred sentiment/category/timeframe. … | Trendlyne | Intraday/Live | 13 / 0 | 7 used, 5 unused, 1 empty |
| `trendlyne_stock_metrics_history` | Daily snapshot of 16 Trendlyne screener metrics per stock (market cap, P/E, PEG, P/B, institutional holding, growth, margins, Piotroski F, relative performance, ROE/ROA),… | Trendlyne | EOD | 19 / 0 | 0 used, 19 unused |
| `trendlyne_stock_profile` | Per-stock fundamental profile from two Trendlyne pages: latest annual financials and ratios, latest shareholding and its change, 5-year CAGRs, latest-quarter growth, anal… | Trendlyne | Quarterly | 34 / 0 | 3 used, 31 unused |
| `trendlyne_technical_snapshots` | Latest raw JSON of Trendlyne's advanced technical-analysis page per stock (moving averages, oscillators, pivots, beta, candlesticks). technicalIntelligenceService.ts stor… | Trendlyne | EOD | 4 / 362 | 3 used, 363 unused |
| `unified_recommendations` | The canonical served recommendation per stock per session: the blended unified_score from all engines, conviction tier, Buy/Sell/Hold classification, entry/stop/target pl… | Internal (derived) | EOD | 35 / 6 | 35 used, 6 unused |
| `unified_recommendations_history` | Append-only snapshot of every unified_ranker.py run: one row per stock per run, with the raw win-probability meta-label and penalty record, so the canonical ranker can be… | Internal (derived) | EOD | 24 / 8 | 0 used, 32 unused |
| `unified_signal_outcomes` | Graded outcomes of every unified signal per horizon: entry/exit price and time, return, intraday best/worst, outcome and exit reason. | Internal (derived) | EOD | 18 / 0 | 9 used, 9 unused |
| `unified_signals` | Every directional signal from every source (technical, screener, AI, technical_scan, screener surfacing): entry, target, stop, confidence, reasoning, lifecycle status, ex… | Internal (derived) | Intraday/Live | 23 / 5 | 27 used, 1 unused |
| `url_candidates_validation_audit` | One-off validation of candidate vendor URLs (status, working flag, bytes, latency, format, sample keys). | Internal (derived) | Static | 17 / 31 | 0 used, 0 unused, 48 deprecated |
| `url_endpoints` | The 830-template vendor endpoint catalog: host, path skeleton, params, provider, category, what features it can feed, last run status. | Internal (derived) | Event-driven | 17 / 12 | 0 used, 29 unused |
| `url_fetches` | Log of catalog probe fetches (concrete URL, status, latency, body). | Several vendors (one per row) | Static | 11 / 7,577 | 0 used, 7588 unused |
| `url_field_correlations` | Correlation/IC of an endpoint field with trailing returns from one exploration run. | Internal (derived) | Static | 9 / 0 | 0 used, 0 unused, 9 deprecated |
| `url_fields` | Profile of every JSON field returned by catalog endpoints (type, fill rate, cardinality, numeric range, universe overlap). | Internal (derived) | Static | 12 / 0 | 0 used, 0 unused, 12 deprecated |
| `url_params` | Parameters of each catalog endpoint (name, location, inferred type, sample values). | Internal (derived) | Static | 8 / 1 | 0 used, 0 unused, 9 deprecated |
| `user_sessions` | One row per signed-in browser. A request is signed in while its cookie's hash is here and not expired. | Internal (derived) | Event-driven | 4 / 0 | 0 used, 4 unused |
| `users` | Sign-in accounts. Made only on the server's own machine with `npm run auth:user`; there is no sign-up page. | Internal (derived) | Event-driven | 9 / 0 | 0 used, 7 unused, 2 empty |
| `v_endpoint_discovery_summary` | View: endpoint counts and mean latency per provider/category/method. | Internal (derived) | Event-driven | 5 / 0 | 0 used, 5 unused |
| `v_fno_endpoints` | View: registry endpoints in the F&O category. | Internal (derived) | Event-driven | 9 / 0 | 0 used, 9 unused |
| `v_stock_screeners` | View: registry endpoints that are stock screeners. | Internal (derived) | Event-driven | 9 / 9 | 0 used, 18 unused |
| `v_technical_signal_write_activity` | View: per (symbol, date, column, hour) how many writes and which writers touched technical_signals: the runtime lineage ledger. | Internal (derived) | Event-driven | 9 / 0 | 0 used, 9 unused |
| `v_technical_signals_current` | View: the latest technical_signals row per symbol. | Internal (derived) | Intraday/Live | 305 / 6 | 0 used, 310 unused, 1 empty |
| `v_working_market_endpoints` | View: registry endpoints currently working. | Internal (derived) | Event-driven | 14 / 0 | 0 used, 14 unused |
| `watchlist` | User watchlists (symbol, price when added). | Internal (derived) | Static | 8 / 0 | 0 used, 0 unused, 8 empty |
| `working_capital_history` | Annual working-capital cycle per stock (receivable, inventory, payable days, cash conversion cycle, revenue, COGS proxy). | Economic Times | Annual | 9 / 0 | 4 used, 5 unused |

## Views in the `semantic` schema

| Table | Holds | Provider | Refresh | Columns / JSON keys | Fields |
|---|---|---|---|---|---|
| `equity_daily` | Daily NSE bars with raw close, delivery and split factor side by side, suspect bars removed | Internal (derived) | EOD | 20 / 0 | 0 used, 20 unused |
| `equity_intraday_15m` | 15-minute NSE bars with India time and session phase | Internal (derived) | Intraday/Live | 12 / 0 | 0 used, 12 unused |
| `fno_ban_current` | Stocks in the F&O ban for the latest published session | Internal (derived) | EOD | 3 / 0 | 0 used, 3 unused |
| `futures_daily` | Stock and index futures per contract and session | Internal (derived) | EOD | 13 / 0 | 0 used, 13 unused |
| `instrument_master` | One row per NSE listing with sector, index and F&O attributes | Internal (derived) | EOD | 23 / 0 | 0 used, 22 unused, 1 empty |
| `option_chain` | Option chain per strike, calls and puts side by side | Internal (derived) | Intraday/Live | 16 / 0 | 0 used, 16 unused |
| `pcr_oi_daily` | Put-call ratio per underlying, date and expiry | Internal (derived) | EOD | 7 / 0 | 0 used, 7 unused |
| `symbol_alias` | Every NSE ticker a company has had | Internal (derived) | EOD | 4 / 0 | 0 used, 4 unused |
| `trading_day` | NSE trading calendar since 2021 | Internal (derived) | Annual | 1 / 0 | 0 used, 1 unused |

## Tables in `bharat_alpha`

| Table | Holds | Provider | Refresh | Columns / JSON keys | Fields |
|---|---|---|---|---|---|
| `adjustment` | Split, bonus and similar price factors | NSE India | Event-driven | 4 / 0 | 0 used, 4 unused |
| `conformal_state` | Running error level used to size prediction intervals | Internal (derived) | EOD | 3 / 0 | 3 used, 0 unused |
| `corporate_event` | Results dates, dividends, splits, index joins and similar events | NSE India | Event-driven | 6 / 6 | 4 used, 8 unused |
| `daily_bar` | Unadjusted NSE daily bars with delivery | NSE India | EOD | 19 / 0 | 0 used, 19 unused |
| `deal` | Bulk, block and insider deals (never filled) | Internal (derived) | Static | 10 / 0 | 0 used, 0 unused, 10 empty |
| `dq_result` | Results of bharat_alpha's data checks | Internal (derived) | EOD | 5 / 0 | 0 used, 5 unused |
| `ensemble_weight` | Weight of each model member per date | Internal (derived) | EOD | 3 / 3 | 3 used, 3 unused |
| `external_fact` | Facts copied from this platform's tables, one row per field and change | Internal (derived) | EOD | 6 / 0 | 0 used, 6 unused |
| `external_screen` | Test of each copied field before a model may use it | Internal (derived) | Event-driven | 12 / 0 | 0 used, 11 unused, 1 empty |
| `fo_ban` | F&O ban list per session | NSE India | EOD | 2 / 0 | 2 used, 0 unused |
| `fo_ban_day` | F&O ban list per session | NSE India | EOD | 4 / 0 | 2 used, 2 unused |
| `fo_daily` | Stock futures per contract and session | NSE India | EOD | 12 / 0 | 6 used, 6 unused |
| `fundamental` | Fundamentals, estimates and shareholding, one row per field and change | MoneyControl + InvestSights + MarketsMojo | Quarterly | 6 / 0 | 6 used, 0 unused |
| `index_daily` | NSE index levels and valuations | NSE India | EOD | 11 / 0 | 4 used, 7 unused |
| `index_membership` | Which stocks were in an index, from when to when | NSE India | Event-driven | 5 / 0 | 0 used, 5 unused |
| `ingest_run` | One row per loader and date | Internal (derived) | EOD | 8 / 0 | 0 used, 8 unused |
| `instrument` | Securities known to bharat_alpha | NSE India | EOD | 7 / 0 | 2 used, 4 unused, 1 empty |
| `job_run` | Steps of the bharat_alpha daily run | Internal (derived) | EOD | 7 / 140 | 3 used, 144 unused |
| `macro_series` | World indices, currencies, rates and commodities | MoneyControl + FRED | EOD | 5 / 0 | 4 used, 1 unused |
| `market_flow` | Daily FII and DII cash-market flows | NSE India | EOD | 7 / 0 | 4 used, 3 unused |
| `model` | Trained models and their test reports | Internal (derived) | Event-driven | 13 / 169 | 23 used, 159 unused |
| `option_daily` | Option summary per stock, date and expiry | NSE India | EOD | 13 / 0 | 9 used, 4 unused |
| `outcome` | Result of each prediction | Internal (derived) | EOD | 12 / 0 | 7 used, 5 unused |
| `participant_oi` | F&O open interest by type of participant | NSE India | EOD | 7 / 0 | 6 used, 1 unused |
| `portfolio_run` | Model portfolio built from the recommendations | Internal (derived) | Event-driven | 13 / 4 | 3 used, 14 unused |
| `portfolio_target` | Model portfolio built from the recommendations | Internal (derived) | Event-driven | 6 / 0 | 3 used, 3 unused |
| `prediction` | Model score per stock, and the published ranking made from it | Internal (derived) | EOD | 12 / 3 | 10 used, 5 unused |
| `preopen_snapshot` | NSE pre-open auction per stock | NSE India | Intraday/Live | 11 / 0 | 5 used, 6 unused |
| `provider_id` | Vendor codes per security | Internal (derived) | Event-driven | 5 / 0 | 0 used, 5 unused |
| `realized_eval` | Daily grade of each model and member | Internal (derived) | EOD | 7 / 0 | 6 used, 1 unused |
| `recommendation` | Model score per stock, and the published ranking made from it | Internal (derived) | EOD | 12 / 0 | 6 used, 6 unused |
| `schema_migration` | Database changes already applied | Internal (derived) | Event-driven | 3 / 0 | 0 used, 3 unused |
| `session_outcome` | Picks for the next session (buy at open, sell at close) and their results | Internal (derived) | EOD | 7 / 0 | 4 used, 3 unused |
| `session_pick` | Picks for the next session (buy at open, sell at close) and their results | Internal (derived) | EOD | 9 / 0 | 4 used, 5 unused |
| `symbol_history` | NSE tickers of each security over time | NSE India | Event-driven | 4 / 0 | 0 used, 4 unused |
| `system_status` | Named state values of the engine | Internal (derived) | EOD | 3 / 31 | 0 used, 34 unused |
| `trading_day` | Days NSE traded, taken from the bhavcopy | NSE India | EOD | 2 / 0 | 1 used, 1 unused |
