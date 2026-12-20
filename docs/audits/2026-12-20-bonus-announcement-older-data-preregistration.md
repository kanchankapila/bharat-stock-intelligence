# Pre-registration: do bonus/split announcers lag on 2011-2020 data? (2026-12-20, AF-20261220-17)

Written and committed before any 2010-2020 price was fetched. No price before 2021 is stored on this machine.

## Why
On 2021-2026 the announcers lagged 20 matched stocks by 2.33% over five sessions (t -4.18, 317 events). That comparison was
designed after the results were known, so it is a lead and not evidence. Years before 2021 are untouched data for the same question.

## Data
- Events: `stock_corporate_action_history`, `bonus` and `split`, `announce_date` 2011-01-01 to 2020-12-31, first event per symbol per 30 days.
- Prices: NSE's daily equity files (`archives.nseindia.com/content/historical/EQUITIES/...bhav.csv.zip`), series EQ, 2010-10 to 2021-01.
- These prices are not adjusted. A name with a one-day close move beyond -30% or +40% between 20 sessions before entry and the exit
  is dropped, whether it is an event or a control. This removes real crashes too, which works against the hypothesis.
- Symbols are matched by NSE symbol, then by ISIN for renamed companies. The number not matched is reported.

## Test (one, one-sided, 5%)
Identical to `research/out/new-strategies-20261220/explore_matched.py`: traded value at least Rs 5 crore a day (20-session mean), close at
least Rs 15, 20 controls on the same date nearest in 1-session and 5-session run-up, volatility and traded value, controls with
their own event within 40 sessions excluded, buy at the next open, sell five sessions later at the open, returns clipped to -40/+60.
Difference averaged by entry month, t over months.

**Pass:** t at or below -1.65, and the mean difference is negative in both 2011-2015 and 2016-2020. Void below 100 graded events.

## Checks
- Random control: the same number of random eligible (symbol, date) pairs must give |t| below 2.
- The announcement list covers companies listed today, so failed companies are missing from the events but present among the controls.
  That favours the events, so it works against the hypothesis.

## Descriptive only
20 sessions; bonus and split apart; by year; the median.

## What each outcome means
Pass: a "do not buy for five sessions" caution is proposed to the owner, shown to run forward first, never a ranker weight.
Fail: the lead is dropped and recorded as failed. No second construction.
