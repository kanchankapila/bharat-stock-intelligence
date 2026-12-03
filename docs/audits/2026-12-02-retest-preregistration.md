# Retest of the rejected and open intraday/short-horizon ideas: pre-registration (2026-12-02)

Written 2026-12-02 16:30 IST, before any of the runs below produced a number. Owner request: retest next-day
news sentiment, intraday momentum/breakout as direction, the early-hours list, screener relabeling, all-expiry
futures OI, gap fade, breakout for stop sizing, and the "untested" ideas (open order-book imbalance, delivery
change, sector relative strength). Outputs: `research/out/retest-20261202/`. Read-only; nothing changes
production or scoring.

## Rule for reruns of existing harnesses

Each harness runs UNCHANGED except its end date. Its verdict rule is the one in its original pre-registration.
The earlier window overlaps almost entirely, so a reproduction is not independent evidence; the sessions after
the earlier end are reported separately as the only new data, and none of them can flip a verdict alone.

| id | idea | harness (original pre-registration) | change |
|---|---|---|---|
| R1 | early-hours list (H1), pre-open order-book imbalance (H2), gap fade (H3), first-bar momentum (H4), VWAP deviation (H5), live ORB list (H6) | `research/out/intraday-open-signals-20261126/study.py` (`docs/audits/2026-11-26-intraday-open-signals-preregistration.md`) | none; data now runs to 2026-12-02 |
| R2 | all-expiry futures OI change (AF-20261119-09) | `research/out/rerun-20261126/oi_all_expiry_test_rerun.py` (`2026-11-19-oi-and-index-contribution-preregistration.md`) | `--end 2026-12-01` |
| R3 | intraday breakout / screener as direction (live ranking IC) | `research/out/af-20261025-01/grade_shadow.py` (its `PREREGISTRATION.md`) | none; reads to the latest cycle |
| R4 | screener semantic relabeling (AF-20261106-01) | `scripts/measure_screener_semantic_repair_episodes.py` (`2026-11-21-screener-semantic-replay-rerun-preregistration.md`) | `--until 2026-12-01` |

## R2b: the owed next step on AF-20261119-09 (written 16:30 IST, after R2's reproduction, before R2b ran)

