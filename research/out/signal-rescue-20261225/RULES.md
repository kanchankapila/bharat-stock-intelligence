# Signal rescue: rules fixed before any result was read (2026-12-25 03:45 IST)
Descriptive study on production data, read-only. Not committed first (owner asked for no commits), so it is NOT a registered test.

Panel: unified_recommendations_history, last call per session (forward_test_report.latest_call_per_session), sessions since 2026-08-10.
Entry next session open, exit open N sessions later, N = 1, 5, 20. Trailing 20d traded value >= Rs 5 cr (Rs 25 cr beside it), price >= Rs 15.
Forward returns winsorised per date 1/99 for ranking; no survivorship fill for IC (history itself is point in time).
Metric per score: mean daily Spearman IC, calibrated_nw p, both halves, top-decile hit rate (share beating that day's universe mean)
minus base rate, top-decile gross excess, top-decile one-way turnover, distinct-value share.
Effective dates = dates / N. Under 20 => LOW-DATA. At N=5 and N=20 this panel cannot reach 20, so those rows are LOW-DATA by construction.
Reproduction gate: unified_score IC near +0.02 (1d) and +0.046 (5d); win_probability 5d near +0.046. Stop and explain if not.
Controls: scores shuffled within date.
Multiple tests: Holm across the graded engine and factor rows at 5d.

Calls
- DROP: dead (constant, null, not produced), or IC <= 0 in both halves at 5d, or weight already 0 with earlier negative evidence and no contrary reading here.
- FIX: a verified defect in input or logic (not a reading) that removes or distorts information.
- KEEP: IC > 0 in both halves at 5d with no verified defect. Always labelled unproven.
No weight change may be recommended from this panel; only input fixes and shadow arms.

Waterfall: paired daily IC differences on identical rows.
Splits: technical at 2026-11-12, confluence at 2026-11-06, breakout-out blend at 2026-10-26.
