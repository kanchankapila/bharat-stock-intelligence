# Second replay of the corrected technical score (pre-registered 2026-12-25)

**Why a second one.** The first (`2026-12-24-technical-score-replay-preregistration.md`) was INVALID: its `BASE` matched 46.6% of the
509 stored scores that are not both zero. 208 of the 272 misses came from the script, which skipped a stock for 15 sessions after a
`technical_scan` recommendation although the live rows are written with a 5-session horizon. 52 came from news averages that cannot be
rebuilt later, 10 from put-call ratios.

**What has already been seen.** The first run printed all its cells. `FIX` against `BASE`, blend, 5 sessions, 89 dates: difference
-0.0000, t +0.75, halves -0.82 and -0.48. This run is therefore not blind. It asks one question only: do the corrections do harm.
The three arms that change the scoring rule (`KEEP_ALL`, `KEEP_ACTIVE`, `BOTH`) are dropped and are not tried again here.

## Arms

| Arm | Definition |
|---|---|
| `BASE` | The live rule: 300 days of bars, the news average stored with the row, the latest put-call ratio of any age |
| `FIX` | 400 days without suspect bars (AF-20261224-110), news published in the last two days (AF-20261225-31), no ratio older than 10 days (AF-20261225-30) |

Both skip a stock while its recommendation is open, from the row's own `horizon_days` and `resolved_at`.

## Rules, fixed before any return is read

- **Instrument first.** `technical_score_replay.py <csv>` prints agreement only. The arms script may be corrected against stored scores
  at this stage, and each correction is listed under Results. Under 90% on rows since 2026-12-22 that are not both zero, no return is read.
- **One run** with `--returns`. Panel, costs of entry and primary cell as in the first protocol: paired per-date rank IC of the blend at
  5 sessions, t on every 5th date, names with Rs 5 cr or more of daily value.
- **`FIX` is a correctness fix.** It is proposed to the owner unless its difference has t <= -2 over all dates or in either half.
  A pass is not evidence of an edge.

## Known limits

- `FIX` news is rebuilt from `published_at`, `BASE` news is the stored value, so part of their difference is the source, not the rule.
- Stored scores before 2026-12-22 used learned weights that are gone; agreement is measured from that date only.
- Post-blend penalties, the moving-average, tied-rank and missing-momentum fixes are not measured, as before.

## Results

Not run yet.
