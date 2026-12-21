# Pre-registration: turn-of-the-month forward shadow on NIFTY Next 50 (2026-12-21, AF-20261221-02)

Owner approved 2026-12-21. Written before any forward window exists. Nothing live changes; this only records and grades.

## Why
`.claude/rules/measurement.md` (2026-12-21): the 4-session turn-of-month window passes on an equal-weight basket, fails on NIFTY 50
(2011-2020 net -0.07% a month) and reads +0.50% a month net (t 1.98, 80% of years) on NIFTY Next 50 over 2011-2020. The Next 50 was chosen after
seeing the result, so the backtest cannot be the confirmation. Only months after the choice can.

## Rule (fixed)
- Window for month M: buy at the close of the second-to-last session of M, sell at the close of the third session of M+1 (return days: M's last session and
  M+1's first three).
- Statistic per window: sum of the index's daily % returns over those 4 days minus 4 times the mean daily % return of M+1's other sessions, minus 0.20 (0.10% a side).
- Series: Yahoo `^NSMIDCP` (NIFTY Next 50) is primary; `^NSEI` (NIFTY 50) is the context line, not graded. Only complete windows count; the first is the
  window around 2026-12-31.
- `research/out/deep-history-20261221/tom_forward.py` computes it from the first window on (`python tom_forward.py`); it also reproduces the 2011-2020 backtest
  line as a check on the code (expected net +0.50, t about 1.98).
- Reads: informational at 12 windows; **verdict at 24 windows (the window ending 2028-12 or later)**: pass if the mean net is above zero and the one-sided t is at
  least 1.65. A fail is final. A pass means a decision on whether an ETF trade is realistic (spreads and tracking are unmeasured; 0.10% a side is an assumption).
- Nothing here enters the ranker, an alert or a recommendation.
