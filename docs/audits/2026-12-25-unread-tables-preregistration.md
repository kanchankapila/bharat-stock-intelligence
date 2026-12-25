# Pre-registration: do the tables nothing reads hold a usable signal? (2026-12-25)

Written and committed before any return was computed. Script: `research/out/unread-tables-20261225/run.py`. Owner request 2026-12-25: review the data that
nothing reads and find out whether it is useful before anything is removed. Nothing here changes a live ranker, weight or setting.

## Already known, so not blind
- Net insider buying was tested as null on `insider_trades` (t -0.16; -1.58 at Rs 5 crore), and on 2026-10-10 a descriptive rank IC of -0.014 (insider net
  buying) and +0.003 (promoter-holding change) was recorded without a verdict. Those pooled every insider and ranked the whole universe.
- What was not tested: promoters alone, open-market trades alone, sales and pledges as a warning, the size of a holding rise as an event, and cash flow against profit.
- The other unread tables were ruled out on description: too little history (`equisense_results`, `mc_quarterly_estimates`, `orderflow_minute`,
  `nse_orderbook_depth`), already tested (`ndtv_fno_basis`, chart patterns, option activity), or vendor copies of numbers held elsewhere (`mc_general_metrics`).

## Data
- Prices: `nse_universe_history`, series EQ, 2021-01 to the last session, delisted names included, returns chained from NSE's own `prev_close`.
  Dividends are not included. A symbol rename starts a new series (limitation).
- `nse_pit_disclosures` (disseminated 2021-01 to 2026-05-02), `nse_shareholding_history`, `et_cashflow_history`, `dalalos_financial_trends_history`.
- Eligible at a rebalance: 20-session mean traded value >= Rs 5 crore, close >= Rs 15, at least 60 sessions of history.

## Common rules
- Rebalance on the last session D of each month. Only information published by the end of D counts. Enter at the open of D+1, leave at the entry open of the
  next rebalance; a name with no price at the exit leaves at its last close.
- Portfolio: every eligible name that carries the flag, equal weight. Benchmark: equal weight of all eligible names. A month with fewer than 10 flagged names is
  skipped and counted. Name returns clipped at the 0.5 and 99.5 percentile of the month.
- Buy tests (T1, T4, T5): net of 0.25% a side on actual turnover. Warning tests (T2, T3): gross, since avoiding a stock costs nothing.
- Statistic: monthly excess over the benchmark, one-sided t over months in the expected direction, Holm at 5% over the five tests.
- **A test passes only if all of:** Holm holds; the sign is right in both halves of its months; right in at least 60% of calendar years; and still right against a
  benchmark matched on traded-value fifth (so that it is not only a small-stock effect).
- Fewer than 36 usable months: LOW-DATA, no verdict.
- Control: 200 random books of the same monthly size; the mean must be within +-0.15% a month.
- Checks that void T1 to T3: the stated value differs from quantity x close by more than a factor of two on over 10% of market trades. Then value = quantity x close
  is used instead and that is stated. Rows whose quantity x close exceeds Rs 5,000 crore are dropped as typing errors and counted.

## The five tests
- **T1 promoters buy in the open market.** Category contains "promoter", mode is market purchase, equity shares. Flag: purchases minus market sales disclosed in the
  trailing 63 sessions >= Rs 1 crore. Expected positive.
- **T2 promoters sell in the open market.** The same net figure <= minus Rs 1 crore. Expected negative.
- **T3 promoters pledge shares.** Pledges created minus revoked, disclosed in the trailing 63 sessions, >= Rs 1 crore at the close. Expected negative.
- **T4 promoter holding rises.** Latest shareholding filing (broadcast by D, at most 100 days old) shows promoter holding at least 0.5 points above the filing for the
  quarter before, each in the latest version known at D. Expected positive.
- **T5 cash backs the profit.** (Operating cash flow - net profit) / revenue for the last March year, used from 1 July. Net profit and revenue are the sum of the four
  quarters on one statement basis (consolidated if all four exist, else standalone). Financial companies are left out. Flag: the top fifth of eligible names with
  a value; benchmark: eligible names with a value. Expected positive. Limitation: today's company list and possibly restated figures, which flatter the result.

## Descriptive only
By year, turnover, months skipped, book size, cost at 0.15% a side, the bottom fifth of T5, a fall of at least 0.5 points for T4, traded value of flagged names.

## What a pass means
A forward check first, or for T2 and T3 a note on the stock page; never a ranker weight. T1 to T3 also need a live source, because NSE's feed stopped on 2026-05-02.
A fail is recorded as failed and is not rerun with another threshold or window. Whatever the result, these small tables stay: together they are under 0.1 GB.
