# Unused data sources through the standard test: pre-registration (AF-20261024-04, AF-20261203-03)

Written 2026-12-03 10:55 IST, before any candidate signal was computed. Owner request: run the collected-but-unscored
sources (AF-20261024-04) through the standard test. Read-only; nothing here changes a score, weight or call.

## What the inventory already showed (counts only, no returns)
- `mc_estimates_hits_misses`: `estimates` and `surprise` are 100% NULL. Only a `type` label (positive / negative / inline)
  per symbol-quarter exists, 4,864 rows, 605 symbols. Its meaning is **unverified** (assumed beat / miss / inline).
- `mc_earnings_forecast` keeps only the latest consensus per (symbol, period, metric); `fundamental_observations` has
  archived revisions only since 2026-10-24 (31 dates). A historical surprise or revision cannot be point-in-time, so those
  are **NOT TESTABLE** here; the prospective shadow (`earnings_revision_shadow.py`) is their test.
- `mc_price_forecast`: 8,434 snapshot rows, 968 symbols, snapshots stamped by `fetched_at` since 2026-06-30, median 7
  snapshots per symbol, median 60 symbols fetched per day.
- `trendlyne_stock_metrics_history`: 2,299 symbols, one row per symbol per day since 2026-08-15 (77 dates), `fetched_at`
  in the evening of the data date.
- `screener_appearances` (episodes): 2,284,707 rows; used for new-entry counts only.

## Tests (every signal is tested as a standalone cross-sectional signal; two-sided; side = sign of its mean IC)
Universe and panel as R5-R7: ADT (20-session median close x volume) >= Rs 10 cr, close >= 20, `is_suspect` = 0, sessions
with >= 1,000 priced symbols. Signal at the close of D, entry D+1 open, exit open 5 sessions after entry (h5).
Point-in-time: a value is used only if its `fetched_at` / `appeared_at` is on or before D.

| id | signal | definition |
|---|---|---|
| P1 | `tp_upside` | latest price-target mean fetched within 30 days of D, divided by close(D), minus 1 |
| P2 | `tp_rev` | that mean over the latest mean fetched at least 14 days earlier (and within 60 days), minus 1 |
| T1-T6 | Trendlyne | `piotroski_f`; `relp_sector_qtr_change_pct`; `instihold_pct`; `np_growth_qtr_yoy_pct`; `-peg_ttm` where peg_ttm > 0; `roe_a`; each from the latest row dated <= D |
| S1 | `sc_new5` | number of screener entries (`appeared_at`) for the symbol over the last 5 sessions |
| E1, E2 | beat/miss label | event study: label +1 positive, 0 inline, -1 negative; dated by the FIRST `nse_results_filings.broadcast_ts` of the matching period; entry = open of the first session after the broadcast date; exit = 5 (E1) and 20 (E2) sessions later |

**Not evaluable** (reported with counts and the date it would become evaluable, never as a null): a daily signal with fewer
than 60 graded dates or fewer than 50 names on the median date; E1/E2 with fewer than 1,000 dated labelled events or fewer
than 8 announcement seasons.

## Statistics and verdict
- Daily signals: rank IC per date (`signal_eval.daily_rank_ic`), calibrated Newey-West p (`calibrated_nw`) as the ordering
  evidence; book = tail decile on the better side, h5 non-overlapping, 0.30% round trip charged on names that change
  (`turnover_book`), net excess over the equal-weight universe, plain two-sided t on the disjoint periods.
- Events (E1, E2): per-event excess = event return minus the equal-weight eligible-universe mean over the same window;
  spread = mean(positive) minus mean(negative); date-cluster bootstrap (resample announcement dates, 2,000 draws, seed 0)
  for the 95% interval and p; the long-positive book charges 0.30% per event.
- Family: Holm at 5% over every EVALUABLE test above. A test PASSES only if Holm holds AND net excess > 0 AND the sign is
  the same in both halves of its span. A pass is a hypothesis for a pre-registered forward arm, never an edge.
- Ordering without a book that pays is reported as "ranks, does not pay". A null on a short history is "no evidence at this
  sample size", with the minimum detectable IC at 80% power reported beside it.
- Harness gate before any candidate is read: 30 randomly chosen (symbol, date) forward returns from the panel loader must
  equal an independent SQL computation to 1e-9.
