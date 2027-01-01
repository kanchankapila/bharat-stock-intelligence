# Data source options: what is available, what can stand in for what, and what it is worth

Measured on 2026-12-29 unless a line says otherwise. Starting point: 1,085 captured addresses (`docs/categorized_working_json_urls.*`, local files).
Vendors rarely publish definitions, so meanings are read from key names, labels and sample values. Every key of the 214 market addresses we do not store is explained in the local dictionary (`docs/data_dictionary.csv`, rows marked "Not collected");
the list with verdicts is in [datamap.md](datamap.md). Rebuild both with `scripts/build_datamap.py`.

## 1. In short

- **We already hold almost everything on the list.** Of the 214 addresses not stored, 146 repeat data we have, 51 are not useful, 12 are page
  material and 5 are worth using.
- **A captured address is not a working one.** The lists use NiftyTrader's old host, which answers "Unauthorized". The same paths on
  `www.niftytrader.in/api/niftytrader/` gave data for 63 of 68, the same with and without a sign-in on the 14 compared. **No new login process is needed**;
  our server already signs in where it must (`niftytraderAuthService.ts`).
- **The parameters decide what an address returns.** [data-source-parameters.md](data-source-parameters.md) lists all of them with the id each vendor wants and
  what happened when the value was changed. Two of them mattered at once: standalone or consolidated accounts (section 2), and the IPO list, which has 297
  past issues once `status` and `limit` are changed.
- **One finding is worth acting on:** a new issue trails the market by about 2.3% in the eight sessions when its 90-day anchor lock-in ends (section 5).
- **Better sources fixed two faults** (section 2). That is worth more than any new signal here: nothing in this project has a proven edge after costs.
- **The load problem is Trendlyne:** about 3,700 single-stock requests a day, 129 minutes. About half can be replaced by arithmetic on our own prices (section 4).

## 2. What a better source corrected

| Fault | Before | After |
|---|---|---|
| Index P/E, P/B, dividend yield (`index_valuation`, AF-20261229-14) | The newest row carried the P/E of the day before, P/B was cut to one decimal, holidays got made-up rows, 19 indices had no P/E, P/B or yield | NSE's own daily index file: one request for all 146 indices, in place of about 375 requests and 7.9 minutes |
| Economic calendar (`eco_calendar`, AF-20261204-07) | MoneyControl lists only the current day, so "coming events" was always empty for India | InvestSights: two requests give 30 days ahead, on 2026-12-29 with 30 India and 250 US events |
| Earnings surprise (`stock_earnings_beats`, AF-20261229-17) | Asked MoneyControl for standalone profit (`financialType=S`): Reliance FY26 stored as an 18.5% beat. The two bases gave different labels in 23 of 58 company-years. A model input also used a surprise 60 to 90 days before it had to be published | Both bases read, the more current one kept, consolidated on a tie: Reliance in line. About twice the companies |

All three go live when the pull request is merged and the production folder is updated: the nightly jobs read that folder. The third also needs its database
change (`npm run migrate:up`).

## 3. Alternates for each kind of data

"Same" means compared on the stated sample. "Not compared" means the fields match but nobody has checked the values.

| Data | Main source | Stand-in | Whole market in one call? | Checked |
|---|---|---|---|---|
| Daily closing prices | NSE daily file | **TejHQ `v1/snapshot/nse`** (ISIN, trades, turnover; same evening) | yes | Same close for 3,036 of 3,036 shares on 28 Dec and 3,025 of 3,025 on 29 Dec |
| Index P/E, P/B, yield | NSE index file | MoneyControl for BSE indices | yes | NSE is the publisher. The InvestSights copy is dated one session late: do not use |
| Economic calendar | MoneyControl (all countries, today) | InvestSights (India and US, 30 days ahead) | yes | Both used together |
| Bonus, split, dividend dates | NSE filing feed, MoneyControl history (about 2,000 single-stock requests a week) | **Trendlyne `events/calendar-v2`** (one call a week of events), Economic Times home file (5 rows a list) | yes | Not compared row by row |
| Quarterly results | NSE filings | MarketsMojo, MoneyControl, Trendlyne `annual-results` | no | Filing amounts checked against `cmots_quarterly_results` (3,969 filings) |
| Balance sheet by year | none (total assets for 2025 and 2026 only) | **MoneyControl `balance-sheet`**, up to 23 years | no, one per company | Not compared. No filing dates |
| Cash flow by year | Economic Times (`et_cashflow_history`) | MoneyControl `cash-flow`, 12 to 16 years | no | Not compared |
| Share capital | MarketsMojo, by quarter from 2012 | MoneyControl `capital-structure` | no | Not compared |
| Returns, RSI, ADX, ATR | Trendlyne, one request per stock | **our own prices** | yes | See section 4 |
| Option chain | NSE | NiftyTrader (open), Trendlyne smart options | by index or stock | Not compared here |
| F&O ban list | NSE | NiftyTrader `ban-list` (adds the share of the limit in use) | yes | Not compared. NSE publishes the same limits in its daily `combineoi` file, back to October 2010; its ban flag equals NSE's ban list on 60 of 60 days checked (2027-01-01) |
| Bulk and block deals | NSE file | StockEdge, NiftyTrader (10 rows a page) | no | The exchange file is complete |
| New issues | NSE | InvestSights `ipo` (lock-in end dates, investor quotas), StockEdge, Economic Times | yes | 297 listed issues since May 2026, 151 of them with lock-in end dates; the one checked by hand is 30 and 90 days from allotment. NSE's own `public-past-issues` without dates gave 1,540 issues back to 2012 on 2026-12-31 (1,469 of them from 2017), SME marked, a few under a temporary code (Ola Electric as OLAPP) |
| Macro series | FRED and others | InvestSights `economic-indicators`, MoneyControl US bonds | yes | Not compared |

