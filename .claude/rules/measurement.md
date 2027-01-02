---
paths:
  - "{src,scripts,migrations}/**/*{backtest,Backtest,factor_,accuracy,Accuracy,performance_tracker,calibrat,_edge}*"
  - "docs/measurement-history.md"
---
# Measurement Discipline

Read before quoting, comparing or acting on any accuracy, win-rate, IC or backtest number.

This file holds the method and the current verdicts, one line each. The derivation, the frozen pre-registrations and every
superseded reading are in `docs/measurement-history.md` (search by `AF-` id or factor name; never load it whole). A verdict
here is a dated reading on a stated sample. Re-run it before a decision depends on it.

## Current state of the edge (read from production 2026-12-21)

**Nothing on this platform has a demonstrated edge that a cash investor can hold after costs.** The published ranking orders
stocks slightly better than chance, and that ordering has not yet paid for its own trading.

| Question | Reading | Status |
|---|---|---|
| Does `unified_score` order next returns? (`factor_edge_history`, open entry, dated by `generated_at`, run 2026-12-20) | rank IC +0.021 at 1d (p 0.001, 74 dates), +0.046 at 5d (p 0.003), +0.065 at 10d, +0.069 at 21d | 1d `no edge` (under 0.03); the rest LOW-DATA (14.2 / 6.7 / 2.7 effective dates). The panel mixes weight changes |
| Do published Buys beat the universe after 0.50%? (frozen forward test since 2026-10-06, run 2026-12-17) | 5d -0.06% a trade (t -0.25), 10d +0.63% (t 1.6), 21d +1.26% (t 1.1); the top 1% by score is worse than the published set at 5d (-0.46%) | LOW-DATA (8.6 / 3.8 / 1.3 effective dates) |
| Do they win more often than a random pick? | 5d long: 41.5% against 41.9%, average trade -0.61% against -0.60% | no |
| Do Buys closed at stop, target or deadline win more than random stocks with the same levels? (`plan_ledger`, since 2026-10-06, run 2026-12-24) | 38.1% against 34.4%, lift 3.7 points ± 10.3; average trade -0.68% against -1.01% | LOW-DATA (3.5 effective dates) |
| Would a selective book pay? (`paper_book`, 34 forward sessions) | +5.0% excess, better than 87% of random books; the bar is the 95th percentile and 60 sessions | LOW-DATA |
| Does any re-weighting beat the published blend? (`ranker_challenger_gate`) | none of 7 arms; closest is re-blend plus volatility veto, IC +0.022, t 2.60 against a bar of 2.64, on 16 effective dates | LOW-DATA |
| Does the ML engine contribute? | no: `ml_score` has a daily standard deviation of 0.01-0.04 against a floor of 3.0, so it is dropped from every blend | the published score is confluence plus technical |

Most of the ranker's history is one stretch of tape (2026-08 to 2026-12). On a 2021-2026 rebuild of its price-based part, the
IC was +0.003 to +0.014 at 5d (AF-20261008-29), so treat the live IC as regime-dependent until it has seen a sustained rise.

**What is realistic.** Published equity factors reach a rank IC of about 0.02-0.05. Here an IC of 0.05 has been worth
+0.03% to +0.15% gross per 5 sessions, and a round trip costs more than that. So the constraint is signal strength per unit of
turnover. Another indicator of the same kind does not help: 196 feature columns carry about 16 independent signals (2026-10-05).

## What counts as an edge

Each step is necessary and none implies the next. Name the step a claim has reached.

1. **Ordering.** Per-date rank IC with a calibrated p-value. `factor_edge.py` prints `USABLE` for |IC| >= 0.03 and `ic_p` < 0.05
   with at least 20 effective dates and 50 symbols (owner ruling 2026-12-11, AF-20261210-15). It is one test per column, not
   corrected for how many columns were tried. Verdicts stored before that date used an AUC rule and are not comparable.
2. **A long-only book pays after costs** on names the platform serves, against the equal-weight mean of the same universe and
   against NIFTY 500. The top-minus-bottom spread is descriptive: retail cannot short cash equities overnight.
3. **It survives the number of things tried.** Holm across the tests registered together, and hundreds of ideas have been tested
   on this data, so a lone |t| near 2 is a lead. Expect |t| of about 3 (a judgement made 2026-12-21, not a registered rule), or a deflated Sharpe above 0.95 with the honest trial
   count, before calling anything new an edge (`signal_eval.holm`, `benjamini_hochberg`, `deflated_sharpe`).
