# Score logic test: pre-registration (written 2026-12-31, before any return was read)

Owner approved: scope (confluence and technical first), test before changing, price parts rebuilt from daily prices, one corrected
version, technical with and without, top 50 after 0.50%, 5 and 10 sessions, and the two bars below. Ledger: AF-20261231-16 (first numbered -14; `main` had taken that ID).
Code: `research/out/score-logic-20261231/`. No live score changes in this pass.

## Arms (three, no others)

- `CURRENT`: confluence price parts plus technical, blended.
- `FIXED`: the same with three changes to confluence: (1) volume points only when that session's close is above its previous close;
  (2) the 4 trend points for `momentum_score > 70` are removed, the 0-8 momentum slot stays; (3) above the 200-day average scores
  once: the +5 stays, the duplicate +3 is removed. The +2 for being more than 5% above it stays (it measures distance).
- `NO_TECH`: `CURRENT` confluence alone.

## Rebuild

- Confluence = trend + volume + momentum slot, each with the regime multiplier, then percentile rank 0-100 within the date.
  Fundamentals are left out of every arm, and so is the 4-point `rank_composite` item (it uses fundamentals).
- Technical = mean of the last 4 sessions' score (the ranker's window), then percentile rank. Score = `detectSignals` and
  `scoreSignals` run on the adjusted bars (last 205 sessions); below 2 counts as 0.
- Left out of the technical score (no long history): win-rate multipliers, news, put-call ratio, earnings discount, FII discount,
  and skipping names with an open recommendation. The ranker's penalties applied after the blend are left out of every arm.
