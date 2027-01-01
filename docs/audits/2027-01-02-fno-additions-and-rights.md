# After joining the F&O list, and after going ex-rights: results (AF-20270102-05)

Rules: `2027-01-02-fno-additions-preregistration.md`, committed first (d42780bb). Run once on 2 January 2027. Output: `research/out/fno-additions-20270102/output.txt`.

## Verdict under the rules

| Test | Less 20 similar shares, 20 sessions | To 2018 / from 2019 | After Holm | Similar shares do as well | Verdict |
|---|---|---|---|---|---|
| Joins the F&O list, 275 events, 29 months | -0.99% (t -1.88) | -1.49% / -0.63% | p 0.070 | 13.5% of draws | **FAIL** (not proven) |
| Goes ex-rights, 97 events, 66 months | **-4.01%** (t -3.41, range -6.3% to -1.7%) | -2.90% / -4.43% | p 0.002 | 0 of 1,000 | **PASS (avoid)** |

Before costs; an avoid rule has no trade to pay for. Against the average eligible share: -0.94% and -3.83%. The share's own return: -0.73% and -3.24%.

**In plain words:** do not buy a share in the four weeks after it goes ex-rights. 71% of them did worse than similar shares. Joining the F&O list tells you nothing proven: the shares had already risen
3.0% more than similar ones in the 20 sessions before, and what follows is too small for this sample (it would detect 1.3% about half the time).

## Checks made after reading the result (`checks.txt`); they do not change the verdict

- **Not a price fault.** From the exchange's raw opening prices the average event is -2.44%, against -2.47% as used.
- **Not a few bad cases.** Without the 5 worst events -2.96% (t -2.60). First event of each company only -3.71% (t -2.70). By half-year -3.54% (t -3.71). 14 of 16 years are negative.
- **Recent years are less sure.** From 2024: -3.50%, t -1.52, with 2026 at +4.1%.
- **The fall looks temporary.** It builds over the first 10 sessions (-3.75%), and sessions 21 to 40 give +2.61% (t 1.78). By 60 sessions nothing is left. That fits holders selling to fund the issue, or swapping into the
  cheaper right, but the reason itself was not tested.

## What this is and is not

- A reason to wait, not a short sale: cash shares cannot be sold short overnight.
- **Not a buy rule.** "Buy about 20 sessions after the ex-date" was seen in a reference line after the run. It is a new idea and would need its own rules and dates that have not been used.
- It touches few shares: 12 to 21 liquid rights issues a year in 2024 to 2026.
- One look on one history. It was the second test registered, suggested by the same reading that suggested the first, and hundreds of ideas have been tried on this data. A forward test is the next step, if the owner agrees.
  At this size and spread about two years of months are needed to see it again at t 2. The dates are already stored (`stock_corporate_action_history`, type `rights`, weekly).
- Shares that **leave** the F&O list did 2.54% worse than similar ones after their last futures day (t -2.59, 162 events, 57 months). Reference only, no verdict.

Nothing in the app, the scores or stored data changed.