Joining: use the ISIN or NSE symbol where the vendor sends one. TejHQ and Tickertape do. MoneyControl, StockEdge and Economic Times use their own ids, which must go
through our id tables: MoneyControl gives one code to two companies in 52 cases.

## 4. Sharing the load

Evening of 2026-12-29, from the application log: Trendlyne about 129 minutes, MoneyControl 61, intraday bars 37, InvestSights 28, NiftyTrader 19, NSE 19.
Trendlyne refused about 224 requests that day. `ml-daily-ops` takes 153 minutes on average, 271 at worst.

| Step | Saves | Risk |
|---|---|---|
| 1. Index valuation from NSE (done, not live yet) | about 270 MoneyControl and 105 Trendlyne requests a day, 7 minutes | none found: equal to our history since 2021 apart from 2 P/E and 19 P/B rows |
| 2. Work out Trendlyne's price and technical figures from our own prices | about 1,800 Trendlyne requests and about an hour a day | They are model inputs (`ml_ensemble.py`, `exit_policy.py`), so the models must be retrained and compared first |
| 3. Read Trendlyne's events calendar in place of the weekly stock-by-stock read of bonuses and splits | about 2,000 MoneyControl requests a week | Compare four weeks side by side first; keep the old read monthly for history |
| 4. Fall back to TejHQ when NSE's daily file fails | no requests; removes a single point of failure | One small free service: a stand-in only |

How close our own figures are to Trendlyne's (correlation; typical difference):

| Figure | Agreement | Replace? |
|---|---|---|
| 3-month return | 0.998; 0.64 points | yes |
| ADX | 0.994 | yes |
| 1-month return | 0.984; 3.7 points | yes, after matching the start day |
| RSI | 0.973; 0.16 | yes |
| ATR % | 0.958; 5.8% apart | yes |
| 1-month delivery | 0.85 | no, defined differently |
| Distance to the 3-month high | 0.44 | no, defined differently |

## 5. Best use of the data, as a market and quant analyst

The record matters here. Over 1,500 screeners, 23 chart setups, news, flows, analyst targets and a dozen factors have been tested, and none makes
money after Indian costs. So the data earns its keep in this order: **correct facts, lower cost, fewer avoidable losses, honest grading**, and only then new signals.

### Tested today
**Companies that issue new shares, and companies that buy back.** Paid-up capital by quarter since 2012 was stored and unused. Rules were frozen first, then
run once on 2013 to 2026. **Both failed:** issuers were not worse than the rest (+0.07% a month, t 0.32), and buying after buybacks made +0.22% a month after
costs (t 0.85, needs 1.96). So buying more balance-sheet data for this idea is not justified. Details:
[2026-12-29-share-issuance-preregistration.md](audits/2026-12-29-share-issuance-preregistration.md).

**New issues around the anchor lock-in dates, and a three-part combination.** Rules frozen first, run once on 2011 to 2026
([details](audits/2026-12-29-ipo-lockin-and-combination-preregistration.md)):

| Rule | Against the average stock | Verdict |
|---|---|---|
| Avoid a new issue for 8 sessions from day 83, when the 90-day lock-in ends | -2.26% (t -4.65, 327 events) | **Passed, and holds up:** issues listed before that rule existed show nothing on the same days |
| The same at the 30-day end | -1.24% (t -2.38) | Passed, but it has faded since 2022 |
| Buy a new issue around day 34, hold 20 sessions | +2.94% net (t 3.80) | Passed, but only half the events win and a few large gains make the average. Forward test, not a buy rule |
| Momentum, profit growth and low volatility together, monthly | +0.24% a month net (t 1.23) | **Failed**, and below momentum alone |

### Ranked uses

