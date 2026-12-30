# NiftyTrader's live screen at 09:30 as an early intraday signal: rules (2026-12-30)

AF-20261230-23. Written and committed before any result of this test was seen. Everything read so far is counts, the agreement of two end-of-day lists, and runs with shuffled outcomes.
The owner asked: can NiftyTrader's live screen, alone or in combination, give an early edge within the day, checked against its end-of-day screen?

## Already answered on much the same sessions; not repeated

Single filters (July: 256 settings; August: 42 filters), opening-range filters (2026-11-26), a weighted filter score, filters newly entered and breadth at 10:00 (2026-12-17), waiting for a strength flag
to clear and close-of-day strength (2026-12-26), and the eight saved combinations (2026-12-26). None earns its costs. The sample here is **not fresh**, so a pass is only a lead that needs a paper record on new sessions.

## Data, counted first (`counts.txt`)

- 73 sessions, 2026-09-01 to 2026-12-29, about 1,108 stocks each. Captures older than 120 days are deleted every night (owner's decision, AF-20261220-16), so older sessions no longer exist.
- The first 45-filter capture from 09:30 (it takes two to four minutes). `orb5minHigh` is empty in 72 of 73 sessions. Two or more other filters may be empty throughout; an empty filter adds nothing to a model.
- Stocks with Rs 5 crore or more of average daily value over the 20 sessions before; not on a surveillance list today (today's list: hindsight); no split, bonus or rights issue within a session;
  15:15 price within 3% of the day's close (removes wrongly booked bars, 631 rows); a trading range in the entry bar, so that it could be bought.
- End-of-day strong list: closed 5% or more above the previous close. NiftyTrader's own end-of-day list has 1,203 such names on 66 sessions; 1,198 are the same as ours. **That list is stored under the day it was
  fetched, usually one session late;** it is joined here on the session it describes. The live screen's own end-of-day capture agrees less (1,221 of 1,275).

## The two tests

Buy at the open of the 09:45 bar, sell at the close of the 15:00 bar (15:15). Cost per stock from `indian_market_costs.py` (middle 0.18%); 0.30% also shown. Long only. Models are fitted on the first 25 sessions,
refitted every 5 on all earlier sessions, and judged on the last 48. One observation a session.

- **L1, forecast.** A model gives each stock the chance of finishing on the strong list. Take 10 a day. Compare with up to 5 stocks of the same day whose move at 09:30 is within 0.5 points, because a stock
  already up 4% reaches a 5% list more easily than others. Judged: the share that finishes strong, picks minus matches. Pass: p within Holm over two, both halves above zero, and a larger gain on the strong list than on
  the weak list (down 5% or more); otherwise it finds stocks that move, not stocks that rise.
- **L2, money.** A model of the 09:45 to 15:15 return against the day's average stock. Buy the best 10 a day. Judged: return against the average stock after costs. Pass: p within Holm over two, above zero, own return after
  costs above zero, both halves of both above zero, and at most 2.5% of 500 random lists of 10 at the same minute and cost do as well.

Each model runs twice: on 27 inputs without the live screen (move, gap, first 15-minute bar, volume, against sector and market, pre-open gap and order imbalance, the evening before's returns, distance to highs and lows, RSI, volatility)
and with its 41 stored filters added. The second minus the first shows what the live screen adds. **The verdict is for the model with the live screen.** A pass on L1 without L2 is a forecast that cannot be bought.

If both fail, no other capture time, list size or exit is tried on these sessions.

## Dry runs (`placebo.txt`)

Outcomes shuffled among the day's stocks: both fail, as they should. With 0.60% added to the 11% of stocks above the market and on the "higher high, higher low" filter: both pass. The smallest gain
the money test could prove is about 0.17% a session after costs.
The script prints real results only with `--real <commit>` and stops unless that commit holds the identical script.
