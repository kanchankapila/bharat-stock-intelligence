# market-lab swing setups (23) - pre-registered 2026-12-07 ~18:55 IST, before any setup result was read

Ledger: AF-20261207-02. Code frozen for this run (sha256):

> Renumbered 2026-12-08 (after freeze, text above unchanged): this session's AF-20261207-01/-02/-03 collided with rows committed by another session and are now AF-20261207-07/-08/-09 in `docs/audit-findings.md`.
- `src/server/price_setups.py` ef6950b00511682f2cd78994b10398aeb6b7f11affa4084106672531ba4fb92a
- `src/server/signal_eval.py` 64c916993ed6c99b92cddafb490d37bf8ce73e5fd3bf518651ba97749aa80fc4
- `src/server/indian_market_costs.py` 6a5bb29c5c5e0d9abaea5df7b1bf92eee31173578824901fcdf4119505977f25
- repo HEAD e9240f8d (price_setups.py uncommitted at freeze; the hash above is binding)

## Panel
- Daily bars from the LOCAL Mac Postgres `stock_ohlcv`, filled 2026-12-07 by `backfill_ohlcv.py` (`--mode full`,
  then `--mode gap-fill --lookback 1900`, then `--mode indices`): Yahoo, auto-adjusted, ~5 years.
- **Survivorship-biased:** symbols are today's ACTIVE `nse_stocks` only. Every verdict from this run is labelled
  LOCAL-PANEL and must be reproduced on the production panel before it is quoted as anything else.
- Eligible (symbol, date): >= 400 stored bars for the symbol; trailing 60-day mean traded value (close x volume,
  bars <= t) >= Rs 5 crore; |daily change| <= 35% on every bar from t-5 to the exit (split / bad-print guard, as
  in market-lab). Relative strength uses the NIFTY 50 index close as stored by `--mode indices`.

## Event and outcome
- Signal at day t's close from `price_setups.swing_setups` (long only); entry at day t+1's open.
- One open event per (symbol, setup) at a time: a new signal is skipped until the previous event's horizon ends.
- **Primary outcome (h = 10):** open(t+1) -> open(t+11) return minus the equal-weight mean of the same-window
  return over all eligible symbols that date (excess), minus a per-event delivery round trip:
  `round_trip_cost_bps(notional=1e6, trade_type="delivery", participation_rate=participation_from_adt(adt), adt=adt)`
  with adt = that trailing 60-day mean traded value.
- Per setup: the mean net excess of each signal date's events forms one series over signal dates;
  `signal_eval.newey_west_t` with `nw_lags(n, 10)`; two-sided normal p; `signal_eval.holm` across the 23 setups, alpha 0.05.

## Verdict per setup (frozen)
- **PASS** only if all hold: mean net excess > 0; Holm-significant; both chronological halves of the signal-date
  series have mean net excess > 0; >= 100 signal dates spanning >= 1 year.
- **LOW-DATA** if < 100 signal dates or < 1 year; otherwise **FAIL**.
- Secondary, descriptive only (no verdict, no Holm): h = 5 and h = 20 with the same construction; gross (pre-cost)
  excess; event counts.

## Gate 0 (harness check, run first)
20 random eligible (symbol, t) pairs: the script's open(t+1) -> open(t+11) return must equal an independent SQL
read of `stock_ohlcv` to 1e-9. If it does not, stop; no result is read.

## Consequences
No ranker, weight, threshold, table or live setting changes on any result of this run. A PASS opens a follow-up
row to reproduce on the production (survivorship-aware) panel; only that could justify wiring a setup into
`feature_store`.

## Amendment 2026-12-08 (afternoon) — basis sensitivity (descriptive; verdict unchanged)

`amendment_basis_sensitivity.py` re-ran the frozen `run_study.py` with every window touching a zero-volume bar or a
>=10% basis transition in the Mac LOCAL-PANEL (AF-20261208-22, `research/out/basis-scan-20261208/`) removed from
events and benchmark: 6,980 events dropped. Still 0 of 23 pass; Pullback to 50 SMA still the only Holm-significant
result, negative (-0.446%, t -3.99). Result: `amendment_basis_sensitivity_result.txt/.json`.
