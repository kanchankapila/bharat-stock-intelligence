---
paths:
  - "{src,scripts,migrations}/**/*{rank,Rank,scor,Scor,signal,Signal,conviction,Conviction,confluence,Confluence,outcome,Outcome}*"
---
# Scoring Authority & Signal Model (canonical)

Read before touching any scoring, ranking or signal table. How each rule came about is in `docs/session-log.md` and in this file's git
history (`git show d77ac607:.claude/rules/scoring-authority.md`).

## One ranking

| Producer | Writes | Role |
|---|---|---|
| `scoring_engine.py` | `stock_scores`, `stock_factor_breakdown` | component: screener and news composite, `long_term` and `intraday` timeframes only |
| `quantScoringService.ts`, then `multi_factor_scorer.py` in the same job | `quant_scores` | component: momentum, quality, value and composite ranks |
| `unified_ranker.py` | **`unified_recommendations`** | **the canonical ranking**; merges the above with confluence, technical and ML |

- Do not add a fourth producer. A new engine writes a component that the ranker reads, never a parallel "final" score.
- "Consolidation" means keeping UI reads from bypassing the canonical table, not deleting the input tables. The ranker reads them, so
  they cannot be merged into it.
- `intraday_ranker.py` writes `intraday_recommendations`, a separate ranking for the running session. It is not an input to the canonical one.
- The Shortlist (`shortlist.py`) selects from the canonical ranking and adds no score. Its rules are frozen until the halfway check (AF-20261231-03).
- `getTopRatedStocks` reads `unified_recommendations` for `long_term` and `stock_scores` for other timeframes; the page discloses it.
- `quant_scores` has one row per symbol and no `date`. Its history is `quant_scores_history`.

**Served universe (AF-20261220-01).** `unified_recommendations` holds only `nse_stocks.core_universe` names, about 950: median traded value of
Rs 5 cr a day or more, not on ASM or GSM, plus names someone holds (`core_universe.py`). `unified_recommendations_history` holds every ranked name.
Grade, backtest and fit on the history. On the served table the cross-section changes at 2026-12-21.

## What the published score is made of

Read `REGIME_WEIGHTS` in `unified_ranker.py` for the current weights. As of 2026-12-21:

- `ml`, `confluence` and `technical` have weight in every regime. `screener`, `cs`, `dl`, `breakout` and `smart_money` are 0.0; their columns are telemetry.
- `ml` is dropped at run time because its scores barely differ between stocks (`ZERO_DISPERSION_MIN_SD_BY_ENGINE`). So the score is **confluence plus
  technical**, and `engine_coverage_count` is at most 2. Do not describe it as an ML ranking.
- The regime label moves the number of Buys a lot by itself. Do not read a jump in Buys as a market view.
- `position_size_pct` does not come from the score. It is the larger of an ML bet and a breakout bet, divided by volatility, and it is not validated. The API returns
  it as null. Do not read a size as conviction.
- Session clocks: `computed_at` is the session the ranking is for, `generated_at` is when it was made, `valid_until` covers 1, 5 or 15 sessions.

A weight may change only through the learning loop below. No component has a demonstrated edge, so moving weight between them is not a fix.

## Contracts a new consumer gets wrong

**`conviction_level` is direction-agnostic.** It measures distance from neutral, so `S_ELITE` sits on both Strong Buy and Strong Sell. Sorting or
filtering on it alone shows sells as the best buys. Always read it with `classification`. It is not a quality ladder either (AF-20261007-05).

**`unified_signals.signal_type` has two vocabularies, split by writer** (AF-20261021-02):

| `signal_source` | `signal_type` |
|---|---|
| `technical` | Bullish / Bearish / Neutral, plus stray BREAKOUT and EMA_BULL_STACK |
| `AI` | BUY / HOLD / SELL |
| `screener` | BUY / SELL |
| `technical_scan`, `platform` | BUY |
| `SCREENER_SURFACING` | SCREENER_ENTRY / SECTOR_SCREENER_CONFLUENCE (neither is a direction) |

Filter with `signal_type IN ('BUY','Bullish')`. A one-vocabulary filter silently drops the other writer's rows and still returns something plausible; the
entry-level query in `misc.router.ts` does this. Do not normalise the stored values: readers depend on the split.

**`signal_outcomes` has three writers.** Its key is `(symbol, signal_date, horizon_days, signal_source)`. Always filter `signal_source` before joining back to a signal, and
`label_definition` before comparing win rates. A writer that omits `signal_source` creates rows no resolver will ever match.

## Four signal tables, and that is the ceiling

`unified_signals`, `technical_signals`, `signal_outcomes`, `unified_signal_outcomes`. Two merges were examined and rejected:

- `signal_outcomes` into `unified_signal_outcomes`: the second grades one specific signal row through a foreign key; the first grades what the market did after a date, usually with
  no such row.
- Renaming `technical_signals` to `technical_features`: 141 files for no functional gain.

## The learning loop: grade, attribute, challenge, never auto-reweight (AF-20261119-06)

It runs inside `ml-daily-ops` and never edits a weight or a published score.

1. **Grade** every published call: `forward_test_report.py` (next open, 25 bps a side, against the same session's liquid universe).
   `plan_ledger.py` stands beside it: the same Buys closed at the first of stop, target or deadline, against random names with equally wide levels.
2. **Attribute** every miss to one cause: `call_attribution.py`, checked in the order UNFILLABLE, EVENT, STOP_TOO_TIGHT, COST, TOO_SLOW, SECTOR_DRAG, WRONG_PICK.
   Horizons 5, 21 and 63 sessions, and 0 for the intraday ranking before its gate. Quote a hit rate beside `random_hit_rate`; `separators` are leads, not rules.
3. **Shadow arms**: `accuracy_scorecard.py` rebuilds the published blend, re-blends and a random control. The learned arm uses only windows closed before the session it scores.
4. **Gate**: `ranker_challenger_gate.py`, protocol frozen in `app_settings.ranker_challenger_protocol`. It proposes. Promotion is an owner decision recorded in
   `docs/audit-findings.md`, then watched by the `forward-test-live-decay` check.
5. **Report**: `learningReview.ts` sends the Friday digest.

`call_attribution`, `recommendation_log` and every `*_outcomes` table are labels. Using them as model inputs leaks the outcome.
