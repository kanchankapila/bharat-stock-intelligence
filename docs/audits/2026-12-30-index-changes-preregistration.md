# Pre-registration: stocks that join or leave an NSE index (AF-20261230-21)

Written 2026-12-30, before any return after a real announcement was computed. Only counts, dates, the matching balance and runs on random stocks
(`placebo.txt`) were looked at. Run once with `research/out/index-changes-20261230/run.py`.

## Why

Index funds must buy a stock that joins an index and sell one that leaves, on a day known weeks ahead. Item 3 of "Extra data most likely to give an edge" in
`docs/data-source-options.md`. No earlier test of it was found in `measurement.md`, `docs/measurement-history.md` or the ledger. Published Indian studies
mostly find small effects that fade within days, so the expectation is modest.

## Data

- **Changes:** 498 equity-index press releases of NSE Indices, 2010 to 2026 (496 from niftyindices.com, two missing there from the exchange's archive).
  129 change a broad index. Each has an announcement date and an effective date. In and out counts match for each index to within 9.
- **Names:** old symbols joined to current ones with the exchange's symbol-change file. Names without a symbol (2010 to 2012) matched by company name.
- **Prices:** NSE daily files 2010-10-01 to 2026-12-29, delisted companies included, previous closes corrected for splits and bonuses.
- **Events file:** 8,339 index-level rows, SHA-256 `1a8b69b1058625e525f30c53c6fd360ed82f5617bc4ff54c2f037645d7acf55b`. It is rebuilt by the scripts and not published.
- The same change announced again within 60 days is one event, at the first date. The review of February 2020 was announced, postponed in March and dropped in
  May. It stays in, sold at the date first announced, because a buyer could not have known. The June 2020 review counts as new.

## Groups

| | Meaning | Testable events | Months with 3 or more (to 2018) |
|---|---|---|---|
| A1 | joins the Nifty 50, or enters the Nifty 100 / Next 50 from outside | 179 | 32 (16) |
| A2 | joins the Nifty 500, not in A1 | 370 | 31 (13) |
| R1 | leaves the Nifty 50, or drops out of the Nifty 100 | 165 | 27 (11) |
| R2 | leaves the Nifty 500, not in R1 | 230 | 19 (4) |

R2 is under 20 months, so it is LOW-DATA whatever it shows. Another 1,597 events only move a stock between the Nifty 200, Midcap and Smallcap indices. One index
fund buys while another sells, so no direction can be stated in advance. They are described and get no verdict.

## Rules

- **Buy (A1, A2):** at the open of the first session after the announcement date. Sell at the close of the last session before the effective date, when index
  funds trade. The middle holding is about 22 sessions.
- **Avoid (R1):** the same days. It passes if the stock does worse than its controls. No trade, so no cost.
- **Eligible on the announcement day:** middle traded value over 20 sessions of Rs 5 crore or more, price Rs 15 or more, 60 sessions of history. At least 2 sessions
  to trade. Removals with under 10 sessions' notice are left out (mergers and suspensions).
- **Fills:** no purchase locked at the upper band. A sale locked at the lower band waits for the next free open.
- **Cost:** 0.50% a round trip decides. 0.30% is shown beside it.
- **Control:** the 20 closest eligible stocks on the announcement day by 5-day return, 126-day return, 20-day volatility and traded value, none with an index
  change announced in the last 40 sessions. Returns are limited to -40% and +60%; unlimited returns are shown too.
- **One observation per announcement month** with 3 or more events.

## Pass rule

All of these, for each of A1, A2 and R1:

1. Holm over the three tests, two-sided 5%, in the expected direction (needs |t| of about 2.5 for the strongest).
2. Same sign to 2018 and from 2019, and against the average eligible stock.
3. No more than 2.5% of 100 draws of random stocks on the same dates do as well.

Under 20 months is LOW-DATA. If the random draws average further than 0.40% from zero, the test is VOID. In the trial runs they averaged -0.20% (A1), +0.01% (A2)
and -0.22% (R1), so the method leans slightly against A1 and in favour of R1; rule 3 allows for that. The smallest effect this sample could prove, judged from
random stocks, is about 2.1% (A1), 1.6% (A2) and 2.7% (R1). A smaller real effect would be missed.

**A pass makes a rule a candidate for a forward test, not a buy rule.** Nothing is built unless it passes and the owner agrees.

## Shown without a verdict

R2; the 1,597 tier moves; Rs 25 crore a day and over; every event by half-year; without February to June 2020; sold at the open of the effective date; the 20
sessions after the effective date; each year.

---

# Results (added after the run, 2026-12-30)

One run, `research/out/index-changes-20261230/output.txt`, on the committed script (`5fafb30a`). Rules above unchanged. Every run before that commit used random
stocks (`placebo.txt`).

| | Months (events) | Against matched stocks, net of 0.50% | Net of 0.30% | To 2018 / from 2019 (net of 0.50%) | Random stocks, same dates, before costs | Frozen verdict |
|---|---|---|---|---|---|---|
| A2, joins the Nifty 500 | 31 (369) | +2.07%, t 3.06 | +2.27% | +2.60% / +1.70% | +0.10% on average, 95% of draws -1.16% to +1.53%; 0 of 100 did as well | **PASS** |
| A1, joins the Nifty 50 or 100 | 32 (179) | +0.86%, t 1.07 | +1.06% | +1.75% / -0.03% | -0.06%, -1.52% to +1.39%; 4 of 100 did as well | **FAIL** |
| R1, leaves the Nifty 50 or 100 | 27 (164) | -0.77%, t -0.79 (no cost) | n/a | -1.00% / -0.61% | -0.12%, -1.91% to +1.54%; 23 of 100 did as well | **FAIL** |
| R2, leaves the Nifty 500 | 19 (230) | -3.05%, t -3.58 (no cost) | n/a | -5.73% (4 months) / -2.33% | not run | **LOW-DATA** |

In `output.txt` the lines under DESCRIPTIVE, and all of `checks.txt`, are before costs.

## Judgement, from checks made after the result (`checks.txt`), not part of the verdict

**A2 is a lead, not a buy rule.** After the 0.50% cost:

- 49% of events beat their controls. Without the best 5% of events the average is about -0.06%. A few large winners make the mean.
- With every event counted, by half-year: about +0.9%, t about 1.4. The monthly rule leaves out months with one or two events.
- The stock's own return is +1.59% (t 0.91), and +0.33% from 2019. Most of the gain is relative to other stocks, which a buyer without a short side does not collect.
- At Rs 25 crore a day and over, from 2019: about -0.3%. In 2019 to 2021, all sizes: about -0.5%.
- From 2019 the same stocks also beat their controls by about 1.5% (before costs) in the month before the announcement and in a month well after the effective date,
  against 2.2% inside the window. So not all of it is index funds buying.
- For it: the last 5 sessions before the effective date give +1.26% before costs (t 3.33), as forced buying would, and stocks listed over a year show +2.68%, so
  it is not only new listings. Both were seen after the result. "Hold only the last 5 sessions" is a new idea, not a finding.

**R2 is an observation only.** 67% of removals did worse than their controls, and the fall sits near the effective date. But with every event counted, by half-year, it
is -0.92% (t -0.58), positive to 2018. The registered answer on avoiding removals is R1, which fails.

**A forward test cannot settle this soon.** A2 gives about two usable months a year, so twenty new ones take about nine years.
