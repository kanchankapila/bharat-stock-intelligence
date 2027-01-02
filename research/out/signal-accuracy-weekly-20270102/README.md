# Weekly signal-accuracy review, run 2027-01-02

Read-only. `grade.py` is the 2026-12-21 script with only its week start and path changed; it produces `result.txt`. **This week is 5
sessions, 2026-12-28 to 2027-01-01, so every weekly figure is LOW-DATA.** Rates are per entry date, then averaged. Universe: NSE equities
listed that day, 20-day traded value of Rs 1 cr or more (Rs 5 cr beside it), prior close of Rs 20 or more.

## Answer

No tradeable edge, as before. Over 94 sessions the published Buys returned -0.06% gross from open to close (p 0.47). They beat the average
stock by 0.11% (p 0.001), which does not cover costs of 0.30% to 0.50%. The ranking still does not find the biggest gainers: 9.1% were rated
Buy, against 11.8% by chance. **This week 26 of the 100 top movers were called the wrong way, 23 of them Sells that rose.** Tracing them
found one new defect: our news scorer reads "miss" inside words such as "commissioning" and marks neutral or good filings as bearish.

**Hit rate of the calls**, open to close, gross (sessions are independent windows):

| Period | Floor | Buys that rose / all names | Mean Buy (against all names) | Sells that fell / all names |
|---|---|---|---|---|
| 94 dates | Rs 1 cr | 46.1% / 42.4% | -0.06% (+0.11%) | 59.1% / 56.9% |
| 94 dates | Rs 5 cr | 46.4% / 43.0% | -0.07% (+0.09%) | 58.5% / 56.4% |
| This week, 5 dates | Rs 1 cr | 52.6% / 46.1% | +0.05% (+0.25%) | 56.5% / 52.9% |
| This week, 5 dates | Rs 5 cr | 53.5% / 47.4% | +0.04% (+0.23%) | 55.8% / 51.6% |

Baseline (86 dates, Rs 1 cr): mean Buy -0.06%. Nothing changed that the sample can show.

## Did the ranking call the movers?

Share of movers, with the share expected from that day's mix of labels in brackets.

| Movers | Dates | Count | Matched | Opposite | Hold | Not ranked |
|---|---|---|---|---|---|---|
| **This week**, top 10 gainers, Rs 1 cr | 5 | 50 | 8.0% [16.8] | 46.0% [24.5] | 44.0% | 2.0% |
| This week, top 10 gainers, Rs 5 cr | 5 | 50 | 10.0% [19.6] | 36.0% [22.5] | 50.0% | 4.0% |
| **This week**, top 10 losers, Rs 1 cr | 5 | 50 | 34.0% [24.5] | 6.0% [16.8] | 54.0% | 6.0% |
| This week, top 10 losers, Rs 5 cr | 5 | 50 | 30.0% [22.5] | 8.0% [19.6] | 56.0% | 6.0% |
| Since 08-12, top 10 gainers, Rs 1 cr | 94 | 940 | 9.1% [11.8] | 24.5% [20.0] | 56.3% | 10.1% |
| Since 08-12, top 10 gainers, Rs 5 cr | 94 | 940 | 10.7% [13.6] | 21.4% [17.7] | 57.6% | 10.3% |
| Since 08-12, top 10 losers, Rs 1 cr | 94 | 940 | 20.4% [20.0] | 10.4% [11.8] | 60.1% | 9.0% |
| Since 08-12, top 10 losers, Rs 5 cr | 94 | 940 | 19.5% [17.7] | 11.6% [13.6] | 60.2% | 8.7% |

- Wrong-direction calls: 26 of 100 (22 of 100 at Rs 5 cr), against 19 of 120 in the baseline's last six sessions and 11 of 60 in the
  12-26 run. That is a worse week, on five dates.
- It does not mean the ranking is upside down: Sells were over-represented among the top losers too (34% against 24.5%), and Sells fell
  slightly more often than the average stock. This week a Sell marked a stock that moves a lot, in either direction.

## Signal rows, against the 2026-12-21 baseline

First open after the row was created, gross. One-session windows are independent; the 5-session rows hold 6 to 18 (LOW-DATA).

| Source | Sessions held | Dates | Signed return, Rs 1 cr | Excess, Rs 1 cr (baseline) | p | Excess, Rs 5 cr |
|---|---|---|---|---|---|---|
| technical (from 11-13) | 1 | 33 | +0.09% | +0.05% (+0.07%) | 0.060 | +0.06% |
| technical | 5 | 29 | +0.43% | +0.28% (+0.37%) | 0.076 | +0.35% |
| technical_scan (Buy only) | 1 | 95 | -0.14% | +0.08% (+0.08%) | 0.022 | +0.05% |
| technical_scan | 5 | 91 | -0.31% | +0.23% (+0.21%) | 0.030 | +0.19% |
| screener | 1 | 95 | +0.07% | +0.15% (+0.16%) | 0.048 | +0.14% |
| screener | 5 | 91 | +0.20% | +0.33% (+0.35%) | 0.086 | +0.26% |

No one-session excess covers costs, and about 30 readings were taken with no correction. Top-10 gainers caught by bullish rows this week,
against chance, of 50: technical 17 / 19.2, technical_scan 2 / 5.8, screener 8 / 6.9.

## Every opposite call, traced

Top 10 gainers and losers of each session, Rs 1 cr. "Before" is the stored score before risk penalties; a Sell is below 30.

**13 of the 23 wrong Sells were Hold or Buy until a penalty cut the score.** This shows where the labels came from. It does not compare them
with other Sells; the forward test decides that.

