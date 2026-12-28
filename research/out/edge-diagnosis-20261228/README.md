# Why nothing here pays: where the ranking skill sits (2026-12-28)

Descriptive, not a test: it re-reads the walk-forward model of `news-combinations-20261228` Part D (44 inputs, liquid stocks,
refitted each January, 2023 to September 2026) on data already looked at many times. Nothing here is evidence of an edge.
Run: `python <script> <cache> <sessions>`, with the cache built by `news-combinations-20261228/extract.py` and `panel.py`.

| Question | Reading (3 sessions, before costs, against the average liquid stock) |
|---|---|
| Can we rank stocks? | Yes: rank correlation +0.066 to +0.082, t 13 to 15 |
| Where is the skill? | Worst tenth -0.37% (t -8), best tenth +0.12% to +0.22% |
| Does buying the best tenth pay? | -0.05% to +0.01% after costs at 53% to 67% new names each time |
| Own everything but the worst fifth | +0.02% to +0.035% after costs (t 2.3 to 3.7), +1.4% to +2.9% a year; at 10 and 21 sessions not separable from zero |
| Stocks without futures, best fifth minus worst fifth | +0.55% (t 11), positive every year; they cannot be sold short overnight |
| Stocks with futures, best fifth minus worst fifth | +0.30% (t 5.1), positive every year; gone at 10 and 21 sessions |
| Long best tenth, short worst tenth, stocks with futures | gross +0.29% to +0.35%; net +0.20% at a 0.10% futures round trip, +0.07% to +0.11% at 0.20%, about 0 or below at 0.30% |

Limits: cash prices were used, not futures prices; the trading-cost level decides the sign; the book needs about 20 stocks a side in whole
lots. Next step, only on the owner's yes: a pre-registered test on real futures prices, then a forward run.
