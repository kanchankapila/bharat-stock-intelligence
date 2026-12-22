# Weekly signal-accuracy review, run 2026-12-21

Read-only. `grade.py` produces `result.txt` (about 55 s). Every rate is computed per entry date and then averaged. Prices are
`stock_ohlcv` with suspect bars removed; the 12-08 to 12-21 closes match the NSE file to within 3 names a day. Universe: NSE
equities the exchange listed that day, trailing 20-day traded value of Rs 1 cr or more, prior close of Rs 20 or more. Rs 5 cr is
in `result.txt` beside it.

## Answer

Nothing here is a tradeable edge. The published ranking still orders stocks slightly better than chance, but its Buy calls are not
proven to make money: from open to close they returned -0.06% gross (p 0.5), against -0.17% for all names (86 dates). At the
same-day costs in `measurement.md` (0.10% to 0.37%) that is about -0.16% to -0.43% net. They beat a falling market; they did not rise.
It does not find the day's biggest movers: 9.1% of the top-10 gainers were rated Buy, against 11.4% expected by chance.

## Against the baselines

The old entry rule (created before the signal date's own open) now selects 2 dates since 2026-08-13, because every live source
writes during or after the session. So every row below enters at the first open after the row was created. The figures are
therefore not a like-for-like continuation of the 08-12 or 08-22 tables. The AI source stopped on 2026-08-08 and cannot be
re-measured.

| Source | h | Dates (effective) | Signed return | Excess over universe | Calibrated p of excess | Win, against same-direction base |
|---|---|---|---|---|---|---|
| technical (from 11-13) | 1 | 25 (25) | +0.12% | +0.07% | 0.011 | 54.4% / 51.5% |
| technical | 5 | 22 (4.4) | +0.47% | +0.37% | 0.033 | 56.5% / 51.8% |
| technical_scan (Buy only) | 1 | 87 (87) | -0.13% | +0.08% | 0.029 | 44.5% / 41.7% |
| technical_scan | 5 | 83 (16.6) | -0.17% | +0.21% | 0.057 | 45.1% / 41.8% |
| screener | 1 | 87 (87) | +0.09% | +0.16% | 0.041 | 48.4% / 46.8% |
| screener | 5 | 83 (16.6) | +0.21% | +0.35% | 0.102 | 48.2% / 46.6% |

- All figures are gross. The largest one-day excess (0.16%) is below a delivery round trip of 0.30% to 0.50%.
- Long only, which is all a cash investor can hold overnight: `technical` Bullish rows returned -0.11% in one session (p 0.28; -0.08% at
  Rs 5 cr). Its positive signed return and 54% win rate come from Bearish rows in a falling market. `technical_scan` is long only already.
- Of the 264,696 rows since 2026-08-13, 217 Neutral and 25 SCREENER_SURFACING rows are not directional; rows still waiting for a next open
  and 8,704 symbol-sessions that one source called both ways are also left out.
- These are 6 of about 30 readings in the run, uncorrected. None would survive a correction for that many tests.
- 21-session rows have 0.3 to 3.2 effective dates and say nothing. The 08-12 result at 21 sessions (-3.05%) is not supported.
- `screener` signals are same-session calls (horizon 0), so a next-day entry grades them after their stated life.
- `technical` before 2026-11-13 carried the previous session's bar and is left out.

## Did the ranking call the movers? (86 sessions with a pre-open batch; the 08-12 baseline had none)

Per-date share of movers, averaged, with the share expected from the mix of labels that day in brackets.

| Movers | Count | Matched | Opposite | Hold | Not ranked |
|---|---|---|---|---|---|
| Top 10 gainers, 1 day | 860 | 9.1% [11.4] | 23.1% [19.7] | 57.2% | 10.6% |
| Top 10 losers, 1 day | 860 | 19.8% [19.7] | 10.9% [11.4] | 60.1% | 9.2% |
| Up 4% or more on 1.5x volume | 4,827 | 12.6% [11.4] | 17.8% [19.7] | 60.7% | 8.9% |
| Down 4% or more on 1.5x volume | 1,685 | 18.3% [19.7] | 13.9% [11.4] | 59.3% | 8.5% |
| Gap up 3% or more | 1,901 | 7.7% [11.4] | 22.7% [19.7] | 60.4% | 9.3% |
| Top 10 gainers, 5 days | 820 | 9.8% [11.3] | 21.1% [19.5] | 55.9% | 13.3% |
| **Last 6 sessions**: top 10 gainers | 60 | 11.7% [14.9] | 18.3% [23.9] | 70.0% | 0.0% |
| **Last 6 sessions**: top 10 losers | 60 | 20.0% [23.9] | 13.3% [14.9] | 65.0% | 1.7% |

- No unsupported labels. Every row sums to 100%.
- The six-session rows are too few dates to mean anything.
- 52-week highs and lows look well called (33.6% and 43.5% matched). That is likely mechanical, not tested: a stock near its high already has a high score.
- Bullish `technical` rows covered 399 of 850 top-10 gainers against 350 by chance, and 458 of the top-10 losers. They pick
  names that move, not direction. `technical_scan` and `screener` caught gainers no better than chance (80 / 86 and 74 / 79).
- The 5, 10 and 21-session profit of the published calls belongs to the frozen forward test (AF-20261006-03) and was not re-read here.

## Every opposite call last week, traced

19 opposite calls in 6 sessions: 11 rated Sell that rose, 8 rated Buy that fell.

**Rated Sell, then rose.** Eight of the eleven were made into a Sell by a risk penalty, not by a bearish score: QUICKHEAL (+10.0%,
score 78 and Buy before penalties, Strong Sell at 19.7 after), TCC, RICOAUTO, AGIIL, INA (+20.0%), BPLPHARMA, RAYMONDLSL and
HIMATSEIDE (all Hold before). Three were Sell on their own scores: CAMLINFINE, WCIL (+15.2%) and KALAMANDIR.

**Rated Buy, then fell.** RBZJEWEL, GAIL (-7.1%), STUDDS, SYNGENE (-8.1%), BANKINDIA, UNITEDPOLY, WAAREEENER and PREMIERENE. All were Buy
on the blend, with no penalty. BANKINDIA carried a bearish-news flag that did not change its label. WAAREEENER and
PREMIERENE are both solar makers and fell on the same day.

**Filings.** 15 of the 19 have no NSE filing in our store from the three days before. WCIL had one that could matter: a change-of-shareholding
disclosure (Regulation 29(2)) on Saturday 12-19 at 18:02, before the +15.2% on Monday. The store holds its title only, so whether it was a
purchase or a sale is not known. PREMIERENE announced a US partnership on 12-16. INA (a CFO resignation) and WAAREEENER (ratings, a
plant visit) had nothing that points to the move. The cause of each price move was not established.

**Not ranked:** MOMSBELIEF (-7.7% on 12-14), a new listing that missed the price reconcile (AF-20261212-07). Confirmed: its first
`technical_signals` row is dated 12-14, written that evening, so the 12-11 batch had nothing to score. Ranked since the 12-15 batch.

## Findings

1. **A risk penalty is published as a bearish call (AF-20261030-05, open; new evidence).** Since penalties were recorded (29 dates from
   2026-11-06), 229 of 386 Sell labels a day (59%) were Hold or Buy before penalties. Last week it was 263 of 358 (73%).

   | Rs 5 cr floor, 29 dates | Open to close, excess | 5 sessions, excess | In top-10 gainers | In top-10 losers |
   |---|---|---|---|---|
   | Sell from the blend | -0.11% (p 0.28) | -0.92% (p 0.02, 5 effective dates) | 29 (chance 24.3) | 13 (chance 24.3) |
   | Sell made by a penalty | +0.00% (p 0.93) | -0.02% (p 0.93) | 61 (chance 40.5) | 58 (chance 40.5) |

   The penalty marks names that move a lot in both directions. It is a reason not to hold them, not a forecast of a fall. This
   split was chosen after seeing last week's misses and covers 29 dates, so it is evidence for the open row and not a verdict.
   At Rs 1 cr the penalty group is slightly negative (-0.05% a day, p 0.19).
   **Update 2026-12-22:** pre-registered the same night as a forward test (commit 28f19210,
   `docs/audits/2026-12-21-label-steadiness-preregistration.md`); it counts from 2026-12-22, verdict at 100 dates or 2027-06-30.
2. **The nightly mover report left a permanent hole after an outage (AF-20261221-21).** It graded only the newest session, so 2026-11-13
   and 2026-12-18 had no row. The same missed runs left no `technical` signals for 2026-12-18 (also 2026-09-30); those cannot be recreated.
   **Update 2026-12-22:** fixed by commit 2f29bc81. The nightly run now grades every ungraded session since the last stored one, up to 10, and the
   candidate-list edge skips lists written after the open they are graded on. 11-13, 12-18 and 12-21 now have rows, read back 2026-12-22.
3. **Coverage changed on 2026-10-06.** 736 liquid names were unranked on 10-05 and 74 on 10-06, when the reward gate became advisory
   (1,482 to 2,328 names a batch). It was 10 a day last week and 0 on 12-21. Not-ranked shares above come almost entirely from before that date.
4. **Provenance is sound.** 108 rows since 2026-08-13 have `created_at` more than 60 s before `signal_generated_at`; all gaps are 1 to 3
   minutes, 105 of them from one scan on 2026-09-18, and the newest is 2026-09-29. No writer has regressed.
5. **Screener rows no longer contradict each other.** One symbol carried both BUY and SELL on 8,057 of 9,224 symbol-days in September, 0 in
   November and 3 in December.

Three sessions since the baseline had no pre-open batch and are excluded: 2026-09-15, 09-29 and 11-16.
No weekly run is recorded in the session log between 2026-08-22 and this one.

## Open

- 13,290 non-suspect equity bars (201 symbols, from 2025-07-25) have no exchange row for that symbol and date, and were left out. 4,423 are
  under 21 retired symbols such as KOTAK and POLICYBAZAAR (known, AF-20260930-16). The other 8,867 are under 170 active and 10 delisted
  symbols and were not traced. Across the whole set 3,385 have zero volume. The count falls from about 1,300 a month in 2025 to 33 in
  December 2026, with none on 12-17.

## Not done

No scoring or signal logic was changed and nothing was written to the database.
