# Weekly signal-accuracy review, run 2026-12-26

Read-only. `grade.py` is the 2026-12-21 script with only its week start and path changed; it produces `result.txt`. **This week is 3 new
sessions (12-22, 12-23, 12-24; 12-25 was a holiday), so every weekly figure is LOW-DATA.** Rates are per entry date, then averaged.
Universe: NSE equities listed that day, 20-day traded value of Rs 1 cr or more (Rs 5 cr beside it), prior close of Rs 20 or more.

## Answer

Nothing changed: no tradeable edge. Over 89 sessions the published Buys returned -0.07% gross from open to close (p 0.45), before costs. They
fell less than the average stock (+0.11%), which a long-only investor cannot bank. The ranking still does not find the day's biggest gainers:
9.2% were rated Buy, against 11.6% by chance. This week 11 of the 60 top movers were called the wrong way, and one of those exposed a new defect.

**Hit rate of the calls**, open to close, gross:

| Period | Floor | Buys that rose | All names that rose | Mean Buy return |
|---|---|---|---|---|
| 89 dates | Rs 1 cr | 45.8% | 42.2% | -0.07% |
| 89 dates | Rs 5 cr | 46.0% | 42.8% | -0.07% |
| This week, 3 dates | Rs 1 cr | 43.8% | 38.7% | -0.24% |
| This week, 3 dates | Rs 5 cr | 44.1% | 38.3% | -0.20% |

## Did the ranking call the movers?

Share of movers, with the share expected from that day's mix of labels in brackets.

| Movers | Dates | Count | Matched | Opposite | Hold | Not ranked |
|---|---|---|---|---|---|---|
| **This week**, top 10 gainers, Rs 1 cr | 3 | 30 | 13.3% [16.7] | 30.0% [24.8] | 56.7% | 0% |
| This week, top 10 gainers, Rs 5 cr | 3 | 30 | 16.7% [19.6] | 20.0% [23.0] | 63.3% | 0% |
| **This week**, top 10 losers, Rs 1 cr | 3 | 30 | 26.7% [24.8] | 6.7% [16.7] | 66.7% | 0% |
| This week, top 10 losers, Rs 5 cr | 3 | 30 | 26.7% [23.0] | 6.7% [19.6] | 66.7% | 0% |
| Since 08-12, top 10 gainers, Rs 1 cr | 89 | 890 | 9.2% [11.6] | 23.4% [19.8] | 57.1% | 10.3% |
| Since 08-12, top 10 gainers, Rs 5 cr | 89 | 890 | 10.9% [13.3] | 20.9% [17.5] | 58.1% | 10.1% |
| Since 08-12, top 10 losers, Rs 1 cr | 89 | 890 | 19.9% [19.8] | 10.7% [11.6] | 60.3% | 9.1% |
| Since 08-12, top 10 losers, Rs 5 cr | 89 | 890 | 19.1% [17.5] | 11.9% [13.3] | 60.2% | 8.8% |

Baseline (86 dates, Rs 1 cr): gainers 9.1% matched and 23.1% opposite, losers 19.8% and 10.9%, so no real change. Wrong-direction calls: 11 of
60 this week, 19 of 120 in the baseline's last six sessions. Gaps, volume shocks, 52-week highs and lows, and 5- and 21-session movers are in
`result.txt`. There were no unsupported labels. The not-ranked share comes almost entirely from before 2026-10-06; two liquid names a day are unranked now.

## Signal rows, against the 2026-12-21 baseline

First open after the row was created, Rs 1 cr, gross. One-session windows are independent; divide dates by 5 for the 5-session rows.

| Source | Sessions held | Dates | Signed return | Excess (baseline) | p of excess (baseline) | Win / same-direction base |
|---|---|---|---|---|---|---|
| technical (from 11-13) | 1 | 28 | +0.10% | +0.05% (+0.07%) | 0.045 (0.011) | 54.2% / 51.5% |
| technical | 5 | 25 | +0.47% | +0.36% (+0.37%) | 0.021 (0.033) | 56.5% / 51.9% |
| technical, Bullish rows only | 1 | 28 | -0.14% | +0.08% (+0.10%) | 0.030 (0.007) | 44.0% / 40.7% |
| technical_scan (Buy only) | 1 | 90 | -0.14% | +0.08% (+0.08%) | 0.036 (0.029) | 44.2% / 41.6% |
| technical_scan | 5 | 86 | -0.20% | +0.23% (+0.21%) | 0.041 (0.057) | 44.8% / 41.4% |
| screener | 1 | 90 | +0.08% | +0.15% (+0.16%) | 0.050 (0.041) | 48.3% / 46.9% |
| screener | 5 | 86 | +0.20% | +0.34% (+0.35%) | 0.098 (0.102) | 48.3% / 46.7% |

