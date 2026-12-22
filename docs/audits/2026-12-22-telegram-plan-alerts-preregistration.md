# Do the 15-minute Telegram plan alerts predict the next move?

Written 2026-12-22, before any production result was read. Every step only reads the database.

Run from the repo root: `backend-python/venv/Scripts/python.exe research/out/telegram-alerts-20261222/study.py`

## What is tested
`planGuardAlerts.ts` runs every 15 minutes and messages when a published Buy opens or trades through its stop, reaches its target, opens above
its entry zone and stays there, or gets high-impact bearish news. The question is whether a stock that triggers an alert then moves
differently from the other published Buys that have not triggered one.

## Fixed in advance
- Plans: the set the alert job watches (top 60 Buy or Strong Buy of each run, latest plan per stock, 30 days, still valid, not yet through its
  stop or target), rebuilt from `unified_recommendations` using only runs generated before that session's 09:15 IST.
- Events: rebuilt from stored 15-minute bars with the job's own rules, first event per stock per session. News is dated by the time we fetched it.
- Entry to the comparison: an event inside a bar is known when that bar closes, and the price used is the open of the bar after the next one.
- Outcome: return from that price to the next session's close, minus the mean return over the same hours of watched plans with no event so far.
  Per date, then averaged. Single returns are clipped at 20% either way and the unclipped mean is printed beside it.
- Universe: 20-session median traded value of Rs 5 cr or more.
- Four primary tests, corrected together with Holm: stop, target, opened above entry, bearish news.
- An alert type is useful only if the corrected p is below 0.05, there are 20 or more effective dates, both halves of the sample have the same
  sign, and the size is at least 0.30% (one round trip). Passing makes it a candidate for a forward test, not a change to the score.
- Secondary, never decisive: the same at 5 sessions, and Buys published again within 5 sessions of a stop touch against the other Buys of that run.

## The run is invalid if
- the rebuilt events contain under 80% of the stop and target alerts actually sent (`telegram_report_log`), on plans the rebuild also watched, or
- random watched stocks given the same event times show an excess with |t| of 2 or more.

## Limits
- News sentiment can be re-scored after the fact, so the news test uses today's label.
- A stop is touched by falling, so a rebound after it would be ordinary short-term reversal, which does not pay after costs here.
