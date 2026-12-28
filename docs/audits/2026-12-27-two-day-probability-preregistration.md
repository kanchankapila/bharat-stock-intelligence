# Pre-registration: the higher of two days' model probability, or the latest day's? (AF-20261103-17)

Written 2026-12-27 about 23:15 IST, before any comparison was run. The owner approved a test only; nothing live changes.

**Question.** `scoring_engine.py` gives each stock the HIGHER `win_probability` of the last two sessions. Its comment says both
"latest" and "maximum". Does using the latest session order stocks any worse or better?

**Arms.** A: the higher of the two sessions' value (as live). B: the latest session's value. The value is
`calibrated_win_probability`, or `win_probability` where that is empty. Same stocks, same dates.

**Data.** Only rows whose score was stamped before the next open; stocks with Rs 5 cr or more of daily value; entry at the next
open, exit at the close 5 sessions later. Calibrated values can be rewritten later, so the past is a reconstruction.

**Primary:** mean per-date difference (B minus A) in rank IC at 5 sessions, overlap-corrected t (Newey-West, lag 5).
**Decision.** B replaces A only if, over 100 or more graded sessions, the primary is above 0 with t of 2.6 or more. A is confirmed
if it is below 0 with t of -2.6 or less. Anything else means the choice does not matter for ordering, and the simpler and
fresher B is put to the owner on correctness grounds alone.
**Also reported:** the share of stocks that take the older value, and how many score points (0 to 20) and bonus or discount bands
move. This tests the input, not the whole score: past screener membership cannot be rebuilt exactly.

Command: `backend-python/venv/Scripts/python.exe scripts/measure_two_day_probability.py`

## Results

**2026-12-27, look-back: LOW-DATA, no reason to change the live rule.** 79 sessions (15.8 independent, LOW-DATA), 2026-08-18 to 12-15. Rank IC: higher of two +0.0397 (t 2.58), latest +0.0364
(t 2.29), difference -0.0033 (t -1.79; halves -0.0037 / -0.0029). Older value used on 35% of stock-days; +0.39 of 20 points on
average, 3 or more on 5.4%; band differs on 10.8%.
