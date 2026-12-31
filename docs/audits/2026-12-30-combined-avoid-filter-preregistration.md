# Do published Buys do better if we skip five known bad situations? (2026-12-30, AF-20261230-24)

Written before any return was computed. Only counts were looked at. Script: `research/out/avoid-filter-20261230/run.py`; its grading code was
checked on made-up prices only (`src/server/tests/test_combined_avoid_filter.py`). One look at history, then one forward test.

## Why
Several situations have been followed by weak returns here. Each was tested alone, on all stocks. Nobody has asked whether skipping all of them
together improves the Buys we publish.

**Decision it improves:** whether a published Buy is marked "do not enter", for holds of about a week. **Reader:** the owner, through the ledger row;
`fetchEntryBlocks` in `src/server/planGuard.ts` is where a rule would go if the owner says yes. **Check:** this test.

## The five rules
A Buy is skipped if any rule holds at the close before the buying day. A session's average stock is the mean of all stocks with a median traded value of Rs 5 crore or more over 20
sessions and a price of Rs 15 or more.

| | Rule | Earlier reading | History that reading used |
|---|---|---|---|
| R1 | Up 3% or more on a day the average stock falls 1% or more | -1.19% in 5 sessions after a 0.50% cost, so -0.69% before it (t -6.90 is for the after-cost figure). Not registered before its result | 2010-10 to 2026-12-29 |
| R2 | Up 3 points or more on the average stock, no results filed in the last 20 sessions | -0.38% in 3 sessions before costs (t -7.63) | 2021 to 2026-12-24 |
| R3 | Within five sessions of the first bonus or split announcement in 30 days | -2.33% (2021-2026), -1.58% (2011-2020) against matched stocks | 2011 to 2026-12 |
| R4 | Buying day within 8 sessions from day 83 after listing, listings since 2022-04-15 | -2.26% in 8 sessions | listings 2022-04 to 2026-12-24 |
| R5 | Within five sessions of results whose cash gap is in the weakest fifth; not financial companies | -0.43% before costs (t -1.99) | results for March 2021 to September 2026 |

