# Futures buildup labels: pre-registration, 2026-12-28 (AF-20261113-03)

Written and committed before any result was read. Question: does the four-way buildup label shown on the F&O and sector pages say
anything about a stock's next returns, and does open interest add anything to the day's price move alone?

**What was already known.** AF-20261119-09 graded two continuous versions on 2021-01-21 to 2026-11-12 of this same table: the size of the
open-interest change has a small negative rank IC (-0.025 at 1 session, below cost), and the change signed by the day's return has none.
The labels themselves were never graded. Nearly all of the sample below has been looked at in that form, so a pass here is a
lead for a forward test, not an edge.

**Data.** `stock_futures_eod_history`, stock futures, 2021-01-01 to 2026-12-24. Open-interest change is matched by contract over the two nearest
expiries, as in AF-20261119-09. Day's return is close to close from `stock_ohlcv`. Rows with an open-interest change above 100% or a
suspect price bar are dropped.

**Labels.** Long buildup: price up, open interest up. Short buildup: price down, open interest up. Short covering: price up, open
interest down. Long unwinding: price down, open interest down. A zero change in either gets no label.

**Universe.** Stocks with a future that day, 20-session median traded value of Rs 5 cr or more, close of Rs 15 or more. A date needs 50
labelled names, and 5 in each label it is read for.

**Return.** Buy at the next session's open, sell at the close of session 1, 5 or 10 after the label. Winsorised per date at 1% and 99%; the raw mean is
printed beside it.

**Tests: 18, corrected together with Holm at 5%.** Per date, then averaged; p-values from `signal_eval.calibrated_nw`.
- 12: each label's mean return minus the equal-weight mean of all labelled names, at 1, 5 and 10 sessions.
- 6: what open interest adds: long buildup minus short covering (both up days), and short buildup minus long unwinding (both down days), at
  the three horizons.

**Pass, for a label to be bought:** a positive excess that survives Holm, is still positive after 0.50% a round trip charged in full, and has the same
sign in both halves and in at least 4 of the 6 years. A significant negative excess is reported as "avoid" evidence only, since cash equity cannot be
shorted overnight. A difference between two labels passes as ordering only.

**Control.** Labels shuffled within each date, through the same code, must read about zero.

One look. A failed label is not rerun with another definition.
