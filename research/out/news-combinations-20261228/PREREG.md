# Can news plus other data give a higher success rate, and what flags risers in advance? Frozen 2026-12-28 before any return was computed

Owner's questions: (1) can news be combined with any other data we hold for a higher success rate; (2) for stocks rising today, what data could have predicted it.
Success rate = share of trades with a positive return after costs, always beside the rate of random liquid stocks bought on the same days.
Stocks: median traded value of Rs 5 crore or more over the 20 sessions before. Costs: `indian_market_costs.py`, delivery, the stock's own traded value.
Benchmark: equal-weight mean of the same day's liquid stocks. `technical_signals` is NOT used: its past rows were rewritten on 2026-12-26 and
the 2026-12-24 row was still changing during today's session, so it does not show what was known at the time.

## Part A. Results news with other data, 2021 to September 2026

Event: first broadcast of a quarterly result per stock and quarter (`nse_results_filings.broadcast_ts`, within 100 days of the quarter end).
Reaction session: the same day if broadcast before 15:30, else the next. Entry: open of the session AFTER the reaction session. Exit: close of the 10th session. Locked entry days are dropped.
Ends at reactions on 2026-09-18, so the running forward tests (AF-20261008-42, AF-20261027-05) are not looked at.
Inputs, all known at entry: reaction = stock minus market on the reaction session; volume = that session's volume over its 20-session average;
close position in that day's range; 20-session run-up before; 120-session momentum before; market trend (equal-weight index above its 100-session average);
profit and revenue growth on the same quarter a year before (`dalalos_financial_trends_history`: restated values, so growth inputs flatter the test);
change in futures open interest on the reaction session (F&O stocks).

| # | Combination (buy) |
|---|---|
| 1 | reaction +3% or more |
| 2 | 1 and volume 2x or more |
| 3 | 2 and profit growth 25% or more |
| 4 | 3 and revenue growth 10% or more |
| 5 | 1 and close in the top quarter of the day's range |
| 6 | 1 and momentum in the top third of that week's reporters |
| 7 | 1 and market trend up |
| 8 | 1 and futures open interest up |
| 9 | 1 and run-up of -5% or worse before (good news after a fall) |
| 10 | reaction within 1% either way and profit growth 25% or more (not yet noticed) |
| 11 | reaction -3% or worse and profit growth 25% or more (over-punished) |
| 12 | 3 and market trend up and momentum in the top third |
| M | a gradient-boosted model on all inputs, trained on discovery only; buys above the 80th percentile of its discovery scores |

Discovery: reactions 2021 to 2023. Confirmation: 2024 to 2026-09-18. From 1 to 12, at most three go to confirmation: the highest t of net excess among those with
100 or more events and 40 or more weeks and t above 1. M always goes. All are printed for both periods, but only those four are tests.
Statistic: mean per week of entry, then `signal_eval.calibrated_nw` (horizon 2 weeks). Pass: net excess above 0 with calibrated p below 0.0125, and a success rate above random.
Profit growth after results was already studied on these years (AF-20261008-35), so its confirmation period is not untouched.

## Part B. What flagged risers in advance: 2026-08-12 to 2026-12-24, and today 2026-12-28

Riser: 4% or more above the previous close at the session's close (today: at the latest 15-minute bar). Faller: 4% or more below. Everything known before 09:15:
- price and volume to the previous close: 1, 5, 20, 60, 120-session returns, distance from the 20- and 250-session high, 20-session volatility, 5 over 20 session range, volume over average, close position in range, traded value;
- delivery share and its change against 20 sessions; futures open-interest change and basis; net bulk and block buying, 5 sessions;
- news since the previous close: results or board outcome, order win, any major filing, any filing, headlines; headlines and mean headline sentiment over 5 sessions; broker buy headlines, 5 sessions;
- our own last ranking generated before 09:15: each engine score, win probability, Buy label; count of screeners the stock is in.
Each input is ranked within its day. Reported per input: how well it separates risers from the rest, fallers from the rest, and risers from fallers (AUC per day, averaged; 0.50 is no information).
An input that finds risers AND fallers says a move is coming, not which way. Direction bar: risers against fallers with a day-level t beyond the Bonferroni level for the number of inputs, same sign in both halves.
Today is one day and is shown beside this, never as proof.

