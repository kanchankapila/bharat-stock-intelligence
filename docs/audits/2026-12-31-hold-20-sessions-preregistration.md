# Rules set before the test: holding the better-ranking model's picks for 20 sessions, 2013 to 2020

Written 31 December 2026, before any return of this test was read. Script: `research/out/hold-20-sessions-20261231/`.

**Decision it improves:** whether a short-term list (about a month) from the replacement ranking model deserves a forward test.
**Who reads it:** the owner, and "Already tested" in `.claude/rules/measurement.md`. Nothing in production reads it.

## Why
On 30 December the replacement model's top 50, held 20 sessions, made +0.51% per 20 sessions over the average liquid stock after costs (t 1.54, 43 separate periods,
2023 to 2026). That was a reference line, too weak to act on. The same idea is tried here on earlier years.

## What was already known
- A close relative of this model was read on 2013 to 2021 on 28 December: 3-session hold, stock futures, rank correlation +0.058, and it failed after costs. So these years
  are not untouched. The 20-session, buy-only result on them has not been read.
- The 28 December rules closed the futures long and short book to rescue attempts. This is not that book: shares only, buying only, and the lead came from a later test.
- Counts of liquid shares per year were read before writing this (173 a session in 2013, 352 in 2020). No return was.

## Data
NSE daily files, October 2010 to December 2026, companies that later died included, funds removed. A stock counts on a day when its 20-session median traded value is
Rs 5 crore or more and its close is Rs 15 or more. Same 32 inputs as the futures test (price, volume, delivery, futures); the earlier model had 44, but options, insider
and results data do not exist before 2021. A renamed company starts again as a new one.

## The test
- **Model:** settings copied unchanged from 30 December. Refitted each January, only on returns that had ended by then. First fit uses October 2011 to 2012.
- **Trading:** ranked after the close, bought at the next open, sold or renewed at the open 20 sessions later. A stock locked at its limit at the open cannot be bought.
  Four books started five sessions apart, so the start date does not matter. Equal money in each stock. The cost (0.324% for a full change) is charged on the share replaced.
- **Test A:** the top tenth of the day's list, made new each time. **Test B:** the same, but a stock already held stays while it is in the top 30%, to cut the cost.
  Tenths, not 50 names, because 50 is 29% of the 2013 list and was 6% of the recent one.
- **What is measured:** return after costs minus the average liquid stock, 2013 to 2020, about 98 separate periods.

## How it is judged
For each of A and B:
- **PASS:** above zero after costs; passes Holm at 5% over the two tests (p from `calibrated_nw`, overlap 4 starts); both halves above zero; own return after costs above zero;
  at least 60% of the years above zero. A pass earns a forward test, not a place in the product.
- **LEAD DEAD:** at or below zero after costs, or the 95% range lies wholly under the earlier +0.51%.
- **NOT PROVEN:** anything else.

No other holding time, cut-off, list size or model is tried afterwards to rescue a fail.

**What the sample can show.** The earlier result implies a spread of about 2.2% per period. With 98 periods, a true +0.51% would reach only about t 2.3, and gains under about
0.45% cannot be told from luck. The shuffled run says about 0.21%, which is too hopeful because random picks have no style of their own.

## Printed, but cannot pass
- 2021 to 2022, and 2023 to 2026. The second shows whether the earlier +0.51% survives with dead companies included and no return dropped.
- Top 50 names, 12-month momentum, the calmest tenth, and ten random lists.
- Costs of 0.30% and 0.50%; results without the most extreme 1% of returns; results by year.
- "Raw gap": 57 unexplained overnight moves in liquid shares are left out of the price chain. Nearly all look like splits, bonuses or demergers (listed in
  `build-output.txt`). This line counts every one as a real loss or gain.

## Known limits
- A stock with no opening price on the selling day is valued at its last close (0.6% of rows), which is kind to companies that were suspended.
- Kept positions are reset to equal money at no cost, and today's cost rates are used for all years; both flatter the result.

## Checks done before the real run
Shuffled returns: before costs all arms are within 0.1% of zero for 2013 to 2020, and the loss after costs equals turnover times cost. A planted 2% pattern is found by both tests (`placebo.txt`).
The script refuses the real run unless the commit holds these exact rules and scripts.
