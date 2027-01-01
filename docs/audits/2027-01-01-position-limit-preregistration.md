# Rules set before the test: what a share does when its futures reach the exchange's position limit (AF-20270101-07)

Written 1 January 2027, before any return after a ban was read. Scripts: `research/out/position-limit-20270101/`. Owner's choice in a question round of 1 January.

**Decision it improves:** whether to buy, or not to buy now, a share whose futures are banned or close to it (short term, 5 sessions).
**Who reads it:** the owner, and "Already tested" in `.claude/rules/measurement.md`. Nothing in production reads it. We already store the ban list; a pass would be needed before it means anything for shares.

## Why
When open positions in a stock's futures and options pass 95% of the exchange's limit, only closing trades are allowed until they fall to 80%. So on known days a crowded position can only shrink. That may push the share
price (up or down, depending on who has to close), and the end of the ban may bring new buyers. Near the limit, the crowding itself may be a warning.

## What was already seen
- The daily **change** in futures open interest orders the next day slightly the wrong way (rank correlation -0.025) and does not pay. Put-call ratios, futures premium and build-up labels do not pay either.
- The **level** against the limit, and what follows a ban, have not been read here. The study of 31 December (AF-20261231-11) left the ban list as a gap because we store it only from 20 November 2026.
- Banned stocks are volatile and have usually just moved a lot. A plain comparison with the average stock could show only that, so a second comparison with similar stocks must agree.

## Data
- NSE's daily position-limit file, `combineoi`, 1 October 2010 to 31 December 2026: 3,996 days, about 180 stocks a day. Fingerprint of the table used: sha256 `aedf555353ca78956dd841d6c152bb07ba53114a0197cb4360258caf7006799e`.
- Checked: on 60 random days the ban flag equals the exchange's own ban list for the next session, 60 of 60. Every flag fits the 95% and 80% levels. Files are written at about 18:00 on the day (99 in 100 before 06:00 next morning), so the next open is the first possible trade.
- Left out: 14 files damaged at the exchange (28 May to 13 June 2012, and 30 June 2025) and one that holds the next session's figures (2 November 2012). A day without a file keeps the day before, for two sessions at most.
- Since October 2025 the exchange counts options by how much they move with the share. The new figure is used from then on.
- Shares: NSE daily files to 24 December 2026, companies that no longer trade included, renamed companies followed. Prices, splits and bonuses: the code of the 90-day lock-in test.
- That code treats any one-day move beyond about -40% or +60% as a split. Of 31 such moves in futures stocks, 8 were real trading (for example DHFL and Yes Bank) and are kept as returns. They are named in `study.py`, chosen from the list of price breaks without looking at bans.
- A stock counts when it has futures, trades Rs 5 crore a day or more and costs Rs 15 or more.

## The three tests
Each is measured over 5 sessions, from the next open to the open five sessions later, as the share's return less the average futures stock over the same sessions.

| Test | Event | Found |
|---|---|---|
| T1 ban starts | first ban after 10 sessions without one | 1,072 events, 181 months |
| T2 ban ends | the first evening the ban is lifted, once per stock in 5 sessions | 1,775 events, 187 months |
| T3 near the limit | every 5 sessions, the tenth of futures stocks closest to their limit, none banned | 789 dates, 193 months |

## How it is judged
Three tests, both directions, Holm at 5%. Events of one calendar month count as one group in the t.

A test is **good** when it passes Holm, both halves (before and from January 2019) and at least 60% of the years have the same sign, and the difference from the 5 most similar futures stocks
(5-session and 60-session return, volatility, traded value, all known that evening) has the same sign with |t| 1.96 or more. Then:
- **PASS (avoid):** the fall is 0.30% or more. Below that: FALLS, TOO LITTLE TO MATTER.
- **PASS (buy):** the rise less 0.50% has a t of 1.96 or more. Below that: RISES, DOES NOT PAY.
- Anything else is a **FAIL**.

A pass earns a forward test, not a warning on a page or a change of score. No other length, level or group is tried afterwards to rescue a fail.

## Printed, but cannot pass
1, 3, 10 and 20 sessions; the 5 sessions before and sessions 6 to 10 after; Rs 50 crore a day or more; from October 2025; without the events that run over one of the 8 kept crashes; by year.

## Checks done before the real run (`placebo.txt`, `plant.txt`)
- Random futures stocks in place of the real ones: all three FAIL. In 1,000 draws a false |t| over 1.96 comes up in 5.7% (T1) and 5.6% (T2).
- A planted fall of 1% gives PASS (avoid) in all three. A planted 0.2% gives FALLS, TOO LITTLE TO MATTER in T3, so the size bar works.
- Random stocks are calmer than banned ones, so the real error is larger than the 0.13% seen there. A fall of about 0.5% to 1% is the least T1 can show.

## Known limits
- Only about 200 stocks have futures, and at most a few are banned on a day. Even a pass touches a small part of the Buy list.
- The limit itself was redefined more than once; years are printed to show a break.
- It is a cash-share test. Nothing here can be sold short overnight.
