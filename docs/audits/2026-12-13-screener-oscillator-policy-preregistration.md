# Screener oscillator-label policy: pre-registration (AF-20261213-04)

Written 2026-12-13 about 10:05 IST, before the replay was run. Candidate:
`src/server/screener_policy_candidates.py::measured_oscillator_bias` (unwired).

## What is being tested
`screener_momentum_score` rebuilt with and without the candidate. For a screener whose name contains
oversold/overbought, the candidate sets the sentiment AND replaces the name-keyword guess in
`compute_features`: oversold -> bearish (nlp_engine's 5-year backtest, t -4.26), overbought -> neutral (t -0.18).
Today's labels: oversold bullish, overbought bearish (`classify_screener`). 83 catalog rows would change
(trendlyne 32 bullish->bearish, 45 bearish->neutral; etnow 6 bearish->neutral); applied across all sources, as wiring would.

## Script
`research/out/screener-oscillator-policy-20261213/replay_oscillator.py` is `replay_pins.py` (AF-20261126-11) with
`pinned_bias` replaced by `measured_oscillator_bias`; nothing else differs (membership, dates 2026-09-01 .. 2026-11-19,
next-session open to close, ADT >= Rs 1 cr, |return| <= 40%, 0.32% cost, point-in-time `load_screener_meta`, same
hindsight limit: names and categories are current ones). Run once, read-only, outside the barred windows.

## Decision (AF-20261026-71 ship rule, unchanged)
Ship unless the paired daily rank-IC difference (candidate minus current) has t <= -2 in either half of the dates on
the primary (3-day) membership. Fewer than 20 graded dates is LOW-DATA: do not ship. Also report top-50 net of 0.32%.
"Ship" means the labels are corrected; it is not a claim of edge. No label is added or removed after the result.

## Benchmark candidate (item 2): no replay, and why
`bayesian_score` uses raw-return win rate; its alpha term needs a Nifty value on EVERY row of a screener, and proxy rows
carry none, so `alpha_20d` is non-null for 2 of 1,013 Trendlyne screeners (20/133 MoneyControl, 18/438 ETnow, 0/98 ET) and
`alpha_norm` is the constant 1/3 for the rest. A benchmark change therefore cannot move `screener_momentum_score`; it
changes only `outcome_20d` (read by `screeners.router.ts`) and the sparse `alpha_20d`. Wiring it is a display/label
decision, tracked separately in the ledger row.
