---
paths:
  - "{src,scripts,migrations}/**/*{rank,Rank,scor,Scor,signal,Signal,conviction,Conviction,confluence,Confluence,outcome,Outcome}*"
---
# Scoring Authority & Signal Model (canonical)

Read before touching any scoring, ranking, or signal table.

**Scoring authority.** There are three score producers; do not invent a fourth. The canonical
cross-source ranking is `unified_recommendations`, produced by `unified_ranker.py` (scheduled via
`QUEUE_UNIFIED_RANKER`). It sits *downstream* of the component producers and is what new
ranking/UI surfaces should read:

| Producer | Writes | Role |
|---|---|---|
| `scoring_engine.py` | `stock_scores` + `stock_factor_breakdown` | screener/news composite (per timeframe) |
| `quantScoringService` / quant engines | `quant_scores` | momentum/quality/value/composite ranks |
| `unified_ranker.py` | **`unified_recommendations`** | **canonical** — merges the above + screener confluence |

The intraday session has its own separate ranking, `intraday_ranker.py` → `intraday_recommendations` (blend of breakout and
the screener score, AF-20261025-01 / AF-20261126-10); it is not an input to `unified_recommendations` and is not a fourth
daily producer. `scoring_engine.py` writes only the `long_term` and `intraday` timeframes (no `swing` rows exist; checked 2026-12-03).

**Served universe (AF-20261220-01).** `unified_recommendations` holds only `nse_stocks.core_universe` names (about 950: median
>= Rs 5 cr/day, not ASM/GSM; `core_universe.py`). `unified_recommendations_history` holds every ranked name: grade, backtest and
fit on the history, never on the served table, or the cross-section changes at 2026-12-21.

**`stock_scores`/`quant_scores` are inputs to `unified_recommendations`, not duplicates of it** —
`unified_ranker.py` reads both as component scores, so they cannot be physically merged into the
table they feed. "Consolidation" here means keeping UI reads from bypassing the canonical table,
not deleting the input tables. Both closed 2026-08: `getTopRatedStocks` (`scoringService.ts`) reads
`unified_recommendations` first for `timeframe === 'long_term'` — falling back to `stock_scores`
only when UR has no rows yet (cold start) — but goes straight to `stock_scores` for `intraday`/
`swing` without checking UR at all (found by the 2026-08-18 canonical-read-audit, AF-20260818-40;
not a live gap, `TopRatedStocks.tsx` already carries a `LegacyScoreBanner` disclosing non-canonical
status regardless of timeframe); `getStrategyStocks` (`quantScoringService.ts`) surfaces UR's `unified_score`/
`classification`/`conviction_level` as read-only context columns on every row, plus an opt-in
`requireUnifiedCoverage` filter, with the same cold-start fallback. Any new engine should still
write a *component* score the ranker ingests — never a parallel "final" score.

