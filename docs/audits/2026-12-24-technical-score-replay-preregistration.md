# Technical score replay: do the corrected inputs rank stocks any worse, and do dropped setups matter?

Written 2026-12-24, before any run on production prices. Read-only. Origin: the owner asked whether a wrong input or rule is
hiding an edge. Rows AF-20261224-110 to -114.

Run on the production machine, after the 2026-12-25 00:40 IST retrain and with nothing heavy running:

    PGOPTIONS="-c default_transaction_read_only=on" npx tsx scripts/research/technical_score_arms.ts <out.csv> 2026-08-01
    backend-python/venv/Scripts/python.exe scripts/research/technical_score_replay.py <out.csv>

## Fixed in advance

- **Arms**, all recomputed by the live `detectSignals` and `scoreSignals`:
  - `BASE`: the rule live on 2026-12-24. 300 calendar days, suspect bars included, a score under 2 stored as 0, a stock with an open
    `technical_scan` recommendation stored as 0.
  - `FIX`: 400 days and suspect bars left out. This is what the pull request ships.
  - `KEEP_ALL`: `FIX`, and weak or negative scores are kept.
  - `KEEP_ACTIVE`: `FIX`, and stocks with an open recommendation keep their score.
  - `BOTH`: both of these.
- **Panel.** The last ranking of each evening since 2026-08-01, its stored ml and confluence scores, and the current `REGIME_WEIGHTS`.
  Only the technical score is replaced. Entry at the next open, exit at the close 5, 10 and 21 sessions on, clipped at 40%,
  names with Rs 5 cr or more of average daily value.
- **Primary cell.** Paired per-date rank IC of the blend at 5 sessions, t on every 5th date. Everything else is reported only.
- **`FIX`** is a correctness fix. It ships unless its difference from `BASE` has t <= -2 over all dates or in either half.
- **`KEEP_ALL`, `KEEP_ACTIVE`, `BOTH`** change the scoring rule, so neutral is not enough. One is worth proposing only if its difference
  from `FIX` is positive in both halves and t >= 2.39 (three arms). The window holds about 20 independent dates at most, so a pass
  leads to a forward trial and the owner's decision, never straight to the live score.
- One run. No other lookback, threshold or horizon is tried afterwards.

## Known limits

- Stored scores before the 2026-12-22 restart used learned weights that are gone, so `BASE` is compared with stored scores from
  2026-12-22 only. Under 90% agreement on rows that are not both zero, the run is INVALID and decides nothing.
- Post-blend penalties are not replayed. Put-call ratios older than 30 days are ignored. An open recommendation is taken to last 15
  sessions, as `signal_lifecycle` does.
- The moving-average, tied-rank and missing-momentum fixes act on the confluence score, whose past inputs were not stored. They are
  not measured here. On 2026-12-24 they touched 58 and 50 of 953 served names, and the tied rank only through a 4-point step.

## How it is run (2026-12-25, before the run)

The laptop keeps one project folder, so the scripts are on `main` ahead of the fixes they test. `main` only exports the functions they
call. The 400-day window of `FIX` is therefore a constant in the script. The rules and arms above are unchanged.

## Results

Run once on 2026-12-25, 15:04 to 15:08 IST: **INVALID**, so it decides nothing. Since 2026-12-22, 96.1% of 6,932 rows were equal, but only
46.6% of the 509 that are not both zero (90% was needed). The script skipped a stock for 15 sessions after a recommendation; live rows use
5. That error is in `BASE`, `FIX` and `KEEP_ALL` on every date, so the printed differences are not used. For the record, blend at 5
sessions over 89 dates: `FIX` t +0.75, `KEEP_ALL` -0.41, `KEEP_ACTIVE` +1.61, `BOTH` +0.88. It is not re-run; the second protocol is
`2026-12-25-technical-score-replay-2-preregistration.md`.
