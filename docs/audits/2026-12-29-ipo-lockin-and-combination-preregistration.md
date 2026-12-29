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

---

# Results (added after the run, 2026-12-29)

One run, `research/out/edge-tests-20261229/output.txt`. Rules above unchanged.

| | Months | Result against the average stock | First part / second part | Frozen verdict |
|---|---|---|---|---|
| H2, 90-day lock-in ends | 39 (327 events) | -2.26% in 8 sessions, t -4.65 | -3.00% / -1.94% | **PASS** |
| H3, buy 20 sessions after H1 | 63 (520 events) | +2.94% net, t 3.80 | +3.67% / +2.69% | **PASS** |
| H1, 30-day lock-in ends | 63 (521 events) | -1.24% in 8 sessions, t -2.38 | -2.10% / -1.02% | **PASS** |
| H4, three-part combination | 162 | +0.24% a month net, t 1.23 | +0.32% / +0.16% | **FAIL**, also below momentum alone (+0.39%) |

## Judgement, from checks made after the result (`checks.txt`), not part of the verdict

- **H2 holds up.** Listings since the rule began fall 2.3% in the 8 sessions from day 83 (t -4.8); the windows before and after are near zero. Listings
  from before the rule, which had no 90-day lock-in, show +0.1% on the same days. In 2026 real IPOs fell 2.7% (43 events), other new listings 0.7% (41).
  70% of events are below the average. It says what not to buy; it cannot be sold short in cash.
- **H1 is weak now.** Since April 2022: -0.65%, t -1.0, and the window a week earlier looks the same.
- **H3 is not a buy rule yet.** Only 51% of events beat the average, the middle one by about 0.1-0.3%; the mean comes from a few large winners. At
  Rs 50 crore a day it is +1.5%, t 1.75. Holding periods overlap from month to month, so its t is overstated. The gain peaks from day 41 (+2.9% in 8
  sessions since 2022). Banks that ran the issue may not publish research until 40 days after it, which could explain it. That reason was found after the
  result.
- **Limits.** The listing dates come from today's stock list: an IPO since delisted may be missing, which flatters H3. "New listing" also includes
  companies moving up from the SME board, or already on BSE, not only the demergers named above; they dilute H1 and H2.
- **H4's own figures:** +18.8% a year net against +14.8% for the average stock before costs, worst fall 26% against 45%. The smaller fall is real in this
  sample, the extra return is not established. No further blends of these three.

## Use

No page rule now. Our list admits a company after 60 sessions, about 85 calendar days, so IPOs join it as this window opens; none was a published Buy in the
window so far (22 Holds, 1 Sell). The exact end dates are in the InvestSights IPO list (`lock_in_anchor_rem_date`).

## Forward test, frozen here

Mainboard IPOs in `nse_ipo_calendar` (`phase` past, `series` EQ, Equity or BE) with a first traded day within 7 days of `listing_date`, whose window opens on or after
2026-12-30. The run above took its listings from `nse_stocks.listing_date`; only that list changes. Same code, filters and month averaging; one look, on 2028-07-31. H2 passes at
t -1.65 or below over at least 15 months; H3 at t 1.65 or above, net, with the middle event above zero. Fewer than 15 months is LOW-DATA. Nothing is read earlier.