- **R2 is quoted wrongly in `measurement.md`** and in the request for this test. -0.28% with t -7.85 belongs to all stocks up 3 points or more. Without
  results in 20 sessions it is -0.38%, t -7.63 (the study's own README was corrected on 2026-12-28).
- **R5 differs from its study.** The study ranked each week's filers against each other, which is known only when the week ends. Here the cut is the weakest fifth of the same
  period one year earlier, which is known in advance.
- The studies held 3 to 8 sessions. Five is one common length for all, not each rule's own.

## What the counts say (`--count`, no later price read)
Published Buys, 2026-08-10 to 2026-12-18, Rs 5 crore names: 12,413 over 88 sessions, about 148 a session.

| | Buys removed | Share | Removed by no other rule | Sessions |
|---|---|---|---|---|
| R1 | 57 | 0.5% | 21 | 10 |
| R2 | 690 | 5.6% | 656 | 79 |
| R3 | 17 | 0.1% | 15 | 16 (6 stocks) |
| R4 | 0 | 0% | 0 | 0 |
| R5 | 85 | 0.7% | 84 | 20 |
| **Any rule** | **812** | **6.5%** | | 82 |

**Two things follow before any return is seen.**
1. "All rules together" is mostly R2.
2. **The filter cannot do much for the average Buy.** The gain is the share removed times the gap between kept and removed. With 6.5% removed, a gap of a full 1% adds
   about 0.07% a trade, against a cost of 0.30% to 0.50%.

## No past date is unused
Every rule was found on data that runs to the end of December 2026, and published Buys start on 2026-08-10. **So no past Buy counts as proof**, whatever the result.
History is also too short: 72 sessions qualify, 14.4 independent five-session periods against a minimum of 20. **The verdict on history is LOW-DATA, fixed now.** Scores are not
rebuilt for earlier years: those years were used to find the rules too, and those Buys were never published.

## Rules of the test
- **Calls:** Buy or Strong Buy in `unified_recommendations_history`, latest call per stock before the open, session 2026-08-10 to 2026-12-18.
- **Trade:** next session's open, out at the open five sessions later. Opens locked at the upper band are left out of every group, as are windows with a day over 35% or a return over 60%.
  Returns are clipped per session at 1% and 99% of all ranked names; unclipped is printed beside it.
- **Primary number:** per session, the mean of kept Buys minus the mean of skipped Buys, on sessions with at least 3 skipped and 5 kept; then the average over sessions. The cost
  is the same on both sides and drops out.
- **Random removal:** 2,000 draws removing the same number of Buys each session. Known limit: draws are independent, while R3 and R5 last several days, so this alone proves nothing.
- **After costs:** kept, skipped and all Buys at 0.30% and 0.50%, both as money made and against the average ranked name.
- **Descriptive only:** each rule alone. No split by traded value.

## Forward test, frozen here
- **Calls** from session 2026-12-31. Same script (`--forward`), rules, trade and primary number.
- **Length:** 200 qualifying sessions, 40 independent periods; at the past rate of 82% of sessions that is about January 2028. A hundred would show only a gap near 1%, more than the rules
  have shown (a judgement from the usual spread of weekly stock returns, not from these Buys).
- **Early stop:** after 100 qualifying sessions, stop if the average gap is zero or less.
- **Verdict, once. PASS needs all of:** one-sided p under 0.05 (`calibrated_nw`, five-session overlap); gap above zero in both halves and unclipped; larger than 95% of random removals.
- **Until then the script prints counts only.** It never prints returns by rule, against the market or by traded value, because AF-20261220-19 (bonus), AF-20261229-18 (IPO), AF-20261229-10
  (cash) and AF-20261225-02 (heavily traded Buys) are frozen and get one look each.
- **What a pass means:** a proposal to the owner to mark such Buys "do not enter". It would not mean that Buys make money.

## Frozen tests
None is read here. History stops at 2026-12-18, before the first counted day of the bonus (12-21), large-stock (12-28), news (12-29) and IPO (12-30) tests. The forward
test of the published ranking (AF-20261006-03) has counted calls since 2026-10-06, so the after-cost level of Buys overlaps with it, as `call_attribution` already does every night. Its own report is
not opened, and the primary number here is a difference inside the Buys.

No label, weight, size or entry block changes, whatever the result.

---

# Result (added after the run, 2026-12-30; the text above is unchanged since commit 11cbd53d)

One run, `research/out/avoid-filter-20261230/output.txt`. 12,403 of 12,413 Buys graded; 6 opened locked at the band.

| Primary number: kept minus skipped, 5 sessions | |
|---|---|
| Average gap | **+0.62%** (t 1.89, one-sided p 0.077); unclipped +0.56% |
| First half / second half | -0.09% / +1.33% |
| Against random removal of as many Buys | larger than 99.8% of 2,000 draws |
| Sessions / independent periods | 72 / 14.4 |
| Smallest gap this sample could prove | about 1.2% |
| **Frozen verdict** | **LOW-DATA** |

| Average per trade, those 72 sessions | Trades | Before costs | After 0.30% | After 0.50% | Against the average ranked name, after 0.30% / 0.50% |
|---|---|---|---|---|---|
| All Buys | 11,464 | -0.04% | -0.34% | -0.54% | +0.17% / -0.03% |
| Kept Buys | 10,669 | -0.01% | -0.31% | -0.51% | +0.21% / +0.01% |
| Skipped Buys | 795 | -0.63% | -0.93% | -1.13% | -0.41% / -0.61% |

Each rule alone, kept minus skipped, descriptive: R1 +0.36% (57 Buys, 10 sessions), R2 +0.64% (687, 69), R3 +0.88% (17, 16), R4 none, R5 +2.07% (85, 19).

## Judgement, separate from the frozen verdict
- The direction agrees with the earlier findings, but this is not a second confirmation: the same months were used to find the rules.
- The gap comes entirely from the second half. It would also have failed the p and both-halves conditions of the forward test.
- Beating random removal is weaker than it looks, because the draws ignore that stocks move together within a period. The p of 0.077 allows for overlap.
- **Even if the gap is real, skipping lifts the average Buy by about 0.03% a trade.** Kept Buys still lose 0.51% after costs. The filter protects the holder of one bad Buy in fifteen; it does not make the list pay.
- R5 has the largest gap, from 85 Buys in one results season. That is one event, not evidence.

The forward test starts with calls of 2026-12-31. No label, weight or entry block was changed.
