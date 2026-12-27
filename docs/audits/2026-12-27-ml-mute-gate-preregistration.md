# Pre-registration: should the ranker mute the ML score? (AF-20261227-25)

Written 2026-12-27 about 22:12 IST, before the replay below was run and before any date it will be judged on.

**Question.** `regime_edge_weight` shrinks `ml_score` to a flat 50 when a calibration slope pooled over all dates is not
positive, so ML has had no part in any list since at least 2026-11-20. Pooling mixes the level of the day with the order
inside it. Does leaving the ML order in improve the list?

**What was seen first.** Live `win_probability`, only rows stamped before the next open, 2026-08-17 to 12-17, stocks with
Rs 5 cr or more of daily value: per-date rank IC at 5 sessions +0.053 (t 3.18, 82 dates, 16.4 independent: LOW-DATA),
top tenth +0.37% per 5 sessions before costs. So past dates are not a clean test.

**Arms, one variant only.** A: the list as served (confluence and technical). B: the same percentile blend with the raw
`win_probability` percentile added at the ML weight already in `REGIME_WEIGHTS`. Same stocks, same dates.

**Judged on** list dates from 2026-12-28 on. Entry at the next open, exit at the close 5 sessions later, Rs 5 cr or more of
daily value, costs from `indian_market_costs.py`. Overlap-corrected t (Newey-West, lag 5).

**Primary:** mean per-date difference (B minus A) in rank IC at 5 sessions.
**B is adopted only if**, after 100 graded sessions (20 independent periods): the primary is above 0 with t of 2.6 or more,
AND the top 50 names of B return no less than those of A after costs, AND the share of the top 50 replaced after 5 sessions is no more than 10 points higher.
Otherwise the gate stays. No look before 100 sessions decides anything. The owner decides on adoption.

**Descriptive only:** the same comparison on 2026-08-17 to 12-17, reported with this caveat.

**Amended the same evening, after the first replay and before any judged date:** the t bar went from 2 to 2.6, because with
5-session overlap and 100 sessions pure noise passes 2 in 12.5% of draws and 2.6 in 5% (4,000 simulated draws); turnover is
counted against the list 5 sessions earlier, and a round trip is charged only for names that leave.

Command: `backend-python/venv/Scripts/python.exe scripts/measure_ml_mute_gate.py` (add `--start 2026-08-17 --end 2026-12-17` for the replay).