4. **It repeats on data that did not suggest it**: a pre-registered out-of-sample or forward test, with both halves and most years
   the same sign.

Only a result past step 4 may change a weight, a size or a label, and that is an owner decision recorded in the ledger.

## The panel spec (use this exact recipe, every time)

**Universe**
- Build it point in time from `nse_universe_history` (all series, includes names that later stopped trading), not from today's
  `nse_stocks` or `core_universe` flag. `stock_ohlcv` alone is survivorship-biased. Follow renames, or history restarts.
- Primary floor: trailing median traded value of Rs 5 cr a day and price of Rs 15, the rule for the served list (a judgement made
  2026-12-21; earlier readings here used Rs 1 cr). Report Rs 10 cr
  or Rs 25 cr beside it. The harnesses default to Rs 1 cr (`--min-adt` is in rupees; pass 50000000), and the frozen forward test
  stays at Rs 1 cr. Several effects here exist only below Rs 10 cr.
- Drop `is_suspect = 1` bars and closed-session rows. Grade `unified_recommendations_history`, never the served table.

**Timing**
- Enter at the next session's open after the information was public. Delivery data, bhavcopy and post-close filings are next-day
  information; date fundamentals by the filing's `broadcast_ts`, never the period end. A close-entry IC is an upper bound.
- Date the ranker by `generated_at`. `computed_at` is the session the ranking is for, one session later.
- A buy at a close or open locked at the upper price band cannot be filled, nor can a sale at the lower band. Report the share of
  entries with close = high on a band; excluding them cut the best-looking setup from +1.59% a trade to +0.28%, and to -0.09% on 2024-2026 (AF-20261221-04).
- No same-day exit for BE, BZ, ST or other trade-to-trade series. F&O stocks changed their closing time on 2026-08-03 and again on
  2026-12-07 (`market_semantics/ontology.yaml`, `closing-auction`); check which side a bar-based exit falls on.

**Returns**
- One price basis per window. Returns must not cross an unadjusted split, bonus, demerger or rename.
  `stock_ohlcv` is split-only. 106,074 dividend-scaled bars from 2025-05-12 on were repaired on 2026-12-21 (AF-20261221-11), so a
  study run earlier on 2025-26 bars used slightly different prices. The 23 daily setups were re-graded on repaired prices and none changed;
  other studies that use 2025-26 bars were not re-run.
- Winsorise forward returns per date at 1% and 99% for ranking work, and print the raw result beside any mean or excess built on
  clipped returns: clipping has turned t 1.6 into t 4.4 here (2026-10-21).
- Returns are price-only and pre-tax. Compare price-only with price-only: never against a total-return index.

**Costs**
- `indian_market_costs.py` is the only source for rates. A Rs 10 lakh delivery round trip is about 0.22% before slippage and
  0.24% / 0.30% / 0.51% all-in at Rs 100 / 20 / 5 cr of daily traded value; intraday 0.10% / 0.15% / 0.37%.
- Report net at 0.30% **and** 0.50% a round trip, charged on actual turnover, with one-way turnover beside it. 0.30% is too
  generous at the Rs 5 cr floor. Frozen protocols keep their own rate (forward test 0.50%, paper book 0.32%, most others 0.30%), so
  never compare two net figures without checking the cost each one paid.

**Statistics**
- Compute per date, then average. Never pool rows across dates: a pooled +0.798% became +0.098% (t 1.22) per date.
- Overlapping windows are not independent. Use non-overlapping periods or `signal_eval.calibrated_nw`; a raw Newey-West t rejects
  a true null 12-25% of the time at these sample sizes. Quote effective dates (`dates / horizon`), not dates or rows.
  `factor_backtest.py` periods are already disjoint, so do not divide those again.
- Under 20 effective dates, or under one year of book periods, the verdict is LOW-DATA. Say what effect the sample could have
  detected; "no evidence at this size" is not "no edge".
- A FAIL has two meanings; say which. **Loses after cost**: net t past the same corrected bar a winner needs. **Not proven**: anything
  nearer zero; quote the smallest edge the sample could prove (`factor_backtest` prints `smallest_provable_edge_pct`). Neither is
  tradeable. Measured 2026-12-21 (AF-20261221-10): a 5.8-year monthly top-50 book detects an IC of 0.03 in 3 of 20 runs and 0.05 in
  18 of 20; a 10-session setup with 5,000 trades needs about 0.75% gross a trade. (The split is a judgement made after those results.)
