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

## Addendum, 2026-12-07 ~22:45 IST: 15-minute fill retest

Written AFTER the daily results were known and BEFORE any 15-minute fill was run. Nothing above changes.

- **Question:** how much of the three passers' net excess survives when fills follow 15-minute bars.
- **Window:** 2025-01-01 to 2026-12-07 only. This is the confirmation period already seen, so it tests fill mechanics, not a new sample.
- **Signals unchanged:** each day's 15-minute bars are rescaled to the daily close and bounded so they add up to
  exactly the daily bar. A day is used only if it has 20 or more bars and its rescaled open, high and low are within
  1% of the daily ones; otherwise it is fed as one daily bar. Earlier dates are daily bars (warm-up).
- **Before any result is read:** feeding every day as a single bar must reproduce the daily run's trades exactly.
- **Arms:** the three strategies and, for each, random entries with the same exit rule.
- **Two fill bounds:** (E) the engine's fill on the 15-minute path; (C) every exit not at the day's open priced at
  the close of the 15-minute bar the engine filled it in.
- **Measure:** net excess and cost as above; real minus random as the daily difference of the two books on days both
  hold 10 or more names; Newey-West t, 10 lags.
- **Rule:** a strategy's edge is "real" only if, under BOTH E and C, net excess is above 0 with t > 2 AND real minus
  random is above 0 with t > 2. If its random-entry control is still positive with t > 2 under E, 15-minute bars are
  not fine enough for that exit and E alone says nothing.

### Amendment, 2026-12-07 22:55 IST (still before any 15-minute return was computed)

1. For the three stocks checked, 15-minute bars start 2026-06-15, not 2024-03. Window: from the first date on which
   80% or more of the 199 stocks have a usable 15-minute day, to 2026-12-07.
2. Power: that is about 110 sessions. Even if the daily-bar figures were fully real, the expected t would be about
   3.4 (hybrid), 1.7 (doji) and 1.25 (super_8). For the last two, missing t > 2 means "cannot tell", not "not real".
   The random-entry arms are the part with enough power.
3. The identity check failed on its first run (3 stocks: 887 of 1,694 trades differ from the daily run). No result
   is read until the cause is known. If the magnified engine fills a single daily bar differently, the daily-fill arm
   to compare against becomes the single-bar magnified run, and that is recorded here.

### Review amendment, 2026-12-15 — daily signal cadence is not preserved by a 15-minute input

Ledger: AF-20261215-04. Code review found that `run_strategies.py` passes every supplied bar directly to
`ScriptRunner.run_iter()`. Replacing daily input with 15-minute bars therefore reevaluates each strategy on each
15-minute bar; the current runner does not freeze the original daily signal timestamps or entry decisions. The
addendum's "signals unchanged" assumption is not established, and the failed first identity check is a blocker,
not a fill result. No 15-minute results have been read.

Before any retest, preserve the daily signal decisions and replay only their execution/fill behavior on the
intraday path, or implement an adapter that demonstrably does so. Require the all-daily input identity control to
match the original daily trades before reading any retest result. If the adapter cannot preserve order semantics,
the retest cannot answer the pre-registered fill question.
