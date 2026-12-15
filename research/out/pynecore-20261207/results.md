# PyneCore strategies on NSE daily bars: results (run 2026-12-07)

**Bottom line (my judgement, not the pre-registered rule): integrate none of these now.**
Three pass the frozen rule, but each one's exit rule makes money even with random entries, because of how a
daily bar's price path has to be assumed. How much of the three results is real cannot be told from daily bars.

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

All three passers exit with stops or targets that fill **inside** the day's bar (90-97% of exits). A daily bar
does not say whether the high or the low came first, so the engine assumes a path.

Net excess, % a year, selection / confirmation:

| Exit rule of | Real strategy | Same exit, **random entries** | Real, exits moved to the close | Random, exits moved to the close |
|---|---|---|---|---|
| hybrid_rsi_breakout | +50.1 / +41.0 | **+30.2 / +17.2** | -26.9 / -28.6 | -11.1 / -7.4 |
| super_8 | +17.3 / +9.8 | **+7.0 / +2.8** | -5.3 / -3.8 | -5.1 / -5.3 |
| pure_morning (doji) | +16.3 / +18.0 | **+24.8 / +22.9** | -9.7 / -7.8 | -14.2 / -15.0 |

What this shows, and what it does not:

- **All three exit rules produce a profit with no signal at all** (random-entry t from 2.3 to 16.2).
- **pure_morning:** random entries do better than the strategy's own. Its pass is not evidence of anything.
- **hybrid and super_8:** random entries reproduce only part of the figure (about 40-60% for hybrid, 30-40%
  for super_8). The rest could be the entry signal, or the signal picking days where the assumed path pays more.
  The random controls are not matched on trade count or holding time. **Unresolved on daily bars.**
- hybrid passes a price distance where the engine expects ticks, so on NSE's 0.05 tick its stop is about
  20 times tighter than the author's formula suggests. With the distance in ticks, random entries earn
  -0.4 / -0.2.
- Moving exits to the close turns all three negative, and **no strategy of the 272 passes**. That is a
  different exit, not the strategy's true result.
- Dropping each passer's five best stocks lowers the figures (super_8 confirmation +9.8% to +5.9%) but
  leaves all of them positive, so one bad price series is not the cause.

**No 15-minute retest result exists.** The first trade-identity check failed (887 of 1,694 trades differed across
three stocks). The 2026-12-15 code review also found that the current runner evaluates a strategy on every supplied
bar, so replacing daily bars with 15-minute bars changes signal cadence; it does not isolate fill mechanics. A
valid follow-up must freeze the daily signals and replay only execution, then pass the full daily-input identity
control before any result is read (see the review amendment in `PREREGISTRATION.md`). An earlier version of this
file also overstated intraday coverage: although the table's first date across all symbols is 2024-03-26, the bars
for the three checked stocks start on 2026-06-15, about 110 sessions.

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
`analyze.py`, `fill_check.py`, `controls/`, `make_entry_controls.py` (writes the random-entry copies outside
the repo). The strategy corpus is not copied into this repo (mixed licences,
some non-commercial). `export.py` needs the database; the runner uses a separate venv with PyneCore 6.12.1.
