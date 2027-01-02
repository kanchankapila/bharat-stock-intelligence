# Rules set before the test: what a share does after it joins the F&O list, or goes ex-rights (AF-20270102-05)

Written 2 January 2027, before any return after a real event was computed. Only counts, dates, names and runs on similar stocks (`placebo.txt`, `plant-2.txt`,
`plant-4.txt`) were looked at. Scripts: `research/out/fno-additions-20270102/`. The owner named the first test on 2 January, an exception to the January pause, and asked for
anything else seen that was worth testing; the second comes from that.

**Decision it improves:** whether to buy, or not to buy now, a share in the month after it joins the F&O list or goes ex-rights (short term, 20 sessions).
**Who reads it:** the owner, and "Already tested" in `.claude/rules/measurement.md`. Nothing in production reads it.

## Why
- **Joins the F&O list.** From that day a share can be sold short overnight and hedged. If sellers were held back before, the price should fall. The exchange also picks shares after
  trading in them has grown, often after a rise. Against that, new traders may arrive. Expected: a fall. This is a change in who can trade, not forced trading.
- **Goes ex-rights.** Holders who do not want to put in more money sell, and the new shares arrive a few weeks later at a discount. Expected: a fall.
  Since 2020 the right itself can be sold on the exchange, so holders need not sell the share. That weakens the reason in later years; no extra split is made for it.

No earlier test of either was found in `measurement.md`, `docs/measurement-history.md`, the ledger, the session log, `docs/audits` or `research/out`. Fund-raising *announcements* were tested
on 28 December 2026 and do not pay. That is a different day.

## Data
- **Joins:** NSE's daily stock-futures files on this machine, 3 January 2011 to 24 December 2026, 3,946 days. A share joins on its first day with futures after none for 60 files.
  Old symbols are followed to the current one. The announcement, usually some days earlier, is not in the files, so its effect is not measured.
- **Rights:** NSE's corporate-action list, one request a year (`fetch_actions.py`). The event is the ex-date.
- **Prices:** NSE daily files 1 October 2010 to 24 December 2026, companies that no longer trade included, prepared as in the 90-day lock-in test (`prep.py`). A window with a one-day move
  beyond about -40% or +60% is left out as a price break. That removes one event, CADILAHC in October 2015, which was a share split.
- Fingerprints: prices `f644444101d53742fc5866c38f9458a85869eaf07753b693d78978e07688207f`, actions `64c50cd8f200a76a67358cb3562b42fbb7c9bdf743715ca480a348619d3d894d`.
- A share counts when it traded Rs 5 crore a day or more (average of 20 sessions; the project standard is the middle value), costs Rs 15 or more and has 60 sessions of prices, all
  known on the event day. Events in the first 130 sessions of the price files are left out, because the half-year return needs them.

| Test | Events | Months that count | Effect it would detect about half the time (t 2.4) |
|---|---|---|---|
| F joins the F&O list | 276 on 48 dates | 29 (months with 3 or more events) | about 1.5% to 1.8% |
| R goes ex-rights | 97 | 66 (every month with an event) | about 2.6% |

R is the weaker test. A FAIL in either means "not proven", not "no effect".

## Rules
- Buy at the next open after the event day, sell at the open 20 sessions later. No purchase on a day locked at one price.
- **Measure:** the share's return less the average of the 20 most similar eligible shares (5-session and 126-session return, 20-session volatility, traded value), none
  with an event of its own within 20 sessions. Similar means on the evening of the event day for F, and on the evening before for R: the exchange's previous close
  still holds the rights on the ex-date, so that day would look like a real fall. Single returns are limited to -40% and +60%; the unlimited figure is printed beside it.
- Events of one calendar month are averaged into one observation.
- Two tests, both directions, Holm at 5%.

A test is **good** when it passes Holm, has the same sign to 2018 and from 2019, has the same sign against the average eligible share, and no more than 2.5% of 1,000 draws of similar shares on
the same days do as well. Then:
- **PASS (avoid):** a fall of 0.30% or more. Smaller: FALLS, TOO LITTLE TO MATTER.
- **PASS (buy):** the rise less 0.50% has a t of 1.96 or more. Otherwise: RISES, DOES NOT PAY.
- Anything else is a **FAIL**. Under 20 months is LOW-DATA. If the draws average further than 0.40% from zero the test is VOID.

One run. No other length, group or threshold afterwards to rescue a fail. A pass earns a forward test, not a warning on a page or a change of score.

## Printed, but cannot pass
1, 5, 10, 40 and 60 sessions; the 20 sessions before (F only, similar shares chosen at the start of that window) and sessions 21 to 40 after; Rs 50 crore a day or more; every month however few events; by year; F without 29 November 2024, when 44 shares
joined at once; and shares that leave the F&O list, from their last futures day. Leaving is announced months ahead and mostly falls on a few dates, so it gets no verdict.

## Checks done before the real run
- Similar shares in place of the real ones: both FAIL. Over 1,000 draws they average -0.15% (F) and +0.03% (R), and |t| passes 1.96 in 4.7% and 6.0%.
- Planted falls of 2% and 4% give PASS (avoid) in both.
- Every line of the output, the reference lines included, was first run on stand-ins. A review before this commit found the ex-date fault in R described above; it was
  corrected before any real return was read.

## Left out on purpose
**Newly listed companies after a demerger.** 55 events in 38 months since 2011 (list made by hand). That sample would detect an effect of about 5.5% half the time, and similar shares
average 0.7% away from zero, so it would be VOID. Its real returns were **not** read, so it can still be tested when more events exist. MSCI and FTSE changes and offers for sale: no dates found stored.
