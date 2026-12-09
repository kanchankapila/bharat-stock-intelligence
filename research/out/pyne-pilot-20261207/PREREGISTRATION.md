# PyneCore pilot: 10 indicators + 5 strategies on NSE daily bars - pre-registered 2026-12-07 ~19:20 IST, before any pilot result was read

Ledger: AF-20261207-03. Pilot scope: feasibility plus a first descriptive read. **No PASS is possible from

> Renumbered 2026-12-08 (after freeze, text above unchanged): this session's AF-20261207-01/-02/-03 collided with rows committed by another session and are now AF-20261207-07/-08/-09 in `docs/audit-findings.md`.
this run**; at most it nominates scripts for a separate pre-registered test.

## Software and selection (frozen)
- `theonetrade/pynecore-strategies` @ 13f6388 (MIT), compiled scripts run unchanged with their authors' default
  inputs; `pynesys-pynecore` 6.16.3 (Apache-2.0) in an isolated venv, NOT added to this repo's requirements.
- Eligible pool (mechanical filter, before choosing): bit-exact category, Pine source carries the
  "Mozilla Public License 2.0" header, no `request.security`, no library `import` (169 strategies, 153 indicators).
- Chosen strategies (trend families the 23 market-lab setups do not cover): KAMA (`h8cfMnVH`), Gaussian channel
  (`erJi1tWf`), Chandelier exit (`yca6gmSk`), PMax long/short (`v6Ws9H9j`, long trades only), AlphaTrend (`3wdQu7P3`).
- Chosen indicators (oscillator / filter families not already in `feature_store`): Laguerre RSI (`B094baNp`),
  TTM Squeeze Pro (`0drMdHsO`), QQE (`0vn4HZ7O`), Range Filter (`lut7sBgG`), AlphaTrend (`o50NYLAZ`), Gaussian
  channel (`WpVY7GKW`), ZLSMA (`3LGnSrQN`), RedK TPX (`v8sBugsW`), Cumulative delta volume (`vB1T3EMp`),
  Fisher RSI (`SWMIQVzR`).

## Panel
- Local Mac `stock_ohlcv` (same panel and survivorship caveat as AF-20261207-02's PREREGISTRATION.md).
- Universe: the 100 ACTIVE symbols with the highest mean traded value (close x volume) over calendar 2022 bars,
  among symbols with >= 1,000 stored bars. Selection uses 2022 data only; everything is graded from 2023-01-02.
- Each symbol's full history is exported to CSV (IST-midnight timestamps) and converted with `pyne data convert-from`.

## Indicators
- Value = the first plotted output column that is not constant over the panel. If its median ratio to close is in
  [0.5, 2] it is a price level and the value used is close / level - 1; otherwise the raw value.
- Outcome: open(t+1) -> open(t+11) return (symbol's own bars). `signal_eval.daily_rank_ic` (min_n 30) and
  `signal_eval.ic_summary(ic, 10)`; Holm over the 10 indicators at 0.05 on `ic_summary`'s calibrated `p_cal`.
- Label per indicator: **ORDERING** if Holm-significant and both chronological halves of the IC series have the
  same sign as the mean; otherwise **NONE**. Ordering is not an edge; no book is graded here.

## Strategies
- Long trades with entry on or after 2023-01-02, from each script's `_trade.csv` (entry/exit price as filled).
- Per trade: return minus the equal-weight mean of the 100 symbols' close-to-close return over the same dates,
  minus `round_trip_cost_bps(notional=1e6, trade_type="delivery", participation_rate=participation_from_adt(adt), adt=adt)`
  (adt = trailing 60-day mean traded value at entry).
- Reported: trades, mean gross and net excess, mean holding days, and a Newey-West t (lags 20) on the series of
  per-entry-date mean net excess. Descriptive only. A strategy is **nominated** for a proper pre-registered test
  only if mean net excess > 0 and t >= 2.

## Feasibility
Count of (script, symbol) runs that completed vs failed, with the failure messages.

## Consequences
No dependency, table, feature, weight or ranker change on any result of this run.