Combined: gradient-boosted model on the ranks, target the ranked return from the 09:15 open to the close of the 3rd session, refitted every 10 sessions on the past only with a 3-session gap, first 40 sessions training only.
Buys the top 20 each day. Arms: price only; price and news; everything. Two tests, two-sided p below 0.025: everything beats the day's average after costs; news adds to price only.
Under 20 independent windows is LOW-DATA.

A failed test is recorded as failed. Whatever looks best in a table that is not a test is a lead for a forward test only.

## Amendments, 2026-12-28, before any return was computed (independent review)

1. Combinations 6 and 12: momentum is ranked against all liquid stocks on the reaction day, not that week's reporters (some report later).
2. M's threshold comes from out-of-fold discovery scores, whole quarters held out.
3. Descriptive baselines: all results events (news alone); the price and volume condition of 1 and 2 on days with no results filing (other data alone).
   Combinations 3, 4, 8, 10, 11 are also compared with their simpler version on the same covered events.
4. `broadcast_ts` time zone is checked: about 64% of results should be after 15:30 IST.
5. Harness: random liquid stocks on the same entry days give about 0 gross; the known next-day reaction (profit growth up against down) has the right sign.
6. Items stamped exactly midnight, and items fetched before their publication time, are dropped from news inputs.
7. Screener lists count only when captured before 09:15 of the day. Scores are ranked within the day.
8. Added inputs: pre-open gap and imbalance fetched before 09:15; results due that day, from calendar rows known before it.
9. Missing is not zero: each input is judged only where its source covers the stock and day.
10. **Part B's combined model is LOW-DATA by design (about 17 windows). It cannot give a verdict, whatever it shows.**
11. Futures open interest is summed over all expiries. Profit growth needs a positive year-ago profit and one basis per stock. Suspect rows and windows crossing a split,
    bonus or rights date are dropped; ex-dates cannot be risers. An entry is locked when the entry day has one price, or opens 4.5% or more up at its high; the share is reported.
12. Reported beside every result: event-weighted mean, net at 0.30% and 0.50%, average win and loss. Yes/no inputs are shown as % of risers against % of others.
13. Today: two groups, up 4% or more, and trading above the 20-day or 250-day high; a named table with what was held before 09:15; the move split into opening gap and after the open.
14. `measurement.md` wants a protocol committed before the run. Nothing is committed without the owner's word, so this one is only dated and unedited above this section.

## Parts C and D, added 2026-12-28 on the owner's widened request (all data, at stock, sector, index and market level). Still before any return was computed

**Part C, sweep. Descriptive: it ranks inputs, it does not prove any.** 298 tables were listed. Swept: every numeric column of every dated table of market data.
- Stock level, recorded data (2026-08 on): a row counts only when its own write time is before 09:15 of the session it is used for. A table whose rows were rewritten later is listed as
  "cannot be checked", not used. Exchange facts fixed at the close (prices, delivery, futures, options) are used from the next session. Values are ranked within the day.
- Stock level, long history (2021 on): price and volume, futures, option features (not `spot_proxy`, which is built from a later price), insider trades, results filings.
- Sector level: sector indices since 2016 (`marketsmojo_index_history`), their returns over 1 to 250 days, volatility, distance from the high, valuation; outcome is the next 5 and 20 sessions against the average sector.
- Index and market level: NIFTY 50 against overnight US, currency, oil, gold, bond, VIX moves, FII and DII flows, participant positions, market breadth, valuation, own returns;
  outcomes are the opening gap, the same session from open to close (the part that can be traded) and the next 5 sessions.
