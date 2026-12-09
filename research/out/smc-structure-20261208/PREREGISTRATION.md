# SMC market-structure events (price_setups.structure) - pre-registered 2026-12-08 13:08 IST, before any forward return was computed

Ledger: **AF-20261207-04**. Label: **LOCAL-PANEL** (every number from this run carries it).
Harness reused from `research/out/swing-setups-20261207/` (AF-20261207-08, renumbered from -02): same panel, eligibility,
entry, horizons, benchmark, cost model, NW t and Holm. Code frozen for this run (sha256; `run_study.py` refuses to run if
any of these differs):

- `src/server/price_setups.py` 9332299b2d0bfe8bf75a9e158b539d65f000973a5d3b5515d4e4b6985d11fb85
  (untracked at freeze; differs from the swing study's frozen ef6950b0...; this hash is binding)
- `src/server/signal_eval.py` 64c916993ed6c99b92cddafb490d37bf8ce73e5fd3bf518651ba97749aa80fc4
- `src/server/indian_market_costs.py` 6a5bb29c5c5e0d9abaea5df7b1bf92eee31173578824901fcdf4119505977f25
- `research/out/smc-structure-20261208/run_study.py` d5d3f3fde3d012d95a6c5f3e83eff5f1763cada2a73b3ffc8307d5e67e6c3fc4
- repo HEAD 4fb8c1bf

Before freezing, the script was smoke-run for load time, the point-in-time gate and per-symbol event COUNTS on one
symbol (RELIANCE); no forward return, excess or outcome was computed or read.

## Panel
- Daily bars from the LOCAL Mac Postgres `stock_ohlcv` (127.0.0.1:5432/bharat_intel), Yahoo-filled 2026-12-07 by
  `backfill_ohlcv.py`, 2021-09-24..2026-12-07, today's ACTIVE `nse_stocks` only.
- **Survivorship-biased** (only names alive today; favours long signals). A PASS here is a lead, not a result: it must be
  reproduced on the production (survivorship-aware) panel before it is quoted, featured or wired anywhere.
- Eligible (symbol, t, h): symbol has >= 400 stored bars; trailing 60-day mean traded value (close x volume, bars <= t)
  >= Rs 5 crore; no bar with |close-to-close change| > 35% and no `is_suspect = 1` bar in t-5 .. t+h+1 (the swing
  study's guard plus the panel spec's suspect filter; the guard stands in for winsorisation, as in the swing study).
- Events may fire only from bar index 260 (`price_setups.MIN_HISTORY`), the same warm-up as the swing setups.

## Events (from `structure(df, swing_n=3, zone_max_age=60)`, each value knowable at bar t's close)
| event | column rule | direction |
|---|---|---|
| bos_up | `bos_up` | bullish |
| choch_up | `choch_up` | bullish |
| sweep_low | `sweep_low` (trade under swing low, close back above) | bullish |
| fvg_bull_retest | `fvg_bull_retest` | bullish |
| ob_bull_retest | `ob_bull_retest` | bullish |
| struct_trend=+1 | state `struct_trend == 1` | bullish |
| fvg_bull_open>bear | state `fvg_bull_open > fvg_bear_open` | bullish |
| bos_down | `bos_down` | bearish |
| choch_down | `choch_down` | bearish |
| sweep_high | `sweep_high` | bearish |
| fvg_bear_retest | `fvg_bear_retest` | bearish |
| ob_bear_retest | `ob_bear_retest` | bearish |
| struct_trend=-1 | state `struct_trend == -1` | bearish |
| fvg_bear_open>bull | state `fvg_bear_open > fvg_bull_open` | bearish |

State rows (struct_trend, open-FVG imbalance) use the same "one open event per (symbol, event) at a time" rule as point
events, so a persisting state is sampled once per non-overlapping horizon window. No thresholds were tuned.

## Outcome and test
- Signal at t's close; entry at t+1's open; open(t+1) -> open(t+1+h). **Primary h = 10; secondary h = 5 (descriptive).**
- Excess = event return minus the equal-weight mean same-window return of all eligible symbols that date.
- Cost per event: `round_trip_cost_bps(notional=1e6, trade_type="delivery", participation_rate=participation_from_adt(adt), adt=adt)`.
- Per event: mean of each signal date's events -> one series over signal dates; `signal_eval.newey_west_t` with
  `nw_lags(n, h)`; two-sided normal p.
- **Bullish events** are tested on NET excess (gross minus cost): they are long entries.
- **Bearish events**: delivery cannot short, so the question is whether a held name should be avoided/exited. They are
  tested on GROSS excess and pass only if it is significantly NEGATIVE. Gross, not net: avoiding a trade incurs no round
  trip, and testing net would hand the filter the cost as free negative drift.
- **Holm** (`signal_eval.holm`, alpha 0.05) over all 14 primary (h10) tests; Holm-adjusted p reported.

## Verdict per event (frozen, h10)
- **LOW-DATA**: < 100 signal dates or span < 1 year.
- Bullish **PASS**: mean net excess > 0, Holm-significant, both chronological halves of the signal-date series > 0.
- Bearish **AVOID-PASS**: mean gross excess < 0, Holm-significant, both halves < 0.
- Otherwise **FAIL**. h5 numbers are descriptive only and cannot change a verdict.

## Gates (run first; failure stops the run before any result is read)
- **PIT gate**: for 10 random symbols (seed 1) and a random t, `structure()` on bars <= t must equal the full-history
  `structure()` on rows <= t for every column (0 differing rows).
- **Gate 0**: 20 random eligible (symbol, t) pairs (seed 0): the script's h10 forward return must equal an independent
  SQL read of `stock_ohlcv` opens to 1e-9.

## Consequences
No feature, table, ranker weight, threshold or live setting changes on any result of this run. A PASS/AVOID-PASS opens
a follow-up to reproduce on the production panel; only that could justify wiring the column anywhere.

## Amendment 2026-12-08 ~13:20 IST (written AFTER the frozen run; changes no verdict)
Why: in the frozen result every event, bullish ones included, had negative gross excess. One candidate cause was a
benchmark mismatch: events cannot fire before bar 260 of a symbol, but the equal-weight universe includes those early
bars (e.g. post-IPO first years of today's survivors). `amendment_matched_benchmark.py` (imports the frozen
`run_study.py` unchanged) re-centres gross excess on eligible bars with bar index >= 260. Result
(`amendment_matched_benchmark.txt/.json`): the benchmark gap is -0.006% per h10 window, so the hypothesis is refuted and
the frozen numbers stand; the four AVOID-PASS bearish events keep t between -2.9 and -4.0 against the matched benchmark.
Descriptive only; the frozen verdicts in `result.txt` are the result of record.

## Amendment 2026-12-08 (afternoon) — zero-control and basis sensitivity (descriptive; verdicts unchanged)

`amendment_zero_control_basis.py` (reuses `run_study.py` unchanged; frozen hashes re-checked first).
- Zero-control, h10 gross excess per date: random entries with the struct_trend=+1 events' per-date counts
  -0.012% (t -0.30), +0.002% (t +0.06), +0.043% (t +1.05) over 3 seeds, so the benchmark is sound. All eligible
  trend=+1 bars +0.026% (t 0.54), trend=-1 -0.055% (t -1.48): the negative event means come from WHEN events fire
  (the first bar of a new state, i.e. just after a break), not from the benchmark.
- Basis sensitivity (AF-20261208-22): every window touching a zero-volume bar or a >=10% basis transition found by
  `research/out/basis-scan-20261208/` removed from events and benchmark (14,665 events dropped). All 14 verdicts
  unchanged: no bullish PASS; sweep_high, fvg_bear_retest, ob_bear_retest, fvg_bear_open>bull still AVOID-PASS.
  Result: `amendment_basis_sensitivity_result.txt/.json`.
