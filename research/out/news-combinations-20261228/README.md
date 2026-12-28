# Can news plus other data predict a move? (2026-12-28)

Protocol: `PREREG.md`; each part was written before its returns were computed, later parts after the earlier ones were read. Scripts and printed outputs are beside it.
Liquid stocks (Rs 5 crore or more a day), costs from `indian_market_costs.py`, next open after the information, counted per day. "Success" is a trade that ends above its cost.

## Answer

No combination tested earns money after costs as a BUY rule. Combining does lift the success rate, from about 42-46% to 47-50%, which is not enough: the average loss and the cost use it up.
Several patterns say **when not to buy**, and those hold out of sample.

## Buy side

| Part | What was tried | Result |
|---|---|---|
| A | 15,899 results filings with price, volume, delivery and size of the profit change; 10 sessions | Both rules chosen in 2021-23 FAIL in 2024-26: -0.16% and -0.35% a trade against the market, success 46.7% and 48.3%. News alone 42.4%, random stocks on the same days 45.7% |
| D | One model with every long-history input, refitted each year, 308 windows | Rank correlation +0.082, gross +0.17%, net -0.16%. FAIL |
| E | 28 signs, 1,914 pairs and triples, 3 sessions | All ten best FAIL from 2024 on (best +0.17%, t 0.93, success 48%) |
| C | Our own scores, screener counts and vendor scores since August | None passes on direction |
| B | One combined top-20 model on the short recorded tables | Not run: too few independent windows to judge |
| F | 958,459 NSE filings 2021-26, results news left out, 20 kinds, alone or with one of ten conditions | All ten best FAIL from 2024 on (best: dividend news in a rising market, +0.44%, t 1.13, 153 trades). Capacity and start-of-production news lost 0.61% net (t -3.67) |
| G | Margin funding per stock (235 weeks) and short selling reported to NSE (113 weeks), 5 sessions | Real but tiny orderings (rank correlation -0.019, -0.011, -0.011 for margin funding; +0.025 for being on the short-selling list). Every top-20 or bottom-20 basket loses 0.32 to 0.54% a week after costs |

## Avoid side

| Pattern | Reading | Status |
|---|---|---|
| Up 3 points or more on the average liquid stock today, then bought next morning (all such stocks; this row first said "no results in the last 20 sessions", corrected 2026-12-28) | -0.28% against the market in 3 sessions (t -7.85, 53,818 trades, 41% success). Without results in 20 sessions -0.38% (t -7.63, 34,169 trades, 58% lagged); with results -0.02% since 2024 but -0.45% in 2021-2023 | 9 of 10 pre-registered avoid rules PASS from 2024 on, all built on this sign |
| Same, with profit down 25% or more | -0.50% (t -6.34) | PASS |
| Fell 3% or more on results | -1.45% in 10 sessions (t -4.07), negative each year 2021-26, 63% lagged | After the fact: forward test only |
| Opens 2% or more up in the pre-open auction | -0.56% from open to close (t -4.65), 36% rose after the open | 67 sessions, after the fact |
| Filings other than results | None of the ten avoid rules passes from 2024 on | FAIL |

News other than results does show on the day: order wins rose on 63% of days (65% beat the median stock; 2,281 cases), against about 50% for meetings and routine filings. The gain is in the price by that close, and buying afterwards does not pay.

## Sector, index, market

- Sector indices (20, since 2016): nothing passes; best is distance from the 250-day high, t 2.31 against a bar of 3.02.
- NIFTY 50: the opening gap follows the S&P 500's last session (right direction 67% of days against 58%), but that is in the opening price already. Nothing predicts open to close.
- Next 5 sessions: only a rising share of long index futures held by mutual funds passes the bar (t 3.96; 56% up days against 47%). Right in 4 of 5 years. After the fact: forward test only.

## What says a stock will move, but not which way

Volatility, yesterday's volume and an overnight gap separate movers from the rest; they favour fallers as much as risers.

## Today, 2026-12-28, on NSE's official closes

Prices are NSE's closes from `stock_ohlcv`; `extract.py` reads the 15-minute bars, which were not final when first pulled.
945 liquid stocks, median -0.43%: 21 rose 4% or more, 47 fell 4% or more, 4 closed at a new 250-day high (`GALAPREC`, `FINEORG`, `LUMAXTECH`, `STARHEALTH`).

- 57% of the risers had no filing, headline or results date beforehand.
- A filing was the commonest advance sign (43% of risers), but 41% of all other stocks had one too. High volatility did separate movers (33% of risers, 17% of the rest), and 62% of the big fallers showed it.
- Volume at twice normal or a 3% rise the day before lifted the chance of a 4% rise from 2% to about 9%; over 91 sessions, from 5.5% to 8-10%. Both signs are followed by a below-average move after the open.
- New highs are easier to foresee than to profit from: a stock within 2% of its high closes at a new one 28% of the time against 1.6% for all, and its move after the open is no better than the average stock's.
- Over 91 sessions big risers opened 0.8% up and gained 5.5% after the open, so most of the move could be bought, had it been known.

## Data we could collect

| Source | State |
|---|---|
| NSE announcement archive by date | Works back to 2021 with the exchange's release second; used in Part F |
| Margin funding per stock, daily | Free from NSE since 2022, not collected here; tested in Part G |
| Short selling reported to the exchange | Collector merged today; its first run waits for the server restart |
| Daily volatility file, surveillance list, price-band changes | Available; not tested |
| More screeners (most of the endpoint registry) | Same type as those that already failed |

## Data repaired on the way

AF-20261228-07, -08, -09: wrong index closes, index bars saved before the close, the KMSUGAR demerger, and closing bars read before they settle. The sector, index and market results were re-run on the repaired data. The stock parts (A to G) used prices pulled at 14:50, before the KMSUGAR fix: one stock with one false 20% fall on 2026-10-01. The daily closes since 30 November match NSE's file for every stock.
