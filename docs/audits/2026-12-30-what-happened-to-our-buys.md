# What happened to our Buys, by holding period

30 December 2026, for the owner. Source: `call_attribution`, calls since 1 September (intraday since 30 September). Finding AF-20261230-20.

**In short: no holding period has a proven profit after costs. Our Buys beat a random stock a little more often than chance, but the
average Buy still lost money. "Wrong pick" is what almost any losing stock looks like, so it does not point to a fault to repair.**

A **hit** means the stock beat the average liquid stock (Rs 1 crore or more a day) after a 0.50% round trip. **Random pick** is how often any
liquid stock did that on the same days. **Windows** are independent periods: under 20 is LOW-DATA, too few to trust.

| Held | Buys graded | Hit | Random pick | Against the average stock, after costs | Money made or lost per Buy | Windows |
|---|---|---|---|---|---|---|
| Same day | 9,489 | 31.5% | 29.0% | -0.55% | -0.60% | 60 |
| 5 sessions | 14,305 | 46.6% | 40.9% | -0.02% | -0.47% | 14.4, LOW-DATA |
| 21 sessions | 10,252 | 50.8% | 42.9% | +1.10% | -0.44% | 2.7, LOW-DATA |
| 63 sessions | 2,702 | 51.3% | 42.1% | +3.51% | -1.53% | 0.3, LOW-DATA |

## Same day
- **Users never saw these Buys.** The intraday safety gate is closed: none of these days' final lists showed a Buy. We grade what it held back.
- The gate is right to stay closed. Before costs these picks were 0.05% worse than the average stock, so cheaper trading would not save them.
- The 2.5-point lead over a random pick is within its error (3.4 points). This is the only horizon with enough days for a verdict.
- 81% of our misses lagged their sector, against 75% for any stock's misses: a small real weakness in these picks.

## Short term, 5 sessions
- Before costs our Buys beat the average stock by about 0.48%. The 0.50% cost takes all of it.
- 64% of misses are "wrong pick" and 20% "too slow". But **88% of our misses lagged their own sector, and so did 89% of any stock's misses.**

## Long term, 21 and 63 sessions
- These are the same published Buys held longer. The platform has no separate long-term list that is graded.
- The gain over the average stock comes from a falling market. Over 21 sessions the average stock fell 1.5% and our Buys stood still, so after costs
  they lost 0.44%. Over 63 sessions it fell 5.0% and ours fell 1.0%.
- 63 sessions is one stretch of time (calls from 1 to 23 September). It says nothing yet about the next one.
- Causes cannot be compared with 5 sessions. "Too slow" needs 126 sessions to judge a 63-session hold, and longer holds meet more dividends and stops.

## What separates a wrong pick from a hit
46 comparisons, each within the same day, using only facts known before buying. Three had a p-value under 0.05, about what chance gives. None is a rule.

| Fact | What we saw | Next step |
|---|---|---|
| Traded value | At 5 sessions, Buys above Rs 50 crore a day hit 49.5%, smaller ones 43 to 44% | Stocks we did not pick show the same step (44% against 38 to 39%), so it is size, not our skill. The paper test AF-20261225-02 already covers it: wait |
| Score | Wrong picks scored slightly lower at every horizon (2 to 6 points of rank) | Too small and too few windows. No weight change |
| Sector | Healthcare had fewer wrong picks and Energy more, at 5 and 21 sessions | Both horizons use the same weeks, so this is one observation. Look again at 20 windows |
| Market regime | No difference same day; 4 windows or fewer per regime at 5 sessions | Cannot be judged yet |
| Engine agreement | No difference | Drop it |

## What this means
- Fixing "wrong picks" is not a clear target. The gap to close is cost: about 0.5% a trade against a 5-session advantage of the same size.
- No weight, label or size was changed, and no frozen test was read.
- The Friday message now shows every holding period beside its random-pick rate. The 5-session figure reaches 20 windows in early February 2027,
  the 21-session one in 2028.