- Run a random control through the same code. It must read about zero gross. Reproduce a known result before trusting a new or
  changed harness, and add a placebo when a component joins a blend.
- The factor and 23-setup harnesses passed such controls on 2026-12-21: planted scores were recovered at the expected size, and a momentum
  book built from `stock_ohlcv` tracked the listed Nifty200 Momentum 30 ETF (weekly excess correlation 0.80, after an amendment).
  Method and limits: `research/out/harness-controls-20261221/README.md`.
- Hold out by time, purge by the label horizon, embargo. Pre-register the rule, the universe, the cost and the number of tests in
  `docs/audits/` and commit it first. One look; a failed test is not rerun with another construction to rescue it.

## Traps that have produced a wrong number here

- **Median against mean.** `factor_edge.py` centres on the per-date median, a book is judged against the mean, and Indian returns
  are right-skewed. Low volatility has a good IC and loses money. Read `top50_exc`; `<-- median-beater` marks the case.
- **Winners only.** A feature that predicts winners may predict losers equally: 8 of 40 screener tags passed on winners, 0 of 40 on
  both tails. Always grade both tails, and check size and volatility before calling anything directional.
- **Exit on the signal itself, closed trades only.** That is survivorship. Count every entry and mark open ones to market.
- **Stops and targets inside a daily bar.** Random entries with the same exit made up to +30% a year. Use the close, or intraday
  bars, and always run random entries with the same exit.
- **Excess against a falling universe.** A long can "win" by losing less. Show the long-only net return too.
- **A miss cause with no baseline.** 88% of missed Buys lag their own sector, but so do 88% of any stock's misses (AF-20261230-20). Show the random share beside it.
- **A market-level forecast disguised as selection.** Low beta looked predictive because the tape fell. Check beta.
- **A field derived from the future.** `stock_option_features_history.spot_proxy` is built from the forward price;
  `market_regimes` before 2026-08-09 was fitted on the full history. Use rule-based, point-in-time regimes for history.
- **Persisted runs mix conventions.** In `factor_edge_history`, open-entry rows are stored under a `__open_entry` suffix.
- **Reversed quantile interpolation clips nothing.** Use `quantile(p, 'higher')` for the low cut and `quantile(1-p, 'lower')` for the high.
- **Regime-conditional results** need 20 effective dates in each regime, not in total.

## Accuracy comes from realized returns, never a proxy

- The headline win rate is the **trade win rate** (owner decision, AF-20261120-03): the share of trades with a net,
  direction-signed return above zero, every resolved trade counted, one trade per entry into a call. Always quote it beside the
  random-pick rate on the same dates and the average win and loss (`forward_test_report.trade_profitability`).
- A model's CV score, a job's success status or a promotion gate is not accuracy. The active ensemble's CV AUC is 0.54.
- `signal_outcomes.label_definition` holds two labels that cannot be compared: `terminal_pct2` read 41-44% on the same window where
  `path_barrier` read 88-91%. Filter `signal_source` before any join; three writers share the table.
- `calibrated_win_probability` ranks weakly and is not a probability. It scores worse than a constant base rate (AF-20261008-45).
  Show it as a rank.
- Published stop and target plans lose about 0.6% net at every geometry tried (AF-20261008-03). The entries are the problem.
- Do not quote stop-hit rates or excursions from intraday-graded `unified_signal_outcomes` until AF-20261221-05 is closed. Re-graded
  2026-12-21, but about 2,900 grades on changed days could not be reproduced and were left alone, and 845 symbol-days still hold bad bars.

## Reverse-engineer against what actually happened

Validate a change on live data: take the real movers from `stock_ohlcv`, check what the system said beforehand, and separate a miss
from an event that was not knowable. A fix is confirmed when the production rows are right, not when the suite is green.

## Forward tests running now

Each has a frozen protocol and gets one look. Do not tune, extend or quote it early. Read status from the ledger row.

