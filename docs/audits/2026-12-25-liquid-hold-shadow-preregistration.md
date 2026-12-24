# AF-20261225-02: do published Buys pay if held 10 sessions in heavily traded names only?

Written 2026-12-25, before the test's code was run on any data. Paper only: no score, label or size changes.

**Why.** Two separate readings on 2026-12-24 suggested it: published Buys held 10 sessions beat the equal-weight universe by 0.63% after
costs (t 1.8, 4.3 effective dates), and Buys in names trading over Rs 50 crore a day gained 0.21% at 5 sessions against -0.39% at Rs 10 to
50 crore (t 0.8). Both were seen after the fact, so only calls made from the start date count. The two had not been combined.

Run: `python src/server/liquid_hold_shadow.py` (`--persist` nightly in `ml-nightly-extras`).

## Fixed in advance (`PROTOCOL`, frozen in `app_settings`)
- **Calls.** Every Buy or Strong Buy in `unified_recommendations_history`, latest call before the entry open, sessions from 2026-12-28.
- **Names.** 20-session average traded value of Rs 50 crore or more on the call date. Dates with fewer than 30 such names are skipped.
- **Trade.** Next session's open, out at the open 10 sessions later. Cost 0.50% a round trip; 0.30% is reported beside it.
- **Compared with.** The equal-weight mean of the same Rs 50 crore names on the same dates, so large names beating small ones earns nothing.
- **Returns.** Clipped per date at 1% and 99%, as in the forward test. Unclipped results and the plain long-only return are printed beside it.
- **Early stop.** After the first 100 graded sessions (10 independent windows): stop if the mean excess after cost is zero or less.
- **Verdict.** On the first 200 graded sessions (20 windows), once. **Pass:** mean excess t of 2 or more, and the share of calls beating the
  names' average exceeds a random pick's by more than its 95% interval. Later sessions do not change it.
- **What a pass means.** A lead worth an owner decision, not a proven edge: hundreds of ideas have been tried on this data, and
  `measurement.md` asks for a t of about 3 and a repeat before calling anything an edge.

## Known limits
- 200 graded sessions from 2026-12-28 end around October 2027; the early stop falls around June 2027.
- A name with no price 10 sessions later is left out. An open locked at the upper price band is counted as filled.
- A change to the published ranking changes what is being tested. Such a change must be noted in the ledger row with its date.
