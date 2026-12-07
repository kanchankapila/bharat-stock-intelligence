# PyneCore strategies on NSE daily bars: results (run 2026-12-07)

**Bottom line (my judgement, not the pre-registered rule): none of these strategies is worth integrating.**
Three pass the frozen rule, but their profit depends on how a daily bar's price path is assumed.

Setup: 449 public strategies from `theonetrade/pynecore-strategies` (commit 13f6388), 199 large NSE stocks,
long side only. "Net excess" is the yearly return above holding all 199 equally over the same days,
after 0.30% round-trip cost. Selection 2022-2024, confirmation 2025 to 2026-12-07. Rules: `PREREGISTRATION.md`.

## 1. Pre-registered outcome

| | Selection | Confirmation |
|---|---|---|
| Median net excess, % a year | -4.1 | -3.7 |
| Strategies with positive net excess (of 272 eligible) | 47 | 35 |
| Clearly better than holding (t above 2) | 4 | 5 |
| Clearly worse than holding (t below -2) | 105 | 85 |

**3 of 272 pass:**

| Strategy | Trades | Selection net (t) | Confirmation net (t) |
|---|---|---|---|
| hybrid_rsi_breakout_dashboard | 18,072 | +50.1% (12.4) | +41.0% (7.1) |
| super_8_30m_btc | 5,946 | +17.3% (5.8) | +9.8% (2.6) |
| pure_morning_2_0_candlestick_pattern_doji | 3,715 | +16.3% (4.1) | +18.0% (3.5) |

449 = 346 run + 77 using `request.security` + 23 using `lookahead_on` + 3 over the 300 s limit.
Of the 346 run, 74 had too few days to judge (22 of them never traded).

## 2. Checks added after seeing the results

These are not part of the frozen rule and do not change section 1.

All three passers exit with stops that fill **inside** the day's bar (90-97% of exits). A daily bar does not
say whether the high or the low came first, so the engine assumes a path.

| | As filled: selection / confirmation | Exits moved to that day's close |
|---|---|---|
| hybrid_rsi_breakout | +50.1 / +41.0 | -26.9 / -28.6 |
| super_8 | +17.3 / +9.8 | -5.3 / -3.8 |
| pure_morning | +16.3 / +18.0 | -9.7 / -7.8 |
| **Control: random entries, hybrid's exit** | **+30.2 / +17.2** (t 16.2 / 10.6) | -11.1 / -7.4 |
| Control: random entries, same stop in correct units | -0.4 / -0.2 | -0.6 / -0.2 |

- Entries with no information earn +30% a year with hybrid's exit. The exit rule's fills produce the money.
- hybrid passes a price distance where the engine expects ticks, so on NSE's 0.05 tick its stop is about
  20 times tighter than the author's formula suggests.
- Re-grading **all** strategies with exits at the close: **0 pass**.
- Dropping each passer's five best stocks lowers the figures (super_8 confirmation +9.8% to +5.9%) but
  leaves all of them positive, so one bad price series is not the cause.

"Exit at the close" is a different exit, not the strategy's true result. Only intraday bars could say what
these stops would really have filled at.

Seven strategies stay positive in both periods under both fill rules. None of them is clearly better than
holding (t above 2) in both periods.

## 3. Deviations and limits

- The rule said fills happen at the next open. 145,835 of 1,563,352 entries (9%) did not, because some
  scripts place stop or limit entry orders.
- 41 strategies first failed because the harness could not print emoji in their alerts. They were rerun
  after the fix, before any strategy return had been read.
- Delisted companies may be missing, which can flatter both the strategies and the benchmark.
- No adjustment for size, sector or volatility. Scripts ran with their default inputs, many tuned for crypto.
- What differs between strategies is mostly cost: net excess ranks alike across the two periods (0.63),
  gross excess much less (0.23).

## Files and rerun

`results.csv` (frozen, all 346), `results_exits_at_close.csv` (section 2), `export.py`, `run_strategies.py`,
`analyze.py`, `fill_check.py`, `controls/`. The strategy corpus is not copied into this repo (mixed licences,
some non-commercial). `export.py` needs the database; the runner uses a separate venv with PyneCore 6.12.1.
