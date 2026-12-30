# Holding the better-ranking model's picks for 20 sessions: 2013 to 2020

31 December 2026. Rules, written and committed first: `2026-12-31-hold-20-sessions-preregistration.md`. Run once: `research/out/hold-20-sessions-20261231/output.txt`.

**Verdict: NOT PROVEN.** The picks beat the average liquid stock by about half a percent per 20 sessions after costs, but the result is too weak to rule out luck,
and a one-line momentum rule did just as well. Nothing in the product changes.

## Result, 2013 to 2020 (98 separate periods, median 290 stocks)

Figures are % per 20 sessions above the average liquid stock.

| List | Before costs | After costs | t | p | 95% range | First / second half | Share replaced |
|---|---|---|---|---|---|---|---|
| A: top tenth, made new each time | +0.82 | **+0.57** | 2.16 | 0.059 | -0.02 to +1.17 | +0.26 / +0.89 | 75% |
| B: same, stocks kept while in the top 30% | +0.69 | **+0.55** | 1.96 | 0.086 | -0.08 to +1.18 | +0.22 / +0.88 | 43% |
| Random picks | +0.04 | -0.26 | | | | | 91% |
| *Reference:* 12-month momentum, top tenth | +0.68 | +0.56 | 1.84 | 0.107 | -0.12 to +1.24 | +0.10 / +1.02 | 35% |

- Both tests met every condition except the one that rules out luck (Holm at 5%): both halves were above zero, 6 of 8 years were above zero, and the picks made money in themselves
  (+1.61% and +1.58% per period after costs, against +1.03% for the average stock).
- At a cost of 0.50% the gain is +0.44% and +0.47%.
- The model does rank stocks: rank correlation +0.075 (t 4.7). Ranking the whole list well is easier than making money from the top of it.

## Later years, for reference only

| List, after costs | 2021 to 2022 | 2023 to 2026 |
|---|---|---|
| A | +0.59 (t 1.57) | +0.32 (t 1.58) |
| B | +0.62 (t 1.80) | +0.30 (t 1.35) |
| Top 50 names | +0.60 (t 1.56) | **+0.22 (t 1.05)** |
| 12-month momentum | +0.78 (t 1.61) | +0.99 (t 3.46) |

**The lead that prompted this test shrank.** The +0.51% found on 30 December for the top 50 is +0.22% here for 2023 to 2026. This version includes companies that later died, keeps extreme returns,
sells at a price that could really be had, and has 32 inputs instead of 44. Which of these made the difference was not tested.

## What it means
1. **The model adds nothing visible over plain 12-month momentum.** Momentum earned about the same after costs in 2013 to 2020 and more in the later years, from one input and with
   less than half the trading of list A. Momentum is not proven either: its earlier tests here stop at about t 1.7 at this size of stock, and a registered test on 2011 to 2020 failed
   (+0.18%, t 0.61). That test was built differently from the line above; why the two differ was not examined. Its strong 2023 to 2026 figure is a reference line, not a test.
2. **Waiting for proof will not settle it soon.** If the true gain is about 0.5% per period, about 110 separate periods, or nearly nine years, are needed just to reach t 2.
3. **Holding longer is still the better direction.** On 30 December the same kind of model earned +0.04% after costs over 5 sessions. That compares two different tests, so it is a hint, not a result.
4. No other list size, holding time or model will be tried on these years to rescue this. That was fixed in advance.

## Limits
- 2013 to 2021 had been read once before with a close relative of this model at a 3-session hold, so the years were not untouched.
- Results for a suspended company use its last price, and today's costs are used for all years. Both flatter the figures slightly.
- Counting all 57 unexplained overnight price moves as real, which is harsher than the evidence supports, gives +0.51% and +0.47%.
- The comparison is with the average liquid stock, which itself cannot be bought free of cost. It is not a comparison with an index fund, and tax is not included.
