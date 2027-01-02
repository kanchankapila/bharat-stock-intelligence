# A jump in delivered shares: does the direction of the price matter?

2 January 2027, AF-20270102-20. Rules: `docs/audits/2027-01-02-delivery-jump-preregistration.md`, pushed as d6412945 before the run. Output: `research/out/delivery-jump-20270102/run.txt`. Run once.

**Answer: not proven in any direction, and nothing to buy on.** Delivery of 3 times the usual level or more, 2011-2026, NSE shares trading Rs 5 crore a day or more, bought at the next open and held 5 sessions.

| Price that day, against the average share | Less 20 similar shares without a delivery jump | 2011-2020 (unseen) | 2021-2026 (partly seen) | Less the average share, after 0.50% | Verdict |
|---|---|---|---|---|---|
| Up 3 points or more | +0.14% (t 1.6) | +0.02% (t 0.2) | +0.28% (t 2.8) | -0.72% | FAIL, not proven |
| Down 3 points or more | -0.18% (t -1.5) | -0.17% (t -0.9) | -0.19% (t -1.4) | -0.79% | FAIL, not proven |
| Within 1 point | +0.11% (t 1.7) | +0.03% (t 0.3) | +0.21% (t 2.6) | -0.29% | FAIL, not proven |

The test could find an effect of about 0.21%, 0.28% and 0.15% half the time. A smaller one may exist; it would not cover the 0.50% cost.

## What the reference lines show (none can pass)
- The groups do not clearly differ from each other on the same days: up less down +0.16% (t 1.0), down less flat -0.31% (t -2.1, p 0.06).
- The gains for up and flat days come from 2021-2026, the years looked at before. The unseen years show nothing.
- Falls with 5 times the usual delivery: -0.43% (t -2.5) against similar shares. One of 30 such figures printed for delivery jumps, chosen after the fact, so not a finding.
- Three times the usual volume **without** a delivery jump did worse than similar shares in all three groups (up -0.37%, t -2.4; down -1.26%, t -2.3, only 157 cases; flat -0.35%, t -1.7). Heavy trading that buyers do not
  keep may be the weaker sign. It was a reference line, so it would need its own registered test on new data.

## What follows
- The line beside the ten stocks stays information in a neutral colour: how large delivery was, what the price did, check the news. It is not a caution and not a buy signal.
- No score, label or stored data changes. Do not rerun with another threshold, length or group on these years.
