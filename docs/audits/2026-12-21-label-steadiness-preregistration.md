# Two label changes: penalty-made Sells, and the weight switch (2026-12-21, AF-20261030-05, AF-20261103-07)

Frozen before any return was read by this script. Script: `research/out/label-tests-20261221/run.py` (`--check` prints counts only).
Both change what a label says. Neither claims a better forecast, and neither is a new score.

## What was already seen, so this is not clean evidence
- Penalty-made Sells looked flat against the market on 29 dates from 2026-11-06 (weekly review, 2026-12-21).
- Label churn was 19.8% on the four batches where weights changed and 11.6% with weights held constant.
Dates up to 2026-12-21 are therefore the **look-back**: reported, never a pass. The verdict comes from the **forward** dates.

## Shared rules
- One batch per entry session: the last batch in `unified_recommendations_history` generated before that session's 09:15 open.
- Names with 20-day traded value of Rs 5 crore or more and a prior close of Rs 20 or more, listed by the exchange that day.
- Buy at that open. Exit at the close of the same session (1) or of the fifth session (5). Excess is against the same-day mean of
  all such names. One value per entry date, then averaged. Bounds are 95%, Newey-West, calibrated (`signal_eval.calibrated_nw`).
- Gross figures. Both tests compare two labels on the same day, so costs do not separate them.

## Test A: show a penalty-made Sell as Hold with a risk flag
Penalty-made: published Sell or Strong Sell whose `penalties.pre_penalty_class` is Hold, Buy or Strong Buy.
Daily value: mean 5-session excess of penalty-made Sells minus that of published Holds. At least 5 names on each side.
- **Keep Sell**: mean at or below -0.30% and calibrated p below 0.05.
- **Relabel as Hold + risk flag**: lower bound above -0.50%.
- Otherwise **not settled**.
Also reported, no bearing on the verdict: 1 session; the split by weight set in force; share of names down 8% or more after 5 sessions.

## Test B: stop the weight switch from moving labels
Labels rebuilt as weight x confluence + weight x technical, times that row's own published penalty ratio, with lines at 70 and 30.
- LIVE: the weights the batch used.
- FIXED: 0.54 confluence, 0.46 technical, the plain average of the four live sets.
- PERSIST: LIVE, but a new set is adopted only at the third batch in a row that uses it.
Two conditions, both needed, judged for FIXED and for PERSIST:
1. **Steadier**: share of names changing label between batches falls by at least 1.0 point on average.
2. **Not worse**: 5-session excess of the arm's Buys minus LIVE's Buys, lower bound above -0.50%.
If both arms pass, FIXED is proposed, because it has no state to carry.

## Verdict (once)
Fewer than 20 independent windows (100 entry dates at 5 sessions) is **LOW-DATA**, whatever the numbers say. Forward dates count from the
first open after 2026-12-22 00:00 IST. The verdict is read at 100 graded forward dates or on 2027-06-30, whichever is first; if short
on that date, record it as not measurable. Looks before then change nothing.

## What it does and does not do
No label, weight or threshold changes from this file. The owner may still decide on presentation grounds before the verdict; that is
recorded in the ledger as a judgement, not as a test result.