| Stock (session, move) | Before | What cut it |
|---|---|---|
| APOLLOPIPE (12-28, +18.1%), BHARATWIRE (12-31, +16.1%), WANBURY (12-31, +11.0%), KARAMTARA (01-01, +9.9%) | Hold | "Decreasing ROCE" list, score halved (APOLLOPIPE also quality) |
| RIR (12-28, +15.0%), SYSTMTXC (12-28, +6.9%) | Hold | "Decreasing ROCE" and high volatility (SYSTMTXC also quality) |
| GALAPREC (12-28, +7.5%), SUDEEPPHRM (12-28, +7.4%) | **Buy** | "Decreasing ROCE" and high volatility |
| SHALPAINTS (12-28, +10.0%) | Hold | "Negative weekly returns, mid cap" list (AF-20261226-04), high volatility, quality |
| SHALPAINTS (12-29, +10.0%) | Hold | High volatility and quality |
| AXISCADES (12-30, +9.4%) | Hold | "Profit to Loss" list |
| ASIANHOTNR (12-29, +9.2%) | Hold | "Decreasing Quarterly Losses" list and quality. The flag was kept on purpose after a measurement (AF-20261105-03) |
| ARIHANTCAP (12-29, +6.6%) | Hold, 30.97 | High volatility |

**10 were Sell on the blended score itself:** IMAGICAA (12-28, +6.0%), NDLVENTURE (12-30, +13.5%), GENESYS (12-30, +6.9%), SUMICHEM (12-30,
+6.2%), DBL (12-31, +15.5%), BHAGCHEM (12-31, +10.9%), KALAMANDIR (01-01, +15.3%), ASTEC (01-01, +12.6%), BAJEL (01-01, +11.2%), JINDWORLD
(01-01, +10.0%). Penalties lowered some of these further, but did not make them Sells. In all 23 the technical score was the day's "no pattern found" value (about 42 to 44), a known fault (AF-20261224-114).

**3 Buys fell, with no penalty involved:** SBC (12-30, -16.8%), SHREEJISPG (12-28, -10.0%), DELHIVERY (01-01, -7.3%). All were Strong Buy with
a high technical score (95 to 97). No company filing before the open explains any of them.

- **Public before the open, and missed:** BAJEL's order of Rs 350 cr or more was filed at 19:11 IST on 12-31 and held by us at 19:15, before
  the 22:32 ranking. SHALPAINTS announced a production start on 12-26, and was also in the news over ED raids on 12-28. NDLVENTURE filed a
  board outcome overnight, after the ranking. For the rest we found no filing that explains the move.
  WANBURY, KALAMANDIR and SUDEEPPHRM filed during the session, too late for the open. The cause of each move is not established.
- **Not ranked (4 rows):** AONESTEELS three times and ADROITIND once. Both are new listings, and a stock enters only after 60 sessions.
- No split, bonus or dividend fell in the window for any of the names. Every close of the week matches NSE's own file within 0.5%.

## Findings

1. **New, AF-20270102-41: the news scorer matches keywords inside longer words.** "miss" is found in commissioning, transmission, submission and
   commissioner, and "sell" in BEARDSELL. Of this week's 74 NSE filings
   marked bearish and high impact, 57 are bearish only through such an accidental match, BAJEL's order win among them. Some of the 57 are tax
   orders, where a warning may still be fair. Ranking labels do not change, but 32 rows in four rankings carried a "Bearish news" warning
   resting only on these matches, two of them Buys (AMANTA, MMP). The same rows feed a model input and the shortlist's "News since it joined" note.
2. **"Decreasing ROCE" is most of the red-flag rule.** It is the only flag on about 320 of the 435 flagged names a day, and it alone turned 140
   to 159 names a day into Sells, of 710 to 735. This is a count of labels, not a
   result for AF-20261030-05, whose forward test is running. Nothing was changed.
3. The falling-price lists (AF-20261226-04) alone turned 9 to 16 names a day into Sells. That row is due on 2027-01-09.
4. "Not ranked" is restated upwards every week, because a new listing's older prices are loaded once it is admitted. It is not a ranking fault.

Checks: 2,914,605 price rows and 2,834,681 screener rows. The creation-time check is still 108, so no writer regressed. The old script run on
today's data gives the 12-21 figures to within 0.5 points, so the changes come from new sessions.

## Questions for the owner

**Answered by the owner on 2027-01-02: all three as recommended.** The keyword fix is approved for 2027-01-09; penalty-made Sells and the
60-session wait stay as they are. Whether tax orders keep a warning is still to be settled in that fix.

1. **Fix the news keyword matching in the clean-up of 2027-01-09?** Recommended: yes, whole words only, with a test on the BAJEL filing, and explicit words for
   tax and penalty orders if you want those warnings kept. Old rows
   feed a model input, so decide about re-scoring them separately, after measuring it.
2. **Keep "Sell" on names that only a penalty pushed there?** Recommended: keep waiting for the forward test, as you decided on 2026-12-28. Until
   then, read such a Sell as "high risk, do not buy", not as "will fall".
3. **Keep the 60-session wait for new listings?** Recommended: yes. Four missed mover rows in a week do not justify ranking stocks with little history.

## Not done, and files changed

Not measured: returns of penalty-made Sells and of published calls at 5 to 21 sessions, because frozen forward tests own those numbers.
The run itself committed, pushed and restarted nothing. Files changed: this folder (`README.md`, `grade.py`, `result.txt`) and one new row in `docs/audit-findings.md`.