| Test | Bar | Verdict |
|---|---|---|
| Published ranking, 5d (AF-20261006-03) | 20 effective dates | ~2027-03 |
| Paper book, 10 names (AF-20261026-73) | 60 sessions, above the 95th percentile of random books, both halves positive | ~2027-01-22 at the earliest |
| Breakout-adjusted sizing (AF-20261111-02) | 60 sessions | ~2027-02-09 |
| Post-results profit-growth drift (AF-20261008-42) | 15 cohort-weeks, one-sided t 1.65 | ~2027-06-30 |
| Combined reversal and delivery book (`combo_reversal_shadow`) | futility at 52 weekly cohorts, verdict at 150 | ~2029 |
| Gap-up entry delay (AF-20261126-15) | 150 graded days | ~2027-10 |
| Closed at the high, overnight (AF-20261217-12) | about 500 event-days | ~2030 |
| Published Buys held 10 sessions, names over Rs 50 cr a day (AF-20261225-02) | early stop at 100 graded sessions, verdict at 200 | ~2027-10 |
| Turn of the month, NIFTY Next 50 (AF-20261221-02) | 24 windows | ~2028-12 |
| Falls of 3% or more on results keep lagging, avoid rule (`news_leads_shadow`, AF-20261228-10) | early stop at 30 event-weeks, verdict at 80 | ~2029-08 |
| NIFTY week after institutions raise their index-futures long share (same script) | early stop at 100 weekly windows, verdict at 250 | ~2032-01 |
| New IPOs around the anchor lock-in dates (AF-20261229-18) | 15 months of events, one look | 2028-07-31 |
| Five avoid rules as one filter on published Buys (AF-20261230-24) | early stop at 100 sessions, verdict at 200 | ~2028-01 |

## Already tested

Check here before proposing a factor. Re-testing needs a reason: more history, a different horizon, a corrected input.
"Excess" is net of costs against the equal-weight universe unless stated.

**Leads: right sign, not proven, not for sizing**

