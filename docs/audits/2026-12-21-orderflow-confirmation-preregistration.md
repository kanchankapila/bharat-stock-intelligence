# Pre-registration: does morning order flow confirm a Buy rating?

Written 2026-12-21, before any one-minute row was stored. Owner: the platform owner asked whether the live order-flow feed can be
linked with other data to confirm stock recommendations. Nothing here changes a published classification.

## Data

- Flow: `orderflow_minute`, written by the HeatCharting bridge. Buy and sell quantity is a **quote-rule estimate**: each stream
  frame carries the volume traded since the previous frame and its last price, classed against the latest best bid and ask.
- Ratings: `unified_recommendations_history`, the latest run computed before the session opens (never the served table).
- Universe: the Nifty 50 names the feed carries. Expected 12 to 13 Buy or Strong Buy names a day.
- Vendor history (`bv`) is **not used**: measured 2026-12-21 over 56 minutes it follows candle direction (0.87) and barely agrees
  with the quote-rule split (0.30), so a back-test on it would test price direction, not flow.

## Rule (frozen)

- Feature: net buy share = (buy - sell) / (buy + sell), summed over 09:15 to 10:14 IST. A name-day needs 50 of the 60 minutes.
- Confirmed: net buy share > 0. Not confirmed: <= 0.
- Entry: last traded price of the 10:14 minute. Exits: (a) same-day close, the last stored price before 15:15; (b) the next
  session's close, chained with the `stock_ohlcv` close-to-close ratio so a split cannot enter.
- Excess: the name's return minus the equal-weight mean of every covered Nifty 50 name over the same window.
- Statistic, one value per date: (mean excess of confirmed Buy names - not confirmed) minus the same difference among Hold
  names. The Hold split is the control: it is what flow says on its own. A date needs at least one name in all four groups.
- Test: two-sided t over dates (intraday here has tended to mean-revert). Exit (a) is primary, (b) secondary.
- Round-trip cost of 50 bps applies to any trading claim; it cancels in the difference above.
- Read at **60 usable dates**, not before. Expected around March 2027. No threshold, window or feature may change after that.

## Limits

About 6 names per group per day, so only a large effect can be seen. A pass makes this a challenger arm
(`ranker_challenger_gate.py`), not a change to the ranking. A null result ends the idea for this window.

`nse_orderbook_depth` has its own frozen test (`2026-12-03-orderbook-depth-preregistration.md`) and is not read here.

Reader: `scripts/orderflow_confirmation_report.py`. Retention of `orderflow_minute`: 730 days (the split cannot be refetched).

## Clarifications, written 2026-12-21 with 0 rows in `orderflow_minute`

They fix how the reader reads the rule above; the rule is unchanged.

- A trade is a buy above the mid of the latest best bid and ask, a sell below it, unclear at the mid or when that book is more than 5 s old.
- A "minute" of the 60 is any stored row from 09:15 to 10:14, with or without a trade in it. The 10:14 row must carry a price.
- "The latest run computed before the session opens" is the latest `generated_at` before 09:15 IST. `computed_at` is the session date, not a write time.
- Exit (a) must be a price later than the 10:14 minute.
- Exit (b) = (exit (a) price / entry) x (next session close / that session close) - 1. It leaves out the move from the last stored price to the official close.
- The market mean is over every usable name that day, whatever its rating. The 60 dates are the first 60 usable for exit (a).
