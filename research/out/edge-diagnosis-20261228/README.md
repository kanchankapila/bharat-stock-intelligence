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
lots. 

## The test on real futures prices (same day): both versions fail
**Frozen outcome VOID (one registered check compared two different moments); ruling, a judgement: FAIL, closed.**
`futures_test.py`, output in `output-futures-test.txt`, rules in `docs/audits/2026-12-28-stock-futures-long-short-preregistration.md`. Long minus short nets +0.106% per 3 sessions on 2013-2021 (t 1.38) and -0.048% on 2022-2026;
short against NIFTY +0.056% and -0.126%. The ranking is right a little more often than not in both periods; the gain is smaller than the cost since 2022. `fast_filings.py`: reading order wins within a minute does not pay either.
To repeat: `share_cache.py <folder>`, then `futures_test.py <folder>`; the futures and delivery files come from NSE's daily archive.

## The other December studies on corrected prices (29 December): no verdict changes
`output-december-rerun.txt`; figures in `docs/measurement-history.md` (AF-20261228-12). To repeat, from the repo root:
- `rerun_corrected.py research/out/af-20261217-12/<script>.py` runs those studies unchanged, with the recorded split factor in the previous close.
- The seasonality, sector and turn-of-month scripts read the folder `fix_prev_close.py` writes.
- `unread_tables_extract.py <folder>` rebuilds the inputs of `research/out/unread-tables-20261225/run.py` in `raw/` and `fix/` (both must exist).
- `btst_1500.py` splits the 15:00 buys into stocks locked at their price limit and stocks that could be bought.