| Idea | Best reading | Why it is not an edge |
|---|---|---|
| Post-results drift on point-in-time profit growth, 21d | IC +0.034 (t 2.77) in sample, +0.023 (t 1.82) out of sample | long-only +0.26% a period, t 1.27 (AF-20261008-35) |
| Avoid bonus and split announcers for 5 sessions | -2.33% (t -4.2) on 2021-2026, -1.58% (t -2.1) pre-registered on 2011-2020 against matched stocks | an avoid rule, not a short; needs a forward run (AF-20261220-19). Shown as an entry warning since 2026-12-29 on the owner's request, before that verdict; no score or label uses it |
| Avoid stocks whose profit has the least cash behind it, 5 sessions after results | bottom fifth -0.43% before costs (t -1.99, bar 1.96), 51 weeks, 2026-12-29 | most of it is 2021-2023; -0.20% (t -0.56) on figures as first published; buying the top fifth fails (-0.18% net). Forward check to 2028-06-30 (AF-20261229-10) |
| Avoid a new IPO for 8 sessions from day 83, when the 90-day anchor lock-in ends | -2.26% against the average stock (t -4.65, 39 months, 327 events), pre-registered 2026-12-29; listings from before the rule show +0.1% on the same days | an avoid rule, not a short; one look so far (AF-20261229-18) |
| Avoid a share for 20 sessions after it goes ex-rights (AF-20270102-05) | -4.01% against similar shares before costs (t -3.41, 66 months, 97 events, 2011-2026), pre-registered 2027-01-02, frozen PASS (avoid); raw exchange prices agree | an avoid rule, not a short; one look; from 2024 -3.50% (t -1.52); gone by 60 sessions; 12 to 21 liquid cases a year. Buying after the fall is untested |
| Skip published Buys caught by any of five avoid rules, 5 sessions | kept minus skipped +0.62% (t 1.89), 2026-08 to 2026-12, LOW-DATA | no unused dates, halves disagree; skips 6.5% of Buys, so the average Buy gains 0.03% (AF-20261230-24) |
| Buy a new IPO about day 34, hold 20 sessions | +2.94% net (t 3.80), pre-registered 2026-12-29 | half the events lose to the average, a few winners make the mean, t 1.75 at Rs 50 cr: forward test only (AF-20261229-18) |
| Buy a stock joining the Nifty 500 at the next open, sell at the close before the effective date | +2.07% net against matched stocks (t 3.06, 31 months, 369 events), pre-registered 2026-12-30, frozen PASS | half the events lose, a few winners make the mean, own return +0.33% net from 2019. Joining (+0.86% net, t 1.07) or leaving (-0.77%, t -0.79) the Nifty 50 or 100 fails; leaving the Nifty 500 is LOW-DATA (-3.05%, 19 months) (AF-20261230-21) |
| Joining or leaving strategy and sector indices; all stored data used to pick among additions (AF-20261230-28) | none passes after 0.50% | rules were not registered first |
| Buy a stock up 3%+ on a day the average stock falls 1%+ (AF-20261230-28) | -1.19% over 5 sessions, t -6.90 | an avoid reading, not a buy |
| NiftyTrader 09:30 live screen for intraday, alone or with all early data (AF-20261230-29) | -0.59% after costs from 09:45 to 15:15, t -3.61; adds nothing to a model | it names strong finishers after they have moved (+6.18% by 09:30) |
| Top 20 gainers at 09:30, bought 09:45, sold 15:15, Rs 5 cr names (AF-20270101-12) | 148 sessions, June 2026 to 1 January 2027, after costs: outside the NiftyTrader screen -0.56% (t -6.3), inside -0.28% (t -3.8); already up 10% or more -1.56% (t -4.0) | not registered first. 61% of tradeable 20% circuit stocks are on these lists by 09:30, but only 1 list entry in 40 gets there |
| Gradient-boosted model on 44 stored inputs in place of today's score, 5 sessions (AF-20261230-27) | rank IC +0.072 against +0.011 (t 6.2, 177 periods, every year), top 50 +0.04% after costs (t 0.4) | ranks better, earns nothing proven; not adopted |
| Turn of the month | +0.83% a month on an equal-weight basket (t 3.99) | NIFTY 50 itself earns -0.07% net on 2011-2020; the basket cannot be traded at the assumed cost (AF-20261221-01) |
| Momentum 12-1 | 2026-12-21: +0.89% a month at Rs 5 cr (t 1.73; 1.39 at the frozen 50% clamp), +1.27% at Rs 1 cr (t 2.51; 2.02); renamed companies counted once 2026-12-23: +0.87% (t 1.69) and +1.31% (t 2.63). Superseded: +0.80% (t 1.67-1.73, Rs 1 cr) | bar is t 3.45 for 89 factors; halved at Rs 10 cr (2026-11-10); t 1.32 against NIFTY 500 at Rs 5 cr; pre-registered 2011-2020 test fails (+0.18%, t 0.61). The 300% clamp is a ruling, confirmed by the owner 2026-12-26 (AF-20261213-08) |
| Replacement model (32 inputs), 20-session hold | top tenth, 2013-2020, dead companies included, pre-registered 2026-12-31: +0.57% net per 20 sessions over the average liquid stock (t 2.16, p 0.059, 98 periods); kept to the top 30%: +0.55% (t 1.96) | NOT PROVEN; 12-1 momentum gives the same (+0.56%). Reference only: top 50 +0.53% (t 2.44) on 2013-2020, +0.22% (t 1.05) on 2023-2026 (+0.51% on 2026-12-30, within noise). No rescue variants |
| Trend template (Minervini), 20 sessions, about 80 names (AF-20261231-11) | +0.49% net a period (t 2.3, 182 periods 2012-2026, 13 of 15 years), registered PASS | adds +0.12% (t 0.8) to plain momentum; 52% of trades lose to the average share; not tested on ten names or shorter holds |
| CAN SLIM: trend template, profit growth 25%+, buying volume, market above its 200-day average (same study) | +1.22% net (t 4.2, 88 periods, 10 of 10 years), registered PASS; +0.79% to +1.01% on a wider profit source | the first source holds today's universe, so its figure is inflated; beats plain momentum by +0.5% to +0.6% from 2016 but only +0.1% to +0.2% since 2021 (t under 1); the profit rule adds 0.0% since 2021; a forward run needs about 7 years |
| Book to price | 2026-12-21: +0.51% a month at Rs 5 cr (t 1.25; 1.04 at the frozen 50% clamp), +0.67% at Rs 1 cr (t 1.67; 1.48); renamed companies counted once 2026-12-23: +0.48% (t 1.18) and +0.61% (t 1.54). Superseded: +0.67% to +0.75% (t 1.8-2.0) | negative in 2025 and 2026; vendor history may be restated |
| Sector-relative reversal plus delivery trend, 5d | +0.15% (t 1.7) | failed as registered; running forward |
| `breakout_score` as a volatility forecast | rank correlation with the size of the next move +0.09 beyond volatility (t 8.5) | says how far, not which way: sizing and stops only |
| Implied volatility as a forecast of the size of the next 5-session move, F&O shares (AF-20261231-11) | rank correlation +0.10 beyond past volatility (t 21), 6 of 6 years | says how far, not which way: sizing and stops only |

