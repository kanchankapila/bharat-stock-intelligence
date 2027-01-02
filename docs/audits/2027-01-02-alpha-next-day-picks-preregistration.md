# Rules set before the test: bharat_alpha's next-day picks since 4 November 2026

Written 2 January 2027, before any return of this sample was read in this work. Ledger: AF-20270102-33. To run once on 22 January 2027, after the 16:00 IST
price load, read-only. The owner allowed it on 2 January as an exception to the pause on new studies.

**Decision it improves (intraday horizon):** whether these picks deserve a paper trial with real fills, or stop being called a lead.
**Who reads it:** the owner, with the comparison in AF-20261008-27, and "Already tested" in `.claude/rules/measurement.md`. Nothing in production reads it.

## What was already known
- 1 October to 3 November, 22 sessions, 40 bps: +0.564% a day over the universe (t 2.41), but +0.232% (t 1.10) on fillable picks against similar stocks
  (`docs/measurement-history.md`, 2026-11-05).
- 4 to 10 November, 4 sessions, have been read once: -0.06% a day against the universe. **The main sample therefore starts on 11 November.**
- No later reading was found in the repository. The engine grades itself every morning, so someone may have seen later figures that were not written down.

## Sample
- `alpha.session_pick`, every strategy except `capitulation_rule`, `trade_date` 2026-11-11 to 2027-01-21 (about 50 sessions).
- A pick counts only if `created_at` is before 09:15 IST on its `trade_date`. Late rows are counted and left out.
- If two models published for one day, the one created last before 09:15 is used. Results by model are printed.
- **Fillable:** series EQ, 20-session median traded value of Rs 5 crore or more and close of Rs 20 or more at the decision, a bar that is not marked suspect,
  and not locked at the open (open equal to high and low, or at the upper price limit where the limit is stored). Every exclusion is counted by reason.

## The one test
- **Trade:** buy at the open, sell at the close of `trade_date`, equal money in each fillable pick, 0.40% a round trip. A day with fewer than 3 fillable picks is
  skipped and counted.
- **Compared with:** the same-day average open-to-close return of stocks that pass the same filter, were not picked, and share the pick's opening-gap fifth and
  traded-value fifth (gap fifth alone if fewer than 5 such stocks). The control pays no cost.
- **Measured:** the daily mean of pick minus control minus cost; one number a day. p from `signal_eval.calibrated_nw`, horizon 1, two-sided.

## How it is judged
- **LOW-DATA:** fewer than 20 usable days.
- **PASS:** mean above zero, p below 0.05, both halves above zero, and the picks' own return after cost above zero. A pass earns a paper trial with real fills,
  not a place in the product.
- **LEAD DEAD:** mean at or below zero, or the picks' own return after cost at or below zero.
- **NOT PROVEN:** anything else.

No other cost, filter, list size, holding time or control is tried afterwards to rescue a fail.

**What the sample can show.** The earlier result implies a spread of about 1% a day. With 50 days, only a true gain of about 0.3% a day or more would reach t 2,
so a real +0.23% would probably read NOT PROVEN.

## Printed, but cannot pass
Costs of 0.14% (the engine's own) and 0.30%; all picks against the universe, as the engine grades itself; 4 to 10 November; 1 October to 21 January together;
the result without the best and worst day; the share of the gain from the best tenth of picks; results by model.

## Checks before the real run
- Open-to-close returns of 20 picks equal `stock_ohlcv` and NSE's daily file.
- With picks replaced by random stocks from the same cells, the mean is about -0.40%; a planted +1% is found.
- The script is committed before the real run.

## Known limits
Fills at the official open and close are assumed; slippage is not measured. Prices touch one stretch of market. Models were retrained inside the window.