- Blend: the live base weights with ML dropped. Deciding run: the `SIDEWAYS` weights and multipliers (the code's fallback) on every
  date, because stored regime labels start only in 2023-11 and may be backfilled.
- Universe on each date: median 20-session traded value of Rs 5 cr or more and price Rs 15 or more, companies only, dead ones included.
  ASM and GSM flags cannot be rebuilt.

## Rebuild check: all must pass, or no return is read

Sessions from 2026-10-01 to 2026-12-24, median across dates, at the 0 or 1 session lag that matches `volume_ratio` best.

| Input | Against stored | Needed |
|---|---|---|
| volume ratio | `technical_signals.volume_ratio` | rank correlation 0.80 |
| above 200-day average | `technical_signals.above_sma200` | agreement 0.90 |
| momentum slot | `confluence_signals.sector_strength_score` | rank correlation 0.80 |
| confluence price sum | stored trend + volume + momentum | rank correlation 0.80 |
| technical, names flagged | `technical_signals.signal_score` not 0 | overlap (Jaccard) 0.50 |

## Trading rules

Scores at the close of day t; top 50 bought at the next open, equal weight, sold at the close of session t+h (h = 5, then 10).
Periods do not overlap (one fixed schedule every h sessions, from the first date with 252 sessions of history). A share that opens
locked up (open = high = low, 4.5% or more above the previous close) is not bought. A share that stops trading is sold at its last
close. Ties are broken by one fixed random order (seed 0). 0.50% per holding; it cancels in a paired difference, so turnover is
reported beside it.

## Pass marks (frozen)

- **Fixes:** adopt `FIXED` if the mean of `FIXED - CURRENT` per period is 0 or more at **both** 5 and 10 sessions. A pass does not
  show the fix earns more.
- **Removing technical:** only if `NO_TECH - CURRENT` is positive with t 2 or more at **both** 5 and 10 sessions. Even then the
  weight changes only on the owner's decision.

Reported and not deciding: top 10, the 2011-2018 and 2019-2026 halves, excess over the average liquid share, and a run from 2023-11
with stored regime labels. Controls run first: returns shuffled within each date (both differences must be within t 2 of zero) and a
planted 1% a period for the names only the new arm holds (must be found).

## Rebuild check result (2026-12-31): FAILED on technical. No return was read.

57 sessions, lag 0 (the better lag).

| Input | Needed | Got | |
|---|---|---|---|
| volume ratio | 0.80 | 0.993 | pass |
| above 200-day average | 0.90 | 0.973 | pass |
| momentum slot | 0.80 | 0.961 | pass |
| confluence price sum | 0.80 | 0.925 | pass |
| technical, names flagged | 0.50 | 0.371 | **fail** |

Under the rule above, the test stops here.

**Diagnostic, run after the failure (not part of the rule).** Stored signals were scored again without put-call ratio signals and without
news, as the rebuild does. Overlap: October 0.158, November 0.571, December 0.620, all sessions 0.441, so it still fails. October stored
scores flag 4.5% of names against about 15% in the rebuild; the cause is not established.

**Proposed change** (as written on 2026-12-31). Run the `FIXED - CURRENT` comparison as registered (its own inputs all pass). Report
`NO_TECH - CURRENT` but do not let it remove technical. This would move a frozen rule after its check result was seen, so it is the
owner's decision.

## Amendment (approved by the owner 2027-01-01, after the failed check, before any return was read)

- Run the test despite the failed technical check. Only `FIXED - CURRENT` decides, on the bar above.
- `NO_TECH - CURRENT` is reported and cannot remove technical.
- The frozen outcome stays on record: the check failed and, as registered, the test stopped. Running it is the owner's judgement.
- Correction to "its own inputs all pass": fix (1) uses the previous close, which the rebuild check did not test. Checked now, with no
  return read: on liquid share-days 2010-2026 the previous close used equals the share's prior bar within 0.1% in 100.0% of cases in
  every year, is never missing, and gives the same up/not-up answer.
- Control gate, stated before the controls are run: the planted effect counts as found if `FIXED - CURRENT` has t 2 or more at both 5
  and 10 sessions; shuffled returns must give t within 2 of zero for both differences. Otherwise the real run is not made.

**Correction (2027-01-01, after the run):** the previous-close match above could not have failed, because the panel builds that
figure from the prior bar. Checked against NSE's raw previous close instead, on 1,826,409 liquid share-days with no recorded
factor: it equals the prior raw close within 0.1% in 99.8% of cases (lowest year 2012, 98.6%), is never missing, and gives the
same up/not-up answer in 99.96% (lowest 99.8%). The cause of the mismatches was not checked.

## Result (2027-01-01, one run, under the amendment): the fixes do NOT meet the bar. Live score unchanged.

Controls first: planted 1% found (`FIXED - CURRENT` t 10.39 and 3.28); shuffled returns within 2 (t -0.02, +0.68, -1.74, +1.42).

Deciding, top 50 after 0.50%, per period. 2011-10-04 to 2026-12-11 (5 sessions), to 2026-11-27 (10).

| | 5 sessions, 751 periods | 10 sessions, 375 periods |
|---|---|---|
| `FIXED - CURRENT` (needed 0 or more at both) | **-0.003% (t -0.19)**, fails | +0.020% (t +0.71), passes |
| `NO_TECH - CURRENT` (reported only) | -0.031% (t -1.12) | +0.012% (t +0.22) |
| net: CURRENT / FIXED / average liquid share | -0.355 / -0.358 / -0.405% | +0.138 / +0.158 / -0.047% |
| excess t: CURRENT / FIXED | 1.05 / 1.01 | 1.91 / 2.19 |
| turnover: CURRENT / FIXED | 0.57 / 0.58 | 0.63 / 0.63 |

Not deciding: top 10 `FIXED - CURRENT` +0.045% (t 0.97) and +0.050% (t 0.54). Halves (top 50) 2011-2018 -0.011% and +0.054%,
2019-2026 +0.005% and -0.010%. Stored regime labels from 2023-11: -0.011% (t -0.34) and +0.020% (t 0.32).

**Reading (judgement):** neither version is measurably different from the other. The miss at 5 sessions is tiny, and the bar is
not moved for it. The excess figures are for a rebuilt score (no fundamentals, one regime's weights), not for the live ranking.
