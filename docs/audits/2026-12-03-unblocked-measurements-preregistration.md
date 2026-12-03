# Unblocked EVIDENCE measurements: pre-registration (AF-20261103-11, AF-20261118-03, AF-20261113-27, AF-20261119-15)

Written 2026-12-03 17:40 IST, before any of the numbers below was computed. Owner request: "run whatever can be run just now"
from the open ledger rows that touch scoring and are not calendar-blocked. Read-only; nothing here changes a score, weight,
schedule or call. Script and output: `research/out/unblocked-20261203/`.

Common panel (as R5-R7 and AF-20261203-03): `stock_ohlcv`, `is_suspect` = 0, sessions with >= 1,000 priced symbols; ADT
(20-session median close x volume) >= Rs 10 cr and close >= 20; signal at the close of D, entry D+1 open, exit open h sessions
after entry. Harness gate before any candidate is read: 30 random panel forward returns must equal independent SQL to 1e-9.

## R1 - regime label vs run-time inputs (AF-20261103-11)
- Model: the live `hmm_regime.pkl` for every comparison, so the model cannot explain a difference.
- For each 2026 `market_regimes` row with `backfilled` = false and a `features_json`: decode the trailing 120-day window from
  today's (final) inputs exactly as `_label_day` does (no write), once as is and once with the last row replaced by the stored
  `features_json` (the inputs the run actually saw). Report the share of dates whose label differs, and the stored-vs-final
  gap per feature (A/D ratio, VIX).
- Verdict: >= 10% of dates relabel -> "run-time inputs change labels materially" (moving the run after inputs are final is a
  scheduling fix but moves the Buy count, AF-20261103-07, so it is the owner's decision); < 10% -> "input finality is not
  what drives the flips".
- Also reported, descriptive only: agreement of the replayed label with the stored label (confounded by the 10-25 pickle swap
  before that date, AF-20261103-12).

## R2 - persistence (AF-20261103-11)
- On the stored 2026 labels and on the R1 final-input labels: number of episodes, episodes of <= 2 sessions, and how many
  dates a "switch only after k consecutive sessions of the new label" filter changes, for k = 2 and 3.
- Descriptive only. Its effect on returns needs a ranker replay per regime weight set and is not claimed here.

## T1 - signal-quality tilt (AF-20261118-03)
- Reconstruction (stated as such; the multiplier is not stored): engine score `screener_stock_score` from
  `unified_recommendations_history` (latest `generated_at` per date), final_score = (score - 50) / 2 where 0 < score < 100;
  multiplier = clamp(max weight of the symbol's `technical_signals.signals_json` types over the 3 sessions to D, 0.7, 1.4),
  weights from the CURRENT `signal_type_weights` (mutable; the row records them as nearly all at the floor). Untilted =
  final_score / multiplier. Check first that the history column matches `stock_scores.score` for the latest date.
- Tests: daily rank IC (h5) of tilted vs untilted, paired daily difference, `calibrated_nw` p; engine Buy / Sell counts at the
  engine thresholds (> 10, < -5) both ways.
- Verdict: paired difference not significant (p >= 0.05) -> "the tilt carries no ranking information" (neutralising it is
  the owner's decision under scoring-authority; it is not an edge claim); significantly positive -> keep; significantly
  negative -> "harmful".

**Amendment 2026-12-03 17:55 IST, before any T1 number was computed:** `unified_recommendations_history.screener_stock_score`
is the ranker's own screener score (`compute_screener_stock_scores`), not `scoring_engine`'s `stock_scores.score` (0 of the latest
run's rows match). The engine score is only kept in the nightly `data/ranker_snapshots/<date>/stock_scores.parquet` (long_term,
the timeframe the ranker reads as `fundamental_scores`), 31 dates from 2026-10-13, and the same snapshot's
`technical_signals.parquet` carries the run-time `signals_json`. T1 uses those instead. With 31 dates (about 6 independent h5
windows) the IC comparison is NOT EVALUABLE under the 60-date rule used below; it is printed as LOW-DATA, and only the
prevalence of each multiplier value and the engine Buy / Sell count change are reported as findings.

## P1 - stock put-call ratio, cost-aware (AF-20261113-27)
- Signal `f_so_pcr` = `so_stock_oi_summary.pcr` dated D (as `reverse_engineering_study` reads it). Universe: the panel above
  restricted to symbols with a PCR on D. Secondary: `technical_signals.pcr_oi` on the same names.
- Standard test as AF-20261203-03: daily rank IC h5 (h1 secondary), `calibrated_nw` p; side = sign of the mean IC; book = tail
  QUINTILE on that side (the universe is ~200 names, a decile is ~20), h5 non-overlapping, 0.30% round trip on names that
  change, net excess over the equal-weight panel universe, plain t on disjoint periods.
- Not evaluable below 60 graded dates or 50 names on the median date. PASS only if calibrated p < 0.05 AND net > 0 AND the
  sign is the same in both halves; a pass is a hypothesis for a forward arm, never an edge. Wire nothing on any result.

## RS1 - two RSI definitions in `technical_signals.rsi` (AF-20261119-15)
- Recompute from `stock_ohlcv` closes: Cutler RSI-14 (simple mean of the last 14 gains / losses, as `_rsi`) and Wilder RSI-14
  (recursive smoothing). Classify each stored row by whichever is within 0.5 points (both / neither reported).
- Report: share of rows by origin per month; Spearman Cutler vs Wilder on the same bars; share of rows where the two sit on
  opposite sides of 70 or 30; daily rank IC h5 of each and the paired difference.
- Descriptive. The model retrain comparison the row also asks for is not run here (it needs the promotion gate).

## Not run, and why
- Results-beat label against matched controls (AF-20261203-03 next step): needs its own pre-registration of the matching;
  not written today.
- AF-20261021-03 warm-up zero writer repair: a write, not a measurement.