**Real ordering that does not pay after costs**

| Idea | Reading |
|---|---|
| Short-term reversal, all forms (RSI, Bollinger, 5-day return, VWAP distance, gap fade, first bar) | significant IC, weaker on liquid names, gone by 21d; the composite book loses 1.05% a month (t -3.68, 2026-12-27; superseded: 0.94%, t -3.3). Closed |
| Low volatility and low beta | good IC, negative book (-0.89% a month, t -1.90, 2026-12-27; superseded: -0.79%; -1.56% on another construction). Low beta is a market bet |
| Futures carry | IC +0.022 (t 5.7) every year; 3-8 bps a day against a round trip of about 20 bps |
| 14 futures and options inputs added to a price, volume and delivery model, 5 sessions (AF-20261231-11) | rank IC 0.027 to 0.056 (t 4.0); best fifth -0.12% net |
| Futures open-interest change, all expiries | IC -0.025 at 1d (t -10); the long book loses 0.23% per 5 sessions. 40% of it was attention. The four buildup labels (2026-12-28): long buildup -0.10%, long unwinding +0.11% over 5 sessions before costs; none pays |
| Delivery percentage and trend | positive ordering in every regime; long-only negative |
| Implied minus realised volatility | passed 2021-2024, not confirmed 2024-2026 (t -1.55). Do not quote the earlier pass |
| Order wins and results headlines, intraday | the move is over within 15 minutes; our feed lags about 13 |
| Results strength forecast (`earnings_preview`) | predicts profit growth (IC +0.39), not the price reaction (IC 0) |

**No edge, or negative after costs**

