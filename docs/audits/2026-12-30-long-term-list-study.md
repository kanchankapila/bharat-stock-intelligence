# Can we build a tested long-term list? (30 December 2026, AF-20261230-26)

**Recommendation: no. Do not buy or fetch more company data for it, and do not run a long-term test now.** The likely gain is about 2% a year before
costs. That is less than our history can prove even in the best case, and a pass would still need many years of live results to confirm. Nothing was fetched or built for this study.

## The odds

| | |
|---|---|
| Likely gain from picking financially strong companies, in stocks large enough for us to trade | about 2% a year over the average stock, before costs |
| Smallest gain our 2013-2026 history can prove | 3.0% to 4.4% a year at the ordinary bar, 4.2% to 6.1% at the stricter bar we ask of a new idea |
| If a 2% gain after costs is real, chance that the test finds it | 1 in 4 to 1 in 2 (ordinary bar), 1 in 25 to 1 in 8 (stricter bar) |
| Overall chance of clearing the stricter bar (my judgement of the starting odds, see below) | 1 in 20 to 1 in 9 |
| Time for live results to confirm a real gain of 2% a year / 4% a year | 24 to 49 years / 6 to 12 years |

The better end of each range assumes lists as steady as they have been since 2021, when far more companies could be used.

**Where the 2% comes from.** The best-known quality check is the F-score: nine yes-or-no questions on a company's accounts. A study of India for 2013-2022
[reports 17.6% a year above the market](https://eprints.exchange.isb.edu/id/eprint/2415/) for high scorers. But the average company in that study also beat
the market, by about 11%, so the real gain is 6.6%. Half its companies are worth under Rs 156 crore, and it mentions no trading costs. Among its largest fifth of
companies, one extra point adds only 0.7% to 0.9% a year, which is not distinguishable from zero. High scorers sit about two points above average: roughly 2%.

**Related ideas already failed here:** profit growth alone (+0.19% a month, t 1.36), profit growth with momentum and low volatility (t 1.23),
book to price (t 1.18), buying cash-backed profit, and share issuance, which is part of asset growth.

## The cost of trying

The fetch is cheap: 1,686 requests to MoneyControl for asset growth, about 3,400 for the F-score, once; one to two hours at one request every two seconds. The
earlier figure of 1,000 covered today's list only, and testing only today's survivors flatters any result. The real cost is a result we could not act on:
a pass could not be confirmed for years, and a fail would not prove the idea wrong.

## Decisions (owner said yes to both, 2026-12-30)

The list is now called "Positional (up to 15 sessions)". The questions as they were asked:

1. **Agree to stop here?** I recommend yes. I would reopen this for
   dated accounts that include dead companies, or good evidence of 5% a year or more in large, liquid Indian stocks.
2. **Rename the list "Institutional Long Term" on the Top Rated page?** I recommend yes. It shows the same Buys as our 15-session ranking; no long-term test supports the name.
   It is a small wording change. I have not made it.

---

# Supporting detail

## What we hold

| Data | Reaches back to | Do we know when it became public? |
|---|---|---|
| NSE filings with figures (`nse_filing_financials`) | 2025 | Yes, to the minute. Too short: two years |
| NSE filing dates only (`nse_results_filings`) | late 2020; yearly results from March 2021 | Yes |
| Quarterly profit and sales, MarketsMojo | 2012; about 680 companies by mid-2013, 2,400 now | No. Usable with a safe delay |
| Quarterly profit, CMOTS (`cmots_quarterly_results`) | 2016 for about 300 companies, 900 now | No. All stamped 22 December 2026 |
| Yearly cash flow, Economic Times | March 2021 | No |
| `bharat_alpha` figures | NSE profit from 2017 with dates; its F-scores from 2020 | F-scores: no, all loaded since September 2026 |
| Balance sheets: debt, current assets, total assets by year | not held (total assets from 2025) | - |

## Can the two quality ideas be tested fairly?

- **Asset growth: only after a fetch, and only roughly.** It needs one MoneyControl balance sheet for each of 1,686 companies.
- **F-score: needs twice that,** because cash flow before 2021 is missing too.
- **What a fetch cannot fix.** Up to 187 tradeable companies have since merged, failed or changed code (DHFL and Jet Airways among them): up to 17% of the names in 2013-14, under 5%
  from 2022. The vendor may show corrected figures instead of those first published. Before 2021 the publication date must be assumed.

## How the numbers were made

Script and output: `research/out/long-term-power-20261230/`. Names of Rs 5 crore or more a day and Rs 15 or more, funds left out, top fifth of a score,
kept while in the top two fifths, bought at the next open, 0.25% a side. Only random lists and three ideas already graded here were used, so no new idea was tried. "Prove"
means found 8 times in 10. Ordinary bar: t 1.96. Stricter bar: t 3.

| Rebalanced | Random list (best possible) | Noise of profit growth | Noise of momentum |
|---|---|---|---|
| Monthly, 162 months | 2.3% / 3.1% | **4.4% / 6.1%** | 5.9% / 8.2% |
| Quarterly, 54 quarters | 2.5% / 3.6% | 4.9% / 6.9% | 7.5% / 10.6% |
| Yearly, 13 years | 3.8% / 5.9% | 5.1% / 8.0% | 12.3% / 19.1% |

The noise of an F-score list is not measured; profit growth is the closest idea we have, and the kindest of the three. Trading less often does not help, because it leaves
fewer periods to judge by.

**Why ranges.** The profit-growth list moved 1.93% a month away from the average up to 2020, with 187 usable companies, and 1.13% from 2021, with 712. The table uses the whole period
(1.63%). At the 2021 level, 162 months would prove 3.0% / 4.2%. Fetched accounts would fill some of the early gaps, so the truth lies between.

**Starting odds used (judgement):** 60% no gain, 30% a gain of 2% a year after costs, 10% a gain of 4%. That gives 16% to 25% for the ordinary bar and 4.5% to 11% for the stricter one.

**A flaw found on the way.** The two monthly tests of 29 December (share issuance, and the three-part combination) took results as public 60 days after the quarter. For March 2021 only 45% of companies had filed by then (deadlines were
extended); since 2022 it is 86% to 98%. Knowing results early would flatter a test, and both failed anyway. A future test should use the real dates from 2021, and at least 95 days before that (longer for March 2020, when the deadline was also extended).
