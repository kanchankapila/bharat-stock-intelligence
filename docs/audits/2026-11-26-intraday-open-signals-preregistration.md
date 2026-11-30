# Intraday open-session signals: pre-registration (2026-11-26)

Written 2026-11-26 about 20:20 IST (the first run finished before 20:30), before any return in this study was read. Data-quality queries (coverage,
bar labels, pre-open timing) were run first; none of them read a forward return.

## Why now
The July intraday audit (`docs/audit-2026-07-31/INTRADAY_PIPELINE_AND_STRATEGY_AUDIT.md`, deleted in ff415363; read it with `git show ff415363^:docs/audit-2026-07-31/INTRADAY_PIPELINE_AND_STRATEGY_AUDIT.md`) had 23 sessions and
ran 256 configurations (best net at 15 bps: -0.004%). `intraday_ohlcv` now holds ~105 full-universe sessions
(2026-06-30..2026-11-26), and `preopen_stock_snapshot` (pre-open IEP gap and order imbalance, captured 09:10 IST)
has never been graded. `early_hours_predictor.py` (production, shown in the UI) has never been graded.
This is a new sample for the July directions and a first test for the pre-open fields. Prior searches are
counted below; this round is five hypotheses.

## Data rules (fixed)
- Bars: `intraday_ohlcv`, `interval='15m'`, labelled by bar START (checked: a 09:15 and a 15:30 bar exist;
  the 15:30 bar is post-close, 70% zero volume; the 15:15 bar has negative volumes on 607 rows since 11-01).
  Keep bars whose minute is a multiple of 15 and second 0 (07-29 has 11,465 off-grid bars).
- Sessions: IST weekdays with at least 2,000 symbols having a 09:15 bar, from 2026-06-30. (Drops 06-29 partial,
  10-04 Sunday.)
- Exit: close of the 15:00 bar (15:15 IST, before broker square-off). Never the 15:15 or 15:30 bar.
- Misbooking guard: drop a symbol-day if the 15:00 bar close differs from `stock_ohlcv` close by more than 3%.
- Corporate actions: drop symbol-days within one session of a split/bonus/rights date in `corporate_actions`
  (ex_date) or `stock_corporate_action_history` (record_date).
- Unfillable entry: drop if the entry bar has high = low.
- Returns winsorised at +/-20%.
- Liquidity: prior-20-session mean of close x volume from `stock_ohlcv` (decision day excluded).
- Surveillance: drop current `nse_stocks.is_asm`/`gsm_stage` names (current flags: hindsight, stated).
- Pre-open rows: only those with `fetched_at` time between 09:05:00 and 09:14:59 (naive IST, per
  `preopen_fetcher.py`) on the session date.

## Universes
- **Primary (judged): F&O** — `nse_stocks.fno_eligible` (current list, hindsight) and 20d ADT >= Rs 10 cr.
  Intraday shorting in the cash market is available on these names, so both tails are tradeable.
- Secondary (reported, not judged): all non-surveillance names with 20d ADT >= Rs 5 cr.

## Hypotheses (direction not presumed; two-sided)
| id | signal | known at | entry |
|---|---|---|---|
| H1 | production `early_hours_predictions` emitted set (rows with `computed_at` 03:00-03:59 UTC on the date) | ~09:12 IST | 09:30 bar open |
| H2 | `preopen_imbalance` | 09:10 IST | 09:30 bar open |
| H3 | `iep_gap_pct` | 09:10 IST | 09:30 bar open |
| H4 | first-bar return: 09:15 bar close / 09:15 bar open - 1 | 09:30 | 09:30 bar open |
| H5 | VWAP deviation at 10:15: 10:00 bar close / session VWAP of bars 09:15-10:00 - 1 (VWAP from typical price x volume, as `intraday_features.py` derives it) | 10:15 | 10:15 bar open |

## Measurement
- H2-H5: Spearman rank IC per day between signal and entry-to-exit return, at least 50 names; the day is the
  unit; t = mean / (sd / sqrt(days)).
- H1: per day, mean return of emitted F&O names minus mean of all primary-universe names; t across days.
- Book per hypothesis (H2-H5): decile on the side the IC sign picks (top decile if IC > 0, bottom if IC < 0),
  equal weight, return minus the same-day universe mean ("excess") and absolute net of 30 bps round trip
  (15 bps a side); long-short = top minus bottom decile net of 60 bps. Stress: 40 bps round trip per leg.
- Robustness (reported, not judged): H4 with entry at the 09:45 bar open (bid-ask bounce check).

## Bar (all required, primary universe)
1. |t| of the daily statistic >= 2.81 (two-sided 0.05, Bonferroni over 5);
2. same sign in both chronological halves of the sessions;
3. "winning strategy" additionally requires the implied book (long-only or long-short) net of costs > 0 with
   t >= 2.0. A pass on 1-2 alone is an ORDERING finding, not a profit claim.

Prior search count: the July audit's 256 configurations on a different (earlier, 23-session) sample; the 11-26
screener shadow grading; this round 5 hypotheses x 1 judged universe. No hypothesis, universe, cost, exit or
bar changes after the first result is printed. No production weight changes come from this study; a pass is a
recommendation and a candidate for a pre-registered forward shadow arm. The AF-20261126-10 cohort and the
2026-11-27 screener-pins replay are not touched.

Script: `research/out/intraday-open-signals-20261126/study.py` (output beside it).

## Addendum, 2026-11-26 about 20:29 IST (after H1-H5 results, before any H6 return was read)

**H1 implementation fix (matches the text above, not a rule change):** 283 of the 14,420 hour-3 rows have a
`computed_at` UTC date different from `date` (the AF-20261112-05 stale-date rescores). The rule above says
"on the date", so those rows are excluded and H1 is re-run.

**H6, live intraday screener (`live_screener_appearances`), new arm; the Bonferroni count becomes 6, bar |t| >= 2.87.**
Membership: the symbol appears under `filter_key` `orb5minLow` (or `orb5minHigh`) in a `live_screener_runs` row
with status SUCCESS or PARTIAL whose timestamp (parsed as UTC; the text mixes `Z` and `+00:00`) falls 09:15-09:59 IST
on the session. Earliest appearance per symbol-day. Entry: open of the first 15m bar starting at or after the run
timestamp; exit the 15:00 bar close; same data guards as above. Statistic per day (at least 3 members): mean
`orb5minLow` return minus the day's primary-universe mean 09:30-entry return; t across days, both halves same sign.
Winning: long `orb5minLow` net of 30 bps > 0 with t >= 2, or `orb5minLow` minus `orb5minHigh` net of 60 bps > 0 with t >= 2.
`live_screener_outcomes.return_intraday` is not used (entry definition unverified).
