# Rules set before the test: the six-month lock-in end, when a large part of a new listing can be sold

Written 31 December 2026, before any return of this test was read. Scripts: `research/out/six-month-lockin-20261231/`.

**Decision it improves:** whether to warn against buying a recently listed company in the days around its six-month lock-in end (short term, an avoid rule).
**Who reads it:** the owner, and "Already tested" in `.claude/rules/measurement.md`. Nothing in production reads it.

## Why
For issues after 13 August 2021, shares held before the IPO by anyone but the promoters are locked for six months from allotment (one year before that). When the 90-day anchor
lock-in ends, new listings fell 2.26% against the average stock in 8 sessions (AF-20261229-18). Six months can release far more: over 80% of the company at Paytm, Swiggy and Delhivery.

## What was already seen
**The simple version is already answered: nothing happens.** The checks made on 29 December (`research/out/edge-tests-20261229/checks.txt`) printed 8 sessions from day 180 for all listings since
April 2022: -0.09%, t -0.16, 273 events. Day 150 gave -0.08%. The window below (day 175) shares most of its sessions with day 180. So an average fall across all new listings
is already ruled out, and what is left is narrower: do listings where **much** of the company unlocks behave differently from the rest? That split has not been read.
Because the neighbouring windows were read, the bar is higher than usual (|t| 2.24, not 1.96).

## Data
- **Real IPOs only:** NSE's own list of past issues, mainboard shares, opened on or after 1 September 2021 (SME issues, trusts, demergers and moves from other boards are out). They must trade
  Rs 5 crore a day or more over the last 20 sessions, at Rs 15 or more. Three issues with a temporary code in that list were matched by hand (Ola Electric, Saatvik, DCX), before any return was read.
- **Share about to unlock:** shares locked with public (non-promoter) holders, over all shares, in the company's last shareholding filing made public before the window opens.
  Read from the filing itself. 235 issues trade enough; 222 have it. Range 0% to 86%, middle 9%. Names and shares are in `events-output.txt`.
- Prices, eligible stocks and returns: the code of the 90-day test, from the daily NSE files.
- The events file is fixed by its fingerprint: sha256 `29425a3d86b08876b3c4a95a6e11a926dfaa485e2bfd547ec183f2905b7d438c`. It is not in the repository because it holds prices.

## The test
- **Large group:** 10% or more of the company unlocks: 107 listings, 40 calendar months, 2022 to 2026 (57 before December 2024, 50 after).
  The cut was chosen from counts only.
- **Window:** 8 sessions, open to open, from the first session on or after listing + 175 calendar days, about three days before the lock-in ends. This is the 90-day recipe, moved.
- **Measured:** return less the average eligible stock over the same sessions, averaged over events, with the events of one month counted as one group in the t.

## How it is judged
- **PASS (avoid rule):** t at or below -2.24; both halves (before and from December 2024) below zero; at least 55% of events below the average; and lower than the small group.
- **NO FALL OF THE 90-DAY SIZE:** not a pass, and the 95% range lies wholly above -2.26%.
- **NOT PROVEN:** anything else.
- A rise with t +2.24 or more is written down as a lead only.

A pass earns a forward test, not a warning on the page. No other window, cut or group is tried afterwards to rescue a fail.

## What the sample can show
The day-180 line already seen implies an error of about 0.9% for 107 events, so only a fall of **about 2%** can be proven, and one of the 90-day size (2.26%) only just. The 1.4% in the placebo is
too hopeful, because random liquid stocks are calmer than new listings.

## Printed, but cannot pass
Under 10%, and the t of large less small; 20% or more, 30% or more, Rs 50 crore a day or more; only filings dated day 87 or later; the same large group 26 sessions earlier and later and in the 8 sessions either side; buying when the window ends and holding 20 sessions
less 0.5%; results by year; rank correlation of the locked share with the return.

## Known limits
- Day 175 after listing stands in for the exact allotment date plus six months.
- 30 of the large group use a filing dated before day 87, which still counts anchor shares that unlock at 90 days. That can lift a company over the 10% line (Swiggy went from 91% to 83%),
  so a line without those filings is printed.
- A lock-in end is not a sale, and some pre-IPO holders may be free earlier or locked longer.
- 13 of the 235 have no readable filing and are left out.
- It cannot be sold short in the cash market, so even a pass only says what not to buy.

## Checks done before the real run
Random liquid stocks in place of the listings: over 2,000 draws the average is +0.01%, and a false fall appears 2.3% of the time. A planted fall of 2.5% passes (`placebo.txt`).
The script refuses the real run unless the commit holds these exact rules and scripts, the 90-day test's code, and the events file
matches the fingerprint above.
