# Pre-registration: IPO lock-in expiry, and a three-part combination (AF-20261229-18)

Written 2026-12-29, before any return was computed. Only counts were looked at. Run once with `research/out/edge-tests-20261229/run.py`.

## Why these two

- **Lock-in expiry.** Anchor investors in an IPO may not sell for 30 days after allotment. For issues opened from 1 April 2022, half of their
  shares stay locked for 90 days. The date is public in advance, the extra supply is real, and it has not been tested here.
- **Combination.** Momentum, profit growth and low volatility are the three stock properties with the most outside support that we can rebuild for
  2012 to 2026. A momentum and profit-growth blend already failed here on 2022 to 2026 (2026-11-10). This is a different question: three parts, 13 years,
  and a rule that limits trading. Momentum and low volatility have been looked at before on parts of this price file, so their share of any result is not
  fresh evidence. A pass here is a candidate for a forward test, never a buy rule.

## Data

Daily NSE prices 2010-10 to 2026-12, old symbols joined to current ones, previous closes corrected for splits and bonuses, as in AF-20261229-15.
Listing dates: `nse_stocks.listing_date`, used only when the first traded day in the price file is within 7 days of it. Demerged companies cannot be told
apart from IPOs with this data; they dilute the effect and are kept. Profit and sales: MarketsMojo quarterly standalone figures (consolidated quarterly
figures were not compulsory before 2019), taken as known 60 days after the quarter ends.

Every trade is at an open, after the information was public. Traded value must average Rs 5 crore a day or more (20 sessions; for new listings, all sessions
since listing, at least 10), price Rs 15 or more. Returns are compared with the equal-weight average of all eligible stocks over the same days.

## Hypotheses

| | Rule | Expected |
|---|---|---|
| H1 | From the open of the first session on or after listing + 23 calendar days, to the open 8 sessions later | below the average |
| H2 | Same 8 sessions, from listing + 83 days, only for listings from 2022-04-15 | below the average |
| H3 | Buy at the open where H1 ends, hold 20 sessions, less 0.5% for the round trip | above the average |
| H4 | Each month end, average the percentile ranks of 12-1 month momentum, change in quarterly profit on a year earlier divided by sales a year earlier, and low 126-day volatility. Buy the top fifth, keep a stock while it stays in the top two fifths, equal weights, next open, 0.25% a side on what changes | above the average |

H1 to H3: averaged by calendar month of entry, each month one observation, months with fewer than 3 events left out. H4: one observation a month from
2013-06.

## Pass rule

Holm over the four hypotheses: |t| of at least 2.50, 2.39, 2.24 and 1.96 in order of strength, the expected sign in both halves (to 2019, from 2020; for
H2, before and after 2024-06), and in at least 60% of years. H4 must also beat its best single part, run with the same rule. Fewer than 20 months is LOW-DATA.

Reported but not part of the verdict: H4's yearly return and worst fall against the average, each part alone, H1 at Rs 50 crore a day.
