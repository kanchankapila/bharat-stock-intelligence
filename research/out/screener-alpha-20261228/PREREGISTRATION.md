# Screener alpha term: pre-registration (AF-20261213-05), written 2026-12-28 before any run

**Question.** 30% of a screener's `bayesian_score` is an alpha term that is a constant for almost every screener. Does a working
alpha term make the score better at telling which screeners' stocks do well next?

**Arms** (all else as in `screener_performance.compute_pit_scores`):
- `live`: today's rule, alpha only when every row has a Nifty value.
- `rows`: alpha over the rows that have a Nifty value (the approved proposal).
- `signed`: as `rows`, and the Nifty return takes the screener's sign too: `sign * (stock - nifty)`. Today's formula computes
  `-stock - nifty` for a bearish screener.

**Design.** Score dates every 20 sessions, so the target windows do not overlap. The score uses only appearances older than the
production resolution lag. Target: over the appearances of the next 20 sessions, the screener's mean of `sign * (return_20d minus the
mean return_20d of all distinct stocks that appeared that day)`. Screeners with at least 30 resolved appearances before and 10 in the window.
Bullish and bearish screeners only.

**Primary metric.** Spearman rank correlation of score with target per score date; the difference to `live`, averaged over dates.

**Pass.** Difference above 0 with t above 2 across at least 20 score dates. Fewer than 20 dates is LOW-DATA whatever the sign, and
nothing is wired in. Two candidate arms, so a pass also needs p below 0.025.