- Nearly all dates are shared with the baseline, so small moves in p are neither confirmation nor decay. About 30 readings, uncorrected.
- The 5-session rows have 5 to 17 independent windows (LOW-DATA). At Rs 5 cr the one-session excess is +0.07%, +0.05% and +0.15%.
- Every long-only return measured is negative before costs. No one-session excess covers a 0.30% to 0.50% round trip.
- Top-10 gainers caught by bullish rows this week, against chance: technical 10 / 12.5, technical_scan 0 / 2.8, screener 3 / 4.4 (of 30).
  Bullish `technical` rows also covered 23 of the 30 top losers. They pick names that move, not direction.

## Every opposite call, traced to the batch that was graded

**Rated Sell, then rose (9).**
- **Six were Sell on the blend itself:** SJVN (+20.0%), TRUALT (+8.1%), GOCOLORS (+7.6%), TVSELECT (+11.2%), INDOCO (+12.7%), WALCHANNAG (+8.0%).
  All six had a trend score of 0 and traded below their 50- and 200-day averages: beaten-down names that bounced.
- **Three were Hold until a risk penalty made them Sell:** CGCL (+13.4%, 58.9 to 20.6), RIR (+14.5%, 53.2 to 26.6) and CORDELIA (+8.6%,
  36.7 to 25.7, volatility penalty). RIR's flag was "Decreasing ROCE". CGCL's was a falling-price screen; see finding 1.

**Rated Buy, then fell (2).** SHRINGARMS (-20.0%, Strong Buy at 91.5, with a bearish-news flag that does not change the label) and COMSYN
(-20.0%, Buy at 70.3). No penalty applied to either. COMSYN then fell 20% and 10% more on the next two sessions.

**The technical half said nothing on 10 of the 11.** Their technical score is the day's "no pattern" value (41.3 to 41.8), which 74% of names
share. The confluence score and penalties made the label. The tie is known (AF-20261224-114, open); SHRINGARMS was the exception.

**Was it knowable?** We hold no NSE filing before the open that explains any of the 11. Nearest: TVSELECT named a new CEO the evening before;
CGCL had raised Rs 3,500 cr on 12-21 and fallen 23% in two sessions; INDOCO had a BSE shareholding disclosure on 12-22 (title only). SJVN and
COMSYN answered the exchange about media reports and rumours only the day after. COMSYN also had a bulk sale of 365,455 shares on 12-21. The cause of each move was not established.

## Findings

1. **New: a falling-price screen halves the score as if it were a company risk (AF-20261226-04, open).** ETnow's "Increasing Trading Activity
   with Negative Weekly returns" is filed under risk red flags for mid caps (8654) and micro caps (8653), but under momentum for large caps
   (8655). Today's keyword rule gives all three the risk category because of "weekly losses"; without that word it does not. `screener_master`
   also has all three as risk, so the two tables disagree on 8655. Which writer stored the live labels was not traced. It was the only red flag on 21 to 27 names a batch, and 10 to 13 of those a
   day would not be a Sell without it, out of about 740. CGCL was one: 41.2, a Hold. Rebuilding the flags from stored screener
   membership matched all 440, 440 and 433 flagged names. Effect on accuracy: not measured.
2. **TVSELECT's red flag is deliberate, not new.** It comes from "Decreasing Quarterly Losses", which sounds positive. The veto was removed and
   then restored on 2026-11-06 after a replay (AF-20261105-03). It did not decide this label: TVSELECT was already Strong Sell.
3. **The baseline moved slightly, for a known reason.** 1,622 more bars have no exchange row for their symbol. All are history copied to
   renamed stocks on 12-22 (AF-20261222-05). Re-running the baseline dates today moves no Rs 1 cr excess return by more than 0.004 points.
4. **Provenance is sound.** The creation-time check still returns 108 rows, newest 2026-09-29. No new contradictory signals (still 8,704).
5. **The nightly mover report is working again** (AF-20261221-21): 12-22, 12-23 and 12-24 all have rows.
6. **Prices are sound.** This week's closes match the NSE file except BOSCHLTD (ex-date 12-23) and SBCL (12-24), whose earlier bars are
   rescaled for a bonus or split. Bosch's 20-for-1 is right (3:1 bonus and 1:5 split), so its +19.5% on 12-23 is real. All 38 suspect bars
   are names absent from the NSE file that day.

The script also prints returns for penalty-made against ordinary Sells. They are **not quoted**: that split is a frozen forward test counting
from 2026-12-22 (AF-20261030-05). `stock_ohlcv` held 2,893,220 rows and `screener_appearances` 2,700,659.

## Questions for the owner

1. **Should the falling-price screen stop counting as a company risk?** Recommended: not yet. Replay it first under the rule used on 2026-11-06,
   because the last "obvious" fix of this kind failed that replay. If it passes, give all three versions one non-risk category.
2. **Should a penalty-made Sell be shown as "Hold, high risk" before the forward test ends?** Recommended: wait for the verdict (100 dates or
   2027-06-30), unless you want it changed for clarity alone.

## Not done

No scoring or signal logic was changed, nothing was written to the database, and nothing was committed, pushed or restarted.
Files changed: this folder (`README.md`, `grade.py`, `result.txt`) and one new row in `docs/audit-findings.md`. `.claude/settings.local.json`,
`src/server/mc_sector_cache.json` and `research/out/signal-rescue-20261225/` were already changed or untracked before this run.
