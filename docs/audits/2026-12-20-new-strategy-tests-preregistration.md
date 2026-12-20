# Pre-registration: two untested long histories (2026-12-20, AF-20261220-14)

Written and committed before any result was computed. Script: `research/out/new-strategies-20261220/run.py`.

## Why these two
Most collected sources began in mid-2026 and cannot be judged yet. Two have several years of history and no verdict:
1. `stock_option_features_history` from 2024-07-08: H4 (ATM implied volatility minus 20-day realised volatility predicts lower
   5-session returns) passed on 2021-01..2024-07 (IC -0.042, t -4.68). Its confirmation was left waiting for later data, now loaded.
2. `stock_corporate_action_history` bonus and split announcements (839 since 2021): never tested.

## Common rules
Entry at the next session's open after the information is known; exit at the open h sessions later. Prices from `stock_ohlcv`
(split-adjusted, `is_suspect = 0`). Costs 0.30% a round trip on actual turnover. Benchmark: equal-weight mean of the eligible set
on the same dates. ADT >= Rs 5 crore (20-session mean at the signal date), price >= Rs 15: the served list's own rule, applied
point in time. Returns clipped at the 0.5 / 99.5 percentile of each date.

## Primary tests (3, Holm at 5%, one-sided)
- **P1** rank IC of `atm_iv - rv20` with the 5-session return, stock options only, 2024-07-08 to the last gradeable date,
  non-overlapping 5-session windows. Expected sign negative.
  Contract: nearest expiry with at least 7 days to run, `illiquid` false, `atm_iv` present. At least 50 names a date.
- **P2** the same signal as a long-only book: cheapest-option fifth, mean net excess per window over the eligible F&O names. Expected positive.
- **P3** bonus or split announced: buy at the next session's open after `announce_date`, hold 20 sessions. One event per symbol per
  30 days (the first). Mean net excess over the eligible universe for the same window, averaged by entry month, t over months. Expected positive.

## Checks that can void a result
- P1 rebuild on 2021-01..2024-07 must give an IC between -0.025 and -0.060, or the rebuild differs from H4 and P1/P2 are void.
- P3: an event whose window holds a one-day move beyond -30% or +40% is listed and checked against the adjustment factors; if more than
  3% of events show an unadjusted seam, P3 is void.
- Random-signal control: |IC| below 0.01.

## Descriptive only, no verdict
P3 at 5 and 60 sessions and split by bonus / split; P1 by year; change in mutual-fund plus foreign holding (`marketsmojo_shareholding_history`),
which has five usable quarters and cannot be judged.

## What a pass means
A forward shadow arm, never a ranker weight. A failed test is recorded as failed and is not rerun with another construction.
