# PyneCore community strategies on NSE daily bars: rules fixed 2026-12-07, before any return was read

Source: https://github.com/theonetrade/pynecore-strategies at 13f6388, PyneCore 6.12.1, Python 3.13.
Seen before writing this: a 3-stock prototype showing that trades are produced and how long runs take.

- **Strategies:** all 449, minus those containing `lookahead_on` or `request.security`, minus those that error
  or exceed 300 s over the universe.
- **Universe:** top 200 NSE stocks by median traded value in 2021, minus TMPV (price-basis seam 2025-06..10).
  Single bars that jump over 25% and revert the next session are dropped.
- **Positions:** long trades only. Orders fill at the next bar's open (`process_orders_on_close` forced off);
  stops and limits fill as PyneCore emulates them. Author sizing and commission are discarded. Overlapping
  entries in one stock count as one holding.
- **Book:** per strategy, equal weight over every stock held that day. Daily stock returns clamped to +/-40%.
- **Cost:** 0.15% on the entry day and 0.15% on the exit day (0.30% round trip).
- **Benchmark:** the equal-weight universe over the same interval (open to close on entry days, previous close
  to open on exits at the open, otherwise close to close).
- **Excess:** book minus benchmark, on days with at least 10 stocks held.
- **Periods:** 2021 is indicator warm-up only. Selection 2022-01-01..2024-12-31, confirmation 2025-01-01..2026-12-07.
- **Eligible:** at least 150 days with 10+ holdings in each period.
- **Pass:** selection mean net excess > 0 with Benjamini-Hochberg q < 0.10 (Newey-West t, 10 lags, one-sided)
  across all eligible strategies, AND confirmation mean > 0 with Holm p < 0.05 across those survivors.

Known limits, stated in advance: stocks delisted since 2021 may be missing from `stock_ohlcv`; no size, sector
or volatility neutralisation; scripts written for 24/7 crypto are run unchanged with their default inputs.
