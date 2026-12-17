# NiftyTrader live filters as an entry-timing overlay and as a close-of-day multi-day input: pre-registration (2026-12-17)

Written 2026-12-17 about 10:45 IST, before any return in this study was read. Only catalog facts were read (table
columns, generation times and row counts of `unified_recommendations_history`). Owner approved both tests on
2026-12-17; scheduled to run 2026-12-18 after 16:05 IST. Companion to
`2026-12-17-niftytrader-early-movement-preregistration.md` (arms A1-A4); none of its arms is re-tested here.

## Why these two
Measured already (measurement.md, AF-20261126-12): intraday moves here mean-revert, NiftyTrader strength filters
fade and weakness filters recover, but the reversal is smaller than an intraday round trip. Both tests below avoid
paying a new round trip: B1 changes only WHEN the system buys what it buys anyway; B2 spreads one delivery round
trip over a multi-day hold. Both are listed as untested in measurement.md's 2026-11-26 entry.

## Shared data rules (fixed)
- Captures: `live_screener_runs` with `total_filters > 1`, status SUCCESS or PARTIAL; timestamp text parsed as UTC
  (mixed `Z` / `+00:00`). Membership from `live_screener_appearances`.
- Coverage: a symbol is covered by a capture if it appears in `todayAbove20SMA` or `todayBelow20SMA` in it (every
  priced NiftyTrader name is in one of the two). Uncovered symbols are excluded, never treated as "not flagged".
- An empty filter in a capture is treated as "no member flagged" (filters can be legitimately empty: `orb5minHigh`
  had no rows at the 2026-12-16 15:30 capture). A filter that is empty in more than half of an arm's decision
  captures is removed from that arm's set, mechanically; the per-filter empty share is printed first.
- Bars: `intraday_ohlcv` 15m, on-grid (minute multiple of 15, second 0), labelled by bar start; sessions with
  >= 2,000 symbols at 09:15. Daily data: `stock_ohlcv`. Current ASM/GSM names dropped (hindsight, stated).
  Corporate-action window as the 2026-11-26 study (split/bonus/rights within one session).
- Liquidity: prior-20-session mean of close x volume (Rs cr), decision day excluded.
- Judged family: B1, B2-H1, B2-H5 = 3 statistics; bar |t| >= 2.39 (two-sided 0.05, Bonferroni over 3) and the same
  sign in both chronological halves.

## B1 - entry timing for the daily Buys
- Population: `unified_recommendations_history` rows classified `Buy` or `Strong Buy`; the entry session is the
  first session whose 09:15 bar starts after the row's `generated_at`. One trade per symbol per entry session.
  Covered by the decision capture. Sessions from 2026-08-11 (first entry session after the history starts).
- Decision capture: the first capture of the entry session with IST time in [09:30:00, 09:44:59].
- Strength set S = {todayGapUP, todayStockOpenHigh, orb5minHigh} (the measured fading side).
- Entries (all prices are bar opens of the entry session):
  - E0 (current practice): 09:15 bar open.
  - D (naive delay control): open of the first bar starting after the decision capture (normally 09:45).
  - T (timed): if the symbol is in S at the decision capture, wait: enter at the open of the first bar starting after
    the first later capture in which it is not in S; if it is still in S at every capture up to 14:45 IST, enter at
    the 15:00 bar open. If not in S at the decision capture, enter as D.
- Saving per trade vs E0: s_X = 100 x ln(E0 / X) (positive = cheaper fill). The exit is the same in every arm, so
  the saving is exactly the return improvement in log terms, whatever the holding period.
- Judged statistic: per session, the mean over S-flagged trades of (s_T - s_D) (the filter's information beyond a
  plain delay); sessions with at least 3 flagged trades; t across sessions.
- ADOPT requires the judged bar AND the per-session mean over ALL covered trades of s_T > 0 with t >= 2.0 (beats
  what the book does today). Reported, not judged: s_D alone, the share of trades flagged, the share forced to 15:00,
  and the same numbers for Buys with ADT >= Rs 10 cr.

## B2 - the close-of-day capture as a multi-day input
- Decision capture per session D: the last capture with IST time in [15:00:00, 15:35:00].
- Universe: covered, non-surveillance, ADT >= Rs 10 cr. Sessions from 2026-06-30.
- Score = (# of S5 filters the name is in) - (# of W5), S5 = {todayGapUP, todayStockOpenHigh, orb5minHigh,
  range52WeekHigh, higherHighHigherLow}, W5 = {todayGapDown, todayStockOpenLow, orb5minLow, range52WeekLow,
  lowerHighLowerLow}.
- Control: the day's own return r0 = close_D / close_(D-1) - 1 (`stock_ohlcv`); one-day reversal is already known,
  so the judged signal is the per-day residual of rank(score) on rank(r0) (rank OLS).
- Forward returns from `stock_ohlcv` (entry is the next session's open, never the capture price):
  H1 = open_(D+1) to close_(D+1); H5 = open_(D+1) to close_(D+5). Winsorised +/-20% (H1) and +/-40% (H5).
- Statistic: Spearman IC per day (at least 50 names) of the residual against the forward return. H1: all sessions.
  H5: only every fifth session from the first (non-overlapping windows); the all-session mean is reported as context.
- Book, side fixed in advance from the prior evidence (mean reversion): long the bottom decile of the raw score
  (most weakness). The score is a small integer, so ties at the cutoff are all included; if the cutoff score is 0 or
  above, the book is the names with a negative score; a day with fewer than 5 names has no book. WINNING requires the judged bar AND (book - universe mean) - cost > 0 with t >= 2, cost 0.18%
  (H1, intraday) and 0.22% (H5, delivery round trip, measurement.md).
- Reported, not judged: raw-score IC, and the IC of r0 alone.
- Power, stated before any result: H5 has about one independent window per five sessions (about 23 from 2026-06-30).
  An H5 FAIL with |t| below the bar at that n is LOW-DATA, not "no effect".
- Synthetic check (planted effects, before any real return): B1 recovered a planted fade (+0.81%, PASS) and B2-H5 a
  planted 2% weakness rebound (PASS); with no plant every arm FAILED.

## Rules
No arm, set, universe, cost, window or bar changes after the first result is printed; any change is an addendum
before the affected arm's return is read. The script is tested first on synthetic data with a planted effect. A pass
is a recommendation for a pre-registered forward shadow, never a weight or execution change by itself.
Script: `research/out/niftytrader-timing-close-20261218/study.py`; data extract kept outside the repo.
