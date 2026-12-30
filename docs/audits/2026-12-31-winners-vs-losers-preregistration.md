# What do the Buys that reached their target have in common? (rules written 31 December 2026)

Written and committed before any winner was compared with a loser on any field. Read so far: how many Buys reached the target, the stop or the deadline
(`plan_ledger.py --since 2026-10-06`), and runs on outcomes shuffled inside
each day (`placebo.txt`). Shuffling inside a day leaves the day totals intact, so the **Market** part below was already visible when this was committed;
it is descriptive and decides nothing.

**Question (owner, 31 December).** Among recommended stocks, what is common to those that rose as recommended and different in those that did not?

**Decision it serves.** Swing Buys, 5 sessions: whether any fact known before buying deserves a forward test as a filter. No weight, label or size changes from this study.
**Why it is not a repeat.** `call_attribution` separators compared 8 fields on return against the average stock. This asks about the published target, with 44 market inputs.

## Winners and the rest
- Positions come from `plan_ledger`: one position per stock at a time, bought at the open, closed at the first of stop, target or fifth session.
- **Winner:** target reached first. **Rest:** stop first or time ran out. Net return after 0.50% is shown beside it.
- Opened from 6 October 2026 (targets were about 4% away before and 11% after, so earlier Buys are not comparable) and before 28 December
  (AF-20261225-02 judges later ones). The entry-day gap is not split (AF-20261126-15).
- SWING decides. POSITIONAL and INTRADAY are shown as counts only.

## Facts compared
44 inputs of `research/out/news-combinations-20261228/panel.py` at the close **before** the entry day, the published engine scores, target and stop distance
in units of the stock's daily range (ATR), and sector. All are listed in the output with the number tried.

## Method
- For each fact: how many points the target rate changes from the lowest to the highest stock of the same day. The same for the stop rate and for net return.
- **Raw**, then **controlled** for daily range (and its square), target distance and stop distance. A volatile stock touches both levels more often by
  arithmetic alone; that is "moves more", not "better pick".
- Per date, then `calibrated_nw` with 5-session overlap, Holm over every fact tried.
- **Replay:** the same trade (median published distances in ATR) on every stock with Rs 5 crore a day. It must first agree with `plan_ledger` on at least 95% of
  the real positions using their own levels. Used on (a) stocks we did **not** pick on the same days, (b) every fifth session from January 2022 to 30 September 2026
  (2021 is used up by the 250-session inputs).
- **Market:** how much of the target rate depends on what the market did after entry, and whether four market facts known beforehand say anything
  (average return over 5 and 20 sessions, share of stocks within 5% of the 250-session high, average daily range).
- Shuffled outcomes inside each day must show nothing.

## What counts
A fact is a **common pattern** only if, after the controls, all hold:
1. January 2022 to September 2026: more targets, no more stops, higher net return; net return passes Holm at 5%; both halves have the same sign.
2. Our own Buys show the same sign on all three.
It is **worth a forward test** only if, besides that, the best fifth on that fact earns more than zero after 0.50% in the replay, in both halves.
Our Buys alone cover about 11 separate weeks, so a pattern seen only there is reported as LOW-DATA whatever its size.
One look. A fact that fails is not rebuilt in another form. The 2022-2026 prices have been searched for returns before, so a pass is a lead, not an edge.