**`timeframe_scores` — REMOVED 2026-08-30, no longer a live concern.** Was a pre-existing
violation of the "never write a parallel final score" rule above (found by the 2026-08-14
canonical-read-audit): `scoringService.ts`'s `computeTimeframeScores` computed its own hand-rolled
weighted blend (`momentum_score * 0.4 + technical_composite_score * 0.4 + return_on_equity-derived
* 0.2`) writing to `timeframe_scores`, never fed `unified_ranker.py`, and was never backtested.
The 2026-08-14 audit left removal undecided pending evidence of real usage. That evidence arrived
2026-08-30: `timeframe_scores` had **zero rows ever written**, and `backtesting_runs` (what the
same cluster's `triggerBacktest` would write to) had zero rows with the `bt:` prefix that code
path uses — confirming the entire `computeTimeframeScores`/`getTimeframeRanking`/`triggerBacktest`/
`backtestRunner.ts` cluster had never fired in production. Removed outright: the three router
procedures, `computeTimeframeScores()` itself, `backtestRunner.ts` and its test,
`ScreenerRankingPanel.tsx`, and the dead sub-block inside `ScreenerIntelligencePage.tsx` (the page
itself stays — it also drives screener detail/category-stats/leaderboard, all unrelated and live).
The empty `timeframe_scores` table was later dropped by migration
`20261004100000_drop-unused-order-book-and-timeframe-tables.sql` (AF-20261003-06); it is absent from live Postgres. Full detail: `docs/session-log.md`'s 2026-08-30
"Phase 2" entry.

`quant_scores` previously had three writers with a real ordering bug: `institutional_quant_engine.py`
ran inside `ml-daily-ops` (7:30 PM IST) and did a full `DELETE`+re-`INSERT`, but `quantScoringService.ts`'s
own upsert ran 3.5h later (11 PM IST) writing the identical columns — the earlier engine's writes were
always clobbered same-night. Retired as an automatic writer (still reachable on-demand via `mcpServer.ts`'s
`run_analytical_engine`, now upsert-safe). `multi_factor_scorer.py` (writes `quant_scores.mf_*`) claimed to
depend on `quantScoringService` having already run but ran *before* it — moved to run inside the
`quant-scoring` job, after `runQuantScoring()`.

**Signal model.** `signals` was dropped 2026-06-20 ("Cluster A", fully executed — the original
planning doc was removed in the 2026-08-28 stale-docs sweep, this section is the authoritative
record now); `technical_analysis_signals`
was folded into `unified_signals` (`signal_source='technical'`) 2026-08 ("Cluster B-lite", continuing
Cluster A's own deferred scope) — its writer (`technical_analysis_engine.py`, now also scheduled nightly
inside `ml-daily-ops` for the first time — it had never run on any automatic schedule before) and all 3
non-UI readers (`mcpServer.ts`, `strategySignalsService.ts`'s `qualityOversoldScanner`, chatbot
`price_tool.py`) repointed first. **Four signal tables remain**: `unified_signals`, `technical_signals`,
`signal_outcomes`, `unified_signal_outcomes`.

**`signal_outcomes` gained a `signal_source` column (2026-08), closing a real, active collision, not
just a labeling-definition footnote.** The earlier framing ("mixed label definitions across horizons")
undersold the actual mechanism: `signal_outcomes` had no way to tell which upstream signal a row
graded, so **three independent writers** — `outcome_resolver.py` (h1/5/15, grades `technical_signals`),
`confluence_outcome_tracker.py` (h1/3/7/14/30, grades the *unrelated* `confluence_signals` table), and
a previously-undiscovered third writer, `signalOutcomesService.ts` (its own separately-scheduled
`signal-outcomes-daily` cron, 9 AM IST weekdays, also grading `technical_signals` with yet another
methodology) — all guarded their dedup checks against "does *any* row exist for this
`(symbol, signal_date, horizon_days)`", regardless of which writer or source produced it. Whichever
wrote first silently won that key forever; the horizon split observed in the data (h1/5/15 vs.
h3/7/14/30) was a byproduct of that collision-avoidance, not evidence of a designed labeling scheme.
Consumers that `JOIN` back to `technical_signals` on `(symbol, date)` could pair a confluence-sourced
outcome with an unrelated technical signal's features. Fixed by widening the key to
`(symbol, signal_date, horizon_days, signal_source)` (mirroring `unified_signal_outcomes`, which
already had exactly this column for exactly this reason) and stamping all three writers —
`signalOutcomesService.ts`'s PENDING-seed counterpart in `technicalSignalsService.ts` also needed the
same stamp, or a seeded row at the column default would never be matched by any resolver's `ON
CONFLICT` target and would orphan permanently. ~20 consumer files across the ML stack
(`ml_ensemble.py`'s core training query foremost among them) now explicitly filter to the correct
`signal_source` instead of relying on which horizon happened to be collision-free. Backfilled
267,976 existing rows by inferring source from `label_definition` (sound, not a guess — the
one-writer-per-horizon-bucket mechanism made the inference exact). Live-verified: real symbols
(e.g. `ADANIPORTS`/`2026-08-02`/h1) now carry both a technical- and confluence-sourced row
simultaneously, which was structurally impossible before this fix.

**Full Cluster B remains explicitly out of scope, not just deferred without reason:** renaming
`technical_signals`→`technical_features` touches 141 files (not ~35/~69 as earlier estimated —
confirmed via exhaustive grep), purely cosmetic with zero functional benefit, not worth the mechanical
risk on a live system. Merging `signal_outcomes` into `unified_signal_outcomes` was investigated and
rejected on its merits, not deferred: `unified_signal_outcomes` is FK'd to a specific `unified_signals`
row (grades *that instance*); `signal_outcomes` grades `technical_signals`/`confluence_signals` events
that mostly have no corresponding `unified_signals` row at all (grades *the market's behavior after a
date*, decoupled from any specific signal record). These answer genuinely different questions — forcing
a merge would require either dropping the FK (defeats its purpose) or writing a `unified_signals` row
for every graded event (a much larger behavioral change). Do not re-attempt this merge without
re-deriving why it doesn't work. Do not add new signal tables.

## Two contracts a new consumer will get wrong (verified live 2026-10-21; AF-20261021-01, AF-20261021-02)

**`unified_recommendations.conviction_level` is direction-agnostic.** It grades how far the score sits from neutral, not which way, so
the same label sits on opposite trades: `S_ELITE` is both "Strong Buy" (2,481 rows, mean `unified_score` 85.9) and "Strong Sell"
(9,778 rows, mean 13.8). A consumer that sorts, badges or filters on `conviction_level` alone (a "top conviction" list, a
size-by-conviction rule) will present sells as the highest-conviction buys. Always read it together with `classification`
(or the sign of `unified_score - 50`). The label is also not a monotone quality ladder: see AF-20261007-05.

**`unified_signals.signal_type` carries two vocabularies, split by writer.** `signal_source='technical'` writes `Bullish` / `Bearish` /
`Neutral` (128,318 rows live; plus two stray `BREAKOUT` / `EMA_BULL_STACK` rows), while the other writers use their own values. Complete
live set (2026-10-21), `(signal_source, signal_type)`: `AI` BUY / HOLD / SELL; `screener` BUY / SELL; `technical_scan` BUY; `platform` BUY (2 rows);
`SCREENER_SURFACING` SCREENER_ENTRY / SECTOR_SCREENER_CONFLUENCE (neither is a direction); `technical` Bullish / Bearish / Neutral plus one
stray each of BREAKOUT and EMA_BULL_STACK. A reader widening a predicate must decide for each of these. Any filter on one vocabulary silently excludes the other writer's rows and returns a plausible,
non-empty result. The correct shape is `signal_type IN ('BUY','Bullish')` (see `unified_ranker.py` ~L2621, `ranker_input_snapshot.py`
~L164, `chatbot/tools/sql_tool.py` ~L131). `routers/misc.router.ts` ~L453 filters `signal_type = 'BUY'` only, so the entry/target/stop
levels it attaches can never come from a technical signal. Do not "fix" it by normalising the stored values: four readers already
depend on the split; widen the reader's predicate and measure what the newly visible rows are worth first (AF-20261021-02).

## The learning loop: grade, attribute, challenge — never auto-reweight (AF-20261119-06)

Nothing in this loop edits `REGIME_WEIGHTS` or any published score. It runs inside `ml-daily-ops`:

1. **Grade every published call** — `forward_test_report.py` (open entry, 25 bps a side, excess vs the
   same session's liquid ranked universe, independent windows = dates / horizon).
2. **Attribute every miss to one cause** — `call_attribution.py --persist` writes `call_attribution`
   (UNFILLABLE, EVENT, STOP_TOO_TIGHT, COST, TOO_SLOW, SECTOR_DRAG, WRONG_PICK, checked in that order)
   and `app_settings.call_attribution_summary` (cause shares, regime / liquidity / sector buckets, the
   MAE winners survived vs the published stop). Each cause points at a different lever; a rule built on
   one (stop placement, abstention) is a challenger arm, not a hand edit.
3. **Shadow arms** — `accuracy_scorecard.py` rebuilds `published`, `reblend*`, `random_control` and
   `reblend_learned` (`accuracy_shadow_arms.py`: weights learned only from windows already closed
   before the session it scores, so it cannot see its own outcome).
4. **Gate** — `ranker_challenger_gate.py` (protocol frozen in `app_settings.ranker_challenger_protocol`;
   paired-by-date IC difference vs published, Bonferroni over arms, no secondary horizon significantly
   worse, top-decile net excess not below published, LOW-DATA under `MIN_DATES_RELIABLE`, INVALID if
   `random_control` passes). It **proposes**; promotion is an owner decision logged in
   `docs/audit-findings.md`, then watched by the `forward-test-live-decay` check.
5. **Report** — `learningReview.ts` sends the Friday Telegram digest of both snapshots.

`call_attribution` and `recommendation_log` are labels and plans, not features: binding them into a
model input leaks the outcome (the ontology cards mark `outcome`, `actual_return_pct`, `trailing_stop`
and the whole `call_attribution` table forbidden as ML inputs).

