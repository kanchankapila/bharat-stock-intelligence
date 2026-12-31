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
| *Reference:* top 50 names, as on 30 December | +0.74 | +0.53 | 2.44 | 0.035 | +0.05 to +1.02 | +0.20 / +0.86 | 65% |
| *Reference:* 12-month momentum, top tenth | +0.68 | +0.56 | 1.84 | 0.107 | -0.12 to +1.24 | +0.10 / +1.02 | 35% |
| *Reference:* calmest tenth | +0.20 | -0.02 | -0.08 | 0.947 | -0.66 to +0.61 | +0.09 / -0.13 | 68% |

- Both tests met every condition except the one that rules out luck (Holm at 5%): both halves were above zero, 6 of 8 years were above zero, and the picks made money in themselves
  (+1.61% and +1.58% per period after costs, against +1.03% for the average stock).
- The original form of the idea, 50 names, gave a similar gain on these older years (+0.53%, t 2.44). It was fixed in advance as a line that cannot pass,
  so the verdict is unchanged.
- At a cost of 0.50% the gain is +0.44% and +0.47%.
- The model does rank stocks: rank correlation +0.075 (t 4.7). Ranking the whole list well is easier than making money from the top of it.

## Later years, for reference only

| List, after costs | 2021 to 2022 | 2023 to 2026 |
|---|---|---|
| A | +0.59 (t 1.57) | +0.32 (t 1.58) |
| B | +0.62 (t 1.80) | +0.30 (t 1.35) |
| Top 50 names | +0.60 (t 1.56) | **+0.22 (t 1.05)** |
| 12-month momentum | +0.78 (t 1.61) | +0.99 (t 3.46) |

**The lead that prompted this test is smaller here:** +0.22% for the top 50 in 2023 to 2026, against +0.51% on 30 December. The gap of 0.29 points is within the noise of the earlier figure
(about 0.33 either way), so it may mean nothing. The two runs also differ in many ways, and which of them matters was not tested: companies that later died are included, extreme returns are kept,
sales are at the next open, there are 32 inputs instead of 44, four start dates instead of one, a longer learning history, and the data runs to December 2026 instead of June.

## What it means
1. **The model adds nothing visible over plain 12-month momentum.** Momentum earned about the same after costs in 2013 to 2020 and more in the later years, from one input and with
   less than half the trading of list A. Momentum is not proven either: its earlier tests here stop at about t 1.7 at this size of stock, and a registered test on 2011 to 2020 failed
   (+0.18%, t 0.61). That test was built differently from the line above; why the two differ was not examined. Its strong 2023 to 2026 figure is a reference line, not a test.
   The comparison is between two averages; the difference itself was not tested.
2. **No forward test follows from this.** The rules allow one only after a pass. The frozen look at the replacement model in August 2027 is a separate test and goes ahead unchanged.
3. **Waiting for proof will not settle it soon.** Results varied by about 2.6% per period (2.2% was expected), so this sample could prove only gains of about 0.6%. If the true gain is about
   0.5%, about 110 separate periods, or nearly nine years, are needed just to reach t 2.
4. **Holding longer is still only a hint.** On 30 December the same kind of model earned +0.04% after costs over 5 sessions, but the two tests differ in more than the holding time.
5. No other list size, holding time or model will be tried on these years to rescue this. That was fixed in advance.

## Limits
- 2013 to 2021 had been read once before with a close relative of this model at a 3-session hold, so the years were not untouched.
- Results for a suspended company use its last price, and today's costs are used for all years. Both flatter the figures slightly.
- Kept positions are reset to equal money at no cost, which flatters list B most.
- Counting all 57 unexplained overnight price moves as real, which is harsher than the evidence supports, gives +0.51% and +0.47%.
- The comparison is with the average liquid stock, which itself cannot be bought free of cost. It is not a comparison with an index fund, and tax is not included.
