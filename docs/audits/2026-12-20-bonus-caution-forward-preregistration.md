# Forward test: do not buy for five sessions after a bonus or split announcement (2026-12-20, AF-20261220-19)

Frozen before the first counted announcement. Script: `research/out/bonus-forward-20261220/run.py`, no arguments.

## Why
Announcers lagged matched stocks by 2.33% over five sessions on 2021-2026 (found after the results, AF-20261220-14) and by 1.58% on
2011-2020 (pre-registered, passed, AF-20261220-17). Both use history; neither shows it still holds.

## Rules
Announcements of a bonus or split with `announce_date` from 2026-12-21, first per symbol per 30 days; traded value at least
Rs 5 crore a day, close at least Rs 15; 20 matched controls; buy at the next open, sell five sessions later at the open. Difference
averaged by entry month.

## Verdict (once)
At the first of 100 graded announcements or 2028-12-31. **Pass:** t at or below -1.65 and mean at or below -0.5%. Below 100 graded on
that date: record as not measurable. Looks before then change nothing.

## What it does and does not do
No recommendation, score or weight changes while it runs. A pass means proposing the caution to the owner. A fail drops it.
