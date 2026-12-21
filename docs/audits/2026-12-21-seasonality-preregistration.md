# Pre-registration: calendar-month seasonality, point in time (2026-12-21)

Written and committed before any result. Script: `research/out/deep-history-20261221/seasonality.py`. Owner request 2026-12-21: "explore if trading based on
seasonality can give positive returns; MoneyControl endpoints give seasonality returns about each stock".

## What MoneyControl gives, and why it cannot be backtested directly
`seasonality-analysis/get-best-month-stocks` (stored in `mc_seasonality_best_stocks`, 1,389 rows from 2026-08-13 to 2026-12-20, year 2026 only) lists per
calendar month the stocks that were positive in every tracked year (`trend=bullish`, `total_yr == tot_yr`) or in none (`bearish`), with the average, best and worst
change. `seasonality-analysis/details` returns a per-stock month profile. Both are summaries over the whole history up to today, so grading them on past months
would use the very months being graded. Many listed names have only 4 to 9 tracked years: among 1,000 stocks, about 3% are positive in all of 5 years by chance
alone (30 names a month). So the test below rebuilds the same statistics from our own prices using only years before the month being traded. MoneyControl's own
lists are then a forward-only source (see the shadow note at the end).

## Data and common rules
As `2026-12-21-deep-history-strategies-preregistration.md`: bhavcopy 2010-10..2020-12 plus `nse_universe_history`, chained from NSE prev_close, point-in-time
Rs 5 cr / Rs 15 universe, monthly rebalance on the last session, entry at the next open, exit at the next rebalance's entry open, returns clipped at the
0.5 / 99.5 percentile, 0.25% a side on actual turnover, benchmark the equal-weight eligible set, expected sign positive, one-sided t over months.
Calendar-month return of a stock = chained close index at the month's last session minus the previous month's. Months 2016-01 to the last: halves 2016-01..2020-12
and 2021-01..last. Pass needs: Holm significant (3 tests), positive in both halves, positive in at least 60% of calendar years, random-fifth control gross
excess inside +-0.15% a month.

## Primary tests (3)
- **S1 same-month average.** Signal for month M: mean return of the same calendar month over the previous 5 years (at least 4 observed). Top fifth.
- **S2 MoneyControl's rule, point in time.** Names positive in every one of their previous up to 8 same-month observations (at least 4). Rank the qualifiers by their
  mean and hold the top min(100, count); skip a month with fewer than 20 qualifiers (counted).
- **S3 market-month timing on NIFTY 50** (Yahoo `^NSEI`, close to close, monthly). For each calendar month, the mean NIFTY return of the same month over the previous
  8 years (at least 7 observed); the 6 calendar months with the highest means are "in", the others cash. Per month: strategy return minus 0.10% for each switch,
  minus 0.5 times the month's NIFTY return (the average time in the market). Expected positive; t over months from 2016-01.

## Descriptive only, no verdict
S1 and S2 by year; S2 count of qualifiers by month; bottom fifth of S1; the same rules with 3 and 8 years of lookback; "sell in May" (May to October vs
November to April) on NIFTY; the share of MoneyControl's stored bullish names whose chained history shows the same all-positive record.

## What a pass means
A forward shadow, never a ranker weight. A fail is not rerun with another lookback. MoneyControl's lists for the coming month can be logged forward at no
cost (they already refresh); that arm is a shadow only and needs the owner's decision.

## Addendum 2026-12-21 (after S1-S3 were graded, before this test was run): seasonality as a complement to another signal
MoneyControl's own description says seasonality is meant "to complement other signals". One extra test, registered here, single so no correction:
- **S4 momentum with a seasonal filter.** Unfiltered arm: the top fifth by momentum 12-1 (as H1). Filtered arm: the same top fifth, keeping only names whose
  same-month average over the previous 5 years (at least 4 observed) is above zero; names without that history are dropped from the filtered arm; a month
  with fewer than 20 names left is skipped and counted. Same universe, costs (0.25% a side on each arm's own turnover) and months 2016-01..last.
  Metric: paired net excess of the filtered arm minus the unfiltered arm, one-sided t over months. Pass: positive, t >= 1.65, positive in both halves
  (2016-2020, 2021-last). Not tested and not planned: sub-month windows (weeks of the month), because the daily series for them is a different design.
A fail is final for this construction.
