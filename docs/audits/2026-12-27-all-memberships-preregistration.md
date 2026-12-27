# Model trained on all screener memberships: pre-registration (AF-20261106-04)

Written before any candidate was trained. A changed definition is a new version, not this one.
Owner request, 2026-12-27: rebuild the screener history and retrain with all memberships.

## Question

Does the ensemble rank forward returns at least as well when its seven `screener_*` inputs come from every open
membership instead of the entries of the last 3 days?

## Arms (same rows, same split, same untuned parameters, same seed)

- **old:** production's 3-day window.
- **all (primary):** every open membership (`screener_membership_replay.new_arm`, 3-day liveness).
- **no_et (secondary):** as `all`, without ET Marketstats. Only the first 100 names of each ET list were stored
  before 2026-12-14, and the missing ones cannot be recovered, so `all` changes meaning on that date: the median
  bearish count goes from 6 (2026-12-11) to 17 (2026-12-24), and 40% of stocks reach the model's cap of 20. Without
  ET the median stays 6 to 7 and 10 to 12% reach the cap on every date checked.

All arms are rebuilt with production `compute_features` and point-in-time screener ratings. Ratings exist from
2026-07-01; before that date the seven columns are blank in every arm. The model's caps are not changed.

## Test

Walk-forward. Five consecutive test blocks cover the last 50% of the labelled sessions since 2026-07-01. For each
block the model trains on labelled rows whose signal date is at least 21 calendar days before the block starts.

Per test date: Spearman rank correlation (IC) between the prediction (mean per stock) and the return from the next
open to the close five sessions later, for stocks trading Rs 5 crore or more a day (20-day average known on the
date), without suspect bars.

- **Primary:** paired difference IC(arm) - IC(old), Newey-West t with 5 lags; also per half.
- **Reported, not deciding:** each arm's own IC; top-decile return minus the universe, net of 0.50%; share of `old`'s
  top decile kept; dates after 2026-11-19 separately, because 2026-09-01 to 11-19 already favoured this change.
- Under 20 independent (non-overlapping 5-day) dates the result is LOW-DATA.

## Decision

An arm is **eligible** when its mean paired difference is above 0 and neither half reads t <= -2. If both are eligible,
`all` is used, unless `no_et` beats it with paired t >= 2.

Eligible does not mean live. Production inputs change only in one step with a model that was trained on them and that
the normal promotion check accepts, because the active model never saw these values. If the check rejects it, or no
arm is eligible, production stays as it is. A LOW-DATA pass is no evidence of an edge.

## Result, 2026-12-27

**No arm is eligible. Production stays as it is.** 57 test sessions, 11.4 independent: LOW-DATA.

| Arm | IC (t) | Top decile net of 0.50% | IC minus `old` (t; halves) | `old` top decile kept |
|---|---|---|---|---|
| `old` | +0.0253 (0.99) | -0.31% | | |
| `all` | +0.0248 (0.95) | -0.28% | -0.0004 (-0.34; -1.25, 0.58) | 93% |
| `no_et` | +0.0242 (0.94) | -0.29% | -0.0011 (-0.78; -0.73, -0.58) | 93% |

After 2026-11-19 (19 sessions): `all` +0.0004 (t 0.17), `no_et` -0.0021 (t -0.61). The first grading step failed on a
database connection that had been idle for six hours; the saved predictions were then graded unchanged.
