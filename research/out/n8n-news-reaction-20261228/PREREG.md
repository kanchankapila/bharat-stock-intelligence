# Do stocks react to the news n8n reads? Protocol, frozen 2026-12-28 before any return was computed

**Question (owner):** how many stocks actually rise after the news, how long does the effect take, how many show a visible effect, and what is the best use of the n8n feed.

**Data.** NSE filings in `news_sentiment_items`, 2026-08-12 to 2026-12-24, classified by the workflow's own code (`n8n/logic.mjs`: `isMajorFiling`, `filingKind`).
Event time is `published_at` (the exchange's time). `fetched_at` is NOT arrival time: it is rewritten each time the item is seen again.
Prices: `intraday_ohlcv` 15-minute bars, `stock_ohlcv` daily. First filing per stock, kind and session. Letter and copy count once.
Stocks: median traded value over the 20 sessions before the event of Rs 5 crore or more. Excluded: a split, bonus or rights ex-date from 21 sessions before to 10 after; sessions marked bad.

**Abnormal return (AR):** stock return minus the median return of all liquid stocks over the same bars or sessions.

**Descriptive (the owner's questions)**
- Visible effect: |AR| from the last price before publication to 60 minutes after (overnight filings: previous close to 10:15) is larger than on each of the stock's previous 20 sessions over the same clock window. Chance alone gives 1/21 = 4.8%.
- Matched control: the same stock and clock time 7 sessions earlier, if it had no major filing in that session or the one before. The effect of news is the event rate minus the control rate.
- Timing: average |AR| of each 15-minute bar from 4 before to 12 after, divided by the same stock's own average for that bar over 20 earlier sessions; the same by day from 5 before to 10 after. No selection on outcome.
- Share rising: AR > 0 and raw return > 0, by kind.

**Primary tests (5; two-sided, |t| >= 2.58).** Horizon 3 sessions. Entry when a reader could act: open of the first bar starting 20 minutes or more after publication; the next open for filings after 14:55 or overnight. Exit at the close of the third session, counting the entry session as the first. Average per entry date, then t on dates with Newey-West lag 3. Net of `indian_market_costs.py`. No entry when the entry bar has no range at a price band (locked).
- P1 order wins, buy.
- P2 filings with a visible rise already seen before entry, buy (does it continue?).
- P3 filings with a visible fall already seen before entry (does it keep falling? an exit or avoid rule, no cost and no short).
- P4 the workflow's own use: published Buy and Strong Buy stocks with a major filing against the same day's published Buys without one.
- P5 broker buy-call headlines, found by the site's own parser of the buy-call workflow's feeds, buy.

Secondary horizons, reported only: same session close, 1, 5, 10 sessions. Halves reported. Under 20 independent windows (dates / 3) is LOW-DATA.
A failed test is recorded as failed; no re-cut rescues it.

## Amendments, 2026-12-28, before any return was computed (independent review of the plan)

1. P2 and P3 trigger: AR from the last price before publication to the close of the last bar completed before entry, larger than on each of the previous 20 sessions over the same clock window. Overnight filings enter at the 09:30 open, with previous close to the 09:15 bar's close as the trigger. The 60-minute "visible" measure is for description only.
2. P1 to P5 use the equal-weight MEAN of the liquid universe as benchmark. The median is for counts of rising stocks. Harness check: random stock-sessions with the same dates and entry bars must give gross AR near 0.
3. Bars are read for every stock whose trailing 20-session median value ever reached Rs 5 crore; the filter is applied at event time.
4. P4: events on stocks in the latest published TOP (S_ELITE, A_HIGH) Buy list generated before the event, against other names on that list with no major filing in that session up to the event, entered at the same bar. If the route's 60-name cut cannot be reproduced, all TOP names are used and P4 is labelled broader than the workflow.
5. P5 enters at the next session's open. It is a proxy: the site stored the same newspaper feeds, but the workflow's Google searches only since 2026-12-26.
6. Last price before publication is the close of the last bar that ENDED by the event time. Only on-grid bars from 09:15 to 15:15. Suspect daily rows, null or zero prices, and days where 15-minute and daily closes differ by over 3% are dropped. Windows past 15:30 are cut at the close, for the baseline too. An exit past the data end drops the event.
7. Costs: delivery, with the stock's own traded value.
8. Headline counts use one event per stock and session (its first). News and rumour verification and price-movement queries are reported apart: the exchange asks BECAUSE the price moved.
9. The 20-minute delay is checked against 2026-08-12 to 2026-09-23, when `fetched_at` was not rewritten, plus the workflow's 7-minute offset. If the median exceeds 20 minutes, 30 is used.
10. **Rule for the alert list:** a filing kind stays when its visible rate beats its matched control by 5 points or more, with the 95% interval above 0 and 40 or more events. Under 40 events: keep, not enough data. Otherwise propose dropping it. The live workflow is not changed without the owner.
11. P1 repeats the failed 2026-10-09 test (exit at the close) only in kind; the 3-session horizon is new.
12. Added on the owner's follow-up (still before any return): **what if n8n were the only news source?** Descriptive.
    (a) Which feeds n8n reads itself and which it takes from this site, and what in the site reads news.
    (b) Reverse check: of stock-sessions with a large move (|AR| close to close of 5% or more and larger than on each of the previous 20 sessions), the share with, since the previous close, a major filing, any filing, a single-stock headline from the five newspaper feeds n8n reads directly, or from any other site feed; beside the same shares on all other stock-sessions.
    (c) The same visible-effect and timing measures for the first single-stock headline per stock and session from those five feeds.
