# What happened to our Buys, by holding period

30 December 2026, for the owner. Source: `call_attribution`, calls since 1 September (intraday since 30 September). Finding AF-20261230-20.

**In short: no holding period has a proven profit after costs. In this sample our Buys hit more often than a random pick, but that lead is
not proven at any holding period, and the average Buy lost money. "Wrong pick" is what almost any losing stock looks like, so by itself it
does not show a fault in how we choose.**

A **hit** means the stock beat the average liquid stock (Rs 1 crore or more a day) after a 0.50% round trip. **Random pick** is how often any
liquid stock did that on the same days. **Windows** are independent periods: under 20 is LOW-DATA, too few to trust.

| Held | Buys graded | Hit | Random pick | Against the average stock, after costs | Money made or lost per Buy | Windows |
|---|---|---|---|---|---|---|
| Same day | 9,489 | 31.5% | 29.0% | -0.55% | -0.60% | 60 |
| 5 sessions | 14,305 | 46.6% | 40.9% | -0.02% | -0.47% | 14.4, LOW-DATA |
| 21 sessions | 10,252 | 50.8% | 42.9% | +1.10% | -0.44% | 2.7, LOW-DATA |
| 63 sessions | 2,702 | 51.3% | 42.1% | +3.51% | -1.53% | 0.3, LOW-DATA |

## Update, 1 January 2027: each Buy judged over its own plan

The table above holds every Buy for every period. A Buy has one plan, so from now on it is graded over that plan only: 5 sessions for a plan of days, 15 for a plan
of weeks. The money made or lost comes first, beside random stocks bought on the same days. "Beat the average stock" is the new name for "hit",
because a stock can beat the average and still lose money.

| Plan | Buys graded | Average result after costs | Random stocks | Made money | Random stocks | Beat the average stock | Random stocks | Windows |
|---|---|---|---|---|---|---|---|---|
| Days, 5 sessions | 11,705 | -0.47% | -1.00% | 42.6% | 37.7% | 47.0% | 41.1% | 14.6, LOW-DATA |
| Weeks, 15 sessions | 1,305 | -0.51% | -1.68% | 43.1% | 37.2% | 48.2% | 42.2% | 4.2, LOW-DATA |
| Same day, no longer shown | 9,504 | -0.60% | -0.54% | 30.8% | 29.3% | 31.3% | 29.0% | 60 |

- **The average Buy lost money on both plans, a little less than a random stock did.** There are too few windows to call that lead real.
- Each day counts once here. Counting every Buy once gives -0.80% against -1.33% for days and -1.68% against -2.56% for weeks: the days with the most Buys did worst.
- Same-day picks lost slightly more than random stocks over 60 separate days, the only plan with enough days to judge.

**Decided by the owner on 1 January 2027 (AF-20270101-01).** Same-day calls leave the pages and Telegram and are still recorded and graded. Pages say plainly that we
have no long-term picks; no such list will be built. The 21 and 63-session figures stay as background. This report decides what to stop showing and how
success is measured; it does not start another search for why picks fail. The Shortlist and every frozen test are unchanged.

## Same day
- **Users never saw these Buys.** The intraday safety gate is closed: none of these days' final lists showed a Buy. We grade what it held back.
- The gate is right to stay closed. Before costs these picks were 0.05% worse than the average stock, so cheaper trading would not save them.
- The 2.5-point lead over a random pick is within its error (3.4 points). This is the only horizon with enough days for a verdict.
- 81% of our misses lagged their sector, against 75% for any stock's misses. The gap was 5.9 points (± 2.6) in this sample, so these picks may be
  slightly weak inside their sector. Worth a second look on new days.

## Short term, 5 sessions
- Before costs our Buys beat the average stock by about 0.48%. The 0.50% cost takes all of it.
- 63% of misses are "wrong pick" and 20% "too slow". But **88% of our misses lagged their own sector, and so did 88% of any stock's misses.**

## Long term, 21 and 63 sessions
- These are the same published Buys held longer. The platform has no separate long-term list that is graded.
- The gain over the average stock came during a falling market. Over 21 sessions the average stock fell 1.5% and our Buys stood still, so after costs
  they lost 0.44%. Over 63 sessions it fell 5.0% and ours fell 1.0%.
- 63 sessions is one stretch of time (calls from 1 to 23 September). It says nothing yet about the next one. Those calls also came from an older
  score that used up to seven engines; since late October it uses two, so this row grades a score we no longer use.
- Causes cannot be compared with 5 sessions. "Too slow" needs 126 sessions to judge a 63-session hold, and longer holds meet more dividends and stops.

## What separates a wrong pick from a hit
46 comparisons, each within the same day, using only facts known before buying. Two had a p-value under 0.05, which is what chance gives. None is a rule.

| Fact | What we saw | Next step |
|---|---|---|
| Traded value | At 5 sessions, Buys above Rs 50 crore a day hit 49.5%, smaller ones 43 to 44% | Stocks we did not pick show the same step (44% against 38 to 39%), so it is size, not our skill. The paper test AF-20261225-02 already covers it: wait |
| Score | Wrong picks scored slightly lower at every horizon (2 to 6 points of rank) | Too small and too few windows. No weight change |
| Sector | Healthcare had fewer wrong picks and Energy more, at 5 and 21 sessions | Both horizons use the same weeks, so this is one observation. Look again at 20 windows |
| Market regime | No difference same day; 4 windows or fewer per regime at 5 sessions | Cannot be judged yet |
| Engine agreement | It differed between Buys on only 21 days. Since late October every Buy has exactly two engines | Cannot be judged from this data |

## What this means
- Fixing "wrong picks" is not a clear target. The gap to close is cost: about 0.5% a trade against a 5-session advantage of the same size.
- No weight, label or size was changed. No frozen test was read: the newest graded 5-session call is from 18 December and the paper test on large
  stocks starts on 28 December. From that date the report hides traded value, so the test stays unread until its one planned look.
- The Friday message now shows every holding period beside its random-pick rate. The 5-session figure reaches 20 windows in early February 2027,
  the 21-session one in 2028.

## Is the data behind this sound?
Stored closes since 1 September match NSE's official closes, apart from 37 names whose recorded split, bonus or rights issue explains the gap. Three faults
were found. None changes a figure in the first table by more than 0.1 point.
- **Missing sector** on about 8% of ranking history rows. Fixed; every graded Buy now has a sector (AF-20261230-22).
- **Old block deals copied onto later days**: 6,257 of 6,401 stored values. The copying is stopped and the copies are blanked (AF-20261230-23).
- **Economic calendar had no future dates.** Filled to 29 January (AF-20261204-07).
