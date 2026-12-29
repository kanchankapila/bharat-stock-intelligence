# Market Lab agreement shadow arm: pre-registration (2026-12-17)

> **Withdrawn 2026-12-29 by the owner (AF-20261217-08), with no result.** The Market Lab app logged nothing after 2026-12-17, so no
> signal fell in the verdict window. The nightly step and its check are removed; the script and the table stay as a record.

**Question.** Does it carry information when a signal logged by Market Lab (`rec_ledger.sqlite`) agrees with the canonical call
(`unified_recommendations_history`) for the same symbol? Research only: no score, ranking or entry changes.

**Recorder.** `src/server/market_lab_agreement_shadow.py` writes `market_lab_agreement_shadow`, one row per Market Lab signal.
Our call is the newest history row generated at or before the signal's timestamp, and is frozen at first sight. Labels: `agree`
(LONG with Buy/Strong Buy, SHORT with Sell/Strong Sell), `disagree` (the opposite side), `neutral` (Hold), `unmatched` (no call).

**Population.** Signals with `rec_date >= 2026-12-18` (`in_verdict`). Earlier rows (12-15 to 12-17, 172 signals) are logged and
were looked at before this was written, so they are excluded from the verdict.

**Outcome.** Side-signed return from the open of the first session after `rec_date` to the close 5 sessions later, from
`stock_ohlcv` (back-adjusted). Signals whose window has not closed are not graded. No cost deducted: the comparison is
agree against disagree, both sides of which pay the same cost.

**Statistic.** For each `rec_date` with at least 5 agree and 5 disagree signals, D = mean(agree) - mean(disagree).
The verdict statistic is the mean of D over those dates and its one-sided t. Overlapping 5-session windows mean the independent
periods are about `dates / 5`, so the bar is on dates, not on signals.

**Verdict, at 30 qualifying dates (about 6 independent periods; read it as a screen, not proof).**
PASS only if mean D > 0, t >= 1.65, and D > 0 in both halves of the dates. Otherwise the arm reads NO INFORMATION and is closed.
A PASS does not change any score. It only justifies a separate, pre-registered test of using agreement as a filter.

**Not tested.** Market Lab's own stop/target outcomes (`ml_r_mult`) are stored for reference only.
