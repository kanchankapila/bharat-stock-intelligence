# NiftyTrader live filters and early intraday movement: pre-registration (2026-12-17)

Written 2026-12-17 about 09:55 IST, before any return in this study was read. The only data read so far are
catalog facts (row counts, filter lists, capture timestamps, index definitions); none of them is a forward return.
Owner request: find whether the NiftyTrader live-screener data can predict intraday price movement early.

## What is already measured (not re-tested here)
- July 2026 audit (23 sessions, 256 configurations): 24 of 41 filters have the right sign; best book net of 15 bps
  is -0.004%. `live_screener_ml_scores` AUC 0.496.
- 2026-11-26 study (`2026-11-26-intraday-open-signals-preregistration.md`, AF-20261126-12, 103 sessions): the
  production early-hours list has zero excess; pre-open gap, first-bar return and VWAP deviation order names
  (mean reversion) but no book clears costs; `orb5minLow` vs `orb5minHigh` indistinguishable.
- The capitulation triple is not tradeable in 2026 (measurement.md).
This round tests only what those studies list as untested or never looked at: extreme-tail books, filter
transitions, movement magnitude, and market breadth. Four arms.

## Data (fixed)
- Captures: `live_screener_runs` rows with `total_filters > 1` and status SUCCESS or PARTIAL; timestamp text parsed
  as UTC (it mixes `Z` and `+00:00`). Membership from `live_screener_appearances` for those runs.
- Decision capture per session: the first such run whose IST time is in [10:00:00, 10:14:59]. Previous capture: the
  last such run in [09:45:00, 09:59:59]. Sessions without a decision capture are dropped.
- Filters used: the 24 price-action filters at the head of `LIVE_SCREENER_FILTERS` (`todayNR7` .. `todayBelow200SMA`);
  the 21 valuation buckets (PE, dividend yield, ROCE, ROE) are excluded as static.
- Entry: open of the first 15m bar starting strictly after the decision capture timestamp (the 10:15 bar for a
  10:00 capture). Exit: close of the 15:00 bar. `live_screener_outcomes.return_intraday` is NOT used: its entry is the
  capture-time price, which cannot be traded.
- Bars and guards exactly as the 2026-11-26 study: `intraday_ohlcv` 15m, on-grid bars, sessions with >= 2,000
  symbols at 09:15 from 2026-06-30, misbooking guard 3% vs `stock_ohlcv`, corporate-action window, unfillable entry
  (high = low) dropped, returns winsorised +/-20%, current ASM/GSM names dropped.
- First-hour range (baseline for A1): (max high - min low) / open of bars 09:15..09:45 (all three end by 10:00).
- Universe (judged): F&O (`nse_stocks.fno_eligible`, current list, hindsight) with prior-20-session ADT >= Rs 10 cr.
  Secondary (reported, not judged): non-surveillance names with ADT >= Rs 5 cr.
- Discovery / holdout: sessions sorted by date; the first 60% are discovery, the last 40% holdout.

## Arms (two-sided; direction not presumed)
| id | signal at the decision capture | target | judged on |
|---|---|---|---|
| A1 movement (volatility, not direction) | count of the 24 filters the name is in, residualised per day on the rank of first-hour range (rank OLS) | rank of abs(entry-to-exit return) | all sessions |
| A2 extreme tails | composite = sum over the name's filters of w_f, w_f = discovery-period mean of (member return - same-day universe mean) | entry-to-exit return | holdout |
| A3 transitions | composite as A2, but over filters the name ENTERED (in the decision capture, not in the previous one), weights learned on transition events only | entry-to-exit return | holdout |
| A4 market breadth | B = [(orb5minHigh - orb5minLow) + (todayStockOpenLow - todayStockOpenHigh) + (todayAbove20SMA - todayBelow20SMA)] / universe size, counting judged-universe members of each filter | same-day equal-weight universe entry-to-exit return | all sessions |

## Measurement and bar
- A1, A2, A3: Spearman IC per day (at least 50 names); the day is the unit; t = mean / (sd / sqrt(days)).
  A4: one observation per day; Spearman correlation of B with the universe return across days, t from the
  correlation (t = r sqrt(n-2) / sqrt(1-r^2)).
- Bar: |t| >= 2.50 (two-sided 0.05, Bonferroni over 4) AND the same sign in both chronological halves of the judged
  sessions.
- Winning (A2, A3): the book on the IC side, top 2% and bottom 2% of the composite (extreme tails, at least 3 names
  each), long-only net of 30 bps round trip > 0 with t >= 2, or long-short net of 60 bps > 0 with t >= 2. Secondary,
  reported only: the repo's ~18 bps intraday round trip.
- Winning (A4): hold the equal-weight universe long when B is above the discovery-period median of B and short when
  below, net of 30 bps per day > 0 with t >= 2 over the holdout. (There are no index bars: NIFTYBEES has none.)
- A1 has no cost bar. A pass means the filter count forecasts how far a name moves beyond its first-hour range: a
  volatility forecast for sizing, stop width or option use, not a directional trade.
- Zero control (reported): A2's composite with the filter-to-weight map shuffled within each day.

## Rules
No arm, universe, cost, exit, split or bar changes after the first result is printed; any change is an addendum
before the affected arm's return is read. A pass is a recommendation and a candidate for a pre-registered forward
shadow arm, never a weight change. The AF-20261126-10 and AF-20261025-01 cohorts are untouched.
Script: `research/out/niftytrader-early-movement-20261217/study.py`; data extract kept outside the repo.

## Addendum, 2026-12-17 about 10:20 IST (implementation clarification; still no return read)
Found while running the script on synthetic data with a planted signal (it recovered it: holdout IC +0.51, shuffled
control +0.11):
- A2/A3 "the book on the IC side" means the sign of the composite's mean daily IC over the DISCOVERY sessions. The
  holdout sign would choose the side with the returns being graded.
- A4's timed basket is exactly as written: long when B is above the discovery median, short when below. No sign is
  taken from the data.
