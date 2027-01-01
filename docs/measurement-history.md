# Measurement Investigation History

> **Historical evidence, not current verdicts:** Entries preserve their original dates and may be superseded or retracted. Before quoting a result, read `.claude/rules/measurement.md` for later corrections, including the overlapping-window correction and its scope, then re-derive the result from the relevant current data and method. Do not treat a historical significance label as current evidence.

Full narrative and derivation detail behind the rules and verdicts in
`.claude/rules/measurement.md`. That file is what to read before doing a measurement task;
this one is what to read when you need to know *how* a verdict was reached — the same
split `docs/session-log.md` already gets relative to `CLAUDE.md`. Split out 2026-08-12
purely for length (measurement.md had grown to 32KB, mixing rules with investigation
narrative); no content was changed or dropped in the split.

## Renamed companies counted once: no accuracy figure moved (AF-20261222-10, 2026-12-23)

`stock_ohlcv` holds a renamed company's earlier bars under both tickers. The fix removes 23,251 of 2,869,884 bars (0.8%). Protocol fixed
before any result: a change counts if AUC moves by more than 0.005 and outside three random-removal controls, or a factor's net excess
moves by 0.10 points a period, or its t crosses 2. Nothing met it.

- Breakout classifier: out-of-fold AUC 0.6026 before and after; held out 0.6520 to 0.6522 (controls 0.6516, 0.6521, 0.6526); held out
  averaged per date 0.6207 both times, over 86 dates. This ranks breakouts, it does not show that trading them pays after costs.
- Factors, net of 0.50% a round trip, 21 sessions, top 50: momentum 12-1 +0.887% to +0.869% (t 1.73 to 1.69, 57 periods) at Rs 5 cr and
  +1.268% to +1.310% (t 2.51 to 2.63) at Rs 1 cr; book to price +0.507% to +0.479% (t 1.25 to 1.18, 69 periods) and +0.674% to +0.608%
  (t 1.67 to 1.54).
- The benchmark lost 19 (Rs 5 cr) and 21 (Rs 1 cr) false -100% delistings, which raised it by 0.02 to 0.03 points a period.

## High-flyer daily learning: two tails and a promotion gate (2026-10-16)

The prior learner estimated `P(precursor | flyer) / P(precursor | universe)` and used it as
a bullish weight. That identifies movement features, not direction. The replacement records
the mirrored diver tail and estimates flyer-minus-diver prevalence within each date, because
stocks on one date are correlated and pooling them lets market regimes create Simpson's-paradox
"edge." Only features repeated over at least 20 dates and clearing the fixed-family threshold
can score the shadow list. Candidate eligibility is active equities with prior-20-session ADT
of at least Rs10cr; the signal day's volume is excluded.

The corrected list was replayed walk-forward for the dates with enough prior learning history:
1,230 candidate observations over 41 dates, entered next session open and exited at its close.
Gross return was -0.2375%/day (t=-1.23); excess to NIFTY50 was -0.1377%/day (t=-0.80).
After the registered 0.30% round-trip cost, excess was -0.4377%/day (t=-2.55). Verdict:
**NO EDGE; shadow-only and withheld from the frontend.** The daily job now refreshes this
cost-aware verdict and cannot expose candidates until at least 40 dates, positive net excess,
and t>=2.0.

## `factor_backtest.py`'s exit-pricing bug (2026-08-11, fixed 2026-08-12) — full diagnosis

> ## ⚠ `factor_backtest.py` had a bug that invalidated the factor table
>
> Exits were priced from the **eligible-only** slice, but `eligible` is `adt20 >= Rs 1cr AND
> next_open exists` — a *liquidity screen, not a survival test*. Any name whose 20-day turnover
> dipped under the floor for one session looked unexitable and took `MISSING_EXIT_PCT = -100%`,
> a total write-off, in **both** the portfolio and the benchmark. **0.618% of the eligible
> universe drops out per session**, so the benchmark carried a −0.618%/day phantom drag: the
> harness reported the universe at **−4.66%/month (−99.9% over 5.5 years) for a market that
> roughly tripled**. Arithmetic reconstruction: true universe +0.1072%/day − 0.618% = −0.511%/day
> vs the −0.5177%/day reported.
>
> It did **not** cancel out of the excess figures, because the drag scales with how much a
> factor tilts toward names that lose liquidity. Fixed (`index_exit_prices()`); universe now
> read **+1.29%/month**. Re-measured, 26 factors, monthly rebalance, top-50, 25bps:
>
> | factor | was (buggy) | now | verdict |
> |---|---|---|---|
> | `value_book_to_price` | +0.93%/mo, **t=2.67** | +0.78%/mo, **t=1.99** | **no longer significant** |
> | `momentum_12_1` | +0.86%/mo, **t=2.08** | +0.53%/mo, **t=1.10** | **no longer significant** |
> | `insider_net` | −0.00%, t=−0.01 (clean null) | +0.48%/mo, **t=+2.05** | only positive one, and it fails multiple testing |
>
> **Exactly 1 of 26 factors is positive and significant, and t=2.05 does not clear the ~t=3.0
> a 26-factor Bonferroni needs.** The correct current statement is: *no factor in this harness
> has a credible positive edge.* The negative results are broadly unchanged and remain the
> reliable part (high_vol t=−6.09, reversal_21d −3.77, screener_oversold −3.50, oversold/
> near-52w-low/below-lower-BB all significantly negative).
>
> Residual caveat on the fix itself: exiting a name that fell under the liquidity floor is now
> modelled at the normal 25bps, which understates real slippage for those names — better than a
> −100% write-off, still not exact.

### The `--rebalance 1` benchmark bug — same class, found and fixed the same week

Measured 2026-08-12. The `universe_annualised_pct` a run reports should be almost invariant to
`--rebalance`: it is the same equal-weighted universe over the same window. It was not.

| factor | universe @ `--rebalance 1` | universe @ `--rebalance 5` |
|---|---|---|
| `delivery_pct` | **−16.77%/yr** | +21.26%/yr |
| `low_vol` | **−16.74%/yr** | +21.75%/yr |
| `momentum_12_1` | **−28.01%/yr** | +13.35%/yr |

The 1d figures were **factor-independent** (−16.77 vs −16.74 for two unrelated factors, as a
universe number should be) — so this was the benchmark computation, not the factors. Same class
as the exit-pricing bug above: a small per-session phantom drag, diluted at 21d, surviving at 5d,
dominating and flipping the sign at 1d. The `benchmark_sane` guard (`-40.0 <= uni_annual <= 80.0`)
didn't catch it — −16.7%/−28.0% sit comfortably inside that band, sized against the old −99.9%
failure and far too wide for this one.

**RESOLVED 2026-08-12. Daily rebalance is usable again.** Root cause was in `run_backtest`'s exit
accounting, not the `benchmark_sane` band: `uni = (...).fillna(missing_exit_pct)` wrote off at
**−100%** any eligible name lacking an exit bar on that exact date, conflating "no bar on this one
date" with "delisted". `index_exit_prices()`'s docstring already declared the intended semantics
("reserved for a name with no price *anywhere* in the panel"); the code could not tell the two
apart.

**Measured over 1,943,089 eligible name-periods: 0.1763%/session were alive-but-unpriced
(written off at −100%) against 0.0094%/session genuinely delisted — ~95% false positives.**
0.176pp/day reconstructs the ~38pp/yr gap almost exactly. Diluted at 21d (12 hits/yr), dominant
at 1d (252 hits/yr), which is why the broken figure was factor-independent.

Fixed with `index_last_alive()`, keyed on **`next_open`, not `close`** — a delisted name's final
bar still has a close, so a close-based survival map suppresses the write-off on exactly the
names that genuinely delisted (caught by the regression test, not by inspection). Alive-but-
unpriced names are now dropped from the period in **both** legs, with the strategy leg
renormalised so the dropped weight isn't silently parked in cash at 0%. Genuine delistings still
take `MISSING_EXIT_PCT`.

**Universe is now near-invariant to rebalance**: `--rebalance 1` **+26.13%/yr**, `5` **+23.30%/yr**,
`21` **+20.31%/yr**. The residual monotone decline is real equal-weight rebalancing premium, not
a bug.

**No prior conclusion changed.** `value_book_to_price` at 21d moved +0.778→+0.792%/mo
(t 1.99→2.04). `delivery_pct` stays negative and insignificant — 21d/25bps **−0.464%/period
t=−1.05** (was −1.04/−1.48), 5d/15bps **−0.112%/period t=−1.11** (was −0.15/−1.48) — so the
decision to keep it out of `unified_ranker` stands. **One sub-claim did change**: at 5d, gross
**+0.500** now *beats* the universe **+0.402**, so at that horizon it genuinely IS a cost story;
the "not a cost story" note held only at 21d (gross +1.505 vs universe +1.592).

Regression test: `__tests__/test_factor_backtest_missing_exit.py`, negative-controlled (reverting
the guard fails 3 of 9).

## Screeners are DESCRIPTIVE, not predictive — and the intraday version does not cover costs

- **The gainer/loser-type screeners describe a move that already happened on the day they name.** Measured 2026-08-11, per-date excess vs the same-day universe: **same day (prev-close to close) +0.500pp, t=+12.70**, and for `technical_momentum` screeners **+0.990pp, t=+9.24**. The next session is nothing: **+0.003pp, t=+0.13** overall and **-0.106pp, t=-2.03** for momentum screeners. A screener names the stock *because* it moved, so the same-day figure is the cause of the listing, not a return anyone could have captured.
- **This is why the forward test above is the right one and its answer stands.** "Does yesterday's gainer keep going" is the only tradeable question a daily screener snapshot can answer, and the answer is no.
- **CORRECTION (same day): the intraday version IS testable, via a different table.** `live_screener_appearances` + `live_screener_runs` carry **5.85M rows across 601 runs / 32 days**, captured every 15 min during the session by `QUEUE_LIVE_SCREENER_COLLECT` (`*/15 3-10 * * 1-5` UTC), and every row joins to a run timestamp. 42 live filters include exactly the setups in question (`todayGapUP`, `todayGapDown`, `lowerHighLowerLow`, `orb5minHigh`, `todayStockOpenLow`...). Measured: enter at the OPEN of the first 15-min bar **strictly after** the capture, exit at that day's close, excess vs the equal-weighted liquid universe over the same window. **Result: nothing tradeable.** Cell-weighted (per date+capture-time, then averaged) 15 filters clear Bonferroni, all positive, best `todayBelow20SMA` +0.069pp (t=+7.68) and `roce70To100` +0.132pp (t=+5.60) — but **row-weighted the same data gives −0.019pp with only 11 of 42 positive**, i.e. the sign flips with weighting, and every magnitude (2–13 bps) is below the ~15bps intraday round-trip this repo has already measured (`best net at 15bps = −0.004%`). A result that is not robust to weighting and does not cover costs is not an edge. **The mean-reversion direction is consistent though**: the `todayBelow*SMA` family is the top of the table and `todayGapDown`/`yesterdayGapDown` both clear, while `todayGapUP` and `yesterdayGapUP` do not — same sign as the daily Gap-Down-beats-Gap-Up result.
- **The DAILY-snapshot version still cannot be tested,** and that is a different table: The genuinely open version - enter at the moment of flagging, exit at that day's close - CANNOT be tested with current data.** `screener_appearances.appeared_date` is `TIMESTAMPTZ` but every row is written at `00:00:00`: exactly one distinct time across 720,824 rows. The capture time is never recorded. `intraday_ohlcv` is ready for it (15-minute bars, 2,353 symbols, **215 days**), so the price side is not the blocker.
- **Fixing it needs a new column, not a change to the existing one**: `appeared_date` is part of the primary key `(screener_id, symbol, appeared_date)`, so putting a real time in it would stop a repeat appearance from deduping. Add `appeared_at TIMESTAMPTZ` alongside, written by the three sync files (`etnowScreenerSync.ts`, `moneycontrolScreener.ts`, `etMarketstatsSync.ts`). Until that exists, treat any "intraday screener edge" claim as unmeasured rather than disproven.

## No individual screener gives clear direction (measured 2026-08-11, do not re-run without a reason)

- **552 screeners cleared the sample bar (≥10 dates, ≥5 liquid members/date) at 1d; 51 were nominally significant at p<0.05 against 28 expected by chance, and ZERO survived Benjamini-Hochberg FDR or Bonferroni.** At 5d two survived nominally — `moneycontrol/371 "Downward Momentum"` and `moneycontrol/178 "Ben Graham Undervalued"` — but 5d returns on consecutive dates overlap 80%, and once Newey-West corrected their t-stats fall to −3.70 and −3.35 against the ~4.2 Bonferroni needs. **Neither is established.** If you test screeners again, the overlap correction is not optional: the uncorrected t-stat is inflated by roughly √5.
- **The population has clear direction, and it is negative.** Mean per-screener 1d excess **−0.0596pp (t=−6.46, n=552)**; 3 of the 4 sources are individually significant (et_marketstats −0.19/t=−4.73, trendlyne −0.048/t=−4.51, etnow −0.076/t=−2.51; moneycontrol insignificant). Appearing on a screener is, on average, a mildly *bad* sign.
- **The sentiment labels are significantly INVERTED.** Bullish-labelled screeners return **−0.1204pp (t=−6.62)**; bearish-labelled are indistinguishable from zero (−0.0138, t=−0.96). **bullish minus bearish = −0.1066pp, t=−4.61, p<0.001** — a working label system needs that difference significantly *positive*. Mechanism, not mystery: `screener_master.classified_by` is `'keyword'` for **all 1,669** rows, so sentiment is pattern-matched off the screener's *name* and has never been validated against an outcome.
  > **2026-08-13 follow-up: one real mechanism found and fixed, this exact t-stat NOT re-measured.**
  > `NLPScreenerInference.domain_override()` (`nlp_engine.py`) already has a MEASURED override for
  > oversold/near-52w-low/below-lower-BB (settled by the 5y backtest above `screener_oversold` etc.),
  > but checked `_VAL_RICH`/`_VAL_CHEAP` (reasoned-only) BEFORE it. Trendlyne/ETnow screener "names"
  > are sometimes full marketing paragraphs, e.g. `screener_catalog`'s `"Close Within 52 Week Low
  > Zone..."` row carries ~500 chars of ad copy ending "...hidden potential that lies within these
  > undervalued gems, waiting to be unearthed" — the stray word "undervalued" tripped `_VAL_CHEAP`
  > and shipped this row `bullish` live, opposite of its own measured, strongly-bearish 52w-low
  > family (t=−3.79). Fixed by re-ordering `domain_override` so the measured family runs before the
  > reasoned-only valuation checks (`nlp_engine.py`, regression test
  > `test_measured_family_beats_incidental_valuation_words_in_marketing_copy`, negative-controlled).
  > Re-running `reclassify_screener_sentiment.py --apply` against live Postgres corrected **94** of
  > 2,539 `screener_catalog` rows and 92 of 1,672 `screener_master` rows (35 neutral→bearish, 32
  > bearish→neutral, 12–13 neutral→bullish, 10–11 bullish→bearish, 3 bullish→neutral) — both tables
  > are now internally consistent (0 pending changes on re-dry-run). **This is a plumbing fix, not a
  > re-measurement**: the −0.1066pp/t=−4.61 bullish-minus-bearish number above was computed by a
  > one-off audit script against the labels as they stood 2026-08-11, not by `factor_backtest.py`,
  > so there is no cheap re-run — reproducing it needs the same point-in-time
  > `screener_appearances`-vs-forward-return join, now against corrected labels. Until that is
  > redone, treat the −4.61 t-stat as **stale, not disproven**: it is likely somewhat less negative
  > post-fix (94 rows moved, many from a wrong label toward the label the MEASURED family already
  > says is correct), but by how much is unmeasured. Do not cite −4.61 as the current number.
- **Two categories survive Bonferroni across the 10 tested, both negative**: `technical` (−0.042/t=−3.38 at 1d) and `technical_momentum` (−0.136/t=−3.21 at 1d, **−0.673/t=−3.29 at 5d** — the most negative category found). This is the same short-horizon-momentum-is-negative result the factor panel and the Gap-Up/breakout setups both give. Nothing with a positive sign reached significance.
- **`screener_master.tier` is degenerate and cannot prioritise anything**: 1,527 of 1,669 rows are `D`, 112 `Unranked`, 29 `C`, **1 `B`, and no `A` at all**. Every screener that met the sample bar was tier D.

## Judge a datasource by dates PER SYMBOL, and by its DENSE span (2026-08-12)

- **`count(DISTINCT date)` over a whole table is close to useless, and `min(date)` is worse.** Both
  misled this repo on the same dataset in one session. `marketsmojo_shareholding_history` reports 44
  distinct `period_date`s spanning 2018–2026 — it is **exactly 5 per symbol** (min = median = max = 5;
  9,120 rows = 1,824 × 5), the 44 being the union across symbols whose fiscal periods don't align.
  Four QoQ changes per name is not testable. Then `marketsmojo_technical_history` reports
  2021-07-26 → 2026-08-11, apparently 5 years — **2021 is ONE row for ONE symbol**; dense coverage
  starts 2023-08 (100/249/249/151 dates for 2023/24/25/26), so the real panel is ~3 years, which is
  what the backtest reported back as 2.83–2.94.
- **Always run both before calling a table testable**:
  `SELECT min(n), median(n), max(n) FROM (SELECT symbol, count(DISTINCT date) n FROM t GROUP BY 1)`
  **and** `SELECT extract(year FROM date), count(DISTINCT date) FROM t GROUP BY 1 ORDER BY 1`.
- Measured per-symbol depth of the 5 MarketsMojo tables: `technical` **742** (the only deep one),
  `index` 2,474/index, `financials` 35 quarters, `fintrend` 20, `shareholding` 5.
- **A one-shot vendor backfill is not an observed history.** All five arrived in a single
  2026-08-11 call (`count(DISTINCT fetched_at) = 1`), so a 2023 score is today's recomputation of
  2023. Two `fintrend` rows are dated 2026-08-14 and shareholding's max period is 2026-08-31 —
  in the future, which is proof the series is generated rather than recorded. Consequence for
  grading: a **positive** result on such data is provisional, a **negative** one is trustworthy,
  since restatement bias would if anything flatter the factor.

## What data is actually testable (audited 2026-08-11)

- **Of 60 symbol+date tables, only 9 have enough history to test anything; 35 cannot be tested at all.** The calendar constraint this file already recorded for fundamentals/analyst/ownership is far wider than four categories — 35 tables start at ~2026-06-30 and have under 40 distinct dates. No amount of modelling fixes that; only elapsed time or a backfill does. Do not spend a day "testing" any of them.
- **The deep data, ranked**: `trendlyne_pb_history` and `trendlyne_pe_history` (**3,028 dates, 12.6 years, ~4.1M rows each, ~2,420 symbols**) are by far the deepest factor data on the platform and they underpin the one provisional positive factor, `value_book_to_price`. Then `insider_trades` (1,635 dates / 11y, already measured null), `stock_ohlcv` (1,394 / 5.6y), `nse_universe_history` (1,387 / 5.6y), `macro_asset_prices` (1,242 / 4.7y, 81 assets, **never factor-tested — not a cross-sectional table, see the 2026-08-11 note below**), `feature_store` (399 dates / 19 months, 2,424 symbols, a ready-made technical panel — **factor-tested 2026-08-12, 23 columns via `factor_backtest.py`'s `_add_feature_store`, 14 significantly negative, 0 positive; see `measurement.md`'s already-tested table**), `stock_delivery_data` (286 dates / 14 months), `news_symbol_link` (188 dates but sparse over 15y).

> **2026-08-12 follow-up: the "still not wired into anything" caveat below resolved to "and it should not be."**
> The turnover-aware run this paragraph asks for was done. Long-only top-50, survivorship-free:
> **21d/25bps net excess −1.04%/period (t=−1.48), 5d/15bps −0.15%/period (t=−1.48)**, 2/6 and 1/6
> years positive. Not a cost story — **gross/period 0.77% is already below the universe's 1.43%**.
> A quintile *spread* and a long-only *top slice* are different constructions: high delivery picks
> the calm names (as the both-tails result below says outright), and a low-vol tilt lags a universe
> compounding at 18–21%. **Anything consuming `delivery_pct` long-only — including the 9th ranker
> engine drafted 2026-08-12 — is unsupported by this data.** The two-tail directional result below
> still stands; it just is not harvestable this way.

- **`stock_delivery_data` is the one that settled an open question.** The 2026-08-11 reverse audit flagged `delivery_pct` as a lead on 25 dates of `technical_signals`; this table carries **275 usable dates**. Result: direction AUC 0.541 at 1d (t=+8.85) and 0.546 at 5d (t=+10.99), top-minus-bottom quintile **+0.1917pp/day (t=+7.82)** and **+0.4812pp/5d (t=+9.94)**. It passes the both-tails test in the strongest possible form: AUC vs the winning tail 0.444 and vs the losing tail 0.403 are **both below 0.5** (high-delivery names avoid both tails — they are the calm ones) while the gainer-vs-loser AUC is above 0.5. That combination is a genuine directional signal, not a volatility proxy. The 1d figure uses non-overlapping windows so it needs no HAC correction. **Still not wired into anything**: +0.19pp/day gross against ~15bps round-trip costs makes a daily rebalance marginal, and the 5d construction has a fifth of the turnover — run it through `factor_backtest.py` (turnover-aware, survivorship-free) before acting. Caveat: 88% of the table was backfilled, so `updated_at` cannot prove point-in-time availability for historical rows; the live path writes trade-date D after the 15:30 IST close, which is tradeable at D+1's open.
- **Two data defects found while auditing**: `stock_delivery_data.trades` is a byte-for-byte duplicate of `delivery_qty` in **100% of 664,006 rows** (the trade-count column is fed delivery quantity), and `mc_earnings_forecast`'s date column holds non-ISO values like `'Mar 2024'` so it will not cast to a date at all.

## The FnO / positioning family is NOT testable — checked 2026-08-12, do not re-scope it

- **Long buildup / short buildup / short covering cannot be reconstructed at all.** That family is
  defined by (price change × *futures* OI change), and **no fetcher on this platform captures
  per-stock futures OI**. `so_stock_oi_summary.fut_oi` / `fut_oi_chg` / `fut_price` are **100% NULL
  across all 4,650 rows** — already root-caused and deliberately left NULL in
  `so_option_chain_fetcher.py` (see its comment block): Trendlyne's `body["futureData"]` is genuinely
  `{}` for real stocks, `fno_rollover_fetcher.py` is rollover%/cost-of-carry from bhavcopy (a
  different metric), and `nt_dashboard_fetcher.py` is options OI, not futures. This needs a **new
  data source**, not a code fix.
- **PCR is too shallow.** Deepest stock-level source is `stock_options_oi`: **40 distinct dates, 212
  symbols** (~2 monthly rebalance periods). `technical_signals.pcr_oi`/`pcr_vol` are populated
  (62,977 of 66,992 rows) but only **65 dates**, starting 2026-05-16.
- **`feature_store.pcr_oi` / `pcr_vol` are 100% NULL across 810,775 rows** — declared in the schema,
  never written by `feature_engineering.py` (its only writer), and read by nobody
  (`cs_ranker.py`/`ml_ensemble.py` read `technical_signals.pcr_oi`, which is fine). Dead schema, no
  consumer impact — but do **not** mistake `feature_store`'s 19-month depth for PCR depth.
- **The mistake that led here is worth more than the result: screener constituent counts are
  BREADTH, not depth.** The FnO screeners look healthy (`208631` 198 names, `208626` 92, `208625`
  50) because that is *today's* membership. Membership says nothing about history. Run the
  per-symbol depth query from [[breadth_is_not_depth_2026_08_12]] **before** nominating any
  datasource as testable.

## Grade every candidate factor against BOTH tails

- **An AUC computed only against winners cannot tell "predicts winners" from "predicts volatility", and this codebase has been fooled by that exact statistic twice.** `flyer_classifier` (AUC 0.81, IC −0.041) was the first. The second: measured 2026-08-11, ~40 features across all six factor groups, the apparent winners for next-session top-50 gainers *all* predicted the top-50 losers at least as well — `hv_20d` 0.679 gainers vs **0.704 losers**, `breakout_probability` 0.670 vs **0.705**, `bb_width` 0.632 vs **0.662**, `rs_vs_sector_21d` 0.573 vs **0.628**, `rsi` 0.556 vs **0.611**. Direction AUC (gainers vs losers, which isolates sign from magnitude) came out **below 0.5 for every one**, several significantly (t=−2.3 to −3.8). These features carry *magnitude, not sign* — re-weighting them cannot help, and a one-tailed AUC will keep saying they can. Always report three numbers: AUC vs the winning tail, AUC vs the losing tail, and AUC of one tail against the other.
- **The common bullish setups are inverted at 1-day.** Next-day open→close excess vs universe, per-date: **Gap Up ≥2% −0.465pp (t=−8.80)** — the most significantly negative thing measured here — Breakout>20d-high −0.185pp (t=−2.69), volume shocker ≥3× −0.122pp (t=−1.67), while **Gap Down ≤−2% is +0.329pp (t=+3.70)**. Open=Low/Open=High are null. Before building anything on a continuation screen, check its sign on this data.

## Sector-neutralising a factor DESTROYS it here — the opposite of the US result (measured 2026-08-12)

- **Pre-registered** (4 factors, 21d/top-50/25bps, written down before looking): Asness/Porter/Stevens
  (2000) find industry-relative firm characteristics predict better than raw ones, because a raw
  value sort is substantially a sector bet. **On this panel every value form was worse than its raw
  parent.** Figures below are **post-`index_last_alive`-fix** — all six were re-run on the fixed
  harness, and the three B/P variants share an identical universe (+1.540%/period), so this is
  apples-to-apples: `value_book_to_price` +0.805→**+0.456**%/mo (t 2.07→**1.14**),
  `value_earnings_yield` →+0.172 (t 0.52), `value_composite` →+0.533 (t 1.43). Only `momentum_12_1`
  improved (+0.533→+0.688, t 1.10→1.67) and is still nowhere near significant.
- **The obvious confound was ruled out, and this is the part worth keeping.** The `_sn` factors score
  NaN where `nse_stocks.sector` is unmapped, so they pick top-50 from **69%** of the panel while their
  raw parents pick from 100% — "raw beat sector-neutral" could just have meant "bigger pool beat
  smaller pool". The control (`value_book_to_price_secmapped`, raw scoring on exactly the `_sn`
  universe) came in at **+0.821%/mo, t=2.10** (post-fix) — restricting the universe slightly
  *helped*. So the full drop from **+0.821 → +0.456 on an identical universe is neutralisation
  itself**, not selection: it costs ~45% of the edge.
  The control factor is left registered so nobody re-derives why the naive comparison is invalid.
- **Interpretation: on Indian equities a large part of the value premium IS the sector bet.** Removing
  it removes the signal rather than purifying it. Do not re-run this without a genuinely different
  angle (a point-in-time sector history would be one — `nse_stocks.sector` is a current, surviving-
  universe snapshot, which is the one real weakness in the above).
- **Nothing was promoted.** `secmapped` at t=2.08 vs raw at t=1.99 is noise on the same factor, not an
  improvement, and neither clears a multiple-testing bar that is now ~30 factors wide (needs ~t=3.0).

---

# Superseded sections moved out of `.claude/rules/measurement.md` (relocated 2026-08-27)

These three blocks were moved here verbatim, unedited, to keep `measurement.md` readable. **Every
one was already marked superseded/corrected in place before the move — nothing here is a current
verdict, and none of it should be cited as one.** `measurement.md` carries a short pointer in each
block's former position with the operative reading. Kept because the narratives are this repo's own
worked examples of how a confident wrong measurement gets made and caught.

## 1. The 4 previously-ungraded engines, graded against the WRONG horizon (2026-08-20)

Superseded the same day. The correction (native-label re-grade) lives in `measurement.md`.

### ⚠ SUPERSEDED same day, see the correction section immediately below — wrong grading horizon for 3 of 4

### The 4 previously-ungraded `unified_ranker.py` engines — graded 2026-08-20, none clear USABLE

Prompted by a "which of the ~30 models actually earn their runtime cost" review:
`breakout_classifier.py`, `movement_predictor.py`, `confluence_ml_engine.py`, and `cs_ranker.py`
had never been run through `factor_edge.py` or `factor_backtest.py` — no net-of-cost verdict, no
IC/AUC read, anywhere in this repo. Graded the same way `win_probability` just was, live
production 2026-08-20T12:03-12:05 IST.

`factor_edge.py --table technical_signals --scores breakout_probability,movement_probability,cs_score --horizons 1,5,21 --persist`
(80,517 rows / 2,269 symbols / 72 dates, 75,558 matched to forward prices):

| score | horizon | rank_IC | hit_AUC | n | dates | verdict |
|---|---|---|---|---|---|---|
| `breakout_probability` | 1d | +0.008 | 0.486 | 59,020 | 28 | no edge |
| `breakout_probability` | 5d | −0.007 | 0.496 | 50,249 | 24 | no edge |
| `breakout_probability` | 21d | −0.013 | 0.492 | 15,261 | 8 | LOW-DATA |
| `movement_probability` | 1d | −0.030 | 0.486 | 48,108 | 22 | no edge |
| `movement_probability` | 5d | −0.031 | 0.489 | 39,339 | 18 | LOW-DATA |
| `movement_probability` | 21d | −0.048 | 0.474 | 4,355 | 2 | LOW-DATA |
| `cs_score` | 1d | +0.047 | 0.505 | 73,368 | 53 | no edge |
| `cs_score` | 5d | +0.062 | 0.512 | 64,597 | 49 | no edge |
| `cs_score` | 21d | +0.015 | 0.508 | 29,483 | 33 | no edge |

`confluence_ml_engine.py`'s `ml_breakout_probability` lives in `confluence_signals`, a 30-min-cadence
intraday table (4.49M rows / 52 dates, not one-row-per-symbol-per-day like `technical_signals`), so
`factor_edge.py`'s `--table` CLI can't be pointed at it directly without either double-counting
same-day snapshots or picking a look-ahead-biased entry point. Reduced to the EARLIEST
`computed_at` per `(symbol, date)` — the most conservative, earliest-tradeable read — via a one-off
script that imported `factor_edge.py`'s own `_forward_returns`/`_metrics`/`_verdict` rather than
reimplementing the IC/AUC math, then persisted to `factor_edge_history` under
`table_name='confluence_signals_daily_first'` so it's flagged as a different measurement shape than
the other rows, deleted after the run (not a shipped tool):

| score | horizon | rank_IC | hit_AUC | n | dates | verdict |
|---|---|---|---|---|---|---|
| `ml_breakout_probability` | 1d | +0.016 | 0.511 | 83,527 | 37 | no edge |
| `ml_breakout_probability` | 5d | +0.040 | 0.526 | 74,140 | 33 | no edge |
| `ml_breakout_probability` | 21d | +0.022 | 0.521 | 36,584 | 17 | LOW-DATA |

**None of the four clear `USABLE` (needs `abs(rank_IC) >= 0.03` AND `hit_AUC >= 0.55`).** Two
data points worth reading precisely rather than as a flat zero: `cs_score` (5d IC +0.062) and
`ml_breakout_probability` (5d IC +0.040) both clear the IC bar alone — same "IC says something real,
AUC says it's not classifiable" shape `win_probability` showed above, just weaker (AUC 0.512/0.526
vs win_probability's 0.513/0.537). Three independent engines now show this identical ceiling
(win_probability, cs_score, ml_breakout_probability), which strengthens rather than weakens the
existing hypothesis that the AUC ceiling is a **label/target construction** problem shared across
this codebase's ML pipeline, not a property of any one model. `movement_probability` and
`breakout_probability` are flat negative/near-zero on both metrics — no directional signal at all,
not even the weak kind.

**Consumption check — this is the part that makes the finding actionable, not just descriptive.**
Grepped `unified_ranker.py` for all four:
- **`cs_score` and `breakout_probability` ARE live-blended** into `unified_score` today (`engine_scores['cs']`/`engine_scores['breakout']`, unified_ranker.py:2065-2092,2221) — i.e. two inputs to the canonical Buy/Sell call that every dashboard shell ultimately reads now have an external, well-powered (24-53 dates) "no edge" verdict.
- **`movement_probability` is advisory-only by its own inline comment** (queues.ts:1102, "Advisory-only for now") — never read by `unified_ranker.py` at all. It trains, scores, and writes on a 30-min job for a value nothing downstream ever consumes beyond a freshness-coverage check (`dataQualityChecks.ts`) and a NEVER_FILL list (`densify_feature_matrix.py`). Pure runtime cost, zero output.
- **`ml_breakout_probability` has no reader anywhere outside `confluence_ml_engine.py` itself** — not `unified_ranker.py`, not any other file. Same shape, fully inert.

**Does not contradict `load_engine_edge_verdicts()`'s existing gate.** `unified_ranker.py`'s live
`ENGINE_EDGE_SHRINK` mechanism (line 681 area) reads `factor_edge_history` filtered to
`table_name='unified_recommendations'` — i.e. the ranker's OWN blended reporting columns
(`cs_score`/`breakout_score` on `unified_recommendations`), not the raw `technical_signals` values
graded above. Checked live: that table's own grading run (`run_at=2026-08-17T19:05:22`) is stuck at
**1 date** for both (`LOW-DATA`) — same calendar-constraint shape as `smart_money_score`'s existing
entry below, because `unified_recommendations_history` still only has a handful of provably
pre-market dates. So the live auto-shrink gate has nothing to act on yet regardless. **The grading
above is a different, much better-powered read of the same underlying question** (24-53 dates vs 1)
— it measures whether the raw engine output has any signal at all, upstream of the ranker's own
regime multipliers and crowding discount, and at this sample size it's a more decisive answer than
the gate's own input currently can give.

**Not escalated to a `factor_backtest.py` cost/turnover-aware run.** Unlike `win_probability`
(real, *growing* IC that justified the extra cost-aware pass), none of these four clear even the
fast IC+AUC screen — the two closest (`cs_score`, `ml_breakout_probability`) are weaker than
`win_probability`'s already-tested-and-rejected 5d read. Per this file's own "already tested, do
not re-run without a reason" discipline, spending a full cost-aware backtest on a result already
below a rejected bar isn't warranted.

## 2. `win_probability`'s 2026-08-15 preliminary grade — the flip-flop, in full

Three nested layers, in the order they were written: the retraction-withdrawal, then the retraction
that was itself wrong, then the original preliminary grade. **All superseded by the 2026-08-20
powered re-measurement.** Retained as the repo's richest worked example of the master rule — a
wrong provenance conclusion retracting a correct finding.

### ⚠ RETRACTION WITHDRAWN 2026-08-15 — the retraction itself was wrong. Result stands, preliminary.

**Read this whole block before citing anything here; this finding flipped twice in one session.**

The retraction below claimed two defects. **Both are false**, and the error was mine:

1. *"--score runs only weekly."* **Wrong.** `ml_ensemble.py --score` is not the only scoring path.
   `queues.ts:1037` runs `T.run('ml-ensemble-score', () => pythonApi.scorePending())` **daily**
   inside ml-daily-ops — an HTTP call to the ml-api service, which is why a grep for `--score`
   missed it. `python_api.py`'s handler is `ml_ensemble.run(do_train=False, do_score=True)`.
   Confirmed in data: `unscored = 0` on every recent date (08-10 … 08-14); a weekly cadence would
   leave a visible backlog. `dataQualityChecks.ts:653` already documented this in a comment —
   *"win_probability is written by ml-ensemble-score … which runs once in the evening, AFTER
   technical-scan has written that day's rows (8:30am-4pm IST)"* — i.e. the answer was written
   down in this repo and I concluded the opposite without reading it.
2. *"Train-on-test leakage."* **Wrong for the live path.** The daily scorer passes
   `do_train=False`; it scores with the pickled model from the *previous* weekly retrain, which
   predates the rows being scored. The weekly `--train --tune --score` does train-then-score, but
   by the time it runs, daily scoring has already filled those rows, so its `WHERE
   win_probability IS NULL` matches ~nothing. Not a live leakage path.

**So the numbers stand** — raw h=1d rank IC **+0.0364, t=+2.58** (41 dates), h=5d +0.0763,
t=+3.58; top-decile excess +0.183%/day; the day's 10 biggest gainers at mean percentile 0.550.
Rows are written the evening of date *d*, so they are knowable before *d+1*'s open, and the
next-open entry used in the grading is legitimate.

**The caveats that remain genuinely valid, unchanged:**
- **IC is not a tradeable edge.** No cost or turnover analysis was run. `delivery_pct` in the
  table above had spread t=+7.82 and was still **dead** long-only net of costs.
- **h=5 windows overlap** across consecutive dates, so those observations are autocorrelated and
  t=+3.58 is optimistic. **h=1 (t=+2.58) is the honest read.**
- **41 dates is thin**, and `win_probability` history only starts 2026-05-16.

**Provenance is now measured rather than inferred.** Migration `1787050000000` added
`win_probability_scored_at`, stamped by the scorer itself, and check `win-probability-scored-in-time`
watches the lag. From the next daily run the real cadence is a number in the data instead of
something reconstructed from the scheduler — which is what should have settled this the first time.
**Note:** the 1.41d lag observed on 2026-08-15 is an artifact of a manual test write, NOT the real
cadence; expect ~0.2-0.5d once the daily scorer stamps a full batch.

### (superseded — the retraction that was itself wrong, kept for the record)

**The provenance trace that the entry below listed as its own #2 caveat was carried out
2026-08-15 and it invalidates the result.** Two independent, structural defects, either one
sufficient on its own:

1. **The value does not exist at the entry time it was graded against.** `ml_ensemble.py --score`
   appears in exactly ONE scheduled place (`queues.ts:1290`), inside the **weekly** retrain job
   (`--train --tune --score`, "weekly retrain continues"). It scores `WHERE ts.win_probability IS
   NULL`, i.e. the whole backlog since the last weekly run. So a Monday row's `win_probability` is
   typically written the FOLLOWING weekend — days after the Tuesday open the grading used as its
   entry. Nobody could have traded on it. `technical_signals.created_at`/`updated_at` are 100%
   NULL (dead columns), which is why this had to be traced through the scheduler rather than read
   off the row; `computed_at` (100% populated) records only when the row was CREATED, a lower
   bound, and it correctly shows same-day creation — which is what made the setup *look* clean.
2. **Train-on-test leakage.** In the same invocation `run()` executes `if do_train:` first —
   `load_training_data()` pulls every resolved `signal_outcomes` row with no cutoff excluding the
   week about to be scored — and only then scores that week's rows. **The model is fitted on the
   outcomes of the very rows it subsequently scores.** A positive IC is the expected artifact.

**Retracted numbers** (raw h=1d IC +0.0364 t=+2.58; h=5d +0.0763 t=+3.58; calibrated +0.0472 /
+0.1007; top-decile excess +0.183%/day; gainers at percentile 0.550). Grading the raw column
separately did rule out *calibration* leakage specifically — but not this, which sits upstream of
both columns and contaminates raw and calibrated alike. **`unified_score`'s IC ≈ 0.0001 remains
this platform's honest headline; nothing has displaced it.**

**Separate, real finding worth keeping — `win_probability` is not fit to be a live signal as
currently produced.** It feeds `scoring_engine`'s Factor 3 (`ml_alignment_points`, 0-20 pts, ~18/20
mean) and the 0.55/0.40/0.30 bands, yet it is (i) written only weekly, so it is stale by up to
~5 trading days for most rows, and (ii) produced by a train-then-score-in-one-invocation job, so
it can never be graded as a forward signal without first separating those steps. Fixing it means
scoring on a daily cadence with a model trained strictly on data preceding each scored date —
until then, no measurement of this column can be trusted, in either direction.

### (superseded, kept for the record) PRELIMINARY — `win_probability` grades POSITIVE

Graded 2026-08-15 against realized returns, full panel spec (per-date then averaged, winsorised
1/99 on observed values, `is_suspect` excluded, ≥₹1cr ADT20, **next-day OPEN entry**):

| column | h=1d rank IC | h=5d rank IC |
|---|---|---|
| **raw `win_probability`** (model output, never fitted on outcomes) | **+0.0364, t=+2.58** (41 dates) | **+0.0763, t=+3.58** (38 dates) |
| `calibrated_win_probability` (isotonic fit ON realized outcomes) | +0.0472, t=+3.41 (36) | +0.1007, t=+4.15 (33) |

Top-decile-by-`win_probability` excess vs the day's own universe: **+0.183%/day (t=+2.56)** at
h=1, **+0.886%/period (t=+3.24)** at h=5. The day's 10 biggest real gainers sat at a mean
`win_probability` percentile of **0.550** vs 0.500 for chance.

**Leakage was tested for, not assumed.** `calibrated_win_probability` is produced by
`ml_calibration.py` fitting isotonic on realized `signal_outcomes` — i.e. potentially on the very
outcomes being graded. Grading the **raw** column separately isolates that: raw is independently
positive, so this is **not purely a leakage artifact**. That calibrated is consistently stronger
than raw is nonetheless consistent with *some* leakage in the calibrated column, and it should not
be quoted as the headline number.

**Why this does NOT contradict this file's "no edge" headline:** that verdict is about
`unified_score` (5d rank IC ≈ 0.0001, t=0.02) and the 26 `FACTORS`. `win_probability` is a
different, previously-ungraded column — the LGBM ensemble's own output. This is new information,
not a reversal.

**Four reasons this is NOT yet a tradeable edge, and must not be treated as one:**
1. **IC is not edge, and this platform has been burned by exactly that.** See `delivery_pct` in
   the table above: quintile spread t=+7.82, yet **dead** as a long-only factor net of costs
   (−1.04%/period at 21d/25bps). Nothing here is cost- or turnover-aware. A real
   `factor_backtest.py`-style net-of-cost run is required before any claim of tradeability.
2. **Provenance is unverified.** It is assumed, not proven, that a date-`d` `win_probability` is
   written before `d+1`'s open. `ml_ensemble --score` only fills `WHERE win_probability IS NULL`
   (so it does not rewrite history), but the write *timing* was not traced. This repo has already
   had one confident, wrong result from exactly this class (`signal_generated_at`, t=−3.44 → −1.28
   once re-anchored) — treat the provenance filter as unchecked until someone traces it.
3. **h=5 windows overlap** on consecutive dates, so those 38 observations are autocorrelated and
   the t-stat is optimistic. h=1 (t=+2.58 raw) is the cleaner read.
4. **Only 41 dates** (`win_probability` history starts 2026-05-16). Thin, and the same span that
   this file elsewhere calls insufficient for a verdict.

**Next step, in order:** trace write-timing provenance → re-run h=1 only, non-overlapping →
cost/turnover-aware portfolio run. If it survives all three, it is the first genuinely positive
signal measured on this platform and belongs in the "already tested" table with a real entry.
Until then it stays here, flagged preliminary.

## 3. `build_features()` — the periodic-`.copy()` fix and its single-pass rewrite (2026-08-22)

Both entries. The second supersedes the first. Neither is a scoring change; both are recorded here
for the verification method (old-vs-new byte-identical comparison), not for any measured verdict.

### `build_features()`'s pandas fragmentation fix (2026-08-22) is NOT a scoring change — no `factor_backtest.py` run applies

`ml_ensemble.py`'s `build_features()` assigns 400+ columns one at a time (`X['col'] = expr`),
which trips pandas' `PerformanceWarning: DataFrame is highly fragmented` past its internal
~100-block threshold — 612 distinct source lines, ~16,500 total warning instances across a full
pytest run, purely from this one function (called from training, two scoring/backtest paths, and
`incremental_update`). Found while investigating why a routine pytest run's output looked
alarming (16k+ warning lines read, at a glance, like mass failure — it wasn't; 0 tests failed).

Fixed by inserting `X = X.copy()` at 5 points spread across the function's ~50 section
boundaries. `.copy()` is a pure identity operation — it duplicates the DataFrame's data
byte-for-byte into freshly consolidated memory blocks, changing zero values — and its only
effect is resetting pandas' block-fragmentation counter before the next stretch of assignments
re-triggers the warning. **No feature's computed value changes, no column is added or removed,
no weight/threshold/formula is touched.**

**`factor_backtest.py` was deliberately NOT run, same reasoning as this file's
`_log_recommendations`/`seed_screener_catalog`/`_next_generated_at` entries**: it measures
price-panel factor edge and has no code path sensitive to `build_features()`'s internal memory
layout. The applicable verification is a direct one, done: `test_ml_ensemble.py`,
`test_exit_policy.py`, `test_ml_ensemble_pricefeed_fallback.py`,
`test_ml_ensemble_promotion_label_and_edge.py`, `test_cs_ranker.py`,
`test_analyst_estimates_snapshot.py`, `test_fundamentals_pit.py` (all callers of
`build_features()` reachable from the test suite) — 80/80 passed, and the `PerformanceWarning`
no longer appears in any of their output. **Warning volume measured, not asserted**: a full
CI-identical run dropped from 16,526 warnings (pre-fix baseline) to 154 (post-fix) — the ~16.4k
difference is entirely `PerformanceWarning` instances this fix removes.

Full CI-identical suite re-run twice to confirm no regression, and each run told a different,
useful part of the story: the first came back `1 failed, 2125 passed` —
`test_mc_earnings_fetcher.py::TestFetchActualEstimateBeatsUsesLogicalTradingDate::test_write_targets_logical_trading_date`,
a file this change never touches. Investigated rather than dismissed: passed standalone, passed
with its whole file run alone, and passed within `src/server/tests/` run alone (1,658 tests) — a
`src/server/__tests__/`/`tests/chatbot/`-interaction-dependent flake, not reproducible in
isolation. A second full run came back **`2129 passed / 232 skipped / 0 failed`** — clean,
including that exact test. Recorded honestly rather than claimed as fixed: this is a
**pre-existing, non-deterministic flake, root cause not identified**, orthogonal to this change
(3 of 4 attempts against the post-fix code were clean; the file's own logic and this diff share
no code path). Worth a dedicated look if it recurs; not this session's finding to claim.

### `build_features()` rewritten to single-pass construction (2026-08-22) — supersedes the periodic-`.copy()` interim fix above, still not a scoring change

The periodic-`.copy()` fix above was explicitly the mitigation, not the fix: it silenced the
warning by resetting pandas' block-fragmentation counter, but the 400+ sequential
`X['col'] = expr` assignments were still there. Rewritten for real: `build_features()` now
accumulates every feature into a plain `dict` (`feat['col'] = expr`, O(1), no pandas block
machinery involved at all) and constructs the DataFrame **once** at the very end
(`X = pd.DataFrame(feat, index=df.index)`), which also made the 5 `.copy()` checkpoints
unnecessary — removed.

Done as a scoped, mechanical text transform (Python script under `Bash`, not hand-edited line by
line across ~880 lines) with safety assertions on every substitution count before writing:
`X['` → `feat['` (408 occurrences), `X.get(` → `feat.get(` (3, the second-order-interaction
fallback reads), `index=X.index` → `index=df.index` (3, same 3 lines) — checked first for any
other whole-DataFrame usage of `X` (`.columns`, `.shape`, `.loc`, `in X`, etc.) that a blind
substitution could silently break; none existed beyond the 3 `.get()` sites and one unrelated
comment mentioning `predict_proba_ensemble()`'s own `X` parameter (a different function, left
untouched).

**Verified as zero-value-change two ways, not one:**
1. A direct old-vs-new comparison — both versions loaded side by side via `importlib`, called on
   the identical synthetic 50-row input (broad column coverage, including columns deliberately
   left absent to exercise `num()`'s default path and the `.get()`/`feat.get()` fallback path,
   plus the `len(df)==0` empty branch) — **421 columns, 0 differing values, exact match
   (`atol=0, rtol=0`), including the empty-input branch's column set.** Not a unit test; a one-off
   script, deleted after use per this file's own convention for such checks.
2. The existing 80-test suite across every `build_features()` caller — 80/80 passed, unchanged
   from the periodic-`.copy()` fix's own verification.

**No `factor_backtest.py` run applies, same reasoning as the periodic-`.copy()` fix and this
file's `_log_recommendations`/`seed_screener_catalog` entries** — a construction-method change
with byte-identical output has nothing for a price-panel factor-edge measurement to detect.

Full CI-identical suite re-run a third time on top of this change: **2140 passed / 232 skipped /
0 failed / 154 warnings (980.79s)** — same warning count as the periodic-`.copy()` fix (confirms
the single-pass rewrite doesn't reintroduce fragmentation elsewhere), and the
`test_mc_earnings_fetcher.py` flake noted above did **not** recur this run either (4 of 5 total
attempts across both fixes now clean — consistent with "non-deterministic, unrelated," not
"caused by either change").

**Performance was not benchmarked.** Every claim above is about correctness (identical values) and
warning suppression (confirmed), not wall-clock speed — dict accumulation plus one final
construction is expected to be faster than 400+ incremental DataFrame inserts (the textbook
reason pandas recommends this pattern), but that expectation was not measured with a timer, and
should not be quoted as a measured number.

---

## Appendix: full measurement.md content as of 2026-08-28, before the size-reduction pass

Everything below was cut from `.claude/rules/measurement.md` in the 2026-08-28 condensation
(recurring-bugs.md/CLAUDE.md/measurement.md size-reduction task). Nothing was edited or
reworded in this dump — it is the exact prior file, kept here so no derivation is lost.
The condensed measurement.md keeps every verdict, standing rule, and open item; what moved
here is the investigative narrative (the corrections-of-corrections, the step-by-step trace
of how each number was reached) that this file's own header says belongs in history, not
in the file read before every measurement task.

# Measurement Discipline

Read before quoting, comparing, or acting on any accuracy, win-rate, IC, or backtest number.
Full incident narrative and investigation detail behind every claim below:
`docs/measurement-history.md` (split out 2026-08-12 for length — this file is the rules and
current verdicts you need before acting; that one is the derivation, read on demand).

> ## ⚠ `factor_backtest.py` had two benchmark bugs — both FIXED 2026-08-12, factor table re-measured
>
> Exit accounting wrote off any eligible-but-unpriced name at −100% (conflating "no bar today"
> with "delisted"), and a separate bug made `--rebalance 1` runs use a benchmark wrong by ~35pp/yr.
> Both fixed (`index_last_alive()`, keyed on `next_open`). Universe is now near-invariant to
> rebalance: **+26.13%/yr @ rebalance-1, +23.30%/yr @ 5, +20.31%/yr @ 21**. Full diagnosis, the
> reconstructed drag arithmetic, and the regression test: `docs/measurement-history.md`.
>
> **Re-measured, 26 factors, monthly rebalance, top-50, 25bps: exactly 1 of 26 is positive and
> significant (`insider_net`, t=+2.05), and it does not clear the ~t=3.0 a 26-factor Bonferroni
> needs.** `value_book_to_price` and `momentum_12_1` — the two factors previously read as
> positive — both dropped below significance (t 2.67→1.99 and t 2.08→1.10) once the exit-pricing
> bug was fixed. **Current correct statement: no factor in this harness has a credible positive
> edge.** The negative results were unaffected by either bug and remain the reliable part
> (high_vol t=−6.09, reversal_21d −3.77, screener_oversold −3.50, and the oversold/near-52w-low/
> below-lower-BB family all significantly negative).
>
> **`insider_net`'s t=+2.05 does not reproduce — re-run live 2026-08-12, same command
> (`--rebalance 21 --top-k 50 --cost-bps 25`), gives net excess +0.29%/period, t=1.73.** Not
> significant either way. This line had also drifted internally inconsistent with itself: the
> "Known state of the edge" section below independently called `insider_net` "null-to-negative"
> while this banner called it the one significant survivor — both were wrong, and neither had been
> re-run since the harness fix that this very banner announced. **So: zero of 26 factors are
> positive and significant, not one.** Filing coverage grew (23,360 filings / 717 symbols at
> re-run vs. whatever it was when t=2.05 was recorded), which is consistent with the original
> reading being a false positive that diluted toward null as more data arrived — the expected
> behaviour of noise, not of a real factor. Re-run any load-bearing number here before trusting it;
> this harness's own numbers go stale as the panel grows.

## FULL LIVE RE-MEASUREMENT, 2026-08-27 — every harness re-run against production; verdicts hold, two claims retracted

Every number below was produced today by the shipped harnesses (`factor_edge.py`,
`factor_backtest.py`, `assembly_ablation.py`, `blend_walkforward.py`,
`screener_combo_finder.py`) against live `bharat_intel`, run with `backend-python/venv`
(Python 3.11). Nothing here is re-derived by hand or carried over from an earlier entry.
`stock_ohlcv` and `technical_signals` were both fresh to 2026-08-26 at run time.

**Headline: no verdict anywhere in this file flips to USABLE, and `unified_score` is still
no-edge. Two claims recorded below are retracted (§3, §4). The rest reproduce.**

### 1. The five `technical_signals` engines — all still `no edge`, both entry conventions

`factor_edge.py --table technical_signals --horizons 1,5,21 --persist`, run twice
(`--entry close` and `--entry open`). 91,128 rows / 2,271 symbols / 76 dates
(2026-05-16..08-26); 86,537 matched to forward prices.

| score | h | IC close | AUC close | IC **open** | AUC open | dates | verdict |
|---|---|---|---|---|---|---|---|
| `win_probability` | 1d | +0.039 | 0.492 | **+0.020** | 0.500 | 58 | no edge |
| `win_probability` | 5d | +0.070 | 0.511 | +0.065 | 0.510 | 54 | no edge |
| `win_probability` | 21d | +0.091 | 0.522 | +0.084 | 0.523 | 38 | no edge |
| `cs_score` | 1d | +0.042 | 0.504 | +0.030 | 0.504 | 58 | no edge |
| `cs_score` | 5d | +0.055 | 0.510 | +0.054 | 0.510 | 54 | no edge |
| `cs_score` | 21d | +0.011 | 0.503 | +0.002 | 0.502 | 38 | no edge |
| `signal_score` | 1d | −0.001 | 0.500 | −0.001 | 0.500 | 58 | no edge |
| `signal_score` | 5d | +0.013 | 0.502 | +0.011 | 0.502 | 54 | no edge |
| `signal_score` | 21d | +0.029 | 0.507 | +0.029 | 0.506 | 38 | no edge |
| `breakout_probability` | 1d | +0.003 | 0.486 | −0.001 | 0.493 | 33 | no edge |
| `movement_probability` | 1d | −0.035 | 0.484 | −0.036 | 0.485 | 27 | no edge |

**`--entry open` now exists** — this file previously recorded it as deliberately-not-built,
and someone has since built it. Its results confirm the predicted shape exactly: h=1 loses
roughly half its IC (`win_probability` +0.039 → +0.020), h=5 barely moves, h=21 loses a
little. **Every close-entry IC in this file should still be read as an upper bound**, h=1
most of all. Open-entry runs persist under `<table>__open_entry` so the conventions never mix.

`win_probability` continues to decay toward null as its panel grows (21d IC 0.103 → 0.091,
AUC 0.537 → 0.522 since 2026-08-20) — the expected behaviour of a weak signal, not a real one.
⚠ `movement_probability`'s panel still **straddles** its 2026-08-20 train/serve-skew fix, so
these 27 dates are a pre/post mixture and remain untrustworthy in both directions; that engine
is still genuinely ungraded.

### 2. `engine_composite_scores` — reproduces, still the best 5d IC here, still not USABLE

82,470 rows / 66 dates. Close: 1d +0.043/0.510, 5d **+0.076**/0.523, 21d +0.072/0.537.
Open: 1d +0.020/0.506, 5d +0.074/0.522, 21d +0.063/0.535. Against the 2026-08-22 reading
(5d +0.083/0.526, 21d +0.077/0.540) this is a clean reproduction with mild decay, and the
standing claim survives: **the composite's 5d IC is the highest measured on this platform**
(+0.076 vs `win_probability`'s +0.070), and it still fails on AUC. Unchanged verdict,
unchanged advice — it stays un-wired into `unified_ranker.py`.

⚠ **Operational finding — CORRECTED after tracing; the first version of this note was wrong.**
`engine_composite_scores` read max date 2026-08-21 against a panel running to 08-26, and this
section originally said "its producer has not written for five sessions." **That was a wrong
diagnosis from a symptom.** `engine_composite.py` runs directly and exits 0, writing the missing
sessions in ~15s (the table now runs to **2026-08-26, 69 dates**). Two real facts replace it:
(a) the step lives inside `processMlWeeklyRetrain` (`queues.ts:1444`), a **WEEKLY** job, so this
table is up to ~7 sessions behind by design — read its date count as a floor, not as evidence of
a broken producer; and (b) **`ml-weekly-retrain` last SUCCEEDED 2026-08-17 and its 2026-08-24 run
FAILED** (`job_heartbeat.last_error`: `2 steps failed: exit-policy-train,backtest-optimizer`;
6 failures in 30 runs), so every step after the failure point silently did not run. The composite
step is itself wrapped in `.catch(e => console.warn(...))`, so its own failure would never redden
the job either — the swallowed-degradation family `recurring-bugs.md` already tracks. **The weekly
job failure is the real open item here, not the composite.**

### 3. ⚠ RETRACTED — "`REGIME_WEIGHTS` is the single biggest POSITIVE step" no longer holds

`assembly_ablation.py --horizons 1,5,21 --entry close`, 68,643 rows / 2,417 symbols / 47
dates, ≥₹1cr ADT20 floor keeping 41,790 rows (60.9%):

| arm | 5d IC | 5d AUC | 21d IC | 21d AUC | verdict @21d |
|---|---|---|---|---|---|
| `equal_weight` | **+0.0502** | 0.5275 | **+0.0530** | 0.5440 | no edge |
| `regime_weighted` | +0.0484 | 0.5291 | +0.0452 | 0.5444 | no edge |
| `rw+quality` | +0.0476 | 0.5291 | +0.0467 | 0.5458 | no edge |
| `rw+quality+redflag` | +0.0440 | 0.5285 | +0.0355 | 0.5434 | no edge |
| `rw+quality+redflag+highvol` | +0.0445 | 0.5288 | +0.0379 | 0.5456 | no edge |
| `rw7+screener` | +0.0309 | 0.5275 | +0.0216 | 0.5382 | no edge |
| `rw7+smartmoney` | +0.0446 | 0.5287 | +0.0379 | 0.5456 | no edge |
| `rw8+gates` | +0.0311 | 0.5275 | +0.0216 | 0.5382 | no edge |
| `stored_unified_score` | +0.0245 | 0.5101 | +0.0310 | 0.5171 | no edge |

**Two changes from the 2026-08-23 run, both stated plainly:**

1. **Equal weighting now BEATS regime weighting** (5d +0.0502 vs +0.0484; 21d +0.0530 vs
   +0.0452). The earlier run had regime weighting adding +0.011 @5d and +0.017 @21d and called
   it the biggest positive step in the stack. **That claim is retracted.** It is NOT proof the
   weights are wrong, and the comparison is genuinely confounded: `REGIME_WEIGHTS` has been
   re-shrunk **twice** since that ablation (screener again 2026-08-21, `ml` halved 2026-08-24),
   so `regime_weighted` is not the same arm it was. What can be said honestly is that **on
   today's panel and today's weights, the tuned vector buys nothing over equal weighting** —
   which puts this file's older standing prior ("combining/reweighting reduced performance in
   every case tested") back in force rather than overturning it.
2. **All three `USABLE` verdicts in the old ablation table are gone** — the best 21d AUC is now
   0.5458 (`rw+quality`), under the 0.55 bar. The old entry warned these sat "barely over
   `MIN_DATES_RELIABLE`" and should be read as promising, not established. They decayed, as
   warned. Nothing in the stack clears USABLE today.

**What reproduces exactly, and matters most:** the **screener bisection**. Adding `screener` to
the 6-engine blend costs **−0.0136 @5d and −0.0163 @21d** (`rw+quality+redflag+highvol`
+0.0445/+0.0379 → `rw7+screener` +0.0309/+0.0216), while `rw7+smartmoney` is **identical to the
baseline to 4 decimal places** — `smart_money` is still completely inert, exactly as recorded.
`rw8+gates` ≈ `rw7+screener`, confirming screener drives the whole loss.

### 4. The canonical ranker and its 8 engines — screener confirmed harmful a FOURTH time

`factor_edge.py --table unified_recommendations --date-col computed_at`, 78,277 rows / 2,418
symbols / 48 dates (2026-06-01..08-27), 75,928 matched.

| score | 1d IC | 5d IC | 21d IC | dates | verdict |
|---|---|---|---|---|---|
| `unified_score` | +0.006 | **+0.017** | +0.012 | 46/42/26 | no edge |
| `screener_stock_score` | +0.002 | **−0.034** | **−0.048** | 46/42/26 | no edge (negative) |
| `ml_score` | −0.006 | −0.012 | −0.002 | 46/42/26 | no edge |
| `confluence_score` | −0.010 | −0.039 | −0.024 | 46/42/26 | no edge |
| `technical_score` | +0.017 | +0.032 | +0.036 | 46/42/26 | no edge |
| `dl_score` | +0.001 | +0.036 | **+0.098** | 46/42/26 | no edge |
| `cs_score` | −0.022 | −0.013 | — | 12/8 | LOW-DATA |
| `breakout_score` | −0.011 | +0.005 | — | 12/8 | LOW-DATA |
| `smart_money_score` | +0.003 | −0.014 | — | 12/8 | LOW-DATA |

- **`screener_stock_score` at 5d IC −0.034 is a fourth independent confirmation that the
  screener engine is actively harmful**, landing almost exactly on the −0.0326 recorded in
  `unified_ranker.py`'s own weight-shrink comment. Four unrelated constructions now agree (the
  direct factor test, the `confluence_score` natural experiment, the ablation bisection, and
  this). Both shrinks taken so far were directionally right.
- **`ml_score` grades mildly NEGATIVE at every horizon.** That independently corroborates the
  2026-08-24 decision to halve it — taken then on a walk-forward arm test, and now supported by
  a realized-return grade the shrink did not have available at the time.
- **`dl_score` is the strongest engine at 21d (+0.098)**, consistent with the in-code note that
  `dl` holds the best engine IC and with arm B (halving `dl`) having been tested and rejected.
- ⚠ **`unified_score`'s 5d IC is +0.017, not the ~0.0001 this file quotes as its headline.**
  Still `no edge`, still nowhere near tradeable — but "indistinguishable from zero" is now the
  weaker of the two readings. Do not upgrade the verdict on this; do stop quoting 0.0001 as
  though it had been re-confirmed.
- ⚠ **Two caveats bound this whole table.** The panel starts 2026-06-01 and therefore straddles
  both the **2026-08-18** zero-vs-NULL guard boundary and the **2026-08-23** trading-day-cutoff
  boundary, which this file already designates as population boundaries for exactly these
  columns. And `cs_score`/`breakout_score`/`smart_money_score` are populated on only 12 of 48
  dates — a coverage defect worth its own look, not a verdict.

### 5. Unchanged, verified by direct re-run

- **`momentum_12_1`** — `factor_backtest.py --rebalance 21 --top-k 50 --cost-bps 25`: net excess
  **+0.6864%/period, t=1.45, NOT significant**, 4/5 years positive, 34.8% one-way turnover.
  **Bit-identical to the 2026-08-23 run** — the harness is deterministic and this factor's panel
  has not moved.
- **The capitulation triple** — `screener_combo_finder.py --tier1`: `gap_down AND open_eq_low AND
  top_loser`, 430 days / 658 signal-rows, spread **+0.5064%/day net of 0.15%, t=+3.48,
  p=0.0005**. Still the single validated edge here, still clearing the 41-combination Bonferroni
  bar; the negative-direction `gap_down,open_eq_high` is still the most significant row in the
  table (t=−4.08). ⚠ **This run is byte-identical to the 2026-08-20 one — same 430 days, same 658 rows, a week
  later — and the first version of this note read that as "the panel is not advancing." Traced,
  and that was WRONG:** `_load_ohlcv()` returns **2021-03-08 → 2026-08-26** (1,361 days), i.e.
  current to the latest bar, and `build_flyer_labels()` is a same-day label with no forward
  horizon, so nothing structurally caps the recent end. The window is a rolling
  `today - 2000 days`, so it drops days at the START as it gains them at the end — identical
  totals are a coincidence of that, not a frozen panel. Recorded because the coincidence is
  genuinely surprising and worth re-checking if a third run also lands on 430/658, but it is
  NOT a known defect.
- **`blend_walkforward.py`** — BASE mean 5d open-entry rank IC **0.0394**, 21/27 days positive,
  8 top-30 gainer hits, edge +0.108pp; the TILT alternative gives **dIC −0.0006**. The
  pre-declared bar (dIC>0 AND |t|≥~2) is again not met, so **the shipped weights stay**. This
  does NOT contradict §3: `blend_walkforward` asks "does this TILT beat the shipped vector"
  (no), the ablation asks "does the shipped vector beat equal weighting" (no, today). Both
  point the same way — **do not reweight again.**

**Nothing in any scoring path was changed on the strength of this pass.** It is measurement
only; no weight, threshold, veto or classification was touched, and the two retractions in §3
and §4 remove claims rather than add new ones. All `factor_edge` and ablation results were
`--persist`ed to `factor_edge_history` (run_at 2026-08-27T07:4x) so they accumulate rather than
rotting as one-off numbers in this file.

## Accuracy comes from realized returns, never a proxy

- **Accuracy and win-rate must always be computed from actual realized returns vs. the actual system-generated signal — never from a proxy metric (a job's "success" status, a promotion gate's CV/AUC number, a model's self-reported test score).** This project's own incident history is full of proxies that looked fine while the real outcome was wrong — a leak-inflated CV score blocking honest retrains forever, a "success" heartbeat on a step that silently wrote nothing, `unified_recommendations` classifying `Sell` on a stock that then rallied 15%+. The only check that catches this class of bug is joining the signal table (`unified_recommendations`/`unified_signals`/`intraday_recommendations`) against what the underlying instrument actually did afterward (`stock_ohlcv`/`intraday_ohlcv`, or the already-graded `signal_outcomes`/`intraday_recommendation_outcomes` tables) and computing win rate as `WIN / (WIN + LOSS)` — decisive outcomes only, NEUTRAL/PENDING excluded — plus average realized return, not a single blended percentage. **Before trusting or comparing any win-rate number, check its `label_definition`** — this table has at least two structurally different label conventions in production right now (`signal_outcomes.label_definition`: `terminal_pct2`, a strict fixed ±2% terminal-return barrier, vs `path_barrier`, a path-based max-favorable-excursion rule) and they are NOT comparable: live-measured 2026-08-06, `technical`-sourced h5/h15 outcomes (path_barrier) showed an 88–91% win rate while `confluence`-sourced h7/h14 outcomes (terminal_pct2, the exact same calendar window) showed 41–44% — the gap is almost entirely the label definition, not real skill. See [[topgainers_reverse_engineering_practice]] for the full methodology this rule is extracted from.

## Reverse-engineer against what actually happened

- **Always take a reverse-engineering approach to validate the correctness of logic, models, and code — not a code-only review.** Trace the claim against what actually happened: pull real top gainers/losers from `stock_ohlcv` and check whether the system's own pre-move signal called it correctly (see [[topgainers_reverse_engineering_practice]]); for a model, grade its stored predictions against realized outcomes rather than trusting its own reported CV/test metric; for a fix, re-run the affected code path against live production data and query the result back, rather than stopping at `tsc --noEmit`/a green test suite. This project has repeatedly found real, currently-active bugs this way that a code-only review missed entirely — e.g. the 2026-08-06 session that found `unified_ranker`'s RL gate had silently excluded 825 symbols platform-wide (43% of them on fewer than 5 historical samples) purely by tracing one specific symbol's absence through the live pipeline step by step, something no amount of reading `unified_ranker.py` in isolation would have surfaced. A plausible-sounding lead from code-reading alone (e.g. "market_cap is NULL for this symbol, that's probably it") is a hypothesis, not a finding, until it's actually traced end to end against live data — the same session's own first-pass KECL lead turned out to be entirely wrong once traced properly.

## The panel spec (use this exact recipe, every time)

Any cross-sectional forward-return measurement on this data:

- **Per-date, then average. Never pooled.** Pooling has flipped or inflated a conclusion three separate times here (`cs_ranker._mean_daily_ic`, the screener-direction measurement, the RL-gate counterfactual — a pooled +0.798% became a per-date +0.098%, t=1.22). If a dramatic pooled number disagrees with per-date numbers, the pooled number is wrong.
- **Winsorise.** Raw means on `stock_ohlcv` are void: a +127,900% RELIANCE bar once produced an 850%-annualised phantom edge. Raw mean 5d return 6.49% vs 0.00% median vs 0.65% winsorised.
- **Filter `is_suspect = 1`.** ~425 quarantined bars; `ohlcv_quality.py` owns the flag.
- **Liquidity floor ≥ ₹1cr ADT.** Without it you are measuring microcaps you cannot trade.
- **Next-day OPEN entry.** Signals computed off a close cannot be bought at that close.
- **Check `label_definition` before comparing any two win rates.** `terminal_pct2` (fixed ±2% terminal) and `path_barrier` (path-based MFE) are not comparable — same calendar window, 41–44% vs 88–91%, and the gap is almost entirely the label.
- **Check `signal_source` before joining `signal_outcomes`.** Three writers share that table.
- **Decompose a "% of rows affected" figure by liquidity before believing it.** A defect reading 42% of rows read ~100% of the *tradeable* slice.
- **Judge any datasource by dates PER SYMBOL and by its DENSE span, never by raw `min(date)`/`count(DISTINCT date)` over the whole table.** Both have misled this repo — a table can report years of span while being 4-5 rows per symbol, or "5 years" while dense coverage only starts 2 years in. Run both: `SELECT min(n), median(n), max(n) FROM (SELECT symbol, count(DISTINCT date) n FROM t GROUP BY 1)` and `SELECT extract(year FROM date), count(DISTINCT date) FROM t GROUP BY 1 ORDER BY 1`. Full incident: `docs/measurement-history.md`.
- **Grade every candidate factor against BOTH tails**, not just AUC-vs-winners — an AUC computed only against winners cannot tell "predicts winners" from "predicts volatility" (this codebase has been fooled by that exact statistic twice; full writeup in history). Report three numbers: AUC vs the winning tail, AUC vs the losing tail, AUC of one tail against the other.

## `win_probability`'s "trained on a narrow population, served universe-wide" claim does NOT hold — checked live 2026-08-22, not assumed

`docs/ACCURACY_OVERHAUL_PROMPT.md`'s W2 claimed `ml_ensemble.load_training_data()` trains on
`P(win | the technical scanner already fired)` — a narrow, pattern-matched population — while
`scoring_engine.py`'s `win_prob_map` applies the resulting `win_probability` **universe-wide**
(any `technical_signals` row scored in the last day), and proposed narrowing serving to match.

**The serving-side half is real and confirmed**: on the latest scored date (2026-08-21), 2,196
symbols carry a non-null `win_probability`, and of those only 397 (18%) have `signals_json IS NOT
NULL` (an actual technical-scanner pattern match) — the remaining 1,799 (82%) are grid rows from
`backfill_technical_features.py --full-today`, which score every liquid symbol daily regardless of
whether any pattern fired (the `signals_json IS NOT NULL` filter was deliberately removed from
`load_pending_signals()` on 2026-07-18 for exactly this reason — see `ml_ensemble.py`'s own
comment there).

**The training-side half of the claim is FALSE, checked directly rather than assumed.** The
`triple_barrier` label's real eligibility gate is `signal_excursions.tb_label IS NOT NULL`, joined
on `(symbol, signal_date)` — not `signals_json`. Measured on three matured dates (mature = the
label's horizon has had time to resolve):

| date | scored (`win_probability` not null) | pattern-fired (`signals_json` not null) | has `tb_label` |
|---|---|---|---|
| 2026-07-28 (25d back, fully matured) | 7,496 | 7 (0.1%) | 7,484 (**99.8%**) |
| 2026-08-04 (18d back) | 3,607 | 39 (1.1%) | 3,508 (**97.3%**) |
| 2026-08-10 (12d back, still maturing) | 2,198 | 354 (16.1%) | 1,652 (75.2%, rising as horizons resolve) |

`outcome_resolver.py`'s pending-signal query (which ultimately populates `signal_outcomes`, the
`so.signal_source='technical'` table `load_training_data()` filters on) has **no filter on
`signals_json`** either — it resolves outcomes for every `technical_signals` row, grid rows
included. So on any date old enough for its labels to have matured, the training-eligible
population is **already ~97-99.8% of the served population**, not a narrow pattern-fired subset.
Training and serving already draw from essentially the same universe; the 2026-07-18 grid-ensurer
fix widened both sides together (serving directly, training indirectly via `outcome_resolver`
having never filtered on `signals_json` to begin with).

**Consequence: W2's proposed "Option B" (narrow `scoring_engine.py`'s `win_prob_map` to only
pattern-fired symbols) would be a regression, not a fix** — it would artificially cut real,
already-aligned coverage (the 82% grid-scored population) down to the 18% pattern-fired slice, to
correct a population mismatch that does not currently exist. **Not implemented, on this evidence.**
No `factor_backtest.py` run applies (this is a population-coverage question, not a factor/score
change) — the applicable measurement is the table above, taken from live production.

The one real, still-open question this surfaces: `win_probability`'s own measured edge (see the
dedicated section below — real IC, AUC never clears 0.55 on the terminal-return grading, though it
clears `USABLE` against its own native `path_barrier` label) was graded on whatever population
happened to be scored on the sampled dates, without separating "grid row" from "pattern-fired
row" as a control variable. Given the near-universal `tb_label` coverage above, that grading is
probably not confounded by population mismatch — but nobody has explicitly re-run the
`factor_edge.py` grade split by `signals_json IS NOT NULL` vs `NULL` to confirm the two
sub-populations grade the same way. Flagged, not measured.

## Known state of the edge (as measured, not assumed)

`unified_score` 5d rank IC was long quoted here as ≈ 0.0001 (t=0.02); **re-measured live 2026-08-27 it is +0.017 over 42 dates** (see the full re-measurement section above). Still `no edge` and nowhere near tradeable — but stop quoting 0.0001 as a re-confirmed figure; "indistinguishable from zero" is now the weaker of the two readings. Short-horizon momentum is negative at three horizons. Bullish screener consensus is significantly negative (t=−2.36), and screener sentiment labels are themselves inverted (bullish minus bearish = −0.11pp, t=−4.61) because they're keyword-classified off the screener name, never validated against an outcome. `insider_net` re-runs mildly positive but not significant (t=1.73, see banner); `delivery_spike`, `ticket_size` are null-to-negative. No individual screener (0 of 552 tested) survives FDR or Bonferroni. The common bullish setups (Gap Up ≥2%, breakout>20d-high, volume shocker) are inverted at 1-day. **The "Gap Down is the one significantly positive setup" line here was retracted 2026-08-13** — it was a same-day descriptive screener-membership reading, not a tradeable one (see the "Screeners are DESCRIPTIVE, not predictive" finding in `measurement-history.md`); reconstructed from price and run through the real turnover/cost-aware harness (`factor_backtest.py --factor gap_down`), it is significantly NEGATIVE net of costs at every rebalance tested (21d t=−3.54, 5d t=−9.0), same magnitude and sign as `gap_up` (21d t=−3.55) — both directions are a turnover trap (~90-93% one-way turnover every period; almost no persistence in which names gapped) rather than an edge in either direction. See the "already tested" table. Sector-neutralising a factor destroys its edge here (opposite of the published US result) — see the "already tested" table. FnO/positioning factors (long/short buildup) cannot be reconstructed at all — no fetcher on this platform captures per-stock futures OI.

**Consequence: reweighting the existing engines is not a fix.** There is no incumbent factor to beat — see the banner above. Combining reduced performance in every case tested (12-1 alone +0.86% vs +2 exclusions −1.25%; long-only +0.86% vs long/short +0.49%; the 8-engine blend at IC 0.0001).

### Grading the live signals directly (2026-08-12) — no significant directional edge either way

Everything above grades *factors*. This grades what the platform actually emitted: entry at the
`signal_date` open, restricted to signals provably written before that open, `is_suspect`
filtered, ≥₹1cr ADT, **per-date then averaged**. Signed return = realized return × direction, so
negative means the call was backwards.

**Anchor the provenance filter on `created_at`, NOT `signal_generated_at`.** Until the fix in
migration `1786920000000`, `signal_generated_at` was refreshed on every re-run and is a
last-seen time, not a generation time (see `recurring-bugs.md`).

| Horizon | Signals | Dates | Per-date signed return | t | Win rate |
|---|---|---|---|---|---|
| 1d | 1,569 | 17 | −0.64% | −1.28 | 42.8% |
| 5d | 961 | 14 | −0.63% | −1.25 | 46.7% |
| 21d | 882 | 9 | −3.05% | −2.40 | 40.0% |

**Only the 21d row is significant, and it does not survive a 3-horizon correction.** By source at
21d the sign is not shared: `AI` −4.67% (34% win) against `TECHNICAL` **+0.94%** (50% win) — the
negative aggregate is the AI path, not the technical scanner.

⚠ **A previous version of this section reported h=1 at −0.84%, t=−3.44, and called the live
signals "significantly wrong-way". That was wrong and is retracted.** It anchored on
`signal_generated_at`, which admitted only the 2.4% of rows that had never been re-run — a
biased slice, not a random one. Re-anchored on `created_at` the sample grows 7.5× (1,320 → 9,931
rows; 356 → 1,569 tradeable at h=1) and the t-stat collapses from −3.44 to −1.28. This is the
"dramatic number from a small filtered subsample" failure the panel spec exists to prevent, and
it was produced by this repo's own review process on the first run — check what your provenance
filter is actually selecting before believing the result it gives you.

Recall, same method: **1 of 110 top-10 daily gainers flagged bullish pre-market, against ~5.2
expected by chance** (Σ top_n × signals/universe). At or below chance, and far too thin to
separate skill from noise.

Re-measured weekly by the `signal-accuracy-review-weekly` scheduled task.

### Weekly re-measurement, 2026-08-22 — h=21 significance did not reproduce; `technical` needs a next-session entry, not same-day

Same method, `created_at` anchor, window widened to 2026-07-01→2026-08-20 to get more dates
(20/19/12 vs the original 17/14/9):

| Horizon | Signals | Dates | Per-date signed return | t | Win rate |
|---|---|---|---|---|---|
| 1d | 6,430 | 20 | −0.49% | −1.16 | 43.7% |
| 5d | 6,246 | 19 | −0.40% | −1.03 | 45.1% |
| 21d | 931 | 12 | −0.44% | **−0.43** | 42.6% |

**The 21d row was the one significant reading in the 08-12 baseline (t=−2.40) and it did not
reproduce — same shape as this file's own `insider_net` non-reproduction**, diluting toward null
as more dates accumulated (9→12) rather than confirming. Nothing here is significant at any
horizon; direction is still mildly negative across the board, consistent with "no edge either
way," not a reversal.

**A real methodology gap, not a code bug, found while tracing why `signal_source='technical'`
(the largest, steadiest source, ~2,400 rows/day) contributes almost nothing to the table above.**
`technical_analysis_engine.py` stamps `signal_date` via `logical_write_floor()` — the date of the
session it just analyzed, correctly, by design (see the docstring at `as_of.py:152`). Since the
job runs POST-CLOSE the same day (`ml-daily-ops`'s batch, `created_at` consistently ~12:30-14:00
UTC / 18:00-19:30 IST), a `technical` row's `signal_date` is the day it DESCRIBES, not a forecast
for that day — it only becomes tradeable at the NEXT session's open. Grading it with this
section's own convention (entry at `signal_date`'s own open, filtered to `created_at` before that
open) is therefore not a bug in the filter — it's correctly excluding rows that were never
knowable before that open. It just means `technical` currently reads as ~0 pre-market-gradeable
rows on 5 of the last 6 trading days (08-14, 17, 18, 19, 21 all had **zero** `technical` rows with
`created_at` before 03:45 UTC; only 08-20 had any, and that was `technical_scan`, a different
writer). The 08-11 to 08-13 window that dominates the 08-12 baseline was written unusually early
(some rows `created_at` the prior evening) — that window is the anomaly, not the norm; steady
state is same-day-afternoon, post-close.

**Re-graded `technical`'s own Bullish/Bearish call with the correct entry (next session's open,
not `signal_date`'s own open) — 12 dates, 2026-08-03→08-19, ~1,500-1,600 signals/day:**

| Horizon | Signals | Dates | Per-date signed return | t | Win rate |
|---|---|---|---|---|---|
| 1d (next-open→close) | 18,855 | 12 | +0.11% | **+2.13** | 48-53%, ~coin flip |
| 5d | 12,521 | 8 (overlapping) | +0.38% | +5.21 | not computed |

**Do not read this as a discovered edge yet.** Win rate sits right at 48-53% on every one of the
12 dates — a real directional edge should show up in win rate, not just mean magnitude, so this
reads as a few large winners pulling the mean rather than skill (the same "measures volatility,
not direction" caution this file applies elsewhere). 12 dates is under this file's own
`MIN_DATES_RELIABLE=20` bar, and t=2.13 on a single un-corrected test is not strong given how many
factors in this file have failed to reproduce at similar or better t-stats (`insider_net` t=2.05
did not reproduce). The 5d reading (t=5.21, 8 dates) is heavily overlapping-window and should be
distrusted more, not less, per this file's own standing caution on overlapping observations. A
crude recall check on the same corrected convention: of 130 top-10-daily-gainer slots
(08-04→08-20, liquid, non-suspect), 87 (67%) had been flagged Bullish by `technical` the prior
close, against a chance expectation of ~70 (54%) — a modest lift, consistent with the weak but
real t=+2.13, not a strong signal. **Action: re-run this exact next-session-entry grading for
`technical` once ~20+ dates accumulate under the corrected convention (~2026-09 given the current
daily cadence) before deciding whether it's worth anything.** Any future review of
`signal_source='technical'` should use next-session entry, not `signal_date`'s own open — the
existing convention above (entry at the signal's own `signal_date` open) remains correct for
`AI`/`screener`/`technical_scan`, which write pre-market or intraday and are actionable same-day.

**Separate finding on `unified-ranker-daily`'s timing — flagged as "still stuck" when this section
was first written, then traced further and found to be RESOLVED, not open.** The first version of
this paragraph read `unified_recommendations_history`'s `MIN(generated_at)` per `computed_at` and
saw every date 08-14 through 08-21 landing after the 03:45 UTC cutoff (08-18 03:56, 08-19 07:47,
08-20 04:31, 08-21 04:26 UTC), and concluded the scheduled 02:00 UTC run was chronically late.
**That conclusion doesn't survive checking the actual job runs.** `job_run_history` (added
2026-08-22, so it only covers the tail of this window) shows the scheduled run landing well inside
the pre-market cutoff on 3 of the 4 days checked: 08-24 first run 02:02:07 UTC (success), 08-26
02:01:28 UTC (success), 08-27 02:02:06 UTC (success) — comfortably before 03:45 UTC every time.
08-25 is a real, different incident: 10 failed runs starting at the scheduled 02:01:35 UTC, then
one success at 21:07 UTC (post-close) — a same-day retry-then-recover, not a drift. **The `MIN()`
read was misleading, not wrong on its face**: because `computed_at` values can be written by more
than one run over time (a stale early attempt and a later corrected one can both land on the same
`computed_at`), `MIN(generated_at)` can surface an OLD run's timestamp for a date that was, in
fact, also served on time by a later, unrelated run — it answers "the earliest anything was ever
written for this date," not "did today's scheduled run land on time." **Net: no evidence the
02:00 UTC schedule itself is broken or drifting** — the 2-pre-market-date stall this file's
remediation plan flagged is a real, separate constraint (see "The canonical ranker is not
gradeable yet" below), but it is not caused by the run consistently missing its own schedule.
Query `job_run_history` (not `unified_recommendations_history`'s `MIN`) for any future check of
this job's timing — it didn't exist before 2026-08-22, which is why the original read had to use
the misleading proxy.

**Also found, incidental to this review — and its "10 leaked schemas, worth a DROP SCHEMA sweep"
conclusion was WRONG, corrected here after the fact.** An `information_schema.columns` query
without a `table_schema` filter for `job_heartbeat` returned rows from 11 schemas at the time
(`public` plus 10 `pytest_*`/`vitest_*`), read against `recurring-bugs.md`'s 2026-08-18
"leaked throwaway test schema" entry (2 leftovers then) as evidence of unbounded growth. **What
this section missed: `docs/audit-findings.md` AF-20260827-07 already found and dropped 17 of
these (down to 0), and AF-20260827-13 the same day found that dropping schemas by name pattern
alone — without cross-checking `pg_stat_activity` — corrupted a live pytest run mid-execution.**
`purge_orphan_schemas()` (`pg_test_support.py`) was hardened through two further iterations after
that (a relation-lock check, then a session advisory-lock check once the relation-lock check
itself proved insufficient). Re-checked live before proposing any action: none of the original 10
schema names still exist; the current count is 2, and both were queried within the prior ~20
minutes by this session's own running pytest suite — legitimately in use, not orphaned. **Do not
re-propose a DROP SCHEMA sweep from an `information_schema` name-pattern count alone** — cross-
check `pg_stat_activity` first (AF-13's own lesson), and use `purge_orphan_schemas()` rather than
a hand-rolled drop.

### Weekly re-measurement, 2026-12-21 — ranking gradeable on 86 sessions; penalty-made Sells carry no direction

Script, output and full tables: `research/out/signal-accuracy-weekly-20261221/`. Entry is the first open after `created_at`; the
08-12 rule (created before the signal date's own open) now selects only 2 dates, so these are not a continuation of that series.
Gross, per date, Rs 1 cr floor. About 30 readings, uncorrected.

- One-session excess over the universe: `technical` +0.07% (25 dates from 2026-11-13, p 0.011), `technical_scan` +0.08% (87 dates, p 0.029),
  `screener` +0.16% (87 dates, p 0.041). All are below a round trip. 21-session readings have at most 3.2 effective dates.
- Published Buys, open to close: -0.06% against -0.17% for all names (86 dates, excess p 0.003); their own return is not distinguishable from zero (p 0.5) and negative after costs. Top-10 daily gainers rated Buy: 9.1%
  against 11.4% by chance; rated Sell: 23.1% against 19.7%.
- Sell labels since 2026-11-06 (29 dates, Rs 5 cr): those made by a risk penalty from a Hold or Buy score have an excess of 0.00% open to
  close and -0.02% at 5 sessions, and are over-represented in both top-10 gainers (61 against 40.5) and losers (58 against 40.5).
  Sells from the blend itself: -0.11% and -0.92% (5 effective dates). Chosen after seeing the misses: evidence for AF-20261030-05, not a verdict.

### The canonical ranker is not gradeable yet — and the clock started 2026-08-12

`unified_recommendations` holds 37 distinct `computed_at` dates and **exactly one** is provably
pre-market (2026-08-12, generated 03:00 UTC). `generated_at` was only populated from 2026-08-10,
and the 08-10 (18:23 UTC) and 08-11 (20:02 UTC) batches were both generated *after* that day's
close. The cause was not missing data: the table is keyed `(symbol, computed_at)` on a bare DATE,
so **every re-run overwrote the previous run's ranking**.

Fixed 2026-08-12 by `unified_recommendations_history` (migration `1786940000000`), an append-only
snapshot keyed `(symbol, generated_at)` written by `unified_ranker.py` alongside its upsert. Every
run is now preserved; the 3 runs that had a `generated_at` were seeded into it (6,591 rows).

**Consequence for anyone reading this: do not quote a ranker accuracy number yet.** Grade against
`unified_recommendations_history` filtered to `generated_at < computed_at 03:45 UTC`, and expect
~30 pre-market dates to be needed before a t-stat means anything. That is a calendar constraint —
roughly six trading weeks from 2026-08-12 — not an engineering one. Anything computed from the
live `unified_recommendations` table alone is grading a post-close re-run against its own day.

**First real grading pass, 2026-08-13 (n=2 dates: 2026-08-12, 2026-08-13 — do not treat any of this
as significant, it's a preview of the method, not a verdict).** Every non-Hold pre-market call
joined to same-session realized return, liquidity ≥₹1cr ADT, `is_suspect` excluded, per-date:

| Date (market direction) | Buy n / win% / avg | Sell n / win% / avg | Strong Sell n / win% / avg |
|---|---|---|---|
| 2026-08-12 (down day, Hold avg -0.24%) | 10 / 50% / +0.06% | 147 / 66.7% / **-0.45%** | 33 / 57.6% / **+0.26%** (wrong-direction avg) |
| 2026-08-13 (up day, Hold avg +0.30%) | 11 / 54.5% / +0.22% | 142 / 45.8% / **+0.39%** (wrong-direction avg) | 33 / 42.4% / **+0.66%** (wrong-direction avg) |

Two things stand out even at n=2: (1) the Sell bucket's win rate flips with the day's overall
market direction (66.7% on a down day, 45.8% on an up day) — consistent with the standing
zero-IC finding, i.e. it looks like beta exposure to that day's broad tape, not stock-specific
skill; (2) **Strong Sell (S_ELITE) underperforms plain Sell (A_HIGH) on BOTH dates** — the
opposite of what conviction should mean. Traced, not guessed: this is NOT a recurrence of the
2026-08-10 conviction-ladder-direction bug (`_directional_strength`/`_conviction` in
`unified_ranker.py` are still correct — verified by reading the code). It traces instead to
`recurring-bugs.md`'s newly-added neutral-tag-as-bearish bug in `scoring_engine.py`: the most
extreme (near-0) `unified_score`s concentrate in illiquid/thin-coverage names whose `stock_scores`
component is artificially floored by miscounted neutral screener tags, not by genuine bearish
evidence — extremity of a corrupted score doesn't predict direction. Top-15
gainers/losers cross-check (see `recurring-bugs.md` for the traced misses): of 4 non-Hold calls
on real double-digit movers, 2 correct (KERNEX Sell -9.08%, RMC Sell -11.52%) and 2 wrong-direction
at high conviction (PNGSREVA Strong Sell/S_ELITE +10.77%, MOREPENLAB Sell/A_HIGH +10.11% — the
latter directly traced to the neutral-tag bug, `quant_scores` had it at Strong Buy/85.4 the same
day). 3 real movers had no `unified_recommendations` row at all (TIIL, SENCO, SGIL) — not traced
further this pass. n=2 dates is far too thin to draw a verdict; re-check once ~30 pre-market dates
accumulate per the calendar constraint above.

**A second, unrelated `scoring_engine.py` touch same day (2026-08-13) is explicitly NOT a scoring
change and doesn't need a `factor_backtest.py` run.** `_log_recommendations`'s batched price/ATR
lookup wrapped `quant_scores.rank_composite` in a bogus `ORDER BY qs.date DESC LIMIT 1`
(`quant_scores` has no `date` column — see `recurring-bugs.md`'s "column referenced in SQL that
doesn't exist" entry, third occurrence). Because it's a single 5-column `SELECT`, the resulting
`UndefinedColumn` error aborted the whole statement, silently nulling `entry_price`/`target_1-3`/
`stop_loss`/`news_sentiment_score`/`quant_score` for every `recommendation_log` row from
`scoring_engine` — a **data-completeness bug in a downstream logging table, not a change to any
score, weight, or classification formula**. `factor_backtest.py` tests price-panel factor edge
(momentum, value, etc.) and has no code path that reads `recommendation_log`'s enrichment columns
at all, so running it here would measure something unconnected to the diff — the kind of
evidence-shaped-but-meaningless artifact `recurring-bugs.md`'s "fabricated backtest" entry warns
about, not genuine verification. The real, applicable measurement is a direct before/after
population count, done live 2026-08-13: `recommendation_log` rows for the day went from 0/1,584
to **1,492/1,584 (94%) with `entry_price`/`quant_score` populated** after the fix and a live
`process_scoring()` re-run. No factor's measured edge in this file changed as a result of this fix.

**A `unified_ranker.py` touch (2026-08-14, cross-writer-collision-audit) is the same shape:
explicitly NOT a scoring change, no `factor_backtest.py` run warranted.** `seed_screener_catalog()`
wrote `row['source']` into `screener_catalog` verbatim from `screener_scoring_v2.csv`, uncontrolled
case — other writers of the same table (`screener_catalog_enricher.py`, `trendlyne_screener_
discovery.py`) already normalize to lowercase, and `screener_catalog`'s PK is `(screener_id,
source)`, so a differently-cased reseed could silently create a second row for a screener that
already existed, rather than the `ON CONFLICT` upsert hitting the same row. Changed to
`.strip().lower()` to match the existing convention. **Traced, not assumed, that this cannot
currently affect any live score:** `seed_screener_catalog()` only runs when `SELECT COUNT(*) FROM
screener_catalog` is 0 (`unified_ranker.py:1933-1934`); live-checked 2026-08-14, the table holds
2,539 rows, so this function is dormant in production today and the fix has zero live effect —
it only prevents the casing-duplicate bug on a future reseed-from-empty. Separately, every
downstream reader of `screener_catalog.source` in this same file already matches case-insensitively
(`LOWER(sc.source) = 'trendlyne'` etc., lines 1257-1260), so even when this function last ran, the
write-time casing didn't change which rows a query matched — only whether a reseed correctly
upserted onto an existing row versus silently duplicating it. `factor_backtest.py` has no code
path that reads `screener_catalog` at all (it operates on the price panel), so running it would
measure something unconnected to this diff, same reasoning as the `_log_recommendations` entry
above.

**A fourth `unified_ranker.py` touch (2026-08-16, `_get_unified_signals_latest_map`) is NOT a
scoring change either — it widened a direction filter, and the widening was measured before it
was made, not after.** The method's fallback query read `WHERE signal_type = 'BUY'`. Its own
comment explains why a filter is needed: `_get_entry_targets` only ever attaches this result to
a long-entry-style setup, so a short row's inverted stop/target would manufacture a nonsense
plan. That property is about **direction**, not about the literal string `'BUY'` — and
`unified_signals` has no single `signal_type` vocabulary (`technical_analysis_engine.py`, the
largest writer, spells a long `'Bullish'`; see `recurring-bugs.md`'s enum-vocabulary entries).
The filter was therefore excluding the biggest source of valid long rows.

**Widened to `IN ('BUY', 'Bullish')` only after checking the geometry empirically**, by counting
rows on where the target sits relative to the stop:

| signal_type | rows | long-style | short-style |
|---|---|---|---|
| `BUY` | 33,772 | 32,512 | **0** |
| `Bullish` | 13,192 | **13,192** | **0** |
| `Bearish` | 11,211 | 1,705 | 9,496 |
| `SELL` | 451 | 0 | 451 |

`Bullish` is exactly as safe as `BUY` — 100% long-style, no exceptions. **`Bearish` is
deliberately NOT included**: 15% of its rows carry long-style geometry, so it fails the very
test `Bullish` passes, and adding it would be the exact bug the original filter existed to
prevent. Measured coverage effect: symbols with a usable row in this fallback tier go
**2,335 → 2,393**.

**`factor_backtest.py` was deliberately NOT run, for the same reason as the three entries
below.** No score, weight, threshold or classification is touched — this changes which
`entry_price`/`target`/`stop_loss` values enrich a recommendation, and `factor_backtest.py`
operates on the price panel with no code path reading `unified_signals`' levels at all. Running
it would measure something unconnected to the diff, the "evidence-shaped but meaningless
artifact" `recurring-bugs.md` warns about. The applicable measurement is the geometry table
above, taken from live production. **Unrelated finding worth its own look, recorded here so it
is not lost: those 1,705 long-style `Bearish` rows are an internal inconsistency in
`technical_analysis_engine.py`'s own output** (its `Bearish` branch calls
`compute_atr_barriers(..., 'short')`, which cannot produce a target above the stop) — not
traced further this pass.

**A third `unified_ranker.py` touch (2026-08-15, `_next_generated_at`) is again NOT a scoring
change — but unlike the two above it fixed a real, silent evidence-loss bug, so read this one.**
`run()` stamped `generated_at = datetime.now(timezone.utc)`. That reads the SYSTEM CLOCK TICK,
not the microseconds its ISO output implies: measured on this machine,
`time.get_clock_info('time').resolution` is **0.015625 s** and 2,000 back-to-back
`datetime.now(timezone.utc)` calls returned **exactly one distinct value**. Since
`unified_recommendations_history` is `PRIMARY KEY (symbol, generated_at)` with
`ON CONFLICT DO NOTHING`, two runs completing inside one 15.6 ms tick share a timestamp and the
**second run's entire snapshot is silently discarded** — no error, no warning, no row-count
change. That is the exact evidence loss this table was created to prevent (see "The canonical
ranker is not gradeable yet" above: re-runs overwriting each other left exactly ONE provably
pre-market date). Fixed by making the stamp strictly increasing within a process (bump 1µs on
collision), which keeps it a true wall-clock value — it must stay one, because the pre-market
provenance filter depends on it. **No score, weight, threshold or classification is touched, so
`factor_backtest.py` measures nothing connected to this diff**; the applicable verification is
the direct one, done: the previously-"flaky"
`test_history_snapshot_is_append_only_across_reruns` now passes under the exact condition that
deterministically failed it (full suite + one added test file), and two new negative-controlled
tests in `test_sql_translate.py` fail against the bare `datetime.now()` form. **Production
exposure is smaller than dev's but not zero** — Linux has ~1 ns clock resolution, so the live
pm2 ranker is unlikely to have lost snapshots this way; the defect was that a snapshot table's
uniqueness guarantee rested on the host's clock granularity at all. Worth re-reading if a future
grading pass finds fewer `generated_at` values than there were runs.

## Already tested — do not re-run without a reason

Each of these was measured on the 5-year price panel with the spec above. Re-testing them costs days and returns the same answer. If you think one deserves another look, state what changed (more history, a different horizon, a different construction) before spending the time. Full derivation for any row: `docs/measurement-history.md`.

| Factor | Result | Verdict |
|---|---|---|
| `momentum_12_1` | +0.53%/mo, t=1.10 (post-fix) | not significant |
| `value_book_to_price` | +0.78%/mo, t=1.99 (post-fix) | not significant; vendor history may be retrospectively restated |
| `insider_net` | net excess +0.29%/period, t=1.73 (re-run 2026-08-12, superseding the earlier +0.48%/t=2.05 which did not reproduce) | not significant |
| `momentum_21d` / `63d` / `reversal_21d` | negative, t up to −3.96 | dead |
| `high_vol` / `low_vol` | both negative (−1.21, −1.66) | **both tails lose**; the middle outperforms |
| `delivery_spike` / `delivery_trend` | t=−1.08 / −1.43 | dead |
| **`delivery_pct` (raw level, NOT the derived spike/trend above)** | quintile spread +0.19pp/day, t=+7.82 — but **long-only top-50 net excess −1.04%/period at 21d/25bps and −0.15%/period at 5d/15bps, t=−1.48 both** | **dead as a long-only factor** despite a real directional signal in the spread |
| `ticket_size` (institutional proxy) | −0.67%, t=−2.36 | significantly **inverted** |
| `smart_money` (`unified_ranker.py`'s live insider+block-deal+institutional-deal composite input, flat 0.05 weight, stored as `unified_recommendations.smart_money_score`) | **CORRECTED 2026-08-18 — the "never backtested" line below was stale.** `queues.ts`'s `factor_edge.py --table unified_recommendations --scores ...,smart_money_score,...` job (the "same discipline applied to our OWN 8 unified_ranker.py engines" step) already runs on schedule and DOES cover it — checked live: latest run `2026-08-17T19:05:22`, rank_ic=+0.0671, hit_auc=0.5087, n=275, **but only 1 distinct date**, verdict `LOW-DATA`. | **not unmeasured — genuinely too thin to verdict yet**, same calendar-constraint shape as `screener_breadth`/`earnings_beat_*` elsewhere in this file, not an engineering gap. `load_engine_edge_verdicts()` already reads this table and would apply an `ENGINE_EDGE_SHRINK` (0.5x) to `smart_money`'s weight the moment it clears `LOW-DATA` with a negative verdict — the infrastructure to act on a real result already exists and is live (gated behind `engine_edge_adjustment_enabled`, currently off by default). Re-check `factor_edge_history WHERE score_col='smart_money_score'` for a `dates` count once ~15-20+ has accumulated; until then the closest measured analogue, `ticket_size`, is significantly inverted (row above) and is the better prior. Original incident context, still accurate: a 2026-08-12 incoming commit fabricated a "Sharpe 1.38 / 64.5% win rate" backtest for a "Smart Money Veto" concept that does not exist in the live ranker and was deleted, not evidence of anything. **Separately, a real (non-fabricated) "Smart Money Override" DID land in the live ranker the same day (`ae3e369`)** — bypassed the significantly-negative `high_vol` veto (t=−6.09, see banner) for any symbol scoring `sm_score>=80` on this same input, zero test coverage, zero backtest. Live exposure quantified 2026-08-12: 21 real symbols cleared the threshold via the institutional-deal-signals channel alone in the trailing 14 days. Reverted same day (`unified_ranker.py:2077`) — re-add only once `smart_money_score`'s own `factor_edge_history` verdict clears `LOW-DATA` and is positive. |
| screener bullish consensus | IC −0.027, t=−2.36 | significantly negative; cleaning the labels made it *more* negative |
| `screener_breadth` (multi-screener persistence — count of independent screeners currently flagging a name, sentiment-agnostic) | 5d/15bps top-50: −0.11%/period, t=−0.45; top-25/0bps: −0.23%, t=−0.73. Both **negative point estimates**, both far from significant. 21d gives 1 period (uninterpretable, disregarded). | **not significant, and low-power** (only 9 periods — `screener_appearances` spans just ~2.5 months). No evidence of edge; also no evidence it's dead the way the negative-and-significant rows above are. Re-test only once the table has enough history for a real 21d-rebalance read (needs ~12+ months). See `_add_screener_breadth` in `factor_backtest.py` for the construction. |
| **every individual screener** (1,563, one at a time) | **0 survive FDR or Bonferroni** | population direction is negative, sentiment labels inverted |
| 3 named "upcoming/recent results" screeners (`upcoming-results-with-rising-delivery-volumes`, `results-in-the-last-two-days-with-yoy-and-qoq-net-profit-growth`, `potential-outperformers:-...-in-the-previous-quarter`) — tested 2026-08-13 after a user question about whether KERNEX's pre-results move was flagged by any of these | 5d excess-vs-liquid-universe, per-date then averaged, winsorized, `is_suspect` excluded, ≥₹1cr ADT, computed fresh from `screener_appearances` × `stock_ohlcv` (not the platform's own `screener_reliability`/`screener_performance_v2` tables, which are a proxy and were not trusted blindly — see below): rising-delivery +0.83%/period t=1.76 (15/23 dates won); net-profit-growth +0.01%/period t=0.02 (11/21); potential-outperformers +0.34%/period t=0.59 (15/27). | **not significant, any of the three** — none clears a single-test bar (max t=1.76), let alone a 3-way correction. All three point estimates are positive but weak; no evidence of edge, and (same caveat as `screener_breadth`) too few dates (21-27, `screener_appearances`' full ~2.5-month history) to rule dead either. 20d horizon has almost no resolved observations yet (recent appearances haven't aged 20 sessions) — not measurable, same constraint as `screener_breadth`. **The platform's own precomputed `screener_reliability`/`screener_performance_v2` reported `win_rate_5d=1.0`/`wr_10d=1.0` for rising-delivery** — did not survive contact with a from-scratch measurement (65% of dates positive, not 100%); almost certainly a thin-denominator artifact on the internal table, not a genuine signal — another instance of not trusting this platform's own self-reported reliability score over a direct measurement. |
| **`feature_store`** (23 candidate technical/fundamental/news columns not already in `FACTORS`, wired into `factor_backtest.py` via `_add_feature_store`/`FEATURE_STORE_FACTORS`, 5d/15bps top-50, live re-run 2026-08-12 against Postgres) | **14 of 23 clear a 23-factor Bonferroni (\|t\|≳3.15) — all 14 negative.** Worst: `stoch_d` t=−9.28, `williams_r` t=−9.02, `stoch_k` t=−9.00, `cci` t=−7.57, `di_plus` t=−7.34, `dist_sma20_pct` t=−6.40, `vwap_dist_pct` t=−5.78, `volume_ratio_20d` t=−5.75, `obv_slope` t=−4.98, `atr_pct` t=−4.81, `volume_ratio_5d` t=−4.71, `macd_hist` t=−3.92, `mtf_alignment_score` t=−3.38, `bb_width` t=−3.15. Not significant either way: `di_minus` (+1.34 — does **not** reproduce the 2026-08-11 ad hoc IC test's t=+7.70), `adx`, `dist_sma200_pct`, `debt_to_equity`, `roe`, `op_margins`, `piotroski_f`, `news_sentiment_score`, `news_impact_count`. **`rev_growth`/`eps_growth` are 100% NULL** (never written by `feature_engineering.py`) — dead schema, same shape as the known `pcr_oi`/`pcr_vol` NULL pair. | **no new factor; every clean-trend/overbought/high-volume reading is inverted — reconfirms the platform's dominant 5d mean-reversion finding, this time via the full turnover/cost-aware portfolio harness rather than a raw IC.** `feature_store` no longer belongs on any "untested" list. |
| news sentiment | same-day +0.13 IC, next-day −0.03 | real but not tradeable — the move is over by the first entry you can take |
| `near_52w_high`, `low_beta`, `low_idio_vol` | insignificant | US-published factors that did not transfer |
| `low_max_ret` (lottery demand) | t=−3.12 | significantly **inverted** vs the published result |
| intraday (23 days, 256 configs) | best net at 15bps = −0.004% | edge exists in sign, smaller than costs |
| **`mojo_indigraph`** (MarketsMojo's own composite bullish/bearish call) | −0.08 to −0.14%/period, t=−0.15 to −1.26 | **no edge** — a vendor's standing directional call is not better than this platform's own |
| **sector-neutral (industry-relative) value & momentum** | **every one worse than its raw parent; B/P +0.82→+0.46%/mo, t 2.08→1.12** | **rejected** — confound (smaller universe) ruled out with a registered control |
| `gap_down` (reconstructed from price, top-50/25bps/21d rebal.) | net excess −1.33%/period, t=−3.54, 1/6 years positive; at 5d/15bps: −0.73%/period, t=−9.0, 0/6 years | **significantly negative net of costs** — ~90-93% one-way turnover every rebalance (gap-movers barely persist) drives 5.6-13.7%/yr cost drag that eats the gross edge. Supersedes the "Gap Down is the one positive setup" screener-membership reading (same-day descriptive, not tradeable — see `measurement-history.md`) |
| `gap_up` (same construction, control) | net excess −1.45%/period, t=−3.55, 0/6 years positive | **significantly negative net of costs**, same magnitude/sign as `gap_down` — both directions are a turnover trap, not an edge either way |
| **`earnings_beat_yoy`/`earnings_beat_qoq`** (PEAD-style post-earnings drift, `earnings_category_yoy`/`_qoq` from `mc_earnings_fetcher.py`'s `_backfill_rapid_features`, BP=+2/PT=+1/LR=0/WP=-1/NT=-2, wired into `factor_backtest.py` 2026-08-13) | 21d rebalance: **0 completed periods** — no result, insufficient runway. 5d/top-50/15bps (the shortest feasible horizon): 3 periods (0.06 years), net excess −0.78%/period, t=−1.79. | **NOT significant, and severely underpowered** — 3 periods is worse than `screener_breadth`'s already-flagged-as-low-power 9. Calendar-constrained: `earnings_category_yoy` has only 19 trading days of real depth (2026-07-20→2026-08-13) — the column is a recent addition, not deep history. Re-test only once it has ~12+ months, same bar as `screener_breadth`. **⚠ CORRECTED 2026-08-20 — the line below calling `pead_model.py` dead was wrong and stale, and its own inputs have since (or already did) populate for real.** Checked live: `eps_growth_yoy`/`eps_growth_qoq` are populated on 2,483/2,522 rows in the last 14 days alone (not 0), and `pead_score` itself has real depth — 34,756 rows / 1,673 symbols / **37 dates** (2026-06-30→08-19), ~1,655-1,661 symbols on most weekdays. Graded properly via `factor_edge.py` rather than left unmeasured: 1d IC +0.029/AUC 0.505, 5d IC +0.026/AUC 0.517, 10d IC +0.027/AUC 0.521, 21d IC +0.027/AUC 0.520 (LOW-DATA, 16 dates) — **no edge at any horizon**, but a real, well-powered, honestly-measured null, not a dead/never-runs claim. Separately confirmed `pead_score` has **zero downstream readers** anywhere in the codebase (grep, not assumed) — real, correctly-functioning, measured-null output that nothing consumes is still pure waste, just not for the reason originally claimed. Retired the nightly schedule entry (`queues.ts`, was `pead_model.py` in `ml-daily-ops`) on that combined basis — no-edge AND unconsumed — 2026-08-20. (Original wrong claim, kept for the record: "`pead_model.py`'s own `compute_pead_score()` is unusable regardless of history depth — its two required inputs are ~100% NULL... populated on 0 symbols except the 2 most recent dates." Do not repeat this without re-checking live — same lesson as this file's own MASTER RULE.) `earnings_category_yoy`/`_qoq` remain the earnings-surprise columns actually wired into `factor_backtest.py`'s cost-aware harness above; `pead_score` was graded via the faster `factor_edge.py` screen only, matching the bar every other previously-ungraded engine got this session. |
| **`win_probability`** (ML ensemble's own win-odds score, `technical_signals.win_probability`, wired into `factor_backtest.py` 2026-08-20 as `_add_win_probability`) | 21d rebalance: **fails outright**, only 59 eligible sessions (need ≥63) — same calendar constraint as `earnings_beat_yoy`. 5d/top-50/15bps (shortest feasible): 7 periods (0.14 years), net excess +1.52%/period, t=+1.54, 83.4% one-way turnover, 12.61%/yr cost drag. | **NOT significant** — full detail and the preceding `factor_edge.py` IC/AUC read (real IC, hit_AUC never clears 0.55) in this file's dedicated `win_probability` section above. Two independent disqualifiers point the same way: weak classification power AND a real turnover-cost drag, on a factor with only 7 periods of runway. Re-test once ~12+ months of history has accumulated, same bar as `earnings_beat_yoy`/`screener_breadth`. |
| **`breakout_classifier.py` / `movement_predictor.py` / `cs_ranker.py` / `confluence_ml_engine.py`** (the 4 previously-ungraded `unified_ranker.py` engines) | **CORRECTED same day** — first pass graded 3 of 4 against the wrong target (generic 1/5/21d terminal return); re-graded against each model's own native label 2026-08-20T12:15: `breakout_probability` (native fwd-10d MFE≥6%) IC +0.153/AUC 0.583 at 19 dates (LOW-DATA, 1 short); `ml_breakout_probability` (native `signal_outcomes` WIN/LOSS h=7) IC +0.082/AUC 0.553 at 44 dates — **clears USABLE**; `movement_probability` (native same-day top-decile day-range) IC +0.410/AUC 0.894 traced to a real train/serve-skew bug in `score()` (fixed, all pre-fix values tainted, re-measure once ~20 fresh dates accumulate); `cs_score` (native 5d cross-sectional, correctly tested on the first pass) stands at no edge. | `ml_breakout_probability` is the strongest previously-ungraded result in this file and is next in line for the same cost-aware `factor_backtest.py` pass `win_probability` got. `breakout_probability` re-check in a few trading days once past 20 dates — do not downweight it in `unified_ranker.py`'s blend on the superseded first-pass verdict. Full detail, the leak-bug trace, and consumption footprint in this file's dedicated correction section above. |
| **`screener_combo_finder.py --tier1`'s "capitulation" triple (`gap_down` AND `open_eq_low` AND `top_loser`, next-session open→close, single day, not a rebalanced hold)** | Reviewed 2026-08-13 (`/measurement-integrity-review`): reproduced live, 425 days / 651 signal-rows, spread +0.53%/day net of 15bps, t=+3.61, p=0.0003, clears the 41-combination Bonferroni bar. **Robust**: winsorizing at 1/2/5% *strengthens* it (t 3.69–3.94); dropping the single most extreme day still gives t=3.49; dropping the top 3 most extreme days still gives t=3.25, p=0.0013. **6/6 years positive** (2021–2026), 3 of 6 individually significant. | **Not a contradiction of the `gap_down`/`gap_up` rows above** — different construct entirely: those rank/hold the top-K gapped names for a 21d rebalance and eat turnover-drag costs; this is a same-next-session open→close return on a much narrower, rarer AND'd condition (real capitulation — gapped down, opened at the low, AND already among the day's biggest losers — not just "gapped down"). Reads as a genuine short-horizon reversal/bounce off a panic day, not a continuation trade. **Two real gaps found, neither changes the verdict**: (1) the script has no winsorization step despite the panel spec requiring one — checked live, doesn't matter here, but should still be added for consistency; (2) `run_tier1`'s verdict logic (`is_edge = spread_pct > 0`) only ever surfaces the best *positive*-direction combo — the single most significant combo in the full 41-row table is actually negative-direction (`gap_down,open_eq_high`, t=−4.12, spread=−0.53%, stronger than the "winning" positive one), which the console output/verdict never highlights. Low signal density (~1.5 signals/day when it fires, ~651 stock-days across 5.5y) means this is thin — narrow enough to watch, not yet enough to call it capacity-proven at scale. `live_capitulation_screener.py`'s docstring says "See measurement.md" — this row is that entry. **Re-confirmed 2026-08-20** (`screener_combo_finder.py --tier1` re-run live, production-grade-hardening §4): 430 days / 658 signal-rows (5 more days accumulated since the 2026-08-13 read), spread +0.5064%/day net of 0.15% round-trip cost, t=+3.48, p=0.0005 — same combo still wins, magnitude and significance essentially unchanged (t 3.61→3.48), and the negative-direction `gap_down,open_eq_high` combo the earlier review flagged as unhighlighted-but-stronger is *still* the single most significant row in the table (t=−4.05 this run, vs −4.12 previously). Cost accounting for this construct was already adequate at first measurement — it's a single next-session open→close round-trip, not a multi-period rebalance, so `gap_down`/`gap_up`'s turnover-drag concern (which is about *holding* a rebalanced position) doesn't apply the same way here; re-running under the exact same harness with a few more weeks of data was the right bar to clear, and it cleared it. **Done 2026-08-20** — both items closed, reusing the real signal-construction functions (not reimplemented): **per-year breakdown corrects the earlier "6/6 years positive" claim to 5/6.** 2021 t=+2.09, 2022 t=+0.67, 2023 t=+0.91, 2024 t=+1.99, 2025 t=+2.35 (all positive), **2026 YTD (50 days) is NEGATIVE, mean spread −0.13%/day, t=−0.49** — not significant either way (thin partial year, not a reversal, but the "6/6" line was wrong and is corrected here). **Capacity is genuinely small.** Per-signal ADTV: median ₹16.6cr, p10 ₹6.0cr (barely above the ₹5cr floor), p90 ₹108.4cr — these are real but modest-liquidity names, not blue chips. At a conservative 2% of ADTV per name (standard single-session-impact convention), median deployable capital is only **₹0.46cr/signal-day** (p90 ₹3.54cr); even a generous 10% of ADTV cap only reaches median ₹2.31cr/day (p90 ₹17.69cr). Signals cluster: median 1/day, mean 1.53/day, but a max of 28 on one day (301 of 430 days have exactly 1 signal). **Verdict: this is a real edge at a small-to-mid personal/prop-trading scale, not a strategy that scales to meaningful AUM** — capacity is the binding constraint here, not signal quality. Any live sizing should cap per-name exposure at a single-digit % of that day's ADTV and expect most days to offer exactly one qualifying name. |

| **`mean_reversion_14`** (sign-flipped, equal-weighted z-score composite of the 14 Bonferroni-clearing `feature_store` columns above — go long the LOWEST/most-oversold readings instead of the highest, tested 2026-08-20 as the natural long-only-compatible construction; no short-selling infrastructure required) | `factor_backtest.py --factor mean_reversion_14 --rebalance 5 --top-k 50 --cost-bps 15`, live production, 278 periods / 5.52 years: net excess **+0.044%/period, t=+0.64 — NOT significant.** Only **2/6 years positive** (2025 +0.624%, 2026 +0.157%; 2021 −0.041%, 2022 −0.149%, 2023 −0.142%, 2024 −0.149%). Sharpe 1.02, CAGR 21.98% — indistinguishable from the universe benchmark's own 22.2%. | **The individual 14 factors' negative tail is real and strong (t=−3.15 to −9.28 each) — the naive mirror-image "buy the opposite" composite is NOT.** Same shape this file already documents for `high_vol`/`low_vol` ("both tails lose; the middle outperforms") — avoiding extreme overbought readings may be real, but actively buying extreme oversold readings does not symmetrically work; oversold-and-flat is not the same population as oversold-and-about-to-revert, and equal-weighting 14 heavily-correlated technical oscillators (stoch_k/stoch_d/williams_r/cci all measure closely related things) is closer to repeating one signal fourteen times than combining independent ones. **This is a fresh, direct confirmation of this file's own standing finding that combining/reweighting reduces performance in every case tested** — now true for this specific hypothesis too, not just the ones already in the table. **Deliberately NOT built into a live short-side sleeve or exclusion veto on this result** — building production code around a factor that just failed its own first honest test would repeat the exact build-first-measure-later pattern this file exists to prevent. The more promising, still-unbuilt next step, flagged not attempted: test whether EXCLUDING the top-decile-overbought names from the existing long-only buy pool (an avoid/veto, same shape as the already-validated `HIGH_VOL_VETO`) improves the platform's actual best factors, rather than trying to buy the opposite tail outright. |

### The `sql_translate` two-arg `date()`/`datetime()` fix (2026-08-16) changes NOTHING in the training data — measured before/after, not argued

`map_sqlite_functions()` only handled the `'now'` literal forms. Every other two-argument form was
broken: `date(d, '-30 days')` fell through to the SINGLE-argument rule, which swallowed the whole
argument list and emitted `(d,'-30 days')::date` — a row-expression cast that is **not** a
translation-time error and reads as plausible SQL; the all-literal form was left untranslated and
reached the server as `function date(unknown, unknown) does not exist`. Fixed and
negative-controlled (`test_maps_two_arg_date_and_datetime_over_a_column_or_literal`).

**This looked scoring-relevant and had to be checked, because `ml_ensemble.py` uses the broken form
in four places** — lines 1332, 1477, 1482, 1493, inside `load_training_data()`, which builds the
ML training matrix. A silently-mistranslated date window there would change every model's inputs.

**Measured, not reasoned about.** `load_training_data()` run against a full 23 GB replica of
production, with and without the fix:

| | rows | cols | `cr_upgrades` | `cr_downgrades` | `news_sentiment_score` |
|---|---|---|---|---|---|
| before fix | 48,344 | 318 | sum 175 / nonzero 126 / max 2 | sum 23 / nonzero 23 | sum 951.3999950797606 / nonzero 20,056 |
| after fix | 48,344 | 318 | sum 175 / nonzero 126 / max 2 | sum 23 / nonzero 23 | sum 951.3999950797606 / nonzero 20,056 |

**Byte-identical, to the last float.** Mechanism confirmed rather than assumed: all four call sites
sit under the `else:` of an `if use_postgres():` (nearest enclosing branch at ml_ensemble.py:1306
and :1348), i.e. the **SQLite half**, which is dead in production — `use_postgres()` returns True
unconditionally for every real process since 2026-08-15. The fix only ever affects code paths that
production does not execute; it matters for the decommission (those branches are being deleted) and
for the pytest suite now running on Postgres, not for any score.

**`factor_backtest.py` was deliberately NOT run**, same reasoning as the four entries below: it
measures price-panel factor edge and has no code path reading `technical_signals`' ML columns or
`load_training_data()`'s output. The applicable measurement is the before/after table above, taken
against real production data. No factor's measured edge changed.

### The drift haircut on `win_probability` — mechanism fixed 2026-08-15, NOT a factor-edge change

`scoring_engine.py`'s drift haircut multiplied a **calibrated** probability by a constant
(`wp * 0.85`). Two defects, both measured live before changing anything:

1. `calibrated_win_probability` is an isotonic fit whose entire purpose is that 0.60 means a 60%
   empirical win rate (`ml_calibration.py`). Scaling it by a constant is miscalibration **by
   construction**, not a judgment call.
2. Below 0.5 the old form was directionally backwards: `0.30 * 0.85 = 0.255` is *further* from
   neutral, i.e. MORE confident the name loses, when a drift haircut should mean less confidence.
   Measured over the full live history (73,563 rows / 68 dates): **1,448 rows (1.97%) sit below
   0.5** and were being made more extreme.

Fixed to `0.5 + m*(wp-0.5)` — shrink toward the neutral point, identical in shape to the
already-present `ml_calibration.edge_adjusted_probability`, which answers the same question and
whose docstring already argues the case for this codebase's bands.

**Measured impact, honest and small.** The band gates (`apply_ml_score_adjustment`, 0.55/0.40/0.30)
barely move: **50 of 73,563 symbol-days (0.07%)** change band, because `ml_ensemble`'s
cross-sectional rank-scaling compresses `win_probability` into a ±7.5% band around each day's
median (live distribution: mean 0.775, std 0.071, 5th pct 0.664). The real, systematic difference
is in the **continuous** consumer, `ml_alignment_points` (`int(wp*24)`, Factor 3 of 20 points):

| haircut in force | mean pts lost, MULTIPLY (old) | mean pts lost, SHRINK (new) | gap |
|---|---|---|---|
| m=0.93 | 1.63 / 20 | 0.63 / 20 | 1.00 pt on every symbol |
| m=0.85 | 2.82 / 20 | 0.91 / 20 | 1.92 pts on every symbol |

Blast radius is further reduced by the same-day `drift_detector.py` recalibration: the multiplier
is now 1.0 on ~75% of days (it was <1.0 on 100% of days before, permanently).

**`factor_backtest.py` was deliberately NOT run, and that is not an omission.** It measures
price-panel factor edge (momentum, value, …) and has no code path that reads `win_probability`,
`technical_signals`' ML columns, or `recommendation_log` — running it here would measure something
unconnected to the diff, the "evidence-shaped but meaningless artifact" `recurring-bugs.md` warns
about. Same reasoning as this file's `_log_recommendations` and `seed_screener_catalog` entries.
The applicable measurement is the before/after impact table above, taken from live production.

### The news-sentiment fallback magnitude (2026-08-16) — a dormant path, measured before changing

`scoring_engine.py`'s news load reads `news_sentiment_items` and, on **any** exception, fell back
to legacy `news_articles` with `sentiment_score = 1.0` and `impact = 'MEDIUM'`.

**Measured live before touching it, and the measurement is what makes this safe:**

1. **The fallback is dormant in production today.** All 7 columns the primary query needs
   (`symbols_json`, `sentiment`, `sentiment_score`, `impact`, `title`, `source`, `published_at`)
   exist on `news_sentiment_items`, which holds 55,432 rows. The `try` branch succeeds, so this
   fix has **zero live effect on any current score** — same shape as this file's
   `seed_screener_catalog` entry, and the reason no `factor_backtest.py` run applies (it reads
   the price panel and has no code path touching `news_sentiment_items` at all).
2. **But the constant was wrong by the full width of the scale.** Sampled 20,000 rows live:
   `sentiment_score` runs **[-1, +1]**, mean |score| **0.404**, median |score| **0.000**. The
   consumer takes `abs(...)` as a magnitude, so `1.0` scored every fallback article at the
   **maximum possible confidence — ~2.5× the average real article**. `news_articles` carries a
   direction and no magnitude, so the honest stand-in is an average-magnitude article: changed to
   **0.4**, the measured mean. Direction is untouched (the consumer's `mult` reads `sentiment`).
3. **The bare `except Exception` was narrowed to `SQLAlchemyError` and now logs.** Previously any
   failure — including a transient connection blip — silently swapped in the degraded path with
   no log line, so a real outage was indistinguishable from normal operation. That silence is why
   nobody could have noticed if the fallback ever *did* fire.

No score, weight, threshold or classification formula changed; a dormant constant was corrected
and a swallowed error made visible.

### `win_probability` re-measured 2026-08-20, properly powered — real IC, but does not clear this repo's own USABLE bar

Production-grade-hardening §4's "next step, in order" was: verify write-timing provenance (done
2026-08-15 via `win_probability_scored_at`) → re-run h=1 non-overlapping → cost/turnover-aware
portfolio run. This is the middle step, done live via `factor_edge.py` (the same harness already
scheduled for `unified_ranker.py`'s own engine scores, e.g. `smart_money_score` above) rather than
a hand-rolled query, so the result is directly comparable to every other row measured that way.

`factor_edge.py --table technical_signals --scores win_probability --horizons 1,5,21`, live
production, 2026-08-20T09:02 IST — **well-powered this time**, not the 1-date `LOW-DATA` reads
seen elsewhere in this file: 80,496 rows / 2,269 symbols / 72 dates spanning 2026-05-16→08-20,
75,558 rows matched to forward prices across 53/49/33 dates per horizon.

| horizon | rank_IC | hit_AUC | n | dates | verdict |
|---|---|---|---|---|---|
| 1d | +0.044 | 0.492 | 73,368 | 53 | no edge |
| 5d | +0.077 | 0.513 | 64,597 | 49 | no edge |
| 21d | +0.103 | 0.537 | 29,483 | 33 | no edge |

Top-decile-minus-bottom-decile quantile spread at 1d: **+0.17%** (Q4 mean fwd +0.12% vs Q0 −0.05%),
same direction as the 2026-08-15 preliminary read.

**Read this precisely, not as a flat "no edge."** `_verdict()` requires BOTH `abs(rank_IC) >= 0.03`
AND `hit_AUC >= 0.55` to call anything `USABLE`. Every horizon here clears the IC bar — cleanly,
and IC *grows* with horizon (0.044→0.077→0.103), the opposite of a decaying artifact — but AUC
never clears 0.55, topping out at 0.537 on 21d. This is exactly the "AUC can be excellent and
useless" class this file already warns about, inverted: here IC says something real is happening
directionally, but AUC says the binary win/lose classification power is too weak to act on. The
raw h=1 IC (+0.044) is close in magnitude to the original 2026-08-15 preliminary read
(+0.0364, t=+2.58, 41 dates) — it replicates in sign and rough size with 53 dates instead of 41
and a properly non-overlapping, provenance-verified sample, which is meaningful corroboration
rather than a fresh coincidence. Persisted to `factor_edge_history` (`run_at=2026-08-20T09:02:32`).

**Verdict for this repo's purposes: a real, small, well-powered directional signal that is not
tradeable as scored today** — same shape as `delivery_pct`'s "real spread, dead net of costs"
finding above, except here the disqualifier is classification power rather than cost.

**Cost/turnover-aware portfolio run — done 2026-08-20, confirms the inference above as a real
measurement, not just an educated guess.** Wired `win_probability` into `factor_backtest.py`
(`_add_win_probability`, same point-in-time convention as `_add_earnings_category` — plain
`(symbol, date)` merge, write-timing separately verified via `win_probability_scored_at`: ~14h
after that date's UTC midnight, i.e. the same IST evening, well before the next-open entry this
harness uses). 21d rebalance fails outright — `only 59 eligible sessions; need >= 63`, the same
calendar constraint `earnings_beat_yoy` hit (this column's history only starts 2026-05-16, ~3
months deep). At the shortest workable horizon, 5d/top-50/15bps:

| periods | years | net excess/period | t-stat | annual cost drag | verdict |
|---|---|---|---|---|---|
| 7 | 0.14 | +1.52% | **1.54** | 12.61%/yr | **NOT significant (|t|<2). Do not trade this.** |

83.4% one-way turnover per period — `win_probability` reshuffles which names rank highest fast
enough that it's expensive to hold, same shape as `gap_down`/`gap_up`'s turnover-trap finding
above, layered on top of the AUC weakness already found. **Both disqualifiers point the same
way**: weak classification power (hit_AUC 0.492-0.537) AND a real cost/turnover drag, on top of
only 7 periods of runway — even the +1.52%/period point estimate, if it held up with more data,
would need to survive a >12%/yr cost headwind it isn't currently clearing. Re-test only once
`win_probability` has ~12+ months of history, same bar this file already applies to
`screener_breadth`/`earnings_beat_*`. Re-check via the historical saga below only if trying to
understand *why* the write-timing/provenance question needed resolving before this could be
trusted at all.

### The 4 previously-ungraded `unified_ranker.py` engines — first pass used the WRONG horizon (2026-08-20)

The original ~78-line section here graded `breakout_probability` / `movement_probability` /
`ml_breakout_probability` against `factor_edge.py`'s generic 1/5/21d terminal-return grid, which is
not what any of the three was trained to predict. **It was superseded the same day by the
correction immediately below, which is the reading that counts.** `cs_score` was the one engine
correctly configured on that first pass, and its `no edge` verdict stands.

Full superseded tables and the wrong-target numbers: `docs/measurement-history.md`.


### ⚠ CORRECTED 2026-08-20 — the section above graded 3 of 4 engines against the wrong target entirely

The user's own instinct to check ("make sure it's configured properly, full potential of data,
before verdict and decommission") caught a real methodology error, same session, before anything
was decommissioned. `factor_edge.py`'s generic 1/5/21d terminal-return grid is the right tool for
a factor with no native target of its own — it is the WRONG tool for a model with a specific,
different trained target, and 3 of the 4 graded above have one:

- `breakout_classifier.py`'s label is `forward-10-day MAX return >= +6%` (`HORIZON=10`,
  `RET_THRESHOLD=0.06`, a path-based MFE event, defined in `build_breakout_labels`) — not a
  1/5/21d terminal-return question.
- `movement_predictor.py`'s label is `build_movement_labels`'s "was TODAY's day-range in the
  top decile cross-sectionally" — a SAME-DAY volatility classification, not a forward return
  question at all.
- `confluence_ml_engine.py`'s label is `signal_outcomes`' own 7-day WIN/LOSS for
  `signal_source='confluence'` — not the generic grid either.
- `cs_ranker.py` is the one exception: `HORIZON_DAYS_LABEL=5`, a 5-day-forward cross-sectional
  rank percentile vs NIFTY50 — genuinely matched by `factor_edge.py`'s 5d cross-sectional-excess
  test. **Its "no edge" verdict above stands, correctly configured on the first pass.**

Re-graded the other three against their actual native label, reusing each source file's own
label-construction function (`build_breakout_labels`, `build_movement_labels`,
`signal_outcomes` directly) rather than reimplementing the logic — live production,
2026-08-20T12:15 IST:

| score | native target | rank_IC | hit_AUC | n | dates | verdict |
|---|---|---|---|---|---|---|
| `breakout_probability` | fwd-10d max return ≥ +6% | +0.153 | 0.583 | 37,969 | 19 | LOW-DATA (1 date short of the 20-date reliability bar) |
| `movement_probability` | same-day top-decile day-range | +0.410 | **0.894** | 31,611 | 23 | **USABLE by the numbers — but see the leak finding below, do not trust this AUC yet** |
| `ml_breakout_probability` | `signal_outcomes` WIN/LOSS, h=7, source=confluence | +0.082 | 0.553 | 52,583 | 44 | **USABLE**, real and well-powered though weak |

**Two of three flip completely once graded against the right target — this is a materially
different picture than "0 of 4 have anything."** `breakout_probability` shows a real, large IC
(+0.153) and AUC (0.583) at its own horizon, one date short of reliable. `ml_breakout_probability`
clears `USABLE` outright with 44 dates behind it — genuinely the strongest previously-ungraded
result in this file, and it deserves the same cost-aware `factor_backtest.py` follow-up
`win_probability` got, which the superseded section above explicitly (and, per this correction,
wrongly) declined to run.

**`movement_probability`'s AUC=0.894 is NOT real — traced to an actual bug in the live scoring
path, not a modeling success, and the fix is what makes this section's numbers trustworthy.**
`load_training_data()` (`movement_predictor.py`) correctly applies `_lag_by_symbol()` before
merging features against the same-day `moved` label — a row labelled date d carries date d-1's
raw feature values, so training predicts "will today be a big-range day, using only what was
knowable before today opened" — a legitimate, leak-free, one-day-ahead forecast. **`score()`, the
live production path that actually populates `technical_signals.movement_probability`, called
`compute_ohlcv_features(ohlcv)` directly and skipped the lag** — so the column live in production
for all 23 dates measured above was generated using each day's OWN just-closed OHLCV bar to
"predict" that same day's own range classification. That is a same-day leak, and it fully explains
an AUC (0.894) implausibly higher than any other engine graded anywhere in this file — it is the
train/serve-skew bug class this repo's `recurring-bugs.md` already tracks (`"Grouping training
rows by day when scoring reads one snapshot is train/serve skew"`), just discovered here via the
inverse route: not a low test score exposing a skew, but an impossibly HIGH one.

**Fixed** (`movement_predictor.py`, `score()`): now composes `_lag_by_symbol(compute_ohlcv_features(ohlcv), ...)`
identically to `load_training_data()`, so the live column is generated the same way the model was
trained and validated. Negative-controlled (`test_movement_predictor.py::TestScoreUsesLaggedFeatures`
— fails against the pre-fix raw-feature composition, confirmed by hand before landing). **Every
`movement_probability` value written before this fix (all 23 dates, 2026-07-16→08-19) is tainted
and must not be used to judge this model** — the column needs to accumulate fresh, correctly-lagged
scores post-fix before a real verdict is possible. Re-check once ~20+ fresh dates have written
under the fixed code path; until then this engine's true native-target AUC is unknown, not 0.894
and not "no edge" — genuinely ungraded again, honestly this time.

**Consumption reminder, unchanged by this correction:** `movement_probability` remains
advisory-only (queues.ts:1102, zero readers in `unified_ranker.py`) and `ml_breakout_probability`
still has zero readers outside its own writer — neither is live-blended into `unified_score`, so
none of this changes what a user sees today. `cs_score`/`breakout_probability` ARE live-blended;
`cs_score`'s no-edge verdict is unchanged and correctly configured, and `breakout_probability`'s
new LOW-DATA-but-promising read means it should NOT be downweighted on the strength of the
superseded section above — re-check in a few trading days once it crosses 20 dates.

### The remaining 3 unified_ranker.py engines with no individual verdict — graded 2026-08-20

The correction above only covered the 4 engines already flagged "ungraded" in an earlier pass.
`unified_ranker.py` blends **8** engines total (`ENGINE_TO_SCORE_COL`); `screener`/`ml`/`cs`/
`smart_money`/`breakout` all had a verdict somewhere in this file already — `confluence`,
`technical`, and `dl` did not, checked by reading `_get_confluence_scores`/`_get_technical_scores`/
`_get_dl_scores` directly for what table/column/formula each actually reads, live production:

- **`dl` → `deep_learning_predictions.prob_up_5d`** (a BiLSTM, `dl_engine.py`). Native label is
  explicit and unambiguous in the source (`target_ret_5d > 0` — a plain 5d terminal-return
  direction; the table also carries `prob_up_1d`/`prob_up_15d` heads with matching `target_ret_1d`/
  `target_ret_15d` labels), so no horizon-mismatch risk here — graded each head at its own native
  horizon directly, 94,851 rows / 40 dates / 06-17→08-20:

  | score | native horizon | rank_IC | hit_AUC | n | dates | verdict |
  |---|---|---|---|---|---|---|
  | `prob_up_1d` | 1d | −0.010 | 0.483 | 55,913 | 24 | no edge |
  | `prob_up_5d` | 5d | +0.047 | 0.518 | 46,246 | 20 | no edge (marginal — right at both the IC and date-reliability boundary) |
  | `prob_up_15d` | 15d | +0.018 | 0.509 | 31,752 | 14 | LOW-DATA |

  `prob_up_5d` read at 15d (off its native horizon, for context only): IC +0.090, AUC 0.543,
  14 dates — the same "IC grows with horizon" shape seen in `win_probability`/`ml_breakout_probability`
  below, but too thin to verdict. **No native-target mismatch to correct here** — `dl_engine.py`
  was, unusually for this file's history, built with its own graders in mind (3 explicit horizon
  heads, each with a matching return-direction label) — the "no edge" verdict is on a properly
  configured test.

- **`technical` → `technical_signals.signal_score`** (trailing-3-day average of a 0-10 rule-based
  composite, not an ML model with its own trained target — so the generic 1/5/21d grid IS the
  right test, no mismatch risk). 80,519 rows / 72 dates / 05-16→08-20 — the best data depth of
  any engine graded in this file:

  | horizon | rank_IC | hit_AUC | n | dates | verdict |
  |---|---|---|---|---|---|
  | 1d | −0.003 | 0.499 | 73,368 | 53 | no edge |
  | 5d | +0.012 | 0.501 | 64,597 | 49 | no edge |
  | 21d | +0.029 | 0.506 | 29,483 | 33 | no edge |

  Clean no-edge, well-powered at every horizon, right up against chance (AUC 0.499-0.506).

- **`confluence` → the "non-screener" composite** (`trend_alignment_score + volume_score +
  sector_strength_score + fundamental_score`, computed inline in `_get_confluence_scores` — not a
  stored column, and NOT the same thing as `ml_breakout_probability` graded above or the raw
  `confluence_score` the standalone Confluence page/`intraday_ranker.py` still use, which include
  the screener component this engine deliberately drops per the 2026-08-05 decorrelation fix).
  Also rule-based, no native-target mismatch risk. Replicated the exact SQL formula from
  `unified_ranker.py:1531-1538` against the earliest daily snapshot per symbol (same shape as
  `ml_breakout_probability`'s grading): 194,834 rows / 52 dates / 06-30→08-20:

  | horizon | rank_IC | hit_AUC | n | dates | verdict |
  |---|---|---|---|---|---|
  | 1d | +0.019 | 0.511 | 83,693 | 37 | no edge |
  | 5d | +0.056 | 0.533 | 74,306 | 33 | no edge |
  | 21d | +0.067 | 0.543 | 36,750 | 17 | LOW-DATA |

  Same shape again: IC and AUC both climbing with horizon, still short of `USABLE`, thinning out
  past 5d.

**`cs_score`/`technical_score` re-reviewed 2026-08-20 for a configuration/data cause behind
"no edge" before accepting it** — same discipline that found real bugs behind `movement_probability`'s
and `win_probability`'s prior verdicts. Neither turned one up:
- `cs_ranker`'s active model (`model_registry` id 228, trained 2026-08-09) has correctly survived
  3 consecutive retrains (08-16, 08-16, 08-17) that each came back with a LOWER self-reported CV
  ROC-AUC (0.176 active vs 0.161/0.161/0.133 rejected) — `clears_promotion_bar`/`staleness_override_applies`
  working as designed (needs `age_days>=7` AND `rejections>=10`; only 3 rejections logged, so no
  stale-baseline deadlock). The `cs_score` grading above tested the best model the gate has ever
  had available, not a stale one. **The declining trend across retrains is a real, unexplained
  observation worth a future look** — not confirmed as a bug (self-reported CV-AUC on a thin,
  5-day-forward, date-split holdout set is exactly the kind of metric this file already warns
  never to trust blindly), just flagged rather than silently dropped.
- `signal_score`'s inputs (`signal_type_stats`/`signal_type_weights`, read via `loadSignalWinRates`/
  `loadLearnedWeights` in `technicalSignalsService.ts`) are genuinely populated and varied, live-checked:
  312 stat rows across 20 signal types (win rates 0–91.7%), 858 weight rows across 21 types
  (0.3×–2.0×, avg 0.91×) — not constants, not defaults, not the `mf_*`-style degenerate-input
  shape that caused the factor-crowding bug elsewhere in this file.

**Conclusion: leave both at their current `unified_ranker.py` weights.** Unlike `screener`
(confirmed negative by two independent measurements), `cs_score`/`technical_score` are confirmed
null with no configuration issue behind it — the existing `ENGINE_EDGE_SHRINK` gate is the right
mechanism for them once their own `unified_recommendations`-level verdict clears LOW-DATA, same
bar every other null-verdict engine in this file is held to.

**All 8 `unified_ranker.py` engines now have an individual verdict somewhere in this file** —
`screener_stock_score` via the extensive screener-testing work elsewhere in this file (0 of 1,563
individual screeners survive correction; bullish consensus significantly negative), `ml_score` via
`win_probability`'s dedicated section, `cs`/`breakout`/`smart_money`/`confluence`/`technical`/`dl`
above. **None clears `USABLE` outright** except `ml_breakout_probability` (a ninth, sub-engine
signal feeding `confluence_ml_engine.py`, not itself one of the 8 blended keys). The repeated
IC-grows-with-horizon-but-AUC-stalls-near-0.52 shape now appears in five independent, architecturally
different engines (`win_probability`'s LGBM ensemble, `cs_score`'s cross-sectional ranker,
`ml_breakout_probability`'s classifier, `prob_up_5d`'s BiLSTM at 15d, the confluence composite at
21d) — that consistency across unrelated model families is itself evidence worth weighing: it reads
less like "eight separate weak models" and more like a shared ceiling, most plausibly the
class of the label itself (short-horizon Indian-equity forward direction is close to
efficiently-priced at this universe's liquidity floor) or a shared calendar constraint (every
longer-horizon read in this list is also the thinnest-data read, so LOW-DATA and "genuinely weaker
long-horizon edge" are still confounded and not yet separable with the history available).

### `calibrated_win_probability`'s 2-value collapse is NOT a defect — measured 2026-08-22, and the obvious fix makes it WORSE

Standing open item (memory: `ml_label_and_promotion_gate_2026_08_21`, "`calibrated_win_probability`
has 1-8 distinct values across 2,190 stocks — open"). Closed here as **correct behaviour**, on
evidence, not on argument.

**The mechanism, traced rather than guessed.** `fit_calibrator`'s isotonic map is not degenerate:
fitted on the live 48,047 resolved WIN/LOSS pairs it produces **26 distinct steps** across its
full input range (0.002–0.996). The collapse is that a single day's cross-section of
`win_probability` spans only ~0.69–0.74, which lands inside **1–2 of those steps** — so ~2,190
stocks receive 2–7 distinct calibrated values. Raw `win_probability` meanwhile has healthy daily
dispersion (sd 0.13–0.26). Downstream, `_get_ml_scores` reads the calibrated column, its
cross-sectional sd on the 0–100 scale falls under `ZERO_DISPERSION_MIN_SD = 5.0`, and
`drop_zero_dispersion_engines` drops `ml` from the blend entirely — measured on **13 of 38
ranker dates (34%)**.

That chain reads exactly like a bug, and the obvious fix is to preserve rank information inside
each calibrated step (keep the calibrated LEVEL, break ties by raw ordering — a monotone ±1e-6
nudge that cannot move the calibration). **Measured before shipping, and the result rejected it.**
Same rows, ≥₹1cr ADT floor, per-date then averaged, 46 dates:

| column | h=1 IC | h=5 IC | h=21 IC | h=21 AUC |
|---|---|---|---|---|
| **`cal` (current, collapsed)** | 0.0503 | **0.1116** | 0.1155 | 0.5220 |
| `cal_tiebroken` (the proposed fix) | 0.0411 | **0.0858** | 0.1236 | 0.5387 |
| `raw` | 0.0407 | 0.0867 | 0.1236 | 0.5385 |

**Tie-breaking costs 23% of the h=5 IC (0.1116 → 0.0858) and buys +0.007 at h=21.** h=5 is the
ranker's own swing focus (`ENGINE_EDGE_HORIZON = 5`). Note also that `cal_tiebroken` lands almost
exactly on `raw` at every horizon — which is the tell that the tie-break is simply reintroducing
the raw ordering, and that the raw ordering is the *worse* signal at 5d. The isotonic collapse is
therefore doing real work: it is discarding within-band ordering that empirically does not
predict at that horizon, which is precisely what an isotonic fit is supposed to do.

**Consequence: leave `_get_ml_scores` reading `calibrated_win_probability`, and do not "fix" the
collapse.** The engine being dropped from the blend on ~34% of dates is the intended downstream
consequence of an honest no-edge signal, matching the rationale already written at
`unified_ranker.py:1484-1500` (the 2026-08-10 HIGH_VOL trace: a near-constant calibrated value
was carrying 12–24% regime weight in the ranking while the platform already knew the regime had
no edge). `_blend`'s per-symbol renormalization then leans on the other engines, which is the
designed behaviour.

**What DID change: the rate is now monitored, because "correct" and "unchanged" are different
claims.** Two `dataQualityChecks.ts` entries added 2026-08-22:
- `ur-engine-dispersion-collapse` — collapse rate per engine over the trailing 10 ranker dates,
  against the measured baseline (dl 39%, ml 34%, technical 18%, confluence 3%, and
  screener/cs/breakout/smart_money never). Warns at 60%, fails at 80%. A sustained rise means an
  engine is dying rather than calibrating, which nothing was reporting: `engine_coverage_count`
  records it per row and nothing aggregated it.
- `ur-engine-score-zero-not-null` — a zero-SPIKE detector for the AF-20260818-31 artifact
  (below).

⚠ **Scale trap, recorded because it already cost one wrong result.** `ZERO_DISPERSION_MIN_SD =
5.0` is calibrated for **0–100 engine scores** and is meaningless against raw model outputs
(`win_probability` is 0–1, sd ≈ 0.07 — every engine looks collapsed). The 2026-08-22 assembly
ablation applied it on the raw scale, dropped `ml` on 33 of 43 dates and `technical` on 33, and
flipped its own equal-weight arm negative. Anything measuring dispersion against this constant
must read the stored 0–100 columns, not the raw tables.

### AF-20260818-31's zero-vs-NULL artifact: fixed, verified, and now permanently monitored

`unified_recommendations`' 8 reporting `*_score` columns all carry the
`'X' in has_data else None` guard as of **2026-08-18** (`unified_ranker.py:2454-2461`). Verified
live 2026-08-22: `screener`/`ml`/`confluence`/`technical` write zero on **0 rows** from 08-18
onward, against 118–194 rows/day before. The residual zeros on `dl` (~1.9% of rows) and
`smart_money` (~6.9%) are **genuine, not the artifact** — traced row by row: every `dl_score = 0`
row has a real `deep_learning_predictions.prob_up_5d` value that rounds to 0.00 (near-zero
probabilities, min 0.0, max 0.0377), and `smart_money_score = 0` legitimately means "no deals".

**Do NOT delete or repair the pre-2026-08-18 rows.** Three reasons: (1) the correct value is
unrecoverable — a `0.0` cannot be distinguished after the fact from a genuine zero without the
engine's own source row for that date, and for `ml` the source (`technical_signals`) is itself
upserted; (2) `unified_recommendations` rows are historical snapshots of what a past run actually
produced, and rewriting them fabricates evidence into the table used to grade the ranker — the
same reasoning that stopped `unified_recommendations_history.dl_score` being backfilled
(migration `1787110000000`); (3) they remain *usable* for anything reading `unified_score`, which
was never affected — `engine_scores`/`unified` are computed from `present` BEFORE the reporting
columns are built. The correct handling is what this section provides: a dated boundary
(**2026-08-18**) that every future measurement filters on, which is also what
`assembly_ablation.py` does by sourcing its panel from the raw tables instead.
### The post-blend stack ABLATED, layer by layer — 2026-08-22. It is not destroying the edge, and the loss sits in one identifiable step

⚠ **This section's original heading claimed "the ranker's own weighting is the biggest positive step". That claim was RETRACTED 2026-08-27** — on today's panel and today's (twice-re-shrunk) weights, equal weighting BEATS regime weighting. See §3 of the FULL LIVE RE-MEASUREMENT at the top of this file before citing finding 1 below. The screener bisection (finding 3 / the 2026-08-23 addendum) reproduced exactly and is unaffected.

This closes the open question the 2026-08-22 blend A/B left behind (its caveat #1: reconstruction
fidelity 0.5665, "this graded the blend in isolation, not the final ranking"). Tool:
`src/server/assembly_ablation.py`, reusing `unified_ranker`'s own `_blend`/`_normalize_to_100`/
`quality_gate`/`high_vol_cutoff`, `engine_composite`'s own rank-z construction, and
`factor_edge`'s own `_forward_returns`/`_metrics`/`_verdict` — never a reimplementation.
Cumulative arms in the ranker's own application order, **identical rows for every arm**,
`>=₹1cr ADT20` floor, 43 dates (2026-06-01..08-21):

| arm | h=1 IC | h=5 IC | h=21 IC | h=21 AUC | verdict @21d |
|---|---|---|---|---|---|
| `equal_weight` (engine_composite's construction) | +0.0170 | +0.0596 | +0.0515 | 0.5447 | no edge |
| `regime_weighted` (+ REGIME_WEIGHTS) | +0.0186 | **+0.0709** | **+0.0680** | 0.5513 | **USABLE** |
| `rw+quality` (+ quality_gate) | +0.0183 | +0.0696 | +0.0691 | 0.5521 | **USABLE** |
| `rw+quality+redflag` (+ RED_FLAG_VETO) | +0.0217 | +0.0710 | +0.0549 | 0.5497 | no edge |
| `rw+quality+redflag+highvol` (+ HIGH_VOL_VETO) | +0.0227 | +0.0716 | +0.0568 | 0.5524 | **USABLE** |
| **`stored_unified_score`** (live, all layers) | +0.0235 | **+0.0260** | **+0.0276** | 0.5155 | no edge |

**Four findings, in order of how much they change what this file already says.**

1. **`REGIME_WEIGHTS` is the single biggest POSITIVE step, not a negative one.** Equal→regime
   weighting adds +0.011 at h=5 and +0.017 at h=21 and is what carries the arm across the
   `USABLE` line. That is the opposite of the standing "combining/reweighting reduced
   performance in every case tested" prior — and it is a *fair* comparison, because both arms
   use the identical six rank-z engine values and differ only in the weight vector. It also
   partially vindicates the 2026-08-20 weight re-derivation, which the blend A/B had cast
   doubt on.
2. **The three vetoes/gates are approximately IC-neutral, and none is the culprit.** Across
   h=5 the whole gate stack moves IC by +0.0007 (0.0709→0.0716). `red_flag` costs h=21 IC
   (−0.013) and `high_vol` gives most of it back (+0.002 IC, +0.003 AUC). These are selective
   multipliers — 27.7% / 17.7% / 16.7% prevalence, so they genuinely reorder — and they still
   barely move rank IC. **Do not go looking for the missing edge in the veto layer.**
3. **The whole loss is between the last reconstructed arm and the stored score:
   h=5 +0.0716 → +0.0260, h=21 +0.0568 → +0.0276 — roughly two-thirds, in one step.** What
   lives in that step and is NOT in any arm above: `factor_crowding` (not reconstructable —
   `quant_scores` has one row per symbol, no history), the RL gate, the tradeable-universe
   restriction, `edge_adjusted_weights`, and the `screener`/`smart_money` engines (no raw
   historical source, absent from both arms by construction). **That set is now the
   highest-value thing left to bisect**, and it is a much smaller search space than "the
   assembly layer". Note `screener` sits in it and is independently measured negative, which
   makes it the leading suspect — but this ablation does not prove that, and the crowding
   multiplier is untestable without a `quant_scores` history table.
4. **AUC behaves as it always does here** — 0.51-0.55, and the three `USABLE` verdicts all sit
   at 21d where dates=22, barely over `MIN_DATES_RELIABLE`. Treat them as promising, not
   established. Same IC-real-AUC-stalls ceiling this file documents across seven other engines.

**⚠ Two artifacts corrected during this work, both of which produced confident WRONG answers
first. Anyone reusing this tooling must know about them.**

- **`unified_recommendations`' stored `*_score` columns are unusable as a historical panel.**
  The AF-20260818-31 zero-vs-NULL artifact is worse than its ledger row suggests: measured live,
  `ml_score = 0` on **36,400 of 72,223 rows** and `dl_score = 0` on **100% of some dates** —
  a never-scored engine written as literal `0.0`. The guard only landed **2026-08-18**, leaving
  **5 usable dates**. Feeding those zeros to `_normalize_to_100` re-spreads a constant-zero
  engine over a full 0–100 rank, i.e. injects pure noise at a real weight. The first version of
  this ablation did exactly that and reported a **negative** blend IC (−0.028 at h=5). Build any
  historical engine panel from the RAW tables (`technical_signals`, `deep_learning_predictions`,
  `confluence_signals`), as `engine_composite.py` already does.
- **`ZERO_DISPERSION_MIN_SD = 5.0` is calibrated for 0–100 scores and must not be applied to raw
  values.** On raw probabilities (`win_probability` is 0–1, sd ≈ 0.07) it drops nearly every
  engine: a second version of this ablation dropped `ml` on 33 of 43 dates and `technical` on 33,
  which flipped the equal-weight arm negative. A bug in the measurement script, not in the
  ranker — the exact "a bug in the measurement tooling is worse than no measurement, because it
  looks like evidence" class this file already warns about, hit twice in one sitting.

**The liquidity floor was decisive, not cosmetic — and it killed a dramatic false finding.**
Without it, the ranker's universe restriction looked like it was destroying the composite's edge:
same `composite` column, same dates, h=5 IC **+0.0684 full universe vs +0.0123 restricted to the
ranker's names**, with the excluded names carrying +0.0805. That reads as "the ranker throws away
its own edge". **It is mostly liquidity.** 25-31% of both groups sit below ₹1cr ADT, and with the
panel spec's floor applied the h=5 gap almost entirely closes: **+0.0575 full vs +0.0585
restricted** — the ranker's universe is *marginally better*, not catastrophically worse. A real
residual remains at h=21 (+0.0498 restricted vs +0.0988 excluded, liquid-only), worth a look on
its own, but the headline effect was an artifact of measuring microcaps nobody can trade. This is
the panel spec's own liquidity rule catching exactly what it exists to catch.


**BISECTED 2026-08-23 — `screener` causes 100% of the attributable loss, and `smart_money` is
inert.** Finding 3 above said the whole IC drop sits in one step and named five suspects. Two of
them are now separated by adding each stored-only engine ALONE to the identical 6-engine blend
and gate stack (`rw7+screener` / `rw7+smartmoney` arms, same rows, same floor):

| arm | h=5 IC | h=21 IC | h=21 AUC | verdict @21d |
|---|---|---|---|---|
| `rw+quality+redflag+highvol` (6 engines, baseline) | **+0.0716** | **+0.0568** | 0.5524 | **USABLE** |
| `rw7+smartmoney` | **+0.0716** | **+0.0568** | 0.5524 | **USABLE** — *identical to 4 dp* |
| `rw7+screener` | **+0.0434** | **+0.0165** | 0.5426 | no edge |
| `rw8+gates` (both) | +0.0437 | +0.0165 | 0.5426 | no edge |
| `stored_unified_score` | +0.0260 | +0.0276 | 0.5155 | no edge |

**`screener` costs −0.028 at h=5 (39% of the IC) and −0.040 at h=21 (71%), and single-handedly
destroys the `USABLE` verdict.** Adding `smart_money` on top changes nothing — `rw8` and
`rw7+screener` agree to 3 decimals, and `rw7+smartmoney` is bit-identical to the baseline. That
is consistent with its 19% coverage: it rarely participates in a blend at all.

**This is now the THIRD independent measurement agreeing that `screener` is actively harmful**,
by three unrelated constructions: (1) the direct factor test (bullish screener consensus, IC
−0.027, t=−2.36); (2) the natural experiment inside `confluence_score` (the screener-included raw
version is worse than the screener-stripped version at every horizon, 2026-08-20); (3) this
ablation. The 2026-08-20 `ENGINE_EDGE_SHRINK` halving (0.30 → 0.15 in BULL) was directionally
right and did not go far enough.

**Deliberately NOT changed here.** Dropping or further shrinking `screener`'s weight is a live
scoring change and belongs in the EVIDENCE lane with its own re-derivation, not as a side effect
of a measurement pass — and `REGIME_WEIGHTS` was already re-derived once on 2026-08-20, so a
second uncontrolled edit would make the two indistinguishable. Two caveats bound the result: the
screener panel treats a stored `0` as MISSING (ambiguous before the 2026-08-18 guard, 2-10% of
rows), and h=21 rests on 22 dates.

**Residual after screener is accounted for: h=5 +0.0434 → +0.0260 stored (−0.017).** That is what
`factor_crowding` + the RL gate + the tradeable-universe restriction + `edge_adjusted_weights`
cost together — a much smaller and more mundane number than the +0.0716 → +0.0260 headline the
unbisected version implied. `factor_crowding` remains untestable without a `quant_scores` history
table.

**Persisted** to `factor_edge_history` under `table_name='assembly_ablation'`, one row per arm ×
horizon, so it accumulates and can be re-graded rather than rotting as a one-off number.


### The trading-day cutoff fixes (2026-08-23) are NOT a scoring change — measured before/after, and `factor_backtest.py` measures nothing connected to them

Nine `date.today() - timedelta(days=N)` cutoffs across `unified_ranker.py` (6),
`scoring_engine.py` (2) and `screener_sector_rotation.py` (1) were calendar-day anchors over
trading-day tables. A Fri→Mon gap is 3 calendar days and a long weekend 4, so an N≤4 window can
contain **no trading session at all**: the read returns `{}` while every table involved is
perfectly fresh. The defect is in the reader's date arithmetic, which is why no freshness
monitor could ever see it.

**Not hypothetical — measured in production.** `unified_recommendations.dl_score` was `0` on
**100% of rows for 5 of the last 8 Mondays** (2,163/2,163 on 2026-08-17) against ~40 on every
other weekday. `_blend` renormalizes over the engines PRESENT, so `dl`'s 0.092–0.137 weight was
silently absorbed by the others and the ranker exited 0 every time.

**Before/after taken on a live Sunday — the bug was firing at the moment of the fix, so no
simulated Monday was needed.** Same connection, minutes apart:

| read | BEFORE | AFTER |
|---|---|---|
| `_get_dl_scores` (days=1) | **0** | **2,424** |
| `_get_confluence_scores` (days=1) | 3,748 | 4,613 |
| `_get_screener_momentum_scores` (days=2) | 1,980 | 2,039 |
| `_get_ml_scores` / `_get_cs_scores` / `_get_technical_scores` (days=3) | 2,200 | 2,201 |
| `scoring_engine` `win_prob_map` (days=1) | **0** | **2,196** |
| `scoring_engine` `sym_signal_types` (days=3) | 566 | 722 |

`win_prob_map` at 0 is the consequential one: every `win_prob_map.get(symbol)` returns `None`,
which `ml_alignment_points()` converts to its `8  # neutral if no ML signal` branch — dropping
Factor 3 from a **measured mean of 17.71/20 to 8/20 on every symbol, uniformly**. A uniform shift
cannot reorder anything, which is exactly why no rank-based diagnostic caught it, but it moves the
whole population against this file's absolute thresholds. Same mechanism as the factor-crowding
×0.9 incident in `recurring-bugs.md`.

**`factor_backtest.py` was run to a real exit code and is reported here for completeness, but it
measures nothing connected to this diff.** Checked by AST, not assumed: its entire import set is
`{__future__, argparse, backtester, datetime, db_compat, json, math, numpy, pandas, sys}` —
**zero overlap** with the five changed modules; the only textual mentions of `unified_score` in it
are docstring prose. Run anyway (`--factor momentum_12_1 --rebalance 21 --top-k 50 --cost-bps 25`,
live production, 54 periods / 4.5 years): net excess **+0.6864%/period, t=1.45, NOT significant** —
consistent with this file's standing entry for that factor (t=1.10 post-fix) and unchanged by this
diff, as it must be.

**No score, weight, threshold, or classification formula was touched.** What changed is *which
rows an engine can see* — restoring engines that were silently absent, not re-weighting engines
that were present. Same reasoning as this file's `_log_recommendations` / `seed_screener_catalog` /
`_next_generated_at` entries. The applicable measurement is the before/after table above, taken
from live production, plus the end-to-end proof: `e2e_lifecycle_check.py --n 10` now PASSes on a
Sunday (exit 0, 28 stages), where before the fix it FAILed on `engine:dl`.

⚠ **One consequence for future measurement, stated so it is not discovered the hard way:** any
grading of `unified_score`, `dl_score`, or `stock_scores` that pooled Mondays before 2026-08-23 was
reading a population where `dl` was absent from the blend and Factor 3 was pinned at its fallback.
**2026-08-23 is a population boundary for those columns**, the same way 2026-08-18 is for the
zero-vs-NULL artifact. Filter on it rather than pooling across it.

### `factor_edge.py` grades close-to-close, but the panel spec mandates next-day OPEN entry — measured 2026-08-22, every IC in `factor_edge_history` is optimistic

This file's own panel spec says, without qualification: **"Next-day OPEN entry. Signals computed
off a close cannot be bought at that close."** `factor_edge.py` — the harness that produces every
`factor_edge_history` verdict, and the one the "CORRECTION, same day" section immediately below
calls "the read that counts" — does not do this. `_forward_returns()` selects only
`symbol, date, close` from `stock_ohlcv` and computes `fwd_N = close.shift(-N) / close - 1`.
There is no `open` in the query at all. So the measured return starts at the close of date *d*,
a price no one holding a signal generated that evening could have transacted at.

**This is not a look-ahead bug and the verdicts are not fabricated.** Write timing was checked
live: `engine_composite_scores` rows for date *d* are stamped ~20:00 IST on *d*, i.e. after the
15:30 close, so the score genuinely exists before the return window opens. The defect is
narrower and entirely about *tradeability*: the harness credits a strategy with the overnight
gap between *d*'s close and *d+1*'s open, which is exactly the move a next-day-open entry
cannot capture. Mean absolute overnight gap on this universe, last 90 days, `is_suspect`
excluded, gaps >25% dropped: **0.94%** — large next to a 5d IC of +0.083.

**Measured directly on `engine_composite_scores` (82,402 rows, per-date then averaged,
cross-sectional excess, same construction both ways — only the entry/exit price changes):**

| horizon | IC close→close (what `factor_edge` reports) | IC next-open→open (panel spec) | delta | dates |
|---|---|---|---|---|
| 1d | +0.0451 | **+0.0210** | **−0.0241** | 49 |
| 5d | +0.0839 | +0.0793 | −0.0046 | 45 |
| 21d | +0.0800 | +0.0685 | −0.0115 | 29 |

**Every horizon is overstated, and h=1 is overstated by more than half its value.** That is the
expected shape: a fixed ~0.94% untradeable gap is a large fraction of a 1-day return and a small
fraction of a 21-day one. The 5d reading — the headline "+0.083, highest on the platform" — is
the most robust of the three, losing only 0.005.

**Consequence, stated precisely, because it is easy to over-read.** No verdict in
`factor_edge_history` flips on this: the composite is `no edge` under both conventions (the
binding constraint there is AUC ~0.53, not IC), and every "no edge" engine graded by this
harness is *more* firmly no-edge under the honest convention, not less. What changes is that
**every IC number this harness has ever produced should be read as an upper bound**, and any
future factor that clears a bar by a hair at short horizons must be re-checked at next-open
before the verdict is believed. The h=1 column is the one to distrust most.

**Deliberately NOT fixed in this pass.** Changing `_forward_returns()` rewrites the meaning of
every historical row in `factor_edge_history`, so the correct sequence is to add an
`--entry open` mode, re-grade in parallel, and record both — not to silently mutate a table
whose earlier rows would then be incomparable with its later ones. Same discipline as this
file's own "a bug in the measurement tooling is worse than no measurement, because it looks like
evidence" entry: the fix to a harness needs at least as much care as the thing it measures.

### ⚠ CORRECTION, same day — the "USABLE" claim below does NOT survive the standard harness

Written before the composite was persisted and re-graded through `factor_edge.py` itself. Once
it was (`engine_composite_scores`, 82,402 rows / 66 dates / span 2026-05-23..08-21, i.e. a
LONGER window and MORE dates than the ad hoc run below):

| horizon | rank_IC | hit_AUC | n | dates | verdict |
|---|---|---|---|---|---|
| 1d | +0.044 | 0.511 | 76,266 | 50 | no edge |
| 5d | **+0.083** | 0.526 | 67,493 | 46 | no edge |
| 21d | +0.077 | **0.540** | 32,407 | **30** | **no edge** |

**The IC reproduces exactly (+0.077 at 21d). The AUC does not: 0.540 on 30 dates versus 0.558
on 25.** 0.55 is the bar, so the verdict is `no edge`, not `USABLE`. The ad hoc run below
computed its cross-sectional excess over a slightly different matched universe and started a
week later; the harness read is better powered and is the one that counts. **Treat every
"USABLE" in the section below as retracted** — the numbers there are otherwise accurate and the
ensemble reasoning still stands, but the verdict does not.

What survives, and it is still the strongest cross-sectional result in this file:
**5d rank IC +0.083 over 46 dates is the highest 5d IC measured on this platform** — roughly 7x
`unified_score`'s +0.012 on comparable data, and above every individual engine. So the ensemble
effect is real; what it does not do is clear the classification bar.

This is the SAME "IC says something real, AUC stalls near 0.52-0.54" shape this file already
documents across five architecturally unrelated engines (`win_probability`, `cs_score`,
`ml_breakout_probability`, `prob_up_5d`, the confluence composite). The composite inherits the
ceiling rather than escaping it — which is evidence FOR the shared-label-ceiling hypothesis in
the section further below, not against it: combining six independent signals raised IC
substantially and moved AUC barely at all.

**Consequence: nothing changes about what is safe to trade.** It was already not wired into
`unified_ranker.py`; it stays not wired in. `engine_composite.py` persists it daily so it keeps
accumulating and can be re-graded honestly, which is the whole point of persisting it.
**Lesson, and it is the reason this correction exists: a result computed in a one-off script
must be re-run through the shipped harness before it is written down as a verdict.** The IC
agreed to three decimals and the AUC still crossed the threshold in the other direction.

### `_blend` was averaging engines on different scales — fixed 2026-08-22, and the fix is a CORRECTNESS change with a NULL measured effect on IC

Read the verdict before the diagnosis: **the defect below is real, directly measured, and was
silently making `REGIME_WEIGHTS` meaningless. The fix does NOT produce a measurable forward-IC
improvement, and it does not fix the coverage artifact it was partly aimed at.** Shipped as a
correctness fix on that basis, not as an accuracy gain. Do not cite it as one.

**The defect.** Four engines (`screener`/`cs`/`confluence`/`technical`) are percentile-rank
normalized inside their getters; the four probability engines (`ml`/`dl`/`breakout`/
`smart_money`) return raw `probability*100` and were not. `_blend` is a weighted AVERAGE, so it
was averaging incomparable scales. Live, 2026-08-24 snapshot, 2,075 symbols:

| engine | live range | mean | weight (BULL) | **effective ranking share** |
|---|---|---|---|---|
| `confluence_score` | 0–100 | 67.6 | 0.172 | 23.7% |
| `screener_stock_score` | 0–100 | 55.8 | 0.150 | 21.0% |
| `technical_score` | 0.1–99.9 | 50.3 | 0.137 | 14.2% |
| `dl_score` | 0–98.6 | 31.2 | 0.092 | 12.7% |
| `smart_money_score` | 0–100 | 27.6 | 0.064 | **10.9%** (403/2,075 coverage) |
| `cs_score` | 0.1–99.8 | 51.7 | 0.064 | 8.5% |
| `breakout_score` | 0.8–77.2 | 44.8 | 0.150 | 8.0% |
| **`ml_score`** | **69.1–74.1** | 73.2 | **0.172** | **1.1%** |

Influence is proportional to weight × dispersion, so **a weight was not an influence share**.
`ml` was the joint-heaviest engine contributing 1.1% of the ranking; `smart_money` — unmeasured,
19% coverage, nearest analogue significantly inverted — drew 10.9% off a 0.064 weight purely for
having the widest raw spread. **Consequence for this file's own history: the 2026-08-20
re-derivation of `REGIME_WEIGHTS` (the screener shrink, the breakout ceiling pinning) was tuning
numbers that did not control what it believed they controlled.** That does not invalidate the
screener finding itself — which rests on two independent measurements, not on the weight table —
but any future weight tuning is only meaningful after this fix.

`ml`'s collapse is episodic, not permanent, and it is not new: `_get_ml_scores` reads
`calibrated_win_probability`, whose isotonic calibrator correctly flattens in a no-edge regime.
Per-(engine, date) stddev over 38 ranker-days (2026-06-01..08-24, 138 engine-days) is bimodal —
31 observations under sd 2, the healthy mass from ~10 up, a sparse valley between — and
`ml` sits under 5 on **13 of 38 days**, `dl` 15, `technical` 7.

**The fix**, two coupled parts (`unified_ranker.py`):
1. `engine_maps_blend = {name: _normalize_to_100(m) ...}` — blend view only. `engine_maps_all`
   stays raw so the persisted `*_score` columns remain diagnostic and `breakout`'s raw
   probability still drives position sizing against its own p80/p90 thresholds.
2. `ZERO_DISPERSION_MIN_SD = 5.0` added to `drop_zero_dispersion_engines`, which previously
   tested for `<= 1e-9` range, i.e. only a PERFECTLY flat engine. **This is required BY part 1,
   not an independent tightening**: `_normalize_to_100` re-spreads any input to a uniform 0–100,
   so a collapsed engine that used to contribute a harmless 1.1% offset would, normalized,
   contribute 17.2% of pure noise. Threshold sits in the measured valley above.

**The measurement — an A/B on IDENTICAL rows, and it is a null.** Both arms reconstructed from
the stored per-engine `*_score` columns using `unified_ranker`'s own `_blend`/
`_normalize_to_100`/`drop_zero_dispersion_engines` and graded with `factor_edge.py`'s own
`_forward_returns`/`_metrics`/`_verdict`. 72,030 rows / 38 dates / 2,406 symbols; 69,687 matched
to forward prices.

| arm | h=1 IC / AUC | h=5 IC / AUC | h=21 IC / AUC | verdict |
|---|---|---|---|---|
| `OLD_prod` (eps guard, raw scales) | 0.0178 / 0.510 | 0.0434 / 0.519 | 0.0571 / 0.521 | no edge |
| `sd_only` (sd guard, raw scales) | 0.0177 / 0.512 | 0.0435 / 0.522 | 0.0570 / 0.534 | no edge |
| `norm_only` (eps guard, normalized) | 0.0172 / 0.517 | 0.0438 / 0.532 | 0.0600 / 0.539 | no edge |
| **`NEW` (both — shipped)** | 0.0177 / **0.518** | 0.0438 / **0.532** | 0.0595 / **0.539** | **no edge** |

**Rank IC is flat across all four arms**, and the paired per-date sign test says nothing:
h=1 norm wins 15/36 dates (p=0.41), h=5 16/32 (p=1.00), h=21 12/20 (p=0.50). AUC rises
consistently at every horizon (+0.008 / +0.013 / +0.018) and both parts contribute — the sd
floor carries most of the h=21 gain, normalization most of h=5 — but **nothing clears the 0.55
bar**, so `_verdict()` reads `no edge` before and after. This is the same
IC-real-but-AUC-stalls shape this file documents across six other engines.

**Three caveats that bound what the A/B can claim, stated rather than buried:**
1. **Reconstruction fidelity is only 0.5665** (Spearman, reconstructed `OLD_prod` vs the stored
   `unified_score`, 2,075 rows). Expected to be below 1.0 — `quality_gate`, `RED_FLAG_VETO`,
   `HIGH_VOL_VETO` and `factor_crowding` all multiply AFTER the blend, and the RL gate and
   tradeable-universe restriction drop rows — but 0.57 means **this graded the blend in
   isolation, not the final ranking.** The multipliers reorder heavily enough that a blend-level
   improvement need not survive to `unified_score`.
2. `base_weights` can be edge-adjusted at runtime (`edge_adjusted_weights`, flag-gated, default
   off); the A/B used raw `REGIME_WEIGHTS` for both arms. Valid as a relative comparison.
3. Only 20 dates resolve at h=21 — at this file's own `MIN_DATES_RELIABLE` boundary.

**The coverage artifact was NOT fixed, and the original claim is corrected here.** The
mean-offset effect is real: engine means ran 27.6 to 73.2, and symbols with 3 engines averaged
28.31 with 91 Sell / 0 Buy while the bottom-100 by `unified_score` averaged 4.94 engines against
6.75 universe-wide. But normalization does not remove it. Measured both ways on the same
snapshot: bottom-100 average coverage improves 4.02 → 4.84 (less extreme), while **the rank
correlation between engine coverage and score gets WORSE, +0.2163 → +0.2799.** Normalizing makes
every engine mean-50 *over its own coverage universe*, which does not make a symbol scored on 3
sub-universes comparable to one scored on 7 — and a blend over fewer engines has higher variance
either way. **The real residual is cross-universe comparability, which this fix does not
address**, and the 3-engine cohort still averages 31.08 (vs 35.59 before). Anyone picking this
up next: that, not the scale mismatch, is what is left.

**Net: ship it for correctness, do not quote it as accuracy.** Weights now mean what they say,
which is a precondition for any future tuning being interpretable; the measured forward effect
is null on IC and sub-threshold on AUC. Re-grade against live `unified_recommendations` via
`factor_edge.py` once ~20 post-fix dates accumulate (roughly late September 2026), which is the
only way to see whether the AUC drift survives the multiplier stack.

### An equal-weight composite of RAW engines — 2026-08-21 (its "first to clear USABLE" claim is RETRACTED)

⚠ **Read the "CORRECTION, same day" section ABOVE this one first** (it sits ~135 lines earlier, which is why this heading went uncorrected). Re-graded through `factor_edge.py` itself on a longer window, the composite is `no edge`, not USABLE: the IC reproduces (+0.077 at 21d) and the AUC does not (0.540 on 30 dates vs 0.558 on 25). Every "USABLE" below is retracted; the IC numbers and the ensemble reasoning stand.

The best result measured on this platform to date, and the reason it is worth reading carefully
rather than acting on immediately. Built from the **raw** engine outputs (not
`unified_recommendations`' stored/normalized copies, which behave differently — `cs_score` is
+0.061 raw vs −0.012 stored, `confluence` +0.055 raw vs −0.067 stored, i.e. the ranker's own
normalization is degrading its inputs before it blends them).

**Deliberately NO FITTING**, so this cannot be an in-sample artifact: per-date cross-sectional
RANK z-score of each engine, **equal** weights, signs fixed a priori from documented direction.
Weighting by measured IC on the same panel would be the in-sample trap this file warns about.
Graded with `factor_edge.py`'s own `_metrics`/`_verdict`.

| score | 1d IC / AUC | 5d IC / AUC | 21d IC / AUC | dates (1/5/21) | 21d verdict |
|---|---|---|---|---|---|
| `win_probability` | +0.035 / 0.495 | +0.078 / 0.529 | +0.126 / 0.541 | 45/41/25 | no edge (AUC) |
| `confluence_ns` | +0.018 / 0.517 | +0.059 / 0.548 | +0.069 / **0.556** | 39/35/19 | LOW-DATA |
| `prob_up_5d` | +0.017 / 0.495 | +0.042 / 0.516 | +0.084 / 0.533 | 26/22/14 | LOW-DATA |
| `cs_score` | +0.021 / 0.510 | +0.030 / 0.514 | +0.020 / 0.507 | 45/41/25 | no edge |
| `signal_score` | −0.000 / 0.504 | +0.005 / 0.505 | +0.014 / 0.512 | 45/41/25 | no edge |
| `breakout_probability` | −0.005 / 0.506 | −0.006 / 0.521 | −0.014 / 0.525 | 30/26/10 | LOW-DATA |
| **`composite_all`** (all 6, no selection) | +0.021 / 0.521 | +0.054 / 0.546 | **+0.081 / 0.562** | 45/41/**25** | **USABLE** |
| `composite_pos` (the 4 positive ones) | +0.025 / 0.519 | +0.061 / 0.544 | **+0.088 / 0.561** | 45/41/25 | **USABLE** |

**Lead with `composite_all`, not `composite_pos`.** `composite_pos` selects the 4 engines that
scored positive *on this same panel*, which is a mild selection effect; `composite_all` takes all
six with no selection at all and still clears the bar. That the unselected version works is the
stronger claim.

**Why it works, checked rather than assumed — the engines really are independent.** Pairwise
Spearman on the z-scored panel: max |rho| = **0.293** (`cs_score`/`breakout_probability`), next
0.281, 0.273; most pairs under 0.1; `prob_up_5d` is under 0.05 against everything. Uncorrelated
signals with individually positive IC are exactly the case where equal-weighting should beat any
component, and here it does: the composite clears AUC 0.55 at 21d, which **no single engine
does** (`win_probability` has the highest IC of any component, +0.126, and still fails on AUC at
0.541). This is a genuine ensemble effect, not a restatement of the best member.

**Head-to-head vs `unified_score` is directionally strong but NOT yet significant**, and the
reason is `unified_recommendations_history`'s short pre-market history, not the composite:
paired on identical rows, `composite_all` beat `unified_score` on 3/3 dates at h=5 (mean IC delta
**+0.045**, sign-test p=0.125) and 5/7 at h=1 (p=0.227). Only 3-7 comparable dates exist. Re-run
once ~20 accumulate.

**⚠ This is IC, NOT a tradeable edge, and this file has been fooled by exactly that before**
(`delivery_pct`: quintile spread t=+7.82 and still **dead** long-only net of costs). Turnover
measured, not guessed: **91% one-way per 21d rebalance** (96%/86% on the two observable
transitions, top-50, ≥₹1cr ADT20) — high, the same churn shape as the `gap_down`/`gap_up`
turnover trap, but at a 21d cadence that annualizes to only **3.28%/yr @15bps and 5.46%/yr
@25bps**, versus gap_down's 5.6-13.7%/yr at faster rebalances. So the drag is plausibly
survivable here where it was not there — *plausibly*, because the gross number to compare it
against has not been computed.

**The binding constraint is calendar, and it is severe: only 2-3 NON-OVERLAPPING 21d periods
exist** (46 usable dates). The 25-date 21d reading above is on **overlapping** windows, so its
observations are autocorrelated and any t-stat from it is optimistic — same caveat this file
already applies to every h=5 overlapping read. A real `factor_backtest.py` cost-aware run needs
≥63 eligible sessions and cannot run yet, exactly as `win_probability` and `earnings_beat_yoy`
hit the same wall.

**Consequently NOT wired into `unified_ranker.py`, and that is deliberate.** Building production
scoring on a factor that has never survived a cost-aware test is the precise build-first-measure-
later pattern this file exists to prevent — and the reverted "Smart Money Override" is the
in-repo precedent for what that costs. The correct next step is to let it accumulate and grade it
through the cost-aware harness at ~12 months (roughly 2027-06), then decide. Until then the
honest status is: **the most promising signal measured on this platform, and still unproven.**

### The ML training label switched to a cost-aware triple barrier, and promotion now gates on realized forward IC — 2026-08-21

Three coupled changes, in the order they had to happen. Every number below is measured live.

**1. `ml_ensemble.py` was training on a label that could not mean money.** The default was
`label='horizon'` → `signal_outcomes.outcome`, which for `signal_source='technical'` is 100%
`label_definition='path_barrier'` — the max-favourable-excursion rule this file already warns is
not comparable to a terminal return. Its properties are disqualifying on their own:

| label | training rows | base rate | median `return_pct` | mean `return_pct` |
|---|---|---|---|---|
| `horizon` (path_barrier / MFE) | 54,211 | **0.7165** | +3.69% | +61.72% |
| **`triple_barrier`** (`signal_excursions.tb_label`) | **180,849** | **0.4007** | **0.00%** | +15.70% |

A 71.65% base rate with a **+3.69% median "return" on a WIN/LOSS label** is the tell: it books a
win for a name that merely traded through a level intraday and gave it all back. `signal_outcomes`
at h=15 reads 18,096 WIN / 2,476 LOSS (88%) at an average "return" of +18.8%. **A model trained on
that predicts volatility, not profit.**

**Nothing had to be built.** `exit_labeler.py` has written a López de Prado triple-barrier label
(`tb_label`) all along — vol-scaled asymmetric barriers (`TB_K_UP=2.0` / `TB_K_DN=1.0`, i.e. 2:1
reward:risk on ±ATR) with a `TB_COST_FRAC=0.15·atr_pct` neutral band, so a "win" is a trade that
cleared its stop AND its costs — and `ml_ensemble.py` already accepted `--label triple_barrier`. It
was populated on **294,518 of 333,177 `signal_excursions` rows** and had simply never been
selected: `queues.ts:1318` ran `--train --tune --score` with no `--label`, taking the `'horizon'`
default. Flipped the default and pinned it explicitly at both `queues.ts` call sites rather than
writing anything new.

Contamination checked before trusting the label, not after: `signal_excursions.horizon_close_pct`
maxes at **+27,400%** (RNAVAL, from a stale `entry_price` of 2.30 in `signal_outcomes`). That is
**183 of 333,177 rows = 0.055%**, and `tb_label` is an ordinal barrier-touch label, so magnitude
outliers cannot move it. Usable as-is; the `entry_price` defect is real but separate and untouched.

**2. The honest label's CV lands exactly on the incumbent's live grade — that is the whole point.**
Trained live (`--train --dry-run --label triple_barrier`, 180,849 samples):

| | CV (purged-OOF) | held-out test | live realized `hit_auc` |
|---|---|---|---|
| `horizon` incumbent (`model_registry` id=220) | **0.7664** | 0.6767 | **0.493 / 0.512 / 0.535** @ 1/5/21d |
| **`triple_barrier` (new)** | **0.5203** | **0.5384** | not yet deployed |

**0.7664 was the best CV of all 59 registered ensemble candidates, and it was measuring the
label's easiness.** The new 0.5203 reproduces the live number `factor_edge.py` has been reporting
all along. This does not make the model better — it was always this good — it makes the reported
number true, which is the precondition for any promotion gate to mean anything.

**3. The gate could not have adopted the new label, so it had to be fixed in the same change.**
`promote_or_register()` gates on `cv_roc_auc` vs the active baseline + `PROMOTION_MARGIN`. A
`triple_barrier` candidate at 0.52 can never clear a `horizon` baseline at 0.7664 — **not on merit,
by construction**, because the two numbers grade different targets. Left alone, flipping the label
would have frozen promotion permanently and looked exactly like "accuracy is stuck".
`staleness_override_applies()` cannot break it either: that needs `age_days>=7` AND
`rejections>=10`, and a model that keeps winning on CV never accumulates rejections.

Two "the baseline's CV is not evidence" overrides added (`model_promotion.py`'s
`live_edge_verdict()` / `live_edge_is_unproven()`, deliberately the same shape as the existing
staleness valve):

- **label changed** — CV is only comparable within one target, so the CV bar is not applied.
- **live edge unproven** — the incumbent's own realized forward reading in `factor_edge_history`
  fails `|rank_IC| >= 0.03 AND hit_AUC >= 0.55`. Those thresholds are `factor_edge.py`'s own
  `_verdict()` bar, reused rather than re-picked, so this gate and this file can never disagree
  about whether something has an edge.

Conservative in three tested ways: a **never-graded** column returns "not unproven" (unmeasured is
not measured-and-bad); a reading under **20 dates** (`MIN_DATES_RELIABLE`) cannot override; and a
**NaN candidate `cv_auc` never rides either override** — with the CV comparison bypassed nothing
else would catch it, and `float(nan or 0.0)` is NaN, not 0.0 (this repo's own `float(x or 0)`
trap). The reading takes `MAX` over horizons, i.e. it is generous to the incumbent, so an override
fires only when even its best horizon fails.

**4. `mc_pricefeed_daily` wired in as an as-of fallback — 14 features go from 100% NULL to real.**
`technical_signals`' `mc_*` copies land on roughly 1 date in 20; `mc_pricefeed_daily` carries the
same MoneyControl fields for **2,243 symbols on every trading date** (40 dates, indexed
`(symbol, date DESC)`). COALESCEd so the `ts` copy still wins where it has a value, on the same
`<= signal_date` + 7-day-floor PIT convention as the sibling `technical_signals` LATERAL, applied
to the training AND scoring queries in one edit. Measured over the 180,849 training rows:

| columns | before | after |
|---|---|---|
| `mc_del_pct_3d/5d/20d`, `mc_ind_pe`, `mc_pe_vs_ind`, `mc_price_cash`, `mc_consensus_eps/pe/pb`, `mc_eps_vs_cons`, `mc_pe_fwd_discount`, `mc_circuit_dist_pct`, `mc_cagr_3y/5y/10y` — **14 cols** | **0.00%** | **41.7–76.1%** |
| `mc_ma30/50/150/200_dist_pct`, `mc_52w_high/low_dist_pct`, `mc_days_from_52wh`, `mc_vol_ratio`, `mc_3d_return`, `mc_ytd_return` — 11 cols | 87.5–92.8% | 91.4–95.7% |

⚠ **This is a coverage measurement, NOT an edge claim.** Nothing has graded the retrained model
yet, and this file's own standing findings are that a real feature is not a tradeable one. The
honest expected effect is small — see the sweep below for why.

**5. What is actually limiting cross-sectional AUC, swept rather than assumed.** Of the **421
features** in the live training matrix, **116 carry no usable stock-ranking information**:

- **36 globally constant** — one value for every stock on every date, pure dead weight. Three
  clusters, and none is a new bug: the options block (`iv_skew`, `call_wall_dist_pct`,
  `put_wall_dist_pct`, `near_expiry_gamma`, `near_call_wall`, `near_put_wall`, `nt_near_max_pain`,
  `nt_oi_x_score`, `cheap_opts_rs`, `iv_near_results`, `index_bull_gex` — options cover only ~210
  F&O names, so they vanish in a 2,200-symbol join); the analyst-revision block (`eps_rev_3m`,
  `target_rev_3m`, `analyst_chg`, `eps_rev_x_score`, `eps_rev_x_rs`, `analyst_x_score` — the
  calendar constraint this file already documents, needing ~76d of `analyst_estimates_history`);
  and `is_nifty50`/`is_nifty100`, `pledge_chg_90d`/`pledge_deleveraging`/`pledge_distress`,
  `wc_good`/`wc_bad`/`ccc_trend_norm`, `mc_cp_*`, `mc_del_acceleration`, `mc_fno_eligible`,
  `positive_turnaround`, `pead_confirmed`, `eps_miss_after_run`, `mmi_extreme_fear`.
- **28 with zero cross-sectional variance on ≥99% of dates** — `india_10y`, `usdinr_ret`,
  `nikkei_ret`, `hangseng_ret`, `fii_net_today`, `nifty_basis`, `results_season`, `mmi_norm`,
  `days_to_fno_expiry`, … These are **market-wide by design and are NOT bugs**, but AUC and
  rank-IC are purely cross-sectional, so they cannot move either metric even in principle. ~7% of
  the feature budget is spent describing the regime, not ranking stocks.
- **52 flat on 80–99% of dates** — the genuinely fixable class: `eps_ttm`/`pe_ttm`/
  `pe_pct_rank_252d`/`pb_pct_rank_252d`/`div_yield_ttm` (flat on 93.1% of dates), the `*_tl`
  Trendlyne block (`adx_tl`, `mfi_tl`, `ret_1m/3m/6m/1y_tl`, … 95.8%), and
  `roe_annual`/`roce_annual`/`ebitda_margin`/`np_margin`/`rev_growth_yoy_q`/`np_growth_yoy_q`/
  `analyst_upside_pct`/`analyst_count_log`/`analyst_buy_pct_tl` at **nunique=2, flat on 98.6%**.

⚠ **STALE — spot-checked live 2026-08-27 and the "36 globally constant" list is already wrong in
part. This sweep was NOT re-run by the 2026-08-27 full re-measurement** (that pass re-ran
`factor_edge`/`factor_backtest`/`assembly_ablation`/`blend_walkforward`/`screener_combo_finder`
only). Of the 10 named-constant features that exist as raw `technical_signals` columns, checked on
the last COMPLETED day (2026-08-26, 2,197 rows — a partial same-day read gives the wrong answer
here, and did):

| feature | nonnull | distinct | status vs 08-21 |
|---|---|---|---|
| `call_wall_dist_pct` | 159 | **152** | **now VARIES** |
| `put_wall_dist_pct` | 159 | **154** | **now VARIES** |
| `mc_del_acceleration` | 1,855 | **1,625** | **now VARIES** |
| `mc_fno_eligible` | 2,062 | **2** | **now VARIES** |
| `iv_skew` | 210 | 1 | still constant |
| `near_expiry_gamma` | 2,197 | 1 | still constant |
| `is_nifty50` / `is_nifty100` | 2,197 | 1 | still constant |
| `pledge_chg_90d` | 0 | 0 | still all-NULL |
| `positive_turnaround` | 1,978 | 1 | still constant |

**`mc_del_acceleration` and `mc_fno_eligible` are the exact two this entry called "cheap follow-ups
identified but deliberately not built" — they have since been populated.** The two options columns
now vary but are still NULL on 93% of the universe, so the "vanishes in a 2,200-symbol join" point
stands even though "globally constant" no longer does.

**The analyst-revision block is still calendar-blocked, as predicted:** `analyst_estimates_history`
spans 2026-06-21 -> 2026-08-23 = **63 days** against the ~76 `eps_rev_3m` needs, i.e. ~13 more days
(the ~2026-09-05 estimate was about right).

**Do not quote "116 of 421" as current.** At least 4 of the 36 have flipped; the other 17 named
features are derived inside `build_features()` and were not checkable without re-running the full
sweep, which this spot-check did not do. Re-run the sweep before citing any number here.

⚠ **Sweep re-run for real, 2026-08-27 evening (`load_training_data()` + `build_features()`
executed directly against production, not spot-checked columns) — 46 globally-constant / 421,
and one real bug found and fixed as a direct result.** 207,896 rows / 76 dates / 318 raw columns
in, 421-feature matrix out. Every one of the 46 constant features was checked against the SQL:
43 are genuinely NULL/near-constant upstream (calendar-blocked analyst-revision columns, sparse
Trendlyne `_tl` block, calendar-blocked pledge/working-capital columns — all already documented
above) — but **`call_wall_dist_pct`, `put_wall_dist_pct`, and `near_expiry_gamma` were never in
the SELECT at all**, in any of the 5 parallel query sites (`load_training_data` x2,
`load_pending_signals`, `incremental_update` x2). `num(col, default)`'s own fallback —
`pd.Series(default, index=df.index)` when the column is absent from the dataframe, not just
NULL per-row — silently manufactured a constant for every row, indistinguishable from genuine
NULL, even though `call_wall_dist_pct` has real data back to 2026-05-21 (42 distinct dates).
**Fixed** (all 5 SELECT sites, both `use_postgres()` branches): re-ran the identical sweep
before/after, raw columns 318→321, dead-feature count 46→41 (the 3 fixed columns plus their 2
derived flags `near_call_wall`/`near_put_wall`, which now inherit real variation). 55 existing
`test_ml_ensemble*.py` tests still green. **Not claimed as an AUC fix** — a feature going from
constant to real is a precondition for it to help, not proof it does; needs a retrain and an
honest `factor_edge.py`-style re-grade before that claim can be made, and options-wall coverage
is inherently bounded to F&O-eligible symbols (~210 of 2,200+). Full derivation and the debunked
claims from the same-day audit that led here: `docs/audit-findings.md` AF-20260827-16/17.

**Consequence, and the useful conclusion of this pass: the ceiling is not a missing data source.**
Adding features to a matrix where 116 of 421 already cannot rank anything is not the lever — which
is consistent with this file's standing "combining/reweighting reduced performance in every case
tested" finding, and with the shared-AUC-ceiling result recorded above. Two cheap follow-ups
identified but **deliberately not built**: `mc_fno_eligible` is now derivable from
`mc_pricefeed_daily.fno_lot_size > 0`, and `mc_del_acceleration` from the newly-populated
`del_pct_3d`/`del_pct_20d` — the second was skipped because deriving it here with a formula that
might disagree with the fetcher's own definition trades a dead feature for a silent inconsistency.

**No `factor_backtest.py` run applies to this diff, and that is not an omission** — it measures
price-panel factor edge and has no code path reading `ml_ensemble`'s label, `technical_signals`'
ML columns, or `model_registry`, so it would measure something unconnected (the "evidence-shaped
but meaningless artifact" `recurring-bugs.md` warns about). The applicable measurements are the
four tables above, all from live production. **The real verification is still pending and is a
calendar constraint:** the retrained model has to be promoted, score live, and then be re-graded
via `factor_edge.py` against `technical_signals.win_probability` once ~20 fresh dates accumulate
(roughly late September 2026). Until then the honest status is: **the reported number is now
trustworthy, and the model's quality is unchanged.**

### Decomposing the blend on IDENTICAL rows — 2026-08-21, underpowered, one real blocker found

Follow-up to the "highest-value next step" the shared-ceiling section below flags: what does the
non-linear assembly do to inputs that individually aren't zero. Measured, not argued, on
`unified_recommendations_history` pre-market snapshots only (`EXTRACT(hour FROM generated_at) <
3.75`, earliest run per `(symbol, date)` — the most conservative entry), reusing `factor_edge.py`'s
own `_forward_returns`/`_metrics`/`_verdict` and `unified_ranker.py`'s own `_normalize_to_100`/
`_blend`/`REGIME_WEIGHTS` rather than reimplementing either. 17,150 rows / 2,248 symbols / 8 dates;
15,081 matched to forward prices.

| score (same rows) | h=1 rank IC | h=1 AUC | dates | h=5 rank IC | dates |
|---|---|---|---|---|---|
| `confluence_score` | **+0.0365** | 0.527 | 6 | **+0.1245** | 2 |
| `technical_score` | +0.0051 | 0.501 | 6 | +0.0473 | 2 |
| `ml_score` | −0.0040 | 0.488 | 6 | +0.0376 | 2 |
| `screener_stock_score` | +0.0131 | 0.507 | 6 | +0.0174 | 2 |
| `breakout_score` | −0.0003 | 0.515 | 6 | +0.0258 | 2 |
| `cs_score` | −0.0135 | 0.508 | 6 | +0.0135 | 2 |
| `smart_money_score` | −0.0021 | 0.496 | 6 | −0.0509 | 2 |
| reconstructed 7-engine blend | +0.0180 | 0.515 | 6 | +0.0818 | 2 |
| **stored `unified_score`** | **+0.0127** | 0.507 | 6 | **+0.0294** | 2 |

**Read the power before the point estimates: h=5 has only TWO dates and must not be quoted.**
Everything below rests on h=1's 6 dates, which is itself well under this file's own 20-date bar.

**The one result that clears a real test: `confluence_score`'s per-date rank IC is POSITIVE on
6 of 6 dates** (+0.0184, +0.0290, +0.0534, +0.0866, +0.0118, +0.0199) — sign test p=0.016, and it
is the single strongest component at both horizons. It also beat `unified_score` on 5 of those 6
dates (p=0.11, not significant). Consistent in direction with the confluence composite's existing
entry below (+0.019/+0.056/+0.067 at 1/5/21d).

**The blend-vs-unified delta did NOT reproduce as a real effect and is explicitly NOT claimed.**
Mean IC looks damning (+0.0818 → +0.0294 at h=5), but per-date the reconstructed blend beat
`unified_score` on only **3 of 6** dates at h=1 (sign test p=0.66). The mean-IC gap is carried by
two dates, not by a consistent mechanism. The multiplier stack's own rank IC vs forward return is
**+0.0017** at h=1 — i.e. it carries essentially no return information — which is *consistent* with
the "variance injected into the ranking" hypothesis but does not establish it at this sample size.

⚠ **The reconstruction is a 7-engine blend against a live 8-engine one, and that is a real
blocker, not a caveat to wave through: `unified_recommendations_history` does not store
`dl_score`.** `unified_recommendations` has all 9 score columns; its append-only history twin has
8 (no `dl_score`, plus a `fundamental_score` that is not an engine). `dl` carries 0.137 weight in
HIGH_VOL and 0.093 in SIDEWAYS, so omitting it changes `_blend`'s renormalization — which is why
the implied multiplier `unified_score / reconstructed_blend` has **p90 = 1.287 and p95 = 1.618**
when every multiplier in `unified_ranker.py` is ≤ 1.0 (`quality_gate` ≤1, `RED_FLAG_VETO_MULT`
0.5, `HIGH_VOL_VETO_MULT` 0.7, `FACTOR_CROWDING_DISCOUNT` 0.9). A ratio above 1 is arithmetically
impossible for the real multiplier stack and is proof the reconstruction is incomplete, not
evidence about the ranker. **Consequence: the ranker's own append-only audit table cannot
reconstruct the ranker's own blend.** Until `dl_score` is added to
`unified_recommendations_history`, this decomposition cannot be done cleanly by anyone, at any
sample size — fix that before re-running this, and treat the delta numbers above as
unattributable in the meantime.

**Nothing was changed in any scoring path on the strength of this** — no weight, threshold,
classification or veto was touched, so no `factor_backtest.py` run applies (same reasoning as the
`_log_recommendations`/`seed_screener_catalog` entries above). Re-run once `dl_score` is captured
and ~20 pre-market dates have accumulated (roughly mid-September 2026 on the current cadence).

### The shared-ceiling pattern, tested rather than argued — 2026-08-20

The paragraph above raised two live hypotheses (shared calendar confound vs. a real market-
efficiency ceiling) without settling either. Tested both directly, plus a third that wasn't yet
considered, live production 2026-08-20T12:5x IST.

**H1 — are the 5 engines actually independent, or 5 restatements of the same underlying
technical signal?** If redundant, their agreement is unsurprising (correlated tests of a null
look correlated). Pulled all 5 raw scores onto shared `(symbol, date)` rows (58,363 rows / 36
dates with all 5 present) and computed Spearman correlation between every pair:

| pair | rho |
|---|---|
| `win_probability` vs `cs_score` | +0.004 |
| `win_probability` vs `signal_score` | −0.128 |
| `win_probability` vs `prob_up_5d` | +0.244 (the strongest pair in the matrix) |
| `win_probability` vs `ml_breakout_probability` | +0.060 |
| `cs_score` vs `signal_score` | −0.022 |
| `cs_score` vs `ml_breakout_probability` | +0.014 |
| `signal_score` vs `ml_breakout_probability` | +0.142 |

**H1 is refuted, and refuted in the direction that makes the original finding STRONGER, not
weaker.** True redundancy would show rho well above 0.5; instead every pair is near zero, one
pair is weakly negative, and the strongest link (`win_probability`↔`prob_up_5d`, two of the most
architecturally different engines here — a gradient-boosted ensemble and a BiLSTM) is still only
+0.244. These are five genuinely independent attempts at the same prediction problem, not one
signal counted five times.

**H2 — was the ~3-month measurement window (2026-05-16→08-20) an unusually low-dispersion,
rangebound stretch that would mechanically cap every model's AUC regardless of true skill?**
Computed daily cross-sectional std of 1d returns across the liquid universe, measurement window
vs. the prior 16 months (2025-01-01→2026-05-15, `is_suspect`-excluded):

- Measurement window: mean **3.284%**, median 2.551% (n=69 trading days)
- Prior 16 months: mean **2.957%**, median 2.481% (n=340 trading days)
- Ratio: **1.111** — the measurement window had MORE cross-sectional dispersion than the prior
  16 months, not less.

**H2 is refuted.** If anything there was more signal to find during this window than usual, not
less — a low-dispersion-window explanation would need the ratio well below 1, and it's above.

**H3 — is the observed AUC (~0.51–0.55) mechanically what a Spearman IC of ~0.05–0.10 always
looks like through a binary-classification lens, or is something in the live data suppressing
AUC specifically, beyond what the IC alone implies?** Simulated paired (score, forward-return)
data via a Gaussian copula at each engine's measured Spearman IC and matched sample size, built
the same `xs_N > 0` binary label `factor_edge.py`'s `_metrics()` uses, and compared simulated AUC
to what was actually measured:

| engine (horizon) | measured IC | measured AUC | simulated AUC (mean, 5–95% range) |
|---|---|---|---|
| `win_probability` (1d) | 0.044 | 0.492 | 0.521 [0.514, 0.527] — **measured below range** |
| `win_probability` (5d) | 0.077 | 0.513 | 0.537 [0.530, 0.544] — **measured below range** |
| `win_probability` (21d) | 0.103 | 0.537 | 0.549 [0.542, 0.557] — within range |
| `cs_score` (5d) | 0.062 | 0.512 | 0.530 [0.524, 0.536] — **measured below range** |
| `ml_breakout_probability` (native h7) | 0.082 | 0.553 | 0.539 [0.532, 0.546] — within range |
| `prob_up_5d` (native 5d) | 0.047 | 0.518 | 0.522 [0.516, 0.529] — within range |
| `confluence_non_screener` (21d) | 0.067 | 0.543 | 0.532 [0.526, 0.539] — within range |

**H3 is mostly confirmed, with one real secondary finding.** For 4 of 7 reads (all the 21d/native
non-1d/5d horizons), the measured AUC is exactly what a Gaussian-copula relationship predicts
given that IC — **not a separate phenomenon at all.** A Spearman IC of 0.05–0.10 mechanically
caps AUC around 0.52–0.55 for data this size; that ceiling is a property of the correlation
magnitude itself, not a fixable measurement artifact, and no amount of tuning the AUC threshold
or classification approach changes it — the fix would have to raise the IC itself (need roughly
IC ≥ 0.15 before AUC durably clears 0.55–0.57 at this sample size). **The 3 reads that undershoot
even the idealized simulation are all the SHORT-horizon ones (`win_probability` 1d/5d, `cs_score`
5d)** — consistent with real short-horizon Indian-equity returns being more fat-tailed/skewed
than a Gaussian copula assumes, making binary classification specifically (not rank correlation)
harder at 1-5d than at 21d, where returns are closer to Gaussian by aggregation. A modest,
genuine effect, not a bug.

**The finding that actually matters most for what to do next didn't come from any of the three
hypotheses above — it came from comparing the individual engines to `unified_score` itself.**
Each of the 5 independently-built, uncorrelated engines carries real, positive, nonzero IC
(0.044–0.103 depending on engine/horizon). `unified_score` — `unified_ranker.py`'s blend of all
of them plus more — has 5d rank IC **≈ 0.0001** (the platform's own long-standing headline
number, top of this file). **A sensible combination of several independent, weakly-positive,
uncorrelated signals should show IC at least as good as its best component, typically better**
(classic ensemble variance-reduction) — instead the blended output is indistinguishable from
noise while its own ingredients individually are not. This does not contradict the existing
"reweighting reduced performance in every case tested" finding elsewhere in this file — that
finding is about adjusting the LINEAR weights, and the weights are not the only thing standing
between the components and the blend. `unified_ranker.py` layers multiple non-linear steps on
top of the linear weighted sum before `unified_score` is finalized — the crowding-discount
multiplier (`factor_crowding_multiplier`, fired on 98.6% of the universe when `mf_*` inputs went
constant, per `recurring-bugs.md`), regime-conditional multipliers, and veto/override logic
(the reverted "Smart Money Override" that bypassed the `high_vol` veto, also in `recurring-bugs.md`)
are exactly the kind of machinery that can take several individually-real weak signals and wash
them out to zero without any single linear weight being wrong. **This is the next concrete
research question this analysis surfaces**: not "do we need a better model" (five independent,
real, if weak, ones already exist) but "what is the non-linear assembly logic between the
component engines and `unified_score` doing to a set of inputs that individually aren't zero."
Tracing that is a scoped, debuggable engineering question, not a market-efficiency dead end —
not attempted in this pass; flagged here as the highest-value next step.

### `screener`'s weight traced and shrunk 2026-08-20 — root cause of most of the gap, not all of it

Traced the "highest-value next step" above rather than leaving it flagged. Read `unified_ranker.py`'s
actual blend end to end: `REGIME_WEIGHTS` gives `screener` 0.20-0.40 in every regime — the single
HEAVIEST-weighted engine of all 8, always. Two decisive tests, live production, same session:

1. **A natural experiment already built into the schema.** `confluence_signals.confluence_score`
   (raw, still used by the standalone Confluence page/`intraday_ranker.py`) is `screenerComponent
   (0-60) + trend(0-15) + volume(0-10) + sector(0-8) + fundamental(0-12)` — the SAME four
   non-screener sub-scores already graded above (the "confluence_non_screener" row), PLUS the
   screener component `_get_confluence_scores` deliberately strips out. Grading the raw,
   screener-included version against the stripped version, same construction, same dates:
   screener-included is worse at every horizon (1d +0.019→+0.012, 5d +0.056→+0.040, 21d
   +0.067→+0.044 rank IC) — direct, controlled evidence the screener component is actively
   harmful, not just redundant, corroborating the existing "screener bullish consensus IC
   -0.027, t=-2.36" finding from a completely different construction.
2. **A from-scratch reconstruction of the linear blend itself.** Replicated `_normalize_to_100`
   (percentile rank) and `_blend` (per-symbol renormalization over present engines) exactly,
   using the 6 historically-reconstructable engines (`ml`/`cs`/`confluence`/`technical`/`dl`/
   `breakout`, screener and smart_money excluded — no historical reconstruction available for
   either) at BULL regime weights: **IC +0.037/+0.081/+0.100 at 1d/5d/21d, AUC up to 0.555 —
   clears `USABLE` at 21d.** Dramatically higher than `unified_score`'s own live headline number
   (5d rank IC ~=0.0001). This is what proved the components genuinely combine into something
   real, and motivated tracing screener's weight specifically rather than concluding the blend
   can't work at all.

⚠ **The weight table below is the 2026-08-20 state and is NO LONGER LIVE — two further targeted shrinks landed after it, and `unified_ranker.py`'s `REGIME_WEIGHTS` is the authority.** Verified 2026-08-27: a SECOND screener shrink (2026-08-21, same policy, screener BULL 0.15 → 0.075) and a THIRD shrink halving **`ml`** (2026-08-24, freed weight redistributed proportionally, `breakout` pinned). Live BULL today reads screener 0.08445 / ml 0.107098 / confluence 0.214195 / technical 0.171356 / dl 0.114237, not the row below. Each later shrink carries its own pre-declared evidence gate in `unified_ranker.py`'s own comment block (the 2026-08-24 one shipped arm A, ml×0.5, dIC +0.0019, paired t=+2.05, and explicitly rejected arms B and C) — **that block, not this table, is the derivation record for the current numbers.** The table is kept unedited as the dated record of the first shrink; no number in it has been re-derived here.

**Fixed**: applied this platform's own existing `ENGINE_EDGE_SHRINK = 0.5` policy (already used
by `edge_adjusted_weights`/`load_engine_edge_verdicts` for exactly this situation, just gated on
a `factor_edge_history` verdict against `unified_recommendations` that's stuck at 1 date and
can't fire yet) directly to `screener`'s weight in every regime, redistributing the freed weight
proportionally over the other 6 non-pinned engines. `breakout` deliberately excluded from the
redistribution and pinned at its exact prior value in every regime — it has its own independent,
audit-derived weight ceiling (`TestBreakoutWeightCeiling`, `scripts/check_load_bearing_
constraints.py`'s `BREAKOUT_WEIGHT_CEILING`) for an unrelated reason (momentum measured
net-negative after costs, mom21 -0.53%/5d t=-3.21), and a naive proportional scale-up would have
silently pushed it above that ceiling in all 5 regimes. New weights, per regime:

| regime | screener (was) | ml | cs | confluence | technical | dl | breakout (pinned) | smart_money |
|---|---|---|---|---|---|---|---|---|
| BULL | 0.15 (0.30) | 0.172 | 0.064 | 0.172 | 0.137 | 0.092 | 0.15 | 0.064 |
| BEAR | 0.175 (0.35) | 0.214 | 0.065 | 0.214 | 0.109 | 0.109 | 0.05 | 0.065 |
| HIGH_VOL | 0.10 (0.20) | 0.137 | 0.057 | 0.137 | 0.274 | 0.137 | 0.10 | 0.057 |
| CRASH | 0.20 (0.40) | 0.221 | 0.068 | 0.172 | 0.110 | 0.110 | 0.05 | 0.068 |
| SIDEWAYS | 0.16 (0.32) | 0.186 | 0.065 | 0.186 | 0.116 | 0.093 | 0.13 | 0.065 |

Full derivation, exact reconstruction methodology, and both test scripts (deleted after use, per
this file's convention): see `unified_ranker.py`'s `REGIME_WEIGHTS` comment block, which carries
the same citation. Negative-controlled: the one test asserting the old screener weights
(`test_regime_weights_sum_to_one`) was updated to the new values and a fixture riding a
razor's-edge score (~70.02 under the old weights, discovered because it broke under the new
ones) was strengthened to a genuinely unambiguous case rather than patched to merely pass again.
173 tests across the unified-ranker test files pass under the new weights.

**What this does NOT claim**: the reconstructed 6-engine blend (+0.037 to +0.100 IC) is still
well short of proving `screener` alone explains the full gap down to `unified_score`'s live
~0.0001 — the natural experiment showed a real but moderate drag (roughly 25-30% relative,
not annihilation), and `screener` at its full 20-40% live weight is more dominant than its ~57%
share of `confluence_score`'s internal composition, but the arithmetic wasn't carried that far.
`quality_gate`/`RED_FLAG_VETO`/`HIGH_VOL_VETO` (the latter independently validated, t=-3.00, the
platform's single most robust finding) sit downstream of the blend and were read but not
individually measured for their effect on rank-IC specifically in this pass — they're selective,
economically-defensible demotions rather than screener's broad, established-negative one, so
they were deprioritized, not ruled out. **This could not be validated retroactively** — past
`unified_recommendations` rows were generated under the old weights, so the real test is a fresh
live `unified_ranker.py` run once deployed, re-graded via `factor_edge.py` against
`unified_recommendations` the same way `win_probability`/`smart_money_score` were, once ~20+
dates have accumulated. Re-check then, and read the veto/gate layers next if the gap remains
larger than screener's traced share of it.

### `win_probability`'s "AUC never clears 0.55" finding was itself a mismatched-target artifact — 2026-08-20

Every grading of `win_probability` in this file so far — the original preliminary read, the
2026-08-20 re-measurement, and the cross-engine "shared ceiling" H3 test above — tested it
against **terminal cross-sectional excess return** (`factor_edge.py`'s standard construction).
Read `ml_ensemble.py`'s `load_training_data()` to check what it's actually trained to predict,
prompted by the same "verify the target before trusting the grade" instinct that already
corrected `breakout_classifier`/`movement_predictor`/`confluence_ml_engine` earlier today. The
default label is `so.outcome` (WIN/LOSS/STOP_LOSS) filtered to `signal_source = 'technical'` —
checked live, **100% of that slice is `label_definition = 'path_barrier'`**, the path-based
max-favorable-excursion rule this file's own panel-spec section already warns is structurally
different from a terminal return (see "Accuracy comes from realized returns" section: technical-
sourced path_barrier outcomes showed 88-91% win rate against confluence-sourced terminal_pct2's
41-44%, same calendar window). `win_probability` was never trained to predict a terminal h-day
return — grading it that way is the identical native-target mismatch already found and fixed for
three other engines today.

Re-graded against its own real training label — joining `technical_signals.win_probability` to
`signal_outcomes.outcome` (`signal_source='technical'`, `label_definition='path_barrier'`,
decisive WIN/LOSS only, same exclusion convention this file already applies), live production:

| horizon | rank_IC (vs own label) | hit_AUC (vs own label) | n | dates | win rate overall | win rate top-decile-by-score |
|---|---|---|---|---|---|---|
| 1d | 0.120 | **0.617** | 10,145 | 60 | 39.5% | 55.9% |
| 5d | 0.107 | **0.600** | 15,568 | 63 | 75.1% | 69.2% |
| 15d | 0.106 | 0.552 | 19,715 | 60 | 87.9% | 89.7% |

**1d and 5d both clear `USABLE` cleanly** (needs `|IC|>=0.03` AND `AUC>=0.55`) — a materially
different result than every prior reading of this column, and the strongest classification power
measured for any engine in this file. AUC is class-balance-invariant in principle, so this is a
real, meaningful discriminative signal against what the model actually learned, not an artifact
of the label's own skewed base rate.

**Read this precisely — it does NOT reverse the "don't trade `win_probability`" verdict, and one
number in the table above is a genuine caveat, not just color.** Three things:

1. **The h=5d top-decile win rate (69.2%) is LOWER than the overall win rate (75.1%).** A
   genuinely well-behaved predictor should show top-decile-by-score win rate strictly above the
   base rate at every horizon; it does at 1d (55.9% vs 39.5%) and roughly at 15d (89.7% vs
   87.9%, barely), but inverts at 5d. Consistent with a real but non-monotonic relationship, or
   the model doing most of its work distinguishing the middle of the distribution rather than
   cleanly separating the top decile — not investigated further this pass, but it means "AUC
   0.60 at 5d" should not be read as "top-scored names win 60%+ of the time," which it doesn't.
2. **`path_barrier`'s own base rate (75-88% "win" at 5d/15d) is itself inflated by the barrier
   construction**, per this file's own already-established finding on that exact label
   definition — a wide-target/tight-stop asymmetry can make "WIN" easy to achieve independent of
   real predictive skill. A genuinely unskilled score could still show positive AUC against its
   own easy-to-satisfy barrier if the barrier's resolution correlates with something the score
   also picks up (e.g. volatility) without that translating into real money.
3. **The already-completed cost/turnover-aware `factor_backtest.py` run stands, unaffected by
   this correction**, because it graded real portfolio returns net of real costs, not the
   path_barrier label: 5d/top-50/15bps, 7 periods, net excess +1.52%/period, t=+1.54 — **still
   not significant**, 83.4% one-way turnover, 12.61%/yr cost drag. This correction changes "how
   good is the model at its own question" (materially better than previously measured), not
   "does trading on it make money after costs" (still no, on the evidence that already exists).

**Net effect on this file's "shared ceiling" analysis above**: that H1/H2/H3 investigation
correctly tested whether the measured terminal-return AUC/IC pairs were internally consistent
with each other and with a Gaussian-copula relationship — that finding stands on its own terms
(it was explicitly about the terminal-return readings). What changes is the standing
characterization of `win_probability` specifically as "AUC ceiling 0.537, never above" — it can
clear 0.55+ against the right target, and this repo's own dominant failure mode (grade first,
question the label second) applied to its own flagship model exactly as it did to three others
today. Same lesson, same day, fourth instance: check the native label before trusting a "no
edge"/"weak AUC" verdict on any model with its own training target, not just factors with none.

### `win_probability`'s 2026-08-15 preliminary grade — flipped twice in one session, now superseded outright

Graded positive (h=1d raw rank IC +0.0364, t=+2.58, 41 dates) -> retracted on a provenance trace ->
**the retraction was itself wrong and was withdrawn.** All three layers are now superseded by the
properly-powered 2026-08-20 re-measurement (72 dates, see this file's dedicated `win_probability`
section) and by the native-label correction that followed it. **Do not cite the +0.0364 / t=+2.58
figures** — the operative readings are the 2026-08-20 ones.

The lesson survives and is the part that matters: **a writer is not found by grepping its CLI
flag** — a job can be invoked over HTTP, and the grep confidently shows nothing. Two cheap checks
would each have caught it in seconds: ask the data (`COUNT(*) - COUNT(col)` per date), and read the
comments already in the repo (`dataQualityChecks.ts` stated the real cadence in prose). A wrong
provenance conclusion is as damaging as a wrong measurement — here it retracted a *correct*
finding. Crystallized as a rule in `.claude/rules/recurring-bugs.md`'s "CORRECTED 2026-08-15" entry.

Full three-layer narrative — the preliminary grade, the retraction, and its withdrawal:
`docs/measurement-history.md`.


## The 7 permanently-NULL `technical_signals` columns are NOT broken writers (checked 2026-08-16)

A NULL-column sweep of `technical_signals` flagged 15 columns as fully NULL on the last
completed trading day. **That count was itself mostly an artifact, and the residue is not what
it looked like** — the same false-positive shape as the earlier "25 dead columns" that turned
out to be the wrong measurement date. Corrected breakdown, each traced individually:

- **6 are not dead at all** — `delivery_pct` (38 distinct dates of history), `iv_hv_ratio` (51),
  `days_to_next_results` (34), `sector_global_corr_21d` (10), `sector_benchmark` (3),
  `delivery_trend_30d` (2). All last populated `2026-08-13` against a max grid date of
  `2026-08-14`: they are **enrichment columns that lag the scan by a day**. Judging them on
  `max(date)` reads a one-day lag as death. Use "distinct dates ever populated", not "NULL
  today".
- **2 are deliberate** — `flyer_probability` and `pead_score` are model outputs in
  `densify_feature_matrix.NEVER_FILL`, pinned by `test_generated_at_and_never_fill.py`. NULL on
  a day their producer did not run is the intended behaviour, not a gap.
- **7 have never been written once, and NONE of them is a bug to fix:**

| column | why it is empty | evidence |
|---|---|---|
| `fcf_yield` | **superseded**, by design | `financial_ratios_fetcher.py`'s own comment marks it a pre-"Task 11" original replaced by `fcf_yield_approx` — which is live at 1,441/2,192 rows |
| `created_at` | dead provenance column | 0 rows in all history; `computed_at` is the real stamp |
| `eps_revision_3m_pct` | **calendar** | needs a snapshot ~90d back (±14d), so ≥76d of depth; `analyst_estimates_history` spans **50 days** (16 dates, 2026-06-21→08-10) |
| `target_revision_3m_pct` | **calendar** | same source, same constraint |
| `analyst_count_chg` | **calendar** | same; ran live — `0 symbols updated, 2337 skipped (2337 insufficient history)` |
| `pledge_chg_90d` | **calendar** | ran live — wrote 2,230 snapshots then `pledge_chg_90d for 0 symbols`; needs 90d of its own snapshot history |
| `ccc_trend` | ~~arithmetically impossible today~~ **WRONG, fixed 2026-08-27** | see correction below |

⚠ **CORRECTED 2026-08-27 — `ccc_trend`'s "arithmetically impossible" verdict was a code bug
mischaracterized as a data gap, and the real cause survived unfound for weeks because nobody
checked the actual API request depth.** `working_capital_fetcher.py`'s `process_stock()` called
`fetch_et_stats(company_id, "Balance", session)` (default `last=5` = 5 FISCAL YEARS, correct)
and `fetch_et_stats(company_id, "Quarterly", session)` with the SAME default `last=5` — but for
quarterly-cadence data that's 5 QUARTERS (~1.25 years), nowhere near enough to complete a second
fiscal year's 4-quarter match. `compute_ccc()`'s own per-year loop was always correctly written
to handle multiple years and compute a YoY trend when 2+ exist — it just never got a second year
to work with. Live-verified against the real ET_Stats endpoint before touching anything:
`last=20` on the SAME endpoint the fetcher already calls returns quarters back to 2021-09-30,
covering Balance's full 5-year span with real data, not a data source that needs a backfill.
**Fixed**: `last=20` on the Quarterly call. Verified end-to-end: ACC went from 1 fiscal-year row
to 4 (2023–2026) with a real `ccc_trend=19.18` computing correctly. 9 tests in
`test_working_capital_fetcher.py` (1 new, negative-controlled: fails against the pre-fix code,
asserting `last>=20`). This also retroactively explains AF-20260818-43's `wc_deteriorating`/
`wc_improving` frozen-at-0 finding — same root cause, not a separate issue. Full derivation:
`docs/audit-findings.md` AF-20260827-18.

**All three producers are scheduled and all three run clean** (`analyst_revision.py`
queues.ts:841, `fundamentals_snapshot.py` queues.ts:576, `working_capital_fetcher.py` /
`financial_ratios_fetcher.py` in the weekly batch). Nothing is silently failing; four of the
remaining six are waiting on elapsed time or an upstream backfill, two are dead by design, and
`ccc_trend` was a code bug now fixed (see correction above).

**Do not "fix" these, and do not re-audit them as dead columns.** The two genuinely actionable
follow-ups, neither of which is a code change: a deeper `analyst_estimates_history` backfill (or
~4 more weeks of accumulation) unblocks the three analyst columns around 2026-09-05, and a
second fiscal year in `working_capital_history` unblocks `ccc_trend`. `fcf_yield` and
`created_at` are droppable whenever someone wants the schema tidy.

### `build_features()`'s fragmentation fix, then its single-pass rewrite (2026-08-22) — NOT scoring changes

400+ sequential `X['col'] = expr` assignments tripped pandas' `PerformanceWarning` (~16,500
instances per test run). Fixed first with 5 periodic `.copy()` checkpoints, then properly by
accumulating into a plain dict and constructing the DataFrame **once** (the `.copy()` checkpoints
then became unnecessary and were removed). Verified byte-identical two ways: a direct old-vs-new
comparison on identical input gave 421 columns and **0 differing values** (`atol=0, rtol=0`,
empty-input branch included), and all 80 caller tests passed. Warning volume 16,526 -> 154.

No feature value, weight, threshold, classification or formula changed, so **no `factor_backtest.py`
run applies** — same reasoning as this file's `_log_recommendations` / `seed_screener_catalog`
entries. **Performance was never benchmarked; do not quote a speedup.**

Full before/after detail, the substitution counts, and the unrelated `test_mc_earnings_fetcher`
flake investigation: `docs/measurement-history.md`.


### First real DL walk-forward AUC in 17 attempts (roc_auc=0.6493), and the saturation guard rejected promotion anyway — 2026-08-25

The widened-set BiLSTM retrain (features 78→85: `sector_ret_5d`/`sector_ret_21d` with sector-momentum
backfill, plus width-agnostic checkpoint loading) completed over the full universe: **2,153 symbols /
667,723 sequences / ~4h29m, clean exit.** For the first time since the NULL streak began, the
walk-forward validation produced real metrics instead of the silent sub-4,300-row validation-pool NaN
path that auto-rejected 16+ consecutive retrains (v4→v19) with `cv_roc_auc: NULL`: **roc_auc=0.6493,
directional_accuracy=0.609, 6 folds.** The relative-AUC bar itself PASSED against the active champion
v3 — and the candidate was REJECTED anyway: **frac_saturated=0.536 tripped MAX_SATURATION_FRAC=0.5**, i.e.
54% of walk-forward predictions sat within 1% of 0 or 1 — overconfident outputs despite good rank
ordering. This was the guard's first live firing since it was added 2026-08-10 after the then-promoted
v4 jumped to 70% saturated predictions, and it fired exactly as designed: champion v3 kept
(`lstm_version=3` unchanged in `dl_model_config.json`, serving verified post-gate — `dl_engine.py
--mode infer` wrote 2,425 predictions for 2026-08-25), candidate weights left on disk at
`ml_models/lstm_v4.pt` with registry row `is_active=0` (on-disk presence still ≠ regression; it
overwrites an older rejected v4). Scoped commit `5a97df3`; tests green before commit
(`test_dl_engine.py` 23/23, `test_feature_engineering_batch.py` 6/6).

Caveats stated, not smoothed over: **6 folds is thin** (wide CI around 0.6493); one training run, no
seed variance; and per the "Accuracy comes from realized returns, never a proxy" rule at the top of
this file, **a held-out CV AUC is still a proxy** — it is the gate's input, not evidence of live edge
(the `dl` engine's own realized grade remains the marginal "no edge" reading in the `_get_dl_scores`
entry above, unchanged by this rejection). If saturation persists across future retrains, the next
lever is label/loss-side calibration, **not gate tampering** — the bar that fired is doing its job.

## Not testable — do not spend time here without a genuinely new angle

- **Fundamentals, analyst, ownership and earnings factors**: every one of those tables has ~30 distinct dates, all starting 2026-06-30 (1–2 independent quarterly observations). Calendar constraint, not engineering — elapsed time or a backfill fixes it, nothing else does.
- **FnO / positioning (long/short buildup, short covering)**: no fetcher captures per-stock futures OI; `so_stock_oi_summary.fut_oi` is 100% NULL (re-confirmed live 2026-08-21: 5,649 rows, `fut_oi` populated on **0**, table otherwise fresh to 2026-08-20 — the table is being written, that column never is). ⚠ **CORRECTED 2026-08-21 — "Needs a new data source" was WRONG, and it blocked this for months. The source is already onboarded; nobody ever built the fetcher.** `src/server/urls_sample.json` (857 URLs) carries `api.moneycontrol.com/mcapi/v1/fno/futures/getFuturesData?fut=FUTSTK&id=<scId>&expirydate=<d>`, live-probed against RELIANCE (`id=RI`, near expiry resolved from the sibling `getExpDts`, which returns `{"data":{"0":{"fno_exp":"2026-08-25",...}}}` — a dict-of-dicts, not a list; parsing it as a list yields `None` and a 422). Real response, verbatim: `open_int` 79,580,500 · `oi_change` −11,349,500 · `oi_percchg` −12.48 · **`oiBuildup` "Long Unwinding"** · `rollover` 52.57 · `oi_pcr` 0.61 · `spot_price` 1316.00 vs `lastprice` 1310.00 (so basis is derivable too). That is the entire long/short-buildup family this line called impossible, plus rollover, per stock, from an endpoint already in the registry. Trendlyne carries the same family independently (`smartoptions.trendlyne.com/phoenix/api/fno/market/filter/?...screenType=long-buildup|short-buildup|oi-gainers|oi-losers`, and `trendlyne.com/futures-options/api/heatmap/.../long/price/`), so there is a cross-check available rather than a single-vendor dependency. **Still genuinely unbuilt** — this is an engineering gap now, not a data gap, and the factor remains UNMEASURED: nothing here claims edge, and `oiBuildup` is a *vendor's own* directional label, which this file's `mojo_indigraph` row already shows is worth no more than our own. Build it per `data-sources.md` (fetcher + `live_datasource` test + `TABLE_FRESHNESS_CHECKS` entry; MC's `scId` is already in `StockMapping.mcsymbol`, and note two providers issue this family independently, so any table keyed on a vendor id needs the provider in the PK), then grade it through `factor_edge.py`/`factor_backtest.py` like everything else before it is allowed near `unified_ranker.py`.

  ⚠ **CORRECTED again, 2026-08-27 — "Still genuinely unbuilt" is now stale too.** `mc_stock_futures_oi_fetcher.py` exists, writes `stock_futures_oi_history` keyed `(source, symbol, date, expiry)` (the composite-key rule was followed), has its `live_datasource` test and `dataQualityChecks.ts` freshness entry, and runs daily inside `ml-daily-ops`'s F&O microstructure batch — live-checked: 233 symbols, 3 of the last 4 trading days populated (~230/day). What was still missing was the "must be graded through `factor_edge.py`" step the fetcher's own docstring promises — no scheduled call existed, so the table was accumulating with no path to a verdict, same gap `engine_composite_scores` had before it got one. Added (`queues.ts`, `ml-weekly-retrain`, alongside the other `factor_edge.py --persist` calls) and run once live to seed it: `oi_change`/`oi_pct_change`/`oi_pcr`/`basis`/`rollover_pct` at 1d, 3 dates, all `LOW-DATA` (table is under a week old) — `basis` is the only one worth watching once more dates accrue (rank_IC +0.156, n=846, but 3 dates is far too thin to read anything into that yet). `oiBuildup` deliberately excluded from grading, per the fetcher's own docstring — it's a vendor text label, not a numeric score, and this file's `mojo_indigraph` row already shows a vendor's own directional call is worth no more than ours. Re-check once ~20 dates have accumulated (~late September on daily cadence), same bar as every other LOW-DATA row in this file.
- Of 60 symbol+date tables audited 2026-08-11, only 9 have enough history to test anything at all; the other 35 start ~2026-06-30.

- **REGIME_WEIGHTS re-check executed early on the expanded sample — shipped weights CONFIRMED, no edit (2026-08-25).** The 2026-08-13 ml×0.5 derivation's own comment pins a trigger ("re-run blend_walkforward.py once ~20+ further sessions accumulate"); only ~8 had accrued when this session reached the item, but the harness was run anyway across ALL data (46 sessions, 74,246 rows, 2,407 symbols): BASE mean 5d open-entry rank IC **0.0406**, 26/33 days positive, 9 top-30→next-day-top-15 gainer hits, mean edge +0.134pp — vs TILT dIC **−0.0003**, same hits, edge +0.139pp. Pre-declared bar (dIC>0 AND |t|≥~2) not met by the alternative ⇒ weights stay verbatim. This is a validation, NOT a reweight; do not cite it as an improvement.
- **technical_signals.date TEXT→DATE shipped (20260825120000), with a runner trap worth remembering.** Audit first: 87,076 rows, 0 NULLs, 0 non-ISO values ⇒ single-statement ALTER safe. node-pg-migrate's sql-file mode then executed ONLY THE FIRST STATEMENT of the initial file — which led with `--` comments — logged "Migrations complete!", inserted the ledger row, and left the column TEXT. Statement-first/comments-after layout applied cleanly on the manual rerun (verified via information_schema, not the tool's exit code). Corollary: **a migration's ledger row proves execution of a statement, not THE statement you meant** — always verify the effect, never the log. Writers unaffected (ISO literals/params cast implicitly); writer smoke-tested post-change incl. BETWEEN range predicate; db/schema.postgres.sql canonical DDL updated so new throwaway test schemas get DATE natively.

## Narrative log moved out of measurement.md during the 2026-09-04 restructure

The block below (2026-08-27 through 2026-08-30) used to live at the top of `measurement.md` as
"Current state, as of the last full re-measurement." It was accumulating faster than anyone was
reading it — four dated re-confirmation passes stacked on top of each other in one paragraph —
and per user feedback was part of why the file read as a wall of old evidence blocking new
attempts rather than a live reference. Nothing here was wrong; it just belonged in the append-only
history, not the front page. `measurement.md` now carries a short dated snapshot instead and
points here for the derivation.

Every harness (`factor_edge.py`, `factor_backtest.py`, `assembly_ablation.py`,
`blend_walkforward.py`, `screener_combo_finder.py`) was re-run against live production on
2026-08-27. Headline: nothing cleared `USABLE` on a terminal-return grading, `unified_score` was
still no-edge, and two older claims were retracted that day (`REGIME_WEIGHTS` no longer beat equal
weighting on the re-shrunk weights; `unified_score`'s 5d IC was +0.017, not the ~0.0001 long quoted
— still no-edge, but that number stopped being re-confirmed).

Re-run in full 2026-08-29 (explicit user request for a full harness pass): `factor_edge.py` re-run
live against `technical_signals` (both entries), `engine_composite_scores` (both entries), and
`unified_recommendations`' 8 engines, all `--persist`ed; `assembly_ablation.py`, `factor_backtest.py
--factor momentum_12_1`, `screener_combo_finder.py --tier1`, and `blend_walkforward.py` also
re-run. Nothing reversed. Every verdict reproduced with only mild continued decay, the expected
pattern for a weak signal: `win_probability` close 1/5/21d 0.037/0.068/0.085 (from 0.039/0.070/
0.091 on 2026-08-27); `engine_composite_scores` close 5d IC 0.073 (from 0.076); `dl_score` 21d IC
0.098, bit-identical to 2026-08-27. `ml_breakout_probability` (USABLE, 44 dates) and
`breakout_probability`'s h=10 LOW-DATA read (19 dates) reproduced unchanged.

What reproduced exactly and mattered most: the screener bisection. Adding `screener` to the
6-engine blend cost −0.0136 IC @5d / −0.0163 @21d; `smart_money` was inert. Fourth independent
confirmation the screener engine is actively harmful. Third shrink, 2026-08-30: `screener`'s
`REGIME_WEIGHTS` set to 0.0 in every regime (was ~0.054–0.115), freed weight redistributed
proportionally across the other 6 non-pinned engines (`breakout` stays fixed at its own
independent audit-derived ceiling). All 221 `unified_ranker`-related pytest cases passed;
`unified_ranker.py` runs as a fresh subprocess per scheduled invocation, so no `pm2 restart` was
needed. `momentum_12_1` and the capitulation triple both reproduced bit-identical to their prior
runs. `blend_walkforward.py`'s TILT alternative still failed its pre-declared bar (dIC −0.0006).

Verified again 2026-08-30 (scheduler audit, read-back not re-run): `factor_edge_history`'s
2026-08-30T00:22 persisted run (written by that night's `ml-weekly-retrain`) was read back
column-by-column against the file and every number in the 2026-08-29 block above reproduced
exactly — a read-back confirmation, not a fifth independent measurement.

What changed on 2026-08-30, newly discovered that day: the active ensemble's CV moved to 0.5305
(from 0.5203) — same honest triple-barrier label, genuinely comparable, a small real improvement
that changed nothing about the verdict (0.53 still sits inside the live realized AUC band). A
warning was raised that the NEXT ensemble CV would not be comparable to 0.5305 because of
uncommitted purged-CV/feature-pruning changes to `ml_ensemble.py` reviewed that day — see
`ml-model-bugs.md`'s purged-splitter entries for what those changes were. `online_sgd` reported
val_AUC 0.5017 (chance, as expected). Two promotion gates rejected again (`cs_ranker`,
`exit_policy`), both reproducing `ml-model-bugs.md`'s feature-completeness finding. 11
`technical_signals.ext_*` vendor columns were newly graded and all LOW-DATA at 4 dates (superseded
2026-09-04 — see the current file, they cleared to 39 dates). No BiLSTM had trained since
2026-08-25 due to a scheduler defect (`dl-retrain-weekly`'s Saturday run left `active` in BullMQ
with no surviving worker after a pm2 restart); re-run 2026-08-30 as a make-up.

### Cost-map participation for zero turnover (2026-11-17, AF-20261117-09) — no output change today

`unified_ranker._compute_cost_map` and `scoring_engine._compute_cost_map` priced a stock whose
20-day average turnover was 0 at participation 0.01 (the most liquid case); both now call
`indian_market_costs.participation_from_adt`, which returns the 0.25 cap for zero/missing
turnover. Census against live production before landing: in the latest ranker batch 0 of 2,380
symbols have no bar with volume > 0 in the window, so `est_cost_bps`, the cost-vs-edge zeroing and
every classification are unchanged today; the change only stops a future untraded name from
being costed as the cheapest trade. The no-`technical_signals`-row path (AF-20261013-04) keeps
its documented neutral 1% assumption. No factor/weight is touched, so no factor_backtest replay.

### Two unread fetchers measured (2026-11-18, AF-20261019-02)

- **MarketsMojo financial trend (`marketsmojo_fintrend_history.score`), PROVISIONAL (vendor backfill).** factor_backtest panel, next-open entry, universe restricted to scored names, score carried at most ~100 days. Held back 3 and 7 days (31% of scores are dated 1-2 days before their NSE broadcast): rank IC 0.029 at 5 sessions (t 6.6, 269 independent dates), 0.049-0.051 at 21 (t 4.3-4.4, 64), 0.053-0.055 at 63 (t 4.0-4.3, 20). Top-50, 21-session rebalance: +0.89% / +0.96% per period over the scored universe net of 25 bps a side (t 3.0 / 3.3, 61 periods), +0.80% / +0.87% at 40 bps; drawdown ~32%. After regressing out 63-day and 12-1 momentum and 21-day volatility the IC keeps about two thirds (0.018 at 5, t 6.0; 0.029 at 21, t 4.3). Not wired; a forward capture is the arbiter because past scores may embed restatements. Files: research/out/two-fetchers-measurement-2026-11-18*.json.
- **InvestSights PE band (`investsights_pe_band_history`): VOID, not point in time.** The first read (IC 0.42 at 63 sessions, +3.9% per period, t 7.6) is look-ahead: the fetcher re-upserts every historical row with today's bands (ACC: 5 distinct band_median values over 767 rows). Do not quote it.
- **Population boundaries set 2026-11-18 (owner decision).** Financial trend: a frozen forward test (`fintrend_forward_test.py`, protocol hash f20d8921cdc827e5, start 2026-11-18) grades only scores captured on or before each session; decision at 5 sessions (3% tier EDGE, not NEGATIVE at 21), earliest about 2027-04. PE band: append-only from the first run after 2026-11-17; rows dated on or before 2026-11-17 are not point in time and must never enter a measurement.


## 2026-11-18 — learner-label repairs AF-20261117-19 / -20 (Claude)

- **-19, positive-return STOP_LOSS in unified_signal_outcomes.** 4,099 rows (of 147,135 STOP_LOSS) had `return_pct > 0` (scale-out then stop). Regraded by the resolver's volatility threshold: 713 WIN, 3,386 NEUTRAL; `exit_reason` keeps STOP_LOSS. Readers whose win rate moves: `edge.router`, `signals.router`, `ml.router` (decisive denominators lose 4,099 losses, numerators gain 713 wins). Learner impact: `reward_engine.update_source_weights` -> `signal_source_weights`, which no scoring path reads (only a monitor and the e2e check). `ml_ensemble` is unaffected: the default label is triple_barrier, and the horizon path reads `signal_outcomes` (0 positive stops).
- **-20, outcomes dated on non-session days.** 53 dates with no clean bar for any symbol (weekends 2026-05-16..2026-11-15, the 05-28 holiday, the phantom 07-11). Deleted 431,287 `signal_outcomes` (confluence: 406,937 of 1,307,299 = 31%, written every weekend by `confluence_outcome_tracker` grading weekend snapshots with Friday's price; technical: 28,800 from wall-clock-dated weekend scans, last 2026-08-02), 61,407 `signal_excursions`, 4,483 `technical_signals`. Each row duplicated the previous session's sample (same entry price, same forward sessions). Training panel: ml_ensemble's LEFT JOIN LATERAL to technical_signals (7-day lookback) let them pair with the previous real day's features, about 3,816 technical rows with a tb_label on the two fabricated dates alone.
- **Replay of `signal_type_weights` without the non-session rows** (read-only, same 180-day window, same stored weights): 26,977 of 596,440 window rows (4.52%); weight keys at or above MIN_SAMPLES 908 -> 837 (71 keys existed only through the duplicates and now keep their last stored weight); one EMA step moves the 837 shared keys by median 0, p99 0.130, max 0.835; 13 keys by more than 0.05. A data correction, recorded here as the expected shift; the large single-step moves come from 5-14-row keys swinging to the 0.3/2.0 clamps (AF-20261118-02).

## 2026-11-18 — signal-quality multiplier: sample-weighted type weights (AF-20261118-02, Claude)

- **State of `signal_type_weights`** (998 keys): 852 sit at a clamp (0.3 or 2.0), median sample_count 2,049; only 44 of the pinned keys have fewer than 30 samples. Rewards average negative, so most keys sit at the 0.3 floor; the clamp pinning is not mainly a small-sample effect.
- **What the small keys did:** `scoring_engine` took a plain `AVG(weight)` per signal type across (regime, sector) keys, so the 72 keys under 30 samples lifted type averages by up to 0.37 (MACD_CROSSOVER 0.725 plain vs 0.359 sample-weighted; ATR_CONTRACTION 0.685 vs 0.388; WEEK_52_BREAKOUT 0.812 vs 0.558).
- **Effect on the multiplier** (`signal_quality_map`, latest 3-session scan, 549 symbols with a setup): plain vs weighted, 50 symbols change, mean |change| 0.0069, max 0.109; symbols above 0.9 go 16 -> 0; the share at the 0.7 floor moves 499 -> 504. A small tilt on a minority of names; the change removes weight that 5-29-row keys were adding.
- **Separate finding (AF-20261118-03):** 499 of 549 symbols with any technical setup get a flat 0.7 multiplier while symbols with none get 1.0, so carrying a setup cuts |final_score| by 30% almost uniformly. Not changed here.

## 2026-11-18 — learner-label repairs AF-20261118-06 / -07 (Claude)

- **Root cause of the "non-cash dividend amounts" (-06):** not a units problem. 52 MoneyControl codes map to two ACTIVE symbols (`MR` = CHENNPETRO and MEDICO), and four fetchers resolved them last-wins or per symbol. 18 of 39 MC_CALENDAR dividends on shared codes were another company's (TEJ-checked per row; CHENNPETRO's Rs 54 sat under MEDICO, Lupin's Rs 18 under LAXMICOT). The large amounts above 50 that read as suspicious were mostly real (ABBOTINDIA Rs 656 on Rs 28,005).
- **Final state (16:30 IST), decided by MoneyControl's own ownership:** `priceapi.moneycontrol.com/pricefeed/nse/equitycash/{code}` returns each code's NSEID and ISIN, so all 52 shared codes have a provable owner (ISIN match) and 54 `nse_stocks` rows carried an older company's code. MC data fetched by a code is the owner's, so every row under a non-owner is a copy (296 of 297 surviving non-owner history rows were byte-identical to an owner row): `stock_corporate_action_history` on these symbols 1,800 -> 876, MC-sourced factors 114 -> 51, and 0 rows remain under a non-owner in any MC table. Owner rows are kept unless Yahoo covers the date and shows no such event (12 deleted, 68 pre-coverage rows kept uncontradicted). **The TEJ/Yahoo date matches had kept 297 non-owner dividend copies:** a +-7-day dividend match is weak when both companies pay in the same AGM season. Root: `resolveMoneycontrolSymbol` returned the FIRST autosuggest hit when none carried the symbol; the mapping sync persisted it. Fixed (c6cb2b4e), 54 master codes cleared, 0 active codes now shared.
- **Intermediate passes (superseded by the line above, kept for the method):** on shared codes, net 616 of 1,800 `stock_corporate_action_history` rows and net 63 of 114 `ohlcv_adjustment_factors` rows (source `mc_corporate_action`) were misattributed copies (EMPOWER carried Adani Power's 1:5; 13 deletions dated inside the price history fed `backtester.load_bhavcopy_adjusted`; no stored `stock_ohlcv` seam at those dates). Evidence ladder: TEJ places the event under a sibling only; else Yahoo's split list on `<symbol>.NS` and `.BO` (keyed by the NSE ticker, independent of the MC code; it confirmed 21 of 23 TEJ-confirmed events it covers, and both misses are not real splits) hits the symbol or a sibling, or covers the symbol with no event; else the symbol first traded after 2003 and after the event (a genuine later listing). **A first pass also deleted by "first `nse_universe_history` bar after the event", which is wrong for renamed, BSE-first and relisted companies (TMPV = Tata Motors, AEPL's 2023 10:1 split on BSE, SICALLOG): 6 factor and 16 history rows were restored by the ladder; NSE listing dates are not first-listing evidence (ASAHIINDIA 1998, KOHINOOR 1999 postdate their own 1997 bonuses).** SE24 2024-09-20 resolved: SOLEX's (Yahoo 1.25 the same day), SOFTTECH's copy removed. 0 factor events now sit under two symbols of one code. 575 dividend-history rows no source can place stay. 44 price-shocker rows and 20 chart-pattern rows relabelled by price + company name; 7 chart rows deleted.
- **Unified outcomes on a price-basis seam (-07):** 4,101 of 602,300 graded `unified_signal_outcomes` rows (79 symbols) had a signal-day bar more than 20% from the published entry: entry from back-adjusted bars against published stop/target, and 3,456 of them graded on raw `intraday_ohlcv`. Mean return +0.68% against -0.18% for the rest.
- **Intraday bars of another company:** 199 symbol-days (5,012 bars, 13 symbols, 2026-06-02..07-23) in `intraday_ohlcv` were the bars of the NSE ticker equal to the symbol's MoneyControl code (SHANTIGOLD held SGIL's ~570 bars against its own ~220), written before the 2026-07-23 intraday-fetcher fix. Deleted.
- **Regrade (resolver's own grading, `keys=`/`sink=`, dry run 14:05 IST):** 4,876 candidate unified rows, 2,852 change, 1,048 of them change label; mean return of the changed rows +3.10% -> +0.33%. Labels feed `reward_engine` / `signal_type_weights`; the weights move on the next learner run, which is the measurement to read (not a scoring formula change).

## 2026-11-18 — recommendation_log rows with no published entry regraded (AF-20261118-08, Claude)

- **Population:** 10,946 RESOLVED `recommendation_log` rows (plus 56 EXPIRED in AF-20261118-07) with NULL `entry_price`, stop and target: `scoring_engine` BUY / STRONG_BUY recs, signal dates 2026-05-18..08-13, all 15-session. Their stored grades came from an older resolver and were mostly made 4-9 days after the signal, before their own horizon (the AF-20261118-04 defect). The current resolver could not select them.
- **Consumers:** none live. The RL gate and the ranker's track record read 90- and 30-day `generated_at` windows (these rows are outside both); `ml_ensemble` reads `win_probability`, not outcomes. The change moves historical accuracy only.
- **Rule (3cff33fc):** a long from the next session's open to the horizon close on daily bars (no published levels, so no basis rescale and no raw intraday bars). Rows already EXPIRED as ungradeable (10,065) stay out.
- **Result:** 10,996 regraded, 6 PENDING (no bars in window). Labels changed on 5,071 rows (46%): WIN 1,947 -> 2,028, LOSS 1,539 -> 1,094, NEUTRAL 7,460 -> 7,874. Mean net return +0.31% -> +1.69% (median 0.00; mean of |r| <= 40%: +1.48%), against +1.61% gross for the equal-weight universe over the same 15-session windows: these recommendations performed about like the market, consistent with the ranker's standing "no edge".

## Moved from `.claude/rules/measurement.md` on 2026-12-21 (verbatim)

The rule file had grown from 32 KB to 250 KB because every session appended its narrative there. The text below is that
file as it stood, headings one level lower, nothing else changed. It holds the frozen pre-registrations and their results,
so do not edit it. Later entries supersede earlier ones; the current verdicts are in `.claude/rules/measurement.md`.
## Measurement Discipline

Read before quoting, comparing, or acting on any accuracy, win-rate, IC, or backtest number.

> **Reading order:** The correction immediately below and later dated entries can supersede older claims, including claims retained in historical sections. A dated result is evidence for its stated sample and method, not a current performance claim. Re-run the relevant measurement before using it for a current decision; consult the latest ledger status for the associated finding. The `dates / horizon` adjustment is an approximate effective-period heuristic for overlapping forward windows, not proof that the resulting observations are statistically independent. Do not apply it indiscriminately to non-overlapping backtest periods.

> ## ⚠ CORRECTION 2026-09-12 — read this before quoting ANY `factor_edge.py` reading below
>
> **`factor_edge.py` counted overlapping forward windows as independent observations, so the
> `dates` figure attached to every rank-IC/AUC reading in this file OVERSTATES its power by
> roughly the horizon.** A rank IC averaged over daily dates at horizon h carries ~`dates/h`
> independent observations. `MIN_DATES_RELIABLE = 20` was applied to the raw count, so readings
> cleared a reliability bar they missed by up to an order of magnitude (AF-20260912-15).
>
> Measured live across all 895 readings in `factor_edge_history`: **24 read `USABLE`, exactly 1
> survives the corrected count — and that one is `movement_probability`, already known to be a
> train/serve-skew artifact.** Only **46 of 895** readings carry 20+ independent periods.
>
> **Divide before you quote.** Recomputing `dates/h` for this file's own headline claims, from
> numbers already stated below:
>
> | claim as written below | dates | h | independent | status |
> |---|---|---|---|---|
> | `unified_score` +0.050 | 18 | 5 | **3.6** | not reliable |
> | `unified_score` +0.066 | 2 | 21 | **0.1** | anecdote |
> | `confluence_score` +0.168 / 0.583 | 2 | 21 | **0.1** | anecdote |
> | `win_probability` +0.056 / 0.506 | 64 | 5 | **12.8** | not reliable |
> | `ml_breakout_probability` +0.082 / 0.553 "clears USABLE" | 44 | 7 | **6.3** | **retracted** |
> | `breakout_probability` +0.153 / 0.583 | 19 | 10 | **1.9** | **retracted** |
> | `screener_momentum_score` +0.172 | 42 | 21 | **2.0** | not reliable |
> | `ccc_trend` -0.042 | 44 | 21 | **2.1** | not reliable |
> | `ext_t80_tech_score` +0.185 / 0.574 | 17 | 21 | **0.8** | anecdote |
>
> **Two things this correction does NOT touch, and conflating them would discard real evidence:**
>
> 1. **`factor_backtest.py` rows are unaffected.** It holds a portfolio to the next rebalance, so
>    its periods are DISJOINT — its `n periods` does not need the overlap adjustment, though
>    disjoint periods are not necessarily statistically independent. Every
>    cost/turnover row in "Already tested" stands as written, including the capitulation triple
>    (t=+3.48, p=0.0005; SUPERSEDED 2026-11-26 by AF-20261126-13, long-only t 1.08) and `momentum_12_1` (t=1.45).
> 2. **[Partly superseded 2026-09-26: the full-universe readings below had no liquidity floor; with
>    the panel spec applied `mean_reversion_14` reads significantly NEGATIVE and the headline
>    reversal framing is partly a microcap effect. See "2026-09-26 refresh".]** **The `feature_store` mean-reversion finding stands, and is now the best-powered result
>    here.** Those readings run on **1,376–1,415 dates**, i.e. ~275 independent observations at
>    5d and ~66 at 21d. Both clear the bar comfortably. The platform's dominant 5d mean-reversion
>    result is untouched.
>
> **The net effect is not "everything is worse" — it is that the SHORT-PANEL readings this file
> has been treating as emerging leads were never evidence at all.** This also resolves a puzzle
> stated further down: that a promising LOW-DATA reading here "has, so far, never survived
> reaching full power." None of them ever reached power. The negative results, which rest on long
> panels and on `factor_backtest.py`, are unaffected and remain the reliable part of the record.
>
> `factor_edge.py` now emits `DEGENERATE-XS` (cross-section under 50 symbols — `pledge_*` read
> AUC 0.605 on **26**) and applies `MIN_DATES_RELIABLE` to `eff_dates`. New rows carry `eff_dates`
> and `symbols`; rows written before 2026-09-12 have NULL in both and are not comparable.

**Last refresh pass: 2026-09-26 — and unlike the two before it, this one RE-RAN BACKTESTS rather than only re-counting panels. Three cost-aware `factor_backtest.py` runs plus a fresh 18-column `feature_store` grading on the liquid universe. It flipped one verdict (`mean_reversion_14`, now significantly NEGATIVE), drifted `momentum_12_1`, and corrected this file's headline mean-reversion framing. See "2026-09-26 refresh" in the Snapshot.**

**Prior refresh pass: 2026-09-20 (freshness-only; DB re-probed live, evidence in `scratch_verify/md_reverify_out*.txt`).** It re-counted every panel, picked up the 2026-09-19 automated sweep's persisted gradings, and refreshed drifted numbers — it did NOT re-run backtests. Corrections are marked `WAS ->`. The 2026-09-10 pass below remains the last FULL re-verification.

**Last full re-verification pass: 2026-09-10. Partial re-verification: 2026-09-20/21** (fresh
DB reads against live production; see the 2026-09-20 bullets in the Snapshot). Every claim in
the Snapshot, Standing
architecture facts, and Open/pending sections was re-measured against live production on that
date; 21 claims were refreshed and **11 were found materially stale or wrong** (the active
ensemble's CV, the dispersion-collapse verdict, the "never written" column list, `dl_score`
coverage, the `cs_ranker` metric, `smart_money`'s verdict, and five date counts). Each correction
is marked inline with `WAS ->` rather than silently overwritten, so you can see what drifted and
how fast. **Rows in "Already tested" that quote a `factor_backtest.py` cost/turnover number were
NOT re-run in that pass** — re-running the full backtest harness is the one thing here that costs
real time — so those carry their original dates and should be read as unrefreshed, not as
re-confirmed.

**How to read this file: every dated claim is a snapshot, not a verdict for all time.** A line
tagged `verified 2026-09-04` means exactly that — checked live on that date, not "true forever."
If you want to try something this file appears to discourage, that's fine: state what's different
this time (more history, a different horizon, a construction fix) and go. Re-testing most rows
here is a single SQL read or one script invocation — usually minutes, not the "days" an earlier
version of this file implied. What actually costs real time is a fresh multi-engine
`factor_edge.py`/`assembly_ablation.py` sweep across the whole platform; a single-factor or
single-column re-check almost never does. The only real ask is: don't silently re-derive a number
this file already has an answer for without checking here first, and don't quote a number from
here without checking its date.

Full incident narrative and investigation detail behind every claim below:
`docs/measurement-history.md` (append-only; every "verified again"/"what changed" passage that
used to sit at the top of this file was moved there on 2026-09-04, verbatim — nothing was deleted,
only relocated, so a fact missing here is one line away in history, not lost).

### Snapshot — dated entries, newest first (latest 2026-12-11); the older sections below them were re-verified live 2026-09-10

Review note 2026-12-03: several 2026-10-08/09 entries cite scripts that lived only in a review scratchpad
(`retro_scorecard.py`, `engine_ablation.py`, `h_*.py`, `n_*.py`, `p_*.py`, `c2_*.py`) and are not in the repo, so those numbers
(including the published-vs-reblend IC behind AF-20261008-16) cannot be re-derived from the tree; re-run before relying on them.
Commit the script of every new measurement under `research/out/<name>/`.

This section is a dated status board, not a verdict list. A claim carrying an older date elsewhere
in this file is not wrong, it is *unrefreshed* — check the date before quoting it, and re-run
rather than assume. Full narrative for anything here: `docs/measurement-history.md`.

#### 2026-12-27 — weekly factor-drift run: still no survivor; eight lines crossed, none towards an edge

Same command and config as the entry below (21 sessions, top 50, 25 bps a side, Rs 1 cr), against its 2026-12-21 baseline.
Output and solo re-runs: `research/out/factor-drift-20261227/`.

- 89 factors, benchmark sane on all, no RUN INTEGRITY line. Bar |t| >= 3.45. **Positive and past the bar: 0.**
- Eight verdict labels moved; each factor was re-run alone and gave the same number. Net excess per period, t, then the old t:
  `mean_reversion_14` -1.05%, -3.68 (-3.34) and `fs_cci_inv` -0.83%, -3.63 (-3.11) and `fs_dist_sma20_pct_inv` -1.11%, -3.56 (-3.41) are now
  negative past the bar; `fs_obv_slope_inv` -0.83%, -2.19 (-1.94) and `fs_bb_width` -1.20%, -2.30 (-1.87) are now below -2;
  `fs_atr_pct_inv` -0.89%, -1.90 (-2.05) is no longer below -2.
- `fs_news_sentiment_score` and its inverse left LOW-DATA only because the drift check asks for 12 periods. They have 13, and
  `factor_backtest.py` asks for 20 and says their t must not be quoted. Not a verdict.
- Likely cause: the yearly excess of the flagged factors is unchanged for 2021-2024 (within 0.01 points) and moves only in 2025 and 2026.
  The `feature_store` refill of 2026-12-27 covers those years (AF-20261227-15), and `fs_*` columns gained up to 14 periods where most
  other factors gained one. Counting renamed companies once (AF-20261222-10) also falls between the two runs. These were not separated.
- Against NIFTY 500 none of the eight passes |t| 2. Factors above t 2 against the universe: `momentum_12_1` 2.63, `momentum_12_1_sn` 2.57,
  `fs_rev_growth` 2.56, `fs_vwap_dist_pct` 2.13; the same four as last week, none near the bar.
- Baseline replaced by this run.
- 2026-12-28, owner's yes: the drift check now also asks for 20 periods. Replayed on the same two runs it lists six changes, not eight;
  the two news-sentiment lines read LOW-DATA. The floor was raised after these results were known; no other label changes.

#### 2026-12-21 — first completed weekly factor-drift run: no survivor; most of the movement is the harness

`scripts/factor_drift_check.py` (21 sessions, top 50, 25 bps a side, Rs 1 cr) against the 2026-08-12 baseline. The August runs of this task
died on usage limits, so nothing had been compared for four months. Output, script and arms: `research/out/factor-drift-20261221/`.

- 89 factors, all ran, benchmark sane on all. Bar |t| >= 3.45. **Positive and past the bar: 0** (also 0 in August).
- 56 lines were flagged, which is not 56 market changes. 33 factors are new; 14 are `fs_*`, whose August readings predate the 2026-09-10 raw
  rebuild and are void; the other 9 span the 12-17 survivorship and fund filter, the clamp change from 50 to 300, the 12-21 dividend repair,
  and four more periods. These causes were not separated, except the clamp.
- Clamp effect, same panel, Rs 1 cr (t against the universe, frozen clamp 50 then ruling 300): `momentum_12_1` 2.02 / 2.51 (August: 1.30),
  `momentum_12_1_sn` 2.00 / 2.46 (1.67), `value_book_to_price` 1.48 / 1.67 (2.07), `delivery_trend` -2.35 / -2.10 (-1.56).
- Same at Rs 5 cr: `momentum_12_1` 1.39 / 1.73, `momentum_12_1_sn` 2.56 / 2.78, `value_book_to_price` 1.04 / 1.25, `delivery_trend` -3.03 / -2.77.
  Against NIFTY 500 no positive factor in these arms passes t 1.92 at Rs 5 cr.
- `insider_net` went from +0.29% (t 1.73) to -0.04% (t -0.16), and -0.34% (t -1.58) at Rs 5 cr. `delivery_pct` reads +0.08% (t 0.30) at Rs 1 cr.
- Not leads: `fs_rev_growth` (+0.91%, t 2.53; negative in 2025 and 2026; dated period end plus 60 days, not by filing; vendor history) and
  `fs_vwap_dist_pct` (+1.03%, t 2.17; 1.45 at clamp 50). Four of 89 factors read above t 2 and none is near the bar.
- 16 factors have 4-11 periods. Their t-statistics are not verdicts, whatever the script prints.
- The new baseline is this run. The owner confirmed the 300% cap on 2026-12-26, so it stays. A later diff is like for like only while the clamp, the fund drop and the filtered fill stay as they are.
- Tool gap: `factor_backtest.py` prints `FAILED --` to stderr (since 2026-08-19) and the drift check reads stdout only, so a factor that crashes
  is not named. Checked by hand this time: 89 selected, 89 returned.

#### 2026-12-21 — entry/exit setups that circulate on Instagram: 11 of 12 daily fail, the BTST pass cannot be filled (AF-20261221-04)

**Re-run 2026-12-28 with splits taken out of the returns (AF-20261228-12): the same 11 fail and the same one passes** (`research/out/edge-diagnosis-20261228/output-instagram-rerun.txt`; the re-run overwrote December's untracked `results.csv`, the figures below are the December ones).

- 2012-2026, liquid point-in-time universe with delisted names. No EMA/SMA cross, Supertrend, RSI, MACD, Bollinger, breakout or candle stop-target setup beats a random entry with the same exit at t > 2.
- BTST (up 3%+, close in the top 5% of the range, 2x volume, sell next open) reads +1.59% a trade only because it buys closes locked at the upper band. Close below the high: +0.28%, 2024-2026 -0.09%. A buy at 15:00: +0.19%, t -0.34.
- **Checked again 2026-12-29 on corrected prices and repaired 15-minute bars** (`research/out/edge-diagnosis-20261228/output-december-rerun.txt`): all signals +1.60%, close below the high +0.34% (2024-2026 +0.09%, t 1.25). The buy at 15:00 now reads +0.24% (475 trades, 136 dates, June to December 2026), and the split fix is not why (December's own price cache gives +0.25% on today's bars); the likely cause is the repair of 4,328 bad stock-days of bars on the afternoon of 21 December (the old bars were not re-run). **116 of the 475 were already locked at a price limit at 15:00 and could not be bought: +1.81%. The other 359 lose 0.27% (t -3.0 by date, 6 of 7 months negative).** The split into locked and buyable was made after seeing the result. No edge; the December judgement stands.
- Any buy-at-close backtest must report the share of entries with close = high on a price band.
- Intraday ORB, VWAP cross and 15m 9/15 EMA lose after 0.18% (101-149 sessions, one regime).
- **Zero-priced 15m bars (AF-20261221-05) put a -100% low on 6,009 `unified_signal_outcomes` rows; until re-graded, do not quote stop-hit rates or excursions from intraday-graded rows.**

#### 2026-12-21 — calendar-month seasonality rebuilt point in time: three pre-registered tests fail (AF-20261221-03)

Registered and committed first (`docs/audits/2026-12-21-seasonality-preregistration.md`); `research/out/deep-history-20261221/seasonality.py`, `mc_check.py`. Same universe, costs and rules as the entry below; months 2016-01..2026-11. **Re-run 2026-12-29 on corrected previous closes (`research/out/edge-diagnosis-20261228/output-december-rerun.txt`), all still fail: S1 0.00% (t -0.02), S2 +0.98% on the same 10 months (LOW-DATA), S3 +0.01% (t 0.07), S4 -0.015 points (t -0.13); the MoneyControl comparison still gives Inox Wind 4.89%.** The figures below are the December ones.

- **S1 same-month average of the previous 5 years, top fifth: +0.03% a month net (gross +0.44%), t 0.20, 131 months, halves +0.06 / +0.00.** Fail. 3 and 8 years of lookback (descriptive): net +0.05% and +0.11%.
- **S2 MoneyControl's rule (positive in every one of up to 8 earlier same-month observations): only 10 of 131 months had 20 or more qualifiers (median 5), so the test is LOW-DATA, not a result.** Those 10 months read +1.08% net (t 2.35, p 0.02), which does not clear Holm over three and fails the random control (-0.19%). Not to be rerun with another lookback.
- **S3 NIFTY 50 month timing (in the 6 months with the best prior 8-year average): +0.01% a month against half the index, t 0.07, 27% of years positive.** Fail. Sell in May (descriptive): May to October averaged +0.91% a month, November to April +0.61%, 2008..2026.
- **MoneyControl's numbers are reproducible from our prices.** Its `avg_month_performance` includes the current month to date: Inox Wind 4.89% over our 11 earlier Decembers, plus this December's -8.84%, gives its 3.74%; PG Electroplast, Adani Green and IREDA reconcile the same way. So MoneyControl's lists add no information that our prices lack, only a longer history for some names (Gallantt: 18 years against our 16).
- **`tab=bus` (id is an index: 7 NIFTY 500, 9 NIFTY 50, 6 NEXT 50, 111 MIDCAP 150, 114 SMLCAP 250; 92 in `get-indices-list`)** ranks by `avg_positive_perchg`, the average of the up-years only, which ignores the down-years (Inox Wind +33% in up-Decembers, +3.7% overall). It also carries `curr_month_performance` and a `neg_surprise` flag (this month so far below the usual). All five names it returned on 2026-12-21 were below their usual December. No history of these lists exists, so a test is possible only forward.
- **`seasonality-analysis/details?ex=B&type=stock&id=<sc_id>`** (checked on BE03 = Bharat Electronics): the full month-by-year return table (`dataList`, one row per year, 2009 to now, `year_ret`), the average month (`avgMonthlyPerf`) and the share of years up and down per month. Against our chained prices, 194 overlapping months: median absolute difference 0.12 points, 76% within 0.3 points, correlation 0.74 (the misses are outliers, likely adjustment basis). It starts 2009 against our 2010-10, so it adds about 1.5 years and BSE-only names, nothing else. Not worth a fetcher unless a seasonality test ever needs pre-2010 data.
- **S4 seasonality as a filter on the momentum book** (added after S1-S3 because MoneyControl describes seasonality as a complement to other signals; registered in the addendum before it ran): keeping only the momentum top-fifth names whose same-month 5-year average is above zero (68 of 124 names a month) changes the monthly net return by +0.008 points (t 0.07, 127 months, halves +0.017 / 0.000). Fail. A first run printed -13 points because the cost line scaled 0.25% twice; the unit was corrected, the rule was not changed.
- **What it supports.** Nothing in the ranker. Seasonality as a stock-picking or timing rule is recorded as failed on 2016-2026.

#### 2026-12-21 — six pre-registered strategies on 15 years of prices: five fail, turn of the month passes on a basket you cannot trade (AF-20261221-01)

Registered, committed and amended (twice, dated, before any result) in `docs/audits/2026-12-21-deep-history-strategies-preregistration.md`; scripts in `research/out/deep-history-20261221/` (`run.py`, then three follow-ups named below). NSE bhavcopy 2010-10..2020-12 plus `nse_universe_history` 2021..2026-12-18, returns chained from NSE's own prev_close (**raw on split days, so wrong there; re-run 2026-12-28 on corrected prices, no verdict changes: H1 +0.32% (t 1.09), H2 -0.34%, H3 -0.29%, H4 -0.52%, H5 +0.81% (t 3.92, pass), H6 +0.25% (t 1.13); follow-ups re-run 2026-12-29: sector strength given a high today +1.7 points (t 1.95), within 3% +5.2 (t 7.4), further +3.0 (t 8.1); basket turn of the month gross +1.01% (t 4.88); AF-20261228-12**), point-in-time Rs 5 cr / Rs 15 universe (median 407 names, 204 in 2011 to 1,053 in 2026), top fifth, monthly, next-open entry. Voids all clear (seam share 0.031%, every month had 100+ names). Holm over six.

| Test | Window | Net excess / month | t | Verdict |
|---|---|---|---|---|
| H1 momentum 12-1, earlier decade | 2011-11..2020-12, 110 months | +0.18% (gross +0.35%) | 0.61 | fail; halves +0.19 / +0.17, 50% of years; random control +0.24 (outside the +-0.15 bar) |
| H2 residual momentum | 2011-11..2026-11, 172 | -0.34% | -2.52 | fail, negative both halves |
| H3 overnight return | 180 | -0.40% | -2.71 | fail, gross itself negative |
| H4 illiquidity (0.50% a side) | 180 | -0.53% | -3.31 | fail, gross +0.08% |
| H5 turn of the month, equal-weight basket | 181 | +0.83% (gross +1.03%) | 3.99 | **pre-registered PASS**; halves +0.76 / +0.88, 88% of years, control -0.01 |
| H6 strong sector (your question) | 2021-01..2026-11, 70 | +0.28% (gross +0.61%) | 1.35 | fail (p 0.09); 5 of 6 years positive; negative at 0.50% a side |

- **H5 is not an index trade.** Follow-ups run after seeing it, so exploratory: the same statistic with medians and clipped days gives +1.0%, so outliers are not the cause; but NIFTY 50 itself gives gross +0.13% / net -0.07% (t -0.32) on 2011-2020 (+0.52% gross 2021-2026, t 2.04), while NIFTY Next 50 gives net +0.50% on 2011-2020 (t 1.98, 80% of years) and +0.67% on 2021-2026 (t 2.60). The effect sits in the equal-weight mid-liquidity names; the first session of a month averages +0.47% for the basket against +0.03% for all days. Two indices were tried after the result (a mid-cap and a small-cap ticker did not load), so t 1.98 is borderline once corrected. Costs are an assumed 0.10% a side; a basket of 400 to 1,000 names would not trade at that.
- **Sector strength (descriptive, 2021-2026, 290 non-overlapping 5-session windows, 14 current sector labels).** Chance of a new 20-session high within 5 sessions: weak-sector stocks 24.2%, mid 29.7%, strong-sector 34.9% (unconditional 29.4%). Holding the stock's own state fixed: at a high today 72.8% vs 74.2% (+1.4pp, t 1.5); within 3% of a high 48.1% vs 53.0% (+4.9pp, t 6.9); further away 11.3% vs 14.1% (+2.8pp, t 7.8). So sector strength raises the chance of a high, mostly through the stock already being close to one, but a high is not a return: the paid version (H6) is not significant, and "made a high" events are negative next day (AF-20261217-12).
- **What it supports.** Nothing goes into the ranker. Open: a forward shadow of the turn-of-month window on the Next 50 (one observation a month), only if the owner wants it (AF-20261221-02). Momentum, residual momentum, overnight, illiquidity and sector strength as standalone long books are recorded as failed and not to be rerun with another construction.

#### 2026-12-20 — bonus/split announcers lag matched stocks on 2011-2020 prices too: the pre-registered test passes (AF-20261220-17)

Registered and scripted before any pre-2021 price was fetched (`docs/audits/2026-12-20-bonus-announcement-older-data-preregistration.md`, `research/out/bonus-older-20261220/run.py`); run once.

- **Primary, five sessions from the next open, against 20 matched stocks: -1.58%, t -2.09, 175 events in 75 months. PASS.** 2011-2015 -1.53% (t -1.47), 2016-2020 -1.61% (t -1.50). Median -1.68%, 64% negative. Random control t 0.82.
- Descriptive: 20 sessions -1.11% (t -1.20); bonus -2.11% (t -2.79); split only -0.61% (t -0.54).
- **Limits.** 284 of 692 announcements could not be matched to a price under today's symbol, and 232 failed the liquidity rule, so this is a partial sample of names that are still listed. Raw prices: any window holding a move beyond -30% or +40% is dropped. Each half alone is weak.
- **What it supports.** A "do not buy for five sessions after the announcement" caution, run forward before it affects anything. It is not a short signal and not a ranker weight.

#### 2026-12-20 — option pricing after 2024-07 and bonus/split announcements: three pre-registered tests, all fail (AF-20261220-14)

Registered before any result (`docs/audits/2026-12-20-new-strategy-tests-preregistration.md`); run once; scripts in `research/out/new-strategies-20261220/`. Next-open entry, served-list liquidity rule applied point in time, 0.30% a round trip, Holm over three one-sided tests. The rebuild check on 2021-01..2024-07 gave IC -0.0422 (H4 published -0.042) and the random control -0.0006.

- **P1, ATM implied minus 20-day realised volatility, 2024-07-08..2026-12, 97 five-session windows: IC -0.0166, t -1.55, p 0.062. FAIL.** H4 passed on 2021-2024 and is not confirmed out of sample. Do not quote H4 as an edge.
- **P2, cheapest-option fifth held long: -0.057% net per five sessions. FAIL.**
- **P3, buying the next open after a bonus or split announcement, 20 sessions, 319 events: -2.56% net, t -3.27, the opposite of the expected sign. FAIL.** No unadjusted price seams among the events.
- **Exploratory, found after the results, so not evidence of an edge:** against 20 stocks matched on date, run-up, volatility and traded value, the announcers lag by 2.33% over the next five sessions (t -4.18, 317 events, 68 months). Every year is negative, 66% of events are negative, and it is -1.08% without the ten worst. F&O names alone show -1.13%, t -1.7, so it is not a short trade. The possible use is "do not buy for five sessions after the announcement", and only after a forward test.
- Mutual-fund and foreign holding changes have about five usable quarters and cannot be judged yet.

#### 2026-12-11 — is the USABLE bar reachable? Pooled vs per-date AUC; the LOW-DATA backlog re-graded (AF-20261210-15, AF-20261210-16)

- **The AUC half decides every verdict, not the IC half.** For a per-date Gaussian model, AUC >= 0.55 needs a rank IC of about
  0.11-0.12. That is two to four times what published equity factors reach. Simulated IC -> AUC: 0.03 -> 0.512,
  0.05 -> 0.524, 0.10 -> 0.546, 0.15 -> 0.571 (`research/out/measurement-practicality-20261210/auc_vs_ic.py`). Live data
  agrees: `win_probability` h5 reads IC +0.047 with per-date AUC 0.524.
- **`hit_AUC` is pooled across dates** (`factor_edge._metrics`), against this file's own per-date rule. Re-graded read-only
  per date on all 31 powered readings (eff >= 20, symbols >= 50), the effect is small: per-date minus pooled averages
  +0.003, at most +0.018, and **no verdict changes** (`perdate_auc.py`, `perdate_auc_result.txt`). The only powered
  reading that clears is `stock_futures_oi_history.basis` h1, close entry (IC +0.137, AUC 0.566); open entry it reads
  +0.073 / 0.537.
- **Calendar cost of the eff_dates floor** (20 x h dates on a forward-only source, at one date a session): about 100 sessions
  at h5, 1.3 years at h21, and about 5 years at h63. Do not roll LOW-DATA weekly at h21/h63 on sources that began in 2026.
- **LOW-DATA backlog, `technical_signals` open entry, 78 columns, persisted 2026-12-11T07:48:16:** the 21 stale 2026-09-11
  USABLE rows are superseded, so none remains. At h5, 11 columns graded `no edge`, 5 read DEGENERATE-XS (41-symbol banking
  ratios) and 62 are LOW-DATA. Those 62 started later than the table and hold only 62-76 dates; they reach 100 in about
  2027-01-18..02-03. `flyer_probability` is no longer written.
- **The bar changed on 2026-12-11.** The owner chose this after the results above, so it is a ruling, not a frozen result
  (AF-20261210-15). `USABLE` now means |rank IC| >= 0.03 AND calibrated Newey-West p < 0.05 on the daily IC series
  (`signal_eval.calibrated_nw`, two-sided, persisted as `factor_edge_history.ic_p`). hit_AUC is still reported but no
  longer gates. `model_promotion` reads that persisted verdict. **Verdicts written before 2026-12-11 used the AUC rule and
  are not comparable** (their `ic_p` is NULL). USABLE is one test per reading, not corrected for multiple testing across
  columns. It says the ordering is real, not that it pays: `factor_backtest.py` remains the arbiter.

#### 2026-12-08 — smart-money structure events (BOS/CHoCH, sweeps, FVG/order-block retests): no long entry; four weak avoid filters (AF-20261207-04)

**LOCAL-PANEL only** (Mac Yahoo panel, 2,538 active symbols, 2021-09-24..2026-12-07; survivorship-biased). Pre-registered
in `research/out/smc-structure-20261208/PREREGISTRATION.md`; gate 0 and a point-in-time gate passed. h10 next-open,
excess vs the equal-weight eligible universe, Holm over 14. **0 of 7 bullish events pass**: all are significantly
negative net (bos_up -0.52%, choch_up -0.65%, struct_trend=+1 -0.39%), and bos_up / choch_up are negative before cost,
i.e. short-term reversal after a break. Four bearish events underperform by 0.17-0.26% gross (sweep_high,
fvg_bear_retest, ob_bear_retest, more open bear FVGs than bull; Holm p <= 0.024), less than the ~0.29% round trip, so at
most a "do not buy today" filter. Zero-control: random entries ~0 (|t| <= 1.05). Unchanged when windows touching the
panel's basis errors are excluded (AF-20261208-22). Do not use as a feature or ranker input; the avoid filters need a
production-panel reproduction first.

**2026-12-26, production panel, unchanged frozen script (AF-20261208-08):** same 14 verdicts. 2,577 active symbols,
2021-01-01..2026-12-24, point-in-time gate 0 of 7,858 rows differ. The four bearish events reproduce: sweep_high -0.224%
(Holm p 0.0065), fvg_bear_retest -0.188% (0.0099), ob_bear_retest -0.203% (0.0164), more open bear FVGs than bull -0.179%
(0.0206), gross over 10 sessions, negative in both halves. All 7 bullish events fail again. Not independent: mostly the
same stocks and years as the local run, and still only stocks listed today. The effect is below the ~0.29% round trip, so
it stays an avoid lead for unseen dates, not a feature, ranker input or trade.

#### 2026-12-07 - daily-bar backtests with stops or targets inside the bar overstate returns (public PyneCore strategies)

346 public strategies on 199 large NSE stocks, rules fixed first: 3 of 272 eligible passed. Random entries with each
passer's own exit rule are also clearly positive (net excess +30/+17, +7/+3, +25/+23 % a year, selection/confirmation),
and with exits moved to the close nothing passes. Daily bars cannot settle how much of the three is real; 15-minute bars
(only from 2026-06 for the large caps checked) could help for the last six months. Before quoting any daily-bar result with trailing, stop or limit exits, run random entries with the
same exit. Detail: `research/out/pynecore-20261207/results.md`.

#### 2026-12-07 — market-lab's 23 daily swing setups and a PyneCore pilot: nothing clears costs (AF-20261207-08, AF-20261207-09)

**LOCAL-PANEL only:** a Mac Postgres filled the same day by `backfill_ohlcv.py` from Yahoo (today's ACTIVE `nse_stocks`, so
survivorship-biased in favour of long setups), 2021-09-24..2026-12-07, 2,535 symbols. Reproduce on production before quoting.

- **Swing setups** (`src/server/price_setups.py`, ported from market-lab, MIT). Pre-registered in
  `research/out/swing-setups-20261207/PREREGISTRATION.md`; `run_study.py`, `result.txt` beside it. Gate 0: 20/20
  forward returns equal independent SQL (max diff 0). Entry next open, h10 open-to-open, excess over the equal-weight
  eligible universe (>= Rs 5 cr ADT), minus the delivery round trip (~0.28%), Newey-West t on signal dates, Holm over 23.
  **0 of 23 pass** (reproduced with today's `price_setups.py`, and unchanged when windows touching the panel's basis errors are excluded, 2026-12-08: AF-20261208-21 and AF-20261208-22). Gross excess is -0.2% to +0.5% per event; only EMA20/SMA50 cross (+0.07% net, t 0.44) and VCP
  (+0.05%, t 0.30) are positive after cost. "Pullback to 50 SMA" is Holm-significant the wrong way (-0.41%, t -3.79).
  h5 is negative for all 23; h20 is within noise except three negatives (lower Bollinger, engulfing, hammer).
  These are the classic daily breakout / pullback / mean-reversion entries; do not re-propose them as a feature or an
  arm without a new reason.
- **PyneCore pilot** (`research/out/pyne-pilot-20261207/`, pre-registered; `pynesys-pynecore` 6.16.3 in an isolated venv,
  not a repo dependency). 100 symbols ranked by mean traded value over 2022, graded from 2023-01-02. Feasibility: 1,498 of
  1,500 runs completed; the 2 failures were a first-run `.toml` race under parallel runs and succeed on a rerun.
  **Indicators:** 0 of 10 show ordering (h10 rank IC between -0.019 and +0.012, best |t_nw| 1.73, no p_cal < 0.16).
  **Strategies:** 0 of 5 nominated. The per-trade means of PMax (+0.71% net) and AlphaTrend (+0.56%) come from a few
  dates with clustered entries; per entry date they are about 0 (t -0.06 / 0.00). Chandelier exit is negative (t -2.63).

#### 2026-12-03 (evening) — the four unblocked EVIDENCE rows (AF-20261103-11, AF-20261118-03, AF-20261113-27, AF-20261119-15)

Pre-registered (`docs/audits/2026-12-03-unblocked-measurements-preregistration.md`, T1 amended before it ran); outputs
`research/out/unblocked-20261203/`. Harness gate 30/30. Read-only. None of it is an edge.

| item | result | verdict |
|---|---|---|
| R1 regime vs run-time inputs | the 16:45 run sees the PREVIOUS session's A/D (breadth for D is written ~19:50 and forward-filled), while the HMM trained on same-day A/D; with the live pickle that lag relabels 5 of 79 live dates (6.3%) | a one-session train/serve lag on one feature; small label effect (corrected in review the same evening) |
| R2 short regime episodes | 11 of 12 stored 2026 episodes of 2 sessions or fewer are backfilled rows, 5 of them lone rows on dates with no session (AF-20261203-13); after deleting those rows: 21 episodes, 4 short; 26 of 27 live labels since 10-26 equal the final-input replay | the "flicker" is mostly an artefact of stored rows |
| T1 signal-quality tilt | can only demote (no current weight >= 1.0); 6.6% of engine rows at 0.7, median 849 vs 888 engine Buys; IC paired -0.0007 on 26 dates | LOW-DATA (recheck 2027-01-15) |
| P1 stock PCR | h5 IC +0.0207 (p_cal 0.44, MDE 0.087), top quintile net -0.18% per 5d after 0.30% | FAIL as pre-registered; no evidence at this size |
| RS1 RSI definitions | stored `rsi` 71% Cutler / 5% Wilder (rising to 20% in Dec); the two disagree on a 70/30 side on 16.6% of rows; neither has h5 IC | consistency defect, no return consequence measured |

#### 2026-12-03 — participant-wise F&O positions do not time NIFTY (AF-20261203-09)

Pre-registered (`docs/audits/2026-12-03-participant-positions-preregistration.md`; `research/out/participant-20261203/`).
`nse_participant_positions` index futures, 2022-2026, about 1,090 sessions, signal at D, return from D+1 open, expiry days
excluded, same-day and 5-day NIFTY return partialled out. **0 of 6 pass.** FII net-share change h1 +0.062 (p 0.093) and
Client change h1 -0.074 (p 0.036, fails Holm) are the only near-readings; both vanish without the control (raw +0.011 /
-0.034) and their books lose after cost (+5.5 bps/day gross, turnover ~0.85/day, net alpha -0.6 bps/day at 0.144% round
trip). FII level is null. h5 is null for all three. Detectable correlation was about 0.10 (h1) / 0.23 (h5): "none at this
size", not "none". The positions mostly restate the day's own move (leak check +0.56 FII change, -0.47 Client change).
`bharat_alpha` already feeds these positions to its model as market context (`participant_positioning`); this test says
nothing about their value inside that model.

#### 2026-12-03 — cost model checked against live books and current rates (AF-20261203-12)

`indian_market_costs` statutory rates match the web (STT 0.1% each side delivery, 0.025% intraday sell, futures 0.05%,
exchange Rs 307/cr, stamp 0.015%/0.003%): delivery charges 0.222% per round trip, intraday 0.083% with Rs 20 brokerage
(0.036% statutory only). Live NSE books, 150 names, 14:46 IST: median spread F&O 0.027%, non-F&O over Rs 50 cr 0.040%,
Rs 10-50 cr 0.049%, Rs 1-10 cr 0.095%, under Rs 1 cr 0.68%; a Rs 1 lakh order often cannot fill inside the five visible
levels below Rs 50 cr a day, so impact for Rs 10 lakh there is not measurable from this source. Added: the per-sale
depository charge and a half-spread floor by turnover band. Effect on the ranker: costs +0.15 bps on delivery, up to
+43 bps for 201 names under Rs 1 cr, size cut at most 2.6%; ranking unchanged. A fixed "beat NIFTY by 2% in 5 days"
label tilts to volatile names (label rate 23% least-volatile fifth vs 32% most; the opposite outcome 25% vs 41%); the live
model already uses volatility-scaled triple-barrier labels.

#### 2026-12-03 — earnings preview basis fix: verdicts unchanged (AF-20261203-08)

Old and fixed `earnings_preview` on identical data (`research/out/af-20261203-05/preview_compare.txt`): 92 symbol-quarter
`pat_yoy` values change (76 drop: they only existed as a consolidated-vs-standalone pair). `pat_yoy` IC: equal-weight
+0.2489 (t 15.05) -> +0.2488 (t 15.09), learned +0.3920 (t 25.33) -> +0.3915 (t 25.40). Reaction readings and every
verdict flag are unchanged. Data correction from 2026-12-03; protocol hash unchanged.

#### 2026-12-03 — the collected-but-unscored sources through the standard test (AF-20261203-03)

Pre-registered before any signal was computed (`docs/audits/2026-12-03-unused-sources-preregistration.md`); script and output in
`research/out/unused-sources-20261203/`. Harness gate: 30/30 panel forward returns equal independent SQL. 11 tests, Holm at 5%.

| source | result | verdict |
|---|---|---|
| price-target upside (P1) / revision (P2), `mc_price_forecast` | IC +0.0015 (p_cal 0.96) / +0.0051 (0.71); books -0.12% / +0.13% net per 5d | no evidence at this size |
| Trendlyne metrics T1-T6 (Piotroski, sector-relative qtr change, institutional holding, NP growth, -PEG, ROE) | IC +0.004..+0.054; best T3 institutional holding +0.0538 (p_cal 0.028, not Holm-significant); every book fails | no evidence at this size |
| screener new entries over 5 sessions (S1) | IC +0.0144 (p_cal 0.42); net -0.20% | no evidence at this size |
| beat/miss label event study, 5 sessions (E1), 2,746 events, 10 seasons | spread positive-minus-negative **+0.887%** (date-cluster CI [+0.32, +1.41], p 0.003, Holm holds), both halves positive; long-positive net of 0.30% **-0.342%** | **FAIL as pre-registered** (the book that must pay does not) |
| same at 20 sessions (E2) | spread +0.880% (p 0.037, does not survive Holm) | FAIL |

- **Power, as pre-registered:** with 67-101 graded dates the minimum detectable IC at 80% power is 0.045-0.080, above the 0.02-0.05 a real
  equity factor shows. The null daily-signal rows mean "no evidence at this sample size", not "no edge".
- **Not testable (counts, not nulls):** earnings revision and surprise (`mc_earnings_forecast` keeps only the latest consensus,
  `mc_estimates_hits_misses.estimates` and `.surprise` are 100% NULL, archived revisions start 2026-10-24: only the prospective shadow
  can test them).
- **Judgement after the results (not the verdict): the label carries information about relative drift but is NOT a trade.** Mean excess
  against the equal-weight universe over 5 sessions: positive -0.04% [-0.50, +0.38], **inline -0.83%**, negative -0.93% [-1.29, -0.56].
  "Inline" has no surprise yet lags as badly as "negative", so labelled stocks as a group underperform the universe in this
  sample; the +0.63% a short-negative book appears to earn after cost is mostly that group offset (shorting "inline" names would
  look as good). Only the positive-versus-rest difference is information. Its label meaning is unverified (`actual` looks like
  reported EPS, `estimates` is empty). The next step would be a pre-registered test against label-neutral controls (size- and
  liquidity-matched stocks reporting in the same week), and a forward season arm (about 1,000 events per results season).

#### 2026-12-02 — owner-requested retest: every verdict holds; OI is real ordering but no book (AF-20261202-09)

Pre-registered (`docs/audits/2026-12-02-retest-preregistration.md`); outputs `research/out/retest-20261202/`. Reruns used the
original harnesses unchanged except the end date, so they mostly re-read the same window (only ~4-7 new sessions each).

| idea | result on current data | verdict |
|---|---|---|
| early-hours list (H1, F&O) | excess +0.010% (t +0.19); long -0.35%/trade net (t -3.08) | no edge (unchanged) |
| pre-open order-book imbalance (H2) | IC -0.0077 (t -0.81) | null (unchanged) |
| gap fade (H3) | IC -0.0326 (t -3.08), both halves; best book -0.28% net | ranks, does not pay (unchanged) |
| first-bar momentum (H4) / VWAP (H5) / live ORB (H6) | F&O: +0.006 t 0.52 / -0.078 halves disagree / +0.14% t 1.54, all books negative | no edge (unchanged) |
| live intraday ranking (breakout + constant screener), 23 days | IC -0.0351 (t -2.85), top decile -0.29% net | still ranks the wrong way |
| screener semantic relabeling, 61 dates | paired IC -0.0198 (t -3.54), halves t -2.09 / -2.85 | HARMFUL (unchanged); do not apply |
| all-expiry futures OI change | h1 IC -0.0248 (t -10.34), h5 -0.0174 (t -4.42) | reproduces |
| ... after partialling out abs(ret1) and log volume ratio (R2b) | h1 -0.0150 (t -6.38), h5 -0.0135 (t -3.20) | about 40% was attention; the rest is real |
| ... cost-aware book, long lowest quintile (R2c) | h5 -23.3 bps vs universe after 0.30% (t -5.91, 0/6 years) | **does not pay; AF-20261119-09 closed, fetcher stays near-month** |
| next-day news, CORRECTED tags (`news_sentiment_items`, AF-20261130-04) | open-to-close IC -0.0080 (t -1.25), open-to-open -0.0072 (t -1.04) | null |
| ... same on the old `news_symbol_link` tags (secondary) | IC -0.0189 (t -2.71) / -0.0162 (t -2.26) | differs from the corrected read; not separated whether from the 4,076 stale tags (AF-20261202-07), `published_at` vs availability time, or scores frozen at insert |
| sector-relative 5d return, 2024-2026 | h1 IC -0.0204 (t -5.69), h5 -0.0322 (t -4.52), halves agree | ranks (reversal), does not pay (best h5 tail -0.19% net) |
| delivery trend (5d minus 20d), 2024-2026 | h1 IC +0.0195 (t +9.51), h5 +0.0248 (t +4.89), halves agree | ranks, does not pay (h5 top decile -0.12% net, t -1.77) |

- Not rerun (one look each, calendar-blocked): gap-up entry delay (AF-20261126-15, verdict at 150 days), intraday blend arms
  (AF-20261126-10, 20 sessions from 11-27), breakout sizing shadow (AF-20261111-02, from ~2027-02-09).
- Order-book imbalance during continuous trading is untestable: nothing stores it (only the 09:08 pre-open snapshot, = H2).
- The pattern is the one the record already shows: several short-horizon inputs order stocks, all of them by REVERSAL
  (gaps, sector-relative moves, VWAP, OI build-up), and none clears a 0.30% round trip on its own. The untested direction is
  combining them into one reversal score and testing it as a single pre-registered book, not adding any one to the ranker.
- R4's script exited 1 in its `finally: con.rollback()` after writing the report (server closed the idle connection);
  the report is complete.
- **R6, same day, the standard method via `src/server/signal_eval.py` (AF-20261202-12; harness gate reproduced N3 IC
  +0.0195 exactly):** Newey-West t on all dates: sector-relative h1 -5.81, h5 -5.46; delivery trend h1 +9.91, h5 +4.42
  (placebos ~0). Turnover-aware books (cost only on names that change) and sector + log-ADT + vol20-neutralised books:
  all 8 fail Holm-plus-sign; h5 turnover is 82-90%, so lower turnover does not rescue them (delivery h5 -0.07% net,
  t -0.99, gross +0.18%; sector-relative h5 -0.16%, t -1.67), negative in every year.
- **Correction (2026-12-03, AF-20261202-16): the Newey-West t magnitudes quoted in this section (R6 and R7 IC t's) are
  anti-conservative.** Measured on simulated true nulls with the same overlap, the raw HAC t at a 5% nominal level rejects
  12.5% of the time at 5 days with 100 dates, 19% with 32, and 25% at 21 days with 100 dates; the 5% critical value is about
  3.25 (not 1.96) at 5 days / 32 dates and 5.4 at 10 days / 27 dates. No verdict used them (every book gate was a plain t on
  disjoint periods, all failed), but read those IC t's as rankings, not significance. `signal_eval.calibrated_nw` now gives
  the calibrated p. A read-only companion (`src/server/forward_test_hac.py`) prints it beside the frozen forward test's
  LOW-DATA verdicts; the arbiter itself is untouched.
- **R7, same day, the combined book I proposed (pre-registered before it ran; harness gate reproduced R6's rel5 h5 IC -0.0286):**
  mean of the percentile ranks of (-sector-relative 5d) and (delivery trend), top decile, h5, 0.30% on names that change.
  Components' daily rank correlation +0.24; combined h5 IC +0.0284 (NW t +6.70), no better than sector-relative alone
  (+0.0292). **Frozen outcome: FAIL.** Book A (rebuilt) +0.152% net per 5 days (t +1.72, Holm p 0.086, turnover 87%);
  book B (30% hold buffer) +0.144% (t +1.74, p 0.082, turnover 68%); both positive in 3 of 3 years. **Judgement
  (post-result, not part of the verdict):** it is the first book today with positive net excess, and its gross excess
  (+0.41%) is more than the sum of its parts (+0.11%, +0.18%), but the components, signs and window all come from the
  same data R6 read, the book is not neutralised for size or volatility, and the bar was not met. Under the
  pre-registration no shadow arm follows; one would need its own pre-registration, which is the owner's decision.
- **A data hole behind the R5-R7 delivery input (found 2026-12-03, AF-20261203-02):** `nse_universe_history` had no rows for the
  full sessions 2026-09-15 and 2026-09-30 (the scheduled bhavcopy step fetched only the newest file and never back-filled);
  both were backfilled from NSE's archive. R5-R7 ran with those two days missing from the delivery series (2 of about 719
  dates, so the effect on their conclusions is negligible), and the combined-book replay through the new forward arm after the
  backfill read A +0.169% net, t 1.98 against R7's +0.152%, t 1.72. **That replay was a gate on the code (turnover reproduced
  exactly: A 87%, B 68%), not a re-test: R7's frozen outcome stays FAIL.** Five other dates without bhavcopy rows were closed
  days (their `stock_ohlcv` bars are flagged `closed session: universe`) and need nothing.
- **Correction to my own earlier suggestion that plan geometry was untested:** AF-20261008-03 (closed 2026-10-08) re-graded
  the stored intraday outcomes with the target at 0.75x/0.5x/0.25x of its distance: the hit rate rose to 42.8% and net
  per trade stayed flat (about -0.41%). The loss is the entries and the cost, not the target placement. Do not re-propose it.
- **What the 2026-12-02 audit found behind "no edge / LOW-DATA", so it is not re-blamed on the data:** LOW-DATA on the
  forward test is calendar arithmetic (about one graded date a session, ~100 needed at 5d, AF-20261202-02), and intraday
  bars start 2026-06-30, news timestamps are trustworthy only from August. Data defects that did bias reads were fixed or
  logged: 4,076 stale news links (AF-20261202-07), unadjusted splits making INTERARCH/VGL/PRITI fake crashes
  (AF-20261202-11), immature labels stored as "down" (AF-20261202-10), event-flag holes on 11-13/11-30 from 60 s step
  budgets (AF-20261202-01), 22% of Trendlyne composites 30+ days old (AF-20261202-14). None of these is large enough to
  turn a reversal effect a quarter of the size of costs into an edge.

#### 2026-11-26 — fresh re-runs on current data, two follow-ups, and the capitulation correction (AF-20261126-13/-14)

Pre-registered (`docs/audits/2026-11-26-rerun-and-opportunities-preregistration.md`); outputs `research/out/rerun-20261126/`.

| study (harness, no persist) | result on current data | vs last record |
|---|---|---|
| capitulation triple (`screener_combo_finder.py --tier1`, fixed harness) | long-only +0.16%/day after 0.30% (t 1.08); 2026 -0.47% (t -1.79) | **was "the one validated edge"; now NO PROVEN EDGE** (see the corrected row in Already tested) |
| forward test, published ranking | all tiers LOW-DATA; 5d published -0.08% (t -0.21), 5.6 effective windows | unchanged |
| `value_book_to_price` 21d | +0.67%/period vs universe, t 1.76; 2025 -0.14, 2026 -0.83 | t 1.96 -> 1.76, still decaying |
| futures `oi_pct_all` | h1 IC -0.0248 (t -10.34), h5 -0.0174 (t -4.43); h10 -0.0127 (t -2.10, now fails) | h1/h5 reproduce |
| paper book (11-25 block, not re-run) | 18 sessions LOW-DATA, luck percentile 0.74 | PROVEN needs >= 60 sessions |
| high-flyer gate (11-25, stored) | net -0.61%/day, t -3.88, 57 days | still no edge |

- **O1, extreme gap fade (in-sample follow-up of H3): FAILS.** Point-in-time F&O, |gap| >= 2%: long gap-downs -0.13% gross (-0.43% net, t -1.53), short gap-ups +0.003% gross. The fade sits in ordinary gaps, not extremes.
- **O2, delay Buy entries on gap-up (>= +1%) days to 15:15: FAILS the bar, the one lead.** Same-day paired saving vs other Buy names +0.33% (t 1.37, both halves positive, 51 days); raw saving +0.46% (t 1.72); "always delay" +0.19% (t 1.48), so part of it is the tape. At this effect size about three times the sessions would resolve it; a forward shadow arm needs its own pre-registration.
- **O2 is now a forward arm (AF-20261126-15, `gap_up_delay_shadow.py`, from 2026-11-27).** Its in-sample window (through 2026-11-26) is closed to re-judging: do not try other thresholds or entry times on it and call the result evidence. One look at 150 graded days.
- **Correction, point-in-time F&O (futures rows per date) for H1-H6 (judgement after results): no verdict changes** (gap IC -0.036, t -3.20; early-hours list -0.35% a trade).

#### 2026-11-26 — intraday open-session signals and the early-hours predictor: ordering exists, nothing clears costs (AF-20261126-12)

Pre-registered before any return (`docs/audits/2026-11-26-intraday-open-signals-preregistration.md`; `study.py`, `result.txt` in `research/out/intraday-open-signals-20261126/`). 103 sessions 2026-06-30..11-26 (pre-open arms 68). Judged universe F&O (current list) with ADT >= Rs 10 cr, about 218 names a day. Decisions at 09:10 (pre-open, stamped 09:10 IST, after auction order entry closes) enter at the 09:30 bar open; exit is the 15:00 bar close (bars are labelled by start; the 15:15 bar has negative volumes). Day is the unit; the bar is |t| >= 2.81 (Bonferroni over 5) and the same sign in both halves.

| arm (F&O) | daily statistic | t | halves | best book after costs |
|---|---|---|---|---|
| H1 `early_hours_predictions` emitted list (median 8 names; 283 stale-date rescores excluded per the addendum) | excess -0.001% | -0.01 | -0.002 / +0.001 | long -0.36%/trade (t -2.94) |
| H2 pre-open imbalance | IC -0.008 | -0.84 | -0.024 / +0.007 | none |
| H3 pre-open IEP gap | IC -0.035 | -3.34 | -0.032 / -0.039 | long-short gross +0.13% vs 0.60% cost |
| H4 first-bar return | IC +0.006 | +0.59 | -0.016 / +0.028 | none |
| H5 VWAP deviation at 10:15 | IC -0.083 | -4.00 | -0.218 / +0.049 | fails on halves |
| H6 live `orb5minLow` (addendum, bar 2.87; 34 days, median 6 names) | excess +0.14% | +1.55 | +0.207 / +0.074 | long -0.39% (t -3.42); low minus `orb5minHigh` -0.05% gross |

- Post-result data note on H5 (not graded): the -0.218 first half is not confined to bars from the pre-2026-08-01 fetcher (IC -0.120 before, -0.072 after); unexplained. The July audit's `orb5minLow` +0.162 / `orb5minHigh` -0.151 pair does not reproduce: the two lists' returns are indistinguishable.

- **The production early-hours list has no edge.** It picks gap-up names with buy-heavy books; gaps fade (H3), so its gap preference points the wrong way, and its picks match the universe exactly before costs.
- **Gaps fade on liquid names (ordering PASS); the spread is a fifth of the cost.** SQL re-derivation without the ADT/corporate-action guards: IC -0.033, t -3.08. Long the bottom gap decile alone: -0.26% after 30 bps.
- On ADT >= Rs 5 cr (about 1,080 names), first-bar reversal (IC -0.037, t -6.67) and VWAP deviation (-0.075, t -7.59) also pass ordering. They are mid-cap effects, absent or unstable on F&O (the July bid-ask-bounce caveat), and no book clears costs (best long-short +0.25% gross vs 0.60%).
- Re-confirms the July audit (23 sessions) on 4.5 times the sample: intraday is mean-reverting, and the reversal is smaller than a round trip. Not tested (would be new pre-registrations): extreme-tail-only books, and using gap fade as an entry-timing rule for trades the positional book makes anyway, where it would not pay its own round trip.

#### 2026-11-26 — pre-registered: intraday blend without breakout (AF-20261126-10)

Arms, cohort (first 20 sessions with `reversal_score`, from 2026-11-27) and ship bar are frozen in `docs/audits/2026-11-26-intraday-blend-arms-preregistration.md`. Do not grade earlier or change an arm after reading a cohort session.

#### 2026-11-26 — intraday screener shadow arm graded: the repaired score adds no information (AF-20261025-01)

Pre-registered (`research/out/af-20261025-01/PREREGISTRATION.md`; `grade_shadow.py`, `result.txt`, `placebo.txt` beside it). 19 sessions 2026-10-29..11-26 (**LOW-DATA**), 541,468 symbol-cycles, entry = next 15m bar open after the cycle, exit = session close, per-cycle rank IC averaged by day. Stored components only (breakout + screener), not the published score.

| arm | daily rank IC | t | top-decile excess | top-decile net of 30 bps |
|---|---|---|---|---|
| live (screener constant 50, so this is the breakout ranking) | -0.0398 | -2.94 | -0.010% | -0.294% |
| shadow blend 0.503/0.497 | -0.0067 | -1.22 | -0.012% | -0.295% |
| shadow score alone | +0.0067 | +1.34 | +0.013% | -0.271% |

- **Frozen outcome: FAILS.** IC difference +0.0332 (t 2.85, halves +0.056 / +0.013) clears its criteria; top-decile excess not above live and under 20 days do not.
- **Judgement (post-result): the IC gain is dilution.** A shuffled shadow score within each cycle gains +0.0274; shadow minus placebo +0.0058/day, t 1.19. **Run a placebo whenever a component is added to a blend whose existing ranking is negative.**
- The top-decile difference moved between -0.001% and -0.002% across two identical runs (unstable tie order); the failure on that criterion is inside that noise.
- **Breakout ranked the wrong way intraday** (IC -0.040, positive on 4 of 19 days), consistent with AF-20261021-04. No weight changed; the published score also carries reversal, recorded in history only from AF-20261126-07.

#### 2026-11-26 — rank hysteresis (`factor_backtest.py --exit-rank`): cuts turnover, does not create an edge (AF-20261126-06)

Pre-registered before any hysteresis result (`research/out/hysteresis-20261126/PREREGISTRATION.md`; outputs beside it). 25 bps/side, top-50, same panel, `exit_rank` = keep a holding while it ranks inside the top N.

| arm | periods / years | one-way turnover | cost drag %/yr | net excess %/period vs universe | t |
|---|---|---|---|---|---|
| `momentum_12_1` 21d, none | 57 / 4.75 | 0.351 | 2.11 | +0.815 | 1.73 |
| `momentum_12_1` 21d, exit 100 | 57 / 4.75 | 0.221 | 1.33 | +0.627 | 1.44 |
| `win_probability` 5d, none | 22 / 0.44 | 0.879 | 22.15 | +0.011 | 0.02 |
| `win_probability` 5d, exit 150 | 22 / 0.44 | 0.742 | 18.69 | +0.162 | 0.34 |

- **Momentum: hysteresis FAILS the bar** (less turnover, lower net excess).
- **win_probability: passes "helps" (less turnover, higher net excess), no edge claim** (under 1 year, |t| < 2; net CAGR is negative in both arms, -13.5% and -5.7%). Turnover stays high (74%): the score itself moves, so a wider band alone does not get it near 25%.
- **Frozen gate vs judgement:** the pre-registered gate said momentum must reproduce +0.80%, t 1.67, 56 periods. It read +0.815%, t 1.73, 57 periods, so the gate as written did NOT reproduce. Judgement (made after seeing it): the panel gained one period; HEAD's harness run on the same panel gives identical output on every field, so the default path is unchanged.
- Only these two factors and these two band widths were run. Do not tune the band on this panel.

#### 2026-11-21 — screener membership: the 3-day window drops half the memberships; both replays rerun on valid membership (AF-20261106-04, AF-20261106-01)

Pre-registered before any return was read (`docs/audits/2026-11-21-screener-membership-preregistration.md`, `...-semantic-replay-rerun-preregistration.md`); a 3-date and a 2-date smoke run preceded the full runs and no definition changed after them. Membership is rebuilt from `screener_appearances` episodes (`scripts/screener_membership_replay.py`); 54 sessions 2026-09-01..2026-11-19; next-session open to close; Rs 1 cr ADT, |r| <= 40, at least 1,489 names a date; the 20 provider-shared screener ids are dropped from both arms. Artifacts: `research/out/screener-membership-replay-20261121/` and `research/out/screener-semantic-replay-rerun-20261121.json`.

- **The defect is large.** On 2026-11-20 production's window held 56,928 memberships; every confirmed open membership is 110,026, so 48 percent were missing from the feature input and from `screener_membership_snapshot`/`_runs` (the capture). Every open episode has its row in its provider's `*_screener_stocks`, a sync refreshes `last_seen` on all current members, and the stale ones are ETnow 32 and ET Marketstats 300 of 88,527 (0.4 percent); a grace of 1 day, 7 days or none gives the same primary result.
- **The instrument is valid.** The rebuilt old arm equals the stored capture exactly on 13 of 14 dates (Jaccard 1.0000; 0.9937 on 11-05) and matches the stored `screener_momentum_score` at correlation 0.9997-1.0000 (exact match 67-90 percent, 100 percent on the latest date; labels were revised since). This also explains the unexplained 2026-07-31 mismatch recorded in `screener_features_fetcher.py`: that reconstruction used the wide window, production the 3-day one.
- **New membership ranks better than production's, with no tradeable edge in either.** Paired rank IC (new minus old) on `screener_momentum_score`: +0.0242, t 8.46, halves t 5.55 / 6.34, better on 48 of 54 dates; own IC vs zero old +0.0119 (t 1.32), new +0.0361 (t 3.93); coverage 90 to 94 percent. Top-50 net of 0.32 pp: old -0.473 percent (t -4.91), new -0.308 percent (t -3.55), paired +0.165 (t 2.36): both lose after cost. Verdict under the AF-20261026-71 ship rule: NOT harmful; it adds no edge claim.
- **The semantic relabeling candidate is harmful on valid membership.** Same frozen manifest and policy (`1447de3f...`): paired IC (after minus before) -0.0219, t -3.94, halves t -1.88 / -3.66, better on 16 of 54 dates; own IC before +0.0186 (t 2.59), after -0.0032 (t -0.58); top-50 net paired -0.106 percent (t -1.85). It fails the ship rule. The 2026-11-06 v3 replay stays void; this is the valid evidence, and it says do not apply the candidate.
- **Limits.** Template names, categories and labels are current ones (hindsight); one falling tape, about 54 sessions; no size or volatility control (a momentum-like score can be a volatility detector, untested here); a closed episode that sat through a dead sync cannot be detected, only open ones.
- **What shipped, and what did not.** The capture now records the gated open set (`load_open_memberships`, commit `e17d9151`; first run 2026-11-23 is the population boundary: rows dated before it hold the 3-day window and are not comparable, about 110k rows a day instead of 57k). The features keep the 3-day window: `screener_momentum_score` has the largest engine weight and `ml_ensemble` and `exit_policy` train on it, so a new window needs rebuilt history and a retrain, which is the owner's decision.

#### 2026-11-20 — pre-registered: all-expiry futures OI change and MC index contribution (AF-20261119-09/-10)

Definitions committed before any result (`docs/audits/2026-11-19-oi-and-index-contribution-preregistration.md`, c0a3f62c); bar |t| >= 2.58, next-open entry, Rs 1cr ADT, winsorised, `is_suspect = 0`, t on non-overlapping dates. Scripts and outputs: `research/out/af-20261119-09/`, `research/out/af-20261119-10/`.
- **Test A, `stock_futures_eod_history` 2021-01-21..2026-11-12 (265,366 symbol-days, 287 names, 1,434 dates).** `oi_pct_all` (matched-contract OI change over the two nearest expiries) has a **significantly NEGATIVE** rank IC: h1 -0.0246 t -10.21 (6/6 years), h5 -0.0170 t -4.39 (5/6); ex-expiry-week h1 t -10.42, h5 t -3.51, h10 -0.0212 t -4.12 (all 6/6). Near-month `oi_pct_near` (what the repo stores) also passes at h1 (t -9.33) but **fails at h5 (t -0.90) and h10 (t -0.51)** on all sessions and recovers at h5 only once expiry weeks are removed (t -2.61): the rollover distortion is real at multi-day horizons, not at h1. `oi_conf_all` (OI change signed by the day's return) is null at every horizon (|t| <= 1.41).
  **This supersedes the "no edge" readings for `oi_change` / `oi_pct_change` (13-14 dates, LOW-DATA).** It is an ORDERING claim: top-minus-bottom quintile spread is -10.7 bps (h1) / -17.5 bps (h5) / -29.3 bps (h10 ex-expiry), below a ~20 bps futures round trip at h1. Not tested: whether it is a disguised attention/volatility effect (partial out |ret1| and volume) or tradeable long-only after costs (`factor_backtest.py` arm). Do not wire it as a weight.
- **Test B, MC `getAllIndexContribution`, NIFTY 50, 2023-10-10..2026-11-19 (757 sessions; history starts there).** Validation passed: `net_contri` vs NIFTY 50 point change Pearson 0.9939. Rotation `R5` -> next 5-session NIFTY 50 return: -19.6 bps per sd, t -1.29 (150 periods), FAIL. 5-session reversal IC split by `R5` vs its trailing-252 median: high +0.0305 (46 periods) vs low +0.0420 (53), diff t -0.70, FAIL. Not a regime conditioner on this sample; short history, so weak evidence.

#### 2026-11-12 — population boundary: technical input and trade levels move to the session's own bar (AF-20261112-01)

- **Before this fix, for date D, every `technical_signals` row written by the in-session scan carried the D-1 bar** (the scan was dated by the wall clock and read stored bars; the EOD bar lands at 16:00 and the scan stopped at 15:30). Live 2026-11-11: 415 of 2,164 rows, including all 213 pattern-fired rows, carried the 11-09 close. The 18:50 grid rows (1,747) were correct. Measured share with `cmp` = previous close: 380-514 rows a day, 2026-11-05..11-11.
- **So every graded `technical_score`, and the ranker's +0.034 technical rank IC (2026-10-26 subsection), measured a ONE-SESSION-LAGGED pattern signal**, and confluence entry/stop/target levels sat on the D-1 close for those names (4 of 7 published picks on 2026-11-12).
- **From the 2026-11-12 18:50 ml-daily-ops run onward:** pattern rows for date D are computed on D's final bar, stale same-date rows are recomputed by the grid, and confluence levels anchor on the latest stored close. **Never pool `technical_signals` signal fields, `unified_recommendations.technical_score`/`unified_score`, or confluence levels across this boundary.** No re-measurement has been run; the technical engine's edge on same-session patterns is unmeasured until ~20 post-boundary sessions exist.

#### 2026-11-10 — edge re-check: momentum/value re-run, two new combinations fail, forward leads read
- **`factor_backtest.py` re-run (21d, top-50, 25 bps/side; `--min-adt` is in RUPEES, `--min-adt 1` means no floor).** Rs1cr (default) reproduces 2026-10-27 exactly: `momentum_12_1` +0.80%/period vs universe, t 1.67 (vs NIFTY500 +0.96%, t 1.29); `value_book_to_price` +0.75%, t 1.96 (vs NIFTY500 +1.19%, t 1.77; 2025 and 2026 negative). **At Rs10cr both halve: momentum +0.55% (t 1.06, max DD -32.2%), value +0.44% (t 1.06).** The edge sits in the less liquid names. Value reads `trendlyne_pb_history`, which the Phase 0 audit rejected for research, so its reading is unauditable whatever the t.
- **New test 1, stated before running: 50/50 percentile blend of momentum_12_1 and PIT PAT growth YoY** (dalalos net income dated by first `nse_results_filings.broadcast_ts`, Rs10cr, price >= 20, top 30, 21 sessions, next-open, 25 bps on turnover; 56 periods 2022-02..2026-09; NOT survivorship-filled). Bar: beat the universe AND each component. **FAIL:** blend +0.42%/period vs universe (t 0.97), below momentum alone (+0.94%, t 1.72; blend minus momentum -0.52%, t -1.35); blend second half +0.01%. Do not re-propose the blend.
- **New test 2, stated before running: trend filter on the momentum book** (hold only when the equal-weight Rs10cr universe is above its 200-session mean, else cash). **FAIL:** max DD -28.6% -> -16.1% but CAGR 24.1% -> 16.3% and Sharpe 0.86 -> 0.75; the 11 filtered-out periods were rebounds (momentum +3.37%/period in them).
- **Forward leads, read 2026-11-10:** Bharat Alpha `s1-20261009` 18 days +0.665%/day net of 40 bps over the Rs1cr universe (t 1.91, 44 of 309 picks unmapped by ISIN, likely BE/SME, so biased), the 4 days after 2026-11-03 -0.06%/day; `capitulation_rule` 12 days -0.51%/day at 40 bps (dead forward, as in 2026 backtests); paper book 8 sessions LOW-DATA; Q2-FY27 drift shadow arm has no closed cohort yet (first 2026-11-18, verdict 2027-06-30). DL engine 5d rank IC +0.003 (t 0.74, 90 dates), 43% of predictions saturated.
- **2026-11-11 — zero-weight engines re-tested in non-directional roles** (`unified_recommendations_history`, 56 dates 2026-08-10..11-03, Rs10cr, ~842 names/date, 5d next-open, t deflated by sqrt(5) for overlap). **No engine predicts direction** (all |IC| <= 0.021 except ml +0.062, t 1.9). **Magnitude (|abnormal 5d return|) beyond a vol20 + vol5 + |yesterday return| + liquidity baseline: `breakout_score` +0.089 (t 8.5, halves +0.094/+0.084, flags best AND worst decile), `confluence_score` +0.056 (t 4.3), `cs_score` +0.046 (t 3.1, no data in the second half), `smart_money_score` +0.035 (t 1.8), `screener_stock_score` and `dl_score` ~0.** Adding breakout to the baseline raises the magnitude forecast's rank-corr 0.169 -> 0.197 (t 7.8). Breakout is a volatility/event forecaster: usable for sizing, stops or option selection, never as a Buy/Sell weight. Meta-label test (engine IC inside the momentum top quintile): none significant. DL's own `uncertainty`/`confidence`/|`exp_ret_5d`|/prob spread add nothing beyond vol20 (|IC| <= 0.013, 76 dates), so DL has no measured role in any form. Economic value of the magnitude signal (a sizing or straddle book) is NOT measured: 56 dates is too short for a book-level test.
- **2026-11-11 — PRE-REGISTERED breakout sizing shadow (written BEFORE any forward session; AF-20261111-02; `src/server/sizing_shadow_arm.py`, protocol frozen in `app_settings['sizing_shadow_protocol']`).** Hypothesis: re-weighting the frozen paper book's own holdings by a breakout-adjusted volatility forecast lowers the book's risk relative to a vol-only forecast, without lowering its Sharpe.
  - **Names:** exactly the paper book's `published` arm holdings each day (its own frozen protocol a0dcc6ca6fd1cef2), replayed from 2026-10-27.
  - **Arms (same gross exposure):** `equal` (must reproduce the paper book's net exactly or the run aborts); `inv_vol` w ~ 1/vol20^0.494; `inv_vol_breakout` w ~ 1/(vol20^0.346 x exp(0.335 x breakout percentile among Rs10cr names)). Both forecasts fitted on the SAME window, 2026-08-10..11-04 (|abnormal next open-to-open return|, Rs10cr, 47,033 rows); fit on the first half and tested on the second, the breakout forecast's daily rank-corr with |next move| was 0.203 vs 0.190 for vol20 (gain +0.014, t 3.9, 28 dates). Weight changes are charged 0.16% per side (entries, exits and daily resizing).
  - **Primary:** paired one-sided t <= -1.65 on (inv_vol_breakout daily return)^2 minus (inv_vol daily return)^2, AND inv_vol_breakout's Sharpe not below inv_vol's. Forward sessions from 2026-11-12; LOW-DATA below 60 sessions (earliest verdict ~2027-02-09). Everything before 2026-11-12 is informational only (it overlaps the fit window; 9 sessions on 2026-11-11 read ann vol equal 20.9%, inv_vol 20.2%, inv_vol_breakout 20.4%).
  - **Not allowed after the first forward session:** changing the coefficients, the arms, the cost, the bar or the base book; a change is a new version. Even a PASS means "a modest risk reduction on a 10-name book", not a return edge; nothing touches live `position_size_pct` before a verdict.

#### 2026-11-06 — removing the red-flag veto from Low Debt Stocks / Decreasing Quarterly Losses fails the ship rule (AF-20261105-03, AF-20261106-04)

Replay of 45 batches of `unified_recommendations_history` (latest per IST date, 2026-09-01..11-04). Membership is rebuilt from `screener_appearances` episodes open on the batch date; the timestamped capture is not usable (AF-20261106-04). Affected names are those whose only red flag is ETnow 8486 or 8651: ~15 per rated batch, 745 graded name-days, a nearly fixed basket of ~35 names. Counterfactual label is `_classify(min(100, stored x 2))`, with coverage-demoted Holds kept Hold. Returns run from the next session's open, |r| <= 40%. Script: `scripts/measure_veto_removal_replay.py`; per-date output: `research/out/veto-removal-replay-20261106.csv`.

- **The vetoed names trailed the Hold cohort they would join:** 1 session -0.33% (t -2.91; halves t -2.96 / -1.20; 31 of 45 dates negative). On ADT >= Rs 1 cr: -0.47% (t -2.67). 5 sessions: -0.57% (t -3.15, overlapping windows); 9 independent windows -0.77% vs the batch (t -1.70). Per screener, 1 session vs the batch: Low Debt -0.38% (t -2.79), Decreasing Losses -0.25% (t -1.55).
- **Fails the AF-20261026-71 ship rule** (t <= -2 in the first half). The veto stays; migration `20261106120000` restores the labels and the classifiers keep the risk reading. Removing it would have moved Sell -> Hold 265, Strong Sell -> Hold 177, Strong Sell -> Sell 126 and Hold -> Buy/Strong Buy up to 16 times over the 45 batches (Buy counts are an upper bound because the high-vol veto is not modelled).
- **No mechanism:** debt-to-equity is missing for 19 of 20 Low Debt members, so this is "the basket ETnow returns underperforms", not "low debt underperforms". One falling tape, one basket, other red flags from today's catalog.
- **The screener re-review's v3 replay (AF-20261106-01) used the under-captured membership and does not stand as evidence either way.**

#### 2026-11-05 — what the Sell label is, and the confluence reference-population fix (AF-20261105-02/-03/-04, AF-20261030-05)

Replay of `unified_recommendations_history`, 8 HIGH_VOL batches 2026-10-27..11-05. Stored score = `(confluence/3 + 2*technical_pct/3) x quality x high_vol x crowding`, x0.5 on a red flag; reproduces 2,140 of 2,143 two-engine rows within 1% on the 11-04 batch. Use stored confluence as is, since it is already a percentile.

- **Under HIGH_VOL, Sell is made by penalties.** 2,004 of 2,143 names tie on technical, so their pre-penalty score is 31.5-64.7: they cannot reach 30 or 70 unaided. 646 of 651 Sell or Strong Sell labels were above 30 before penalties.
- **Sell is a risk label, not a forecast of no rally.** 4%+ jump rate on 11-05: Sell 9.0%, Strong Sell 8.6%, Hold 8.0%, all 8.9%. Over 35 sessions Sell minus Hold -0.32pp/day (t -1.13, 15 of 35 days positive), while the 4%+ fall rate is higher for Sell in every regime (HIGH_VOL 7.88% vs 4.29%; BEAR 9.21% vs 6.38%; SIDEWAYS 5.91% vs 3.37%). Mover flags, not returns; 35 sessions in one falling tape.
- **Results raise moves, not direction.** Names with results filed in the prior two sessions made a big move 18.0% of the time vs 9.5% (one day, 11-05).
- **Effect of the reference and overlay fixes, 11-04 batch:** 229 of 2,140 labels change: Sell -> Hold 106, Hold -> Sell 66, Strong Sell -> Sell 26, Sell -> Strong Sell 21, Strong Buy -> Buy 6, Buy -> Hold 3, Hold -> Buy 1. Mean per batch: Sell 444 -> 406, Hold 1,438 -> 1,470, Buy 12 -> 16, Strong Buy 56 -> 52, Strong Sell 192 -> 197.
- **Paired rank IC, new minus old, close-to-close excess against the batch mean:** 1 session -0.0009 (t -0.32, 7 batches, better 3 of 7); 5 sessions +0.0019 (t +0.56, 3 batches). Same ship rule as AF-20261026-71 (ship unless t <= -2 in either half): neutral, shipped. **This corrects defects; it does not add edge.** Moved cohorts: Sell -> Hold +0.14% / +0.80% (1 / 5 sessions), Hold -> Sell -0.26% / -0.35%; LOW-DATA, 3 overlapping 5-session windows, one rally included, so a sanity check only.
- **Population boundary: rows generated after this change deploys use a tradeable-universe confluence percentile. Never pool them with earlier rows.**
- **Committed 2026-11-06 as `e1118e6b`; the only score-moving hunk is the confluence reference fix measured above.** The other ranker hunks
  record and do not score: `penalties` JSONB (pre-penalty score/class, quality/red-flag/high-vol/crowding multipliers, fresh-result flag)
  is written next to the unchanged `unified_score`. Use it to grade AF-20261030-05's risk-only abstention once enough rows exist
  (rows begin with the first ranker run after the 2026-11-06 migration). No new backtest: nothing in the blend changed.
- **Trap:** the digest's +4% bar is not market-adjusted. On a +2.4% Nifty day 27 of the 58 wrong Sells beat the index by under 3 points.
- **Uncommitted screener semantic policy, reviewed 2026-11-06 while another session was still editing it (read-only, current membership, policy as of 23:56 IST; not a return measurement):** 768 of 2,324 distinct catalog name/category/bias entries change label, 105 of them direct bullish/bearish flips. Red-flagged names 887 -> 828: 64 lose the x0.5 veto (28 ASM/GSM, 13 Low DVM, 9 Increasing Trading Activity; 30 of the 64 are Sell or Strong Sell today) and 5 gain it (Highly Pledged). 15 names lose every directional screener, so the coverage rule would make them Hold (2 are non-Hold today). No forward-return reading exists for this change; do not treat its labels as measured.

#### 2026-11-05 — Phase 0 of the clean-slate rebuild (separate repo `bharat-edge`, branch `phase0-sdd`): H1 void, H2v2 ungradeable, H3 passes the letter only

Full text: `D:/Github/bharat-edge-sdd/docs/phase0-verdict.md`; defect row AF-20261104-04. Recommendation (owner may overrule): Phase 1 only, as a research and risk tool with no calls.

- **H1, provisional (momentum_12_1, 56 disjoint periods 2022-01-10..2026-10-13, ~37 names, 16 bps/side): frozen letter KILL, t -0.24 vs NIFTY 500, but the panel is DEFECTIVE and the result is VOID.** `alpha.adjustment` misses most splits and bonuses (790 closes below 0.65 of the last close, 15 with an adjustment row; BAJFINANCE 2025-06-17 reads -90%, legacy -1.6%). Do NOT quote it as evidence that momentum fails or works. The seam-repaired diagnostic (+1.33%/period, raw t 1.72) was written after the result was read and is also under 2.0; do not quote it either. Ran momentum-only: book-to-price dropped, quality formable on 6 of 57 decisions.
- **H2v2: UNGRADEABLE.** 80.6% of events take inputs from rejected Dalalos net income. Its +0.63%/period (4 independent periods) rests on one week and has no usable t; do not quote it.
- **H3 (s1 picks, 2026-10-01..11-03, 22 sessions, 220 picks).** Every return is a mean per day, equal-weighted across the day's picks, open to close, as excess over the same-day universe mean, net of a 40 bps round-trip cost. Frozen letter PASS (99.5th null percentile at 40 bps, cost-free ADT-bucket null, +0.564% per day, t 2.41). Decision reading FAIL (173 fillable picks vs a gap + ADT-decile null: 60th percentile, +0.232% per day, t 1.10; it reaches the 96.5th percentile only at an assumed 18 bps, which a 2,000-draw rerun does not confirm (94.95 raw, 97.4 winsorised), and fills and costs are unmeasured). The leak check (0.1488 vs 0.15) covers only the published top 10, 11 of 22 dates are over the bar, and a full-width rescore on 14 days reads 0.110. 48.1% of gross excess is from 17.7% of picks in series BE, which have no same-day exit. The pass comes from 14 days of one model version (s1-20261009). Not counting it is a post-result judgement, not a plan rule. Quote only as 'passes the letter, not tradable as published'; one falling tape; a pass would only ever mean paper with real fills.
- **Vendor history:** Trendlyne P/B table rows hold Moneycontrol values from 2026-07-10 (100.00% identical, n=185,033); for P/E the identity is shown only from 2026-08-15 (n=127,166). The Trendlyne-authored span cannot be audited. 'Dalalos' rows are Mojo. 4 sessions are missing from `alpha.trading_day`; the false factors they cause sit on three ex-dates (2022-08-10, 2024-03-04, 2026-09-16), counted per ex-date.

#### 2026-10-26 — ranker re-graded on 41 post-change dates; `breakout` zeroed; stale claims corrected

Panel: every `unified_recommendations` run 2026-08-10..10-15 (41 dates, ~2,030 names/date), **dated by
`generated_at` in IST** and graded on the NEXT session it could be acted on. Reproduce with
`scripts/measure_blend_arms.py` (read-only). h=1 dates are independent; 5-session t uses every 5th date.

**Component rank IC, next-session open-to-close (o2c) / open-to-open (o2o, the `factor_edge --entry open`
convention):**

| engine | o2c IC | t | positive | o2o IC | live weight |
|---|---|---|---|---|---|
| `technical_score` | +0.0335 | +6.61 | 37/41 | — | yes |
| `confluence_score` | +0.0428 | +3.60 | 32/41 | — | yes |
| `ml_score` | +0.0287 | +2.74 | 24/37 | — | yes (gated to neutral by calibration) |
| **`breakout_score`** | **-0.0346** | **-2.92** | **12/41** | -0.0110 (t -0.93) | **was 0.05-0.15 -> now 0.0** |
| `screener_stock_score` | +0.0331 | +5.60 | 34/41 | — | 0.0 (re-adding it was tested and adds nothing; not changed) |
| `fundamental_score` | +0.0232 | +3.89 | 29/41 | — | not an engine |
| `dl_score` / `smart_money` / `cs` | +0.001 / -0.005 / -0.038 | — | — | — | 0.0 |

**`breakout` ZEROED (AF-20261026-44).** Its weight rested only on the classifier's own purged-OOF AUC
(0.61; `model_registry` still records 0.68-0.70 on every 2026-10 retrain) for a ">=6% up-move" label — a
volatility label, the "AUC can be excellent and useless" class. Replay on identical rows (blend_walkforward's
exact `_normalize_to_100` / `_blend` mirrors; post-blend vetoes not replayed, BASE-vs-stored rank corr 0.60),
paired per-date IC delta of the new weights over the old, pre-registered to count only if positive in BOTH halves:

| return | all | t | better | 1st half | 2nd half | liquid (ADT >= Rs 1 cr) |
|---|---|---|---|---|---|---|
| next-session o2c | +0.0073 | +4.86 | 33/41 | +0.0088 (17/20) | +0.0059 (16/21) | +0.0093, t +4.27 |
| next-session o2o | +0.0026 | +1.80 | 24/41 | +0.0027 (12/20) | +0.0025 (12/21) | +0.0045, t +2.13 |
| 5-session hold | +0.0051 | +1.91 | 29/41 | +0.0047 | +0.0055 | +0.0059 |

Positive under every return definition, in both halves, and in every regime that occurred (BEAR 8/10,
HIGH_VOL 4/4, SIDEWAYS 21/27). **Size it honestly: strong only on open-to-close (t 4.9); modest on the
canonical harness's open-to-open (t 1.8).** BULL and CRASH never occurred in the panel — their removal is
extrapolated. Score sd 14.5 -> 14.7, so the 70/80/30/20 class thresholds were NOT retuned. Top-decile mean
excess -1.3bps (t -0.45) at 1 session, -16.9bps (t -0.85, 9 windows) at 5: not significant.
**Population boundary: rows generated from the 2026-10-26 evening run onward carry no breakout contribution —
never pool them with earlier rows.**

**Canonical harness, same panel (`factor_edge.py --date-col computed_at --entry open`, run 2026-10-26, not
persisted):** `unified_score` 1d +0.017/0.508 (48 dates, "no edge" by the AUC >= 0.55 bar), 5d +0.036/0.517
(eff 8.8, LOW-DATA); `breakout_score` 1d **-0.018**, 5d **-0.009**. Same signs as above, smaller
magnitudes — mostly the return definition (open-to-open adds the next night's gap). By this file's own
verdict rule the ranker is still **"no edge"**: the rank IC is real, the hit-AUC stalls at ~0.51 (the
"IC-real-but-AUC-stalls" shape below). Do not quote t 6.3 without that sentence.

**Same panel, evening of 2026-10-26 — three follow-ups (AF-20261026-50..52), none changes a weight.**
- **`technical` is sparse, not broken: keep it.** `technical_signals.signal_score` is 0 on 92-99% of rows
  since July (the table became a full-universe feature table; non-zero = `detectSignals()` found a pattern),
  so 94% of names tie at `technical_score` 47.5 on a ranker run. It is still the most consistent component:
  o2c1 IC **+0.034, t +6.8, positive 38/42**. Zeroing it (`measure_blend_arms.py --drop technical`) makes the
  blend WORSE: o2c1 delta -0.0041 (t -3.65), negative in both halves. Do not "fix" the ties.
- **`screener` back at 0.10 (pre-registered single arm): passes the letter, fails on size.** o2c1 delta
  **+0.0022** (t 3.07; 1st half +0.0016, 2nd +0.0028), r5 -0.0003 (t +0.40), o2o1 -0.0004. A +0.002 IC gain
  confined to the next-session open-to-close, nothing at the 5-session hold the labels are used on, is not
  worth a weight change. The 2026-08-30 zeroing stands.
- **Concall tone (`concall_takeaways`, 475 events, 34 entry dates, entry = next open after the takeaway was
  generated): NO EDGE.** Confident minus not-confident excess +0.08% at 1 session (t 0.40), +0.35% at 5
  (t 0.83), sign flips between halves. Against the universe MEDIAN both groups read +0.1-0.7% — the
  median-benchmark trap again; against the mean they are ~0.

**Two input-logic corrections, each replayed point-in-time on the same 42-date panel before shipping (rule
written first: ship unless the paired IC delta has t <= -2 in either half at o2c1 or r5).**
- **Confluence fundamental overlay (AF-20261026-71):** missing fields scored as bad, and a missing D/E
  earned the +2 low-debt bonus (`null < 0.5` is true in JS: 335 names vs 108 with a real low D/E). Fixed to
  score present fields only, rescaled to 0-12, NULL when none (ranker imputes the median, AF-20261026-70).
  NEW minus OLD on the same fundamentals snapshot: every delta within +/-0.002, no half reaches t -2
  (o2c1 +0.0007, r5 +0.0009). Rebuilt input matches the stored one at rank corr 0.946. Neutral: shipped.
- **ROE quality-gate fallback (AF-20261008-15):** the gate saw ROE for 318 names; the investsights
  fallback fills 1,874 and adds the x0.8 negative-ROE demotion for ~226. Point-in-time
  (`quant_scores_history`, investsights by `fetched_date`): no half below t -2; second half (full
  coverage) helps everywhere, r5 liquid +0.0026 (t +3.00, better 20/21). Default flipped ON.

**"Would following it as a trade have paid?" — 2026-10-26 (AF-20261026-72). Entry always AFTER the signal
was visible, costs 0.32% delivery / 0.18% intraday, excess vs an equal-weight liquid basket over the same
window.** Every source graded here loses or is unproven as a mechanical trade:
- **Screener appearance -> exit (`screener_appearances`, 1.75M episodes, May-Oct).** 24% vanish before the
  next open (untradeable). Liquid closed trades: median hold 1 session, net -0.50%, win 38%, excess -0.41%
  (t -16, both halves). Bullish screeners lose MORE than bearish (Trendlyne -0.47% vs -0.33%). With ALL
  trades counted (open ones marked at the last close): of 1,078 screeners, **0 reliably profitable, 136
  reliably losing** (Bonferroni |t| >= 4.07 and same sign in both halves). Screeners flag a move after it
  happened.
- **TRAP, hit here: exit-on-signal-loss + closed-trades-only = survivorship.** "Sell when it leaves the
  screener" closes winners (an upside screen drops a name when its price rises) and leaves losers open.
  Closed-only, four Trendlyne Forecaster screens looked like real winners (t 4.4-6.2, both halves); with
  open positions included "High upside potential by Forecaster" fell from +3.32% (t 6.15) to +0.96%
  (t 1.2) and "Consensus Upside" from +0.89% (t 5.1) to -0.46% (t -2.0). Any exit rule driven by the signal
  itself must be graded on ALL entries, open ones marked to market.
- **Analyst consensus target upside as a factor (`feature_store.analyst_target_upside_pct`, 68 dates,
  liquid): NEGATIVE.** o2c1 IC -0.023 (t -2.7), r5 -0.043, r20 -0.068 (4 eff dates); unchanged after
  removing trailing 5d/21d return (o2c1 -0.030, t -3.9). corr(upside, trailing 21d return) = -0.36.
- **MoneyControl broker BUY calls (`mc_broker_reco`, 1,790, entry after MC posts them):** 20-session excess
  -1.22% (t -2.6), 60-session -1.27%, target hit within 60 sessions 21%; every broker with n >= 40 negative.
- **MoneyControl chart patterns (`mc_chart_patterns`, 274 with dates and levels, daily bars, stop-first on
  an ambiguous day):** 185 stops vs 26 targets, win 17%, net -2.34% (t -10), excess -1.51% (t -6); every
  timeframe and pattern type with n >= 15 negative.
- **ET Calls (ET precos API, 616 closed calls, NOT stored anywhere locally).** ET's arithmetic is honest
  (claimed % = ours on every call; 95% of BUY/EXIT prices inside that day's range), but 17% of intraday
  BUY prices were not available in the 15m bar at/after publication. At ET's prices: +0.89%/call (t 3.3).
  As a READER entering after publication: median -0.12%, win 47%, halves +1.75% / -0.47% — no reliable
  edge. Jyoti Budhia +0.41% -> -0.03% (slippage eats it); Foram Chheda -0.72%; DSIJ +6.4% mean but median
  +1.5%, n=48, driven by a few 50-210-day holds in a rising tape.

**Toward a book that makes money after costs — 2026-10-27 (AF-20261026-73).**
- **Futures carry over 2021-01..2024-07 (`stock_option_features_history`, 788 dates, 163 names; pre-registered,
  direction fixed from 2026).** TRAP first: that table's `spot_proxy` is DERIVED from the future
  (`F * exp(-rT)`, `nse_fo_bhav_history_fetcher.py`), so `forward / spot_proxy` is a constant 6.5%
  annualised; carry must use the `stock_ohlcv` close. Result: next-session open-to-close IC **+0.022, t +5.7
  on 779 independent dates, positive every year** — real, and it matches 2026. But the pre-registered
  long-only book FAILS: top quintile, 5/10/21-session holds, excess -0.11% / -0.27% / +0.09% per period
  (73-77% turnover). Sized: top quintile beats the F&O universe by +3.2 bps/day gross, long-short +7.7 bps/day
  (t 3.9), against ~20 bps per futures round trip (`indian_market_costs`, STT 0.05% post Finance Act 2026).
  **Real and untradeable at retail cost.** Do not wire it as a standalone trade.
- **Capitulation triple, re-checked at 0.183% intraday cost (was validated at 0.15%):** full history
  +0.47%/day, t 3.32 (ADTV >= Rs5cr), but **2026 YTD -0.14%/day (win 38%), out-of-sample since 2026-08-21
  -0.02%/day, and at ADTV >= Rs25cr zero over the whole history (+0.01%/day)**. The edge was a 2021, small-cap
  phenomenon. Not currently tradeable; `trade-desk/references/edge-inventory.md` updated.
- **Selective long book on the ranking (`paper_book.py`, protocol frozen 2026-10-27 00:00 IST, hash
  a0dcc6ca6fd1cef2).** 10 names, enter top 2% liquid, exit below top 25% (or 21 sessions unless still top),
  16 bps/side, graded against 200 sticky-random books with identical mechanics. Retrospective 51 sessions
  (NOT evidence): reblend_no_ml +8.98% excess, beats 96% of random books, halves +0.66%/+8.32%; published
  +0.89%, beats 66%. A 10-name random book ranged -3.8%..+7.4% over the same window, which is why only the
  forward block decides. PROVEN requires >= 60 forward sessions, above the null's 95th percentile, both
  halves positive — earliest possible ~2027-01-22.

**What each label earns (excess vs the SAME-DAY, SAME-LIQUIDITY-DECILE MEAN, direction-signed).** Two traps
were hit computing this and both are now named: an all-universe benchmark credits every liquid name ~+27bps
(liquid beat illiquid in this window), and a MEDIAN benchmark makes any large bucket "win" on 40/41 days
because returns are right-skewed — use the tier MEAN.

| label | next session | 5 sessions | t (5s) | median cost | 5s net of cost |
|---|---|---|---|---|---|
| Strong Buy | +3.1bps | +17.8bps | +0.33 | 37bps | **-18.8** |
| **Buy** | +6.1bps | **+77.7bps** | **+3.48** | 38bps | **+39.6** (but liquid >= Rs 10 cr: +19.0 gross, below cost) |
| Hold | +1.9bps | +6.9bps | +1.42 | 48bps | -41.0 |
| Sell (short) | +6.9bps | +41.4bps | +3.57 | 47bps | -5.4 |
| Strong Sell (short) | +9.0bps | +24.2bps | +1.15 | 66bps | -41.3 |

- **No label clears costs as a one-session trade.** Only **Buy at a 5-session hold** clears its estimated
  cost, and mostly in less-liquid names.
- **Strong Buy is not demonstrably better than Buy** (paired: -6.1bps t -0.38 at 1 session; -36.7bps
  t -0.94 at 5). The higher label earns no extra confidence. EVIDENCE, not acted on — a threshold change
  measured on the same 41 days as the weight change would be stacking two fits on one sample.
- **Short calls are directionally right but not tradeable as stated:** Sell beats costs by -5.4bps net, and
  Strong Sell's median ADT is Rs 0.76 cr — mostly names that cannot be shorted in the cash market.

**Stale claims corrected the same day (each marked in place below):** the "clean post-change panel
completes 2026-09-28" forecast (elapsed — 41 dates now); "DL nothing registered since 09-20" (weekly
retrains resumed, none promoted); the 8 `dl_model_performance` sentinel rows (0 left); the analyst-revision
trio "must not be graded yet, ~2026-10" (graded today: no edge); `factor_edge_history` freshness (and the
sweep never grades h=1); the `movement_probability` line that contradicted its own graded verdict; and
"`confluence` carries the ranker and it is not close" (technical is as strong and more consistent at h=1).
**Harness defect found:** `blend_walkforward.py` and the daily sweep date `unified_recommendations` by
`computed_at` — this file's own documented one-session trap. It enters a session late (conservative, not a
leak) and grades a different trade than the live one. Its prior verdicts stand as "measured one session late".

#### 2026-10-25 — the five open EVIDENCE items measured (AF-20261021-02/-03/-04/-08/-09); four refuted their own hypothesis

Pre-registered before any variant ran (decision rule, variant list and signs fixed in advance): a variant changes the verdict only
if rank IC moves **>= +0.010 AND `ic_t_eff` rises AND the RAW top-decile excess does not fall**; a USABLE flip additionally needs
AUC >= 0.55 with the shuffled control reading no edge. **Baseline gate passed first** — the replay reproduced every recorded h=5
close-entry IC to 4 decimals (FNO +0.0077, ADT>=50cr +0.0214, ADT>=10cr +0.0258, ADT<10cr +0.0367, ADT>=1cr +0.0330) and V0's
score is bit-identical to `deep_panel_score.composite_score`. **All 6 variants x 5 tiers read `no edge`; every shuffled control
reads no edge (max |IC| 0.0026, max AUC 0.5008).**

**AF-20261021-08 — the missing min-groups floor does NOT bias the verdict. Closed, no change.** The group-count distribution the
row asked for (share of rows scored on N of 5 factor groups): FNO 91.9% on 5 / 7.4% on 4; ADT>=50cr 83.0% / 11.4%;
ADT>=10cr 80.9% / 12.7%; **ADT<10cr 72.2% / 19.0%** (thin tiers worst hit, as predicted); <=3 groups is 0.5-0.9% everywhere and
0 groups never occurs. Requiring >= 4 groups (V1) drops 7-8% of rows and moves IC by **at most -0.0008** — ADT<10cr 0.0367 -> 0.0365,
ADT>=1cr 0.0330 -> 0.0322, FNO 0.0077 -> 0.0072. Every move is NEGATIVE and ~12x below the pre-registered threshold. Adding the floor
is not wrong, it is simply not load-bearing; it would cost 7-8% of the panel for no measurable change.

**AF-20261021-09 — restoring the excluded columns makes the composite WORSE, refuting the row's own hypothesis. Closed, keep
`FAKE_ZERO_COLUMNS` as it is.** The row argued the composite "has no trend-strength factor at all (ADX/DI are the only candidates),
which weakens the no-edge verdict". Measured with `NULLIF(col, 0)` on the warm-up zeros instead of whole-column exclusion, adding a
`trend` group of di_plus/di_minus (V2) **halves the IC** — ADT>=1cr 0.0330 -> 0.0165, ADT<10cr 0.0367 -> 0.0143, FNO 0.0077 -> 0.0031.
Adding `adx` back (V3) recovers only part of it (ADT>=1cr 0.0200); adding `atr_pct` to volatility (V4) is neutral (0.0201); V4 plus the
>=4-group floor (V5) is 0.0201. AUC never exceeds 0.5129 against the 0.55 bar. So the exclusion is not discarding a trend factor the
composite needs — **trend strength is dilutive here**, and the "no edge" verdict is if anything stronger than recorded.

**AF-20261021-03 — the warm-up zero-fill is confirmed and bounded, and the reader side costs nothing.** Monthly zero-share over
2021-01..2026-10 (live): the fake zeros are **not spread through history**, they sit in two blocks — 2021-01 (`adx` 100.0%,
`di_plus` 75.7%, `atr_pct` 65.8%) decaying to <1.5% by 2021-03, and **2025-04..2025-07** (2025-04 ~16%, **2025-05 100.0% on adx,
atr_pct and di_plus across all 43,839 rows**, 2025-06 adx 100.0% / atr_pct 81.0%, 2025-07 adx 44.0% then back to ~1%). In both blocks
the companion is also NULL, so `NULLIF`/companion masking catches them. `above_sma200` is a different and still-live shape: 100.0%
zeros with `sma200` NULL on every row from 2025-05 to 2026-02, recovering only in 2026-03. **The writer-side repair is still owed**
(this row stays open for it), but V2-V5 settle the reader-side question: keeping these columns via NULLIF does not improve any tier,
so no reader is being starved of signal by the exclusion.

**AF-20261021-02 — widening `misc.router.ts`'s `signal_type = 'BUY'` filter to include `Bullish` is REFUTED. Do not widen it.**
Replayed every `unified_signals` row with levels since 2026-08-03 on `stock_ohlcv` using `plan_outcome_report`'s own rules (entry at
the next session open, first-touch wins, stop wins a bar touching both, net of the platform round-trip cost), with an ATR-geometry
random control per signal:

| source / type | horizon | n | days | target | stop | net/trade | control net |
|---|---|---|---|---|---|---|---|
| `technical` / **Bullish** (the rows widening would admit) | 15s | 54,148 | 54 | 23.4% | **60.8%** | **-1.736%** | -1.769% |
| `screener` / BUY (already admitted) | 5s | 12,398 | 55 | 22.0% | 59.8% | -1.317% | -1.271% |
| `AI` / BUY | 15s | 3,486 | 5 | 29.8% | 48.3% | -0.574% | -0.741% |
| `technical_scan` / BUY | 5s | 501 | 14 | 12.8% | 53.9% | -1.810% | -2.017% |

At ADT >= Rs 10cr the technical Bullish rows are **-1.771%/trade** (n=28,167). Every arm loses, every arm is indistinguishable from
its own ATR-geometry control, and the Bullish rows are the **worst** of the four — they would stop out 61% of the time. The levels are
real and parseable (0 of 54,148 missing a target or stop), so the filter is not hiding usable geometry; it is hiding the worst geometry.
The split stays. Four readers depend on it (`scoring-authority.md`).

**AF-20261021-04 — the queued 256-config sweep is moot: the component the row is about has been a CONSTANT since 2026-08-12.**
See the new ledger row AF-20261025-01. `intraday_ranker`'s `W_SCREENER = 0.40` — its largest weight — multiplies
`compute_screener_stock_scores`, which returns **exactly 50.0 for every symbol on every cycle**: live, 1 distinct value across
2,880 symbols, and `screener_score` is a flat 50.0 on all 2.4M `intraday_recommendations_history` rows and all
`intraday_recommendations` rows since 2026-08-12 (it varied 0.04-99.97 before that). Root cause proved by calling the real function on
live membership: the three categories the intraday membership actually carries — `intraday` (9,098 rows), `technical` (1,834),
`momentum` (1,285) — are **all absent from `CAT_BASE_WT`**, so `weights.get(cat, 0.0)` is 0.0 for every row, every contribution is 0,
and `_normalize_to_100` maps an all-equal input to 50.0 for everyone. Mapping `intraday` to an existing weighted category restores
217 distinct values spanning 0.02-99.98. This is `bugs-data-layer.md`'s degenerate-input class: a constant cannot change any ranking,
so it is invisible to every rank-based diagnostic, but it **does** shift the whole population against `_classify`'s absolute
Buy/Sell thresholds. Replaying the blend on the two stored components (1,600 cycles, 68 days, entry at the next 15m bar open, exit at
the session's last close, independent unit = DAY): live (W_S .40 / W_B .20) IC **-0.0275** (t -4.20); **W_SCREENER = 0 — the row's
queued variant — is WORSE at -0.0320** (t -4.80); the published `intraday_score` (which also carries the reversal component and the
regime/news tilts) is **+0.0179** (t +2.06), top-decile +0.047%/session gross but **-0.253% net** of a generous 15bps/side. So the
reversal component carries what little positive sign exists, the screener+breakout pair is negative, and nothing is profitable after
costs — the emission gate remains the thing protecting the output. **The real measurement cannot be run retrospectively:**
`trendlyne_screener_stocks`, `moneycontrol_screener_stocks` and `etnow_screener_stocks` have **no date column at all** (current-state
snapshots), so there is no membership history to replay a repaired screener score against. It needs forward collection after the
category mapping is fixed.

#### 2026-10-23 - MoneyControl chart-pattern trade plans graded for the first time (`mc_chart_patterns`, AF-20261023-01) - too thin to claim anything

`mc_chart_patterns` is a never-read table that carries a ready-made trade plan per call: `entry_price`, `target_price`,
`stoploss_price`, a `time_frame` (30 mins, 1/2/4 hours, 1 day, 1 week), a status and an `end_date`. Graded against
`stock_ohlcv` daily bars, point-in-time: a call counts only if it was FIRST SEEN with status `New`, the walk starts the session
AFTER first sight, one bar touching both levels is a stop, cost 0.30% round trip. Daily bars cannot order events inside a day,
so the intraday frames are the least reliable rows.

| fill rule | distinct calls | triggered | target / stop / still open | target rate of resolved | mean net R |
|---|---|---|---|---|---|
| touch only (conservative) | 241 | 41 | 11 / 22 / 8 | 33.3% | **+0.007** |
| touch or gap-through at the open | 241 | 56 | 27 / 20 / 9 | 57.4% | -1.783 |

Per time frame (touch only): 30 mins 1 target / 1 stop, 1 hour 2 / 6, 2 hours 2 / 2, 4 hours 3 / 8, 1 day 2 / 3, 1 week 1 / 2 with
4 still open; per-frame n is 3 to 11. **Reading: indistinguishable from zero, and far too small to say anything about accuracy.** The
second rule's -1.78 is driven by gap-through fills with a tiny stop distance (the 2-hour frame alone averages -8.2 R), which shows how sensitive
this is to an assumption the feed does not settle: it does not say whether an entry is a breakout trigger or a dip limit.
The table accumulates roughly 45 distinct calls a month (241 since 2026-05-25), so a result worth quoting is months away (calendar-blocked). Graded by
`scratchpad/grade_patterns.py` (read-only); to repeat, rebuild it from the rules above.

#### 2026-10-21 — Deep-panel tiered grading, 2021-01..2026-09 (phase 2026-10-19; `deep_panel*.py`) — do not re-run to "find" an edge

Panel: `feature_store`, 2,431 symbols, **34 of the 47 pinned columns scored**. The chain: 53 derived columns -> 6 warm-up-zero-filled
columns excluded upstream (`bugs-data-layer.md`) -> 47 pinned -> 13 excluded at grading (7 price-level columns at rank corr
+0.97..+1.00 with price, 6 market-wide columns with within-date std 0) -> 34 scored. Labels: stored-close entry (`close[t+1] -> close[t+1+N]`) at every horizon plus an open-entry arm at h=5.
ADT per the frozen protocol (`rolling(20, min_periods=15).mean()` of close*volume, Rs 1cr floor). Equal-weight composite,
same-day-leak guard on the label (limit 0.15), within-date shuffled control.

| h=5 tier | rank IC (close entry) | open-entry IC | verdict |
|---|---|---|---|
| **F&O-eligible** (dated series, bounded 2021-01-01..2024-07-05, 867 covered dates, eff 173) | +0.0077 | +0.0060 | no edge |
| ADT >= Rs 50cr | +0.0213 | +0.0181 | no edge |
| ADT >= Rs 10cr | +0.0257 | +0.0211 | no edge |
| ADT >= Rs 1cr | +0.0330 | +0.0252 | no edge |
| ADT < Rs 10cr | +0.0368 | +0.0260 | no edge |

- **No tier reaches AUC 0.55, so none is USABLE. The shuffled control reads no edge on all 25 rows.**
- **The F&O-eligible tier is new** (no earlier reading on this platform stratified by F&O eligibility), well powered (eff 173 against
  the floor of 20), and **the only tier whose IC is not distinguishable from zero.** F&O membership is resolved to the price panel
  by ISIN where the literal symbol has no bars (94.2% match: TATAMOTORS->TMPV, LTIM->LTM, GMRINFRA->GMRAIRPORT; 12 unresolved
  names reported, ~4.6% of eligible name-dates).
- **IC rises monotonically as liquidity falls** (+0.0077 -> +0.0213 -> +0.0257 -> +0.0368), independently reproducing "the edge
  sits in untradable names" (2026-10-15 tradability-floor measurement).
- **"No edge" here is real-but-economically-negligible, not indistinguishable from zero.** 20 of 25 cells have a positive IC that IS
  distinguishable from zero across 4 tiers; the largest is +0.0703 at AUC 0.533. The usable gate needs roughly IC 0.1.
- **The reusable lesson - clipping can manufacture significance.** The ADT<10cr 15-21d cells cleared a t 3.33 bar on WINSORISED
  returns (t 4.39 / 4.56) and read **t 1.62 / 1.64 raw**; ADT>=1cr likewise 3.93 / 3.90 clipped against 1.74 / 1.75 raw. The raw
  excess is LARGER (+3.5% at ADT<10cr 21d) and far too noisy to claim. Raw median-beater 0 of 25; the single winsorised flag
  (ADT>=10cr h=1) is itself a clipping artefact at raw +0.012. **Rule: report the raw t beside the winsorised one whenever a
  cost/excess claim rests on winsorised returns.**
- **`atr_pct` warm-up audit (the strongest single-column result on record, 2026-09-26 low-volatility):** zero-share 5.84% on 2024+
  (5.64% in 2021) and **99.5%** of those zeros still coincide with `sma20 IS NULL`, so the assumption that 2024+ warm-up touches only
  new listings is wrong. The 2026-09-26 reading is nonetheless NOT contaminated: dropping the zero rows, or the sma20-NULL rows,
  moves IC by <= 0.001 at every horizon. The liquid-tier replication reads -0.046 / -0.062 against the recorded -0.056 / -0.077
  (same sign, ~20% weaker, middle horizon 15d vs 10d).
- **Not like-for-like with AF-20261008-29** (2,431 symbols against 3,491 bhavcopy-unioned; a flat-haircut "net", not a turnover-aware
  backtest), so this neither overturns nor rescues it. Also: every reading in the latest `factor_edge_history` run on
  `unified_recommendations` (97 rows, 2026-10-17) sits below the eff-20 reliability floor, at eff 0.2-8.2 (see `CONTEXT.md`), so that panel cannot speak in either direction.

**Why the deep panel is gradeable at all (column-depth feasibility, measured 2026-10-19).** 104 distinct numeric `feature_store` columns:
**59 deep** (>=60% populated over 2021, including all six labels), **25 recent-only**, **21 thin on the recent window** (`iv_rank` 8.4%,
`max_pain` 5.5%, `iv_skew` 5.5%, `block_deal_value_cr` 1.0%, `days_to_next_earnings` 1.5%). The buckets overlap by exactly one,
`target_ret_15d`, which is deep in 2021 (100.0%) and reads thin now (50.5%) only because its 15-session forward window has not closed yet
(not a data gap), so the three figures sum to 105 while the distinct total is 104. Coverage by year runs from 248 dates /
1,698 symbols in 2021 to 199 dates / 2,431 symbols in 2026; 2.73M rows. That supports ~287 independent windows at h=5 and ~68 at
h=21, against 0.2-8.2 on the ranker's own panel. Excluding the 6 labels and then the 6 zero-filled columns leaves the 47 pinned.

**B3 honest-outcome table (2026-10-19, `unified_signal_outcomes`, 180 days, after the 2026-10-08 short-side re-grade; gross of costs):**
h1 **40.66% win / -0.257% avg**, h5 **43.60% / -0.045%**, h15 **39.71% / +0.180%**.

#### 2026-10-04 — Trendlyne technical-analysis snapshot (`trendlyne_adv_tech_daily`, AF-20261003-02)

Graded for the first time through `factor_edge.py --entry open` (read-only, not persisted): 49 daily
dates 2026-06-30..10-01, 2,261 symbols, 100% fresh. **`momentum_score`: 1d +0.007/0.505 (45 dates, no
edge), 5d +0.047/0.523 (eff 8.2, LOW-DATA, top-50 +1.30% vs universe, not a median-beater), 21d
+0.106/0.556 (eff 1.2, anecdote).** `ma_bull/ma_bear/osc_*/rsi/adx/mfi/roc_21` all no edge or LOW-DATA at
|IC|<0.07. **Rank persistence** (mean Spearman between sessions t and t+k): `momentum_score` 0.87@5,
0.69@21, 0.65@30; `ma_net` 0.64/0.38/0.32; `rsi` 0.71/0.28/0.17 — so a 30-day-old composite still carries
trend information but its oscillator/RSI parts are mostly gone. **Parity with the TS-written
`technical_composite_scores`** on 1,362 same-day symbols: `momentum_score` vs the Python one 0.90,
`trend_score` vs `ma_bull-ma_bear` 0.97, `composite_score` vs RSI 0.84 / ma_net 0.83 — related, not
interchangeable. The composite itself has one gradeable cohort (2026-07-16, 105 liquid names): 5d
+0.057, 21d +0.197 — an anecdote. **Verdict: no evidence for zeroing stale composites or substituting
the Python features, and no evidence against; the score path is unchanged, and staleness is now
visible via the `technical-composite-age` DQ check (warn at >=15% of rows 30+ days old, live 27.4%).**
Re-grade the Python history at ~20 effective 5d dates (~mid-December).

#### 2026-09-26 refresh — backtests RE-RUN, not just panels re-counted

- **The ranker, re-graded live today** (`--entry open --persist`, panel 35 dates 2026-08-10..09-28,
  2,310 symbols; the 09-28 max is CORRECT — today is Saturday and `as_of.logical_session_date()`
  deliberately labels a weekend run with the session it is FOR, so those 1,920 rows are Monday's
  snapshot, not a future-dated bug):

      unified_score     5d +0.051/0.525   10d +0.069/0.536   21d +0.065/0.530
      confluence_score  5d +0.065/0.534   10d +0.093/0.551   21d +0.147/0.578
      technical_score   5d +0.028/0.511   10d +0.024/0.512   21d +0.010/0.503
      ml_score          5d +0.017/0.505   10d +0.022/0.505   21d +0.015/0.503
      dl_score          5d +0.010/0.506   10d +0.003/0.499   21d -0.002/0.498

  Every row LOW-DATA — **eff_dates 5.4 / 2.3 / 0.6**. The 21d column is 12 raw dates = 0.6
  independent windows and is not evidence of anything; do not quote confluence's +0.147 as a
  result. `dl_score` at ~0 is expected (weight PAUSED 2026-09-13). Verdict unchanged: the ranker
  reads positive, has no cost-aware evidence, and cannot yet distinguish a change from noise.

- **⚠ THE HEADLINE MEAN-REVERSION FRAMING IN THIS FILE IS PARTLY A MICROCAP EFFECT.** The
  `feature_store` readings the "Harness state" section quotes were taken on the FULL universe with
  no liquidity floor. Re-graded 2026-09-26 with the panel spec actually applied (open entry,
  >=Rs 1cr trailing-20d ADT computed with no look-ahead, forward returns winsorised 1/99 with
  `interpolation='lower'/'higher'`, 2024-01-01+, 1.00M rows, 654-675 dates, 2,189 symbols —
  eff 130 at h=5, 30 at h=21, i.e. FAR better powered than anything in the ranker sections).
  **Checked 2026-09-28 (AF-20260928-09): the numbers below do NOT depend on the winsorisation
  direction.** "`'lower'/'higher'`", read as low-cutoff/high-cutoff, is the REVERSED form that
  clips nothing (the correct form is `quantile(pct,'higher')` / `quantile(1-pct,'lower')`), and
  the script that produced these readings was never committed, so its direction can't be
  confirmed. It doesn't matter here: every reading below is a rank IC or rank AUC, and clipping
  the forward return is monotone, so it can only change ranks through ties at the cutoff.
  Measured on a 660-date x 1,500-name t(3) panel with a lone +1,279x bar and IC ~0.04: correct,
  inverted and un-winsorised all give IC 0.03999 / AUC 0.51952; the largest per-date IC gap is
  0.00005. No re-grade is owed. A MEAN-based statistic (e.g. `top50_exc`) WOULD be affected, so
  never reuse the reversed form there. The readings:

      column            h=5      h=10     h=21      | full-universe reading this file quotes @5d
      ret_5d          -0.040   -0.026   -0.012      | -0.051
      bb_pct          -0.028   -0.016   -0.005      | -0.042
      rsi_14          -0.022   -0.011   -0.002      | -0.038
      adx             +0.003   +0.005   -0.000      | -0.004

  **Every reversal column is ~30-45% WEAKER on names you can actually trade, and at h=21 they are
  gone entirely.** The mean-reversion result is real but concentrated in illiquid names and in the
  shortest horizon. This is the panel spec's own "without a liquidity floor you are measuring
  microcaps you cannot trade" rule biting this file's own headline claim.

- **The strongest, most horizon-persistent `feature_store` columns are VOLATILITY, not reversal** —
  a finding this file did not have. Same panel: `atr_pct` **-0.056 / -0.064 / -0.077** (AUC 0.475 /
  0.471 / 0.465) and `bb_width` -0.030 / -0.035 / -0.047, both STRENGTHENING with horizon, i.e.
  low-volatility names win and do so more at 21d. `vwap_dist_pct` is the mirror image: **+0.022 /
  +0.032 / +0.043**, positive and strengthening.

- **A 5-column composite, signs fitted on a TRAIN window only and evaluated out-of-sample, holds
  up on IC and then dies on costs. Both halves matter.** Train 2024-01-01..2025-06-30 (372 dates)
  selected `atr_pct`/`bb_width`/`di_plus` (negative) + `vwap_dist_pct`/`volume_ratio_20d`
  (positive) at |IC_h21| >= 0.02; held-out 2025-07-01..2026-09-25 (287-303 dates):

      composite_all       TEST  5d +0.049/0.526   10d +0.058/0.531   21d +0.076/0.538  (t=+10.71, 21% of dates negative)
      atr_pct_inv         TEST  5d +0.048/0.523   10d +0.050/0.525   21d +0.059/0.530  (t=+6.96)

  **The h=5 arm is WELL-POWERED (eff 60.6) and its +0.049 IC is comparable to the entire ranker's
  +0.051 — measured on ~11x more independent observations.** Leak-checked per
  `ml-model-bugs.md`'s standing rule: corr(selection variable, SAME-day return) = +0.131
  (composite), +0.070 (atr_pct_inv), both under the 0.2 bar. (`ret_5d` reads +0.446 and is
  contemporaneous by construction — it is NOT in the composite; a trailing 5d return legitimately
  contains day d's move, and entry is d+1 open, so the traded window does not overlap.)
  Train IC ~= test IC (+0.073 vs +0.076) is the documented leak tell and was checked rather than
  waved through; here it is explained — the "fit" is 5 signs and no parameters, and volatility is
  a persistent characteristic, so cross-period stability is expected.

  **Then the cost-aware arbiter kills all of it** (`factor_backtest.py`, 21d rebalance, top-50,
  25bps/side, disjoint periods so `periods` is already an independent count):

      mean_reversion_14  67 periods  net excess -0.9374%/period  t=-3.26  turnover 89.6%  0/6 years positive
      fs_atr_pct_inv     67 periods  net excess -0.7932%/period  t=-1.78  turnover 41.6%  2/6 years positive
      fs_bb_width_inv    65 periods  net excess -0.5361%/period  t=-1.55  turnover 83.5%  1/6 years positive

- **WHY positive IC and negative net return are both true here, and it is not a contradiction —
  this is a reusable trap.** `factor_edge.py` centres its excess return on the per-date **MEDIAN**
  (`xs_N = fwd - median`); `factor_backtest.py` benchmarks against the equal-weight universe
  **MEAN** (`universe_per_period_pct` = 1.4532%/period over 2021-2026). Indian equity cross-
  sectional returns are strongly right-skewed, so mean >> median, and low-volatility names
  systematically MISS the right tail. A low-vol factor therefore beats the median name (positive
  rank IC, honestly) while losing to the equal-weight universe (negative net excess, also
  honestly). **Before treating any rank IC as evidence of money, ask which centre it was measured
  against.** A factor can be a genuine median-beater and still be the wrong book to hold.

- **`factor_edge.py` now reports the mean benchmark alongside the median one, so this trap is
  visible without running a backtest (added 2026-09-26).** Two new output columns, `top50_exc` and
  `t_eff`: the per-date mean forward return of the top-50 by score MINUS the equal-weight universe
  mean, averaged over dates, with `t` divided by `sqrt(eff_dates)` (the same overlap correction as
  the reliability bar). **A positive `rank_IC` beside a negative `top50_exc` now prints
  `<-- median-beater: +IC but top-50 LOSES to universe mean` on the row.** It is a cheap early
  warning, NOT a replacement for `factor_backtest.py` — no costs, no turnover, no survivorship
  handling, and it holds to d+N instead of rebalancing. Verified to DISCRIMINATE rather than always
  fire (`ml-model-bugs.md`'s always-fires rule): silent on the ranker (`unified_score` top50_exc
  **+0.727%**, t_eff 1.90; `confluence_score` +0.813%) and on `dl_score` (+0.303%, t_eff 0.57 —
  correctly weak), firing on 5 of the 6 low-vol arms above. Existing columns were checked
  bit-identical after the change (`unified_score` 5d 0.051/0.525/n=55112/27 dates/eff 5.4/2291 syms
  before and after), so historical readings stay comparable. Immunized by
  `src/server/tests/test_factor_edge_mean_benchmark.py` (6 tests, negative-controlled by swapping
  the mean for the median, which breaks exactly the median-beater case).
- **New harness capability, added 2026-09-26:** `factor_backtest.py` now exposes `fs_<col>_inv`
  for every `FEATURE_STORE_FACTORS` column. Long-only top-k can only test the HIGH side of a
  column, so every column whose edge is on the low side — 14 of 23 — had been untestable by this
  repo's own arbiter except as the one hand-built 14-column blend. Bottom-50-of-x and top-50-of-(-x)
  are the same book, but its turnover and universe overlap are NOT the mirror of the high side,
  and turnover is what killed both `win_probability` and `mean_reversion_14`.

#### 2026-09-20 refresh — what moved since 2026-09-10 (verified live; gradings from the 2026-09-19 close-entry sweep)

- **`factor_edge_history`: 3,022 rows across 12 tables, latest run 2026-09-19T12:17 IST**
  (WAS -> 1,571 rows / 11 tables / 2026-09-10T18:59). **The 2026-09-19 sweep persisted
  CLOSE-entry rows only** — no new open-entry rows for `unified_recommendations` /
  `confluence_signals` since 2026-09-10 (runs 19:11 / 18:59). Close-entry ICs are upper bounds
  per the entry-convention note in "Harness state".
- **`unified_score` (close-entry, 09-19 run): 5d +0.048/0.522 (n=49,339, 24 dates) · 10d
  +0.068/0.537 (39,461, 19) · 21d +0.049/0.522 (17,263, 8). All LOW-DATA.** Consistent with the
  2026-09-10 open-entry read below (+0.050/+0.064/+0.066 at 18/13/2 dates). The ranker still
  reads, is still LOW-DATA, and had no cost-aware backtest until 2026-09-27 (see below).
- **Engine grades, close-entry 09-19 (replaces the 09-10 table further down; same conclusion —
  `confluence` carries the ranker):**

      confluence_score   5d +0.068/0.535   10d +0.107/0.558   21d +0.156/0.580   (24/19/8 dates)
      technical_score    5d +0.027/0.513   10d +0.024/0.511   21d +0.013/0.504
      ml_score           5d +0.012/0.505   10d +0.024/0.508   21d -0.000/0.497
      dl_score           5d +0.007/0.504   10d +0.002/0.501   21d -0.011/0.494
      unified_score      5d +0.048/0.522   10d +0.068/0.537   21d +0.049/0.522

  Every row LOW-DATA (24/19/8 dates). Confluence remains both the strongest-reading engine and
  the highest-weighted — no reweighting conclusion. The 21d column is still 8 dates: anecdote only.
- **Populations that moved:** `confluence_signals` post-reclassification panel is now **23 dates**
  (2026-08-29..09-20, counted live) — **it has cleared the 20-date floor at 5d**; the next
  open-entry re-grade will be well-powered. `screener_momentum_score` post-reclass: **19 dates**
  (WAS -> 14; 14 -> 19 live 2026-09-27, counted 2026-08-31..09-25) — ONE session short of the
  floor, so it clears with the next session, **2026-09-28** (the old ~09-29/10-06 estimate is now
  pessimistic). `stock_futures_oi_history`:
  **21 dates** (WAS -> 14), 2026-08-21..09-18. `ext_t80_tech_score` since 2026-08-01: **34 dates**
  (WAS -> 17 total at its grading) — **the 20-date floor is now cleared**; an open-entry re-grade
  is warranted (the lead reading was 21d +0.185/0.574 on 17 dates). **Re-grade done 2026-09-11
  (open-entry): 21d +0.1764/0.5772 on 21 dates → USABLE; 10d +0.0977/0.5513 on 32 dates →
  USABLE; 5d +0.0620/0.5343 on 37 dates → no edge.** Still LOW-DATA at 21d (21 dates) — the
  platform's strongest vendor-column lead, not a result.
- **`movement_probability` is now GRADED — no edge.** **Producer retired from the nightly chain 2026-11-19 (AF-20261119-18): no edge and no consumer; the column stops advancing after that date.** Open-entry 2026-09-11 run on 33/28 dates
  (WAS -> "15 dates, neither gradeable yet"): 5d rank_IC **-0.0116** ("no edge"), 10d **-0.0109**
  ("no edge"), 21d -0.0149 (LOW-DATA, 17 dates). Closed; do not re-run as "highest-value".
- **`stock_futures_oi_history` graded 2026-09-19 (close-entry, LOW-DATA 13-17 dates), RE-GRADED
  2026-09-26:** `basis` 1d now reads **rank_IC +0.1355, AUC —, 22 dates, eff 22.0 → verdict
  `USABLE`** **[SUPERSEDED 2026-10-04: +0.064/0.532 on 25 dates = `no edge`; see the end of this file]** (`factor_edge_history`, run 2026-09-26T12:45; the panel is 26 dates, 2026-08-21..09-25).
  **WAS -> +0.139 / AUC 0.565 on 17 dates, labelled "a lead, not a result".** `basis` 5d +0.0596 (18
  dates, eff 3.6, LOW-DATA); `oi_change` 5d +0.078/0.532 (13); `oi_pcr` ~0; `rollover_pct` negative
  at both horizons. The 1d column is the platform's only non-capacity-constrained reading above
  0.10 with 20+ independent dates — quote it as `USABLE`, not as a lead. Every other column in this
  table remains LOW-DATA.
- **`win_probability` re-graded 2026-09-19: 1d +0.025 (73 dates, "no edge") · 5d +0.053 (69,
  LOW-DATA) · 21d +0.070 (53, LOW-DATA).** (WAS -> 0.053/0.056/0.071 on 64/59/48 dates,
  2026-09-13.) Same shape: real 5d/21d IC, verdict unchanged — still fails at 83.4% turnover.
- **The analyst-revision trio moved tables: `eps_revision_3m_pct` / `target_revision_3m_pct` /
  `analyst_count_chg` now live in `technical_signals`, NOT `feature_store`** (checked live
  2026-09-20; `feature_store` holds only `analyst_buy_pct` / `analyst_target_mean` /
  `analyst_target_upside_pct` / `analyst_n`). Current panel: 6,863 / 9,178 / 9,331 rows across
  **9 dates** (2026-09-07..09-18). Still ungraded and still must not be graded until ~20 dates
  (~mid-October).
- **Models:** active Stacking Ensemble retrained **2026-09-19** (version `20260919_115848`,
  cv_roc_auc **0.5313**; WAS -> 0.5277 / 2026-09-10). Active `confluence_ml`
  breakout_probability is 2026-09-18 (cv **0.6906**). **BiLSTM v6 trained 2026-09-20 (cv 0.5208)
  is registered but NOT active** — the honest post-fix chain is v5 active (cv 0.5177,
  2026-09-12) with v6 as challenger pending promotion criteria. DL trainer ran 2026-09-19 14:12
  IST. `model_registry` total: **343 registrations**.
- **`exit_policy` (GradientBoosting Regressor Pair; the label "`cs_ranker`/" that used to precede it was WRONG — see the CORRECTION on the `cs_ranker` bullet in "Open / pending"): three MORE challengers rejected
  since 09-10** — 2.0750 (09-11), 1.9907 (09-14), 2.0725 (09-19), all `is_active=0`; the champion
  remains 20260901_123532 (1.8021). All values > 1 — still not AUCs, still consistent rejections.
- **DQ as of 2026-09-20 18:46 IST:** `ur-engine-dispersion-collapse` **pass** (unchanged detail:
  ml 0%, dl 0%, technical 0% vs baseline). **`fundamentals-history-vendor-field-decay` FAIL
  again** — `return_on_equity 6.1%` on the latest 2,474-row snapshot; `data-quality-daily`
  failed 2026-09-20 03:00 IST citing it; `company-profiles-sync` failed 2026-09-19 21:00 (0/2
  profiles synced). All 14 other recent checks pass.
  **FIXED 2026-09-20 ~21:00 IST (root causes, not silences):** `fundamentals_snapshot.py` now
  COALESCEs `return_on_equity` per symbol from `investsights_fundamentals_history` (latest row
  with `fetched_date <= as_of`, point-in-time; Yahoo stays PRIMARY) — the snapshot-side twin of
  the AF-20260917-07 feature fallback (Pearson 0.9608, same fraction scale). The 2026-09-20
  snapshot was re-run: ROE coverage **6.1% -> 77.8%** (151 -> 1,924 / 2,474); live DQ sweep now
  reads the check **PASS** (`2474 rows; return_on_equity 77.8%, debt_to_equity 86.6%,
  operating_margins 97.3%, piotroski_f_score 97.3%`), so `data-quality-daily`'s
  throw-on-critical goes green at its next 03:00 IST run. The 09-18 snapshot was deliberately
  NOT rewritten (a point-in-time table keeps its honest 6.1% record; the check reads
  MAX(as_of_date)). The one remaining sweep FAIL is `bulk-endpoint-fetcher-coverage`
  (critical=false — does not fail the job; `so_option_chain` 16.9% coverage is the driver).
  `company-profiles-sync`'s 0/2 failures were the NULL-latest-description bug already fixed in
  source by AF-20260920-01: the 2 due stocks are AXISBANK + CHALET and both now resolve a
  non-null description, so the verdict returns success. **DEPLOYED 2026-09-20 21:36 IST:**
  `pm2 restart bharat-server` after a zero-active-BullMQ-jobs check (AF-20260910-04 protocol);
  HTTP 200 + `pm2 save` + `check_deploy_drift` OK (started after HEAD `da0b3581`). Today's
  scheduled 21:00 IST run (id 34189) and the post-restart make-up (id 34209, 7/0) both synced
  green. The production 15-min sweep (21:53 IST) stamped the check-id heartbeat rows itself
  (run_count 1 -> 2) — the heartbeat writer is live in production, not just probe-verified.
  **Found + fixed during deploy verification: Google RETIRED `gemini-2.0-flash`** — every AI
  analysis was 404ing while the job stayed green (defaults stored; AXISBANK/CHALET
  growth_score 0.0 was this, not the sync bug). `geminiService.ts` now defaults to
  `gemini-3.6-flash` (GEMINI_MODEL override) with maxOutputTokens 300 -> 2048 (the 3.x
  generation burns ~316 thinking tokens — 300 returned EMPTY text); live-verified a real
  analysis through the service path. Same default fixed in `agents/narrative_client.py` +
  `chatbot/llm.py` (chatbot restarted); already-stored default analyses refresh on each
  symbol's normal 7-day re-analysis cycle.
- **RESOLVED 2026-09-20 ~21:00 IST — `job_heartbeat` integration gap:** the 12 most-recent
  `job_heartbeat`
  rows all read `last_status=NULL, last_run_at=NULL, run_count=0, fail_count=0`
  (`screener-catalog-freshness`, `feature-engineering`, `dq-new-failures`,
  `technical-signals-range-bounds`, etc.) — checks are registered but their producers never
  write heartbeats. The standing advice "check `job_heartbeat` before trusting freshness" is
  now only half-usable: **a NULL row means unmonitored, not healthy.** Treat freshness claims
  as table-verified (query the data's own max date), not heartbeat-verified.
  **Fix:** `runDataQualityChecks` now stamps one `job_heartbeat` upsert per check
  (`persistCheckHeartbeat`, mirroring jobHeartbeat.ts's UPSERT convention; warn→success,
  fail/error→failed with detail as last_error; deliberately NO `job_run_history` append —
  that would be ~16k rows/day). Live verification sweep: **175/175 check-id rows populated,
  0 NULL**. `getStaleJobs()`'s dataQualityIds exclusion stays (a check's health signal is its
  verdict in `data_quality_results`, not heartbeat age).
- **Freshness counts:** `engine_composite_scores` 121,892 rows / **84 dates** (WAS -> 109,174 /
  79), 2026-05-23..09-18. `technical_signals` spans **93 dates** (2024-06-01..09-18).
  `unified_recommendations`: 61,160 rows, **30 distinct dates** (2026-08-10..09-21 — the 09-21
  max is a tz-boundary artifact of the latest `computed_at`). `deep_learning_predictions`: 55
  dates (2026-06-17..09-18).


**The 2026-09-10 re-verification pass corrected six claims that had gone stale.** Each is marked
inline with `WAS ->` so the drift stays visible instead of being silently overwritten. The
2026-09-20/21 partial pass re-read the same live series: **no verdict reversals — only panel
growth** (engine block dates 18→24 / 13→19 / 2→8; OI history 14→21; screener_momentum
post-reclass 8→14) plus one NEW finding: most `job_heartbeat` rows are registered with
`last_status=NULL, run_count=0` — the heartbeat table is not integrated with all producers.

#### The ranker

- **`unified_score` is NOT reading no-edge.** Do not quote the old "5d rank IC = 0.0001" figure —
  it was measured under the PRE-2026-08-30 weights. Measured 2026-09-10 (`factor_edge.py --table
  unified_recommendations --scores unified_score --date-col computed_at --entry open`):

      unified_score  ALL   5d   rank_IC +0.050  hit_AUC 0.522  n=37734  18 dates  LOW-DATA
      unified_score  ALL  10d   rank_IC +0.064  hit_AUC 0.529  n=27620  13 dates  LOW-DATA
      unified_score  ALL  21d   rank_IC +0.066  hit_AUC 0.531  n=4387    2 dates  LOW-DATA

  WAS -> 2026-09-19 automated sweep: close-entry 5d +0.0543/0.5254 (19 dates),
  10d +0.0675/0.5369 (19), 21d +0.0491/0.5216 (8); open-entry 5d +0.048/0.522 on 24 dates
  (engine block below). Panel grew 18→24 dates; IC stable; verdict unchanged.
  (Re-run at 19:15 IST the same day; an earlier 11:02 run read 17/12/1 dates and
  +0.050/+0.058/+0.073 — the difference is one additional session landing between the two
  runs, not a methodology change. The 5d IC was identical to three decimals across both.)
  Close-entry the same day read +0.0525 @5d, consistent with this file's "h=5 barely moves"
  finding, so the 5d number is not a close-entry artifact. Broadly in line with the 6-engine
  reconstruction (+0.081 @5d) that `unified_ranker.py:127` cites for zeroing `screener` — i.e.
  **the shrinks appear to have worked**, which that comment said could not be verified
  retroactively. **Three things this is NOT yet, none of them skippable before calling the ranker
  "working":** (1) 17 dates is under `MIN_DATES_RELIABLE=20`, so the verdict is LOW-DATA, not
  USABLE; (2) **the panel is MIXED-WEIGHT** — `unified_recommendations` spans 2026-08-10..09-10
  (24 dates, re-counted live 2026-09-10) but the cs/smart_money zeroing landed 2026-08-31, so only
  **8** of those dates were generated under today's weights; a clean post-change panel needs ~12
  more sessions (**19 of them now exist — live count 2026-09-27, so the clean post-change panel
  completes 2026-09-28** — ELAPSED: by 2026-10-26 there are 41 gradeable post-change dates, see the 2026-10-26 subsection); (3) ~~no cost-aware `factor_backtest.py` pass has ever been run on
  `unified_score`.~~ **FIRST PASS TAKEN 2026-09-27 — see "The ranker, cost-aware" below.**
  An IC of 0.05 is not money — `win_probability` had a real IC too and
  still failed at 83.4% turnover.
- **`REGIME_WEIGHTS` re-read live 2026-09-10:** `screener`, `cs` and `smart_money` are **0.0 in all
  five regimes** (BULL / BEAR / HIGH_VOL / CRASH / SIDEWAYS). Nobody has silently reverted the
  shrinks.

#### The ranker, cost-aware (2026-09-27)

**The first cost-aware readings ever taken of `unified_score`**, both through `factor_backtest.py`'s
new `external_score` path (AF-20260927-13 — a table-scored factor was previously unreachable
because `run_backtest()` only accepts factors computed from the `stock_ohlcv` panel):

| cadence | panel | periods | gross / cost / net per period | universe | net excess | t | one-way turnover | cost drag |
|---|---|---|---|---|---|---|---|---|
| 5-session | 2026-08-10..09-25 | **3** (0.06y) | +1.6201 / −0.3367 / +1.2835 | −0.0316 | **+1.315** | (4.49) | 0.673 | **16.97%/yr** |
| 1-session | 2026-08-01..09-25 | **24** (0.1y) | +0.3283 / −0.1996 / +0.1287 | +0.0536 → +14.44%/yr (`benchmark_sane` true) | **+0.0752** | (0.73) | 0.399 | **50.3%/yr** |

- **Neither run reaches the verdict floor**, and that is the headline. `MIN_PERIODS_FOR_VERDICT = 20`
  AND `MIN_YEARS_FOR_VERDICT = 1.0` (AF-20260927-14) both apply, so the harness prints
  `INSUFFICIENT POWER` and refuses a verdict. The 5-session t=4.49 is **three overlapping periods —
  do not quote it**; the 1-session t=0.73 over 24 periods is the more honest read and says nothing
  distinguishable from zero net of costs. The verdict floor for this factor is a **full year of
  ranked sessions**: `unified_recommendations` starts 2026-08-10, so a 5-session-cadence verdict
  cannot exist before ~**2027-08**. Until then only the turnover/cost-drag figures below are
  reportable.
- **What IS readable now: turnover is the binding constraint.** 0.673 one-way per 5 sessions →
  **16.97%/yr**; 0.399 per session → **50.3%/yr**, at 25bps/side. Before any IC converts to money the
  ranker must clear a 17–50%/yr cost hurdle, and this is a mechanical property of the holdings, not a
  return estimate — hence it survives the power gate.
- **Date the score by `generated_at`, never `computed_at`** (the trap this pass found):
  `computed_at` is the session the ranking is **for** (the entry session — verified, the batch
  stamped 2026-09-28 was written 2026-09-25 17:00:01Z), `generated_at` is when the run produced it.
  Merging on `computed_at` lags every period by one session and re-scores a post-close re-run
  against its own day.


#### Models
- **`dl` weight PAUSED to 0.0 in all five regimes, 2026-09-13 (user decision, AF-20260913-05).**
  Not a verdict that DL cannot work -- a pause while the inputs are rebuilt and the model retrained
  (AF-20260913-02). Evidence at the time: `dl_score` no edge on `unified_recommendations`
  (+0.007 rank IC @5d, 2026-09-10, LOW-DATA); live inference had been reading raw prices
  (AF-20260913-01, fixed); with inputs corrected the active v5 pins **40%** of served `prob_up_5d`
  below 0.01 / above 0.99 (23% on its own training window), and the calibrated v3 (2.8%) has no
  honest AUC. Freed weight split over ml/confluence/technical, breakout pinned. **Measured effect on
  the 2026-09-11 panel (1,971 names, SIDEWAYS): rank-corr old-vs-new blend 0.895, top-50 overlap
  19/50** -- from a simplified `_blend` re-run that reproduces the stored `unified_score` only at
  corr 0.76 (vetoes/dispersion drops not replayed), so treat those two numbers as indicative.
  **Population boundary: `unified_score` rows from 2026-09-14 onward carry no dl contribution --
  do not pool them with earlier rows when grading the ranker.** Restore only from a promoted
  model's realized `factor_edge_history` reading, not the old 0.16-0.21 weights.


- **The active ensemble is CV 0.5277, trained 2026-09-10** (`model_registry` id=322, version
  `20260910_102154`, n=281,476, test_roc_auc 0.5422).
  **WAS -> "still 0.5305, trained 2026-08-29 — no retrain has landed since." That was wrong by two
  retrains:** 2026-09-06 (cv 0.5303) and 2026-09-10 (cv 0.5277, now active). Across the
  post-label-switch champions the trend is mildly *down* (0.5348 -> 0.5324 -> 0.5305 -> 0.5303 ->
  0.5277) while training samples grow (206k -> 281k). That is what an honest label's CV doing
  regressing toward its true value looks like, and is **not** evidence of degradation — but per
  this file's own governing rule, none of these numbers is evidence of anything either way; only
  the realized `factor_edge_history` reading is. Note `is_active` is a **bigint (0/1), not a
  boolean** — `WHERE is_active = true` throws `operator does not exist: bigint = boolean`.
- **Every DL BiLSTM `roc_auc` recorded before 2026-09-10 is INFLATED and must not be quoted**
  (AF-20260910-08). `walk_forward_validate` sliced a symbol-major concatenated panel by ROW
  POSITION, so folds 1-27 carried 99.9-100% train/test DATE overlap. Fixed 2026-09-10 with
  date-grouped `purged_cv` folds. **The purged-CV numbers now exist, and they are chance-level**
  (re-verified live 2026-09-30, `model_registry` `model_type='deep_learning'`, 15d horizon):
  `cv_roc_auc` 0.5057 (09-12 10:32), **0.5177 (09-12 20:59, the `is_active=1` row)**, 0.5119
  (09-13), 0.5208 (09-20); the held-out series in `dl_model_performance` (lstm_v4/v6) matches.
  **WAS ->** nothing had registered since 09-20 (live 2026-10-26: weekly retrains resumed, registered 10-04/11/18/25 at cv 0.5182/0.5145/0.5262/0.5223, none promoted; the 2026-09-12 v5 row at 0.5177 is still `is_active=1`, so the range below stands). Earlier: `dl-trainer` failed 3× on 2026-09-28/29 (AF-20260927-20,
  AF-20260929-01). Quote DL as "~0.51-0.52 purged-CV AUC, i.e. no demonstrated edge" — never
  any pre-09-10 figure in `dl_model_config.json`, and never a CV AUC as forward-return evidence
  (`ml-model-bugs.md`). `dl` ranker weight stays PAUSED at 0.0 (AF-20260913-05).
  ⚠ 8 `dl_model_performance` rows (ids 77..186, 2026-08-24..09-09, `model_version='current'`)
  still carry the test sentinel `roc_auc=0.58 / directional_accuracy=0.55` — AF-20260930-01. **RESOLVED by 2026-10-26: 0 rows match that sentinel pair live.**
- **Engine dispersion now PASSES at 0% collapse — the "ml 80%, WARN" story is retired.**
  `dq:check`'s `ur-engine-dispersion-collapse` reads live: *"ml 0%, dl 0%, technical 0% of last 10
  dates (baseline 2026-08-22: dl 39%, ml 34%, technical 18%)"*, status **pass**.
  **WAS -> "ml 80% / dl 0% / technical 0%, still WARN".** The cause is a constant this file never
  recorded: **`ZERO_DISPERSION_MIN_SD_BY_ENGINE = {"ml": 3.0}`** (`unified_ranker.py:562`) now
  overrides the global `ZERO_DISPERSION_MIN_SD = 5.0` for `ml` alone. Measured directly, ml's
  per-date sd over the last 10 ranker dates is **3.217-4.647** — that is 10/10 "collapsed" against
  the old 5.0 bar and **0/10** against the live 3.0 bar. The underlying finding is unchanged and
  still stands: `calibrated_win_probability`'s banding is the isotonic fit working as intended and
  must **not** be "fixed" (tie-breaking within a band costs 23% of h=5 IC to buy +0.007 at h=21).
  **SUPERSEDED 2026-10-15:** the stored ranker input now collapses on 10/10 dates, but the raw
  source does not: `technical_signals.win_probability * 100` has cross-sectional sd 4.30-4.69
  and about 1,490 distinct values on the latest grid, while stored `ml_score` has sd 0.38-0.74
  recently. The live BEAR `calib_slope=0.13321` mechanically explains the gap (raw 4.33 × 0.133
  ≈ stored 0.58); this is not a dead/frozen model. `ur-engine-dispersion-collapse` now reads both
  populations: raw collapse remains a failure; a dispersed raw source deliberately shrunk below
  the blend floor is a WARN/no-trust state. The engine remains excluded — this monitoring fix
  does not promote it and does not alter the standing no-edge verdict below.

#### Populations that cleared their date floor — all now graded

- **GRADED 2026-09-06, all NO EDGE.** `smart_money_score` (rank_IC +0.004 @1d / -0.016 @5d, 18
  usable dates), `technical_signals.ext_*` (all 10 vendor columns no-edge at 1d and 5d; the best
  reading is `ext_t80_tech_score` at 21d, rank_IC +0.185 / AUC 0.574, but on only 17 dates — treat
  it as a lead, not a result), and `ccc_trend` (negative at every horizon on a well-powered panel:
  -0.006 / -0.035 / -0.042 at 1/5/21d across 64/60/44 dates).
  **WAS -> the Snapshot described all three as "gradeable and none has been graded yet" while the
  Open/pending section below already recorded these verdicts — the file contradicted itself.**
  `ccc_trend` now carries **86 dates** (2026-05-16..2026-09-09). Data-integrity finding from the
  same run: `ext_mojo_quality_rank` and `ext_t80_quality_rank` are **100% identical, corr = 1.0**
  across all 28,584 rows — one column stored under two vendor names (AF-20260906-06).
- **The analyst-revision trio is now writing real rows, exactly on schedule.** Live 2026-09-10:
  `eps_revision_3m_pct` 2,288 rows, `target_revision_3m_pct` 3,065, `analyst_count_chg` 3,116,
  spanning 2026-09-07..2026-09-10 across **3 distinct dates**. The 2026-09-05 prediction ("the
  first real rows land Monday 2026-09-08") held exactly. **Still ungraded, and must not be graded
  yet** — ~20 dates are needed, so ~2026-10. **GRADED 2026-10-26 (32 dates in the table, 30 gradeable at 1d; `factor_edge.py --entry open`, not persisted): NO EDGE** — 1d rank_IC/AUC `eps_revision_3m_pct` +0.012/0.509, `target_revision_3m_pct` +0.000/0.503, `analyst_count_chg` +0.004/0.504; 5d/10d LOW-DATA (eff 5.2/2.1) and flat-to-negative; `eps_revision_3m_pct`'s top-50 LOSES to the universe mean at every horizon (median-beater).
- **`movement_probability` and `stock_futures_oi_history` are no longer "under the floor" —
  both graded.** movement_probability: 2026-09-11 open-entry, **no edge** (see the Snapshot
  bullet above; WAS -> "15 dates, neither gradeable yet"). OI history: **21 dates** as of
  2026-09-20, graded 2026-09-19 — `basis` 1d +0.139/0.565 is the lead reading (see Snapshot).
- **`screener_momentum_score`'s post-reclassification panel is at 14 dates** (WAS -> 8 on
  2026-09-10, ~4 on 2026-09-04). Still under the 20-date floor; clears ~2026-09-29/10-06 (ELAPSED 2026-10-26: not re-graded since 2026-09-11 — gradeable now, re-run `factor_edge.py`) —
  genuinely calendar-blocked, not neglected.

#### Harness state

- **`factor_edge_history` is fresh:** (live 2026-10-26: latest `run_at` **2026-10-24T12:48**, **4,602 rows across 14 tables**, 37 run-days. The sweep grades `unified_recommendations` at **5/10/21 only, close entry, dated by `computed_at`** — the 1-session horizon has never been graded on a schedule; the only 1d rows are a manual 2026-08-29 run under the old weights. Older figures follow.) latest `run_at` **2026-09-19T12:17 IST** (WAS ->
  2026-09-10T18:59) — now **3,022 rows across 12 distinct `table_name` values** (WAS -> 1,571/11).
  The 2026-09-19 12:15–12:17 run is an **automated daily sweep** (it graded
  `stock_futures_oi_history` for the first time and refreshed all `unified_recommendations`
  engine scores); expect a new batch every trading day, so any manual re-run should filter
  `run_at` to the latest batch. **Check the entry convention before reading any row** —
  the automated sweep persists CLOSE-entry rows under `table_name = '<table>'` and open-entry rows
  under `'<table>__open_entry'`. The two are not comparable, this file's panel spec prefers open
  entry, and every close-entry IC is an upper bound.
- **`factor_edge.py` could not grade ANY table whose date column is `timestamptz` — fixed
  2026-09-10.** `_load` did a bare `pd.to_datetime`, producing a tz-aware column that pandas
  refuses to merge against the tz-naive DATE coming from `stock_ohlcv`. It failed loudly rather
  than silently, but it blocked `confluence_signals` (73 dates) and any other timestamptz-keyed
  table outright; `unified_recommendations` escaped only because its `computed_at` is stored as
  **TEXT**. Now converted to **Asia/Kolkata before taking the calendar day** — stripping the zone
  instead would mis-date every row written by a post-midnight-IST job. Per this repo's rule that a
  measurement-tooling change deserves at least as much suspicion as the thing it measures, a known
  result was reproduced first: `win_probability` came back **bit-identical** (0.056 / 0.506 /
  n=97,487 / 64 dates), so the change is a strict no-op on tables that already worked.
- **`feature_store` QUARANTINE LIFTED 2026-09-10 — the rebuild landed and the readings were
  re-run on raw data. The mean-reversion finding SURVIVED unchanged.** Measured after the
  rebuild (`factor_edge.py --table feature_store --entry open`), on **1,376-1,415 dates and
  ~2.6M rows** — far better powered than any prior reading of these columns:

      rsi_14   1d -0.028/0.490   5d -0.038/0.488   21d -0.021/0.496   no edge
      bb_pct   1d -0.031/0.488   5d -0.042/0.485   21d -0.022/0.495   no edge
      ret_5d   1d -0.028/0.490   5d -0.051/0.481   21d -0.026/0.492   no edge
      adx      1d -0.004/0.499   5d -0.004/0.502   21d -0.012/0.499   no edge

  **Compare the pre-rebuild (scaled-column) readings of the same factors at 5d: ret_5d -0.0519
  vs -0.051 now, adx -0.0052 vs -0.004, bb_pct -0.0541 vs -0.042, rsi_14 -0.0517 vs -0.038.**
  Nearly identical. The per-symbol affine transform reordered the cross-section in principle,
  but in practice preserved enough of it that these rank ICs barely moved — so **the caveat was
  warranted and the conclusion did not change**. Every clean-trend/overbought reading is still
  inverted; the platform's dominant 5d mean-reversion result stands, now on honest raw columns.
  Note `rsi_14` and `bb_pct` at 5d clear the `|rank_IC| >= 0.03` half of the bar while AUC stays
  at 0.485-0.488 — the same IC-real-but-AUC-stalls shape this file records for 7+ unrelated
  engines, in its inverted form.

  **⚠ QUALIFIED 2026-09-26 — these four readings were taken with NO LIQUIDITY FLOOR, so they
  overstate the effect on tradeable names by 30-45%.** Re-graded on >=Rs 1cr ADT (2024-01-01+,
  654-675 dates, 2,189 symbols): ret_5d **-0.040** @5d (not -0.051), bb_pct **-0.028** (not
  -0.042), rsi_14 **-0.022** (not -0.038), adx +0.003. At h=21 all three are ~0. The
  mean-reversion finding is real but is **concentrated in illiquid names and in the shortest
  horizon** — and on the liquid panel the strongest, most horizon-persistent columns are
  VOLATILITY (`atr_pct` -0.077 @21d) rather than reversal. See the 2026-09-26 Snapshot block.
  Both `mean_reversion_14` arms and the low-vol single columns have since been run through the
  cost-aware harness and are negative; the 23-column Bonferroni sweep has still NOT been
  individually re-run and keeps its tag.

- **[superseded by the entry above, kept for the record] `feature_store`-sourced readings were QUARANTINED pending a rebuild (AF-20260910-18 / -20).**
  Until 2026-09-10 that table stored per-symbol `RobustScaler` output for every numeric column,
  targets included — the stored label was `(raw - that symbol's median) / that symbol's IQR`.
  **230,572 rows held `target_ret_5d < -1`**, which a close ratio minus 1 cannot produce, and
  `rsi_14` (0-100 by construction) spanned **-4.09M to +6.23M**. Rank IC is cross-sectional and a
  per-symbol affine transform reorders the cross-section, so every `feature_store` factor reading
  graded the *self-normalized* column rather than the factor. Rebuild was running as of 2026-09-10
  18:00 IST (~62% complete when this was written). **Do not quote the `feature_store` rows in
  "Already tested" — including both `mean_reversion_14` arms — until they have been re-run.** The
  platform's mean-reversion finding itself is corroborated by non-`feature_store` routes and is
  **not** retracted; only these specific numbers are.

### Position sizing: FULL_ENGINE_COVERAGE is derived, not chosen (measured 2026-09-17)

`size_confidence_multiplier(strength, coverage)` shrinks a position by
`c = min(1, coverage / FULL_ENGINE_COVERAGE)`, where `coverage` is `len(present)`. AF-20260916-08
narrowed `present` from "engines with a row" to "engines with a NONZERO weight in the active
regime" — correct on its own, but the denominator was left hardcoded at **5** while only **4**
engines carry nonzero weight in ANY regime (screener/cs/dl/smart_money are all pinned 0.0).

**Measured on the live 2026-09-17 grid (1,893 rows):**

    active engines   rows    c=n/5   mult@q=1    c=n/4   mult@q=1
         4          1,698    0.80      0.900      1.00      1.000
         3             32    0.60      0.800      0.75      0.875
         1            163    0.20      0.600      0.25      0.625
    mean size multiplier @q=1:  0.8725 (FULL=5)   vs   0.9656 (FULL=4)

i.e. **89.7% of the book capped at 0.900 instead of 1.000, and mean size sat 9.6% below where it
belonged** — a platform-wide position-size cut nobody asked for, arriving as a side effect of a
coverage-COUNTING fix. This is `bugs-data-layer.md`'s "restricting a universe upstream re-tunes
every absolute threshold downstream", in sizing form.

`FULL_ENGINE_COVERAGE` is now **derived** from `REGIME_WEIGHTS`
(`max(count of nonzero weights per regime)`), so re-enabling the PAUSED `dl` engine
(AF-20260913-05) cannot silently reintroduce the skew. Guarded by
`src/server/tests/test_engine_coverage_denominator.py`, negative-controlled (pre-fix
`size_confidence_multiplier(100, 4)` returns 0.9 against an asserted 1.0).

**This changes SIZING only, never the ranking.** The multiplier is applied after the blend and is
monotone in `coverage`, so it cannot reorder `unified_score` — no factor-backtest re-run is owed
for it, and none was run. Do not cite this entry as evidence about the ranker's edge.

### Accuracy comes from realized returns, never a proxy

- **Owner decision 2026-11-20 (AF-20261120-03): the headline win rate is the TRADE win rate** -- the share of trades whose net,
  direction-signed return is above zero, every resolved trade in the denominator (flat exits included), one trade per entry into a
  call, and always quoted beside the random-pick win rate on the same dates plus avg win / avg loss. Buy = long from the next open;
  Sell = intraday short sale (sell at the next open, buy back at that close), EQ-series names only (trade-to-trade and SME series
  cannot be squared off intraday). `forward_test_report.trade_profitability`,
  `win_definition.net_profit_rate()` and `getAccuracyMetrics` implement it. The label rate `WIN / (WIN + LOSS)` in the next bullet
  stays a diagnostic of the resolver's barrier label and is never shown as "the win rate". First readings (read-only preview
  2026-11-20, forward block since 2026-10-06): Buy as a 5d long 40.8% vs random 44.3% (lift -3.5 +/- 7.6pp, eff 5, LOW-DATA,
  avg -0.79%/trade, profit factor 0.71); Sell as an intraday short 52.5% vs 52.0% (lift +0.5 +/- 2.4pp on 29 independent
  windows: NOT an edge, avg -0.04%/trade). Neither side makes money after costs.
- **Accuracy and win-rate must always be computed from actual realized returns vs. the actual system-generated signal — never from a proxy metric** (a job's "success" status, a promotion gate's CV/AUC number, a model's self-reported test score). Join the signal table (`unified_recommendations`/`unified_signals`/`intraday_recommendations`) against what the instrument actually did afterward (`stock_ohlcv`/`intraday_ohlcv`, or the already-graded `signal_outcomes`/`intraday_recommendation_outcomes` tables) and compute the barrier-label rate as `WIN / (WIN + LOSS)` (a diagnostic; the headline win rate is the trade win rate in the bullet above) — decisive outcomes only, NEUTRAL/PENDING excluded — plus average realized return, never a single blended percentage. **Before trusting or comparing any win-rate number, check its `label_definition`** — `signal_outcomes.label_definition` has two structurally different conventions (`terminal_pct2`: strict fixed ±2% terminal barrier; `path_barrier`: path-based max-favorable-excursion) that are NOT comparable — the same calendar window read 88–91% win rate under one and 41–44% under the other, almost entirely the label, not skill. See [[topgainers_reverse_engineering_practice]].

### Reverse-engineer against what actually happened

- **Always validate via reverse-engineering against live data — never a code-only review.** Trace the claim against what actually happened: pull real top gainers/losers from `stock_ohlcv` and check whether the system's own pre-move signal called it correctly ([[topgainers_reverse_engineering_practice]]); grade a model's stored predictions against realized outcomes, never its own reported CV/test metric; re-run a fix against live production and query the result back, rather than stopping at `tsc --noEmit`/a green suite. This project has repeatedly found real, currently-active bugs this way that code-only review missed — e.g. tracing one symbol's absence through the live pipeline surfaced the RL gate silently excluding 825 symbols platform-wide.

### The panel spec (use this exact recipe, every time)

Any cross-sectional forward-return measurement on this data:

- **Per-date, then average. Never pooled.** Pooling has flipped or inflated a conclusion three separate times here — a pooled +0.798% became a per-date +0.098%, t=1.22. If a dramatic pooled number disagrees with per-date numbers, the pooled number is wrong.
- **Winsorise.** Raw means on `stock_ohlcv` are void: a +127,900% RELIANCE bar once produced an 850%-annualised phantom edge.
- **Filter `is_suspect = 1`.** 12,234 quarantined bars on 2026-12-03 (was ~425); `ohlcv_quality.py` owns the flag, with other writers' reasons in `suspect_reason`.
- **Liquidity floor ≥ ₹1cr ADT.** Without it you are measuring microcaps you cannot trade.
- **Next-day OPEN entry, and treat any close-to-close IC as an upper bound.** Signals computed off a close cannot be bought at that close — `factor_edge.py`'s default grades close-to-close, and measured 2026-08-22 every IC it has ever produced overstates the honest open-entry number (h=1 by more than half: +0.045→+0.021; h=5 barely moves; h=21 loses −0.012). An `--entry open` mode now exists and should be preferred when available; where only close-entry numbers exist, discount h=1 hardest.
- **Check `label_definition` before comparing any two win rates.** `terminal_pct2` and `path_barrier` are not comparable — same calendar window, 41–44% vs 88–91%, almost entirely the label.
- **Read `factor_edge.py`'s `top50_exc` column, not just `rank_IC`/`hit_AUC`** (added 2026-09-26). A positive IC beside a negative `top50_exc` means the factor beats the median name and loses to the universe — the row prints `<-- median-beater` when that happens. It is a cheap pre-screen for the next bullet, not a substitute for the cost-aware run.
- **Ask which CENTRE an excess return was measured against before reading a rank IC as money.** `factor_edge.py` centres on the per-date **median**; `factor_backtest.py` benchmarks the equal-weight universe **mean**. Indian cross-sectional returns are strongly right-skewed (measured: universe mean 1.4532%/21d period over 2021-2026), so a factor that avoids the right tail can beat the median name — real, positive, well-powered rank IC — and still lose to the universe it is benchmarked against. Demonstrated 2026-09-26: a low-volatility composite read TEST rank IC +0.049@5d (eff 60.6, t=+10.71 at 21d, leak-checked) and its cost-aware arms read −0.53 to −0.94%/period net excess. **A positive rank IC is a claim about ordering, never about the book being worth holding** — the cost-aware run is not a formality after a good IC, it is the arbiter, and this is the clearest case in this file of the two disagreeing while both are correct.
- **Check `signal_source` before joining `signal_outcomes`.** Three writers share that table.
- **Decompose a "% of rows affected" figure by liquidity before believing it.** A defect reading 42% of rows read ~100% of the *tradeable* slice.
- **Judge any datasource by dates PER SYMBOL and by its DENSE span, never by raw `min(date)`/`count(DISTINCT date)` over the whole table.** A table can report years of span while being 4-5 rows per symbol. Run both: `SELECT min(n), median(n), max(n) FROM (SELECT symbol, count(DISTINCT date) n FROM t GROUP BY 1)` and a per-year distinct-date count.
- **Grade every candidate factor against BOTH tails**, not just AUC-vs-winners — an AUC computed only against winners cannot tell "predicts winners" from "predicts volatility" (this codebase has been fooled by that exact statistic three times now, most recently 2026-09-04's screener-tenure result below). Report AUC vs the winning tail, AUC vs the losing tail, AUC of one tail against the other.

### Standing architecture facts (still true — dates below say when each was last checked)

- **Re-read live 2026-12-03 (review), supersedes the dated figures in this section where they differ:** the active
  ensemble is `model_registry` id 427 (`ensemble`, trained 2026-11-29, `cv_roc_auc` 0.5458), not id 322; the DL engine was
  RETIRED 2026-11-11 (AF-20261111-01: `dl-inference` and `dl-retrain-weekly` unscheduled, `dl_score` weight 0.0), so the
  "first honest DL number arrives from the next `dl-retrain-weekly`" below will not happen; `ZERO_DISPERSION_MIN_SD_BY_ENGINE`
  is at `unified_ranker.py:841`; only `ml`, `confluence` and `technical` carry non-zero `REGIME_WEIGHTS` (confluence
  0.286-0.498, technical 0.252-0.571, highest of the three in HIGH_VOL); `stock_ohlcv` holds 12,234 `is_suspect` bars, not ~425.

- **The ML training label is `triple_barrier`** (`signal_excursions.tb_label`, a cost-aware López de Prado barrier), not the old `path_barrier`-derived `horizon` label that inflated CV to 0.7664 by measuring the label's easiness rather than skill — the honest label gives CV 0.5203 at the switch, and the incumbent trained **2026-09-10 reports CV 0.5277** (`model_registry` id=322, **re-read live 2026-09-10**; supersedes the 0.5305/2026-08-29 figure this line carried, which had been overtaken by two retrains) — both matching live realized AUC (0.49–0.53). **Promotion gates on `factor_edge_history`, not just CV**: `model_promotion.py`'s `live_edge_verdict()`/`live_edge_is_unproven()` skip the CV-margin bar entirely when the label changed, and treat the incumbent's own realized `factor_edge_history` reading as the bar when it fails `|rank_IC|>=0.03 AND hit_AUC>=0.55`. A "never graded" column is NOT read as "no edge" (that would auto-override on zero evidence), and a reading under `MIN_DATES_RELIABLE=20` cannot override either.
- **`win_probability` has a real, small IC on a terminal-return grading, but it keeps decaying toward null as its panel grows, and AUC never clears 0.55** (last read: 2026-08-29, IC/AUC +0.020/0.500 @1d 57 dates, +0.065/0.510 @5d 53 dates, +0.084/0.523 @21d 37 dates — this itself is a decay from earlier reads, see `measurement-history.md`). Graded against its own real training label instead (`signal_outcomes`, `path_barrier`, decisive WIN/LOSS) it DOES clear `USABLE` at 1d/5d (AUC 0.617/0.600), but that is a same-shape base-rate artifact of the barrier construction, not proof of tradeable skill, and the cost/turnover-aware `factor_backtest.py` run still fails (5d/top-50/15bps: 7 periods, net +1.52%/period, t=1.54, not significant, 83.4% one-way turnover, 12.61%/yr cost drag). Two independent disqualifiers — do not trade this as scored today. **RE-GRADED 2026-09-10 (`--entry open`, persisted), and the decay continued: 5d rank_IC +0.056 / AUC 0.506 (64 dates), 10d +0.059 / 0.508 (59 dates), 21d +0.070 / 0.511 (48 dates) — `no edge` at every horizon.** The panel is now WELL-POWERED (all three horizons clear `MIN_DATES_RELIABLE=20`), so this is no longer a LOW-DATA caveat: it is a well-powered no-edge reading. Compare 2026-08-29: +0.065/0.510 @5d and +0.084/0.523 @21d — IC and AUC both fell again as dates were added, which is the same monotone decay this entry has recorded twice before.
- **`ml_breakout_probability`** (a sub-engine feeding `confluence_ml_engine.py`, native label = `signal_outcomes` WIN/LOSS h=7) clears `USABLE` outright — IC +0.082, AUC 0.553, n=44 dates (**last read 2026-08-29**). The strongest previously-ungraded result measured on this platform; has zero downstream readers today (advisory only), and has not yet had the cost-aware `factor_backtest.py` follow-up `win_probability` got. **The +0.082/0.553 figure is a NATIVE-LABEL reading and has NOT been refreshed since 2026-08-29.** A separate 2026-09-10 grading against the generic forward-return grid (`--entry open`, persisted — newly possible only because `factor_edge.py` could not read this table's `timestamptz` date column until that day's fix) reads **no edge at every horizon**: 5d +0.044/0.524 (48 dates), 10d +0.056/0.533 (43 dates), 21d +0.059/0.542 (32 dates), on a population that has grown to 73 dates / 5.88M rows. **These two readings do not contradict each other — they grade different targets**, and this file's own history records that grading an engine against the generic grid instead of its native label was the original first-pass mistake. The honest summary is: USABLE against its own label as of 2026-08-29, no edge against forward returns as of 2026-09-10.
- **`breakout_probability`** (native label = fwd-10d max return ≥ +6%) reads IC +0.153/AUC 0.583 at 19 dates against that native label (**last read 2026-08-29, still not refreshed**) — one date short of `MIN_DATES_RELIABLE` at the time. **Graded against the generic forward-return grid on 2026-09-10** (`--entry open`, persisted) it is now well-powered and reads **no edge**: 5d +0.001/0.505 (39 dates), 10d +0.023/0.506 (34 dates), 21d +0.024/0.516 (23 dates). Same caveat as `ml_breakout_probability` directly above — the native-label and generic-grid numbers measure different targets and neither refutes the other; what can be said is that nothing about this column predicts plain forward returns.
- **`breakout_classifier.py`'s feature set was extended with delivery/sector/options candidates and measured live 2026-09-02** — both testable candidates came back null, so `FEATURE_COLS` was left unchanged (still the original 22). Sector-relative return moved purged-OOF AUC 0.6130→0.6131 and held-out test AUC 0.6399→0.6402 — noise. Delivery% moved OOF AUC not at all. Options OI was judged too sparse to measure. Reproducible via `--sector-ablation`/`--delivery-ablation` if the universe/regime mix changes materially.
- **`movement_probability`** had a real train/serve-skew bug (fixed 2026-08-20; every value written before that date is tainted). Post-fix population: **15 dates as of 2026-09-10** (was ~11 on 2026-09-04, 7 on 2026-08-29), spanning 2026-08-20..2026-09-09 — still under the ~20-date floor, so still not gradeable. **SUPERSEDED — this contradicted the Populations section: `movement_probability` WAS graded 2026-09-11 (open entry), NO EDGE. Quote that verdict, not this count.** Re-check the exact count with a fresh join once you are about to grade it; the count above is a distinct-date read on the post-fix window, not the canonical harness's own matched-date output, which will be lower.
- **The IC-real-but-AUC-stalls-near-0.52 shape recurs across 7+ architecturally unrelated engines** (`win_probability`, `cs_score`, `ml_breakout_probability`, `prob_up_5d`@15d, the confluence composite, `engine_composite_scores`). Tested directly (Gaussian-copula simulation matched to each engine's measured IC): for most horizons the measured AUC is exactly what that IC mechanically implies — this is a property of the correlation magnitude at this sample size, not a fixable measurement artifact. Raising it needs IC ≥ ~0.15, not a better classifier or a different AUC threshold. The engines really are independent (max pairwise Spearman rho 0.29 on a z-scored panel) — the shared ceiling is not redundancy.
- **`_blend` normalizes all 8 engines onto the same 0–100 scale before averaging** (fixed 2026-08-22). `ZERO_DISPERSION_MIN_SD = 5.0` is calibrated for this 0–100 scale only — applying it to a raw 0–1 probability column (e.g. `win_probability`) will read nearly every engine as collapsed; this has already produced one confidently-wrong ablation result. **There is now also a per-engine override, `ZERO_DISPERSION_MIN_SD_BY_ENGINE = {"ml": 3.0}` (`unified_ranker.py:562`, read live 2026-09-10), which this file had never recorded** — so the global 5.0 is NOT the bar that applies to `ml`. Quoting 5.0 for `ml` inverts the verdict: ml's per-date sd over the last 10 ranker dates is 3.217-4.647, i.e. 10/10 collapsed at 5.0 and 0/10 at the live 3.0.
- **`calibrated_win_probability`'s 2–7 distinct-value collapse on days when the day's raw `win_probability` spread lands inside one isotonic step is NOT a defect — do not "fix" it.** Tested directly: tie-breaking within a collapsed band to restore raw ordering costs 23% of h=5 IC for +0.007 at h=21 — the collapse is the isotonic fit correctly discarding within-band ordering that doesn't predict at 5d. Monitored by `ur-engine-dispersion-collapse` (**warn >= 75%, fail >= 90%** — the "warns 60%/fails 80%" this line used to quote was itself the stale `dataQualityChecks.ts` comment corrected on 2026-09-05, contradicted three sentences later in this very bullet) and `ur-engine-score-zero-not-null`. **Last read 2026-08-29**: `ml`'s collapse rate over the last 10 ranker dates was 80%, and `dq:check` reported WARN not FAIL. **Resolved 2026-09-05 — there was no discrepancy to chase:** the 80% "documented fail threshold" came from a STALE COMMENT in `dataQualityChecks.ts` (it claimed warn 60 / fail 80); `evaluate()` has always used **warn >= 75%, fail >= 90%**, so WARN at 80% was correct behaviour. The comment has been corrected; the code was deliberately left alone, since this same file establishes that `ml`'s collapse is the isotonic fit working as intended and must not be "fixed". **SUPERSEDED 2026-09-10 — the check now PASSES at 0%.** Live read: *"ml 0%, dl 0%, technical 0% of last 10 dates (baseline 2026-08-22: dl 39%, ml 34%, technical 18%)"*, status `pass`. The change is not a change in ml's behaviour but in the bar applied to it — the per-engine `ZERO_DISPERSION_MIN_SD_BY_ENGINE = {"ml": 3.0}` override (see `_blend` entry above). ml's measured sd is 3.217-4.647, unchanged in character from the 2026-09-05 read; only the threshold moved. The substantive finding — that the banding is the isotonic fit working as intended and must not be "fixed" — is unaffected.
- **2026-10-15 dispersion follow-up:** raw-first ML still has sd above 3, but
  `edge_adjusted_probability` scales it by the measured calibration slope before persistence and
  the dispersion gate. The resulting 100% blend exclusion is real and remains in force; the
  monitor now names it as deliberate gating instead of falsely declaring the raw model dead.
- **Two population boundaries apply to `unified_recommendations`' reporting `*_score` columns and must be filtered on, never pooled across:** `2026-08-18` (zero-vs-NULL fix — before this date a `0.0` in `ml_score`/`dl_score`/etc. could mean either "engine scored zero" or "engine never ran," pre-fix rows must NOT be repaired/backfilled); `2026-08-23` (trading-day calendar-cutoff fixes — before this date `dl_score` was silently zero on ~5 of 8 Mondays).
- **Only TWO `technical_signals` columns have never been written, and neither is a bug** (re-counted live 2026-09-10): `fcf_yield` (0 rows) is droppable schema debris and `pledge_chg_90d` (0 rows) is calendar-blocked. **WAS -> "7 columns... `fcf_yield`/`created_at` are droppable schema debris". `created_at` is NOT never-written — it holds 41,726 rows across 20 dates**, so do not delete it as debris on the strength of this file. **The analyst trio (`eps_revision_3m_pct`/`target_revision_3m_pct`/`analyst_count_chg`) is no longer in this list** — its calendar constraint cleared on 2026-09-05 exactly as predicted, and the writer bug that was discarding the data was fixed the same day (see the Snapshot above and AF-20260905-20). First rows land 2026-09-08. `ccc_trend` is no longer in this list — it now has **86 dates** (live 2026-09-10) and **was graded 2026-09-06: negative at every horizon on a well-powered panel, no edge**. See the Snapshot above.
- **⚠ EVERY DL BiLSTM `roc_auc` recorded before 2026-09-10 is INFLATED and must not be quoted — including the 0.6493 below.** `dl_engine.walk_forward_validate` was not a walk-forward: it sliced a symbol-major concatenated panel by ROW POSITION, so each fold trained on ~40 stocks and tested on ~3 others over the SAME calendar dates. Measured live 2026-09-10 on the real validation panel (50 symbols, 59,702 sequences): **100% of test dates also appeared in the training slice from fold 1 onward**, across 28 folds, train and test both spanning 2021-03-31..2026-09-09, zero shared symbols. That is why this engine alone reported 0.6459-0.6578 against the 0.52-0.55 ceiling every other engine on this platform hits — the gap WAS the tell, and it went unread for weeks. Fixed 2026-09-10 (AF-20260910-08): date-grouped folds via `purged_cv`, purged by the 15-day label horizon, verified live at 5 forward folds with **zero** date overlap and a full 15-date purge on every fold. Fold seeding was fixed in the same pass (AF-20260906-02) — folds no longer start from weights already fit on their own test period. **No honest DL number exists yet**: the first one arrives from the next `dl-retrain-weekly`, and until then the correct statement is "ungraded", not any figure in `dl_model_config.json`. The stored numbers can no longer act as a promotion baseline either (AF-20260910-11). Related, same date: 10 rows in `dl_model_performance` (2026-08-27..2026-09-10, `model_version='lstm_v99'`) are a unit test's hardcoded `0.55/0.58` sentinel written into production, on an upsert key that excludes `model_version` and therefore REPLACED those dates' real rows (AF-20260910-10).
- **[superseded by the entry above — kept for the record]** **The DL BiLSTM's first real walk-forward AUC (0.6493, 2026-08-25) was rejected by the saturation guard** (`frac_saturated=0.536` > `MAX_SATURATION_FRAC=0.5`) — champion stays v3. The guard working as designed, not a bug. If saturation persists across future retrains, the next lever is label/loss-side calibration, not gate tampering. Check `model_registry` for a fresher BiLSTM row before quoting this as current — none had trained as of 2026-08-30 (a scheduler defect, since fixed).
- **[SUPERSEDED — graded since: `basis` 1d no edge 2026-10-04 (+0.064/0.532, 25 dates) and every `oi_*`/`rollover_pct` column no edge (see the end of this file). Before any re-grade: the panel mixes expiries and spans near-month rollover days; filter to one expiry per (symbol, date) first, AF-20261119-09.]** **`stock_futures_oi_history`** (F&O long/short buildup, rollover, basis) — `oi_change`/`oi_pct_change`/`oi_pcr`/`basis`/`rollover_pct` all still LOW-DATA at **14 dates as of 2026-09-10** (was 9 on 2026-09-04, ~3 on 2026-08-27), spanning 2026-08-21..2026-09-09. `oiBuildup` deliberately not graded — vendor text label. Re-check once ~20 dates accumulate; at ~1 trading date/day that is ~late September.

### Open / pending — re-check or act, ranked by how close each is to answerable

**Historical record, not a queue (2026-12-03):** the only open/pending tracker is `docs/audit-findings.md`
(`findings-ledger.md`). Most items below were graded or elapsed long ago; act only on a ledger row.

- **GRADED 2026-09-06 — all three came back NO EDGE. This item is closed; do not re-run it as
  "the highest-value task" again.** `factor_edge.py --entry open --persist`, results in
  `factor_edge_history`:
  - `smart_money_score` (unified_recommendations, `--date-col computed_at`): rank_IC **+0.004**
    /AUC 0.502 @1d, **-0.016**/0.488 @5d. Still **LOW-DATA at 18 usable dates**, not the 21 the
    Snapshot claimed — forward-price matching costs 3 dates, so "non-zero dates in the table" is
    not the same number as "dates the harness can grade". Consistent with the 2026-08-29 read.
  - `technical_signals.ext_*` (10 vendor columns): **every one "no edge" at 1d and 5d.** Best
    reading is `ext_t80_tech_score` at 21d — rank_IC **+0.185**, AUC **0.574** — but on only
    **17 dates**, under the floor. That is the one worth re-checking once it clears 20; treat it
    as a lead, not a result.
  - `ccc_trend`: **negative at every horizon on a well-powered panel** — rank_IC -0.006/-0.035/
    -0.042, AUC 0.496/0.491/0.488 at 1/5/21d across 64/60/44 dates. Not underpowered, just no
    edge (mildly inverted), which is the same direction as most of this file's other findings.
  - **Data-integrity finding from the same run:** `ext_mojo_quality_rank` and
    `ext_t80_quality_rank` are **100% identical, corr = 1.0** across all 28,584 rows — the same
    numbers stored under two vendor names. Two "independent vendors agreeing" on quality is one
    column counted twice. (`ext_is_overall_score`/`ext_is_percentile_rank` are corr 0.988 but a
    monotone transform of each other, which is why their rank-ICs match exactly — expected, not
    a defect.) See AF-20260906-06.
- **RE-MEASURED 2026-09-19 (automated daily sweep, close-entry on `unified_recommendations`):**

      confluence_score  5d +0.068/0.535  10d +0.107/0.558  21d +0.156/0.580
      technical_score   5d +0.027/0.513  10d +0.024/0.511  21d +0.013/0.504
      ml_score          5d +0.012/0.505  10d +0.024/0.508  21d -0.000/0.497
      dl_score          5d +0.007/0.504  10d +0.002/0.501  21d -0.011/0.494
      unified_score     5d +0.048/0.522  10d +0.068/0.537  21d +0.049/0.522

  All LOW-DATA (24/19/8 dates). Verdict unchanged: confluence carries the ranker and its edge
  grows with horizon. Regime split (2026-09-19 sweep + prior runs): SIDEWAYS and HIGH_VOL
  positive at all horizons (HIGH_VOL 21d +0.173/0.590 on 5 dates), BEAR negative at all
  horizons (5d -0.191, 10d -0.144, 21d -0.111 — LOW-DATA). No reweighting conclusion.
- **MEASURED 2026-09-10 — all four live engine scores graded together on `unified_recommendations` (`--entry open`, persisted). `confluence` is carrying the ranker and it is not close [SUPERSEDED 2026-10-26: on 41 post-change dates at the next session `technical_score` is as strong and more consistent — see the 2026-10-26 subsection]:**

      confluence_score   5d +0.084/0.542   10d +0.113/0.558   21d +0.168/0.583
      technical_score    5d +0.024/0.509   10d +0.017/0.506   21d +0.013/0.503
      ml_score           5d +0.021/0.503   10d +0.026/0.506   21d -0.013/0.500
      dl_score           5d +0.007/0.506   10d -0.008/0.496   21d -0.008/0.494

  **Every row is LOW-DATA** (18 dates at 5d, 13 at 10d, and only **2** at 21d — the 21d column is barely more than an anecdote and must not be quoted on its own). Two things worth noting and neither is yet actionable: `confluence_score` is both the strongest-reading engine AND already the highest-weighted one in `REGIME_WEIGHTS` (0.30-0.378), so this is consistent with the current weights rather than an argument to change them; and `dl_score` reads at or below zero at 10d/21d, which is expected given its walk-forward was only fixed on 2026-09-10 (AF-20260910-08) and no honestly-trained DL model has shipped yet. Re-run once the panel clears 20 dates under stable post-2026-08-31 weights (~2026-09-26/29; ELAPSED — 41 post-change dates existed on 2026-10-26, see that subsection) before drawing any reweighting conclusion. This supersedes the older "t=+2.13 at 1d on 12 dates" note for `technical`, which was never refreshed.
- **`earnings_beat_yoy`/`earnings_beat_qoq`, `screener_breadth`, the 3 named results screeners** — all underpowered (3–27 periods), genuinely calendar-blocked until ~12+ months of history exists in their source tables.
- **⚠ CORRECTION 2026-09-25 — this bullet and the Snapshot "models" bullet attributed the Pair's champion and rejected challengers to `cs_ranker`. They are `exit_policy`'s.** Live `model_registry`: `exit_policy` has 1 active row (id 312, trained 2026-09-01 12:34, `cv_roc_auc` 1.8021 = MFE holdout MAE, `cv_accuracy` 1.2761 = MAE holdout MAE) and 16 inactive (latest 2026-09-19) — those are the "champion 20260901_123532" and the rejected 1.9981/2.1444/2.0750/1.9907/2.0725 challengers below. **`cs_ranker` (LightGBM Regressor) has 35 registrations, ZERO active, latest 2026-08-29: it was deliberately deactivated and unscheduled 2026-08-31 (commit `9ceb4e72`, live CV 0.176, worse than random; `queues.ts:1622`, `jobRegistry.ts:248`), so it has no champion and no further retrains. `online_sgd` (95 registrations, 0 active, latest 08-30) was retired the same day (live AUC 0.5017).** Do not read "no active cs_ranker / online_sgd row" as a bug, and do not attribute the Pair numbers to cs_ranker. Original text follows unedited:
- **`cs_ranker` has had TWO further retrains since this was written, both REJECTED — and the metric this row quotes cannot be read out of `model_registry.cv_roc_auc` (checked live 2026-09-10).** The active `GradientBoosting Regressor Pair` is dated 2026-09-01 with `cv_roc_auc` **1.8021**; the two challengers since read 1.9981 (2026-09-06) and 2.1444 (2026-09-10), both `is_active = 0`. Those values are all **> 1, so they are not AUCs** — for this model type the column holds some error-style metric (lower better), which makes the rejections internally consistent (1.80 < 1.99 < 2.14) but means the "0.176 vs 0.161/0.161/0.133" figures in the original note came from somewhere else (they match the rho series recorded in `ml-model-bugs.md`, not this column). **Do not compare the two sets of numbers.** Still flagged, still not confirmed as a bug, and the underlying caution stands: a self-reported metric on a thin date-split holdout is exactly what this file says not to trust. 12 registrations existed for this pair as of 2026-09-10 (WAS count); **three more Pair challengers have been rejected since — 2.0750 (09-11), 1.9907 (09-14), 2.0725 (09-19), all `is_active=0`; champion still 20260901_123532 (1.8021)** — see the Snapshot models bullet. `model_registry` overall holds **343 registrations** (2026-09-20).
- **`win_probability` sub-population split** (grid-scored vs. pattern-fired via `signals_json IS NOT NULL`) has never been explicitly re-graded to confirm the two sub-populations behave the same way — flagged, not measured.
- **`mc_fno_eligible`/`mc_del_acceleration`** are cheaply derivable but deliberately not built — the risk was a formula silently disagreeing with the fetcher's own definition. Revisit if prioritized.
- **`engine_composite_scores` is FRESH as of 2026-09-20** — 121,892 rows across **84 distinct dates**, most recent 2026-09-18 (WAS -> 109,174 rows / 79 dates / 2026-09-10). Its producer runs weekly (inside `processMlWeeklyRetrain`) and this row has had reliability problems before (see `measurement-history.md`), so the standing advice is unchanged — check `job_heartbeat` before trusting freshness (but see the NEW 2026-09-20 heartbeat-integration-gap finding above: a NULL heartbeat row means unmonitored, not healthy) — but as of this check there is nothing wrong with it.
- **`dl_score` in `unified_recommendations_history`** IS stored (migration `1787110000000`, applied 2026-08-21) — do not re-derive that the column is missing. **Coverage corrected 2026-09-10: it is 96.1%, not 100%** (50,494 of 52,555 rows), and the earliest row is **2026-08-24**, not 2026-08-22. Blend-decomposition analysis is still unblocked for that window, but a ~4% hole means you must filter `dl_score IS NOT NULL` explicitly rather than assuming completeness — and per this file's own population-boundary rule, a NULL here is "engine never ran", not "engine scored zero".
- **`technical_signals.screener_momentum_score` reclassification effect** — **RE-GRADED 2026-09-10 and it NO LONGER CLEARS `USABLE`** — 21d now reads rank_IC **+0.172** / hit_AUC **0.532** on **42 dates**, against 0.217 / 0.552 on 33 dates measured 2026-08-29. The IC still clears the `|rank_IC| >= 0.03` half of the bar but the AUC has fallen **below the 0.55 half**, so the verdict is now `no edge` at every horizon (1d +0.037/0.500 on 62 dates, 5d +0.084/0.517 on 58 dates). **Do not cite the old "clears USABLE" framing.** This is the same monotone decay-as-the-panel-grows that `win_probability`, `breakout_probability` and `ml_breakout_probability` all showed in the same pass — on this platform a promising LOW-DATA reading has, so far, never survived reaching full power, but the 2026-08-29 screener reclassification's OWN effect is still genuinely calendar-blocked — needs ~20+ trading dates generated after 2026-08-29, of which **14 exist as of 2026-09-20** (WAS -> 8 on 2026-09-10, ~4 on 2026-09-04) — so ~6 more sessions, i.e. ~2026-09-29/10-06. Re-run `factor_edge.py --table technical_signals --scores screener_momentum_score --entry open` once that accumulates, filtering to post-2026-08-29 dates only. **RUN 2026-11-28 (do not redo for 1d): see the 2026-11-28 overdue-measurements entry below.**

### Already tested — re-run any of these anytime; here's what the last run found

These were measured on the 5-year price panel with the panel spec above. Re-testing one is
usually a single command and costs minutes, not days — the bar for re-running isn't high, it's
just "have something changed" (more history, a different horizon, a different construction,
different code). State that in one line and go; you don't need permission. Full derivation for
any row: `docs/measurement-history.md`.

| Factor | Result | Verdict |
|---|---|---|
| **`high_flyer_candidates` two-tail daily learner** (active equity, prior-20-session ADT >= Rs10cr, next-session open-to-close, NIFTY50-relative, 30bp costs) | Corrected walk-forward replay: 1,230 candidates / 41 dates; gross -0.2375%/day (t=-1.23), excess -0.1377% (t=-0.80), **net excess -0.4377%/day (t=-2.55)**. | **No edge; shadow-only.** Daily storage/learning continues, but the API withholds names until >=40 dates, positive cost-aware excess and t>=2.0. Winner-only and pooled-cross-section lifts are prohibited for promotion. |
| `momentum_12_1` | **Re-run 2026-10-27 (25 bps/side, 56 periods/4.67yr): vs universe +0.80%/period, t=1.67, 3/5 years; vs NIFTY500 (buyable, price-only, same windows) +0.96%/period, t=1.29, 3/5 years, beats it in 57% of periods; CAGR 17.9% vs index 8.0%, Sharpe 0.74 vs 0.63, max DD -21.8% vs -13.4%. At 16 bps/side: t=1.80 vs universe, 1.38 vs index. 74 clamped returns (data guard).** Earlier: **Re-run 2026-09-26: net excess +0.7889%/period, t=1.61, 55 periods/4.58yr, 35.2% turnover, 4/5 years positive, CAGR 18.2%, Sharpe 0.75.** WAS -> +0.686%/period, t=1.45 (bit-identical across 2026-08-23/08-27/08-29). The drift is the panel growing, not a harness change — this run was used as the reproduce-a-known-result check before trusting the harness for the 2026-09-26 reversal re-runs, and the verdict is unchanged. (`factor_backtest.py --factor momentum_12_1 --rebalance 21 --top-k 50 --cost-bps 25`.) The older "+0.53%/mo, t=1.10" is stale and matched no reproduction. | still not significant, but the closest thing to a survivor among the price factors — note it is the only one whose turnover (35%) is low enough that costs are not the binding constraint |
| `value_book_to_price` | **Re-run 2026-10-27 (25 bps/side, 68 periods/5.67yr): vs universe +0.75%/period, t=1.96, 4/6 years, but 2025 -0.14 and 2026 -0.44; vs NIFTY500 +1.19%/period, t=1.77, 5/6 years; CAGR 24.7% vs index 11.2%, Sharpe 0.94 vs 0.84, max DD -27.0% vs -14.0%. At 16 bps/side t=2.09 vs universe (the harness prints "significant" at |t|>2; that is not a multiple-testing bar), 1.84 vs index.** Earlier: +0.78%/mo, t=1.99 (post-fix) | not significant; vendor history may be retrospectively restated; negative vs the universe in 2025-26 |
| `insider_net` | net excess +0.29%/period, t=1.73 (re-run 2026-08-12, superseding the earlier +0.48%/t=2.05 which did not reproduce) | not significant |
| `momentum_21d` / `63d` / `reversal_21d` | negative, t up to −3.96 | dead |
| `high_vol` / `low_vol` | both negative (−1.21, −1.66). **`low_vol` re-run 2026-10-27 (25 bps/side, 67 periods): -1.56%/period vs universe (t -2.83), -1.07% vs NIFTY500 (t -3.31, 0/6 years), CAGR -2.4% vs index 10.5%: it loses to the index too, so the loss is not an artifact of the equal-weight benchmark.** | **both tails lose**; the middle outperforms |
| `delivery_spike` / `delivery_trend` | t=−1.08 / −1.43 | dead |
| **`delivery_pct` (raw level, NOT the derived spike/trend above)** | quintile spread +0.19pp/day, t=+7.82 — but **long-only top-50 net excess −1.04%/period at 21d/25bps and −0.15%/period at 5d/15bps, t=−1.48 both** | **dead as a long-only factor** despite a real directional signal in the spread |
| `ticket_size` (institutional proxy) | −0.67%, t=−2.36 | significantly **inverted** |
| `smart_money` (`unified_ranker.py`'s live insider+block-deal+institutional-deal composite input) | Live-verified 2026-08-29: rank_ic=-0.000/hit_auc=0.502 (h1, 14 dates), rank_ic=-0.020/hit_auc=0.484 (h5, 10 dates) — trending toward zero/negative rather than positive. **GRADED 2026-09-06 and the verdict is NO EDGE, confirming the 2026-08-29 direction:** rank_IC **+0.004** / AUC 0.502 @1d, **-0.016** / 0.488 @5d (`--entry open`, persisted). Note the panel is **18 usable dates, not the 21 non-zero dates** the table holds — forward-price matching costs 3 — so it is still formally LOW-DATA. | **no edge (graded 2026-09-06); still LOW-DATA at 18 usable dates** |
| screener bullish consensus | IC −0.027, t=−2.36 | significantly negative; cleaning the labels made it *more* negative |
| `screener_breadth` | 5d/15bps top-50: −0.11%/period, t=−0.45 | not significant, low-power (9 periods) — re-test once ~12+ months exist |
| **every individual screener** (1,563, one at a time) | **0 survive FDR or Bonferroni** | population direction negative, sentiment labels inverted |
| 3 named "upcoming/recent results" screeners | 5d excess: +0.83%/t=1.76, +0.01%/t=0.02, +0.34%/t=0.59 | not significant, any of the three; too few dates to rule dead either |
| **`feature_store`** (23 candidate technical/fundamental/news columns) | **⚠ MEASURED THROUGH A KNOWN DEFECT (AF-20260910-18) — re-grade before quoting.** Until 2026-09-10 `feature_store` stored per-symbol `RobustScaler` output, not raw values, so every reading below graded the SELF-NORMALIZED column. Rank IC is cross-sectional and a per-symbol affine transform reorders the cross-section. Columns rebuilt raw 2026-09-10; re-run pending. **14 of 23 clear a 23-factor Bonferroni — all 14 negative** (stoch_d t=−9.28 worst). `rev_growth`/`eps_growth` 100% NULL — dead schema. | every clean-trend/overbought/high-volume reading is inverted — reconfirms the platform's dominant 5d mean-reversion finding via the full turnover/cost-aware harness |
| news sentiment | same-day +0.13 IC, next-day −0.03 | real but not tradeable — the move is over by the first entry you can take |
| `near_52w_high`, `low_beta`, `low_idio_vol` | insignificant | US-published factors that did not transfer |
| **"made a high on D" as a NEXT-DAY event** (AF-20261217-12; new 20d / 52w / all-time high on a split-safe return index, each split by close in the top 10% of the range; 52w high + volume >2x or rising delivery; top-20 gainer; raw EQ bhavcopy 2021-01..2026-12-16, 1,225 dates, D+1 open entry, excess over the ADT >= Rs 5 cr universe, t over dates) | **every cell negative**: -0.12% to -0.22% open to close; 5 of 9 pass a 10-cell Bonferroni NEGATIVE at Rs 5 cr, none at Rs 25 cr; breadth (share at 52w highs) vs next-day universe Spearman -0.04 (t -1.38) | **no long edge; the short side is smaller than costs** — the 1-day mean-reversion finding again. Exploratory exception (found after ~16 cuts): close at the high on >= 4.95% gain, D+1 open if gap < 4.9%, exit D+2 open: Rs 25 cr+ +0.68%/event-day gross (t 3.86), net of 0.30% minus NIFTY +0.39% (t 2.14), gain is overnight. Forward arm `closed_at_high_shadow.py`, verdict needs ~500 event-days (~4 years); do not quote the in-sample figure as an edge. **Re-run 2026-12-29 on corrected previous closes, same window: Rs 25 cr+ +0.66% (t 3.71), net minus NIFTY +0.39% (t 2.07); every "made a high" cell still negative (AF-20261228-12)** |
| `low_max_ret` (lottery demand) | t=−3.12 | significantly **inverted** vs the published result |
| intraday (23 days, 256 configs) | best net at 15bps = −0.004% | edge exists in sign, smaller than costs |
| **`mojo_indigraph`** (MarketsMojo's own composite bullish/bearish call) | −0.08 to −0.14%/period, t=−0.15 to −1.26 | **no edge** — a vendor's standing directional call is not better than this platform's own |
| **sector-neutral (industry-relative) value & momentum** | every one worse than its raw parent; B/P +0.82→+0.46%/mo, t 2.08→1.12 | **rejected** — confound (smaller universe) ruled out with a registered control |
| `gap_down` (reconstructed, top-50/25bps/21d) | net excess −1.33%/period, t=−3.54, 1/6 years positive; 5d/15bps: t=−9.0 | **significantly negative net of costs** — ~90-93% one-way turnover is a turnover trap, not an edge |
| `gap_up` (same construction, control) | net excess −1.45%/period, t=−3.55, 0/6 years positive | **significantly negative net of costs**, same magnitude/sign as `gap_down` — both directions are the turnover trap |
| **`earnings_beat_yoy`/`earnings_beat_qoq`** (PEAD) | 5d/top-50/15bps: 3 periods, net excess −0.78%/period, t=−1.79 | **NOT significant, severely underpowered** — re-test once ~12+ months exist. `pead_score` (same family) graded separately: no edge at any horizon (1-21d), 37 dates, well-powered — AND has zero downstream readers; nightly schedule retired 2026-08-20 on that combined basis. |
| **`win_probability`** (factor-backtest construction) | 21d fails outright (calendar); 5d/top-50/15bps: 7 periods, net excess +1.52%/period, **t=+1.54, NOT significant**, 83.4% turnover, 12.61%/yr cost drag | **NOT significant** — see "Standing architecture facts" above for the full picture (real IC, AUC ceiling, cost drag: three independent disqualifiers). **The cost/turnover arm below has NOT been re-run since; only the IC arm was, on 2026-09-10, and it decayed further to +0.056/0.506 @5d on a now-well-powered 64-date panel.** Re-running `factor_backtest.py` here is the outstanding piece. |
| **`breakout_classifier.py` / `movement_predictor.py` / `cs_ranker.py` / `confluence_ml_engine.py`** | Graded against each model's own NATIVE label (not the generic 1/5/21d grid, which was the first-pass mistake): `breakout_probability` IC +0.153/AUC 0.583 (19 dates, LOW-DATA); `ml_breakout_probability` IC +0.082/AUC 0.553 (44 dates) — **clears USABLE**; `movement_probability` had a real leak bug, now fixed, genuinely ungraded again; `cs_score` no edge (correctly configured on the first pass) | See "Standing architecture facts" above for the 2026-09-10 re-gradings, which materially change two of these four. **Against the generic forward-return grid on 2026-09-10, `breakout_probability` reads +0.001/0.505 @5d (39 dates) and `ml_breakout_probability` +0.044/0.524 @5d (48 dates) — both now well-powered, both `no edge`.** Their native-label readings above are from 2026-08-29 and have NOT been refreshed; the two gradings measure different targets and neither refutes the other, but nothing here predicts plain forward returns. `ml_breakout_probability` is still next in line for a cost-aware `factor_backtest.py` pass. |
| **`screener_combo_finder.py --tier1`'s "capitulation" triple** (`gap_down AND open_eq_low AND top_loser`, next-session open→close, single day) | 430→658 signal-rows through 2026-08-20, spread +0.5064%/day net of 0.15%, **t=+3.48, p=0.0005**, clears the 41-combination Bonferroni bar, robust to winsorization and to dropping the top 3 most extreme days. 5/6 years positive (2026 YTD is the exception, thin partial year, t=−0.49 not significant). Reproduced bit-identical 2026-08-27. | **SUPERSEDED 2026-11-26 (AF-20261126-13): not an edge for a long-only trader.** The spread subtracts a universe that fell ~0.18% on signal days and used half the repo's cost. Re-run on current data at 0.30% round trip: spread +0.34% (t 2.37, fails Bonferroni over 24), long-only +0.16%/day (t 1.08), minus NIFTY +0.17% (t 1.17), 2026 -0.47% (t -1.79), ADTV >= Rs 25 cr -0.30%; the harness verdict is now NO PROVEN EDGE. Original verdict, for the record: **The one validated edge on this platform — but capacity-constrained, not scale-tradeable.** Median deployable capital ≈₹0.46cr/signal-day at a conservative 2%-of-ADTV convention (p90 ₹3.54cr); signals cluster at ~1/day (median), max 28 on one day. Real at small/personal/prop scale; do not build production infrastructure assuming it scales to meaningful AUM. |
| **screener CONCEPT-TAG membership as of D-1** (40 tags via `screener_name_concepts.decompose`, point-in-time from `screener_membership_snapshot`, top-20 daily gainers, 25 dates, `screener_tenure_mover_analysis.py`) | Winners-only: **8 of 40 tags clear a 40-tag Bonferroni** with large lifts (`mech_52w_high` 23.8% of gainers vs 10.6% of universe, t=6.70; `mech_overbought` t=6.43; `fund_growth` t=5.15). Graded against BOTH tails: **0 of 40 survive** — every one of the 8 lifts the LOSING tail as much or more (`mech_overbought` +13.7pp on gainers vs **+16.1pp on losers**; `flow_volume_surge` +7.9 vs **+12.5**; `mech_momentum` +8.8 vs +8.8, separation exactly 0.000). Best winners-minus-losers separation is `mech_52w_high` at 3.0pp, t=1.04. | **No directional edge — these are volatility detectors.** Screener membership predicts that a stock will MOVE, not which way, which is the same "AUC excellent and useless" shape `ml-model-bugs.md` records for `flyer_classifier`. Reproduces this file's standing finding by a new route. **The winners-only number is the trap**: it looks like a strong, multiply-corrected result and is entirely an artifact of selecting on the dependent variable. LOW-DATA (25 dates, just above the 20-date floor) but the both-tails collapse is not marginal. Tenure ("since when") inherits the same limitation — `tf_daily` t=-5.03 etc. says fresh entries MOVE, not that they rise. |
| **exit-target quantile head** (replace `exit_policy.py`'s `MFE_CAPTURE=0.6` haircut with a `GradientBoostingRegressor(loss='quantile')` MFE head) | Time-ordered embargoed holdout, 40k most recent `signal_excursions`, n_test=4,004. **The shipped constant is a median rule and is near-perfectly calibrated as one: `0.6 x pred_MFE` is reached 50.1% of the time (0.1pp off a true median).** Every quantile head is systematically OVER-optimistic -- claimed/actual: a=0.20 80%/74.5%, a=0.30 70%/62.9%, a=0.40 60%/52.2%, a=0.50 50%/41.5% (calibration error 5.5-8.5pp). At a MATCHED hit rate there is no gain: c=0.6 -> 1.37% median target @50.1%; a=0.40 -> 1.35% @52.2%. | **REJECTED — the constant wins.** The a=0.50 head does this constant's exact job 8.5pp worse. Capture/hit curve for any future retune: c=0.4->63.0%, 0.5->56.3%, 0.6->50.1%, 0.7->43.6%, 1.0->29.7%. Do not re-propose a quantile exit head without a new angle (different features, conformal wrapper, or a recalibration layer) — the appeal is real in principle and false on this data. |
| **`mean_reversion_14`** (sign-flipped composite of the 14 negative feature_store factors, standalone long factor) | **RE-RUN DONE 2026-09-26 on the rebuilt RAW columns, and the verdict FLIPPED from "not significant" to significantly NEGATIVE: 67 periods, net excess −0.9374%/period, t=−3.26, 0/6 years positive (every single year negative: 2021 −1.43, 2022 −0.65, 2023 −1.49, 2024 −0.90, 2025 −0.24, 2026 −0.99), 89.6% one-way turnover, 5.38%/yr cost drag, max DD −33.2%.** WAS -> "+0.044%/period, t=+0.64, NOT significant, 2/6 years positive" — that reading was taken through the AF-20260910-18 scaling defect and must not be quoted. **Also found 2026-09-26: the composite's SIGN SET is stale.** Its 14 columns were chosen from the 2026-08-12 Bonferroni sweep, run on the same defective scaled data; graded on raw columns at h=21 three of them are no longer negative — `vwap_dist_pct` **+0.043**, `volume_ratio_20d` **+0.023**, `stoch_d` +0.007 — so the composite shorts a column that now reads positive. Rebuilding it with fresh signs was deliberately NOT done: the lowest-turnover member of the whole family (`fs_atr_pct_inv`, 41.6%) already reads t=−1.78, so a re-signed 89%-turnover blend has no path to positive net. | **significantly NEGATIVE net of costs — do not trade, and do not rebuild.** Turnover is the mechanism: 89.6% one-way per 21d rebalance, independently reproduced at 88.1% by a separate top-50 membership-persistence count. Family closed. |
| **`fs_atr_pct_inv` / `fs_bb_width_inv`** (low-volatility, tested as single columns for the first time — 2026-09-26, via the new `fs_*_inv` harness entries) | `fs_atr_pct_inv`: 67 periods, net excess **−0.7932%/period, t=−1.78**, turnover **41.6%** (the lowest of the whole reversal/low-vol family), 2/6 years positive, CAGR 7.47%, Sharpe 0.67, max DD −18.6%. `fs_bb_width_inv`: 65 periods, −0.5361%/period, t=−1.55, turnover 83.5%, 1/6 years positive. Both have a real, well-powered, out-of-sample POSITIVE rank IC (atr_pct_inv +0.048 @5d on eff 60.6, +0.059 @21d, t=+6.96) — see the 2026-09-26 Snapshot block for why that coexists with negative net excess (median-centred IC vs mean-benchmarked backtest on right-skewed returns). | **NOT significant, and negative in sign — do not trade.** Worth recording precisely because the IC looked good: this is the cleanest example in this file of a factor with genuine, well-powered, leak-checked, out-of-sample rank IC that is still the wrong book to hold. It is also the family's best case — the low-turnover member — so nothing else in the reversal/low-vol family needs re-testing. |
| **`mean_reversion_14`** (as a VETO on `momentum_12_1`'s pool instead — 2026-08-30, re-run same day against the full backfilled 2021-2026 `feature_store` history) | **⚠ STILL MEASURED THROUGH THE AF-20260910-18 DEFECT — the standalone arm above was re-run 2026-09-26, this VETO arm was NOT.** Do not quote it. It is now doubly superseded: the standalone composite it vetoes on is significantly negative on raw data, so a veto built from it is ranking on a signal whose sign set is stale (3 of 14 columns flipped). Its defect-era numbers, for the record only: same-dates paired, 21d +0.27pp/period, paired t=1.50, n=54; 5d -0.01pp/period, t=-0.24, n=230. | **NOT significant, CLOSED, and the re-run is deliberately not owed** — the standalone arm's 2026-09-26 result (t=−3.26, 0/6 years) removes the hypothesis this veto was testing. Do not re-test without a genuinely new angle. |

| **bharat_alpha point-in-time features vs the top/bottom-20 forward movers, BOTH TAILS** (35 features, h=5, 271 NON-OVERLAPPING dates, `bqa movers`) | **31 of 35 would clear a 35-factor Bonferroni on WINNERS-ONLY; 14 of 35 clear on SEPARATION** (winners' mean cross-sectional percentile minus losers'). The winners-only survivors are dominated by volatility/illiquidity detectors that separate the tails by nothing: `atr_pct_14` t=+43.7 winners-only, separation −0.015; `vol_63` t=+43.5, separation −0.033 (both tails sit at the ~0.70 percentile); `vol_21` +41.7; `amihud_21` +28.7; `log_adt_20` −17.5 (both tails BELOW 0.5 — movers are small and illiquid, in both directions). **The asymmetry also runs the other way, which is the part the legacy study could not see: the single strongest directional feature, `close_loc_21` (separation −0.0703, t=−8.90), reads t=−0.60 winners-only** — the naive method discards it. Same for `deliv_pct` (separation **+0.0350, t=+4.56**, winners-only −1.90). Sign of almost every directional separation is NEGATIVE — winners ranked LOWER beforehand on `close_loc_21`, `vwap_dist`, `ret_5`, `rsi_14`, `dist_52w_low` — i.e. short-term mean reversion, reproducing this file's dominant 5d finding by a third independent route. | **Reproduces "screener membership predicts MOVEMENT, not direction" on a completely different feature set, and adds the converse: selecting on the dependent variable does not merely add false positives, it HIDES the true signal.** Directional content is (a) mean reversion — already known to be un-tradeable here, `mean_reversion_14` t=−3.26 net of costs on 89.6% turnover, and the h5 gate reproduced it exactly (gross 0.257%/period vs 0.272% cost) — and (b) **`deliv_pct`, the one directional separator that is neither a volatility detector nor mean-reversion**, independently the strongest ablation group (ΔIC +0.0098, t=6.53, on just 3 features). Delivery is slow-moving, so it does not carry the turnover penalty that kills the rest. **That is where to look next; do not re-run a winners-only version of this study.** Harness is `bqa movers` (`evaluation/movers.py`), negative-controlled in `tests/test_movers.py` — a synthetic pure-volatility detector must light the winners-only statistic and score ~0 separation, and swapping the verdict to the winners-only column makes that test fail. |

- **2026-11-27 - screener bias pins REJECTED (AF-20261126-11), pre-registered replay of `screener_momentum_score`, 54 dates 2026-09-01..11-19.** Primary membership (3-day window): paired rank-IC difference, pinned minus current, -0.0016 (t -1.96); first half -0.0038 (t -3.94), second half +0.0006 (t 0.49), so the harm rule (t <= -2 in either half) fired. Secondary (all open episodes) reads the same way: -0.0005 (t -2.71), first half t -4.88. Neither score has a primary-arm IC to speak of (0.008 current, 0.006 pinned, t < 0.8). Judgement added after the result, not part of the rule: the effect is very small and one-half only; labels that read wrong are not thereby more predictive. Script `research/out/screener-intraday-bias-20261126/replay_pins.py`.

- **2026-11-28 overdue measurements (rules fixed first, `docs/audits/2026-11-28-overdue-measurements-preregistration.md`; nothing changed).** (1) Dropping the 29 one-value-per-date features from a HistGradientBoosting model (not the production ensemble): rank IC difference -0.0008, 58 test dates / 11.6 effective, LOW-DATA (AF-20261008-22). (2) Exit on downgrade vs hold, h=5: +0.05% a trade, t 0.08, 10.2 effective, LOW-DATA (AF-20261117-16). (3) `screener_momentum_score` on dates from 2026-08-31: no edge at 1d (IC -0.008, 58 dates), 5d and 10d LOW-DATA; it does not isolate the 08-29 relabel (AF-20260829-12).

### Not testable — do not spend time here without a genuinely new angle

- **⚠ `fundamentals_history.return_on_equity` DECAYED to 6.1% and the row below does not say so
  (measured 2026-09-18, AF-20260917-07).** Per-as-of-date non-null symbol counts: **1,928/2,229
  (86%) on 2026-07-02 -> 1,443 (65%) 08-03 -> 1,092 (49%) 08-09 -> 476 (21%) 08-16 -> 151 (6.1%)
  from 08-23 onward.** The table stayed fresh daily throughout, so no freshness check fired. The
  cause is upstream and provable in one query rather than by reading the fetcher:
  `fundamentalsSyncService.ts` reads `debtToEquity` and `returnOnEquity` from the SAME
  `financialData` object in the SAME Yahoo response, and d/e still reads 85% -- so parsing and auth
  are fine and the vendor field itself stopped coming back.
  **Do not grade anything on `roe`, `feature_store.roe`, or any percentile rank derived from them
  across this window without filtering on the date.** `institutional_quant_engine.py`,
  `multi_factor_scorer.py` and `quantScoringWorker.ts` all `pct_rank` this column, so from ~08-23
  they have been ranking ~151 names out of ~2,474. **2026-08-23 is a population boundary** in the
  same sense as this file's 2026-08-18 zero-vs-NULL and 2026-08-23 calendar-cutoff boundaries: do
  not pool across it.
  **A clean replacement exists and is now collected, but is NOT yet wired into features.**
  `investsights_fundamentals_history.return_on_equity` measures **Pearson 0.9608 against the
  yfinance value, same fraction scale, ZERO sign flips**, and its fetcher's `--limit 300` cap (the
  real constraint -- not the vendor) was lifted on 2026-09-18 after measuring 1000/1000 symbols in
  129s with zero failures; stored coverage went **287 -> 929 symbols** on one run.
  **Note the near-miss, because it is the reusable part:** the sibling table
  `investsights_factor_scores.roe` is a DIFFERENT ROE definition -- Pearson 0.7727, percent scale,
  outright sign flips -- and was measured first and wrongly reported as "the" investsights ROE.
  Two tables from one vendor, two definitions. `information_schema.columns WHERE column_name
  ILIKE '%roe%'` enumerates all four candidates in a second; do that before concluding no
  alternate exists. Monitored since 2026-09-18 by `fundamentals-history-vendor-field-decay`
  (`dataQualityChecks.ts`), which reads per-field FILL RATES rather than a table timestamp and was
  verified to discriminate: FAIL on ROE 6.1%, pass on debt_to_equity 85.2% / operating_margins
  97.0% / piotroski_f_score 97.3%.

- **Fundamentals, analyst, ownership and earnings factors**: still calendar-constrained, but **re-counted live 2026-09-10 — `fundamentals_history` now holds 56 distinct dates (2026-06-30..2026-09-09) across 2,232 symbols, not the ~30 this line used to claim.** Still only 1-2 independent quarterly observations, so the constraint is unchanged in substance. **A backfill route now exists and is worth costing before waiting another quarter:** `trendlyne_pe_history` holds **4.16M rows back to 2013-12-24**, with **2,997 distinct dates across 1,940 symbols BEFORE `fundamentals_history` even begins** (`trendlyne_pb_history` is comparable at 4.21M rows). `_merge_fundamentals` already does a correct point-in-time `merge_asof`, so the machinery is in place. **The one thing to verify first:** vendor valuation history can be retrospectively restated, which would inject look-ahead into a point-in-time join — check a known historical snapshot against an independent source before building on it. This is the single largest available unblock in this section.
- **FnO / positioning (long/short buildup, short covering)**: built (`mc_stock_futures_oi_fetcher.py` daily plus `nse_fo_bhav_history_fetcher.py` history, `stock_futures_oi_history`, composite-keyed `(source, symbol, date, expiry)`). **[WAS -> "LOW-DATA at 14 dates as of 2026-09-10"; graded since — `basis` and every `oi_*` column no edge by 2026-10-04.]** The pre-registered near-month re-test (one expiry per symbol-date, rollover days excluded) is AF-20261119-09, protocol in `docs/audits/2026-11-19-oi-and-index-contribution-preregistration.md`.
- Of 60 symbol+date tables audited 2026-08-11, only 9 have enough history to test anything at all; the other 35 start around 2026-06-30.
- **REGIME_WEIGHTS re-check, 2026-08-25**: `blend_walkforward.py` re-run across all 46 available sessions — TILT alternative still fails its pre-declared bar (dIC −0.0003). Weights confirmed unchanged. **Live-reverified again 2026-09-10**: `screener`, `cs` AND `smart_money` are all still 0.0 in every one of the five regimes — a validation, not an improvement, do not cite it as one.
- **`technical_signals.date` is TEXT→DATE** (migration `20260825120000`, applied via a manual single-statement rerun after node-pg-migrate's sql-file runner silently executed only the file's first statement). Writers unaffected; `db/schema.postgres.sql` updated so new throwaway test schemas get DATE natively. A migration's ledger row proves execution of *a* statement, not necessarily the one you meant — verify the effect via `information_schema`, never the tool's exit code alone.

- **2026-09-30 — `unified_ranker` 30-day bound on `confluence_signals` reads (AF-20260930-11): measured
  score-neutral on live data.** Cost map (`_compute_cost_map` atr): of 1,840 ranked symbols, 1,716
  have a non-null atr inside the window; the other 124 have **no non-null atr in any older row
  either**, so old and new code both fall back to `cmp*0.02` — identical cost for all 1,840, so no
  `unified_score` moves. Entry-target map: 1,827/1,840 ranked symbols have a row in the window; the 13
  outside (KOTAK, LARSEN, NESTLE, INDUSIND, VODAFONE, BAJAJINSUR, CENTRALBANK, CHOLAFINSV,
  JIOFINANCIAL, LTFH, NIFTYBEES, POLICYBAZAAR, SHINDL) now take trade levels from the rec_log /
  unified_signals tiers instead of >30-day-old confluence levels — geometry only, not score. Also
  measured: `atr` is ~50% NULL, so an unbounded `atr IS NOT NULL ORDER BY computed_at DESC LIMIT 1`
  per symbol walked the full compressed history for every always-NULL symbol.

- **2026-10-08 — the first honest win rate on published signal geometry, computed from real exit
  prices (AF-20261008-08/-10).** Previously impossible: the scheduled `stuck-signal-resolver` wrote
  `status` alone, so 114,749 terminal `unified_signals` rows carried a COMPLETED/FAILED verdict
  with **no `exit_price`, `closed_at` or `exit_reason`** — only 3,700 of ~119,000 (3.2%) had been
  closed by `signal_lifecycle.py`, which stamps all four. The resolver now records the exit it
  already computes, and `data_integrity_repair.py --signal-exit-evidence` back-stamped the rest
  (99.73% of re-derived verdicts matched the stored one, so this recorded evidence rather than
  re-grading; 307 disagreed and were left alone).
  **Measured live over 125,675 closed signals with real exit prices, direction-aware, net of the
  0.30% round trip (`ROUND_TRIP_COST_PCT`):**

      side                          n       win%    avg net ret   target   stop    time
      LONG  (tradeable)        90,653     35.86%     -0.739%      34.0%   62.0%    4.0%
      SHORT (not tradeable)    35,022     47.31%     -0.038%      39.4%   50.0%   10.6%

  - **The tradeable long book wins 35.9% of the time and loses 0.74% per signal after costs.**
    This is the platform's own published stop/target geometry graded on the prices it actually
    exited at — not a factor IC, and not a proxy label.
  - It **independently agrees with the ranker-plan replay** taken the same day (AF-20261008-02:
    −0.62% per plan, 26.5% target / 62.1% stop, over the 4,866 plans `unified_recommendations`
    published). Two different corpora, two different methods, same conclusion — which is the
    reason to believe either.
  - The SHORT side is reported only to show it was being measured; this is a cash-equity
    long-only platform (`unified_ranker.py`'s "longs only"), so those 35,022 rows are not a
    tradeable result.
  - **Not a factor verdict and not date-corrected**: these are overlapping windows across ~4
    months, so no t-statistic is quoted and `factor_edge`'s effective-date gate is not cleared.
    What it does establish is the SHAPE — stops are hit ~1.8x as often as targets on the long
    side — which is a property of the geometry, not an estimate of forward return.

- **2026-10-08 — `unified_signal_outcomes.return_pct` is a LONG-only simulation applied to every
  signal, so 139,579 short-direction rows carry the wrong sign (AF-20261008-10).**
  `outcome_resolver.simulate_exit`'s own docstring reads "Bar-by-bar **long-trade** exit
  simulation", and `_resolve_unified_batch` calls it for every row regardless of direction. A
  Bearish signal has its target BELOW and its stop ABOVE entry, so the long logic reads both
  levels inverted. Measured live:

      signal_type  outcome      n         avg return_pct
      Bullish      STOP_LOSS   32,253        -5.866     <- correct for a stopped-out long
      Bearish      STOP_LOSS  115,731        +4.427     <- a LOSS recorded as a +4.4% gain
      Bearish      WIN          3,571        +7.405

  `return_pct` tracks the raw price move in every bucket (±0.3pp), confirming no direction
  adjustment and no cost netting anywhere in the column.
  **Blast radius is contained and that is why this is a finding rather than an incident:** grep
  across `.ts`/`.py` finds no trainer, scorer, ranker or report reading this table — the only
  references are two `dataQualityChecks.ts` checks and the ontology bindings. `ml_ensemble.py`
  trains on `signal_outcomes`, a different table. So this is a corrupt measurement store, not a
  live decision input. **Fixed and re-graded the same day:** `simulate_exit(direction=...)` mirrors the short side and
  `_resolve_unified_batch` derives direction from geometry (target < stop). After the `ml-api` restart the whole
  table was re-graded; live: Bearish STOP_LOSS avg `return_pct` +3.05/+4.4 -> **-5.25** (Bullish -5.87), short-geometry
  rows h1 +0.07 / h5 +1.49 / h15 +2.63 (were ~+5.0). Rows are still gross of the 0.30% cost beyond `net_return_pct`'s
  own netting and overlapping across horizons, so quote the `unified_signals` exit-price table above for win rates.

- **2026-10-08 — `unified_ranker` tier-3 geometry bound + the price-sanity gate (AF-20261008-01):
  measured score-neutral, label-affecting on 2.8% of published Buys.** `_get_entry_targets`'s third
  geometry tier (`unified_signals`) was the only one with neither a 30-day window nor a status
  filter, and no tier compared its levels against the current price. **No score, weight, threshold
  or engine input is touched** — `plan_is_current` reads only the plan's own stop and target, so
  there is nothing calibrated here and `unified_score` cannot move. What changes is the
  CLASSIFICATION of rows whose plan is dead, via the existing `actionable_without_plan_veto`
  (Buy → Hold).
  Measured live on the published 2026-10-08 grid (read-only replay of the old and new SQL plus the
  real `plan_is_current`, `scratchpad/verify_af01.py`):
  - tier-3 eligible symbols **2,438 → 1,123** (1,315 dropped). Of the 96,440 long-type
    `unified_signals` rows previously eligible to supply geometry, only **7,160 were ACTIVE**
    (48,601 FAILED / 27,752 COMPLETED / 10,954 EXPIRED / 9,133 INVALIDATED_CONFLICT).
  - **9 of 316** Buy/Strong Buy rows with a plan lose it and become Hold (**2.8%**); 307 unchanged
    (confluence 228, rec_log 34, unified_signals 43).
  - 7 lost to the status/date bound, all tier 3: PYRAMID, ZSARACOM, MODINATUR, CAPITALSFB
    (**Strong Buy, score 94.52**), NAHARSPING, PARKHOSPS, TINNARUBR.
  - 2 lost to the price gate, both tier 2 (rec_log): SURAKSHA close 321.70 vs stop 328.21,
    UNOMINDA close 1,104.80 vs stop 1,116.36 — both already through their own stop.
  - The worst pre-fix case, MODINATUR: published Buy, zone 387.44-395.26 / stop 362.93 / target
    438.71, every number copied from a 2026-08-07 `AI` signal whose status was already **FAILED**,
    while the stock closed at **299.60**.
  **2.8% is the honest size of this and it is not an edge claim**: whether those 9 rows would have
  lost money is a different question, and the plan-outcome panel that could answer it does not exist
  yet (AF-20261008-02). The gate is justified by arithmetic, not by a backtest — a plan whose stop
  the market has already closed through is not available at the price it quotes.
  **Deliberately NOT changed here:** how far the last close may drift from the entry ZONE while
  still inside stop..target. That is a threshold and needs the measurement in AF-20261008-02; live,
  21% of confluence-tier Buys close outside their own ±0.25-ATR zone at a mean drift of 0.39%, which
  is the zone being narrow, not the plan being stale.

- **2026-10-04 re-grade batch (`factor_edge`, open-entry panels, persisted to `factor_edge_history`, run_at 2026-10-04T20:28-20:29).
  Supersedes the 2026-09-26 `basis` reading above — `basis` is NO LONGER `USABLE`.**
  - `basis` 1d on the 25-date panel (eff 25.0): rank_IC **+0.064**, AUC 0.532, top-50 excess +0.129%, t_eff 1.84 → verdict **`no edge`**. The
    2026-09-26 `+0.1355 / USABLE` (22 dates) decayed as the panel grew; `+0.139 / 0.565` (17 dates) was the small-sample peak. `basis` 5d +0.004
    (21 dates, eff 4.2) is a median-beater (+IC, top-50 loses to the universe mean). **Do not cite basis as the platform's one usable factor.**
    `oi_change`/`oi_pct_change`/`oi_pcr`/`rollover_pct` 1d are all `no edge`. (A basis cost-adjusted test, AF-20261003-05, is lower priority now.)
  - Engines, 37-date panel (2026-08-10..10-05), every horizon still `LOW-DATA` (eff 0.8-6.2): `unified_score` 5d IC +0.047 / t 2.03; `confluence_score`
    the strongest (21d +0.143 but eff 0.8); `technical_score` and `dl_score` ~0 and `technical_score` 10d/21d are median-beaters; `ml_score` ~0.
    Nothing here clears the eff-date gate, so none is evidence of edge — the positive ICs are the same overlapping-window inflation as factor_edge
    Overlap Correction.
  - `ext_t80_tech_score` 5d +0.053 / 10d +0.087 / 21d +0.153, 51 dates but eff 10.2 / 4.6 / 1.7 → `LOW-DATA`; promising and unproven.
  - `screener_momentum_score` post-reclass (since 2026-08-31, 21 dates) 1d IC **-0.023**, AUC 0.486 → `no edge`, negative sign.
  - Analyst revision trio is still at 18 dates (< `MIN_DATES_RELIABLE`=20): not gradeable before ~2026-10-08. **GRADED 2026-10-26: no edge** (see the analyst bullet under Populations).

- **2026-10-05 — `signal_type_priors` 15% blend REMOVED from `scoring_engine.py` (AF-20261001-47).** Test: for each technical signal type with >=100 graded outcomes since 2026-08-15, rank-correlate its stored Beta posterior mean with the mean realized `return_pct`. h5: 10 types, prior range 0.51-0.75, Spearman +0.236 (p=0.51) mean / +0.382 (p=0.28) median; h15: 9 types, -0.200 (p=0.61) / -0.433 (p=0.24). No relationship and the sign flips between horizons; the top-prior type (PCR_EXTREME, 0.67) realizes -1.64% (h5) / -4.02% (h15). The posteriors have counts in the 10^5 (EMA_BULL_STACK 223,120/161,168), so they shrink nothing - they are each type's frozen win rate under the path-barrier label, which this file records as a volatility detector. `SIGNAL_TYPE_PRIOR_WEIGHT = 0.0`; guarded by `test_scoring_signal_type_prior_blend_off.py`. This is a removal of an uninformative input, not a reweighting toward an edge.
- **2026-10-05 — technical outcomes are overwhelmingly universe-wide labels, not trades (AF-20261001-13).** Since 2026-09-01, of graded h5 `technical` outcomes 36,506 carry signal_score 0-1 (no setup), 2,475 score 2-4, and **none reach 5** (the scan's actionable bar); avg return -1.26% / -0.76% for those buckets (median -1.89% / -1.40%). The 21,374-STOP_LOSS-vs-3,241-WIN September figure is the market's own drift over a down tape applied to every symbol, not signal skill. Score 2-4 beats 0-1 by ~0.5pp at both horizons (monotone but both negative in absolute terms; excess vs the universe not yet computed). Trade-performance statistics must filter to published setups (score >= 2 with levels); the universe-wide rows remain a calibration/benchmark dataset and feed the RL gate, which is a trend-negative filter in practice (it is why RELIANCE/TCS/INFY are absent from the latest ranking).

- **2026-10-05 — AF-20261003-08 experiments 1 and 10 RUN (experiment 6 calendar-blocked; 3 and 8 not yet built).**
  - **Experiment 1 — does the mean-reversion arm depend on regime? Harness: `factor_backtest.py --by-regime` (new).** Regimes are rule-based and point-in-time (Nifty close vs its 200-session mean x 20d realised vol vs its trailing-252 median; first 199 sessions unlabelled), NOT the stored `market_regimes`, because 681 of its 729 rows were written by one 2026-08-09 backfill from an HMM fitted on the full history - conditioning a historical result on those labels leaks the future. Periods are disjoint, so each regime's `periods` is an honest N. `mean_reversion_14`, top-50, 25bps/side, 2021-01-01..: **21-session cadence** (67 periods, net excess -0.836%/period, t=-2.95, 1/6 years positive): UP-LV 24 periods -0.891% t=-2.56; UP-HV 18, -1.413% t=-2.02; DOWN-HV 11, +0.321% t=+0.51 (LOW-DATA); DOWN-LV 4, LOW-DATA. **5-session cadence** (283 periods, -0.425%/period, t=-6.58, 0/6 years positive, 18.9%/yr cost drag): UP-LV 101, -0.411% t=-4.15; UP-HV 78, -0.508% t=-3.73; DOWN-HV 45, -0.022% t=-0.13; DOWN-LV 21, -0.337% t=-1.86. **Verdict: no regime rescues the long-only reversal book.** It is significantly negative in both UP regimes at both cadences and merely break-even (no edge, wide error bars) in the one regime where reversal is plausible - a high-volatility sell-off. That regime has only 45 five-session periods, so a conditional "buy reversals only in DOWN-HV" idea is unproven and, at ~75% one-way turnover, would still have to clear costs it does not clear today. Family stays closed; revisit only DOWN-HV as a conditioning variable if its periods reach ~100.
  - **Experiment 10 — duplicate-information census** (mean per-date cross-sectional Spearman, last 30 `technical_signals` dates joined to `feature_store`, 196 numeric columns with >=60% coverage): **effective independent columns = 16 of 196** (participation ratio; 67 components for 90% of variance); 91 pairs have |rho|>=0.95, 228 have >=0.80, 1,062 of 19,110 have >=0.50; 17 redundancy clusters at |rho|>=0.90 cover 67 columns (largest 12, 12, 8). Within-group mean |rho|: `ext_*` 0.22 (vendor columns are mostly independent of each other, apart from the exact duplicates below), `dvm_*` 0.21, `screener_*` 0.34. Exact duplicates found: `ext_t80_financial_pts` = `ext_mojo_financial_pts` (29,219/29,219 rows; known - MarketsMojo reissues Trading80, AF-20260906-06), `ext_is_overall_score` ~ `ext_is_percentile_rank` (monotone), `stoch_k` ~ `williams_r` (algebraic), `ts.mc_ma200_dist_pct` = `fs.dist_sma200_pct`, `ts.rs_rank_21d` = `fs.ret_21d`'s rank, and the price-level family (`cmp`, `sma*`, `ema*`, `bb_*`) which are rank-identical by construction. **New defect found: `technical_signals.pcr_vol` == `pcr_oi` on 35,887/35,887 recent rows** - it was filled from `stock_options_oi.market_pcr`, which equals `pcr` (3,620/3,620) because that source has no volume ratio; fixed to NULL (AF-20261005-07). **Consequence for modelling:** the feature matrix carries ~16 independent signals, so adding another correlated vendor column is near-free noise; a model's apparent breadth is mostly the same few ideas (price level, momentum, volatility, valuation, flows).
  - **Experiment 6 (index PCR / F&O state as a conditioner) is calendar-blocked:** index PCR history starts 2026-06-30 (73 sessions) against a 2021 backtest window; it cannot condition older periods. At 5-session cadence ~20 periods exist around 2026-11-20. **Experiments 3 (capitulation x mean-reversion overlap) and 8 (sector RS incremental IC)** need a name-level join / a sector-RS series that are not built; not improvised.

- **2026-10-06 — FROZEN FORWARD TEST and selective-accuracy report started (`forward_test_report.py`, AF-20261006-03).** Protocol hash `13210b4e2c3ae688`, frozen in `app_settings['forward_test_protocol']` on 2026-10-06 (the script exits 2 on drift; change a rule only by starting a new protocol version). Rules: calls = each symbol's LATEST `unified_recommendations_history` row published before the entry open (pre-09:15 IST publications enter that morning); entry next session open, exit N sessions later at the open; horizons 5/10/21; ranked names with >= Rs 1cr trailing-20d ADT; per-date 1/99 winsorised forward returns; 25 bps per side charged to every call; benchmark = equal-weight mean of the same universe on the same dates; coverage tiers top 1/2/5/10/25/50/100% by `unified_score` plus the calls as published (Buy/Strong Buy); uncertainty = dates/h independent windows, LOW-DATA below `MIN_DATES_RELIABLE`. A "hit" is a call that beat the universe mean AFTER costs; `lift` is hit rate minus a random pick's hit rate (right-skewed returns put chance near 38%, not 50%). Runs nightly as the last step of `ml-daily-ops`; snapshot in `app_settings['forward_test_report']`, watched by `forward-test-report-freshness`. **No call dated on or after 2026-10-06 has a closed window yet; nothing here is evidence.** When it can speak: 5d reaches 20 independent windows at ~100 sessions (about late Feb 2027), 10d at ~200 (mid 2027), 21d at ~420 (2028) - so judge the ranker on the 5d horizon first and do not wait for 21d.
  **Retrospective block (informational, NOT the forward test; since 2026-09-01, 22 sessions, 42,347 calls, every row LOW-DATA, eff 3.4 / 1.2 / 0.0):** 5d, top 5% (63 calls/day): hit 0.462 vs random-pick 0.382, lift +0.080 +-0.071, net excess +0.10%/period (t_eff 0.29); top 1%: hit 0.448, lift +0.066, excess +0.00%; as-published Buy/Strong Buy (171 calls/day): hit 0.451, lift +0.069 +-0.037, excess -0.04%. 10d top 1%: hit 0.519, lift +0.136, excess +1.10% (eff 1.2, anecdote). Reading: the top of the ranking picks winners more often than chance (lift +0.07 to +0.14) but the margin is about what 50 bps of round-trip cost absorbs at 5d; holding everything returns exactly -cost by construction. Consistent with the ranker's IC ~0.05 and with `factor_edge`'s LOW-DATA verdicts; it moves nothing until the windows accumulate.

- **2026-10-08 — the plan geometry is a null lever: moving the intraday target, or rescaling the swing
  and positional stops and targets, changes the hit rate but not the net return (AF-20261008-03/-04).**
  Both replays are cost-aware (0.30% round trip), stop-first when one bar touches both, and were first
  checked against stored outcomes: `intraday_target_replay.py` reproduces LONG target 5.5% / stop 14.5%
  against the stored 5.6% / 14.2%.
  - **Intraday, 13,168 LONG / 2,165 SHORT trades (2026-07-17..10-07).** `intraday_ranker` uses 1.0 daily-ATR
    target and 0.6 stop (the ledger's earlier "2.5 / 1.5" was wrong). Target at x1.0 / x0.75 / x0.5 / x0.25 of
    its distance: hit 5.5 / 10.4 / 20.8 / 42.8%, net **-0.407 / -0.406 / -0.407 / -0.452%** (LONG);
    SHORT -0.449 / -0.445 / -0.456 / -0.503%. A nearer target wins more often and earns less per win, so
    expectancy does not move. The loss comes from the entries and the cost.
  - **Swing / positional plans (`plan_outcome_report.py`, 2026-08-01.., overlapping, no ADT floor).**
    SWING net -0.595% as published; stop and target x0.866 -0.619, x0.75 -0.585, x1.25 -0.594, target x0.5
    -0.556. POSITIONAL -0.634% as published; x0.866 (what aligning HOLDING_SESSIONS 20 -> 15 would do) -0.643,
    x0.75 -0.685, x1.25 -0.521 (n=665). Every variant sits between -0.52% and -0.69%.
  - **Consequence.** No stop or target multiple, and not the 20-vs-15 session mismatch, has evidence behind
    changing it; none was changed. Both are shapes on overlapping dates and are not edge claims. The only
    thing the replays do show is that a Buy plan loses roughly 0.6% net per plan at every geometry tried, which
    is `unified_score`'s standing verdict seen through the trade plan.

- **2026-10-08 — end-to-end expert review, retrospective on the published ranking (LOW-DATA; the frozen forward test still has no closed window).**
  Source `unified_recommendations_history`, 40 sessions 2026-08-10..10-07 (all of it a falling tape: Nifty 24,571 -> 22,603, -8%; regimes BEAR 6 / HIGH_VOL 6 / SIDEWAYS 31 dates), each symbol's latest call
  published before the entry open, next-session OPEN entry, per-date 1/99 winsorised forward returns, benchmark the equal-weight mean of the same liquid set. Scripts: `retro_scorecard.py`,
  `beta_check.py`, `engine_ablation.py` (review scratchpad, reuse `forward_test_report` helpers; PROTOCOL untouched).
  - **Rank IC of `unified_score`, mean per date:** Rs1cr 5d +0.058 (35 dates, 7 non-overlapping windows) / 10d +0.084 (31, 4); **Rs10cr 5d +0.052 / 10d +0.069**; **Rs50cr 5d +0.043 / 10d +0.051 / 21d +0.010 (20 dates, 1 window)**. Non-overlapping subsamples read higher
    (Rs10cr 5d +0.066, t 3.66 on 7 windows) but 7 windows in one down-tape is a sample of one regime, not power: **the binding limit is regime coverage, not statistical power**.
  - **Top-decile net excess vs the universe mean, 5d, Rs10cr:** +0.15%/period at 0.30% round trip (+0.31% non-overlapping, t 1.84, n=7), **-0.05% at the frozen 25 bps/side**; hit rate 45.7% vs a random pick's 40.4% (lift +5pp).
    Published Buy/Strong Buy set (~100 names/date): +0.13% at 0.30%, -0.07% at 0.50%. 21d has one independent window and says nothing.
  - **It is not a liquidity, volatility or momentum artifact, but it IS partly a low-beta tilt.** corr(score, log ADT) +0.17, corr(score, 5d momentum) +0.15, corr(score, beta) -0.16. IC after residualising on ADT/ATR/5d-momentum
    +0.056 (raw +0.052); after residualising on 60d beta **+0.043 @5d, +0.054 @10d** (raw +0.052/+0.069). In a bull tape the tilt would work against it; no bull-tape sample exists.
  - **Engine ablation (ranks normalised per publication like `_normalize_to_100`, current REGIME_WEIGHTS, Rs10cr, 35/31 dates):** confluence alone IC +0.094 @5d / +0.135 @10d; breakout +0.056 / +0.091; technical +0.032 / +0.022; **ml +0.016 / +0.032**.
    Re-blend of the 4 weighted engines +0.085 / +0.119; **dropping confluence +0.049 / +0.065 (it carries the ranker); dropping ml +0.093 / +0.127 (ml adds nothing); dropping technical +0.087 / +0.131.**
    `ml` raw cross-sectional sd is 5.1 points on 0-100 (barely above the 3.0 dispersion override) yet percentile normalisation hands it a full 0.18-0.27 influence share on an IC of +0.016.
    Pairwise engine Spearman 0.05-0.37 (ml-confluence 0.35, confluence-breakout 0.37), so they are not redundant; they are mostly noise except confluence.
  - **The published score is worse than its own blend:** published `unified_score` IC +0.052 / +0.069 against +0.085 / +0.119 for the re-blend (Spearman between them only ~0.5). Approximating the overlays: high-vol veto (x0.7 on the top-20% 20d vol) -> +0.0725 / +0.0949
    (**-0.013 / -0.024**; the vol rank itself has IC +0.043 / +0.086 in this window, the opposite of the 4.5-year monthly result that justifies the veto, so one down-tape window does not overturn it); quality gate (latest `stock_fundamentals`
    piotroski/ROE as stand-in) **+0.003** (helps slightly; 43% of liquid names get x0.85); the remainder (red-flag veto x0.5 on ~17% of liquid names, factor-crowding x0.9, thin-coverage/plan vetoes) is unreplayed. **EVIDENCE: do not change any overlay on this window;**
    the forward-test shadow arms (re-blend, re-blend+vol-veto vs published) are the arbiter.
  - **Calibration:** `technical_signals.calibrated_win_probability` mean 0.51 vs realised decisive-WIN rate 0.32 (5d, n=19,864, signals since 2026-08-20; 15d 0.51 vs 0.30, n=13,128); **Brier 0.2524 vs 0.2191 for the constant base rate** (raw 0.2497; 15d 0.2547 vs 0.2107).
    Bins are monotone (decisive win 0.28 -> 0.33 -> 0.40 -> 0.53 across predicted 0.48 -> 0.51 -> 0.67 -> 0.70, mean return still -0.17% in the best bin), so it ranks weakly (corr 0.085) but it is NOT a probability; call it a rank everywhere it is shown.
  - **Realised plan outcomes (absolute, not excess, in a falling tape):** closed BUY plans, 15-session: Jun +1.69% net (n=3,908), Jul +0.32% (16,914), Aug -0.50% (32,207), Sep **-2.38% net, 68% stopped** (18,848). Intraday (`intraday_recommendation_outcomes`, 47 sessions): LONG avg -0.47/-0.57/-0.69/-0.86% per signal by month, SHORT -0.64..-0.70%, win ~21-25%.
    The Aug-Sep `technical_scan` h5 rows have no target and almost no stop (known, AF-20261001-10/-56) and are 99% time exits; exclude them from any plan statistic.
  - **Survivorship (price panel), measured:** `stock_ohlcv` holds 2,428 symbols, only 23 stopped trading after 2025-01 and 1 before 2025; `nse_universe_history` holds 973 EQ-series symbols absent from it (399 ended before 2026-09-01, 198 with ADT >= Rs10cr), **but most of the "ended" names are RENAMES, not delistings** (10 of 12 sampled held-then-gone names reappear under a new ticker: TWL->TITAGARH, LSIL->LLOYDSENGG, GET&D->GVT&D, IIFLSEC->IIFLCAPS...), so the real delisting count is far below 399.
    Re-run of the three closest-to-survivor price factors on the existing panel vs a survivorship-reduced panel (bhavcopy union, renames de-duplicated, ended names closed at last close), identical settings (21-session non-overlapping, next-open, Rs10cr floor, 25 bps/side, 55-66 periods 2021-2026): `momentum_12_1` top-10 +0.62% (t 1.38) -> +0.74% (t 1.60), top-50 +0.50% (t 1.19) -> +0.59% (t 1.41), harness check reproduces the recorded +0.7892% / t 1.61; `low_vol` top-10 -0.73% (t -1.94) -> -0.64% (t -1.53), top-50 -0.46% -> -0.44%; `reversal_21d` top-10 -0.65% (t -2.20) -> -0.75% (t -2.44), top-50 -0.60% -> -0.59%.
    **No verdict changes** (momentum still not significant, low-vol and reversal still negative); adding the gone names moves the numbers by 0.1pp per period or less. [Likely: the agent's written report was cut off by a rate limit; these figures are from its logs, with the rename-continuity question only spot-checked.]

- **2026-10-09 — multi-regime replay of the part of the ranker that CAN be reconstructed (2021-2026; LOW-DATA only where stated; AF-20261008-29).**
  Panel: bhavcopy (`nse_universe_history`, incl. delivery %) unioned with `stock_ohlcv`, survivorship-reduced (132 duplicate renames removed, 1,084 bhavcopy-only names kept, 8,789 `is_suspect` bars and the thin 2026-02-01 special session dropped, 243 bad bars flagged): 3,058,836 rows, 3,491 symbols, 1,431 sessions. Next-session OPEN entry, per-date winsorised, non-overlapping windows, regime = NIFTY50 close vs its 200-session mean. Harness check: `factor_backtest` momentum_12_1 at Rs1cr/25 bps reproduces +0.7889%/period, t 1.61, 55 periods (the recorded +0.7892% came from a panel that still held index tickers); random control IC -0.002, excess = minus the cost. Scripts: `h_build_panel.py`, `h_analyze.py`, `h_summarize.py` (review scratchpad).
  - **The published IC looks mostly like a product of its window.** A price-only rebuild of the ranker (price part of confluence + a technical-pattern count) reads IC +0.073 in the published window (vs +0.052 published) but **+0.003..+0.014 at 5d over 2022-2026 (t <= 1.1)**: +0.025 when NIFTY is above its 200-day mean, negative below it; at 21d in drawdowns -0.090 (t -2.8, 7 windows, LOW-DATA).
  - **Low beta is a bet on market direction, not an edge.** By the forward regime its IC is ~0 everywhere; split by what NIFTY did over the holding window it is +0.072 (t 6.5) when the market fell and -0.050 (t -4.4) when it rose (diagnostic only: the split uses the outcome). 70% of 2026's 5-day windows fell vs 35-48% in earlier years.
  - **Delivery:** the 5d-minus-20d delivery TREND is the only input positive in every regime, in both market directions and in all 6 years (IC +0.019, t 5.4) but its top-decile book still loses -0.27%/period after costs; the delivery LEVEL is defensive (+0.094 in falling windows, -0.019 in rising).
  - **Vol overlay (x0.7 on the top-20% 20d vol):** a small consistent plus over 2021-2026, IC +0.008 (t 3.9), positive in both regimes and every year; the -0.013 seen in the 40-session window was the falling-tape exception. Not significant net of cost. Keep it.
  - **Combination:** equal-weight mix with signs fixed on the first half only: out-of-sample IC +0.050 (t 5.4) at 5d / Rs10cr, positive in every regime, top decile -0.16%/period net **WAS charged the full 0.30% round trip on every rebalance; on actual turnover (54% one-way per 5 sessions) it is -0.022% (t -0.38), i.e. about zero (corrected 2026-10-09 by the lever study below)**; at 21d / Rs50cr ~0.
  - **Cannot be reconstructed (untested across regimes):** screener engine, `win_probability`/dl/breakout/cs models, confluence's fundamentals and composite-rank term, PCR/news/learned weights, the red-flag/quality/crowding overlays.
  - **Verdict:** the rebuildable part has no edge that holds across regimes; simple price and delivery inputs reach IC ~0.05 in any regime but not after costs. Keep "unproven, regime-dependent" until the forward test covers a rising market.

- **2026-10-09 — do structural levers turn the rebuildable combination's IC of ~+0.05 into a net edge? No (AF-20261008-31; 58 variants tried, Bonferroni |t| 3.33; none reaches t 2 out-of-sample).**
  Same 2021-2026 replay panel and signal as above (equal-weight price+delivery combination, signs fixed on the first half, evaluated second half and full sample), next-open entry, Rs10cr and Rs50cr floors, 0.30% round trip charged on ACTUAL turnover, non-overlapping windows. Harness check: `factor_backtest.py --factor momentum_12_1` reproduces +0.7889%/period t 1.61 (55 periods).
  - **Baseline:** net -0.022%/period (t -0.38) once cost is charged on actual turnover (54% one-way per 5 sessions), not the full round trip per rebalance. Scripts: `e_levers.py`, report `audit_E_levers.md` (review scratchpad).
  - **Rank buffer (enter top 10%, exit below top 30%):** turnover 0.54 -> 0.17, cost 0.16% -> 0.05% per period; best net +0.005% (out-of-sample t <= 0.3). Worth adopting as an EXECUTION rule (it cuts cost without hurting) but it creates no edge.
  - **Longer holding:** the signal still predicts (IC +0.048 / +0.047 / +0.046 at 5 / 10 / 21 sessions) but net excess does not improve; at Rs50cr it falls to about -0.26%.
  - **Beta hedge:** hedged book +0.10%/period, but hedging the plain equal-weight universe gives +0.17%: the positive number is the small/mid-cap premium over NIFTY, not selection skill. Hypothesis not supported.
  - **Liquidity weighting / capacity:** capacity at 2% of daily traded value is ~Rs17cr at the Rs10cr floor and ~Rs42cr at Rs50cr (Rs26-60cr with a buffer); weighting by traded value lifts it to ~Rs260-350cr but loses -0.07..-0.44% because the signal lives in the smaller names.
  - **Best-of combination (first-half winner: 21-session holding + 40% buffer + hedge):** second half +0.30% (t 0.38) at Rs10cr, +0.20% (t 0.32) at Rs50cr, negative in bull markets, below simply hedging the universe.
  - **By regime:** weakly defensive (negative in bull, positive in sideways/bear, nothing significant); no calendar year has |t| above 1.4. Selection rank vs same-day return -0.086 (Rs10cr) / -0.214 (Rs50cr) by construction (the signal includes short-term reversal to that day's close, entry is the next open); vs the overnight gap -0.02 / -0.06.
  - **Conclusion [Likely]:** the limit is signal strength, not cost structure: an IC of +0.05 gives a +0.03..+0.15% gross spread per period, about the size of any realistic cost.

- **2026-10-09 — PRE-REGISTERED hypotheses for the backfilled data (written BEFORE any of it was analysed; AF-20261008-33).**
  Data: `nse_results_filings` (broadcast timestamps from 2021), `stock_option_features_history` (2021-01..2024-07), `nse_shareholding_history`, `nse_pit_disclosures` (to 2026-05). Universe: ADT >= Rs10cr primary, Rs50cr secondary. Entry next-session OPEN after the knowable time (filing broadcast / bhavcopy day), non-overlapping windows, 0.30% round trip charged on actual turnover, per-date winsorised, benchmark equal-weight mean of the eligible set, survivorship-reduced panel (`h_panel.parquet`), regimes by NIFTY50 vs its 200-session mean.
  Primary tests (5, so the Bonferroni bar is two-sided |t| >= 2.58 at alpha 0.01; everything else is descriptive):
  - **H1** PIT revenue growth YoY (latest filing known at the decision date, not the period end): positive rank IC at 21 sessions.
  - **H2** PIT PAT growth YoY: positive rank IC at 21 sessions.
  - **H3** PIT Piotroski F-score: positive rank IC at 21 sessions.
  - **H4** ATM implied volatility minus trailing 20-day realised volatility (options history): NEGATIVE rank IC at 5 sessions (rich option premium predicts lower returns).
  - **H5** put-call skew `skew_95_105` (OTM put IV minus OTM call IV): NEGATIVE rank IC at 5 sessions (downside demand predicts lower returns).
  Not tested as primary (descriptive only, no verdict): promoter-holding change and pledge from the shareholding history, insider PIT net buying (its source stops serving data after 2026-05-02), put-call ratio, straddle size. A hypothesis that fails the bar is recorded as failed here; none is re-run with a different construction to rescue it.

- **2026-10-09 — intraday news event study on exchange-timestamped announcements (AF-20261008-34; ~40 sessions, LOW-DATA outside the primary test).**
  Events: NSE/BSE announcements in market hours on liquid names since 2026-08-12, classified by transparent keyword rules, abnormal return vs NIFTY50 intraday from 15-minute bars (`intraday_ohlcv`; 12 events dropped for a price-scale mismatch against daily prices). Scripts `n_event_study.py`, `n_analyze.py`, `n_quality.py`, `n_probe.py` (review scratchpad), report `audit_N_news_coverage_event_study.md`.
  - **Pre-stated primary test FAILED:** results + order wins, long, entry 30 minutes after exchange publication, exit at the close, ADT >= Rs10cr: gross -0.02% (t -0.19, 221 events over 64 dates, hit 46%); net of 0.30% round trip -0.32% (t -2.92). At ADT >= Rs50cr gross +0.04% (t 0.33), net -0.26%. The bar was |t| >= 2.58.
  - **Announcements DO move prices, but the reaction is over in ~15 minutes:** order wins +0.76% abnormal (t 6.19, 52 dates, 77% positive) in the 15-minute bar containing publication, only +0.01% left from a 30-minute entry to the close; results +0.19% in that bar then ~0. Following the first reaction loses (results -0.36%, t -2.39; order wins -0.19%; acquisitions -0.23%): leans toward reversal. [Likely, descriptive]
  - **Sentiment adds nothing:** only 11.6% of exchange events have |score| >= 0.2; sentiment-signed returns after entry -0.04% (t -0.65).
  - **We could not enter faster anyway:** the NSE feed is polled every 15 minutes with a median 13-minute lag.
  - **Coverage:** the NSE API `/api/corporate-announcements` is NOT ingested (a single GET with only `User-Agent: Mozilla/5.0` returned 200 with native symbol, exchange timestamp and date-range history); the RSS we use drops ~35% of filings (company name does not map to a symbol), has no history before 2026-08-12 and relies on title parsing. `NSE Financial Results` RSS has 3 rows ever; BSE rows arrive ~92 days late (cause not found). ET Top Stories and FT entity tagging is 4% / 3%. 12.7% of symbol-links are the same story from another source within 30 minutes. NSE item timestamps are the exchange's own (95.9% agree within 5 minutes where the URL carries one).
  - **Conclusion:** intraday news is not capturable by this platform; the more plausible edge is multi-day drift after results, which needs a surprise measure (XBRL from `nse_results_filings` plus consensus) and the Q2 season (roughly 2026-10-10 to 11-14) as the pre-registered next test.

- **2026-10-10 — RESULTS of the pre-registered tests on the backfilled data (AF-20261008-33; bar |t| >= 2.58, definitions fixed before any result was seen).**
  Harness check reproduced momentum_12_1 +0.7889%/period t 1.61; random control IC -0.009. Next-open entry after the knowable time (63.6% of results are broadcast after 15:30 IST and count as next-session events), non-overlapping windows, 0.30% on actual turnover, survivorship-reduced panel. Scripts `p_tests.py`, `p_diag.py`; report `audit_P_preregistered_tests.md` (review scratchpad).
  | Test | Windows | Mean IC | t | Net spread/period | Verdict |
  |---|---|---|---|---|---|
  | H1 PIT revenue growth, Rs10cr, 21 sessions | 48 | +0.030 | 2.45 | +0.89% | **FAIL** (t just under the bar; stays failed) |
  | H2 PIT PAT growth, Rs10cr, 21 sessions | 48 | +0.034 | 2.77 | +1.03% | **PASS, marginal** |
  | H3 PIT Piotroski | - | - | - | - | **UNTESTABLE** (the dalalos table lacks assets, cash flow, debt, current ratio, gross margin and shares: 7 of 9 components cannot be built; every vendor F-score source starts in 2025/2026) |
  | H4 ATM IV minus RV20, F&O, 5 sessions | 162 | -0.042 | -4.68 | +0.10% (t 1.0) | **PASS 2021-2024 only; NOT CONFIRMED 2024-07..2026-12 (IC -0.017, t -1.55, AF-20261220-14); not tradeable** (net spread ~0 after costs) |
  | H5 skew_95_105, F&O, 5 sessions | 162 | +0.024 | +2.88 | -0.49% | **FAIL, wrong sign** (predicted negative) |
  - **H2 detail:** above NIFTY's 200-session mean +0.040 (t 3.0, 38 windows); below it +0.013 (10 windows, LOW-DATA); 4 of 5 years positive (2025 negative on 3 windows); at Rs50cr t 1.79. PAT growth correlates +0.25 with the announcement-day return, but the label leaves that reaction out, so H2 measures the drift AFTER it.
  - **H4 detail:** the predicted sign in every year 2021-2024; same-name controls: random -0.009, momentum +0.031, low-vol -0.013; with realised volatility and the 5-day return removed it is -0.034 (t -3.3); about 0 below the 200-session mean (21 windows). F&O universe only (208 names).
  - **Coverage and caveats:** 82.2% of 26,969 quarterly values dated by an exact filing match, 1.4% by an any-type fallback, 16.3% dropped as undated; only 4 names that later stopped trading are in the fundamentals (2.8% of the Rs10cr universe); dalalos values may be restated rather than first-reported. Leak checks: mean |corr| with same-day return 0.06-0.11 (limit 0.2).
  - **Descriptive only (no verdict):** put-call ratio IC +0.010 (its book loses 0.36% net); straddle size IC -0.019; promoter-holding change IC +0.003 (+0.013 at Rs50cr); insider net buying IC -0.014; pledge has no point-in-time history.
  - **Honest reading:** 1 of 5 passes the corrected bar with a thin margin and one regime split; the fundamental-growth drift is consistent with the earlier 5-day growth IC of +0.07..+0.11 (one results season, AF-20261001) and with a real post-announcement drift, but it is a LEAD, not an edge.

- **2026-10-10 — PRE-REGISTERED out-of-sample confirmation of H2 (written BEFORE it was run; AF-20261008-35).**
  Single hypothesis, so the bar is one-sided t >= 1.65 (alpha 0.05): same definition as H2 (PIT PAT growth YoY, knowable at `broadcast_ts` of the matching filing, next-session open entry, 21 sessions, Rs10cr, non-overlapping, 0.30% on actual turnover) on filings broadcast on or after 2025-02-14 only (windows not used to define H2), using whatever dated quarterly values exist for those periods (state the coverage; if fewer than 15 independent windows exist the verdict is LOW-DATA and nothing is concluded). H1 is NOT re-run; H4 confirmation waits for options data after 2024-07 which this program has not loaded.

- **2026-10-10 — RESULT of the pre-registered out-of-sample H2 confirmation (AF-20261008-35): PASS, narrowly; the sign is confirmed, the size is not.**
  Filings broadcast on or after 2025-02-14 (26,500 rows, 25,861 of them from the integrated-filing endpoint; max broadcast_ts 2026-10-09). 17 non-overlapping windows (decision dates 2025-04-25 to 2026-09-01, all after H2's last decision date 2025-03-21), Rs10cr, 21 sessions, next-open entry, 0.30% on actual turnover. Bar fixed in advance: one-sided t >= 1.65.
  - **Mean rank IC +0.023, t 1.82** (12 of 17 windows positive); net top-minus-bottom quintile spread +0.52%/period (t 2.18), gross +0.77%; **long-only net +0.26% (t 1.27)**. Random control on the same names/windows IC -0.001 (t -0.07); same-day leak check mean |corr| 0.045.
  - **Size:** the IC is ~0.7x the in-sample +0.034, and without the two best windows it falls to +0.012 (t 1.05). So the sign survives; do not size an edge from it. The long-only leg (the only one a cash investor can hold) is not significant.
  - **Coverage:** dalalos values run to period_end 2026-06-30; 94-96% of its rows per quarter from 2025-03 to 2026-06 are dated by a matching filing (9,328 symbol-periods, 1,537 symbols; in-sample 82%). The first window has only 120 names (most 2024-12 results were broadcast before the cutoff), the rest 600-740. No value source was substituted.
  - **Caveats:** dalalos values may be restated rather than first-reported (the timing is point-in-time); dalalos covers almost only names that are still listed (survivorship); one results-season structure, 17 windows.
  - **Reading:** post-earnings fundamental-growth drift is the first factor on this platform with a pre-registered in-sample pass (t 2.77, Bonferroni bar) AND an out-of-sample same-sign pass, but its long-only net is small and not significant. Proper next step: a shadow arm in the forward test, not a ranker weight.

- **2026-10-11 — PRE-REGISTERED Q2-FY27 post-results drift shadow arm (written BEFORE any Q2 value was parsed or any Q2 return observed; AF-20261008-42).**
  Hypothesis (from the H2 pass and its out-of-sample confirmation, AF-20261008-33/-35): among companies that report in a results season, those with the highest YoY profit growth outperform the other reporters over the next 21 sessions.
  - **Cohort:** filings broadcast on a session (broadcast after 15:30 IST count for the next session) on or after 2026-10-12, consolidated if present else standalone, ADT >= Rs10cr (Rs50cr secondary). Cohorts are formed per ISO week; a week with fewer than 15 eligible filers is merged with the next week.
  - **Value source:** first-reported profit-after-tax and revenue for the quarter and for the same quarter a year earlier, parsed from the filing's own XBRL (so no restated figures). Growth = (PAT_q - PAT_q-4) / |PAT_q-4|, winsorised at +-300%; filers with PAT_q-4 = 0 or a missing prior-year value are excluded and counted.
  - **Arm:** long the top quintile by PAT growth within the cohort, entry at the next session OPEN after the broadcast session, exit 21 sessions later at the open, 0.30% round trip charged on the actual turnover, benchmark = equal-weight mean of all eligible filers in the same cohort. Reported also: top-minus-bottom quintile spread and rank IC (descriptive).
  - **Bar and verdict date:** primary metric = mean net long-only excess per cohort-week, one-sided t >= 1.65 on cohort-weeks. Q2 alone yields about 5 cohort-weeks, so Q2 is LOW-DATA by construction and is recorded without a verdict; the verdict pools Q2-FY27, Q3-FY27 (Jan-Feb 2027) and Q4-FY27 (Apr-May 2027) cohorts and is due 2027-06-30 with at least 15 cohort-weeks, else LOW-DATA again. Nothing is wired into the ranker before then.
  - **Not allowed:** changing the quintile, the horizon, the winsorisation or the liquidity floor after the first Q2 return is observed; adding revenue growth as a second primary test (it failed as H1 and stays descriptive).

- **2026-10-12 — AMENDMENT to the Q2-FY27 pre-registration, fixing three measurement choices the XBRL build forced (AF-20261008-42). Written BEFORE any Q2-FY27 return was observed: the earliest possible entry is the 2026-10-12 open and no Q2 cohort has traded yet.**
  What the build found: the filings' XBRL does NOT carry prior-year comparatives in a usable slot (the plan to get YoY growth from one file failed), and about 9.5% of Q2 filers put half-year (YTD) figures in the quarter slot. Validation: standalone PAT matches the independent dalalos figure within 0.5% on 97.5% of 1,947 symbol-quarters; consolidated headline PAT matches 70%, and a further 451 rows match PBT minus tax (dalalos excludes the associates/JV share), so counting either definition 97.5%; 4 rows (0.2%) are ~100x off because the company's own file declares lakhs.
  - **PAT definition (primary):** the filing's headline profit-for-the-period (it includes the share of associates/JV, which is what the market reads as net profit), consolidated if present else standalone. PBT minus tax is reported descriptively only.
  - **Year-ago value:** the first-reported figure from the SAME company's year-earlier filing (Q2-FY26, already parsed in `nse_filing_financials`), not a restated comparative. Filers with no year-earlier filing in the table, a zero or missing base, or a year-earlier value flagged as half-year are excluded and counted.
  - **Half-year-in-quarter-slot filers:** EXCLUDED from the primary arm (flagged and counted); a secondary descriptive variant may repair them as H1 minus the company's Q1, with no verdict.
  - **Scale guard:** a PAT growth beyond +-300% after winsorising stays; a value flagged as a probable lakh/crore scale error (|ratio to the year-ago value| outside 0.001..1000 together with a file declaring lakhs) is excluded and counted.
  - Everything else in the 2026-10-11 pre-registration is unchanged (cohorts, quintile, 21-session hold, 0.30% on turnover, one-sided t >= 1.65 on cohort-weeks, verdict 2027-06-30).

- **2026-10-12 — CLARIFICATIONS to the Q2-FY27 arm made by the grader's implementation (still before any Q2-FY27 return was observed).** (1) The season start is read against the EVENT session, so a filing broadcast after 15:30 IST on Friday 2026-10-09 counts for the 2026-10-12 session. (2) A year-ago value available only on the other basis (consolidated vs standalone) counts as 'no year-ago' and the filer is excluded, so growth is always like-for-like. (3) The cohort benchmark is the equal-weight mean of all eligible filers WITHOUT the 0.30% charge, the same convention as `forward_test_report.py`; only the arm pays it. (4) A season's undersized final week stays pending (nothing merges backwards). (5) Q3-FY27 and Q4-FY27 can only be graded once their year-ago quarters (2025-12-31, 2026-03-31) are parsed into `nse_filing_financials`; that backfill is due before 2027-01-15.

- **2026-10-15 — walk-forward recalibration of `win_probability` (AF-20261008-45): NO recalibration beats a trailing constant base rate out of sample. The honest product is a rank, not a probability.**
  Reproduced the live scorecard alert: 5d n=27,305, mean calibrated 0.545 vs realised decisive-WIN 0.343, Brier 0.2692 vs 0.2253; 15d 0.558 vs 0.335, Brier 0.2690 vs 0.2228. Data with both columns and a graded outcome exists only 2026-05-16..2026-10-07 (5d) and ..2026-09-22 (15d). Scripts `c2_pull.py`, `c2_study.py`, report `audit_C2_recalibration.md` (review scratchpad).
  - **Why the column is wrong [Certain]:** `ml_calibration.recalibrate_win_probabilities` fits ONE isotonic map across 1/2/3/5/15d outcomes (no horizon filter) on all history since May; the label drifts with the market (5d win rate 0.50 in July -> 0.29 in September; 15d 0.59-0.73 -> 0.28); the model trains on `tb_label` (base 0.37 falling to 0.28) while the scorecard grades the path-barrier WIN; the raw value is the day's median model output plus (rank - 0.5) x 0.15, not a probability either. The 2026-10-11 retrain changed none of this (October still averages 0.452 predicted vs 0.301 realised). The scorecard's own 0.2253 benchmark uses the realised base rate of the same rows, which nobody could know in advance.
  - **Walk-forward (purged by h sessions, block bootstrap by date):** current column worse than the trailing 20-session base rate by +0.057 Brier at 5d [+0.025, +0.090] and +0.027 at 15d [+0.001, +0.058]; raw worse too (+0.047 / +0.022). Best alternative (rank deciles, 20-session window): -0.0005 [-0.003, +0.002] at 5d, +0.0011 at 15d = a tie with the constant. Per-date AUC ~0.55 (against a label already documented as mostly a volatility detector). Knowing each date's realised win rate would cut Brier by 0.038 and the rank adds only 0.0002 on top: the error is the market level, which nothing here forecasts. No regime split possible: NIFTY was below its 200-session mean on all 104 signal dates.
  - **Consumer risk:** at least five consumers apply absolute thresholds to the column (scoring_engine 0.55/0.40/0.30, the technicalSignalsService filter, the recommendation_log expiry gate, the backtester, the edge.router reliability bins); overwriting it with honest values would mass-expire and penalise. Sizing reads the raw value first, and an honest probability under 0.5 would size every ML bet at 0.
  - **Decision:** do not overwrite the column; show the rank ("ML rank: top X%", computed cross-sectionally at read time), pass null as the confidence input, and compare the scorecard against a trailing base rate.

- **2026-10-15 - tradability floor on the ranker's top decile (AF-20261015-10): the apparent 5d edge is concentrated in names under Rs 10 cr/day, and after the floor it is no larger than the 0.30% round trip.**
  Panel: `unified_recommendations_history` 2026-08-10..2026-10-14 (46 sessions), one run per IST date, entry = NEXT-session OPEN, exit = close 5 sessions after entry, suspect bars excluded, returns clipped to [-60%, +100%], ADT = mean(close x volume) of the prior 20 sessions. Top decile of `unified_score` per date vs the same date's universe mean; windows made non-overlapping by taking every 5th date at all 5 phase offsets (7-8 independent windows each).
  - All names: excess vs universe +0.37..+0.69% per 5d across the 5 phases, per-phase t 2.3-4.2 (n=8); top-minus-bottom decile +0.76..+1.14%. Absolute top-decile NET return is negative in 4 of 5 phases (universe mean -0.14..-0.81%: a falling tape).
  - ADT >= Rs 10 cr (re-ranked within the liquid subset): excess +0.18..+0.39%, per-phase t 0.7-3.7; top-minus-bottom +0.30..+0.96%. Roughly half the edge, and mostly not distinguishable from zero at 7-8 windows.
  - Bullish `unified_signal_outcomes`, 5d, 2026-05-16+: every ADT tier loses (mean gross -0.63..-0.85%, win rate 36-38%), no tier is better; the <Rs 1 cr tier is the worst (-0.85% gross).
  Caveats: 40 dates is ~8 independent windows from one bearish stretch; illiquid-name opens are the least fillable, so the all-names number is an upper bound on what is realisable. No weight, threshold or classification changed; this decides only how the list is LABELLED (tradability badge), not what it ranks.
- **2026-10-27 - results-season preview event study (`earnings_preview.py`, AF-20261027-05/-06): results STRENGTH is forecastable before the filing, the PRICE REACTION is not.**
  Panel: every quarterly result in `nse_results_filings` with period_end from 2023-03-31 (first broadcast per symbol-quarter, within 100 days of period end), reaction session = broadcast day if before 15:30 IST else the next session, features as of the close before it; ADT >= Rs10cr; 10,387 events, 15 seasons, 85 results-weeks (the cohort is one ISO week of reaction sessions; t is over weeks). Abnormal return = close-to-close minus the equal-weight liquid-universe mean.
  - **ep-v1, frozen before any result was seen:** equal-weight composite of beat history (4q), prior-quarter PAT growth, peer read-through (growth and 1d reaction of same-industry reporters already public), 30d consensus EPS and target revision. Primary = 5-session abnormal reaction: **FAIL**, IC -0.013 (t -1.04, 84 weeks), top quintile net -1.17%/event (t -5.4), top minus other reporters -0.40% (t -2.0). The same composite vs reported PAT growth: +0.242 (t 13.8), quintile means +3.6% to +69%.
  - **ep-v2 (version bump, same day, recorded as such):** primary = PAT growth YoY. Weights are learned walk-forward from cohorts closed 8+ days before each season's first reaction (non-negative mean season IC, normalised). Learned IC +0.406 (t 25.2, 69 out-of-sample weeks) vs the equal-weight control +0.239 on the same weeks; paired difference +0.167, t 15.7, positive in 69 of 69, so it was promoted by the pre-stated rule (t >= 1.65 over >= 3 OOS seasons). Weights as of now: prior PAT growth 0.37, prior revenue growth 0.25, 20d run-up 0.18, peer growth 0.10, beat history 0.07, peer reaction 0.02, target revision 0.02, EPS revision 0. Learned vs 5d reaction: IC -0.001.
  - **ep-v3 (same day, before any v2 forecast was graded):** v2's live weights gave analyst revisions (data from 2026-06, about one closed season) 9-12%, which the walk-forward never validated. v3 gives a feature weight only after 3 closed seasons. v3 learned IC +0.392 (t 24.5, 69 weeks), paired gain over equal +0.152 (t 12.3); live weights: prior PAT 0.38, prior revenue 0.25, run-up 0.18, peer growth 0.09, beat history 0.08, revisions 0. Q2-FY27 so far (159 reporters, rebuilt point-in-time): IC +0.39 vs actual growth.
  - **Why the reaction is not forecastable from this:** realised outcomes do move price (beat +1.07% / miss -1.11% next day vs market; top realised-growth quintile +0.88% vs bottom -1.78%), but the part of growth that is predictable from persistence and peers is already priced. A pre-results reaction model needs the MARKET's expectation (an implied move or a whisper), which no table holds.
  - **One in-sample lead, graded forward only:** the top 20d run-up quintile beat same-week reporters by +0.59% at 1d (t 3.83) and 5d (t 2.80); t 1.91 and 2.05 in each half of the sample. That is about zero net vs the market after 0.30% costs, so it is relative only. It was a context feature, not a hypothesis. Rule frozen in `PROTOCOL['price_lead']`: cohorts from 2026-10-28, one-sided t >= 1.65 over >= 10 weeks; re-check 2027-02-20.
  - **Caveats:** past-season growth is dalalos (restated, dated by the matching filing); the current season uses first-reported XBRL. Analyst-revision inputs exist only from 2026-06 (5-7% coverage), so their weights are near zero by data, not by verdict. Beat history covers about 30% of tradeable events. Survivorship as in AF-20261008-28. Nothing reaches the ranker.

- **2026-10-15 - listed-universe filter in `unified_ranker._restrict_to_tradeable_universe` (AF-20261015-12): 13 retired-alias / phantom symbols removed from the ranked set.** A symbol with no bhavcopy row in the last 45 sessions is no longer ranked (INDUSIND, LARSEN, MAHINDRA, KOTAK, NESTLE, TATAMOTORS, CHOLAFINSV, ...). They were Yahoo-priced duplicates of a real listing (INDUSIND Hold 42 vs INDUSINDBK Sell 23). Population change 2,326 -> ~2,313 (0.56%): a percentile moves by at most ~0.6 points; no engine weight or threshold touched. Fails open if the bhavcopy table is empty.
- **2026-10-16 - official equity-universe admission policy (AF-20261015-11/-12): 2,379 ACTIVE equities after reconciliation.** NSE's complete equity catalogue is now authoritative; its separate 355-symbol ETF catalogue is excluded exactly, and new equities require 60 observed sessions. Relative to the 2,324 previously-active symbols that were still in the official catalogue, this admits 55 mature current listings (+2.37%) while deactivating 29 absent aliases/listings and one ETF. This changes only the eligible cross-section, not any engine weight, score threshold, or factor construction; the point-in-time factor harness remains bhavcopy-derived and therefore is not a test of this current-master control. Ranker regressions and live active/ISIN postconditions are the relevant evidence.

- **2026-12-21 - harness and data controls (AF-20261221-10): can these tests pass anything?** Asked because nearly every idea from a published source fails here. Pass marks were written first. Prices agree with bhavcopy on 99.66% of name-days; `factor_backtest` recovers planted scores at the expected size and reads zero for noise; the 23-setup grader passes a planted 1.5% gain and never passes noise; a momentum book from our prices tracks the listed Nifty200 Momentum 30 ETF at 0.80 weekly excess correlation (0.21 before ETF split days were dropped, an amendment made after the first run). One defect found (dividend-scaled Yahoo bars from 2025-05-12); re-grading on repaired prices still gives 0 of 23. The samples are small: the smallest provable gross excess was 0.69-1.50% a trade against a largest measured 0.49%. Full tables: `research/out/harness-controls-20261221/README.md`.

- **2026-12-22 - do the 15-minute Telegram plan alerts predict the next move (AF-20261222-62)? NOT PROVEN for all four types.** Rules frozen first in `docs/audits/2026-12-22-telegram-plan-alerts-preregistration.md`; output in `research/out/telegram-alerts-20261222/result.json`.
  - Return from the open 15 minutes after an alert is known to the next session's close, minus un-alerted published Buys over the same hours, traded value of Rs 5 cr or more, 90 sessions since 2026-08-10. Stop -0.05% (t -0.29, 876 events), target +0.05% (t 0.18, 421), opened above entry -0.34% (t -1.03, 576), bearish news -0.34% (t -0.83, 167).
  - Valid: the rebuild found 94.2% of the 138 comparable alerts sent, and random picks read -0.01% (t -0.16).
  - What it could have seen: with four tests, about 0.4% for stops, 0.65% for targets, 0.85% for gaps and 1.1% for news.
  - Secondary (LOW-DATA, 11 to 16 effective dates): nothing at 5 sessions, and Buys published again after a stop touch did no worse than the rest (+0.44%, t 0.96).

- **2026-12-24 - does the intraday blend order stocks better without breakout (AF-20261126-10)? NO: both arms FAIL.** Rules frozen 2026-11-26 in `docs/audits/2026-11-26-intraday-blend-arms-preregistration.md`; one look, `research/out/af-20261126-10/grade_arms.py`. 20 sessions 2026-11-27 to 2026-12-24. Valid: the rebuilt blend matches the stored score (median rank correlation 1.0000 over 484 cycles).

  | arm | daily rank IC | minus current (t) | top-decile excess | net of 30 bps |
  |---|---|---|---|---|
  | A current blend | -0.0098 | | -0.024% | -0.316% |
  | B without breakout | -0.0090 | +0.0009 (0.34) | -0.031% | -0.323% |
  | C reversal only | -0.0088 | +0.0010 (0.42) | -0.016% | -0.308% |
  | P breakout shuffled | -0.0081 | | -0.020% | -0.312% |

  - Bar: +0.010 with t 2.43, both halves positive, top decile not lower, beats the placebo. B misses all five, C four.
  - The order is close to random and every arm loses about the cost of the trade. No weight changed.
  - 2026-12-18 had 11 cycles instead of 25 (laptop outage) and counts under the frozen cohort rule. Without it (check only): B +0.0026 (t 1.21), C +0.0024 (t 1.11), still FAIL.
  - It does not say breakout is harmless: 20 sessions could not resolve a difference much under 0.010.

- **2026-12-25 - do the tables nothing reads hold a signal (AF-20261225-60)? NO: all five tests FAIL.** Rules frozen first in `docs/audits/2026-12-25-unread-tables-preregistration.md`; one look, `research/out/unread-tables-20261225/`.
  **Re-run 2026-12-29 on corrected previous closes (AF-20261228-12), same rules: still five fails** (T1 -0.05%, T2 +0.25%, T3 +0.30%, T4 -0.08%, T5 +0.27%, t 1.81, second half 0.00). The table holds the December figures.
  Monthly book of flagged names against all eligible names (Rs 5 cr a day, delisted names included), next-open entry; buys net of 0.25% a side, warnings gross.

  | test | months | names | excess a month | t | first / second half |
  |---|---|---|---|---|---|
  | T1 promoters buy in the market | 61 | 23 | -0.18% | -0.58 | +0.32 / -0.65 |
  | T2 promoters sell (expected negative) | 60 | 27 | +0.27% | 0.84 | +0.05 / +0.48 |
  | T3 promoters pledge (expected negative) | 39 | 11 | +0.26% | 0.59 | -1.04 / +1.50 |
  | T4 promoter holding up 0.5 points | 36 | 13 | 0.00% | -0.01 | -0.76 / +0.75 |
  | T5 cash flow above profit, top fifth | 64 | 132 | +0.26% | 1.74 | +0.49 / +0.03 |

  - Valid: random books read within 0.05% a month; stated values match quantity x close on 98.2% of market trades; a planted effect was found and pure noise did not pass.
  - What it could have seen: the books are small, so only an effect of roughly 0.8% a month (T1, T2) or 1.3% (T3, T4) would show. T5 is the one with a fair chance, and it faded.
  - T5 uses today's company list and possibly restated figures, which flatter it. No rerun with other thresholds.

#### 2026-12-26 — live-screener entry timing and close-of-day strength: nothing to adopt (AF-20261222-11)

Pre-registered in `docs/audits/2026-12-17-niftytrader-entry-timing-and-close-capture-preregistration.md`; run once on production,
script unchanged. Bar: |t| >= 2.39 with the same sign in both halves.

- **B1, wait for the strength flag to clear before buying, against a plain delay:** 72 sessions, +0.03% (t 0.39), halves disagree.
  Fails. 93.4% of flagged trades never cleared and were bought at 15:00, so it mostly compares 15:00 with 09:45.
- **B2, close-of-day strength score against the next day:** 74 days, rank correlation -0.017 beyond the day's own return (t -2.40, both
  halves negative). It clears the bar, but a book of the weak names earns +0.05% before and -0.13% after costs (t -4.34). Not tradeable.
- **B2 at 5 sessions:** 15 windows, t -0.74, LOW-DATA.
- `orb5minHigh` (B1) and both 52-week filters (B2) were dropped by the pre-registered rule, empty in more than half the captures.
- Reported, not judged: buying later than 09:15 was 0.17 to 0.21% cheaper (t about 2.4). Not a reason to change entries.

#### 2026-12-26 — published stop against the trailing stop on BUY and STRONG_BUY plans: LOW-DATA, no change (AF-20261119-02)

Question registered 2026-12-17 in the ledger row; the remaining choices were written down before any return was read. Plans since
2026-10-01 with a finished 15-session horizon, Rs 5 cr a day or more, one position per stock, 15-minute bars, 25 bps a side.

- STRONG_BUY, 1,065 plans over 41 signal dates: published stop only -0.72% net, trailing -0.63%. BUY, 2,546 plans: -1.06% and -0.97%.
- **Only 3 windows of 15 sessions** (neighbours share some holding days): trail minus fixed +0.003% (t 0.03) for STRONG_BUY, +0.028% (t 0.31)
  for BUY. The rule was to stop trailing STRONG_BUY only at t < -2. Not met, and not decidable before about early 2028.
- The averages are of the plans themselves, not against the market. One-session plans end before the first trail update.
- The replay matched production's `simulate_exit` on all 28,442 plans with the trail off. One extra reading taken after the result, freeing a
  stock a day earlier, gives -0.013% and +0.020%.

#### 2026-12-26 — how much the live screener changes inside one run (AF-20261209-12, descriptive)

473 complete 45-filter runs over 20 sessions (27 November to 24 December), 443 pairs of consecutive runs 15 minutes apart.

- A run takes a median of 110 seconds, 90% within 153, longest 220 (server log, 119 runs from 17 December; the tables hold only the start).
- Membership change over 15 minutes, the upper limit for change inside a run: under 1% each way for 32 of 45 filters, 7.0% leave `todayNR7`.
  **`orb5minHigh` and `orb5minLow` replace about 95% of their names every run**, so a same-run AND with either is not one moment.
- The eight saved combinations read their filters 21 to 83 seconds apart; 91% to 99% of their names satisfy every filter again 15 minutes
  later. None uses an `orb5min` filter, though `orb5minHigh` alone heads the saved intraday list.
- At a stock's first signal of the day the drop-out is larger: 21% for the two `todayNR7` + `higherHighHigherLow` combinations.
- **Re-graded with an aligned definition, no measurable difference.** Choices written down first; first signal of the day, bought in the next
  run, sold at the 15:15 run, Rs 5 cr a day or more. Keeping only names that satisfy every filter again in the entry run moves the eight
  combinations by -0.005% to +0.058% a session (largest t 1.43).
- **All eight lost money, -0.15% to -0.60% a session after a cost of about 0.14%.** 20 sessions, graded as buys, so descriptive only.
- Not measured: price drift inside a run, and the 3-day horizon the optimizer also grades.

#### 2026-12-26 — three open readings settled on production: closing auction, factor tails, regime label

- **Closing auction (AF-20261130-03).** From 3 August to 4 December 2026 continuous trading in F&O stocks ended at 15:15; since 7 December it
  runs to 15:30 again. Ignoring bars from 15:15 changes 89 of 531 long intraday grades and 372 of 1,961 short ones. Mean net per trade:
  longs -0.495% to -0.507%, shorts -0.526% to -0.441%. Both still lose. About 70% of stored grades could not be rebuilt exactly, because the
  15-minute bars were fetched again later; the all-rows comparison was added after the first result.
- **Factor tails (AF-20261209-28), factors with 20 or more independent dates.** Some direction, winners against losers 0.52 to 0.62: futures
  basis (1 day, entry at the close only), `ml_score` (1 day), `win_probability` (5 days, entry at the open). **Movement only: breakout
  probability and score, `cs_score`, confluence score, change in open interest, and the engine composite at 5 days, which is stored as
  USABLE.** Neither: `signal_score`, put-call ratio, rollover, `win_probability` at 1 day with entry at the open. The promotion gate reads
  5-day `win_probability`, so no decision changes. About 100 readings with no multiple-testing correction: descriptive, not a verdict.
- **Regime label (AF-20261103-11).** With that day's final market breadth, 1 of 56 live dates since 1 October changes (7 October, CRASH to
  BEAR), no Buy or Sell call changes, and nothing has differed since 26 October. Nine October dates cannot be reproduced (model file replaced).

#### 2026-12-27 — can the collected screeners predict direction? (AF-20261227-04, pre-registered)

Protocol and code: `research/out/screener-direction-20261227/`. Entry next open, names with Rs 5 cr or more a day, per-date rank IC.

- **Published bullish and bearish labels point the wrong way:** IC -0.0235 at 1 day (p 0.001); nothing at 5 or 10 days.
- **No single screener holds up:** 0 of 528 confirmed, and a screener's first-half and second-half results correlate -0.048.
- **Weights learned walk-forward carry a little:** IC +0.023 at 1 day (p 0.0005, 116 dates) and 5 days (p 0.0175, 22.6 effective
  dates), below the 0.03 bar. The 5-day book makes +0.337% gross (t 2.08) and -0.163% after 0.50%.
- **Verdict: no.** The ranker weight stays 0. Re-run on sessions after 2026-12-24 once about 100 exist.

#### 2026-12-27 — the backtester re-run with correct costs (AF-20261227-05)

Same 1,147 signals (score 5 or more, 1 August to 30 November 2026). It charged 40 bps on entry and again on each exit; a delivery round
trip is 25.3 bps before slippage. Total return -6.60% to -3.51%, win rate 35.6% to 42.3%, Sharpe -1.91 to -1.29, maximum drawdown
-12.1% to -9.9%, profit factor 0.61 to 0.76. Nifty +2.04%. **Still loses: earlier backtest figures were too pessimistic, not wrong in sign.**

#### 2026-12-27 — screener directions corrected to match their names (AF-20261227-18)

54 dates (2026-09-01 to 11-19), episode-built membership, next open to close, names with Rs 1 cr or more a day. Rule fixed first:
apply unless a half reads t <= -2. **Both changes failed it and were applied by owner decision**, as a correction of meaning.

| Change | 1-day IC before | after | difference | second half |
|---|---|---|---|---|
| 43 of the stored labels (screener score, ranker weight 0) | +0.0111 | +0.0002 | -0.0109, t -2.75 | -0.0136, t -2.45 |
| Word-pattern sign in the conviction score (display only) | -0.0065 | -0.0128 | -0.0063, t -3.77 | -0.0087, t -3.24 |

The applied list has 102 labels; the other 59 are intraday lists or ids without memberships in that period, and were not in this test.

#### 2026-12-27 — retired on wrong data? The check, and broker Buy calls regraded (AF-20261227-23)

Pre-registered: `docs/audits/2026-12-27-retired-models-retest-preregistration.md`. `cs_ranker` was unscheduled on 2026-08-31 as
"CV AUC 0.176, worse than random"; the figure is a held-out rank correlation, where 0 is chance. The BiLSTM and the
live-screener model were judged on inputs corrected since. All three are to be retested; no result yet.

MoneyControl broker Buy calls, one row per call (`research/out/retired-retest-20261227/broker_calls.py`): 1,179 calls, 33 entry
weeks, 7.8 independent periods. Weekly 20-session excess -0.07% before costs (t -0.10), -0.57% after (t -0.85): LOW-DATA, no edge.
This withdraws the -1.22% (t -2.6) of 2026-10-26, which counted one call under several brokers (AF-20261226-01).

#### 2026-12-27 — the ensemble trained on every open screener membership: no gain (AF-20261106-04)

Pre-registered: `docs/audits/2026-12-27-all-memberships-preregistration.md`. Walk-forward, 5 blocks, 57 test sessions (11.4
independent, LOW-DATA). IC +0.0253 with the 3-day window, +0.0248 with all memberships, +0.0242 without ET; paired differences
-0.0004 (t -0.34) and -0.0011 (t -0.78). Not eligible, so no retrain or history rewrite. Out of sample the current
design's IC is not distinguishable from zero (t 0.99) and its top decile loses 0.31% per 5 sessions net of 0.50%.

#### 2026-12-27 — the ML mute gate: live ML order is weakly positive per date, the mute stays for now (AF-20261227-25)

The ranker has shrunk `ml_score` to a flat 50 in every list since at least 2026-11-20, because a calibration slope pooled over
all dates is negative (global -0.14). Live `win_probability` stamped before the next open, 2026-08-17 to 12-17, Rs 5 cr or more a
day: per-date rank IC at 5 sessions +0.053 (t 3.18, 82 dates, 16.4 independent: LOW-DATA); top tenth +0.37% before costs, so no
trade on its own. Replaying the list with the ML order left in (77 sessions): IC +0.0497 against +0.0432, difference +0.0065
(t 0.97); top 50 after costs +0.08% against -0.06% per 5 sessions, difference +0.14% (t 1.05). Not evidence for a change.
Forward test from 2026-12-28, rule frozen in `docs/audits/2026-12-27-ml-mute-gate-preregistration.md`.

#### 2026-12-27 — two more retests on corrected data: `cs_ranker` interim and the 2026-11-26 intraday signals (AF-20261227-23)

- `cs_ranker`, walk-forward, 94 sessions (18.8 independent, LOW-DATA): rank IC +0.0104 (t 0.54), shuffled-label control +0.0129.
  No sign of an edge; verdict at 100 sessions.
- Intraday open signals H1 to H6 over the original 103 sessions on repaired 15-minute bars: every one still loses after costs.
  The H5 row of the 2026-11-26 table (VWAP deviation at 10:15, IC -0.083, t -4.0) is withdrawn: it reads +0.020 (t 1.9) now.

#### 2026-12-27 — higher of two days' model probability against the latest day's (AF-20261103-17)

79 sessions (15.8 independent, LOW-DATA), 2026-08-18 to 12-15. Rank IC: higher of two +0.0397 (t 2.58), latest +0.0364
(t 2.29), difference -0.0033 (t -1.79; halves -0.0037 / -0.0029). Older value used on 35% of stock-days; +0.39 of 20 points on
average, 3 or more on 5.4%; band differs on 10.8%.
The live rule stays; final read at 100 sessions.

- **2026-12-28 — price reaction to the filings n8n reads (AF-20261228-05; `research/out/n8n-news-reaction-20261228/`).** 6,394 stock-sessions with a major
  NSE filing, 91 sessions: 47% rose, 51% beat the median stock. Visible effect (larger than each of the stock's previous 20 sessions over the same clock
  window) 13.2% against 4.2% on matched days without a major filing. In-session effects show within the first two 15-minute bars in 77% of cases and are near normal by day 2.
  All five pre-registered 3-session tests failed from a reader's entry: order wins -0.66% gross (t -2.40), -0.98% net; visibly up -0.60% net (t -1.86), visibly down -0.71%
  gross (t -2.43), picks with a filing -0.25% (t -1.55), broker buy-call headlines -0.26% net (t -1.75). Random-stock harness +0.04% (t 0.81).
  Of 2,052 large moves 51% had no filing or single-stock headline tagged to the stock; NSE filings cover 40%, the newspapers n8n reads directly 18%.

- **2026-12-28 — news combined with other data, and a sweep of the stored inputs (`research/out/news-combinations-20261228/`, Parts A to G; Part B not run, LOW-DATA).** Liquid names, next
  open, costs charged. Results filings with conditions (15,899, 10 sessions): the two rules chosen on 2021-23 fail in 2024-26 (-0.16%, -0.35%). Model on every long-history input: IC +0.082, net
  -0.16%. Pairs and triples: ten best fail, nine of ten avoid rules pass, all on "up 3% or more today" (-0.28% gross in 3 sessions, t -7.85, n 53,818; no effect within 20 sessions of results).
  NSE filings without results (958,459): 0 of 10 buy and 0 of 10 avoid rules pass. Margin funding IC -0.019 (t -3.05), short-selling list IC +0.025 (t 3.28); their baskets lose 0.32-0.54% a week net.
  After the fact, so forward test only: a fall of 3% or more on results, -1.45% v market in 10 sessions (t -4.07); mutual-fund index-futures long share rising over 5 days, NIFTY next 5 sessions (t 3.96).
  Pre-open gap v open to close, 67 sessions: IC -0.106 (t -12.2). Correction: that table was first dropped as saved too late; its save time is Indian time without a zone and had been read as UTC.

- **2026-12-28 — futures buildup labels (AF-20261113-03; `research/out/futures-buildup-20261228/`, rule committed before the result).** 268,616 stock-days, 290 names, 1,465 sessions,
  2021-01-21 to 2026-12-24. Frozen outcome: no label passes as a buy. Next open to the close of session 1 / 5 / 10, against the average labelled stock: long buildup -0.07% / -0.10% / -0.09%
  (t -7.3, -4.4, -2.8; survives Holm at 1 and 5), long unwinding +0.05% / +0.11% / +0.15% (t 6.7, 4.9, 4.9; survives Holm), short buildup and short covering not different from zero.
  After 0.50% a round trip the best is -0.35%. Ordering passes: at the same price direction, stocks whose open interest rose do worse (down days -0.06% / -0.13% / -0.19%, all three; up days
  -0.05% at 1 session only). Shuffled-label control about zero. A crash on 2026-12-28 16:08 came from blank join keys in the script, before any result was printed; the rule was not changed.

- **2026-12-28 — ranking stocks with futures, long and short, on real futures prices (AF-20261228-14; `research/out/edge-diagnosis-20261228/futures_test.py`, registered and committed first).** 32 price, volume, delivery and
  futures inputs, refitted each January, every NSE stock future 2011-2026, 1,147 windows of 3 sessions, about 175 names and 25 a side, entered and left at the futures open, hold until a name leaves the best or worst 30%.
  | Net of 0.20% a round trip | 2013-2021 (the test) | 2022-2026 |
  |---|---|---|
  | T1 long minus short | +0.106% a window, t 1.38, p 0.083, 7 of 9 years positive; gross +0.325% | -0.048% |
  | T2 short against NIFTY | +0.056%, t 0.70, p 0.244, 5 of 9 years | -0.126% |

  **Frozen outcome: VOID. Ruling (judgement): both FAIL, closed.** Rank correlation +0.058 and +0.051, so the ranking itself holds; break-even round trip 0.30% on 2013-2021. At 0.10% a round trip T1 reads +0.215% and +0.064%. Worst drawdown 51% of one side's value; the book gains when NIFTY
  falls (+0.73%) and loses when it rises (-0.41%). Shuffled labels +0.044% (two standard errors 0.070%). The reason for the ruling: the frozen "futures and share returns within 0.30%" read 0.42% because shares open at 09:00 and
  futures at 09:15; it was replaced by a close-to-close check (0.19%) before any real result.
  The earlier +0.11% on 2023-2026 (share prices, options and results inputs included, better of two versions) is not confirmed.

- **2026-12-28 — would reading a filing within a minute pay? (AF-20261228-13; `fast_filings.py`, same folder, registered first).** 561 order wins on 289 days, 2025-07 to 2026-12, Upstox one-minute bars. +0.37% is gone between the last price before
  release and the first possible entry; from there -0.20% net in 15 minutes (t -5.6) and -0.37% to 15:15 (t -4.8), -0.02% and -0.19% before costs. Entry 13 minutes late reads the same. No for buying.

- **2026-12-29 — cash behind the profit, in the week after results (AF-20261229-10; `docs/audits/2026-12-29-cash-backed-results-preregistration.md`, committed first, run once).** 4,590 filings, 51 cohort weeks,
  2021 to 2026, Rs 5 cr names. Buying the top fifth: +0.12% before costs (t 0.68), FAIL. Avoiding the bottom fifth: -0.43% (t -1.99 against 1.96), frozen outcome PASS; judged weak, because 2021-2023 reads
  -0.81% and 2024-2026 -0.20% (t -0.77), and figures as first published read -0.20% (t -0.56). A forward check only.

- **2026-12-29 — measured bid-ask spread (`research/out/spread-20261229/`).** Half-spread, one way, median stock: 2.49 bps at Rs 10-50 cr of daily value (5 stocks only), 1.76 at Rs 50-250 cr (132), 1.19 above Rs 250 cr (81),
  from 11,140 order books on 18 sessions. The cost table already assumed about this much: on 2026-12-29 the new floors raise the estimate on 115 of 948 ranked stocks, by 0.02 percentage points at most. Past backtests were not re-run. Below Rs 10 cr it still rests on one afternoon.

- **2026-12-30 — stocks that join or leave an NSE index (AF-20261230-21; `docs/audits/2026-12-30-index-changes-preregistration.md`, committed first, run once).** 129 NSE Indices releases from 2010-10 to 2026-12 change a
  broad index: 4,297 stock-events with announcement and effective dates. Buy the next open after the announcement, sell at the close before the effective date (about 22 sessions), against 20 matched stocks,
  Rs 5 cr names, one observation a month with 3 or more events, Holm over three. Joins Nifty 500: +2.07% net of 0.50% (t 3.06, 31 months, 369 events; +2.60% to 2018, +1.70% from 2019), frozen PASS.
  Joins Nifty 50 or 100: +0.86% net (t 1.07, -0.03% from 2019), FAIL. Leaves Nifty 50 or 100: -0.77% (t -0.79), FAIL. Leaves Nifty 500: -3.05% (t -3.58) on 19 months, LOW-DATA. Random stocks on the same
  dates: +0.10%, -0.06% and -0.12% before costs. Judged a lead, not a buy rule: 49% of events beat their controls after costs, the mean is about zero without the best 5% of events, about +0.9% net (t about 1.4) with every
  event counted by half-year, and the stock's own return is +0.33% net from 2019. Moves between the Nifty 200, Midcap and Smallcap tiers (1,597 events) got no verdict; none was clear.

- **2026-12-30 — other indices, moves against sector or market, all data together (AF-20261230-28; `docs/audits/2026-12-30-other-indices-and-all-data-results.md`; NOT registered before its result, disclosed there).** After 0.50%: joins a strategy index
  +0.59% (t 1.14), joins a sector index -0.99% (t -1.54), leaves a strategy index -0.72% (t -1.65, no cost), best picks of an all-data model among additions +0.98% (t 2.25; only +0.37%, t 1.13, over all additions):
  none passes. A stock up 3% or more on a day the average stock falls 1% or more: **-1.19% over the next week, t -6.90**, a clear loser.
- **2026-12-31 — the six-month lock-in end of new IPOs (`docs/audits/2026-12-31-six-month-lockin-preregistration.md`, committed first, run once).** The all-listings version had already been read on 2026-12-29 (day 180, -0.09%, t -0.16), so the split by size was tested.
  Locked non-promoter share from each company's last filing before the window (promoter shares above the 20% minimum also unlock then and are not counted); NSE past-issues list for true IPOs. Large group (10% or more, 107 events, 40 months): -0.37% over 8 sessions, t -0.48; small group -1.07% (t -1.71); large less small +0.70% (t 0.64).
  Verdict NO FALL OF THE 90-DAY SIZE; falls under about 1.9% cannot be ruled out. Both groups together average about -0.73% (arithmetic only), against -0.09% in the earlier look; the lists and start days differ. Rs 50 crore a day line -3.55% (21 events, t -1.53) is reference only.
- **2026-12-30 — NiftyTrader's 09:30 live screen as an early intraday edge (AF-20261230-29; `docs/audits/2026-12-30-live-screener-early-edge-preregistration.md`, committed first, run once).** 73 sessions with captures, 48 judged. 48.1% of the early picks finish on the +5%
  list against 2.8% of all stocks, but they are already up 6.18% at 09:30; from 09:45 to 15:15 they lose 0.41%, 0.59% after costs (t -3.61). A return model on all early data: -0.22% after costs; the live screen adds -0.04%
  to it (t -0.69). Both FAIL. The vendor's end-of-day list agrees with ours on 1,198 of 1,203. Captures are deleted after 120 days, so this source never holds more than about 80 sessions.
- **2026-12-30 — a replacement model against today's score on past days (AF-20261230-27; `docs/audits/2026-12-30-replacement-model-preregistration.md`, committed first, run once).** Gradient-boosted trees on 44 price, volume, delivery, futures, options, insider and results inputs,
  refitted each January, against a return-blind copy of today's formula (0.82 rank agreement). 177 separate 5-session periods, 2023 to July 2026: rank IC +0.072 against +0.011, difference +0.061 (t 6.2, better every year), but its
  top 50 earn +0.04% over the average stock after costs (t 0.4). On the 86 lists really published: +0.096 against +0.056 (17 periods, LOW-DATA). Frozen verdict: ranks better, earns nothing proven, NO REPLACEMENT.
- **2026-12-31 — the replacement model held 20 sessions, 2013 to 2020 (`docs/audits/2026-12-31-hold-20-sessions-preregistration.md`, committed first, run once).** 98 separate periods, NSE daily files with dead companies, 32 inputs, open to open.
  Top tenth +0.57% net per 20 sessions over the average liquid stock (t 2.16, p 0.059, halves +0.26/+0.89, 6 of 8 years); with a rank buffer +0.55% (t 1.96, turnover 43% against 75%). Holm fails: NOT PROVEN, not dead. 12-1 momentum +0.56% (t 1.84)
  with 35% turnover, so the model adds nothing visible. Reference only: 2021-2022 +0.59% (t 1.57), 2023-2026 +0.32% (t 1.58); top 50 +0.53% (t 2.44) on 2013-2020 and +0.22% (t 1.05) on 2023-2026, against +0.51% on 2026-12-30 (gap within noise, runs differ in seven ways).
- **2026-12-30 — five avoid rules as one filter on published Buys (AF-20261230-24; `docs/audits/2026-12-30-combined-avoid-filter-preregistration.md`, committed first, run once).** 12,413 Buys of 2026-08-10 to
  2026-12-18, Rs 5 cr names, next open, 5 sessions; 812 (6.5%) skipped, 656 of them only by "up 3 points or more, no results in 20 sessions". Kept minus skipped +0.62% (t 1.89, one-sided p 0.077; halves -0.09% and +1.33%;
  larger than 99.8% of random removals). Verdict LOW-DATA, fixed in advance: 14.4 independent periods and no date the rules had not already used. All Buys -0.54% after 0.50%, kept Buys -0.51%. Forward test from 2026-12-31.
- **2027-01-01 — the futures position limit and the F&O ban (AF-20270101-07; `docs/audits/2027-01-01-position-limit-preregistration.md`, committed first, run once).** NSE `combineoi` files of 3,996 days, 2010-10 to 2026-12; ban flags equal NSE's own list on 60 of 60 random days.
  Next open to the open 5 sessions later, less the average futures stock, before costs, events of one month as one group. A ban starts: -0.01% (t -0.05, 1,071 events, 181 months, range -0.52 to +0.49). A ban ends: -0.03% (t -0.16, 1,775 events). The tenth nearest the limit, not banned: -0.17% (t -2.10,
  Holm p 0.11, 53% of years). All FAIL. Reference only: the first session after a ban starts -0.72% (t -5.54), -0.40% after three, zero by five; the first session after it ends +0.38% (t 3.35), zero by three, under the 0.50% cost.
- **2026-12-31 — what Buys that reached their target have in common (`docs/audits/2026-12-31-winners-vs-losers-preregistration.md`, committed first, run once).** 2,876 swing positions of `plan_ledger` opened 2026-10-06 to 2026-12-23: 298 target, 772 stop, 1,806 time.
  63 facts on our Buys (about 11 periods) after controls for daily range and level distances; 53 of them also on stocks not picked the same days, and on 187,715 replayed trades (234 separate 5-session periods, 2022 to September 2026). Eight facts pass Holm on net return; four keep
  the right shape on targets and stops; one, the put-call open-interest ratio, also has the same signs in our Buys. Its best fifth earns -0.24% and -0.53% after 0.50% (halves): COMMON PATTERN, not worth a forward test. Described after the fact, not registered: the target rate follows the market after entry
  (rank correlation +0.58 in our Buys, +0.79 in history) and target distance (16.0% / 8.3% / 6.7% by thirds, net -1.04% / -0.49% / -0.67%).
- **2027-01-01 — early gainers and 20% circuit stocks, inside and outside the 09:30 screen (AF-20270101-12; `research/out/early-movers-20270101/study.py`; NOT registered first).** Owner request. 148 sessions, 2026-06-01 to 2027-01-01; Rs 5 cr names, series EQ; top 20 by move at 09:30, buy the 09:45 open unless locked, sell at 15:15, averaged by day.
  Outside the screen: gross -0.38%, net -0.56% (t -6.3, halves -0.59/-0.53), -0.26% against the average tradeable outside stock (t -4.3). Inside: net -0.28% (t -3.8), -0.02% against the average (t -0.4). Up 10% or more at 09:30: 29% reach 20%, net -1.56% (t -4.0, 163 trades on 100 days). From July only, the signs are the same.
  20% circuit: 1,041 touches (850 outside the screen), 242 in tradeable names, 148 of them on a top 20 list at 09:30 and 135 buyable at 09:45, out of 5,920 list entries; 29 of the 242 were down at 09:30.
  Corrected after results had been seen, sign unchanged each time: 4,466 rows where the 15-minute price is as traded and the daily price is adjusted for a later split (they read as gains of several hundred percent and filled the list); the 20% circuit read from the price, because stored limits are often missing (AF-20270101-14); previous close and series from NSE's daily files (AF-20270101-13; `stock_delivery_volume` shows no BE or BZ row).
  Outside checks: NSE confirms 126 of 128 sampled 20% days; Yahoo's 15-minute prices give the same trade return within half a point on 84 of 85. Limits: seven months, one entry and exit time, screen membership before 2026-08-25 assumed, sessions shared with AF-20261230-29. An earlier look at the last 10 sessions alone (top 20 inside the screen -0.07% net) is inside this window.
- **2027-01-02 — sector and industry seasonality (AF-20270102-04; `docs/audits/2027-01-02-sector-seasonality-preregistration.md`, committed first, run once).** Groups ranked at month end by their mean excess in the same calendar month of all earlier years (at least 5, from November 2010), next open to
  next month's first open, 132 months 2016-2026, 0.25% a side on real turnover, against the average group. Top 3 of 10 to 12 sectors: gross -0.01% (t -0.05), net -0.37% (t -2.01, range -0.74 to -0.01), halves -0.57 / -0.17, 27% of years. Top fifth of 14 to 54 industries: gross -0.04%, net -0.45%
  (t -2.16), halves -0.58 / -0.32, 45% of years. 34.5% and 40.8% of 1,000 fake calendars do as well gross. Both FAIL, lose after costs. Smallest provable: 0.5% and 0.6% a month net; a 1% month effect is seen gross in 90% and 67% of runs. Reference only: January +1.09% gross for sectors (t 2.70, 11 Januaries),
  -0.42% for industries. Labels are today's.
- **2027-01-02 — joining the F&O list, and going ex-rights (AF-20270102-05; `docs/audits/2027-01-02-fno-additions-preregistration.md`, committed first as d42780bb, run once).** Next open to the open 20 sessions later, less the 20 most similar shares (5- and 126-session return, volatility,
  traded value), Rs 5 cr names, one observation a month, Holm over two. Joins (275 events, 29 months with 3 or more): -0.99%, t -1.88, halves -1.49 / -0.63, 13.5% of 1,000 draws of similar shares do as well: FAIL. Ex-rights (97 events, 66 months): -4.01%, t -3.41, range -6.31 to -1.71,
  halves -2.90 / -4.43, 14 of 16 years, 0 of 1,000 draws: PASS (avoid). The similar shares for rights are chosen the evening before, because NSE's previous close is raw on the ex-date. After the result: raw prices agree; without the 5 worst events -2.96% (t -2.60); from 2024 -3.50% (t -1.52);
  sessions 21 to 40 +2.61% (t 1.78), reference only. Leaves the F&O list -2.54% (t -2.59), reference only. Demerged companies not read.
- **2027-01-02 — Peer Sympathy and Echo, two ideas from swingedge.info, on our own prices (AF-20270102-08; `docs/audits/2027-01-02-peer-sympathy-echo-preregistration.md`, committed first as bebf6c8c, run once).** Next open to the open 2 or 5 sessions later, Rs 5 cr names, one average a day, Holm over three,
  less the 20 most similar shares (day, 5- and 126-session return, volatility, traded value, market correlation). Laggard (up 1% or less, falls included) after a same-sector share with a 60-session correlation of 0.40 closes up 5%: 2 sessions +0.048% (t 2.09, p 0.047, halves +0.034 / +0.053, 6.2% of 1,000 draws
  as good), 5 sessions +0.045% (t 1.29); 2,353 days. Echo, top tenth by what followed the 8 most similar past 10-day stretches: +0.070% (t 1.21), 738 windows. All FAIL. Less the average share after 0.50%: -0.41%, -0.40%, -0.47%. Reference: Peer Sympathy one session +0.046% (t 2.98); eight random past
  stretches +0.078% against Echo's +0.070%. The first matching rule left a gap in market correlation of 0.09 of the rank scale that stand-in runs could not show; weights and limits were added before any return was read.
- **2027-01-02 — A jump in delivered shares by the direction of the price (AF-20270102-15; `docs/audits/2027-01-02-delivery-jump-preregistration.md`, pushed first as d6412945, run once).** Delivered shares 3 times or more the average of the 5 sessions before, EQ series, Rs 5 cr names,
  NSE delivery files 2011-2020 joined to the daily file since 2021. Next open to the open 5 sessions later, excess over the average counted share, less the 20 most similar shares with the same kind of move and delivery under 2 times (that day and the 60 sessions before for sharp moves, 5 for flat). Up 3 points:
  +0.141% (t 1.61; 2011-2020 +0.020%, 2021-2026 +0.284%), down 3: -0.182% (t -1.53; -0.174% / -0.189%), within 1: +0.106% (t 1.65; +0.029% / +0.205%). All FAIL; after 0.50% against the average share -0.72%, -0.79%, -0.29%. Reference: 3 times the volume without a delivery jump trails in all three
  groups (-0.37%, -1.26% on 157 cases, -0.35%). One deal of random returns gave t -3.1, so 200 were run: averages zero, t 1.12 and 1.06 too wide for up and down because days share comparison shares; p-values were corrected before the run.