| # | Use | Data | Why it is worth it | State |
|---|---|---|---|---|
| 1 | Do not enter at a locked price band | `mc_pricefeed_daily` bands | The order cannot be filled, or the share cannot be sold again | live since 29 Dec |
| 2 | Do not enter for five sessions after a bonus or split announcement | NSE filings | -2.3% (2021-26) and -1.6% (2011-20) against similar stocks: the strongest warning we have | live since 29 Dec; forward test running |
| 3 | Show the coming RBI, inflation and Fed dates beside a plan | `eco_calendar` | A gap on such a day can jump over a stop. Explains risk; predicts no direction | the Macro page lists 7 days ahead and fills once the change is live; plans do not show it yet |
| 4 | Stop distance and size from expected movement | `breakout_score`, ATR, India VIX | `breakout_score` orders the size of the next move (t 8.5) but not its direction | forward test running on sizes (AF-20261111-02); not used for stops |
| 5 | Limit the order size to what the market can take | `orderflow_minute`, `nse_orderbook_depth` | The assumed spread was confirmed (1.2 to 2.5 bps one way). The effect of a larger order can be worked out from the five stored price levels | order books from 3 Dec, order flow from 21 Dec; look again in March 2027 |
| 6 | Warn when a stock is close to an F&O ban | NSE `combineoi` file, or NiftyTrader `ban-list` | In a ban only closing trades are allowed in its futures and options. Little effect on cash shares | tested 2027-01-01 (AF-20270101-07): no effect on the share over 5 sessions, so no warning for cash shares |
| 7 | F-score and asset growth | MoneyControl `balance-sheet` with NSE result dates | The two best-known quality tests we have never been able to run | **Studied 2026-12-30: do not fetch.** 1,686 requests for asset growth, about 3,400 for the F-score (cash flow is missing too). The likely gain, about 2% a year before costs, is less than the history can prove (3.0-4.4%): [study](audits/2026-12-30-long-term-list-study.md) |
| 8 | Do not enter a new issue while its 90-day lock-in ends | InvestSights `ipo` dates | -2.3% in eight sessions, about as strong as the bonus warning | no published Buy has fallen in the window yet, because a company joins our list after 60 sessions; add the warning when the first ones do. Forward test verdict 2028-07-31 |

### Extra data most likely to give an edge
The two warnings that held up here, bonus announcements and lock-in ends, share one thing: **a dated event, public in advance or at once, that makes people trade.**
More opinions about price have never helped. So, in order:

| # | Data | Why it could work | Where, and what we have |
|---|---|---|---|
| 1 | Anchor allotment: who, how many shares, lock-in dates | Size of the coming sale against daily volume should separate the large falls from the small | Dates: InvestSights since May 2026. Sizes: the allotment filing. Neither is stored |
| 2 | Other dated selling: 6-month lock-in of pre-IPO holders, lock-ins of institutional and preferential placements, offers for sale | Same mechanism, larger holdings | Exchange filings and offer documents. Not stored as dates |
| 3 | Index additions and removals (MSCI, FTSE), with announcement and effective dates | Index funds must trade on a known day | Press releases of the index companies; whether their history is free is not checked. **NSE's indices were tested on 2026-12-30** from 498 releases on niftyindices.com: joining the Nifty 500 is a lead, the Nifty 50 and 100 fail (AF-20261230-21). We store today's membership only |
| 4 | Position limit in use per stock (`combineoi`) | Shows where futures positions must be cut | NSE, free, daily from October 2010 (`nsearchives.nseindia.com/archives/nsccl/mwpl/combineoi_DDMMYYYY.zip`; 14 files damaged). Tested 2027-01-01, no effect over 5 sessions (AF-20270101-07). We store the ban list only |
| 5 | Entry to and exit from surveillance stages (ASM, GSM, trade-to-trade) and price-band changes | Margin and trading rules change overnight | NSE's daily `REG1_IND` file works; the one from April 2024 was gone, so history must be collected from now. Our flags start on 2026-06-30 |
| 6 | Analyst estimates as they stood on each day | Revisions can only be tested with dated copies | Being collected; do not stop |
| 7 | Your own orders: time, price asked, price filled | The one cost no vendor can tell us | The broker's trade report is enough |

None of these is an edge until it passes a test. Item 4 can be tested soonest because its history is public.

### Do not spend time on
Vendor scores and moods (InvestSights psychology and momentum, MarketsMojo calls), chart-pattern and gap lists, seasonality, grey-market premium,
option build-up labels, news lists. Each is a copy of something tested here without success, or a vendor's opinion with no track record.

## 6. Reading vendor data safely
- **Date it by when it was public,** not by the period it describes. MoneyControl's yearly tables carry no filing date: use the date of that year's results from NSE.
- **An answer with status 200 can be empty or a refusal.** Check the content.
- **Old years may be restated.** A test on them is kinder than reality.
- **Listed-today bias:** vendor histories leave out companies that failed.
- **Terms of use:** personal, low-volume reading. The repository is public, so vendor values stay out of it; only addresses, key names and meanings are committed.
