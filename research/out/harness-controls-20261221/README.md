# Can our tests pass anything? Harness and data controls, 2026-12-21

Question from the owner: ideas from reputable sources fail almost every test here. Is the code or the data wrong?
Pass marks below were written before the run. Read-only.

| Control | What it checks | Sound if |
|---|---|---|
| C1 prices | `stock_ohlcv` one-day returns against NSE bhavcopy close / prev_close, names at Rs 5 cr or more | at least 99% of name-days within 0.1 percentage points |
| C2 real fund | a Nifty200-Momentum-30-style book built from `stock_ohlcv` against the listed ETF MOMOMENTUM, both in excess of NIFTYBEES | weekly excess-return correlation of 0.6 or more, and the same sign of total excess |
| C3 factor harness | `factor_backtest.run_backtest` on a planted score of known strength mixed into real prices | a zero-strength score shows about zero gross; gross excess rises with strength; a strong one is significant |
| C4 setup harness | the 23-setup grader on random entries with a planted gain of 0, 0.3, 0.5, 1.0 and 1.5% per trade | 0 never passes; 1.5% always passes. The gain it detects 80% of the time is its real sensitivity |
| C5 web view | the same 23 setups seen the way a web article shows them: no benchmark, no cost, and with entry on the signal bar | descriptive |

If C1 or C2 fails, the data is wrong. If C3 or C4 fails, the code is wrong. If all hold, the failures are real or the sample is too small, and C4 says which.

## Results (run 2026-12-21, 15:20 to 15:35 IST)

**Answer: one real data defect and one misleading verdict label were found and fixed. Neither turns a failed idea into a passing one.**

| Control | Result | Pass mark |
|---|---|---|
| C1 prices | 99.66% of 1,105,232 name-days within 0.1 points (99.9% in 2021-2024, 99.35% in 2025, 99.18% in 2026) | met |
| C2 real fund, first run | excess correlation 0.21, fund return -62.8% | not met |
| C2 real fund, amended | weekly excess correlation 0.80 (12-week 0.85); both ahead of NIFTYBEES (ours +148.6%, fund +86.1%, NIFTYBEES +70.0%, 2022-07 to 2026-12) | met after an amendment |
| C3 factor harness | gross excess per 21 sessions: 0.03% at IC 0, 0.44% at 0.02, 0.64% at 0.03, 1.06% at 0.05, 2.10% at 0.10 (theory for 0.05 is about 1.03%) | met |
| C4 setup harness | gain 0 never passed at any size; 1.5% passed 98-100% | met at 5,000 and 20,000 trades; 98% at 1,500 trades, against a mark of always |
| C5 web view | below | descriptive |

**The C2 amendment was made after seeing the first result.** Bhavcopy `prev_close` is not adjusted for ETF unit splits, so the fund showed one-day
moves of -80% and +15%. Days with an ETF move above 12% are dropped. Our book is an approximation: equal weight, chosen by traded value. It beat
the fund by about 62 points, so our prices flatter momentum if anything. They do not hide it.

**Two C1 differences are not defects.** The 965 mismatches on 2026-11-09 come from the 2026-11-08 Muhurat close, which we leave out on purpose. The
378 days that differ by more than 5 points are mostly splits that bhavcopy leaves unadjusted.

**The defect.** From 2025-05-12, 1,056 names step down by 1.07% on average, because two Yahoo writers stored dividend-adjusted prices in a table
that is adjusted for splits only. `scripts/repair/repair_dividend_basis.py` finds 106,074 such bars in 1,051 names. The 23 setups were graded again on
repaired prices (`out_c5_repaired_prices.txt`): still 0 of 23 pass, and no net figure moved by more than 0.10 points.

**What the tests could have missed.**
- 23 setups, 10 sessions: the smallest gross excess each could prove was 0.69% to 1.50% a trade. The largest measured was 0.49%. With 5,000 trades, a true
  gain of 0.5% passes 13% of the time and 0.75% passes 80%.
- Monthly factor book, 5.8 years, top 50: an IC of 0.03 reached t of 2 in 3 of 20 runs, 0.04 in 11 of 20, 0.05 in 18 of 20. The planted score turns over 94% a
  month; a slower factor pays less cost and is a little easier to detect.

**Judgement added after the results, not a registered rule:** split the 23 failures by net t. Two lose after costs at the bar a
winner would have to clear (t of 3.07, corrected for 23 tests): pullback to the 50 SMA and the Supertrend flip. Eight more lean negative (t of -2 or
below, uncorrected; two setups swap sides of that line on repaired prices). Thirteen cannot be told from zero, including "3 down days in an uptrend",
the EMA20/SMA50 cross, the golden cross and VCP. The "clearly loses" label printed in the output files uses the looser line. Figures: `out_c4c5.txt`.

**Why the web view looks better (C5).** Any eligible stock on any day gained 0.65% on average over the next 10 sessions with a 49% win rate. The setups shown
without cost or benchmark gained 0.38% to 1.31% with 47% to 54% wins. Most of what an article shows is the market rising.

**Real funds on the same kind of idea.** Thirteen factor and index ETFs against NIFTYBEES since each listed: the best is value (MOVALUE), +15.1% a
year at t 2.01, which does not survive 13 tests. Nifty200 Momentum 30 is -2.0% a year. Start dates differ, and prices exclude NIFTYBEES dividends.

**Not covered:** the 2011-2020 deep-history study (its own loader), the intraday and Instagram tests (their bars have an open repair, AF-20261221-05), and
option or fundamental inputs.

Files: `load.py` caches prices, `c1c2.py`, `c3.py`, `c4c5.py`, `fix_basis.py`; `first_run_c1c2.txt` is the unamended C2 output.

**Later the same day (16:04 IST):** the repair was applied to production (AF-20261221-11). The figures above were measured before it.
