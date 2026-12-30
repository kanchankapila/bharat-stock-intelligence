# Other indices, stocks against their sector or market, and all stored data together: results (2026-12-30)

AF-20261230-28 (written as -22, renumbered because another session had taken that id). The owner asked, after the first index-change test (AF-20261230-21): do other indices than the Nifty 500 work, is a stock that moves against its sector or the market a better
buy, and do all our other data improve the picks? **Answer: no buy rule passes. A stock that rises 3% or more on a weak market day is a clear loser over the next week.**

## This test was not registered before its result

The rules below were written in full in the script, but the script was run before it was committed. A run meant to count events only (`--coverage`) also printed the returns, because older code
loaded by the script switched that option off. After that run only the line that reads the option was moved; no rule, group, date or cost was changed. So these numbers have less weight than a
registered test. As nothing passes, no success rests on them.

## Rules, as written in the script

Next open after the news, names with Rs 5 crore or more of daily value, no purchase at a locked price band, 0.50% a round trip (0.30% also shown), one observation a month with 3 or more events, two halves with the
same sign, better than 97.5% of random draws on the same dates, at least half the events the right way. Holm correction counted as eight tests: three in the first run and five here.

| | Rule | Compared with |
|---|---|---|
| N1 | Buy a stock joining a strategy index (momentum, alpha, low volatility, quality, value, dividend), 2021 on, when funds follow them; hold to the effective date | 20 similar stocks; size, price history and volatility within 0.2 standard deviations |
| N2 | Buy a stock joining a sector or theme index, 2010 on; hold to the effective date | same |
| N3 | Avoid a stock leaving a strategy index, 2021 on; no cost | same |
| N4 | Buy a stock up 3% or more on a day the average stock falls 1% or more; hold 5 sessions | the average stock |
| N5 | Of all index additions, buy the best third chosen by a model on 61 inputs, refitted every January, 2016 on | the average stock, and all additions |

The model's inputs: returns, distance to 20-, 60- and 250-day highs and lows (resistance and support), 50- and 200-day averages, stock against sector and market, delivery, volume, quarterly profit, sales and
margins, days since results, S&P 500, crude, dollar, gold, US 10-year yield, India VIX, foreign and domestic fund flows, and market breadth.

## Results (`research/out/index-changes-all-20261230/output.txt`)

| | Months (events) | After 0.50% | After 0.30% | First half / second half | Stock's own return | Random stocks, same cost | Verdict |
|---|---|---|---|---|---|---|---|
| N1 | 30 (1,212) | +0.59%, t 1.14 | +0.79% | +0.15% / +1.02% | +0.86%, t 0.92 | -0.60%; 0 of 100 did as well | FAIL |
| N2 | 38 (408) | -0.99%, t -1.54 | -0.79% | -0.60% / -1.20% | -1.56% | -0.67%; 68 did as well | FAIL |
| N3 (no cost) | 27 (1,219) | -0.72%, t -1.65 | n/a | -1.05% / -0.37% | -0.71% | -0.12%; 10 did as well | FAIL |
| N4 | 175 (6,390) | **-1.19%, t -6.90** | -0.99% | -0.98% / -1.40% | -0.47% | -0.49%; all 100 did better | FAIL |
| N5 | 63 (839 of 2,592) | +0.98%, t 2.25 | +1.18% | +0.10% / +2.01% | +0.04%, t 0.05 | +0.59%; 9 did as well | FAIL |

- **N1** could not have passed: the joining stocks trade more than their controls (+0.29 standard deviations, limit 0.2). The planted-effect run showed this too. Its p of 0.26 fails without that condition.
- **N4 against its own sector** reads the same way: up 3% or more while the sector falls 1% or more, -0.71% before costs (t -4.47, 4,966 events). On other days, up 3% or more reads -0.31% (t -5.83). The more a stock stands out
  against a weak market, the more it gives back. This agrees with two older results: "up 3% or more, bought next morning" (-0.28% in 3 sessions) and the 5-day return against the sector, which reverses.
  It is a reason not to buy such a stock the next morning. As a rule for the app it needs its own registered test.
- **N5** picks +0.37% more than all additions (t 1.13), none of it before 2022. All additions together read +0.61% (t 2.78), with +0.26% to 2021. The picks' own return is about zero.
- Smallest effect each sample could prove: N1 1.53%, N2 1.88%, N3 1.31%, N4 0.48%, N5 1.23%. A smaller true effect in N1, N2, N3 or N5 is not ruled out.

Seen but not judged, before costs: N1 in 2010 to 2020 -0.01%; stocks leaving a sector or theme index -2.03% (t -1.98, 28 months).

## Can the test find a real effect?

`placebo3.txt`: random stocks with 3% added. N2, N3, N4 and N5 pass, N1 reads t 5.66 and fails only on the balance condition. `placebo0.txt`: random stocks with nothing added; nothing passes.

## What could not be tested on index changes

Pre-open prices start 2026-06-30, and only 93 sessions were saved between 09:05 and 09:14. The time we first saw a news item is stored from 2026-12-28 only. Neither covers enough index changes.
Sector labels are today's labels. Quarterly figures are taken as known 60 days after the quarter ends.
