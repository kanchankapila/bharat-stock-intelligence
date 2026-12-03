# Continuous-session order-book imbalance: capture and pre-registration (AF-20261203-10)

Written 2026-12-03 13:33 IST, before any depth snapshot was joined to any return. Read-only research; nothing is
wired into a score, weight or call.

## Capture
- Source: NSE quote service (`GetQuoteApi` / `getSymbolData`): five bid and five ask levels, total buy and sell
  quantity, last price, traded volume, impact cost, NSE's own update time. (MoneyControl's depth route is BSE only.)
- Universe: the F&O stock list on the latest `stock_futures_eod_history` date.
- Sweeps: 09:20, 11:20, 13:20 IST. A sweep takes 5-6 minutes, so rows are not simultaneous; each carries its own
  observation time. Nothing is taken from 15:15 (closing auction). Table `nse_orderbook_depth`.

## Hypothesis (09:20 sweep only; 11:20 and 13:20 are reported, not judged)
| id | signal | definition |
|---|---|---|
| D1 | best-five imbalance | (sum bid qty 1..5 - sum ask qty 1..5) / (sum of both) |
| D2 | whole-book imbalance | (total buy qty - total sell qty) / (sum of both) |

Expected sign +. A row needs both sides present at level 1.

## Outcome
From the snapshot to the end of continuous trading (close of the last 5-minute bar ending by 15:15,
`intraday_ohlcv`), measured from the mid price at the snapshot for the ordering test, and from the price actually
crossable (buy at ask 1, sell at bid 1) for the book. Both in excess of the same day's universe mean. The return
from the open to the snapshot is partialled out of the signal (imbalance follows the move).

## Verdict
- First and only read at **60 captured sessions** (a session counts with 150 or more names at 09:20). Nothing is
  read before then except row counts and coverage.
- Rank IC per day, calibrated Newey-West p (`signal_eval.calibrated_nw`, horizon 1), Holm over D1 and D2, same sign
  in both halves.
- Book: long the top decile, short the bottom, equal weight, entered at the crossable price, plus 0.083% intraday
  round-trip charges per leg (`indian_market_costs`, no extra slippage: the spread is already paid).
- PASS needs Holm, the expected sign in both halves and a positive net book. A pass is a hypothesis for a forward
  arm, never an edge. Ordering without a paying book is "ranks, does not pay".
- 60 sessions give about 80% power only for a mean daily IC of roughly 0.4 of its daily standard deviation
  (about 0.03 if the daily IC spread is 0.08). Smaller effects can be missed.

## Earliest read
Capture starts with the first scheduled sweep after the `bharat-server` restart. 60 sessions from early December
2026 puts the read no earlier than the first week of March 2027.
