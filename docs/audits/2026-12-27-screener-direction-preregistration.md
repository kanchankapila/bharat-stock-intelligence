# Can screeners predict direction? Pre-registration (AF-20261227-04)

Written and committed before any return was read. Changing a definition after the first result makes it a new
version. Origin: the owner asked whether the collected screeners predict direction. The August test of 1,563
screeners one at a time found none; most of the history used here did not exist then.

## Data

- Events: `screener_appearances`, one per (source, screener, symbol, session). `appeared_date` D maps to the last
  session on or before it. The lists are read after the close, so the entry is the next session's open.
- Left out: each provider's first capture date (every member looks new); ET Marketstats from 2026-12-12 (its lists were
  capped at 100 names until 12-11 and complete from 12-14, so 72,955 old members look new); the screener ids shared by
  ETnow and MoneyControl.
- Universe on D: `stock_ohlcv` with `is_suspect = 0`, funds and renamed duplicates dropped, trailing 60-session median
  traded value of Rs 5 cr or more, close of Rs 15 or more. An entry bar with high = low is not fillable and is dropped.
- Return: open of D+1 to close of D+h. Excess = return minus the equal-weight mean of that date's universe. Returns are
  clipped per date at 1% and 99%; the raw figure is printed beside every book mean.

## Tests

1. **Learned score (primary).** On each D, a screener's weight is its mean 5-session excess over its earlier event dates
   whose window closed on or before D, times n/(n+20), with at least 10 such dates (n = dates). A stock's score is the mean
   weight of the screeners it entered on D. Rank IC per date from the first date with 200 scored names.
2. **Labels as published.** Score = (bullish minus bearish) / all screeners entered on D, `screener_catalog.signal_bias`.
   Labels are today's, not point in time.
3. **Individual screeners.** Discovery is D up to 2026-09-30, confirmation from 2026-10-01. A screener counts on dates
   with 3 or more entrants and needs 20 dates in each half. Pick by Benjamini-Hochberg at 10%, two-sided, at 5 sessions in
   discovery; confirm at Holm 5% with the same sign.
4. **Movement (contrast, not deciding).** IC of the number of screeners entered with the absolute excess, and with the
   signed excess.

Tests 1 and 2 at 1 and 5 sessions are one family of four, Holm at 5%, with p from `signal_eval.calibrated_nw`.
Book for test 1: every fifth session, equal-weight top 50, against the universe, net of 0.30% and 0.50%, with the long-only
net return beside it.

Controls through the same code: a random score (IC must be near 0) and a planted score (must be recovered).

## Decision

Screeners **predict direction** only if test 1 at 5 sessions has IC of 0.03 or more, passes Holm, has the same sign in both
halves of the dates, and the book is positive after 0.50%. An IC that passes with a losing book is "orders returns, not
tradeable". Fewer than 20 effective dates is LOW-DATA. Nothing here changes a weight; that is an owner decision.
