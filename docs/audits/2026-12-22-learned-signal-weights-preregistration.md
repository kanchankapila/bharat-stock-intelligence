# AF-20261221-14: do the learned pattern weights help the ranking?

Every step only reads the database. Written 2026-12-22, before any production result was seen.

1. From the repo root: `backend-python/venv/Scripts/python.exe scripts/sql.py -f research/out/learned-weights-20261222/diagnose.sql --limit 0`
2. From the repo root: `node research/out/learned-weights-20261222/replay.mjs af14-replay.csv`
3. From `src/server`: `../../backend-python/venv/Scripts/python.exe ../../research/out/learned-weights-20261222/grade.py ../../af14-replay.csv`

## Fixed in advance
- Arms: `as_read` (what the scan reads: sectors ALL and Unknown), `all_one` (baseline), `own_sector` (what the scan would read if the
  mismatch were repaired), `random` (control). Same patterns, win rates, regime and confluence in every arm; ml is left out because production drops it.
- Sample: sessions since 2026-08-10, one ranking per session, entry at the next open, returns winsorised per date.
- Primary: `as_read` minus `all_one`, paired rank IC at 5 sessions, traded value of Rs 5 cr or more. `own_sector` minus `all_one` is the second
  test, so each needs a calibrated p below 0.025. Everything else is descriptive.
- Invalid if the replay matches under 95% of stored pattern scores, or if `random` beats `all_one` at p below 0.05.
- Under 20 effective dates the answer is LOW-DATA. At 5 sessions this sample holds about 18, so a verdict at 5 sessions needs roughly two more weeks.

## Limits
- `signal_type_weights_history` starts later than the oldest frozen "Unknown" weights. For those the live row is used from the day after its last update. Before that a missing key replays as 1.0; the 95% check exposes it. (Added 2026-12-22 after the live weights were read and before any comparison result was seen.)
- The panel crosses the 2026-10-06 and 2026-11-06 population changes. Both arms sit on the same side of each, so the paired difference is comparable.
- Tested on made-up data only (it separates the arms when Unknown weights exist and reports them identical when they do not).

## Run of 2026-12-22: INVALID, not graded
- The replay matched 9,790 of 20,967 stored pattern scores (46.7%) against the 95% bar, so no arm was compared and nothing here says whether the weights help.
- Cause for rows since 2026-11-12: a scan that runs on a later UTC day than its scan date reads a single history snapshot with 1 to 3 readable rows,
  and every missing pattern counts as 1.0. The replay carried the last known weight forward instead. Mismatches before that date are unexplained.
- Stored rows can be overwritten by the next morning's scan, so they do not show the scores the evening ranking used.
- A corrected run must rebuild each score by the time it was calculated, and may use only sessions whose stored scores it reproduces. If that
  is only the sessions since 2026-11-12, 20 effective dates at 5 sessions need about 100 sessions, which is around April 2027.

## 2026-12-25: withdrawn, never graded
- Frozen outcome: INVALID on 2026-12-22. No arm was compared, so there is no result either way.
- Judgement (Claude), not a result: the comparison is withdrawn, because it could not reach 20 effective dates before about April 2027 and no decision waits on it.
- The scan stopped reading the weights on 2026-12-22, and `scoreSignals` no longer takes them, so `replay.mjs` would now report every arm as identical. Do not run it.
- Reading learned weights again needs a new pre-registered test first.
