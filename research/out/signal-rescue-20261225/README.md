# Signal rescue, 2026-12-25 (read-only analysis; no live score, weight or label changed)
Rules were written before results (RULES.md) but not committed first, so this is descriptive, not a registered test.
Panel: 92 sessions 2026-08-10..12-24, about 1,061 names a session (Rs 5 cr+, Rs 15+), next-open entry. 5d has 17 effective dates and
20d under 4, so every 5d and 20d figure is LOW-DATA. No score passes Holm at 5d. Full table: grades.csv (local only).

## Premise
IC 0.0001 was a 29-day August reading. Now: +0.025 (1d, p 0.002), +0.049 (5d, p 0.009), +0.068 (20d). Shuffled control: 0.000 / -0.006 / -0.003.
Top-decile hit rate against base: 48.5/45.7 (1d), 50.7/45.3 (5d), 51.5/44.1 (20d).
factor_backtest.py, top 50, net excess: every 5 sessions +0.15% (t 0.61) at 25 bps a side, +0.29% (t 1.18) at 15 bps; 17 periods, smallest
provable edge 0.69%; one-way turnover 69%. Rebalanced daily: -0.14% a day (t -2.51) at 25 bps. No 20-session book: the panel is too short.

## Calls (5d IC; first half / second half)
| # | Input | IC5 | Halves | Call |
|---|---|---|---|---|
| 1 | Confluence fundamentals slot (54 sessions) | +0.041 | +0.020/+0.063 | KEEP |
| 2 | Confluence composite | +0.048 | +0.061/+0.035 | KEEP, fix inside (rows 5, 9) |
| 3 | High-volatility penalty | +0.011 to +0.016 added | 70% of 27 days | KEEP |
| 4 | Raw win_probability (ml) | +0.048 | +0.050/+0.047 | FIX: discarded before the blend |
| 5 | Confluence trend and sector slots | +0.009, +0.026 | negative/positive | FIX: near-duplicates, rank correlation 0.87 |
| 6 | Technical | +0.029 | +0.024/+0.034 | FIX: PR 215 defects; 73% of names tie |
| 7 | Red-flag penalty (x0.5) | -0.023 | hurts on 89% of 27 days, p 0.06 | FIX: test label-only |
| 8 | Quality, crowding penalties | -0.002, -0.000 | crowding fires on 0.6% | DROP crowding; quality no effect shown |
| 9 | Confluence volume slot (54 sessions) | -0.008 | -0.004/-0.013 | DROP candidate |
| 10 | smart_money, breakout, dl, cs, screener | -0.022, -0.004, -0.006, +0.010, +0.003 | mixed | DROP: already weight 0, stays 0 |

## Limits
Penalty attribution has 27 sessions (5.4 effective). Sub-slots have 54 sessions. win_probability rows written after the ranking (10.8%) were removed.
Most of the live record is one stretch of tape. The list of 68 failing registry URLs (checks dated 2026-11-02..12-13, not re-probed) is kept locally, not published.

## Step 2: four shadow arms (built 2026-12-25)

Code: `src/server/accuracy_shadow_arms.py` (arms), `src/server/accuracy_scorecard.py` (read-only inputs). Readings: `live_arm_readings.csv` (local only)
(made by `first.py`; needs the scratch panel). Each arm rebuilds the published score from its stored parts and changes one thing.

**Everything below is LOW-DATA: 25-27 graded 5-day sessions, about 5 independent windows; 20 are needed.** These are also the same
sessions the red-flag idea came from, so they cannot confirm it. Only sessions after 2026-12-24 are a fresh test.

5-day readings, Rs 5 cr+ a day and Rs 15+, against the published score on the same sessions:

| Arm | Sessions rebuilt | Graded | IC | Published IC | Difference | p | Sessions better |
|---|---|---|---|---|---|---|---|
| live_raw_ml | 31 | 25 | 0.0798 | 0.0771 | +0.0026 | 0.71 | 64% |
| live_red_flag_label_only | 33 | 27 | 0.1044 | 0.0819 | +0.0225 | 0.060 | 89% |
| live_momentum_merged | 32 | 26 | 0.0797 | 0.0804 | -0.0007 | 0.61 | 38% |
| live_no_volume | 32 | 26 | 0.0832 | 0.0804 | +0.0028 | 0.079 | 73% |

Merged = the average of trend (0-15) and sector rescaled to 0-15, so momentum counts once (its maximum falls from 23 to 15).

Two different counts, both at 5 days:
- **73-75 more graded sessions** until the gate stops saying LOW-DATA (it needs 100, i.e. 20 independent windows). It pools the 25-27
  sessions above, so a pass then is partly in-sample.
- **About 100 new graded sessions** after 2026-12-24 for a clean test, above all for the red flag.

Correction: the first plan said about 100 sessions without counting history already held.

Checks: the unchanged rebuild matches the published score to within 0.01 on all 33 sessions since 2026-11-05. The raw ML input matches the
stored ml_score (rank correlation 1.000) on nearly every session from 2026-08-26 to 2026-10-15, before the trust gate flattened that score.

Gate caveat: its top-tenth return check compares an arm's own sessions with the published score over ALL 86 sessions. On matched sessions
the gross top-tenth excess is: raw ML 0.838 vs 0.827, red flag 0.966 vs 0.895, merged 0.815 vs 0.875, no volume 1.004 vs 0.875.
