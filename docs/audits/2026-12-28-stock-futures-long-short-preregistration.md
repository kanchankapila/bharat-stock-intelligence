# Pre-registration: ranking stocks with futures, long and short, on real futures prices (2026-12-28)

Written and committed before any futures price was joined to a ranking, and before any 2011-2020 row was scored. Owner request 2026-12-28: "yes, test the
futures lead on real futures prices". Script: `research/out/edge-diagnosis-20261228/futures_test.py`. Read-only; nothing here changes a weight, a label or a page.

## Why, and what has been seen
`research/out/edge-diagnosis-20261228/README.md` re-read a walk-forward model on 2023 to September 2026: among stocks with futures the best tenth beat the worst
tenth by 0.29% to 0.35% over 3 sessions on **share** prices, about +0.11% after a 0.20% round trip (t 1.7) in the version below. That version was the better of two looked at. So 2022-2026
cannot confirm it. **2013 to 2021 has never been scored by this model and is the test.**

## Data
- Shares: NSE daily files, 2010-10 to 2020-12 (`C:/Users/amitk/nse-bhav-archive`), then `nse_universe_history`; series EQ. Returns are chained from NSE's own previous close, so splits and bonuses
  make no seam. Delivery: NSE delivery files 2011-2020, then `nse_universe_history`. A renamed company starts again; stated, not corrected.
- Futures: open, high, low, close, volume and open interest of every stock and NIFTY contract, NSE daily F&O files, 2011-01 to 2026-12-24. The test waits until every year is downloaded.
- Only the two nearest expiries of each stock are used for open interest and volume, as in `stock_futures_eod_history`. A share file whose inside date differs from its file name (holidays) is dropped.

## Model: the one that produced the lead (`research/out/edge-diagnosis-20261228/futures_book.py`), not tuned again
One deliberate change: inputs with no history before 2021 are left out.
- Inputs known at the close of session D: the price, volume, delivery and futures inputs of that study's `panel.py` (options, insider and results inputs are the ones left out), each turned into a rank within the day.
- Trained on every share with a 20-session median traded value of Rs 5 cr or more and a close of Rs 15 or more. Target: return from the open of D+1 to the close of D+3, minus the day's average, clipped at 1% and 99% of the training rows.
- `HistGradientBoostingRegressor(max_iter=120, learning_rate=.05, max_leaf_nodes=16, min_samples_leaf=400, l2_regularization=10, random_state=0)`, refitted each January on all earlier rows, 8 sessions of gap. First inputs 2011-10, first test year 2013.

## Book
- Every 3 sessions, among shares whose near-month future traded that day. Skip a date with fewer than 60 such names.
- Go short a name when it enters the worst 10%, close when it leaves the worst 30%. Go long on entering the best 10%, close on leaving the best 30%. Equal weight inside each side.
- Trades at the **futures open** of D+1; the window is measured to the futures open of D+4. Contract: the nearest expiry on or after the session of D+4. A held name that changes contract pays one more round trip.
- A held name left out of a window (next two rules) is treated as closed: it earns nothing there and pays a new round trip if it comes back.
- A name with a split, bonus or other price adjustment by NSE between D+1 and D+4 is left out of that window (ex-dates are public beforehand). A contract without a traded open on either day is left out and counted.
- Cost: a full round trip on every new name and every roll. **0.20%** is the rate that decides (our cost file gives 0.204%). 0.10%, 0.15% and 0.30% are printed beside it.

## Tests: 2, Holm at 5%, one-sided
The windows do not overlap, so p comes from `signal_eval.calibrated_nw(series, horizon=1)`; its two-sided p is halved when the mean is above zero and is 1 minus half of it otherwise.
- **T1.** Long side minus short side, net, 2013-2021.
- **T2.** Short side against an equal amount of NIFTY futures bought, net, 2013-2021 (the skill sits with the losers, and one index contract replaces 20 longs). NIFTY pays 0.12% at each roll.

**Pass, for each:** Holm-significant; net mean above zero in both halves (2013-2016 and 2017-2021) and in at least 6 of the 9 years; and net mean above zero on 2022-2026 as well.
A pass means a forward paper run and nothing more. A fail closes the idea: no other holding period, cut-off or universe is tried to rescue it.

## Checks that void the result
- Labels shuffled within each date must give a gross long-short mean within two standard errors of zero.
- The median absolute gap between the futures return and the share return of the same window must be under 0.30%.
- More than 5% of positions lost for a missing open.

## Reported without a test
Rank correlation, results by year, turnover, the cost at which the net is zero, worst drawdown, results with NIFTY falling and rising, and the money needed for one lot of each name at 2026 lot sizes.
Not modelled: the F&O ban list (no new positions in a stock over its limit), margin calls, and taxes on profit.

## Amendment 1, 2026-12-28 17:30 IST, before any row was scored
The Data section says returns chained from NSE's previous close carry no split or bonus seam. **That is wrong**: the file's previous close is the raw one (RELIANCE 2017-09-07: previous close 1,645.40, open 823, a 1:1 bonus).
- On an ex-date in `ohlcv_adjustment_factors` the previous close is multiplied by the factor when that lands nearer the day's open than the raw one does. Of 996 ex-dates with a price row, 951 match within 12%.
- With no recorded factor, an opening gap below -20.5% or above +30% is treated as a demerger, split or rights issue missing from the table: the chain restarts at that open. Counted in the output. (-20% is the ordinary price band, so -20% openings stay as real losses.)
- "Price adjustment by NSE between D+1 and D+4" means either of these on sessions D+2 to D+4.
- Funds (ISIN starting INF, names ending BEES or containing NIFTY) are left out. Futures contracts are matched by expiry month, because an expiry date can move for a holiday.

## Amendment 2, 2026-12-28 18:00 IST, after a run on shuffled labels only, before any real ranking was scored
The shuffled-label run (889 windows, 2018-2021 still missing) gave a gross long-short of +0.029% (two standard errors 0.077%), so that control passes. **The check "futures and share returns within 0.30%" failed: 0.424%.**
Cause, measured without any ranking on 60,571 stock-windows (`gap_check.py`): the median gap is 0.45% from open to open and 0.18% from close to close, 0.14% to 0.24% in every year. Shares open in the 09:00 auction, futures at 09:15. The prices
and the joins are right; the check compared two different moments.
- The check now compares close of D+1 to close of D+4, limit still 0.30%. The open-to-open figure is printed beside it. **This is a judgement made after a check failed**, and is to be named wherever the result is quoted.
- Nothing else changes: trades stay at the futures open.
