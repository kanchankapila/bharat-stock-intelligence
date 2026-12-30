# Do shares of companies that issue new equity lag the market? (2026-12-29, AF-20261229-15)

Written before any return was computed. Script: `research/out/share-issuance-20261229/run.py`. Run once.

## Why
The owner asked for the best use of the data we hold. Paid-up equity capital by quarter is stored for about 2,400 companies back to 2012
(`marketsmojo_financials_history`, line `Equity Capital`) and no rule reads it. In other markets companies that sell new shares lag
afterwards and companies that buy back do better. It is not in the "Already tested" list. Given this repo's record, the honest expectation is a fail.

## Data
- **Issue growth** `g` = capital in the latest known quarter / capital four quarters earlier, times the price factor of every bonus issue with a
  record date between the two quarter ends (`stock_corporate_action_history`), minus 1. Splits do not change rupee capital. Standalone statement.
- **Known** from 60 days after the quarter end (the latest filing deadline). The vendor may have restated old quarters: a limitation.
- A bonus missing from the table would look like an issue. So `g` within 0.3 points of a common bonus size (10, 20, 25, 33.3, 50, 66.7, 100, 200, 300, 400,
  500, 900 or 1000%) with a price adjustment by the exchange in the same window is treated as unknown, and counted.
- Prices: NSE daily files 2010-2020 and `nse_universe_history` from 2021, series EQ, returns chained from NSE's previous close. No dividends. The capital table holds companies listed today, so issuers that later failed are missing, which would hide part of
  a true lag.
  Prices under an old symbol are joined to the current one (`semantic.symbol_alias`).
- NSE's previous close is raw on split and bonus days: it is multiplied by the recorded factor (`ohlcv_adjustment_factors`) on that day when that brings it
  closer to the open. A name with a remaining one-day move beyond -40% or +60% inside a month is dropped for that month.

## Rules
- Last session D of each month, 2013-06 to 2026-10. Eligible: 20-session mean traded value of at least Rs 5 crore, close at least Rs 15, at least 60
  sessions of history, `g` known. Enter at the open of D+1, leave at the entry open of the next month, or at the last close if the name stopped trading.
- Benchmark: equal weight of all eligible names. Name returns clipped at the 0.5 and 99.5 percentile of the month.
- **H1 (avoid):** names with `g` of at least 5%, minus the benchmark, before costs. Expected negative.
- **H2 (buy):** names with `g` of -0.5% or less (buybacks), minus the benchmark, after 0.25% a side on actual turnover. Expected positive.
- A month with fewer than 10 names in the group is skipped and counted.

## Bar
One value per month. Holm over the two one-sided tests at 5% (t 1.96, then 1.65). Also the expected sign before and from 2020-01, the expected sign in
at least 60% of calendar years, and a random group of the same size within 0.15% a month of zero. Under 20 months: LOW-DATA.

## Descriptive only
H1 at 10% and 20%, without financial companies, at Rs 50 crore, and against non-issuers in the same third of 12-1 momentum (issuers often issue after a rise).

## What a result means
H1 passing earns a forward check as an "avoid" note, never a ranker weight. A fail is recorded and not rerun with another threshold.

## Result (run once, 2026-12-29; `research/out/share-issuance-20261229/output.txt`)

| Monthly excess over the average eligible name | All | To 2019 | From 2020 | Frozen outcome |
|---|---|---|---|---|
| H1, avoid issuers (141 months, about 50 names) | +0.07% (t 0.32), wrong sign | -0.23% (t -0.62) | +0.28% (t 1.13) | **FAIL** |
| H2, buy after buybacks, after costs (104 months, about 16 names) | +0.22% (t 0.85) | +0.46% (t 0.66) | +0.16% (t 0.57) | **FAIL** |

Issuers against non-issuers of the same momentum: +0.03% (t 0.13). At 10% and 20% issue growth the sign is as expected but far from the bar (-0.24%,
t -0.98; -0.29%, t -1.03). The random group: -0.04%.

The coverage counts were seen before the run (names by year, no returns). One crash came before any return was computed: the first three months had no
eligible name; such months are now skipped, which the ten-name rule already implied. No other rule changed.
