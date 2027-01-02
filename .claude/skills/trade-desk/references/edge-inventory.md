# Edge inventory: what may be traded here

The trading view of `.claude/rules/measurement.md`, which is authoritative. Read 2026-12-21. Re-read the source before quoting a number.

## Proven and tradeable

**Nothing.** No setup, factor, model or published label has passed all four steps in `measurement.md` ("What counts as an edge").
Any real-money trade taken from this platform is discretionary, and must be described that way.

## Was called an edge, is not

**Capitulation triple** (`gap_down` and `open_eq_low` and `top_loser` on session D, buy the D+1 open, sell the D+1 close). Its
original +0.53% a day (t 3.61) was an excess over a universe that was itself falling on those days. Re-checked 2026-10-27
(AF-20261026-73) and 2026-11-26 (AF-20261126-13): long-only after a 0.30% round trip it earns +0.16% a day (t 1.08), 2026 is -0.47%
(t -1.79), and it earns nothing on names above Rs 25 cr of daily traded value. `live_capitulation_screener.py` still records it for
measurement. Do not trade it on the old figure.

## Leads being watched, not for sizing

| Lead | Use today |
|---|---|
| Bonus and split announcers lag matched stocks for about 5 sessions (AF-20261220-17) | a reason to delay a new buy; not a short |
| A share in the 20 sessions after it goes ex-rights (AF-20270102-05) | a reason to delay a new buy: -4.01% against similar stocks (t -3.41), less sure since 2024; not a short. Buying after the fall is untested |
| Stocks joining the Nifty 500, from the announcement to the effective date (AF-20261230-21) | none. +2.07% net against similar stocks, but half the events lose and the stock itself gained only 0.33% from 2019 |
| A stock up 3% or more on a weak market day (AF-20261230-28) | do not buy: -1.19% over the next week, t -6.90 |
| NiftyTrader live screen at 09:30 (AF-20261230-29) | none. The strong finishers it names have already moved 6%; buying at 09:45 loses 0.59% after costs |
| Post-results drift on profit growth, 21 sessions (AF-20261008-42) | forward test, verdict 2027-06-30 |
| Closed at the day's high, held overnight, Rs 25 cr and above (AF-20261217-12) | forward test, about four years. Next-day follow-through after a high is negative |
| Momentum 12-1 and book-to-price, monthly | positive on 2021-2026, fading in 2025-2026; momentum failed on 2011-2020 |
| `breakout_score` | forecasts how far a stock moves, not which way. A reason to size down or widen a stop |

## Do not use as a reason to buy

Oversold or overbought indicators, moving-average crosses, VCP, candle and chart patterns, order blocks and structure breaks, 20-day or
52-week highs, opening-range breakout, VWAP cross, gap up or down, screener counts or consensus, news sentiment, analyst target upside,
broker calls, vendor ratings, FII or client positions, put-call ratio, delivery percentage alone, sector strength alone. Each was tested
here and either has no edge or loses after costs. The readings are in `measurement.md`, "Already tested".

## What the platform's own outputs are worth

| Output | Measured value | Use |
|---|---|---|
| `unified_recommendations` rank | small positive ordering (rank IC +0.046 at 5 sessions, 14 effective dates); published Buys have not beaten a random liquid pick after costs | context and shortlist, not an instruction |
| `conviction_level` | does not say how likely the call is to work, and the top 1% by score did worse than the full published set | do not size by it |
| `position_size_pct` | unvalidated; the API returns it as null | do not quote |
| `stop_loss`, `target_1..3` | plans lose about 0.6% net at every geometry tried | a price to define risk, not an expected outcome |
| `calibrated_win_probability` | orders weakly, not a probability | rank only |
| `signal_outcomes` win rates | two label definitions that cannot be compared | filter `label_definition` first |

## Moving something into "Proven"

Pre-register it, run it through `factor_backtest.py` with `--min-adt 50000000` or `signal_eval.py`, count every variant tried, confirm it on data
that did not suggest it, record the verdict in `measurement.md` whether it passes or fails, and get the owner's decision.
