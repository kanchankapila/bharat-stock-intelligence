# Re-runs, two follow-up opportunities, and one correction: pre-registration (2026-11-26)

Written 2026-11-26 about 20:38 IST, before any return below was read. Follows
`2026-11-26-intraday-open-signals-preregistration.md` (H1-H6, AF-20261126-12). Outputs in `research/out/rerun-20261126/`.

## Part A, re-runs of existing studies on current data (original harnesses, read-only, no `--persist`)
- `screener_combo_finder.py --tier1` (capitulation triple; last reproduced 2026-08-27).
- `forward_test_report.py` (published ranking, frozen protocol).
- `factor_backtest.py --factor value_book_to_price --rebalance 21 --top-k 50 --cost-bps 25` (last 2026-10-27).
  `momentum_12_1` is cited from today's hysteresis run (same panel).
- `research/out/af-20261119-09/oi_all_expiry_test.py` (futures OI; table now runs to 2026-11-26).
- Not re-run: `paper_book.py` (frozen, runs nightly; its 2026-11-25 block is reported), AF-20261126-10 (cohort starts
  11-27), the 11-27 screener-pins replay, AF-20261025-01 (graded today).
Re-runs report what the harness prints; no definition is changed.

## Part B, two follow-up opportunities
Both come from H3 (gaps fade, IC -0.035) on the same 68 pre-open sessions. **They are in-sample follow-ups: a pass is a
candidate for a pre-registered forward shadow arm, never a result.** Bonferroni over 3 judged tests: |t| >= 2.47.

**O1, extreme gap fade (intraday).** Universe: point-in-time F&O (symbol has a `stock_futures_eod_history` row on the
session's `trade_date`), 20d ADT >= Rs 10 cr, non-surveillance, the H1-H6 data guards. Gap = `iep_gap_pct`
(pre-open rows stamped 09:05-09:14 IST). O1-long: gap <= -2.0%, buy at the 09:30 bar open. O1-short: gap >= +2.0%,
short at the 09:30 bar open. Exit the 15:00 bar close. Per day (days with at least one name in the leg), mean
leg return net of 30 bps round trip; t across days. Pass: net > 0, t >= 2.47, both chronological halves positive.
Reported, not judged: 50 bps stress (open spreads on gappers are wider) and a +/-3.0% threshold.

**O2, gap-up delay as an entry-timing rule for the positional book.** Calls: `forward_test_report.load_calls` +
`latest_call_per_session` (entry = the session after the call's session, as the forward test defines it).
Names classified `Buy` or `Strong Buy`, 20d ADT >= Rs 10 cr, non-surveillance, with a valid pre-open row on the entry
day. Rule: if `iep_gap_pct >= +1.0%`, buy at the 15:00 bar close instead of the session open (`stock_ohlcv.open`, the
harness entry). Saving per name = (open - close_15:00) / open, in %. Tape control: per day, D = mean saving of gap-up
names minus mean saving of the other Buy names (needs at least 1 and 3). Pass: mean D > 0, t >= 2.47, both halves
positive. Also reported: the raw saving of gap-up names and the "always delay" saving of all Buy names.

## Part C, correction: point-in-time F&O for H1-H6
H1-H6 used today's `nse_stocks.fno_eligible` (hindsight). Re-run with the point-in-time membership above. **This is
a judgement made after the H1-H6 results were read**; the frozen outcome stays as reported and the corrected one is
printed beside it. A session with no futures rows is dropped.

## Part D, capitulation triple decomposition (added after the Part A harness output was read, before this was run)
The Part A re-run printed spread +0.489%, t 3.42, 433 days. That "spread" is basket minus 0.15% minus the same-day
universe mean, pooled over 2021-2026. A long-only trader earns the absolute return, the repo's intraday cost is 0.30%
round trip, and the record says 2026 turned negative. Using the harness's own functions and signal rows (no definition
change), report for `gap_down AND open_eq_low AND top_loser`: per day, (a) the harness spread, (b) absolute basket
return net of 0.30%, (c) basket minus NIFTY50 open-to-close net of 0.30% (a hedgeable excess); by calendar year;
and by ADTV tier Rs 5-10 cr, 10-25 cr, >= 25 cr. Judged as still standing only if (b) or (c) has t >= 2.0 overall
AND is positive in 2025 and 2026 separately. Also: the harness verdict uses p < 0.05 for the best of every combination
searched without a multiple-testing correction (a harness defect, fixed test-first).
