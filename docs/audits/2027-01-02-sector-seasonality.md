# Do sectors repeat in the same calendar month? No sign of it, and trading it loses money (AF-20270102-04)

2 January 2027. Rules, written and pushed first (commit 3abb063e): `2027-01-02-sector-seasonality-preregistration.md`. Run once: `research/out/sector-seasonality-20270102/output.txt`.

**Verdict: both tests FAIL, losing after costs.** Picking sectors by how they did in the same month of earlier years was no better than picking them at random, even before costs. Nothing in
the app changes.

## Result
Each month from January 2016 to December 2026 (132 months), using only earlier years. Held groups less the average group.

| Test | Before costs | After costs | t | 95% range after costs | First / second half | Years above zero | Fake calendars that did as well | Verdict |
|---|---|---|---|---|---|---|---|---|
| T1 best 3 of 10 to 12 sectors | -0.01% a month | -0.37% | -2.01 | -0.74% to -0.01% | -0.57% / -0.17% | 27% | 34.5% | **FAIL, loses after costs** |
| T2 best fifth of 14 to 54 industries | -0.04% a month | -0.45% | -2.16 | -0.86% to -0.04% | -0.58% / -0.32% | 45% | 40.8% | **FAIL, loses after costs** |

- **Does a season exist? Not seen.** With the month numbers shuffled inside each year, 34.5% and 40.8% of 1,000 tries did as well as the real calendar; 5% or less was needed.
- **Does it pay? No.** The loss is the trading cost: about three quarters of the book changes every month.
- The best-ranked sectors made +0.98% a month after costs (industries +0.74%); the average labelled share made +1.35% before costs.
- The lowest-ranked groups did not lag either (-0.07% in both tests), so there is no avoid rule.
- Counting the dropped overnight moves as real changes nothing (-0.40% and -0.48%).

## January (history, not a forecast)
Excess over the average labelled share, 2011 to 2026:

| Sector | Average January | Januaries ahead | t |
|---|---|---|---|
| Energy | +2.33% | 11 of 16 | 1.64 |
| Information Technology | +1.45% | 10 of 16 | 1.16 |
| Real Estate | +1.15% | 8 of 16 | 0.62 |
| Financials | +0.23% | 8 of 16 | 0.30 |
| Materials | +0.23% | 9 of 16 | 0.47 |
| Consumer Discretionary | +0.16% | 8 of 16 | 0.31 |
| Utilities | -0.27% | 7 of 16 | -0.26 |
| Industrials | -0.31% | 10 of 16 | -0.55 |
| Consumer Staples | -0.77% | 7 of 16 | -0.98 |
| Healthcare | -0.96% | 6 of 16 | -0.82 |
| Telecommunications | -1.60% | 5 of 14 | -1.64 |
| Media & Entertainment | -3.00% | 2 of 7 | -2.10 |

With shuffled months the best sector of a fake January averages +1.51%, and +2.59% or more one time in twenty. Energy's +2.33% is inside that.

**One line looks better and does not count.** In the 11 Januaries of the test the three chosen sectors beat the average sector by +1.09% before costs (t 2.70, 9 of 11). It was registered as a
line that cannot pass. It is one month of twelve in two tests; a reading this good turns up by luck in about one of four such sets (my estimate). The industry version of the same month points the other way
(-0.42%). It is not a lead and is not to be tested again on these years.

## Limits
- A small season cannot be ruled out. A month effect of about 1% a sector would have been seen in 90% of runs (industries 67%), one of 0.5% mostly not. After costs, the smallest gain this sample
  could prove is about 0.5% a month for sectors and 0.6% for industries.
- Sector labels are today's. 14% of liquid shares in 2016 and under 5% from 2021 have no label and are left out.
- Only shares trading Rs 5 crore a day or more were tested.

## To run it again
`share_cache.py` in `research/out/edge-diagnosis-20261228/` makes `shares.pkl`; then `study.py build`, `control`, `dry` and `real` as its first lines say. About a minute in all, without `shares.pkl`.
