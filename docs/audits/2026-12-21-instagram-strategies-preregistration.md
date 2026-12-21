# Pre-registration: entry and exit setups that circulate on Instagram (2026-12-21, AF-20261221-04)

Written and committed before any result was computed. Script: `research/out/instagram-strategies-20261221/run.py`.

## Source of the rules
Instagram itself could not be fetched (no signed-in scraper, no connected browser). These are textbook forms of the setups that public
write-ups say circulate among Indian trading creators. No rule is quoted from a specific reel. Where a write-up names no
parameter, the common default is used and is not tuned afterwards.

## Common rules
Long only. Daily bars: NSE bhavcopy 2010-10..2020 and `nse_universe_history` from 2021 (both keep delisted names), series EQ,
chained on NSE's `prev_close` so splits and bonuses do not show as moves. Eligible at the signal date: 20-day mean turnover >= Rs 5 crore,
close >= Rs 15, at least 252 sessions of history. A signal is read at the close; the order goes in the next session.
One open trade per stock per strategy. Longest hold 60 sessions, then exit at the close.
Cost 0.30% a round trip (delivery). Benchmark: the equal-weight mean return of all eligible stocks, chained daily over the same sessions.
Excess = trade return - 0.30% - benchmark.

Stop and target fills on a daily bar: if both sit inside one bar the stop is taken. A gap past either fills at the open.
On the entry day a target counts only if the close reaches it.

## The 12 daily setups
| id | name | entry | exit |
|----|------|-------|------|
| D1 | 9/15 EMA cross | EMA9 crosses above EMA15; next open | EMA9 crosses below EMA15; next open |
| D2 | Golden cross | SMA50 crosses above SMA200; next open | SMA50 crosses below SMA200; next open |
| D3 | 44 SMA bounce | SMA44 above its value 10 sessions earlier, low <= 1.01 x SMA44, close > SMA44, close > open; buy above the signal high next session | stop: signal low; target: 2 x risk |
| D4 | 20 EMA pullback | EMA20 > EMA50, low <= EMA20, close > EMA20, and a bullish engulfing or hammer; buy above the signal high | stop: signal low; target: 2 x risk |
| D5 | Supertrend (10,3) | flips to up; next open | flips to down; next open |
| D6 | RSI 30 | RSI14 crosses back above 30; next open | RSI14 above 70; next open |
| D7 | MACD (12,26,9) | MACD crosses above signal; next open | crosses below; next open |
| D8 | Bollinger bounce | close back above the lower band (20,2) after closing below it; next open | close at or above SMA20; next open |
| D9 | 52-week breakout | close above the prior 252-session high on volume >= 1.5 x its 20-day mean; next open | close below EMA20; next open |
| D10 | Inside bar breakout | yesterday's bar inside the day before; buy above the mother bar's high | stop: mother low; target: 2 x risk |
| D11 | Bullish engulfing | engulfing bar; buy above its high | stop: signal low; target: 2 x risk |
| D12 | BTST | up >= 3%, close in the top 5% of the day's range, volume >= 2 x 20-day mean; buy at that close | sell at the next open |

D12 buys at the close its signal is read from, which flatters it slightly.

## Pass rule (daily)
Selection 2012-01..2018-12, confirmation 2019-01..2026-12. A setup passes only if all hold:
1. mean net excess per trade above 0 in both windows;
2. one-sided p on the monthly mean excess (by entry month, Newey-West 3 lags), 2012-2026, survives Holm at 5% across the 12;
3. it beats the random control (same entry date, random eligible stock, same exit rule; bought at the next open, or the close for D12) with t > 2;
4. for stop/target setups, it still has positive net excess when stops and targets are judged and filled at the close only.

"Made money" (mean net return above 0) is reported and is not a pass: the market rose over this period.

## Intraday setups (description only, no verdict)
15-minute bars, 2025-12-18..2026-12-18, stocks eligible on the previous day. Cost 0.18% a round trip. Exit by the close of the 15:00 bar.
One trade per stock per day. Same stop-first rule.
- I1 opening range breakout: first 15m bar's high broken later; stop: that bar's low; target 2 x risk.
- I2 VWAP cross: first 15m close that crosses from below to above VWAP after 09:30; buy next bar open; stop: the signal bar's low; target 2 x risk.
- I3 9/15 EMA cross on 15m: buy next bar open; exit on the cross down or at the close.

One year is a single market regime, so none of I1-I3 can pass; a positive reading would only justify a forward shadow.

## What a pass means
A forward shadow arm, never a ranker weight. A failed setup is recorded as failed and is not rerun with other parameters.
