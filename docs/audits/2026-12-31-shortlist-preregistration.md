# Rules set before the test: the 10-stock Shortlist, forward from its first day

Written 31 December 2026, before the list exists and before any return of it was computed. Ledger row: AF-20261231-03.
Code: `src/server/shortlist.py`; the rules below are its `PROTOCOL`, frozen in `app_settings.shortlist_protocol` by its first saved run.
The owner agreed the rules on 31 December 2026 (`docs/session-log.md`, same date). Points marked (set here) were not discussed and are fixed by this document.

**Decision it improves:** which of at most 10 stocks to look into, for a hold of one to two weeks.
**Who reads it:** the home page, Alpha, Best Picks, the evening Telegram message, the morning brief and the accuracy page.

## What was already known
- No list on this site has a proven edge after costs. The full ranking's own forward test (AF-20261006-03) is separate and is not read here.
- Counts read before writing this: 946 ranked stocks on 31 December, 167 swing or positional Buys, 118 of them trading Rs 20 crore or more a day. No return was read.

## The list
- **Joins:** highest `unified_score` among swing and positional Buy or Strong Buy calls that have a stop and a target, trade Rs 20 crore a day or more, are not marked "do not enter"
  (`fetchEntryBlocks`), and would not be the fourth stock from one sector. At most 10 stocks. A place stays empty when nothing qualifies.
- **Rs 20 crore** is the median traded value over the 90 calendar days up to the newest NSE closing file, the same number the pages show (set here).
- **Not eligible to join** (set here): a stock NSE lists in a trade-to-trade or other non-EQ series, and any ranking made after 09:15 on the day it is for.
- **No sector on record** counts as a sector of its own (set here).
- **Changes once per session** (set here): the list for a session is decided once, from the first ranking made for that session. A second run for the same session changes nothing.
  After an outage, all missed exits are processed, but new stocks join only from the latest ranking.
- **Leaves:** at its stop, its target or the close of its last session (5 for swing, 15 for positional), using the plan it joined with. A later ranking does not move its levels.
  Joining and leaving are written down once and never rewritten; a later price correction changes only the measured return.
- **May return:** with a new plan, the same evening it left at the earliest (set here).

## How a place is valued
- Bought at the open of the session it joined for. Daily bars. A day that touches both the stop and the target counts as the stop. A day that opens beyond a level fills at that open.
- **Not bought** (set here): the opening price was already beyond the stop or the target, the bar had a single price, or the stock did not trade. The place is empty for that session, earns nothing and pays nothing.
- **Missing prices at the time limit** (set here): valued at the last known close.
- Cost: 0.50% for buying and selling together.
- **Result of a place:** its return after costs, minus the average stock's return over the same sessions. The average stock is the plain average of every ranked stock trading Rs 20 crore or more,
  bought at the same open (set here).
- **Result of the list:** the sum of those results, divided by 10. So each place is a tenth of the money, and an empty place neither helps nor harms (set here).

## The random lists
1,000 lists, seeds 0 to 999 (set here). Each follows every rule above, with one change: a random stock takes the empty place, drawn from all ranked stocks that trade Rs 20 crore or more, are in the EQ
series and are not marked "do not enter". It gets the time limit, stop distance and target distance of a random qualifying Buy of the same evening, both distances measured in the stock's own usual daily range (14-day ATR).
The stocks to draw from and the plan distances are saved each evening, so they cannot be reconstructed differently later.

## How it is judged
Session 1 is the first session the first saved list is for.
- **Until session 125:** the running total is shown and marked "too early to judge".
- **Session 125 (about July 2027):** if the list's result is below the middle random list, remove the list.
- **Session 250 (about January 2028), PASS needs all three:** result above zero after costs; above 95% of the random lists; above zero both for stocks that joined in sessions 1 to 125 and for those that joined later.
- A pass lets the owner decide whether the word "Buy" returns. It changes nothing by itself.
- Each check values the list on the prices known at that session, open places at that day's close.

No other list size, liquidity limit, sector limit or holding time is tried afterwards to rescue a fail. A change to the rules starts a new test with a new first day.

## What a year can show
A random 10-stock basket differs from the average stock by 1.58% in 5 sessions (one standard deviation, 52 windows). A year can prove only about 0.45% per 5 sessions on top of costs, so "still not proven" is a likely result.

## Known limits
- The ranking changes when its inputs or weights change. The test judges the list as published, whatever produced it.
- The average stock pays no cost and is rebalanced daily for free, which is slightly unkind to the list and to every random list alike.
- Telegram stop and target alerts follow the plan of each evening's ranking, so their levels can differ from the plan a listed stock joined with.