| Family | Ideas |
|---|---|
| Chart and swing setups | 23 daily setups (VCP, pullbacks, crosses, candles), smart-money structure (BOS, CHoCH, FVG, order blocks), 11 of 12 social-media setups, 20-day, 52-week and all-time highs on the next day, MoneyControl chart-pattern plans |
| Intraday | opening-range breakout, VWAP cross, first-bar momentum, pre-open imbalance, the early-hours list; the breakout ranking points the wrong way intraday; the live intraday blend with or without breakout (20 sessions, about -0.31% a trade net); waiting for a live-screener strength flag to clear, and close-of-day screener strength for the next day (2026-12-26) |
| Screeners | 0 of 1,563 individual screeners survive correction, and 0 of 528 in the pre-registered 2026-12-27 test (halves correlate -0.05); bullish consensus is negative; membership predicts movement, not direction; relabelling sentiment made it worse. Weights learned walk-forward: IC +0.023 at 1d and 5d, under the 0.03 bar, book -0.16% per 5 sessions net of 0.50% (AF-20261227-04) |
| Price factors | 1- and 3-month momentum, 1-month reversal, residual momentum, overnight return, illiquidity, cash flow against profit (t 1.74, faded), lottery demand, gap up and gap down, sector strength as a book, sector-neutral value and momentum |
| Six-month lock-in end of a new IPO | 2026-12-31, pre-registered: 107 IPOs where non-promoters holding 10% or more of the company come free (read from exchange filings), 8 sessions from day 175: -0.37% against the average stock (t -0.48, range -1.88 to +1.14); no link with the size of the non-promoter unlock (promoter shares not counted); buying afterwards +0.27% net (t 0.30). No fall of the 90-day size, though one of 1.9% cannot be ruled out. An earlier look at all listings from day 180: -0.09% (t -0.16). Separate from the 90-day date above |
| Futures position limit and F&O ban (AF-20270101-07) | 2027-01-01, pre-registered, 2010-2026, 5 sessions against the average futures stock, before costs: a ban starts -0.01% (t -0.05), a ban ends -0.03% (t -0.16), the tenth nearest the limit -0.17% (t -2.10, fails Holm). A weak first day after a ban starts (-0.72%) is given back by day five; reference only |
| Joining the F&O list (AF-20270102-05) | 2027-01-02, pre-registered, 2011-2026, 20 sessions against similar shares, before costs: -0.99% (t -1.88, 29 months, 275 events), not proven; the sample detects 1.3% about half the time. The rise comes before (+3.0% in 20 sessions) |
| Peer Sympathy and Echo (AF-20270102-08) | 2027-01-02, pre-registered, 2011-2026, against similar shares, before costs: a laggard after a same-sector share jumps 5%, +0.048% over 2 sessions (t 2.09, fails Holm), +0.045% over 5 (t 1.29); Echo (last 10 days against the share's own past), +0.070% over 5 (t 1.21). Each is at most a seventh of the 0.50% cost; random past stretches do as well as Echo's |
| Delivery jump by price direction (AF-20270102-20) | 2027-01-02, pre-registered, 2011-2026: delivered shares 3 times the 5 sessions before, 5 sessions held, against similar shares, before costs: price up 3 points +0.14% (t 1.6), down 3 -0.18% (t -1.5), within 1 +0.11% (t 1.7). None passes; nothing at all in 2011-2020 for up and flat |
| Share issuance | companies whose paid-up capital grew 5% or more in a year, bonus issues removed (+0.07% a month, t 0.32, wrong sign), and buying after buybacks (+0.22% net, t 0.85); 2013-2026, Rs 5 crore names (2026-12-29, AF-20261229-15) |
| Momentum, profit growth and low volatility averaged | top fifth, monthly, 2013-2026: +0.24% a month net (t 1.23), below momentum alone (AF-20261229-18). The two-part blend failed on 2026-11-10 |
| What target-reaching Buys share | 2026-12-31: 53 facts, 298 winners of 2,876 swing Buys, checked on all liquid stocks 2022-2026. Only a high put-call open-interest ratio passes as a pattern, and its best fifth loses 0.24% / 0.53% a trade (halves) after 0.50%. A near target is reached more often and earns no more; the target rate also follows the market after entry (`docs/audits/2026-12-31-winners-vs-losers.md`) |
| Seasonality | same-month averages, NIFTY month timing, a seasonal filter on momentum. Sectors, 2027-01-02, pre-registered, 2016-2026 (AF-20270102-04): best 3 sectors by the same month of earlier years -0.37% a month net (t -2.01), best fifth of industries -0.45% (t -2.16), both about zero before costs; shuffled months do as well |
| F&O changes (2026-12-31, AF-20261231-11) | calls gaining on puts (wrong sign, IC -0.015), rollover with the trend, price + open interest + delivery up above the averages (-0.62% net), Nifty futures build-up, Nifty when VIX is above real volatility. Same-day links are strong (Nifty put/call 0.75), next-day about zero |
| Flows and positioning | insider net buying, promoters buying, selling or pledging and a rising promoter holding (2026-12-25), ticket size (inverted), smart-money composite, FII and client futures positions, stock and index put-call ratio, option skew (wrong sign), futures basis (its early `USABLE` faded as dates were added) |
| Analysts and vendors | target upside (negative), estimate and target revisions, broker buy calls (about 0 over 20 sessions, LOW-DATA; the earlier -1.2% counted one call several times), MarketsMojo call, Trendlyne metrics, concall tone |
| News and plan alerts | next-day sentiment, on corrected tags; the 15-minute stop, target, gap and bad-news alerts on published Buys, to the next close (AF-20261222-62); major NSE filings and broker buy-call headlines bought 20 minutes later, 3 sessions (order wins -0.66% gross, t -2.40, -0.98% net; 2026-12-28, AF-20261228-05); order wins bought 60 seconds after release (-0.20% net in 15 minutes, 561 events; AF-20261228-13) |
| News combined with other data | 2026-12-28, `research/out/news-combinations-20261228/`: results news with price, volume, delivery and profit change; 1,914 pairs and triples of 28 signs; 20 kinds of NSE filing with ten conditions (2021-26); one model on every long-history input; margin funding and reported short selling. No BUY rule passes net from 2024 on (success 43-50%). AVOID passes: up 3 points or more on the market, -0.28% in 3 sessions before costs (t -7.85); with no results in 20 sessions -0.38% (t -7.63) |
| Models | `win_probability` (small IC, 74-88% turnover per 5 sessions), `ml_breakout_probability`, `movement_probability`, `cs_ranker`, `online_sgd`, the BiLSTM (0.51-0.52 with purged folds; any earlier figure was leaked) |
| Scoring-logic fixes to confluence: volume points only on up days, momentum and 200-day counted once (AF-20261231-16) | 2027-01-01, pre-registered, 2011-2026, top 50 after 0.50%: corrected minus current -0.003% at 5 sessions (t -0.19), +0.020% at 10 (t 0.71); no measurable difference, not adopted |
| Capitulation triple | long-only +0.16% a day (t 1.08), 2026 -0.47%, negative above Rs 25 cr. This was once called the platform's validated edge; it is not (AF-20261026-73, AF-20261126-13) |
| Overlays and structure | regime-conditioned reversal, a trend filter on momentum, hysteresis, longer holds, beta hedge, liquidity weighting: none turns a weak signal into an edge. Long the best tenth and short the worst tenth with real stock futures, 3 sessions: +0.11% net a window 2013-2021 (t 1.4), -0.05% 2022-2026 (2026-12-28, AF-20261228-14). A rank buffer cuts turnover and is worth using for execution |

## Not testable

- **Consensus surprise and revisions as history:** archived revisions start 2026-10-24 and stored surprise fields are empty.
- **Mutual-fund and foreign holding changes:** about five usable quarters.
- **Piotroski F-score and asset growth point in time:** the dated filings lack 7 of the 9 inputs, and balance sheets by year are not held. Studied 2026-12-30, not worth fetching:
  about +2% a year expected in liquid names, before costs, against 3.0-4.4% (t 1.96) or 4.2-6.1% (t 3) provable on 2013-2026 with a monthly top-fifth book (AF-20261230-26).
- **Continuous-session order-book imbalance:** no history. One-minute order flow is stored from 2026-12-21 (AF-20261221-07).
- **Fundamentals from vendor snapshots:** daily rows since 2026-06-30 are only two or three independent quarters.
  `return_on_equity` collapsed from 86% to 6% coverage between 2026-07 and 2026-09-20; do not grade across it.
- Judge any source by dates per symbol and its dense span, not by `min(date)`.

## Population boundaries: never pool across these

| Date | What changed |
|---|---|
| 2026-08-18 | a 0 in a ranker component score could mean "engine did not run" before this |
| 2026-08-31, 09-14, 10-26 | `cs` and `smart_money`, then `dl`, then `breakout` left the blend |
| 2026-09-10 | `feature_store` held per-symbol scaled values before this; readings taken earlier are void |
| 2026-10-06 | the reward gate became advisory: names ranked per batch rose from 1,482 to 2,328 |
| 2026-11-06 | confluence percentile now uses the tradeable universe |
| 2026-11-12 | technical signals carried the previous session's bar before the evening run of this date |
| 2026-11-23 | screener capture records full membership; it missed about half before |
| 2026-12-11 | `USABLE` rule changed from AUC to IC with a p-value |
| 2026-12-14 | ET Marketstats screener lists stopped at 100 names until 2026-12-11; that day's 72,955 "new" memberships are the cap lifting |
| 2026-12-21 | `unified_recommendations` holds about 950 liquid names only |
| 2026-12-22 | `factor_edge` counts only sessions that produced an IC, and `hit_auc` is averaged per session instead of pooled |
| 2026-12-26 | `mc_broker_reco` and the `mc_broker_*` columns counted one call under several brokers before this (AF-20261226-01) |
| 2026-12-28 | `technical_signals.adx` on nightly GRID rows is Wilder ADX; before, an unsmoothed 14-bar DX (AF-20261227-10). `quant_scores_history` also stops carrying about 200 stocks whose values froze on 2026-08-24 (AF-20261227-01) |
| 2027-01-02 | 42 screener labels corrected (AF-20270102-30): on the same data, confluence STRONG or better rises from 893 to 1,279 stocks; `quant_scores` list ranks, `rank_composite` and the model's `screener_*` features (stored per day, old rows not rebuilt) step too |
| 2027-01-02 | stocks that had left a vendor list no longer count as members (AF-20261231-14): about 13,500 stored rows; list counts, confluence scores, long-term `stock_scores` and the `screener_*` features step down (old rows not rebuilt) |

## Recording a result

1. Commit the script and output under `research/out/<name>/` and the narrative in `docs/measurement-history.md`.
2. Change **one line** here: the row in "Already tested", or the table at the top. Do not append a dated section to this file; it
   grew from 32 KB to 250 KB that way. `claude-config.test.mjs` fails above 40 KB.
3. Never edit a frozen protocol or its recorded outcome. If you judge a result differently after seeing it, write the frozen outcome
   and your judgement separately and label the second one.
4. Update `.claude/skills/trade-desk/references/edge-inventory.md` in the same change if a trading verdict moved, and the term's
   `status` and `evidence` in `src/shared/glossary.json` (the app shows them to the user).
