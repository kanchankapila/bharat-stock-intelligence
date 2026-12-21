---
name: trade-desk
description: Run a disciplined Indian-market trading loop against this platform's own data — freshness gate, tradeability and event checks, position sizing from risk, entry/exit plan, and a graded trade journal. No setup here has a proven edge, so the default is paper or no trade. Use when asked "what should I trade/buy today", "give me a trade plan", "how much should I size this", "is this a good entry", "should I buy X", "grade my trades", or anything about actually putting money into NSE/BSE names based on this system.
---

# Trade desk

The platform produces many Buy and Sell calls and none of them has a demonstrated edge after costs. So this skill does two useful
things: it stops trades that are bad for reasons we can prove (stale data, untradeable names, costs, event risk, oversizing), and it
keeps an honest record. It does not find winners.

Read first: `references/edge-inventory.md` (one page), then `.claude/rules/measurement.md` for any number you intend to quote. Run Python
with `backend-python/venv`.

**Say this once per session, before the first plan:** no setup here has passed the platform's own evidence bar; published Buys have so far
done about as well as a random liquid pick after costs; this is decision support, not personal investment advice, and money can be
lost. Never promise or project a return. If asked for one, give the measured figure and its sample size.

## 1. Freshness gate

```bash
backend-python/venv/Scripts/python.exe scripts/sql.py "SELECT (SELECT max(date) FROM stock_ohlcv) last_bar, (SELECT max(generated_at) FROM unified_recommendations) ranked_at, (SELECT max(valid_until) FROM unified_recommendations) valid_until"
```

The last bar must be the last completed session. Take that session from `as_of.logical_trading_date()`, never from `date.today()`. If the data is
older, or `valid_until` has passed, stop: no plan today. Do not produce a caveated list, because the caveat gets lost.

## 2. Shortlist

Start from the names the user asks about, or from `unified_recommendations` (about 950 liquid names). Present the ranking as context with its measured
value, never as a signal that has been shown to pay. If the user wants to test the ranking, use the paper book, which already does it:
`python src/server/paper_book.py`.

## 3. Reasons not to trade

Check each one and show the result. Any "yes" in the first group ends the plan.

| Check | Source |
|---|---|
| Not in the core list: under Rs 5 cr of median daily value, price under Rs 15, on ASM or GSM | `nse_stocks.core_universe`, `is_asm`, `gsm_stage` |
| Trade-to-trade series (BE, BZ, ST): no same-day exit | `nse_universe_history` series |
| Last bar suspect, or a corporate action goes ex inside the holding period | `stock_ohlcv.is_suspect`, `corporate_actions.ex_date` |
| Futures position in a stock on the F&O ban list (only reducing trades allowed) | `nse_fo_ban_list` |

| Caution | Why |
|---|---|
| Results due inside the holding period (`earnings_calendar_snapshots`) | gap risk that a stop does not contain |
| Closed at, or opened at, a price band | the order may not fill, and a stop may not either |
| Bonus or split announced in the last 5 sessions | such names have lagged matched stocks |
| Order above 1% of daily traded value | the slippage model stops being a small number |

## 4. Costs and size

- Round trip on a Rs 10 lakh delivery order, all in: about 0.51% at Rs 5 cr of daily value, 0.30% at Rs 20 cr, 0.24% at Rs 100 cr. Intraday: 0.37%, 0.15%,
  0.10%. Small orders pay proportionally more because of the fixed depository charge. Compute it with `indian_market_costs.round_trip_cost_bps`.
  Taxes on gains come on top.
- Size from risk: `quantity = capital x risk% / (entry - stop)`. Use at most 0.5% of capital at risk for an unproven idea, and never more than 1%.
  Then cap the position at 1% of daily traded value and 10% of capital.
- A stop is not a guarantee. After a lower-circuit open there may be no buyer, so also ask what one -20% gap would cost and shrink the position if that
  is not acceptable.
- Cap sector exposure and the number of open positions. Unhedged longs are mostly one bet on the market.
- Do not size by conviction, by win probability, or up after a winning run.
- Cash equity can be sold short only within the session. A Sell label means avoid or exit.

## 5. The plan

State, in this order: symbol and whether it passed section 3; why it was picked, with the words "no proven edge" where that is true; entry (next open or a limit),
stop, exit date; quantity and rupees at risk; cost as a percentage and as a share of the target move; the event dates inside the holding period.

Prefer a fixed exit date. Tight stops and trailing stops have tested worse than a time exit here, and daily-bar tests that show otherwise were found to be artefacts.

**Paper is the default.** If the user chooses real money, that is their decision. Give the plan at the smallest size and do not argue it up.
"No trade today" is a normal, successful result.

## 6. Journal and grade

```bash
cd src/server
python trade_journal.py log --setup discretionary --symbol ABC --signal-date 2026-12-18 --trade-date 2026-12-21 --qty 100 --entry 61.40 --exit 62.85
python trade_journal.py sync      # push rows logged while the database was unreachable
python trade_journal.py grade
python trade_journal.py report
```

Log at entry, and log the losers. Limits to know before reading the report:

- `grade` measures one session, open to close, against the liquid universe that day. It does not grade a trade held overnight; for those, compare entry to exit with
  NIFTY 500 over the same dates by hand.
- The "expectation" line in `report` is the capitulation triple's full-history excess. It applies to no other setup, and that setup has no proven edge.
- There is no verdict below 40 trade dates. A handful of wins is noise.
- The gap between the model row and the realised row is your slippage. It is the one number you can improve.

Stop trading a setup when the upper end of its 95% interval for realised excess is below zero (`report` prints `STOP`).

## "Should I buy X?"

1. Does it pass section 3? If not, that is the answer.
2. What does the platform say about it, and what has that been worth? Give both together.
3. Is there a proven reason to buy? Today the answer is no. Do not replace it with a story: good fundamentals, an oversold reading and positive news have each been
   tested here and do not predict the next return.
4. If the user still wants it, give the size, the exit and the cost.

## Boundaries

Never place an order, call a broker or move money. Do not add a score, a signal table or a ranking to support an idea (`.claude/rules/scoring-authority.md`). A promising setup goes
through pre-registration and `measurement.md` before anyone trades it.