Same panel as R2. Per date, regress `oi_pct_all` on `|ret1|` and `log(volume / 20-session mean volume)` and keep
the residual (`oi_resid`). Question: is the OI effect an attention/volatility proxy? Pass = `oi_resid` keeps
|t| >= 2.58 with >= 4 of 6 years the same sign at h1 AND h5 (R2's own bar). Fail = it is mostly the proxy. Either
way the quintile spread is reported against a 60 bps long-short round trip; a cost-aware `factor_backtest.py` arm
is only owed if R2b passes.

R2c (written 16:40 IST after R2b PASSED, before R2c ran): the cost-aware book on the same panel. Long the lowest
quintile of `oi_pct_all` and of `oi_resid` (the negative IC says low OI change outperforms), entry next open, exit
close at h5 and h10 on non-overlapping dates, net of 0.30% round trip, minus the panel's equal-weight mean. Pass =
mean > 0 with t >= 2.58 and >= 4 of 6 years positive, on all dates and ex-expiry-week. Only a pass justifies
switching `mc_stock_futures_oi_fetcher` to all expiries.

## Not rerun (forward arms, one look each)

- Gap-up entry delay to 15:15 (AF-20261126-15): verdict at 150 graded days. Status only.
- Intraday blend without breakout (AF-20261126-10): graded on the first 20 sessions from 2026-11-27; about 4 exist.
- Breakout sizing shadow (AF-20261111-02, `sizing_shadow_arm.py`): forward, frozen protocol. Status only.

## New: next-day news sentiment (N1), protocol of the 2026-09-26 test

Tags read from `news_sentiment_items.symbols_json` (the source the AF-20261130-04 tagging fixes corrected),
parsed exactly as the link builder does, NOT from `news_symbol_link`: on 2026-12-02 that index still held 4,076
links the corrected tags no longer support (AF-20261202-07). Sentiment = `news_sentiment_items.sentiment_score`,
mean per (symbol, IST date of `GREATEST(published_at, fetched_at)`), 2026-08-01..2026-12-01 (timestamps before
August are backfill). Limitation: the name-matching fix applies to items tagged after it; older items carry the
old tagger's output except the rows the cleanup repaired. Entry next session open. Two returns: next session open-to-close, and next open to
the following open. Universe ADT >= Rs 10 cr (20-session median traded value from `stock_ohlcv`), price >= 20.
Statistic: cross-sectional rank IC per date, t over dates. Edge bar: |t| >= 2.5 (four new tests: N1 x 2 returns
counted with N2/N3 below) AND same sign in both halves AND long top-decile net of 0.30% round trip beats the
universe mean at t >= 2. Prior: IC -0.029, t -3.73 (no edge). Secondary, not graded: the same statistic on the
old `news_symbol_link` tags, to show how much the mapping fix moves it.

## New: sector-relative 5-day return (N2) and 5d-minus-20d delivery trend (N3)

Signal at the close of D; entry D+1 open; returns D+1 open-to-close (h1) and D+1 open to D+6 open (h5, every 5th
date only so windows do not overlap). Window 2024-01-01..2026-12-01. Universe as N1.

- N2: stock 5-session close-to-close return minus the median of its sector (`nse_stocks.sector`, current
  membership: hindsight, accepted because sector labels rarely change) over the same 5 sessions; sectors with
  fewer than 5 names that day are dropped. Two-sided.
- N3: mean `deliv_pct` over the last 5 sessions minus the last 20 (`nse_universe_history`). Prior on 2021-2026
  period-level data: IC +0.019, t 5.4, top decile loses after costs.

Bar for each (N2/N3 x h1/h5): |t| >= 2.5, both halves same sign, AND the better tail decile, long-only net of
0.30% round trip, beats the universe mean at t >= 2. Ordering without the book is reported as "ranks, does not
pay", which is the existing verdict class.

## R6: re-grade N2 / N3 with the shared module (written 17:10 IST, before R6 ran)

`src/server/signal_eval.py` (AF-20261202-12). Owner asked for the standard method after the N2/N3 runs; those
results are known, so this is a methodology re-grade, not a fresh test, and is reported as such.
Gate on the harness first: the module's mean daily IC for N3 h1 must reproduce R5's +0.0195 within 0.0005, or
nothing else in R6 is read. Then, for N2 and N3 at h1 (step 1) and h5 (step 5): (a) IC with a Newey-West t (lag
max(h-1, bandwidth)); (b) the better tail decile with turnover-aware cost (0.30% round trip on the share of
names that changed); (c) the same after neutralising the signal by sector and by log ADT and 20-day volatility.
Family = the 8 book tests (2 signals x 2 horizons x raw/neutral); pass = Holm at 5% AND net excess > 0 AND >= 2
of 3 years positive. Placebo (within-date shuffle) reported beside each IC.

## R7: one combined book instead of one signal at a time (written 18:20 IST, before R7 ran)

Owner asked to proceed with the combined-signal test I proposed. Stated limits first: the two components, their
signs and their individual ICs all come from the 2024-2026 window R6 already read, so this is NOT out-of-sample.
A pass is a hypothesis for a forward arm, never evidence of an edge. The F&O-only OI signal is excluded
(different universe); no other component is added, so there is nothing to select.

- Panel and eligibility exactly as R6 (ADT >= Rs 10 cr, price >= 20, 2024-01-01..2026-12-01, sector from `nse_stocks`).
- Score = mean of the two per-date percentile ranks of (-`rel5`) and (`dtrend`), both required.
- Harness gate before anything is read: the module's mean daily IC for `rel5` at h5 must reproduce R6's -0.0286
  within 0.0005.
- Reported: rank correlation between the two components' daily ranks; combined IC at h5 with Newey-West t (lag 4);
  placebo IC.
- Books (long the top decile of the score, h5 non-overlapping, 0.30% round trip charged on names that change):
  A = rebuilt every period; B = 30% hold buffer (`hold_q=0.30`). Two tests, Holm at 5%.
  Pass = Holm AND net excess over the universe > 0 AND >= 2 of 3 calendar years positive.
- If A and B both fail, the verdict is "combining does not rescue it". If either passes, the only permitted
  follow-up is a pre-registered forward shadow arm; no weight or published score changes.

## Not testable

Order-book imbalance during continuous trading: no stored source (only `preopen_stock_snapshot` at 09:08, which
R1's H2 already covers). Needs a new data source first.
