# Participant-wise F&O positions as an index-timing signal: pre-registration (AF-20261203-09)

Written 2026-12-03 13:28 IST, before any signal was joined to any return. Owner request. Read-only: nothing here changes
a score, weight, call or schedule.

## What was looked at before writing (no returns against any signal)
- `nse_participant_positions`: 1,214 sessions 2022-01-03..2026-12-02, five participant rows per day, `kind='oi'` and
  `'vol'`; no zero denominators in `oi` index futures. 3 NIFTY50 sessions in the span have no participant file.
- Files are published after the close (about 18:00-19:30 IST), so day D is usable from the D+1 open.
- `stock_ohlcv` NIFTY50: 1,240 sessions from 2021-12-01, no missing open; open equals the prior close on 0.08%.
- Monthly expiry dates come from `stock_futures_eod_history` (RELIANCE, `expiry_rank = 1`, `is_expiry_day`).
- No test of these positions was found in `measurement.md` or `measurement-history.md`.

## Signals (index futures, `kind='oi'`)
Net share r = (fut_idx_long - fut_idx_short) / (fut_idx_long + fut_idx_short). A ratio, so lot-size revisions and the
monthly roll do not move it mechanically the way contract counts do.

| id | signal | expected sign |
|---|---|---|
| F1 (primary) | one-session change in FII r | + (follow FII) |
| F2 | FII r, z-score against its trailing 250 sessions (min 120) | + |
| C1 | one-session change in CLIENT r | - (fade clients) |

The participant rows sum to zero across participants (TOTAL long = TOTAL short), so F1 and C1 are not independent;
agreement between them confirms nothing.

- A change is NaN when the previous NIFTY session has no file.
- Signal days on a monthly expiry, or on the session after one, are excluded.
- Primary form: the residual of the signal after an OLS on NIFTY50's own day-D return and trailing 5-session return
  (positions chase price). The raw signal is reported beside it. Corr(signal, day-D return) is reported as a leak
  check; it is not evidence.

## Outcome
NIFTY50 open(D+1+h) / open(D+1) - 1, h = 1 and 5. Family: 3 signals x 2 horizons = 6 tests, Holm at 5%.

## Ordering statistic
x_D = z(residual signal) x demeaned forward return (its mean is the correlation). Two p-values: calibrated
Newey-West (`signal_eval.calibrated_nw`, horizon h) and an exact circular-shift p (every shift of at least 60 sessions
of the signal against the returns, which keeps a persistent signal's own autocorrelation). The test uses the LARGER.

## Book (decides whether it pays)
- Each day's position is sign(residual signal) x expected sign; for h = 5 the position is the mean of the last 5 daily
  positions. An excluded or missing signal day carries the previous position. Held open to open, from D+1.
- Cost on every change of position: |change| x half a round trip. Round trip 0.144% (`indian_market_costs`, futures,
  charges plus large-cap slippage; 0.104% charges alone); also shown at 0.20%.
- Carry: a long futures position pays and a short receives 0.02% per session (about 5% a year of basis).
- Alpha series: (position - mean position) x (return - carry) - cost. Subtracting the mean position removes credit for
  simply being long a rising index. Also shown: raw net, and long-or-flat against buy-and-hold.

## Verdict
PASS only if all hold: Holm across the 6 (larger p); expected sign; same sign in both halves and in at least 4 of the
5 calendar years; alpha mean > 0 with calibrated p < 0.05. Ordering without a paying book is "ranks, does not pay".
A pass is a hypothesis for a forward arm, never an edge, and nothing is wired.

Power, stated in advance: about 1,130 usable sessions gives roughly 80% power at the first Holm step for a correlation
of 0.10 at h = 1, and only about 0.23 at h = 5 (about 226 independent windows). Smaller effects can be missed; a null
means "none at this size", not "none".

## Harness gate
Before any signal is read: 30 random sessions' h = 1 and h = 5 open-to-open returns from the loader must equal an
independent SQL computation to 1e-9. Outputs: `research/out/participant-20261203/`.