- Shown per input: separation of risers, of fallers, and of risers from fallers; rank correlation with the 3-session return from the open; t by day (Newey-West); sign in both halves.
  The bar for "says which way" is Bonferroni over all inputs swept in that group, and the same sign in both halves.

**Part D, the combination that can give a verdict.** One gradient-boosted model, all long-history stock inputs, liquid stocks, target the ranked 3-session return from the next open.
Refitted each January on the past only (5-session gap), tested 2023 to 2026-09-30, a new top 20 every 3 sessions. Arms: price only; everything.
Tests, two-sided p below 0.025: everything beats the equal-weight universe after costs; everything beats price only.

## Part E, added 2026-12-28 after Parts A, B and D were read, before any pair or triple was computed

Every single sign, pair and triple of the yes/no signs in `combos.py` (price, volume, delivery, futures, options, results news, market state), liquid stocks, 2021 to 2026-12-24.
Buy at the next open, close of the 3rd session, costs charged. Discovery 2021-2023: at least 300 trades on 60 days; the ten with the highest day-level t of net excess, at most three sharing the same two signs.
Confirmation 2024 on: those ten once. Pass: net excess above 0 with calibrated p below 0.005. The mirror (ten worst) is judged the same way as an avoid list, on gross excess below 0.

## Part F, added 2026-12-28 after Parts A to E were read, before any filing from the archive was joined to a price

Found while reviewing what can be collected: NSE's announcement archive answers by date range back to 2022 at least, with the exchange's own release second. So news other than results gets a long test.
Data: every NSE equity filing 2021-01-01 to 2026-12-24, one request a week, kept outside the repository. Kinds are set from NSE's subject and summary by the fixed patterns in `filings.py`; a stock counts once per kind and session.
Reaction session: the first whose close comes after the filing (15:30 cut). Filings within one session of a results filing are left out of every kind, so a kind is not results news under another name.
Entry 1: next open after the reaction session, alone or with ONE condition: stock up 3%+ or down 3%+ against the market that session, up 3%+ with volume 2x, volume 2x, delivery 10 points above normal, above its 250-day-high zone (within 5%), top-fifth momentum, low volatility, market above its 100-day average, traded value under Rs 50 cr.
Entry 2: filings released outside market hours, bought at the first open. Both held to the third session's close, liquid names, costs charged, excess over the liquid average.
Discovery 2021-2023 (at least 100 trades on 40 days), ten best by day-level t, confirmation 2024 on, pass at net above 0 and calibrated p below 0.005. The ten worst are judged as an avoid list on gross excess.
Already seen: August to December 2026 for order wins and all major filings (study `n8n-news-reaction-20261228`), about 8% of the confirmation period.
Described, not tested: share up, share beating the market and share with a visible move, by kind, for all years.

## Part G, added 2026-12-28 after Parts A to E were read and before Part F ran: two sources we do not hold yet

Found by probing NSE's archive. Neither file was joined to a price before this was written.
G1 margin funding: value of each stock financed by brokers (`mrg_trading_DDMMYY.zip`, one file each fifth session, February 2022 to December 2026). Inputs: funded value over one day's traded value; its change over 5 sessions and over 20 sessions, over one day's traded value.
G2 short selling reported to the exchange (`shortselling_DDMMYYYY.csv`, September 2024 to December 2026). Inputs: quantity reported over the last 5 sessions against average daily volume, among stocks on the list; being on the list at all.
Known the evening after, so entry is the second open after the file's date; held 5 sessions, liquid names, weekly dates that do not overlap.
Five inputs: rank correlation with the return, |t| at least 2.58, same sign in both halves. An input that passes is then bought as its best 20 names a week, costs charged: a buy lead only if net excess is above 0 with p below 0.005.

## Pre-open correction, 2026-12-28

The pre-open table was first dropped as saved too late. Wrong: its save time is Indian time without a zone and was read as UTC. 95% of rows were saved about 09:10. Read after this correction in `preopen.py`; outcome is the same session, open to close.
