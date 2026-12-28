# Pre-registration: would reading exchange filings within a minute pay? (2026-12-28)

Written and committed before any one-minute price of an event was fetched (only the source's depth was probed, on a stock-day that is not an event). Owner request 2026-12-28: see whether late news can be fixed. Script: `research/out/edge-diagnosis-20261228/fast_filings.py`. Read-only.

**Known.** Bought from the next 15-minute bar, major filings and headlines lose after costs (AF-20261228-05). Most of the move is inside the first two 15-minute bars. Order wins of August to December 2026 were seen in that study on 15-minute bars. Not known: whether the first minutes hold enough to pay for a faster reader.

**Data.** NSE equity filings with the exchange's release second (the archive pulled for `news-combinations-20261228` Part F), 2025-07-01 to 2026-12-24, released 09:20 to 14:45 on a trading day. Kind "order wins" by the fixed
pattern in that study's `filings.py`; the first such filing per stock and day. Shares with a 20-session median traded value of Rs 5 cr or more before the day. One-minute bars from Upstox's public history. If more than 1,000 events qualify, a seeded random 1,000.

**Entry.** Open of the first one-minute bar that starts at least 60 seconds after release (a reader polling every minute and an order at once). **Exit.** Close of the bar 15 minutes after entry (F1), and the last bar before 15:15 (F2).
**Return.** Minus NIFTY 50 over the same minutes, minus the intraday round-trip cost of `indian_market_costs.py` for the stock's traded value.

**Tests: 2 (F1, F2), Holm at 5%, one-sided, day-level means.** Pass: net above zero, Holm-significant, positive in both halves of the period, at least 60 days.
**Reported beside them:** the same with entry 13 minutes after release (what we have now), the move from the last price before release to entry (what is already gone), and a control entering at the same clock minute on the stock's previous session.
A fail means a faster reader is not worth building for buying. One look.
