# Rules set before the test: do sectors repeat in the same calendar month?

Written 2 January 2027, before any seasonal result was read. Script: `research/out/sector-seasonality-20270102/study.py`. The owner allowed this one test on
2 January as an exception to "repairs only until 31 January".

**Decision it improves:** whether the calendar month may influence which sector a one-month buy comes from (short term to a month).
**Who reads it:** the owner, and "Already tested" in `.claude/rules/measurement.md`. Nothing in production reads it.
**Check that it works:** fake calendars and planted effects through the same code (below).

## What was already known
- Seasonality of single shares failed on 2016 to 2026 (AF-20261221-03). Share choice by season is closed and is not repeated here.
- Buying strong sectors failed as a book. Sector seasonality has never been tested here, and no sector result by calendar month was read before writing this.
- Read beforehand: how many shares and groups there are each year, the month-to-month spread of sector indices, and the controls.

## Data
NSE daily files, October 2010 to 1 January 2027, later-dead companies included, funds removed, recorded splits applied. A share counts when its 20-session median traded
value is Rs 5 crore or more and its close is Rs 15 or more on the last session before the month. Each group is the plain average of its shares.
- **Sector labels are today's** (`nse_stocks`), matched by symbol, then by ISIN. Shares with no label are left out of the groups and of the average they are compared
  with: 333 of the 2,304 shares that were ever liquid, 56 of them still trading. They are 22% of liquid shares in 2011, 14% in 2016, 9% in 2019 and under 5% from 2021.
- **57 unexplained overnight moves** in liquid shares (below -20.5% or above +30%, no recorded split) are left out of the price chain. Most look like splits or demergers, but a
  real crash could be among them, so one printed line counts them all as real.

## The two tests
At the last session of each month, rank the groups by their average excess return in the coming calendar month over **all earlier years** (at least 5). Excess means
against the average labelled share, each month's share returns clipped at 1% and 99%. Buy at the next open and hold to the first open of the month after. Equal money per
group, equal money per share inside it. A share locked at its limit at the open cannot be bought. Returns in the book are not clipped.
- **T1, sectors:** 13 broad sectors, at least 5 shares each (10 to 12 qualify). Hold the top 3.
- **T2, industries:** the finer industry label, at least 3 shares each (14 qualify in 2016, 54 in 2026). Hold the top fifth, at least 3.
  The minimum was first 5 shares; it was lowered to 3 after counting groups (53 months had fewer than 10), before any return was read.

Months January 2016 to December 2026, 132 separate months. **Measured:** the held groups less the average of all qualifying groups, after 0.25% a side on the shares
actually bought and sold.

## How it is judged
**PASS** needs all of: above zero after costs and one-sided t test significant by Holm over the two tests at 5%; both halves above zero; at least 60% of years above zero;
still above zero after costs against the average labelled share; and a gross result that at most 5% of 1,000 **fake calendars** reach. A fake calendar deals the twelve
month numbers at random inside each year, so it keeps every other habit of a sector and removes only the season.
- **FAIL, loses after costs:** the whole 95% range is below zero. **FAIL, not proven:** anything else.
- A pass earns a forward test, never a weight or a label. A fail is not rerun with another look-back, count of groups or sector list.

Separately, and not a pass: **does a season exist at all?** Yes only if the gross result beats the fake calendars at 5%, Holm over the two tests. A fail after costs can come from trading
costs alone, so the two answers are reported apart.

## What the sample can show (controls and a dry run on a fake calendar, before this was written)
- With fake calendars the gross result is -0.09% (T1) and -0.08% (T2) a month; the net test reaches its bar in 0 of 200 runs.
- The book is mostly new each month: bought plus sold is about 1.5 (T1) and 1.6 (T2) times its value, so costs take 0.37% and 0.41% a month.
- **Does a season exist (gross):** a planted month effect of 1% a group (standard deviation) is found in 90% (T1) and 67% (T2) of runs, one of 0.5% in 10% and 6%.
- **Does it pay (net):** the 1% effect passes in only 26% and 4% of runs, a 1.5% effect in 98% and 88%. The smallest net result proved four times in five is about 0.5% (T1) and 0.6% (T2) a
  month, or 0.9% and 1.0% gross. Anything smaller stays unproven.
- The sector baskets follow the matching NSE indices: correlation of monthly excess 0.59 to 0.85 over 124 months.

## Printed, but cannot pass
The held groups' own return after costs, beside the average labelled share and the NIFTY 500; results by year; cost of 0.15% a side; the lowest-ranked groups; January alone (11 Januaries); and the January history of every sector and the top and bottom industries, 2011 to 2026,
next to what the best group of a fake January shows. The January table answers the owner's question about this month and is history, not a forecast.

## Known limits
Labels are today's, so a company that changed business is filed under its present one. Price returns without dividends. A suspended share keeps its last close.
Only the Rs 5 crore floor is tested; Rs 10 and Rs 25 crore are not.
